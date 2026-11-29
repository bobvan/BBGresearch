# AMENDMENT-2 to REGISTRATION-bootstrap (2026-11-10, after scoring H_tv207, BEFORE any vertical capture exists)
Scored as registered on H_tv207: B1 NOT CONFIRMED. K1 and K2 did not detect (controls clean). The rule failed on its
own threshold: 20 x median is below the extreme value of rho over ~70 M lags (controls reach 14.9-33.1 x median), so
noise peaks passed it and broke the period test (the extreme-value trap, CLAUDE.md "threshold a peak found by
searching a window"). Descriptive, NOT a confirmation: reference fib / seed as printed / minor 0 gives 118 peaks at
435-732 x median, every consecutive spacing 591,467-591,468 samples (246.445 ms), none missing over 29 s; all other
references and both controls <= 33 x.
## Confirmatory test on NEW data: the RF12 tunes on the VERTICAL dipole (V_tv207), not yet captured
- ONE reference only (Fibonacci, seed 0x019D as printed, minor version 0), so no multiplicity.
- Threshold 100 x median (3x the largest control value seen, 33.1).
- (B2) >= 5 peaks >= 100 x median, consecutive spacings all integer multiples of one period within +-3 samples per
  multiple. (B3) that period is 246.445 ms +- 0.01 ms.
- Controls on the vertical data: (K3) root 138 with the same seed must give no peak >= 100 x median.
