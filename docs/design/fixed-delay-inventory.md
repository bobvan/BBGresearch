# Fixed-delay inventory for absolute calibration — FoB0 and FoB1 (2026-10-06)

**Caleb, at the lead's request; corrected the same evening from the lead's knowledge, NIC driver read back on both hosts.** *Confidence: an inventory of terms, mostly **unmeasured**. Each row says whether it is known,
and how it would be measured.* Companion to `accuracy-budget-shape.md`, whose GNSS row this page expands.

## Why this list exists, and what it is not for

Today bbgnd does not remove geometry: **b**, a clock's per-SigClock constant relative to another clock, is *learned* from a span
where both clocks are GNSS-good. Everything fixed — geometry and every delay below, at both sites — sits inside b and cancels. So
this list **cannot explain a change in b between two spans** (the 10-06 −670 ns question; see the last section). It is what
**absolute** calibration needs: b for a clock that has *never* had a GNSS-good span (indoor, or commissioned under denial). Then b
has to be *built* from these terms instead of learned. That is the indoor case this project exists for.

## The timing chain, split by what the comb cancels

The comb is injected at a point in the RF path. Everything **after** the injection point (pads, combiner, receiver, tuner, DDC,
sample clock, software) is common to the comb and the broadcast signal, so it cancels in the placement, provided the delay is
flat across the passband (row R4). Everything **before** the injection point, and everything on the GNSS side, does not cancel.

| # | term | FoB0 (MadHat) | FoB1 (NewHat) | known? | how to measure |
|---|---|---|---|---|---|
| **G1** | GNSS antenna + LNA group delay | X20P's antenna | F9T's antenna | no — datasheet only | vendor figure; common-view against a calibrated unit bounds the difference only |
| **G2** | GNSS antenna cable | length unrecorded | length unrecorded | **no** | measure length × VF (VF in the datasheet); or TDR with the NanoVNA |
| **G3** | GNSS receiver internal delay and timepulse offset (incl. any cable-delay compensation configured in the receiver) | X20P config | F9T config | config is readable, the delay itself is not | read the receivers' timepulse/cable-delay settings and record them |
| **G4** | PPS cable, receiver → EXTINT/SDP pin | unrecorded | unrecorded | no | length × VF; ns per 20 cm |
| **G5** | EXTTS input latency and quantisation of the NIC | i210 | i210 | 8 ns quantisation known; fixed latency not | `extts-quantization-floor`; a common PPS into both NICs bounds the difference |
| **G6** | one-sample plant delay in the servo | — | F9T, handled in bbgld | yes (design) | — |
| **G-sum** | **FoB0's whole GNSS side vs the lab GNSSDO+** | **−51.3 ± 3.0 ns, MEASURED** (lead, 10-06 ~18:20Z) | — | **yes, as a sum** | bbgld's `gnssdo-pps` comparison arm: the GNSSDO+ PPS on SDP2 (EXTTS ch0, never steered on) against the PHC disciplined from MadHat's own X20P EXTINT. KF bias, EXTINT sign convention (PHC ahead ⇒ negative). It lumps G1–G5 of the X20P chain against the GNSSDO+'s chain plus its cable to SDP2, so it bounds FoB0's GNSS-side sum *relative to the lab reference*, not absolutely. A like arm at FoB1 would need a second reference there ⚠ **Valid as read at 18:20Z only.** At 19:07Z an extts-arm restart mis-centred its window, the KF took one bad edge, and this arm learned −4.79 ms (lead, deploy 2026-10-06r, design lessons §13). Re-read it only after the arm has re-acquired under the new 5σ gate ⚠ **Not a constant across X20P starts (Caleb, 10-11).** Measured edge by edge (`tools/edgediff.py`, PHC cancelled): **−56.7 ns** for the hour before the 03:50Z hot reset and **−35.8 ns** after it, a 20.9 ns step with sub-ns TDEV on both sides. A second hot reset at 12:15Z, from the good state, stepped it again: **−36.1 → −107.4 ns (+71.3 ns)**, so the bias is drawn per start, not per state. The X20P was in navigation mode for those two. Fixed-position time mode at UFO1's surveyed position does not fix it: the switch itself moved the edge 3.2 ns (−107.0 → −110.2), and two fixed-mode hot resets stepped it to **−76.6** and then **−150.7 ns** (−33.6, +74.1 ns). Five starts so far span 115 ns. Quote G-sum per receiver start, and treat an X20P restart as a phase event for anything steered to it. `docs/measurements/2026-10-11-madhat-i210-xo-holdover-stability.md` |
| **W1** | PEROUT edge to the PHC second: START-field convention and the comb epoch | i210 SDP1/SDP0 | i210 SDP1/SDP0 | convention measured (`comb-period-must-divide-one-second`: START = falling edge) | already in the comb_epoch code; same NIC family at both sites, so it cancels between them |
| **W2** | PEROUT pin → injection point cable | unrecorded | unrecorded | no | length × VF; it is a **watermark** delay and does NOT cancel |
| **R1** | antenna → injection point (feedline AHEAD of the injector) | indoor TV antenna, "shorter feedline" (10-05), injected via divider at the receiver end — length unrecorded | combiner at the whip: ≈ 0 | FoB1 ≈ 0; FoB0 no | length × VF; the site's largest unknown on this list |
| **R2** | everything after injection (pads, combiner, tuner, IF filter, DDC) | cancels | cancels | — | — |
| **R3** | retune sample slips | 2 samples per retune, counted | same | **yes** — measured BBG1, confirmed NANO1 (`2026-10-06-tuner-vs-direct-epoch-closure-bbg1.md`) | count retunes per session; never calibrate as a constant |
| **R4** | group-delay difference between where the comb lines and the broadcast energy sit in the passband | per receiver, per tune | same | **no** | the same tick-clean source into both receivers at the PN511 tunes, harmonic phases across the passband (the splitter test) — bound expected at ns |
| **P1** | transmitter → antenna range | antenna position, not host | same | positions not loaded in bbgnd | survey the ANTENNA (not the host); 1 m = 3.3 ns. ⚠ positions are a NEVER row for the public repo — they live outside it |
| **P2** | multipath bias per channel | indoor antenna: large, channel-dependent, wanders (10-06) | whip outdoors: smaller | no | not removable by calibration; reduce by antenna siting or by session-consistency rejection (the ch24 echo) |

*(Amended ~18:30Z: FoB1's NIC is an **i210** (`igb`, read back), not an i226 as first written. TimeHat is the i226. Row G-sum added: the one measured number on this page.)*

**Magnitudes, derived:** cable rows (G2, G4, W2, R1) are ~5 ns per metre at VF 0.66, so tens of ns for ordinary runs. G1 and G3 are
tens of ns. R4 is expected to be ns. **P1 is the one that reaches hundreds of ns** (100 m = 333 ns), and on co-sited towers it is
nearly common to all channels. P2 is the one that wanders.

**What closes the list cheaply, with no bench time:** record the four cable lengths (G2, G4, W2, R1) and the two receivers'
timepulse settings (G3) at each site. That turns five "no"s into "derived to a few ns". P1 needs surveyed antenna positions, kept out
of the repo.

## What changed at FoB0 between b's training span (01:24–11:31Z) and the test (after 12:50Z) on 2026-10-06

For the lead's −670 ns, a change: the rows above are fixed, so only what CHANGED can matter. From the record:

| time (Z) | change | could it move a FoB0 timing term? |
|---|---|---|
| 11:31, 12:47 | NANO1 unplugged and replugged | the timeline is unchanged (the four-retune closure moved 19 ns); delay after injection cancels (R2); gain or ADC state would not shift timing |
| 12:00 → 00:00 | MadHat in CALIBRATE free-run (50 → ~300 ppb) | **yes, if anything leaks rate** (670 ns at 150 ppb is ~4.5 s, about ep0-to-segment) — the lead's leading candidate |
| ~13:05 | X310 powered on, on MadHat's bench | temperature (unlogged); RF: its internal 520/525 MHz lines sit between ch19 and ch24, a level effect, not a delay |
| ~14:10 → | TimeHat SDP0 cable onto MadHat's bench (1.25 MHz for ~8 min in total, 1 Hz otherwise) | its harmonics fall inside the PN511 channels only during the 1.25 MHz windows; not a fixed delay |

Tonight's live b, once MadHat is GNSS-good after 00:00Z, decides between "free-run-specific" and "something at FoB0 changed".
