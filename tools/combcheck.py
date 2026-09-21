#!/usr/bin/env python3
"""The comb-pulse offset assertion, as a check rather than a logged column.

Spec: docs/design/comb-pulse-offset-monitor.md.  We already ASSERT the comb and pulse
are aligned (sdpout refuses to arm on a divisor violation) and we LOG the evidence
(comb_pps beside epoch).  This is the missing third piece: applying the classification
continuously instead of leaving it to whoever happens to look.

WHAT IT WATCHES, and why nothing else substitutes.  Every other indicator we have
watches the SIGNAL -- pulse sigma, comb coherence, fringe jitter, ts2phc offset.  When
an unaligned re-arm moved a reported epoch by 8596.96 ns, pulse detection stayed at
17 sigma, coherence at 0.99, and ts2phc at s2 +-5 ns.  Every light stayed green while
the instrument's zero moved half a comb cell.

TWO FAILURES THAT LOOK IDENTICAL IN THE OUTPUT, and are told apart here:

    m = ((t_comb - t_pps) + A/2) mod A - A/2      wrapped, so |m| <= A/2 always

    a FRACTION of A in m        something moved the comb grid     -> arming discipline
    an INTEGER multiple of A    a cell-selection SLIP; invisible  -> pulse drive
    in the EPOCH                in m BECAUSE m IS WRAPPED

That second point is the one that makes this non-obvious: a slip cannot appear in m at
all.  It has to be looked for in the epoch series, which is why check_series() takes
both.

THRESHOLDS, from the 3321-measurement baseline of 2026-09-14:
  m's own scatter is 4.31 ns and is MOSTLY PULSE-LOCATION NOISE, not grid instability
  (pps_gps and comb_pps are both measured against the pulse's located position, so a
  location error moves them oppositely: corr -0.784).  A slip is 15625 ns -- 3625x that
  scatter -- so the two cannot be confused.  See the threshold block below for why the
  assertion is on m's LEVEL and not on individual samples.
"""
import json, sys, math

# THRESHOLDS -- set from the 3321-measurement baseline, and NOT the ones the spec
# assumed.  Testing an earlier version against known-answer datasets showed a
# per-sample threshold is the wrong statistic:
#
#   m is Gaussian to 2 sigma (158 observed vs 151 expected) and then grows HEAVY
#   TAILS -- 24x Gaussian at 3.5 sigma, 119x at 4 sigma.  A 15 ns per-sample limit
#   therefore fired on 38 of 3321 samples in a run with ZERO slips: 1.1% false alarms
#   on a monitor whose whole value is that it fails loud.
#
#   The tail is not grid instability.  Those 38 outliers have pulse sigma median 17.7
#   against 26.4 for the rest, and they are isolated across 19 of 22 blocks.  It is
#   pulse-LOCATION error on weak pulses -- the same mechanism as a cell slip.
#
#   The LEVEL, meanwhile, is superbly stable: per-block medians span -1.53..-0.42 ns,
#   sd 0.29 ns, across 22 blocks.  So assert on the level and use the outlier RATE as
#   the predictive arm, which is what the spec's A2 margin wanted and a better form of it.
LEVEL_SHIFT_NS = 5.0     # shift in the windowed MEDIAN of m; ~17 sigma of 0.29 ns
OUTLIER_K      = 3.5     # sigma; beyond this a sample is pulse-location noise
OUTLIER_WARN   = 0.05    # outlier fraction; baseline ran at 0.011 with zero slips
PSIG_GATE      = 15.0    # established slip gate: 20.6% slip rate in the lowest decile
MARGIN_MIN     = 1000.0  # below this, stop trusting cell selection (spec rule 3)
SLIP_TOL       = 0.20    # fraction of A within which a jump counts as an integer slip
WINDOW         = 100     # samples per level window when no block column exists


def amb_ns(comb_hz):
    """Comb ambiguity: the fringe repeats at 1/(2*f0) because a 50% square carries
    only odd harmonics."""
    return 1e9 / (2.0 * comb_hz)


def check_sample(m, A):
    """One sample.  Deliberately lenient: a single large |m| is pulse-location noise,
    not a grid move -- see the threshold note above.  Only a value approaching the cell
    boundary means anything on its own."""
    margin = A / 2.0 - abs(m)
    if margin < MARGIN_MIN:
        return "low_margin", margin
    return "ok", margin


def check_series(m_list, epoch_list, A, psig_list=None):
    """Apply the categorical rules to a run.  m_list may be empty (older logs have only
    epoch); slip detection still works, which is how this is tested against the
    2026-09-13 reference-swap run that predates the comb_pps column."""
    out = {"n": max(len(epoch_list), len(m_list)), "amb_ns": A,
           "verdict": "PASS", "reasons": []}

    # --- slips: integer-multiple jumps in the EPOCH (cannot show up in m, it is wrapped)
    slips = []
    for i in range(1, len(epoch_list)):
        d = epoch_list[i] - epoch_list[i - 1]
        if abs(d) < A * 0.5:
            continue
        k = round(d / A)
        if k != 0 and abs(d - k * A) <= SLIP_TOL * A:
            slips.append({"i": i, "delta_ns": d, "cells": k,
                          "psig": psig_list[i] if psig_list else None})
    out["slips"] = slips

    # --- grid moves: a FRACTIONAL jump in the epoch that is not a slip
    grid = []
    for i in range(1, len(epoch_list)):
        d = epoch_list[i] - epoch_list[i - 1]
        if abs(d) < A / 8.0:        # well above epoch noise (sd ~2.8 ns), well below a slip
            continue
        k = round(d / A)
        if abs(d - k * A) > SLIP_TOL * A:
            grid.append({"i": i, "delta_ns": d, "frac_of_A": d / A})
    out["grid_moves"] = grid

    # --- m: assert on the LEVEL, not on single samples
    if m_list:
        n = len(m_list)
        srt = sorted(m_list); med = srt[n // 2]
        mean = sum(m_list) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in m_list) / max(n - 1, 1))
        worst = max(m_list, key=abs)

        # windowed medians -- the quantity the assertion is actually about
        wins = []
        for i in range(0, n, WINDOW):
            w = sorted(m_list[i:i + WINDOW])
            if len(w) >= 10:
                wins.append(w[len(w) // 2])
        lvl_span = (max(wins) - min(wins)) if len(wins) > 1 else 0.0

        outl = [i for i, x in enumerate(m_list) if abs(x - med) > OUTLIER_K * sd]
        frac = len(outl) / n
        out.update(m_median=med, m_sd=sd, m_absmax=abs(worst),
                   margin_min=A / 2.0 - abs(worst),
                   level_span=lvl_span, n_windows=len(wins),
                   outlier_frac=frac)

        if lvl_span > LEVEL_SHIFT_NS:
            out["verdict"] = "FAIL"
            out["reasons"].append(
                f"the LEVEL of m moved {lvl_span:.1f} ns across the run (limit "
                f"{LEVEL_SHIFT_NS:.0f}) -- the comb grid moved; absolute epochs are void "
                f"across the shift")
        if frac > OUTLIER_WARN:
            if out["verdict"] == "PASS":
                out["verdict"] = "WARN"
            out["reasons"].append(
                f"{frac:.1%} of samples are pulse-location outliers (>{OUTLIER_K} sigma), "
                f"against 1.1% in the reference baseline -- cell slips are becoming likely; "
                f"check pulse drive")
        if psig_list and any(p is not None for p in psig_list):
            pv = sorted(p for p in psig_list if p is not None)
            pmed = pv[len(pv) // 2]
            out["psig_median"] = pmed
            if pmed < PSIG_GATE:
                if out["verdict"] == "PASS":
                    out["verdict"] = "WARN"
                out["reasons"].append(
                    f"pulse sigma median {pmed:.1f} is below the {PSIG_GATE:.0f} gate -- "
                    f"cell selection is not trustworthy")
        if out["margin_min"] < MARGIN_MIN:
            out["verdict"] = "FAIL"
            out["reasons"].append(
                f"slip headroom fell to {out['margin_min']:.0f} ns (< {MARGIN_MIN:.0f}) "
                f"-- stop trusting cell selection, fix the pulse")
    if slips:
        out["verdict"] = "FAIL"
        lo = [s['psig'] for s in slips if s['psig'] is not None]
        out["reasons"].append(
            f"{len(slips)} cell slip(s), {sorted({s['cells'] for s in slips})} cells"
            + (f"; pulse sigma at the slip {min(lo):.1f}-{max(lo):.1f}" if lo else "")
            + " -- a pulse-drive problem, not an arming one")
    if grid:
        out["verdict"] = "FAIL"
        out["reasons"].append(
            f"{len(grid)} fractional epoch step(s), largest "
            f"{max(grid, key=lambda g: abs(g['delta_ns']))['delta_ns']:+.1f} ns "
            f"({max(grid, key=lambda g: abs(g['frac_of_A']))['frac_of_A']:+.3f} of A) "
            "-- absolute epochs are VOID across it; check the divisor assertion")
    return out


def report(res, name=""):
    A = res["amb_ns"]
    print(f"  comb-pulse assertion{' [' + name + ']' if name else ''}: "
          f"{res['verdict']}   n={res['n']}  A={A:.1f} ns")
    if "m_median" in res:
        print(f"    m: median {res['m_median']:+.2f} ns, sd {res['m_sd']:.2f};  "
              f"LEVEL span {res['level_span']:.2f} ns over {res['n_windows']} windows;  "
              f"outliers {res['outlier_frac']:.1%};  headroom "
              f"{res['margin_min']:.0f} ns ({res['margin_min']/(A/2)*100:.1f}% of A/2)")
    for r in res["reasons"]:
        print(f"    !! {r}")
    if res["verdict"] == "PASS":
        print("    no procedural event detected")
    return res["verdict"] == "PASS"


def _from_jsonl(path):
    m, e, p = [], [], []
    comb = 32000.0
    for line in open(path):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("cond") == "_meta" and r.get("comb_hz"):
            comb = r["comb_hz"]
        if r.get("cond") == "_arm" and r.get("comb"):
            comb = r["comb"]          # walk.py re-arms at different frequencies per block
        if "comb_pps" in r and r.get("comb"):
            comb = r["comb"]
        if "comb_pps" in r:
            # epoch is absent in some runs (walk.py logs m and pps_gps only).  The level
            # assertion still applies; only slip detection needs the epoch series.
            m.append(r["comb_pps"]); p.append(r.get("psig"))
            if "epoch" in r:
                e.append(r["epoch"])
    return m, e, p, comb


def _from_refbase(path):
    """Old 9-column and new 12-column refbase files. Epoch is col 1 either way."""
    e, m, p = [], [], []
    ncol = None
    for line in open(path):
        if line.startswith("#"):
            ncol = len(line.split()) - 1
            continue
        f = line.split()
        if len(f) < 2:
            continue
        e.append(float(f[1]))
        if len(f) >= 12:
            m.append(float(f[3])); p.append(float(f[7]))
        else:
            p.append(float(f[4]) if len(f) > 4 else None)
    return m, e, p, 32000.0


if __name__ == "__main__":
    ok = True
    for path in sys.argv[1:]:
        if path.endswith(".jsonl"):
            m, e, p, comb = _from_jsonl(path)
        else:
            m, e, p, comb = _from_refbase(path)
        if not e and not m:
            print(f"  {path}: no comb_pps or epoch data"); continue
        if not e:
            print(f"  (no epoch column -- level assertion only, slip detection skipped)")
        ok &= report(check_series(m, e, amb_ns(comb), p), path.split("/")[-1])
    sys.exit(0 if ok else 1)
