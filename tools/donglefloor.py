#!/usr/bin/env python3
"""Receiver-only floor: SDP0 driven at 1 Hz (no UHF energy), same tunes/gains as dongleuhf.py; floor dBFS/Hz -> dBm/Hz via that
run's conversion gain.  Usage: donglefloor.py <serial>"""
import sys, os, time, json, math, glob
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl, serial_of, _lib
SER = sys.argv[1]; RATE = 2.048e6; N = 1 << 18
ref = json.load(open(sorted(glob.glob(os.path.expanduser("~/combprove/dongleuhf-%s-*.json" % SER)))[-1]))
conv = {(r["line_mhz"], r["gain_nom"]): r["conv_db"] for r in ref["rows"]}; floorc = {(r["line_mhz"], r["gain_nom"]): r["floor_dbm_hz"] for r in ref["rows"]}
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}
rows = []
with radio("caleb", "receiver-only floor (SDP0 at 1 Hz)", device=f"rtl-{SER}"):
    print("  %8s %6s %14s %14s %8s" % ("line MHz", "gain", "floor 1 Hz", "floor w/ comb", "diff"), flush=True)
    for (fl, g) in sorted(conv):
        RX = Rtl(index=found[SER], rate=RATE, freq=fl * 1e6 + 0.3e6, direct=0, gain=g)
        try: x = RX.capture(int(RATE * 0.6))[0][int(RATE * 0.08):]
        finally: RX.close()
        w = np.hanning(N); P = np.abs(np.fft.fftshift(np.fft.fft(x[:N] * w))) ** 2; f = np.fft.fftshift(np.fft.fftfreq(N, 1 / RATE))
        mask = (np.abs(f) > 10e3) & (np.abs(f) < 0.8 * RATE / 2)
        pn = np.median(P[mask]) / math.log(2)                                      # mean noise-bin power
        n0_dbfs_hz = 10 * math.log10(pn / (w ** 2).sum() / N / (RATE / N) * (RATE / N) / RATE * N / 1.0) if False else 10 * math.log10(pn / ((w ** 2).sum() * RATE))
        fl_dbm = n0_dbfs_hz - conv[(fl, g)]
        rows.append({"line_mhz": fl, "gain_nom": g, "floor_1hz_dbm_hz": fl_dbm, "floor_comb_dbm_hz": floorc[(fl, g)]})
        print("  %8.2f %6.1f %14.1f %14.1f %+8.1f" % (fl, g, fl_dbm, floorc[(fl, g)], fl_dbm - floorc[(fl, g)]), flush=True)
fn = os.path.expanduser("~/combprove/donglefloor-%s-%s.json" % (SER, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump(rows, open(fn, "w"), indent=1); print("  saved", fn)
