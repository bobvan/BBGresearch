#!/usr/bin/env python3
"""wmcap -- one watermark, up to three receivers, captured around the same GPS second (Caleb, 2026-11-16).

WHAT IT IS FOR.  The calibration paper's sessions C and B (docs/papers/calibration/bench-plan-x310-weekend.md):
  C  the comb and pulse alone into the X310, an RTL-SDR and the RSPduo -- each receiver's sample rate error and tune
     error from the comb, the X310 both GNSS-locked and free-running, and watermark against hardware timestamps on the
     X310's own samples (FIGURE 4);
  B  the same chain with an antenna, on WWV after sunset (FIGURE 5, agreement against carrier SNR).

WHAT IT DOES.  It CAPTURES and RECORDS; it does not analyse.  For each repetition it picks a whole second T a few seconds
ahead, and every receiver captures a window containing T: the X310 by a hardware-timed start at T - pre (so its samples
carry hardware timestamps), the receivers without timestamps by wall clock, long enough to hold several pulse edges.  Raw
samples go to a tmpfs directory with one JSON sidecar per repetition that holds the whole operating point.  Analysis is
offline, from the raw, so every estimator can be re-run -- September's script (x3way.py) reduced in place, kept no raw, and
lived only on the host.

WHAT IT NEVER DOES (bbgld daemon mode; CLAUDE.md RULE 1/2, charter rules):
  * it never arms, releases or re-arms a pin, and has no option to.  It REFUSES to start unless SDP0 and SDP1 both read
    PEROUT, and reports the pin state at the start and the end;
  * it never retries a failed capture: the failure is recorded and the run moves on;
  * it never writes raw to anything but tmpfs (a Pi's SD budget is 0.2 MB/s).  When the directory reaches --cap-mb it
    WAITS for a puller on another host to drain it (tools/wmcap_pull.sh) and gives up after --drain-timeout-s;
  * --help, --selftest and --plan touch no hardware and take no lock.

LOCKS.  Every radio used, and the host's comb (read-only use), are held from the first capture to the last, not per
capture, so nothing else on the host can start between captures (the lead, 2026-11-15).

THE COMB INDICATOR printed per capture (lines found, on-grid minus mid-grid median) is a PRESENCE INDICATOR for the
operator, not the proof: the proof is the offline analysis plus the session's control capture (--control, comb cable off
at the splitter), which must read no comb.

usage: wmcap.py --rtl-serial BBGx --tunes 2.5e6,5e6,10e6,15e6 --reps 10 --x310-clock external,internal,external
       wmcap.py --plan ...      (print the schedule and the raw volume, touch nothing)
"""
import argparse, glob, hashlib, json, os, sys, time
import multiprocessing as mp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
COMB_HZ = 32000.0
OFFSET_HZ = 300e3            # every receiver tunes to the carrier + this, so the carrier and DC are apart (September's choice)


# ---------------------------------------------------------------- pure helpers (no hardware; the harness tests these)
def schedule(tunes, reps, clocks):
    """The run as a list of (block, clock, tune_hz, rep).  One block per X310 clock source, in the order given: a
    sequence such as external,internal,external brackets the free-running block with locked ones, so a drift during the
    session is not confounded with the clock source (the project's interleave rule)."""
    out = []
    for b, c in enumerate(clocks):
        for t in tunes:
            for r in range(reps):
                out.append((b, c, float(t), r))
    return out


def next_start_wait(now, last_T, period_s, lead_s):
    """Seconds to wait before choosing the next target second, so that repetitions are at least period_s apart
    (target to target).  0 when there is no period, no previous repetition, or the period has already passed."""
    if not period_s or last_T is None: return 0.0
    return max(0.0, (last_T + period_s) - lead_s - now)


def raw_mb(plan, a, have):
    """Raw megabytes per repetition, per receiver present."""
    mb = {}
    if "x310" in have: mb["x310"] = a.x310_rate * a.x310_span * 4 / 1e6            # int16 I,Q
    if "rtl" in have: mb["rtl"] = a.rtl_rate * a.free_secs * 2 / 1e6               # uint8 I,Q
    if "rsp" in have: mb["rsp"] = a.rsp_rate * a.free_secs * 4 / 1e6               # int16 I,Q
    return mb


PEAK_BYTES_PER_SAMPLE = {"rtl": 40.0, "rsp": 40.0, "x310": 40.0}
# MEASURED 2026-11-19 on MadHat (8 GB): a 100 s RSPduo capture (2.0e8 samples) reached 6.8 GB resident in its worker,
# 34 bytes per sample (complex64 buffer, the comb check's complex128 FFT, the float32 pair and its rounded copy, the
# int16 file image), ran the host out of memory, killed another agent's run and wedged the receiver.  40 is that with
# margin.  The workers run concurrently, so their peaks ADD.


def mem_available_bytes(path="/proc/meminfo"):
    for ln in open(path):
        if ln.startswith("MemAvailable:"): return int(ln.split()[1]) * 1024
    raise RuntimeError("no MemAvailable in " + path)


def mem_need_bytes(a, have):
    """Peak resident bytes of one repetition, all workers together."""
    n = {"x310": a.x310_rate * a.x310_span, "rtl": a.rtl_rate * a.free_secs, "rsp": a.rsp_rate * a.free_secs}
    return sum(n[r] * PEAK_BYTES_PER_SAMPLE[r] for r in have)


def mem_guard(a, have, available=None, fraction=0.5):
    """Refuse a plan whose captures would not fit in memory.  Returns (need, available) or raises SystemExit.
    Half of what is available NOW is the ceiling: the host runs other agents' work (bbgld, contobs)."""
    avail = mem_available_bytes() if available is None else available; need = mem_need_bytes(a, have)
    if need > fraction * avail:
        longest = fraction * avail / max(1.0, sum({"rtl": a.rtl_rate, "rsp": a.rsp_rate}.get(r, 0.0) * PEAK_BYTES_PER_SAMPLE[r] for r in have))
        raise SystemExit(f"wmcap: REFUSED -- one repetition needs about {need / 1e9:.1f} GB of memory at its peak and this host has {avail / 1e9:.1f} GB "
                         f"available; the ceiling is {fraction:.0%} of that.  With these receivers --free-secs must be under about {longest:.0f} s.  "
                         f"(2026-11-19: a 100 s RSPduo capture ran MadHat out of memory.)")
    return need, avail


def dir_mb(path):
    return sum(os.path.getsize(f) for f in glob.glob(os.path.join(path, "*")) if os.path.isfile(f)) / 1e6


def wait_for_room(path, cap_mb, need_mb, timeout_s, sleep=time.sleep, now=time.time, say=print):
    """Block until the directory can take `need_mb` under the cap.  Returns True, or False after timeout_s."""
    t0 = now(); told = False
    while dir_mb(path) + need_mb > cap_mb:
        if not told:
            say(f"  [waiting: {dir_mb(path):.0f} MB in {path}, cap {cap_mb:.0f} MB -- is the puller running?]"); told = True
        if now() - t0 > timeout_s: return False
        sleep(2.0)
    return True


def comb_indicator(x, rate, fc, comb_hz=COMB_HZ, nfft=1 << 20, search_hz=1500.0):
    """Presence indicator: comb lines at the ABSOLUTE odd harmonics of comb_hz (the lines a 50 % square wave has at HF),
    against the mid-grid positions, each as the MAX over the same +-search_hz window so the two are compared fairly, and
    summarised by MEDIANS so a few carriers cannot decide it.  Returns (n_lines_over_10dB, on_minus_mid_dB, n_positions).
    Indexed by absolute harmonic number, never from a fitted origin."""
    import numpy as np
    n = min(len(x), nfft)
    if n < 4096: return 0, float("nan"), 0
    P = np.abs(np.fft.fftshift(np.fft.fft(x[:n] * np.hanning(n)))) ** 2
    df = rate / n; h = max(1, int(search_hz / df))
    def peak(f_abs):
        k = int(round((f_abs - fc) / df)) + n // 2
        return float(P[k - h:k + h + 1].max()) if h < k < n - h - 1 else None
    lo, hi = fc - 0.42 * rate, fc + 0.42 * rate
    on, mid = [], []
    for nh in range(max(1, int(lo // comb_hz)), int(hi // comb_hz) + 1):
        if nh % 2 == 0: continue
        if abs(nh * comb_hz - fc) < 4 * search_hz: continue                       # keep clear of DC
        p, q = peak(nh * comb_hz), peak((nh + 1) * comb_hz)                       # the even position: empty at HF
        if p is not None and q is not None: on.append(p); mid.append(q)
    if len(on) < 5: return 0, float("nan"), len(on)
    on, mid = np.array(on), np.array(mid); m = np.median(mid)
    return int(np.sum(10 * np.log10(on / m) > 10.0)), float(10 * np.log10(np.median(on) / m)), len(on)


def level(x):
    """ADC peak and clip fraction at THIS tune (blind to a low-frequency overload: the session's DC clip check is separate)
    and RMS, on the receiver's own full scale of 1."""
    import numpy as np
    a = np.maximum(np.abs(x.real), np.abs(x.imag))
    return {"adc_peak": float(a.max()), "clip_frac": float(np.mean(a >= 0.999)), "rms": float(np.sqrt(np.mean(np.abs(x) ** 2)))}


def guard_pins(pins):
    """Daemon mode: both watermark pins must already be PEROUT ('2 x').  Returns None, or the refusal text."""
    bad = [p for p in ("SDP0", "SDP1") if str(pins.get(p, "")).split()[:1] != ["2"]]
    return None if not bad else (f"wmcap: refusing -- {', '.join(bad)} not PEROUT (pins {pins}); the watermark is not "
                                 "established, and this tool never arms a pin")


def x310_set_time(u, timespec, now=time.time, sleep=time.sleep):
    """Set the X310's time from its PPS input to the host's UTC second, and PROVE the second is right.

    Waits for a PPS edge (so the set cannot straddle one), sets the NEXT edge to int(now)+1, then requires the last PPS
    to be the CURRENT second exactly: 0 <= now - last_pps < 1.2 with a zero fraction.  A looser check (the first version
    allowed 2 s) passes a device set one second wrong, whose timestamps would then name the wrong second with nothing to
    flag it (the lead's review, 2026-11-16).  Returns the last-PPS second.  Raises RuntimeError."""
    last = u.get_time_last_pps().get_full_secs(); t_w = now() + 2.5
    while u.get_time_last_pps().get_full_secs() == last and now() < t_w: sleep(0.01)
    if u.get_time_last_pps().get_full_secs() == last: raise RuntimeError("no PPS edge on the X310's PPS input in 2.5 s")
    u.set_time_next_pps(timespec(float(int(now()) + 1))); sleep(1.6)
    for attempt in (0, 1):
        tl = u.get_time_last_pps(); d = now() - tl.get_full_secs()
        if abs(tl.get_frac_secs()) <= 1e-9 and 0.0 <= d < 1.2: return int(tl.get_full_secs())
        sleep(0.35)                                                              # one re-read, in case this read fell on a second boundary
    raise RuntimeError(f"X310 time is not the current second: last_pps {tl.get_full_secs()} + {tl.get_frac_secs()}, host now - last_pps = {d:+.3f} s")


def x310_pps_latch(u):
    """The X310's own evidence of its time: the device latches its counter at every PPS edge.  Returns
    {'full': second, 'frac_s': fraction} -- the fraction is ZERO while the counter is where the PPS put it, and reads the
    slip (100 ns per cycle of the 10 MHz reference) after the counter has moved against the reference.  MEASURED need
    (2026-11-16, run padG): the X310's time stepped 100 ns between two captures 7 s apart with ref_locked true; only the
    watermark showed it, because this was not being read.  Read after EVERY capture and recorded whether or not it is
    zero (the lead's instruction).  Never raises: a failed read is recorded as an error string."""
    try:
        tl = u.get_time_last_pps(); return {"full": int(tl.get_full_secs()), "frac_s": float(tl.get_frac_secs())}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def slip_verdict(latch, clock, tol_s=2e-9):
    """True/False = the PPS latch does / does not sit on a whole second, on the EXTERNAL clock only.  None when there is no
    fraction to judge, or on the INTERNAL clock: there the device time free-runs (about -1.29 ppm on this X310), so the
    latched fraction is microseconds from a whole second within seconds of the open -- correct arithmetic, and a false
    alarm on every capture (the lead's review, 2026-11-16).  The fraction is still recorded there: it is a direct measure
    of the free-running clock's accumulated error."""
    fr = (latch or {}).get("frac_s")
    if fr is None or clock != "external": return None
    return bool(min(fr, 1.0 - fr) > tol_s)


def x310_timed_capture(rx, md, rate, n, t_full, t_frac, bulk, now=time.time, sleep=time.sleep):
    """Receive n samples from a stream command ALREADY issued for (t_full, t_frac), into one array.

    The command is issued seconds ahead, and UHD's recv returns TIMEOUT if nothing arrives within its timeout, so the
    first recv must not be made early: this waits until 0.5 s before the start and gives the first call a timeout that
    covers what remains (the first version called recv at once with 3 s and would have timed out on every repetition --
    the lead's review, 2026-11-16).  Returns (buf complex64, status dict).  status['complete'] = every sample arrived with
    no driver error; status['lost_samples_ts'] = the gap total by the receiver's own timestamps."""
    import numpy as np
    start = t_full + t_frac
    while now() < start - 0.5: sleep(min(0.05, max(0.0, start - 0.5 - now())))
    buf = np.zeros(n, np.complex64); got = 0; errs = []; t0 = None; lost = 0.0; t_exp = None; first = True
    deadline = start + n / rate + 6.0
    while got < n and now() < deadline:
        k = rx.recv(buf[got:got + min(bulk, n - got)].reshape(1, -1), md, max(3.0, start - now() + 3.0) if first else 3.0); first = False
        ec = str(md.error_code).split(".")[-1].upper()
        if ec != "NONE": errs.append(ec); break
        if k <= 0: continue
        if md.has_time_spec:
            tf, tr = md.time_spec.get_full_secs(), md.time_spec.get_frac_secs()       # kept apart: a float64 epoch quantises at 238 ns
            if t0 is None: t0 = (int(tf), float(tr))
            if t_exp is not None: lost += ((tf - t_exp[0]) + (tr - t_exp[1])) * rate
            t_exp = (tf + int((tr + k / rate) // 1), (tr + k / rate) % 1.0)
        got += k
    return buf, {"received": got, "requested": n, "errors": errs, "lost_samples_ts": lost, "t0": t0,
                 "complete": bool(got >= n and not errs and t0 is not None)}


def open_with_warmup(open_fn, probe_fn, close_fn, sleep=time.sleep, say=None):
    """Open a receiver and PROVE it streams before the run depends on it; re-open ONCE if the first probe returns no data.

    MEASURED 2026-11-16 on MadHat: the first open of the RSPduo after it is plugged in loads its firmware, the device
    re-enumerates on USB (dmesg: disconnect, new device number), and the stream opened across that returns nothing (the
    first 18,000,000-sample capture: received 0, one timeout).  The second open works.  This is establishing the state the
    run depends on (RULE 2), done once at open; it is NOT a retry of a capture, and a capture that fails later is still
    recorded and never repeated.  Returns (device, n_opens).  Raises RuntimeError if the second probe also fails."""
    for attempt in (1, 2):
        dev = open_fn()
        if probe_fn(dev): return dev, attempt
        if say: say(f"probe after open #{attempt} returned no clean data")
        close_fn(dev); sleep(2.0)
    raise RuntimeError("receiver opened twice and streamed nothing clean either time")


# ---------------------------------------------------------------- receiver workers (one process each: UHD's recv holds the GIL)
def _save(out, stem, arr, dtype):
    import numpy as np
    path = os.path.join(out, stem + ".npy.part"); np.save(open(path, "wb"), arr.astype(dtype, copy=False))
    os.replace(path, os.path.join(out, stem + ".npy")); return stem + ".npy"


def _iq_int(x, scale, dtype):
    """complex64 -> interleaved integers at the receiver's native scale; returns (array, worst rounding error)."""
    import numpy as np
    q = np.empty((len(x), 2), np.float32); q[:, 0] = x.real * scale; q[:, 1] = x.imag * scale
    r = np.round(q); return r.astype(dtype), float(np.abs(q - r).max()) if len(x) else 0.0


def x310_worker(cin, cout, a):
    import numpy as np, uhd, x310cap
    X = None; clock = None
    while True:
        job = cin.get()
        if job is None: break
        try:
            if job["clock"] != clock or job.get("reopen"):                         # a fresh device per clock source, or after a failed capture
                if X is not None: X.close()
                X = x310cap.X310(addr=f"addr={a.addr}", rate=a.x310_rate, freq=job["fc"], gain_reduction=0.0,
                                 subdev_match=a.x310_subdev, antenna=a.x310_antenna, clock_source=job["clock"], time_source="external")
                clock = job["clock"]; u = X.u
                pps_second = x310_set_time(u, uhd.types.TimeSpec)
                cout.put({"ev": "open", "rx": "x310", "conditions": X.conditions(), "time_set_host_utc": time.time(), "last_pps_second": pps_second}); continue
            fcr = X.set_freq_checked(job["fc"]); n = int(round(X.rate * a.x310_span))
            t_full, t_frac = int(job["T"]) - 1, 1.0 - a.x310_pre                  # start at T - pre
            cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done); cmd.num_samps = n; cmd.stream_now = False
            cmd.time_spec = uhd.types.TimeSpec(t_full, t_frac); X.rx.issue_stream_cmd(cmd)
            buf, stt = x310_timed_capture(X.rx, uhd.types.RXMetadata(), X.rate, n, t_full, t_frac, a.bulk)
            t0 = stt["t0"]; clean = stt["complete"] and abs(stt["lost_samples_ts"]) < 0.5
            t0_is = ("GPS time: clock and time from the external reference" if job["clock"] == "external" else
                     "DEVICE time only: set from the PPS once at open, then free-running on the internal oscillator; NOT a GPS timestamp, "
                     "and the commanded start is not T - pre in GPS time; pps_latch.frac_s is this clock's accumulated error, not a slip")
            rec = {"rx": "x310", "clean": bool(clean), "received": stt["received"], "requested": n, "errors": stt["errors"],
                   "lost_samples_ts": stt["lost_samples_ts"], "t0_full_secs": t0[0] if t0 else None, "t0_frac_secs": t0[1] if t0 else None, "t0_is": t0_is,
                   "commanded_start": [t_full, t_frac], "fc_readback_hz": fcr, "tune": X.tune, "conditions": X.conditions()}
            rec["pps_latch"] = x310_pps_latch(X.u)
            rec["time_slipped"] = slip_verdict(rec["pps_latch"], job["clock"])               # recorded, never used to drop a capture
            if stt["complete"]:                                                     # complete but gapped is still evidence: keep it, marked
                if not clean: rec["gapped"] = True
                q, err = _iq_int(buf, 32767.0, np.int16)      # UHD scales sc16 to fc32 by 1/32767 (MEASURED 2026-11-16: 32768 left 0.041 LSB)
                rec.update(level(buf)); rec["comb_lines"], rec["comb_on_mid_db"], rec["comb_positions"] = comb_indicator(buf, X.rate, fcr)
                if err < 1e-3: rec.update(file=_save(job["out"], job["stem"] + "_x310", q, np.int16), format="int16 I,Q; fc32 = int16/32767", round_err=err)
                else: rec.update(file=_save(job["out"], job["stem"] + "_x310", buf, np.complex64), format="complex64 (int16 round trip not exact)", round_err=err)
            cout.put(rec)
        except Exception as e:
            cout.put({"rx": "x310", "clean": False, "exception": f"{type(e).__name__}: {e}"})
    if X is not None: X.close()


def rtl_worker(cin, cout, a):
    import numpy as np, rtldirect
    R = None
    while True:
        job = cin.get()
        if job is None: break
        try:
            if job.get("reopen") and R is not None: R.close(); R = None
            if R is None:
                R = rtldirect.Rtl(serial=a.rtl_serial, rate=a.rtl_rate, freq=job["fc"], direct=a.rtl_direct, gain=None)
                cout.put({"ev": "open", "rx": "rtl", "serial": R.serial, "rate_hz": float(R.rate), "direct": int(R.direct),
                          "xtal_hz": getattr(R, "xtal_hz", None), "freq_hz": float(R.freq)}); continue
            if abs(float(R.freq) - job["fc"]) > 1.0: R.retune(job["fc"])
            while time.time() < job["T"] - a.free_secs / 2 - 0.25: time.sleep(0.005)      # 0.25 s = capture()'s own settle discard
            t_pre = time.time(); x, rep = R.capture(int(float(R.rate) * a.free_secs), bufs=32, buflen=262144); t_post = time.time()
            rec = {"rx": "rtl", "clean": bool(x is not None and rep.get("clean")), "report": rep, "t_pre_host": t_pre, "t_post_host": t_post,
                   "serial": R.serial, "rate_hz": float(R.rate), "freq_hz": float(R.freq), "direct": int(R.direct), "xtal_hz": getattr(R, "xtal_hz", None)}
            if rec["clean"]:
                q = np.empty((len(x), 2), np.float32); q[:, 0] = x.real * 127.5 + 127.5; q[:, 1] = x.imag * 127.5 + 127.5   # back to the uint8 the device sent
                err = float(np.abs(q - np.round(q)).max()); rec.update(level(x))
                rec["comb_lines"], rec["comb_on_mid_db"], rec["comb_positions"] = comb_indicator(x, float(R.rate), float(R.freq))
                rec.update(file=_save(job["out"], job["stem"] + "_rtl", np.round(q), np.uint8), format="uint8 I,Q; iq = (u8 - 127.5)/127.5", round_err=err)
            cout.put(rec)
        except Exception as e:
            cout.put({"rx": "rtl", "clean": False, "exception": f"{type(e).__name__}: {e}"})
    if R is not None: R.close()


def rsp_worker(cin, cout, a):
    import numpy as np, rspcap
    R = None
    while True:
        job = cin.get()
        if job is None: break
        try:
            if job.get("reopen") and R is not None: R.close(); R = None
            if R is None:
                def _probe(dev):
                    x, rp = dev.capture(1 << 17); return bool(x is not None and rp.get("clean"))
                R, n_opens = open_with_warmup(lambda: rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=a.rsp_rate, freq=job["fc"], antenna=a.rsp_antenna,
                                                                 ifgr=a.rsp_ifgr, rfgr=a.rsp_rfgr, agc=False), _probe, lambda dev: dev.close())
                if abs(R.rate - a.rsp_rate) > 1.0:
                    raise RuntimeError(f"RSPduo rate: asked {a.rsp_rate}, hardware reports {R.rate} (a request can be changed silently)")
                cout.put({"ev": "open", "rx": "rsp", "conditions": R.conditions(), "opens_needed": n_opens}); continue
            fcr = R.set_freq_checked(job["fc"])
            while time.time() < job["T"] - a.free_secs / 2 - 0.1: time.sleep(0.005)
            t_pre = time.time(); x, rep = R.capture(int(R.rate * a.free_secs)); t_post = time.time()
            rec = {"rx": "rsp", "clean": bool(x is not None and rep.get("clean")), "report": rep, "t_pre_host": t_pre, "t_post_host": t_post,
                   "fc_readback_hz": fcr, "conditions": R.conditions()}
            if rec["clean"]:
                q, err = _iq_int(x, 32768.0, np.int16); rec.update(level(x))
                rec["comb_lines"], rec["comb_on_mid_db"], rec["comb_positions"] = comb_indicator(x, R.rate, fcr)
                if err < 1e-3: rec.update(file=_save(job["out"], job["stem"] + "_rsp", q, np.int16), format="int16 I,Q; cf32 = int16/32768", round_err=err)
                else: rec.update(file=_save(job["out"], job["stem"] + "_rsp", x, np.complex64), format="complex64 (int16 round trip not exact)", round_err=err)
            cout.put(rec)
        except Exception as e:
            cout.put({"rx": "rsp", "clean": False, "exception": f"{type(e).__name__}: {e}"})
    if R is not None: R.close()


WORKERS = {"x310": x310_worker, "rtl": rtl_worker, "rsp": rsp_worker}
LOCKDEV = {"x310": lambda a: "usrp", "rtl": lambda a: f"rtl-{a.rtl_serial}", "rsp": lambda a: "rspduo"}


def _jsonable(o):
    try:
        import numpy as np
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, np.ndarray): return o.tolist()
    except Exception: pass
    if isinstance(o, set): return sorted(o)
    return str(o)


def parse(argv=None):
    ap = argparse.ArgumentParser(description="one watermark, up to three receivers, around the same GPS second; captures and records only")
    ap.add_argument("--receivers", default="x310,rtl,rsp", help="comma list of x310, rtl, rsp")
    ap.add_argument("--optional", default="rsp", help="receivers whose failure to OPEN drops them from the run instead of stopping it")
    ap.add_argument("--tunes", default="2.5e6,5e6,10e6,15e6", help="CARRIER frequencies; every receiver tunes to carrier + 300 kHz")
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--x310-clock", default="external", help="X310 clock source per block, e.g. external,internal,external (time source stays external)")
    ap.add_argument("--addr", default="192.168.10.2"); ap.add_argument("--x310-subdev", default="Basic"); ap.add_argument("--x310-antenna", default="A")
    ap.add_argument("--x310-rate", type=float, default=6.25e6); ap.add_argument("--x310-span", type=float, default=0.12)
    ap.add_argument("--x310-pre", type=float, default=60e-6, help="the X310 starts this long before the second boundary")
    ap.add_argument("--bulk", type=int, default=1 << 20)
    ap.add_argument("--rtl-serial", default=None, help="REQUIRED with rtl: the dongle's serial (never an index); must not be one bbgld or contobs holds")
    ap.add_argument("--rtl-rate", type=float, default=2.048e6); ap.add_argument("--rtl-direct", type=int, default=2, help="direct-sampling branch: 2 = Q (verify per board)")
    ap.add_argument("--rsp-rate", type=float, default=2e6); ap.add_argument("--rsp-antenna", default="Tuner 1 50 ohm")
    ap.add_argument("--rsp-ifgr", type=float, default=47.0, help="RSPduo IF gain REDUCTION (larger = less gain); 40 read ADC peak 0.616 on the comb, over its 0.4 envelope"); ap.add_argument("--rsp-rfgr", type=float, default=0.0)
    ap.add_argument("--free-secs", type=float, default=9.0, help="capture length of the receivers without timestamps (several pulse edges)")
    ap.add_argument("--lead-s", type=float, default=7.0, help="how far ahead the target second is chosen")
    ap.add_argument("--out", default=None, help="tmpfs directory (default /dev/shm/wmcap/<run id>)")
    ap.add_argument("--cap-mb", type=float, default=1200.0); ap.add_argument("--drain-timeout-s", type=float, default=900.0)
    ap.add_argument("--period-s", type=float, default=0.0, help="at least this many seconds between repetitions, target second to target second (0 = as fast as "
                    "the captures allow, about 14 s with the free-running receivers). An overnight run needs it: 9 h at 14 s is 250 GB of raw")
    ap.add_argument("--max-reopens", type=int, default=3, help="re-opens of a receiver after a failed capture, per run; then it is dropped if optional or the run stops")
    ap.add_argument("--label", default="", help="free text recorded in every sidecar: wiring, antenna, splitter ports")
    ap.add_argument("--control", action="store_true", help="label the run COMB DISCONNECTED (cable off at the splitter): every capture must read no comb")
    ap.add_argument("--who", default="caleb-wmcap"); ap.add_argument("--plan", action="store_true", help="print the schedule and raw volume; touch nothing")
    a = ap.parse_args(argv)
    a.have = [r.strip() for r in a.receivers.split(",") if r.strip()]
    a.opt = [r.strip() for r in a.optional.split(",") if r.strip()]
    a.tune_list = [float(t) for t in a.tunes.split(",")]; a.clocks = [c.strip() for c in a.x310_clock.split(",")]
    if any(r not in WORKERS for r in a.have): ap.error("--receivers: x310, rtl, rsp only")
    if any(c not in ("external", "internal") for c in a.clocks): ap.error("--x310-clock: external or internal")
    if "rtl" in a.have and not a.rtl_serial: ap.error("--rtl-serial is required with rtl")
    if a.x310_rate > 12.5e6: ap.error("refusing an X310 rate above 12.5 MS/s on this host's NIC")
    if "x310" not in a.have and a.clocks != ["external"]: ap.error("--x310-clock needs the x310")
    if a.clocks[-1] != "external":
        ap.error("--x310-clock must END on external: the X310 keeps the last clock source it was given, and the next tool to use it "
                 "would run on the internal oscillator (leave the bench defined)")
    return a


def main(argv=None, env=None):
    a = parse(argv); env = env or {}
    plan = schedule(a.tune_list, a.reps, a.clocks); mb = raw_mb(plan, a, a.have); per = sum(mb.values())
    print(f"  wmcap: {len(plan)} repetitions = {len(a.clocks)} block(s) x {len(a.tune_list)} tune(s) x {a.reps}; receivers {a.have}")
    print(f"  raw per repetition: " + ", ".join(f"{k} {v:.0f} MB" for k, v in mb.items()) + f" = {per:.0f} MB; whole run {per * len(plan) / 1e3:.1f} GB; "
          f"about {len(plan) * max(a.period_s, a.lead_s + a.free_secs / 2 + 3) / 60:.0f} min")
    if a.plan:
        for b, c, t, r in plan[:: max(1, a.reps)]: print(f"    block {b} clock {c:8s} carrier {t / 1e6:7.3f} MHz, tune {(t + OFFSET_HZ) / 1e6:7.3f} MHz, {a.reps} reps")
        return 0
    need, avail = mem_guard(a, a.have, available=env.get("mem_available"))
    print(f"  memory: about {need / 1e9:.2f} GB at the peak of a repetition, {avail / 1e9:.1f} GB available")
    from rxdispersion import pin_state, bbgld_state, fs_type
    from radiolock import radio
    import contextlib
    pin_state = env.get("pin_state", pin_state); bbgld_state = env.get("bbgld_state", bbgld_state); radio = env.get("radio", radio)
    workers = env.get("workers", WORKERS); fs = env.get("fs_type", fs_type)
    pins = pin_state(); bad = guard_pins(pins)
    if bad: raise SystemExit(bad)
    run = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()); out = a.out or f"/dev/shm/wmcap/{run}"
    os.makedirs(out, exist_ok=True)
    if fs(out) != "tmpfs": raise SystemExit(f"wmcap: refusing -- {out} is on '{fs(out)}', not tmpfs (SD write budget)")
    sha = {f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest()[:16] for f in ("wmcap.py", "x310cap.py", "rtldirect.py", "rspcap.py") if os.path.exists(os.path.join(HERE, f))}
    st0 = bbgld_state()
    print(f"  pins at start: {pins}   bbgld: {st0}\n  out: {out}   {'*** CONTROL: comb DISCONNECTED ***' if a.control else ''}")
    head = {"run": run, "argv": sys.argv if argv is None else list(argv), "sha256_16": sha, "host": os.uname()[1], "pins_at_start": pins, "bbgld_at_start": st0,
            "label": a.label, "control": bool(a.control), "comb_hz": COMB_HZ, "offset_hz": OFFSET_HZ, "plan_reps": len(plan), "opens": {}}
    ctx = mp.get_context("fork"); n_ok = 0; n_bad = 0
    with contextlib.ExitStack() as locks:
        for r in a.have: locks.enter_context(radio(a.who, what="wmcap: watermark into three receivers", device=LOCKDEV[r](a)))
        locks.enter_context(radio(a.who, what="comb in use (read-only, daemon mode)", device="comb"))
        procs = {}
        for r in a.have:
            cin, cout = ctx.Queue(), ctx.Queue(); p = ctx.Process(target=workers[r], args=(cin, cout, a), daemon=True); p.start(); procs[r] = (p, cin, cout)
        try:
            clock = None; need_reopen = {}; reopens = {}; last_T = None; nap = env.get("sleep", time.sleep)
            for i, (b, c, carrier, rep) in enumerate(plan):
                reopened_now = {}
                fc = carrier + OFFSET_HZ
                opening = [r for r in list(procs) if (r not in head["opens"]) or (r == "x310" and c != clock)]
                for r in opening:                                                   # open (or re-open the X310 on a new clock source)
                    procs[r][1].put({"fc": fc, "clock": c, "open": True})
                for r in opening:
                    try: m = procs[r][2].get(timeout=40)
                    except Exception: m = {"exception": "no reply to open in 40 s"}
                    if m.get("ev") == "open": head["opens"].setdefault(r, []).append(m); print(f"  opened {r}: " + json.dumps(m, default=_jsonable)[:230])
                    elif r in a.opt:
                        print(f"  {r} failed to open and is optional -- running without it: {m.get('exception')}"); procs[r][1].put(None); procs.pop(r)
                    else: raise SystemExit(f"wmcap: {r} failed to open: {m.get('exception')}")
                clock = c
                json.dump(head, open(os.path.join(out, "run.json"), "w"), indent=1, default=_jsonable)
                if not wait_for_room(out, a.cap_mb, per, a.drain_timeout_s):
                    raise SystemExit(f"wmcap: {out} stayed above {a.cap_mb:.0f} MB for {a.drain_timeout_s:.0f} s -- stopping (nothing is deleted here)")
                for r in list(need_reopen):                                          # STATE ESTABLISHMENT between repetitions, never a retry of a capture
                    why = need_reopen.pop(r); reopens[r] = reopens.get(r, 0) + 1
                    if reopens[r] > a.max_reopens:
                        msg = f"{r} needed more than {a.max_reopens} re-opens in this run (last: {why})"
                        if r in a.opt and r in procs: print(f"  {msg}: optional, dropped"); procs[r][1].put(None); procs.pop(r); continue
                        raise SystemExit(f"wmcap: {msg} -- stopping; a stream that needs re-opening every repetition is a fault")
                    procs[r][1].put({"fc": fc, "clock": c, "reopen": True})
                    try: m = procs[r][2].get(timeout=60)
                    except Exception: m = {"exception": "no reply to re-open in 60 s"}
                    reopened_now[r] = {"why": why, "ok": m.get("ev") == "open", "n": reopens[r], "reply": m.get("exception")}
                    if m.get("ev") == "open": head["opens"].setdefault(r, []).append(dict(m, reopen_after=why))
                    print(f"  re-opened {r} (#{reopens[r]}) after: {why}  -> {'ok' if m.get('ev') == 'open' else m.get('exception')}")
                w = next_start_wait(time.time(), last_T, a.period_s, a.lead_s)
                while w > 0: nap(min(w, 5.0)); w = next_start_wait(time.time(), last_T, a.period_s, a.lead_s)     # the locks stay held
                T = float(int(time.time() + a.lead_s)); last_T = T; stem = f"b{b}_{c[:3]}_{carrier / 1e6:.3f}MHz_r{rep:03d}".replace(".", "p")
                for r in procs: procs[r][1].put({"fc": fc, "clock": c, "T": T, "out": out, "stem": stem})
                recs = {}
                for r in procs:
                    try: recs[r] = procs[r][2].get(timeout=a.lead_s + a.free_secs + 45)
                    except Exception: recs[r] = {"rx": r, "clean": False, "exception": "no reply"}
                stc = bbgld_state()
                side = {"run": run, "i": i, "block": b, "x310_clock": c, "carrier_hz": carrier, "fc_hz": fc, "rep": rep, "T_unix": T, "bbgld": stc,
                        "pins": pin_state(), "control": bool(a.control), "label": a.label, "rx": recs, "reopened_before": reopened_now}
                for r, v in recs.items():                                           # a failed capture stays failed; the receiver is re-opened before the NEXT one
                    if not v.get("clean") and not v.get("gapped") and r in procs:
                        need_reopen[r] = str(v.get("exception") or v.get("errors") or (v.get("report") or {}).get("rate_check") or "capture not clean")[:120]
                tmp = os.path.join(out, stem + ".json.part"); json.dump(side, open(tmp, "w"), indent=1, default=_jsonable); os.replace(tmp, os.path.join(out, stem + ".json"))
                allc = all(v.get("clean") for v in recs.values()); n_ok += allc; n_bad += (not allc)
                flag = "" if not stc or stc.get("exec_mode") in (None, "LOCKED") else f"  [bbgld {stc.get('exec_mode')}]"
                print(f"  {i + 1:4d}/{len(plan)} {c[:3]} {carrier / 1e6:7.3f} MHz r{rep:02d}  " + "  ".join(
                    (f"{r}: {v.get('comb_lines', '-')}/{v.get('comb_positions', '-')} lines {v.get('comb_on_mid_db', float('nan')):+5.1f} dB pk {v.get('adc_peak', float('nan')):.3f}"
                     if v.get("clean") else f"{r}: NOT CLEAN {str(v.get('exception') or v.get('errors') or v.get('report'))[:60]}") for r, v in recs.items()) + flag, flush=True)
        finally:
            for r, (p, cin, _) in procs.items(): cin.put(None)
            for r, (p, _, _) in procs.items(): p.join(8)
            end = pin_state(); st1 = bbgld_state()
            head.update(pins_at_end=end, bbgld_at_end=st1, reps_all_clean=int(n_ok), reps_not_clean=int(n_bad), finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            json.dump(head, open(os.path.join(out, "run.json"), "w"), indent=1, default=_jsonable)
            print(f"  pins at end:   {end}" + ("" if end == pins else "   <-- CHANGED during the run: results suspect") + f"   bbgld: {st1}")
    print(f"  done: {n_ok} repetitions clean on every receiver, {n_bad} not; raw in {out} (pull it off this host, then clear it)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
