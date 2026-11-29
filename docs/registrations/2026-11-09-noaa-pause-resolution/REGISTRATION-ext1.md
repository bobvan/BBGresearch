# EXTENSION 1 to REGISTRATION 8088bacc — the 90-min vertical-dipole record (registered 2026-11-11 before computing)
Why: the registered result rests on 5 and 8 runs from two 6 s captures (±30 %). The vdipole Part 2 record (P2_noaa90:
BBG1, VERTICAL 1.14 m dipole, 240 kS/s at 162.475 MHz, g29.7, 5400 s from 00:23:33Z 11-11) holds thousands of clean runs.
Method: runs_res() of resolution.py UNCHANGED (50 ms blocks, cf >= 0.60, runs of >= 2 blocks, half-run midpoint phase
difference, sd(d)/2, sigma_t = sigma_phi / (2 pi 162.425 MHz) etc.), applied per channel after: mixing the channel to DC,
resample_poly to 15 kS/s, in 60 s chunks (runs straddling a chunk edge are split; disclosed). No comb notch (BBG1 on
TimeHat carries no watermark). Channels: KZZ81 162.425 (-50 kHz from the tune; primary) and KWO39 162.550 (+75 kHz).
Reported (no prediction): per channel n runs, median run length, sigma_t in ps, dynamic range log10(6.157 ns / sigma_t);
and sigma_t in three run-length bins (2-3 blocks, 4-9, >= 10) to show how resolution depends on gap length.
Not comparable directly with the registered result: different receiver, antenna, site feed and SNR. Both are reported.
