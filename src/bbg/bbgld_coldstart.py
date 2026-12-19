#!/usr/bin/env python3
"""bbgld_coldstart -- the decision a no-GNSS BBG clock makes before its ONE step (2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md: "The executive: a no-GNSS start", "one label, many marks" and the
consumer's rules under "Interfaces".  Pure: it takes bbgnd's SigNetCorrs (rtcm1313.sigcorr2_decode dicts) and this clock's
own observations from one capture set, and returns a DECISION with every number that made it (a gate is DATA).  It does
not touch the PHC: the step itself is bbgld's existing step path (EXTTS preflight, PPS-out gate closed, PEROUTs released,
step, re-establish, re-prove -- step first, then arm).

  1. Refuse a correction that is stale (bbgnd_now - epoch > max_age_s, from the message's own two stamps: no local clock),
     STEP_PENDING, or UNLOCKED; refuse an observation whose watermark verdict is not PASS.  Each refusal is logged.
  2. For each observation with a decoded LABEL: E0 = mark - (label + B), exact (sigmark).  Then CHECK BEFORE INDEXING
     against every other usable station's mark (sigmark.check_before_index): uninformative pairs count for nothing, a
     same-period mark cannot check the label, one informative failure rejects the candidate.
  3. Owners: a passing candidate's evidence must span >= min_owners distinct OWNERS (two stations of one owner could
     step together and agree on a wrong answer).  An unknown owner adds none.
  4. The step: a weighted mean over the stations that passed -- each label station by its own E0, each mark-only
     station by its E on the index the check chose -- so the most precise mark (RF12's bootstrap, tens of ns) carries it
     and the label only chose the index.  Its sd is inflated by sqrt(chi2/dof) when the stations disagree beyond their sds.
  5. would_open: whether a PPS-out gate WOULD open (HAT item 10's test, logged only; TimeHat has no gate): 3 sd within
     gate_ns, owners >= min_owners, and the success blind to no label error shorter than blind_min_n.  A pass with a
     blind spot (a weak label station leaves N = 1,297 frames unseen) is accepted for steering but never opens the gate.

    python3 bbgld_coldstart.py --selftest
"""
from fractions import Fraction
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigmark as S                                                    # noqa: E402

POLICY = {"max_age_s": 900.0,        # three missed 5 min confirmations [open on the page: 10-15 min]
          "tol_ns": 20_000.0,        # the check's cap; the working limit is min(cap, 4 sd of the pair)
          "min_owners": 2,           # [open for Bob: 2 or 3]
          "gate_ns": 100.0,          # HAT item 10 default: |bias| + 3 sd <= 100 ns
          "blind_min_n": 54341}      # blind only to the 22.4 h HD/RF12 cycle, or better


def _usable(corr, o, policy, log):
    sc = o["sigclock"]
    if o.get("wms_verdict") != "PASS":
        log.append({"sigclock": sc, "refused": f"watermark verdict {o.get('wms_verdict')!r}"}); return False
    if corr is None:
        log.append({"sigclock": sc, "refused": "no SigNetCorr"}); return False
    if corr["age_s"] < -60.0:
        # a correction FROM THE FUTURE (2026-12-19): its two stamps are on different scales, so its age, its staleness and
        # theta + omega x age are all wrong (the ten-year age that kept every label check failing at TimeHat)
        log.append({"sigclock": sc, "refused": f"correction age {corr['age_s']:.0f} s (from the future: its epoch and bbgnd's now "
                                              f"are on different scales)"}); return False
    if corr["age_s"] > policy["max_age_s"]:
        log.append({"sigclock": sc, "refused": f"correction {corr['age_s']:.0f} s old (> {policy['max_age_s']:.0f})"}); return False
    # THE UNCERTAINTY WINDOW (Bob, 2026-12-19 02:55Z: "allow anchoring within an uncertainty window, independent of the absolute
    # offset"): a drifting station is not banned as a class; it is usable while its bias, propagated to NOW, is known well enough.
    # The intake's sd_theta already holds the rate's wander up to the PUBLICATION (bbgnd's clock); what it cannot hold is the time
    # the frame has then spent in this host's hands, age_rx_s (the reader's receipt age), over which the published rate's own sd
    # (sd_omega, floored by the intake at the station's wander) grows the error.  sd_use = hypot(sd_theta, sd_omega x age_rx_s)
    # must sit under the check's cap, or the correction is refused by name.  An HD exciter at the 50 ppb floor is usable for
    # 400 s after receipt at the 20 us cap; a GPS-locked ATSC 3.0 station for days; 105.1's own wander shortens its window.
    sd_use = math.hypot(float(corr.get("sd_theta_ns") or 0.0), float(corr.get("sd_omega_ns_s") or 0.0) * float(corr.get("age_rx_s") or 0.0))
    if sd_use > policy["tol_ns"]:
        log.append({"sigclock": sc, "refused": f"uncertainty window: sd {sd_use:.0f} ns (sd_theta {float(corr.get('sd_theta_ns') or 0):.0f}, "
                                              f"sd_omega {float(corr.get('sd_omega_ns_s') or 0):.1f} ns/s x {float(corr.get('age_rx_s') or 0):.0f} s "
                                              f"since receipt) > {policy['tol_ns']:.0f}"}); return False
    if corr["step_pending"]:
        log.append({"sigclock": sc, "refused": "STEP_PENDING"}); return False
    if corr["unlocked"]:
        # UNLOCKED (2026-12-19, Survey + the lead): the station's frame clock is off GPS, but an off-frequency exciter does
        # not move whole frames, so its LABEL still fixes the integer; its MARK is refused for fine time (it is kept out of
        # the mark-only checkers and the owners below).  The flag stays on the wire as information
        log.append({"sigclock": sc, "refused": "UNLOCKED: mark not used for fine time (label integer only)"})
        return o.get("label_gps_ns") is not None
    return True


def _theta_now(c):
    """A correction's theta propagated to its publication time by its own rate: theta + omega x age (Survey, 2026-12-19).
    The desk publishes theta at its EPOCH and the station's omega beside it; a drifting HD exciter (-18.6 ppb measured)
    moves 22 us in a 20 min age, past the check's 20 us cap.  The age is the correction's own (bbgnd's clock at publish),
    never this host's PHC, whose error is the thing being solved.  The wander over the age is already in sd_theta."""
    # EXACT: SIGCORR v3 (2026-12-19) delivers theta as a Fraction of any size (a 27-year B for an unreferenced exciter counter), and
    # Fraction + float is a float again, which at 8.5e17 ns resolves 128 ns.  Fraction(float) is the float's exact value
    return Fraction(c["theta_ns"]) + Fraction(c["omega_ns_s"] * c["age_s"])


def _identify(o, corrs, log):
    """Which SigClock an observation belongs to (Survey, 2026-12-18).  SigClocks are named by STATION IDENTITY (HD facility
    id, ATSC 3.0 BSID), never by frequency: two sites can receive different co-channel stations on one frequency, and a
    frequency name would silently merge two transmitters.  A LABEL observation decoded its station, so it must name its
    SigClock.  A MARK-ONLY (folded) observation has no PIDS and carries only `freq_hz`: it is matched to the ONE published
    SigClock on that frequency, tagged identity_inferred, and refused when none or several are published there."""
    if o.get("sigclock"):
        return o
    f = o.get("freq_hz")
    if o.get("label_gps_ns") is not None:
        log.append({"sigclock": None, "freq_hz": f, "refused": "a decoded label must name its station"}); return None
    hits = sorted(n for n, c in corrs.items() if c is not None and f is not None and c.get("freq_hz") == f)
    if len(hits) != 1:
        log.append({"sigclock": None, "freq_hz": f, "refused": (f"no SigClock published on {f} Hz" if not hits else
                    f"{len(hits)} SigClocks published on {f} Hz ({', '.join(hits)}): identity ambiguous")})
        return None
    return dict(o, sigclock=hits[0], identity_inferred=True)


def decide(corrs, obs, owners, policy=None):
    """corrs: {sigclock: sigcorr2_decode dict}.  obs: [{'sigclock','mark_ns' (int, PHC),'label_gps_ns' (int/Fraction/None),
    'sd_ns' (the mark's sd INCLUDING its band-delay bound),'wms_verdict'}].  owners: {sigclock: owner}.
    -> {'ok', 'step_ns' (an exact Fraction: the PHC's error, so the step is -step_ns), 'sd_ns', 'label', 'owners',
    'first_blind_n', 'would_open', 'why', 'candidates', 'refusals'}."""
    pol = dict(POLICY, **(policy or {}))
    refusals = []
    obs = [r for r in (_identify(o, corrs, refusals) for o in obs) if r is not None]
    use = [o for o in obs if _usable(corrs.get(o["sigclock"]), o, pol, refusals)]
    C = {o["sigclock"]: corrs[o["sigclock"]] for o in use}
    sd_of = {o["sigclock"]: math.hypot(o["sd_ns"], C[o["sigclock"]]["sd_theta_ns"]) for o in use}
    cands = []
    for L in [o for o in use if o.get("label_gps_ns") is not None]:
        if C[L["sigclock"]].get("label_free"):
            # A LABEL_FREE correction carries theta = B mod period (the desk folds it: the producer never saw this station's
            # label), so it fixes the second to within one period only.  Using it in label_error_ns would make E0 wrong by
            # whole periods with nothing to say so (Survey, 2026-12-18: found while reading the gate for the lead).  The
            # station stays a MARK-ONLY owner (grid_label_ns is invariant to a whole-period shift of B); it cannot be the anchor.
            refusals.append({"sigclock": L["sigclock"], "refused": "label-free correction (theta is B mod period) cannot "
                                                                    "anchor the second; station used mark-only"})
            continue
        cL = C[L["sigclock"]]
        E0 = S.label_error_ns(L["mark_ns"], L["label_gps_ns"], _theta_now(cL))
        sd0 = sd_of[L["sigclock"]]
        marks = [(o["sigclock"], o["mark_ns"], _theta_now(C[o["sigclock"]]), C[o["sigclock"]]["period_ns"],
                  C[o["sigclock"]]["grid_phase_ns"], sd_of[o["sigclock"]])
                 for o in use if o["sigclock"] != L["sigclock"] and not C[o["sigclock"]]["unlocked"]]
        chk = S.check_before_index(E0, sd0, marks, pol["tol_ns"], label_period_ns=cL["period_ns"])
        cand = {"label": L["sigclock"], "E0_ns": E0, "sd0_ns": sd0, "check": chk}
        if chk["ok"]:
            ev = [(L["sigclock"], E0, sd0)]
            for (name, mark, B, P, g, sd), row in zip(marks, chk["rows"]):
                if row["pass"]:
                    ev.append((name, S.mark_only(mark, B, E0, P, g)["E_ns"], sd))
            own = {owners.get(n) for n, _, _ in ev if row_counts(n, L["sigclock"], chk) and owners.get(n)}
            # E stays EXACT (Fraction): it need not be small (a PHC near zero puts it at ~-1.4e18 ns).  Average the
            # small float differences from the label's E0, then add E0 back exactly.
            w = [1.0 / max(sd, 1e-3) ** 2 for _, _, sd in ev]
            dev = [float(e - E0) for _, e, _ in ev]
            dmean = sum(wi * d for wi, d in zip(w, dev)) / sum(w)
            mean = E0 + Fraction(dmean)
            sd = 1.0 / math.sqrt(sum(w))
            if len(ev) > 1:
                chi2 = sum(wi * (d - dmean) ** 2 for wi, d in zip(w, dev)) / (len(ev) - 1)
                if chi2 > 1.0: sd *= math.sqrt(chi2)
            cand.update(step_ns=mean, sd_ns=sd, owners=sorted(own), evidence=[{"sigclock": n, "E_ns": e, "sd_ns": s}
                                                                             for n, e, s in ev])
        cands.append(cand)
    good = [c for c in cands if c["check"]["ok"] and len(c["owners"]) >= pol["min_owners"]]
    if not good:
        why = ("no decoded label" if not cands else
               "no label passes its check" if not any(c["check"]["ok"] for c in cands) else
               f"evidence spans fewer than {pol['min_owners']} owners")
        return {"ok": False, "why": why, "candidates": cands, "refusals": refusals, "would_open": False}
    best = min(good, key=lambda c: c["sd_ns"])
    # two passing candidates that disagree are a DETECTION, unresolved: refuse
    for c in good:
        if abs(float(c["step_ns"] - best["step_ns"])) > 4.0 * math.hypot(c["sd_ns"], best["sd_ns"]) + 1.0:
            return {"ok": False, "why": f"passing labels {best['label']} and {c['label']} disagree by "
                    f"{float(c['step_ns'] - best['step_ns']):+.0f} ns", "candidates": cands, "refusals": refusals, "would_open": False}
    fb = best["check"]["first_blind_n"]
    reasons = []
    if 3.0 * best["sd_ns"] > pol["gate_ns"]: reasons.append(f"3 sd = {3 * best['sd_ns']:.0f} ns > {pol['gate_ns']:.0f} ns")
    if fb is not None and fb < pol["blind_min_n"]: reasons.append(f"blind to a label error of {fb} frames")
    return {"ok": True, "step_ns": best["step_ns"], "sd_ns": best["sd_ns"], "label": best["label"], "owners": best["owners"],
            "first_blind_n": fb, "would_open": not reasons, "why": "; ".join(reasons) or "all gate tests pass",
            "candidates": cands, "refusals": refusals}


def row_counts(name, label, chk):
    """A station counts toward the owners only if it is the label station or an informative label-checking pass."""
    if name == label: return True
    return any(r["name"] == name and r["pass"] and r["label_check"] for r in chk["rows"])


def _selftest():
    import random
    import rtcm1313 as R
    rnd = random.Random(1218)
    TF = S.TF_HD_NS; P12 = Fraction(2218 * 10 ** 6, 9); G12 = Fraction(100_300_0000, 9)
    T = 1_480_000_000 * 10 ** 9 + 123_456_789                       # GPS time of the capture set
    E = Fraction(-7_312_456_789_321, 1000)                           # the clock's hidden error (the blind step's kind)
    NOW = T + 60 * 10 ** 9
    B = {"HD-A": 3 * 3600e9 + 17.25e9 + 123456.0, "HD-B": 15.9e9 + 7_500.0, "RF12": 15.438e9 + 1_234.0}
    owners = {"HD-A": "owner1", "HD-B": "owner2", "RF12": "owner3"}

    FREQ = {"HD-A": 100_100_000, "HD-B": 99_500_000, "RF12": 207_000_000, "HD-A2": 100_100_000}
    def corr(sc, period, phase, sd_theta, age_s=60.0, flags=2, omega=0.0, theta=None):
        # theta defaults to B at the capture: with a rate, the published (epoch) value is B - omega x age so that
        # theta + omega x age is B again (the desk's convention)
        th = Fraction(B[sc]) - Fraction(omega * age_s) if theta is None else theta      # exact, as the intake publishes it
        f = R.sigcorr2_encode(sc, FREQ[sc], 3 if period == TF else 4, NOW - int(age_s * 1e9), th, omega, sd_theta, 0.0, 0.0, 2,
                              flags, "FoB0", period, float(phase), 0, 0, NOW)
        return R.sigcorr2_decode(R.parse_frames(f)[0][0])

    def corrs(**kw):
        c = {"HD-A": corr("HD-A", TF, 0, 100.0), "HD-B": corr("HD-B", TF, 0, 100.0), "RF12": corr("RF12", P12, G12, 10.0)}
        c.update(kw); return c

    def ob(sc, period, phase, sd, label=True, label_err_frames=0, verdict="PASS", extra=0.0):
        n = int((T - phase) / period) + 3; lab = phase + n * period
        mark = int(lab + Fraction(B[sc]) + E + Fraction(rnd.gauss(0, sd)) + Fraction(extra))
        return {"sigclock": sc, "mark_ns": mark, "label_gps_ns": (lab + label_err_frames * period) if label else None,
                "sd_ns": sd, "wms_verdict": verdict}

    def scene(hd_err=0, rf_sd=15.0, rf_label=False, hd_sd=200.0):
        # 200 ns: an HD mark averaged over a 6 s capture (64 blocks at Survey's 0.69 us per block; folded detector)
        return [ob("HD-A", TF, 0, hd_sd, label_err_frames=hd_err), ob("HD-B", TF, 0, hd_sd, label=False),
                ob("RF12", P12, G12, rf_sd, label=rf_label)]

    # 1. tonight's chain: one HD label, RF12 bootstrap marks, a second HD mark: the step is RF12-precise
    d = decide(corrs(), scene(), owners)
    assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - E)) < 60 and d["sd_ns"] < 25, d
    assert set(d["owners"]) == {"owner1", "owner3"} and d["first_blind_n"] == 54341 and d["would_open"], d
    # 1b. an honest 800 ns HD mark: the step is still RF12-precise, but N = 1,297 cannot be ruled out (sigmark's Monte
    #     Carlo: missed ~5 %), so the gate stays shut and says why
    d = decide(corrs(), scene(hd_sd=800.0), owners)
    assert d["ok"] and abs(d["step_ns"] - E) < 60 and d["first_blind_n"] == 1297 and not d["would_open"], d
    # 1c. a PHC near ZERO (no RTC, no NTP): E ~ -1.48e18 ns, kept exact through the decision
    for Ez in (-(T - 12_345_678_901), Fraction(3 * 365 * 86400 * 10 ** 9) + 17):
        E_save = E; E = Fraction(Ez)
        d = decide(corrs(), scene(), owners)
        assert d["ok"] and isinstance(d["step_ns"], Fraction) and abs(float(d["step_ns"] - E)) < 60, (Ez, d.get("why"))
        E = E_save
    # 1d. a 27-YEAR station bias (hd:fac67073's class: an exciter counter near the year 2000, B ~8.5e17 ns) on SIGCORR v3, with
    #     a rate and an age, kept EXACT from the wire through theta + omega x age to the step: the decision lands within the noise.
    #     (A float path loses 128 ns at this magnitude before any rounding of the answer.)
    B_save = B["HD-A"]; B["HD-A"] = Fraction(850_700_000_123_456_789) + Fraction(1, 4)
    d = decide(corrs(**{"HD-A": corr("HD-A", TF, 0, 100.0, age_s=600.0, omega=-773.2)}), scene(), owners)
    assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - E)) < 60 and d["sd_ns"] < 25, (d.get("why"), float(d["step_ns"] - E) if d["ok"] else None)
    B["HD-A"] = B_save
    # 2. the HD label wrong by one frame: RF12 fails the check, nothing is stepped
    d = decide(corrs(), scene(hd_err=1), owners)
    assert not d["ok"] and d["why"] == "no label passes its check", d
    # 3. the HD label wrong by 1,297 frames with a weak RF12 (4 us): accepted, but the blind spot keeps the gate shut
    d = decide(corrs(), scene(hd_err=1297, rf_sd=4000.0), owners)
    assert d["ok"] and d["first_blind_n"] == 1297 and not d["would_open"] and "blind" in d["why"], d
    # 4. RF12 STEP_PENDING, stale, or UNLOCKED: no other-period checker remains -> refused, each refusal logged
    for kw, why in ((dict(RF12=corr("RF12", P12, G12, 10.0, flags=2 | 4)), "STEP_PENDING"),
                    (dict(RF12=corr("RF12", P12, G12, 10.0, age_s=1000)), "old"),
                    (dict(RF12=corr("RF12", P12, G12, 10.0, flags=2 | 8)), "UNLOCKED"),
                    # 2026-12-19: an epoch on TAI-since-1970 against bbgnd's now on GPS-since-1980 -> age -3.16e8 s
                    (dict(RF12=corr("RF12", P12, G12, 10.0, age_s=-315_964_819 + 500)), "from the future")):
        d = decide(corrs(**kw), scene(), owners)
        assert not d["ok"] and any(why in r["refused"] for r in d["refusals"]), (why, d)
    # 4a. THE DRIFTING EXCITER (2026-12-19): HD-A's exciter runs -18.6 ppb, its correction is 800 s old (under max_age 900) and UNLOCKED.  With
    #     theta propagated by omega x age the label anchors and the step is RF12-precise; the UNLOCKED refusal names the mark
    #     only.  CONTROL: the same correction with omega 0 (theta stale by 14.9 us) fails the check (working limit min(20 us cap, 4 sd)).  And an UNLOCKED
    #     mark-only station (HD-B) is left out of the checkers and the decision still steps
    kw_d = dict(RF12=corr("RF12", P12, G12, 10.0), **{"HD-A": corr("HD-A", TF, 0, 300.0, age_s=800.0, flags=2 | 8, omega=-18.6)})
    d = decide(corrs(**kw_d), scene(), owners)
    assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - E)) < 60, d
    assert any(r["sigclock"] == "HD-A" and "label integer only" in r["refused"] for r in d["refusals"]), d["refusals"]
    kw_s = dict(kw_d); kw_s["HD-A"] = corr("HD-A", TF, 0, 300.0, age_s=800.0, flags=2 | 8, omega=0.0, theta=B["HD-A"] + 18.6 * 800.0)
    d = decide(corrs(**kw_s), scene(), owners)
    assert not d["ok"] and d["why"] == "no label passes its check", d
    # 4b. THE UNCERTAINTY WINDOW (Bob, 2026-12-19): the same drifting label station, its rate's sd on the wire at the intake's 50 ppb
    #     floor (50 ns/s), held in this host's hands for 800 s after receipt: sd_use = hypot(300, 50 x 800) = 40 us > the 20 us cap,
    #     refused BY NAME and the decision has no label.  Held 200 s: 10 us, inside the window, the label anchors and the step is
    #     RF12-precise.  So a drifting station is gated by what its bias is known to NOW, never banned as a class; and a correction
    #     with no sd_omega on the wire (every frame before this) is unchanged (age_rx_s absent -> window = sd_theta alone)
    kw_w = dict(kw_d); kw_w["HD-A"] = dict(kw_d["HD-A"], sd_omega_ns_s=50.0, age_rx_s=800.0)
    d = decide(corrs(**kw_w), scene(), owners)
    assert not d["ok"] and d["why"] == "no decoded label" and any(r["sigclock"] == "HD-A" and "uncertainty window" in r["refused"]
                                                                   and "sd 4000" in r["refused"] for r in d["refusals"]), d
    kw_w["HD-A"] = dict(kw_d["HD-A"], sd_omega_ns_s=50.0, age_rx_s=200.0)
    d = decide(corrs(**kw_w), scene(), owners)
    assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - E)) < 60, d
    d = decide(corrs(**{"HD-B": corr("HD-B", TF, 0, 100.0, flags=2 | 8)}), scene(), owners)
    assert d["ok"] and abs(float(d["step_ns"] - E)) < 60 and not any(e["sigclock"] == "HD-B" for c in d["candidates"] for e in c.get("evidence", [])), d
    assert any(r["sigclock"] == "HD-B" and "label integer only" in r["refused"] for r in d["refusals"]), d["refusals"]
    # 4b. a LABEL-FREE RF12 correction (flags 2 | 16, theta folded mod P) may serve as the mark-only checker (same step as
    #     case 1) but never as the anchor: with RF12 the only labelled station, the decision refuses and names the gate
    kw_lf = dict(RF12=corr("RF12", P12, G12, 10.0, flags=2 | 16))
    d = decide(corrs(**kw_lf), scene(), owners)
    assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - E)) < 60 and "owner3" in d["owners"], d
    sc_lf = [ob("HD-A", TF, 0, 200.0, label=False), ob("HD-B", TF, 0, 200.0, label=False), ob("RF12", P12, G12, 15.0, label=True)]
    d = decide(corrs(**kw_lf), sc_lf, owners)
    assert not d["ok"] and any("label-free" in r["refused"] for r in d["refusals"]), d
    d = decide(corrs(), sc_lf, owners)                               # control: the same scene with a WHOLE RF12 theta anchors
    assert d["ok"] and d["label"] == "RF12", d
    # 5. a failed watermark verdict on RF12's capture: refused the same way
    sc5 = scene(); sc5[2]["wms_verdict"] = "FAIL:drop"
    d = decide(corrs(), sc5, owners)
    assert not d["ok"] and any("verdict" in r["refused"] for r in d["refusals"]), d
    # 6. HD-A and RF12 under ONE owner: the evidence spans one owner -> refused
    d = decide(corrs(), scene(), dict(owners, RF12="owner1"))
    assert not d["ok"] and "owners" in d["why"], d
    # 7. RF12's L1 also decoded: two labels, both right -> both candidates pass on the SAME evidence and give the same
    #    weighted step (a tie, so which label is named does not matter); owners >= 2
    d = decide(corrs(), scene(rf_label=True), owners)
    assert d["ok"] and abs(float(d["step_ns"] - E)) < 60 and len(d["owners"]) >= 2, d
    assert all(c["check"]["ok"] for c in d["candidates"]) and \
        abs(d["candidates"][0]["step_ns"] - d["candidates"][1]["step_ns"]) < 1e-3
    # 8. two labels, HD-A's wrong by one frame: HD-A's candidate fails; RF12's passes, HD-A's MARK agrees (B mod Tf is
    #    immune to its label), so the label error is attributed, not a disagreement
    d = decide(corrs(), scene(hd_err=1, rf_label=True), owners)
    hd_c = [c for c in d["candidates"] if c["label"] == "HD-A"][0]
    assert d["ok"] and d["label"] == "RF12" and not hd_c["check"]["ok"], d
    # 9. an EDGE step at HD-A not yet in bbgnd (+19 us in its mark): HD-B's mark vetoes HD-A's candidate; with RF12's L1
    #    decoded, RF12's candidate fails too, because HD-A's mark disagrees there -> refused, nothing stepped
    sc9 = scene(rf_label=True); sc9[0] = ob("HD-A", TF, 0, 200.0, extra=19_000)
    d = decide(corrs(), sc9, owners)
    assert not d["ok"] and d["why"] == "no label passes its check", d
    assert all(any(r["fail"] for r in c["check"]["rows"]) for c in d["candidates"]), d
    # 11. IDENTITY (Survey): a folded mark carries only its frequency.  Matched to the one SigClock published there, it
    #     still carries the step; with a second (co-channel) SigClock published on that frequency it is refused, and the
    #     decision goes ahead without it; a decoded label that does not name its station is refused
    sc11 = scene(); sc11[1] = dict(sc11[1], freq_hz=FREQ["HD-B"]); del sc11[1]["sigclock"]
    d = decide(corrs(), sc11, owners)
    assert d["ok"] and abs(float(d["step_ns"] - E)) < 60 and any(e["sigclock"] == "HD-B" for e in
                                                                 [x for c in d["candidates"] for x in c.get("evidence", [])]), d
    B["HD-A2"] = B["HD-B"] + 3_333.0
    d = decide(corrs(**{"HD-A2": corr("HD-A2", TF, 0, 100.0)}), [dict(sc11[0]), dict(sc11[1], freq_hz=FREQ["HD-A"]), sc11[2]],
               owners)
    assert any("ambiguous" in r["refused"] for r in d["refusals"]) and d["ok"], d
    sc11b = scene(); del sc11b[0]["sigclock"]; sc11b[0]["freq_hz"] = FREQ["HD-A"]
    d = decide(corrs(), sc11b, owners)
    assert not d["ok"] and any("must name its station" in r["refused"] for r in d["refusals"]), d
    # 10. no decoded label at all: refused
    sc10 = scene(); sc10[0]["label_gps_ns"] = None
    assert decide(corrs(), sc10, owners)["why"] == "no decoded label"
    print("selftest OK -- tonight's chain (one HD label, RF12 marks) steps to the hidden error within "
          f"{abs(float(decide(corrs(), scene(), owners)['step_ns'] - E)):.0f} ns on RF12's precision with the gate test "
          "passing (an 800 ns HD mark keeps it shut: blind to N = 1,297); exact with the PHC near zero or 3 years off; a one-frame label error is refused; a 1,297-frame error under a weak RF12 is accepted but keeps the gate "
          "shut; STEP_PENDING, stale, an UNLOCKED checker, a failed watermark verdict and a single owner are each refused with the "
          "reason logged; an UNLOCKED label station anchors the integer with its theta propagated by omega x age (a stale theta fails the check); "
          "two right labels agree on one step, and a wrong one is attributed by that station's own mark; an unpublished "
          "+19 us edge step is refused; no label, no step; a folded mark known only by frequency is matched to the one "
          "SigClock published there and refused when a co-channel second one makes it ambiguous")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
