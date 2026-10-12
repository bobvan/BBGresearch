#!/usr/bin/env python3
"""Crystal warm-up under continuous streaming: one open, back-to-back HF captures, eps_scale per capture from the comb.

Why: bbgsd R1 (continuous-stream epoch propagated by sample count) passed for a WARM dongle (+15 ppb over 105 s) and
failed for a COLD one (+176 ppb, 40 s after the open) on run10's raw -- but run10 has one cold open per dongle and 80
minutes to the next raw cycle, so it cannot say how long warm-up lasts. This measures it: open once, stream as
continuously as rtldirect allows (8 s captures, 0.25 s settle, no gaps), and fit the comb slope on each, for DUR
seconds. The comb is GNSS-disciplined, so every change in the apparent spacing is the dongle's crystal.

Touches no pin, takes only the dongle's radiolock, direct-sampling Q branch at HF 5 MHz where BBG0's comb is proven.
Writes one JSON line per capture: t since open, eps_ppb, n_lines, residual, adc_peak. Raw is NOT kept (eps is the
record; 8 s x 75 captures would be 2.5 GB).

Usage: warmup_eps.py --serial BBG0 --dur 600 --out ~/warmup_BBG0.jsonl
"""
import sys, os, time, json, argparse
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl, serial_of
from comb_scale import comb_scale

ap = argparse.ArgumentParser()
ap.add_argument("--serial", default="BBG0"); ap.add_argument("--dur", type=float, default=600.0)
ap.add_argument("--freq", type=float, default=5.0e6); ap.add_argument("--secs", type=float, default=8.0)
ap.add_argument("--rate", type=float, default=2.048e6); ap.add_argument("--direct", type=int, default=2)
ap.add_argument("--out", required=True)
a = ap.parse_args()

# find the device index by serial, the way nightscan does
idx = None
for i in range(8):
    try:
        if serial_of(i) == a.serial: idx = i; break
    except Exception: break
if idx is None: sys.exit(f"no dongle with serial {a.serial}")

nsamp = int(a.secs * a.rate)
with radio("survey", f"warmup_eps.py {a.serial}: one open, HF comb slope per capture for {a.dur:.0f} s", device=f"rtl-{a.serial}"), \
     open(a.out, "a") as fh:
    t_open = time.time()
    r = Rtl(index=idx, rate=a.rate, freq=a.freq, direct=a.direct, gain=None)
    fh.write(json.dumps({"kind": "open", "t_open": t_open, "serial": a.serial, "freq": a.freq, "rate": a.rate,
                         "direct": a.direct, "secs": a.secs}) + "\n"); fh.flush()
    try:
        while time.time() - t_open < a.dur:
            t0 = time.time()
            x, rep = r.capture(nsamp, settle=0.25)
            if x is None or x.size < nsamp // 2:
                fh.write(json.dumps({"kind": "cap", "t": t0 - t_open, "err": "no samples", "rep": rep}) + "\n"); fh.flush(); continue
            xc = x.astype(np.complex64)
            try:
                sc, spacing, nl, res = comb_scale(xc, a.rate)
                row = {"kind": "cap", "t": round(t0 - t_open, 2), "eps_ppb": round((sc - 1.0) * 1e9, 2),
                       "spacing_hz": round(spacing, 4), "n_lines": int(nl), "resid_hz": round(float(res), 5),
                       "adc_peak": round(float(np.max(np.abs(np.concatenate([xc.real, xc.imag])))), 4)}
            except Exception as e:
                row = {"kind": "cap", "t": round(t0 - t_open, 2), "err": repr(e)[:80]}
            fh.write(json.dumps(row) + "\n"); fh.flush()
            print(row, flush=True)
    finally:
        r.close()
        fh.write(json.dumps({"kind": "close", "t": time.time() - t_open}) + "\n")
