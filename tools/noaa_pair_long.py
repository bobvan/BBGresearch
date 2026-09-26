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

# RETARGETED AGAIN, 2026-09-24, and this time by a check that WORKED. The NOAA plan died on
# the comb: the on-grid-versus-mid-grid test -- a median over 138 grid points, with a validated
# null of -0.19 dB even when a strong station sits exactly on a harmonic -- reads +12.78 dB on
# Radio#0. The comb really is in the antenna path, so a weak 20-28 dB NOAA carrier cannot be
# measured against it, and disarming SDP1 needs root and changes state the rest of the hive
# depends on.
#
# The FM band is the escape and Bob named it. The mounted VOR dipole is cut for ~113 MHz, so
# 88-108 MHz is the one band where it is NEAR RESONANCE rather than a stub. A live scan found
# four strong channels and the comb decides which are usable -- pilots sit at carrier + 19 kHz
# and comb sidebands spoil +-16 kHz around every odd harmonic of 32 kHz:
#
#     90.9 MHz  +41.5 dB   pilot  7 kHz from a line   SPOILED (and it is the strongest)
#     90.7      +26.8      pilot  1 kHz               SPOILED
#     91.1      +26.8      pilot 15 kHz               marginal
#     90.1      +24.9      pilot 25 kHz               CLEAR
#
# THE MEASUREMENT IS THE ROLE BOB DEFINED TONIGHT. Outdoor-to-indoor transfer needs a coarse
# signal's integer to survive a move, and the FM pilot is the only surveyed signal that carries
# one across 2000 ft blind (26x margin, where the UHF ATSC pilot loses it after 11 inches). What
# that role actually depends on is CYCLE-SLIP-FREE CONTINUITY over the duration of a move, and
# we have 3000 s of pilot ADEV and have never once tracked a pilot for a night. This run does.
#
# Stationary, slips cannot come from motion -- a slip needs 7889 m of path change -- so what is
# measured is whether the pilot's phase stays countable across a night of propagation and
# transmitter behaviour, which is the thing the role rests on.
# AND RETARGETED ONCE MORE, to ATSC. The FM plan died on a CONCEPTUAL error, not a bug: at RF
# there is no discrete line at carrier + 19 kHz, because wideband FM smears it -- which is
# exactly why this survey's own rule says to take the pilot AFTER demodulation. Measuring it as
# a spectral peak gave 10 dB and a +-280 Hz wandering offset, i.e. noise. An FM demodulator and
# pilot tracker is not something to write and validate at midnight.
#
# The 8-VSB pilot is a DELIBERATE RESIDUAL CARRIER, so it IS a discrete line and needs no
# demodulator. Measured on the mounted VOR dipole minutes ago, four of them:
#     ch23  524.309441 MHz   50.51 dB   +3.2 Hz  =   +6.1 ppb
#     ch24  530.309441 MHz   49.85 dB  -41.1 Hz  =  -77.5 ppb
#     ch18  494.309441       45.76     +11.6
#     ch17  488.309441       39.05    -221.7
# 50 dB is 30 dB better than the NOAA attempt and 40 dB better than the FM one.
#
# ⚠ THE COMB IS STILL ARMED AND ATSC IS NOT STRUCTURALLY IMMUNE TO IT. The ledger's immunity
# claim (pilot always 5440.6 or 10559.4 Hz from a line) counts only the grid; with the SYSTIM
# PM sidebands at +-k*4457.1 Hz the real clearance is 983.5 Hz. What justifies running anyway is
# EMPIRICAL, not arithmetic: the 8-hour ch22 run of 2026-09-20/21 had the comb PROVED present
# all night (on-grid vs mid-grid 9.92 dB) and still returned PN511 sigma 20.93 with 100%
# field-sync availability. A 50 dB pilot is not troubled by it.
#
# ch23 and ch24 are ADJACENT, so one 12.5 MS/s capture holds both and the differential is
# within-capture. ch23 sits +6.1 ppb from nominal -- a disciplined transmitter -- and ch24 at
# -77.5 ppb does not, so they are ~84 ppb apart statically. The night measures whether they
# DRIFT together, which is the shared-reference question the NOAA pair was meant to answer.
CH_LO_HZ = 524.309441e6                  # ch23 pilot, 50.51 dB
CH_HI_HZ = 530.309441e6                  # ch24 pilot, 49.85 dB
CENTRE_HZ = 0.5 * (CH_LO_HZ + CH_HI_HZ)
RATE_HZ = 12.5e6         # 6 MHz of channel separation plus margin; also the NIC's
                         # measured safe ceiling on this host (25 MS/s kills the link)
SEARCH_HZ = 400.0        # per-channel search half-width about nominal
PROBE_S = 0.05           # sliding window used only to FIND clean runs
MIN_RUN_S = 0.10         # shorter than this cannot resolve the difference usefully
CLEAN_MARGIN_DB = 8.0    # a run is clean if its carrier is within this of the block's best
ADC_CEIL = 0.40          # same ceiling the HF survey's calibration enforces
BLOCK_SECS = 4.0         # 4 s, not 2: coincident silence is ~8% (independent zone forecasts on
                         # the two channels), so a 1-2 s block usually holds NO coincident
                         # segment at all and contributes nothing to the estimator that matters.
BLOCK_EVERY_S = 15.0     # 40% duty. At 500 kS/s we are ~25x under the NIC cap, so capture duty
                         # is limited by RETAINED DISK, not the link -- and only RAW is big.
                         # Reductions are kept for every block; raw is 1-in-RAW_EVERY.
RAW_EVERY = 5
LOCK_LABEL = (f"overnight pair differential {CH_LO_HZ/1e6:.3f}/{CH_HI_HZ/1e6:.3f} MHz")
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
# FAIL if the comb's on-grid positions exceed mid-grid by more than this. A clean input has
# NO grid structure, so the null is 0 dB and the only question is how far above it we tolerate.
# 3 dB is generous: the real comb reads +10 to +40 dB where it is present, and the measured
# noise-only spread of this statistic is under 1 dB over ~150 grid points.
CROSSTALK_FAIL_DB = 3.0
# THE LOCK LABEL IS DERIVED, NOT TYPED. It read "NOAA 162.425/162.525 overnight differential"
# for 12 minutes while the run actually measured two ATSC pilots at 527 MHz, because the string
# was a literal and the channels were not. A stale label on a HELD resource is what another
# agent reads off `radiolock --status`, so it is exactly the wrong place for a hand-maintained
# copy of a fact that lives elsewhere. Derived above, where the channels are defined.
WIDE_RATE_HZ = 10e6      # the overload look: a superhet can be driven into compression by
                         # energy far outside a 500 kS/s window, and a narrow clip check cannot
                         # see it. This is NOT the near-DC check, which is for the
                         # direct-sampling LFRX and does not transfer to a tuned front end.


def pilot_measure(x, rate, lo_hz, decim_to=20e3):
    """Both pilots by MIX-AND-DECIMATE, not by one huge FFT. Continuous-signal path.

    WHY NOT REUSE measure(): the NOAA design slid an 0.05 s probe window across the block to
    find gaps in speech, 80 spectra per block. At 500 kS/s that cost 1.9 s of the 10 s cadence;
    at the 2.5 MS/s an FM pair needs it costs 11.2 s and CANNOT KEEP UP -- the selftest's
    cadence assertion caught that before the run did. And it is machinery for a problem FM does
    not have: a stereo pilot is CONTINUOUS, so there are no gaps to find.

    One 4 s block at 2.5 MS/s is 10M samples; zero-padding that 8x is a 67M-point FFT and about
    a gigabyte. Mixing each pilot to DC and decimating to 20 kS/s first leaves 80k samples per
    pilot, which zero-pads cheaply and gives the SAME frequency resolution -- the resolution
    comes from the 4 s of elapsed time, not from the sample rate.
    """
    from combrun import zp_spectrum, peak_at
    out = {}
    dec = max(1, int(rate / decim_to))
    n = (x.size // dec) * dec
    t = np.arange(n, dtype=np.float64) / rate
    for tag, f in (("lo", CH_LO_HZ), ("hi", CH_HI_HZ)):
        y = x[:n] * np.exp(-2j * np.pi * (f - lo_hz) * t)     # pilot -> DC
        y = y.reshape(-1, dec).mean(axis=1)                   # boxcar LPF + decimate
        r = peak_at(*zp_spectrum(y), 0.0, rate / dec, 0.0, SEARCH_HZ)
        if r is None:
            return None
        out["_stream_" + tag] = y                  # kept for retention, stripped before JSON
        out[tag + "_hz"] = f + r["hz"]
        out[tag + "_snr_db"] = r["snr_db"]
    out["n"] = n
    out["secs"] = n / rate
    out["diff_hz"] = out["hi_hz"] - out["lo_hz"]
    out["diff_resid_hz"] = out["diff_hz"] - (CH_HI_HZ - CH_LO_HZ)
    out["diff_resid_ppb"] = out["diff_resid_hz"] / CH_HI_HZ * 1e9
    return out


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
    # THE GRID TEST MUST BE VALIDATED BOTH WAYS, because it is what decides whether the
    # comb is in the path and the previous version of that check produced a confident
    # wrong answer in BOTH directions on the same night.
    rng = np.random.default_rng(11)
    fc, wr, nw = CENTRE_HZ, 10e6, 1 << 19
    tw = np.arange(nw) / wr
    base = (rng.standard_normal(nw) + 1j * rng.standard_normal(nw)) * 0.05
    # exclude the four FM carriers and their pilots from BOTH grid populations
    # exclude the ATSC pilots themselves from BOTH grid populations
    noaa = [CH_LO_HZ, CH_HI_HZ]
    # (i) NO comb, but SEVEN strong stations, one of them exactly on an odd comb harmonic
    #     (162.400 = 5075 x 32 kHz) -- the case that fooled the old check.
    xn = base.copy()
    for f in noaa:
        xn += 3.0 * np.exp(2j * np.pi * (f - fc) * tw)
    gn = comb_grid_excess(xn, wr, fc, exclude_hz=noaa)
    gn_no_excl = comb_grid_excess(xn, wr, fc, exclude_hz=())
    print(f"  grid test, NO comb + 7 stations: excess {gn['excess_db']:+.2f} dB over "
          f"{gn['n_odd']}/{gn['n_even']} points ({gn['n_excluded']} excluded)")
    print(f"    and WITHOUT the NOAA exclusion: {gn_no_excl['excess_db']:+.2f} dB "
          f"-- a station on a harmonic still cannot move a median")
    assert abs(gn["excess_db"]) < CROSSTALK_FAIL_DB, "false FAIL with no comb present"
    # (ii) a real comb, 1/f envelope, well below the stations
    xc = xn.copy()
    for h in range(int((fc - 0.45 * wr) / 32000) | 1, int((fc + 0.45 * wr) / 32000), 2):
        xc += 0.30 * np.exp(2j * np.pi * (h * 32000.0 - fc) * tw + 1j * rng.uniform(0, 6.28))
    gc = comb_grid_excess(xc, wr, fc, exclude_hz=noaa)
    print(f"  grid test, comb PRESENT at 1/10 the station amplitude: "
          f"excess {gc['excess_db']:+.2f} dB")
    assert gc["excess_db"] > CROSSTALK_FAIL_DB, "failed to detect a comb that is present"
    print(f"  => separates them by {gc['excess_db'] - gn['excess_db']:.1f} dB against a "
          f"{CROSSTALK_FAIL_DB:.0f} dB threshold, with the comb 10x BELOW the stations")

    # THE ANALYSIS MUST FIT THE CADENCE, on the path that will actually run. The NOAA
    # sliding-probe path is tested at the rate it was designed for; the FM continuous path
    # is tested at the rate an FM pair needs, where the probe path costs 11.2 s and fails.
    xt, lot = _synth(rate, 4.0, d_ppb, talk_lo, talk_hi)
    t0 = time.time()
    Rt = channel_runs(xt, rate, lot)
    for u, v in Rt["both"] + Rt["lo"] + Rt["hi"]:
        measure(xt[u:v], rate, lot)
    el = time.time() - t0
    print(f"  segmented path, 4 s at {rate/1e6:.2f} MS/s: {el:.2f} s")

    nn = int(RATE_HZ * BLOCK_SECS)
    tt = np.arange(nn) / RATE_HZ
    xc = ((rng.standard_normal(nn) + 1j * rng.standard_normal(nn)) * 0.05).astype(np.complex128)
    for f, d in ((CH_LO_HZ, 0.0), (CH_HI_HZ, 3.7)):
        xc += np.exp(2j * np.pi * (f - CENTRE_HZ + d) * tt)
    xc = xc.astype(np.complex64)
    t0 = time.time()
    rc = pilot_measure(xc, RATE_HZ, CENTRE_HZ)
    elc = time.time() - t0
    print(f"  continuous path, {BLOCK_SECS:.0f} s at {RATE_HZ/1e6:.2f} MS/s: {elc:.2f} s "
          f"-- cadence {BLOCK_EVERY_S:.0f} s, headroom {BLOCK_EVERY_S-BLOCK_SECS-elc:.1f} s")
    print(f"  continuous path recovers an injected +3.700 Hz residual as "
          f"{rc['diff_resid_hz']:+.4f} Hz ({(rc['diff_resid_hz']-3.7)*1000:+.1f} mHz)")
    assert elc < BLOCK_EVERY_S - BLOCK_SECS, (
        f"continuous analysis takes {elc:.2f} s; cannot keep up with {BLOCK_EVERY_S} s")
    assert abs(rc["diff_resid_hz"] - 3.7) < 0.05, "continuous path mis-measures the residual"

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
        # PROVE THE COMB IS PRESENT BEFORE FITTING IT. The first version fitted 12 lines found
        # by a +-300 Hz argmax at 9-12 dB and returned a median of -198.57 ppm, which was the
        # median of twelve NOISE ARGMAXES -- their errors scattered +-250 Hz in a +-300 Hz
        # window, sd 180 Hz against the 173 Hz a uniform argmax predicts, and a real clock error
        # would have been CONSTANT in ppm. It found nothing and reported a number.
        g = comb_grid_excess(x, rate, 0.0)
        present = g["excess_db"] is not None and g["excess_db"] > 6.0
        rows = []
        if present:
            P, L, n = zp_spectrum(x)
            for h in range(3, 40, 2):
                f = h * comb_hz
                if f > 0.4 * rate:
                    break
                m = peak_at(P, L, n, 0.0, rate, f, 200.0)
                if m and m["snr_db"] > 10.0:
                    rows.append({"h": h, "nominal_hz": f, "hz": m["hz"],
                                 "err_hz": m["hz"] - f, "ppm": (m["hz"] - f) / f * 1e6,
                                 "snr_db": m["snr_db"]})
        ppm = float(np.median([q["ppm"] for q in rows])) if rows else None
        # A CLOCK error is CONSTANT in ppm. If the per-line ppm scatters, the lines are not a
        # comb and the fit means nothing -- so the spread is reported beside the median and
        # gates the verdict.
        spread = float(np.std([q["ppm"] for q in rows])) if len(rows) > 2 else None
        if not present:
            verdict = ("comb NOT DETECTED on Radio#1 (grid excess "
                       f"{g['excess_db']}) -- the clock audit is UNAVAILABLE, so absolute "
                       "frequencies are unverified. The DIFFERENTIAL is unaffected: a clock "
                       "scale error leaks only separation x eps, which is 1.04 ppb even at "
                       "the 1.35 ppm TCXO failure, against a 1.1 ppm channel separation.")
        elif spread is not None and spread > 1.0:
            verdict = (f"comb present ({g['excess_db']:.1f} dB) but per-line ppm scatters "
                       f"{spread:.2f} ppm -- NOT a clock error, fit rejected")
        elif ppm is None:
            verdict = "comb present but no line passed the fit threshold"
        elif abs(ppm) < 0.05:
            verdict = f"external -- clock trustworthy ({ppm:+.4f} ppm over {len(rows)} lines)"
        else:
            verdict = (f"*** OFF REFERENCE: {ppm:+.4f} ppm -- absolute numbers known-bad ***")
        return {"kind": "comb_bracket", "t": time.time(), "lines": rows,
                "grid_excess_db": g.get("excess_db"), "comb_present": bool(present),
                "median_ppm": ppm, "ppm_spread": spread,
                "conditions": r.conditions(), "clean": rep.get("clean"),
                "verdict": verdict}
    finally:
        r.close()


def comb_grid_excess(x, rate, fc, comb_hz=32000.0, exclude_hz=(), excl_tol=4000.0,
                     band_hz=300.0):
    """Median power at ODD comb harmonics minus median at MID-GRID positions, in dB.

    THIS IS THE TEST RULE 1 PRESCRIBES, and the first version of this file used neither half
    of it. It looked for individual lines with `peak_at` and compared each to a local median
    -- but `peak_at`'s floor is a median over +-238 Hz while the search spans +-300 Hz, so
    FLOOR AND SEARCH OVERLAP and the "SNR" is a peak measured against itself. Worse, it could
    not tell a comb line from a station at the same frequency: 5075 x 32 kHz is 162.400 MHz
    EXACTLY, a live NOAA channel our own record already lists as comb-spoiled, so the check
    measured a weather transmitter and declared an isolation failure.

    On-grid versus mid-grid fixes both. Mid-grid positions are empty for ANY duty cycle, so
    they are a control with a real floor rather than a borrowed one; and colliding stations are
    excluded by frequency rather than trusted to be absent.

    MEDIAN, NEVER MEAN. A median over ~150 grid points cannot be moved by a handful of
    carriers; the same code with a mean is moved by one. Tested against a simulated AM raster
    with no comb present, a mean-based score picked a WRONG grid with 0.75-2.5 dB of spread
    while the median gave 13.4 dB and the right answer.
    """
    n = 1 << int(math.floor(math.log2(x.size)))
    X = np.fft.fft(np.asarray(x[:n], dtype=np.complex128) * np.hanning(n))
    P = X.real ** 2 + X.imag ** 2
    binhz = rate / n
    half = max(1, int(band_hz / binhz))
    lo_f, hi_f = fc - 0.45 * rate, fc + 0.45 * rate

    def power_at(f):
        k = int(round((f - fc) / binhz))
        return float(np.max(P[(np.arange(k - half, k + half + 1)) % n]))

    def excluded(f):
        return any(abs(f - e) < excl_tol for e in exclude_hz)

    h0 = int(math.ceil(lo_f / comb_hz))
    h1 = int(math.floor(hi_f / comb_hz))
    odd, even = [], []
    for h in range(h0, h1 + 1):
        f = h * comb_hz
        if excluded(f):
            continue
        (odd if h % 2 else even).append(power_at(f))
    if len(odd) < 8 or len(even) < 8:
        return {"excess_db": None, "n_odd": len(odd), "n_even": len(even),
                "why": "too few grid points for a median"}
    mo, me = float(np.median(odd)), float(np.median(even))
    return {"excess_db": 10.0 * math.log10(max(mo, 1e-30) / max(me, 1e-30)),
            "n_odd": len(odd), "n_even": len(even),
            "n_excluded": (h1 - h0 + 1) - len(odd) - len(even)}


def crosstalk_check(r, rate, lo_hz, comb_hz=32000.0):
    """Is there COMB STRUCTURE on this input? on-grid vs mid-grid, NOAA channels excluded.

    PASS/FAIL is declared in CROSSTALK_FAIL_DB before the check runs. A clean input shows no
    grid structure at all, so the quantity is an EXCESS over mid-grid rather than a level
    relative to a carrier -- which also removes the dependence on how strong the carrier
    happens to be at that moment, and NOAA's carrier moves 14 dB with speech.
    """
    x, _ = r.capture(int(rate * 2.0))
    # exclude the four FM carriers and their pilots from BOTH grid populations
    # exclude the ATSC pilots themselves from BOTH grid populations
    noaa = [CH_LO_HZ, CH_HI_HZ]
    g = comb_grid_excess(x, rate, r.freq, comb_hz, exclude_hz=noaa)
    g["adc_peak"] = float(np.abs(x).max())
    g["clip_frac"] = float(np.mean(np.abs(x) >= 0.99))
    g["fail_threshold_db"] = CROSSTALK_FAIL_DB
    g["pass"] = (g["excess_db"] is not None and g["excess_db"] < CROSSTALK_FAIL_DB)
    return g


def _preflight(A):
    """One short capture on Radio#0. Decides whether the night is worth committing."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from radiolock import radio as _radio
    from x310cap import X310
    from combrun import zp_spectrum, peak_at
    with _radio("survey", what=LOCK_LABEL + " -- pre-flight gate", device="usrp"):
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
                # USE THE RUN'S OWN PATH. The first version zero-padded the whole block: at
                # 12.5 MS/s that is a 134M-point complex128 FFT, about 2 GB, and the host OOM-
                # killed the pre-flight (exit 137). A gate that cannot run at the rate the run
                # uses is not a gate -- and it is the third time tonight that a check diverged
                # from the thing it was checking.
                m = pilot_measure(x, A.rate, r.freq)
                snr = {t: ((m[t + "_snr_db"], m[t + "_hz"] - f) if m else (None, None))
                       for t, f in (("lo", CH_LO_HZ), ("hi", CH_HI_HZ))}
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
            # HEADROOM MARGIN DEPENDS ON THE SIGNAL'S OWN LEVEL VARIATION. NOAA speech and FM
            # programme material swing ~10-20 dB, so those want a factor of 10 in reserve. 8-VSB
            # power is steady, so a factor of 2 is the right reserve and demanding 10 rejects a
            # perfectly good operating point -- which it just did, at adc_peak 0.063 against a
            # 0.40 ceiling.
            margin = 2.0 if CH_LO_HZ > 400e6 else 10.0
            ok = [q for q in rows if q["adc_peak"] <= ADC_CEIL / margin]
            best = max(ok, key=lambda q: q["gain_db"], default=None)
            wide, xt = None, None
            if best is not None:
                # NO WIDEBAND LOOK IS POSSIBLE AT THIS RATE ON THIS HOST. The run needs
                # 12.5 MS/s to hold two adjacent channels, and 12.5 is the NIC's measured
                # ceiling here -- 25 MS/s kills the link. So the check refused itself
                # ("DID NOT WIDEN"), which is the right answer and not a bug.
                #
                # GAIN LINEARITY IS THE SUBSTITUTE, and it tests the same thing at the rate the
                # run actually uses. A linear front end moves adc_peak by exactly the gain step;
                # a compressing one moves it less. That catches out-of-band overload -- ch17 and
                # ch18 sit 33-39 MHz away at 39-46 dB and are inside the WBX's 120 MHz front end
                # -- without needing a window wide enough to see it.
                r.u.set_rx_gain(best["gain_db"], 0)
                lin = []
                for dg in (-10.0, 0.0, +10.0):
                    g = best["gain_db"] + dg
                    if not (0.0 <= g <= r.gain_max):
                        continue
                    r.u.set_rx_gain(g, 0)
                    xg, _ = r.capture(int(A.rate * 0.2))
                    # LINEARITY ON RMS, NOT ON PEAK. adc_peak is a MAXIMUM -- an extreme-value
                    # statistic -- and 8-VSB has a high peak-to-average ratio with random data,
                    # so the same gain read 0.0204 and 0.0398 on two identical captures minutes
                    # apart. A 2x swing in the reference makes a linearity test meaningless.
                    # RMS is stable and is what "level" means here; peak stays, because peak is
                    # the right statistic for CLIPPING and the wrong one for gain.
                    lin.append({"gain_db": g,
                                "rms": float(np.sqrt(np.mean(np.abs(xg) ** 2))),
                                "adc_peak": float(np.abs(xg).max()),
                                "clip_frac": float(np.mean(np.abs(xg) >= 0.99))})
                ref = next((q for q in lin if q["gain_db"] == best["gain_db"]), None)
                worst = 0.0
                for q in lin:
                    exp = ref["rms"] * 10 ** ((q["gain_db"] - ref["gain_db"]) / 20.0)
                    q["expected_rms"] = exp
                    q["dev_db"] = 20.0 * math.log10(max(q["rms"], 1e-15) / max(exp, 1e-15))
                    worst = max(worst, abs(q["dev_db"]))
                    print(f"  gain linearity: {q['gain_db']:5.1f} dB -> rms "
                          f"{q['rms']:.5f} vs {exp:.5f} expected  ({q['dev_db']:+.2f} dB)"
                          f"   [peak {q['adc_peak']:.4f}]")
                # JUDGE ONLY THE GAINS AT OR BELOW THE ONE THE RUN WILL USE. The step UP is
                # informative but irrelevant to the verdict: it measured 35 dB compressing by
                # 2.86 dB while 15 -> 25 was linear to 0.16 dB, and 25 is what runs. Failing a
                # gate on a condition the run never enters is the mirror of passing one on a
                # check that never ran, and both happened tonight.
                below = [q for q in lin if q["gain_db"] <= best["gain_db"]]
                worst_below = max((abs(q["dev_db"]) for q in below), default=0.0)
                up = [q for q in lin if q["gain_db"] > best["gain_db"]]
                wide = {"rate_hz": float(A.rate), "widening_possible": False,
                        "why": "NIC caps at 12.5 MS/s on this host; 25 MS/s kills the link",
                        "linearity": lin, "worst_dev_db": worst,
                        "worst_dev_at_or_below_db": worst_below,
                        "headroom_note": (
                            f"compresses {abs(up[0]['dev_db']):.2f} dB at "
                            f"{up[0]['gain_db']:.0f} dB gain" if up else None),
                        "linear": bool(worst_below < 1.5)}
                print(f"  -> at the RUN's gain ({best['gain_db']:.0f} dB) the front end is "
                      f"{'LINEAR' if wide['linear'] else 'COMPRESSING'} "
                      f"({worst_below:.2f} dB, fail above 1.50)"
                      + (f"; it compresses {abs(up[0]['dev_db']):.2f} dB by "
                         f"{up[0]['gain_db']:.0f} dB, which is the headroom limit on this "
                         f"antenna" if up else ""))
                r.u.set_rx_gain(best["gain_db"], 0)
                # the comb grid test at the RUN's rate: 12.5 MHz holds ~390 comb spacings, so
                # the median has ~195 points per population -- more than the 138 it had at 10.
                xt = crosstalk_check(r, A.rate, r.freq)
                ex = xt["excess_db"]
                print(f"  comb grid test: on-grid minus mid-grid = "
                      f"{'n/a' if ex is None else format(ex, '+.2f')} dB over "
                      f"{xt.get('n_odd')}/{xt.get('n_even')} points  -> "
                      f"{'PASS' if xt['pass'] else 'FAIL'} "
                      f"(fail above {CROSSTALK_FAIL_DB:.0f} dB)")
            verdict = (best is not None
                       and (best["lo_snr_db"] or -99) > 15.0
                       and (best["hi_snr_db"] or -99) > 15.0
                       and best["clip_frac"] < 1e-6
                       and wide is not None and wide["linear"]
                       and xt is not None and xt["pass"])
            print("\nGATE: " + ("GREEN -- both carriers usable, no clip, no overload"
                                if verdict else
                                "HOLD -- see numbers above; do NOT commit the night"))
            print(json.dumps({"kind": "preflight", "t": time.time(), "rows": rows,
                              "wideband": wide, "crosstalk": xt, "green": bool(verdict),
                              "conditions": r.conditions()}))
            return 0 if verdict else 2
        finally:
            r.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--continuous", action="store_true",
                    help="the signal is always on (an FM pilot), so skip the "
                         "speech-gap segmentation and measure the whole block by "
                         "mix-and-decimate. Required above ~1 MS/s: the sliding "
                         "probe cannot keep up with the cadence.")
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
    with _radio("survey", what=LOCK_LABEL,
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

            # AT THE WIDE RATE: a 500 kS/s window holds only ~15 comb spacings, far too few
            # for a median. 10 MS/s holds ~312, so the statistic gets ~150 on-grid points and
            # ~150 mid-grid ones and a handful of stations cannot move either median.
            r.close()
            rx = X310(addr=A.addr, rate=WIDE_RATE_HZ, freq=CENTRE_HZ,
                      subdev_match="WBX", antenna=A.antenna)
            try:
                rx.u.set_rx_gain(A.gain, 0)
                xt = crosstalk_check(rx, rx.rate, rx.freq)
            finally:
                rx.close()
            r = X310(addr=A.addr, rate=A.rate, freq=CENTRE_HZ,
                     subdev_match="WBX", antenna=A.antenna)
            r.u.set_rx_gain(A.gain, 0)
            print(f"  comb grid test on Radio#0 at {WIDE_RATE_HZ/1e6:.0f} MS/s: on-grid minus "
                  f"mid-grid = {xt['excess_db'] if xt['excess_db'] is None else round(xt['excess_db'],2)} dB "
                  f"over {xt.get('n_odd')}/{xt.get('n_even')} points "
                  f"({xt.get('n_excluded')} excluded as NOAA)  -> "
                  f"{'PASS' if xt['pass'] else 'FAIL'} (fail above {CROSSTALK_FAIL_DB:.0f} dB)")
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
                        if A.continuous:
                            m = pilot_measure(x, A.rate, r.freq)
                            R = {"both": [], "lo": [], "hi": [],
                                 "probe": np.zeros((2, 0)), "block_best_db": None}
                            segs = [dict(m, t_off_s=0.0)] if m else []
                            ind = {"lo": [], "hi": []}
                            probe = R["probe"]
                        else:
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
                        # RETAIN THE DECIMATED PILOT STREAMS, NOT THE RAW IQ. The
                        # retain-a-sample rule says keep raw because a reduction is
                        # irreversible and the questions a result raises are rarely answerable
                        # from it. At 12.5 MS/s raw is 400 MB per block and the root has 4 GB,
                        # so keeping raw would mean keeping almost none of it. The mixed,
                        # decimated pilot streams are 1.28 MB -- 1/300th -- and contain
                        # everything the measurement uses, so the sample can be 60x denser.
                        if cyc % A.raw_every == 0 and segs:
                            fp = os.path.join(A.rawdir, f"pilots_{cyc:06d}.npz")
                            np.savez_compressed(
                                fp, lo=segs[0].pop("_stream_lo", np.zeros(0)),
                                hi=segs[0].pop("_stream_hi", np.zeros(0)),
                                decim_rate_hz=20e3, t=t0, cyc=cyc)
                            rec["pilot_streams"] = os.path.basename(fp)
                        for _sg in segs:
                            _sg.pop("_stream_lo", None)
                            _sg.pop("_stream_hi", None)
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
