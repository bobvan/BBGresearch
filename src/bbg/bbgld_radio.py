#!/usr/bin/env python3
"""bbgld_radio -- bbgld's WORKER for one radio: a subprocess that owns the device handle so a wedge, a 100 % spin,
a USB drop or an undervoltage event can kill THIS process and never bbgld (docs/design/bbgld-radios-and-captures.md).

Protocol, JSON lines, parent -> worker on stdin, worker -> parent on stdout:
  {"cmd":"capture","id":..,"fc_hz":..,"rate_hz":..,"direct":0|1|2,"gain_db":..,"nsamp":..,"label":..,"item":..,
   "cls":..,"keep":bool,"adj_ppb":..,"pins":[..],"bench_state_id":..,"stepdown":bool,"gain_floor_db":0.0}
  {"cmd":"ping"}   {"cmd":"close"}
  -> {"ev":"ready","serial","index","xtal_hz"} | {"ev":"absent","error"} | {"ev":"capture","id","ok","iq","meta","rec"}
     | {"ev":"fault","error"} | {"ev":"pong",...} | {"ev":"closed"}

Capture engine is rtldirect (open-once-retune, cancel off the callback thread, hard deadline); storage is nightscan's
lossless uint8 (to_u8 is the exact inverse of rtldirect's scaling).  Every capture gets a SIDECAR with the whole
operating point: what nightscan's scan.jsonl rows carry, plus pin state, the PHC adj and the bench-state record id
handed down by bbgld, the stream-open time and the opens/reopens counts.  ADC peak AND rms (peak answers "did it
clip", rms "what is the level").  Gain step-down on clip is a per-capture policy with a floor that reaches 0.0 dB.

NOT YET (recorded in the sidecar as absent): the continuous-stream absolute sample index (R1) -- rtldirect resets the
buffer per capture; `stream_open_t` and `n_retunes` are recorded so the gap is visible.

--fake synthesises noise plus a tone and obeys the same protocol, so bbgld's placer is testable without hardware.
"""
import argparse, glob, json, os, socket, sys, time
T_PROC = time.time()        # before numpy and the rest: the lock_s clock in the ready event
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
# TRANSITIONAL (2026-10-05): src/ may not import tools/; until these are promoted, the exceptions are
# tm2servo (Phc, PIServo, tm2_stream, open_raw), rtldirect, radiolock, nightscan (plan, set_gain), and the
# registry tools/radios.json.  Promotion is coordinated with the hive (those files are shared).
sys.path.insert(0, HERE); sys.path.append(TOOLS)
WORKER_VERSION = "2026-12-20-no-sd-big-raw"
R820T_STEPS = [0.0, 0.9, 1.4, 2.7, 3.7, 7.7, 8.7, 12.5, 14.4, 15.7, 16.6, 19.7, 20.7, 22.9, 25.4, 28.0, 29.7,
               32.8, 33.8, 36.4, 37.2, 38.6, 40.2, 42.1, 43.4, 43.9, 44.5, 48.0, 49.6]


def emit(**ev):
    sys.stdout.write(json.dumps(ev) + "\n"); sys.stdout.flush()


def sample0_update(st, t_cb, total_after, rate):
    """Tighten the wall-clock time of the session's FIRST sample from one read_async callback (2026-10-08).

    A callback fires only after its whole buffer has been acquired, so at t_cb every sample up to `total_after` already
    exists: t0 <= t_cb - total_after/rate.  The minimum over all callbacks is the tightest bound; the residual is the
    smallest USB/scheduling latency seen in the session (ms-scale).  NOT `samples delivered BEFORE this callback`: that
    bound sits one buffer late (16 ms at 32,768 samples -- two-thirds of an ATSC field).
    WHY: t_start (time.time() at session creation) precedes the tune, the gain write, reset_buffer and read_async, and
    MEASURED (Caleb, tools/sessionlag.py, BBG1 idle) sample 0 lands 31.8 ms (tune) or 72.0 ms (tune + gain) after it;
    when that preamble varies between sessions the PN511 field count flips by one field (+-5.93 us)."""
    v = t_cb - total_after / rate
    if v < st.get("t0", float("inf")): st["t0"] = v
    st["ncb"] = st.get("ncb", 0) + 1


def to_u8(x):
    v = np.empty(2 * x.size, np.float32); v[0::2] = x.real; v[1::2] = x.imag
    return np.clip(np.round(v * 127.5 + 127.5), 0, 255).astype(np.uint8)


def read_pins():
    try:
        return [open(f"/sys/class/ptp/ptp0/pins/SDP{i}").read().strip() for i in range(4)]
    except Exception:
        return None


GAIN_TABLE = os.environ.get("BBG_GAIN_TABLE", "/etc/bbg/gain-table.json")


def measured_gain(serial, nominal, fc_hz, path=None):
    """Measured gain for a nominal R820T step on THIS dongle, if a table exists (Caleb, 2026-10-05: on BBG1 at 50 MHz the
    steps are monotonic but their labels are not -- bottom four steps 9.2 dB total, the rest +3 to +5.6 dB above nominal,
    49.6 compresses below 48.0).  Table: {"<serial>": {"<fc_MHz>": {"<nominal>": measured_dB}}}; nearest tabulated tune.
    Returns None when untabulated -- cross-gain level comparisons are then good to about +-3 dB, and the sidecar says so."""
    # Caleb's table semantics: values are RELATIVE TO THAT DONGLE'S 0.0 STEP (not absolute conversion gain); a null value
    # marks a step measured as unusable (49.6 compresses); "_"-prefixed keys are metadata.  Returns (value, tabulated_MHz),
    # the tune recorded so an extrapolation from 50 MHz to UHF is visible in the sidecar rather than silent.
    path = path or GAIN_TABLE
    try:
        with open(path) as f: t = json.load(f).get(serial)
    except (FileNotFoundError, ValueError):
        return None, None
    if not isinstance(t, dict): return None, None
    tunes = [k for k in t if not k.startswith("_")]
    if not tunes: return None, None
    fk = min(tunes, key=lambda k: abs(float(k) - fc_hz / 1e6)); row = {k: v for k, v in t[fk].items() if not k.startswith("_")}
    if not row: return None, None
    k = min(row, key=lambda k: abs(float(k) - float(nominal)))
    unusable = set(map(str, (t[fk].get("_unusable") or []) + ((t.get("_unusable") or []) if isinstance(t.get("_unusable"), list) else [])))
    if abs(float(k) - float(nominal)) >= 0.05 or row[k] is None or k in unusable: return None, float(fk)
    return float(row[k]), float(fk)


def step_down(g, floor=0.0):
    lower = [s for s in R820T_STEPS if s < g - 1e-6 and s >= floor - 1e-6]
    return lower[-1] if lower else g


class FakeRtl:
    """Same surface as rtldirect.Rtl that the worker uses; synthesises noise + one tone at +100 kHz."""
    n_open = 0
    def __init__(self, index=0, rate=2.048e6, freq=10e6, direct=0, gain=None, agc=0):
        FakeRtl.n_open += 1
        self.rate, self.freq, self.direct, self.gain = float(rate), float(freq), int(direct), (gain if direct == 0 else None)
        self.xtal_hz = 28.8e6; self.n_retunes = 0; self.dev = None
    def retune(self, freq, direct=None):
        self.freq = float(freq); self.n_retunes += 1
    def capture(self, nsamp, **kw):
        time.sleep(nsamp / self.rate)       # take the real time, so a long capture can be cut mid-flight (bbgld selftest M3)
        t = np.arange(nsamp) / self.rate
        x = (np.random.default_rng(int(self.freq) % 2**31).normal(0, 0.05, nsamp) + 0.3 * np.exp(2j * np.pi * 1e5 * t)).astype(np.complex64)
        return x, {"clean": True, "received": nsamp, "requested": nsamp, "short_buffers": 0, "forced_deadline": False, "rate_error_ppm": 0.0}
    def close(self): pass


def index_of_serial(serial):
    from rtldirect import _lib, serial_of
    import ctypes
    _lib.rtlsdr_get_device_count.restype = ctypes.c_uint32
    n = _lib.rtlsdr_get_device_count()
    for i in range(n):
        try:
            if serial_of(i) == serial:
                return i, n
        except Exception:
            pass
    return None, n


def opened_serial(r):
    """The serial of the device an Rtl actually OPENED (rtlsdr_get_usb_strings on the handle), not of a list position."""
    from rtldirect import _lib
    import ctypes
    _lib.rtlsdr_get_usb_strings.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]
    m, p, s = (ctypes.create_string_buffer(256) for _ in range(3))
    if _lib.rtlsdr_get_usb_strings(r.dev, m, p, s) != 0: return None
    return s.value.decode(errors="replace")


class Worker:
    def __init__(self, device, serial, spool, fake=False, who="bbgld", ram_spool=None, ptp="/dev/ptp0"):
        self.device, self.serial, self.spool, self.fake, self.who = device, serial, spool, fake, who
        self.ram_spool = ram_spool; self.ptp = ptp; self.phc = None     # the PHC: opened only by a one-stream capture_seq
        self.handles = {}            # direct -> handle (ONE handle at a time; a dongle cannot be opened twice)
        self.opens = 0; self.reopens = 0; self.captures = 0; self.stream_open_t = {}
        self.index = None; self.xtal_hz = None
        self.Rtl = FakeRtl if fake else None
        self.set_gain = None

    def open_handle(self, direct, rate, freq, gain):
        for kb, hb in list(self.handles.items()):
            if hb is not None:
                try: hb.close()
                except Exception: pass
                self.handles[kb] = None
        # OPEN BY SERIAL, EVERY TIME (2026-10-12).  The index was resolved once at start() and reused; librtlsdr's index is a
        # POSITION in libusb's device list, and that order changes when another dongle on the host is opened, closed or
        # re-enumerated.  On MadHat after BBG2 was added, this worker (rtl-NANO1, holding NANO1's radiolock) opened BBG2 from
        # 03:23:30Z: pn511 eps jumped +550 -> +3255 ppb with nothing else to say so.  An index is a position, a serial is an
        # identity: re-resolve before opening, and read the serial back from the OPENED device before trusting it.
        if not self.fake:
            idx, n = index_of_serial(self.serial)
            if idx is None: raise RuntimeError(f"serial {self.serial} not on the bus ({n} RTL devices)")
            if idx != self.index: emit(ev="index_moved", serial=self.serial, old=self.index, new=idx, n_devices=n)
            self.index = idx
        r = self.Rtl(self.index, rate=rate, freq=freq, direct=direct, gain=(gain if direct == 0 else None), agc=0)
        if not self.fake:
            got = opened_serial(r)
            if got != self.serial:
                try: r.close()
                except Exception: pass
                raise RuntimeError(f"opened index {self.index} but its serial is {got!r}, not {self.serial!r} -- refusing to capture")
        self.handles[direct] = r; self.opens += 1; self.stream_open_t[direct] = time.time()
        self.xtal_hz = r.xtal_hz
        return r

    def start(self):
        if self.fake:
            self.index = 0; self.xtal_hz = 28.8e6
            emit(ev="ready", serial=self.serial, index=0, xtal_hz=self.xtal_hz, fake=True, worker_version=WORKER_VERSION)
            return True
        try:
            from rtldirect import Rtl
            import nightscan
            self.Rtl = Rtl; self.set_gain = nightscan.set_gain
            idx, n = index_of_serial(self.serial)
            if idx is None:
                emit(ev="absent", error=f"serial {self.serial} not on the bus ({n} RTL devices present)"); return False
            self.index = idx
            # timing of the worker's start, so a slow start after a cut can be told apart (Caleb, 2026-10-12): interpreter +
            # imports to the lock (flock + record), then the USB enumeration by serial
            tl = getattr(self, "t_locked", None)
            emit(ev="ready", serial=self.serial, index=idx, n_devices=n, worker_version=WORKER_VERSION,
                 lock_s=(round(tl - T_PROC, 2) if tl else None), enum_s=(round(time.time() - tl, 2) if tl else None))
            return True
        except Exception as e:
            emit(ev="absent", error=f"{type(e).__name__}: {e}"); return False

    def capture(self, c):
        cid = c["id"]; d = int(c.get("direct", 0)); rate = float(c.get("rate_hz", 2.048e6)); f = float(c["fc_hz"])
        nsamp = int(c.get("nsamp", 1 << 20)); gain = float(c.get("gain_db", 29.7)); floor = float(c.get("gain_floor_db", 0.0))
        rec = {"id": cid, "device": self.device, "serial": self.serial, "index": self.index, "label": c.get("label"),
               "item": c.get("item"), "cls": c.get("cls"), "keep": bool(c.get("keep", False)), "t_start": time.time(),
               "adj_ppb": c.get("adj_ppb"), "phc_regime": c.get("phc_regime"), "pins": c.get("pins", read_pins()),
               "bench_state_id": c.get("bench_state_id"), "host": socket.gethostname(), "worker_version": WORKER_VERSION, "fake": self.fake,
               "hf_level": c.get("hf_level"),      # "tunes" = upconverter path accepted but HF reception UNPROVEN on this board
               "sample_index_since_open": None, "note_r1": "continuous-stream sample index NOT implemented; see stream_open_t"}
        attempts = []; x = None; rep = None; r = None
        try:
            for _try in range(5):
                r = self.handles.get(d)
                if r is None:
                    r = self.open_handle(d, rate, f, gain)
                else:
                    r.retune(f)
                    if d == 0 and self.set_gain is not None: self.set_gain(r, gain)
                    elif d == 0: r.gain = gain
                x, rep = r.capture(nsamp)
                clip = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0))) if x is not None else None
                attempts.append([r.gain, clip])
                if x is None:
                    try: r.close()
                    except Exception: pass
                    self.handles[d] = None; self.reopens += 1
                    if _try >= 1: break
                    continue
                if d != 0 or not c.get("stepdown", True) or clip <= 1e-4 or gain <= floor + 1e-6 or _try == 4: break
                gain = step_down(gain, floor)
            meas, meas_mhz = measured_gain(self.serial, r.gain, float(r.freq)) if (int(r.direct) == 0 and r.gain is not None) else (None, None)
            rec.update({"fc_hz": float(r.freq), "fc_req_hz": f, "rate_hz": float(r.rate), "direct": int(r.direct),
                        "gain_db": r.gain, "gain_db_is": "NOMINAL step label (librtlsdr cached echo), not a measured gain",
                        "gain_above_min_db": meas, "gain_above_min_tabulated_at_mhz": meas_mhz,
                        "gain_above_min_is": "measured gain ABOVE this dongle's 0.0 step at the nearest tabulated tune; comparable "
                                             "within one dongle at one tune only; null = untabulated (cross-gain levels +-3 dB)",
                        "gain_req_db": c.get("gain_db"), "gain_floor_db": floor, "gain_attempts": attempts,
                        "xtal_hz": self.xtal_hz, "agc_commanded": 0, "opens": self.opens, "reopens": self.reopens,
                        "n_retunes": getattr(r, "n_retunes", None), "stream_open_t": self.stream_open_t.get(d),
                        "rep": {k: rep.get(k) for k in ("clean", "short_buffers", "forced_deadline", "rate_error_ppm", "received") if rep and k in rep}})
            iq_path = None
            if x is not None:
                x = np.asarray(x, dtype=np.complex64)
                rec.update({"nsamp": int(x.size), "adc_rms": float(np.sqrt(np.mean(np.abs(x) ** 2))),
                            "adc_peak": float(max(np.abs(x.real).max(), np.abs(x.imag).max())),
                            "clip_frac": float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))})
                day = time.strftime("%Y%m%d", time.gmtime(rec["t_start"])); os.makedirs(os.path.join(self.spool, day), exist_ok=True)
                stem = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime(rec['t_start']))}_{self.device}_{(c.get('label') or int(f))}".replace("/", "_").replace(" ", "_")
                rdir, rec["spool"] = raw_dir(self.spool, self.ram_spool, day, bool(c.get("keep")), 2 * int(x.size))
                iq_path = os.path.join(rdir, stem + ".iq"); to_u8(x).tofile(iq_path)
                rec["iq"] = iq_path; rec["format"] = "u8 IQ interleaved, (v-127.5)/127.5"
            meta_path = (os.path.join(self.spool, day, stem) if iq_path else os.path.join(self.spool, f"fail_{int(rec['t_start'])}_{self.device}")) + ".json"
            rec["t_end"] = time.time(); rec["meta"] = meta_path
            with open(meta_path, "w") as fh: json.dump(rec, fh)
            self.captures += 1
            emit(ev="capture", id=cid, ok=x is not None, iq=iq_path, meta=meta_path, rec=rec)
        except Exception as e:
            try:
                if self.handles.get(d) is not None: self.handles[d].close()
            except Exception: pass
            self.handles[d] = None
            rec["err"] = f"{type(e).__name__}: {e}"; rec["t_end"] = time.time()
            emit(ev="capture", id=cid, ok=False, iq=None, meta=None, rec=rec)

    # ------------------------------------------------------------------ R1: one session, several tunes, ONE sample count
    def _session(self, r, plan, rate, settle_s, bufs=4, buflen=65536, timeout_factor=3.0, phc=None):
        """Run ONE read_async session and retune between segments without stopping the stream, so every sample has an
        index since session start (R1, Survey 2026-10-03; warm-up rules in docs/design/bbgld-radios-and-captures.md §8).
        plan: [(fc_hz, nsamp, gain_db|None)].  Returns (u8 bytes, [(fc_real, start_idx, nsamp, retune_call_idx)], rep).
        phc (2026-12-20, one-stream items only): read the PHC FIRST in every callback and either side of every retune, as the
        Airspy worker does, so the watermark solution can run transport test 2 and carry the second; rep gains 'transfers',
        'transfer_expected' and 'segx'.  Without it the session is the old one.
        Small buffers bound the in-flight samples (bufs*buflen/2 = 131k samples = 64 ms at 2.048 MS/s) that arrive AFTER a
        retune call but were taken BEFORE it; the settle window is counted from call_idx + that bound, in SAMPLES, never
        a fixed time (the glitch window differs by band and dongle).  Cancel is issued OFF the callback thread with a hard
        deadline (the rtldirect runaway lesson)."""
        import ctypes, threading
        from rtldirect import _lib, CB
        chunks = []; st = {"total": 0, "forced": False, "t0": float("inf"), "ncb": 0}
        log_n, log_t, log_s = [], [], []; segx = []
        inflight = bufs * buflen // 2; settle = int(settle_s * rate)
        def _cb(buf, blen, ctx):
            t = phc.now_ns() if phc is not None else None      # FIRST: the latest instant at which these samples existed
            chunks.append(ctypes.string_at(buf, int(blen))); st["total"] += int(blen) // 2
            if phc is not None: log_n.append(st["total"]); log_t.append(t); log_s.append(int(blen) // 2)
            sample0_update(st, time.time(), st["total"], rate)
        segs = []; done = threading.Event()
        need_total = sum(n for _, n, _ in plan) + len(plan) * (settle + inflight) + inflight
        deadline = time.time() + need_total / rate * timeout_factor + 5.0
        def _ctl():
            try:
                ncalls = 0        # in-stream set_center_freq calls, COUNTED AT THE CALL (Caleb): a retry or second tune is counted too
                for i, (fc, n, g) in enumerate(plan):
                    p0 = p1 = None; calls_before = ncalls
                    # what the worker DID, not the gain in force (Caleb, 2026-12-20): segment 0's write is the preamble's, below
                    wrote = bool(g is not None and self.set_gain is not None)
                    if i > 0:
                        call = st["total"]
                        if phc is not None: p0 = phc.now_ns()
                        _lib.rtlsdr_set_center_freq(r.dev, int(fc)); ncalls += 1
                        if wrote: self.set_gain(r, g)
                        if phc is not None: p1 = phc.now_ns()
                    else:
                        call = 0
                    call_after = st["total"] if i > 0 else 0
                    seg_gain = r.gain     # the gain IN FORCE for this segment (the sidecar used to log the last-set one)
                    start = call + inflight + settle
                    while st["total"] < start + n:
                        if time.time() > deadline: st["forced"] = True; return
                        time.sleep(0.005)
                    segs.append((float(_lib.rtlsdr_get_center_freq(r.dev)), start, n, call, seg_gain))
                    segx.append({"call_count_after": call_after, "phc_call_ns": p0, "phc_call_after_ns": p1, "settle_n": inflight + settle,
                                 "gain_written": wrote, "retune_calls": ncalls - calls_before})
            finally:
                done.set()
                for _ in range(100):
                    _lib.rtlsdr_cancel_async(r.dev); time.sleep(0.02)
                    if alive[0] is False: break
        alive = [True]
        th = threading.Thread(target=_ctl, daemon=True)
        _lib.rtlsdr_set_center_freq(r.dev, int(plan[0][0]))
        if plan[0][2] is not None and self.set_gain is not None: self.set_gain(r, plan[0][2])
        _lib.rtlsdr_reset_buffer(r.dev)
        cb = CB(_cb); th.start()
        st["t_read_async"] = time.time()
        _lib.rtlsdr_read_async(r.dev, cb, None, bufs, buflen)
        alive[0] = False; th.join(timeout=3.0)
        return b"".join(chunks), segs, {"forced_deadline": st["forced"], "total_samples": st["total"], "inflight_bound": inflight,
                                         "settle_samples": settle,
                                         "t_sample0": (st["t0"] if st["ncb"] else None), "n_callbacks": st["ncb"],
                                         "t_read_async": st.get("t_read_async"),
                                         "preamble_gain_written": bool(plan[0][2] is not None and self.set_gain is not None),
                                         **({"transfers": {"count_after": log_n, "phc_ns": log_t, "sample_count": log_s,
                                                           "dropped_samples": [0] * len(log_n)},
                                             "transfer_expected": buflen // 2, "segx": segx} if phc is not None else {})}

    def capture_seq(self, c):
        """One schedule cycle captured as ONE continuous session: segments share a sample count (R1)."""
        if c.get("stream") == "one":
            return self.capture_stream(c)
        from rtldirect import _lib
        cid = c["id"]; rate = float(c.get("rate_hz", 2.048e6)); d = int(c.get("direct", 0)); settle_s = float(c.get("settle_s", 0.3))
        tunes = c["tunes"]; gain = c.get("gain_db", 29.7)
        sess = {"session_id": f"{self.device}-{int(time.time()*1000)}", "rate_hz": rate, "t_start": time.time()}
        try:
            r = self.handles.get(d)
            if r is None: r = self.open_handle(d, rate, float(tunes[0]["fc_hz"]), gain)
            if self.fake:
                raise RuntimeError("capture_seq has no fake mode; use the selftest's synthetic path")
            raw, segs, rep = self._session(r, [(float(t["fc_hz"]), int(t.get("nsamp", 1 << 21)), (t.get("gain_db", gain) if d == 0 else None)) for t in tunes], rate, settle_s)
            out = []
            day = time.strftime("%Y%m%d", time.gmtime(sess["t_start"])); os.makedirs(os.path.join(self.spool, day), exist_ok=True)
            for i_seg, (t, (fc, start, n, call, seg_gain)) in enumerate(zip(tunes, segs)):
                seg = raw[2 * start: 2 * (start + n)]
                rec = {"id": f"{cid}:{t.get('label')}", "device": self.device, "serial": self.serial, "label": t.get("label"),
                       "item": c.get("item"), "cls": c.get("cls"), "keep": bool(c.get("keep", False)) or bool(t.get("keep")),
                       "fc_hz": fc, "fc_req_hz": float(t["fc_hz"]), "rate_hz": rate, "direct": d, "gain_db": seg_gain,
                       "gain_db_is": "NOMINAL step label (librtlsdr cached echo), not a measured gain", "xtal_hz": self.xtal_hz,
                       "session_id": sess["session_id"], "sample_index_since_session": start, "retune_call_index": call,
                       "retunes_before": i_seg,
                       "retune_shift_note": "MEASURED 2026-10-05 (BBG3): each set_center_freq in a session shifts the sample "
                                            "timeline by ~1.0 us, deterministic to ~+-5 ns -- a constant per retune, absorbed in an arm's bias",
                       "nsamp": len(seg) // 2, "adj_ppb": c.get("adj_ppb"), "phc_regime": c.get("phc_regime"), "pins": c.get("pins", read_pins()),
                       "bench_state_id": c.get("bench_state_id"), "host": socket.gethostname(), "worker_version": WORKER_VERSION,
                       "t_session_start": sess["t_start"], "session_rep": rep, "opens": self.opens,
                       # the FIRST SAMPLE's wall time from the callbacks (2026-10-08); t_session_start precedes it by the
                       # preamble (tune, gain, reset, read_async) -- 32-72 ms measured, ~805 ms with a device open -- and is kept for slot keys only
                       "t_sample0": rep.get("t_sample0")}
                if len(seg) // 2 < n:
                    rec["err"] = f"short segment {len(seg)//2}/{n}"; out.append(rec); continue
                x = (np.frombuffer(seg, dtype=np.uint8).astype(np.float32) - 127.5) / 127.5
                rec["adc_peak"] = float(np.abs(x).max()); rec["adc_rms"] = float(np.sqrt(np.mean(x * x)))
                stem = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime(sess['t_start']))}_{self.device}_{t.get('label')}".replace(" ", "_").replace("/", "_")
                rdir, rec["spool"] = raw_dir(self.spool, self.ram_spool, day, rec["keep"], len(seg))
                iq = os.path.join(rdir, stem + ".iq"); open(iq, "wb").write(seg)
                rec["iq"] = iq; rec["meta"] = os.path.join(self.spool, day, stem + ".json"); rec["format"] = "u8 IQ interleaved, (v-127.5)/127.5"
                json.dump(rec, open(rec["meta"], "w")); out.append(rec)
            self.captures += len(out)
            emit(ev="capture_seq", id=cid, ok=not rep["forced_deadline"] and all("iq" in o for o in out), segments=out, session=sess, rep=rep)
        except Exception as e:
            try:
                if self.handles.get(d) is not None: self.handles[d].close()
            except Exception: pass
            self.handles[d] = None; self.reopens += 1
            emit(ev="capture_seq", id=cid, ok=False, segments=[], session=sess, rep={"err": f"{type(e).__name__}: {e}"})

    def capture_stream(self, c):
        """capture_seq with "stream": "one" (2026-12-20, the lead; the contract agreed with Caleb for wms's u8 reader): the
        whole session as ONE u8 stream file, every segment record pointing at it by sample range, the PHC read in every
        callback and either side of every retune, and a layer-A sidecar in the Airspy worker's shape (rtl_stream_record), so
        the watermark solution can run the same four tests on an RTL as on an Airspy.  Opt-in per schedule item: every
        existing item (PN511 and its arm read per-segment .iq files) is untouched."""
        cid = c["id"]; rate = float(c.get("rate_hz", 2.048e6)); d = int(c.get("direct", 0)); settle_s = float(c.get("settle_s", 0.3))
        tunes = c["tunes"]; gain = c.get("gain_db", 29.7)
        sess = {"session_id": f"{self.device}-{int(time.time()*1000)}", "rate_hz": rate, "t_start": time.time()}
        unnamed = [i for i, t in enumerate(tunes) if not (t.get("role") or t.get("label"))]
        if unnamed:     # wms classes a segment by role.upper().startswith("Q"): an unnamed one would SILENTLY become an X (Caleb)
            emit(ev="capture_seq", id=cid, ok=False, segments=[], session=sess,
                 rep={"err": f"refused before capture: one-stream tunes {unnamed} carry neither role nor label (wms classes Q/X by role)"})
            return
        try:
            if self.fake: raise RuntimeError("capture_stream has no fake mode; the selftest drives rtl_stream_record")
            import airspy_stream as AS
            if self.phc is None: self.phc = AS.Phc(self.ptp)
            r = self.handles.get(d)
            if r is None: r = self.open_handle(d, rate, float(tunes[0]["fc_hz"]), gain)
            pins_before, adj_before = self.phc.pins(), self.phc.adj_ppb()
            raw, segs, rep = self._session(r, [(float(t["fc_hz"]), int(t.get("nsamp", 1 << 21)), (t.get("gain_db", gain) if d == 0 else None))
                                               for t in tunes], rate, settle_s, phc=self.phc)
            day = time.strftime("%Y%m%d", time.gmtime(sess["t_start"])); meta_dir = os.path.join(self.spool, day); os.makedirs(meta_dir, exist_ok=True)
            keep = bool(c.get("keep", False)) or any(bool(t.get("keep")) for t in tunes)
            stem = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime(sess['t_start']))}_{self.device}_{(c.get('item') or cid)}".replace("/", "_").replace(" ", "_").replace(":", "-")
            rdir, tag = raw_dir(self.spool, self.ram_spool, day, keep, len(raw))
            iq = os.path.join(rdir, stem + ".iq")
            with open(iq, "wb") as fh: fh.write(raw)
            rec = rtl_stream_record(raw, segs, rep, tunes, rate, d, {"path": self.phc.path, "clock_name": self.phc.clock_name(),
                                    "resolved_name": getattr(self.phc, "name", None), "pins_before": pins_before, "pins_after": self.phc.pins(),
                                    "adj_ppb_before": adj_before, "adj_ppb_after": self.phc.adj_ppb(), "adj_sign": "kernel freq: positive = PHC fast"})
            rec.update({"label": stem, "device": self.device, "receiver": {"serial": self.serial, "receiver_serial": str(self.serial)[:12],
                        "xtal_hz": self.xtal_hz}, "establish_id": c.get("bench_state_id"), "iq_name": os.path.basename(iq),
                        "iq_sha256": AS.sha256_file(iq), "iq": iq, "meta": os.path.join(meta_dir, stem + ".json"),
                        "item": c.get("item"), "cls": c.get("cls"), "keep": keep, "spool": tag, "session_id": sess["session_id"],
                        "host": socket.gethostname(), "worker_version": WORKER_VERSION, "worker_kind": "rtl", "adj_ppb_cmd": c.get("adj_ppb"),
                        "phc_regime": c.get("phc_regime"), "pins_cmd": c.get("pins"), "t_session_start": sess["t_start"], "opens": self.opens})
            with open(rec["meta"], "w") as fh: json.dump(rec, fh)
            out = stream_segment_records(rec, tunes, cid, self.device, self.serial, self.xtal_hz, c, sess, adj_before, pins_before)
            self.captures += len(out)
            emit(ev="capture_seq", id=cid, ok=(rec["transport"]["verdict"] == "PASS" and len(out) == len(tunes)), segments=out, session=sess,
                 rep={"forced_deadline": rec["forced_deadline"], "total_samples": rec["count"], "transport": rec["transport"],
                      "capture_id": rec["capture_id"], "meta": rec["meta"], "n_callbacks": len(rec["transfers"]["phc_ns"])})
        except Exception as e:
            try:
                if self.handles.get(d) is not None: self.handles[d].close()
            except Exception: pass
            self.handles[d] = None; self.reopens += 1
            emit(ev="capture_seq", id=cid, ok=False, segments=[], session=sess, rep={"err": f"{type(e).__name__}: {e}"})

    def run(self):
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            try: c = json.loads(line)
            except ValueError: emit(ev="fault", error="bad JSON command"); continue
            cmd = c.get("cmd")
            if cmd == "capture": self.capture(c)
            elif cmd == "capture_seq": self.capture_seq(c)
            elif cmd == "ping": emit(ev="pong", opens=self.opens, reopens=self.reopens, captures=self.captures, t=time.time())
            elif cmd == "close": break
            else: emit(ev="fault", error=f"unknown cmd {cmd}")
        for h in self.handles.values():
            if h is not None:
                try: h.close()
                except Exception: pass
        emit(ev="closed", opens=self.opens, reopens=self.reopens, captures=self.captures)


# ============================================================================== the AIRSPY worker (Caleb, 2026-12-18)
U8_FORMAT = "u8 IQ interleaved, (v-127.5)/127.5"


def u8_levels(raw, segs):
    """Per-segment ADC peak and rms on the (v-127.5)/127.5 scale, and the clip fraction: a code of 0 or 255 on either rail."""
    v = np.frombuffer(raw, dtype=np.uint8); out = []
    for g in segs:
        x = v[2 * g["start"]:2 * g["end"]]
        if x.size == 0: out.append({"i": g["i"], "peak": None}); continue
        f = (x.astype(np.float32) - 127.5) / 127.5
        out.append({"i": g["i"], "peak": float(np.abs(f).max()), "clip_frac": float(np.mean((x == 0) | (x == 255))),
                    "rms": float(np.sqrt(np.mean(f.astype(np.float64) ** 2)))})
    return out


def rtl_stream_record(raw, segs, rep, tunes, rate, direct, ptp):
    """The layer-A record of a one-stream RTL capture, in the Airspy worker's shape (airspy_stream.Stream.run), with the
    transport verdict (tests 1 and 2) from airspy_stream.transport_verdict.  PURE (no device), so the selftest drives it.
    segs: _session's [(fc_real, start, n, call, gain)]; rep: _session's report WITH 'transfers', 'transfer_expected', 'segx'.
    librtlsdr reports no dropped samples, so test 1 cannot see a lost transfer: the zeros are labelled as such, and a loss
    shows in test 2 (count against the PHC) and in the comb (wms tests 3-4)."""
    import uuid
    import airspy_stream as AS
    if any(not (t.get("role") or t.get("label")) for t in tunes):
        raise ValueError("one-stream tunes must each carry a role or a label (wms classes Q/X by role)")
    count = len(raw) // 2
    S = []
    for i, ((fc, start, n, call, g), x, t) in enumerate(zip(segs, rep["segx"], tunes)):
        S.append({"i": i, "role": t.get("role") or t.get("label"), "fc_hz": float(fc), "fc_req_hz": float(t["fc_hz"]), "gain_db": g,
                  "call_count": int(call), "call_count_after": int(x["call_count_after"]), "phc_call_ns": x["phc_call_ns"],
                  "phc_call_after_ns": x["phc_call_after_ns"], "settle_n": int(x["settle_n"]), "start": int(start), "end": int(start + n),
                  # True/False = the worker did / did not write a gain with this segment's retune (segment 0: the preamble's);
                  # None = not recorded (a session from before 2026-12-20-rtl-gain-written).  gain_db stays the gain IN FORCE.
                  "gain_written": x.get("gain_written"),
                  # in-stream set_center_freq calls the worker made before this segment's samples (segment 0 is tuned before the
                  # stream starts: 0); wms counts the RTL retune slip from it first (Caleb's retune_calls(), 2026-12-20)
                  "retune_calls": x.get("retune_calls")})
    rec = {"stream_version": f"rtl-{WORKER_VERSION}", "rate_hz": float(rate), "sample_type": "U8_IQ", "direct": int(direct),
           "settle_n": (S[-1]["settle_n"] if S else None), "transfer_expected": int(rep["transfer_expected"]), "segments": S,
           "count": count, "overrun": False, "forced_deadline": bool(rep.get("forced_deadline")), "streaming_at_stop": None,
           "control_err": (None if len(S) == len(tunes) else f"{len(S)} of {len(tunes)} segments completed"),
           "transfers": rep["transfers"], "dropped_samples_is": "not reported by librtlsdr (zeros); a lost transfer shows in test 2 and the comb",
           "ptp": ptp, "capture_id": uuid.uuid4().hex[:24], "iq_format": U8_FORMAT, "format": U8_FORMAT,
           "levels": u8_levels(raw, S), "plan": [{"fc_hz": float(t["fc_hz"]), "nsamp": int(t.get("nsamp", 0)), "label": t.get("label")} for t in tunes]}
    if any(g["end"] > count for g in S):
        rec["control_err"] = "; ".join(x for x in (rec["control_err"], f"a segment ends past the stream ({count} samples)") if x)
    rec["transport"] = AS.transport_verdict(rec)
    return rec


def stream_segment_records(rec, tunes, cid, device, serial, xtal_hz, c, sess, adj_before, pins_before):
    """bbgld's per-segment records for a one-stream RTL capture: every one points at the ONE stream file by sample range."""
    lv = {l["i"]: l for l in rec["levels"]}; out = []
    for g, t in zip(rec["segments"], tunes):
        l = lv.get(g["i"], {})
        out.append({"id": f"{cid}:{t.get('label')}", "device": device, "serial": serial, "label": t.get("label"),
                    "item": c.get("item"), "cls": c.get("cls"), "keep": rec.get("keep"), "fc_hz": g["fc_hz"], "fc_req_hz": g["fc_req_hz"],
                    "rate_hz": rec["rate_hz"], "direct": rec["direct"], "gain_db": g["gain_db"],
                    "gain_db_is": "NOMINAL step label (librtlsdr cached echo), not a measured gain", "xtal_hz": xtal_hz,
                    "session_id": sess["session_id"], "sample_index_since_session": g["start"], "nsamp": g["end"] - g["start"],
                    "retune_call_index": g["call_count"], "retunes_before": g["i"], "settle_n": g["settle_n"], "gain_written": g.get("gain_written"),
                    "retune_calls": g.get("retune_calls"),
                    "retune_shift_note": ("MEASURED: 2 samples lost per tuner-mode set_center_freq, a call to the same frequency included, "
                                         "a gain write adding none: BBG1 and NANO1 at 2.048 MS/s (2026-10-06, "
                                         "docs/measurements/2026-10-06-tuner-vs-direct-epoch-closure-bbg1.md), BBG0 at 2.4 MS/s "
                                         "(2026-12-20, captures A, B, C); direct-sampling retunes about 0 (BBG1, 2026-10-06)"),
                    "adc_peak": l.get("peak"), "adc_rms": l.get("rms"), "clip_frac": l.get("clip_frac"),
                    "adj_ppb": adj_before, "pins": pins_before, "iq": rec.get("iq"), "iq_shared": True, "format": rec["iq_format"],
                    "meta": rec.get("meta"), "capture_id": rec["capture_id"], "spool": rec.get("spool"), "transport": rec["transport"]["verdict"],
                    "worker_version": WORKER_VERSION})
    return out


def airspy_gains(g, default=(11, 8, 5)):
    """A tune's gains for an Airspy: {"lna","mixer","vga"}, "11,8,5", or None -> the default (the Mini's UHF point of
    2026-12-17, LNA 11 / mixer 8 / VGA 5).  An RTL-style single number is REFUSED: it names no Airspy stage."""
    if g is None: return dict(zip(("lna", "mixer", "vga"), default))
    if isinstance(g, dict): return {k: int(g[k]) for k in ("lna", "mixer", "vga")}
    if isinstance(g, str): return dict(zip(("lna", "mixer", "vga"), (int(v) for v in g.split(","))))
    raise ValueError(f"Airspy gains must be {{lna,mixer,vga}} or 'l,m,v', not {g!r}")


class AirspyWorker:
    """The same JSON protocol as Worker, over airspy_stream: ONE libairspy stream per capture_seq, retuned between
    segments on a control thread, every sample counted, the PHC read in every callback, and the transport verdict
    (tests 1 and 2) in the sidecar.  Every segment record points at the ONE stream file with its sample range
    (sample_index_since_session / nsamp): the watermark solution needs the whole stream, and slicing would double the RAM.
    So a capture is KEPT whole if any tune asks, and its raw is one retention entry.  --fake runs airspy_stream's FakeLib
    and FakePhc: no device, no /dev/ptp0."""
    def __init__(self, device, serial, spool, fake=False, who="bbgld", ram_spool=None, ptp="/dev/ptp0"):
        self.device, self.serial_arg, self.spool, self.fake, self.who = device, serial, spool, fake, who
        self.ram_spool, self.ptp = ram_spool, ptp
        self.opens = 0; self.reopens = 0; self.skips = 0; self.captures = 0; self.lib = None; self.phc = None; self.serial = None; self.info = {}
        self.t_locked = None

    def start(self):
        import airspy_stream as AS
        t_enum = time.time()
        try:
            if self.fake:
                self.phc = AS.FakePhc(); self.lib = AS.FakeLib(0x637862DC2E9C7DD7, phc=self.phc)
            else:
                self.lib = AS.load_lib(); self.phc = AS.Phc(self.ptp)
            self.serial, n = AS.resolve_serial(self.lib, self.serial_arg)
            st = AS.Stream(self.lib, self.serial, self.phc)
            try: self.info = st.open()
            finally: st.close()
            self.opens += 1
        except Exception as e:
            emit(ev="absent", error=f"{type(e).__name__}: {e}"); return False
        emit(ev="ready", serial=self.info.get("receiver_serial"), serial_full=self.info.get("serial"), index=None, xtal_hz=None,
             receiver=self.info, kind="airspy",
             lock_s=(round(self.t_locked - T_PROC, 2) if self.t_locked else None), enum_s=round(time.time() - t_enum, 2))
        return True

    def _run(self, c, tunes, cid):
        import airspy_stream as AS
        rate = float(c.get("rate_hz", 6e6)); settle_s = float(c.get("settle_s", 0.05))
        plan = [{"fc_hz": float(t["fc_hz"]), "secs": int(t.get("nsamp", 1 << 22)) / rate, "role": t.get("role") or t.get("label"),
                 **airspy_gains(t.get("gain_db", c.get("gain_db")))} for t in tunes]
        keep = bool(c.get("keep", False)) or any(bool(t.get("keep")) for t in tunes)
        sess = {"session_id": f"{self.device}-{int(time.time()*1000)}", "rate_hz": rate, "t_start": time.time()}
        day = time.strftime("%Y%m%d", time.gmtime(sess["t_start"])); meta_dir = os.path.join(self.spool, day)
        stem = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime(sess['t_start']))}_{self.device}_{(c.get('label') or c.get('item') or cid)}".replace("/", "_").replace(" ", "_").replace(":", "-")
        nbytes = int(sum(p["secs"] for p in plan) * rate * 4 * 1.3)
        rdir, tag = raw_dir_or_skip(self.spool, self.ram_spool, day, keep, nbytes, keep_sd_ok=bool(c.get("keep_sd_ok")))   # never a big raw to the card
        if tag == "ram-keep-demoted": keep = False                 # transient now: bbgld's RAM TTL removes it like any other
        rec = AS.capture(self.lib, self.serial, self.phc, plan, rdir, stem, rate=rate, settle_s=settle_s,
                         establish_id=c.get("bench_state_id"), device=self.device, meta_dir=meta_dir)
        self.opens += 1
        rec.update({"device": self.device, "serial": self.info.get("receiver_serial"), "item": c.get("item"), "cls": c.get("cls"),
                    "keep": keep, "spool": tag, "session_id": sess["session_id"], "host": socket.gethostname(),
                    "worker_version": WORKER_VERSION, "worker_kind": "airspy", "adj_ppb_cmd": c.get("adj_ppb"),
                    "phc_regime": c.get("phc_regime"), "pins_cmd": c.get("pins"), "t_session_start": sess["t_start"]})
        with open(rec["meta"], "w") as fh: json.dump(rec, fh)      # the layer-A sidecar, with bbgld's fields added
        lv = {l["i"]: l for l in rec["levels"]}; out = []
        for g, t in zip(rec["segments"], tunes):
            l = lv.get(g["i"], {})
            out.append({"id": f"{cid}:{t.get('label')}", "device": self.device, "serial": rec["serial"], "label": t.get("label"),
                        "item": c.get("item"), "cls": c.get("cls"), "keep": keep, "fc_hz": g["fc_hz"], "fc_req_hz": g["fc_hz"],
                        "fc_is": "REQUESTED (libairspy has no frequency readback)", "rate_hz": rate, "direct": 0,
                        "gain_db": None, "gains": {k: g[k] for k in ("lna", "mixer", "vga")},
                        "gain_db_is": "Airspy stages lna/mixer/vga (register values 0-15), not dB", "xtal_hz": None,
                        "session_id": sess["session_id"], "sample_index_since_session": g["start"], "nsamp": g["end"] - g["start"],
                        "retune_call_index": g["call_count"], "retunes_before": g["i"], "settle_n": g["settle_n"],
                        "retune_shift_note": "Airspy Mini: no retune shift (closure 0 +-5 ns, 2026-12-18); nothing applied",
                        "adc_peak": l.get("peak"), "adc_rms": l.get("rms"), "clip_frac": l.get("clip_frac"),
                        "adj_ppb": rec["ptp"].get("adj_ppb_before"), "pins": rec["ptp"].get("pins_before"),
                        "iq": rec["iq"], "iq_shared": True, "format": rec["iq_format"], "meta": rec["meta"], "capture_id": rec["capture_id"],
                        "spool": tag, "transport": rec["transport"]["verdict"], "worker_version": WORKER_VERSION})
        self.captures += len(out)
        rep = {"forced_deadline": rec["forced_deadline"], "total_samples": rec["count"], "transport": rec["transport"],
               "capture_id": rec["capture_id"], "meta": rec["meta"], "n_callbacks": len(rec["transfers"]["phc_ns"])}
        return out, sess, rep

    def capture_seq(self, c):
        cid = c["id"]
        try:
            out, sess, rep = self._run(c, c["tunes"], cid)
            emit(ev="capture_seq", id=cid, ok=(rep["transport"]["verdict"] == "PASS"), segments=out, session=sess, rep=rep)
        except SpoolSkip as e:                                   # no place for the raw: not a device fault, no reopen
            self.skips += 1
            emit(ev="capture_seq", id=cid, ok=False, segments=[], session={"t_start": time.time()}, rep={"err": str(e), "skipped": "spool"})
        except Exception as e:
            self.reopens += 1
            emit(ev="capture_seq", id=cid, ok=False, segments=[], session={"t_start": time.time()}, rep={"err": f"{type(e).__name__}: {e}"})

    def capture(self, c):
        cid = c["id"]
        try:
            out, sess, rep = self._run(dict(c, tunes=None), [dict(c, label=c.get("label") or "cap")], cid)
            rec = dict(out[0], rep=rep, t_start=sess["t_start"], t_end=time.time())
            emit(ev="capture", id=cid, ok=(rep["transport"]["verdict"] == "PASS"), iq=rec["iq"], meta=rec["meta"], rec=rec)
        except SpoolSkip as e:
            self.skips += 1
            emit(ev="capture", id=cid, ok=False, iq=None, meta=None, rec={"err": str(e), "skipped": "spool", "t_start": time.time(), "t_end": time.time()})
        except Exception as e:
            self.reopens += 1
            emit(ev="capture", id=cid, ok=False, iq=None, meta=None, rec={"err": f"{type(e).__name__}: {e}", "t_start": time.time(), "t_end": time.time()})

    def run(self):
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            try: c = json.loads(line)
            except ValueError: emit(ev="fault", error="bad JSON command"); continue
            cmd = c.get("cmd")
            if cmd == "capture": self.capture(c)
            elif cmd == "capture_seq": self.capture_seq(c)
            elif cmd == "ping": emit(ev="pong", opens=self.opens, reopens=self.reopens, captures=self.captures, t=time.time())
            elif cmd == "close": break
            else: emit(ev="fault", error=f"unknown cmd {cmd}")
        emit(ev="closed", opens=self.opens, reopens=self.reopens, captures=self.captures)


def registry_kind(device, path=os.path.join(TOOLS, "radios.json")):
    try:
        with open(path) as f: return json.load(f).get("devices", {}).get(device, {}).get("kind", "rtl")
    except Exception: return "rtl"


RAM_SPOOL_HEADROOM = 1.5     # a capture goes to the RAM spool only if the tmpfs has this many times its size free
RAM_SPOOL_MAX_MB = 256.0     # ... AND bbgld's OWN raw there stays under this (Caleb, 2026-11-07): /dev/shm is shared with
                             # other tools, and tmpfs pages can be swapped -- on a 2 GB host a big RAM spool goes to zram


def ram_spool_bytes(ram_spool):
    """bbgld's own raw bytes in the RAM spool (a glob of a few dozen files)."""
    n = 0
    for f in [p for e in (".iq", ".cs16") for p in glob.glob(os.path.join(ram_spool, "*", "*" + e))]:   # every raw format: .cs16 escaped this cap until 2026-12-20
        try: n += os.path.getsize(f)
        except OSError: pass
    return n


def raw_dir(spool, ram_spool, day, keep, nbytes, statvfs=os.statvfs, max_bytes=None, used=None):
    """Where a capture's RAW goes (2026-11-07, Bob: 4 GB Pis and a RAM spool; docs/design/sd-write-budget.md).  A KEPT
    capture goes to the SD spool beside its sidecar.  A transient one goes to the RAM spool (tmpfs), so the card never sees
    it -- the spool was 90-95 % of all SD writes and wrote ~1.4 MB/s at a 30 s pn511 cadence.  If the tmpfs lacks
    RAM_SPOOL_HEADROOM x the capture free, it falls back to the SD spool and SAYS so in the returned tag, rather than fail a
    capture or fill RAM, and also when bbgld's own RAM-spool bytes would exceed RAM_SPOOL_MAX_MB.  Sidecars always stay on the SD spool (they are the permanent operating-point record, ~2 kB each).
    Returns (directory, tag) with tag in {"sd-keep", "ram", "sd-fallback", "sd"}."""
    if keep or not ram_spool:
        return os.path.join(spool, day), ("sd-keep" if keep else "sd")
    d = os.path.join(ram_spool, day)
    try:
        os.makedirs(d, exist_ok=True)
        st = statvfs(ram_spool)
        cap = RAM_SPOOL_MAX_MB * 1e6 if max_bytes is None else max_bytes
        own = ram_spool_bytes(ram_spool) if used is None else used
        if st.f_bavail * st.f_frsize >= RAM_SPOOL_HEADROOM * nbytes and own + nbytes <= cap:
            return d, "ram"
    except OSError:
        pass
    return os.path.join(spool, day), "sd-fallback"


SD_FALLBACK_MAX_MB = 64.0    # a TRANSIENT capture larger than this never falls back to the SD card: it is SKIPPED, with the reason
                             # (the lead, 2026-12-20, MEASURED on MadHat): the 19:30Z Airspy R2 capture (1.38 GB, estimated 1.79)
                             # fell back when the RAM spool counted .cs16 for the first time with the restart's capture still in
                             # RAM; the card took 178 MB in 15 min, mmc_rescan hung > 240 s, journald was killed, and the host
                             # answered neither ssh nor ping for ~10 min.  The SD budget is 0.2 MB/s for ALL writers
                             # (docs/design/sd-write-budget.md), so a big raw on the card is a host fault, not a slower capture:
                             # losing one capture is the cheaper failure.  RTL captures (a few MB) keep the old fallback.


class SpoolSkip(RuntimeError):
    """A capture refused for want of a place to put its raw: NOT a device fault, so it never counts as a reopen (Hardy)."""


def raw_dir_or_skip(spool, ram_spool, day, keep, nbytes, keep_sd_ok=False, **kw):
    """raw_dir, except that a capture over SD_FALLBACK_MAX_MB never goes to the SD card by default (see SD_FALLBACK_MAX_MB).
    A TRANSIENT one that does not fit the RAM spool raises SpoolSkip.  A KEPT one (Hardy and Caleb: 12-18's MadHat stall was a
    kept 1.38 GB R2 raw streamed to the card) is DEMOTED to a transient RAM capture, tag "ram-keep-demoted", so the arms still
    get it and its raw is not kept; if RAM cannot take it either, SpoolSkip.  keep_sd_ok=True (a schedule item's explicit
    opt-in, for a deliberate one-off) restores the old SD keep."""
    big = nbytes > SD_FALLBACK_MAX_MB * 1e6
    if keep and big and not keep_sd_ok:
        rdir, tag = raw_dir(spool, ram_spool, day, False, nbytes, **kw)
        if tag == "ram": return rdir, "ram-keep-demoted"
        raise SpoolSkip(f"SKIPPED: a {nbytes / 1e6:.0f} MB KEPT capture is over SD_FALLBACK_MAX_MB {SD_FALLBACK_MAX_MB:.0f} (no keep_sd_ok) "
                        f"and does not fit the RAM spool either: never to the SD card")
    rdir, tag = raw_dir(spool, ram_spool, day, keep, nbytes, **kw)
    if tag == "sd-fallback" and big:
        raise SpoolSkip(f"SKIPPED: a {nbytes / 1e6:.0f} MB transient capture does not fit the RAM spool (cap {RAM_SPOOL_MAX_MB:.0f} MB, "
                           f"headroom x{RAM_SPOOL_HEADROOM}) and is over SD_FALLBACK_MAX_MB {SD_FALLBACK_MAX_MB:.0f}: never to the SD card")
    return rdir, tag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", required=True, help="registry name, e.g. rtl-BBG0")
    ap.add_argument("--serial", required=True)
    ap.add_argument("--spool", required=True)
    ap.add_argument("--ram-spool", default=None, help="tmpfs directory for TRANSIENT raw (kept raw and all sidecars stay in --spool)")
    ap.add_argument("--ram-spool-max-mb", type=float, default=None, help="cap on this host's bbgld raw in the RAM spool (bbgld policy ram_spool_max_mb)")
    ap.add_argument("--who", default="bbgld")
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--no-lock", action="store_true", help="selftest only: do not take the radiolock")
    ap.add_argument("--kind", default=None, help="rtl | airspy (default: the registry's kind for --device)")
    ap.add_argument("--ptp", default="/dev/ptp0", help="the PHC read in every callback (airspy; rtl for a one-stream item)")
    if "--selftest" in sys.argv:                       # BEFORE argparse/hardware: touches nothing
        _selftest(); return
    a = ap.parse_args()
    if a.ram_spool_max_mb is not None:
        global RAM_SPOOL_MAX_MB
        RAM_SPOOL_MAX_MB = float(a.ram_spool_max_mb)
    kind = a.kind or registry_kind(a.device)
    if kind == "airspy":
        w = AirspyWorker(a.device, a.serial, a.spool, fake=a.fake, who=a.who, ram_spool=a.ram_spool, ptp=a.ptp)
    else:
        w = Worker(a.device, a.serial, a.spool, fake=a.fake, who=a.who, ram_spool=a.ram_spool, ptp=a.ptp)
    if a.no_lock:
        if w.start(): w.run()
        return
    from radiolock import radio
    with radio(a.who, f"bbgld worker for {a.device}", device=a.device):
        w.t_locked = time.time()        # flock taken AND holder record written (radio() enters after both)
        if w.start(): w.run()


def _selftest():
    """sample0_update: callbacks every 32,768 samples at 2.048 MS/s with 1-9 ms of random delivery latency must recover
    sample 0 to within the SMALLEST latency; the 'samples delivered before' form would sit a whole buffer (16 ms) late."""
    import random
    rng = random.Random(4); rate = 2.048e6; B = 32768; T0 = 1_800_000_000.0
    st = {}; st_before = {}; total = 0; lat_min = 1.0
    for k in range(300):
        total += B; lat = rng.uniform(0.001, 0.009); lat_min = min(lat_min, lat)
        t_cb = T0 + total / rate + lat
        sample0_update(st, t_cb, total, rate); sample0_update(st_before, t_cb, total - B, rate)
    err = st["t0"] - T0; err_before = st_before["t0"] - T0
    # 1 us tolerance: a float64 Unix time near 1.8e9 s resolves only ~238 ns (memory ns-timing-arithmetic-traps)
    assert abs(err - lat_min) < 1e-6 and err < 0.0011, err
    assert abs(err_before - (lat_min + B / rate)) < 1e-6, err_before
    # OPEN BY SERIAL (2026-10-12): the list order moves under the worker; it must follow the serial, and refuse a device whose
    # read-back serial is not its own.  Fired on constructed cases: the index moves (followed), and the open lands on the
    # wrong device (refused).
    g = globals(); saved = (g["index_of_serial"], g["opened_serial"])
    class _R:
        def __init__(self, i, **k): self.i = i; self.xtal_hz = 28.8e6; self.closed = False
        def close(self): self.closed = True
    try:
        w = Worker("rtl-NANO1", "NANO1", "/tmp"); w.Rtl = _R; w.index = 0
        g["index_of_serial"] = lambda serial: (1, 2); g["opened_serial"] = lambda r: "NANO1"
        r = w.open_handle(0, 2.048e6, 584e6, 40.2); assert r.i == 1 and w.index == 1, (r.i, w.index)
        g["opened_serial"] = lambda r: "BBG2"
        try: w.open_handle(0, 2.048e6, 584e6, 40.2); raise AssertionError("opened the WRONG dongle and did not refuse")
        except RuntimeError as e: assert "refusing" in str(e), e
    finally:
        g["index_of_serial"], g["opened_serial"] = saved
    # RAM spool routing (2026-11-07): kept -> SD beside the sidecar; transient -> RAM; RAM short of headroom -> SD, tagged
    import tempfile
    class _St:
        def __init__(self, free): self.f_bavail, self.f_frsize = free, 1
    with tempfile.TemporaryDirectory() as td:
        sd, ram = os.path.join(td, "sd"), os.path.join(td, "ram")
        assert raw_dir(sd, ram, "20261107", True, 8_192_000, statvfs=lambda _p: _St(10**12)) == (os.path.join(sd, "20261107"), "sd-keep")
        assert raw_dir(sd, ram, "20261107", False, 8_192_000, statvfs=lambda _p: _St(10**12)) == (os.path.join(ram, "20261107"), "ram")
        assert raw_dir(sd, ram, "20261107", False, 8_192_000, statvfs=lambda _p: _St(10_000_000)) == (os.path.join(sd, "20261107"), "sd-fallback")
        assert raw_dir(sd, None, "20261107", False, 8_192_000) == (os.path.join(sd, "20261107"), "sd")
        # the byte cap: plenty of tmpfs free, but bbgld's own raw already at the cap -> SD, tagged
        assert raw_dir(sd, ram, "20261107", False, 8_192_000, statvfs=lambda _p: _St(10**12), max_bytes=256e6, used=250e6) == (os.path.join(sd, "20261107"), "sd-fallback")
        assert raw_dir(sd, ram, "20261107", False, 8_192_000, statvfs=lambda _p: _St(10**12), max_bytes=256e6, used=100e6)[1] == "ram"
        # NEVER A BIG RAW TO THE CARD (2026-12-20, MadHat's 19:30Z R2 capture): a transient 1.79 GB that does not fit RAISES; the same
        # size that fits goes to RAM; a small one still falls back (tagged); a KEPT big one is a deliberate SD write.  CONTROL: plain
        # raw_dir on the failing case returns the SD card, as it did live
        big = 1_790_000_000; kw_full = dict(statvfs=lambda _p: _St(10**12), max_bytes=2048e6, used=1_380_000_000)
        assert raw_dir(sd, ram, "20261220", False, big, **kw_full)[1] == "sd-fallback"
        try: raw_dir_or_skip(sd, ram, "20261220", False, big, **kw_full); raise AssertionError("a 1.79 GB transient went to the SD card")
        except SpoolSkip as e: assert "SKIPPED" in str(e) and "never to the SD card" in str(e), e
        assert raw_dir_or_skip(sd, ram, "20261220", False, big, statvfs=lambda _p: _St(10**12), max_bytes=4096e6, used=0)[1] == "ram"
        assert raw_dir_or_skip(sd, ram, "20261220", False, 8_192_000, statvfs=lambda _p: _St(10_000_000))[1] == "sd-fallback"
        # KEPT and big (Hardy, Caleb): never to the card by default; demoted to RAM when it fits, else skipped; keep_sd_ok opts in
        assert raw_dir_or_skip(sd, ram, "20261220", True, big, statvfs=lambda _p: _St(10**12), max_bytes=4096e6, used=0) == (os.path.join(ram, "20261220"), "ram-keep-demoted")
        try: raw_dir_or_skip(sd, ram, "20261220", True, big, **kw_full); raise AssertionError("a KEPT 1.79 GB capture went to the SD card")
        except SpoolSkip as e: assert "KEPT" in str(e), e
        assert raw_dir_or_skip(sd, ram, "20261220", True, big, keep_sd_ok=True, **kw_full)[1] == "sd-keep"
        assert raw_dir_or_skip(sd, ram, "20261220", True, 8_192_000, **kw_full)[1] == "sd-keep"          # a small keep is unchanged
    # the AIRSPY worker (2026-12-18), fake lib and PHC, through capture_seq: event shape as the RTL worker's, one shared stream
    # file, per-segment ranges, transport PASS; a bad gain spec refused; the registry names the kind
    evs = []; g = globals(); saved_emit = g["emit"]; g["emit"] = lambda **ev: evs.append(ev)
    try:
        with tempfile.TemporaryDirectory() as td:
            aw = AirspyWorker("airspy-2E9C7DD7", "2E9C7DD7", os.path.join(td, "sd"), fake=True, ram_spool=os.path.join(td, "ram"))
            assert aw.start() and evs[-1]["ev"] == "ready" and evs[-1]["serial"] == "2E9C7DD7", evs[-1]
            aw.capture_seq({"cmd": "capture_seq", "id": "cs:1", "item": "cs", "cls": "arm", "rate_hz": 6e6, "settle_s": 0.02,
                            "tunes": [{"label": "Q", "fc_hz": 30.048e6, "nsamp": 600000, "gain_db": "11,8,5"},
                                      {"label": "X", "fc_hz": 207e6, "nsamp": 300000, "gain_db": {"lna": 12, "mixer": 8, "vga": 5}},
                                      {"label": "Q2", "fc_hz": 30.048e6, "nsamp": 600000}]})
            e = evs[-1]; assert e["ev"] == "capture_seq" and e["ok"] and len(e["segments"]) == 3, e.get("rep")
            s0, s1, s2 = e["segments"]
            assert s0["iq"] == s1["iq"] == s2["iq"] and os.path.exists(s0["iq"]) and os.path.exists(s0["meta"])
            assert s1["sample_index_since_session"] > s0["sample_index_since_session"] + s0["nsamp"] and s1["gains"]["lna"] == 12
            assert s0["nsamp"] == 600000 and s1["transport"] == "PASS" and s0["spool"] == "ram" and s0["adc_peak"] is not None
            assert os.path.getsize(s0["iq"]) == 4 * e["rep"]["total_samples"]
            side = json.load(open(s0["meta"])); assert side["capture_id"] == s0["capture_id"] and side["blind_no_host_clock"]
            try: airspy_gains(29.7); raise AssertionError("an RTL dB figure was accepted as Airspy gains")
            except ValueError: pass
            aw.capture({"cmd": "capture", "id": "c:1", "fc_hz": 100e6, "rate_hz": 6e6, "nsamp": 300000, "label": "fm"})
            assert evs[-1]["ev"] == "capture" and evs[-1]["ok"] and evs[-1]["rec"]["nsamp"] == 300000, evs[-1].get("rec")
            # THE SKIP, end to end (2026-12-20): a capture_seq whose raw has no place is reported ok=False with "skipped", the
            # worker survives, and reopens does NOT move (Hardy: a run of honest skips must not read as a wedged radio)
            saved_rd = g["raw_dir_or_skip"]
            def _no_place(*_a, **_k): raise SpoolSkip("SKIPPED: test, no place for the raw: never to the SD card")
            g["raw_dir_or_skip"] = _no_place
            try:
                r0 = aw.reopens
                aw.capture_seq({"cmd": "capture_seq", "id": "cs:skip", "item": "cs", "cls": "arm", "rate_hz": 6e6, "settle_s": 0.02,
                                "tunes": [{"label": "Q", "fc_hz": 30.048e6, "nsamp": 600000}]})
                e = evs[-1]; assert e["ev"] == "capture_seq" and not e["ok"] and e["rep"].get("skipped") == "spool", e
                assert aw.reopens == r0 and aw.skips == 1, (aw.reopens, aw.skips)
            finally:
                g["raw_dir_or_skip"] = saved_rd
            aw.capture_seq({"cmd": "capture_seq", "id": "cs:2", "item": "cs", "cls": "arm", "rate_hz": 6e6, "settle_s": 0.02,
                            "tunes": [{"label": "Q", "fc_hz": 30.048e6, "nsamp": 600000}]})
            assert evs[-1]["ev"] == "capture_seq" and evs[-1]["ok"], evs[-1].get("rep")           # and the next slot captures
    finally:
        g["emit"] = saved_emit
    assert registry_kind("airspy-2E9C7DD7") == "airspy" and registry_kind("rtl-BBG0") == "rtl" and registry_kind("no-such") == "rtl"
    print("airspy worker: ready/capture_seq/capture through the protocol on a fake lib, one shared stream file, transport PASS; ")
    # ONE-STREAM RTL (2026-12-20): the layer-A record in the Airspy shape, its transport verdict FIRING on a transfer lost at a
    # retune (librtlsdr reports no drops, so test 2 is the only transport witness) and PASSING a compliant stream; the opt-in
    # routes only a "stream": "one" command; the RAM spool counts .cs16 as well as .iq.
    import random as _rnd
    rng = _rnd.Random(7); rate = 2.4e6; B = 32768; K = 240; T0n = 1_800_000_000 * 10 ** 9
    tunes = [{"label": "Q0", "fc_hz": 30.048e6, "nsamp": 1_200_000}, {"label": "X1", "fc_hz": 101.5e6, "nsamp": 2_400_000},
             {"label": "Q2", "fc_hz": 30.048e6, "nsamp": 1_200_000}]
    settle_n = 4 * 65536 // 2 + int(0.3 * rate)
    def _stream(lost_at=None, unrecorded=False):
        n_after, t_ns, sizes = [], [], []; extra = 0
        for k in range(K):
            if lost_at is not None and k == lost_at: extra += int(round(B / rate * 1e9))     # a transfer's time passes, no samples
            n_after.append((k + 1) * B); sizes.append(B)
            t_ns.append(T0n + int(round((k + 1) * B / rate * 1e9)) + extra + int(rng.uniform(1e6, 3e6)))
        segs, segx, pos = [], [], 0
        for i, t in enumerate(tunes):
            call = 0 if i == 0 else pos; start = call + settle_n; segs.append((t["fc_hz"], start, t["nsamp"], call, 19.7))
            segx.append({"call_count_after": call if i else 0, "phc_call_ns": None if i == 0 else T0n, "phc_call_after_ns": None if i == 0 else T0n,
                         "settle_n": settle_n, **({} if unrecorded else {"gain_written": i != 1, "retune_calls": (1 if i else 0)})}); pos = start + t["nsamp"]
        raw = bytearray(rng.randrange(100, 156) for _ in range(2 * K * B))
        q0 = segs[0][1]; raw[2 * q0:2 * q0 + 2000] = bytes([255]) * 2000          # a rail hit inside Q0: clip_frac must see it
        rep = {"forced_deadline": False, "transfers": {"count_after": n_after, "phc_ns": t_ns, "sample_count": sizes, "dropped_samples": [0] * K},
               "transfer_expected": B, "segx": segx}
        return rtl_stream_record(bytes(raw), segs, rep, tunes, rate, 0, {"path": "/dev/ptp0"})
    ok = _stream()
    assert ok["transport"]["verdict"] == "PASS", ok["transport"]
    assert ok["sample_type"] == "U8_IQ" and ok["format"] == U8_FORMAT and ok["count"] == K * B and len(ok["segments"]) == 3
    assert ok["levels"][0]["clip_frac"] > 0 and ok["levels"][1]["clip_frac"] == 0, ok["levels"]
    x1 = ok["segments"][1]; assert x1["start"] < x1["end"] <= ok["count"] and x1["fc_req_hz"] == 101.5e6 and x1["role"] == "X1"
    lost_k = (ok["segments"][1]["start"] - 4 * B) // B                               # a transfer lost just before X1's data
    bad = _stream(lost_at=lost_k)
    t2 = bad["transport"]["test2_count_vs_phc"]
    assert bad["transport"]["verdict"] == "FAIL" and abs(t2["worst_step_samples"] - B) < 0.1 * B, t2
    ok["iq"], ok["meta"], ok["keep"], ok["spool"] = "/x/s.iq", "/x/s.json", False, "ram"
    segrecs = stream_segment_records(ok, tunes, "cs:9", "rtl-NESDR1", "NESDR1", 28.8e6, {"item": "hd"}, {"session_id": "s"}, 24330.0, {})
    assert len(segrecs) == 3 and all(r["iq"] == "/x/s.iq" and r["iq_shared"] for r in segrecs)
    assert [r["sample_index_since_session"] for r in segrecs] == [g["start"] for g in ok["segments"]]
    assert [g["gain_written"] for g in ok["segments"]] == [True, False, True] == [r["gain_written"] for r in segrecs], ok["segments"]
    assert [g["retune_calls"] for g in ok["segments"]] == [0, 1, 1] == [r["retune_calls"] for r in segrecs], ok["segments"]
    # THE CONTRACT wms's retune-slip count reads from this writer (wms.rtl_retune_slip / retune_calls, Survey's note on 9130d12):
    # per capture 'direct' and 'sample_type', per segment 'call_count', 'phc_call_ns' and 'retune_calls'.  A rename here refuses
    # every u8 capture at once, so pin the names from the writer's side; renaming one must fail THIS test.
    assert ok["direct"] == 0 and ok["sample_type"] == "U8_IQ" and ok["rate_hz"] == rate, (ok["direct"], ok["sample_type"])
    for g_ in ok["segments"]:
        assert all(k in g_ for k in ("i", "start", "end", "call_count", "phc_call_ns", "retune_calls")), sorted(g_)
    assert ok["segments"][0]["call_count"] == 0 and ok["segments"][0]["phc_call_ns"] is None and all(
        g_["call_count"] > 0 and g_["phc_call_ns"] is not None for g_ in ok["segments"][1:]), ok["segments"]
    _un = _stream(unrecorded=True)["segments"]
    assert [g["gain_written"] for g in _un] == [None, None, None] == [g["retune_calls"] for g in _un]   # absent = unknown, never False / 0
    routed = []
    w = Worker("rtl-T", "T", "/nonexistent"); w.capture_stream = lambda c: routed.append(c["id"])
    w.capture_seq({"id": "one:1", "stream": "one", "tunes": tunes})
    assert routed == ["one:1"], routed
    evs2 = []; g["emit"] = lambda **ev: evs2.append(ev)                    # an unnamed tune: refused BEFORE any device or PHC
    try:
        Worker("rtl-T", "T", "/nonexistent").capture_stream({"id": "one:2", "tunes": [{"label": "Q0", "fc_hz": 30.048e6}, {"fc_hz": 101.5e6}]})
    finally:
        g["emit"] = saved_emit
    assert evs2 and not evs2[-1]["ok"] and "neither role nor label" in evs2[-1]["rep"]["err"] and "[1]" in evs2[-1]["rep"]["err"], evs2
    import tempfile as _tf
    with _tf.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "20261220"))
        open(os.path.join(td, "20261220", "a.iq"), "wb").write(b"x" * 100); open(os.path.join(td, "20261220", "b.cs16"), "wb").write(b"x" * 300)
        assert ram_spool_bytes(td) == 400, ram_spool_bytes(td)
    print(f"one-stream rtl: layer-A record in the Airspy shape, transport PASS on a compliant stream and FAIL on a transfer lost at a "
          f"retune ({t2['worst_step_samples']:.0f}-sample step, tol {t2['tol_samples']:.0f}); opt-in routes only stream=one; RAM spool counts .cs16")
    print(f"bbgld_radio selftest OK -- open follows the serial when the index moves, and refuses a wrong-serial device; sample 0 recovered to +{err*1e3:.2f} ms (the smallest latency); the 'before' form "
          f"would be +{err_before*1e3:.1f} ms; {st['ncb']} callbacks")


if __name__ == "__main__":
    main()
