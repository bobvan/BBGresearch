#!/usr/bin/env python3
"""bbgnd_marks -- bbgnd's state for SigClocks that are a MARK on a LABEL GRID: one B per station (2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md, "The corrections bbgnd publishes" and "Interfaces".  A producer (a LOCKED
BBG clock with sky view, its PHC on GPS) sends one observation per SigClock per capture: the mark's PHC time and its
decoded label, so B_obs = mark - label (ns, exact).  bbgnd keeps, per SigClock and per producer:

  * a SEGMENT of confirmed observations since the last step, fitted by weighted least squares (B at the epoch, its rate);
  * a STEP DETECTOR: an observation more than max(K sd, floor) from the prediction is a CANDIDATE and makes the SigClock
    STEP_PENDING at once (consumers must not use it).  CONFIRM_N candidates that agree with each other CONFIRM a step: the
    segment restarts at the first candidate.  An observation that agrees with the OLD prediction clears the candidates
    as OUTLIERS.  A confirmed step is classified by B's change mod the period: a whole number of periods is a LABEL step
    (mark-only use is immune to it), anything else an EDGE step;
  * UNLOCKED: the lock-bit fraction below LOCK_MIN, OR the station's frame rate (against the producer's GPS-locked
    watermark) further than K_RATE sd from zero, where the sd is the rate's own and the RECEIVER-rate uncertainty from the
    watermark (Survey: never a constant).  A rate with no sd sets it.  Once set it CLEARS only after UNLOCK_CLEAR_N
    consecutive locked observations (Caleb, 2026-12-18: it used to clear on the next good capture);
  * PROVENANCE (Caleb, 2026-12-18): each segment is keyed on the producer's chain, receiver serial, band-delay source and
    cal_id, retune cal_id and site-constant version.  A change of key is OUR change -- a recalibration, a cable, a
    receiver swap -- not the station's, so it starts a NEW segment (and resets that producer's offsets) as a
    "provenance_change", never a step: before this a +3 us chain-delay correction was booked as the station's edge step
    and published as STEP_PENDING.  A station step at the same instant is absorbed into the new segment (not detected);
  * a SYSTEMATIC sd per producer (band delay, pre-injection site constant, chain residual): intercepts that no fit's
    scatter can see, so sd_theta = hypot(fit sd, systematic sd, offset sd).
  * the producer's learned offset against the REFERENCE producer (theta is REF_RELATIVE until bbgnd removes geometry),
    so a second producer can carry the SigClock while the reference is away.

publish() gives the fields for rtcm1313.sigcorr2_encode: theta = B at the epoch, epoch = the last CONFIRMATION (not the
last change), steps and the last step, flags, and bbgnd's own now.  Every observe() returns an event dict carrying the
numbers that decided it (a gate is DATA), with the watermark solution and capture ids.  REFUSED: a watermark verdict that is
not exactly "PASS" (a MISSING verdict is refused, never read as "no drop": Caleb), no wms_id or capture_id, a chain not
validated for mixing (Survey: a chain-delay error is an intercept, invisible downstream), no stated systematic sd, no
label -- except on observable 4 (ATSC 3.0 bootstrap), whose LABEL-FREE marks are accepted as B mod P on the known grid
(the grid point nearest the mark is the provisional label) and published folded with FLAG_LABEL_FREE: a label CHECK, never
a label.  label_free is a property of a TRACK that has never seen a label since its last provenance change: a label-free
mark on a labelled track unwraps to the prediction and leaves the label in charge (never demoted); a label on a label-free
track PROMOTES it, shifting the stored history by whole periods onto the label's cell (Caleb, 2026-12-18).  A step seen on a
label-free track has its size only mod P (size_mod_p on the event).  A segment is usable once it holds CONFIRM_N
observations.  SigClockMarks is pure; no I/O.

Desk (2026-12-18) is bbgnd's front desk for them: one SigClockMarks per CONFIGURED SigClock, observations as
rtcm1313.mark_decode gives them, dedup on (producer, sigclock, capture_id) (the caster replays and clocks re-send), time
order per (sigclock, producer), the frame's producer checked against the upload mount it came on, every decision appended
to an event log (JSON lines), replay from bbgnd's cache on restart, and publish_frames() giving the 1313 SIGCORR v2 frames.

    python3 bbgnd_marks.py --selftest
"""
from fractions import Fraction
import collections, json, math, os, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rtcm1313 as R                                                     # noqa: E402

K_STEP = 5.0                 # a step candidate is this many sd (pair) from the prediction ...
# THE STATION CLOCK MODEL, per observable (Survey, 2026-12-19 00:30Z; the lead's finding).  A SigClock is a CLOCK: its B
# has a rate against UTC via GPS and that rate wanders.  Two allowances follow, both scaling with the gap since the last
# confirmed point, so the limit is a time x a rate, never a constant:
RATE_PRIOR = {3: 1e-6,       # while a segment has ONE point its prediction carries no rate, so the step limit also allows
              4: 1e-10}      # RATE_PRIOR x the gap.  ATSC 3.0 bootstrap clocks (4): MEASURED 12-18 on MadHat's a3:rf12, three
                             # marks 45 min apart collinear to 2 ns at +3.55e-11; 1e-10 is loose for a GPS-locked station and a
                             # 38 ms emission step still fails it by five orders.  HD frame clocks (3): the exciter is NOT
                             # GPS-locked at the ppb level -- MEASURED 12-18/19 on the labelled HD station, B -22,286 ns in 1200 s
                             # (-18.6 ppb; both marks stock, sd 123 and 90 ns), which the old single 1e-10 read as a
                             # step_candidate so the station never went whole and the cold-start consumer never saw a label;
                             # one HD station measured +458 ppb against the X310 (12-18).  1e-6 still fails a 38 ms step by 30x
RATE_WANDER = {3: 5e-9,      # ... and at EVERY n the rate itself wanders between captures: sigma_rw x the gap is added in
               4: 1e-12}     # quadrature to the prediction's sd, in the step test, the pair test and the published sd_theta and
                             # sd_omega.  Without it the fit's covariance knows an HD exciter's rate to ~0.1 ppb formally after
                             # two points and fires a step on every later point however the one-point allowance is set.  It
                             # covers the CHANGE of rate between captures (the fit carries the rate itself from two points on),
                             # so it is far below RATE_PRIOR.  PROVISIONAL for HD (5e-9 = 5 ppb): to be MEASURED from the
                             # record from the third point on (that station's 00:00Z capture says whether the -18.6 ppb is steady).
                             # K_STEP x 5 ppb x 1200 s = 30 us at a 20 min cadence, 7.5 us at 5 min: the selftest's 19 and 50 us
                             # edge steps are still seen at 5 min, and 30 us is three orders below what the chain needs of a
                             # label's B (a fraction of RF12's 123 ms half-cell).  Drafts at 50 and 10 ppb hid the selftest's
                             # own 50 and 19 us steps: the gap from the last CONFIRMED point grows while candidates accumulate,
                             # so K_STEP x sigma_rw x gap must stay under a step worth catching at two cadences.  ATSC 3.0
                             # (4): 1e-12 is what RF12's record supports (three marks collinear to 2 ns over 45 min); 1e-10
                             # would have passed the selftest's 300 ns ramp residual at 45 min
RATE_SD_FLOOR_PPB = {3: 50.0,  # the LOCK test's floor on the producer's within-capture frame rate sd: a different quantity
                     4: 10.0}  # from the wander.  MEASURED 12-18 on the labelled HD station: +66 +-12 ppb from 13 s of block timing in the
                               # 23:20Z capture against -18.6 ppb between the 23:20Z and 23:40Z marks, an error of at least
                               # 85 ppb on a claimed 12, so the 13 s rate is not usable at the 10 ppb level and the lock test
                               # was reading the producer's optimism as a station fault.  UNLOCKED then means a frame clock
                               # grossly off GPS (K_RATE x 50 = 250 ppb; the +458 ppb station is), not one that drifts: drift
                               # is the step test's business, with the clock model above.  Provisional, from one instance.
                               # ATSC 3.0 (4), 2026-12-20 (Survey, MEASURED; the lead set 10): RF12 at MadHat read UNLOCKED in six
                               # episodes over 38 h (8 h 10 min; 'frame rate -12 to -22 ppb is 5-7 sd from zero') while its frame
                               # PHASE, GNSS-locked, was flat to <= 0.02 ppb through every one: the per-capture rate's error is
                               # not in its sd (cause open; Caleb: not wms's first-anchor bias at MadHat, where RF12 pairs with Q4).
                               # 246 recent marks: median -6.5, min -21.7, sd 2.9 median.  Floor 0 flagged 20; 5 flagged 0 with
                               # ~15 % margin, which rate_at's ~-3.3 ppb shift there would use up; 10 gives >= 50 ppb.  It costs no
                               # detection: a real 50 ppb drift moves RF12's phase 30 us in one 10 min cadence, against the step
                               # test's ~0.1-0.2 us limit.  Interim, until the lock test reads the phase fit's omega
FLOOR_NS = {3: 2000.0,       # ... and at least this far: HD frame clocks (edge scatter 0.2-0.8 us on clean records)
            4: 60.0}         #     ATSC 3.0 bootstrap clocks (15 ns across epochs)
SCATTER_MIN_N = 4            # ... and at least K_STEP x the segment's OWN residual scatter once it has this many points
                             # (Survey, 2026-12-18: one locked HD station ran 0.84 us sd, 3.5 us p-p over 13 epochs, so a
                             # fixed 2 us floor would flag it routinely; and a producer's per-capture sd can understate the
                             # epoch-to-epoch scatter, 6 ns within a capture against 15 ns between on RF12)
CONFIRM_N = 2                # candidates that must agree to confirm a step
WINDOW = 12                  # confirmed observations kept per segment (1 h at Survey's 5 min cadence)
STALE_S = 1200.0             # a producer whose last confirmation is older than this is not used
LOCK_MIN = 0.99              # HD lock-bit fraction below this -> UNLOCKED
UNLOCK_CLEAR_N = 3           # consecutive locked observations to clear UNLOCKED
PROV_KEYS = ("chain", "receiver_serial", "band_delay_source", "band_delay_cal_id", "retune_cal_id", "core_version",
             "site_const_version")                       # core_version: the decoder's mark convention (Survey)
K_RATE = 5.0                 # frame rate further than this many sd from zero -> UNLOCKED
PAIR_S = 600.0               # a producer's offset sample needs a reference confirmation within this
OFFSET_N = 6                 # offset samples kept (median)
SLOPE_MIN_N, SLOPE_MIN_S = 3, 600.0
FLAG_REF_RELATIVE, FLAG_STEP_PENDING, FLAG_UNLOCKED, FLAG_LABEL_FREE = 2, 4, 8, 16     # rtcm1313's values
# THE HD LABEL GRID on the producers' scale (Survey, 2026-12-20).  An HD label is the ALFN's frame start, GPS epoch + ALFN x TF, and
# since 2026-12-19 every mark and label is on the PHC's scale, TAI since 1970, where the GPS epoch is 315,964,819 s.  So the ALFN
# grid sits at that epoch mod TF = 79480000000/441 ns (180.227 ms), NOT at 0: a configured 0 left a 180.227 ms seam that turned every
# label-free -> labelled PROMOTION into a false -180.2 ms step (MEASURED in the intake log, 12-19, four stations).  Derived, never
# configured: load_config refuses an observable-3 grid that disagrees.
GPS_EPOCH_TAI_NS = 315_964_819 * 10 ** 9
TF_HD_NS = Fraction(65536 * 10 ** 9, 44100)
HD_GRID_NS = GPS_EPOCH_TAI_NS % TF_HD_NS
MARK_ONLY_OK = {3, 4}        # observables whose label-free marks bbgnd accepts as B mod P on the known grid: ATSC 3.0 bootstrap (4),
                             # and since 12-18 evening HD Radio (3) too, as a PHASE-ONLY track: an HD mark without its ALFN is a phase
                             # mod one frame (1.486 s) and CANNOT anchor the second; a consumer may use it only with an independent
                             # anchor good to half a frame, and the label, when a producer decodes one, promotes the track as for RF12.
                             # (Opened by the lead and Survey after a day in which no producer decoded an ALFN and nothing reached the desk.)


def _fold(d, P):
    """d mod P into (-P/2, P/2], exact."""
    r = d % P
    return r - P if r > P / 2 else r


def _fit(seg):
    """seg: [(t_ns, B Fraction, sd_ns)].  -> (t0, B0, a, b, cov) with y = B - B0 = a + b*x, x = (t - t0) s; b in ns/s.
    Weighted LS; a slope only with >= SLOPE_MIN_N points over >= SLOPE_MIN_S; covariance scaled by chi2/dof when > 1."""
    t0, B0 = seg[0][0], seg[0][1]
    xs = [(t - t0) / 1e9 for t, _, _ in seg]; ys = [float(B - B0) for _, B, _ in seg]; ws = [1.0 / max(sd, 1e-3) ** 2 for *_, sd in seg]
    W = sum(ws)
    if len(seg) >= SLOPE_MIN_N and xs[-1] - xs[0] >= SLOPE_MIN_S:
        Sx = sum(w * x for w, x in zip(ws, xs)); Sy = sum(w * y for w, y in zip(ws, ys))
        Sxx = sum(w * x * x for w, x in zip(ws, xs)); Sxy = sum(w * x * y for w, x, y in zip(ws, xs, ys))
        D = W * Sxx - Sx * Sx
        b = (W * Sxy - Sx * Sy) / D; a = (Sy - b * Sx) / W
        cov = [[Sxx / D, -Sx / D], [-Sx / D, W / D]]
        dof = len(seg) - 2
    else:
        a = sum(w * y for w, y in zip(ws, ys)) / W; b = None
        cov = [[1.0 / W, 0.0], [0.0, 0.0]]
        dof = len(seg) - 1
    if dof > 0:
        chi2 = sum(w * (y - a - (b or 0.0) * x) ** 2 for w, x, y in zip(ws, xs, ys)) / dof
        if chi2 > 1.0: cov = [[c * chi2 for c in row] for row in cov]
    return t0, B0, a, b, cov


def _scatter(seg):
    """rms of the segment's residuals about its own fit (ns), or 0.0 below SCATTER_MIN_N points."""
    if len(seg) < SCATTER_MIN_N: return 0.0
    t0, B0, a, b, _ = _fit(seg)
    r = [float(B - B0) - a - (b or 0.0) * (t - t0) / 1e9 for t, B, _ in seg]
    dof = len(seg) - (2 if b is not None else 1)
    return math.sqrt(sum(x * x for x in r) / max(dof, 1))


def _predict(seg, t):
    """-> (B Fraction, sd_ns, omega_ns_s or None, sd_omega or None) at t."""
    t0, B0, a, b, cov = _fit(seg)
    x = (t - t0) / 1e9
    if b is None:
        return B0 + Fraction(a), math.sqrt(cov[0][0]), None, None
    var = cov[0][0] + 2 * x * cov[0][1] + x * x * cov[1][1]
    return B0 + Fraction(a + b * x), math.sqrt(max(var, 0.0)), b, math.sqrt(cov[1][1])


class Track:
    """One producer's view of one SigClock."""
    def __init__(self, producer):
        self.producer = producer; self.seg = []; self.cand = []; self.last_confirm = None
        self.steps = 0; self.last_step_t = None; self.last_step_kind = None; self.outliers = 0
        self.unlocked = False; self.unlocked_why = None; self.locked_run = 0; self.label_free = False
        self.prov = None; self.prov_changes = 0; self.sys_sd = None; self.sys_sd_parts = None
        self.label_ref = None       # a label seen in THIS segment (Fraction): the station's label grid, L_ref + k P, for its label-free marks
        self.cand_lf = []           # per candidate: was it label-free (a step built from label-free marks alone has its size only mod P)

    @property
    def pending(self):
        return bool(self.cand)

    def usable(self, now):
        return (len(self.seg) >= CONFIRM_N and self.last_confirm is not None and (now - self.last_confirm) / 1e9 <= STALE_S
                and self.sys_sd is not None)


class SigClockMarks:
    def __init__(self, sigclock, observable, freq_hz, period_ns, grid_phase_ns, ref, chains_ok):
        self.sigclock, self.observable, self.freq_hz = sigclock, observable, freq_hz
        self.period = Fraction(period_ns); self.grid_phase_ns = float(grid_phase_ns)
        # exact ONLY if the value handed in is exact (a Fraction or int): Fraction(float) is the float's binary expansion,
        # 1e-8 ns off 1006000000/9 here.  load_config passes the config's Fraction through for this reason.
        self.grid_phase = Fraction(grid_phase_ns)
        self.ref = ref; self.chains_ok = set(chains_ok)
        self.tracks = {}; self.offset_samples = {}          # producer -> [Fraction], B_producer - B_ref
        self.k_scatter = K_STEP                             # 0 restores the fixed-floor rule (the selftest's control)
        self.rate_wander = RATE_WANDER.get(observable, 1e-10)   # the clock model's sigma_rw; 0 switches it off (the selftest's control)

    # ------------------------------------------------------------------ observations
    def observe(self, o):
        """o: {'producer','t_gps_ns','mark_gps_ns','label_gps_ns' (int/Fraction/None),'sd_ns','wms_verdict','wms_id',
        'capture_id','systematic_sd_ns' ({name: sd}, e.g. band_delay, pre_injection, chain), the PROV_KEYS,
        'lock_frac' (HD, else None),'frame_rate_ppb','frame_rate_sd_ppb','wm_rate_sd_ppb'}.  -> event dict."""
        ev = {"sigclock": self.sigclock, "producer": o["producer"], "t_gps_ns": o["t_gps_ns"],
              "wms_id": o.get("wms_id"), "capture_id": o.get("capture_id")}
        v = o.get("wms_verdict")
        if v != "PASS":
            return dict(ev, event="refused", why="no watermark verdict" if v is None else f"watermark verdict {v!r}")
        if not o.get("wms_id") or not o.get("capture_id"):
            return dict(ev, event="refused", why="no wms_id or capture_id (provenance cannot be traced)")
        if o.get("chain") not in self.chains_ok:
            return dict(ev, event="refused", why=f"chain {o.get('chain')!r} not validated for mixing")
        if not o.get("site_const_version"):                # the wire carries None as 0, so 0 means NOT STATED (Caleb)
            return dict(ev, event="refused", why="no site_const_version stated (0 or missing)")
        sysd = o.get("systematic_sd_ns")
        if not isinstance(sysd, dict) or not sysd:
            return dict(ev, event="refused", why="no systematic sd stated (band delay, pre-injection, chain)")
        label_free = o.get("label_gps_ns") is None
        if label_free and self.observable not in MARK_ONLY_OK:
            return dict(ev, event="refused", why=f"no label (a label-free mark is accepted only on a known grid: observables {sorted(MARK_ONLY_OK)})")
        tr = self.tracks.setdefault(o["producer"], Track(o["producer"]))
        self._lock_state(tr, o)
        t, sd = o["t_gps_ns"], float(o["sd_ns"])
        m = Fraction(o["mark_gps_ns"])
        key = tuple(o.get(k) for k in PROV_KEYS)
        tr0 = tr if (tr.seg and key == tr.prov) else None            # the segment this mark joins, if it joins one
        if label_free:
            # the provisional label is the grid point nearest the mark, so B is B mod P in (-P/2, P/2]: the quantity the
            # label check uses (sigmark.grid_label_ns).  A whole-period change is invisible here BY CONSTRUCTION (that is
            # the mark-only immunity); an edge step under P/2 is seen as on a labelled track.
            # THE GRID: in a segment that holds a label, the station's own label grid (L_ref + k P, exact); only in a segment
            # with no label yet the configured grid phase.  The two differ by an arbitrary offset mod P, so folding a mark on
            # the configured grid inside a labelled segment reads that offset as a step (MEASURED live 2026-12-18 22:46Z: MadHat's
            # RF12 label-free mark against a labelled B raised a -95.9 ms step_candidate; nothing had stepped; the lead).
            g = tr0.label_ref if (tr0 is not None and tr0.label_ref is not None) else self.grid_phase
            n = round((m - g) / self.period)
            B = m - (g + n * self.period)
        else:
            B = m - Fraction(o["label_gps_ns"])
        ev.update(B_ns=float(B), sd_ns=sd, unlocked=tr.unlocked, unlocked_why=tr.unlocked_why, label_free=label_free)
        if tr.seg and key != tr.prov:
            old = dict(zip(PROV_KEYS, tr.prov)); new = dict(zip(PROV_KEYS, key))
            tr.seg = [(t, B, sd)]; tr.cand = []; tr.cand_lf = []; tr.last_confirm = t; tr.prov = key; tr.prov_changes += 1; tr.label_free = label_free
            tr.label_ref = None if label_free else Fraction(o["label_gps_ns"])
            tr.sys_sd = math.sqrt(sum(float(x) ** 2 for x in sysd.values())); tr.sys_sd_parts = dict(sysd)
            self._reset_offsets(tr.producer)
            return dict(ev, event="provenance_change", changed={k: (old[k], new[k]) for k in PROV_KEYS if old[k] != new[k]})
        if not tr.seg:
            tr.seg = [(t, B, sd)]; tr.last_confirm = t; tr.prov = key; tr.label_free = label_free
            tr.label_ref = None if label_free else Fraction(o["label_gps_ns"])
            tr.sys_sd = math.sqrt(sum(float(x) ** 2 for x in sysd.values())); tr.sys_sd_parts = dict(sysd)
            return dict(ev, event="first")
        pred, sdp, om_fit, _ = _predict(tr.seg, t)
        promoted = 0
        if label_free:
            # A label-free B lives on the circle mod P: unwrap it to the cell nearest the PREDICTION so a B near +-P/2
            # does not split the track.  The integer this chooses feeds nothing but continuity: the step test below runs
            # on the folded residual, so a step is seen mod P (an edge step over P/2 reads with the wrong size and sign,
            # flagged size_mod_p on the event), and a whole-period step is invisible to a mark by construction.  On a
            # LABELLED track the label keeps the integer: one mark-only capture never demotes the track (Caleb, 2026-12-18:
            # "one label, many marks" -- the label supplies the integer for the marks, never the marks strip it from the label).
            B = pred + _fold(B - pred, self.period)
        elif tr.label_free:
            # PROMOTION: a label arrives on a label-free track.  Shift the stored segment (and any candidates) by the whole
            # number of periods that brings the prediction onto the labelled B's cell -- history and continuity kept -- and
            # the track is labelled from here on, so label steps become classifiable.  Never the reverse.
            # The label-free history was folded on the CONFIGURED grid and this B is on the station's LABEL grid; they differ by
            # the SEAM, (label grid - configured grid) folded mod P, plus whole periods.  Move the history across the seam as well
            # (Survey, 2026-12-20: a seam left in became a false step on every promotion), and log it: a seam is a configuration
            # fact, never a step.  Zero when the configured grid is the label grid.
            seam = _fold(Fraction(o["label_gps_ns"]) - self.grid_phase, self.period)
            k = round((B - (pred - seam)) / self.period)
            shift = k * self.period - seam
            if shift:
                tr.seg = [(tt, BB + shift, ss) for tt, BB, ss in tr.seg]
                tr.cand = [(tt, BB + shift, ss) for tt, BB, ss in tr.cand]
                pred += shift
                # the OFFSETS pairing with this track move with it (Survey, 2026-12-20): an offset sample is B_p - B_ref, so a
                # promoted reference lowers every producer's samples by the shift and a promoted producer raises its own.
                # Until 12-20 they stayed, and an offset learned before a promotion was wrong by k P - seam on the offset path
                # (selftest, off-lattice config: 15.5 s after the chosen track's promotion, 7.8 s after the reference's).  Latent while MadHat was the only producer.
                if tr.producer == self.ref:
                    self.offset_samples = {pp: [x - shift for x in sm] for pp, sm in self.offset_samples.items()}
                elif tr.producer in self.offset_samples:
                    self.offset_samples[tr.producer] = [x + shift for x in self.offset_samples[tr.producer]]
            tr.label_free = False; promoted = int(k)
            ev.update(promoted=True, shift_periods=promoted)
            if seam: ev["grid_seam_ns"] = float(seam)
        if not label_free: tr.label_ref = Fraction(o["label_gps_ns"])        # the latest label names the grid for the marks that follow
        ev["B_ns"] = float(B)                                                # the event carries the UNWRAPPED B (a label-free mark's integer from the segment)
        d = B - pred
        scat = _scatter(tr.seg)
        sdw = self._wander_ns(abs(t - tr.seg[-1][0]))                                  # the rate's wander over the gap
        thr = max(K_STEP * math.hypot(sd, sdp, sdw), FLOOR_NS.get(self.observable, 0.0), self.k_scatter * scat)
        if om_fit is None:
            # no rate in the fit yet (one point, or under SLOPE_MIN_N / SLOPE_MIN_S): the prediction is a MEAN, whose error on a
            # drifting station is the rate x the span back to the segment's first point, so allow RATE_PRIOR x that span
            thr = max(thr, self._prior_ns(abs(t - tr.seg[0][0])))
        ev.update(pred_ns=float(pred), resid_ns=float(d), limit_ns=thr, scatter_ns=scat)
        if abs(d) <= thr:
            cleared = len(tr.cand)
            if cleared: tr.outliers += cleared; tr.cand = []; tr.cand_lf = []
            tr.seg = (tr.seg + [(t, B, sd)])[-WINDOW:]; tr.last_confirm = t
            tr.sys_sd = math.sqrt(sum(float(x) ** 2 for x in sysd.values())); tr.sys_sd_parts = dict(sysd)
            self._learn_offset(tr, t)
            return dict(ev, event="confirm", outliers_cleared=cleared)
        if tr.cand:
            tc, Bc, sdc = tr.cand[-1]
            # the pair test compares the candidates' RESIDUALS from the segment's prediction, not their raw Bs: a drifting
            # station's two candidates differ by rate x gap in B (22 us at 18.6 ppb over 20 min) and would never agree
            dc = Bc - _predict(tr.seg, tc)[0]
            lim = max(K_STEP * math.hypot(sd, sdc, self._wander_ns(abs(t - tc))), FLOOR_NS.get(self.observable, 0.0), self.k_scatter * scat)
            if om_fit is None: lim = max(lim, self._prior_ns(abs(t - tc)))             # the pair test, same allowance
            if abs(d - dc) <= lim:
                tr.cand.append((t, B, sd)); tr.cand_lf.append(label_free)
                if len(tr.cand) >= CONFIRM_N:
                    d0 = tr.cand[0][1] - _predict(tr.seg, tr.cand[0][0])[0]
                    f = _fold(d0, self.period)
                    kind = "label" if abs(f) <= thr else "edge"
                    tr.steps += 1; tr.last_step_t = tr.cand[0][0]; tr.last_step_kind = kind
                    mod_p = tr.label_free or all(tr.cand_lf)       # label-free track, or a step seen by label-free marks alone: size only mod P
                    tr.seg = tr.cand[-WINDOW:]; tr.cand = []; tr.cand_lf = []; tr.last_confirm = t
                    self._reset_offsets(tr.producer)
                    return dict(ev, event="step_confirmed", kind=kind, step_ns=float(d0),
                                frames=int(round(d0 / self.period)) if kind == "label" else None,
                                fold_ns=float(f), first_t=tr.last_step_t,
                                size_mod_p=mod_p)
                return dict(ev, event="step_candidate", n_cand=len(tr.cand))
            tr.cand = [(t, B, sd)]; tr.cand_lf = [label_free]
            return dict(ev, event="step_candidate_replaced", n_cand=1)
        tr.cand = [(t, B, sd)]; tr.cand_lf = [label_free]
        return dict(ev, event="step_candidate", n_cand=1)

    def _prior_ns(self, gap_ns):
        """The one-point rate allowance over a gap (ns): RATE_PRIOR for this observable x the gap."""
        return RATE_PRIOR.get(self.observable, 1e-10) * gap_ns

    def _wander_ns(self, gap_ns):
        """The rate-wander sd over a gap (ns): RATE_WANDER for this observable x the gap."""
        return self.rate_wander * gap_ns

    def _lock_state(self, tr, o):
        why = []
        lf = o.get("lock_frac")
        if lf is None and self.observable == R.OBS_HD_FRAME:
            why.append("no HD lock bit reported")               # a MISSING bit is not a locked one (Survey's point 3)
        elif lf is not None and lf < LOCK_MIN: why.append(f"lock bit fraction {lf:.3f} < {LOCK_MIN}")
        r = o.get("frame_rate_ppb")
        if r is not None:
            sdr0 = math.hypot(o.get("frame_rate_sd_ppb") or 0.0, o.get("wm_rate_sd_ppb") or 0.0)
            # HONEST sd (2026-12-19): the producer's within-capture rate understates its own error (RATE_SD_FLOOR_PPB), so
            # the test floors the sd there; drift is the step test's business, with the clock model above
            sdr = math.hypot(sdr0, RATE_SD_FLOOR_PPB.get(self.observable, 0.0))
            if not sdr0 > 0:
                why.append("frame rate given with no uncertainty")
            elif abs(r) > K_RATE * sdr:
                why.append(f"frame rate {r:+.2f} ppb is {abs(r) / sdr:.1f} sd from zero (sd floored at {RATE_SD_FLOOR_PPB.get(self.observable, 0.0):.0f} ppb)")
        if why:
            tr.unlocked = True; tr.unlocked_why = "; ".join(why); tr.locked_run = 0
        else:
            tr.locked_run += 1
            if tr.unlocked and tr.locked_run >= UNLOCK_CLEAR_N:
                tr.unlocked = False; tr.unlocked_why = None
            elif tr.unlocked:
                tr.unlocked_why = f"clearing: {tr.locked_run} of {UNLOCK_CLEAR_N} consecutive locked observations"

    def _learn_offset(self, tr, t):
        if tr.producer == self.ref: return
        ref = self.tracks.get(self.ref)
        if not ref or not ref.seg or ref.pending or tr.pending: return
        if abs(t - ref.last_confirm) / 1e9 > PAIR_S: return
        s = self.offset_samples.setdefault(tr.producer, [])
        s.append(tr.seg[-1][1] - _predict(ref.seg, t)[0]); del s[:-OFFSET_N]

    def _reset_offsets(self, producer):
        if producer == self.ref: self.offset_samples.clear()
        else: self.offset_samples.pop(producer, None)

    def offset(self, producer):
        s = sorted(self.offset_samples.get(producer, []))
        if not s: return None, None
        med = s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
        spread = float(max(s) - min(s)) / 2 if len(s) > 1 else None
        return med, spread

    # ------------------------------------------------------------------ publication
    def _published_grid(self, tr):
        """THE GRID B WAS DEFINED ON, which is the one a consumer's label-free marks must be folded on (2026-12-20, the lead: NTS
        caught it).  In a segment holding a label, observe() measures every mark against the station's own label grid (L_ref +
        k P) and B = mark - label; only before any label does it use the configured grid_phase.  The two differ by an
        arbitrary offset mod P, and publishing the CONFIGURED phase beside a labelled B put a label-free consumer that offset
        away from the truth: MEASURED 2026-12-20 on a3:rf12, whose configured phase (an ARRIVAL phase at the producer's site,
        so it stays in the NOTES config, never here: site-privacy-and-rounding.md) sat tens of ms from its label lattice, so
        MadHat's own RF12 mark read E about 74 ms off label-free against zero labelled, and TimeHat's label-free RF12 sat
        about 78 ms from six NTS operators (bound 21 ms).  It also made RF12 a wrong checker for every HD label on the label path."""
        if tr is not None and tr.label_ref is not None:
            return float(tr.label_ref % self.period)
        return float(self.grid_phase % self.period)

    def publish(self, now_gps_ns):
        """-> dict of sigcorr2_encode's arguments (by name), or None if no producer can carry it.  'why' says which."""
        usable = {p: tr for p, tr in self.tracks.items() if tr.usable(now_gps_ns)}
        chosen, off, off_sd, via = None, Fraction(0), 0.0, None
        ref = usable.get(self.ref)
        if ref is not None:
            chosen, via = ref, "reference"
        else:
            best = None
            for p, tr in usable.items():
                o, spread = self.offset(p)
                if o is None: continue
                sp = spread if spread is not None else float("inf")
                if best is None or sp < best[0]: best = (sp, tr, o)
            if best is None:
                return None
            sp, chosen, off = best; off_sd = sp if math.isfinite(sp) else FLOOR_NS.get(self.observable, 0.0); via = "offset"
        B, sdB, om, sdom = _predict(chosen.seg, chosen.last_confirm)
        theta = B - off
        # THE FRAME theta lives in (Survey, 2026-12-20): via the reference it is the reference's own B; via an offset it is
        # B_chosen - (B_chosen - B_ref), i.e. still the REFERENCE track's frame -- its grid (the label grid if it holds a label,
        # else the configured one) and its integer.  So the published grid follows the reference on both paths.  (It followed
        # the CHOSEN track until 12-20: on a station configured off its label lattice, a label-free second producer carrying
        # the SigClock published the configured grid beside a theta on the reference's label grid: the published-grid error
        # fixed earlier on the reference path, here by another path; a consumer's E off by 11.4 ms in the selftest.  Latent
        # while MadHat was the only producer.)
        frame = ref if ref is not None else self.tracks.get(self.ref)
        if frame is None: frame = chosen
        # the published theta is B at ITS EPOCH (last_confirm); the station's rate omega travels beside it and the consumer
        # propagates theta + omega x age.  The rate's WANDER over the publication's age goes into sd_theta here, and into
        # sd_omega as the floor of the rate's uncertainty, so a consumer that reads sd_theta alone is not told the B of a
        # drifting exciter is known to the fit's 100 ns (a consumer must NOT add sd_omega x age on top: it is in sd_theta)
        sdw = self._wander_ns(max(now_gps_ns - chosen.last_confirm, 0))
        sd_theta = math.sqrt(sdB ** 2 + off_sd ** 2 + chosen.sys_sd ** 2 + sdw ** 2)
        sd_omega = math.hypot(sdom if sdom is not None else 0.0, self.rate_wander * 1e9)
        flags = FLAG_REF_RELATIVE
        # label-free if the chosen track has no label (its integer is continuity only) OR, on the offset path, the reference
        # frame theta lives in has none (its integer is arbitrary): until 12-20 a labelled second producer carrying a never-
        # labelled reference published that arbitrary integer as a label (selftest: -76.6 ms for a true 15.44 s)
        if chosen.label_free or frame.label_free:
            theta = _fold(theta, self.period); flags |= FLAG_LABEL_FREE     # B mod P: a label CHECK, never a label
        if any(tr.pending for tr in usable.values()): flags |= FLAG_STEP_PENDING
        if any(tr.unlocked for tr in usable.values()): flags |= FLAG_UNLOCKED
        last = [tr.last_step_t for tr in self.tracks.values() if tr.last_step_t]
        return {"sig_id": self.sigclock, "freq_hz": self.freq_hz, "observable": self.observable,
                "epoch_gps_ns": chosen.last_confirm, "theta_ns": float(theta), "theta_exact_ns": theta,      # exact for the wire (v3)
                "omega_ns_s": om if om is not None else 0.0,
                "sd_theta_ns": sd_theta, "sd_omega_ns_s": sd_omega, "cov": 0.0,
                "n_clocks": len(usable), "flags": flags, "ref": self.ref, "period_ns": self.period,
                "grid_phase_ns": self._published_grid(frame), "steps": max((tr.steps for tr in self.tracks.values()), default=0),
                "last_step_gps_ns": max(last) if last else 0, "now_gps_ns": now_gps_ns,
                "via": via, "producer": chosen.producer, "sd_parts": {"fit": sdB, "offset": off_sd, "wander": sdw,
                                                                       **(chosen.sys_sd_parts or {})}}


# ------------------------------------------------------------------ bbgnd's front desk
def _frac(x):
    """'num/den', an int, or a Fraction -> Fraction (config and cache carry exact values as strings)."""
    return x if isinstance(x, Fraction) else Fraction(str(x))


def load_config(cfg):
    """cfg: a path to JSON, or the dict itself: {sigclock: {'observable', 'freq_hz', 'period_ns' ('num/den'),
    'grid_phase_ns' ('num/den'), 'ref' (producer), 'chains_ok' [..]}} -> {sigclock: SigClockMarks}."""
    if isinstance(cfg, str): cfg = json.load(open(os.path.expanduser(cfg)))
    out = {}
    for name, c in cfg.items():
        P, g = _frac(c["period_ns"]), _frac(c.get("grid_phase_ns", 0))
        if int(c["observable"]) == 3:
            if P != TF_HD_NS: raise ValueError(f"{name}: an HD SigClock's period is the L1 frame {TF_HD_NS} ns, not {P}")
            if "grid_phase_ns" in c and g != HD_GRID_NS:
                raise ValueError(f"{name}: configured grid phase {g} ns is not the ALFN grid on the producers' scale, {HD_GRID_NS} ns "
                                 f"(the GPS epoch on TAI since 1970, mod TF): omit it or give that value")
            g = HD_GRID_NS
        if not 0 <= g < P: raise ValueError(f"{name}: grid phase {g} not in [0, period)")
        out[name] = SigClockMarks(name, int(c["observable"]), int(c.get("freq_hz", 0)), P, g, c["ref"], c["chains_ok"])
    return out


obs_to_json, obs_from_json = R.mark_to_json, R.mark_from_json      # one JSON form, defined beside the frame


def _ev_json(ev):
    return json.dumps({k: (str(v) if isinstance(v, Fraction) else v) for k, v in ev.items()}, sort_keys=True,
                      default=str, allow_nan=False)


class Desk:
    def __init__(self, cfg, log_path=None, producer_ok=None):
        """producer_ok(producer, t_gps_ns) -> (ok, why): the producer gate (2026-12-29), applied to every mark live AND on
        replay, at the mark's own time.  bbgnd passes mark_producer_ok (the producer's heartbeat mode); None = no gate, which
        only a test should want."""
        self.sc = load_config(cfg); self.log_path = log_path; self.producer_ok = producer_ok
        self.seen = set(); self.last_t = {}; self.lock = threading.Lock()
        self.counts = collections.Counter(); self.last_event = {}; self.last_pub = {}
        self.shown_B = {}      # per SigClock: the bias the page shows, in whole 0.1 ms (sticky: see summary())

    def _hd_by_frequency(self, freq_hz):
        """-> (the one configured HD SigClock at freq_hz, None) or (None, why)."""
        try: f = int(freq_hz)
        except (TypeError, ValueError): return None, "HD mark without a decoded station id and without a frequency"
        hits = [c for c in self.sc.values() if c.observable == R.OBS_HD_FRAME and c.freq_hz == f]
        if len(hits) == 1: return hits[0], None
        if not hits: return None, f"no HD SigClock configured at {f / 1e6:.1f} MHz (mark without a decoded station id)"
        return None, f"{len(hits)} HD SigClocks configured at {f / 1e6:.1f} MHz; a mark without a decoded station id cannot pick one"

    def _log(self, ev):
        if self.log_path:
            with open(self.log_path, "a") as f: f.write(_ev_json(ev) + "\n")

    def ingest(self, o, mount_clock=None, log=True):
        """-> the event dict, or None for a DUPLICATE (counted, not logged: replays are routine).  mount_clock: the clock
        whose upload mount the frame came on; a frame naming another producer is refused (a clock posts only as itself)."""
        prod, sig, cid = o.get("producer"), o.get("sigclock"), o.get("capture_id")
        key = (prod, sig, cid)
        with self.lock:
            if cid and key in self.seen:
                self.counts["duplicate"] += 1; return None
            base = {"sigclock": sig, "producer": prod, "t_gps_ns": o.get("t_gps_ns"), "wms_id": o.get("wms_id"),
                    "capture_id": cid, "rx_unix": round(time.time(), 3)}
            sc = self.sc.get(sig); named_why = None
            if sc is None and o.get("observable") == R.OBS_HD_FRAME and str(sig).startswith("HD-"):
                # a label-free HD mark without a decoded SIS is named by the arm as HD-<kHz>; the desk names it from its own
                # configuration: the ONE HD SigClock configured at that frequency (12-18 evening: five such marks a day were
                # refused as "not configured", closing the label-free path opened at 7ac670e one hop later).  None or two
                # configured there refuses; the event carries the wire name beside the configured one
                sc, named_why = self._hd_by_frequency(o.get("freq_hz"))
                if sc is not None:
                    base.update(sigclock=sc.sigclock, wire_sigclock=sig, named_by="frequency"); o = dict(o, sigclock=sc.sigclock)
                    sig = sc.sigclock                                 # key keeps the WIRE name: a replay arrives under it
            if mount_clock is not None and (prod or "").upper() != mount_clock.upper():
                ev = dict(base, event="refused", why=f"producer {prod!r} on {mount_clock}'s upload mount")
            elif sc is None:
                ev = dict(base, event="refused", why=named_why or f"SigClock {sig!r} not configured at bbgnd")
            elif self.producer_ok is not None and o.get("t_gps_ns") is not None and not (g := self.producer_ok(prod, o["t_gps_ns"]))[0]:
                ev = dict(base, event="refused", why=g[1], gate="producer_mode")
            elif o.get("t_gps_ns") is None or o["t_gps_ns"] <= self.last_t.get((sig, prod), -1):
                ev = dict(base, event="refused", why="out of order (not after this producer's last accepted observation)")
            else:
                ev = dict(sc.observe(o), wms_id=o.get("wms_id"), capture_id=cid, rx_unix=base["rx_unix"])
                if "wire_sigclock" in base: ev.update(wire_sigclock=base["wire_sigclock"], named_by="frequency")
                if ev["event"] != "refused": self.last_t[(sig, prod)] = o["t_gps_ns"]
            if cid: self.seen.add(key)
            self.counts[ev["event"]] += 1; self.last_event[sig] = ev
            if log: self._log(ev)
            return ev

    def replay(self, observations):
        """Rebuild state from bbgnd's cache: [(mount_clock, observation)] in time order, not re-logged.  -> count.  The
        MOUNT travels with each cached row: the cache is per upload mount, and a frame refused there because it named
        another producer must be refused again on replay, not booked as that producer's (found by the selftest)."""
        rows = sorted(observations, key=lambda mo: (mo[1].get("t_gps_ns") or 0, mo[1].get("producer") or ""))
        for mount_clock, o in rows: self.ingest(o, mount_clock=mount_clock, log=False)
        self._log({"event": "replayed", "n": len(rows), "rx_unix": round(time.time(), 3)})
        return len(rows)

    def publish_frames(self, now_gps_ns):
        """-> [(sigclock, frame bytes or None, publish dict or reason)] for every configured SigClock."""
        out = []
        with self.lock:
            for name, sc in self.sc.items():
                pub = sc.publish(now_gps_ns)
                if pub is None:
                    out.append((name, None, "no usable producer")); continue
                try:
                    # ONE SCALE (2026-12-19): an epoch AFTER now means bbgnd's now and the producers' times are on different
                    # scales (marks are PHC, TAI since 1970); every age on the wire would be wrong by the difference.  Refused
                    # loudly here rather than published (the 10-year age it produced was silent everywhere downstream)
                    if pub["epoch_gps_ns"] - now_gps_ns > 60 * 10 ** 9:
                        raise ValueError(f"epoch {(pub['epoch_gps_ns'] - now_gps_ns) / 1e9:.0f} s AFTER now: bbgnd's now is not on "
                                         f"the producers' scale (PHC, TAI since 1970)")
                    # theta goes to the wire EXACT (SIGCORR v3 carries whole seconds + ns of any size, 2026-12-19); the float
                    # theta_ns stays in the dict for display and the event log
                    fr = R.sigcorr2_encode(pub["sig_id"], pub["freq_hz"], pub["observable"], pub["epoch_gps_ns"],
                                           pub.get("theta_exact_ns", pub["theta_ns"]), pub["omega_ns_s"], pub["sd_theta_ns"], pub["sd_omega_ns_s"],
                                           pub["cov"], pub["n_clocks"], pub["flags"], pub["ref"], pub["period_ns"],
                                           pub["grid_phase_ns"], pub["steps"], pub["last_step_gps_ns"], pub["now_gps_ns"])
                except ValueError as e:
                    # ONE SigClock the wire cannot carry must not block the others (the lead, 2026-12-19 00:09Z: the first
                    # WHOLE HD publication, B 3.16e17 ns on the old 1980-epoch label, raised in the publisher thread on every
                    # tick, so no frame went out, RF12's included, and TimeHat's cached corrections aged toward stale).
                    # Logged as an event, published as a refusal, the rest of the frames go out
                    ev = {"sigclock": name, "event": "publish_refused", "why": str(e), "theta_ns": pub["theta_ns"],
                          "producer": pub["producer"], "rx_unix": round(time.time(), 3)}
                    self.last_event[name] = ev; self._log(ev)
                    out.append((name, None, f"wire refused: {e}")); continue
                self.last_pub[name] = pub
                out.append((name, fr, pub))
        return out

    def summary(self):
        """For bbgnd's /api/state: per SigClock the last event and the last publication (no raw arrivals: those locate a
        producer's site and stay in the reader-only cache)."""
        with self.lock:
            sig = {}
            for name, sc in self.sc.items():
                pub = self.last_pub.get(name) or {}
                le = self.last_event.get(name) or {}
                sig[name] = {"producers": {p: {"steps": tr.steps, "prov_changes": tr.prov_changes, "outliers": tr.outliers,
                                               "pending": tr.pending, "unlocked": tr.unlocked, "n_seg": len(tr.seg)}
                                           for p, tr in sc.tracks.items()},
                             "last_event": {k: le.get(k) for k in ("event", "producer", "why", "kind", "capture_id")},
                             "published": {k: pub.get(k) for k in ("epoch_gps_ns", "flags", "via", "producer", "steps",
                                                                   "n_clocks", "sd_theta_ns", "sd_omega_ns_s", "omega_ns_s",
                                                                   "freq_hz", "observable")}}
                if pub:
                    # THE STATION BIAS for the page (Bob, 2026-12-19: "see the biases it computes for each station"), ROUNDED to
                    # 0.1 ms: at ns a field-labelled theta is a delay to the producer's site and stays on the caster
                    # (docs/reference/site-privacy-and-rounding.md); at 0.1 ms it says what the station's clock is doing
                    # (RF12 15.4 s late, an HD exciter 27 years off) and nothing about where anyone listens.  A string, exact.
                    # STICKY (Survey's review, 2026-12-20): a near-constant GPS-locked station republished every few minutes would
                    # FLICKER between two rounded values when it sits near a boundary, and the fraction of refreshes on the upper
                    # value measures its distance from that boundary to a few ns over a day -- a leak straight to ns.  So the shown
                    # value changes only when the exact theta has moved MORE than 0.1 ms from it: the display error is at most
                    # 0.1 ms (the rule's "0.1 ms or coarser") and a straddling station cannot flicker.
                    th = Fraction(pub.get("theta_exact_ns", pub["theta_ns"]))
                    q = self.shown_B.get(name)
                    if q is None or abs(th - q * 100_000) > 100_000:
                        q = round(th / 100_000); self.shown_B[name] = q       # whole 0.1 ms
                    sig[name]["published"]["B_s_0p1ms"] = f"{'-' if q < 0 else ''}{abs(q) // 10_000}.{abs(q) % 10_000:04d}"
                    sig[name]["published"]["period_ns"] = float(pub["period_ns"]) if pub.get("period_ns") is not None else None
                    sig[name]["published"]["label_free"] = bool(pub["flags"] & R.FLAG_LABEL_FREE)
                    sig[name]["published"]["unlocked"] = bool(pub["flags"] & R.FLAG_UNLOCKED)
            return {"counts": dict(self.counts), "sigclocks": sig}


_DROP = object()          # selftest: a keyword set to this REMOVES the field (a missing field, not a None)


def _selftest():
    import random, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rtcm1313 as R, sigmark as S
    rnd = random.Random(20261218)
    TF = Fraction(65536 * 10 ** 9, 44100); P12 = Fraction(2218 * 10 ** 6, 9); G12 = Fraction(100_300_0000, 9)
    HDG = HD_GRID_NS; HDGs = f"{HDG.numerator}/{HDG.denominator}"
    assert HDG == Fraction(79480000000, 441) and abs(float(HDG) - 180_226_757.37) < 0.01     # Survey's value, independently
    T0 = 1_480_000_000 * 10 ** 9; MIN5 = 300 * 10 ** 9
    PATH = {"MadHat": 0, "NewHat": 31_250}                     # receive-path term (ns), a site constant: never a real value
    NCAP = [0]
    def prov(chain, **kw):
        """Every field the interface requires of a producer's observation (the selftest must not lean on a missing one)."""
        NCAP[0] += 1
        d = {"wms_verdict": "PASS", "wms_id": f"wms-{NCAP[0]}", "capture_id": f"cap-{NCAP[0]}", "chain": chain,
             "receiver_serial": "SN-1", "band_delay_source": "assumed0", "band_delay_cal_id": None, "retune_cal_id": None,
             "core_version": "core-1", "site_const_version": 1, "systematic_sd_ns": {"band_delay": 400.0 if chain != "x310" else 50.0,
                                                            "pre_injection": 5.0}}
        d.update(kw); return d

    def hd_obs(prod, k, B_true, sd=500.0, **kw):
        t = T0 + k * MIN5
        alfn = int((t - HDG) / TF)
        lab = HDG + alfn * TF                                       # the ALFN grid on the producers' scale (HD_GRID_NS)
        mark = int(lab + Fraction(B_true) + PATH[prod] + Fraction(rnd.gauss(0, sd)))
        o = {"producer": prod, "t_gps_ns": t, "mark_gps_ns": mark, "label_gps_ns": lab, "sd_ns": sd, **prov("airspy6"),
             "lock_frac": 1.0, "frame_rate_ppb": rnd.gauss(0, 0.5), "frame_rate_sd_ppb": 0.5, "wm_rate_sd_ppb": 0.3}
        o.update(kw)
        for k in [k for k, v in kw.items() if v is _DROP]: del o[k]
        return o

    B_hd = 3 * 3600e9 + 17.25e9 + 123456.0
    # --- steady: two producers, reference first; confirmations advance the epoch; offset learned
    st = SigClockMarks("HD-TEST", 3, 100_100_000, TF, HDG, "MadHat", {"airspy6", "rtl2p4"})
    for k in range(12):
        for p in ("MadHat", "NewHat"):
            e = st.observe(hd_obs(p, k, B_hd))
            assert e["event"] in ("first", "confirm"), e
    pub = st.publish(T0 + 11 * MIN5 + 10 ** 9)
    assert pub["via"] == "reference" and abs(pub["theta_ns"] - B_hd) < 1500 and not pub["flags"] & FLAG_STEP_PENDING, pub
    # the systematic sd is a FLOOR under the fit's: 12 points shrink the fit sd, never the band delay (Caleb)
    assert pub["sd_theta_ns"] >= 400.0 and pub["sd_parts"]["band_delay"] == 400.0 and pub["sd_parts"]["fit"] < 400.0, pub
    assert pub["epoch_gps_ns"] == T0 + 11 * MIN5 and pub["n_clocks"] == 2 and pub["steps"] == 0
    o_nh, _ = st.offset("NewHat"); assert abs(float(o_nh) - 31_250) < 1500, o_nh
    # --- one OUTLIER (+50 us): pending at once, then cleared by a normal observation; B unchanged, no step
    e = st.observe(hd_obs("MadHat", 12, B_hd + 50_000)); assert e["event"] == "step_candidate", e
    assert st.publish(T0 + 12 * MIN5)["flags"] & FLAG_STEP_PENDING
    e = st.observe(hd_obs("MadHat", 13, B_hd)); assert e["event"] == "confirm" and e["outliers_cleared"] == 1, e
    p2 = st.publish(T0 + 13 * MIN5); st.observe(hd_obs("NewHat", 13, B_hd))
    assert st.tracks["MadHat"].steps == 0 and st.tracks["MadHat"].outliers == 1 and abs(p2["theta_ns"] - B_hd) < 1500
    # --- a LABEL step of 14,557 frames (95.5's): pending, then confirmed, classified label, N recovered
    Bs = B_hd + float(14557 * TF)
    for k, want in ((14, "step_candidate"), (15, "step_confirmed")):
        e = st.observe(hd_obs("MadHat", k, Bs)); assert e["event"] == want, (k, e)
    assert e["kind"] == "label" and e["frames"] == 14557 and e["first_t"] == T0 + 14 * MIN5, e
    p3 = st.publish(T0 + 15 * MIN5)
    assert p3["steps"] == 1 and p3["last_step_gps_ns"] == T0 + 14 * MIN5 and abs(p3["theta_ns"] - Bs) < 1500
    # mark-only use is immune to it: B mod Tf did not move
    assert abs(float(_fold(Fraction(p3["theta_ns"]) - Fraction(B_hd), TF))) < 1500
    # --- an EDGE step of +19 us (the decoded station's kind): classified edge
    st2 = SigClockMarks("HD-X", 3, 1, TF, HDG, "MadHat", {"airspy6"})
    for k in range(6): st2.observe(hd_obs("MadHat", k, B_hd))
    st2.observe(hd_obs("MadHat", 6, B_hd + 19_000)); e = st2.observe(hd_obs("MadHat", 7, B_hd + 19_000))
    assert e["event"] == "step_confirmed" and e["kind"] == "edge" and abs(e["step_ns"] - 19_000) < 2000, e
    # --- RF12's +38.0 ms emission step: an EDGE step on the bootstrap grid
    def b_obs(k, B_true, sd=15.0, **kw):
        t = T0 + k * MIN5; n = int((t - G12) / P12); lab = G12 + n * P12
        o = {"producer": "MadHat", "t_gps_ns": t, "mark_gps_ns": int(lab + Fraction(B_true) + Fraction(rnd.gauss(0, sd))),
             "label_gps_ns": lab, "sd_ns": sd, **prov("x310"), "lock_frac": None, "frame_rate_ppb": 0.1,
             "frame_rate_sd_ppb": 0.2, "wm_rate_sd_ppb": 0.1}
        o.update(kw); return o
    rf = SigClockMarks("ATSC3-RF12-BOOT", 4, 207_000_000, P12, float(G12), "MadHat", {"x310"})
    B12 = 15.438e9 + 1234.0
    for k in range(6): assert rf.observe(b_obs(k, B12))["event"] in ("first", "confirm")
    rf.observe(b_obs(6, B12 + 38.0e6)); e = rf.observe(b_obs(7, B12 + 38.0e6))
    assert e["event"] == "step_confirmed" and e["kind"] == "edge" and abs(e["fold_ns"] - 38.0e6) < 100, e
    # --- RF12's LOCK FLOOR (2026-12-20): the live spurious UNLOCKED, -21.7 ppb with a claimed sd of 1 (21.7 sd), stays LOCKED under
    #     RATE_SD_FLOOR_PPB[4] = 10 (hypot gives 10.05, 2.2 sd); a frame clock 100 ppb off GPS is still UNLOCKED.  CONTROL: the same
    #     -21.7 ppb under the old floor 0 sets UNLOCKED, as it did live
    ru = SigClockMarks("ATSC3-RF12-LOCK", 4, 207_000_000, P12, float(G12), "MadHat", {"x310"})
    for k in range(3): ru.observe(b_obs(k, B12, frame_rate_ppb=-21.7, frame_rate_sd_ppb=1.0, wm_rate_sd_ppb=0.1))
    assert not ru.tracks["MadHat"].unlocked, ru.tracks["MadHat"].unlocked_why
    ru.observe(b_obs(3, B12, frame_rate_ppb=-100.0, frame_rate_sd_ppb=1.0, wm_rate_sd_ppb=0.1)); assert ru.tracks["MadHat"].unlocked
    old_floor = RATE_SD_FLOOR_PPB[4]; RATE_SD_FLOOR_PPB[4] = 0.0
    try:
        r0 = SigClockMarks("ATSC3-RF12-LOCK0", 4, 207_000_000, P12, float(G12), "MadHat", {"x310"})
        r0.observe(b_obs(0, B12, frame_rate_ppb=-21.7, frame_rate_sd_ppb=1.0, wm_rate_sd_ppb=0.1))
        assert r0.tracks["MadHat"].unlocked and "sd from zero" in r0.tracks["MadHat"].unlocked_why, r0.tracks["MadHat"].unlocked_why
    finally:
        RATE_SD_FLOOR_PPB[4] = old_floor
    # a 60 ns change on RF12 is under the floor: confirmed, not a step
    assert rf.observe(b_obs(8, B12 + 38.0e6 + 40))["event"] == "confirm"
    # --- THE PUBLISHED GRID (2026-12-20): the live config gave RF12 a grid phase that is NOT its label grid (here a FICTITIOUS
    #     100 ms: a configured phase is an arrival phase at the producer's site and stays out of the repo).
    #     Labelled marks define B against their labels; the frame must carry THAT grid, so a consumer folding a label-free
    #     mark recovers the same E as a labelled one.  (Every case above configured the label grid itself, so this never ran.)
    rg = SigClockMarks("ATSC3-RF12-GRID", 4, 207_000_000, P12, 100_000_000, "MadHat", {"x310"})
    for k in range(6): assert rg.observe(b_obs(k, B12))["event"] in ("first", "confirm")
    pg = rg.publish(T0 + 5 * MIN5 + 10 ** 9)
    assert abs(pg["grid_phase_ns"] - float(G12 % P12)) < 2.0 and abs(pg["theta_ns"] - B12) < 100, (pg["grid_phase_ns"], float(G12 % P12))
    o9 = b_obs(9, B12); E_true = -23_456_789                         # a consumer whose PHC is 23.5 ms behind (inside P/2), label-free
    m9 = o9["mark_gps_ns"] + E_true
    E_free = S.mark_only(m9, Fraction(pg["theta_ns"]), 0, P12, pg["grid_phase_ns"])["E_ns"]
    assert abs(float(E_free) - E_true) < 100, float(E_free) - E_true
    R.sigcorr2_encode(**{k: pg[k] for k in ("sig_id", "freq_hz", "observable", "epoch_gps_ns", "theta_ns", "omega_ns_s", "sd_theta_ns",
                         "sd_omega_ns_s", "cov", "n_clocks", "flags", "ref", "period_ns", "grid_phase_ns", "steps", "last_step_gps_ns",
                         "now_gps_ns")})                                 # the published grid is in [0, P): the wire accepts it
    print("published grid OK: a labelled B goes out on its LABEL grid, not the configured one; a label-free consumer recovers E", flush=True)
    # --- LABEL-FREE RF12 marks (bbgad_atsc3's bootstrap arm sends label None): accepted on observable 4 as B mod P,
    #     published with FLAG_LABEL_FREE and theta folded to (-P/2, P/2]; an edge step is seen, a whole-period
    #     (label) step is invisible by construction; a B sitting at +P/2 does not split the track (unwrap to prediction)
    rm = SigClockMarks("ATSC3-RF12-BOOT", 4, 207_000_000, P12, G12, "MadHat", {"x310"})
    for k in range(6):
        e = rm.observe(b_obs(k, B12, label_gps_ns=None)); assert e["event"] in ("first", "confirm") and e["label_free"], e
    pm = rm.publish(T0 + 5 * MIN5 + 10 ** 9)
    assert pm["flags"] & FLAG_LABEL_FREE and abs(pm["theta_ns"] - float(_fold(Fraction(B12), P12))) < 100, pm
    assert abs(pm["theta_ns"]) <= float(P12) / 2, pm
    rm.observe(b_obs(6, B12 + 38.0e6, label_gps_ns=None)); e = rm.observe(b_obs(7, B12 + 38.0e6, label_gps_ns=None))
    assert e["event"] == "step_confirmed" and e["kind"] == "edge" and abs(e["fold_ns"] - 38.0e6) < 100, e
    assert e["size_mod_p"] is True, e
    e = rm.observe(b_obs(8, B12 + 38.0e6 + float(3 * P12), label_gps_ns=None))       # three whole periods: unseen
    assert e["event"] == "confirm", e
    p_after = rm.publish(T0 + 8 * MIN5 + 10 ** 9)
    assert abs(p_after["theta_ns"] - float(_fold(Fraction(B12) + Fraction(38_000_000), P12))) < 100, p_after
    # PROMOTION (Caleb): a labelled observation joining the label-free track agrees mod P, so it is confirmed, not a step;
    # the stored history is shifted by whole periods onto the label's cell, the track is labelled from here on, and the
    # next publication carries full B (B12 + 38 ms is far outside (-P/2, P/2], so folding would have changed it) with no flag
    e = rm.observe(b_obs(9, B12 + 38.0e6)); assert e["event"] == "confirm" and e["promoted"] and e["shift_periods"] != 0, e
    assert rm.tracks["MadHat"].label_free is False
    p_prom = rm.publish(T0 + 9 * MIN5 + 10 ** 9)
    assert not p_prom["flags"] & FLAG_LABEL_FREE and abs(p_prom["theta_ns"] - (B12 + 38.0e6)) < 100, p_prom
    # NEVER DEMOTED (Caleb's defect in b7e5a72): a labelled track takes one label-free mark (an L1 decode that failed) and
    # stays labelled -- confirmed, no flag on publish -- and a whole-period LABEL step afterwards is still classified
    e = rf.observe(b_obs(9, B12 + 38.0e6, label_gps_ns=None)); assert e["event"] == "confirm" and e["label_free"], e
    assert rf.tracks["MadHat"].label_free is False
    p_rf = rf.publish(T0 + 9 * MIN5 + 10 ** 9); assert not p_rf["flags"] & FLAG_LABEL_FREE and abs(p_rf["theta_ns"] - (B12 + 38.0e6)) < 100, p_rf
    rf.observe(b_obs(10, B12 + 38.0e6 + float(3 * P12))); e = rf.observe(b_obs(11, B12 + 38.0e6 + float(3 * P12)))
    assert e["event"] == "step_confirmed" and e["kind"] == "label" and e["frames"] == 3 and e["size_mod_p"] is False, e
    # the mod-P step size (Caleb): on a label-free track an edge step of +P/2 + 1 ms reads as -P/2 + 1 ms, marked size_mod_p
    rs = SigClockMarks("ATSC3-RF12-BOOT", 4, 207_000_000, P12, G12, "MadHat", {"x310"})
    for k in range(6): assert rs.observe(b_obs(k, B12, label_gps_ns=None))["event"] in ("first", "confirm")
    big = float(P12) / 2 + 1.0e6
    rs.observe(b_obs(6, B12 + big, label_gps_ns=None)); e = rs.observe(b_obs(7, B12 + big, label_gps_ns=None))
    assert e["event"] == "step_confirmed" and e["kind"] == "edge" and e["size_mod_p"] is True, e
    assert abs(e["fold_ns"] - (-float(P12) / 2 + 1.0e6)) < 100 and abs(e["step_ns"] - e["fold_ns"]) < 100, e
    # the wrap case: true B at +P/2 - 1 us, noise straddles the fold; nothing splits
    rw = SigClockMarks("ATSC3-RF12-BOOT", 4, 207_000_000, P12, G12, "MadHat", {"x310"})
    Bw = float(P12) / 2 - 1000.0
    for k in range(8):
        e = rw.observe(b_obs(k, Bw, sd=2000.0, label_gps_ns=None)); assert e["event"] in ("first", "confirm"), (k, e)
    pw = rw.publish(T0 + 7 * MIN5 + 10 ** 9)
    assert abs(abs(pw["theta_ns"]) - float(P12) / 2) < 10_000 and pw["flags"] & FLAG_LABEL_FREE, pw
    # a RAMP across the fold (Caleb): true B runs from P/2 - 165 ns to P/2 + 165 ns at 0.1 ns/s over 12 epochs, sd 15 ns.
    # The folded B changes sign mid-track; the unwrap-to-prediction (slope included) keeps it one track: no step event,
    # the fitted rate right, the published theta equal to the truth mod P
    rr = SigClockMarks("ATSC3-RF12-BOOT", 4, 207_000_000, P12, G12, "MadHat", {"x310"})
    rate = 0.1; B_ramp = lambda k: float(P12) / 2 - 165.0 + rate * k * 300.0
    for k in range(12):
        e = rr.observe(b_obs(k, B_ramp(k), sd=15.0, label_gps_ns=None)); assert e["event"] in ("first", "confirm"), (k, e)
    pr = rr.publish(T0 + 11 * MIN5)
    assert abs(pr["omega_ns_s"] - rate) < 0.03 and pr["flags"] & FLAG_LABEL_FREE and rr.tracks["MadHat"].steps == 0, pr
    assert abs(float(_fold(Fraction(pr["theta_ns"]) - Fraction(B_ramp(11)), P12))) < 40, (pr["theta_ns"], B_ramp(11))
    # THE LIVE CASE (the lead, 2026-12-18 22:46Z): the configured grid phase sits an arbitrary 96 ms off the station's label
    # grid (the config was set from label-free marks).  In a labelled segment a label-free mark must be measured on the LABEL
    # grid: confirmed, whole (same integer as the labelled B), the integer untouched; a label-free residual over the limit is a
    # step candidate on the fraction; a step confirmed from label-free marks alone carries size_mod_p
    rg = SigClockMarks("ATSC3-RF12-BOOT", 4, 207_000_000, P12, G12 + Fraction(95_877_195), "MadHat", {"x310"})
    for k in range(4): assert rg.observe(b_obs(k, B12))["event"] in ("first", "confirm")
    e = rg.observe(b_obs(4, B12, label_gps_ns=None))
    assert e["event"] == "confirm" and e["label_free"] and abs(e["B_ns"] - B12) < 100, ("label-free mark on the configured grid inside a labelled segment", e)
    assert rg.tracks["MadHat"].label_free is False
    e = rg.observe(b_obs(5, B12 + float(2 * P12), label_gps_ns=None))               # two whole periods: invisible, integer kept
    assert e["event"] == "confirm" and abs(e["B_ns"] - B12) < 100, e
    pg = rg.publish(T0 + 5 * MIN5 + 10 ** 9); assert not pg["flags"] & FLAG_LABEL_FREE and abs(pg["theta_ns"] - B12) < 100, pg
    e = rg.observe(b_obs(6, B12 + 300_000, label_gps_ns=None)); assert e["event"] == "step_candidate", e        # a 300 us fraction step
    e = rg.observe(b_obs(7, B12 + 300_000, label_gps_ns=None))
    assert e["event"] == "step_confirmed" and e["kind"] == "edge" and e["size_mod_p"] is True and abs(e["step_ns"] - 300_000) < 100, e
    e = rg.observe(b_obs(8, B12 + 300_000)); assert e["event"] == "confirm" and abs(e["B_ns"] - (B12 + 300_000)) < 100, e   # the label agrees
    # label-free HD on a LABELLED track (since 12-18 evening): accepted, unwrapped to the prediction, the label stays in charge
    e = st.observe(hd_obs("MadHat", 16, Bs, label_gps_ns=None)); assert e["event"] == "confirm" and e["label_free"], e
    assert st.tracks["MadHat"].label_free is False, "a label-free mark must not demote a labelled HD track"
    # and an observable outside MARK_ONLY_OK is still refused label-free
    so = SigClockMarks("OTHER-TEST", 1, 100_100_000, TF, 0, "MadHat", {"airspy6"})
    e = so.observe(hd_obs("MadHat", 16, Bs, label_gps_ns=None)); assert e["event"] == "refused" and "observable" in e["why"], e
    # the wire carries the flag
    w = R.sigcorr2_encode(pm["sig_id"], pm["freq_hz"], pm["observable"], pm["epoch_gps_ns"], pm["theta_ns"], pm["omega_ns_s"],
                          pm["sd_theta_ns"], 0.0, 0.0, pm["n_clocks"], pm["flags"], pm["ref"], pm["period_ns"],
                          pm["grid_phase_ns"], pm["steps"], pm["last_step_gps_ns"], pm["now_gps_ns"])
    dw = R.sigcorr2_decode(R.parse_frames(w)[0][0]); assert dw["label_free"] and dw["flags"] & R.FLAG_LABEL_FREE, dw
    # --- a STEADY but noisier locked station whose producer UNDERSTATES its sd (reports 50 ns; the epochs scatter
    #     +-840 ns, Survey's 0.84 us station): deterministic, so the test does not ride on a tail.  A +3.2 us epoch is
    #     3.8 x the scatter.  Under the fixed rule the limit is ~2.8 us (5 x the reported sd and the line's chi2-inflated
    #     sd), so it is flagged; under the scatter-scaled rule the limit is 5 x 840 ns and it is confirmed.  A real
    #     +19 us edge step is still caught.
    def run(k_scatter, extra):
        s_ = SigClockMarks("HD-Y", 3, 1, TF, HDG, "MadHat", {"airspy6"}); s_.k_scatter = k_scatter
        if k_scatter == 0: s_.rate_wander = 0.0           # the fixed-rule control also runs without the clock model, which alone passes 3.2 us at 5 min
        for k in range(12):
            t = T0 + k * MIN5; lab = HDG + int((t - HDG) / TF) * TF
            s_.observe({"producer": "MadHat", "t_gps_ns": t, "label_gps_ns": lab, "sd_ns": 50.0, **prov("airspy6"),
                        "mark_gps_ns": int(lab + Fraction(B_hd) + (840 if k % 2 else -840)), "lock_frac": 1.0})
        evs = []
        for j, x in enumerate(extra):
            t = T0 + (12 + j) * MIN5; lab = HDG + int((t - HDG) / TF) * TF
            evs.append(s_.observe({"producer": "MadHat", "t_gps_ns": t, "label_gps_ns": lab, "sd_ns": 50.0,
                                   **prov("airspy6"), "mark_gps_ns": int(lab + Fraction(B_hd) + x), "lock_frac": 1.0}))
        return s_, evs
    _, (e_fixed,) = run(0.0, [3200])
    _, (e_new,) = run(K_STEP, [3200])
    assert e_fixed["event"] == "step_candidate" and e_new["event"] == "confirm", (e_fixed, e_new)
    assert e_new["limit_ns"] > 4000 and e_fixed["limit_ns"] < 3000, (e_new["limit_ns"], e_fixed["limit_ns"])
    s_st, evs = run(K_STEP, [19_000, 19_000])
    assert evs[-1]["event"] == "step_confirmed" and evs[-1]["kind"] == "edge", evs
    c_fixed, c_new = e_fixed["limit_ns"], e_new["limit_ns"]
    # --- refusals, each with its reason
    # --- refusals, each with its reason.  A MISSING verdict is refused, never read as "no drop" (Caleb)
    for kw, why in ((dict(wms_verdict="FAIL:drop"), "verdict 'FAIL:drop'"), (dict(wms_verdict=_DROP), "no watermark verdict"),
                    (dict(wms_verdict=None), "no watermark verdict"), (dict(wms_id=None), "wms_id"),
                    (dict(capture_id=_DROP), "capture_id"), (dict(systematic_sd_ns=_DROP), "systematic sd"),
                    (dict(chain="hackrf"), "chain"),       # (label_gps_ns=None is ACCEPTED on observable 3 since 12-18 evening: tested above)
                    (dict(site_const_version=0), "site_const_version"), (dict(site_const_version=_DROP), "site_const_version")):
        e = st.observe(hd_obs("MadHat", 16, Bs, **kw)); assert e["event"] == "refused" and why in e["why"], (kw, e)
    # --- UNLOCKED: lock bit, a rate far from zero against its sd, and a rate with no sd each SET it ...
    for kw in (dict(lock_frac=0.0), dict(lock_frac=None), dict(lock_frac=_DROP), dict(frame_rate_ppb=458.0),
               dict(frame_rate_ppb=2.0, frame_rate_sd_ppb=0.0, wm_rate_sd_ppb=0.0)):
        e = st.observe(hd_obs("MadHat", 16, Bs, **kw)); assert e["unlocked"] is True, (kw, e)
        assert st.publish(T0 + 16 * MIN5)["flags"] & FLAG_UNLOCKED
    # ... the HONEST test: the live case, +66 ppb with a claimed sd of 12 (5.4 sd from zero), does NOT set it: the sd is floored
    #     at RATE_SD_FLOOR_PPB (50 ppb: hypot gives 51, 1.3 sd), so a drifting exciter is the step test's business, not a lock failure
    st_h = SigClockMarks("HD-H", 3, 1, TF, HDG, "MadHat", {"airspy6"})
    for k in range(3): st_h.observe(hd_obs("MadHat", k, Bs, frame_rate_ppb=66.09, frame_rate_sd_ppb=12.0, wm_rate_sd_ppb=1.0))
    assert not st_h.tracks["MadHat"].unlocked, st_h.tracks["MadHat"].unlocked_why
    # ... and it CLEARS only after UNLOCK_CLEAR_N consecutive locked observations, not the next good one (Caleb)
    for j in range(UNLOCK_CLEAR_N):
        st.observe(hd_obs("MadHat", 16, Bs, frame_rate_ppb=1.0))
        want = j + 1 >= UNLOCK_CLEAR_N
        assert (not st.tracks["MadHat"].unlocked) is want, (j, st.tracks["MadHat"].unlocked_why)
        assert bool(st.publish(T0 + 16 * MIN5)["flags"] & FLAG_UNLOCKED) is (not want)
    # --- THE DRIFTING EXCITER (the lead, 2026-12-19 00:10Z): the labelled HD station's two stock labels 20 min apart differed in B by
    #     -22,286 ns (-18.6 ppb) against a 2 us limit, so the second was a step_candidate and the station never went whole.
    #     Under the clock model: the second and third points confirm on the no-rate prior (1e-6 x the span), the fourth and
    #     later on the fitted rate plus the wander (K_STEP x 5 ppb x 1200 s = 30 us); the publication carries omega near -18.6 ns/s with
    #     sd_omega floored at the wander and sd_theta widened by the wander over the age; a 4-frame label step (a counter
    #     reset) and a +200 us edge step still step.  CONTROL: the same drift under the old single 1e-10 prior (set on the
    #     instance via rate_wander 0 and the table bypassed) is a candidate at the second point, as it was live
    MIN20 = 4 * MIN5; RATE = -18.6e-9
    def drift_obs(k, extra=0.0, **kw):
        t = T0 + k * MIN20; alfn = int((t - HDG) / TF); lab = HDG + alfn * TF
        B_k = B_hd + RATE * (k * MIN20) + extra
        return {"producer": "MadHat", "t_gps_ns": t, "mark_gps_ns": int(lab + Fraction(B_k) + Fraction(rnd.gauss(0, 100.0))),
                "label_gps_ns": lab, "sd_ns": 100.0, **prov("airspy6"), "lock_frac": 1.0, "frame_rate_ppb": 66.09,
                "frame_rate_sd_ppb": 12.0, "wm_rate_sd_ppb": 1.0, **kw}
    sd_ = SigClockMarks("hd:drift", 3, 106_600_000, TF, HDG, "MadHat", {"airspy6"})
    assert sd_.observe(drift_obs(0))["event"] == "first"
    e1 = sd_.observe(drift_obs(1)); assert e1["event"] == "confirm" and abs(e1["resid_ns"] + 22_320) < 1000, e1   # the live -22.3 us
    for k in range(2, 8):      # k = 2 still rides the prior (the fit takes a slope from SLOPE_MIN_N = 3 points); from k = 3 the rate is fitted
        e = sd_.observe(drift_obs(k)); assert e["event"] == "confirm" and (k < 3 or e["limit_ns"] < 40_000), (k, e)
    pd_ = sd_.publish(T0 + 7 * MIN20 + 60 * 10 ** 9)
    assert pd_ and not pd_["flags"] & (FLAG_LABEL_FREE | FLAG_STEP_PENDING | FLAG_UNLOCKED), pd_
    assert abs(pd_["omega_ns_s"] + 18.6) < 0.5 and pd_["sd_omega_ns_s"] >= 5.0 and pd_["sd_parts"]["wander"] > 250, pd_
    assert pd_["sd_theta_ns"] > pd_["sd_parts"]["fit"], pd_["sd_parts"]            # widened by the wander over the age
    e = sd_.observe(drift_obs(8, extra=4 * float(TF))); assert e["event"] == "step_candidate", e
    e = sd_.observe(drift_obs(9, extra=4 * float(TF))); assert e["event"] == "step_confirmed" and e["kind"] == "label" and e["frames"] == 4, e
    assert sd_.observe(drift_obs(10, extra=4 * float(TF)))["event"] == "confirm"       # the new segment's third point: its rate is fitted from here
    # (a CORNER, accepted: for the two cadences after any step the new segment has no rate and the full prior governs, so a
    #  second step inside that window, under 1e-6 x the span, would be confirmed into the new segment rather than flagged)
    e = sd_.observe(drift_obs(11, extra=4 * float(TF) + 200_000.0)); assert e["event"] == "step_candidate", e
    e = sd_.observe(drift_obs(12, extra=4 * float(TF) + 200_000.0)); assert e["event"] == "step_confirmed" and e["kind"] == "edge", e
    assert not sd_.tracks["MadHat"].unlocked, sd_.tracks["MadHat"].unlocked_why     # +66 +-12 ppb within-capture: locked under the floor
    old_prior = RATE_PRIOR[3]; RATE_PRIOR[3] = 1e-10
    try:
        sc_ = SigClockMarks("hd:drift0", 3, 106_600_000, TF, HDG, "MadHat", {"airspy6"}); sc_.rate_wander = 0.0
        sc_.observe(drift_obs(0)); e0 = sc_.observe(drift_obs(1))
        assert e0["event"] == "step_candidate" and e0["limit_ns"] < 3000, e0        # the live failure, reproduced
    finally:
        RATE_PRIOR[3] = old_prior
    print(f"station clock model OK: a -18.6 ppb HD exciter at 20 min cadence confirms whole from the second point (resid {e1['resid_ns']:+.0f} ns "
          f"under {e1['limit_ns']:.0f}), limits < 40 us once the rate is fitted, publishes omega {pd_['omega_ns_s']:+.2f} ns/s sd {pd_['sd_omega_ns_s']:.1f} and "
          f"sd_theta {pd_['sd_theta_ns']:.0f} ns (fit {pd_['sd_parts']['fit']:.0f}); a 4-frame label step and a +200 us edge step still step; "
          f"the old single prior reproduces the live step_candidate (limit {e0['limit_ns']:.0f} ns)")
    # --- the reference goes away: NewHat carries it via its learned offset (relearned after the label step)
    for k in range(17, 23): st.observe(hd_obs("NewHat", k, Bs)); st.observe(hd_obs("MadHat", k, Bs))
    for k in range(23, 30): st.observe(hd_obs("NewHat", k, Bs))
    pa = st.publish(T0 + 29 * MIN5)
    assert pa["via"] == "offset" and pa["producer"] == "NewHat" and abs(pa["theta_ns"] - Bs) < 2000, pa
    # --- everyone stale: nothing published
    assert st.publish(T0 + 29 * MIN5 + int(STALE_S * 1e9) + 1) is None
    # --- a PRODUCER's provenance change is not the STATION's step (Caleb).  Control first: +3 us with the SAME provenance
    #     is a candidate (the detector still works); then +3 us with a new band-delay calibration is a provenance change:
    #     new segment, no step, no STEP_PENDING, offsets reset, usable again after CONFIRM_N observations.  (+30 us since the
    #     clock model: +3 us at 5 min is inside the HD rate wander's allowance, 7.6 us)
    def fresh():
        s_ = SigClockMarks("HD-P", 3, 1, TF, HDG, "MadHat", {"airspy6"})
        for k in range(8): s_.observe(hd_obs("MadHat", k, B_hd, sd=200.0))
        return s_
    sc = fresh()
    e = sc.observe(hd_obs("MadHat", 8, B_hd + 30_000, sd=200.0)); assert e["event"] == "step_candidate", e
    sp = fresh()
    newcal = dict(band_delay_source="comb_at_X", band_delay_cal_id="cal-207-1", systematic_sd_ns={"band_delay": 30.0,
                                                                                                   "pre_injection": 5.0})
    e = sp.observe(hd_obs("MadHat", 8, B_hd + 30_000, sd=200.0, **newcal))
    assert e["event"] == "provenance_change" and set(e["changed"]) == {"band_delay_source", "band_delay_cal_id"}, e
    trp = sp.tracks["MadHat"]
    assert trp.steps == 0 and trp.prov_changes == 1 and not trp.pending and sp.publish(T0 + 8 * MIN5) is None
    e = sp.observe(hd_obs("MadHat", 9, B_hd + 30_000, sd=200.0, **newcal)); assert e["event"] == "confirm", e
    pp = sp.publish(T0 + 9 * MIN5)
    assert pp and pp["steps"] == 0 and not pp["flags"] & FLAG_STEP_PENDING and abs(pp["theta_ns"] - B_hd - 30_000) < 600, pp
    assert pp["sd_parts"]["band_delay"] == 30.0
    # a DECODER change (core_version) is a provenance change too: every station's mark may move by one constant
    sv = fresh()
    e = sv.observe(hd_obs("MadHat", 8, B_hd + 700, sd=200.0, core_version="core-2"))
    assert e["event"] == "provenance_change" and set(e["changed"]) == {"core_version"} and sv.tracks["MadHat"].steps == 0, e
    # --- END TO END: publish -> 1313 v2 frame -> decode -> a consumer at the reference site recovers its PHC error
    pe = st2.publish(T0 + 7 * MIN5 + 30 * 10 ** 9)
    fr = R.sigcorr2_encode(pe["sig_id"], pe["freq_hz"], pe["observable"], pe["epoch_gps_ns"], pe["theta_ns"], pe["omega_ns_s"],
                           pe["sd_theta_ns"], pe["sd_omega_ns_s"], pe["cov"], pe["n_clocks"], pe["flags"], pe["ref"],
                           pe["period_ns"], pe["grid_phase_ns"], pe["steps"], pe["last_step_gps_ns"], pe["now_gps_ns"])
    d = R.sigcorr2_decode(R.parse_frames(fr)[0][0])
    assert d["steps"] == 1 and abs(d["age_s"] - 30.0) < 1e-6 and not d["step_pending"]
    E = Fraction(-7_312_456_789)                                  # the consumer's PHC error (a blind step's kind)
    t = T0 + 8 * MIN5; lab = HDG + int((t - HDG) / TF) * TF
    mark_c = int(lab + Fraction(B_hd + 19_000) + E)              # same site as the reference: no path term
    Ec = S.label_error_ns(mark_c, lab, d["theta_ns"])
    assert abs(Ec - float(E)) < 2000, Ec - float(E)
    # --- LABEL-FREE HD marks on a FRESH track (observable 3, since 12-18 evening): accepted as a PHASE-ONLY track on the frame
    #     grid (period TF, 1.486 s), published with FLAG_LABEL_FREE; one labelled mark then promotes the track, never demoted after
    rh = SigClockMarks("hd:facL", 3, 106_600_000, TF, HDG, "MadHat", {"airspy6"}); B_HD = 123456.0
    for k in range(6):
        e = rh.observe(hd_obs("MadHat", 30 + k, B_HD, label_gps_ns=None)); assert e["event"] in ("first", "confirm") and e["label_free"], e
    assert rh.tracks["MadHat"].label_free is True
    ph = rh.publish(T0 + 35 * MIN5 + 10 ** 9)
    assert ph["flags"] & FLAG_LABEL_FREE and abs(ph["theta_ns"]) <= float(TF) / 2, ph
    e = rh.observe(hd_obs("MadHat", 36, B_HD)); assert e["event"] == "confirm" and not e["label_free"], e
    assert rh.tracks["MadHat"].label_free is False
    e = rh.observe(hd_obs("MadHat", 37, B_HD, label_gps_ns=None)); assert e["event"] == "confirm" and rh.tracks["MadHat"].label_free is False, e
    # --- THE HD GRID SEAM (Survey, 2026-12-20).  The live config said 0 for every HD station; the ALFN grid on the producers' scale is
    #     HD_GRID_NS (180.227 ms).  (a) load_config refuses 0 and derives the grid when it is omitted.  (b) With the wrong grid forced
    #     in, a label-free track PROMOTED by a label moves across the seam -- logged as grid_seam_ns, never a step (the old code raised
    #     a -180.2 ms step_candidate here, as it did live on four stations).  (c) The labelled publication carries the LABEL grid, so a
    #     label-free consumer on the NTS path recovers E from this station alone; with the configured grid on the wire it is refused
    import bbgld_coldstart as CS
    base = {"observable": 3, "freq_hz": 106_600_000, "period_ns": f"{TF.numerator}/{TF.denominator}", "ref": "MadHat", "chains_ok": ["airspy6"]}
    try:
        load_config({"hd:x": dict(base, grid_phase_ns="0")}); raise AssertionError("an HD grid of 0 must be refused")
    except ValueError as ex:
        assert "ALFN grid" in str(ex), ex
    assert load_config({"hd:x": dict(base)})["hd:x"].grid_phase == HDG and load_config({"hd:x": dict(base, grid_phase_ns=HDGs)})["hd:x"].grid_phase == HDG
    rs = SigClockMarks("hd:seam", 3, 106_600_000, TF, 0, "MadHat", {"airspy6"})        # the old wrong grid, forced past load_config
    for k in range(6): assert rs.observe(hd_obs("MadHat", 60 + k, B_HD, label_gps_ns=None))["event"] in ("first", "confirm")
    e = rs.observe(hd_obs("MadHat", 66, B_HD))
    assert e["event"] == "confirm" and e["promoted"] and abs(e["grid_seam_ns"] - float(_fold(HDG, TF))) < 1, e
    for k in range(67, 70): assert rs.observe(hd_obs("MadHat", k, B_HD))["event"] == "confirm"
    ps = rs.publish(T0 + 69 * MIN5 + 10 ** 9)
    assert abs(ps["grid_phase_ns"] - float(HDG)) < 1 and not ps["flags"] & FLAG_STEP_PENDING and rs.tracks["MadHat"].steps == 0, ps
    KEYS = ("sig_id", "freq_hz", "observable", "epoch_gps_ns", "theta_ns", "omega_ns_s", "sd_theta_ns", "sd_omega_ns_s", "cov", "n_clocks",
            "flags", "ref", "period_ns", "grid_phase_ns", "steps", "last_step_gps_ns", "now_gps_ns")
    def as_corr(pub): return R.sigcorr2_decode(R.parse_frames(R.sigcorr2_encode(**{k: pub[k] for k in KEYS}))[0][0])
    E_c = -412_345_678                                                   # the consumer's PHC error (inside NTS's bound of it)
    oc = hd_obs("MadHat", 69, B_HD)
    obs_c = [{"sigclock": "hd:seam", "mark_ns": oc["mark_gps_ns"] + E_c, "label_gps_ns": None, "sd_ns": 300.0, "wms_verdict": "PASS"}]
    nts_c = {"ok": True, "E_ns": float(E_c) + 3e6, "h_ns": 10e6, "n_operators": 3, "n_heard": 3, "members": ["a", "b", "c"], "why": "t"}
    d = CS.decide({"hd:seam": as_corr(ps)}, obs_c, {"hd:seam": "o1"}, nts=nts_c)
    assert d["ok"] and d["fine"] == "hd:seam" and abs(float(d["step_ns"]) - E_c) < 3000, (d.get("why"), d.get("refusals"))
    d = CS.decide({"hd:seam": as_corr(dict(ps, grid_phase_ns=0.0))}, obs_c, {"hd:seam": "o1"}, nts=nts_c)
    assert not d["ok"] and d["why"] == "no SoOP mark agrees with NTS", d.get("why")
    print("HD grid seam OK: an HD grid of 0 is refused and the ALFN grid derived; a promotion across the seam is logged, not stepped; "
          "the labelled frame carries the label grid and a label-free HD consumer recovers E on the NTS path", flush=True)
    # --- the DESK names a label-free HD mark by FREQUENCY: HD-<kHz> from the arm (no SIS) lands on the one configured HD
    #     SigClock at that frequency, the event carrying both names; none or two configured there refuses with the reason
    cfgd = {"hd:facA": {"observable": 3, "freq_hz": 100_100_000, "period_ns": f"{TF.numerator}/{TF.denominator}", "grid_phase_ns": HDGs,
                        "ref": "MadHat", "chains_ok": ["airspy6"]},
            "hd:facB": {"observable": 3, "freq_hz": 100_900_000, "period_ns": f"{TF.numerator}/{TF.denominator}", "grid_phase_ns": HDGs,
                        "ref": "MadHat", "chains_ok": ["airspy6"]},
            "hd:facB2": {"observable": 3, "freq_hz": 100_900_000, "period_ns": f"{TF.numerator}/{TF.denominator}", "grid_phase_ns": HDGs,
                         "ref": "MadHat", "chains_ok": ["airspy6"]}}
    dk = Desk(cfgd)
    def wire(sig, freq, k): return dict(hd_obs("MadHat", 40 + k, 1000.0, label_gps_ns=None), sigclock=sig, observable=3, freq_hz=freq)
    o0 = wire("HD-100100", 100_100_000, 0)
    e = dk.ingest(o0); assert e["event"] == "first" and e["sigclock"] == "hd:facA" and e["wire_sigclock"] == "HD-100100" and e["named_by"] == "frequency", e
    e = dk.ingest(wire("HD-100100", 100_100_000, 1)); assert e["event"] == "confirm" and e["sigclock"] == "hd:facA" and dk.last_event["hd:facA"] is e, e
    e = dk.ingest(wire("HD-101700", 101_700_000, 2)); assert e["event"] == "refused" and "no HD SigClock configured at 101.7 MHz" in e["why"], e
    e = dk.ingest(wire("HD-100900", 100_900_000, 3)); assert e["event"] == "refused" and "2 HD SigClocks configured at 100.9 MHz" in e["why"], e
    e = dk.ingest(dict(wire("hd:facA", 100_100_000, 4), label_gps_ns=None)); assert e["event"] == "confirm" and "wire_sigclock" not in e, e   # named by the arm: untouched
    assert dk.ingest(o0) is None and dk.counts["duplicate"] == 1, "a replay under the wire name must still dedupe"
    print("desk names label-free HD by frequency OK: HD-100100 -> hd:facA (both names on the event), none at 101.7 refused, two at 100.9 refused, replay deduped", flush=True)
    print("label-free HD marks: accepted on observable 3 as a phase-only track, FLAG_LABEL_FREE published, promoted by one label and not demoted", flush=True)
    # --- ONE SigClock the WIRE cannot carry must not block the others (the lead, 2026-12-19 00:09Z: the first WHOLE HD
    #     publication, B 3.16e17 ns on the 1980-epoch label, raised in bbgnd's publisher thread on every tick and no frame went
    #     out, RF12's included).  Since SIGCORR v3 (2026-12-19, Bob) the wire CARRIES a B of any size: facA's 27-year B (one HD exciter's
    #     class) goes out and decodes to the published value within the double's resolution inside a second.  The skip path is
    #     then exercised with a constructed refusal (the encoder patched to raise for facA): facB's frame goes out, facA is a
    #     refusal naming the reason, with a publish_refused event
    dw = Desk({k: cfgd[k] for k in ("hd:facA", "hd:facB")})
    B_BIG = 850_700_000_123_456_789                                            # ~27 years, what a year-2000 exciter counter gives
    for k in range(3):
        assert dw.ingest(dict(hd_obs("MadHat", 50 + k, B_BIG), sigclock="hd:facA", observable=3, freq_hz=100_100_000))["event"] in ("first", "confirm")
        assert dw.ingest(dict(hd_obs("MadHat", 50 + k, 15e9), sigclock="hd:facB", observable=3, freq_hz=100_900_000))["event"] in ("first", "confirm")
    frames = dict((n, (fr, why)) for n, fr, why in dw.publish_frames(T0 + 52 * MIN5 + 10 ** 9))
    assert frames["hd:facA"][0] is not None and frames["hd:facB"][0] is not None, frames
    dA = R.sigcorr2_decode(R.parse_frames(frames["hd:facA"][0])[0][0]); pubA = frames["hd:facA"][1]
    assert dA["version"] == 3 and abs(dA["theta_ns"] - Fraction(pubA["theta_exact_ns"])) < Fraction(1, 10 ** 6), (dA["theta_ns"], pubA["theta_exact_ns"])
    assert abs(float(dA["theta_ns"] - B_BIG)) < 1500 and dA["theta_s"] == 850_700_000, (float(dA["theta_ns"] - B_BIG), dA["theta_s"])
    _enc = R.sigcorr2_encode
    def _enc_refusing(sig_id, *a, **kw):
        if sig_id == "hd:facA": raise ValueError("theta cannot be carried (constructed refusal)")
        return _enc(sig_id, *a, **kw)
    R.sigcorr2_encode = _enc_refusing
    try:
        frames = dict((n, (fr, why)) for n, fr, why in dw.publish_frames(T0 + 52 * MIN5 + 2 * 10 ** 9))
    finally:
        R.sigcorr2_encode = _enc
    assert frames["hd:facB"][0] is not None and isinstance(frames["hd:facB"][1], dict), frames["hd:facB"]
    assert frames["hd:facA"][0] is None and "wire refused" in frames["hd:facA"][1] and "cannot be carried" in frames["hd:facA"][1], frames["hd:facA"]
    assert dw.last_event["hd:facA"]["event"] == "publish_refused" and "hd:facB" in dw.last_pub
    print("publisher skip OK: a 27-year B rides SIGCORR v3 exactly; a SigClock whose frame the encoder refuses is a logged refusal and the other SigClock's frame still goes out", flush=True)
    # ONE SCALE (2026-12-19): bbgnd handed a "now" on GPS-since-1980 while the observations are PHC (TAI since 1970) is
    # 315,964,819 s early; every publication is then refused by name, none goes out with a ten-year negative age
    wrong = dict((n, (fr, why)) for n, fr, why in dw.publish_frames(T0 + 52 * MIN5 + 10 ** 9 - 315_964_819 * 10 ** 9))
    assert all(fr is None and "AFTER now" in str(why) for fr, why in wrong.values()), wrong
    assert dw.last_event["hd:facB"]["event"] == "publish_refused" and "producers' scale" in dw.last_event["hd:facB"]["why"]
    # STICKY BIAS (Survey's review): theta straddling a 0.1 ms boundary, jittering +-30 ns, never flickers; a real 0.25 ms move updates
    sk = Desk({k: cfgd[k] for k in ("hd:facB",)}); shown = []
    for k, jit in enumerate((+30, -30, +30, -30, +30)):
        sk.last_pub["hd:facB"] = dict(pub_like := {"theta_ns": 15_438_150_000 + jit, "theta_exact_ns": Fraction(15_438_150_000 + jit),
                                                   "flags": 2, "period_ns": TF, "epoch_gps_ns": 1}, )
        shown.append(sk.summary()["sigclocks"]["hd:facB"]["published"]["B_s_0p1ms"])
    assert len(set(shown)) == 1, shown
    sk.last_pub["hd:facB"] = dict(pub_like, theta_ns=15_438_400_000, theta_exact_ns=Fraction(15_438_400_000))
    moved = sk.summary()["sigclocks"]["hd:facB"]["published"]["B_s_0p1ms"]
    assert moved == "15.4384" and moved != shown[0], (moved, shown[0])
    print("sticky bias OK: a station straddling a 0.1 ms boundary shows one value; a 0.25 ms move updates it", flush=True)
    print("one scale OK: a now 3.16e8 s behind the observations (GPS-1980 against TAI-1970) refuses every publication by name", flush=True)
    # --- RATE PRIOR on a one-point segment: a 3.6e-11 ramp observed every 45 min (MadHat's a3:rf12 on 12-18) CONFIRMS and fits
    #     its rate; a 38 ms emission step at the same cadence is still a step; a +300 ns jump once the rate is fitted is a candidate
    rp = SigClockMarks("rp:rf12", 4, 207_000_000, P12, float(G12), "MadHat", {"x310"}); RATE = 3.6e-11; B0 = 67_425_037.0
    def ramp(k): return B0 + RATE * (k * MIN5)
    for k, want in ((0, "first"), (9, "confirm"), (18, "confirm"), (27, "confirm")):
        e = rp.observe(b_obs(k, ramp(k), sd=3.0, label_gps_ns=None)); assert e["event"] == want, (k, e)
    assert len(rp.tracks["MadHat"].seg) == 4 and rp.tracks["MadHat"].steps == 0
    pub = rp.publish(T0 + 27 * MIN5 + 10 ** 9); assert abs(pub["omega_ns_s"] - RATE * 1e9) < 0.005, pub["omega_ns_s"]   # 0.036 ns/s fitted
    e = rp.observe(b_obs(36, ramp(36) + 300.0, sd=3.0, label_gps_ns=None)); assert e["event"] == "step_candidate", e      # rate known: no allowance
    e = rp.observe(b_obs(45, ramp(45), sd=3.0, label_gps_ns=None)); assert e["event"] == "confirm" and e["outliers_cleared"] == 1, e
    rs = SigClockMarks("rs:rf12", 4, 207_000_000, P12, float(G12), "MadHat", {"x310"})
    e = rs.observe(b_obs(0, B0, sd=3.0, label_gps_ns=None)); assert e["event"] == "first"
    e = rs.observe(b_obs(9, B0 + 38.0e6, sd=3.0, label_gps_ns=None)); assert e["event"] == "step_candidate" and e["limit_ns"] < 400, e
    e = rs.observe(b_obs(18, B0 + 38.0e6, sd=3.0, label_gps_ns=None)); assert e["event"] == "step_confirmed" and e["kind"] == "edge", e
    print("rate prior OK: a 3.6e-11 ramp at 45 min cadence confirms on a one-point segment (limit 270 ns) and fits 0.036 ns/s; a 38 ms step "
          "still steps; a +300 ns jump with the rate known is a candidate", flush=True)
    # --- THE OFFSET PATH'S FRAME (Survey, 2026-12-20, from the intake question for the metro plan): when the reference is not
    #     usable, theta = B_chosen - offset, and the offset is B_chosen - B_ref, so theta lives in the REFERENCE track's frame
    #     (its grid, its integer).  Three things must follow the reference, not the chosen track: (1) the published grid;
    #     (2) the label-free flag (a reference that never held a label has an arbitrary integer, which a labelled chosen track
    #     must not publish as if labelled); (3) a PROMOTION of either track moves its B by k P - seam, so the offsets pairing
    #     with it must move by the same amount, or every offset learned before it is wrong by that much.  Each case below is
    #     an obs-4 station configured OFF its label lattice (as the live RF12 config was until 12-20), with a second producer.
    GQ = 100_000_000                                                    # a configured grid OFF the label lattice G12 mod P12 (fictitious)
    def qo(prod, k, B_true, labelled=True, sd=15.0):
        t = T0 + k * MIN5; n = int((t - G12) / P12); lab = G12 + n * P12
        return {"producer": prod, "t_gps_ns": t, "mark_gps_ns": int(lab + Fraction(B_true) + PATH[prod] + Fraction(rnd.gauss(0, sd))),
                "label_gps_ns": (lab if labelled else None), "sd_ns": sd, **prov("x310"), "lock_frac": None, "frame_rate_ppb": 0.1,
                "frame_rate_sd_ppb": 0.2, "wm_rate_sd_ppb": 0.1}
    def consumer_E(pub, k, E_true):
        """a consumer at the REFERENCE's path (theta is REF_RELATIVE), label-free: its E from the published theta and grid"""
        t = T0 + k * MIN5; n = int((t - G12) / P12); lab = G12 + n * P12
        m = int(lab + Fraction(B12) + E_true)
        return float(S.mark_only(m, Fraction(pub["theta_ns"]), 0, P12, pub["grid_phase_ns"])["E_ns"])
    E_c = -23_456_789
    # (1) the grid: MadHat labelled, NewHat label-free; MadHat goes stale; NewHat carries it via the offset
    q1 = SigClockMarks("q1:rf12", 4, 207_000_000, P12, GQ, "MadHat", {"x310"})
    for k in range(6):
        q1.observe(qo("MadHat", k, B12)); q1.observe(qo("NewHat", k, B12, labelled=False))
    for k in range(6, 10): q1.observe(qo("NewHat", k, B12, labelled=False))
    p1 = q1.publish(T0 + 9 * MIN5 + 10 ** 9)
    assert p1["via"] == "offset" and p1["producer"] == "NewHat" and p1["flags"] & FLAG_LABEL_FREE, p1
    assert abs(p1["grid_phase_ns"] - float(G12 % P12)) < 2.0, ("offset path published the chosen track's configured grid", p1["grid_phase_ns"])
    assert abs(consumer_E(p1, 10, E_c) - E_c) < 200, consumer_E(p1, 10, E_c) - E_c
    # (2a) a promotion of the CHOSEN track: NewHat label-free, then labelled at k = 6; MadHat stale from k = 6
    q2 = SigClockMarks("q2:rf12", 4, 207_000_000, P12, GQ, "MadHat", {"x310"})
    for k in range(6):
        q2.observe(qo("MadHat", k, B12)); q2.observe(qo("NewHat", k, B12, labelled=False))
    e = q2.observe(qo("NewHat", 6, B12)); assert e.get("promoted") and e["event"] == "confirm", e
    for k in range(7, 10): q2.observe(qo("NewHat", k, B12))
    p2 = q2.publish(T0 + 9 * MIN5 + 10 ** 9)
    assert p2["via"] == "offset" and not p2["flags"] & FLAG_LABEL_FREE, p2
    assert abs(p2["theta_ns"] - B12) < 200, ("offsets learned before the chosen track's promotion were not moved with it", p2["theta_ns"] - B12)
    # (2b) a promotion of the REFERENCE: MadHat label-free, labelled at k = 6; NewHat labelled throughout; MadHat stale from k = 7
    q3 = SigClockMarks("q3:rf12", 4, 207_000_000, P12, GQ, "MadHat", {"x310"})
    for k in range(6):
        q3.observe(qo("MadHat", k, B12, labelled=False)); q3.observe(qo("NewHat", k, B12))
    e = q3.observe(qo("MadHat", 6, B12)); assert e.get("promoted"), e
    for k in range(6, 11): q3.observe(qo("NewHat", k, B12))
    p3 = q3.publish(T0 + 10 * MIN5 + 10 ** 9)
    assert p3["via"] == "offset" and not p3["flags"] & FLAG_LABEL_FREE, p3
    assert abs(p3["theta_ns"] - B12) < 200, ("offsets learned before the reference's promotion were not moved with it", p3["theta_ns"] - B12)
    # (3) a reference that never held a label, carried by a LABELLED producer: theta has the reference's arbitrary integer,
    #     so it must go out folded and flagged label-free, on the reference's (configured) grid, and still give the consumer E
    q4 = SigClockMarks("q4:rf12", 4, 207_000_000, P12, GQ, "MadHat", {"x310"})
    for k in range(6):
        q4.observe(qo("MadHat", k, B12, labelled=False)); q4.observe(qo("NewHat", k, B12))
    for k in range(6, 10): q4.observe(qo("NewHat", k, B12))
    p4 = q4.publish(T0 + 9 * MIN5 + 10 ** 9)
    assert p4["via"] == "offset" and p4["flags"] & FLAG_LABEL_FREE and abs(p4["theta_ns"]) <= float(P12) / 2, \
        ("a label-free reference frame went out unflagged through a labelled producer", p4["flags"], p4["theta_ns"])
    assert abs(p4["grid_phase_ns"] - float(Fraction(GQ) % P12)) < 2.0 and abs(consumer_E(p4, 10, E_c) - E_c) < 200, (p4["grid_phase_ns"], consumer_E(p4, 10, E_c) - E_c)
    # CONTROL: with the reference usable nothing changes (via reference, its own frame), in all four
    for q in (q1, q2, q3, q4):
        pr = q.publish(T0 + 5 * MIN5 + 10 ** 9); assert pr["via"] == "reference", pr["via"]
    print("offset path OK: on an obs-4 station configured off its lattice, a second producer carrying the SigClock publishes the "
          "REFERENCE's grid and integer state; offsets move with a promotion of either track; a never-labelled reference goes out "
          "label-free through a labelled producer; a consumer recovers E in every case", flush=True)
    # --- THE PRODUCER GATE (Survey, 2026-12-29; the lead's request): from 2026-12-23 17:03:54Z MadHat ran in HOLDOVER on a
    #     free-running PHC and the desk took every mark it sent (it had no gate), booking ~37 station "steps" and publishing
    #     three SigClocks with neither STEP_PENDING nor UNLOCKED.  The gate is the producer's mode AT THE MARK'S OWN TIME,
    #     applied live and on replay: HOLDOVER refused with the mode named, LOCKED passes, no recorded mode refused
    gk = {"hd:facA": cfgd["hd:facA"]}
    def gate(prod, t):
        if prod != "MadHat": return False, f"producer {prod!r} has no heartbeat mode recorded at or before the mark's time"
        k = (t - T0) // MIN5
        return (False, "producer 'MadHat' in mode HOLDOVER at the mark's time") if 10 <= k < 20 else (True, None)
    def gobs(prod, k): return dict(hd_obs(prod, 60 + k, 15e9), sigclock="hd:facA", observable=3, freq_hz=100_100_000)
    rows = [("MadHat", dict(gobs("MadHat", k), t_gps_ns=T0 + k * MIN5)) for k in range(30)]
    dg = Desk(gk, producer_ok=gate)
    evs = [dg.ingest(o, mount_clock=m) for m, o in rows]
    hold = [e for e in evs[10:20]]
    assert all(e["event"] == "refused" and e["gate"] == "producer_mode" and "HOLDOVER" in e["why"] for e in hold), hold[0]
    assert all(e["event"] in ("first", "confirm") for e in evs[:10] + evs[20:]), [e["event"] for e in evs]
    assert all(not (T0 + 10 * MIN5 <= t < T0 + 20 * MIN5) for t, _, _ in dg.sc["hd:facA"].tracks["MadHat"].seg)
    e = dg.ingest(dict(gobs("MadHat", 31), producer="NoHist", t_gps_ns=T0 + 31 * MIN5), mount_clock="NoHist")
    assert e["event"] == "refused" and e["gate"] == "producer_mode" and "no heartbeat mode" in e["why"], e
    # on REPLAY the same 10 are refused and nothing else (bbgnd's replay-by-mark-time is fired against the real gate in bbgnd.py)
    dr = Desk(gk, producer_ok=gate); dr.replay(rows)
    assert dr.counts["refused"] == 10 and dr.counts["confirm"] + dr.counts["first"] == 20, dict(dr.counts)
    # CONTROL: the same rows with no gate are all taken, so the refusals are the gate's and not the data's
    dn = Desk(gk); dn.replay(rows)
    assert dn.counts["refused"] == 0 and dn.counts["confirm"] + dn.counts["first"] == 30, dict(dn.counts)
    print("producer gate OK: marks from a producer in HOLDOVER refused with the mode named, LOCKED ones taken, a producer with no "
          "recorded mode refused, the same on replay; the same rows with no gate are all taken", flush=True)
    print("selftest OK -- steady B published with epoch = last confirmation and an offset learned for the second producer; "
          "an outlier sets STEP_PENDING and clears without a step; a 14,557-frame LABEL step and +19 us / +38.0 ms EDGE steps "
          "are confirmed and classified; RF12 noise under its floor is not a step; "
          f"a +3.2 us epoch on a steady 0.84 us station whose producer understates its sd is flagged by the fixed rule "
          f"(limit {c_fixed:.0f} ns) and confirmed by the scatter-scaled one ({c_new:.0f} ns), which still confirms a +19 us "
          "edge step; a failed, MISSING or null watermark verdict, missing ids, no systematic sd, an unvalidated chain and no "
          "label are each refused with the reason; a producer's provenance change (calibration or decoder version) starts a new segment and is never booked "
          "as the station's step (the same +3 us with unchanged provenance is a step candidate); sd_theta carries the "
          "systematic sd as a floor; UNLOCKED set by lock bit, by a MISSING HD lock bit, by rate against its sd, and by a rate with no sd, and cleared "
          f"only after {UNLOCK_CLEAR_N} consecutive locked observations; the second producer carries the "
          "SigClock when the reference goes stale; nothing published when all are stale; end to end through a 1313 v2 frame "
          f"a consumer recovers its PHC error to {abs(Ec - float(E)):.0f} ns")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
