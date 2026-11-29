#!/usr/bin/env python3
"""Score the hourly PSIP track (REGISTRATION 7b1be80f). e = stated UTC - arrival, per pass per station."""
import json, glob, os, numpy as np, time
P = sorted(d for d in glob.glob("out/2026*") if os.path.isdir(d)); CH = [19, 21, 22, 23, 24, 25, 26, 27, 32, 33, 35, 36]
E = {c: {} for c in CH}; OFF = {c: set() for c in CH}; DEC = {c: 0 for c in CH}; RNG = {c: [] for c in CH}
for i, p in enumerate(P):
    for c in CH:
        try: r = json.load(open(f"{p}/out_ch{c}.json"))
        except Exception: continue
        rs = r.get("rs") or {}
        if rs.get("clean", 0) > 0: DEC[c] += 1
        st = [s for s in (r.get("stt") or []) if s.get("crc_ok")]
        if not st: continue
        e = [s["error_s"] for s in st]; E[c][i] = e[0]; RNG[c].append(max(e) - min(e)); OFF[c] |= {s["gps_utc_offset"] for s in st}
print(f"passes {len(P)}: {os.path.basename(P[0])} .. {os.path.basename(P[-1])}")
# ours or theirs: change of e between consecutive passes, per station; the median over stations of each pass's change
ch_ok = [c for c in CH if len(E[c]) >= 8]; common = []
for i in range(1, len(P)):
    d = [E[c][i] - E[c][i - 1] for c in ch_ok if i in E[c] and i - 1 in E[c]]
    if len(d) >= 4: common.append((i, float(np.median(d)), len(d)))
cm = np.array([x[1] for x in common]); print(f"common-mode test: median over stations of each pass-to-pass change: largest {1e3*np.abs(cm).max():.1f} ms, sd {1e3*cm.std():.1f} ms over {len(cm)} pass pairs; flagged (>20 ms): {[(os.path.basename(P[i]), round(1e3*v)) for i, v, n in common if abs(v) > 0.02]}")
print("RF | passes decoded (any RS-clean block) | passes with a table | e median (s) | range over the day (ms) | within-pass range of e (ms, median) | leap count | class")
for c in CH:
    if not E[c]: print(f"{c:2d} | {DEC[c]:2d} | 0 | — | — | — | — | not classed (no table decoded)"); continue
    idx = sorted(E[c]); e = np.array([E[c][i] for i in idx]); t = np.array(idx, float) * 3600.0; med = np.median(e)
    steps = [(os.path.basename(P[idx[k + 1]])[9:13] + "Z", round(float(e[k + 1] - e[k]), 3)) for k in range(len(e) - 2) if abs(e[k + 1] - e[k]) > 0.2 and abs(e[k + 2] - e[k]) > 0.2]
    cls = "not classed (< 8 passes)"
    if len(e) >= 8:
        if np.all(np.abs(e - med) <= 0.05): cls = "CONSTANT"
        elif steps: cls = "STEPS " + str([(a, b, "whole s" if abs(b - round(b)) < 0.02 else "") for a, b in steps[:5]])
        else:
            co, cov = np.polyfit(t, e, 1, cov=True); cls = (f"DRIFTS {co[0]*1e6:+.2f} +- {np.sqrt(cov[0,0])*1e6:.2f} ppm" if abs(co[0]) >= 3 * np.sqrt(cov[0, 0]) else f"WANDERS over {1e3*(e.max()-e.min()):.0f} ms")
    print(f"{c:2d} | {DEC[c]:2d} | {len(e):2d} | {med:+8.3f} | {1e3*(e.max()-e.min()):7.0f} | {1e3*np.median(RNG[c]):6.0f} | {sorted(OFF[c])} | {cls}")
