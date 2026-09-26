#!/usr/bin/env python3
"""Co-drift test on run1_anchor.jsonl: do the comb lines' Δf_LO and the pilot's apparent offset
drift TOGETHER (slope +1: comb shares the direct RF path) or OPPOSITE (slope −1: image through the
mixer)? Reports slope, r, n, and the displacement's stability. Partial files are labelled partial."""
import json, sys, numpy as np
rows = [json.loads(l) for l in open(sys.argv[1])]
rows = [r for r in rows if "pilot_app_off_hz" in r and r.get("validated", 0) >= 40]
rows.sort(key=lambda r: r["file"])
L = np.array([r["df_LO_hz"] for r in rows]); Pp = np.array([r["pilot_app_off_hz"] for r in rows])
G = np.array([r["pilot_off_hz"] for r in rows]); EV = np.array([r["lvl_even_db"] - r["lvl_odd_db"] for r in rows])
R = np.array([r["r_ppm"] for r in rows]); D = L - Pp
n = len(rows)
print(f"{n} blocks ({'PARTIAL' if n < 30 else 'full'} run so far)")
print(f"  lines Δf_LO   : first {L[0]:+.1f}  last {L[-1]:+.1f}  drift {L[-1]-L[0]:+.1f} Hz  sd {L.std(ddof=1):.2f}")
print(f"  pilot apparent: first {Pp[0]:+.1f}  last {Pp[-1]:+.1f}  drift {Pp[-1]-Pp[0]:+.1f} Hz  sd {Pp.std(ddof=1):.2f}")
print(f"  displacement (lines − pilot): median {np.median(D):+.1f} Hz  sd {D.std(ddof=1):.2f}   <- stable if they co-drift")
if n >= 6:
    dL = L - L.mean(); dP = Pp - Pp.mean()
    slope = float(np.polyfit(dP, dL, 1)[0]); r = float(np.corrcoef(dP, dL)[0, 1])
    # bootstrap the slope so the claim carries an error bar
    rng = np.random.default_rng(1); bs = []
    for _ in range(2000):
        i = rng.integers(0, n, n)
        if np.ptp(dP[i]) > 0: bs.append(np.polyfit(dP[i], dL[i], 1)[0])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    print(f"  lines-drift vs pilot-drift: slope {slope:+.2f} [95% {lo:+.2f}, {hi:+.2f}], r = {r:+.2f}")
    print(f"  H_direct (shared RF path) predicts +1;  H_image predicts −1;  post-LO injection predicts 0")
    print(f"  pilot motion available for the test: {np.ptp(Pp):.1f} Hz peak-to-peak  (need >> per-block scatter {Pp.std(ddof=1):.1f})")
# THE CLEANER TEST: the grid-indexed pilot = (apparent - lines Δf_LO)/r evaluated AT the pilot frequency.
# Shared direct path: LO drift cancels -> grid-indexed stays put while apparent moves.  Image: grid-indexed
# moves at ~2x the apparent.  Post-LO injection (lines do not see the LO): grid-indexed moves 1:1 with apparent.
dG = G[-1] - G[0]; dPp = Pp[-1] - Pp[0]
ratio = dG / dPp if abs(dPp) > 3 else float("nan")
print(f"  DRIFT TEST at the pilot frequency: apparent moved {dPp:+.1f} Hz, grid-indexed moved {dG:+.1f} Hz  ->  ratio {ratio:+.2f}")
print(f"     shared direct path -> 0 ;  image -> +2 ;  post-LO (comb bypasses the tuner LO) -> +1")
print(f"     grid-indexed sd over the run {G.std(ddof=1):.2f} Hz vs apparent p-p {np.ptp(Pp):.1f} Hz")
print(f"  grid-indexed pilot: median {np.median(G):+.1f} Hz sd {G.std(ddof=1):.2f}   even−odd {np.median(EV):+.2f} ± {EV.std(ddof=1):.2f} dB   r−1 {np.median(R):+.4f} ± {R.std(ddof=1):.4f} ppm")
