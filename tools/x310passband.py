#!/usr/bin/env python3
"""X310 daughterboard passband + input noise density from a broadband noise source.
Per tile: Hann PSD, MEDIAN over segments (impulse-proof; /ln2 then gives the mean), in 100 kHz bands across the whole DDC output.
Two products:
  (1) the IN-TILE shape (DDC/decimation passband) vs baseband offset as a fraction of Nyquist, averaged over tiles -- source-independent
      to the extent the source is flat across one tile;
  (2) the ABSOLUTE input density, dBm/Hz = PSD dBFS/Hz - conv_db, stitched from each tile's inner +-0.3*rate -- i.e. the SOURCE's
      spectrum as seen through a board whose conversion was measured flat (pass --conv-db from a known-source run at this gain).
First 5 ms of every stream dropped (stream-start transient).  Usage:
  x310passband.py --subdev LF --antenna A --gain 6 --conv-db -10.0 --rate 12.5e6 --centres 2 6 10 14 18 22 26 30 --label noise46"""
import sys, os, time, json, math, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--subdev", default="LF"); ap.add_argument("--antenna", default="A"); ap.add_argument("--gain", type=float, default=6.0)
ap.add_argument("--conv-db", type=float, required=True, help="line dBFS minus input dBm at this gain, from a known-source run")
ap.add_argument("--rate", type=float, default=6.25e6); ap.add_argument("--allow-12p5", action="store_true"); ap.add_argument("--centres", type=float, nargs="+", required=True, help="MHz")
ap.add_argument("--secs", type=float, default=0.5); ap.add_argument("--label", default="")
ap.add_argument("--out", default=os.path.expanduser("~/caleb-x310"))
a = ap.parse_args()
if a.rate > 6.25e6 and not a.allow_12p5: sys.exit("refusing > 6.25 MS/s: on 2026-10-06 ~18:55Z 12.5 MS/s tiles overflowed AND delayed two of bbgld's EXTINT samples (1-2 s late) on MadHat; 12.5 is also the macb link ceiling. Pass --allow-12p5 only on a host with no live servo")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(1, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
N = 8192; w = np.hanning(N); BAND = 100e3
rows = []; cond = None
with radio("caleb", "X310 %s passband %s" % (a.subdev, a.label), device="usrp"):
    r = X310(rate=a.rate, freq=a.centres[0] * 1e6, subdev_match=a.subdev, antenna=a.antenna)
    try:
        r.u.set_rx_gain(a.gain, r.ch); g_rb = float(r.u.get_rx_gain(r.ch)); fs = r.rate; cond = r.conditions()
        f = np.fft.fftshift(np.fft.fftfreq(N, 1 / fs))
        for c in a.centres:
            r.set_freq(c * 1e6); time.sleep(0.05); fc = float(r.u.get_rx_freq(r.ch))
            x, rep = r.capture(int(a.secs * fs))
            if x is None or not rep.get("clean", False): print("  %6.2f MHz NOT CLEAN" % c, flush=True); continue
            x = x[int(0.005 * fs):]; k = len(x) // N
            P = np.fft.fftshift(np.median(np.abs(np.fft.fft(x[:k * N].reshape(k, N) * w, axis=1)) ** 2, axis=0)) / math.log(2)
            dens = P / ((w ** 2).sum() * fs)                       # full-scale-normalised power per Hz
            edges = np.arange(-fs / 2, fs / 2 + 1, BAND); bands = []
            for lo, hi in zip(edges[:-1], edges[1:]):
                m = (f >= lo) & (f < hi) & (np.abs(f) > 20e3)
                if m.sum() < 8: continue
                d = 10 * math.log10(float(np.median(dens[m])))
                bands.append({"bb_hz": (lo + hi) / 2, "frac_nyq": (lo + hi) / fs, "f_abs_hz": fc + (lo + hi) / 2,
                              "dbfs_hz": d, "input_dbm_hz": d - a.conv_db})
            pk = float(np.max(np.abs(x)))
            inner = [b["input_dbm_hz"] for b in bands if abs(b["frac_nyq"]) <= 0.3]
            print("  tile %6.2f MHz  gain %.1f  peak %.4f  inner median %+.1f dBm/Hz (input)" % (fc / 1e6, g_rb, pk, float(np.median(inner))), flush=True)
            rows.append({"centre_hz": fc, "gain_readback": g_rb, "peak": pk, "bands": bands})
    finally:
        r.close()
# (1) in-tile shape relative to each tile's |frac| <= 0.1 median, averaged over tiles
fr = sorted({round(b["frac_nyq"], 4) for t in rows for b in t["bands"]})
shape = []
for q in fr:
    v = []
    for t in rows:
        ref = np.median([b["dbfs_hz"] for b in t["bands"] if abs(b["frac_nyq"]) <= 0.1])
        v += [b["dbfs_hz"] - ref for b in t["bands"] if round(b["frac_nyq"], 4) == q]
    shape.append((q, float(np.median(v))))
print("\n  in-tile shape (median over tiles), dB vs |offset| <= 0.1 Nyquist:")
for lim in (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95):
    v = [s for q, s in shape if abs(abs(q) - lim) < 0.0161]
    if v: print("    at %.2f Nyquist: %+.2f dB" % (lim, float(np.mean(v))))
fn = os.path.join(a.out, "x310passband-%s-%s-%s.json" % (a.subdev.lower(), a.label, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump({"args": vars(a), "conditions": cond, "rate": fs, "rows": rows, "shape": shape}, open(fn, "w"), default=str)
print("  saved", fn)
