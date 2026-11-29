# Survey registrations (Survey's measurements for the signal survey)

Each folder holds a pre-registration as it was written (plan, decision rules, amendments with what had been seen when
each was filed), the scorers named in it, and hash lists. They were read for withheld values before copying (positions,
distances, bearings, path delays, differences of arrival time between the two sites, credentials).

| folder | what |
|---|---|
| `2026-11-04-noaa-pauses/` | NOAA Weather Radio: pauses and cycle over 90 minutes |
| `2026-11-05-rds-clock-time/` | FM RDS clock time against UTC |
| `2026-11-06-psip-stt/` | ATSC PSIP system time against UTC, every UHF channel received |
| `2026-11-08-vertical-dipole-and-atsc3-bootstrap/` | A vertical VHF dipole; the ATSC 3.0 bootstrap |
| `2026-11-09-noaa-pause-resolution/` | NOAA Weather Radio: timing resolution within a pause |
| `2026-11-09-nts-anchor/` | NTS as the chain's anchor, wired and Wi-Fi |
| `2026-11-11-two-site-noaa-and-atis/` | NOAA and airport voice stations at two sites |
| `2026-11-13-x310-single-station-tracks/` | X310 single-station stability tracks and the 114.55 MHz carrier: scorer amendments 1 to 3 |
| `2026-11-14-fob1-vor-band/` | VOR band at FoB1 |
| `2026-11-19-wwv-at-fob1/` | WWV at FoB1 on a dongle, first evening |
| `2026-11-20-wwv-at-fob1/` | WWV at FoB1 on a dongle, second day |
| `2026-11-25-psip-second-epoch/` | ATSC PSIP system time: second epoch |
| `2026-11-25-rds-independent-decoder/` | RDS clock time: our decoder against an independent one on the same captures |
| `2026-11-25-rds-one-day-track/` | FM RDS clock time: a one-day track |
| `2026-11-25-rds-second-epoch/` | FM RDS clock time: second epoch |
| `2026-11-26-field-sync-common-view-second-evening/` | Field-sync common view between FoB0 and FoB1, second evening |
| `2026-11-26-psip-hourly-track/` | ATSC PSIP system time: an hourly track over a day |
| `2026-11-26-rds-two-sites/` | FM RDS clock time at two sites at once |
| `2026-11-28-rds-independent-receiver/` | FM RDS clock time: an independent receiver |
| `2026-11-25-fieldsync-x310/` | Field sync on the X310 with hardware timestamps (placed earlier) |

**Available from the author, not placed here,** because the registration or a scorer states a value in a withheld class
and the files cannot be edited without breaking their hashes:

- WWVB on a ferrite rod, 2026-11-28 to 2026-11-30 (four registrations): a measured arrival of the second mark and the
  expected path delay appear as numbers. Result page: `docs/measurements/2026-11-28-wwvb-on-a-ferrite-rod-against-a-pps-pickup.md`.
- WWV seconds tick against the watermark, 2026-11-19: an amendment states where a tick-like feature fell against the
  host second. Result page: `docs/measurements/2026-11-19-wwv-seconds-tick-against-the-watermark.md`.
