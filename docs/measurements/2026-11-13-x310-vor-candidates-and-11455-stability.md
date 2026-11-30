# VOR on the X310: one persistent carrier at 114.55 MHz, VOR-like but not identified, stable to 0.13 ns at 0.1 s and no better than 2 ppb beyond

**MEASURED** 2026-11-13, 18:22–19:58Z, FoB0. Author: Survey; the lead ran every capture. The scoring rule was hashed before any
30-minute track was opened and was amended twice with reasons. ⚠ The stability figures come from the second amendment, written
AFTER the track was seen (fades skipped), and are labelled so below. The plan is available from the author.
Freeze and amendments: `docs/registrations/2026-11-13-x310-single-station-tracks/`. Data: `/exp/survey/x310track/`. Tools: `tools/x310track.py`,
`tools/x310track_score.py` (branch `feature/x310track`).

## Why

The paper's VOR stability series (1.5 ns at 0.1 s to 18.2 ns at 30 s) turned out to be a 2026-08-30 track of an
unidentified line at 112.000 MHz, a frequency where our own comb was later shown to sit. No identified VOR had a stability
measurement. This session set out to get one against the GNSS (GPS)-disciplined reference.

## Setup

| | |
|---|---|
| receiver | Ettus X310, WBX-120, port TX/RX; clock and time external (GNSSDO+ / SXT-D), read back; device time set from the PPS |
| antenna | horizontal 1.14 m VHF dipole → Nooelec Flamingo+ FM stop filter → TX/RX |
| ⚠ the filter | fitted ~18:19:50Z after the unfiltered band proved impulsive. Its skirt covers the VOR band: 10 dB down at 114.8 MHz, 3 dB at about 121 MHz (datasheet). Every level here is through roughly 5–20 dB of filter loss |
| gain | 25 dB, PROVED from the data on each run (rms step of 5.4–6.1 dB for a 6 dB change) |
| scans | 5 MS/s, 2 s, at 110.525 and 115.525 MHz; clean, no samples lost |
| tracks | 1 MS/s, one carrier per track, mixed to DC and reduced to 4 kS/s; 1800 s each; 1800/1800 blocks, no overflow, no lost sample on all three |
| tunes | chosen so each carrier's mirror about the tune lay ≥ 31 kHz from every listed line (the WBX is direct-conversion) |

## What the scans showed

- **Our own comb is on this port.** About 50 lines exactly 64.000 kHz apart, 38–44 dB over the median in 0.5 Hz bins, at odd
  multiples of 32 kHz plus 4,342 Hz. The lead matched that offset to MadHat's applied `adj` at the time (+29.257 ppm predicts
  4,343 Hz). How the comb reaches the dipole port is not known.
- **A second ladder at 61.066 kHz spacing** (108.16–112.87 MHz) is unexplained.
- **Lines on the 50 kHz VOR raster:** 114.55 MHz (40.5 dB), 113.90 MHz (49.7 dB) and 117.90 MHz (48.6 dB). A line at 112.100115 MHz
  (69.5 dB) has a twin exactly 1 MHz below with the same +115 Hz offset, which is this project's tell for a spur; it was not
  tracked. 114.20 MHz, the station identified in September, was not in the list (the list was capped at 60 lines by strength).

## The three tracks, by the frozen rule

| carrier | valid | carrier over floor (1 Hz) | scored? |
|---|---|---|---|
| 114.549995 MHz | yes | 34.5 dB | **no**: the phase flips by half a cycle 135 times, in a few bursts |
| 113.899878 MHz | no | 9.2 dB (bar: 20) | no |
| 117.899891 MHz | no | 12.8 dB; `lo_locked` false at the start | no |

- **113.90 and 117.90 MHz were not persistent carriers.** The scan's strong lines were gone half an hour to an hour later; each
  track holds only a faint line a few hundred hertz away (one drifting 4 Hz in 30 minutes, as a comb line would). What the scan
  caught on those two frequencies is not known.

## 114.55 MHz, looked at after scoring

- **Present throughout:** 40–49 dB over the floor in 0.1 Hz bins in every 10 s of the 30 minutes.
- **Fades are shallow and rare:** within 3 dB of the median 90 % of the time; more than 10 dB down 0.2 % of the time, the longest
  such dip 0.09 s.
- **The flips cluster** in a few bursts of seconds, during which the power also rises by up to 6 dB. Outside them there are
  clean runs of up to 13 minutes. A reflection from a passing aircraft would do this; that is a guess, not shown.
- **30 Hz amplitude modulation is present** (20–22 dB), as a VOR's should be.
- **The 9960 Hz subcarrier was NOT TESTED** (these tracks did not record it). **The Morse identifier was not decoded:** a strong
  periodicity was found in the 1020 Hz tone power, but at the edge of the search range and too weak to read. So the carrier is
  **VOR-like, station not identified.**

### Stability with the fades skipped ⚠ amended after the data were seen

Rule (AMENDMENT-2): cut at every 100 Hz phase step over 1.5 rad, drop 1 s either side, keep runs of at least 30 s, score each
run and pool. 7 runs, 1,714 s, 95.3 % of the track.

| τ | TDEV | ADEV | terms (runs) |
|---|---|---|---|
| 0.1 s | 0.13 ns | 2.2×10⁻⁹ | 17,125 (7) |
| 0.3 s | 0.34 ns | 2.2×10⁻⁹ | 17,097 (7) |
| 1 s | 1.28 ns | 2.7×10⁻⁹ | 16,999 (7) |
| 3 s | 2.75 ns | 2.1×10⁻⁹ | 16,719 (7) |
| 10 s | 8.17 ns | 1.7×10⁻⁹ | 15,573 (6) |
| 30 s | 39.7 ns | 2.4×10⁻⁹ | 13,115 (5) |
| 100 s | 313 ns | 6.3×10⁻⁹ | 5,814 (1) |

- **Frequency:** −0.73 Hz (−6.3 ppb) from 114,549,995 Hz averaged over the runs, i.e. about 5.7 Hz below 114.55 MHz; between
  runs it ranged over 4.8 Hz.
- **Reading:** a free-running oscillator, flat near 2 parts per billion from 0.1 to 30 s and worse beyond. Its phase resolves
  to 0.13 ns in 0.1 s, about 34 times finer than its 4.4 ns half-cell, and stops being useful as a time reference after a
  second or so.

## A second track without the FM filter (2026-11-14 00:17–00:47Z): NOT clean, support only

Bob removed the filter; the lead read the change back from the band level. One capture at gain 7 dB carried four entries:
the carrier, the 9960 Hz subcarrier on each side, and one comb line as a lab-made control.

- **Not clean:** 8 overflows, about 746,000 samples lost in gaps of about 0.08 s. Four carriers in one capture is the likely
  cause; host load is not ruled out. Nothing from this track is a result.
- **Level:** 36.4 dB in 1 Hz, only 2 dB above the filtered track. The gain proof measured a 4.95 dB step for 6 dB, so at
  this low gain the receiver's own noise is not negligible.
- **As support only:** 30 Hz amplitude modulation 26.9 dB; the 9960 Hz subcarrier's in-band excess was 1.0 dB above and
  0.8 dB below the carrier (the registered bar is 0.5 dB on both); with fades skipped, TDEV 1.24 ns at 1 s, as in the first
  track. The identifier again did not decode. The comb line was too weak to follow (21 dB in 1 Hz).
- **Closed (Bob, 2026-11-13):** the carrier stays "VOR-like, station not identified".

## Bounds

- One carrier, one 30-minute track, one antenna, through a filter that attenuates it by about 10 dB.
- The station is not identified. "VOR-like" rests on 30 Hz amplitude modulation alone.
- The stability rule was written after seeing the track. The frozen rule's verdict for this track is "not scored".
- The X310's own contribution was not measured; a clean-source track is still wanted.

## Tool faults found on the way (all fixed before any track ran)

- Two carriers at mirror offsets about the tune would each have carried the other's image (the lead's review).
- A gain set after the device was opened was recorded as 37.5 dB against a request of 25; the gain is now proved from the data.
- The first scan lost 28,273 samples at 12.5 MS/s through a packet-by-packet receive path.
- The frozen subcarrier test could not work at this signal level, and the frozen unwrap refused a carrier that wanders this much.
