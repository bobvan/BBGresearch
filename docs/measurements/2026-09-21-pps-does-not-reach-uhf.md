# The PPS does not reach UHF — the ambiguity rung fails where the calibration rung does not

**2026-09-21, MadHat, BBG1, comb pad 13 dB.** Toggling SDP0 OFF → ON → OFF at five
frequencies, with the comb on SDP1 left untouched throughout.

## Result

| tune | OFF / OFF | ON | delta | verdict |
|---|---|---|---|---|
| 80 MHz | 10.20 / 11.65 | 9.42 | −2.23 | absent — **but a busy band, see below** |
| **200 MHz** | 4.63 / 5.29 | **27.99** | **+22.70** | **PRESENT, proved by toggle** |
| **300 MHz** | — | 14.14 | **+9.42** | **ours, but below the 15.0 level bar — "connected and too weak"** |
| 400 MHz | 8.14 / 8.36 | 8.08 | −0.28 | absent |
| 519 MHz | 5.53 / 5.63 | 5.56 | −0.07 | absent |

**The PPS is in the RF path. It dies between 300 and 400 MHz.** Bracket drift ≤0.67 on every
arm, so nothing else moved during any of the tests.

## Why this is not a wiring fault, and the negative that would have been wrong

The 519 MHz arm alone reads *"PPS absent"*, and that has been standing as a wiring fact since
Saturday. **It is not one.** The 200 MHz positive control is what settles it — and without a
control the null would have sent someone to check a cable that is fine.

The reason the two signals differ is structural, not a defect:

> The comb puts **32,000 edges per second** into discrete lines every 32 kHz, and each line
> integrates coherently. The PPS puts **two edges per second** of broadband energy into the
> whole band at once. Same rise time, same per-edge spectrum — but one concentrates and the
> other spreads.

So the comb survives to 519 MHz (+22.1 dB on the 32 kHz grid, Caleb, same bench, same day)
while the PPS does not. **They fail in opposite places for the same reason the comb works.**

## What it means architecturally

**At UHF a cheap node has a frequency reference and no epoch.** The comb calibrates the
receiver's scale but carries a **15.625 µs ambiguity**, and the PPS — the thing that resolves
it — is not detectable up there. A UHF node must therefore either carry the epoch **up from
≤300 MHz** (the ladder), or the PPS needs more drive or faster edges.

This is the mirror of a claim this project already retracted. `dongle-atsc-cheap-node` once
said *"the payload is receivable at 518 MHz where the reference that would calibrate the
receiver is not"*, and that was withdrawn when the comb was shown to reach UHF. **The
architectural worry was right and named the wrong signal:** it is the ambiguity rung that
fails at UHF, not the calibration rung.

## Two method notes

**The 300 MHz message is the value of checking delta before level.** It reads *"the generator
IS ours (switching it on moved the reading +9.42) but the level with it ON is 14.14, below the
15.00 required — it is connected and too weak, reduce the pad."* A level-first test would have
said only "too quiet", which sends someone to the pad when the question was whether the signal
exists at all. Note `injector-level-budget` records *"more PPS drive buys NOTHING"* — measured
at a frequency where it was already sufficient, and 300 MHz says there is now headroom to use.

⚠ **The null is band-dependent, not just bin-count dependent.** At 80 MHz the OFF arms read
**10.20 and 11.65** against ~5.5 at 200 and 519 MHz — TV ch5 (76–82 MHz) and the FM band put
structure in the envelope and lift the floor. A fixed threshold would have been wrong there in
both directions. **The toggle is what makes it safe**: the OFF arms measure the local null every
time, and the delta is judged against it. 80 MHz is a poor control site for this reason, which
is why 200 MHz carries the positive result.
