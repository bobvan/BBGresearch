#!/usr/bin/env python3
"""Co-drift test on run1_anchor.jsonl: do the comb lines' Δf_LO and the pilot's apparent offset
drift TOGETHER (slope +1: comb shares the direct RF path) or OPPOSITE (slope −1: image through the
mixer)? Reports slope, r, n, and the displacement's stability. Partial files are labelled partial."""
import json, sys, numpy as np
rows = [json.loads(l) for l in open(sys.argv[1])]
TS2PHC = sys.argv[2] if len(sys.argv) > 2 else None      # optional: "epoch ppb" per line from journalctl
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
# --- F: the grid-indexed pilot is pilot_true - m*f_m(t); f_m rides the servo correction adj(t).
# With T_edge = 16 ns, f_m = 32000*frac(0.125 + 1953.125*adj) -> df_m/dadj = 62.5 Hz/ppm -> grid-indexed
# moves -m*62.5 = -500 Hz/ppm of adj. That is a PREDICTION from the servo's own log, not a fit.
T = np.array([r.get("t_block", r.get("t", 0)) for r in rows])
if TS2PHC:
    log = np.array([[float(a), float(b)] for a, b in (l.split() for l in open(TS2PHC) if l.strip())])
    # CONVENTIONS PINNED (lead, from linuxptp 4.2 ts2phc.c and Caleb's ADJ_FREQUENCY measurement):
    #   * the journal PRINTS the NEGATIVE of what it applies -> applied = -printed
    #   * a positive applied adj SPEEDS the clock: increment = tick*(1+adj), so N_eff = P/(tick*(1+adj)) -- DIVIDE
    # An earlier version used printed-sign adj with a multiply form; the two errors cancelled to the same number.
    adj_printed = np.interp(T, log[:, 0], log[:, 1]) * 1e-9
    adj = -adj_printed                                          # applied
    fm = 32000 * np.mod(1953.125 / (1.0 + adj), 1.0)             # P/T_16 = 31250/16 = 1953.125
    m = 8
    pred = -m * (fm - fm[0]); obsG = G - G[0]
    sl = float(np.polyfit(pred, obsG, 1)[0]) if np.ptp(pred) > 0.5 else float("nan")
    print(f"  SERVO -> GRID-INDEXED PREDICTION (F, m={m}, 16 ns edge behaviour, applied-sign adj, divide form): applied adj moved {(adj[-1]-adj[0])*1e9:+.0f} ppb over the run")
    print(f"     predicted f_m drift {fm[-1]-fm[0]:+.2f} Hz -> grid-indexed drift {pred[-1]:+.1f} Hz;  OBSERVED grid-indexed drift {obsG[-1]:+.1f} Hz;  regression slope obs/pred = {sl:+.2f} (F predicts +1)")
    print(f"     residual after removing the servo term: sd {np.std(obsG - pred, ddof=1):.1f} Hz (was {G.std(ddof=1):.1f} Hz raw)")
PF = np.array([r["pilot_F_off_hz"] for r in rows if "pilot_F_off_hz" in r])
if len(PF) == n and n >= 6:
    dF = PF[-1] - PF[0]
    print(f"  DRIFT TEST on the SAWTOOTH-CORRECTED pilot: apparent moved {dPp:+.1f} Hz, corrected moved {dF:+.1f} Hz -> ratio {dF/dPp:+.2f}  (shared RF path -> 0; post-LO -> +1; image -> +2)")
print(f"  grid-indexed pilot: median {np.median(G):+.1f} Hz sd {G.std(ddof=1):.2f}   even−odd {np.median(EV):+.2f} ± {EV.std(ddof=1):.2f} dB   r−1 {np.median(R):+.4f} ± {R.std(ddof=1):.4f} ppm")
