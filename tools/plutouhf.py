#!/usr/bin/env python3
"""Same-source characterisation of a Pluto: TimeHat SDP0 1.25 MHz PEROUT -> 50 cm -> pad B -> Pluto RX (the path the dongles used;
injected levels from the newest ~/combprove/injected-levels-1p25M-*.json).  Manual gain, TX LO off, 3.072 MS/s, tune 300 kHz above
each line.  Per line and gain: conversion (line dBFS - injected dBm), floor dBm/Hz, peak, line offset (-> crystal ppm).
--floor-only: run with SDP0 at 1 Hz (caller arms it) and refer the floor through the newest conversion record.
Usage: plutouhf.py [--floor-only]"""
import sys, os, time, json, math, glob, argparse
ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--floor-only", action="store_true"); ap.add_argument("--gains", type=float, nargs="+", default=[0, 20, 40, 50, 60, 71]); a = ap.parse_args()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, iio
from radiolock import radio
FS = 3.072e6; N = 8192; LINES = (161.25, 301.25, 521.25)
inj = json.load(open(sorted(glob.glob(os.path.expanduser("~/combprove/injected-levels-1p25M-*.json")))[-1])); LV = {float(k): v for k, v in inj["levels_dbm"].items()}
conv = {}
if a.floor_only:
    ref = json.load(open(sorted(glob.glob(os.path.expanduser("~/combprove/plutouhf-conv-*.json")))[-1]))
    conv = {(r["line_mhz"], r["gain"]): r for r in ref["rows"]}
rows = []
with radio("caleb", "Pluto same-source UHF" + (" floor-only" if a.floor_only else ""), device="pluto-03df67c2"):
    ctx = iio.Context("usb:"); phy = ctx.find_device("ad9361-phy"); rxd = ctx.find_device("cf-ad9361-lpc")
    rxlo = phy.find_channel("altvoltage0", True); rx = phy.find_channel("voltage0", False)
    phy.find_channel("altvoltage1", True).attrs["powerdown"].value = "1"
    rx.attrs["sampling_frequency"].value = str(int(FS)); rx.attrs["rf_bandwidth"].value = str(int(FS)); rx.attrs["gain_control_mode"].value = "manual"
    for c in ("voltage0", "voltage1"): rxd.find_channel(c, False).enabled = True
    w = np.hanning(N); f = np.fft.fftshift(np.fft.fftfreq(N, 1 / FS))
    print("  %8s %5s %9s %10s %9s %12s %7s %8s" % ("line MHz", "gain", "inj dBm", "line dBFS", "conv dB", "floor dBm/Hz", "peak", "off Hz"), flush=True)
    for fl in LINES:
        rxlo.attrs["frequency"].value = str(int(fl * 1e6 + 0.3e6)); time.sleep(0.2)
        for g in a.gains:
            rx.attrs["hardwaregain"].value = str(g); time.sleep(0.15)
            buf = iio.Buffer(rxd, 1 << 16, False); [buf.refill() for _ in range(2)]; xs = []
            for _ in range(12): buf.refill(); d = np.frombuffer(buf.read(), dtype=np.int16).astype(np.float32); xs.append((d[0::2] + 1j * d[1::2]) / 2048)
            del buf; x = np.concatenate(xs); k = len(x) // N
            P = np.fft.fftshift(np.median(np.abs(np.fft.fft(x[:k * N].reshape(k, N) * w, axis=1)) ** 2, axis=0))  # MEDIAN over segments (Caleb 2026-10-06): a MEAN let one impulse (a 1 Hz PEROUT edge) lift every bin, and made the /ln2 below a +1.59 dB bias (ln2 converts the median of ONE exponential bin to its mean; a mean of k segments has no such skew). Records made with the mean version: subtract 1.59 dB from every floor/NF.
            mask = (np.abs(f) > 10e3) & (np.abs(f) < 0.8 * FS / 2)
            for off in (-1.25e6, 1.25e6, -2.5e6, 2.5e6): mask &= np.abs(f - (-0.3e6 + off)) > 30e3
            mask &= np.abs(f + 0.3e6) > 30e3
            pn = np.median(P[mask]) / math.log(2); pk = float(np.max(np.abs(x)))
            if a.floor_only:
                c = conv[(fl, g)]; n0_dbfs_hz = 10 * math.log10(pn / ((w ** 2).sum() * FS))
                floor = n0_dbfs_hz - c["conv_db"]; rows.append({"line_mhz": fl, "gain": g, "floor_1hz_dbm_hz": floor, "floor_comb_dbm_hz": c["floor_dbm_hz"]})
                print("  %8.2f %5.0f %9s %10s %9s %12.1f %7.3f %8s   (with comb: %.1f)" % (fl, g, "", "", "", floor, pk, "", c["floor_dbm_hz"]), flush=True); continue
            win = np.abs(f + 0.3e6) < 20e3; kk = int(np.flatnonzero(win)[np.argmax(P[win])]); pl = P[kk - 3:kk + 4].sum()
            ldb = 10 * math.log10(pl / (w ** 2).sum() / N); snr = 10 * math.log10(pl / pn); floor = LV[fl] - snr - 10 * math.log10(FS / N); foff = float(f[kk] + 0.3e6)
            rows.append({"line_mhz": fl, "gain": g, "inj_dbm": LV[fl], "line_dbfs": ldb, "conv_db": ldb - LV[fl], "floor_dbm_hz": floor, "peak": pk, "line_off_hz": foff})
            print("  %8.2f %5.0f %9.2f %10.2f %9.2f %12.1f %7.3f %+8.0f" % (fl, g, LV[fl], ldb, ldb - LV[fl], floor, pk, foff), flush=True)
    rx.attrs["gain_control_mode"].value = "slow_attack"
fn = os.path.expanduser("~/combprove/plutouhf-%s-%s.json" % ("floor" if a.floor_only else "conv", time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump({"injected": inj, "rows": rows}, open(fn, "w"), indent=1); print("  saved", fn)
