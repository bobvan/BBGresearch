#!/usr/bin/env python3
"""Part 4 (AMENDMENT-2, -3): ATSC 3.0 RF12 plateau test, per the frozen statistic.
usage: part4_rf12.py DIR LABEL   (reads LABEL_tv*.u8 + .json, 2.4 MS/s)
PSD in 100 kHz bins (Welch), inner +-0.9 MHz of each tune only, stitched. Channel level L = median of the bins in the
channel's inner 5 MHz minus the median of the 2 lowest-median 1 MHz spans in 192-216 MHz. Occupied width = span of bins
>= floor + 1.5 dB inside the channel (contiguous run containing the channel centre)."""
import sys, json, glob, os
import numpy as np
from scipy.signal import welch

d, lab = sys.argv[1], sys.argv[2]
fs = 2.4e6; nper = 24  # 100 kHz bins
freqs, pows = [], []
info = {}
for f in sorted(glob.glob(os.path.join(d, f"{lab}_tv*.u8"))):
    meta = json.load(open(f[:-3] + ".json"))
    x = np.fromfile(f, np.uint8).astype(np.float32) - 127.5
    z = (x[0::2] + 1j * x[1::2])[int(fs):]           # drop the first second
    fr, p = welch(z, fs=fs, nperseg=nper, return_onesided=False, detrend=False, average="median")
    keep = np.abs(fr) <= 0.9e6
    fc = meta["segment"]["fc"]
    freqs.append(fc + fr[keep]); pows.append(10 * np.log10(p[keep]))
    info[f"{fc/1e6:.0f}"] = dict(gain=meta["gain_used"], peak=round(meta["peak"], 3), clip=meta["clip_frac"],
                                 void=meta["peak"] >= 0.9)
F = np.concatenate(freqs); P = np.concatenate(pows); o = np.argsort(F); F, P = F[o], P[o]
# floor: 1 MHz spans 192..216
spans = [(a, a + 1e6) for a in np.arange(192e6, 216e6, 1e6)]
med = [(np.median(P[(F >= a) & (F < b)]), a) for a, b in spans if np.sum((F >= a) & (F < b)) >= 3]
med.sort(); floor = float(np.median(np.concatenate([P[(F >= a) & (F < a + 1e6)] for _, a in med[:2]])))
res = dict(floor_db=floor, floor_spans_MHz=[a / 1e6 for _, a in med[:2]], tunes=info)
for ch, lo in (("RF10", 192e6), ("RF11", 198e6), ("RF12", 204e6), ("RF13", 210e6)):
    inner = (F >= lo + 0.5e6) & (F <= lo + 5.5e6)
    L = float(np.median(P[inner]) - floor) if inner.sum() else None
    ch_bins = (F >= lo) & (F <= lo + 6e6)
    Fc, Pc = F[ch_bins], P[ch_bins] - floor
    width = None
    if len(Fc):
        above = Pc >= 1.5; c = np.argmin(np.abs(Fc - (lo + 3e6)))
        if above[c]:
            i = j = c
            while i > 0 and above[i - 1]: i -= 1
            while j < len(Fc) - 1 and above[j + 1]: j += 1
            width = float(Fc[j] - Fc[i] + 0.1e6)
    res[ch] = dict(L_db=None if L is None else round(L, 2), width_MHz=None if width is None else round(width / 1e6, 2),
                   n_bins=int(inner.sum()))
L = lambda c: res[c]["L_db"]
c1 = (L("RF10") or -99) >= 3 or (L("RF13") or -99) >= 3
res["C1"] = c1
if c1:
    res["V5"] = (L("RF12") or -99) >= 3
    w = res["RF12"]["width_MHz"]; res["V6"] = w is not None and 5.5 <= w <= 6.0
    res["V7"] = (L("RF12") or -99) >= (L("RF13") or -99)
else:
    res["verdict"] = "VOID (control failed)"
np.savez(os.path.join(d, f"{lab}_part4_psd.npz"), F=F, P=P)
print(json.dumps(res, indent=1))
