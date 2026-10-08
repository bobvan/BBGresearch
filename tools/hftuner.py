#!/usr/bin/env python3
"""Direct-sampling (Q) passband + level map with a broadband noise input.  Tunes 0.5-14 MHz, 2.048 MS/s, 3 s, 4096-pt Hann
periodogram.  Per tune: centre level (dBFS/bin), passband bands, peak, rail fraction; full PSD saved.  Usage: dspassband.py <serial> <label>"""
import sys, os, time, json
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl, serial_of, _lib
SER, label = sys.argv[1], sys.argv[2]; GAIN = float(sys.argv[3]); NS = 4096; RATE = 2.048e6
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}
fn = os.path.expanduser("~/combprove/dspassband-%s-%s-%s.json" % (SER, label, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
out = {"serial": SER, "label": label, "rate": RATE, "nseg": NS, "runs": []}
f = np.fft.fftshift(np.fft.fftfreq(NS, 1 / RATE))
with radio("caleb", "HF via tuner (upconverter): " + label, device=f"rtl-{SER}"):
    print("  tune MHz  centre dBFS/bin  10-50%  50-70%  70-80%  80-90%  90-100%   peak   rails", flush=True)
    for tune in (0.5e6, 1e6, 2e6, 3e6, 4e6, 5e6, 6e6, 7e6, 8e6, 9e6, 10e6, 11e6, 12e6, 13e6, 14e6):
        RX = Rtl(index=found[SER], rate=RATE, freq=tune, direct=0, gain=GAIN)
        try: x, rep = RX.capture(int(RATE * 3.0))
        finally: RX.close()
        if x is None: print("  %5.1f  no samples %s" % (tune / 1e6, {k: rep[k] for k in ("received", "callbacks")}), flush=True); continue
        x = x[int(RATE * 0.1):]; w = np.hanning(NS); k = len(x) // NS
        P = np.fft.fftshift(np.mean(np.abs(np.fft.fft(x[:k * NS].reshape(k, NS) * w, axis=1)) ** 2, axis=0)) / (w ** 2).sum() / NS
        s = 10 * np.log10(P + 1e-30); mid = (np.abs(f) > 20e3) & (np.abs(f) < 0.1 * RATE / 2); ref = float(np.median(s[mid]))
        def band(a, b): m = (np.abs(f) >= a * RATE / 2) & (np.abs(f) < b * RATE / 2); return float(np.median(s[m]) - ref)
        i8 = np.round(np.concatenate([x.real, x.imag]) * 127.5); rails = float(np.mean(np.abs(i8) >= 127)); pk = float(np.max(np.abs(x)))
        b = [band(0.1, 0.5), band(0.5, 0.7), band(0.7, 0.8), band(0.8, 0.9), band(0.9, 0.99)]
        out["runs"].append({"tune": tune, "centre_dbfs_bin": ref, "bands": b, "peak": pk, "rails": rails, "psd": [round(float(v), 2) for v in s]})
        print("  %5.1f   %12.2f   %+6.2f  %+6.2f  %+6.2f  %+6.2f  %+6.2f   %5.3f  %.1e" % (tune / 1e6, ref, *b, pk, rails), flush=True)
        json.dump(out, open(fn, "w"))
print("  saved", fn, flush=True)
