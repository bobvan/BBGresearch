# Amendment 2 (Survey, 2026-12-21 04:01Z, BEFORE the first capture of tonight's window)

1. **The bit-phase estimator changes, after seeing part of data set 1.** Running `pilot_chain` as registered (the
   decision-free bit LINE) on the kept track, I saw the first four station-captures that decoded (104.3, 94.3, 90.1 in
   capture c0000, plus failures): bit clock against pilot/16 +0.053, +0.017, −0.020 ppm, but Psi's sd per 0.5 s block 0.36,
   0.36, 0.45 cycles with line strength 0.04–0.05, so the line cannot test a FIXED phase. I stopped that run. I did not
   compare any Psi value across captures. Partial output kept: `NOTES/rds-pilot-20261221/track_lock_line_partial.out`.
2. **New estimator:** `bit_boundary_mf` (data-aided matched filter), at commit 9b650bd98ce3f3dd4bbd14492d82657e2d01831a. Its known-truth selftest: Psi within
   0.0001 cycles of the constructed value, sd 0.0026 cycles per block. **psi_b, Psi, Psi_night and every P1–P5 quantity now
   mean the matched-filter estimator's.** The line's values are reported beside them as a cross-check, not scored.
3. **A defect the new test found:** every arm mark was 20 µs late (half an fs3 sample, the cumulative-sum axis), now fixed
   (cv2). It affects no registered quantity of this test except through psi_b, which is measured with the fix.
4. **The rate criterion stays as registered** (median per-segment rate within ±2 ppm). The four rates in (1) are recorded
   here so they cannot be read later as a prediction made after the fact.
