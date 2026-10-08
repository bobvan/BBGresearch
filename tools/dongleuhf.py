#!/usr/bin/env python3
"""Same-source UHF characterisation of a tuner-mode RTL dongle: TimeHat SDP0 1.25 MHz PEROUT -> 50 cm -> pad B -> DUT.
Injected line levels are read from the newest ~/combprove/injected-levels-1p25M-*.json (measured on the tinySA in the same path).
Per line and gain: conversion gain (line dBFS - injected dBm), noise floor dBm/Hz (line power / mean noise-bin power, bin width),
peak.  Usage: dongleuhf.py <serial>"""
import sys, os, time, json, math, glob, ctypes
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl, serial_of, _lib
SER = sys.argv[1]; RATE = 2.048e6; N = 1 << 18
inj = json.load(open(sorted(glob.glob(os.path.expanduser("~/combprove/injected-levels-1p25M-*.json")))[-1]))
LV = {float(k): v for k, v in inj["levels_dbm"].items()}
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}
def cap(tune, gain):
    RX = Rtl(index=found[SER], rate=RATE, freq=tune, direct=0, gain=gain)
    try: x = RX.capture(int(RATE * 0.6))[0]; g = RX.gain
    finally: RX.close()
    return x[int(RATE * 0.08):], g
def analyse(x, f_line):
    w = np.hanning(N); X = np.fft.fftshift(np.fft.fft(x[:N] * w)); P = np.abs(X) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(N, 1 / RATE)); win = np.abs(f - f_line) < 20e3
    k = int(np.flatnonzero(win)[np.argmax(P[win])]); pl = P[k - 3:k + 4].sum()
    mask = (np.abs(f - f[k]) > 30e3) & (np.abs(f) > 10e3) & (np.abs(f) < 0.8 * RATE / 2)
    for off in (-2.5e6, -1.25e6, 1.25e6, 2.5e6): mask &= np.abs(f - (f[k] + off)) > 30e3     # other comb lines
    pn = np.median(P[mask]) / math.log(2)
    return 10 * math.log10(pl / (w ** 2).sum() / N), 10 * math.log10(pl / pn), float(f[k] - f_line), float(np.max(np.abs(x)))
out = {"serial": SER, "injected": inj, "rows": []}
with radio("caleb", "same-source UHF characterisation", device=f"rtl-{SER}"):
    RX = Rtl(index=found[SER], rate=RATE, freq=300e6, direct=0, gain=0.0)
    nb = _lib.rtlsdr_get_tuner_gains(RX.dev, None); arr = (ctypes.c_int * nb)(); _lib.rtlsdr_get_tuner_gains(RX.dev, arr); RX.close()
    table = [v / 10 for v in arr]; pick = sorted(set(table[int(round(i * (len(table) - 1) / 7))] for i in range(8)))
    print("  %s gain table (%d): %s\n  using %s" % (SER, nb, table, pick), flush=True)
    print("  %8s %6s %9s %10s %10s %12s %7s %8s" % ("line MHz", "gain", "inj dBm", "line dBFS", "conv dB", "floor dBm/Hz", "peak", "off Hz"), flush=True)
    for fl in (161.25, 301.25, 521.25):
        for g in pick:
            x, grb = cap(fl * 1e6 + 0.3e6, g); ldb, snr, foff, pk = analyse(x, -0.3e6)
            floor = LV[fl] - snr - 10 * math.log10(RATE / N)
            row = {"line_mhz": fl, "gain_nom": g, "gain_rb": grb, "inj_dbm": LV[fl], "line_dbfs": ldb, "conv_db": ldb - LV[fl], "floor_dbm_hz": floor, "peak": pk, "line_off_hz": foff}
            out["rows"].append(row)
            print("  %8.2f %6.1f %9.2f %10.2f %10.2f %12.1f %7.3f %+8.0f" % (fl, g, LV[fl], ldb, ldb - LV[fl], floor, pk, foff), flush=True)
fn = os.path.expanduser("~/combprove/dongleuhf-%s-%s.json" % (SER, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump(out, open(fn, "w"), indent=1); print("  saved", fn)
