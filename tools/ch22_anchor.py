#!/usr/bin/env python3
"""Comb-referenced ATSC pilot from a raw block: anchor ONLY on fit-validated on-grid lines.

Rule (lead, 2026-09-26): never anchor on a fresh windowed argmax -- it grabs PM sidebands.
Use lines the grid fit validated (on-grid within tolerance of fitted S,b0, above the
discriminant), EITHER parity at UHF (even lines are populated there), indexed by absolute
n = nearest 32 kHz multiple. Then apparent = true*r + df_LO is a straight line across the
validated lines: slope r is the sample-clock scale, intercept df_LO the LO realisation
error. pilot_true = (pilot_app - df_LO)/r. Every intermediate is printed."""
import sys, os, json, glob
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combrun as cr
import combcompress as cc

COMB = 32000.0
A_PP_S = 16e-9            # SUB-SPACING constant = 2 x the 8 ns tick, NOT a 16 ns tick (corrected 2026-09-26).
                          # The received ladder is spaced f_m8/2 (a period-2 edge modulation of the 8 ns
                          # sawtooth), so order m counts sub-spacings: m = round(n*COMB*16e-9). The
                          # displacement m*f_m is identical under either description; the tick is 8 ns on
                          # both hosts -- which turned out (Caleb, 2026-09-27) to be ONE card that swapped
                          # hosts ~09-22; the 190/700 MHz order ladders decide it on their own.
NOM = 518309440.559
CONTROL = (-588.23, 4.0)          # X310 GPS-referenced, +-4 Hz (two hosts, one ref-correction)

def analyse(path, fc=519.0e6, rate=2.4e6, verbose=True):
    x = np.load(path)
    P, L, n = cr.zp_spectrum(x)
    nfft = len(P); binhz = rate / nfft; c0 = nfft // 2
    g = cc.fit_grid(P, fc, rate, nfft)
    if g is None:
        print("  fit_grid: None -- no comb grid found"); return None
    S, b0, nl, resid = g
    try: om = cc.on_and_mid(P, nfft, S, b0)
    except Exception as e: om = ("on_and_mid err", repr(e))
    tol_bins = 1500.0 / binhz
    rows = []
    kmax = int(1.15e6 / (S * binhz))
    for k in range(-kmax, kmax + 1):
        pred_bin = c0 + b0 + k * S
        want = fc + (pred_bin - c0) * binhz
        pk = cr.peak_at(P, L, n, fc, rate, want, 1500.0)   # < half the 4.46 kHz PM sideband spacing
        if not pk: continue
        off_bins = (pk["hz"] - want) / binhz
        if abs(off_bins) > tol_bins or pk["snr_db"] < 6.0: continue
        n_abs = int(round(pk["hz"] / COMB)); r1 = pk["hz"] - n_abs * COMB
        n2 = n_abs + (1 if r1 > 0 else -1); r2 = pk["hz"] - n2 * COMB
        rows.append((k, pk["hz"], pk["snr_db"], n_abs, r1, n2, r2, n_abs % 2))
    if len(rows) < 6:
        print(f"  only {len(rows)} validated lines"); return None
    resid_all = np.array([r[4] for r in rows]); med0 = float(np.median(resid_all))
    keep = np.abs(resid_all - med0) < 100.0                     # trim sideband grabs before fitting
    rows = [r for r, k in zip(rows, keep) if k]
    A = np.array([[r[3] * COMB, 1.0] for r in rows]); y = np.array([r[1] for r in rows])
    (rr, dflo), *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ [rr, dflo]
    n_trim = int((~keep).sum())
    odd = [r for r in rows if r[7] == 1]; even = [r for r in rows if r[7] == 0]
    pil = cr.peak_at(P, L, n, fc, rate, NOM, 20e3)
    out = {"file": os.path.basename(path), "S_bins": S, "b0_bins": b0, "fit_lines": nl, "fit_resid_bins": resid,
           "on_mid": [float(v) for v in om] if isinstance(om,(tuple,list)) else str(om), "validated": len(rows), "trimmed": n_trim, "n_odd": len(odd), "n_even": len(even),
           "lvl_odd_db": float(np.mean([r[2] for r in odd])) if odd else None,
           "lvl_even_db": float(np.mean([r[2] for r in even])) if even else None,
           "r": rr, "r_ppm": (rr - 1) * 1e6, "df_LO_hz": dflo, "line_resid_rms_hz": float(res.std()),
           "df_LO_median_hz": float(np.median([r[4] for r in rows])),
           "second_nearest_resid_median_hz": float(np.median([r[6] for r in rows]))}
    # --- F: sub-tick sawtooth sideband. At UHF the comb line's carrier is Bessel-suppressed and the received
    # line is the m-th sideband of the PHC's sub-tick sawtooth (m = round(n*32000*A_pp)), displaced by m*f_m.
    # f_m is measured from THIS block: fold the spectrum already in hand modulo the comb spacing (max within
    # each 2 Hz phase cell, median across periods), find the sideband orders, and fit their spacing by least
    # squares. Precision matters: the pilot moves m Hz per Hz of f_m error, so neighbour differences at coarse
    # cells are not good enough (a 10 Hz-cell version missed a planted pilot by 31 Hz on one block).
    saw = None
    try:
        f_all = fc + (np.arange(nfft) - c0) * binhz
        keep_f = (np.abs(f_all - NOM) > 25e3) & (np.abs(f_all - fc) < 1.15e6)
        rel = f_all[keep_f] - fc; Ldb = 20 * np.log10(P[keep_f] + 1e-30)
        per = np.floor(rel / COMB).astype(int); per -= per.min()
        binw = 2.0; nb = int(COMB / binw); cell = (np.mod(rel, COMB) / binw).astype(int) % nb
        Mx = np.full((per.max() + 1, nb), -np.inf); np.maximum.at(Mx, (per, cell), Ldb)
        Mx[~np.isfinite(Mx)] = np.nan; fold = np.nanmedian(Mx, axis=0); ex = fold - np.nanmedian(fold)
        # peaks >= 6 dB, separated by > 200 Hz, refined by a 3-point parabola
        order = np.argsort(np.nan_to_num(ex, nan=-1e9))[::-1]; pk = []
        for b in order:
            if ex[b] < 6.0 or len(pk) >= 8: break
            if all(min(abs(b - q), nb - abs(b - q)) > 100 for q, _, _ in pk):     # q is a CELL index, like b
                y0, y1, y2 = ex[(b - 1) % nb], ex[b], ex[(b + 1) % nb]
                dlt = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) < 0 else 0.0
                pk.append((b, (b + 0.5 + dlt) * binw, float(y1)))                   # (cell, refined phase Hz, level)
        ph = np.array(sorted(p_ for _, p_, _ in pk))
        gaps = np.diff(ph); cand = gaps[(gaps > 1000) & (gaps < 8000)]
        if len(cand) >= 2:
            fm0 = float(np.median(cand))                                # dominant spacing
            # keep peaks whose offset from the strongest one is an integer number of fm0 (within 8%)
            p0 = [p_ for _, p_, lv in pk if lv == max(l for _, _, l in pk)][0]
            k_all = (ph - p0) / fm0; keep_i = np.abs(k_all - np.round(k_all)) < 0.08
            pts = ph[keep_i]; k = np.round((pts - p0) / fm0)
            if len(pts) >= 3:
                fm = float(np.polyfit(k, pts, 1)[0])                    # least squares over CONSISTENT orders only
            else:
                fm = fm0
            _M = (NOM / COMB) * COMB * A_PP_S; _m = int(round(_M))
            _dl = float(np.median([r[4] for r in rows]))
            _c = [(_dl % COMB) - _m * fm, (_dl % COMB) - COMB - _m * fm, (_dl % COMB) + COMB - _m * fm]
            saw = {"f_m_hz": fm, "f_m_n": int(len(pts)), "M": _M, "m": _m, "m_fm_hz": _m * fm,
                   "df_LO_rf_F_hz": min(_c, key=abs), "peak_phases_hz": [float(v) for v in pts],
                   "rejected_peaks": int(len(ph) - len(pts))}
    except Exception as _e:
        saw = {"err": repr(_e)[:160]}
    out["sawtooth"] = saw
    if pil:
        true = (pil["hz"] - dflo) / rr
        if saw and "m" in saw:
            # NOT divided by r: df_LO_rf_F was taken from lines that bracket the pilot, so it already
            # carries the scale term at this frequency; dividing again applied it twice (-52 Hz bias,
            # +-11 Hz per-block scatter from r's 0.02 ppm noise, and a spurious drift as r settled).
            out["pilot_F_off_hz"] = pil["hz"] - saw["df_LO_rf_F_hz"] - NOM
        dflo_rf = pil["hz"] - (NOM + CONTROL[0]) * rr             # RF-path LO offset IF the control is right
        out["df_LO_rf_from_control_hz"] = dflo_rf
        out["grid_displacement_hz"] = dflo - dflo_rf                  # comb grid vs true harmonic grid
        out.update({"pilot_app_hz": pil["hz"], "pilot_snr_db": pil["snr_db"], "pilot_true_hz": true,
                    "pilot_off_hz": true - NOM, "pilot_off_ppb": (true - NOM) / NOM * 1e9,
                    "pilot_app_off_hz": pil["hz"] - NOM})
    if verbose:
        print(f"\n=== {out['file']} ===")
        print(f"  grid: S={S:.4f} bins ({S*binhz:.3f} Hz)  b0={b0:+.3f} bins  fit_lines={nl}  resid={resid:.3f} bins")
        print(f"  on/mid (RULE 1 proof): {om}")
        print(f"  validated lines: {len(rows)} (trimmed {n_trim} sideband grabs)  odd {len(odd)} @ {out['lvl_odd_db'] and round(out['lvl_odd_db'],1)} dB, "
              f"even {len(even)} @ {out['lvl_even_db'] and round(out['lvl_even_db'],1)} dB")
        print(f"  apparent = true*r + df_LO :  r-1 = {out['r_ppm']:+.4f} ppm   df_LO = {dflo:+.2f} Hz  "
              f"(median {out['df_LO_median_hz']:+.2f}, line resid rms {out['line_resid_rms_hz']:.2f} Hz)")
        print(f"  second-nearest index would give df_LO = {out['second_nearest_resid_median_hz']:+.0f} Hz  "
              f"(a mis-index moves the pilot by 32 kHz -- unmissable)")
        print("   k    apparent_hz     snr   n_abs  resid   parity")
        for r in rows[:6] + [None] + rows[-4:]:
            if r is None: print("   ..."); continue
            print(f"  {r[0]:4d} {r[1]:15.2f} {r[2]:6.1f} {r[3]:7d} {r[4]:+7.1f}   {'odd' if r[7] else 'even'}")
        if pil:
            print(f"  PILOT apparent {pil['hz']:.2f} Hz ({out['pilot_app_off_hz']:+.2f} from nominal), snr {pil['snr_db']:.1f} dB")
            print(f"  PILOT TRUE     {true:.2f} Hz  ->  offset {out['pilot_off_hz']:+.2f} Hz = {out['pilot_off_ppb']:+.1f} ppb")
            if saw and "m" in saw:
                print(f"  SAWTOOTH (F): f_m = {saw['f_m_hz']:.1f} Hz from {saw['f_m_n']} spacings; M = {saw['M']:.2f} -> order m = {saw['m']}; m*f_m = {saw['m_fm_hz']:.0f} Hz; RF-path df_LO = {saw['df_LO_rf_F_hz']:+.1f} Hz")
                print(f"  PILOT, sawtooth-corrected: {out['pilot_F_off_hz']:+.2f} Hz  (vs control {CONTROL[0]:+.2f}: {out['pilot_F_off_hz']-CONTROL[0]:+.2f} Hz)")
            d = out['pilot_off_hz'] - CONTROL[0]
            print(f"  vs X310 control {CONTROL[0]:+.2f} +- {CONTROL[1]} Hz : difference {d:+.2f} Hz "
                  f"({'INSIDE' if abs(d) <= CONTROL[1] else 'outside'} the control's bound)")
            print(f"  IF the control is right: RF-path df_LO = {out['df_LO_rf_from_control_hz']:+.1f} Hz, so the comb grid "
                  f"is DISPLACED from the true harmonic grid by {out['grid_displacement_hz']:+.1f} Hz "
                  f"(= {out['grid_displacement_hz'] % COMB:+.1f} mod 32 kHz)")
        else:
            print("  PILOT: not found within +-20 kHz of nominal+df_LO")
    return out

if __name__ == "__main__":
    args = sys.argv[1:]
    jl = None
    if args and args[0] == "--jsonl":            # persist per-block numbers; skip blocks already done
        jl = args[1]; args = args[2:]
        done = set()
        if os.path.exists(jl):
            for l in open(jl):
                try: done.add(json.loads(l)["file"])
                except Exception: pass
        args = [a for a in args if os.path.basename(a) not in done]
        print(f"{len(args)} new blocks -> {jl} ({len(done)} already there)", flush=True)
    res = []
    for p in args:
        r = analyse(p, verbose=(jl is None))
        if r and jl:
            r["t_block"] = os.path.getmtime(p)
            with open(jl, "a") as fh: fh.write(json.dumps(r, default=float) + "\n")
            eo = (r["lvl_even_db"] - r["lvl_odd_db"]) if (r.get("lvl_even_db") is not None and r.get("lvl_odd_db") is not None) else float("nan")
            print(f"  {r['file']}: grid-indexed {r.get('pilot_off_hz', float('nan')):+.1f}  df_LO {r['df_LO_hz']:+.1f}  "
                  f"pilot_app {r.get('pilot_app_off_hz', float('nan')):+.1f}  even-odd {eo:+.2f} dB", flush=True)
        res.append(r)
    res = [r for r in res if r and "pilot_off_hz" in r]
    if len(res) > 1:
        o = np.array([r["pilot_off_hz"] for r in res]); dl = np.array([r["df_LO_hz"] for r in res])
        ap = np.array([r["pilot_app_off_hz"] for r in res]); gd = np.array([r["grid_displacement_hz"] for r in res])
        ev = np.array([r["lvl_even_db"]-r["lvl_odd_db"] for r in res])
        print(f"\nSUMMARY over {len(res)} blocks:")
        print(f"  pilot APPARENT offset   median {np.median(ap):+.2f} Hz  sd {ap.std(ddof=1):.2f}")
        print(f"  pilot grid-indexed      median {np.median(o):+.2f} Hz  sd {o.std(ddof=1):.2f}   (vs control {CONTROL[0]:+.2f})")
        print(f"  comb df_LO (lines)      median {np.median(dl):+.1f} Hz  sd {dl.std(ddof=1):.2f}")
        print(f"  grid displacement       median {np.median(gd):+.1f} Hz  sd {gd.std(ddof=1):.2f}   (control-dependent)")
        print(f"  r-1 (slope)             median {np.median([r['r_ppm'] for r in res]):+.4f} ppm")
        print(f"  even-minus-odd level    median {np.median(ev):+.2f} dB")
        pfv = np.array([r["pilot_F_off_hz"] for r in res if "pilot_F_off_hz" in r])
        if len(pfv) > 1:
            print(f"  pilot SAWTOOTH-CORRECTED median {np.median(pfv):+.2f} Hz  sd {pfv.std(ddof=1):.2f}  SEM {pfv.std(ddof=1)/np.sqrt(len(pfv)):.2f}  "
                  f"(vs control {CONTROL[0]:+.2f}: {np.median(pfv)-CONTROL[0]:+.2f} Hz = {(np.median(pfv)-CONTROL[0])/NOM*1e6:+.4f} ppm)")
