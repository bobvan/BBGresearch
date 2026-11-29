# AMENDMENT-4 to REGISTRATION ce3442c8 — NOAA shared-reference test, and the Part 2 record's storage (before the record exists)
Bob, 2026-11-10: KZZ81 and KWO39 are physically separate transmitters, so the likely shared reference is GNSS; a
failed trueness test is then a sign of individual references (paper, sections 7.2 and 8).
## Part 5 — KZZ81 (162.425) vs KWO39 (162.550) from the Part 2 90-min record (one capture, BBG1, vertical dipole)
- In each station's speech gaps (noaapauses.py's clean-block rule, frozen 490331ca), the carrier frequency per clean
  block; per 10-min window, the median per station. D = f_KWO39 - f_KZZ81 - 125,000 Hz, per window, in ppb of 162.5 MHz.
- One capture, so the dongle's additive tune offset cancels exactly and its scale error leaks only 125 kHz x eps
  (eps ~ -1 ppm on BBG1 => ~0.8 ppb) [D]; stated as the bound.
- (N1) both within 2 ppb of each other in every window with >= 20 clean blocks per station => CONSISTENT with a shared
  (GNSS) reference, not proof. (N2) otherwise => at least one is on its own reference. Reported with the window count.
- Not a trueness test of either alone (BBG1 is not GNSS-referenced); that needs a watermarked receiver.
## Storage (SD write budget, docs/design/sd-write-budget.md)
- The 90-min record (2.6 GB at 240 kS/s) goes to /dev/shm on TimeHat, not ~/survey_airband (the 11-04 run wrote to
  the card before the budget existed). Pulled to gt, sha256-verified, then deleted from RAM.
- The airband night (nightscan_v4, frozen v5a tunes and gain) writes ~20 kB/s average (11-04: 619 MB in 9 h), inside
  the 0.2 MB/s budget; it keeps its card output directory as on 11-04.
