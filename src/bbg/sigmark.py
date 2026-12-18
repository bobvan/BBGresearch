#!/usr/bin/env python3
"""sigmark -- the consumer's arithmetic for a SigClock that is a MARK on a LABEL GRID (no-GNSS cold start, 2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md, "Interfaces" and "one label, many marks".  Pure functions, exact:

  * A LABEL station (its time code decoded): the PHC's error E = mark - (label + B).
  * A MARK-ONLY station: given a coarse E0 from a label station, its label is the grid point (grid_phase + n*period)
    nearest mark - B - E0; then E = mark - label - B, and E - E0 is the CHECK BEFORE INDEXING (Caleb): a label station whose
    label is wrong by N frames moves E0 by N*Tf, which lands on another station's grid only as (N*Tf mod P), so a residual
    larger than the tolerance exposes it.  Two signals DETECT; a third resolves.

Times are ns on the GPS scale.  `mark_ns` is an int (a PHC reading); labels and periods are fractions.Fraction (HD's frame
is 65536/44100 s, not a whole number of ns); B is the published double.  EVERYTHING is computed in Fraction and only the
small result becomes a float: a float64 at GPS-epoch ns (~1.4e18) has a spacing of 256 ns, so mark - (label + B) in floats
is wrong by up to ~128 ns before any physics (memory ns-timing-arithmetic-traps).  The selftest shows the float form failing.

    python3 sigmark.py --selftest
"""
from fractions import Fraction
import math, sys

TF_HD_NS = Fraction(65536 * 10 ** 9, 44100)        # HD Radio L1 frame, exact


def _F(x):
    return x if isinstance(x, Fraction) else Fraction(x)    # Fraction(float) is EXACT (the float's binary value)


def label_error_ns(mark_ns, label_ns, B_ns):
    """E = mark - label - B for a station whose label was decoded.  Returns a float (small)."""
    return float(_F(mark_ns) - _F(label_ns) - _F(B_ns))


def grid_label_ns(mark_ns, B_ns, E0_ns, period_ns, grid_phase_ns=0):
    """The label grid point a mark belongs to, given a coarse PHC error E0.  -> (label_ns Fraction, n int).
    Valid only while |E_true - E0| + scatter < period/2 (HD 743 ms, an ATSC 3.0 frame ~123 ms)."""
    P = _F(period_ns); g = _F(grid_phase_ns)
    x = (_F(mark_ns) - _F(B_ns) - _F(E0_ns) - g) / P
    n = math.floor(x + Fraction(1, 2))
    return g + n * P, n


def mark_only(mark_ns, B_ns, E0_ns, period_ns, grid_phase_ns=0):
    """-> {'label_ns', 'n', 'E_ns', 'resid_ns'}: the PHC error from a mark-only station, and its residual against E0."""
    lab, n = grid_label_ns(mark_ns, B_ns, E0_ns, period_ns, grid_phase_ns)
    E = _F(mark_ns) - lab - _F(B_ns)
    return {"label_ns": lab, "n": n, "E_ns": float(E), "resid_ns": float(E - _F(E0_ns))}


BLIND_CAP = 200_000                                 # label errors searched for a blind spot (~3.4 days of HD frames)


def _blind_state(label_period_ns, period_ns, lim_ns):
    """For a label error of N label periods, the mark's residual is N*La folded mod P.  With La/P = a/q in lowest terms the
    residual is (N*a mod q)*P/q, so the pair is blind to N when the folded residue is <= m = floor(lim*q/P).  -> (a, q, m)."""
    rat = _F(label_period_ns) / _F(period_ns)
    a, q = rat.numerator % rat.denominator, rat.denominator
    return a, q, math.floor(_F(lim_ns) * q / _F(period_ns))


def first_blind_n(states, cap=BLIND_CAP):
    """The smallest label error N > 0 (in label periods) that EVERY (a, q, m) state is blind to, or None below cap.
    Integer arithmetic only: one modular step per N per state."""
    if not states: return 1
    r = [0] * len(states)
    for N in range(1, cap + 1):
        blind = True
        for i, (a, q, m) in enumerate(states):
            r[i] = (r[i] + a) % q
            if blind and min(r[i], q - r[i]) > m: blind = False
        if blind: return N
    return None


def check_before_index(E0_ns, sd0_ns, marks, tol_ns, label_period_ns=TF_HD_NS):
    """marks: [(name, mark_ns, B_ns, period_ns, grid_phase_ns, sd_ns)] from OTHER stations.  -> dict with every number that
    decided it (a gate is DATA).  Per row:
      * limit = min(tol, 4 sd of the pair).  A pair whose 4 sd EXCEEDS tol is UNINFORMATIVE (Survey's review, 2026-12-18):
        neither pass nor fail.  Before this rule a weak pair sat at the cap, passed, and made the check succeed with
        nothing checked -- a safeguard that passes vacuously.
      * label_check: whether the row's period differs from the label's.  A mark on the SAME grid (another HD station) is
        blind to every whole-period label error (q == 1), though it still sees an edge step or a stale B in E0, so its
        informative FAILURE still vetoes.
      * first_blind_n: the smallest label error this row alone cannot see.
    ok = at least one informative PASS from a label_check row, and NO informative failure.  One disagreeing mark is a
    DETECTION and the caller must not index (two detect, a third resolves).  'first_blind_n' at the top level is the smallest
    label error that every informative passing label_check row is blind to: what the success does NOT rule out."""
    rows, states = [], []
    for name, mark, B, P, g, sd in marks:
        r = mark_only(mark, B, E0_ns, P, g)
        four_sd = 4.0 * math.hypot(sd0_ns, sd)
        informative = four_sd <= tol_ns
        lim = min(tol_ns, four_sd)
        a, q, m = _blind_state(label_period_ns, P, lim)
        label_check = q > 1
        ok_row = abs(r["resid_ns"]) <= lim
        row = {"name": name, "resid_ns": r["resid_ns"], "limit_ns": lim, "four_sd_ns": four_sd, "informative": informative,
               "label_check": label_check, "pass": informative and ok_row, "fail": informative and not ok_row, "n": r["n"],
               "first_blind_n": first_blind_n([(a, q, m)]) if label_check else 1}
        rows.append(row)
        if row["pass"] and label_check: states.append((a, q, m))
    n_fail = sum(r["fail"] for r in rows)
    ok = bool(states) and n_fail == 0
    return {"ok": ok, "n_pass": sum(r["pass"] for r in rows), "n_fail": n_fail,
            "n_uninformative": sum(not r["informative"] for r in rows), "first_blind_n": first_blind_n(states) if ok else None,
            "rows": rows}


def alias_shift_ns(N, period_a_ns, period_b_ns):
    """The residual a label error of N periods of grid A leaves on grid B: N*Pa folded into (-Pb/2, Pb/2].  Exact."""
    Pa, Pb = _F(period_a_ns), _F(period_b_ns)
    s = (N * Pa) % Pb
    return s - Pb if s > Pb / 2 else s


def _selftest():
    P12 = Fraction(2218 * 10 ** 6, 9)                      # an ATSC 3.0 frame period (RF12's configuration), exact
    # --- the alias table on the design page, reproduced exactly
    assert TF_HD_NS / P12 == Fraction(327680, 54341)
    assert abs(float(alias_shift_ns(1, TF_HD_NS, P12)) / 1e6 - 7.41) < 0.005
    assert abs(float(alias_shift_ns(14557, TF_HD_NS, P12)) / 1e6 - (-69.0)) < 0.05
    assert alias_shift_ns(54341, TF_HD_NS, P12) == 0                       # 22.4 h: the one blind label error
    tol = 20_000
    small = [N for N in range(0, 54341) if abs(alias_shift_ns(N, TF_HD_NS, P12)) <= tol]   # every residue of one 22.4 h cycle
    assert small[1] == 1297, small[:3]                                     # the first danger after N=0, 32.1 min
    assert len(small) == 9 and abs(54341 / len(small) - 6038) < 1, len(small)   # 1 in 6,038 at +-20 us (N=0 included)
    assert all(alias_shift_ns(N, TF_HD_NS, P12) % (P12 / 54341) == 0 for N in (1, 2, 1297))   # shifts on a 4.535 us lattice
    assert abs(float(P12 / 54341) - 4535.147) < 0.001                       # the page's 4.535 us

    # --- a synthetic clock: true PHC error E, two HD stations (one label), one ATSC 3.0 bootstrap mark-only station
    GPS0 = 1_480_000_000 * 10 ** 9                                          # ~2026 on the GPS scale, ns
    E = Fraction(7_312_456_789_123, 1000)                                  # 7.31 s + odd ns: the blind step's kind of value
    B_hd1, B_hd2 = 3 * 3600e9 + 17.25e9 + 123456.75, 15.9e9 + 7.5e3       # label offsets (hours + seconds + edge)
    B_12 = -2.5e9 + 333.0
    alfn1 = int(GPS0 / TF_HD_NS) + 11                                     # the decoded label, frames since GPS epoch
    lab1 = alfn1 * TF_HD_NS
    mark1 = int(lab1 + _F(B_hd1) + E)                                      # the PHC reads arrival + E (truncated to ns)
    E0 = label_error_ns(mark1, lab1, B_hd1)
    assert abs(E0 - float(E)) < 1.0, E0 - float(E)
    # the FLOAT form is wrong at this magnitude: this is the trap the module exists for
    bad = float(mark1) - (float(lab1) + B_hd1)
    assert abs(bad - float(E)) > 30, f"float form unexpectedly exact ({bad - float(E)})"
    lab2 = (alfn1 + 403) * TF_HD_NS
    mark2 = int(lab2 + _F(B_hd2) + E)
    g12 = Fraction(1006000000, 9)                                          # RF12's grid phase, GPS scale (Survey [M])
    lab3 = g12 + (int(GPS0 / P12) + 77) * P12
    mark3 = int(lab3 + _F(B_12) + E)
    marks = [("HD-2", mark2, B_hd2, TF_HD_NS, 0, 800.0), ("RF12", mark3, B_12, P12, float(g12), 15.0)]
    good = check_before_index(E0, 800.0, marks, tol)
    assert good["ok"] and good["n_pass"] == 2 and all(abs(r["resid_ns"]) < 2 for r in good["rows"]), good
    assert good["first_blind_n"] == 54341, good["first_blind_n"]           # honest sds: blind only to the 22.4 h cycle
    hd2_row = [x for x in good["rows"] if x["name"] == "HD-2"][0]
    assert not hd2_row["label_check"] and hd2_row["first_blind_n"] == 1
    # --- the VACUOUS PASS, fired (Survey's review): a correct label, but the only other-period checker is too noisy
    weak = [("HD-2", mark2, B_hd2, TF_HD_NS, 0, 800.0), ("RF12", mark3, B_12, P12, float(g12), 6000.0)]
    w = check_before_index(E0, 800.0, weak, tol)
    rfw = [x for x in w["rows"] if x["name"] == "RF12"][0]
    assert not rfw["informative"] and not rfw["pass"] and not rfw["fail"] and not w["ok"], w
    # and an HD mark alone, however clean, cannot license an HD label
    assert not check_before_index(E0, 800.0, marks[:1], tol)["ok"]
    # a middling RF12 (4 us) is informative but its limit (16.3 us) admits the 4.5 us lattice: first blind N = 1297
    mid = check_before_index(E0, 800.0, [("RF12", mark3, B_12, P12, float(g12), 4000.0)], tol)
    assert mid["ok"] and mid["first_blind_n"] == 1297, mid
    # an EDGE STEP / stale B at the label station (+19 us in E0, not a whole frame): HD-2 sees it (Survey), and vetoes
    st = check_before_index(E0 + 19_000, 800.0, marks, tol)
    hd2s = [x for x in st["rows"] if x["name"] == "HD-2"][0]
    assert hd2s["fail"] and not st["ok"], st
    # --- FIRE it: the label station's label is wrong by N frames.  N=1 and N=14557 are caught (by RF12; never by HD-2).
    #     N=1297 shifts RF12 by -4.5 us, inside the +-20 us cap: it is caught ONLY because the 4-sd limit is 3.2 us when
    #     both sds are honest (800 ns HD, 15 ns RF12).  A weak HD decode (13-83 us scatter) lifts the limit to the cap
    #     and N=1297 passes: the documented blind spot.  And HD-2 never sees any whole-frame error: every HD grid has the
    #     same period and phase, so a mark-only HD station is NO check on an HD label.  Both asserted so neither is forgotten.
    for N, caught in ((1, True), (14557, True)):
        E0w = label_error_ns(mark1, lab1 + N * TF_HD_NS, B_hd1)
        r = check_before_index(E0w, 800.0, marks, tol)
        assert r["ok"] is (not caught), (N, r)
    E0w = label_error_ns(mark1, lab1 + 1297 * TF_HD_NS, B_hd1)
    r = check_before_index(E0w, 800.0, marks, tol)
    rf = [x for x in r["rows"] if x["name"] == "RF12"][0]
    assert abs(rf["resid_ns"]) < tol and abs(rf["resid_ns"]) > 4 * math.hypot(800.0, 15.0), rf
    assert rf["fail"] and not r["ok"], "the 4-sd limit should catch N=1297 when both stations' sd are honest"
    hd2 = [x for x in r["rows"] if x["name"] == "HD-2"][0]
    assert hd2["pass"] and abs(hd2["resid_ns"]) < 2, "a whole-HD-frame label error is invisible on another HD grid"
    # the same N=1297 error with the middling RF12 PASSES: exactly what mid['first_blind_n'] said it could not rule out
    rm = check_before_index(E0w, 800.0, [("RF12", mark3, B_12, P12, float(g12), 4000.0)], tol)
    assert rm["ok"], rm
    # --- grid_label_ns at a half-period boundary does not crash and picks a neighbour deterministically
    lab_b, n_b = grid_label_ns(0, 0, 0, P12, 0)
    assert lab_b == 0 and n_b == 0
    print("selftest OK -- E from a label station exact at GPS-epoch ns (the float form is off by "
          f"{abs(bad - float(E)):.0f} ns); mark-only stations index on their own grids; the page's alias table "
          f"reproduced (N=1 7.41 ms, N=14557 -69.0 ms, first danger N=1297, 1 in {54341 / len(small):.0f} at +-20 us); "
          "check-before-index FIRES on N=1 and N=14557, and on N=1297 only through RF12's 4-sd limit (HD-2 cannot see it); "
          "a noisy checker is UNINFORMATIVE, never a vacuous pass; an HD mark alone licenses nothing; a +19 us edge step is "
          "vetoed by HD-2; each success reports the first label error it cannot rule out (54,341 honest, 1,297 at 4 us)")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
