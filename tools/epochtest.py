#!/usr/bin/env python3
"""Per-session epoch-closure spread, tuner mode vs direct sampling, on ONE dongle against the 32 kHz comb (the lead's question:
tuner-mode closure ~140 ns robust sd per session vs +-5 ns on HF direct sampling).  Each session: ONE read_async stream,
A -> B -> A, retunes without stopping (bbgld's R1 capture); comb_epoch (src/bbg/bbgad_pn511.py) on each A segment; closure =
tau(A2) - tau(A1) - (s2 - s1)/fse  (mod 15.625 us), fse = fs*(1-eps).  N fresh opens per mode.
Usage: epochtest.py <serial> [--n 15] [--gain 29.7]"""
import sys, os, time, json, argparse, ctypes, threading
ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("serial"); ap.add_argument("--n", type=int, default=15); ap.add_argument("--gain", type=float, default=29.7)
ap.add_argument("--gain-b", type=float, default=None, help="tuner gain during segment B (bbgld steps 29.7 -> 40.2 -> 29.7); default: no gain change")
ap.add_argument("--modes", nargs="+", default=["tuner", "direct"]); a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "src", "bbg"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl, serial_of, _lib, CB
from bbgad_pn511 import comb_epoch, HALF
RATE = 2.048e6; NSEG = 1 << 21; SETTLE = int(0.3 * RATE); BUFS, BUFLEN = 4, 65536; INFL = BUFS * BUFLEN // 2
MODES = {"tuner": (0, 30.048e6, 521e6), "direct": (2, 5.024e6, 10.016e6)}
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}

def session(direct, A, B):
    r = Rtl(index=found[a.serial], rate=RATE, freq=A, direct=direct, gain=(a.gain if direct == 0 else None))
    chunks = []; st = {"total": 0}; segs = []; alive = [True]
    def _cb(buf, blen, ctx): chunks.append(ctypes.string_at(buf, int(blen))); st["total"] += int(blen) // 2
    plan = [A, B, A]; deadline = time.time() + 3 * (NSEG + SETTLE + INFL) / RATE * 3 + 5
    def _ctl():
        try:
            for i, fc in enumerate(plan):
                call = 0
                if i > 0:
                    call = st["total"]; _lib.rtlsdr_set_center_freq(r.dev, int(fc))
                    if direct == 0 and a.gain_b is not None:          # the gain step bbgld makes inside a session
                        _lib.rtlsdr_set_tuner_gain(r.dev, int(round((a.gain_b if i == 1 else a.gain) * 10)))
                start = call + INFL + SETTLE
                while st["total"] < start + NSEG:
                    if time.time() > deadline: return
                    time.sleep(0.005)
                segs.append((fc, start))
        finally:
            for _ in range(100):
                _lib.rtlsdr_cancel_async(r.dev); time.sleep(0.02)
                if alive[0] is False: break
    _lib.rtlsdr_reset_buffer(r.dev); cb = CB(_cb); th = threading.Thread(target=_ctl, daemon=True); th.start()
    _lib.rtlsdr_read_async(r.dev, cb, None, BUFS, BUFLEN); alive[0] = False; th.join(timeout=3); r.close()
    raw = b"".join(chunks); out = []
    for fc, s in segs:
        u = np.frombuffer(raw[2 * s:2 * (s + NSEG)], dtype=np.uint8).astype(np.float32)
        x = (((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5).astype(np.complex128)
        out.append((fc, s, x))
    return out

res = {}
with radio("caleb", "epoch-closure spread tuner vs direct", device=f"rtl-{a.serial}"):
    for mode, (direct, A, B) in [(m, MODES[m]) for m in a.modes]:
        clos = []
        for k in range(a.n):
            segs = session(direct, A, B)
            if len(segs) < 3: print("  %s session %d: short (%d segs)" % (mode, k, len(segs)), flush=True); continue
            (fa1, s1, x1), _, (fa2, s2, x2) = segs
            t1, e1, n1 = comb_epoch(x1, RATE, fa1); t2, e2, n2 = comb_epoch(x2, RATE, fa2)
            if t1 is None or t2 is None: print("  %s session %d: epoch failed (lines %d/%d)" % (mode, k, n1, n2), flush=True); continue
            # The LEAD's closure, verbatim (src/bbg/bbgad_pn511.py process()): dt = ds/(fs(1-e)) + (tauB - tauA).  A first version
            # SUBTRACTED the sample term -- the mirror the bbgad_pn511 docstring warns about -- and left 2*eps*dt (~6 us) in every closure.
            e = 0.5 * (e1 + e2); dt = (s2 - s1) / (RATE * (1 - e)) + (t2 - t1)
            kk = dt / HALF; clo = (kk - round(kk)) * HALF * 1e9; clos.append(clo)
            print("  %-6s session %2d: lines %d/%d  eps %+.4f / %+.4f ppm  closure %+9.1f ns" % (mode, k, n1, n2, e1 * 1e6, e2 * 1e6, clo), flush=True)
        c = np.array(clos)
        if len(c):
            med = np.median(c); rsd = 1.4826 * np.median(np.abs(c - med))
            res[mode] = {"closures_ns": c.tolist(), "median_ns": float(med), "robust_sd_ns": float(rsd), "sd_ns": float(c.std(ddof=1)) if len(c) > 1 else None}
            print("  == %s: n=%d  median %+.1f ns  robust sd %.1f ns  sd %.1f ns  range %.1f ns" % (mode, len(c), med, rsd, c.std(ddof=1) if len(c) > 1 else 0, c.max() - c.min()), flush=True)
fn = os.path.expanduser("~/combprove/epochtest-%s-%s.json" % (a.serial, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump({"serial": a.serial, "gain": a.gain, "gain_b": a.gain_b, "modes": {m: list(v) for m, v in MODES.items()}, "results": res}, open(fn, "w"), indent=1); print("  saved", fn)
