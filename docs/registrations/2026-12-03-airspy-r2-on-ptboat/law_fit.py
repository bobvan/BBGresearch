#!/usr/bin/env python3
"""Even/odd law of a 10 MHz square from two airspy_baseline records (offsets -1 and +2 MHz).  Reads files only."""
import json, glob, math, os, sys, numpy as np
D = os.path.dirname(os.path.abspath(__file__)); C = 15e-12
loss = lambda f: 10 * math.log10(1 + (1 / (2 * math.pi * f * C) / 100) ** 2)
def read(lab, off):
    r = json.load(open(sorted(glob.glob(os.path.join(D, "airspy-ptboat10M_law_%s-*.json" % lab)))[-1])); out = {}
    for t in r["tunes"]:
        h = round((t["tune"] - off) / 1e7) * 10
        near = [p for f, p in t.get("spurs", []) if abs(f - (h * 1e6 - t["tune"])) < 3000]
        out[h] = (near[0] if near else None, t["peak_frac"], t["clip_frac"], t["floor_dbfs_hz"])
    return out
a, b = read("offm1", 1e6), read("offp2", -2e6)
print(" MHz | off -1   off +2  | diff | peak  railed | used")
lvl = {}
for h in sorted(a):
    x, y = a[h][0], b[h][0]; ok = x is not None and y is not None and abs(x - y) <= 2.0 and max(a[h][2], b[h][2]) == 0
    f = lambda v: "%6.1f" % v if v is not None else "  none"
    print("%4d | %s  %s | %s | %.3f %.0e | %s" % (h, f(x), f(y), "%4.1f" % (x - y) if None not in (x, y) else "  - ", max(a[h][1], b[h][1]), max(a[h][2], b[h][2]), "yes" if ok else "NO"))
    if ok: lvl[h] = (x + y) / 2 + loss(h * 1e6)          # source-referred, dBFS + path loss
print("\neven harmonic vs the mean of its odd neighbors (capacitor loss removed):")
F, R = [], []
for h in sorted(lvl):
    if (h // 10) % 2 == 0 and h - 10 in lvl and h + 10 in lvl:
        r = lvl[h] - (lvl[h - 10] + lvl[h + 10]) / 2; F.append(h * 1e6); R.append(r)
        print("  %3d MHz: %6.1f dB   (as an edge displacement: %.0f ps)" % (h, r, math.atan(10 ** (r / 20)) / (math.pi * h * 1e6) * 1e12))
if len(F) >= 3:
    X = np.log10(F); A = np.vstack([X, np.ones(len(X))]).T; (m, c), res, *_ = np.linalg.lstsq(A, np.array(R), rcond=None)
    fit = A @ np.array([m, c]); sd = math.sqrt(np.sum((np.array(R) - fit) ** 2) / max(len(F) - 2, 1)); se = sd / math.sqrt(np.sum((X - X.mean()) ** 2))
    print("\nfit over %d even harmonics, %d to %d MHz: slope %.1f dB per decade = exponent %.2f +- %.2f (residual sd %.1f dB)" % (len(F), F[0] / 1e6, F[-1] / 1e6, m, m / 20, se / 20, sd))
    print("odd-line levels, source-referred, relative to 1/n from 30 MHz:", " ".join("%d:%+.1f" % (h, lvl[h] - lvl[30] + 20 * math.log10(h / 30)) for h in sorted(lvl) if (h // 10) % 2 and 30 in lvl))
