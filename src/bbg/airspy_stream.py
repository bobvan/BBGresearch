#!/usr/bin/env python3
"""airspy_stream -- ONE continuous libairspy stream that retunes between segments, for bbgld's Airspy worker (Caleb, 2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md, "Capture path on TimeHat" and "Interfaces" (provenance layer A).

WHY libairspy DIRECTLY, never SoapySDR: SoapyAirspy 0.2.0 sets resetBuffer on every setFrequency and its next
acquireReadBuffer DRAINS every queued buffer with no OVERFLOW and no flag (Settings.cpp:258, Streaming.cpp:286-290, read
2026-12-18).  libairspy 1.0.10 itself reports a queue-full drop as transfer.dropped_samples (= dropped buffers x
sample_count, on the NEXT delivered transfer), and a failed or short USB transfer ENDS the stream (streaming = false; the
Debian build sets stop_requested instead), so airspy_is_streaming() going false is the end-of-stream test.

WHAT IT RECORDS, per libairspy transfer, from inside the callback: the PHC time read FIRST (int ns, before the copy), the
running count of samples WE copied, and libairspy's dropped_samples.  Nothing else touches the device from the callback:
retunes and gain writes run on a separate CONTROL thread, so a USB control transfer never stalls the copy.

SEGMENTS.  A plan is [{fc_hz, secs, lna, mixer, vga, role}].  Segment 0 is tuned before start_rx.  Segment i > 0 is tuned
when our count reaches the end of segment i-1; its usable samples start SETTLE samples after the count at the retune call:
old-tune samples can still arrive (libairspy's queue holds RAW_BUFFER_COUNT = 8 transfers, plus the one being filled), so
settle = (8 + 2) x transfer + settle_s x rate, counted in SAMPLES, never a fixed time.

TRANSPORT VERDICT (tests 1 and 2 of the watermark solution's four; 3 and 4 need the comb and the PPS):
  1. counts: every transfer the same size, sum(dropped_samples) == 0, streaming true at the stop, no ring overrun;
  2. count against PHC ELAPSED time: the step in the deficit floor (PHC elapsed x nominal rate - count; latency only ADDS,
     so the floor is the loss floor) between adjacent segments must stay under max(STEP_TOL_MIN, 8 x floor noise) samples.  Any
     lost transfer fails it.  Smaller losses (the 8,192-sample kind, origin open) are left to tests 3 and 4, which resolve
     them; a read-latency step of ~3,400 samples was seen mid-segment with NO loss (2026-12-17/18), so a tighter tolerance
     here would fail clean captures.
Both tests' numbers are recorded, not just the verdict (a gate is DATA).

BLIND RULE (TimeHat cold start, 2026-12-17): no host clock is read or stored -- the PHC is the only time source here.

    python3 airspy_stream.py --selftest                 # fake libairspy; touches no hardware
    python3 airspy_stream.py --serial 0x637862DC2E9C7DD7 --device airspy-2E9C7DD7 --rate 6e6 \\
        --plan "30.048e6:1.5:11,8,5:Q;207e6:1:11,8,5:X;30.048e6:1.5:11,8,5:Q" --out /dev/shm/air --label L --ptp /dev/ptp0
(--help touches no hardware; the radio is opened only under its radiolock)
"""
import argparse, ctypes, ctypes.util, hashlib, json, os, sys, threading, time, uuid
import numpy as np

STREAM_VERSION = "2026-12-18-libairspy-direct"
RAW_BUFFER_COUNT = 8                 # libairspy 1.0.10 airspy.c:45
SETTLE_TRANSFERS = RAW_BUFFER_COUNT + 2
STEP_TOL_MIN = 1000                  # test 2: the design's ~1,000 samples (the floor for the tolerance)
STEP_TOL_FLOOR_K = 8                 # ... or 8x the measured within-segment floor noise, whichever is larger
STEP_TOL_LEGACY = 32768              # the first build's constant (half a transfer): it PASSED a consistent 8,200-sample step
                                     # at every retune on MadHat's R2 at 10 MS/s (2026-12-18) where the floor noise was 20-30
SAMPLE_INT16_IQ = 2                  # enum airspy_sample_type


# ---------------------------------------------------------------------------------------------------------------- PHC
REFUSED_CLOCKS = ("gem-ptp-timer",)     # the Pi 5's own MAC PHC: reads that look fine and mean nothing (the lead, 2026-12-18)


def resolve_ptp(spec, sysfs="/sys/class/ptp", dev="/dev"):
    """A PHC by CLOCK NAME or by path.  A /dev/ptpN number is a POSITION: on TimeHat ptp0 is the i226 and ptp1 the Pi's
    gem-ptp-timer today, and a PCI rescan can swap them (LonSky, 12-05).  So a name ("54494d45006b") is matched against
    every /sys/class/ptp/*/clock_name and must match exactly one; a path is accepted but its name is read back; and a
    clock in REFUSED_CLOCKS is refused either way.  -> (path, clock_name)."""
    names = {}
    for d in sorted(os.listdir(sysfs)):
        try: names[d] = open(os.path.join(sysfs, d, "clock_name")).read().strip()
        except OSError: names[d] = None
    if spec.startswith("/") or spec.startswith("ptp"):
        base = os.path.basename(spec)
        if base not in names: raise RuntimeError(f"{spec}: no such PHC in {sysfs} ({sorted(names)})")
        name = names[base]
    else:
        hits = [d for d, n in names.items() if n == spec]
        if len(hits) != 1: raise RuntimeError(f"clock_name {spec!r}: {len(hits)} PHCs match in {sysfs} ({names}) -- refusing")
        base, name = hits[0], spec
    if name in REFUSED_CLOCKS: raise RuntimeError(f"{base} is {name!r}: not a reference PHC, refusing")
    return os.path.join(dev, base), name


class Phc:
    """A PHC as a POSIX clock, resolved by resolve_ptp (a clock name or a path; the Pi's own PHC refused).  now_ns() is
    clock_gettime_ns on its dynamic clock id: an int, never a float epoch."""
    def __init__(self, spec="/dev/ptp0", sysfs="/sys/class/ptp", dev="/dev"):
        self.path, self.name = resolve_ptp(spec, sysfs, dev)
        self.fd = os.open(self.path, os.O_RDONLY); self.clk = ((~self.fd) << 3) | 3
        self.sys = os.path.join(sysfs, os.path.basename(self.path))

    def now_ns(self):
        return time.clock_gettime_ns(self.clk)

    def clock_name(self):
        try: return open(self.sys + "/clock_name").read().strip()
        except OSError: return None

    def pins(self):
        d = os.path.join(self.sys, "pins")
        try: return {p: open(os.path.join(d, p)).read().strip() for p in sorted(os.listdir(d))}
        except OSError: return None

    def adj_ppb(self):
        """The PHC's applied frequency adjustment, read with clock_adjtime(modes=0); None if refused.  Sign: as the kernel
        reports it (scaled ppm, positive = the clock runs FAST), converted to ppb."""
        class Timex(ctypes.Structure):
            _fields_ = [("modes", ctypes.c_uint), ("offset", ctypes.c_long), ("freq", ctypes.c_long), ("maxerror", ctypes.c_long),
                        ("esterror", ctypes.c_long), ("status", ctypes.c_int), ("constant", ctypes.c_long),
                        ("precision", ctypes.c_long), ("tolerance", ctypes.c_long), ("time_sec", ctypes.c_long),
                        ("time_usec", ctypes.c_long), ("tick", ctypes.c_long), ("ppsfreq", ctypes.c_long), ("jitter", ctypes.c_long),
                        ("shift", ctypes.c_int), ("stabil", ctypes.c_long), ("jitcnt", ctypes.c_long), ("calcnt", ctypes.c_long),
                        ("errcnt", ctypes.c_long), ("stbcnt", ctypes.c_long), ("tai", ctypes.c_int), ("pad", ctypes.c_int * 11)]
        try:
            libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True); tx = Timex(); tx.modes = 0
            if libc.clock_adjtime(ctypes.c_int(self.clk), ctypes.byref(tx)) < 0: return None
            return tx.freq / 65.536          # scaled ppm (16-bit fraction) -> ppb
        except Exception:
            return None


# ----------------------------------------------------------------------------------------------------------- libairspy
class Transfer(ctypes.Structure):
    _fields_ = [("device", ctypes.c_void_p), ("ctx", ctypes.c_void_p), ("samples", ctypes.c_void_p),
                ("sample_count", ctypes.c_int), ("dropped_samples", ctypes.c_uint64), ("sample_type", ctypes.c_int)]


class PartSerial(ctypes.Structure):
    _fields_ = [("part_id", ctypes.c_uint32 * 2), ("serial_no", ctypes.c_uint32 * 4)]


class LibVersion(ctypes.Structure):
    _fields_ = [("major", ctypes.c_uint32), ("minor", ctypes.c_uint32), ("revision", ctypes.c_uint32)]


CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(Transfer))


def load_lib():
    name = ctypes.util.find_library("airspy") or "libairspy.so.0"
    L = ctypes.CDLL(name)
    P = ctypes.c_void_p
    sig = {"airspy_open_sn": ([ctypes.POINTER(P), ctypes.c_uint64], ctypes.c_int), "airspy_close": ([P], ctypes.c_int),
           "airspy_set_sample_type": ([P, ctypes.c_int], ctypes.c_int), "airspy_set_samplerate": ([P, ctypes.c_uint32], ctypes.c_int),
           "airspy_get_samplerates": ([P, ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint32], ctypes.c_int),
           "airspy_set_packing": ([P, ctypes.c_uint8], ctypes.c_int), "airspy_set_rf_bias": ([P, ctypes.c_uint8], ctypes.c_int),
           "airspy_set_lna_agc": ([P, ctypes.c_uint8], ctypes.c_int), "airspy_set_mixer_agc": ([P, ctypes.c_uint8], ctypes.c_int),
           "airspy_set_lna_gain": ([P, ctypes.c_uint8], ctypes.c_int), "airspy_set_mixer_gain": ([P, ctypes.c_uint8], ctypes.c_int),
           "airspy_set_vga_gain": ([P, ctypes.c_uint8], ctypes.c_int), "airspy_set_freq": ([P, ctypes.c_uint32], ctypes.c_int),
           "airspy_start_rx": ([P, CB, P], ctypes.c_int), "airspy_stop_rx": ([P], ctypes.c_int),
           "airspy_is_streaming": ([P], ctypes.c_int),
           "airspy_version_string_read": ([P, ctypes.c_char_p, ctypes.c_uint8], ctypes.c_int),
           "airspy_board_partid_serialno_read": ([P, ctypes.POINTER(PartSerial)], ctypes.c_int),
           "airspy_board_id_read": ([P, ctypes.POINTER(ctypes.c_uint8)], ctypes.c_int),
           "airspy_lib_version": ([ctypes.POINTER(LibVersion)], None),
           "airspy_list_devices": ([ctypes.POINTER(ctypes.c_uint64), ctypes.c_int], ctypes.c_int)}
    for k, (a, r) in sig.items():
        f = getattr(L, k); f.argtypes = a; f.restype = r
    L.lib_file = name
    return L


def resolve_serial(lib, name_or_serial):
    """The 64-bit serial from a registry name's suffix ("airspy-2E9C7DD7" or "2E9C7DD7": the LOW 32 bits, the radiolock
    name) or a full "0x637862DC2E9C7DD7".  Lists the bus and matches the suffix; refuses an absent or AMBIGUOUS match
    (the Mini and R2 share USB ids, so a suffix must name exactly one device).  -> (serial, n_on_bus)."""
    s = str(name_or_serial).split("-")[-1]
    if s.lower().startswith("0x") or len(s) > 8: return int(s, 16), None
    n = lib.airspy_list_devices(None, 0)
    if n <= 0: raise RuntimeError(f"no Airspy on the bus (airspy_list_devices {n})")
    arr = (ctypes.c_uint64 * n)(); lib.airspy_list_devices(arr, n)
    hits = [int(v) for v in arr if (int(v) & 0xFFFFFFFF) == int(s, 16)]
    if len(hits) != 1: raise RuntimeError(f"serial suffix {s}: {len(hits)} of {n} Airspys match -- refusing")
    return hits[0], n


def _ok(rc, what):
    if rc != 0: raise RuntimeError(f"{what} failed: libairspy error {rc}")


# ------------------------------------------------------------------------------------------------------------- stream
class Stream:
    """One Airspy, opened by serial and read back, streaming INT16_IQ into a pre-faulted RAM ring."""
    def __init__(self, lib, serial, phc):
        self.L, self.serial, self.phc = lib, int(serial), phc
        self.dev = ctypes.c_void_p(); self.info = {}

    def open(self):
        _ok(self.L.airspy_open_sn(ctypes.byref(self.dev), ctypes.c_uint64(self.serial)), "airspy_open_sn")
        ps = PartSerial(); _ok(self.L.airspy_board_partid_serialno_read(self.dev, ctypes.byref(ps)), "partid_serialno_read")
        got = (ps.serial_no[2] << 32) | ps.serial_no[3]
        if got != self.serial:
            self.close(); raise RuntimeError(f"opened serial {got:#018x}, not {self.serial:#018x} -- refusing")
        vs = ctypes.create_string_buffer(255); self.L.airspy_version_string_read(self.dev, vs, 255)
        lv = LibVersion(); self.L.airspy_lib_version(ctypes.byref(lv))
        bid = ctypes.c_uint8(255); self.L.airspy_board_id_read(self.dev, ctypes.byref(bid))
        n = (ctypes.c_uint32 * 1)(); self.L.airspy_get_samplerates(self.dev, n, 0)
        rates = (ctypes.c_uint32 * int(n[0]))(); self.L.airspy_get_samplerates(self.dev, rates, int(n[0]))
        # receiver_serial: the radiolock suffix (low 32 bits, 8 hex), which fits the 12-byte 1313 MARK field; the full serial
        # (16 hex) does not, and the wire REFUSES an over-length id rather than truncate it (rtcm1313.mark_encode)
        self.info = {"serial": f"{got:#018x}", "receiver_serial": f"{got & 0xFFFFFFFF:08X}", "part_id": [int(ps.part_id[0]), int(ps.part_id[1])], "board_id": int(bid.value),
                     "firmware": vs.value.decode(errors="replace"), "lib_version": f"{lv.major}.{lv.minor}.{lv.revision}",
                     "lib_file": getattr(self.L, "lib_file", None), "samplerates_hz": [int(r) for r in rates]}
        return self.info

    def configure(self, rate):
        if int(rate) not in self.info.get("samplerates_hz", [int(rate)]):
            raise RuntimeError(f"rate {rate} not in this device's list {self.info.get('samplerates_hz')}")
        _ok(self.L.airspy_set_sample_type(self.dev, SAMPLE_INT16_IQ), "set_sample_type")
        _ok(self.L.airspy_set_samplerate(self.dev, int(rate)), "set_samplerate")
        _ok(self.L.airspy_set_packing(self.dev, 0), "set_packing")
        _ok(self.L.airspy_set_rf_bias(self.dev, 0), "set_rf_bias")
        _ok(self.L.airspy_set_lna_agc(self.dev, 0), "set_lna_agc"); _ok(self.L.airspy_set_mixer_agc(self.dev, 0), "set_mixer_agc")
        self.rate = float(rate)

    def tune(self, seg):
        _ok(self.L.airspy_set_lna_gain(self.dev, int(seg["lna"])), "set_lna_gain")
        _ok(self.L.airspy_set_mixer_gain(self.dev, int(seg["mixer"])), "set_mixer_gain")
        _ok(self.L.airspy_set_vga_gain(self.dev, int(seg["vga"])), "set_vga_gain")
        _ok(self.L.airspy_set_freq(self.dev, int(round(seg["fc_hz"]))), "set_freq")

    def close(self):
        if self.dev:
            try: self.L.airspy_close(self.dev)
            except Exception: pass
            self.dev = ctypes.c_void_p()

    def run(self, plan, ring_path, settle_s=0.05, transfer=65536, deadline_factor=3.0, block_cb_s=None):
        """Stream the plan into ring_path (a tmpfs file, int16 IQ interleaved).  -> (rec dict, ring memmap).
        block_cb_s: SELFTEST/HARDWARE-TEST hook -- one callback sleeps this long, so libairspy's queue overflows and the
        drop path must FIRE (dropped_samples > 0, verdict FAIL)."""
        rate = self.rate; settle_n = SETTLE_TRANSFERS * transfer + int(settle_s * rate)
        keep = [int(round(s["secs"] * rate)) for s in plan]
        cap = sum(keep) + len(plan) * (settle_n + 2 * transfer) + 4 * transfer
        ring = np.memmap(ring_path, dtype=np.int16, mode="w+", shape=(2 * cap,))
        ring[:] = 0                                            # pre-fault every page BEFORE streaming
        st = {"count": 0, "stop": False, "overrun": False, "blocked": False}
        log_n, log_t, log_d, log_s = [], [], [], []
        phc = self.phc

        def _cb(tp):
            t = phc.now_ns()                                   # FIRST: the latest instant at which these samples existed
            tr = tp.contents; n = int(tr.sample_count); pos = st["count"]
            if block_cb_s and not st["blocked"] and pos > 4 * transfer:
                st["blocked"] = True; time.sleep(block_cb_s)
            if pos + n > cap:
                st["overrun"] = True; return 1
            src = np.ctypeslib.as_array(ctypes.cast(tr.samples, ctypes.POINTER(ctypes.c_int16)), shape=(2 * n,))
            ring[2 * pos:2 * (pos + n)] = src
            st["count"] = pos + n
            log_n.append(pos + n); log_t.append(t); log_d.append(int(tr.dropped_samples)); log_s.append(n)
            return 1 if st["stop"] else 0

        cb = CB(_cb); segs = []; ctl = {"forced": False, "streaming_at_stop": None, "err": None}
        total_need = cap; t_dead = time.monotonic() + total_need / rate * deadline_factor + 10.0   # MONOTONIC: deadline only, never stored

        def _wait(target):
            while st["count"] < target:
                if time.monotonic() > t_dead or st["overrun"]: ctl["forced"] = True; return False
                if not self.L.airspy_is_streaming(self.dev): ctl["err"] = "stream ended (airspy_is_streaming false)"; return False
                time.sleep(0.002)
            return True

        def _control():
            try:
                for i, seg in enumerate(plan):
                    if i == 0:
                        c0 = c1 = 0; p0 = p1 = None
                    else:
                        if not _wait(segs[-1]["end"]): return
                        c0 = st["count"]; p0 = phc.now_ns(); self.tune(seg); p1 = phc.now_ns(); c1 = st["count"]
                    start = c1 + (settle_n if i else 2 * transfer)     # segment 0: skip the stream's start-up transient
                    segs.append({"i": i, "role": seg.get("role"), "fc_hz": float(seg["fc_hz"]), "lna": int(seg["lna"]),
                                 "mixer": int(seg["mixer"]), "vga": int(seg["vga"]), "call_count": c0, "call_count_after": c1,
                                 "phc_call_ns": p0, "phc_call_after_ns": p1, "settle_n": settle_n if i else 2 * transfer,
                                 "start": start, "end": start + keep[i]})
                _wait(segs[-1]["end"])
            except Exception as e:
                ctl["err"] = f"{type(e).__name__}: {e}"
            finally:
                ctl["streaming_at_stop"] = bool(self.L.airspy_is_streaming(self.dev))
                st["stop"] = True
                self.L.airspy_stop_rx(self.dev)

        self.tune(plan[0])
        pins_before, adj_before = phc.pins(), phc.adj_ppb()
        _ok(self.L.airspy_start_rx(self.dev, cb, None), "start_rx")
        th = threading.Thread(target=_control, daemon=True); th.start(); th.join()
        rec = {"stream_version": STREAM_VERSION, "rate_hz": rate, "sample_type": "INT16_IQ", "packing": 0, "rf_bias": 0,
               "agc": {"lna": 0, "mixer": 0}, "settle_s": settle_s, "settle_n": settle_n, "transfer_expected": transfer,
               "segments": segs, "count": st["count"], "overrun": st["overrun"], "forced_deadline": ctl["forced"],
               "streaming_at_stop": ctl["streaming_at_stop"], "control_err": ctl["err"], "block_cb_s": block_cb_s,
               "transfers": {"count_after": log_n, "phc_ns": log_t, "dropped_samples": log_d, "sample_count": log_s},
               "ptp": {"path": phc.path, "clock_name": phc.clock_name(), "resolved_name": getattr(phc, "name", None),
                       "pins_before": pins_before, "pins_after": phc.pins(),
                       "adj_ppb_before": adj_before, "adj_ppb_after": phc.adj_ppb(), "adj_sign": "kernel freq: positive = PHC fast"},
               "blind_no_host_clock": True}
        rec["transport"] = transport_verdict(rec)
        return rec, ring


# ---------------------------------------------------------------------------------------------------- the verdict
def transport_verdict(rec):
    """Tests 1 and 2 of the four (module docstring).  Every number recorded; PASS only if both pass."""
    T = rec["transfers"]; n = np.asarray(T["count_after"], np.int64); t = np.asarray(T["phc_ns"], np.int64)
    d = np.asarray(T["dropped_samples"], np.int64); s = np.asarray(T["sample_count"], np.int64)
    why = []
    sizes = sorted(set(s.tolist()))
    if len(sizes) > 1 or (sizes and sizes[0] != rec["transfer_expected"]): why.append(f"transfer sizes {sizes[:4]}")
    if d.sum(): why.append(f"libairspy dropped {int(d.sum())} samples in {int((d > 0).sum())} transfers")
    if rec["overrun"]: why.append("ring overrun")
    if rec["forced_deadline"]: why.append("deadline")
    if rec["control_err"]: why.append(rec["control_err"])
    if rec["streaming_at_stop"] is False: why.append("not streaming at the stop")
    t1 = {"pass": not why, "n_transfers": int(n.size), "sizes": sizes, "dropped_samples_sum": int(d.sum()),
          "own_count": int(rec["count"]), "own_count_matches": bool(n.size and int(n[-1]) == int(rec["count"]) == int(s.sum()))}
    if not t1["own_count_matches"]: why.append("own count inconsistent"); t1["pass"] = False
    # test 2: deficit = PHC elapsed x nominal rate - count; floor (2nd percentile) per segment; step between neighbours
    steps = []
    if n.size > 3:
        deficit = (t - t[0]) * 1e-9 * rec["rate_hz"] - (n - n[0])
        floors = []; noise = []
        for g in rec["segments"]:
            m = (n > g["start"]) & (n <= g["end"])
            if m.sum() >= 3:
                dd = np.sort(deficit[m]); lo = dd[:max(3, int(0.1 * dd.size))]
                floors.append((g["i"], float(np.percentile(dd, 2)))); noise.append(float(lo.std()))
        steps = [{"from": a[0], "to": b[0], "step_samples": round(b[1] - a[1], 1)} for a, b in zip(floors, floors[1:])]
    worst = max([abs(x["step_samples"]) for x in steps], default=0.0)
    floor_sd = float(np.median(noise)) if steps else 0.0     # MEDIAN over segments: one segment with a loss inside it must not loosen the tolerance
    tol = max(STEP_TOL_MIN, STEP_TOL_FLOOR_K * floor_sd)
    t2 = {"pass": worst <= tol, "tol_samples": tol, "floor_noise_samples": floor_sd, "worst_step_samples": worst, "steps": steps,
          "note": "rate nominal; a few-ppm receiver rate adds ~6 samples per second between floors; the tolerance is the larger "
                  "of STEP_TOL_MIN and STEP_TOL_FLOOR_K x the sd of each segment's lowest-decile deficits (the floor noise)"}
    if not t2["pass"]: why.append(f"count vs PHC: a {worst:.0f}-sample step across a retune (tol {tol:.0f}; floor noise {floor_sd:.0f}): "
                                  "a silent loss of that many samples, OR the delivery floor moved; the comb (wms tests 3-4) decides")
    lat = None
    if n.size > 3:
        lat_ns = (t - t[0]) - (n - n[0]) / rec["rate_hz"] * 1e9      # delivery delay relative to the first callback
        lat = {"rel_min_ms": float(lat_ns.min() / 1e6), "rel_median_ms": float(np.median(lat_ns) / 1e6), "rel_max_ms": float(lat_ns.max() / 1e6)}
    return {"verdict": "PASS" if not why else "FAIL", "why": why, "test1_counts": t1, "test2_count_vs_phc": t2, "delivery_latency": lat}


def segment_levels(ring, segs):
    """Per-segment ADC peak (full scale 32768 per rail), clip fraction (|v| >= 32767 on either rail) and rms."""
    out = []
    for g in segs:
        v = np.asarray(ring[2 * g["start"]:2 * g["end"]]).astype(np.int32)
        if v.size == 0: out.append({"i": g["i"], "peak": None}); continue
        a = np.abs(v)
        out.append({"i": g["i"], "peak": float(a.max() / 32768.0), "clip_frac": float(np.mean(a >= 32767)),
                    "rms": float(np.sqrt(np.mean(v.astype(np.float64) ** 2)) / 32768.0)})
    return out


def sha256_file(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""): h.update(b)
    return h.hexdigest()


def parse_plan(s):
    """"FC:SECS:LNA,MIX,VGA:ROLE;..." -> [dict]."""
    out = []
    for item in [x for x in s.split(";") if x.strip()]:
        fc, secs, g, role = item.split(":")
        l, m, v = (int(x) for x in g.split(","))
        out.append({"fc_hz": float(fc), "secs": float(secs), "lna": l, "mixer": m, "vga": v, "role": role})
    return out


def capture(lib, serial, phc, plan, out_dir, label, rate=6e6, settle_s=0.05, establish_id=None, device=None,
            block_cb_s=None, meta_dir=None):
    """Open, configure, stream the plan, write LABEL.cs16 (ring trimmed to the count) into out_dir and LABEL.json (layer A)
    into meta_dir (default out_dir; bbgld keeps sidecars on the SD spool while raw may live in RAM)."""
    os.makedirs(out_dir, exist_ok=True); meta_dir = meta_dir or out_dir; os.makedirs(meta_dir, exist_ok=True)
    ring_path = os.path.join(out_dir, label + ".cs16")
    s = Stream(lib, serial, phc)
    try:
        info = s.open(); s.configure(rate)
        rec, ring = s.run(plan, ring_path, settle_s=settle_s, block_cb_s=block_cb_s)
    finally:
        s.close()
    levels = segment_levels(ring, rec["segments"]); cnt = rec["count"]
    ring.flush(); del ring
    os.truncate(ring_path, 4 * cnt)                       # the file holds exactly the samples copied
    rec.update({"capture_id": uuid.uuid4().hex[:24], "label": label, "device": device, "receiver": info, "plan": plan,
                "levels": levels, "establish_id": establish_id, "iq_name": os.path.basename(ring_path),
                "iq_format": "int16 IQ interleaved, full scale 32768", "iq_sha256": sha256_file(ring_path)})
    rec["iq"] = ring_path; rec["meta"] = os.path.join(meta_dir, label + ".json")
    with open(rec["meta"], "w") as f: json.dump(rec, f)
    return rec


# ----------------------------------------------------------------------------------------------------------- selftest
class FakeLib:
    """libairspy's API over a synthetic device.  Each transfer is 65,536 samples whose I value is the INDEX of the tune in
    force when the samples were TAKEN, so a test can see old-tune samples leak past the settle window.  Knobs:
      inflight: transfers of old-tune data still delivered after a set_freq (<= RAW_BUFFER_COUNT + 1 in the real library);
      drop_at: [transfer #] -> skip that transfer and report it as dropped_samples on the next (libairspy's queue-full path);
      silent_loss_at: [transfer #] -> skip it WITHOUT reporting (a loss below libairspy: firmware or USB);
      die_at: transfer # after which the stream stops (a failed USB transfer);
      queue_s: if a callback takes longer than this, the transfers that arrived meanwhile beyond RAW_BUFFER_COUNT are dropped."""
    def __init__(self, serial, rate=6e6, inflight=3, drop_at=(), silent_loss_at=(), die_at=None, wrong_serial=False,
                 phc=None, queue_s=RAW_BUFFER_COUNT * 65536 / 6e6):
        self.serial, self.rate, self.inflight = serial, rate, inflight
        self.drop_at, self.silent_loss_at, self.die_at = set(drop_at), set(silent_loss_at), die_at
        self.wrong_serial, self.phc, self.queue_s = wrong_serial, phc, queue_s
        self.freq_calls = []; self.tune_idx = 0; self.pending = []; self.streaming = 0; self.lib_file = "fake"

    def airspy_list_devices(self, buf, n):
        if n == 0 or buf is None: return 1
        buf[0] = self.serial; return 1
    def airspy_open_sn(self, pdev, sn): pdev._obj.value = 1; return 0
    def airspy_close(self, d): return 0
    def airspy_board_partid_serialno_read(self, d, p):
        s = self.serial ^ (1 if self.wrong_serial else 0); p._obj.serial_no[2] = s >> 32; p._obj.serial_no[3] = s & 0xFFFFFFFF; return 0
    def airspy_version_string_read(self, d, b, n): b.value = b"fake"; return 0
    def airspy_lib_version(self, v): v._obj.major, v._obj.minor, v._obj.revision = 1, 0, 10
    def airspy_board_id_read(self, d, b): b._obj.value = 0; return 0
    def airspy_get_samplerates(self, d, buf, n):
        if n == 0: buf[0] = 2
        else: buf[0], buf[1] = 6000000, 3000000
        return 0
    def airspy_set_sample_type(self, d, t): return 0
    def airspy_set_samplerate(self, d, r): return 0
    def airspy_set_packing(self, d, v): return 0
    def airspy_set_rf_bias(self, d, v): return 0
    def airspy_set_lna_agc(self, d, v): return 0
    def airspy_set_mixer_agc(self, d, v): return 0
    def airspy_set_lna_gain(self, d, v): return 0
    def airspy_set_mixer_gain(self, d, v): return 0
    def airspy_set_vga_gain(self, d, v): return 0
    def airspy_set_freq(self, d, f):
        self.freq_calls.append(f)
        if self.streaming: self.pending.append(self.k + self.inflight)      # takes effect this many transfers later
        else: self.tune_idx = len(self.freq_calls) - 1
        return 0
    def airspy_is_streaming(self, d): return self.streaming
    def airspy_stop_rx(self, d): self.streaming = 0; return 0

    def airspy_start_rx(self, d, cb, ctx):
        self.streaming = 1; self.k = 0
        def _run():
            n = 65536; buf = np.zeros(2 * n, np.int16); owed = 0; t_busy_until = 0.0
            while self.streaming:
                k = self.k
                if self.die_at is not None and k >= self.die_at: self.streaming = 0; break
                while self.pending and k >= self.pending[0]:
                    self.pending.pop(0); self.tune_idx += 1
                self.phc.advance(n / self.rate)                         # samples of this transfer are taken now
                self.k += 1
                if k in self.silent_loss_at: continue
                if k in self.drop_at: owed += n; continue
                if self.phc.t_ns / 1e9 < t_busy_until:                  # the consumer is still busy: queue-full drops
                    if (t_busy_until - self.phc.t_ns / 1e9) > self.queue_s: owed += n; continue
                buf[0::2] = self.tune_idx; buf[1::2] = (k % 30000)
                tr = Transfer(); tr.samples = buf.ctypes.data; tr.sample_count = n; tr.dropped_samples = owed; owed = 0
                t_call = time.monotonic(); rc = cb(ctypes.pointer(tr)); dt = time.monotonic() - t_call
                if dt > 0.05: t_busy_until = self.phc.t_ns / 1e9 + dt  # a blocked callback, in simulated time
                if rc != 0: self.streaming = 0; break
                time.sleep(0.0005)
        threading.Thread(target=_run, daemon=True).start()
        return 0


class FakePhc:
    """A PHC that advances with the samples (plus a small delivery latency), never touching a real clock."""
    def __init__(self, t0_ns=1_234_567_890_123_456_789):
        self.t_ns = t0_ns; self.path = "fake"; self.name = "fake"
    def advance(self, s): self.t_ns += int(round(s * 1e9))
    def now_ns(self): return self.t_ns + 150_000
    def clock_name(self): return "fake"
    def pins(self): return {"SDP0": "2 0"}
    def adj_ppb(self): return 0.0


def _selftest():
    import tempfile
    SER = 0x637862DC2E9C7DD7
    plan = parse_plan("30.048e6:0.4:11,8,5:Q;207e6:0.3:11,8,5:X;30.248e6:0.3:11,8,5:X;30.048e6:0.4:11,8,5:Q")
    assert [p["role"] for p in plan] == ["Q", "X", "X", "Q"] and plan[1]["lna"] == 11
    res = {}
    with tempfile.TemporaryDirectory() as td:
        def run(name, **kw):
            phc = FakePhc(); L = FakeLib(SER, phc=phc, **{k: v for k, v in kw.items() if k != "block_cb_s"})
            try:
                r = capture(L, SER, phc, plan, td, name, block_cb_s=kw.get("block_cb_s"))
            except RuntimeError as e:
                return {"refused": str(e)}
            ring = np.fromfile(os.path.join(td, name + ".cs16"), dtype=np.int16)
            leak = []
            for g in r["segments"]:                            # every usable sample must carry ITS segment's tune index
                tags = set(np.unique(ring[2 * g["start"]:2 * g["end"]:2]).tolist())
                if tags != {g["i"]}: leak.append((g["i"], sorted(tags)))
            r["_leak"] = leak; return r
        # 1. clean: PASS, segments placed past the in-flight old-tune data, file = count, sha recorded
        r = run("clean", inflight=RAW_BUFFER_COUNT + 1)
        assert r["transport"]["verdict"] == "PASS", r["transport"]
        assert not r["_leak"], r["_leak"]
        assert os.path.getsize(os.path.join(td, "clean.cs16")) == 4 * r["count"] and len(r["iq_sha256"]) == 64
        assert r["blind_no_host_clock"] and r["ptp"]["pins_before"] == {"SDP0": "2 0"}
        assert len(r["capture_id"]) <= 24 and r["receiver"]["receiver_serial"] == "2E9C7DD7", (r["capture_id"], r["receiver"])
        res["clean"] = r["transport"]["test2_count_vs_phc"]["worst_step_samples"]
        # 2. libairspy's queue-full drop reported on the next transfer: test 1 FAILS, test 2 sees the step
        r = run("drop", drop_at=[20])
        assert r["transport"]["verdict"] == "FAIL" and r["transport"]["test1_counts"]["dropped_samples_sum"] == 65536, r["transport"]
        # 3. a SILENT loss below libairspy (no dropped_samples): test 1 passes, test 2 catches it
        r = run("silent", silent_loss_at=[60])
        t = r["transport"]
        assert t["test1_counts"]["pass"] and not t["test2_count_vs_phc"]["pass"] and t["verdict"] == "FAIL", t
        res["silent"] = t["test2_count_vs_phc"]["worst_step_samples"]
        # 4. the stream dies mid-plan: FAIL with the reason
        r = run("die", die_at=40)
        assert r["transport"]["verdict"] == "FAIL" and any("stream ended" in w or "not streaming" in w for w in r["transport"]["why"]), r["transport"]
        # 5. a BLOCKED callback (the hardware drop test's mechanism): the queue overflows and the drop path FIRES
        r = run("block", block_cb_s=0.4)
        assert r["transport"]["verdict"] == "FAIL" and r["transport"]["test1_counts"]["dropped_samples_sum"] > 0, r["transport"]
        res["block"] = r["transport"]["test1_counts"]["dropped_samples_sum"]
        # 6. the wrong device answers the serial: refused, nothing captured
        r = run("wrong", wrong_serial=True)
        assert "refusing" in r.get("refused", ""), r
        # 7. a settle window too SHORT for the in-flight data would leak old-tune samples: the leak check itself fires
        global SETTLE_TRANSFERS
        saved = SETTLE_TRANSFERS; SETTLE_TRANSFERS = 0
        try:
            r = run("short_settle", inflight=RAW_BUFFER_COUNT + 1)
            assert r["_leak"], "a too-short settle should leak old-tune samples into a segment"
        finally:
            SETTLE_TRANSFERS = saved
    assert parse_plan("1e6:1:0,0,0:Q")[0]["fc_hz"] == 1e6
    # resolve_ptp on a fake sysfs: by name; by path with the name read back; the Pi's own PHC refused by name and by path;
    # an ambiguous or absent name refused
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        for d, n in (("ptp0", "gem-ptp-timer"), ("ptp1", "54494d45006b"), ("ptp2", "dup"), ("ptp3", "dup")):
            os.makedirs(os.path.join(td, d)); open(os.path.join(td, d, "clock_name"), "w").write(n + "\n")
        assert resolve_ptp("54494d45006b", td, "/fakedev") == ("/fakedev/ptp1", "54494d45006b")
        assert resolve_ptp("/fakedev/ptp1", td, "/fakedev") == ("/fakedev/ptp1", "54494d45006b")
        for bad in ("gem-ptp-timer", "/fakedev/ptp0", "dup", "nosuch", "/fakedev/ptp9"):
            try: resolve_ptp(bad, td, "/fakedev"); raise AssertionError(f"{bad} resolved")
            except RuntimeError: pass
    L = FakeLib(SER, phc=FakePhc())
    assert resolve_serial(L, "airspy-2E9C7DD7") == (SER, 1) and resolve_serial(L, "0x637862DC2E9C7DD7")[0] == SER
    try: resolve_serial(L, "airspy-DEADBEEF"); raise AssertionError("an absent suffix resolved")
    except RuntimeError as e: assert "0 of 1" in str(e), e
    print(f"airspy_stream selftest OK -- clean PASS (worst count-vs-PHC step {res['clean']:.0f} samples, no old-tune leak past the "
          f"settle); a reported drop FAILS test 1; a SILENT loss passes test 1 and FAILS test 2 ({res['silent']:.0f}-sample step); "
          f"a dead stream FAILS; a blocked callback overflows the queue and FAILS ({res['block']} samples dropped); a wrong-serial "
          "device is refused; a too-short settle leaks old-tune samples (the leak check fires)")


def main():
    if "--selftest" in sys.argv: _selftest(); return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", required=True, help="0x637862DC2E9C7DD7, or the registry suffix 2E9C7DD7 (matched on the bus)")
    ap.add_argument("--device", required=True, help="radiolock name, e.g. airspy-2E9C7DD7")
    ap.add_argument("--plan", required=True, help="FC:SECS:LNA,MIX,VGA:ROLE;...  (ROLE Q = quiet tune, X = excursion)")
    ap.add_argument("--rate", type=float, default=6e6); ap.add_argument("--settle-s", type=float, default=0.05)
    ap.add_argument("--label", required=True); ap.add_argument("--out", default="/dev/shm/airspy")
    ap.add_argument("--ptp", default="/dev/ptp0", help="the reference PHC by CLOCK NAME (preferred: a number is a position) or path; the Pi's gem-ptp-timer is refused")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--purpose", default="airspy_stream: one stream, retunes, transport verdict")
    ap.add_argument("--establish-id", default=None)
    ap.add_argument("--block-cb-s", type=float, default=None, help="HARDWARE DROP TEST: one callback sleeps this long")
    ap.add_argument("--allow-disk", action="store_true")
    a = ap.parse_args()
    out = os.path.realpath(a.out); os.makedirs(out, exist_ok=True)
    typ = max(((m, t) for _, m, t, *_ in (l.split() for l in open("/proc/mounts")) if (out + "/").startswith(m.rstrip("/") + "/")),
              key=lambda x: len(x[0]))[1]
    if typ != "tmpfs" and not a.allow_disk: sys.exit(f"REFUSED: {out} is not tmpfs (SD write budget)")
    plan = parse_plan(a.plan)
    here = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.normpath(os.path.join(here, "..", "..", "tools")))
    from radiolock import radio
    phc = Phc(a.ptp); lib = load_lib()
    with radio(a.who, a.purpose, device=a.device):
        r = capture(lib, resolve_serial(lib, a.serial)[0], phc, plan, out, a.label, rate=a.rate, settle_s=a.settle_s,
                    establish_id=a.establish_id, device=a.device, block_cb_s=a.block_cb_s)
    t = r["transport"]
    print(json.dumps({"label": a.label, "count": r["count"], "verdict": t["verdict"], "why": t["why"],
                      "dropped": t["test1_counts"]["dropped_samples_sum"], "worst_step": t["test2_count_vs_phc"]["worst_step_samples"],
                      "levels": [(l["i"], l.get("peak")) for l in r["levels"]],
                      "pins_unchanged": r["ptp"]["pins_before"] == r["ptp"]["pins_after"]}))


if __name__ == "__main__":
    main()
