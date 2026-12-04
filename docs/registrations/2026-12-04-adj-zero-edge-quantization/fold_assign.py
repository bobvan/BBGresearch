#!/usr/bin/env python3
"""Assign the folded comb spectrum's peaks to ladders (Caleb, 2026-12-04). Reads FILE.fold.npy from fold_parity.py.
Ladders, all in the 64 kHz fold (bins of 4 Hz): base 32 kHz (ODD harmonics) or 0 (EVEN), orders m integer or m + 1/2,
positions base + order x f_m + D. f_m and D are fitted (f_m near the value from the servo's adj; |D| < 300 Hz) by
maximizing the summed power of the odd-integer ladder. Reports each ladder's strongest order and its summed power
(linear, over orders -12..12, each as the max within +-8 Hz, floor-subtracted), in dB re the odd-integer ladder."""
import sys, numpy as np
d = np.load(sys.argv[1]); fm0 = float(sys.argv[2]) if len(sys.argv) > 2 else 10418.0; bw = 4.0; nb = len(d); lin = 10 ** (d / 10) - 1.0
def at(pos):
    i = int(round((pos % 64000.0) / bw - 0.5)); idx = [(i + k) % nb for k in (-2, -1, 0, 1, 2)]; return max(lin[idx].max(), 0.0)
def ladder(base, half, fm, D):
    return [(m + (0.5 if half else 0.0), at(base + (m + (0.5 if half else 0.0)) * fm + D)) for m in range(-12, 13)]
best = (0, None, None)
for fm in np.arange(fm0 - 60, fm0 + 60, 0.5):
    for D in np.arange(-300, 301, 4.0):
        s = sum(p for _, p in ladder(32000.0, False, fm, D))
        if s > best[0]: best = (s, fm, D)
_, fm, D = best; print("  fitted f_m %.1f Hz, common offset D %+.0f Hz" % (fm, D)); ref = None
for name, base, half in (("ODD, integer orders", 32000.0, False), ("EVEN, integer orders", 0.0, False), ("ODD, half orders", 32000.0, True), ("EVEN, half orders", 0.0, True)):
    L = ladder(base, half, fm, D); tot = sum(p for _, p in L); o, pk = max(L, key=lambda t: t[1]); ref = tot if ref is None else ref
    print("  %-22s summed %+6.1f dB re odd-integer; strongest order %+5.1f at %.1f dB over the fold floor; orders within 10 dB of it: %s" % (
        name, 10 * np.log10(tot / ref + 1e-12), o, 10 * np.log10(pk + 1e-12), [m for m, p in L if p > pk / 10]))
