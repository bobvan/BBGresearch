#!/usr/bin/env python3
"""bbgld_coldstart -- the decision a no-GNSS BBG clock makes before its ONE step (2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md: "The executive: a no-GNSS start", "one label, many marks" and the
consumer's rules under "Interfaces".  Pure: it takes bbgnd's SigNetCorrs (rtcm1313.sigcorr2_decode dicts) and this clock's
own observations from one capture set, and returns a DECISION with every number that made it (a gate is DATA).  It does
not touch the PHC: the step itself is bbgld's existing step path (EXTTS preflight, PPS-out gate closed, PEROUTs released,
step, re-establish, re-prove -- step first, then arm).

  0. CARRY every mark to ONE epoch (Survey, 2026-12-20, from TimeHat's scoring): a capture set's marks are seconds apart (HD
     18 s before RF12 in one coldstart capture), and the PHC's error E moves at its own rate between them, so E from two marks
     compared or averaged at their own times differs by rate x gap -- 20 us to 0.35 ms on TimeHat while its steering ran away,
     the 19 "detection" refusals.  The rate comes from the marks themselves: each carries frame_rate_ppb, the station's frame
     rate measured against the WATERMARK (PHC time) in that capture, so the PHC's rate is -(frame_rate_ppb + omega), omega the
     station's published dB/dt (sign MEASURED on TimeHat's labelled marks, below).  It exists before any decision (a KF's rate
     does not), and it is independent of the steering law.  The set's rate is their weighted mean (sds floored at what was
     measured), and the decision is E at the EPOCH: by default the most precise mark's own time, which decide_set
     then stamps the message with (t_phc_ns), so the step keeps that mark's precision.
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

POLICY = {"max_age_s": 1500.0,       # >= producer cadence + decode latency + ONE refused producer capture (Survey, 2026-12-20):
                                     # MadHat 10 min + ~5 min + 10 min.  900 s (it assumed 5 min confirmations) failed on the FIRST
                                     # refusal by construction: run 2 lost the 18:35Z decision to one wms-refused MadHat capture
                                     # (run 2's scoring: docs/measurements/2026-12-20-timehat-cold-start-run2-scored.md).  Next: grow the correction's sd with
                                     # its age (RATE_WANDER x age, once checked against measured scatter) and keep this as a backstop
          "tol_ns": 20_000.0,        # the check's cap; the working limit is min(cap, 4 sd of the pair)
          "min_owners": 2,           # [open for Bob: 2 or 3]
          "gate_ns": 100.0,          # HAT item 10 default: |bias| + 3 sd <= 100 ns
          "blind_min_n": 54341,      # blind only to the 22.4 h HD/RF12 cycle, or better
          "nts_join": 3.0,           # NTS (or a joined set) indexes a station only if its bound <= (half-period)/3: the chain's join
          "rate_prior_ppb": 5000.0,  # no mark in the set carries a rate: carry nothing and widen each mark by this x its distance
                                     # from the epoch (a TCXO's tolerance with margin), so marks seconds apart stop checking each other
          "rate_clip_k": 5.0}        # a member rate this many of its own sd from the set's weighted median is dropped, by name

# THE FLOOR on a mark's own PHC-rate sd, by observable (3 HD frame, 4 ATSC 3.0 frame).  MEASURED on TimeHat 2026-12-20, the 3.5 h
# after the cold-start step, against truth (PPS on the PHC), rates -0.34 to -19 ppm: -(frame_rate_ppb + p) had median -60 ppb and
# sd ~100-120 on the two on-frequency HD stations (fac74178, fac28621, whose B was flat to +-1 ns/s), where their own sds said
# 5-25; RF12's -frame_rate_ppb matched truth to 12-20 ppb where its sd said 1-8.  The floors are those errors: 130 ppb and 20 ppb,
# 2.5 ns and 0.4 ns over 19 s.  NOTE (not this fix): theta is B at the correction's publication, not at each mark's time; for a
# locked station omega x (mark - publication) is under a ns, for an off-frequency one it is not -- its mark is UNLOCKED anyway.
RATE_SD_FLOOR_PPB = {3: 130.0, 4: 20.0}
RATE_SD_DEFAULT_PPB = 200.0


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


def _phc_rate(use, C, pol):
    """The PHC's rate (dE/dt, ns per PHC second; positive = the PHC gaining) from the set's own marks.  Per mark:
    p = -(frame_rate_ppb + omega).  SIGN MEASURED, not assumed (TimeHat 2026-12-20, labelled HD marks over 3.5 h against
    truth): B = mark - label - E_truth (the desk's B) of the off-frequency fac67073 fitted dB/dt = +590 ns/s where -(fr + p)
    read +479 from 27 marks -- the same sign, so omega = dB/dt = -s and fr = s - p.  UNLOCKED stations are not members (their
    omega does not track).  -> record dict: ok, ppb, sd_ppb, source, members."""
    mem = []
    for o in use:
        c = C[o["sigclock"]]
        if c["unlocked"] or o.get("frame_rate_ppb") is None:
            continue
        fl = RATE_SD_FLOOR_PPB.get(c.get("observable_code"), RATE_SD_DEFAULT_PPB)     # the decoded dict names it; the code is the key
        sd = math.hypot(float(o.get("frame_rate_sd_ppb") or 0.0), float(o.get("wm_rate_sd_ppb") or 0.0), fl,
                        float(c.get("sd_omega_ns_s") or 0.0))
        mem.append({"sigclock": o["sigclock"], "p_ppb": -(float(o["frame_rate_ppb"]) + float(c.get("omega_ns_s") or 0.0)),
                    "sd_ppb": sd, "kept": True})
    if not mem:
        return {"ok": False, "ppb": 0.0, "sd_ppb": float(pol["rate_prior_ppb"]), "source": "prior: no mark carries a rate",
                "members": []}
    srt = sorted(mem, key=lambda m: m["p_ppb"]); w = [1.0 / m["sd_ppb"] ** 2 for m in srt]; acc, med = 0.0, srt[0]["p_ppb"]
    for m, wi in zip(srt, w):                                        # the weighted median: one wild member cannot move it
        acc += wi
        if acc >= 0.5 * sum(w): med = m["p_ppb"]; break
    for m in mem:
        m["kept"] = abs(m["p_ppb"] - med) <= pol["rate_clip_k"] * m["sd_ppb"]
    k = [m for m in mem if m["kept"]]
    w = [1.0 / m["sd_ppb"] ** 2 for m in k]
    pm = sum(wi * m["p_ppb"] for wi, m in zip(w, k)) / sum(w); sd = 1.0 / math.sqrt(sum(w))
    if len(k) > 1:
        chi2 = sum(wi * (m["p_ppb"] - pm) ** 2 for wi, m in zip(w, k)) / (len(k) - 1)
        if chi2 > 1.0: sd *= math.sqrt(chi2)
    return {"ok": True, "ppb": pm, "sd_ppb": sd, "source": f"{len(k)} of {len(mem)} marks' watermark rates", "members": mem}


def _carry(o, rate, epoch_ns):
    """One mark carried to the epoch: E(epoch) = E(mark) + p (epoch - mark), i.e. the MARK moves by p x gap (exactly the change
    in the PHC's error), and its sd grows by the rate's sd x gap.  The gap is a PHC-time difference, so the PHC's own offset
    cancels in it (E may be seconds; p x E is not needed)."""
    gap_s = float(Fraction(epoch_ns) - Fraction(o["mark_ns"])) / 1e9
    sh = rate["ppb"] * gap_s; sdc = rate["sd_ppb"] * abs(gap_s)
    return dict(o, mark_ns=Fraction(o["mark_ns"]) + Fraction(sh), sd_ns=math.hypot(float(o["sd_ns"]), sdc),
                mark_raw_ns=o["mark_ns"], carry_ns=sh, carry_sd_ns=sdc, gap_s=gap_s)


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


def _wmean(ev):
    """[(name, E exact, sd)] -> (weighted mean, exact; its sd, inflated by sqrt(chi2/dof) when the members disagree)."""
    E_ref = ev[0][1]
    w = [1.0 / max(sd, 1e-3) ** 2 for _, _, sd in ev]
    dev = [float(e - E_ref) for _, e, _ in ev]
    dm = sum(wi * d for wi, d in zip(w, dev)) / sum(w)
    sd = 1.0 / math.sqrt(sum(w))
    if len(ev) > 1:
        chi2 = sum(wi * (d - dm) ** 2 for wi, d in zip(w, dev)) / (len(ev) - 1)
        if chi2 > 1.0: sd *= math.sqrt(chi2)
    return E_ref + Fraction(dm), sd


def _nts_record(nts):
    # the NTS interval as the decision record keeps it (E_ns is the PHC's error to a few ms: the record only, never a journal line)
    # roots / n_roots: the independent witnesses consensus counted (Survey, 2026-12-20) -- computed there, so KEPT here, never dropped
    return {k: nts.get(k) for k in ("ok", "split", "E_ns", "h_ns", "n_operators", "n_heard", "n_roots", "roots", "members", "why",
                                    "per_operator")}


def _decide_nts(nts, use, C, sd_of, cands, owners, pol, refusals):
    """THE TIME-ANCHOR ENSEMBLE (Bob, 2026-12-20): the clock decides for itself.  NTS, at least two operators agreeing within their
    bounds, says WHICH second; bbgnd's clock products and this clock's own marks say WHERE in it, to ns.  Neither is an authority:
    each is a witness, and a witness that disagrees beyond its bound is refused by name, never averaged in.  A chain, coarse to
    fine: NTS indexes every station whose half-period is at least nts_join x its bound; those stations, combined, index the rest.
    The second broadcaster is a confirmation, not a requirement, so owners are recorded and not counted (they all share bbgnd's
    provenance; the NTS operators do not)."""
    K = S.K
    E_nts = Fraction(nts["E_ns"]); h = float(nts["h_ns"])
    pending = [o for o in use if not C[o["sigclock"]]["unlocked"]]
    prior_E, prior_b, src = E_nts, h, "NTS"
    acc, chain, refused_by_nts = [], [], 0
    while pending:
        joined = []
        for o in list(pending):
            c = C[o["sigclock"]]
            if prior_b > float(c["period_ns"]) / 2.0 / pol["nts_join"]:
                continue
            pending.remove(o)
            sd = sd_of[o["sigclock"]]
            m = S.mark_only(o["mark_ns"], _theta_now(c), prior_E, c["period_ns"], c["grid_phase_ns"])
            r = float(m["E_ns"] - prior_E)
            if abs(r) > prior_b + K * sd:
                refused_by_nts += 1
                refusals.append({"sigclock": o["sigclock"], "refused": f"implied time {r / 1e6:+.3f} ms from {src}, outside its bound "
                                                                        f"{prior_b / 1e6:.3f} ms + {K:.0f} sd ({sd:.0f} ns)"})
                continue
            joined.append((o["sigclock"], m["E_ns"], sd))
        if not joined:
            break
        chain.append({"from": src, "bound_ns": prior_b, "joined": [n for n, _, _ in joined]})
        acc += joined
        prior_E, sd_acc = _wmean(acc)
        prior_b, src = K * sd_acc, "the stations already joined"
    for o in pending:
        refusals.append({"sigclock": o["sigclock"], "refused": f"not indexed: the finest bound reached ({prior_b / 1e6:.3f} ms) exceeds "
                                                                f"a third of its half-period ({float(C[o['sigclock']]['period_ns']) / 6e6:.3f} ms)"})
    base = {"anchor": "nts", "nts": _nts_record(nts), "chain": chain, "candidates": cands, "refusals": refusals,
            "operators": nts.get("members"), "first_blind_n": None}
    if not acc:
        why = ("no SoOP mark agrees with NTS" if refused_by_nts else
               "no SoOP mark can be indexed by NTS" if use else "no usable SoOP mark")
        return dict(base, ok=False, why=why, would_open=False)
    for i in range(len(acc)):
        for j in range(i + 1, len(acc)):
            (a, Ea, sa), (b, Eb, sb) = acc[i], acc[j]
            if abs(float(Ea - Eb)) > K * math.hypot(sa, sb) + 1.0:
                return dict(base, ok=False, would_open=False, why=f"{a} and {b} each agree with NTS but disagree with each other by "
                                                                   f"{float(Ea - Eb):+.0f} ns: detection")
    mean, sd = _wmean(acc)
    fine = min(acc, key=lambda t: t[2])[0]
    labels = []
    for c in cands:
        # a decoded label is one more anchor of WHICH frame.  One that passes its own check and disagrees is a detection; one that
        # failed its own check is already attributed (by the other stations' marks), and NTS is logged beside it
        dE = float(c["E0_ns"] - mean); P = float(C[c["label"]]["period_ns"])
        agree = abs(dE) <= K * math.hypot(c["sd0_ns"], sd) + 1.0
        labels.append({"label": c["label"], "own_check": c["check"]["ok"], "agrees": agree, "frames_off": round(dE / P)})
        if c["check"]["ok"] and not agree:
            return dict(base, ok=False, would_open=False, labels=labels,
                        why=f"label {c['label']} passes its own check but is {round(dE / P)} frames from the NTS-anchored marks: detection")
    reasons = [f"3 sd = {3 * sd:.0f} ns > {pol['gate_ns']:.0f} ns"] if 3.0 * sd > pol["gate_ns"] else []
    return dict(base, ok=True, step_ns=mean, sd_ns=sd, label=f"NTS+{fine}", fine=fine,
                confirmations=[n for n, _, _ in acc if n != fine], owners=sorted({owners[n] for n, _, _ in acc if owners.get(n)}),
                labels=labels, evidence=[{"sigclock": n, "E_ns": e, "sd_ns": s} for n, e, s in acc],
                would_open=not reasons, why="; ".join(reasons) or "all gate tests pass")


def decide(corrs, obs, owners, policy=None, nts=None, epoch_ns=None):
    """corrs: {sigclock: sigcorr2_decode dict}.  obs: [{'sigclock','mark_ns' (int, PHC),'label_gps_ns' (int/Fraction/None),
    'sd_ns' (the mark's sd INCLUDING its band-delay bound),'wms_verdict'}].  owners: {sigclock: owner}.
    -> {'ok', 'step_ns' (an exact Fraction: the PHC's error, so the step is -step_ns), 'sd_ns', 'label', 'owners',
    'first_blind_n', 'would_open', 'why', 'candidates', 'refusals', 'anchor'}.
    nts: bbgld_nts.consensus() at the set's PHC time, or None.  Agreeing NTS takes the NTS path (_decide_nts: no owner count);
    an NTS split (operators heard but disagreeing) refuses; NTS unheard falls back to the label path with its owner rule.
    epoch_ns: the PHC time the decision is FOR; default the MOST PRECISE usable mark's own time (it then carries nothing, so the
    step keeps its precision), else the latest mark.  Every mark is carried there first (step 0), and the result names it:
    'epoch_phc_ns' (decide_set stamps the decision with it), 'phc_rate_ppb' (dE/dt; None when no mark carried a rate),
    'phc_rate_sd_ppb', 'rate' (the members)."""
    pol = dict(POLICY, **(policy or {}))
    refusals = []
    obs = [r for r in (_identify(o, corrs, refusals) for o in obs) if r is not None]
    use = [o for o in obs if _usable(corrs.get(o["sigclock"]), o, pol, refusals)]
    C = {o["sigclock"]: corrs[o["sigclock"]] for o in use}
    fine_ok = [o for o in use if not C[o["sigclock"]]["unlocked"]]
    if epoch_ns is None and fine_ok:
        epoch_ns = min(fine_ok, key=lambda o: math.hypot(float(o["sd_ns"]), float(C[o["sigclock"]]["sd_theta_ns"])))["mark_ns"]
    if epoch_ns is None and obs:
        epoch_ns = max(o["mark_ns"] for o in obs)
    rate = _phc_rate(use, C, pol)
    use = [_carry(o, rate, epoch_ns) for o in use]
    res = _decide_routes(corrs, use, C, owners, pol, nts, refusals)
    # phc_rate_ppb is a MEASUREMENT or None (Caleb, 2026-12-20): with no rate on the wire the prior is this carry's widening, not
    # a rate, and a consumer that took 0 +- 5000 ppb as one would seed its KF and size its step from it
    res.update(epoch_phc_ns=epoch_ns, phc_rate_ppb=rate["ppb"] if rate["ok"] else None,
               phc_rate_sd_ppb=rate["sd_ppb"] if rate["ok"] else None, rate=dict(rate, carried=[
        {"sigclock": o["sigclock"], "gap_s": round(o["gap_s"], 3), "carry_ns": round(o["carry_ns"], 1), "carry_sd_ns": round(o["carry_sd_ns"], 1)}
        for o in use]))
    return res


def _decide_routes(corrs, use, C, owners, pol, nts, refusals):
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
    if nts is not None and nts.get("ok"):
        return _decide_nts(nts, use, C, sd_of, cands, owners, pol, refusals)
    if nts is not None and nts.get("split"):
        return {"ok": False, "anchor": "nts", "nts": _nts_record(nts), "why": f"NTS operators disagree: detection ({nts.get('why')})",
                "candidates": cands, "refusals": refusals, "would_open": False}
    res = _decide_label(cands, owners, pol, refusals)
    res["anchor"] = "label"
    if nts is not None:
        res["nts"] = _nts_record(nts)
        res["why"] = f"{res['why']} (label path: {nts.get('why')})"
    return res


def _decide_label(cands, owners, pol, refusals):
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

    def ob(sc, period, phase, sd, label=True, label_err_frames=0, verdict="PASS", extra=0.0, fr=0.0):
        # fr: the mark's watermark frame rate (ppb).  These scenes hold the PHC still and the stations on frequency, so 0.
        # The label is the one whose frame ARRIVES near T (true arrival = label + B): every mark of a set lands within a period
        # of T + E in PHC time, as a real capture's do.  (Before the epoch carry, labels were counted from T itself, which put
        # HD-A's mark three hours from the others in PHC time; nothing then depended on a mark's time.)
        n = int((T - Fraction(B[sc]) - phase) / period) + 3; lab = phase + n * period
        mark = int(lab + Fraction(B[sc]) + E + Fraction(rnd.gauss(0, sd)) + Fraction(extra))
        return {"sigclock": sc, "mark_ns": mark, "label_gps_ns": (lab + label_err_frames * period) if label else None,
                "sd_ns": sd, "wms_verdict": verdict, "frame_rate_ppb": fr, "frame_rate_sd_ppb": 2.0}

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
    # 1d. a 27-YEAR station bias (one HD exciter's class: a counter near the year 2000, B ~8.5e17 ns) on SIGCORR v3, with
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
    # 3b. RUN 2's CASE (2026-12-20): one refused MadHat capture leaves RF12's correction ~1400 s old; it is ACCEPTED and the step is
    #     RF12-precise.  The FIRING half of the max_age raise: the same correction under the old 900 s limit is refused as old
    d = decide(corrs(RF12=corr("RF12", P12, G12, 10.0, age_s=1400.0)), scene(), owners)
    assert d["ok"] and abs(float(d["step_ns"] - E)) < 60 and d["sd_ns"] < 25, (d.get("why"), d.get("refusals"))
    d = decide(corrs(RF12=corr("RF12", P12, G12, 10.0, age_s=1400.0)), scene(), owners, policy=dict(POLICY, max_age_s=900.0))
    assert not d["ok"] and any(r.get("sigclock") == "RF12" and "old" in r["refused"] for r in d["refusals"]), d
    # 4. RF12 STEP_PENDING, stale, or UNLOCKED: no other-period checker remains -> refused, each refusal logged
    for kw, why in ((dict(RF12=corr("RF12", P12, G12, 10.0, flags=2 | 4)), "STEP_PENDING"),
                    (dict(RF12=corr("RF12", P12, G12, 10.0, age_s=POLICY["max_age_s"] + 100)), "old"),
                    (dict(RF12=corr("RF12", P12, G12, 10.0, flags=2 | 8)), "UNLOCKED"),
                    # 2026-12-19: an epoch on TAI-since-1970 against bbgnd's now on GPS-since-1980 -> age -3.16e8 s
                    (dict(RF12=corr("RF12", P12, G12, 10.0, age_s=-315_964_819 + 500)), "from the future")):
        d = decide(corrs(**kw), scene(), owners)
        assert not d["ok"] and any(why in r["refused"] for r in d["refusals"]), (why, d)
    # 4a. THE DRIFTING EXCITER (2026-12-19): HD-A's exciter runs -18.6 ppb, its correction is 800 s old (under max_age) and UNLOCKED.  With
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
    # 12. THE NTS PATH (Bob, 2026-12-20): a time-anchor ensemble.  NTS (>= 2 operators agreeing) says which second; one SoOP the fine time
    import bbgld_nts as NT
    def N(off_ms=4.0, h_ms=10.0):
        return {"ok": True, "E_ns": float(E) + off_ms * 1e6, "h_ns": h_ms * 1e6, "n_operators": 4, "n_heard": 5,
                "members": ["op1", "op2", "op3", "op4"], "why": "NTS: test interval"}
    nolab = [ob("HD-A", TF, 0, 200.0, label=False), ob("HD-B", TF, 0, 200.0, label=False), ob("RF12", P12, G12, 15.0, label=False)]
    # 12a. TIMEHAT'S CASE: no label decoded anywhere.  The label path refuses ("no decoded label"); the NTS path steps RF12-precise
    #      with the gate test passing, the HD marks as confirmations
    assert decide(corrs(), nolab, owners)["why"] == "no decoded label"
    d = decide(corrs(), nolab, owners, nts=N())
    assert d["ok"] and d["anchor"] == "nts" and d["fine"] == "RF12" and abs(float(d["step_ns"] - E)) < 60 and d["would_open"], d
    assert set(d["confirmations"]) == {"HD-A", "HD-B"} and d["chain"][0]["from"] == "NTS" and d["first_blind_n"] is None, d
    #      ... and from a REAL consensus over six simulated operators, each honest within its RFC 5905 bound
    rows = [{"server": f"t.op{k}.net", "t_phc_ns": T, "E_ns": float(E) + rnd.uniform(-0.9, 0.9) * b * 1e6, "bound_ns": b * 1e6}
            for k, b in enumerate((10, 14, 19, 20, 15, 30))]
    cn = NT.consensus(rows, T); assert cn["ok"], cn
    d = decide(corrs(), nolab, owners, nts=cn); assert d["ok"] and abs(float(d["step_ns"] - E)) < 60, (cn, d.get("why"))
    assert d["nts"]["n_roots"] == 6 and len(d["nts"]["roots"]) == 6, d["nts"]          # the witnesses counted reach the record
    # 12b. ONE broadcaster under ONE owner suffices: a second is a confirmation, not a requirement
    d = decide(corrs(), [nolab[2]], {"RF12": "owner3"}, nts=N())
    assert d["ok"] and d["fine"] == "RF12" and d["confirmations"] == [] and abs(float(d["step_ns"] - E)) < 60, d
    # 12c. RF12's correction 38 ms off (WBBM's 12-17 step, before bbgnd has it): refused BY NTS, by name; the HD marks carry the
    #      step; RF12 alone: refused
    bad = dict(RF12=corr("RF12", P12, G12, 10.0, theta=Fraction(B["RF12"]) + 38_000_000))
    d = decide(corrs(**bad), nolab, owners, nts=N())
    assert d["ok"] and d["fine"] != "RF12" and abs(float(d["step_ns"] - E)) < 1000 and \
        any(r["sigclock"] == "RF12" and "from NTS" in r["refused"] for r in d["refusals"]), d
    d = decide(corrs(**bad), [nolab[2]], owners, nts=N())
    assert not d["ok"] and d["why"] == "no SoOP mark agrees with NTS", d
    # 12d. NTS too wide to index RF12 directly (60 ms > 41 ms): the HD marks join first and index RF12, a two-link chain, still
    #      RF12-precise; RF12 alone cannot be indexed and is refused by name
    d = decide(corrs(), nolab, owners, nts=N(h_ms=60.0, off_ms=20.0))
    assert d["ok"] and d["fine"] == "RF12" and len(d["chain"]) == 2 and d["chain"][1]["joined"] == ["RF12"] and \
        abs(float(d["step_ns"] - E)) < 60, d
    d = decide(corrs(), [nolab[2]], owners, nts=N(h_ms=60.0))
    assert not d["ok"] and any("not indexed" in r["refused"] for r in d["refusals"]), d
    # 12e. two stations each inside NTS's bound but 5 ms apart (HD-B's published bias wrong by 5 ms): a detection, refused
    d = decide(corrs(**{"HD-B": corr("HD-B", TF, 0, 100.0, theta=Fraction(B["HD-B"]) + 5_000_000)}), nolab, owners, nts=N())
    assert not d["ok"] and "detection" in d["why"], d
    # 12f. labels on the NTS path: a right label agrees; a one-frame error (fails its own check) is attributed and the step goes
    #      ahead; a 1,297-frame error that PASSES its own check under a weak RF12 (the label path accepts it, blind to N = 1,297)
    #      disagrees with NTS by 1,297 frames: a detection, refused
    d = decide(corrs(), scene(), owners, nts=N())
    assert d["ok"] and d["labels"] == [{"label": "HD-A", "own_check": True, "agrees": True, "frames_off": 0}], d
    d = decide(corrs(), scene(hd_err=1), owners, nts=N())
    assert d["ok"] and abs(float(d["step_ns"] - E)) < 60 and not d["labels"][0]["own_check"] and d["labels"][0]["frames_off"] == -1, d
    assert decide(corrs(), scene(hd_err=1297, rf_sd=4000.0), owners)["ok"]
    d = decide(corrs(), scene(hd_err=1297, rf_sd=4000.0), owners, nts=N())
    assert not d["ok"] and "-1297 frames" in d["why"] and "detection" in d["why"], d
    # 12g. NTS unheard -> the label path with its owner rule, and the record says so; NTS heard but split -> refused, a detection
    d = decide(corrs(), scene(), owners, nts={"ok": False, "n_heard": 1, "why": "NTS: 1 operator(s) heard"})
    assert d["ok"] and d["anchor"] == "label" and "label path" in d["why"], d
    d = decide(corrs(), scene(), owners, nts={"ok": False, "split": True, "n_heard": 4, "why": "NTS: 2 of 4 operators agree, not a majority"})
    assert not d["ok"] and "disagree: detection" in d["why"], d
    # 12h. an UNLOCKED station's mark carries no fine time on the NTS path either
    d = decide(corrs(**{"HD-B": corr("HD-B", TF, 0, 100.0, flags=2 | 8)}), nolab, owners, nts=N())
    assert d["ok"] and "HD-B" not in d["confirmations"] and d["fine"] == "RF12", d
    # 13. THE EPOCH CARRY (Survey, 2026-12-20: TimeHat's 19 "detection" refusals).  A PHYSICAL plant, built from the physics and
    #     not from the code's formula: the frame that arrives t_off after T; the PHC's error then is E + p x t_off (the PHC gaining
    #     at p); the station's frames at fractional error s, which the WATERMARK (PHC time) sees as (1 + s)/(1 + p) - 1; omega on
    #     the wire is the desk's dB/dt, 1/(1 + s) - 1.  B is held at B[sc] for each station's ONE mark (theta + omega x age is B at
    #     the capture; see the NOTE at RATE_SD_FLOOR_PPB).
    def ob_t(sc, period, phase, sd, t_off_s, p_ppb, s_ppb=0.0, label=False, rate=True, fr_flip=False, p2_ppb=None, t_w_s=None):
        # p2_ppb / t_w_s: an adjfine WRITE at T + t_w_s takes the PHC from p_ppb to p2_ppb; each mark's capture sees its own segment
        n = int((T + int(t_off_s * 1e9) - Fraction(B[sc]) - phase) / period); lab = phase + n * period
        t_true = lab + Fraction(B[sc]); u = (t_true - T) / 10 ** 9
        if p2_ppb is None:
            Et = E + Fraction(p_ppb) * u
        else:
            tw = Fraction(t_w_s); Et = E + Fraction(p_ppb) * min(u, tw) + Fraction(p2_ppb) * max(u - tw, 0)
            if u > tw: p_ppb = p2_ppb
        o = {"sigclock": sc, "mark_ns": int(t_true + Et + Fraction(rnd.gauss(0, sd))), "label_gps_ns": lab if label else None,
             "sd_ns": sd, "wms_verdict": "PASS"}
        fr = ((1 + s_ppb * 1e-9) / (1 + p_ppb * 1e-9) - 1) * 1e9
        if rate: o.update(frame_rate_ppb=(-fr if fr_flip else fr), frame_rate_sd_ppb=2.0)
        return o, Et

    def set_t(p_ppb, hd_label=False, rate=True, fr_flip=False):
        # TimeHat's coldstart capture: the HD marks 18 and 17 s before RF12's (05:40Z on 12-20: p = -18.8 ppm)
        (a, _), (b, _), (r, Er) = (ob_t("HD-A", TF, 0, 200.0, -18.0, p_ppb, label=hd_label, rate=rate, fr_flip=fr_flip),
                                   ob_t("HD-B", TF, 0, 200.0, -17.0, p_ppb, rate=rate, fr_flip=fr_flip),
                                   ob_t("RF12", P12, G12, 15.0, 0.0, p_ppb, rate=rate, fr_flip=fr_flip))
        return [a, b, r], Er
    NO_CARRY = {"rate_prior_ppb": 0.0}                               # no rate on the wire and no allowance: the code before the carry
    # 13a. the NTS path at -18.8 ppm: carried, it steps RF12-precise AT RF12's mark (the epoch), the HD marks confirming.  CONTROL:
    #      without the carry the same scene is TimeHat's refusal, a 0.34 ms "detection".  MUTANT: the carry's sign reversed
    #      (frame rates negated) doubles the disagreement and must refuse too
    sc13, Er = set_t(-18_811.0)
    d = decide(corrs(), sc13, owners, nts=N())
    assert d["ok"] and d["fine"] == "RF12" and abs(float(d["step_ns"] - Er)) < 60 and set(d["confirmations"]) == {"HD-A", "HD-B"}, d
    assert d["epoch_phc_ns"] == sc13[2]["mark_ns"] and abs(d["phc_rate_ppb"] + 18_811.0) < 60 and d["phc_rate_sd_ppb"] < 25, d["rate"]
    s13a = float(d["step_ns"] - Er)
    sc0, _ = set_t(-18_811.0, rate=False)
    d0 = decide(corrs(), sc0, owners, NO_CARRY, nts=N())
    assert not d0["ok"] and "detection" in d0["why"] and d0["rate"]["source"].startswith("prior"), d0
    scm, _ = set_t(-18_811.0, fr_flip=True)
    dm = decide(corrs(), scm, owners, nts=N())
    assert not dm["ok"] and "detection" in dm["why"], ("MUTANT survived", dm.get("why"), dm["rate"])
    # 13b. the label path, HD-A's label decoded 18 s before RF12: carried, RF12 passes the label's check and the step is RF12-precise;
    #      without the carry RF12 fails the check (no label passes); the reversed carry fails as well
    scl, Er = set_t(-18_811.0, hd_label=True)
    d = decide(corrs(), scl, owners)
    assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - Er)) < 60 and d["sd_ns"] < 25, d.get("why")
    scl0, _ = set_t(-18_811.0, hd_label=True, rate=False)
    assert decide(corrs(), scl0, owners, NO_CARRY)["why"] == "no label passes its check"
    sclm, _ = set_t(-18_811.0, hd_label=True, fr_flip=True)
    assert not decide(corrs(), sclm, owners)["ok"], "MUTANT survived on the label path"
    # 13c. NO RATE ON THE WIRE (an older arm): nothing is carried and each mark is widened by the 5 ppm prior x its gap, so at
    #      TimeHat's 04:20Z rate (-1.33 ppm, the 24 us refusals) the HD marks confirm loosely and the step is still RF12-precise
    scp, Er = set_t(-1_328.0, rate=False)
    assert not decide(corrs(), scp, owners, NO_CARRY, nts=N())["ok"]          # what the code did before the carry
    d = decide(corrs(), scp, owners, nts=N())
    assert d["ok"] and abs(float(d["step_ns"] - Er)) < 60 and d["rate"]["source"].startswith("prior"), d.get("why")
    assert d["phc_rate_ppb"] is None and d["phc_rate_sd_ppb"] is None, (d["phc_rate_ppb"], d["phc_rate_sd_ppb"])   # the prior is not a rate
    # 13d. THE OMEGA SIGN, on an off-frequency station (s = -590 ppb, fac67073's class on TimeHat) that is the ONLY mark with a
    #      rate: p = -(fr + omega) recovers the PHC's -1.3 ppm, and the decision steps.  MUTANT: omega published with its sign
    #      reversed (theta still exact at the capture) puts 1180 ppb x 18 s = 21 us into the carry, and must refuse
    s_off = -590.0; om = (1.0 / (1.0 + s_off * 1e-9) - 1.0) * 1e9
    (a, _), (b, _), (r, Er) = (ob_t("HD-A", TF, 0, 200.0, 0.0, -1_328.0, s_ppb=s_off), ob_t("HD-B", TF, 0, 200.0, -17.0, -1_328.0, rate=False),
                               ob_t("RF12", P12, G12, 15.0, -18.0, -1_328.0, rate=False))
    d = decide(corrs(**{"HD-A": corr("HD-A", TF, 0, 100.0, omega=om)}), [a, b, r], owners, nts=N())
    assert d["ok"] and abs(float(d["step_ns"] - Er)) < 60 and abs(d["phc_rate_ppb"] + 1_328.0) < 5 and \
        [m["sigclock"] for m in d["rate"]["members"]] == ["HD-A"], (d.get("why"), d["rate"])
    d = decide(corrs(**{"HD-A": corr("HD-A", TF, 0, 100.0, omega=-om)}), [a, b, r], owners, nts=N())
    assert not d["ok"] and "detection" in d["why"], ("MUTANT survived: omega sign", d.get("why"), d["rate"])
    # 13e. ONE WILD RATE among three (a member 40 ppm off, its sd claiming 130 ppb) is dropped by the weighted median, by name
    scw, Er = set_t(-18_811.0); scw[1] = dict(scw[1], frame_rate_ppb=scw[1]["frame_rate_ppb"] + 40_000.0)
    d = decide(corrs(), scw, owners, nts=N())
    assert d["ok"] and abs(float(d["step_ns"] - Er)) < 60 and [m["sigclock"] for m in d["rate"]["members"] if not m["kept"]] == ["HD-B"], d["rate"]
    # 13f. SCALE MUTANTS (Caleb's review): the CODE's rate scaled 2x, 0.5x and 1.01x -- a unit or order slip that a sign test cannot
    #      see -- must refuse at -18.8 ppm over 18 s (340, 170 and 3.4 us against K x hypot of a few hundred ns)
    _orig = globals()["_phc_rate"]
    try:
        for f in (2.0, 0.5, 1.01):
            globals()["_phc_rate"] = lambda use, C, pol, f=f: (lambda r: dict(r, ppb=r["ppb"] * f))(_orig(use, C, pol))
            dm = decide(corrs(), sc13, owners, nts=N())
            assert not dm["ok"] and "detection" in dm["why"], ("SCALE MUTANT survived", f, dm.get("why"))
    finally:
        globals()["_phc_rate"] = _orig
    # 13g. LARGE RATES (Caleb's rate-aware fold lets marks arrive out to +-160 ppm): carried, the set steps RF12-precise on both
    #      paths.  p = -(fr + omega) is dE per PHC SECOND, exact to fr x omega x 1e-9 (with fr = (1+s)/(1+p) - 1 and omega =
    #      1/(1+s) - 1, 1 - (1+omega)(1+fr) = p/(1+p), and the gap is in PHC time, gap_true x (1+p)): 0.1 ppb at 160 ppm
    for pr in (-160_000.0, -52_000.0, 52_000.0, 160_000.0):
        scL, ErL = set_t(pr); d = decide(corrs(), scL, owners, nts=N())
        assert d["ok"] and d["fine"] == "RF12" and abs(float(d["step_ns"] - ErL)) < 60 and set(d["confirmations"]) == {"HD-A", "HD-B"}, (pr, d.get("why"))
        scL, ErL = set_t(pr, hd_label=True); d = decide(corrs(), scL, owners)
        assert d["ok"] and d["label"] == "HD-A" and abs(float(d["step_ns"] - ErL)) < 60, (pr, d.get("why"))
    # 13h. AN ADJFINE WRITE INSIDE THE SET (the lead: in REMOTE a steer lands on decision receipt): the PHC goes from -0.14 to -10.14
    #      ppm 9 s before RF12's mark, so the HD marks measured the old rate and RF12 the new.  The clip drops the HD rates by name,
    #      the one carry is ~90 us wrong for the HD marks, and the decision must REFUSE as a detection -- never step wrong
    (a_, _), (b_, _), (r_, _) = (ob_t("HD-A", TF, 0, 200.0, -18.0, -140.0, p2_ppb=-10_140.0, t_w_s=-9.0),
                                 ob_t("HD-B", TF, 0, 200.0, -17.0, -140.0, p2_ppb=-10_140.0, t_w_s=-9.0),
                                 ob_t("RF12", P12, G12, 15.0, 0.0, -140.0, p2_ppb=-10_140.0, t_w_s=-9.0))
    d = decide(corrs(), [a_, b_, r_], owners, nts=N())
    assert not d["ok"] and "detection" in d["why"] and \
        sorted(m["sigclock"] for m in d["rate"]["members"] if not m["kept"]) == ["HD-A", "HD-B"], (d.get("why"), d["rate"])
    print(f"epoch carry OK -- at TimeHat's -18.8 ppm the HD marks 17-18 s before RF12 are carried to RF12's mark and the step lands "
          f"{s13a:+.0f} ns from the truth there (NTS path) and RF12-precise on the label path; the same scene without the carry is "
          "TimeHat's 'detection', and the carry with its sign reversed refuses (mutant); with no rate on the wire the 5 ppm prior "
          "widens instead of refusing at -1.3 ppm; the omega sign is fixed by an off-frequency station (a reversed omega refuses); "
          "one wild member rate is dropped by name; the rate scaled 2x, 0.5x or 1.01x refuses (scale mutants); +-52 and +-160 ppm "
          "step RF12-precise; an adjfine write inside the set refuses as a detection with the stale rates dropped by name", flush=True)
    print("NTS path OK -- no label anywhere steps RF12-precise from NTS (a real 6-operator consensus too); one broadcaster suffices; "
          "a 38 ms-off correction is refused by NTS and the others carry the step; a wide NTS bound indexes HD first, then RF12; "
          "two stations inside NTS but 5 ms apart, a passing label 1,297 frames off, and an NTS split are each refused as detections; "
          "a one-frame label error is attributed; NTS unheard falls back to the label path", flush=True)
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
