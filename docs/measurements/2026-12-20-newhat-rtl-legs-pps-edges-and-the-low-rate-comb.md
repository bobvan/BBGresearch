# NewHat's RTL legs and the watermark: no PPS on NESDR1's leg, a symmetric PPS on BBG0's, comb lines past Nyquist at 2.048 MS/s, and BBG0's comb at FM

*Caleb, 2026-12-20. Confidence: [M] measured, [D] derived, [A] assumed. NewHat at FoB1, the version-1.0 resistive injector
(50 Ω combiners and splitters), the i210's SDP0 = 1 Hz PPS and SDP1 = 32 kHz comb, read `2 0` / `2 1` before and after
every capture below and never touched (NewHat is in daemon mode). Two RTL-SDRs in tuner mode: NESDR1 (NooElec SMArt v5,
the whip leg U) and BBG0 (RTL-SDR Blog V3, the 72 cm whip leg L). Levels are dB over the capture's own floor; times are
the watermark's own timing or differences between tunes of one receiver; no position, no absolute time.*

These are the measurements behind four changes to the watermark solution (`src/bbg/wms.py`, branch
`feature/wms-u8-reader`, b16b0d1), and behind route (a′) in `docs/design/chicago-metro-network.md`.

## 1. NESDR1's leg carries no PPS at any tune from 30 to 140 MHz [M]

One open on lease `rtl-NESDR1:5` (2026-12-20 03:57:53 to 03:59:09Z, after Survey's lease and with no overlap), 2.048 MS/s,
3 s per capture, eight tunes at two gains each, no clipping (peak 0.15 to 0.76). wms's own estimators on each capture:

| tune (MHz) | gain (dB) | comb 64k | anchor rms (ns) | PPS margin (dB) |
|---|---|---|---|---|
| 30.048 | 19.7 / 3.7 | 42.7 / 42.4 proved | 1.19 / 0.38 | 0.01 / 0.02 |
| 35.040 | 19.7 / 3.7 | 29.0 / 24.1 proved | 0.64 / 0.47 | 0.00 / 0.00 |
| 40.032 | 19.7 / 3.7 | 25.6 / 15.9 proved | 0.76 / 0.75 | 0.01 / 0.04 |
| 45.024 | 19.7 / 3.7 | 14.6 / 11.8 proved | 0.48 / 0.75 | 0.03 / 0.02 |
| 49.952 | 28.0 / 12.5 | 8.8 / 10.1 not proved | 0.46 / 0.68 | 0.03 / 0.07 |
| 52.000 | 19.7 / 3.7 | 9.6 not / 9.3 proved | 0.31 / 0.59 | 0.02 / 0.00 |
| 74.016 | 12.5 / 3.7 | 11.3 not / 11.1 proved | 0.34 / 0.75 | 0.02 / 0.03 |
| 140.000 | 19.7 / 3.7 | 16.4 / 15.5 proved | 0.80 / 0.31 | 0.01 / 0.05 |

The comb is there at every tune (coherence 1.000; the receiver's rate −0.40 to −0.46 ppm against the comb on all 16), and
no PPS shows at any. That is the topology, not the tune: Bob's wiring has no PPS cable on that leg. So **NESDR1's leg can
give fine time but not the second**; a mark timed through it needs the second from elsewhere.

## 2. BBG0's leg carries one, 15 dB over a comb edge, and its two edges fold equal [M]

The control, from BBG0's own data: 14 contiguous HF epoch chunks of the lead's contobs run (30.048 MHz, tuner mode,
2.048 MS/s, gain 15.7, 7.17 s in all). The PPS slot stands at **27.3 dB, against 12.2 dB for a comb edge**, so the PPS is
there, 15 dB over a comb edge. But the slot half a second away (the PPS's falling edge) reads 27.15 dB, so wms's margin
(the best slot over the next) was **0.13 dB, and wms refused it**. An unread "as good as the next slot" meant "absent" when it
meant "two equal edges".

What made this a rule question, not a level one [D]: the old rival filter kept only candidates near a half-second multiple
of the best (the partner among them), so the PPS's own falling edge was always a rival. MadHat's R2 passed only because its
falling edge folds 6.3 dB below its rising one there (25.47 against 19.15 dB); a tap board's high-pass PPS is symmetric
by construction, so every future build would have read margin 0. Meanwhile the filter never judged anything else: TimeHat's
Mini carries a structure 31.5 ms past the half second, 15.79 dB, 5.4 dB under its PPS, which the old filter excluded.

**Changed** (b16b0d1): where a host states that its PPS edges are exactly 0.5 s apart (`PPS_EDGE_SEP_S`: TimeHat,
MadHat and NewHat), the partner is excused from the margin and recorded, and every other candidate is now a rival. An
anchor may then use either edge; the record names which (`edge`: whole or half), test 3 counts half seconds, and an
unlisted host is refused as before.

## 3. Where the chosen edge sits by the PHC reads, and the guard it justified [M]

The second is named from the least-delayed PHC read logged with the capture. On 423 recorded Q anchors from both Airspy
hosts, the chosen PPS edge sat **+0.2 to +2.1 ms** after its whole or half second by that bound on every record that
PASSED with no located loss. It sat as far as −2.35 ms on the anchor after a located retune loss (the old bound did not
know the lost samples), and at +115 to +174 ms or −18 to −21 ms only on records that FAILED on other grounds.

Why that needed a guard [D]: the old rule named any edge within 0.25 s. A structure 31.5 ms after every whole second is
2,016 cells exactly, so it keeps the cell, passes test 3 (PPS against comb), and would put every mark 31.5 ms off. **The
position guard** (b16b0d1) requires the chosen edge to sit −1 to +5 ms from its whole or half second by a loss- and
rate-corrected bound. Fired on a synthetic capture where such a structure wins every anchor's fold: test 3 passes and the
guard is the only refusal (+32.5 ms). Re-solving the four kept Airspy captures moved no accepted time (0.0 ns at 10 points
each); their positions are +1.85 to +1.92 ms.

⚠ **The +5 ms bound is measured on the Airspy only** (the lead's note). The RTL's least-delayed read latency through
32,768-sample libusb transfers is not measured, so the first one-stream RTL capture's `position_ms` is that measurement;
if it sits consistently above +5 ms, measure it per receiver rather than widen the bound. **And what the guard cannot
catch [D]:** a structure inside its 6 ms window after the true edge that is at least 3 dB stronger in every anchor's fold
would still give marks off by its delay; the 3 dB margin is the only defence there.

## 4. At 2.048 MS/s the comb's fine time summed lines past Nyquist [M]

wms sums comb lines to a fixed harmonic count (96 at the Airspy's rates, ±3.07 MHz). At 2.048 MS/s that runs past the band
edge, so aliased lines enter with the wrong harmonic labels and the fine time picks up a 488 ns sawtooth: **anchor rms 106
to 126 ns on NESDR1 at 30.048 MHz, 1.45 ns** once the sum stops at 0.4 of the sample rate (`FINE_FR_MAX`). The Airspy's
count is unchanged (the caps are 150 at 6 MS/s and 250 at 10). The table in section 1 is with the cap; on the synthetic u8
capture the anchor reads 0.79 ns capped and 122 ns uncapped.

**And a hazard the rate brings, not yet seen on a real capture [D]:** at 2.048 MS/s a comb cell (15.625 µs) is exactly 32
samples, so a lost USB transfer (32,768 samples) is 1,024 whole cells and leaves every anchor's fine time unchanged. Only
the count against the PHC, the PPS against the comb and the position guard can see it, and the RTL's loss quantum is not
measured, so wms refuses a counted loss on a u8 capture by name and never corrects it. At 2.4 MS/s the same transfer
moves fine time by 2.9 µs modulo a cell, which the anchor fit would refuse. **Recommendation: 2.4 MS/s for one-stream RTL
items** (bbgld's BBG0 item already uses it). The record carries `transfer_mod_cell_ns`. Shown on synthetic u8 captures in
wms's selftest (case 13, 84f793e): a lost transfer INSIDE an anchor breaks that anchor's fit at 2.4 MS/s (710 ns rms, refused
by name), while the same loss at 2.048 MS/s leaves it at 13.8 ns, inside the 50 ns gate.

## 5. BBG0's comb at the six FM tunes is weak per line but provable by the fold [M]

Survey's capture (lease `rtl-BBG0:6`, 2026-12-20 04:11Z): 10 s each at 95.9, 97.1, 101.5, 103.9, 105.5 and 107.1 MHz,
2.4 MS/s, gain 12.5 dB (3.7 at 103.9), u8. Her `locate_comb` read the comb's lines only 1.2 to 2.7 dB over their local
floor in 4 kHz windows (32 dB on NESDR1's leg). wms's proof (carriers notched, scored by a median over the grid) on the
first second of each, with its fine-time estimators over the full 10 s:

| tune (MHz) | 64k | 32k | 16k | 12.8k | comb family coherence | other families | fine-time rms per 50 ms (ns) | over 1 s (ns) |
|---|---|---|---|---|---|---|---|---|
| 95.9 | 19.3 | 12.9 | 2.9 | 0.7 | 0.95 | 0.46–0.47 | 13.9 | 2.3 |
| 97.1 | 17.2 | 14.5 | 5.0 | 0.9 | 0.95 | 0.47–0.49 | 30.9 | 4.3 |
| 101.5 | 18.4 | 12.6 | 3.2 | 0.4 | 0.89 | 0.46–0.47 | 21.1 | 8.0 |
| 103.9 | 16.3 | 12.5 | 3.3 | 0.6 | 0.88 | 0.47–0.48 | 22.1 | 10.2 |
| 105.5 | 15.7 | 13.6 | 3.3 | 0.6 | 0.88 | 0.46–0.48 | 18.7 | 4.0 |
| 107.1 | 15.2 | 13.4 | 3.0 | 0.5 | 0.92 | 0.47–0.49 | 34.5 | 9.1 |

The spread across grids is STRUCTURED, which is what lines every 64 kHz give on grids holding 1/2, 1/4 and 1/5 of them; a
carrier would score the rivals alike (CLAUDE.md RULE 1). One family per tune is coherent across its lines, at 0.88 to
0.95, against 0.46 to 0.49 for the stations' families, which are the strongest folded powers at 103.9 and 105.5 (18.9 and
12.5 dB). The fold proof and the per-line contrast are different measurands: the fold sums about 30 lines, which is why
the proof passes at all six while each line stands barely over its window's floor. The deployed arm's `comb_grid_db` reads
+17.7 to +27.1 dB at the same tunes (the lead, two cycles from 04:29Z).

So [D]: an HD mark on BBG0's leg can take fine time from the excursion's own comb (comb-at-X) rather than a band-delay
calibration, to a few ns over a second, well under HD block scatter (0.04 to 0.44 µs, Survey). **Not yet:** at 101.5, 103.9
and 105.5 the coherence (0.88 to 0.89) is just under wms's gate of 0.9, so today those excursions would fall back to the
bridge, with the 50 ns band-delay allowance for an uncalibrated receiver; the R820T's delay at FM against 30.048 MHz is not
measured. The proposal (to the lead, not done): lower the gate at X to about 0.7, midway between the stations' 0.49 and the
comb's 0.88, after the first one-stream capture on BBG0 (Q 30.048 / X FM / Q 30.048) shows comb-minus-bridge agreeing at
those tunes.

## 6. The PPS fold's fixed 2 µs bins under-read a straddling PPS edge [M]

Found while adding the 2.4 MS/s selftest cases, and present at every rate: wms folds the PPS power into bins of about 2 µs
(4, 5, 12 and 20 samples at 2.048, 2.4, 6 and 10 MS/s), fixed from the segment's start. A PPS edge that falls across a bin
boundary loses part of its power to the neighbouring bin, while the rival is the best-placed of tens of thousands of comb
edges and keeps its best-placed bin. Moving the fold's start by 0 to one bin of samples:

| capture | PPS slot | rival | margin moves by |
|---|---|---|---|
| synthetic u8, 2.4 MS/s, PPS 2x the comb | 12.6 to 15.5 dB | 11.1 to 11.4 | up to 2.9 dB |
| MadHat R2, Q0, 10 MS/s (2026-12-18 22:00Z) | 25.0 to 27.2 | 17.3 to 17.8 | up to about 1.7 |
| BBG0 L leg, 30.048 MHz, 2.048 MS/s (contobs epoch) | 27.3 to 28.7 | 13.5 to 14.9 | little: a cell is exactly 8 bins, so the comb edges move with the PPS |

So the margin carries a chance term of up to about 2 to 3 dB set by where the bin grid falls, against the PPS. It costs
availability, never a wrong time: the edge itself is refined separately (`refine_edge`) and the margin only gates. It matters
where margins are near the 3 dB gate (TimeHat's Mini reads 4.4 to 5.5 dB on the four kept captures), not on BBG0's leg (15 dB
over a comb edge). Not changed in b16b0d1 or 84f793e.

**And the refined edge was often not the PPS edge at all [M].** `refine_edge` searched ±10 samples from the best bin's START,
and with 12- and 20-sample bins (6 and 10 MS/s), plus up to one bin of smear between seconds (the fold floors a non-integer
number of bins per second), the edge often lay out of reach. On MadHat's Q0 (12-18 22:00Z) the averaged power four seconds
deep has the PPS edge (on its coincident comb edge) 41 dB over the floor, 28 samples (2.8 µs) AFTER the old refined edge,
where there is only noise. On the four kept captures the old edges sat 10.6 to 37.5 samples (1.5 to 3.7 µs) before the true
ones on 9 of 12 anchors, and test 3 (the PPS against the comb's count) read −21 to +8 samples on captures with no loss. The cell
survived, since the comb edge at the second needs only ±7.8 µs, but up to 3.7 µs of that was being spent on noise, and the
counting suffered: one capture's second gap read −8,202.6 samples where the loss is one quantum.

**Fixed** on `feature/wms-pps-fold-phase` (acceptance only; no time moves): each slot is scored as the sum of two adjacent
bins (`PPS_SCORE_BINS`), refine is seeded at the span's middle, and its reach covers the span plus the smear (2 bins + 3
samples). Moving the fold's start through one bin, the margin's swing falls from 3.0 to 0.3 dB (sim, 2.4 MS/s) and from 2.1
to 0.4 dB (MadHat Q0), and the refined edge's spread from 20.0 samples to 0.00 (MadHat). On the four kept captures: verdicts,
seconds, segment offsets and refusal reasons unchanged; t_of within 0.01 ns (the anchor fit is now evaluated at the true edge
rather than up to 3.7 µs from it); test 3 −3.7 to +0.3 samples; the lost-block gap −8,192.0; margins MadHat 7.5–9.3 → 9.3–9.6
dB and TimeHat 4.4–5.5 → 4.2–6.3 dB.

## Files

- NESDR1 sweep raw and meta, sha256-checked: gt `/exp/caleb/nesdr1-ppssweep-20261220T035753Z/` (deleted from NewHat by name).
- BBG0 contobs epoch chunks (read-only copy): gt `/exp/caleb/bbg0-contobs-epoch-20261220/`.
- Survey's BBG0 FM raw: gt `/exp/survey/nh0fm_20261220/`.
- The wms change and its selftest (case 13 fires each rule both ways, at 2.048 and 2.4 MS/s): `src/bbg/wms.py` on
  `feature/wms-u8-reader` (b16b0d1, 84f793e; VERSION `2026-12-20-pps-edge`).
