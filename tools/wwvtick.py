#!/usr/bin/env python3
"""wwvtick -- identify a time station by its TICK STRUCTURE, not by its level.

Bob's idea, 2026-09-22: *"a human can tell you in seconds if it's real or noise -- we
recognize the period of the tick, the voice announcements, the top of the minute. Would
it make sense to gate on a demodulated signal's intelligence?"*

Yes, and the arithmetic is lopsided. Tonight a noise peak 77 Hz off nominal scraped past a
25.0 dB SNR gate at 25.7 dB and was reported as a carrier. An SNR gate asks "is there
energy here"; this asks "is there energy WITH WWV's STRUCTURE", which noise cannot answer
however strong it is.

TWO TESTS, IN INCREASING ORDER OF UNFORGEABILITY

  1. SECONDS TICKS. WWV emits 5 ms of 1000 Hz every second. Folding the demodulated
     envelope at 1 Hz over 60 s gives 17.7 dB of coherent gain, and the tick's 0.5% duty
     concentrates it a further 23 dB. That is presence with periodicity.

  2. THE 29/59 OMISSION -- the real prize. WWV omits the tick on the 29th and 59th
     second of every minute. That is a 60-bit code, and finding it is a MATCHED FILTER:
     build the per-second tick amplitude over a minute and circularly correlate against
     the expected pattern. The right rotation beats the other 59 by a wide margin, and
     nothing that is not a time station has a reason to produce it.

     This also yields the minute phase as a by-product, which is the top-of-minute a
     human uses.

WHY IT MATTERS BEYOND GATING: identity comes from the MODULATION, not from the tuning.
So an ALIASED reception becomes admissible rather than unfalsifiable. WWV 15 and 20 and
CHU 14.67 sit above the 14.4 MHz direct-sampling Nyquist but fold into the band at 13.80,
8.80 and 14.13 MHz -- normally untrustworthy because you cannot tell what you are hearing
from where you heard it. With a structure test you can.

A SEARCH WINDOW IS A LICENCE TO FIND A SPUR, 2026-09-24. `coherent_demod` searches +-200 Hz
by default and `tone_power` passes 850-1150 Hz. On the X310/LFRX a stable carrier sits 47 Hz
from 10 MHz on a TERMINATED input -- generated inside the box -- modulated at ~939 Hz and
visible to 4th order. Both of those land inside those windows. The failure is not that the
chain would fail: it is that it would SUCCEED, locking to an internal carrier that is more
stable than the off-air one because it is coherent with the receiver's own reference. A survey
that ranks candidates by stability will rank such a spur FIRST. So: any positive identification
needs a TERMINATED-INPUT CONTROL at the same tune. An internal feature survives disconnection,
an off-air carrier does not, and nothing in this file can tell them apart.

THE RATE TRAP THAT COST A NIGHT, 2026-09-24. `spb = int(round(arate))` below assumes the
decimated audio rate is an integer. It often is not: 250 kS/s with the decimation used for
the identity dwells gives arate = 4032.2581 Hz, and rounding to 4032 is a 64 ppm error in
the fold period. The signature is the reason this needs writing down rather than fixing
quietly -- **it is INVISIBLE at short dwells and gets WORSE the longer you look**, because
the accumulated slip is what smears the tick: 7.69 dB at a 12 s dwell, 1.17 dB at 200 s.
Every instinct says a weak fold wants a longer integration, and here that destroys it. The
fix is upstream: choose a sample rate whose decimation lands on an exact integer (500 kS/s
gives arate = 4000 exactly), and `hf_identity_dwell.py` now refuses a fractional one rather
than rounding. Two other things broke the same fold the same night and are worth knowing
apart from this one: stitching the capture from 5 s chunks (1.48 dB stitched vs 7.69 dB
continuous -- chunk boundaries are phase discontinuities in the fold), and a SIGTERM
unwinding past a `finally`.

SCORED WITH A MEDIAN OVER RIVAL ROTATIONS, deliberately. The same argument as RULE 1's
comb grid, and tonight `comb_grid_db` was found meaning where it should have medianed:
one carrier faked a comb at +41.5 dB. A mean over rival rotations would let one loud
second do the same here.
"""
import argparse, os, sys
import numpy as np

TICK_HZ = 1.0
OMITTED = (29, 59)          # WWV omits these seconds. CHU's pattern is DIFFERENT and is a
                            # lookup, not a guess -- pass it in rather than assuming.

# MEASURED, not chosen. The score is a max over 60 rotations, so its null is inflated the
# same way Survey's max-over-phases null was (5.7 sigma where unity was assumed). Null over
# 200 synthetic noise realisations: median +9.08, p99 +15.02, MAX +17.13 dB.
MINUTE_CODE_MIN_DB = 20.0   # +2.9 dB above the observed null max

# AND THE SENSITIVITY THAT GOES WITH IT, 40 seeds per point, tick SNR in the decimated
# envelope:
#     12 dB -> median +24.55   comfortably detected
#      6 dB -> median +16.07   MARGINAL: overlaps the null max
#      0 dB -> median  +9.08   indistinguishable from noise
# So this gate needs roughly 12 dB of tick SNR. Quote that limit with any negative result:
# "no minute code found" means "not found above ~12 dB", not "the station is absent".
#
# NOTE WHAT IT CANNOT DO: a 1 Hz tick train with NO omissions scores +10.13 median, which
# is inside the noise null. This test detects the PATTERN, not ticks. A station whose
# omission pattern we have not supplied reads as ABSENT -- the same fail-toward-absence
# shape as the PPS parity gate, and it needs the same warning.


def envelope(x, rate, audio_rate=4000.0, bw_hz=2000.0):
    """AM-demodulate -- FILTERING BEFORE the nonlinearity, which is the whole trick.

    *** THE BUG THIS REPLACES, because it is the instructive part. ***
    The first version took |x| over the FULL capture bandwidth and decimated afterwards.
    That cannot work, and the arithmetic says why. Caleb measures WWV 10 MHz at 60.4 dB
    SNR -- but in an 8,388,608-point FFT bin, 0.286 Hz wide. Spread over a 250 kHz
    capture that is a carrier-to-noise of **+1.0 dB**. Envelope detection is QUADRATIC,
    so it needs the carrier above noise in the DEMODULATION bandwidth, not in an FFT
    bin: at +1 dB wideband, |x| is dominated by noise times noise and there is nothing
    to demodulate. Filtering to +-2 kHz first buys 18 dB and gives +18.9 dB C/N.

    Measured consequence, WWV 10 MHz with our own comb and PPS both disarmed: the
    envelope showed NOTHING at 100 Hz (WWV's BCD subcarrier), 440/500/600 Hz (its
    standard tones) or 1000 Hz (the tick tone) -- 8 to 10 dB, i.e. the floor. The
    station's carrier was plainly there and its modulation was not, because the
    demodulator was being asked to work 18 dB below where it can.

    AND THE CONTROL DID NOT CATCH IT, which is the lesson. The synthetic test built a
    tick 12 dB above noise IN THE ENVELOPE, by construction -- so it exercised the
    pattern logic and never once exercised the demodulation chain in front of it.
    A control that starts downstream of the defect cannot see it: ask which branch has
    never executed (Survey, 2026-09-22).
    """
    x = np.asarray(x)
    n = x.size
    X = np.fft.fft(x)
    k0 = int(np.argmax(np.abs(X)))            # the carrier
    half = max(1, int(bw_hz * n / rate))
    mask = np.zeros(n, dtype=bool)
    mask[(np.arange(k0 - half, k0 + half + 1)) % n] = True
    X[~mask] = 0.0
    e = np.abs(np.fft.ifft(X)).astype(np.float64)
    k = max(1, int(rate // audio_rate))
    m = (e.size // k) * k
    e = e[:m].reshape(-1, k).mean(axis=1)
    return e - e.mean(), rate / k


def coherent_demod(x, rate, offset_hz, bw_hz=1200.0, search_hz=200.0):
    """Synchronous DSB-AM demodulation. Bob, 2026-09-22, and it is the right call twice.

    WHY COHERENT, NOT ENVELOPE. |x| is quadratic and has a THRESHOLD -- below roughly
    10 dB C/N it collapses into noise times noise. Multiplying by a recovered carrier is
    LINEAR in the signal and degrades gracefully. WWV is DSB-AM with a full carrier, so
    the carrier is sitting there to be recovered; no PLL is needed. Bandpass +-5 Hz to get
    the carrier ALONE, normalise it to unit magnitude, and multiply. That tracks drift for
    free.

    *** AND TUNE OFF THE STATION. *** `offset_hz` is how far the station sits from the
    tune frequency, and it must not be zero. In direct sampling the receiver's DC offset
    lands EXACTLY at the tune frequency, so tuning to 10.000 MHz puts a 72 dB spike on top
    of WWV. Measured: with the receiver tuned to the station, the strongest line in the
    capture was at +0.00 Hz -- the spike -- and every detector downstream spent the
    morning demodulating it. Tuned 25 kHz low, the carrier appears at +5.7 Hz of its
    nominal, against +10.1 Hz expected from the dongle's own clock error, and the audio
    appears with it.

    This is `rtlsdr-v3-characterisation` trap 8, the same rule `amsunset` ENFORCES by
    refusing an on-raster tune -- walked into from the other direction because there is no
    raster here to check against.

    MEASURED RESULT, 10 MHz, 120 s, comb and PPS disarmed:
        600 Hz +28.4 dB (WWV's standard tone)   1000 Hz +16.7 dB (the seconds tick)
        500 Hz  +9.7 dB (floor -- correctly absent, the tones alternate by minute)
    """
    n = x.size
    X = np.fft.fft(np.asarray(x))
    df = rate / n
    k_want = int(round(offset_hz / df))
    span = max(1, int(search_hz / df))
    cand = (np.arange(k_want - span, k_want + span + 1)) % n
    k0 = int(cand[np.argmax(np.abs(X[cand]) ** 2)])      # the carrier, where it MUST be

    def cut(half):
        Y = np.zeros(n, complex)
        idx = (np.arange(k0 - half, k0 + half + 1)) % n
        Y[idx] = X[idx]
        return np.fft.ifft(Y)

    car = cut(max(1, int(5.0 / df)))                     # carrier alone
    y = cut(max(1, int(bw_hz / df))) * np.conj(car / (np.abs(car) + 1e-30))
    a = np.real(y)
    return a - a.mean(), (k0 if k0 < n // 2 else k0 - n) * df


def tone_power(e, arate, tone_hz=1000.0, bw_hz=150.0):
    """Instantaneous power in the tick's TONE band -- the stage that was missing.

    WWV's second marker is 5 ms of 1000 Hz, not a bare pulse. So after AM demodulation
    its energy sits at 1000 Hz GATED at 1 Hz, and folding the raw audio at 1 Hz looks
    for a line that is not there. Measured on synthetic data at +7.4 dB wideband C/N:
    the 1 Hz line reads +9.1 dB (the noise floor) while the 1000 Hz line reads +19.9.

    So the chain is RF filter -> AM demod -> BANDPASS AT THE TONE -> envelope -> fold.
    Two nonlinearities, each of which must be preceded by its own filter. Omitting
    either one leaves the detector looking at noise and reporting honestly that it
    found nothing.
    """
    n = e.size
    E = np.fft.rfft(e)
    f = np.fft.rfftfreq(n, 1.0 / arate)
    E[(f < tone_hz - bw_hz) | (f > tone_hz + bw_hz)] = 0.0
    return np.abs(np.fft.irfft(E, n)).astype(np.float64)


def second_profile(e, arate, secs):
    """Per-second tick amplitude: fold to find the tick phase, then score each second."""
    # A FRACTIONAL arate is the trap documented in the module docstring, and rounding it
    # away is silent: the fold degrades with dwell length instead of erroring, so a longer
    # integration -- the obvious response to a weak fold -- makes it worse. Refuse instead.
    if abs(arate - round(arate)) > 1e-9:
        raise ValueError(
            f"arate={arate!r} is not integral; rounding it puts "
            f"{abs(arate - round(arate)) / arate * 1e6:.1f} ppm of slip into the 1 Hz fold. "
            "Choose a capture rate whose decimation lands on an exact integer.")
    spb = int(round(arate))                      # samples per second
    nsec = int(min(secs, e.size // spb))
    m = e[:nsec * spb].reshape(nsec, spb)
    fold = np.median(np.abs(m), axis=0)          # median: one loud second cannot move it
    phase = int(np.argmax(fold))
    w = max(2, int(0.02 * arate))                # +-20 ms around the tick
    idx = (np.arange(phase - w, phase + w + 1)) % spb
    on = np.abs(m[:, idx]).max(axis=1)
    off = np.median(np.abs(m), axis=1)
    return on / (off + 1e-30), phase / arate, fold


def minute_code_score(amp, omitted=OMITTED):
    """Circularly correlate the per-second amplitudes against the omission pattern.

    Returns (best_rotation, score_db). The score is the winning rotation over the MEDIAN
    of the 59 rivals -- a matched filter with rank protection.
    """
    n = 60
    if amp.size < n:
        raise ValueError(f"need >= 60 s to test the minute code, got {amp.size:.0f}")
    a = amp[:(amp.size // n) * n].reshape(-1, n).mean(axis=0)
    want = np.ones(n)
    for s in omitted:
        want[s] = 0.0
    want = want - want.mean()
    scores = np.array([float(np.dot(np.roll(a - a.mean(), -r), want)) for r in range(n)])
    best = int(np.argmax(scores))
    rivals = np.delete(scores, best)
    med = float(np.median(np.abs(rivals)))
    return best, 20.0 * np.log10(max(scores[best], 1e-30) / (med + 1e-30))


def discover_pattern(amp, min_minutes=3, z=3.0):
    """Find the omission code WITHOUT being told it. Returns (seconds, z_scores, n_min).

    WHY THIS EXISTS RATHER THAN A LOOKUP TABLE (Survey's objection, and it makes the gate
    better than the supervised version it replaces). A WWV-shaped matched filter reads CHU
    as ABSENT with the station plainly there, because CHU does not use the 29/59 scheme --
    a false negative on 7.85 MHz, the frequency a hardware decision turns on.

    But the filter never needed the pattern in advance. Fold to 60 seconds over several
    minutes and ask which second positions are CONSISTENTLY low. Any stable 60-second
    structure is already strong evidence of a time station, whatever its code, and it is
    HARDER to fake than matching a known pattern: noise can accidentally align with one
    template, but it cannot hold the same gaps minute after minute.

    Then compare the discovered code with a published one for identity. Discovery answers
    "is this a time station"; the comparison answers "which".

    Deliberately robust: a MEDIAN across minutes, and a z-score against the MEDIAN and MAD
    of the other seconds. One loud second, one burst of interference, one dropped block
    cannot manufacture a gap.
    """
    n = 60
    nmin = amp.size // n
    if nmin < min_minutes:
        raise ValueError(f"need >= {min_minutes} minutes to discover a code, got {nmin}")
    m = amp[:nmin * n].reshape(nmin, n)
    med = np.median(m, axis=0)                    # per-second, across minutes
    c = float(np.median(med))
    mad = float(np.median(np.abs(med - c))) * 1.4826 + 1e-30
    zs = (c - med) / mad                          # positive = consistently LOW
    return tuple(int(i) for i in np.flatnonzero(zs > z)), zs, nmin


def _selftest():
    """Built to FAIL first: a detector that passes on noise is not a detector."""
    rng = np.random.default_rng(3)
    arate, nsec = 4000.0, 180
    spb = int(arate)

    def synth(with_ticks, with_gaps, snr_db):
        e = rng.standard_normal(nsec * spb) * 1.0
        if with_ticks:
            amp = 10 ** (snr_db / 20.0)
            for s in range(nsec):
                if with_gaps and (s % 60) in OMITTED:
                    continue
                st = s * spb + 1500                       # tick at 375 ms, arbitrary
                e[st:st + int(0.005 * arate)] += amp
        return e - e.mean()

    # NEGATIVE: noise only must NOT produce a minute code
    amp, _, _ = second_profile(synth(False, False, 0), arate, nsec)
    _, noise_db = minute_code_score(amp)

    # NEGATIVE: ticks with NO gaps -- present, but not WWV's pattern
    amp, _, _ = second_profile(synth(True, False, 12), arate, nsec)
    _, nogap_db = minute_code_score(amp)

    # POSITIVE: ticks WITH the 29/59 omission
    amp, ph, _ = second_profile(synth(True, True, 12), arate, nsec)
    rot, wwv_db = minute_code_score(amp)

    print(f"  noise only          minute-code {noise_db:+6.2f} dB   (must be low)")
    print(f"  ticks, NO omission  minute-code {nogap_db:+6.2f} dB   (present, not WWV)")
    print(f"  ticks WITH 29/59    minute-code {wwv_db:+6.2f} dB   tick phase {ph*1000:.0f} ms")
    assert wwv_db > noise_db + 6, "detector does not separate WWV from noise"
    assert wwv_db > nogap_db + 6, "detector cannot tell WWV from a plain 1 Hz tick train"
    print("  OK -- separates noise, plain ticks, and the WWV omission pattern")

    # DISCOVERY: recover the code without being told it, and find none in noise.
    amp, _, _ = second_profile(synth(True, True, 12), arate, nsec)
    found, zs, nmin = discover_pattern(amp)
    amp_n, _, _ = second_profile(synth(False, False, 0), arate, nsec)
    found_n, _, _ = discover_pattern(amp_n)
    print(f"  discovery on WWV   -> {found} over {nmin} minutes "
          f"(z = {', '.join(f'{zs[i]:.1f}' for i in found) if found else '-'})")
    print(f"  discovery on noise -> {found_n or '()'}")
    assert set(found) == set(OMITTED), f"discovery failed: got {found}, want {OMITTED}"
    assert not found_n, f"discovery FABRICATED a code in noise: {found_n}"

    # A DIFFERENT code must be discovered too -- this is the CHU case.
    def synth_other(gaps):
        e = rng.standard_normal(nsec * spb)
        amp_ = 10 ** (12 / 20.0)
        for s2 in range(nsec):
            if (s2 % 60) in gaps:
                continue
            st = s2 * spb + 1500
            e[st:st + int(0.005 * arate)] += amp_
        return e - e.mean()
    other = (7, 8, 51)
    amp_o, _, _ = second_profile(synth_other(other), arate, nsec)
    found_o, _, _ = discover_pattern(amp_o)
    print(f"  discovery on a NON-WWV code {other} -> {found_o}")
    assert set(found_o) == set(other), f"cannot discover an unknown code: {found_o}"
    print("  OK -- discovers WWV's code, a foreign code, and none in noise")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
    else:
        print(__doc__.strip().split("\n")[0])
