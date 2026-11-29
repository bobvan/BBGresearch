#!/usr/bin/env python3
"""Part 1 (REGISTRATION ce3442c8): NOAA channel levels, horizontal vs vertical.
usage: part1_noaa.py H.u8 V.u8   (240 kS/s at 162.475 MHz)
Per channel, per minute: P = 10 log10(mean PSD in +-7.5 kHz of the channel / median PSD of the band with every
+-10 kHz channel window excluded), Welch 1024 points; median over the minutes. G = P_V - P_H.
(V1) KWO39 162.550: G >= +10 dB. (V2) median G over channels with P_H >= 3 dB is >= +6 dB.
(V3, control) the band median itself moves by < 3 dB."""
import sys, json
import numpy as np
from scipy.signal import welch

FS, FC = 240000, 162.475e6
CH = [162.400, 162.425, 162.450, 162.475, 162.500, 162.525, 162.550]


def levels(path):
    x = np.fromfile(path, np.uint8).astype(np.float32) - 127.5
    z = x[0::2] + 1j * x[1::2]
    z = z[FS:]                                            # drop the first second
    per = FS * 60; out = []
    for m in range(len(z) // per):
        f, p = welch(z[m * per:(m + 1) * per], fs=FS, nperseg=1024, return_onesided=False, detrend=False)
        f = f + FC
        excl = np.zeros_like(f, bool)
        for c in CH:
            excl |= np.abs(f - c * 1e6) <= 10e3
        med = np.median(p[~excl])
        row = {f"{c:.3f}": float(10 * np.log10(np.mean(p[np.abs(f - c * 1e6) <= 7.5e3]) / med)) for c in CH}
        row["band_median_db"] = float(10 * np.log10(med))
        out.append(row)
    keys = out[0].keys()
    return {k: float(np.median([r[k] for r in out])) for k in keys}, len(out)


H, nH = levels(sys.argv[1]); V, nV = levels(sys.argv[2])
G = {c: V[c] - H[c] for c in H if c != "band_median_db"}
strong = [G[c] for c in G if H[c] >= 3.0]
res = dict(minutes=[nH, nV], P_H=H, P_V=V, G=G,
           V1=G["162.550"] >= 10.0, V2=(float(np.median(strong)) >= 6.0) if strong else None,
           V2_median_G=float(np.median(strong)) if strong else None, V2_n=len(strong),
           band_median_shift_db=V["band_median_db"] - H["band_median_db"],
           V3=abs(V["band_median_db"] - H["band_median_db"]) < 3.0)
print(json.dumps(res, indent=1))
