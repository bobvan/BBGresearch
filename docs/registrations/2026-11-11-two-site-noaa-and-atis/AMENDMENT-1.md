# AMENDMENT-1 to REGISTRATION c46608a2 (two-site NOAA/ATIS common view, tier A) — registered before any two-site data
Context: gt /home is 93 % full (the lead, 11-11), and last night's FoB0 airband raw alone was 11 GB.
## Storage and reduction (I/O only; analysis unchanged)
- AIRBAND: each site's frozen v5a night (nightscan_v4, v5a tunes, g29.7, 60 s cycle) writes to /dev/shm/cv_airband/<site_run>.
  gt follows it with airband_incremental.py: v5a's own per-capture calls (fetch -> from_u8 -> spectrum -> measure), rows
  saved and flushed, 1 raw capture in 25 kept on gt as the sample, then the host copy is deleted by literal pattern-checked
  path. The final verdicts are v5a's judge() on those rows. VERIFIED before registration: identical to frozen v5a run() on
  the 11-11 FoB0 segment 1 (verdicts, statistics and control all equal).
- NOAA: each site captures 10-min pieces (cv_noaa_pieces.sh: 240 kS/s, 162.475 MHz, g29.7, rtl_sdr under the serial's
  radiolock) to /dev/shm/cv_noaa. gt follows with noaa_follow.py: rsync --bwlimit=2000, the frozen noaapauses block_metrics
  with stream()'s chunking/mixing for 162.425 and 162.550, per-block cf/audio/freq saved; the FIRST piece's raw kept on gt;
  the host piece deleted (pattern-checked). VERIFIED: per-block cf and audio identical to the scored part2 wrapper on 10 min.
## Sites and receivers
- FoB0: BBG1 (TimeHat), VERTICAL 1.14 m dipole. FoB1: NESDR2 (NewHat), a vertical 1.14 m wire dipole of the same build
  (Bob, 11-11), own radiolock, not leased from bbgld; launched there by the lead after Bob's install, the wired-Ethernet
  switch and the lead's RF check.
## Schedule (both sites, same UTC boundaries; first night 11-12)
- NOAA 00:30-02:00Z (9 pieces); airband 02:00-12:30Z.
## Targets and scoring (unchanged rules from c46608a2, targets made specific)
- Airband "RECEIVED AT BOTH": v5a OBSERVED at both sites, for each ATIS frequency. Expected candidates (not predictions):
  ARR 125.850 and MDW 132.750, observed at FoB0 on 11-11.
- NOAA: per common station, C1 co-occurrence of clean blocks (host-time matched, +-50 ms) >= 3x the independence product.
- Not scored tonight: anything timing (no watermark on either receiver).

## Revision 2026-11-11 ~16:10Z (the lead's NewHat review; before any two-site data)
- NOAA pieces are 5 min (18 pieces 00:30-02:00Z, 144 MB each), not 10. Per-block metrics are piece-length independent except
  that up to one partial 50 ms block is dropped at each piece boundary (stream()'s carry), disclosed.
- cv_noaa_pieces.sh waits while /dev/shm/cv_noaa/HOLD exists (the lead's watchdog) and while any finished piece awaits
  pulling (backlog), stops at a deadline, takes radiolock from ~/bbg/prod/tools, and never deletes.
- nightscan gains --floor-mb (feature/nightscan-floor-mb 0a80859, default unchanged, selftest OK): NewHat runs it with
  --floor-mb 300 because the derived 2 GB floor exceeds its 1 GB /dev/shm. Capture and analysis parameters unchanged.
- Revision 2 (2026-11-11T15:45:29Z): a NOAA piece starts only if now + 300 s <= the deadline, so no piece holds the radio past 02:00Z when the airband night needs it (the lead's review).
- 2026-11-11T22:13:04Z (the lead, Bob stated): FoB1 garage LED lights were ON until 22:08Z 2026-11-11, raising the floor (+5.5-6.3 dB on visit 1). The lead's NESDR2 RF check at ~22:01Z was taken with them on; its peak-over-median margins are not clean. Tonight's run starts 00:30Z and is unaffected. Any FoB1 data before 22:08Z 11-11 = 'garage LEDs on'.
