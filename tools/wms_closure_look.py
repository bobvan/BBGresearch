# Usage: python3 tools/wms_closure_look.py <ignored> <capture.cs16> <sidecar.json>   (first argument kept for the archive copies' call shape)
"""Closure look at one capture: solve, then per-X comb-at-X residuals against the bridge, block by block, and test 4 both ways.
BLIND: prints only verdicts, durations, sample counts, ns differences.  No PHC absolute time, no host time, no slot index."""
import os, sys, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'bbg')); import wms
mm, side = wms.load_capture(sys.argv[2], sys.argv[3]); fs = side["rate_hz"]
T = side.get("transfers") or {}; segs = side["segments"]
if T and any(k.startswith("drop") for k in T):
    kd = [k for k in T if k.startswith("drop")][0]; ca = T["count_after"]; dr = T[kd]
    hits = [(int(ca[i]), int(dr[i])) for i in range(len(dr)) if dr[i]]
    def seg_of(n): return next((f"{g['role']}{g['i']}" for g in segs if g["start"] <= n < g["end"]), "between")
    print("reported drops (count_after, dropped, segment):", [(c, d, seg_of(c)) for c, d in hits][:30], "total", sum(d for _, d in hits))
print("segments:", [(g["role"], g["i"], round(g["fc_hz"] / 1e6, 3), g["start"], g["end"]) for g in segs])
rec = wms.solve(mm, side); print("verdict", rec["verdict"], rec["why"]); print("transport steps", [round(s) for s in rec["transport_steps_samples"]])
t3 = rec["tests"]["3_pps_vs_comb"]["pairs"]; print("test3", [(p["q"], round(p["gap_samples"], 2), round(p["tol_samples"], 1)) for p in t3])
print("test4 as written", [(p["q"], round(p["closure_ns"], 1)) for p in rec["tests"]["4_closure"]["triples"]])
for x in rec["x"]:
    if x.get("retune_correction"): print("X", x["i"], "retune_correction", {k: x["retune_correction"][k] for k in ("method", "samples", "discriminator", "lost_at") if k in x["retune_correction"]})
qf = [q.get("anchor") or q.get("fit") or q for q in rec["q"]]; qf = [f for f in qf if all(k in f for k in ("p", "t0", "t1", "t_mid"))]
print("Q fits:", [(round(f["t1"] - f["t0"], 2), "s; rms", round(f["rms_ns"], 2), "ns; coh", round(f["coh"], 3), "; end rate ppb", round(wms.q_eval(f, f["t1"])[1] * 1e9, 2), "start rate ppb", round(wms.q_eval(f, f["t0"])[1] * 1e9, 2)) for f in qf])
# test 4 three ways on EVERY consecutive pair: one-sided from the left, one-sided from the right, trapezoid
for fa, fb in zip(qf, qf[1:]):
    pa, ra = wms.q_eval(fa, fa["t1"]); pb, rb = wms.q_eval(fb, fb["t0"]); h = fb["t0"] - fa["t1"]
    w = lambda d: ((d + wms.CELL / 2) % wms.CELL - wms.CELL / 2) * 1e9
    print(f"gap {h:.2f} s: closure left-rate {w(pb - (pa + ra * h)):+.1f} ns, right-rate {w(pb - (pa + rb * h)):+.1f} ns, trapezoid {w(pb - (pa + 0.5 * (ra + rb) * h)):+.1f} ns; rate change across gap {(rb - ra) * 1e9:+.2f} ppb")
# per-block comb-at-X residuals against the Hermite bridge, for each X, best family
src = wms.source(mm); st = int(wms.SETTLE_S * fs)
for x, g in zip(rec["x"], [s for s in side["segments"] if not (s.get("role") or "").upper().startswith("Q")]):
    if not x.get("comb_at_x"): print("X", x["i"], "no comb_at_x"); continue
    a, b = g["start"] + st, g["end"]; o = x["offset_samples"]
    prev = [q for q in qf if q["t1"] <= (a + o) / fs][-1]; nxt = [q for q in qf if q["t0"] >= (b + o) / fs][0]
    r_x = 0.5 * (prev.get("fold_r", 1.0) + nxt.get("fold_r", 1.0))           # the rate-aware fold (wms 2026-12-20-rate-fold)
    H, _ = wms.hermite(prev, nxt); s_ = wms.fine_series(src, a, b, o, fs, x["comb_at_x"]["family_off_hz"], r=r_x)
    t = s_[:, 0] / fs; d = (s_[:, 1] - np.array([H(tt) for tt in t]) + wms.CELL / 2) % wms.CELL - wms.CELL / 2
    dm = np.angle(np.mean(np.exp(2j * np.pi * d / wms.CELL))) * wms.CELL / (2 * np.pi); d = dm + ((d - dm + wms.CELL / 2) % wms.CELL - wms.CELL / 2); d *= 1e9
    tt = t - t[0]; ok = s_[:, 2] >= 0.5
    p1 = np.polyfit(tt[ok], d[ok], 1); p2 = np.polyfit(tt[ok], d[ok], 2); r2 = d[ok] - np.polyval(p2, tt[ok])
    nb = max(1, ok.sum() // 10); binned = [round(float(np.median(d[ok][i * nb:(i + 1) * nb])), 1) for i in range(ok.sum() // nb)]
    print(f"X {x['i']} fc {g['fc_hz'] / 1e6:.3f} MHz, {tt[-1]:.1f} s, {ok.sum()}/{len(d)} blocks coh>=0.5 (median coh {np.median(s_[:, 2]):.3f}): D median {np.median(d[ok]):+.1f} ns, sd {d[ok].std():.1f}; "
          f"linear slope {p1[0]:+.2f} ns/s; quadratic bow coefficient {p2[0]:+.3f} ns/s^2 (midpoint sag {-p2[0] * (tt[-1] / 2) ** 2:+.1f} ns), residual sd after quadratic {r2.std():.1f} ns")
    print("   D by tenths of the excursion (ns):", binned)
