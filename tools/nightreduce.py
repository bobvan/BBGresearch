#!/usr/bin/env python3
"""Reduce nightscan runs to per-tune statistics WITH THE COMB MASKED, and compare run groups.

Why a second pass: nightscan's in-loop statistics were computed before anyone knew the injected comb was
in every direct-sampling capture (and, weakly, in the VHF/UHF ones). Its odd-harmonic lines at
n*32 kHz (n odd) and their sawtooth PM satellites at +-8 kHz sit 17-50 dB over the band median, so the
stored top peaks and occupancy of the direct rows are comb, not stations. This pass recomputes every
statistic from the stored per-capture PSDs (1 kHz bins, float16 dB(P)) with those bins masked, and
aggregates per (group, dongle, tune). Nothing here needs the raw; nothing here is a reference claim.

Masking (two layers, both applied): the NOMINAL grid -- |f - k*32000| <= 2 kHz for every integer k (even-position
lines are only ~6 dB down on this chain) and +-1.5 kHz around the +-8 kHz satellites -- and an ADAPTIVE mask that
folds each capture's PSD on 32 kHz and masks the phase where the comb actually sits, because at VHF/UHF the
undisciplined PHC displaced the lines several kHz off nominal and the first reduction's "strongest lines" in the
FM and airband rows were comb pairs 64 kHz apart (2026-09-28). ~25 % of a span is masked; a masked bin in a
comb-free capture biases nothing.
Also masked: DC +-3 bins and the outer 10 % of the span (decimation roll-off), as in nightscan.

Usage: nightreduce.py OUT.json GROUP=DIR[,DIR...] [GROUP=DIR ...]
  e.g. nightreduce.py night.json indoor=run1/BBG0,run2/BBG0 outdoor=run4/BBG0,run5/BBG0
Then: nightreduce.py --table OUT.json   prints the comparison table (markdown).
"""
import json, os, sys, glob, time
import numpy as np

# Sawtooth PM satellites sit at +-f_m from every line with f_m = 32000*frac(3906.25/(1+adj)) (8 ns tick, Caleb):
# adj = 0 -> 8000 Hz, which the fixed +-8 kHz windows
# ⚠ CORRECTED 2026-10-01: THIS LINE USED TO LIST run6 AMONG THE adj = 0 RUNS AND THAT WAS WRONG. run6's
# dominant fold phase sits at 17,125 Hz in 35 of 36 captures, where adj = 0 would put it at 4 x 8,000 =
# 32,000 Hz, i.e. phase 0 -- so the servo WAS running through run6 and its true f_m was ~4.6-5.0 kHz. The
# claim originated in my own 09-30 12:57Z change notice, Caleb built a limit-cycle-versus-drift discriminator
# on it, and my own later measurement killed it: a single unchecked statement seeded both of us, which is the
# correlated-error pattern, not two independent agreements. run6 therefore ran under a MISPOSITIONED 8 kHz
# satellite mask; the damage is bounded at <= 0.1 dB on pilot medians by an independent cross-check (baseline
# page section 3c). run1-run4 and run5's early portion are NOT re-verified either -- treat 'adj = 0' for any
# run without a recorded adj as UNKNOWN, which is what the fallback now means.
# below already cover. run5's SERVOED portion (tm2servo from 03:43:04Z, adj pulling in +30.1 -> ~+26.6 ppm) put
# them at 4237 -> 4675 Hz, which the fixed windows did NOT cover -- so captures in that window get an extra
# satellite mask at +-(4000..4900) Hz. Run-specific by timestamp, stated here rather than hard-coded silently.
SERVO_WINDOWS = [(1790566984.0, 1790593029.0 + 3600.0, 4000.0, 4900.0)]   # (t0, t1, lo_hz, hi_hz) run5 servoed era

def f_m_hz(adj_ppb, tick_ns=8.0, f_comb_hz=32000.0):
    """The sawtooth PM satellite offset from every comb line, DERIVED from the PHC's APPLIED adj -- never a
    constant (GLOSSARY, f_m). f_m = f_comb * frac((1e9/f_comb/tick_ns)/(1 + adj)), which is 3906.25 at
    32 kHz on the settled 8 ns tick: 8000.0 Hz at adj = 0, falling ~125 Hz per +1 ppm. Sign convention: adj
    is POSITIVE-faster as tm2servo logs it (ts2phc's printed freq is the negative of what it applies)."""
    if adj_ppb is None:
        return None
    return f_comb_hz * (((1e9 / f_comb_hz) / tick_ns / (1.0 + adj_ppb * 1e-9)) % 1.0)

def _fold_window(lo_raw, hi_raw, f_comb_hz=32000.0):
    """Fold an offset window into [0, f_comb/2], where the mask's mirrored test lives. An order past half a
    spacing is not absent: it appears at (spacing - offset) from the NEXT line, so folding is what makes
    high orders maskable at all. A window that straddles half a spacing is extended to the half."""
    half = f_comb_hz / 2.0
    k = np.floor(lo_raw / f_comb_hz)
    lo, hi = lo_raw - k * f_comb_hz, hi_raw - k * f_comb_hz
    if hi - lo >= f_comb_hz:
        return (0.0, half)
    if hi > f_comb_hz:                                   # straddles a line: split is not representable, take both ends
        return (0.0, max(hi - f_comb_hz, f_comb_hz - lo))
    if hi <= half:
        return (lo, hi)
    if lo >= half:
        return (f_comb_hz - hi, f_comb_hz - lo)
    return (min(lo, f_comb_hz - hi), half)

def unmasked_orders(fm, offsets, window_hz=1500.0, max_M=14, f_comb_hz=32000.0):
    """Which sawtooth orders the satellite mask MISSES, computed rather than assumed.

    "Three orders is enough" is a claim about the WEIGHTS at one tune, and it is not why three is enough here:
    at NewHat's servoed adj = +27.33 ppm, 7*f_m = 32,086 Hz = one spacing + 86 Hz, so the whole ladder FOLDS
    onto 7 phase positions spaced f_m apart and every order to |M| = 14 lands within 173 Hz of a masked one.
    That is arithmetic peculiar to this adj -- at f_m = 5000 Hz, M = 4 folds to 12,000 Hz and is missed by
    2 kHz -- so the coverage has to be recomputed per run from the recorded adj, and reported beside the
    result rather than asserted in prose. Returns the sorted list of missed |M|, [] when the fold covers all."""
    def fold(x):
        d = abs(x) % f_comb_hz
        return min(d, f_comb_hz - d)
    pos = [fold(o) for o in (0.0,) + tuple(offsets)]
    return [M for M in range(1, max_M + 1) if min(abs(fold(M * fm) - q) for q in pos) > window_hz]

def windows_from_adj(rows, margin_hz=200.0, orders=3):
    """Satellite windows computed from the adj THIS RUN RECORDED (nightscan 'cycle' records carry adj_ppb from
    the servo log), instead of a hard-coded era window. Returns [] when no adj was recorded, so the caller
    falls back to the dated SERVO_WINDOWS rather than to a guess.

    ONE WINDOW PER ORDER M = 1..orders, because the sawtooth family splits its power across orders at M*f_m and
    masking only +-1*f_m leaves the rest in the median (Caleb, 2026-09-30: the known residual under the old fixed
    mask was an order at k*32 kHz +- 16 kHz, i.e. order 2 at adj = 0, escaping windows written for order 1).
    The window width scales with M because the adj spread does."""
    pts = [(r["t"], r["adj_ppb"]) for r in rows if r.get("kind") == "cycle" and r.get("adj_ppb") is not None]
    if not pts:
        return []
    fs = [f_m_hz(a) for _, a in pts]
    t0, t1 = min(t for t, _ in pts) - 3600.0, max(t for t, _ in pts) + 3600.0
    out = []
    for M in range(1, orders + 1):
        lo, hi = _fold_window(M * min(fs) - margin_hz, M * max(fs) + margin_hz)
        out.append((t0, t1, max(lo, 0.0), min(hi, 16000.0)))
    return out

def servo_satellite_mask(f, t, windows=None):
    m = np.zeros(f.shape, bool)
    for t0, t1, lo, hi in (SERVO_WINDOWS if windows is None else windows):
        if t0 <= t <= t1:
            ph = f % 32000.0
            for s in (0.0,):
                m |= ((ph >= lo) & (ph <= hi)) | ((ph >= 32000.0 - hi) & (ph <= 32000.0 - lo))
    return m

def comb_mask(f):
    """Mask EVERY 32 kHz multiple (both parities) +-2 kHz and the +-8 kHz sawtooth satellites +-1.5 kHz.
    Both parities because the first reduction (odd only) left lines at 1.024 / 1.088 MHz (k = 32, 34) at
    +43 dB as the MF 'top peaks' -- even-position lines are present at MF/HF ~6 dB below the odd ones
    (a datum for Caleb, not what the HF duty model predicts), so they are comb and must go too."""
    k = np.round(f / 32000.0)
    m = np.abs(f - k * 32000.0) <= 2000.0
    for s in (+8000.0, -8000.0):
        k2 = np.round((f - s) / 32000.0); m |= np.abs(f - s - k2 * 32000.0) <= 1500.0
    return m

def comb_mask_adaptive(f, db, valid, cell_hz=1000.0, min_db=3.0, sat_offsets=(8000.0,)):
    """Mask the comb WHERE IT ACTUALLY IS. At VHF/UHF the lines sit several kHz off the nominal k*32 kHz grid
    (undisciplined PHC at -24 ppm x 110 MHz = -2.6 kHz, plus the sawtooth family offset), so a fixed nominal mask
    missed them: 54-99 % of the tuner-row top peaks clustered in one 1 kHz phase cell of the 32 kHz grid
    (2026-09-28, phasecheck). Fold the PSD on 32 kHz at 1 kHz cells with the MEDIAN across periods (a lone
    carrier cannot move it); if the best cell stands >= min_db over the cell median, mask +-2 kHz around that
    phase and +-1.5 kHz around its +-8 kHz satellites. Returns (mask, phase_hz or None, fold_db)."""
    ph = (f % 32000.0); cells = (ph // cell_hz).astype(int) % 32
    med = np.full(32, np.nan)
    for c in range(32):
        v = db[valid & (cells == c)]
        if v.size >= 8: med[c] = np.median(v)
    if np.isnan(med).all(): return np.zeros_like(valid), None, 0.0
    best = int(np.nanargmax(med)); score = float(np.nanmax(med) - np.nanmedian(med))
    if score < min_db: return np.zeros_like(valid), None, score
    phase = best * cell_hz + cell_hz / 2
    d = (ph - phase + 16000.0) % 32000.0 - 16000.0
    m = np.abs(d) <= 2000.0
    # SATELLITES ARE MASKED RELATIVE TO THE PHASE WE FOUND, AT +-M*f_m -- and f_m is NOT 8000 Hz unless adj = 0.
    # The +-8000 default is the adj = 0 case (⚠ NOT run1-run6: run6 was servoed, see the header correction of
    # 2026-10-01 -- it is the case for any run with no RECORDED adj, which is a different and weaker claim);
    # with NewHat's PHC servoed at +27.33 ppm f_m is 4583.8 Hz,
    # so a fixed +-8000 masks empty spectrum and leaves the real satellites in the median. It matters MOST at
    # VHF/UHF, where the fold finds the DOMINANT order rather than the M = 0 line: at 519 MHz the dominant is
    # M = 4, displaced +18,335 Hz from nominal, and its neighbours M = 3 and M = 5 sit at -17.6 and -14.9 dBc
    # exactly +-f_m away from it (tools/sawtooth_ladder.py, the lead) -- so the offsets are spacings of f_m from
    # whatever the fold located, which is what this loop now does.
    for sft in sat_offsets:
        for sgn in (+1.0, -1.0):
            d2 = (ph - phase - sgn * sft + 16000.0) % 32000.0 - 16000.0; m |= np.abs(d2) <= 1500.0
    return m, phase, score

def atsc_edge_hz(ch):
    if 2 <= ch <= 4:   return (54 + 6 * (ch - 2)) * 1e6
    if 5 <= ch <= 6:   return (76 + 6 * (ch - 5)) * 1e6
    if 7 <= ch <= 13:  return (174 + 6 * (ch - 7)) * 1e6
    return (470 + 6 * (ch - 14)) * 1e6
PILOT = 309_440.6

def reduce_dir(d, sat_override=None):
    rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    meta = [r for r in rows if r["kind"] == "meta"][-1]
    # Satellite windows: the run's OWN recorded adj first (run7 on), the dated era windows otherwise (run1-run6).
    wins = SERVO_WINDOWS + windows_from_adj([r for r in rows if r["t"] >= meta["t"]])
    # Satellite offsets for the ADAPTIVE mask, from the same recorded adj. Orders 1-3 of f_m when the PHC is
    # servoed; just +-f_m when it is not, because at adj = 0 order 2 lands on 16,000 Hz -- exactly half a
    # spacing, the mid-grid reference -- and masking that would remove the very bins the floor is read from.
    adjs = [r["adj_ppb"] for r in rows if r.get("kind") == "cycle" and r.get("adj_ppb") is not None and r["t"] >= meta["t"]]
    fm = f_m_hz(float(np.median(adjs))) if adjs else None
    sat = tuple(M * fm for M in (1, 2, 3)) if fm is not None and abs(fm - 8000.0) > 500.0 else (8000.0,)
    if sat_override is not None:
        sat = tuple(sat_override)
    caps = [r for r in rows if r["kind"] == "cap" and "median_dbp" in r and r["t"] >= meta["t"]]
    psds = {}
    for p in glob.glob(os.path.join(d, "psd_c*.npz")):
        z = np.load(p); cyc = int(os.path.basename(p)[5:9])
        psds[cyc] = {int(i): (float(fc), row) for i, fc, row in zip(z["idx"], z["fc"], z["db"])}
    out = []
    for r in caps:
        got = psds.get(r["cyc"], {}).get(r["i"])
        if got is None: continue
        fc, db = got; db = db.astype(np.float32); nfft = db.size; fs = r["rate_hz"]
        f = fc + np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs)); mid = nfft // 2
        valid = np.ones(nfft, bool); valid[mid - 3: mid + 4] = False
        e = int(nfft * 0.1); valid[:e] = False; valid[-e:] = False
        cm_nom = comb_mask(f); cm_ad, cphase, cscore = comb_mask_adaptive(f, db, valid, sat_offsets=sat)
        cm = cm_nom | cm_ad | servo_satellite_mask(f, r["t"], wins); v = valid & ~cm
        med = float(np.median(db[v]))
        rec = {"t": r["t"], "cyc": r["cyc"], "label": r["label"], "kind": r["kind_tag"], "fc": fc, "gain": r.get("gain_db"),
               "rms": r["rms"], "adc_peak": r["adc_peak"], "clip": r["clip_frac"], "direct": r["direct"],
               "median": med, "occ6": float(np.mean(db[v] > med + 6)), "occ12": float(np.mean(db[v] > med + 12)),
               "comb_phase_hz": cphase, "comb_fold_db": round(cscore, 2), "mask_frac": float(np.mean(cm[valid])),
               "f_m_hz": (round(fm, 2) if fm is not None else None), "sat_offsets_hz": [round(x, 1) for x in sat],
               "comb_line_over_median": float(np.median(db[valid & cm]) - med) if (valid & cm).any() else None,
               "comb_max_over_median": float(np.max(db[valid & cm]) - med) if (valid & cm).any() else None}
        dd = np.where(v, db, -np.inf); lm = (dd[1:-1] > dd[:-2]) & (dd[1:-1] >= dd[2:]) & (dd[1:-1] > med + 6)
        idx = np.nonzero(lm)[0] + 1; idx = idx[np.argsort(dd[idx])[::-1]][:5]
        rec["peaks"] = [[round(float(f[i])), round(float(db[i] - med), 1)] for i in idx]
        if r["kind_tag"].startswith("atsc:"):
            # the pilot window is searched with the comb MASK APPLIED: every ATSC pilot sits 5.44 or 21.44 kHz
            # above a 32 kHz multiple, so the +8 kHz sawtooth satellite lies 2.56 kHz from it, inside the +-5 kHz
            # window -- an unmasked search reported a comb satellite as the "pilot" in 5-10 % of captures
            # (149 of 2739 on BBG0, 612 of 5726 on NESDR1, found 2026-09-28 by the pilot_in_comb_mask check)
            ch = int(r["kind_tag"][5:]); pil = atsc_edge_hz(ch) + PILOT
            # the pilot window is searched with the comb mask applied; if the mask (now adaptive) would swallow the
            # pilot's own frequency, fall back to the unmasked window and FLAG it -- at UHF the comb lines are near
            # the floor (fold ~5 dB) so a strong pilot is not moved, a weak one is suspect
            w = (np.abs(f - pil) <= 5e3) & v; rec["pilot_in_comb_cell"] = False
            if not w.any() or bool(cm[int(np.argmin(np.abs(f - pil)))]):
                w = (np.abs(f - pil) <= 5e3) & valid; rec["pilot_in_comb_cell"] = True
            j = int(np.argmax(np.where(w, db, -np.inf))); rec["pilot"] = round(float(db[j] - med), 1); rec["pilot_hz"] = round(float(f[j]))
            rec["pilot_in_comb_mask"] = bool(cm[j])
        if r["kind_tag"] == "lf":
            # ⚠ WWVB IS NOT MEASURABLE FROM A 1 kHz PSD WHILE A COMB SATELLITE SITS INSIDE ONE BIN OF IT.
            # This window was a bare argmax over +-2 kHz of 60 kHz against `valid` only -- comb and satellites
            # still in it -- and on run7 it read +10.2 dB on NESDR1 while a 2 Hz look at the same night's raw
            # found nothing coherent at 60.000 kHz and the satellite at +28 dB. Masking the satellite's own bins
            # is necessary and NOT sufficient: at f_comb = 32 kHz the 2nd harmonic's sawtooth satellite sits at
            # 64 kHz - f_m, which for a servoed PHC (f_m ~ 4.57 kHz) is ~59.43 kHz, only ~0.6 of a 1 kHz bin from
            # WWVB, so a strong line leaks into the unmasked 60 kHz bin however well its own bin is masked.
            # Refuse a number on RESOLUTION grounds in that case -- an upper bound built on leakage is not a
            # bound. At adj = 0 the satellite is at 56 kHz, 4 bins away, and the measurement is fine.
            # Same family as the pilot window that took satellites before it was masked (2026-09-28).
            w0 = (np.abs(f - 60000.0) <= 2e3) & valid
            binw = float(r.get("rbw_hz") or (f[1] - f[0]))
            near = np.nonzero(cm & (np.abs(f - 60000.0) <= 6e3))[0]
            d_bins = float(np.min(np.abs(f[near] - 60000.0)) / binw) if near.size else float("inf")
            rec["wwvb_nearest_masked_bins"] = round(d_bins, 2) if np.isfinite(d_bins) else None
            w = w0 & ~cm
            if d_bins < 1.5 or not w.any():
                rec["wwvb"] = None
                rec["wwvb_unmeasurable"] = "comb satellite within %.2f PSD bins of 60 kHz" % d_bins if np.isfinite(d_bins) else "window fully masked"
            else:
                j = int(np.argmax(np.where(w, db, -np.inf)))
                rec["wwvb"] = round(float(db[j] - med), 1); rec["wwvb_hz"] = round(float(f[j]))
        out.append(rec)
    return {"dir": d, "serial": meta["serial"], "antenna": meta["antenna_claim"], "n": len(out), "caps": out}

def aggregate(groups):
    """groups: {name: [reduce_dir(...), ...]} -> {name: {serial: {label: stats}}}"""
    agg = {}
    for g, dirs in groups.items():
        for red in dirs:
            s = red["serial"]; bylab = {}
            for c in red["caps"]: bylab.setdefault(c["label"], []).append(c)
            for lab, cs in bylab.items():
                st = agg.setdefault(g, {}).setdefault(s, {}).setdefault(lab, {"n": 0, "median": [], "occ6": [], "pilot": [], "wwvb": [], "clip": [], "gain": set(), "peaks": {}, "comb": [], "kind": cs[0]["kind"]})
                st["n"] += len(cs)
                for c in cs:
                    st["median"].append(c["median"]); st["occ6"].append(c["occ6"]); st["clip"].append(c["clip"])
                    if c["gain"] is not None: st["gain"].add(c["gain"])
                    if "pilot" in c: st["pilot"].append(c["pilot"])
                    if c.get("wwvb") is not None: st["wwvb"].append(c["wwvb"])
                    if c.get("wwvb_unmeasurable"): st["wwvb_blocked"] = c["wwvb_unmeasurable"]
                    if c["comb_line_over_median"] is not None: st["comb"].append(c["comb_line_over_median"])
                    for fhz, ov in c["peaks"][:3]:
                        key = int(round(fhz / 1000.0)); st["peaks"].setdefault(key, []).append(ov)
    def fin(st):
        pk = sorted(((len(v), k, float(np.median(v))) for k, v in st["peaks"].items()), reverse=True)[:3]
        return {"n": st["n"], "kind": st["kind"], "median_dbp": round(float(np.median(st["median"])), 1),
                "occ6": round(float(np.median(st["occ6"])), 3), "clip_median": float(np.median(st["clip"])),
                "gains": sorted(st["gain"]),
                "pilot_med": round(float(np.median(st["pilot"])), 1) if st["pilot"] else None,
                "pilot_p10": round(float(np.percentile(st["pilot"], 10)), 1) if st["pilot"] else None,
                "pilot_p90": round(float(np.percentile(st["pilot"], 90)), 1) if st["pilot"] else None,
                "pilot_avail6": round(float(np.mean(np.array(st["pilot"]) > 6)), 2) if st["pilot"] else None,
                "wwvb_med": round(float(np.median(st["wwvb"])), 1) if st["wwvb"] else None,
                "wwvb_unmeasurable": st.get("wwvb_blocked"),
                "comb_line_med": round(float(np.median(st["comb"])), 1) if st["comb"] else None,
                "top_lines_kHz": [[k, n, round(m, 1)] for n, k, m in pk]}
    return {g: {s: {lab: fin(st) for lab, st in labs.items()} for s, labs in ser.items()} for g, ser in agg.items()}

def table(agg):
    groups = list(agg); serials = sorted({s for g in agg.values() for s in g})
    print("| tune | " + " | ".join(f"{s} {g}" for s in serials for g in groups) + " |")
    print("|---|" + "---|" * (len(serials) * len(groups)))
    labels = []
    for g in agg.values():
        for s in g.values():
            for lab in s:
                if lab not in labels: labels.append(lab)
    for lab in labels:
        cells = []
        for s in serials:
            for g in groups:
                st = agg.get(g, {}).get(s, {}).get(lab)
                if not st: cells.append("—"); continue
                if st["kind"].startswith("atsc"):
                    cells.append(f"pilot **{st['pilot_med']}** dB [{st['pilot_p10']}…{st['pilot_p90']}] avail {st['pilot_avail6']} (n {st['n']})")
                elif st["kind"] == "lf":
                    cells.append(f"60 kHz win {st['wwvb_med']} dB; floor {st['median_dbp']}; clip {st['clip_median']:.0e}; comb line +{st['comb_line_med']} (n {st['n']})")
                else:
                    tl = ", ".join(f"{k/1000:.3f} MHz +{m}" for k, n, m in st["top_lines_kHz"][:2])
                    cells.append(f"floor {st['median_dbp']} dB(P); occ6 {st['occ6']:.2f}; top {tl}; g {st['gains']}; clip {st['clip_median']:.0e}" + (f"; comb +{st['comb_line_med']}" if st["comb_line_med"] is not None and st["kind"] in ("mf", "hf") else "") + f" (n {st['n']})")
        print(f"| {lab} | " + " | ".join(cells) + " |")

def selftest():
    assert abs(f_m_hz(0.0) - 8000.0) < 1e-6, f_m_hz(0.0)
    a = f_m_hz(27240.6); b = f_m_hz(28240.6)
    assert 4590 < a < 4600 and abs((a - b) - 125.0) < 1.0, (a, b)          # ~4595 Hz at +27.24 ppm, -125 Hz/ppm
    assert f_m_hz(None) is None
    rows = [{"kind": "cycle", "t": 1000.0, "adj_ppb": 27240.6}, {"kind": "cycle", "t": 2000.0, "adj_ppb": 29240.6}]
    w = windows_from_adj(rows); (t0, t1, lo, hi) = w[0]
    assert len(w) == 3, w
    assert t0 < 1000.0 and t1 > 2000.0 and 4100 < lo < 4200 and 4780 < hi < 4810, w
    assert windows_from_adj([{"kind": "cycle", "t": 1.0}]) == [], "no recorded adj must give no window, not a guess"
    # the mask must FIRE on the derived f_m AND on its orders 2 and 3, and NOT between them or at the adj=0 place
    f = np.array([32000.0 + a, 32000.0 + 2 * a, 32000.0 + 3 * a, 32000.0 + 11500.0, 32000.0 + 8000.0, 32000.0 + 2500.0])
    m = servo_satellite_mask(f, 1500.0, w)
    assert m[0] and m[1] and m[2], ("orders 1-3 must all mask", m, a)
    assert not m[3] and not m[4] and not m[5], ("a gap between orders, the adj=0 satellite and a near-line bin must not", m)
    assert servo_satellite_mask(np.array([32000.0 + 2 * a]), 1500.0, w[:1]).any() == False, "order-1-only windows must MISS order 2 -- the residual this fixes"
    assert not servo_satellite_mask(f, 1500.0, []).any(), "an empty window list masks nothing"
    # WWVB measurability is a RESOLUTION question, and the refusal must fire at the servoed adj and not at 0.
    fsat_servo = 64000.0 - f_m_hz(27330.7); fsat_zero = 64000.0 - f_m_hz(0.0)
    assert abs(fsat_servo - 60000.0) / 1000.0 < 1.5, ("servoed satellite must sit inside 1.5 bins of WWVB", fsat_servo)
    assert abs(fsat_zero - 60000.0) / 1000.0 > 3.0, ("at adj=0 the satellite is 4 kHz away and WWVB is fine", fsat_zero)
    # folding: an order past half a spacing appears at (spacing - offset) from the next line
    fw = _fold_window(18000.0, 18400.0); assert abs(fw[0] - 13600.0) < 1e-6 and abs(fw[1] - 14000.0) < 1e-6, fw
    # the ADAPTIVE mask must place satellites at +-M*f_m from the phase it FOUND, not at a hard-coded +-8 kHz.
    # Built at the REAL 1 kHz Welch bin width (one bin per 32 kHz period per 1 kHz fold cell) -- a first version
    # used 100 Hz bins, which put 10 bins in each cell and diluted the line out of the cell MEDIAN, so the fold
    # scored 0.0 and found nothing. The fold's sensitivity is tied to bin width ~ cell width; a synthetic that
    # does not honour that tests a configuration we never run.
    fmm = f_m_hz(27330.7); ph0 = 5000.0
    fr = np.arange(0.0, 320000.0, 1000.0); dbv = np.zeros_like(fr); vv = np.ones(fr.shape, bool)
    dbv[np.abs((fr - ph0 + 16000.0) % 32000.0 - 16000.0) < 10.0] = 30.0      # comb line 5 kHz off the nominal grid
    ma, pf, sc = comb_mask_adaptive(fr, dbv, vv, sat_offsets=tuple(M * fmm for M in (1, 2, 3)))
    assert pf is not None and abs((pf - ph0 + 16000.0) % 32000.0 - 16000.0) <= 1000.0 and sc > 3.0, (pf, sc)
    def at(off):
        # offsets are measured from the phase THE FOLD REPORTS (a 1 kHz cell centre, so up to 500 Hz off the
        # planted line) -- measuring them from the planted line instead made an 11.5 kHz "gap" land 10.5 kHz
        # from the mask's own origin, inside order 2's window, and the test failed on correct code.
        return int(np.argmin(np.abs(fr - (32000.0 + pf + off))))
    assert ma[at(fmm)] and ma[at(2 * fmm)] and ma[at(3 * fmm)], ("derived satellites must mask", fmm)
    assert not ma[at(11500.0)], "a gap between derived orders must not be masked"
    # the discriminating direction: the adj = 0 arm MISSES the servoed satellite -- the defect this fixes
    ma0, _, _ = comb_mask_adaptive(fr, dbv, vv, sat_offsets=(8000.0,))
    assert ma0[at(8000.0)] and not ma0[at(fmm)], "an 8 kHz-only mask must miss the 4.58 kHz satellite"
    # the cross-era union: both eras' offsets present, and the same tuple whichever order the dirs come in
    saved = globals()["dir_f_m"]
    globals()["dir_f_m"] = lambda d: {"servoed": 27330.7 and fmm, "unservoed": None}[d]
    u = union_sat_offsets(["unservoed", "servoed"]); u2 = union_sat_offsets(["servoed", "unservoed"])
    globals()["dir_f_m"] = saved
    assert u == u2, (u, u2)
    assert 8000.0 in u and any(abs(x - fmm) < 1e-6 for x in u) and any(abs(x - 3 * fmm) < 1e-6 for x in u), u
    assert len(u) == 4, u
    # coverage is ARITHMETIC PER adj, not a standing claim: tonight's f_m wraps (7*f_m = one spacing + 86 Hz)
    assert unmasked_orders(fmm, tuple(M * fmm for M in (1, 2, 3))) == [], unmasked_orders(fmm, tuple(M * fmm for M in (1, 2, 3)))
    miss = unmasked_orders(5000.0, (5000.0, 10000.0, 15000.0))
    assert 4 in miss, ("at f_m = 5 kHz order 4 folds to 12 kHz and IS missed -- the case that makes this a check", miss)
    print(f"selftest OK: f_m 8000.0 Hz at adj=0, {a:.1f} Hz at +27.24 ppm (-125 Hz/ppm), full-period convention on the "
          f"8 ns tick; adaptive mask puts satellites at M*{fmm:.1f} Hz from the phase it found (5 kHz off grid) and "
          f"leaves the 8 kHz place alone, while the adj=0 arm does the reverse; {len(w)} order windows from two recorded adj (order 1 {lo:.0f}-{hi:.0f} Hz); mask fires on orders "
          f"1-3, misses the gaps and the adj=0 satellite, and an order-1-only window MISSES order 2")

def dir_f_m(d):
    """The f_m this run's own recorded adj implies, or None -- read without reducing, so a comparison can
    equalise its masks BEFORE any median is computed."""
    try:
        rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    except OSError:
        return None
    meta = [r for r in rows if r["kind"] == "meta"][-1]
    a = [r["adj_ppb"] for r in rows if r.get("kind") == "cycle" and r.get("adj_ppb") is not None and r["t"] >= meta["t"]]
    return f_m_hz(float(np.median(a))) if a else None

def union_sat_offsets(dirs):
    """ONE satellite-offset set for every run in a comparison -- the UNION of what each era needs.

    WHY: masking each run only where ITS OWN satellites are puts a different fraction of the band behind the
    mask in each run (measured: 0.375 at adj = 0 with one order, 0.688 servoed with three), and the median,
    occ6 and occ12 a run reports are all functions of which bins survive. Comparing run6 (no recorded adj, so
    masked at 8000 Hz -- ⚠ mispositioned, it was servoed) against run7 (servoed, family at 4584 Hz) under
    per-run masks would compare two different
    measurements of the floor and call the difference indoor-vs-indoor repeatability. The union masks the same
    bins in both, which costs sensitivity equally and is therefore the comparable choice."""
    offs = set()
    for d in dirs:
        fm = dir_f_m(d)
        if fm is None or abs(fm - 8000.0) <= 500.0:
            offs.add(8000.0)
        else:
            offs.update(M * fm for M in (1, 2, 3))
    return tuple(sorted(offs))

def main():
    if sys.argv[1] == "--selftest":
        selftest(); return
    if sys.argv[1] == "--table":
        table(json.load(open(sys.argv[2]))["agg"]); return
    out = sys.argv[1]; groups = {}
    all_dirs = [d for spec in sys.argv[2:] for d in spec.split("=", 1)[1].split(",")]
    sat = union_sat_offsets(all_dirs)
    print(f"  satellite offsets, union over {len(all_dirs)} run dirs (identical mask in every group): "
          f"{', '.join(f'{x:.0f}' for x in sat)} Hz", file=sys.stderr)
    for spec in sys.argv[2:]:
        g, dirs = spec.split("=", 1); groups[g] = [reduce_dir(d, sat_override=sat) for d in dirs.split(",")]
        for red in groups[g]: print(f"  {g}: {red['dir']} {red['serial']} {red['n']} captures reduced", file=sys.stderr)
    agg = aggregate(groups)
    json.dump({"made": time.time(), "groups": {g: [{"dir": r["dir"], "serial": r["serial"], "antenna": r["antenna"], "n": r["n"]} for r in v] for g, v in groups.items()},
               "agg": agg, "caps": {g: [c for r in v for c in [dict(cc, serial=r["serial"]) for cc in r["caps"]]] for g, v in groups.items()}}, open(out, "w"))
    table(agg)

if __name__ == "__main__":
    main()
