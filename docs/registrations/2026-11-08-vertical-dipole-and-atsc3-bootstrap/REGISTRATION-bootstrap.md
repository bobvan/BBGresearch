# ATSC 3.0 bootstrap correlation on the RF12 captures (registered before running any correlation)
Bob, 2026-11-10: confirm that RF12's plateau (Part 4) is ATSC 3.0 by finding the A/321 bootstrap. Data already on gt:
~/survey_vdipole/raw/H_tv207.u8 (BBG1, 2.4 MS/s centred on 207.000 MHz = RF12 centre, 30 s, g19.7, horizontal dipole).
Only the Part 4 PSD has been computed from it; no correlation.
## Reference (A/321:2024-04, doclib A321-2024-04-System-Discovery-and-Signaling, sections 5.2-5.4, 6)
- Symbol 0 (CAB, absolute cyclic shift 0): ZC root q = 137, N_ZC = 1499, z(k) = exp(-j pi q k (k+1) / 1499); DC null;
  PN from the 16-stage LFSR g = x^16 + x^15 + x^14 + x + 1, seed from Table 6.1 (minor version unknown, so all 8 seeds),
  mirrored about DC; subcarrier spacing 3 kHz.
- Resampled to 2.4 MS/s exactly: part A is 333.33 us = 800 samples, so A = 800-point IDFT of subcarriers |k| <= 330
  (+-0.99 MHz, inside the RTL passband), |k| >= 3 excluded (DC). Correlate with part A only.
- The LFSR output/shift convention is not unambiguous from the PDF text as extracted, so TWO conventions (Fibonacci,
  output bit r0, and Galois) x 8 seeds = 16 candidate references. This multiplicity is in the threshold below.
## Statistic
- Normalized correlation rho(t) = |<A, x[t:t+800]>|^2 / (|A|^2 |x[t:t+800]|^2), every lag over the 30 s (first second
  dropped). Peaks: local maxima separated by >= 10 ms.
- DETECTION for a reference: >= 5 peaks with rho >= 20 x the median rho, AND their pairwise spacings consistent with
  integer multiples of one period to within +-3 samples (frame periods are not assumed).
## Predictions
- (B1) at least one of the 16 references DETECTS on H_tv207.
- Controls, each must NOT detect with any of the 16 references (else the test is VOID):
  (K1) the same correlator with ZC root 138 (a root not used for major version 0) on H_tv207;
  (K2) H_tv193 (RF10, ATSC 1.0, no bootstrap) with all 16 references.
- Descriptive if B1: the period, the peak rho, which seed and convention detect (the seed = the minor version).
No timing claim; BBG1 runs on its own crystal.
