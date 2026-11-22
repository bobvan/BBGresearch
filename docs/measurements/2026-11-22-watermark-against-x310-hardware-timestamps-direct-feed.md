# Watermark against the X310's hardware timestamps, fed directly: 2 ns per capture and 0.6 ns in ten-capture means over 90 minutes

**2026-11-22 15:04–18:27Z · Caleb (registration, captures, scoring), Bob (wiring), the lead (bench state, contobs) ·
MEASURED, under a registration frozen and hashed before the data; one run exploratory and labelled so.** A rerun of the
[11-16 comparison](2026-11-16-watermark-against-x310-hardware-timestamps.md), which stands: both are reported. Bob
unfroze the 11-20 data freeze for this one comparison.

## Conditions

- **Path (Bob, wired 14:54Z):** MadHat's comb+PPS combiner output → 6 dB → 20 dB → X310 BasicRX A, **direct**. No
  splitter, no second receiver, no antenna. "All unused ports on the X310 were terminated at all times." Generator pads
  as he read them: PPS 3 dB, comb 13 dB (the 11-14 record says 12 dB for the comb). Pads to the i210: about 90 cm, about
  20 cm twisted pair and about 70 cm RG316. SMA joints torqued except those on thin PCBs. Moved to the WBX's RX2 at 18:07Z
  for R5, same cable and pads.
- **Generator:** MadHat's PHC under bbgld, LOCKED throughout, steered to the X20P; applied adjustment +29,367 to
  +29,464 ppb during R1. Pins `2 0` / `2 1` / `1 0`. Nothing armed or released.
- **X310:** GNSSDO+ 10 MHz and PPS; Radio clock 200 MHz (a 5 ns counter tick); PPS latch fraction 0.0 in every capture.
- **The inter-receiver term is measured, not removed.** The PHC timestamps the GNSSDO+ PPS each second (SDP2); the
  mean of the readings within ±10 s of a capture is added: D_corr = D + offset. It ran 53.8 to 66.8 ns in R1.
- **Level:** DC-tune clip check on the BasicRX: peak 0.110, clip fraction 0, 41 of 41 lines, comb 52 dB over the floor.
  WBX (no DC tune possible): peak 0.427 / 0.314 / 0.157 / 0.054 at 30.048 / 50 / 150 / 500 MHz, clip fraction 0.
- **Cost to the rest of the bench:** MadHat's own receivers had no watermark from 14:54Z until the restore; contobs
  was stopped at 14:20:18Z.
- **Data, registration, tools:** `~/bbg-archive/calibration-paper-sources/wmcap-20261122-x310-direct/` on gt:
  `PREREGISTERED_x310_wm_vs_hw_20261122.md` (sha256 bc7ef64a…), `AMENDMENT_1_…` (ef394b63…), `CONDITIONS_20261122.md`,
  per-capture CSVs. `tools/wmcap_time.py` unchanged (feature/wmcap fd0ebd3); `tools/wmcap_time_wbx.py` (9e77e4f), written,
  self-tested on a synthetic 8 ns sawtooth and hashed before the WBX data.

## What D is

D = the time of a whole second as recovered from the watermark (the comb edge that the PPS edge picks) minus its time by
the X310's hardware timestamp, on the same samples. It is not zero: it holds the receiver's delay from input to
timestamp, the injection path and the comb edge's place against the PHC's second. Its constancy is the result.

## Results against the registered predictions

| run | what varied | result | prediction | |
|---|---|---|---|---|
| R1 | time: 10 MHz, 6.25 MS/s, 0.12 s every 10 s, 540 captures (all clean), 90 min | mean within-ten sd **1.91 ns** | P1 ≤ 3.0 ns | PASS |
| | | sd of the 54 ten-means **0.62 ns** | P2 ≤ 3.0 ns | PASS |
| | | largest difference of neighbouring ten-means 2.99 ns | P3 ≤ 8 ns | PASS |
| R2 | tune and retuning: 5, 10, 15, 25, 30, 40, 50 MHz, three visits | visit spans 0.27 / 0.75 / 1.19 / 0.19 / 1.01 / 1.42 ns at 5 to 40 MHz | P4 ≤ 4.0 ns | PASS at six tunes |
| | | 50 MHz: ten-means 30,288 / 20,914 / 3,727 ns | P4 | **FAIL as written** |
| R3 | sample rate 5 / 6.25 / 12.5 MS/s | D_corr 4659.5 / 3724.8 / 1854.3 ns; minus the delay model (4639 / 3703 / 1831): +20.5 / +21.8 / +23.3, span 2.8 ns | P5 ≤ 6 ns | PASS |
| R4 | capture length 0.12 s / 1.0 s | 3724.1 / 3725.0 ns; within-ten sd 2.2 / 1.6 ns | P6 | PASS |

- **R1.** Whole-run sd 1.96 ns (MAD-sd 1.97); mean 3724.62 ns. No step: the largest change between adjacent captures
  was 9.7 ns in D_corr and 4.1 ns in the offset (step rule: 20 ns). Without the SDP2 term: sd 2.96 ns, ten-means 1.95 ns.
- **The 50 MHz fail** is three captures of thirty in which the PPS edge picked the wrong comb edge (17 cells off in
  visit a; 5 and 6 in visit b; none in visit c). The PPS-edge ratio there is 18 against 38 at 40 MHz. Post hoc, modulo
  the cell, 50 MHz reads 3725.1 / 3726.0 / 3726.9 ns. From 5 to 40 MHz the PPS edge picked the right edge in 180 of 180.
- **D_corr against tune,** not predicted: 3723.7 to 3726.0 ns from 5 to 40 MHz, a range of 2.3 ns.
- **The PPS edge alone** against the comb edge in the same capture (R1): mean −14.3 ns, within-ten sd 2.2 ns.
- **The +21 to +23 ns** over the delay model is the same at three rates, so it is not in the model's rate term. It is
  unassigned: the injection path's cables and the generator's own offsets would both fall in it; neither was measured.

## Post hoc (labelled; not part of the registration)

The scatter of D + offset in R1 against how many SDP2 readings are averaged: 2.29 ns (1 reading), 1.48 and 1.44 (3 and
5), 1.67 (11), **1.91 (21, as registered)**, 2.05, 2.10, 2.21 (161). A minimum at a few seconds means the offset between
the two GNSS receivers really moves on that scale and is read coarsely (an 8 ns timestamp grid). So the 1.9 ns is an
upper bound on both techniques and is largely the two-receiver term.

## R5, the tuner front end (exploratory; nothing scored)

WBX RX2, 12.5 MS/s, gain 37.5 dB, tunes 30.048, 50, 150, 500 MHz, ten captures each, three visits. Fine time only:
the comb edge nearest the hardware's whole second, modulo the 15.625 µs cell (F_corr).

| tune | F_corr, visits a / b / c (ns) | within-ten sd (ns) | fitted from |
|---|---|---|---|
| 30.048 MHz | 1877.5 / 1877.3 / 1877.4 | 1.6 / 2.0 / 2.2 | harmonics (orders 0, ±1) |
| 50 MHz | 1876.8 / 1875.8 / 1877.7 | 3.6 / 1.3 / 2.1 | harmonics (orders 0, 1) |
| 150 MHz | 1867.3 / 1867.9 / 1867.6 | 2.0 / 2.3 / 1.3 | sideband order 1 |
| 500 MHz | 1869.2 / 1869.7 / 1869.2 | 2.0 / 2.6 / 2.7 | sideband order 4; no line on the harmonics |

120 of 120 captures fitted. So the comb's fine time is recoverable at VHF and UHF from its sidebands, to the same 2 ns,
on this receiver.

⚠ **The WBX's published range is 50 MHz to 2.2 GHz** (UHD manual, daughterboards, WBX Series: "Frequency Range: 50 MHz
to 2.2 GHz", https://files.ettus.com/manual/page_dboards.html, read 2026-11-22); our unit's driver reports 25 to
2200 MHz and tuned to 30.348 MHz with no DSP offset; why the driver's limit is lower is not verified. So the 30.048 MHz
tune is **below the published range** and 50 MHz is at its edge. (Checked at Bob's prompting, after the run.) "Below
range" is not "bad data" for the fine time: the 30.048 MHz row is the best-behaved of the four. It is the PPS edge that
was not found there.

## Deviations

1. **The pad was not stepped** to check its value, as the registration said it would be; it needed Bob's hands on a
   wiring I did not want disturbed. The level agrees with the lead's T2d of 11-16 on the same 26 dB.
2. **Amendment 1's tie could not be formed.** It needed a full timestamp at 30.048 MHz on the WBX. The PPS edge was not
   found reliably there, nor at 50 or 150 MHz, with either tool (positions scattered over tens of microseconds). Cause
   not established; that the tune is below the WBX's published range is one candidate. Fine time is reported instead.

## What it does not say

- Nothing about accuracy to UTC: both timestamps hang from GNSS and nothing here is traceable.
- Not a separate precision for either technique: the two are bounded together, and the bound is mostly the two-receiver term.
- Nothing about the HF-retune tie on a receiver without timestamps. Fine time at UHF was chosen by the hardware
  timestamp here. See `FUTURE_WORK_tie_test.md` in the data directory.
- One day, one unit, one wiring.
