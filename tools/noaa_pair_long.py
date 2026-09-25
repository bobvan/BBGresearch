#!/usr/bin/env python3
"""noaa_pair_long -- overnight DIFFERENTIAL between the two NOAA weather channels.

THE QUESTION. Across every pair this survey could test -- six FM transmitters spanning 7 ppm,
two television pilots, five AM carriers -- NO TWO TRANSMITTERS SHARED A REFERENCE. That negative
forecloses link-free cancellation of a common transmitter clock and forces one correction stream
per transmitter, and it is the load-bearing claim it sounds like. But it is BOUNDED BY
DETECTABILITY: selection by received strength preferentially discards the low-power co-sited
stations where sharing is most plausible. The single candidate in the whole record is these two
channels -- 162.425 and 162.525 MHz, measured 8.5 ppb apart while their neighbours span 6.7 ppm.
A night either removes that bound or makes the negative general.

WHY A NIGHT AND NOT AN HOUR. 8.5 ppb is a *difference*; deciding whether it is a shared reference
means asking whether the two channels' offsets DRIFT TOGETHER. A correlated drift signature at
that level is invisible in a short dwell, which is exactly why this item has stayed open.

WHY THE DIFFERENCE IS THE OBSERVABLE, AND WHAT THAT BUYS. Both carriers sit in ONE capture, so
the LO offset, the antenna response, indoor multipath and any compression are COMMON-MODE and
cancel in the difference.

⚠ BUT NOT THE RECEIVER'S CLOCK, AND ALL THREE OF US ASSERTED OTHERWISE UNTIL THE SELFTEST
REFUSED IT. An ADDITIVE common error (an LO offset, the same Hz on both channels) cancels
exactly. A SAMPLE-CLOCK SCALE error does not: every measured frequency scales, so the 100 kHz
SEPARATION scales with it and the residual carries 100 kHz x eps.

    receiver clock error        leak          vs the 8.5 ppb signal
    1 ppb (GPS-referenced)      0.0006 ppb    invisible
    100 ppb                     0.062  ppb    invisible
    1.35 ppm (the TCXO trap)    0.83   ppb    ~10%, and biased in a fixed direction
    20 ppm                      12.3   ppb    SWAMPS IT

So the clock bracket is not hygiene appended to the run, it is PART OF THE MEASUREMENT: the
one failure mode our record actually contains -- the X310 running on its internal TCXO at
+1.35 ppm while `ref_locked` read TRUE in both states -- puts a 10% fixed bias on the only
number the night exists to produce, and nothing in the night's own data would reveal it. That is what makes a VOR dipole at 1.4x resonance
an acceptable antenna for this and only this measurement: the mismatch is common to both channels.
It is also why no gain A/B is wanted -- an A/B separates compression from band, and here
compression cancels. Fixed gain is correct, not a compromise.

⚠ AND WHAT IT DOES NOT BUY -- RECORD THIS OR THE RUN WILL BE MINED WRONGLY. With the comb absent
from this receiver's RF path, the run yields THE DIFFERENCE and each channel's drift against the
X310's disciplined clock. It does NOT license an absolute NOAA frequency: there is no
known-truth line in the capture to audit the estimator against. The header says so.

NOAA IS 28% DUTY AND THAT IS THE METHOD PROBLEM. Weather radio is narrowband FM at +-5 kHz; at
300 Hz that is beta = 16.7, J0 = -0.19, so THE CARRIER IS 14 dB DOWN WHENEVER SPEECH IS PRESENT
and returns between syllables. Measured earlier in this survey: 28% of 50 ms blocks usable, mean
clean run 0.30 s. So a fixed-length FFT over a 2 s block measures mostly speech.

The segmentation exploits the same physics instead of fighting it: THE CARRIER'S OWN PRESENCE IS
THE CLEAN INDICATOR. Slide a short window, keep the runs where the carrier stands up, and measure
each run at its own full length so a long clean run gets the resolution it deserves.

  ⚠ We SELECT ON AMPLITUDE and MEASURE FREQUENCY -- deliberately different quantities. Selecting
  on the statistic being measured biases it (`selecting-on-a-two-cause-statistic`); selecting on
  an independent one does not. An earlier design gated on a deviation estimate, which Caleb
  correctly rejected: its noise depends on gain, so a fixed threshold accepts marginal speech at
  different rates in different conditions and the arms end up holding different content.

THE CLOCK-SOURCE AUDIT, FREE, AND IT REPLACES A COMB. This X310 once ran on its INTERNAL TCXO at
+1.35 ppm while `ref_locked` READ TRUE IN BOTH STATES (`x310-clock-source-not-set`), so neither
that sensor nor `get_clock_source` is proof -- both are readbacks of intent, which is a failure
mode with three instances in one day. The proof is a ratio: record the RECEIVER's own timestamp
and the HOST's clock for every block, and their elapsed intervals over a night give the X310's
fractional clock error directly. 1.35 ppm is 58 ms over 12 hours against a chrony-disciplined
host good to ppb, so the failure is not subtle -- it is four orders above the noise. `t0_secs`
is unreferenced (seconds since device creation), which is useless for absolute epoch and
perfectly good for an interval ratio.
"""
import argparse, json, math, os, shutil, sys, time
import numpy as np

# CHANGED 2026-09-24 after the pre-flight: 162.425 and 162.550, NOT 162.425/162.525.
# The ledger's "only candidate common reference in this project", 162.425 vs 162.525 at
# 8.5 ppb, does not survive a liveness test. All seven NOAA allocations read "detected" at
# ~20 dB -- including 162.475, which is the TUNE CENTRE, i.e. the DC spike. NOAA is 28% duty
# and speech drops its carrier 14 dB, so a real channel MUST swing between repeats. Measured
# over three repeats: 162.425 swings 22.8 dB and 162.400 swings 10.6 dB (real); 162.525
# swings 2.4 dB (steady, like the DC spike's 1.5 dB). The 2026-09-12 survey independently
# listed the live channels as 162.400/425/500/550 -- 162.525 was never among them.
# Bob's recollection agrees: 162.550 was the strongest here by ear, callsign KWO39.
CH_LO_HZ, CH_HI_HZ = 162.425e6, 162.550e6
CENTRE_HZ = 0.5 * (CH_LO_HZ + CH_HI_HZ)          # 162.475 -- both channels inside +-250 kHz
RATE_HZ = 500e3
SEARCH_HZ = 400.0        # per-channel search half-width about nominal
PROBE_S = 0.05           # sliding window used only to FIND clean runs
MIN_RUN_S = 0.10         # shorter than this cannot resolve the difference usefully
CLEAN_MARGIN_DB = 8.0    # a run is clean if its carrier is within this of the block's best
ADC_CEIL = 0.40          # same ceiling the HF survey's calibration enforces
BLOCK_SECS = 4.0         # 4 s, not 2: coincident silence is ~8% (independent zone forecasts on
                         # the two channels), so a 1-2 s block usually holds NO coincident
                         # segment at all and contributes nothing to the estimator that matters.
BLOCK_EVERY_S = 10.0     # 40% duty. At 500 kS/s we are ~25x under the NIC cap, so capture duty
                         # is limited by RETAINED DISK, not the link -- and only RAW is big.
                         # Reductions are kept for every block; raw is 1-in-RAW_EVERY.
RAW_EVERY = 50
DISK_FLOOR_MB = 500.0    # abort below this; root is at 86% and ts2phc's journal lives there

# CROSSTALK PASS/FAIL, DECLARED BEFORE THE CHECK RUNS so it can fail rather than reassure.
# The injector stays wired to Radio#1 all night; the comb must not reach Radio#0. Measured
# LFRX inter-input crosstalk is ~67 dB, and cross-daughterboard isolation should be at least
# that, so with the comb's odd lines near -64 dBFS a leaked line should sit ~90 dB below the
# NOAA carrier -- including the 162.432 MHz line that is only 7 kHz from the lower channel.
# If any comb line on Radio#0 comes within this margin of the NOAA carrier, the isolation
# assumption is WRONG and the comb must come off PROPERLY: SDP1 DISARMED, not merely
# unplugged, because a bare unplug leaves the combiner port loaded as before. (A disarmed
# PEROUT latches to an undefined DC level -- harmless here only because the RF path blocks
# DC. Know it rather than discover it.)
CROSSTALK_FAIL_DB = 60.0
WIDE_RATE_HZ = 10e6      # the overload look: a superhet can be driven into compression by
                         # energy far outside a 500 kS/s window, and a narrow clip check cannot
                         # see it. This is NOT the near-DC check, which is for the
                         # direct-sampling LFRX and does not transfer to a tuned front end.


def measure(seg, rate, lo_hz):
    """Both carriers in one segment, and their DIFFERENCE. Difference is the observable.

    USES `combrun.peak_at`, NOT A NEW ESTIMATOR, and that is a deliberate reuse. Our own
    record already settled this: a naive interpolator on this survey's AM differential was
    retracted, and `peak_at` -- Hanning plus zero-padded parabolic interpolation on the LOG
    magnitude -- was validated by stepping a synthetic tone across one bin, spanning 2.25 mHz
    of bias against Jacobsen's 3864 mHz, with 0.06 mHz residual on known tones.

    The first version of this file did carry its own plain parabolic interpolator, and its
    selftest caught it: it recovered +7.254 ppb against +8.500 injected. Not broken -- a
    0.30 s clean run gives 3.81 Hz bins and the quantity is 1.38 Hz, so the interpolation
    residual WAS the error. 1.25 ppb of error in an 8.5 ppb measurement is a 15% error on the
    only number the night exists to produce.
    """
    from combrun import zp_spectrum, peak_at
    n0 = 1 << int(math.floor(math.log2(seg.size)))
    if n0 < 256:
        return None
    P, L, n = zp_spectrum(seg[:n0])
    out = {}
    for tag, f in (("lo", CH_LO_HZ), ("hi", CH_HI_HZ)):
        r = peak_at(P, L, n, lo_hz, rate, f, SEARCH_HZ)
        if r is None:
            return None
        out[tag + "_hz"] = r["hz"]
        out[tag + "_snr_db"] = r["snr_db"]
    out["n"] = n0
    out["secs"] = n0 / rate
    # The measurement. Nominal separation is exactly 100 kHz, so the residual is the quantity.
    out["diff_hz"] = out["hi_hz"] - out["lo_hz"]
    out["diff_resid_hz"] = out["diff_hz"] - (CH_HI_HZ - CH_LO_HZ)
    out["diff_resid_ppb"] = out["diff_resid_hz"] / CH_HI_HZ * 1e9
    return out


def _runs_from_mask(ok, w, rate, min_run_s):
    runs, i, nw = [], 0, ok.size
    while i < nw:
        if ok[i]:
            j = i
            while j + 1 < nw and ok[j + 1]:
                j += 1
            if (j - i + 1) * w >= min_run_s * rate:
                runs.append((i * w, (j + 1) * w))
            i = j + 1
        else:
            i += 1
    return runs


def channel_runs(x, rate, lo_hz, ref_db=None, probe_s=PROBE_S, min_run_s=MIN_RUN_S,
                 margin_db=CLEAN_MARGIN_DB):
    """Quiet spans PER CHANNEL, and their INTERSECTION. Two segmentations, deliberately.

    ⚠ CALEB'S TRAP, AND IT IS THE REASON THIS RETURNS TWO THINGS. Correlating the two
    channels' INDEPENDENTLY measured frequency series is contaminated by the receiver's own
    clock as a COMMON ADDITIVE TERM, which inflates the correlation toward +1 -- a false
    "they share a reference", arrived at honestly. The scale is not negligible: 1 ppb of
    receiver wander is 0.16 Hz against the 1.38 Hz the 8.5 ppb question turns on, ~12%.

    THE CLEAN ESTIMATOR IS THE INSTANTANEOUS DIFFERENTIAL -- both carriers measured in the
    SAME sub-segment, where the common clock cancels by subtraction. Its cost is that it
    needs COINCIDENT silence: the two channels carry independent zone forecasts, so both are
    quiet together only ~8% of the time (~38 min over 8 h -- ample, but most short blocks
    contribute nothing to it).

    So both are computed and reported SEPARATELY, and neither is allowed to stand alone:
    agreement makes the conclusion robust; disagreement NAMES the common clock as the
    explanation instead of leaving a mystery. The high-yield estimator must not be the only
    one that survives to morning, because it is the one that can produce the answer we are
    hoping for BY CONSTRUCTION.
    """
    w = max(64, int(probe_s * rate))
    nw = x.size // w
    if nw < 2:
        return {"lo": [], "hi": [], "both": [], "probe": np.zeros((2, 0))}
    snr = np.full((2, nw), -99.0)
    for i in range(nw):
        r = measure(x[i * w:(i + 1) * w], rate, lo_hz)
        if r is not None:
            snr[0, i] = r["lo_snr_db"]
            snr[1, i] = r["hi_snr_db"]
    out = {"probe": snr}
    masks = {}
    for j, tag in ((0, "lo"), (1, "hi")):
        # GATE AGAINST A SESSION REFERENCE, NOT THE BLOCK'S OWN BEST, when one is available.
        # Block-relative gating cannot tell a quiet block from a uniformly TALKING one: its
        # "best" window is then also talk, and the block yields confident garbage -- the
        # selftest's all-talk case produced a 0.5 s "clean" run exactly this way. The true
        # unmodulated carrier level is stable over a night while modulation only ever pushes
        # it DOWN (14 dB at beta = 16.7), so a session high-water mark is the honest
        # reference and an all-talk block correctly yields nothing.
        ref = float(np.max(snr[j])) if ref_db is None else float(ref_db[j])
        masks[tag] = snr[j] >= ref - margin_db
        out[tag] = _runs_from_mask(masks[tag], w, rate, min_run_s)
    out["ref_db"] = [None, None] if ref_db is None else [float(v) for v in ref_db]
    out["block_best_db"] = [float(np.max(snr[0])), float(np.max(snr[1]))]
    out["both"] = _runs_from_mask(masks["lo"] & masks["hi"], w, rate, min_run_s)
    return out


def free_mb(path):
    return shutil.disk_usage(path).free / 1024.0 / 1024.0


def pins():
    import glob
    return {os.path.basename(p): open(p).read().strip()
            for p in sorted(glob.glob("/sys/class/ptp/ptp0/pins/SDP*"))}


def _synth(rate, secs, d_ppb, talk_lo, talk_hi=None, seed=3):
    """Two carriers 100 kHz apart; `talk` spans are FM'd so their carriers collapse 14 dB."""
    rng = np.random.default_rng(seed)
    n = int(rate * secs)
    t = np.arange(n) / rate
    lo_hz = CENTRE_HZ
    x = (rng.standard_normal(n) + 1j * rng.standard_normal(n)) * 0.02
    if talk_hi is None:
        talk_hi = talk_lo
    for f, is_hi in ((CH_LO_HZ, False), (CH_HI_HZ, True)):
        fb = f - lo_hz + (d_ppb * 1e-9 * CH_HI_HZ if is_hi else 0.0)
        env = np.ones(n)
        for a, b in (talk_hi if is_hi else talk_lo):
            s, e = int(a * rate), int(b * rate)
            env[s:e] = 10 ** (-14.4 / 20.0)        # |J0(16.7)| = 0.19
        x += env * np.exp(2j * np.pi * fb * t)
    return x.astype(np.complex64), lo_hz


def _selftest():
    rate, secs, d_ppb = RATE_HZ, 2.0, 8.5
    # INDEPENDENT talk on the two channels -- the real case, and what makes coincident
    # silence rare. Overlapping-silence spans here are 0.45-0.55 and 1.30-1.45 only.
    talk_lo = [(0.0, 0.45), (0.75, 1.30), (1.55, 1.85)]
    talk_hi = [(0.10, 0.45), (0.55, 0.75), (0.90, 1.30), (1.45, 2.00)]
    x, lo = _synth(rate, secs, d_ppb, talk_lo, talk_hi)
    R = channel_runs(x, rate, lo)
    fmt = lambda rs: [(round(u/rate, 2), round(v/rate, 2)) for u, v in rs]
    print(f"  per-channel quiet: lo {fmt(R['lo'])}  hi {fmt(R['hi'])}")
    print(f"  COINCIDENT quiet:  {fmt(R['both'])}")
    assert R["both"], "no coincident-silence run found where one exists"
    for u, v in R["both"]:
        for ta, tb in talk_lo + talk_hi:
            ov = max(0.0, min(v / rate, tb) - max(u / rate, ta))
            assert ov < 2 * PROBE_S, f"coincident run {u/rate:.2f}-{v/rate:.2f} hits talk"

    inst = [measure(x[u:v], rate, lo) for u, v in R["both"]]
    inst = [r for r in inst if r]
    got = float(np.median([r["diff_resid_ppb"] for r in inst]))
    print(f"  INSTANTANEOUS differential: {got:+.3f} ppb vs {d_ppb:+.3f} injected "
          f"({len(inst)} coincident runs)")
    assert abs(got - d_ppb) < 0.35, f"instantaneous differential wrong: {got} vs {d_ppb}"

    # THE COMMON-MODE BEHAVIOUR, TESTED AS TWO DIFFERENT ERRORS because they behave
    # differently and an earlier version of this selftest conflated them and failed.
    #   additive (LO offset): must cancel to nothing.
    #   multiplicative (sample-clock scale): must leak EXACTLY 100 kHz x eps.
    t = np.arange(x.size) / rate
    add_hz = 3249.5
    xa = (x * np.exp(-2j * np.pi * add_hz * t)).astype(np.complex64)
    # Multiplying by exp(-2pi i D t) moves a carrier from baseband fb to fb - D, so the tune
    # we must DECLARE to keep the search centred is lo + D, not lo - D. The first version had
    # this backwards, which put the search 2D = 6.5 kHz outside a 400 Hz window and returned a
    # noise argmax -- reported as a 350 ppb "leak" in a test asserting zero. A sign error in a
    # CONTROL fails the control, not the thing under test.
    lo_a = lo + add_hz
    Ra = channel_runs(xa, rate, lo_a)
    ia = [measure(xa[u:v], rate, lo_a) for u, v in Ra["both"]]
    ia = [r for r in ia if r]
    got_a = float(np.median([r["diff_resid_ppb"] for r in ia])) if ia else float("nan")
    print(f"  ADDITIVE {add_hz:.0f} Hz LO offset: {got_a:+.3f} ppb "
          f"(shift {abs(got_a-got):.3f}) -- cancels, as it must")
    assert abs(got_a - got) < 0.35, "an additive common error must cancel in the difference"

    eps = 2e-5
    n2 = int(x.size / (1 + eps))
    xs = np.interp(np.arange(n2) * (1 + eps), np.arange(x.size), x.real).astype(np.float32) + \
         1j * np.interp(np.arange(n2) * (1 + eps), np.arange(x.size), x.imag).astype(np.float32)
    xs = xs.astype(np.complex64)
    Rs = channel_runs(xs, rate, lo)
    isg = [measure(xs[u:v], rate, lo) for u, v in Rs["both"]]
    isg = [r for r in isg if r]
    pred_ppb = (CH_HI_HZ - CH_LO_HZ) * eps / CH_HI_HZ * 1e9
    if isg:
        got_s = float(np.median([r["diff_resid_ppb"] for r in isg]))
        print(f"  MULTIPLICATIVE {eps*1e6:.0f} ppm clock scale: {got_s:+.3f} ppb, "
              f"i.e. a leak of {got_s-got:+.3f} against {pred_ppb:+.3f} predicted "
              f"(100 kHz x eps) -- does NOT cancel, by design of the physics")
        assert abs((got_s - got) - pred_ppb) < 1.5, (
            f"scale leak {got_s-got:.3f} does not match the predicted {pred_ppb:.3f}")
    print(f"  => a GPS-referenced X310 at ~1 ppb leaks {1e-9*1e5/CH_HI_HZ*1e9:.5f} ppb: "
          f"invisible. On the +1.35 ppm TCXO it leaks "
          f"{1.35e-6*1e5/CH_HI_HZ*1e9:.3f} ppb, ~10% of the signal. Hence the bracket.")

    # all-talk block must yield NO coincident run
    x2, lo2 = _synth(rate, secs, d_ppb, [(0.0, secs)], [(0.0, secs)])
    R2blk = channel_runs(x2, rate, lo2)                       # block-relative, the old way
    ref = R["block_best_db"]                                  # the quiet block's true level
    R2ref = channel_runs(x2, rate, lo2, ref_db=ref)           # session reference
    nb = len([r for r in R2blk["both"] if (r[1] - r[0]) / rate >= 0.5])
    nr = len(R2ref["both"])
    print(f"  ALL-TALK block: block-relative gate -> {nb} coincident run(s) >=0.5 s "
          f"(confident garbage); session-reference gate -> {nr} runs")
    assert nr == 0, "the session reference must reject a uniformly modulated block entirely"
    # THE ANALYSIS MUST FIT THE CADENCE or the run silently falls behind its own schedule.
    xt, lot = _synth(rate, 4.0, d_ppb, talk_lo, talk_hi)
    t0 = time.time()
    Rt = channel_runs(xt, rate, lot)
    for u, v in Rt["both"] + Rt["lo"] + Rt["hi"]:
        measure(xt[u:v], rate, lot)
    el = time.time() - t0
    print(f"  4 s block analysed in {el:.2f} s wall -- cadence is {BLOCK_EVERY_S:.0f} s, "
          f"so duty headroom is {BLOCK_EVERY_S - 4.0 - el:.1f} s")
    assert el < BLOCK_EVERY_S - 4.0, (
        f"analysis takes {el:.2f} s; a 4 s capture every {BLOCK_EVERY_S} s cannot keep up")
    print("\nSELFTEST PASSED -- separates per-channel from coincident silence, recovers the")
    print("injected difference from coincident runs, cancels an ADDITIVE common error, leaks")
    print("exactly the predicted amount under a MULTIPLICATIVE one, and keeps up with the cadence.")


def comb_bracket(addr, rate=2e6, comb_hz=32000.0, secs=1.0):
    """Radio#1 (LFRX) sees the injector. Read the comb ONCE before and ONCE after the night.

    THIS IS RULE 1 APPLIED TO A CLAIM RATHER THAN TO A PIN. The X310 has run on its internal
    TCXO at +1.35 ppm with `ref_locked` reading TRUE in both states, so neither that sensor
    nor `get_clock_source` is proof -- both report intent. The comb is GNSS-disciplined, so
    its line spacing is known truth: if the lines read true at both ends of the night the
    absolute numbers are trustworthy, and if they read 1.35 ppm out the night is known-bad
    BEFORE it is believed instead of after.

    It brackets rather than runs concurrently because BOTH DAUGHTERBOARDS ARE ONE DEVICE AND
    ONE LOCK -- Radio#0 and Radio#1 cannot be streamed as two processes.
    """
    from x310cap import X310
    from combrun import zp_spectrum, peak_at
    r = X310(addr=addr, rate=rate, freq=0.0, subdev_match="LF", antenna="A")
    try:
        x, rep = r.capture(int(rate * secs))
        P, L, n = zp_spectrum(x)
        rows = []
        for h in range(3, 40, 2):            # odd harmonics only: 50% duty has no even ones
            f = h * comb_hz
            if f > 0.4 * rate:
                break
            m = peak_at(P, L, n, 0.0, rate, f, 200.0)
            if m and m["snr_db"] > 10.0:
                rows.append({"h": h, "nominal_hz": f, "hz": m["hz"],
                             "err_hz": m["hz"] - f, "ppm": (m["hz"] - f) / f * 1e6,
                             "snr_db": m["snr_db"]})
        ppm = float(np.median([q["ppm"] for q in rows])) if rows else None
        return {"kind": "comb_bracket", "t": time.time(), "lines": rows,
                "median_ppm": ppm, "conditions": r.conditions(),
                "clean": rep.get("clean"),
                "verdict": (None if ppm is None else
                            ("external -- clock trustworthy" if abs(ppm) < 0.05 else
                             "*** OFF REFERENCE: %+.3f ppm -- absolute numbers known-bad ***" % ppm))}
    finally:
        r.close()


def crosstalk_check(r, rate, lo_hz, comb_hz=32000.0):
    """Does the comb on Radio#1 bleed into Radio#0? PASS/FAIL declared in CROSSTALK_FAIL_DB."""
    from combrun import zp_spectrum, peak_at
    x, _ = r.capture(int(rate * 1.0))
    P, L, n = zp_spectrum(x)
    car = max((peak_at(P, L, n, lo_hz, rate, f, SEARCH_HZ) or {"snr_db": -99.0})["snr_db"]
              for f in (CH_LO_HZ, CH_HI_HZ))
    worst, rows = None, []
    h0 = int(round((lo_hz - 0.4 * rate) / comb_hz)) | 1
    h1 = int((lo_hz + 0.4 * rate) / comb_hz)
    for h in range(h0, h1 + 1, 2):
        f = h * comb_hz
        m = peak_at(P, L, n, lo_hz, rate, f, 300.0)
        if m:
            below = car - m["snr_db"]
            rows.append({"h": h, "hz": f, "snr_db": m["snr_db"], "below_carrier_db": below})
            if worst is None or below < worst:
                worst = below
    return {"carrier_snr_db": car, "worst_below_carrier_db": worst, "lines": rows,
            "fail_threshold_db": CROSSTALK_FAIL_DB,
            "pass": (worst is None or worst > CROSSTALK_FAIL_DB)}


def _preflight(A):
    """One short capture on Radio#0. Decides whether the night is worth committing."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from radiolock import radio as _radio
    from x310cap import X310
    from combrun import zp_spectrum, peak_at
    with _radio("survey", what="NOAA pair pre-flight gate", device="usrp"):
        r = X310(addr=A.addr, rate=A.rate, freq=CENTRE_HZ,
                 subdev_match="WBX", antenna=A.antenna)
        try:
            print(f"conditions: {json.dumps(r.conditions())}")
            print(f"pins: {pins()}")
            rows = []
            for g in ([A.gain] if A.gain is not None else [0, 10, 20, 30, 40]):
                r.u.set_rx_gain(g, 0)
                x, rep = r.capture(int(A.rate * 2.0))
                pk = float(np.abs(x).max())
                clip = float(np.mean(np.abs(x) >= 0.99))
                P, L, n = zp_spectrum(x)
                snr = {}
                for tag, f in (("lo", CH_LO_HZ), ("hi", CH_HI_HZ)):
                    m = peak_at(P, L, n, r.freq, A.rate, f, SEARCH_HZ)
                    snr[tag] = (m["snr_db"], m["hz"] - f) if m else (None, None)
                rows.append({"gain_db": g, "adc_peak": pk, "clip_frac": clip,
                             "lo_snr_db": snr["lo"][0], "lo_off_hz": snr["lo"][1],
                             "hi_snr_db": snr["hi"][0], "hi_off_hz": snr["hi"][1],
                             "clean": rep.get("clean")})
                print(f"  gain {g:5.1f} dB  adc_peak {pk:.4f}  clip {clip:.2e}  "
                      f"{CH_LO_HZ/1e6:.3f} {snr['lo'][0]:6.2f} dB  "
                      f"{CH_HI_HZ/1e6:.3f} {snr['hi'][0]:6.2f} dB"
                      f"{'   *** OVER CEILING ***' if pk > ADC_CEIL else ''}", flush=True)
            # WIDEBAND OVERLOAD, at the widest the board will give -- a superhet can be driven
            # into compression by energy far outside the 500 kS/s window, and a narrow clip
            # check cannot see it. This is NOT the DC check, which is for the direct-sampling
            # LFRX and does not transfer.
            # CHOOSE ON HEADROOM, NOT ON SNR. Today's HF survey lost five bands' verdicts to a
            # calibration that maximised signal: a gain calibration and a headroom budget pull
            # in opposite directions and nothing errors when the wrong one wins. Worse here, the
            # SNR readings are CONTAMINATED BY PROGRAMME MATERIAL -- adc_peak swung 0.004-0.037
            # non-monotonically in gain because each 2 s capture caught a different speech
            # state, which is the same effect as FM channel power's ~10 dB of scatter. So pick
            # the most gain that still leaves 20 dB of room for loud speech, and let the
            # clean-segment gating in the run deal with the modulation.
            ok = [q for q in rows if q["adc_peak"] <= ADC_CEIL / 10.0]
            best = max(ok, key=lambda q: q["gain_db"], default=None)
            wide = None
            if best is not None:
                # WIDEBAND OVERLOAD, DONE PROPERLY. The first version called r.set_rate() behind
                # a hasattr() guard -- X310 has no such method, so the guard made it a SILENT
                # NO-OP that re-measured the same 500 kS/s window and printed a plausible
                # number. A check that cannot fail is not a check, and `hasattr` turned a
                # missing capability into a passing test. Widening needs a new device at the
                # new rate, so that is what this does.
                r.close()
                rw = X310(addr=A.addr, rate=WIDE_RATE_HZ, freq=CENTRE_HZ,
                          subdev_match="WBX", antenna=A.antenna)
                try:
                    rw.u.set_rx_gain(best["gain_db"], 0)
                    xw, _ = rw.capture(int(rw.rate * 0.25))
                    wide = {"rate_hz": float(rw.rate), "requested_hz": WIDE_RATE_HZ,
                            "adc_peak": float(np.abs(xw).max()),
                            "clip_frac": float(np.mean(np.abs(xw) >= 0.99)),
                            "widened": bool(rw.rate > 1.5 * A.rate)}
                    print(f"  wideband look at {rw.rate/1e6:.2f} MS/s "
                          f"({rw.rate/A.rate:.0f}x the run's window): adc_peak "
                          f"{wide['adc_peak']:.4f}, clip {wide['clip_frac']:.2e}"
                          f"{'' if wide['widened'] else '   *** DID NOT WIDEN ***'}")
                finally:
                    rw.close()
                r = X310(addr=A.addr, rate=A.rate, freq=CENTRE_HZ,
                         subdev_match="WBX", antenna=A.antenna)
                r.u.set_rx_gain(best["gain_db"], 0)
            verdict = (best is not None
                       and (best["lo_snr_db"] or -99) > 15.0
                       and (best["hi_snr_db"] or -99) > 15.0
                       and best["clip_frac"] < 1e-6
                       and wide is not None and wide["widened"]
                       and wide["clip_frac"] < 1e-6)
            print("\nGATE: " + ("GREEN -- both carriers usable, no clip, no overload"
                                if verdict else
                                "HOLD -- see numbers above; do NOT commit the night"))
            print(json.dumps({"kind": "preflight", "t": time.time(), "rows": rows,
                              "wideband": wide, "green": bool(verdict),
                              "conditions": r.conditions()}))
            return 0 if verdict else 2
        finally:
            r.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--preflight", action="store_true",
                    help="GATE: one short capture, report both carriers, headroom and "
                         "wideband overload, then exit. Commits nothing. An 8 h null that a "
                         "4 s capture would have predicted is the worst outcome available.")
    ap.add_argument("--hours", type=float, default=12.0)
    ap.add_argument("--secs", type=float, default=BLOCK_SECS, help="block length")
    ap.add_argument("--every", type=float, default=BLOCK_EVERY_S, help="block period")
    ap.add_argument("--raw-every", type=int, default=RAW_EVERY, help="keep raw IQ 1 block in N")
    ap.add_argument("--rate", type=float, default=RATE_HZ)
    ap.add_argument("--gain", type=float, default=None,
                    help="dB; omitted means measure it once from headroom")
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--antenna", default="RX2")
    ap.add_argument("--out", default="/home/bob/noaa_pair.jsonl")
    ap.add_argument("--rawdir", default="/home/bob/noaa_raw")
    A = ap.parse_args()
    if A.selftest:
        return _selftest()
    if A.preflight:
        return _preflight(A)

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from radiolock import radio as _radio
    from x310cap import X310
    # PREFER THE CANONICAL COPY, FALL BACK RATHER THAN FAIL. The bench's require_signals.py is
    # older than this branch's and does not yet carry install_unwind_handlers. Pushing a shared
    # tool to a lab host minutes before an unattended 12 h run is the correct-end-state /
    # dangerous-interval pattern, so the sync is a separate daylight action and this script
    # carries a local equivalent. Without it a SIGTERM skips the `finally` and leaves the X310
    # open, which needs a power cycle to clear.
    try:
        import require_signals as RS
        RS.install_unwind_handlers()
    except (ImportError, AttributeError):
        import signal as _sig

        def _unwind(signum, _frame):
            raise KeyboardInterrupt(f"signal {_sig.Signals(signum).name}")

        for _s in (_sig.SIGTERM, _sig.SIGHUP):
            try:
                _sig.signal(_s, _unwind)
            except (ValueError, OSError):
                pass

    os.makedirs(A.rawdir, exist_ok=True)
    t_end = time.time() + A.hours * 3600.0
    p0 = pins()
    print("comb bracket BEFORE the night (Radio#1, the injector):")
    bracket0 = comb_bracket(A.addr)
    print(f"  {len(bracket0['lines'])} comb lines, median {bracket0['median_ppm']} ppm "
          f"-> {bracket0['verdict']}")
    with _radio("survey", what="NOAA 162.425/162.525 overnight differential",
                device="usrp"):
        r = X310(addr=A.addr, rate=A.rate, freq=CENTRE_HZ,
                 subdev_match="WBX", antenna=A.antenna)
        try:
            # ---- gain, measured once, never changed (see the docstring on why no A/B) ----
            if A.gain is None:
                best = None
                for g in (0, 5, 10, 15, 20, 25, 30):
                    r.set_ifgr(r.gain_max - g) if hasattr(r, "gain_max") else None
                    try:
                        r.u.set_rx_gain(g, 0)
                    except Exception:
                        pass
                    x, _rep = r.capture(int(A.rate * 0.25))
                    if x is None:
                        continue
                    pk = float(np.abs(x).max())
                    cl = channel_runs(x, A.rate, r.freq)["probe"]
                    q = float(np.max(cl)) if cl.size else -99.0
                    print(f"  gain {g:5.1f} dB  adc_peak {pk:.3f}  best carrier {q:6.2f} dB"
                          f"{'   OVER CEILING' if pk > ADC_CEIL else ''}", flush=True)
                    if pk <= ADC_CEIL and (best is None or q > best[0]):
                        best = (q, g, pk)
                if best is None:
                    raise SystemExit("no gain kept ADC peak under the ceiling -- "
                                     "check the antenna and the front end before running")
                A.gain = best[1]
                print(f"  -> gain {A.gain} dB (carrier {best[0]:.2f} dB, adc_peak {best[2]:.3f})")
            r.u.set_rx_gain(A.gain, 0)
            # VERIFY FROM THE DATA, not the readback: three cases in one day of a getter
            # reporting the request. The noise floor tracks gain, so it is the observable.
            x, _ = r.capture(int(A.rate * 0.25))
            floor_ref = float(np.median(np.abs(x) ** 2))
            # SESSION CARRIER REFERENCE, per channel: the unmodulated level. Modulation only
            # pushes a carrier DOWN, so this is a high-water mark, not an average.
            pr = channel_runs(x, A.rate, r.freq)["probe"]
            ref_db = [float(np.max(pr[0])), float(np.max(pr[1]))]
            print(f"  session carrier reference: lo {ref_db[0]:.2f} dB  hi {ref_db[1]:.2f} dB")

            xt = crosstalk_check(r, A.rate, r.freq)
            print(f"  crosstalk: NOAA carrier {xt['carrier_snr_db']:.1f} dB, worst comb line "
                  f"{('%.1f dB below' % xt['worst_below_carrier_db']) if xt['worst_below_carrier_db'] is not None else 'none found'}"
                  f"  -> {'PASS' if xt['pass'] else 'FAIL'} (threshold {CROSSTALK_FAIL_DB:.0f} dB)")
            if not xt["pass"]:
                raise SystemExit(
                    "CROSSTALK FAIL: a comb line on Radio#0 is within "
                    f"{CROSSTALK_FAIL_DB:.0f} dB of the NOAA carrier, so the isolation "
                    "assumption is wrong. SDP1 must be DISARMED (not merely unplugged -- a "
                    "bare unplug leaves the combiner port loaded as before) and this rerun.")

            hdr = {"kind": "hdr", "t": time.time(), "pins": p0,
                   "conditions": r.conditions(), "gain_db": A.gain,
                   "floor_ref": floor_ref, "centre_hz": CENTRE_HZ,
                   "channels_hz": [CH_LO_HZ, CH_HI_HZ], "rate_hz": A.rate,
                   "block_secs": A.secs, "block_every_s": A.every,
                   "raw_every": A.raw_every, "adc_ceil": ADC_CEIL,
                   "comb_in_this_rf_path": False,
                   "crosstalk_check": xt, "carrier_ref_db": ref_db,
                   "comb_bracket_start": bracket0,
                   "LIMIT": ("This run yields the DIFFERENCE between the two channels and each "
                             "channel's drift against the X310's disciplined clock. It does NOT "
                             "license an ABSOLUTE NOAA frequency: no known-truth line is present "
                             "in this RF path to audit the estimator. Do not mine it for one."),
                   "CLOCK_AUDIT": ("rx_t0_secs is seconds since device creation, not an epoch. "
                                   "Its INTERVALS against host_t give the X310's fractional "
                                   "clock error; 1.35 ppm (the internal-TCXO failure) is 58 ms "
                                   "over 12 h and cannot hide. ref_locked read TRUE in both "
                                   "states once, so it is not proof.")}
            with open(A.out, "w") as fh:
                fh.write(json.dumps(hdr) + "\n")
                fh.flush()
                cyc = 0
                while time.time() < t_end:
                    t_next = time.time() + A.every
                    mb = free_mb(os.path.dirname(A.out) or "/")
                    if mb < DISK_FLOOR_MB:
                        fh.write(json.dumps({"kind": "abort", "t": time.time(),
                                             "why": "disk", "free_mb": mb}) + "\n")
                        print(f"ABORT: {mb:.0f} MB free, floor {DISK_FLOOR_MB:.0f}", flush=True)
                        break
                    t0 = time.time()
                    try:
                        x, rep = r.capture(int(A.rate * A.secs))
                        pk = float(np.abs(x).max())
                        R = channel_runs(x, A.rate, r.freq, ref_db=ref_db)
                        probe = R["probe"]
                        # ESTIMATOR 1, clean and low-yield: both carriers in ONE sub-segment,
                        # so the receiver's clock cancels by subtraction.
                        segs = []
                        for a, b in R["both"]:
                            m = measure(x[a:b], A.rate, r.freq)
                            if m:
                                m["t_off_s"] = a / A.rate
                                segs.append(m)
                        # ESTIMATOR 2, high-yield and CLOCK-CONTAMINATED: each channel from
                        # its OWN quiet spans. Kept separately and never merged with the above.
                        ind = {}
                        for tag in ("lo", "hi"):
                            rows = []
                            for a, b in R[tag]:
                                m = measure(x[a:b], A.rate, r.freq)
                                if m:
                                    rows.append({"t_off_s": a / A.rate,
                                                 "hz": m[tag + "_hz"],
                                                 "snr_db": m[tag + "_snr_db"],
                                                 "secs": m["secs"]})
                            ind[tag] = rows
                        rec = {"kind": "blk", "cyc": cyc, "host_t": t0,
                               "rx_t0_secs": rep.get("t0_secs"),
                               "time_referenced": rep.get("time_referenced"),
                               "clean": rep.get("clean"), "overflows": rep.get("overflows"),
                               "lost_samples_ts": rep.get("lost_samples_ts"),
                               "adc_peak": pk, "over_ceil": bool(pk > ADC_CEIL),
                               "floor": float(np.median(np.abs(x) ** 2)),
                               "gain_db": A.gain,
                               "n_coincident_runs": len(R["both"]),
                               "n_runs_lo": len(R["lo"]), "n_runs_hi": len(R["hi"]),
                               "coincident_frac": float(
                                   sum(b - a for a, b in R["both"]) / max(x.size, 1)),
                               "probe_best_db": (float(np.max(probe))
                                                 if probe.size else None),
                               "block_best_db": R.get("block_best_db"),
                               "carrier_ref_db": list(ref_db),
                               "segs_coincident": segs, "segs_independent": ind}
                        if segs:
                            rec["diff_resid_ppb_med"] = float(
                                np.median([s["diff_resid_ppb"] for s in segs]))
                        if cyc % A.raw_every == 0:
                            p = os.path.join(A.rawdir, f"noaa_{cyc:06d}.npy")
                            np.save(p, x)
                            rec["raw"] = os.path.basename(p)
                    except Exception as e:
                        rec = {"kind": "blk", "cyc": cyc, "host_t": t0, "err": repr(e)[:200]}
                    bb = rec.get("block_best_db")
                    if bb:            # high-water only; modulation never pushes a carrier UP
                        for j in (0, 1):
                            if bb[j] > ref_db[j]:
                                ref_db[j] = bb[j]
                    fh.write(json.dumps(rec) + "\n")
                    fh.flush()
                    if cyc % 10 == 0:
                        d = rec.get("diff_resid_ppb_med")
                        print(f"  cyc {cyc:5d}  coinc {rec.get('coincident_frac', 0):.2f}  "
                              f"coinc {rec.get('n_coincident_runs', 0):2d}  "
                              f"diff {('%+.3f ppb' % d) if d is not None else '   n/a   '}  "
                              f"adc {rec.get('adc_peak', float('nan')):.3f}  "
                              f"{free_mb(os.path.dirname(A.out) or '/'):.0f} MB free", flush=True)
                    cyc += 1
                    while time.time() < t_next and time.time() < t_end:
                        time.sleep(min(0.5, max(0.0, t_next - time.time())))
                print(f"done: {cyc} blocks -> {A.out}")
                print("comb bracket AFTER the night:")
                b1 = comb_bracket(A.addr)
                print(f"  {len(b1['lines'])} comb lines, median {b1['median_ppm']} ppm "
                      f"-> {b1['verdict']}")
                fh.write(json.dumps(b1) + "\n")
                fh.flush()
        finally:
            # Leaves no pin state to restore -- this run never arms anything. Closing the
            # device is the whole cleanup, and it matters: a wedged X310 needs a power cycle.
            p1 = pins()
            print(f"pins on exit: {p1}  " + ("unchanged" if p1 == p0 else "*** CHANGED ***"))
            r.close()


if __name__ == "__main__":
    main()
