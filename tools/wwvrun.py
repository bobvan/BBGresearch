#!/usr/bin/env python3
r"""Overnight comb-calibrated measurement of WWV against its caesium reference.

WHAT THIS DOES AND DOES NOT DEMONSTRATE -- read before quoting a number.
On the X310 the receiver clock is ALREADY GNSS-disciplined, so the uncorrected
error is already at the ppb level and there is essentially nothing for the comb to
remove.  MEASURED 2026-09-18: uncorrected -5.36, +0.81, -1.52 ppb at 10, 15 and
20 MHz.  So this run measures the **floor of the method** -- how closely a
comb-calibrated chain agrees with caesium when the receiver is good -- and it does
NOT reproduce the abstract's +3.6 ppm -> +0.12 ppb demonstration, which needed a
receiver with a real error.  That demonstration needs the dongle, and an antenna
with some gain at 10 MHz.

WHY THIS INSTRUMENT.  The external-truth figure in the PTTI abstract (+0.12 ppb
against +3.6 ppm uncorrected) was taken on an RTL-SDR.  The X310's BasicRX is a
strictly better instrument for it and was not available then:

  * **LO-free** -- no mixer, no synthesiser, so the intercept cannot hide a
    tuning error and the two-parameter fit degenerates to slope alone.
  * **GNSS-disciplined clock**, asserted per block, not assumed.
  * **Hardware timestamps**, so loss is detected exactly rather than inferred.
  * **k = 0 below 62.5 MHz**, so the comb's own sideband artefact
    (`comb-phase-modulation-4400hz`) is identically absent at every WWV
    frequency.  This is the band where absolute comb-referenced numbers are safe,
    and the only band where they are.

WHAT IT MEASURES.  Per block: fit the comb to get the sample-clock ratio, measure
the WWV carrier, and report the carrier corrected by that ratio against its
nominal.  WWV is caesium-referenced and owes nothing to this laboratory, so the
residual is an end-to-end error of the whole chain.

NIGHT PROPAGATION is why this runs unattended, and why NO FREQUENCY IS EVER
DROPPED.  Which bands are open changes completely across a night: 2.5 and 5 MHz
open after midnight as D-layer absorption goes, while 20 MHz fades as the MUF
falls.  Judging a frequency on early-evening reception and removing it is how you
miss the hours it was there for -- the per-block gates cost nothing on a dead
band, and a frequency that is not being scanned cannot come back.

The antenna is a TV antenna with no HF resonance, so poor reception bounds what
the technique does on an unsuitable antenna rather than characterising the
frequency.  A better HF antenna is expected before submission.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combrun import zp_spectrum, peak_at
from rspclock import analyse
from radiolock import radio
from x310cap import X310

MIN_CARRIER_SNR_DB = 25.0    # below this the argmax is noise, not the carrier

# A SECOND gate, because SNR alone is not enough.  MEASURED 2026-09-18: a 15 MHz
# block scraped past at 25.2 dB and returned +6114 ppb -- 6.1 ppm, which a
# caesium-referenced transmitter cannot be.  On a GNSS-disciplined receiver the
# UNCORRECTED error cannot plausibly exceed ~1 ppm either, so anything beyond
# that is a wrong peak and not a measurement.  RAISE THIS for a free-running
# receiver, where a genuine ppm-scale clock error is exactly what we are there
# to measure.
MAX_PLAUSIBLE_PPM = 1.0

# A THIRD gate, and the one this tool shipped without.  A negative discriminant
# means the grid landed on the MIDPOINTS between comb lines, so the "clock ratio"
# derived from it is a fit to empty spectrum.  MEASURED overnight 2026-09-18:
# 100% of 10 MHz blocks came back at -21 to -29 dB and every clock ratio from
# them was meaningless, while 50% of 20 MHz blocks were below 6 dB and diluted
# the result 2:1.  Gating on it turned "the correction makes things worse" into
# "the correction improves the median 48-fold".  It costs blocks and buys truth.
# GATE ON THE FIT RESIDUAL, NOT PRIMARILY ON THE DISCRIMINANT.
# MEASURED overnight 2026-09-18/19 on 1020 usable blocks, separating the broken
# 10 MHz population from the sound 15/20 MHz one:
#     residual      broken p10 0.0044 Hz   vs   sound p90 0.0006 Hz   -- 7x gap
#     discriminant  broken p90 -22.3 dB    vs   sound p10   +5.1 dB   -- sign only
# Both separate cleanly, but the residual separates by a factor and the
# discriminant only by a sign -- and a 6 dB discriminant gate ALSO rejected half
# the 20 MHz blocks, whose comb is weak (1/f envelope) but whose fits were sound
# at 0.0004 Hz.  That threw away 274 good blocks on the one frequency with a
# 74 dB carrier.
MAX_FIT_RESID_HZ = 0.002

# The residual is computed AFTER robust trimming, so in principle a fit could
# make it small by discarding evidence.  CHECKED on the same data and it did not
# happen -- broken fits used a median of 20 lines against 21 for sound ones -- but
# the mechanism is real, so the residual is paired with a floor on lines kept.
MIN_LINES_USED = 12

# Kept as a cheap secondary, at a threshold low enough not to reject a weak but
# sound comb.  A midpoint lock is strongly NEGATIVE (-22 dB and below), so this
# catches it without touching the 5-6 dB fits the old 6 dB gate was discarding.
MIN_DISCRIMINANT_DB = 0.0

# TUNE TO A COMB LINE, NEVER TO THE CARRIER.
# `fit_grid` references the grid phase to BAND CENTRE.  When the centre sits
# exactly HALF a comb spacing from a line the phase is degenerate and the fit
# locks onto the MIDPOINTS -- a negative discriminant and a clock ratio fitted to
# empty spectrum.  MEASURED 2026-09-19, and it follows the fractional offset and
# not the frequency:
#     10.0000 MHz (0.500 of a spacing)  discriminant -24.4 dB, 0 lines   FAILS
#     10.0040 MHz (0.625)                            +23.4 dB, 63 lines
#     10.0160 MHz (0.000)                            +21.7 dB, 63 lines
#     20.0000 MHz (0.000)                             +5.6 dB, 63 lines
#     20.0160 MHz (0.500)                             +0.5 dB, 0 lines   FAILS
# WWV sits at exactly 312.5 spacings at 10 MHz, so an overnight run tuned to the
# carrier lost every one of its 407 ten-megahertz blocks to this.
# Tuning to the nearest comb LINE costs nothing -- the carrier is at most half a
# spacing away and stays well inside the passband.
def tune_for(carrier_hz, comb_hz):
    return round(float(carrier_hz) / float(comb_hz)) * float(comb_hz)

WWV = {2.5e6: "WWV 2.5 MHz", 5e6: "WWV 5 MHz", 10e6: "WWV 10 MHz",
       15e6: "WWV 15 MHz", 20e6: "WWV 20 MHz"}


# Keep the ADC inside its linear region.  Compression suppresses a weak comb line
# relative to a strong carrier, which is exactly the quantity the clock ratio depends
# on, so the FAILURE MODE is generic to every receiver.
#
# THE THRESHOLD IS NOT.  0.4 is established for the RSPduo only
# (`rspduo-compression-and-bands`) and is used here as a CONSERVATIVE DEFAULT for
# everything else, not as a measured limit.  Establishing each receiver's own linear
# envelope is step one of the characterisation programme; until a unit has one, this
# gate is a guard rather than a specification.  Corrected 2026-09-23 -- the earlier
# comment said "the failure is generic" in a way that read as though the NUMBER were.
MAX_ADC_PEAK = 0.4


def rtl_ddc_intercept_hz(tune_hz, xtal_hz=None):
    """The RTL2832's DDC truncation offset, computed rather than fitted.

    librtlsdr's `rtlsdr_set_if_freq` programs the NCO into a 22-bit register
    (demod regs 0x19/0x1a/0x1b, 6+8+8 bits) as `if_freq = (f * 2**22) / xtal`
    with INTEGER division, so the DDC lands at a multiple of `xtal / 2**22`
    -- a step of 6.866455 Hz at 28.8 MHz -- and the requested tune is truncated
    down to it.

    VALIDATED 2026-09-23 against the comb fit's own intercept, two tunes, BBG0:
        computed  2.655 Hz @ 9.984 MHz   1.526 Hz @ 10.300 MHz
        fitted    2.604 Hz               1.573 Hz
    Agreement 0.05 Hz at both, from chip arithmetic and an RF fit independently.

    SIGN CONVENTION -- deliberately the comb fit's, not the DDC's.  Returns
    `requested - achieved`, which is POSITIVE when truncation lands the DDC low, and
    is therefore directly comparable to `clock_ratio`'s intercept
    (`LO_rep - LO_act/r`).  The invariant is then a DIFFERENCE near zero:

        intercept_hz - ddc_intercept_hz  ~  0

    MEASURED 2026-09-23, BBG2, 300 blocks, per-block, crystal read from the device:
        10.300 MHz   intercept +1.524 Hz   predicted +1.526   difference -0.002 (sd 0.004)
         9.984 MHz   intercept +2.654 Hz   predicted +2.655   difference -0.001 (sd 0.008)
    **Two mHz, on both tunes, with NO free parameter** -- the register width and the
    crystal alone predict the instrument's own fitted intercept.

    RENAMED from `rtl_ddc_offset_hz`, which returned `achieved - requested` -- the
    opposite sign.  Renamed rather than sign-flipped in place, because a field that
    keeps its name and changes its sign is not comparable across the commit and
    nothing announces it: data carrying `ddc_offset_hz` is unambiguously the old
    convention, data carrying `ddc_intercept_hz` the new.  Same reasoning as the
    ddof=2 change to `fit_resid_hz`.  Sign issue caught by the lead, who predicted
    the old one would be re-derived as a bug in six months.

    Recorded as a CROSS-CHECK, not used in the correction: the fitted intercept
    absorbs this plus anything else fixed in the path, so it is the more general
    term, and on an unknown DDC the prediction would not exist.  A disagreement
    between them says something else is contributing.
    """
    import math
    if not tune_hz or not xtal_hz:
        # No assumed default.  A wrong crystal computes a wrong offset that looks
        # exactly as authoritative as a right one; None says "not known" instead.
        return None
    ex = float(tune_hz) * (2 ** 22) / float(xtal_hz)
    # requested - achieved, i.e. the comb fit's intercept convention
    return float((ex - math.floor(ex)) * float(xtal_hz) / (2 ** 22))


def one(r, carrier_hz, nfft, nsamp, comb_hz, search_hz, max_ppm,
        max_resid=None):
    """Measure the carrier corrected by the comb-derived clock ratio.

    EVERY GATE IS A FLAG, NEVER AN EARLY RETURN.  The measurement is computed
    whenever the ingredients exist and is recorded next to the verdict, so a
    threshold that turns out to be wrong can be revisited in analysis instead of
    destroying the night.

    MEASURED 2026-09-19/20, which is why this was rewritten: 11,273 blocks
    returned ok=0 because MAX_FIT_RESID_HZ = 0.002 -- earned on a
    GNSS-disciplined X310 at 1.2 s blocks -- was applied unchanged to a
    free-running dongle at 0.109 s, where the median residual is 0.137 Hz and
    the best of 3,515 blocks was 0.0267 Hz.  10 MHz had a 53 dB carrier and a
    23.6 dB comb discriminant all night.  The old code returned before computing
    `ppm`, so not one of those blocks could be recovered afterwards at a saner
    threshold.  A gate that deletes its evidence turns a mis-set constant into
    an unrecoverable loss, which also contradicts this project's rule that a
    wrong result is amended and never deleted.
    """
    max_resid = MAX_FIT_RESID_HZ if max_resid is None else max_resid
    x, rep = r.capture(nsamp)
    if x is None:
        return {"ok": False, "why": "capture returned no samples",
                "gates": {"capture": False}, "capture": rep}

    res = analyse(x, r.freq, r.rate, nfft, comb_hz)
    c = res.get("comb") or {}
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    del x
    pk = peak_at(Pz, Lz, nz, r.freq, r.rate, carrier_hz, search_hz)
    del Pz, Lz

    out = {"capture": rep, "capture_clean": bool(rep["clean"]),
           "fit_resid_hz": c.get("fit_resid_hz"),
           "discriminant_db": c.get("discriminant_db"),
           "lines_used": c.get("lines_used"),
           "lo_err_hz": c.get("lo_err_hz"),
           "ppm": c.get("ppm"),
           # ADC HEADROOM, RECORDED ON EVERY BLOCK.
           #
           # `analyse` has always computed these and this function silently dropped
           # them, so not one of ~2300 WWV blocks taken 2026-09-19..22 carries the
           # headroom it was measured at -- which means compression cannot be ruled
           # out retrospectively for ANY of them, including the +280 ppb.
           #
           # MEASURED 2026-09-22 on the RSPduo: a campaign ran at ADC peak 1.04 with
           # 6.33% of samples over 0.4, against our own documented peak < 0.4
           # (`rspduo-compression-and-bands`).  Correcting the gain moved the comb
           # grid 16.47 -> 38.73 dB and the gate pass rate 3% -> 99%, and collapsed a
           # tune asymmetry we had built four mechanisms to explain from 8.5 to
           # 0.75 dB.  The knowledge that would have prevented it was already in
           # memory and nothing evaluated it.
           "adc_peak": res.get("adc_peak"),
           "clip_frac": res.get("clip_frac")}
    if not c:
        out["comb_why"] = res.get("why", "no comb fit")
    if pk is not None:
        out["carrier_apparent_hz"] = pk["hz"]
        out["carrier_snr_db"] = pk["snr_db"]
        out["off_ppm"] = (pk["hz"] / carrier_hz - 1) * 1e6

    # THE MEASUREMENT -- computed whenever both halves exist, gates notwithstanding.
    ppm = c.get("ppm")
    if pk is not None and ppm is not None:
        rr = 1.0 + (ppm * 1e-6)
        # CORRECT BY SLOPE **AND** INTERCEPT.  The model in clock_ratio's docstring is
        #     reported = intercept + true/r
        # so the inversion is  true = (reported - intercept) * r.  This function used
        # `pk["hz"] * rr` -- slope only -- which leaves the intercept in the answer.
        #
        # MEASURED 2026-09-23, BBG0, 601 blocks, two tunes interleaved:
        #     slope only        +274 and +172 ppb   -> 102 ppb of pure TUNE DEPENDENCE
        #     slope + intercept  +13.4 and +14.3     -> spread 0.92 ppb
        # So ~260 ppb of what this tool reported as clock error was the intercept, and
        # the tune dependence was almost all of it.  The +280 ppb "systematic" that
        # survived two dongles, two legs and 30 dB of comb level survived because the
        # TUNE never changed either.
        #
        # The old value is kept as `err_corrected_slope_only_ppb` so every number this
        # tool produced before today stays reproducible and the change is auditable.
        # THE FULL TWO-PARAMETER MODEL, recorded as a SECOND column.
        #
        # `combrun.py:253` gives the model:  f_app = [LO_rep - LO_act/r] + (COMB/r)*n
        # so for any true F,  f_app = LO_rep + (F - LO_act)/r,  and with
        # LO_act = fc - lo_err (combrun.py:258) the inversion is
        #     F = (fc - lo_err) + (f_app - fc)*r        [the lead's form]
        #       = (f_app - intercept)*r  to first order, intercept = lo_err + fc*(r-1)
        # which is the 2026-09-11 doc's  f_true = A + B*f_baseband  exactly.
        #
        # THIS FUNCTION USES SCALE ONLY (`apparent * rr`) -- the model the 09-11 work
        # rejected by name after measuring its 3.7 Hz residual.  Consequence, measured
        # 2026-09-23 on two units at two tunes each:
        #
        #     arm            scale only     full model
        #     BBG0 10.300      +171.6 ppb     +15.3 ppb
        #     BBG0  9.984      +273.7         +14.0
        #     BBG2 10.300      +169.1         +16.8
        #     BBG2  9.984      +281.9         +16.2
        #
        # Tune-independent to ~1 ppb per unit, unit-independent to ~2 ppb across a 25x
        # clock difference.  The whole "+280 ppb systematic" was a half-applied model.
        #
        # AND THE INTERCEPT IS THE 22-BIT DDC TRUNCATION, not merely correlated with it:
        #     BBG2  intercept - ddc_intercept = -0.001 and +0.002 Hz   (2.8 mHz apart)
        #     BBG0                            -0.044 and -0.108      (64 mHz apart)
        # Both near ZERO.  So `intercept_hz - ddc_intercept_hz ~ 0` is the check, and it
        # passes on two units at two tunes.
        #
        # STILL A SECOND COLUMN, DELIBERATELY.  The above is computed from run-summary
        # medians; the per-block `intercept_hz` this commit records did not exist when
        # those runs were taken.  `err_corrected_ppb` keeps its historical scale-only
        # definition until a run confirms it per block, so that the +280 -> +15 change
        # is visible in the record as a METHOD change and never as a silent revision.
        # Requested in that form by the lead, and it is the right form.
        icept = c.get("intercept_hz")
        slope_only = pk["hz"] * rr
        with_icept = (pk["hz"] - icept) * rr if icept is not None else None
        corrected = slope_only
        out.update({"r_clock": rr, "carrier_corrected_hz": corrected,
                    "intercept_hz": icept,
                    "ddc_intercept_hz": rtl_ddc_intercept_hz(getattr(r, "freq", None),
                                                             getattr(r, "xtal_hz", None)),
                    "xtal_hz": getattr(r, "xtal_hz", None),
                    "err_uncorrected_hz": pk["hz"] - carrier_hz,
                    "err_corrected_hz": corrected - carrier_hz,
                    "err_uncorrected_ppb": (pk["hz"] / carrier_hz - 1) * 1e9,
                    "err_corrected_ppb": (corrected / carrier_hz - 1) * 1e9,
                    "err_corrected_with_intercept_ppb":
                        ((with_icept / carrier_hz - 1) * 1e9
                         if with_icept is not None else None)})

    fr, lu, d = c.get("fit_resid_hz"), (c.get("lines_used") or 0), c.get("discriminant_db")
    snr = pk["snr_db"] if pk is not None else None
    g, why = {}, []
    g["capture_clean"] = bool(rep["clean"])
    # A number taken outside the linear envelope is not a measurement of the signal.
    # Recorded as a flag so the block survives for re-analysis, never discarded.
    ap = res.get("adc_peak")
    g["adc_headroom"] = (ap is not None and ap < MAX_ADC_PEAK)
    if not g["adc_headroom"]:
        why.append(f"ADC peak {ap} exceeds {MAX_ADC_PEAK} -- the receiver is outside "
                   f"its linear envelope, so compression can move a weak comb line "
                   f"relative to a strong carrier and the clock ratio is not trustworthy")
    if not g["capture_clean"]:
        why.append("capture not clean")
    g["comb_fit"] = ppm is not None
    if not g["comb_fit"]:
        why.append(res.get("why", "no comb fit"))
    g["carrier_found"] = pk is not None
    if not g["carrier_found"]:
        why.append("carrier not found")
    g["carrier_snr"] = snr is not None and snr >= MIN_CARRIER_SNR_DB
    if pk is not None and not g["carrier_snr"]:
        why.append(f"carrier only {snr:.1f} dB -- below {MIN_CARRIER_SNR_DB} dB, "
                   f"not WWV")
    g["carrier_plausible"] = pk is not None and abs(out["off_ppm"]) <= max_ppm
    if pk is not None and not g["carrier_plausible"]:
        why.append(f"carrier {out['off_ppm']:+.2f} ppm from nominal -- implausible "
                   f"for a caesium reference, so this is a wrong peak")
    g["fit_resid"] = fr is not None and fr <= max_resid
    if fr is not None and not g["fit_resid"]:
        why.append(f"comb fit residual {fr:.5f} Hz exceeds {max_resid} -- the "
                   f"fitted lines are not collinear (MEASUREMENT IS STILL RECORDED)")
    g["lines_used"] = lu >= MIN_LINES_USED
    if c and not g["lines_used"]:
        why.append(f"only {lu} lines survived trimming (need {MIN_LINES_USED}) -- "
                   f"a small residual on few lines is collinearity by selection")
    g["discriminant"] = d is not None and d >= MIN_DISCRIMINANT_DB
    if d is not None and not g["discriminant"]:
        why.append(f"comb discriminant {d:.1f} dB -- negative means the grid is on "
                   f"the MIDPOINTS and its clock ratio fits empty spectrum")

    out["gates"] = g
    out["ok"] = all(g.values())
    if not out["ok"]:
        out["why"] = "; ".join(why) or "failed a gate"
    return out


def read_sdp_pins(ptp="/dev/ptp0"):
    """Record the pin FUNCTIONS alongside the data.

    Nothing logged pin state with any measurement before 2026-09-20, so whether
    a PPS was present during the earlier runs is now unrecoverable -- a variable
    that cannot be reconstructed after the fact. Cheap to record, impossible to
    recover. 0=none 1=extts 2=perout 3=physync.
    """
    import glob, os
    out = {}
    base = "/sys/class/ptp/" + os.path.basename(ptp) + "/pins"
    for p in sorted(glob.glob(base + "/*")):
        try:
            out[os.path.basename(p)] = open(p).read().strip()
        except Exception:
            pass
    return out


def arm_and_verify(comb_hz, radio_obj, ptp_dev="/dev/ptp0", pin=1, chan=1):
    """Bob's rule: never declare a comb frequency without first ARMING it, then
    prove from the RF that the pin is doing what the constant claims.

    "never write code containing something like COMB=32000 without first running
    the code that sets SDP1 to that frequency" -- Bob, 2026-09-20.

    A constant in a script is a CLAIM ABOUT HARDWARE STATE and nothing in the
    tooling checked it. Both of that night's failures were silent in the
    direction that produces a number: Survey's run fitted four blocks of pure
    ATSC payload and returned 28-29.9 kHz against a declared 32.0, because
    nothing was armed. An unarmed comb does not error -- it fits noise and
    returns a plausible spacing.

    ARM, then VERIFY. The verification is the rival-grid test: score the on-grid
    minus mid-grid discriminant on candidate spacings and require the declared
    one to win. It works BELOW THE NOISE FLOOR, where peak-finding fails --
    measured 2026-09-20 with lines only 6-8 dB over the floor, where 32 kHz
    scored +10.54 dB against +0.00 for 64 kHz and +5.10 for 16 kHz.
    """
    import subprocess, os
    here = os.path.dirname(os.path.abspath(__file__))
    sdpout = os.path.join(here, "sdpout.py")
    if not os.path.exists(sdpout):
        raise SystemExit(f"cannot arm: {sdpout} not found. Refusing to run on an "
                         f"unverified comb -- see Bob's rule above.")
    r = subprocess.run(["sudo", "-n", "python3", sdpout, ptp_dev, "perout",
                        "--pin", str(pin), "--chan", str(chan),
                        "--freq", str(int(comb_hz)), "--align"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise SystemExit(f"ARMING REFUSED for {comb_hz:g} Hz -- not running.\n"
                         f"  {r.stdout.strip()} {r.stderr.strip()}")
    print(f"  armed SDP{pin} chan {chan} at {comb_hz:g} Hz")
    return verify_comb_spacing(comb_hz, radio_obj)


def verify_comb_spacing(declared_hz, r, nfft=1 << 19, min_spread_db=6.0,
                        n_captures=9,
                        rivals=(12800, 16000, 25000,
                                32000, 50000, 64000, 80000)):
    """Confirm from the RF that the armed comb matches what we declare.

    Scores the on-grid minus mid-grid discriminant on each candidate grid; the
    grid matching reality wins. Works below the noise floor, which is the comb's
    whole point, so it does not need strong lines.

    A PEROUT period CANNOT be read back from the hardware, so this is the only
    evidence of what is actually being emitted.
    """
    # THE DECLARED FREQUENCY MUST BE IN THE RIVAL SET OR IT CANNOT WIN.
    #
    # MEASURED 2026-09-22: a comb-reference sweep declared 6400 and 160000 Hz, both
    # outside the fixed rival tuple, so scores[declared] was NaN and the gate refused
    # both -- "declared 6400 Hz but the RF best matches 32000 (+16.87 vs +nan)".
    # The REFUSAL was correct (never run on an unverified comb) but the cause was the
    # gate's own vocabulary, not the hardware: SDP1 really was at 6400 Hz.
    #
    # Note WHY 32 kHz scored +16.87 on a 6.4 kHz comb: 32000 = 5 x 6400, so a 32 kHz
    # grid is a SUBSET of a 6.4 kHz comb's lines and scores legitimately.  Likewise
    # 80 kHz on a 160 kHz comb.  A harmonically related rival is not a false positive
    # -- it is a coarser view of the same comb -- so the declared spacing must be
    # scored alongside them and is expected to win by having empty midpoints where
    # the superharmonic grids do not.
    rivals = tuple(sorted(set(rivals) | {int(declared_hz)}))

    # MEDIAN OVER N CAPTURES, never one.
    # MEASURED 2026-09-21: single-capture spread is sd 2.54 dB at 9.984 MHz
    # (range -2.15..+5.70 over 12 captures) and sd 9.38 dB at 1.024 MHz
    # (+9.6..+38.4). A gate reading one capture is reading noise -- the
    # 2026-09-20 stand-down quoted "+3.1 dB at 10 MHz" from a single capture,
    # which sits inside the spread of a distribution whose median is -0.16 dB.
    # The verdict was right; the number it rested on was not measured.
    #
    # nl is also capped so the grid stays inside Nyquist: at 32 kHz on a
    # 2.4 MS/s capture the last fully in-band index is 37, and beyond it
    # argmin CLAMPS out-of-band points onto the edge bin, folding
    # filter-rolloff samples into the median (measured: +15.2 dB at nl=37
    # degrading to +9.1 dB at nl=45 on one capture).
    f = np.fft.fftshift(np.fft.fftfreq(nfft, 1.0 / r.rate))
    w = np.hanning(nfft).astype(np.float32)
    nyq = r.rate / 2.0
    per_capture = []
    for _ in range(n_captures):
        x, rep = r.capture(nfft)
        if x is None or not rep.get("clean"):
            continue
        P = np.abs(np.fft.fftshift(np.fft.fft(x[:nfft] * w))) ** 2
        def disc(sp):
            nl = int(nyq // sp) - 1            # stay strictly in band
            def pw(off):
                v = [P[int(np.argmin(np.abs(f - (k * sp + off))))]
                     for k in range(-nl, nl + 1)]
                return 10 * np.log10(np.median(v) + 1e-30)
            return pw(0.0) - pw(sp / 2)
        per_capture.append({sp: disc(float(sp)) for sp in rivals})
    if len(per_capture) < max(3, n_captures // 2):
        raise SystemExit(f"comb verification: only {len(per_capture)} clean captures "
                         f"of {n_captures} -- not enough to judge")
    import statistics as _st
    scores = {sp: _st.median([c[sp] for c in per_capture]) for sp in rivals}
    print(f"  comb verify: median of {len(per_capture)} captures")
    best = max(scores, key=scores.get)
    spread = max(scores.values()) - min(scores.values())
    line = "  ".join(f"{k/1000:g}k:{v:+.1f}" for k, v in sorted(scores.items()))
    print(f"  comb verify: {line}   spread {spread:.1f} dB")

    # A STRONG CARRIER SCORES LIKE A COMB AND SCORES EVERY RIVAL ALIKE.
    # Survey, 2026-09-20: what read as "+31 to +36 dB at every frequency tried"
    # at 519 MHz was the ATSC pilot -- notching 8 carriers dropped it to
    # +1.6..+2.6 dB. There was no comb to fit.
    #
    # The invariant is the SPREAD, not the peak. A lone carrier or a raster of
    # them produces a FLAT spread; a real comb produces a structured one, because
    # rival grids that are sub/super-multiples of the true spacing score
    # predictably (a 32 kHz comb gives 64 kHz exactly 0, since on- AND mid-grid
    # both land on lines, and 16 kHz an intermediate value).
    #
    # SIMULATED, no comb present: lone carrier -> 2.5 dB spread; the AM 10 kHz
    # raster -> 0.75 dB spread, best grid WRONG. MEASURED with a real comb:
    # 13.4 dB spread, and the grids AM contaminates most (25/50 kHz, coinciding
    # every 50 kHz) scored LOWEST -- the opposite of contamination.
    #
    # The median over 2*nl+1 grid points is what confers the immunity: a handful
    # of carriers cannot move a median over 81 samples. Do not change it to a
    # mean, which a single carrier does move.
    if spread < min_spread_db:
        raise SystemExit(
            f"NO COMB DETECTED: rival-grid spread {spread:.1f} dB is below "
            f"{min_spread_db} dB, which is what a carrier or an empty band gives. "
            f"A flat spread means every grid scored alike, so nothing comb-shaped "
            f"is present. Arming the pin proves the driver obeyed, NOT that the "
            f"comb reaches the receiver -- check the injector is actually cabled.")
    if abs(best - declared_hz) > 1:
        raise SystemExit(
            f"COMB MISMATCH: declared {declared_hz:g} Hz but the RF best matches "
            f"{best} Hz ({scores[best]:+.2f} dB vs {scores.get(declared_hz, float('nan')):+.2f}). "
            f"Refusing to run -- a wrong comb frequency is absorbed into the fitted "
            f"scale and leaves the residual clean.")
    print(f"  comb VERIFIED at {declared_hz:g} Hz ({scores[best]:+.2f} dB)")
    return scores


def null_stamp(comb_hz, block_s, ptp_dev="/dev/ptp0"):
    """Stamp every record with where the comb sits relative to a TIMINCA null.

    A null freezes the PEROUT edge-placement sawtooth into an unknown per-boot
    bias of up to 8 ns, and it is SILENT -- clean residual, healthy discriminant,
    every gate passes. So record the state with each capture rather than trusting
    that it was fine. Failure to read is recorded, never fatal: this is a witness,
    not a gate. See tools/combnull.py.
    """
    try:
        from combnull import read_adj_ppm, null_state
        adj = read_adj_ppm(ptp_dev)
        s = null_state(int(round(1e9 / comb_hz)), adj, block_s=block_s)
        return {k: s[k] for k in ("adj_ppm", "f_m_hz", "dist_to_null_ppm",
                                  "cycles_per_block", "midpoint_harmonic",
                                  "verdict")}
    except Exception as e:
        return {"verdict": "UNKNOWN", "why_unknown": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--radio", default="x310", choices=["x310", "rtl"])
    ap.add_argument("--index", type=int, default=0, help="rtl device index")
    ap.add_argument("--device", default=None,
                    help="rtl lock name; DERIVED from the dongle serial if omitted, "
                         "and a declared name that disagrees is refused")
    ap.add_argument("--gain", type=float, default=40.2, help="rtl tuner gain dB")
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--no-arm", action="store_true",
                    help="skip arm-and-verify. ONLY for analysing a chain someone "
                         "else armed and verified -- the default arms SDP1 to --comb "
                         "and proves from the RF that the pin matches the constant.")
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--nfft", type=int, default=1 << 21)
    ap.add_argument("--capture-s", type=float, default=1.2)
    ap.add_argument("--search-hz", type=float, default=200.0)
    ap.add_argument("--min-snr", type=float, default=10.0)
    ap.add_argument("--hours", type=float, default=9.0)
    ap.add_argument("--freqs", default="2.5e6,5e6,10e6,15e6,20e6",
                    help="ALL FIVE, always. An earlier version dropped 2.5 and "
                         "5 MHz because they were dead in the early evening -- "
                         "which is exactly backwards: those are the frequencies "
                         "that come alive after midnight as D-layer absorption "
                         "goes, while 20 MHz fades as the MUF drops. The gates "
                         "reject a dead band per block at no cost; a dropped "
                         "frequency cannot come back.")
    ap.add_argument("--max-resid", type=float, default=MAX_FIT_RESID_HZ,
                    help="fit-residual gate in Hz. MUST be recalibrated per "
                         "instrument AND block length: 0.002 was earned on a "
                         "GNSS-disciplined X310 at 1.2 s blocks, where the median "
                         "was 0.0006 Hz; a free-running dongle at 0.109 s blocks "
                         "medians 0.137 Hz, 222x worse. The measurement is now "
                         "recorded regardless, so this only sets the `ok` flag.")
    ap.add_argument("--max-ppm", type=float, default=MAX_PLAUSIBLE_PPM,
                    help="reject a 'carrier' further than this from nominal; "
                         "raise it for a free-running receiver")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="wwvrun.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="overnight comb-calibrated WWV vs caesium")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    freqs = [float(v) for v in a.freqs.split(",")]
    if a.radio == "rtl":
        for f in freqs:
            if f > 14.4e6:
                raise SystemExit(f"{f/1e6} MHz is above the dongle's 14.4 MHz "
                                 "direct-sampling Nyquist and would alias")
    for f in freqs:
        if f >= 62.5e6:
            raise SystemExit(f"{f/1e6} MHz is above 62.5 MHz -- k != 0 and the "
                             "comb artefact would contaminate an absolute number")
    t_end = time.time() + a.hours * 3600
    print(f"  CONFIG {a.config!r} · comb {a.comb:.0f} Hz · {a.rate/1e6:.1f} MS/s · "
          f"{a.nfft/a.rate*1e3:.0f} ms analysed · until {time.ctime(t_end)}")
    print("  all frequencies below 62.5 MHz: k = 0, comb sideband artefact absent\n")

    # THE LOCK MUST NAME THE HARDWARE WE ACTUALLY OPEN.  MEASURED 2026-09-21: BBG0
    # failed to enumerate in the morning, so USB index 0 WAS BBG1 and this default
    # said rtl-BBG0 while opening BBG1.  When BBG0 returned, index 0 became BBG0 and
    # the default silently became correct again -- for the wrong reason.  An index is
    # a POSITION, a serial is an IDENTITY, and the mapping moves when hardware comes
    # and goes.  radiolock is advisory: it guards the string you hand it, not the
    # device you opened, so a mismatch is unprotected and nothing errors.
    if a.radio == "x310":
        lockkw = {"resource": a.addr}
    else:
        from rtldirect import serial_of
        _ser = serial_of(a.index)
        if not _ser:
            raise SystemExit(f"no dongle at index {a.index} (serial empty) -- refusing")

        # ⚠ GENERIC SERIALS CANNOT BE DISAMBIGUATED, SO REFUSE RATHER THAN GUESS.
        #
        # `00000001` is the serial every unmodified RTL2832 ships with, so two stock
        # dongles produce the SAME derived name and the lock cannot tell them apart --
        # two agents would hold "the same" radio while driving different hardware, or
        # one would believe itself protected while another drove its board.  An explicit
        # --device does not help: the collision is in the name, not in how it is chosen.
        #
        # So this refuses when the chosen index's serial is shared, and names the fix.
        # Raised by the lead on registering the NooElec as rtl-00000001, which is what
        # this derivation yields and therefore what the registry must call it.
        _seen = []
        for _i in range(8):
                try:
                        _s = serial_of(_i)
                except Exception:
                        break
                if not _s:
                        break
                _seen.append(_s)
        if _seen.count(_ser) > 1:
                raise SystemExit(
                        f"SERIAL {_ser!r} IS SHARED by {_seen.count(_ser)} connected devices "
                        f"{_seen} -- refusing.\n"
                        f"  The lock name is derived from the serial, so it cannot distinguish "
                        f"them and would protect the wrong board.\n"
                        f"  Fix: disconnect all but one, or give each a unique serial with "
                        f"`rtl_eeprom -d <index> -s <serial>`.")
        _dev = f"rtl-{_ser}"
        if a.device and a.device != _dev:
            raise SystemExit(
                f"DEVICE MISMATCH: index {a.index} is {_dev!r} but --device says "
                f"{a.device!r}.\n  Refusing -- the lock would protect {a.device!r} "
                f"while the capture drives {_dev!r}.")
        a.device = _dev
        lockkw = {"device": _dev}
        print(f"  lock device {_dev} (derived from serial at index {a.index})")
    # HOLD THE COMB LOCK FOR THE WHOLE RUN, not just while arming.
    #
    # MEASURED COST, 2026-09-21: a sibling's pre-run tool disarmed and re-armed SDP1
    # four times underneath a live two-hour run of THIS script, because it held only
    # the receiver lock -- and so did this script.  The comb was absent for roughly
    # half of the first eight minutes and nothing errored: blocks kept arriving, the
    # fitter kept returning a plausible spacing, and the only trace was in a sibling's
    # transcript.
    #
    # The rule the gap exposes: a run DEPENDS on the comb whether or not it ARMED it,
    # so the dependency -- not the act of arming -- is what has to be locked.  Holding
    # it only across the arming call protects the two seconds that were never at risk.
    with radio(a.who, a.what, **lockkw), \
         radio(a.who, f"comb {a.comb:g} Hz for: {a.what}", device="comb"), \
         open(a.out, "a") as fh:
        if a.radio == "x310":
            r = X310(a.addr, rate=a.rate, freq=freqs[0], gain_reduction=0.0,
                     subdev_match=a.subdev, antenna=a.antenna)
        else:
            # DIRECT SAMPLING (Q branch): the dongle bypasses its tuner and the
            # RTL2832 downconverts from its own 28.8 MHz ADC, so HF is genuine
            # rather than aliased -- but only below 14.4 MHz.  15 and 20 MHz
            # would fold and are refused above.
            from rtlbands import RtlAdapter, tuner_steps
            r = RtlAdapter(a.index, a.rate, tune_for(freqs[0], a.comb),
                           tuner_steps(a.index), direct=2)
            r.set_ifgr(r.gmax - a.gain)

        # ARM THEN VERIFY, before a single measurement block is taken.
        # `--comb` is a CLAIM ABOUT HARDWARE STATE; arm it and prove it from the
        # RF, or refuse. An unarmed comb does not error -- it fits noise and
        # returns a plausible spacing (28-29.9 kHz against a declared 32.0 on
        # 2026-09-20), and a wrong comb frequency is absorbed into the fitted
        # scale leaving the residual clean.
        # The verification is a CONDITION OF THE RUN, so it is written into the
        # output file, not merely printed. A gate whose result lives only in a
        # log cannot be checked against the data afterwards -- and nothing
        # logged pin state alongside any measurement before 2026-09-20, which
        # is why the PPS presence during earlier runs is now unrecoverable.
        gate = {"kind": "gate", "t": time.time(), "comb_hz": a.comb,
                "config": a.config, "no_arm": bool(a.no_arm)}
        if a.no_arm:
            print("  *** --no-arm: the comb is NOT armed or verified by this run. "
                  "Every number below assumes someone else armed "
                  f"{a.comb:g} Hz and checked it. ***")
            gate["verified"] = False
        else:
            gate["scores"] = {str(k): float(v)
                              for k, v in arm_and_verify(a.comb, r).items()}
            gate["verified"] = True
        gate["comb_null"] = null_stamp(a.comb, a.capture_s)
        gate["sdp_pins"] = read_sdp_pins()
        fh.write(json.dumps(gate, default=float) + "\n"); fh.flush()
        print(f"  gate recorded: pins {gate['sdp_pins']}")

        try:
            n = 0
            # ANNOUNCE A NEW GATE THE FIRST TIME IT FIRES.
            #
            # `adc_headroom` was added 2026-09-22 and rejects blocks outside the
            # receiver's linear envelope.  A campaign that used to report 99% ok can
            # now report far less, and to anyone not reading the gate list that looks
            # like a regression rather than a gate doing its job.  So say it once,
            # loudly, with the remedy: a silent change in pass rate is a change
            # notice nobody sent.  Suggested by the lead on receiving the notice.
            announced = set()
            while time.time() < t_end:
                for fc in freqs:
                    if time.time() >= t_end:
                        break
                    try:
                        r.set_freq_checked(tune_for(fc, a.comb), tol_hz=1e3)
                    except Exception as e:
                        print(f"   {fc/1e6:6.2f} retune failed: {e}")
                        continue
                    rec = one(r, fc, a.nfft, nsamp, a.comb, a.search_hz, a.max_ppm,
                              max_resid=a.max_resid)
                    rec.update({"t": time.time(), "fc": r.freq,
                                "radio": a.radio,
                                "label": WWV.get(fc, f"{fc/1e6} MHz"),
                                "comb_hz": a.comb, "config": a.config,
                                "clock_source": getattr(r, "clock_source", None),
                                "ref_locked": getattr(r, "ref_locked", None),
                                "comb_null": null_stamp(a.comb, a.capture_s)})
                    for _g, _ok in (rec.get("gates") or {}).items():
                        if _ok is False and _g not in announced:
                            announced.add(_g)
                            _note = {"adc_headroom":
                                     f"ADC peak exceeded {MAX_ADC_PEAK}: the receiver is "
                                     f"OUTSIDE ITS LINEAR ENVELOPE. Lower the gain (RSPduo: "
                                     f"RAISE IFGR) or pad the input. This is the gate "
                                     f"working, NOT a regression -- the measurement is "
                                     f"still recorded and can be re-analysed."}
                            print(f"\n  *** GATE {_g!r} FIRED for the first time, block "
                                  f"{n} ***\n      "
                                  f"{_note.get(_g, 'see the why field in the record')}\n")
                    fh.write(json.dumps(rec) + "\n"); fh.flush()
                    n += 1
                    if not rec["ok"]:
                        # Show the measurement even when gated out -- it is recorded
                        # now, so the threshold can be judged DURING the run instead
                        # of discovering in the morning that nothing passed.
                        m = ""
                        if rec.get("err_corrected_ppb") is not None:
                            m = (f"  [gated, but: corrected "
                                 f"{rec['err_corrected_ppb']:+8.2f} ppb  resid "
                                 f"{rec['fit_resid_hz']:.4f} Hz]")
                        print(f"   {time.strftime('%H:%M')} {fc/1e6:6.2f} MHz  "
                              f"-- {rec.get('why')}{m}")
                    elif rec["carrier_snr_db"] < a.min_snr:
                        print(f"   {time.strftime('%H:%M')} {fc/1e6:6.2f} MHz  "
                              f"carrier only {rec['carrier_snr_db']:.1f} dB "
                              f"-- below {a.min_snr:.0f} dB, not trusted")
                    else:
                        print(f"   {time.strftime('%H:%M')} {fc/1e6:6.2f} MHz  "
                              f"SNR {rec['carrier_snr_db']:5.1f} dB   "
                              f"uncorrected {rec['err_uncorrected_ppb']:+10.2f} ppb   "
                              f"corrected {rec['err_corrected_ppb']:+8.3f} ppb   "
                              f"resid {rec['fit_resid_hz']:.4f} Hz")
            print(f"\n  {n} blocks written to {a.out}")
        finally:
            r.close()


if __name__ == "__main__":
    main()
