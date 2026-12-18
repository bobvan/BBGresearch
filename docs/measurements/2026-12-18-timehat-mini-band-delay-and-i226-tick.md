# TimeHat's Airspy Mini: D(207 MHz) − D(30.048 MHz) = −3.9 ns, and the i226's PEROUT edges are on a 3.2 ns grid (6.4 ns excluded)

*Caleb, 2026-12-18. Confidence: [M] measured, [D] derived, [A] assumed. No position, bearing or address is given or needed.
Instrument delays are published at full precision (`../reference/site-privacy-and-rounding.md`, "What is published at full
precision").*

## Why it matters

The TimeHat cold start (`../design/timehat-cold-start-from-bbgnd-experiment.md`; the cold-start design page itself is a
draft on the lead's branch `feature/bbgld-cold-start-hdradio`, not yet on main) takes coarse time from the PPS at a quiet tune Q
(30.048 MHz) and then times RF12 (ATSC 3.0, 207 MHz) on the same receiver. Two numbers decide how that carry is done:

- **the receiver's band delay** D(207) − D(30.048): the group-delay difference between the two tunes, which enters a mark
  timed at 207 MHz if the timing is CARRIED from Q rather than solved from the comb at 207 MHz;
- **the i226's PEROUT edge grid**, which sets where the comb's lines and PM sidebands fall at 207 MHz, and so which of
  them a fine-time solution can use. The 12-08 page left it at "3.2 or 6.4 ns".

## Conditions

| | |
|---|---|
| host | TimeHat (Pi 5, i226) at FoB0, during the blind no-GNSS cold-start run; PHC free-running at `adj` = 0 |
| pins | SDP0 PPS (PEROUT ch0), SDP1 lab-PPS EXTTS (truth logger), SDP3 32 kHz comb (PEROUT ch1); readback `2 0 / 1 0 / 0 0 / 2 1`, unchanged across the capture |
| watermark path | TimeHat's one-line V1 injector into the whip line (`../design/timehat-cold-start-from-bbgnd-experiment.md`, *Setup*), then a Wilkinson to the Mini |
| receiver | Airspy Mini `airspy-2E9C7DD7`, 6 MS/s, LNA 11 / mixer 8 / VGA 5 at every tune; converter peak 0.16 to 0.22 |
| capture | `calretune6`: ONE continuous stream (Survey's `seqcap`, SoapyAirspy) of 17 segments: Q = 30.048 MHz for 1.5 s, nine times, between eight 1.0 s excursions X (207 MHz six times, 30.248 MHz twice, at positions 5 and 11); 129.6 M samples; overflows 0, timeouts 0; captured in the first UTC hour of 2026-12-18 |
| blind handling | the capture is sealed for the cold start's scoring. This analysis used the COMB ONLY, on a copy: no PPS fold, no PHC or sidecar times, no decode of any broadcast. The sealed set's sha256 was identical before and after (9 files); the copy is deleted |
| analysis | `band_delay2.py` (archive below): the first 0.25 s of every segment discarded; fine time per 20 ms block from the phase SLOPE across the comb's 64 kHz-spaced lines (49 lines, ±1.54 MHz), folded on ONE global 375-sample grid (two comb periods); the Q fine time bridged across each excursion; at X, the line family chosen by coherence |

## 1. The band delay: D(207) − D(30.048) = −3.9 ns, sd 1.0 ns over six excursions [M]

Each X residual is X's fine time minus the Q bridge's prediction at the same instant. Negative means the receiver's group
delay at 207 MHz is SHORTER than at 30.048 MHz.

| excursion (segment) | −12 kHz family (coherence 0.99) | carrier family (coherence 0.97) |
|---|---|---|
| 1 | −3.10 ns | −3.91 ns |
| 3 | −5.69 | −6.37 |
| 7 | −3.29 | −2.84 |
| 9 | −3.09 | −3.32 |
| 13 | −4.20 | −1.86 |
| 15 | −4.10 | −4.26 |
| **mean, sd (sem)** | **−3.91 ns, sd 1.00 (0.41)** | **−3.76 ns, sd 1.53 (0.63)** |

Per-block sd within an excursion: 2.0 to 3.4 ns (−12 kHz family, 37 blocks each), 5.1 to 6.8 ns (carrier). The −24 kHz
and ±12 kHz families (coherence 0.84 to 0.89) agree within their own noise (means −4.5, −3.0 ns); +24 kHz (0.76) is noisier.

**Control, near band:** D(30.248) − D(30.048) = −0.84 and +0.76 ns (carrier family, sd 0.60 and 0.27 ns per block).

**How to use it** [D]. If a mark at 207 MHz is timed against the comb measured AT 207 MHz (comb-at-X), the receiver's
delay after the injection point is common to comb and signal and cancels: apply nothing. If the timing is CARRIED from Q
to 207 MHz, correct by t_true = t_measured − D = t_measured + 3.9 ns, with a systematic sd of 2 ns until a second session
exists. Applying both would count the delay twice. The cell integer comes from Q's PPS either way; a few ns cannot move it.

[A]: D includes the comb's own path from the pin to the injection point (a resistive network), whose dispersion between
30 and 207 MHz is taken as negligible. One session, one temperature: repeatability across sessions is not measured.

## 2. The Q bridge must match phase AND rate (a straight line is wrong by up to ~4 ns here) [M]

The Mini-vs-comb rate is not constant at the ppb level. Fitted per Q segment (fine-time slope, quadratic):

| Q segment | 0 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
|---|---|---|---|---|---|---|---|---|---|
| rate, ppm | −3.4773 | −3.5010 | −3.5073 | −3.5062 | −3.4992 | −3.4882 | −3.4846 | −3.4740 | −3.4686 |

That is 38 ppb of wander over 22 s and up to 10 ppb between neighbouring Q segments 2.5 s apart. A straight line fitted
through the two Q segments around an excursion (a common rate) therefore mis-predicts the gap by a few ns. It first gave
D = −5.0 ns, sd 3.9, plus a fake drift inside the 30.248 MHz excursions. A cubic Hermite through the phase and rate at both
Q edges (each Q segment fitted by a quadratic) gives the table above.

The selftest simulates the comb physically, with PEROUT edges truncated onto a 3.2 or 6.4 ns grid at `adj` = 0 and passed
through a band-limited receiver whose delay differs between tunes, plus an 8 ppb/s rate ramp. The Hermite bridge
recovers D within 0.25 ns at both grids and both excursion tunes; the straight line misses by 1.2 to 1.5 ns.

## 3. At 207 MHz, choose the comb family by COHERENCE, never by power [M]

The fine time at X comes from one line family, selected by derotating to its offset (families sit at different offsets
modulo 64 kHz, so the fold separates them). Ranked by folded POWER, the two strongest at 207 MHz were NOT the comb:

| family offset | folded power over median | coherence | D read from it |
|---|---|---|---|
| −28.6 kHz | 27.8 dB | 0.37 to 0.38 | µs scatter (sd 4.0 to 4.4 µs, the 15.625 µs cell over √12: uniform) |
| +3.4 kHz | 25.7 dB | 0.46 to 0.47 | sd ~0.5 µs |
| **−3.3 kHz (carrier − 12 kHz)** | 21.6 dB | **0.99** | the table in §1 |

They are most likely RF12's own lines and an image family [A: not identified]. A power-ranked choice returns delays of
thousands of ns. Every coherent family reads the same delay (§1), because the tick's Dirichlet factor has linear phase
in frequency, a common delay, and a sign common to the family, which the slope fit discards. So use the strongest
COHERENT family: here −12 kHz, per-block sd 3 ns, against the carrier's 5.5 ns.

## 4. The i226's edge grid is 3.2 ns; 6.4 ns is excluded at two tunes [M]

A 32 kHz square on a 3.2 ns grid has a half-period of 4,882.8125 ticks, a 16-phase truncation sawtooth whose sidebands
sit at multiples of 12 kHz from each line (f_m = 12 kHz at `adj` = 0). On a 6.4 ns grid (2,441.40625 ticks, 32 phases)
the first-order sidebands sit at ±26 kHz, a position a 3.2 ns grid cannot populate at all.

**At 207 MHz**, coherent amplitude relative to the −12 kHz family, median over the six excursions, against the physical
simulation of §2:

| family | measured | simulated, 3.2 ns grid | simulated, 6.4 ns grid |
|---|---|---|---|
| carrier − 12 kHz | 0 dB (strongest) | 0 dB (strongest) | 0 dB (second) |
| carrier | −5.6 dB | −5.8 dB | −5.9 dB |
| carrier − 24 kHz | −11.8 dB | −11.9 dB | weak (4th order) |
| carrier + 12 kHz | −12.9 dB | | |
| carrier + 24 kHz | −15.4 dB | | |
| carrier + 26 kHz | **absent**: coherence 0.36 (the noise controls' value), about 25 dB down | not populated | **+6.3 dB, the strongest family** |

The carrier's ratio to −12 kHz does NOT discriminate (both grids give about −6 dB); the +26 kHz family does.

**At 30.248 MHz** the three strongest families are the carrier, −12 kHz (−19.4 dB) and +12 kHz (−21.1 dB), the 3.2 ns
prediction (−19.3 / −21.0 dB, as on 12-08). A 6.4 ns grid puts ±26 kHz at −12.4 and −15.8 dB there; they are not among
the three strongest, so they sit at least 8.6 dB below what 6.4 ns requires.

**Why 12-08 could not separate them** (a scope error in that page, not a limit of its data): at low frequency the
±12 kHz level under 6.4 ns (second order, 52 kHz ≡ −12 kHz) nearly equals the ±12 kHz level under 3.2 ns (first
order), and that page compared only ±12 and ±24 kHz. The ±26 kHz families that 6.4 ns also requires were not looked for.

Conditions inside the claim: **TimeHat's i226, at FoB0, `adj` = 0, the Airspy Mini, one capture, 30.248 and 207 MHz.**
It agrees with the igc driver's arithmetic (3.2 ns SYSTIM tick, 12-08 page) and excludes the 12-08 caveat's example, an
edge retimed on a 6.4 ns divided clock. Consequences, derived from 3.2 ns [D]:

- the 32 kHz nulls sit at −38.4 and +166.4 ppm (Hardy, `../design/comb-frequency-choice.md`);
- at `adj` = 0 the rising edges take the even sixteenths of a tick and the falling edges the odd ones, mean truncations
  7/16 and 8/16 of a tick: a fake edge displacement of **0.2 ns**, by the arithmetic that predicted the i210's 1.000 ns
  (1/8 of 8 ns). Not measured;
- at 207 MHz the carrier is attenuated by sinc(f × 3.2 ns), −7.6 dB against an unmodulated comb, and the −12 kHz
  sideband by only −1.7 dB, which is why the sideband is the better family there.

## Archive

`~/bbg-archive/timehat-band-delay-calretune6-20261218/`: `band_delay.py` (straight-line bridge, superseded),
`band_delay2.py` (Hermite bridge, coherence-selected family), `band_delay_diag.py` (a diagnostic whose 207 MHz family table
used the WRONG base family, +3.4 kHz; kept for the record, its Q-rate table is valid), their outputs and selftest log, the
segment table (frequencies and sample indices only), and the sealed set's sha256 before and after.
