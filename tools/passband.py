#!/usr/bin/env python3
"""Passband shape of a tuner-mode RTL dongle with a broadband noise input.  Per (tune, gain, rate): 3 s capture, averaged
periodogram (4096-pt Hann segments), saved full PSD in dBFS/bin.  Usage: passband.py <serial> <label>"""
import sys, os, time, json
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl, serial_of, _lib
SER, label = sys.argv[1], sys.argv[2]; NS = 4096
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}
fn = os.path.expanduser("~/combprove/passband-%s-%s-%s.json" % (SER, label, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
out = {"serial": SER, "label": label, "nseg": NS, "runs": []}
with radio("caleb", "passband shape: " + label, device=f"rtl-{SER}"):
    for rate in (2.048e6, 2.4e6):
        for tune in (100e6, 161e6, 301e6, 521e6):
            for g in (3.7, 14.4):
                RX = Rtl(index=found[SER], rate=rate, freq=tune, direct=0, gain=g)
                try: x = RX.capture(int(rate * 3.0))[0][int(rate * 0.1):]
                finally: RX.close()
                w = np.hanning(NS); k = len(x) // NS
                P = np.mean(np.abs(np.fft.fft(x[:k * NS].reshape(k, NS) * w, axis=1)) ** 2, axis=0)
                P = np.fft.fftshift(P) / (w ** 2).sum() / NS; db = 10 * np.log10(P + 1e-30)
                f = np.fft.fftshift(np.fft.fftfreq(NS, 1 / rate))
                mid = (np.abs(f) > 20e3) & (np.abs(f) < 0.2 * rate / 2)
                out["runs"].append({"rate": rate, "tune": tune, "gain": g, "psd_dbfs_bin": [round(float(v), 2) for v in db], "mid_median": float(np.median(db[mid])), "peak": float(np.max(np.abs(x)))})
                print("  rate %.3f tune %5.0f MHz gain %4.1f: mid %.2f dBFS/bin, peak %.3f" % (rate / 1e6, tune / 1e6, g, np.median(db[mid]), np.max(np.abs(x))), flush=True)
                json.dump(out, open(fn, "w"))
print("  saved", fn, flush=True)
