#!/usr/bin/env python3
"""Same-source characterisation of an X310 daughterboard: TimeHat SDP0 1.25 MHz PEROUT (tick-clean) -> 50 cm -> pad B -> X310 input.
The path the five dongles and the Pluto used; injected levels from the newest injected-levels-1p25M-*.json (--levels).
Per line and gain: conversion (line dBFS - injected dBm), floor dBm/Hz (=> NF = floor + 174), settled peak, line offset.
--floor-only: run with SDP0 at 1 Hz (armed on TimeHat by the caller) and refer the floor through the newest conversion record.

X310 specifics: FRESH DEVICE PER GAIN (set_rx_gain can read back a gain that did not take, Caleb 2026-09-24); the first 5 ms of
every stream are discarded (stream-start transient at sample ~26, 2026-10-06); reference asserted external by x310cap.
Arithmetic copied from plutouhf.py so the receivers are comparable.
Usage: x310uhf.py --subdev WBX --antenna RX2 [--floor-only] [--gains ...]"""
import sys, os, time, json, math, glob, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--floor-only", action="store_true")
ap.add_argument("--subdev", default="WBX"); ap.add_argument("--antenna", default="RX2")
ap.add_argument("--gains", type=float, nargs="+", default=[0, 10, 20, 31.5, 37.5])
ap.add_argument("--lines", type=float, nargs="+", default=[161.25, 301.25, 521.25], help="MHz")
ap.add_argument("--levels", default=os.path.expanduser("~/caleb-x310/injected-levels-1p25M-*.json"))
ap.add_argument("--out", default=os.path.expanduser("~/caleb-x310"))
a = ap.parse_args()                      # -h returns here, before any hardware
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(1, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
FS = 3.125e6; N = 8192; NCAP = int(0.5 * FS); SKIP = int(0.005 * FS); OFF = 0.3e6
inj = json.load(open(sorted(glob.glob(a.levels))[-1])); LV = {float(k): v for k, v in inj["levels_dbm"].items()}
tag = a.subdev.lower()
conv = {}
if a.floor_only:
    ref = json.load(open(sorted(glob.glob(os.path.join(a.out, "x310uhf-%s-conv-*.json" % tag)))[-1]))
    conv = {(r["line_mhz"], r["gain"]): r for r in ref["rows"]}
rows = []; cond = None
w = np.hanning(N); f = np.fft.fftshift(np.fft.fftfreq(N, 1 / FS))
print("  %8s %5s %9s %10s %9s %12s %6s %8s %8s" % ("line MHz", "gain", "inj dBm", "line dBFS", "conv dB", "floor dBm/Hz", "NF dB", "peak", "off Hz"), flush=True)
with radio("caleb", "X310 %s same-source UHF%s" % (a.subdev, " floor-only" if a.floor_only else ""), device="usrp"):
    for fl in a.lines:
        for g in a.gains:
            r = X310(rate=FS, freq=fl * 1e6 + OFF, subdev_match=a.subdev, antenna=a.antenna)
            try:
                r.u.set_rx_gain(g, r.ch); time.sleep(0.2)
                c = r.conditions(); cond = cond or c
                x, rep = r.capture(NCAP)
                g_rb = float(r.u.get_rx_gain(r.ch)); f_rb = float(r.u.get_rx_freq(r.ch))
            finally:
                r.close()
            if x is None or not rep.get("clean", False):
                print("  %8.2f %5.1f  CAPTURE NOT CLEAN %s" % (fl, g, rep.get("errors")), flush=True); continue
            x = x[SKIP:]; k = len(x) // N
            P = np.fft.fftshift(np.median(np.abs(np.fft.fft(x[:k * N].reshape(k, N) * w, axis=1)) ** 2, axis=0))  # MEDIAN over segments (Caleb 2026-10-06): a MEAN let one impulse (a 1 Hz PEROUT edge) lift every bin, and made the /ln2 below a +1.59 dB bias (ln2 converts the median of ONE exponential bin to its mean; a mean of k segments has no such skew). Records made with the mean version: subtract 1.59 dB from every floor/NF.
            mask = (np.abs(f) > 10e3) & (np.abs(f) < 0.8 * FS / 2)
            for o in (-1.25e6, 1.25e6, -2.5e6, 2.5e6): mask &= np.abs(f - (-OFF + o)) > 30e3
            mask &= np.abs(f + OFF) > 30e3
            pn = np.median(P[mask]) / math.log(2); pk = float(np.max(np.abs(x)))
            if a.floor_only:
                cr = conv[(fl, g)]; n0_dbfs_hz = 10 * math.log10(pn / ((w ** 2).sum() * FS)); floor = n0_dbfs_hz - cr["conv_db"]
                rows.append({"line_mhz": fl, "gain": g, "gain_readback": g_rb, "floor_1hz_dbm_hz": floor, "floor_comb_dbm_hz": cr["floor_dbm_hz"], "peak": pk})
                print("  %8.2f %5.1f %9s %10s %9s %12.1f %6.1f %8.4f %8s   (with comb: %.1f)" % (fl, g, "", "", "", floor, floor + 174, pk, "", cr["floor_dbm_hz"]), flush=True)
                continue
            win = np.abs(f + OFF) < 20e3; kk = int(np.flatnonzero(win)[np.argmax(P[win])]); pl = P[kk - 3:kk + 4].sum()
            ldb = 10 * math.log10(pl / (w ** 2).sum() / N); snr = 10 * math.log10(pl / pn)
            floor = LV[fl] - snr - 10 * math.log10(FS / N); foff = float(f[kk] + OFF)
            rows.append({"line_mhz": fl, "gain": g, "gain_readback": g_rb, "tune_readback_hz": f_rb, "inj_dbm": LV[fl], "line_dbfs": ldb,
                         "conv_db": ldb - LV[fl], "floor_dbm_hz": floor, "nf_db": floor + 174, "peak": pk, "line_off_hz": foff})
            print("  %8.2f %5.1f %9.2f %10.2f %9.2f %12.1f %6.1f %8.4f %+8.0f" % (fl, g, LV[fl], ldb, ldb - LV[fl], floor, floor + 174, pk, foff), flush=True)
fn = os.path.join(a.out, "x310uhf-%s-%s-%s.json" % (tag, "floor" if a.floor_only else "conv", time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump({"injected": inj, "conditions": cond, "subdev": a.subdev, "antenna": a.antenna, "rows": rows}, open(fn, "w"), indent=1, default=str)
print("  saved", fn)
