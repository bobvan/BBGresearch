# Deviations, recorded before the data each one affects
- 2026-11-10 (before any capture): Part 3 VOR is tuned to 114.250 MHz with CGT's carrier at -50 kHz, not centred on
  114.200 as AMENDMENT-1 says: a carrier on the tuner's DC term would be measured against the DC spike. Statistic and
  predictions unchanged.
- Order (to need ONE antenna swap): H = RF12/RF10/RF13 tunes, VOR 20 min, NOAA 10 min; swap; V = NOAA 10 min, VOR
  20 min, RF12 tunes (descriptive), then Part 2. Part 1's two halves stay adjacent across the swap, as registered.
- Part 4 gain: probed per tune on H (Part 1 rule applied per tune); the V repeat uses H's per-tune gains, so the
  polarisation comparison is at equal gain.
- Feedlines: separate (AMENDMENT-2). Bob, 2026-11-10: both dipoles balun 300->75 ohm, 75 ohm feedline, short 50 ohm
  jumper to BBG1; "likely of similar loss at VHF"; lengths not given. Elements 2-3 m apart horizontally, same
  elevation. The idle dipole's feedline end at the bench: as Bob left it (load fitted or not: ask, and record).
2026-11-10T23:03:38Z
- 2026-11-10 ~23:15Z, Bob: a 50 ohm load IS on the unused feedline. Feedlines: horizontal ~7-8 m, vertical ~5 m (type
  not stated). Per AMENDMENT-2 the difference (2-3 m) exceeds the 2 m case, so G is reported with the computed loss
  difference beside it: at 162 MHz, RG-6 ~0.16 dB/m and RG-59 ~0.25 dB/m [A, typical datasheet values], so the
  horizontal path carries ~0.3-0.8 dB MORE loss, which inflates G (V over H) by that much. V1/V2 are scored on G minus
  0.8 dB (the conservative end), stated as such.
2026-11-10T23:20:00Z
- 2026-11-11T00:33:58Z: bootstrap_resolution.py b6727458 computed arrival times in float32 (c2 is float32), which quantizes lags near 7e7 samples to 2^-19 s; its first output (MAD 0.0, max residual exactly 1907.35 ns) is that artefact and is VOID. Fixed by float64 casts only; statistic unchanged.
- 2026-11-11T00:56:13Z: REGISTRATION-bootstrap-signaling said S1 (low bits 100) would fix the phase-ramp sign. It cannot:
  negation mod 2048 preserves low bits 100, so both signs pass S1 at 100 %. The sign is fixed instead by (a) the
  derivation (A_n(t) = A~((t+M) mod 2048) multiplies subcarrier k by exp(+j2 pi k M/2048), recovered by the forward FFT
  = sign +1) and (b) validity: sign -1 decodes preamble_structure 240, outside A/322 Table H.1.1 (0..159), and both
  EA wake-up bits set in every frame. Sign +1 is used; recorded here because the registered selector did not select.
- 2026-11-11T02:07:25Z: Part 2 NOAA 90-min (P2_noaa90): rtl_sdr completed the full 5400 s (2,592,000,000 bytes, stderr ends 'User cancel' = normal -n exit, 01:53:33Z); vdcap.py's headroom() then loaded it as float32 and was OOM-KILLED on TimeHat (dmesg: Killed process 867762, anon-rss 5.6 GB). No sidecar JSON. Raw pulled to gt and sha256-verified, RAM freed. Headroom to be computed on gt. vdcap.py must stream headroom (fix before reuse). TimeHat is PePPAR-Fix's host: the OOM kill hit only this process (dmesg), recorded for them.
- 2026-11-11T03:33:24Z: Part 2 airband night (nightscan_v4, v5a tunes/gain/cadence UNCHANGED) was writing raw IQ for every tune every cycle to TimeHat's SD card, ~0.53 MB/s (3.1 GB in 99 cycles), 2.6x the 0.2 MB/s SD write budget (docs/design/sd-write-budget.md); the 11-04 launcher it copied predates the budget. Stopped via STOP file at a cycle boundary and relaunched with --out on /dev/shm, raw moved to gt every ~5 min (files older than 90 s, rsync --remove-source-files). Storage only; the frozen analysis (airbandcarriers5 12b7c2cf) and every capture parameter are unchanged. The gap between the two segments is recorded from the logs. Also: cycles 18-19 (02:12-02:13Z) have 3/4 tunes: BBG1 dropped off USB while Bob handled the H feedline load at the bench.
- 2026-11-11T03:58:57Z: Part 2 NOAA is run through part2_noaa_local.py, an I/O-only wrapper (local file instead of the frozen tool's ssh stream; identical chunking and mixing) around the unchanged frozen noaapauses.py block_metrics()/judge(), sha checked at run time.
