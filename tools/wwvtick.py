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


def envelope(x, rate, audio_rate=4000.0):
    """AM-demodulate and decimate to an audio rate that still resolves a 5 ms tick."""
    e = np.abs(np.asarray(x)).astype(np.float64)
    k = max(1, int(rate // audio_rate))
    n = (e.size // k) * k
    e = e[:n].reshape(-1, k).mean(axis=1)
    return e - e.mean(), rate / k


def second_profile(e, arate, secs):
    """Per-second tick amplitude: fold to find the tick phase, then score each second."""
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
    else:
        print(__doc__.strip().split("\n")[0])
