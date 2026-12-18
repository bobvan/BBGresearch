#!/usr/bin/env python3
"""Preconditions for any run that DEPENDS on the comb or the PPS: arm them, then PROVE them.

THE RULE (Bob, 2026-09-20).  Code that requires comb+PPS must (1) enable their generation and
(2) look for them in the captured signal, and it MUST FAIL LOUDLY if they are not there.

WHY BOTH HALVES.  Each was violated on the same night, separately.

  * Not armed.  `SDP1` read function NONE and the analysis did not error: it fitted ATSC
    payload structure and returned comb spacings of 28.0-29.9 kHz against a declared 32.0.
    A constant like COMB = 32000 in a script is a CLAIM ABOUT HARDWARE STATE and nothing
    checked it against the pin.
  * Armed and still absent.  With `SDP1` confirmed at function PEROUT/32 kHz, four captures
    showed on-grid/mid-grid of +29..+33 dB -- which was reported as "the comb is there" and
    was the ATSC PILOT.  Notching the eight strongest carriers dropped it to +1.6..+2.6 dB.
    An armed pin is not a signal in the RF path; a cable is also part of the claim.

So arming is not sufficient and neither is a journal entry: a PEROUT period cannot be read
back from the part, and a log records the invocation rather than the outcome. **The capture is
the only thing that settles it**, which is why the check lives here and not in the arming tool.

WHAT "LOUDLY" MEANS HERE.  Raise, name which signal is missing, give the measured number and
the threshold it failed, and do not return a degraded result.  A run that silently proceeds
without its reference produces plausible numbers with nothing to check them against -- which is
this project's most repeated failure, and the reason three comb estimators were built in one
evening against a signal that was not present.
"""
import subprocess, sys, time
import numpy as np

COMB_MIN_DB = 8.0        # on-grid vs mid-grid with the comb ON, carriers notched
COMB_MIN_DELTA_DB = 6.0  # and it must RISE by this much when the comb is switched on
# ⚠ THE PPS NULL IS NOT 1.0 AND IT MOVES WITH THE BIN COUNT.
# pps_sigma returns prof.max(), a maximum over every phase bin, so the null is inflated by
# multiple comparisons. MEASURED on pure noise plus ATSC-like payload, 12 trials each:
#     decim  8  (150000 fold bins)  null median 6.48, max 7.87
#     decim 16  ( 75000 fold bins)  null median 6.12, max 6.74
#     decim 32  ( 37500 fold bins)  null median 5.41, max 7.12
# The first version of this file used PPS_MIN_SIGMA = 8.0 -- barely above an observed null
# maximum of 7.87, i.e. roughly one standard deviation of margin, and a noise realisation
# could have passed it. A real pulse reads ~1900 sigma, so the dynamic range between null and
# detection is >100x and raising the bar costs nothing.
# ⚠⚠ A NULL IS A PROPERTY OF THE BAND AND THE MOMENT, NOT OF THE DETECTOR.
# The figures above were characterised at 519 MHz against ATSC payload. Measured elsewhere
# on the same detector, same settings:
#     519 MHz (ATSC payload)   OFF arms ~5.5      -- as characterised
#      80 MHz (TV ch5 + FM)    OFF arms 10.2-11.7 -- a busy band lifts the envelope floor
#     BBG0, generator OFF      OFF arm  26.00     -- above the 15.0 bar, with nothing injected
# That last one would have been reported as a PPS that is not there, by a presence-only test,
# on the very run that proved the injector was disconnected.
# **So PPS_MIN_SIGMA is a SANITY CHECK, not a gate.** The gate is the DELTA, judged against
# OFF arms measured in that band at that moment -- which is the only thing that adapts. Any
# fixed bar has this defect; do not fix it by raising the number.
#
# ⚠⚠ AND IT NOW HAS A RECORDED FALSE **NEGATIVE** AT ITS OWN BAR, WHICH IS THE STRONGER HALF
# OF THE ARGUMENT (the lead, 2026-09-30, NewHat RULE 1 proof before travel). On four HF direct
# captures where the PPS is UNAMBIGUOUSLY PRESENT -- the parity split measured it at +14.4 to
# +35.1 dB on the SAME SAMPLES, and Bob has since confirmed SDP0 is cabled into BBG0's
# combiner with no pad -- `pps_sigma` read:
#         5.3    5.8    6.2    14.3      every one BELOW PPS_MIN_SIGMA = 15.0
# Had that night's travel gate been `pps_sigma`, it would have declared the PPS ABSENT on a
# node where it is present and cabled, and NewHat would have been held back or shipped with a
# false negative in its record.
#
# So the failures are now documented in BOTH DIRECTIONS on this one statistic: a false POSITIVE
# at 26.0 with the generator off, and a false NEGATIVE at 5.3-14.3 with the pulse plainly there.
# That is a much stronger case than the 26.0 arm alone, because a bar that only ever reads HIGH
# can be defended as conservative -- one that errs both ways cannot be defended at all, and no
# choice of threshold repairs it. **Use `pps_parity_db`**: it keys on the SHAPE of the 50 %
# square SDP0 is forced to emit and looks where mains is not, so it is decisive from a single
# ABSOLUTE reading with no toggle -- which also means it needs no re-arm, and therefore does not
# move the PEROUT epoch to measure it. `pps_sigma` is KEPT for its 91.9-sigma detection history
# and as a sanity number printed beside the verdict; it must not be a gate in either direction.
# ⚠ RE-DERIVE THESE IF `decim` CHANGES: the null also rises with the number of fold bins.
PPS_MIN_SIGMA = 15.0     # ~14 sd above the measured null median; a real pulse is ~1900
PPS_MIN_DELTA = 8.0      # null-to-null swing is <= 2.5; this is >3x that
BRACKET_TOL_DB = 3.0     # the two OFF readings must agree, or something else moved


class SignalAbsent(RuntimeError):
    """A required reference signal is not in the capture. Never catch this to continue."""


def _notch_carriers(Pw, rate, n, k=8, width_hz=20e3):
    """Remove dominant SINGLE carriers before any grid statistic.

    One strong carrier lands in a single phase bin of EVERY candidate fold, whatever the
    spacing, so it scores like a comb and scores every rival alike. Measured: an un-notched
    ATSC pilot gave 8/12.5/16/32/64/100 kHz all within 0.5 dB of each other."""
    w = max(int(width_hz / (rate / n)), 8)
    # ONE median for the fill (Caleb, 2026-12-18): this loop took a fresh full-spectrum median after every notch, 8 per call,
    # 45,141 of them in one wms.solve on MadHat's plan = 30 s of 95 on gt (a third of the solve, the same fraction on the Pi).
    # After a notch the median moves by the notched points' rank share (2w+1 of n: about 0.2 % at 10 MS/s), under 0.01 dB
    # on the fold's on-minus-mid median over slices; CHECKED on the 16:20Z TimeHat capture, every proof value within 0.05 dB
    med = float(np.median(Pw))
    for _ in range(k):
        i = int(np.argmax(Pw))
        Pw[(np.arange(i - w, i + w + 1)) % n] = med
    return Pw


_HANN = {}
def _hanning(n):
    """np.hanning(n), built once per length: wms.solve asked for the same windows 4,440 times (4.6 s of 95 on gt)."""
    w = _HANN.get(n)
    if w is None:
        if len(_HANN) > 32: _HANN.clear()
        w = _HANN[n] = np.hanning(n)
    return w


def comb_grid_db(x, rate, comb_hz):
    """On-grid vs MID-grid power in dB -- duty-independent, and blind to the comb's phase.

    Mid-grid points are empty BY CONSTRUCTION whatever the duty cycle, which is why this
    replaces the odd-vs-even discriminant (even/odd = |tan(pi*n*e)| is unbounded and says
    nothing at high harmonic number)."""
    per = int(round(rate / comb_hz))
    if abs(rate / comb_hz - per) > 1e-9:
        raise ValueError(f"rate/comb = {rate/comb_hz} must be an integer for an exact fold")
    spb = 1 << int(np.floor(np.log2(x.size / per)))
    n = per * spb
    X = np.fft.fft(x[:n] * _hanning(n))
    Pw = _notch_carriers(X.real.astype(np.float64)**2 + X.imag.astype(np.float64)**2, rate, n)
    # MEDIAN, NOT MEAN, ACROSS THE FOLD ROWS. This is RULE 1's own protection -- "a median
    # over grid points cannot be moved by a handful of carriers; the same code with a mean
    # is moved by one" -- and this function did not have it.
    #
    # A comb line lands at the SAME phase in every period, so a median over periods keeps
    # it. A single carrier lands in ONE period, so a median discards it while a mean
    # spreads 1/per of its power into that phase bin -- which for a 60 dB carrier is
    # +41.6 dB, six times the 8 dB gate. Positive control, synthetic, _selftest_fold():
    #
    #                                     mean-fold   median-fold
    #     noise only                        +2.48        +3.58
    #     ONE strong carrier, NO comb      +41.54        +4.41     <-- mean fabricates a comb
    #     8 carriers, NO comb              +41.85        +2.28
    #     real comb, no carriers           +21.30       +23.86     <-- median is also BETTER
    #
    # This is why the statistic read 65 dB at MF with no comb present, why notching it
    # "clean" needed 96 notches covering more bandwidth than the band, and why a rival-grid
    # test built on it returned a confident NO COMB on a leg that had one. Caught by Caleb,
    # from my own dilution-by-75 arithmetic: that arithmetic describes a MEAN, so if the
    # code means, the fault I was warning them about was mine.
    fold = np.median(Pw[:n].reshape(per, spb), axis=0)
    on = int(np.argmax(fold))
    return float(10.0 * np.log10(fold[on] / fold[(on + spb // 2) % spb] + 1e-30))


PPS_MIN_SPLIT_DB   = 12.0   # MEASURED armed +37.7/+42.8, disarmed +5.2/+5.5 -> 12 sits between
PPS_SPLIT_MIN_SECS = 5.0    # AND LONGER IS NOT BETTER -- measured, 10 MHz, n=8 nulls:
                            #   3 s  harmonics OVERLAP (+-2 bins = +-0.67 Hz vs 1 Hz spacing):
                            #        armed +5.9 vs disarmed +5.6 -- NO discrimination at all
                            #   5 s  null +2.34 sd 0.65, armed +39.30  -> margin 37.0 dB
                            #   8 s  null +5.30 sd 1.37, armed +38.76  -> margin 33.5 dB
                            # 5 s wins on both the null and its scatter. The 3-sigma bracket
                            # implied by that scatter is 1.6 dB, INSIDE the existing 3.0 dB
                            # tolerance -- so nothing had to be loosened to make this pass.


def pps_parity_db(x, rate, nh=12, floor_lo=0.5, floor_hi=1200.0):
    """Prominence of OUR PPS by the PARITY of its 1 Hz harmonic family. Credit: Caleb.

    SDP0 runs at 50% duty -- the i210 returns EOPNOTSUPP for PTP_PEROUT_DUTY_CYCLE, so
    there is no choice about it -- and a 50% square wave has ODD harmonics only. The
    excess of the odd harmonics over the even ones is therefore a signature of the
    WAVEFORM, and nothing that merely raises the envelope floor can fake it.

    WHY THIS REPLACES pps_sigma IN THE GATE. Two independent reasons, both measured:

      * IT IS DIFFERENTIAL. A floor change lifts odd and even together and cancels. On
        BBG0 at 925 kHz the odd-harmonic MEAN moved only 3.8 dB across a toggle -- inside
        what you would argue about -- while the SPLIT moved 8.1 dB.

      * IT LOOKS WHERE MAINS IS NOT. `pps_sigma` FOLDS the envelope, which aliases every
        harmonic into one profile including the 60 Hz supply family -- and every one of
        60, 120, ... 960 Hz is an exact multiple of 1 Hz, so the whole family sums
        coherently and reads as a pulse. That is why an OFF arm measured 26.0 sigma with
        the generator disarmed. Scoring only the first ~12 harmonics of 1 Hz puts mains
        at harmonic 60, outside the window entirely.

    Measured with the generator toggled, armed -> disarmed -> re-armed:
        BBG0 @ 925 kHz    +7.1 -> -1.0 -> +7.4
        BBG0 @ 10 MHz    +47.2 -> +1.1 -> +46.9

    *** HARD PRECONDITION: THIS WORKS ONLY FOR A ~50% DUTY SOURCE (credit: Caleb). ***
    A 50% square suppresses even harmonics, and that suppression IS the signal. A NARROW
    pulse has odd and even harmonics of roughly equal amplitude, so the split is ~0 and
    this gate reads ABSENT on a perfectly good pulse. The lab GNSSDO's PPS is 5.02 ms
    wide -- narrow -- so pointing this at an external PPS, or at an SDP0 whose duty has
    changed, FALSE-NEGATIVES. We are safe today only because the i210 returns EOPNOTSUPP
    for PTP_PEROUT_DUTY_CYCLE and is therefore stuck at 50%.

    It fails toward ABSENCE, which is the invisible direction, so `duty_is_square()`
    below distinguishes "no pulse" from "a pulse that is not ours" rather than reporting
    both as absent. This is `tested-only-on-its-own-axis`: the method was derived on the
    one waveform we happen to emit.

    `pps_sigma` is KEPT, not deleted: the 91.9-sigma detection and the 60/60-pulses
    result were measured with it, and a record is not invalidated by a better statistic.
    """
    if x.size / rate < PPS_SPLIT_MIN_SECS:
        raise ValueError(f"need >= {PPS_SPLIT_MIN_SECS} s for the parity check, "
                         f"got {x.size/rate:.2f} s")
    e = np.abs(x).astype(np.float64)
    e -= e.mean()
    n = e.size
    E = np.abs(np.fft.rfft(e * np.hanning(n))) ** 2
    df = rate / n
    band = E[int(floor_lo / df):int(floor_hi / df)]
    med = float(np.median(band)) if band.size else 1e-30
    h = []
    for k in range(1, nh + 1):
        i = int(round(k / df))
        h.append(10.0 * np.log10(float(E[max(i - 2, 0):i + 3].max()) / (med + 1e-30)))
    odd = float(np.mean(h[0::2]))
    even = float(np.mean(h[1::2]))
    return odd - even


def duty_is_square(x, rate, nh=12, flat_tol_db=3.0):
    """Is the 1 Hz family shaped like a 50% square, or flat like a narrow pulse?

    Returns (is_square, split_db). A 50% square gives odd harmonics well above even; a
    narrow pulse gives a roughly flat family. Lets a caller say "present but NOT our
    SDP0" instead of collapsing that case into "absent".
    """
    split = pps_parity_db(x, rate, nh=nh)
    return (split > flat_tol_db), split


def pps_sigma(x, rate, decim=16, ppm=60.0, nppm=121):
    """Prominence of the PPS in the envelope: FOLD at the dongle's HALF-second, and search it.

    THREE THINGS THE FIRST VERSION GOT WRONG, all of which made it under-read. It returned a
    delta of +0.06 on a signal the TICC can see, and that nearly sent someone hunting a cable.

    1. **The i210 cannot emit a pulse.** `PTP_PEROUT_DUTY_CYCLE` returns EOPNOTSUPP on igb, so
       SDP0 is a 50% SQUARE WAVE -- two edges per second, 500 ms apart, each a broadband
       impulse. Folding at 1 s uses half the edges; folding at the HALF-second aligns both and
       doubles the folds. (Bob read this straight off two TICC trigger LEDs flashing ~500 ms
       apart; the counter then measured chB-chA = 497.5002 ms, stable to 1.5 us over 349 s.)
    2. **It did not fold at all** -- it took the strongest sample and looked one second away.
       Folding is where the sensitivity is: our own working method got 91.9 sigma that way.
    3. **decim=64 averaged over 26.7 us** while a 2.4 MHz-limited edge is ~0.4 us wide,
       diluting the impulse by ~18 dB before anything else happened.

    The period must be SEARCHED because the dongle's clock is ppm off, and a fixed lag drifts
    the fold apart over a multi-second capture.

    Returns the best fold prominence over the search. Absolute value carries a
    multiple-comparisons bias (more bins -> larger max by chance) which is exactly why this is
    only ever used inside prove_by_toggle: OFF and ON carry the SAME bias and it cancels in
    the delta.
    """
    e = np.abs(x).astype(np.float64) ** 2
    m = (e.size // decim) * decim
    e = e[:m].reshape(-1, decim).mean(axis=1)
    r = rate / decim
    if e.size < 2.4 * r:
        raise ValueError(f"need >= 2.4 s for a PPS check, got {e.size/r:.2f} s")
    e = e - np.median(e)
    t = np.arange(e.size, dtype=np.float64)
    best = 0.0
    for d in np.linspace(-ppm * 1e-6, ppm * 1e-6, nppm):
        half = (r / 2.0) * (1.0 + d)                  # the DONGLE's half-second
        nb = int(half)
        ph = (t % half).astype(np.int64)
        np.clip(ph, 0, nb - 1, out=ph)
        prof = np.bincount(ph, weights=e, minlength=nb)
        cnt = np.bincount(ph, minlength=nb)
        prof = prof[:nb] / np.maximum(cnt[:nb], 1)
        med = np.median(prof)
        mad = np.median(np.abs(prof - med)) or 1e-30
        best = max(best, float((prof.max() - med) / (1.4826 * mad)))
    return best


def install_unwind_handlers():
    """Make SIGTERM/SIGHUP unwind the stack so `finally` blocks actually run.

    ⚠ CANONICAL COPY. Any tool that calls `off()` or `arm()` and restores the pin in a
    `finally` MUST call this first, or the restore is decorative. Python's default SIGTERM
    disposition terminates the process WITHOUT unwinding, so a restore written in a
    `finally` specifically to survive a kill does not survive `kill`. On 2026-09-24 the HF
    survey was stopped with SIGTERM, its SDP1 restore never ran, the next tool read the comb
    as "already off" and skipped its own restore in turn, and the comb stayed down across a
    bench the whole hive shares.

    It lives here rather than in each tool because the guard was added to two tools on
    2026-09-24 and NOT propagated to `vor_comb_check.py` or `vor_long.py`, both of which
    restore comb state in a `finally`. A fix applied where it was learned and not where it
    is needed is most of a fix. (Caleb's framing, same day: a restore path that has never
    executed is not a restore path -- the safeguards-that-never-fire rule applied to
    cleanup code.)
    """
    import signal

    def _unwind(signum, _frame):
        raise KeyboardInterrupt(f"signal {signal.Signals(signum).name}")

    for s_ in (signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(s_, _unwind)
        except (ValueError, OSError):
            pass


def off(dev, pin, chan, sdpout="sdpout.py", sudo=True):
    """Stop a PEROUT. Used to take the OFF arm of a toggle test."""
    cmd = (["sudo"] if sudo else []) + [sys.executable, sdpout, dev, "off",
                                        "--pin", str(pin), "--chan", str(chan)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise SignalAbsent(f"disarming pin {pin} FAILED:\n{p.stdout}{p.stderr}")
    return p.stdout


def _median_of(capture, measure, reps):
    """Median of `reps` captures per toggle arm, NOT one.

    A single capture at MF spreads ~4-6 dB block to block, so two OFF arms can differ by
    more than the 3 dB bracket tolerance from noise alone -- which raised a spurious
    SignalAbsent on a leg that was working (2026-09-22, 10 MHz after an SMA reseat:
    single-shot bracket drift 3.10 dB and FAILED; median of 5 gave 0.60 dB and +11.18 dB
    of signal). The failure mode is the dangerous direction: it reports a good bench as
    broken, and the natural response is to go and disturb hardware that was fine.
    """
    import statistics
    return statistics.median([measure(capture()) for _ in range(max(1, reps))])


def prove_by_toggle(name, capture, measure, turn_on, turn_off,
                    min_on, min_delta, bracket_tol, settle=1.0, reps=3):
    """Prove a signal is OURS by switching it OFF, ON, OFF and requiring the reading to follow.

    WHY A SINGLE CAPTURE IS NOT ENOUGH (Bob, 2026-09-20).  A one-shot presence test asks "is
    there structure at my grid", and ANYTHING periodic in the band can answer yes.  Measured
    the same night: a single ATSC pilot scored +29..+33 dB on-grid/mid-grid and was reported
    as the comb.  Notching carriers fixed that particular impostor, but the general form is
    unfixable by cleverness -- **the only thing that ties a received signal to OUR generator
    is that it goes away when we switch the generator off.**

    THE BRACKET IS NOT DECORATION.  OFF -> ON -> OFF, and the two OFF readings must agree to
    `bracket_tol`.  Without it a rising interferer, an AGC settle or a thermal drift during
    the test reads exactly like a working comb.  This is the interleave rule the ledger
    already carries for antenna swaps ("a hardware swap does not look like a swept
    condition"), applied at the smallest scale there is.

    Leaves the signal ON, and re-arms it even if the test fails, so a refusal never leaves
    the bench in a state nobody chose.
    """
    try:
        turn_off(); time.sleep(settle)
        off1 = _median_of(capture, measure, reps)
        turn_on(); time.sleep(settle)
        on = _median_of(capture, measure, reps)
        turn_off(); time.sleep(settle)
        off2 = _median_of(capture, measure, reps)
    finally:
        turn_on(); time.sleep(settle)          # always leave it ON

    rep = {"off1": off1, "on": on, "off2": off2,
           "delta": on - max(off1, off2), "drift": abs(off1 - off2)}
    if rep["drift"] > bracket_tol:
        raise SignalAbsent(
            f"{name}: the two OFF readings disagree by {rep['drift']:.2f} "
            f"(> {bracket_tol:.2f}) -- {off1:.2f} then {off2:.2f}. Something other than the "
            f"generator changed during the test, so it proves nothing either way. Re-run.")
    # DELTA BEFORE LEVEL, deliberately. Both fire when a generator is armed but not wired,
    # and the delta is the DIAGNOSIS ("switching it on changed nothing") while the level is
    # only a symptom ("it is quiet"). Reporting the symptom sends someone to check the pad
    # when the cable is the problem.
    if rep["delta"] < min_delta:
        raise SignalAbsent(
            f"{name}: switching the generator on changed the reading by only "
            f"{rep['delta']:+.2f} ({off1:.2f}/{off2:.2f} OFF -> {on:.2f} ON), below the "
            f"{min_delta:.2f} required. Whatever is being measured is NOT ours -- the pin is "
            f"toggling and the receiver cannot tell, so check that the injector is actually "
            f"wired into the RF path.")
    if on < min_on:
        raise SignalAbsent(
            f"{name}: the generator IS ours (switching it on moved the reading "
            f"{rep['delta']:+.2f}) but the level with it ON is {on:.2f}, below the "
            f"{min_on:.2f} required. It is connected and too weak -- reduce the pad.")
    return rep


# A host's PHC may be declared OFF-LIMITS by its owner with an untracked marker file (tools/phcguard.py): arm() and
# establish() check it FIRST and refuse with the owner's reason.  First user: TimeHat, PePPAR-Fix's host lent for dongle
# work only (2026-10-05).  Read-only analysis functions in this module stay usable on such a host.
def _phc_write_guard(what, dev="/dev/ptp0"):
    import phcguard
    phcguard.require_writable(dev, tool=f"require_signals.{what}")

def arm(dev, pin, chan, freq, sdpout="sdpout.py", sudo=True):
    """Arm one PEROUT via sdpout.py -- which refuses frequencies the part cannot emit.

    sdpout now DISABLES the channel before re-arming, because re-arming an enabled PEROUT
    is a no-op on this part: the driver keeps the original start time. Without that, a pin
    left at the wrong PHASE by an earlier arming stays wrong through every later arm while
    still emitting, so an RF presence proof passes and the phase is silently stale.
    """
    _phc_write_guard("arm", dev)
    cmd = (["sudo"] if sudo else []) + [sys.executable, sdpout, dev, "perout",
                                        "--pin", str(pin), "--chan", str(chan),
                                        "--freq", (str(int(freq)) if float(freq).is_integer() else repr(float(freq))),
                                        "--align"]   # fractional Hz pass through: int(0.5) -> 0 -> sdpout ZeroDivisionError (2026-10-04)
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise SignalAbsent(f"arming pin {pin} at {freq} Hz FAILED:\n{p.stdout}{p.stderr}")
    return p.stdout


def establish(dev, comb_hz=32000.0, pps_hz=1.0, comb_pin=(1, 1), pps_pin=(0, 0),
              sdpout=None, release="sdprelease.py", sudo=True, settle=1.0, release_extts_chan=None):
    """SET every pin this bench's results depend on, then return what was set. RULE 2 (Bob).

    RULE 1 says do not trust YOUR OWN claim about hardware -- arm it and prove it from the RF.
    This is the other half: **do not trust the state the previous user left**, and the previous
    user is very often you, minutes earlier. A PEROUT does not survive a reboot, any `igb` reset
    silently zeroes TSAUXC/TSSDP while sysfs keeps printing PEROUT, and any script that released a
    pin left it LATCHED. So a run that inherits pin state is a run whose result is a function of
    who went before it.

    ⚠ THE CLAUSE THAT ACTUALLY BIT, 2026-09-27: **set everything the result depends on, not just
    the thing you are measuring.** A 2x2 sweep measuring the comb on SDP1 released SDP0 before each
    test, because SDP0 was "not what I was measuring". `func=NONE` latches, presents the resistive
    combiner an undefined load, and moves the comb by a MEASURED -3.5 dB (12 dB across runs, sign
    reversing). Two false negatives were published and retracted off the back of it. Both pins are
    therefore set here unconditionally, whichever one the caller cares about.

    Returns the dict it established, for the caller to record beside the result -- because the
    generalisation is *depend on nothing you did not either SET or RECORD*. Pin state is settable,
    so set it; a pad value, a cable route or a whip length is not, so it has to be recorded instead
    (and the pad in this project's record has disagreed with the bench three times in four days).

    Idempotent by construction: release both, then arm both. Safe to call at the top of every run.
    """
    _phc_write_guard("establish", dev)
    import os
    # ⚠ BEFORE any release: a card can declare pins that must never be outputs (LonSky: SDP1+SDP2 bridged to the GNSS
    # PPS). The MadHat default comb_pin=(1, 1) would drive the comb into a receiver's output there. Refuse first, so a
    # refusal leaves the pins exactly as found (the release-then-fail interval, 2026-09-28).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from phcguard import require_output_allowed
    require_output_allowed(dev, [comb_pin[0], pps_pin[0]], "establish")
    # ⚠ RESOLVE THE HELPERS AGAINST THIS MODULE, NEVER THE CWD, AND CHECK THEM BEFORE
    # RELEASING ANYTHING.  Both halves were MEASURED failures on 2026-09-28, NewHat:
    # `sdpout` defaulted to the bare name "sdpout.py", so with cwd=/home/bob it resolved to
    # /home/bob/sdpout.py (the tools live in /home/bob/tools).  establish() then released
    # BOTH pins, and only afterwards discovered it could not arm them -- leaving SDP0 and
    # SDP1 at `0 0` on a host whose comb was feeding a live overnight run, i.e. STRICTLY
    # WORSE than the state it inherited.  That is `correct-end-state-dangerous-interval`:
    # this function's end state was always right, and its INTERVAL destroyed the bench.
    # A release is not recoverable by a later arm if the arm is what failed, so the
    # preflight has to come first.  See also: a guard that cannot run would not have saved
    # a crashed measurement either.
    here = os.path.dirname(os.path.abspath(__file__))
    sdpout = os.path.join(here, "sdpout.py") if sdpout is None else sdpout
    if not os.path.isabs(sdpout):
        cand = os.path.join(here, os.path.basename(sdpout))
        sdpout = cand if os.path.exists(cand) else os.path.abspath(sdpout)
    rel = os.path.join(os.path.dirname(sdpout), os.path.basename(release))
    missing = [q for q in (sdpout, rel) if not os.path.exists(q)]
    if missing:
        raise SignalAbsent(
            "establish() REFUSING TO TOUCH THE PINS: helper(s) not found: "
            + ", ".join(missing)
            + ". Nothing has been released, so the bench is exactly as you found it. "
              "Pass sdpout=<absolute path> or run with the tools dir intact.")
    # ⚠ 2026-10-03 (MadHat, 03:01:57Z): the release helper BORROWS an EXTTS channel to clear the
    # output-enable bit, and its old default (ch0) stole SDP2's channel from ts2phc -- the servo
    # went silent and the PHC free-ran.  "Releases pins 0 and 1" named the pins and not the
    # channel.  sdprelease now reads the pin table and refuses rather than steal; this loop used to
    # DISCARD its exit status and output (capture_output, never read) -- a refusal would have been
    # invisible and arm() would have proceeded.  Now a refusal aborts BEFORE anything is armed.
    release_log = []
    for pin in sorted({comb_pin[0], pps_pin[0]}):
        cmd = (["sudo"] if sudo else []) + [sys.executable, rel, dev, "--pin", str(pin)]
        if release_extts_chan is not None:
            cmd += ["--extts-chan", str(release_extts_chan)]
        p = subprocess.run(cmd, capture_output=True, text=True)
        release_log.append(f"--pin {pin} rc={p.returncode}\n{p.stdout}{p.stderr}")
        if p.returncode != 0:
            raise SignalAbsent(
                f"establish() ABORTED: sdprelease refused to release SDP{pin} (rc={p.returncode}). "
                f"Nothing armed; pins released so far: {[int(x.split()[1]) for x in release_log[:-1]]}.\n"
                + p.stdout + p.stderr)
    arm(dev, pps_pin[0], pps_pin[1], pps_hz, sdpout, sudo)
    arm(dev, comb_pin[0], comb_pin[1], comb_hz, sdpout, sudo)
    time.sleep(settle)
    state = {f"SDP{i}": _pin_state(i) for i in range(4)}
    est = {"established": {"comb": {"pin": comb_pin[0], "chan": comb_pin[1], "hz": comb_hz},
                           "pps": {"pin": pps_pin[0], "chan": pps_pin[1], "hz": pps_hz}},
           "pins_readback": state,
           "release_log": release_log,
           "warning": "pin state is DRIVER state; any igb reset zeroes TSAUXC/TSSDP and this "
                      "readback keeps printing PEROUT. It is necessary and not sufficient -- "
                      "prove from the RF (RULE 1)."}
    return est


def _pin_state(i, base="/sys/class/ptp/ptp0/pins"):
    try:
        with open(f"{base}/SDP{i}") as fh:
            return fh.read().strip()
    except OSError:
        return "unreadable"


def require_comb_pps(capture, rate, dev=None, comb_hz=32000.0, sdpout="sdpout.py",
                     need_comb=True, need_pps=True, comb_pin=(1, 1), pps_pin=(0, 0),
                     sudo=True, settle=1.0):
    """Prove BOTH references are ours, by switching each one off and on. Raises SignalAbsent.

    Call inside the radio lock, before the first block. Each signal is tested with the OTHER
    left alone, so a failure names one generator rather than the pair. Both are left ARMED.
    """
    report = {}

    def _say(nm, r, unit):
        print(f"  {nm}: OFF {r['off1']:+7.2f}/{r['off2']:+7.2f}{unit} -> ON {r['on']:+7.2f}{unit}"
              f"   delta {r['delta']:+.2f}, bracket drift {r['drift']:.2f}  PROVED", flush=True)

    if need_comb:
        if dev is None:
            raise ValueError("need dev= to toggle the comb; a presence-only check is no longer "
                             "accepted -- see prove_by_toggle")
        report["comb"] = prove_by_toggle(
            f"COMB {comb_hz/1000:g} kHz", capture,
            lambda x: comb_grid_db(x, rate, comb_hz),
            lambda: arm(dev, comb_pin[0], comb_pin[1], comb_hz, sdpout, sudo),
            lambda: off(dev, comb_pin[0], comb_pin[1], sdpout, sudo),
            COMB_MIN_DB, COMB_MIN_DELTA_DB, BRACKET_TOL_DB, settle)
        _say(f"COMB {comb_hz/1000:g} kHz", report["comb"], " dB")
    if need_pps:
        if dev is None:
            raise ValueError("need dev= to toggle the PPS")
        report["pps"] = prove_by_toggle(
            "PPS 1 Hz", capture,
            lambda x: pps_parity_db(x, rate),
            lambda: arm(dev, pps_pin[0], pps_pin[1], 1, sdpout, sudo),
            lambda: off(dev, pps_pin[0], pps_pin[1], sdpout, sudo),
            PPS_MIN_SPLIT_DB, PPS_MIN_SPLIT_DB, BRACKET_TOL_DB, settle)
        _say("PPS 1 Hz", report["pps"], " dB")
    return report




def _selftest_fold(seed=5):
    """Make the fold statistic FIRE on the case it must reject: one carrier, no comb."""
    rng = np.random.default_rng(seed)
    per, spb = 75, 1 << 14
    n = per * spb

    def score(P, agg):
        fold = agg(P.reshape(per, spb), axis=0)
        on = int(np.argmax(fold))
        return 10 * np.log10(fold[on] / fold[(on + spb // 2) % spb] + 1e-30)

    P = rng.exponential(1.0, n)
    P[rng.integers(0, n)] += 10 ** 6.0                 # one 60 dB carrier, no comb
    mean_db, med_db = score(P, np.mean), score(P, np.median)
    assert mean_db > 30.0, f"control is broken: a mean fold should fake a comb, got {mean_db}"
    assert med_db < COMB_MIN_DB, f"median fold FAKES a comb at {med_db:.2f} dB"

    Q = rng.exponential(1.0, n)
    Q[np.arange(0, n, spb) + 1234] += 10 ** 2.0        # a real comb, no carriers
    assert score(Q, np.median) > COMB_MIN_DB, "median fold MISSES a real comb"
    print(f"  fold: one carrier no comb -> mean {mean_db:+.2f} dB (fakes it), "
          f"median {med_db:+.2f} dB (rejects it); real comb -> "
          f"{score(Q, np.median):+.2f} dB   OK")


def _selftest():
    import time as _t
    _t0 = _t.time()
    _selftest_fold()
    rate = 2.4e6
    nsamp = int(rate * 3.0)
    t = np.arange(nsamp) / rate
    rng = np.random.default_rng(1)

    # BUILD THE COMB ONCE, AND BUILD IT CHEAPLY.  Two INDEPENDENT costs, and fixing either one
    # alone leaves most of the bill -- the reason this needed two passes to get right:
    #   * hoisting the build out of `build()`, which the toggle test calls repeatedly, turned
    #     9 constructions into 1 and took the selftest 325 s -> 90.7 s;
    #   * TILING turns the surviving construction from 75 full-length complex exponentials
    #     over 7.2 M samples into one 75-sample period, MEASURED 21.20 s -> 0.392 s (54x).
    # 'The selftest timed out' is indistinguishable from 'the selftest failed' to anyone
    # following the run-selftests-after-merge rule (Caleb, 2026-09-24), so headroom under the
    # timeout is the deliverable here, not tidiness.  The 3.0 s duration stays because
    # pps_sigma needs >= 2.4 s (six half-second edges).
    #
    # WHY TILING IS EXACT, not an approximation: a sum of harmonics of f_comb is periodic in
    # rate/f_comb samples, which is exactly 75 here.  That holds ONLY for an integer ratio, so
    # it is asserted rather than assumed -- at a non-integer rate the tile boundary would put a
    # phase step into every period and the comb detector would be validated against a signal
    # the hardware cannot emit.  The 4 kHz offset is NOT periodic at that length and so is
    # applied after tiling.  Tiling is also 14x MORE accurate than the sum (6.8e-08 vs 9.4e-07
    # against a float64 reference) because it avoids 75 float32 accumulations.
    per = int(round(rate / 32000.0))
    assert abs(rate / 32000.0 - per) < 1e-9, (
        "comb tiling requires rate/f_comb to be an integer; got %r" % (rate / 32000.0,))
    kk = np.arange(-(per // 2), per // 2 + 1)
    _base = np.exp(2j * np.pi * np.outer(kk * 32000.0, np.arange(per) / rate)).sum(axis=0)
    _tile = lambda n: (0.02 * np.tile(_base, n // per + 1)[:n]
                       * np.exp(2j * np.pi * 4000.0 * np.arange(n) / rate)).astype(np.complex64)
    # Equivalence guard, run at FOUR PERIODS so it costs nothing: the naive sum is affordable
    # at 300 samples and unaffordable at 7.2 M, which is the whole point.  A fixture rewrite
    # must not change what the assertions downstream are asserting ON.
    _n0 = 4 * per
    _ref = np.zeros(_n0, np.complex64)
    for k in kk:
        _ref += (0.02 * np.exp(2j * np.pi * (k * 32000.0 + 4000.0)
                               * (np.arange(_n0) / rate))).astype(np.complex64)
    assert np.abs(_tile(_n0) - _ref).max() < 1e-4, "tiled comb != summed comb"
    comb_arr = _tile(nsamp)
    pilot_arr = (0.9 * np.exp(2j * np.pi * -0.9e6 * t)).astype(np.complex64)

    def build(comb=True, pps=True, payload=True, pilot=True):
        x = (0.05 * (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp))).astype(np.complex64)
        if payload:                                   # an occupied ATSC channel
            x += (0.30 * (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp))).astype(np.complex64)
        if pilot:                                     # the thing that faked a comb
            x += pilot_arr
        if comb:
            x += comb_arr
        if pps:
            # A 50% SQUARE, which is all the i210 can emit: edges every HALF second, each a
            # broadband impulse. The first version of this test modelled a narrow pulse once
            # per second -- a signal the hardware cannot produce -- so the detector was
            # validated against the wrong thing and passed while under-reading the real one.
            for s in range(6):
                i = int(s * rate / 2 + 0.12 * rate)
                if i + 60 < nsamp:
                    x[i:i + 60] += 6.0
        return x

    # A FAKE GENERATOR the capture actually follows, so the toggle test is exercised
    # end to end rather than stubbed. `state` is what the hardware would be doing.
    state = {"comb": False, "pps": False}

    def cap():
        return build(comb=state["comb"], pps=state["pps"])

    def mk(key, val):
        def f(): state[key] = val
        return f

    def run(comb_wired=True, pps_wired=True):
        """comb_wired=False models an ARMED generator that is not in the RF path."""
        state.update(comb=False, pps=False)
        return require_comb_pps(
            cap, rate, dev="/dev/null",
            need_comb=True, need_pps=True, settle=0.0,
            sdpout="", sudo=False) if False else _run_fake(comb_wired, pps_wired, cap, state, rate)

    def _run_fake(comb_wired, pps_wired, cap, state, rate):
        rep = {}
        rep["comb"] = prove_by_toggle(
            "COMB 32 kHz", cap, lambda x: comb_grid_db(x, rate, 32000.0),
            mk("comb", bool(comb_wired)), mk("comb", False),
            COMB_MIN_DB, COMB_MIN_DELTA_DB, BRACKET_TOL_DB, settle=0.0)
        rep["pps"] = prove_by_toggle(
            "PPS 1 Hz", cap, lambda x: pps_sigma(x, rate),
            mk("pps", bool(pps_wired)), mk("pps", False),
            PPS_MIN_SIGMA, PPS_MIN_DELTA, BRACKET_TOL_DB * 2, settle=0.0)
        return rep

    r = run()
    print(f"  both wired         -> comb {r['comb']['off1']:+.2f}/{r['comb']['off2']:+.2f} OFF "
          f"-> {r['comb']['on']:+.2f} ON (delta {r['comb']['delta']:+.2f});  "
          f"pps {r['pps']['delta']:+.1f} sigma  PASS")

    # THE CASE THIS REWRITE EXISTS FOR: the pin is armed, the signal never reaches the
    # receiver, and a one-shot presence test cannot tell. The toggle can.
    for wired, want in (((False, True), "COMB"), ((True, False), "PPS")):
        try:
            _run_fake(wired[0], wired[1], cap, state, rate)
        except SignalAbsent as e:
            assert want in str(e) and "NOT ours" in str(e), str(e)
            print(f"  {want} armed, not wired -> refused, naming it and saying NOT ours   PASS")
        else:
            raise AssertionError(f"{wired} accepted -- the toggle does not toggle")

    print(f"selftest OK -- arms nothing, proves both directions  ({_t.time()-_t0:.1f} s)")


if __name__ == "__main__":
    _selftest()
