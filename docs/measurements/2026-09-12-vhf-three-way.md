# VHF three-way on the ATSC ch10 pilot — frequency closes, timing does not

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** Where this page sets its result "alongside WWV at 10 MHz": that 10 MHz carrier is unverified as WWV; presumed the laboratory carrier. This page's own VHF result does not depend on it. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**2026-09-12.** Splitter moved to the WBX-120 on RX2; both receivers now tuned (WBX and
R820T2), the first configuration where the X310 has an LO of its own. Target is the ATSC
ch10 8VSB pilot at 192 309 440.559 Hz, whose transmitter is GNSS-locked and therefore serves
as external truth. Reference is still the M600 GPSDO, for comparability with the HF runs.

## Frequency: closes, on a carrier 19× higher than WWV

| | measured | vs the GNSS-locked transmitter | per-rep sd |
|---|---|---|---|
| X310 + GNSS | 192 309 440.5140 Hz | −0.045 Hz (**−0.23 ppb**) | 0.062 Hz |
| RTL-SDR + comb only | 192 309 440.5592 Hz | **+0.0002 Hz (+0.00 ppb)** | 0.819 Hz |
| RTL − X310 | | +0.045 Hz (+0.23 ppb) | |

A dongle calibrated by nothing but the injected comb lands on a broadcast carrier's known
frequency to **0.0002 Hz at 192 MHz**. That is a second independent external-truth closure
alongside WWV at 10 MHz, at a frequency 19× higher, and it is the third time the comb
calibration has come out unbiased against a reference this lab does not control.

The dongle's per-rep scatter is 13× the X310's, which is the expected consequence of a 48 dB
pilot read through a cheap tuner against a GPS-disciplined instrument — the *mean* is what
external truth tests, and the mean is exact.

## Timing: does not resolve at VHF, for a reason already predicted

| | result |
|---|---|
| pilot period | **5.20 ns** |
| scatter pure chance would give (uniform over one period) | 1.50 ns |
| RTL vs X310-GNSS | −0.08 ± **1.25 ns** (n=14) |
| RTL vs X310-comb | +1.85 ± 1.43 ns |

At 1.25 ns against a 1.50 ns chance level with n=14, the measurement sits about 1 σ below
uniform — **not distinguishable from random**. This is not a receiver limitation and not a
surprise: the results matrix already recorded that the comb's VHF epoch jitter (8.1 ns)
**exceeds one carrier period (5.20 ns)**, so the phase difference is randomised however good
the carrier is. Confirmed rather than discovered, but now measured.

**The X310's pulse detection is also unreliable up here.** Its comb-vs-GPS epoch, which is
measured directly in samples and is unambiguous, landed on the correct +1835 ns (matching the
DDC group delay at 12.5 MS/s) in only about 4 of 14 reps; the rest found noise at +17, +64,
+95 and +111 µs. Pulse significance was 8–16 σ.

Interestingly the pulse is *stronger* at VHF than at 10 MHz — 17–25 σ in a clean-window test
against 7 σ at 10 MHz — because the WBX brings 28 dB of gain and, for the first time all
night, the antenna matches the band. Stronger, but still not reliable enough to pick a cell.

## Two consequences

**The ladder's intermediate rungs are not optional at VHF.** Getting from a comb whose epoch
is good to ~8 ns onto a 5.2 ns carrier cannot be done in one step. That was an inference from
a single earlier measurement; it is now a direct observation with the full three-way in place.

**Both receivers now need the comb's common-mode phase.** With the WBX the X310 is a tuned
receiver like the dongle, so its LO phase must be removed the same way. The "new column"
flagged when the matrix was first drawn is real: DDC-at-zero and tuned are materially
different techniques and should not be folded together.

## Caveat on the reference

**CORRECTED 2026-09-12.** An earlier version of this section claimed the PHC runs on an
independent M8T and therefore that our data bounds the M600's drift. **There is no M8T.**
The M600's PPS feeds both the X310 and SDP2, so the comb and the X310 share one reference.

That changes the reading in both directions. Our results are **immune** to the M600's
absolute quality, because it is common-mode and cancels — a ~5 ns/s wander on the M600 would
move both arms together and leave every difference here untouched. But by the same token
these measurements say **nothing** about the M600, and cannot bound the drift seen on the
scope. What the "comb vs GPS" figures actually measure is the PHC's servo tracking its own
reference. An SXT-D swap would test the reference; only a second, independent GNSS source
can do that.

> ⚠ **The last clause EXPIRED THE NEXT DAY — note added 2026-10-01.** When this page was
> written the reference was the M600, so an SXT-D swap genuinely *would* have been a second,
> independent source: **the page was correct on 2026-09-12 and aged into falsity on 09-13**,
> when the **GNSSDO+** replaced the M600 ([[lab-references]]). And **SXT-D is SparkPNT's name
> for that same unit** — SparkFun launched it as the GNSSDO+, SparkPNT later rechristened it
> (Bob, 2026-10-01; GLOSSARY, *The bench*). So the swap now compares the reference **with
> itself** and would pass. **The measurement above is unaffected; only the recommendation is.**
>
> ⚠ **This is a RESULT doc that went stale, which CLAUDE.md says cannot happen** (*"a result
> doc carries its conditions and cannot go stale; a state doc asserts current truth and goes
> stale silently"*). The exception names the perishable sentence in every result doc: **a
> forward-looking RECOMMENDATION is a state claim wearing a result doc's clothes.** The result
> here still holds; the next clause did not. Credit: Caleb, 2026-10-01 — and it is worth more
> than the SXT-D fact itself, because it says which sentences to re-read when conditions move.
