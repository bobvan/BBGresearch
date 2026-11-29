# VOR-band reception at FoB1 — registered before any FoB1 VOR-band capture exists (Survey, 2026-11-14)
Bob, 2026-11-13: "Can you look for VOR received at FoB1?" Scope: BBG record and the survey paper's site contrast (which
classes a site receives); reception and identity only. NESDR2 is not watermarked, so NO frequency or stability claim.
## Capture
- NewHat (FoB1), NESDR2 (NooElec NESDR SMArt v5) on the attic VERTICAL 1.14 m wire dipole (VOR is horizontally polarised:
  expect a cross-polarisation loss; the 2026-11-10 A/B measured 7-13 dB for the opposite mismatch).
- vor_pieces.sh (this directory): five pieces, 2.048 MS/s, 60 s, gain 29.7 dB, tuner mode, at 109.025, 111.025, 113.025,
  115.025 and 117.025 MHz (25 kHz off the 50 kHz raster so the tuner's DC term sits on no channel); together 108.0-118.05 MHz.
  Raw to RAM, one piece waiting at most (246 MB), pulled by gt at bwlimit 2000 and deleted; the first piece's raw is kept.
## Rule (vor_follow.py implements it; the scoring functions are those frozen on 2026-11-13 with AMENDMENT-1)
- CANDIDATE: a line >= 15 dB over the piece's median in 1 Hz bins, within +-2.5 kHz of a 50 kHz VOR channel.
- VOR-LIKE AT FoB1: a candidate whose carrier is >= 20 dB in 1 Hz after reduction AND shows 30 Hz amplitude modulation >= 10 dB
  AND the 9960 Hz subcarrier's in-band excess >= 0.5 dB on BOTH sides.
- IDENTIFIED: additionally, the folded identifier decodes (2-4 letters, marks >= 5 sd, fold >= 12 sd). 60 s holds about
  6-12 repeats, so identification is not expected; its absence is not evidence against a VOR.
- NOT A VOR CLAIM: a candidate within 300 Hz of a detected ladder rung, or at 115.200 MHz +-3 kHz (4 x the dongle's 28.8 MHz
  crystal), is reported and excluded.
- Reported per piece: every channel's line level, the candidates, ladders found, clip fraction.
## What is published
- Station FREQUENCIES and verdicts (Bob, 2026-11-13: station lists and levels are publishable). NEVER a distance, bearing or
  nearness ranking for FoB1, and no explanation of what is received in terms of where the site is.
## Predictions
- None registered. FoB0's X310 found one VOR-like carrier (114.55 MHz) through 10 dB of filter loss on a horizontal dipole;
  whether a dongle on a cross-polarised dipole at another site sees any is the question.

## Revision 2026-11-14 (the lead's NewHat review; before any capture)
- vor_pieces.sh: no watchdog watches /dev/shm/vor_fob1, so the script itself now waits unless /dev/shm has the piece's size
  + 300 MB free; HOLD stays as a manual stop; a failed capture step is logged as failed, and a refused lock stops the run.
- vor_follow.py: refuses to write under /exp unless it is mounted; a failed rsync is retried on the next pass; --until is
  parsed as UTC with calendar.timegm; a piece whose rtl_sdr reported lost samples, a non-zero return code or a short file is
  marked NOT CLEAN.
- The rule (candidates, VOR-like, identified, exclusions) is unchanged.
- Condition to record with each piece: FoB1's garage LED lights raise the floor when on; their state at capture time is
  UNKNOWN unless Bob says.
