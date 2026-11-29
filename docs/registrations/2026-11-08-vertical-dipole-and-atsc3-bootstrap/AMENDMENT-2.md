# AMENDMENT-2 to REGISTRATION ce3442c8 — separate feedlines; add ATSC 3.0 RF12 (registered before any data)
Bob, 2026-11-10: the horizontal and vertical dipoles get SEPARATE feedlines to the bench, so switching is a connector
move at the bench and simultaneous capture is possible. Bob asked to look for RF12 (ATSC 3.0) on the horizontal dipole.

## Deviation from Part 1 as registered ("same cable")
- Part 1's G = P_vertical − P_horizontal now includes the difference in the two feedlines' loss. Record each feedline's
  type and length (Bob). If same type and within 2 m, the loss difference at 162 MHz is < 0.5 dB [D, datasheet], well
  inside V2's 6 dB, and G is scored as registered with that bound stated. Otherwise report G with the computed
  difference beside it, and V1/V2 are scored on G corrected by the datasheet loss difference, stated as such.
- V3 (band median moves < 3 dB) is unchanged and still guards against a floor change.
- Still ONE receiver (BBG1), switched at the bench between halves: the receiver is common to both arms, which a
  simultaneous two-receiver capture would not give. Simultaneous capture is NOT used for scoring.

## Part 4 — ATSC 3.0 RF12 on the horizontal dipole (TV is horizontally polarised)
- Why bounded: the ledger (section 9) found RF12 antenna/SNR-limited, about −6 dB wideband SNR on the earlier antenna,
  and every wideband test then failed even for RF10 (an ATSC 1.0 station demonstrably on air). So a positive control
  is required, or the run is void.
- Capture: BBG1, 2.4 MS/s, tunes at 201, 203, 205, 207, 209, 211, 213, 215 MHz (covering RF11 198–204, RF12 204–210,
  RF13 210–216), 30 s each, gain by the Part 1 rule, ADC peak recorded per tune (section 9.4 rule: void any tune
  with peak ≥ 0.9). Raw to /dev/shm.
- Statistic: PSD in 100 kHz bins (Welch, inner ±0.9 MHz of each tune only), stitched; channel level L = median of the
  bins inside the channel's inner 5 MHz minus the median of the 2 lowest-median 1 MHz spans in 198–216 MHz.
- CONTROL (C1): RF13's L ≥ 3 dB. If C1 fails, Part 4 is VOID (not a negative).
- Predictions, scored only if C1 passes: (V5) RF12's L ≥ 3 dB; (V6) RF12's occupied width, the span over which the
  bins exceed the floor by ≥ 1.5 dB, is 5.5–6.0 MHz (OFDM; ATSC 3.0 occupies ~5.83 MHz). Each CONFIRMED or NOT.
- Descriptive only: whether RF11 shows a plateau (its occupancy is not assumed); an L for RF12 on the VERTICAL dipole
  as a polarisation control (expected lower).
- Detection only. No timing claim follows; the bootstrap-based timing observable is still unbuilt.
