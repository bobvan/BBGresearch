#!/usr/bin/env python3
"""Independent sign check for the dongle clock scale: the ATSC ch22 pilot in TUNER mode (same 28.8 MHz crystal
clocks LO and ADC) at 2 Hz resolution on the retained raw. True pilot = 518,309,440.6 Hz * (1 - 1.135e-6)
(X310 GPS-referenced control -588.23 Hz, 2026-08-31, the station drifts ~0.02 ppb/h). eps_d = f_true/f_app - 1."""
import json, os, sys, numpy as np
F_TRUE = 518309440.6 * (1 - 588.23 / 518309440.6)
for d in sys.argv[1:]:
    rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    caps = [r for r in rows if r.get("kind") == "cap" and r.get("label") == "ATSC ch22" and "raw" in r and r["t"] < 1790566587][:60]
    eps = []
    for r in caps:
        u = np.fromfile(os.path.join(d, r["raw"]), np.uint8).astype(np.float32); x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
        n = x.size; X = np.fft.fftshift(np.fft.fft(x * np.hanning(n).astype(np.float32))); f = r["fc_hz"] + np.fft.fftshift(np.fft.fftfreq(n, 1 / r["rate_hz"])); db = 20 * np.log10(np.abs(X) + 1e-12)
        w = np.abs(f - 518309440.6) <= 30e3; idx = np.nonzero(w)[0]; j = idx[np.argmax(db[idx])]
        if db[j] - np.median(db[w]) < 15: continue
        y0, y1, y2 = db[j-1], db[j], db[j+1]; dd = 0.5 * (y0 - y2) / (y0 - 2*y1 + y2) if (y0 - 2*y1 + y2) else 0
        fa = f[j] + dd * (r["rate_hz"] / n); eps.append(F_TRUE / fa - 1)
    e = np.array(eps) * 1e6
    print(f"{d}: n {len(e)}  eps_d (dongle crystal, + = FAST) median {np.median(e):+.3f} ppm  sd {e.std():.3f}  p10 {np.percentile(e,10):+.3f} p90 {np.percentile(e,90):+.3f}")
