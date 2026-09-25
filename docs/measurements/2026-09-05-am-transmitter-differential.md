# AM transmitter-to-transmitter stability

**2026-09-05.** 882 captures over **4.90 daytime hours**. First measurement of how well
AM broadcast transmitters hold frequency relative to each other — the rung the flight
bootstrap depends on.

## Method

All eight carriers are captured in **one 2.048 MHz window**, so they share the receiver's
local oscillator and converter clock exactly. The receiver's own error therefore
**cancels by construction** in any pairwise difference of fractional frequency. That is
what makes the measurement possible with a free-running receiver at all.

| | |
|---|---|
| Receiver | RTL-SDR, direct sampling, Q branch |
| Antenna | VHF dipole — roughly λ/400 at 720 kHz |
| Capture | 4.19 s, 20 s cadence |
| Estimator | Jacobsen interpolation on a single long transform |

## Result — no two share a reference

Pairwise Allan deviation floors span **3.19e−9 to 1.96e−8, a ratio of only 6.1×**. A pair
sharing a reference would sit orders of magnitude below the rest, not a factor of six. Same
answer as FM.

Five usable carriers held **0.012–0.082 ppm** with drift of −0.006 to −0.054 ppm/h — far
better than the ±20 Hz (±20 ppm at 1 MHz) regulatory tolerance would suggest.

**Which carriers** *(added 2026-09-25 — this page recorded the statistics without ever naming
the stations, so the measurement could not be repeated or extended from it)*:

| | channels (kHz) |
|---|---|
| **usable** | **670 · 720 · 780 · 1110 · 1160** |
| excluded, peak-jumping | **890 · 1000 · 1200** |
| and 1200 sits **+90.9 ppm (109 Hz)** off nominal | may not be a broadcast carrier at all |

The **median pairwise ADEV is 1.3×10⁻⁸**, which is the figure the correction-latency table below
is derived from. At 1000 kHz the two occupied histogram bins sit at **+9.7 Hz and +885.0 Hz**.

## What the stability buys: correction latency

Time error grows as ADEV × τ, and the budget is half a carrier cycle, because that is what
fixes the integer.

| Rung | Half cycle | Corrections must be younger than |
|---|---|---|
| **AM 600 kHz** | 833 ns | **~66 s** |
| FM 100 MHz | 5 ns | 0.4 s |
| VHF 162 MHz | 3.09 ns | 0.2 s |

Measured FM differential is 157 ns at τ = 100 s, tolerating only ~3.2 s. **AM tolerates
roughly an order of magnitude more correction age than FM** — precisely the property wanted
from a cold-start bootstrap rung, and independent support for fixing the integer on AM
before climbing.

## 37% of the band was lost to co-channel interference

Three of eight carriers were excluded for peak-jumping. One is provable rather than
inferred: a histogram of 882 peak positions at 1000 kHz has **exactly two occupied bins**,
875 Hz apart, with 778 captures landing on the wrong signal. A single transmitter cannot do
that — it is a second signal inside the search window, arriving from another bearing.

A further carrier sits 109 Hz off nominal, well outside the ±20 Hz tolerance, so it may not
be a broadcast carrier at all.

**This is the measured argument for a second, orthogonal AM rod**: orientation diversity
recovers carriers lost to interference arriving from a different direction.

## Correction, same session

An earlier analysis of this run concluded the measurement was **SNR-limited**, on the
strength of a correlation between per-carrier scatter and SNR of **−0.989**, and recommended
better antenna hardware before the question could be answered.

**That was wrong.** The dominant error was the frequency estimator, not the antenna. It
mixed each carrier to baseband and fitted a phase slope after decimating with a block mean —
which does not reject AM **modulation sidebands**, and in an AM broadcast signal those *are*
the signal. The phase fit was tracking audio. Replacing it improved precision by 2000× to
35000×, against the ~16× that the longer capture and better interpolator alone predict.

A broken estimator still degrades with signal-to-noise, so the correlation was real but did
not mean noise was the fundamental limit. **A tight correlation with a plausible cause is
not proof of that cause**, especially when the alternative is a fault in one's own code. The
tell was there and was explained away: one carrier showed 275 ppm of scatter at the same
signal-to-noise where another gave 24 ppm. **An outlier that breaks an otherwise monotonic
pattern is a bug signature.**
