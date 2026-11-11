# A vertical VHF dipole at FoB0: NOAA +7 to +13 dB, two airport ATIS carriers detected, separate NOAA references, and the ATSC 3.0 transmitter found

**MEASURED** 2026-11-10 23:03Z to 2026-11-11 12:30Z, FoB0. Survey. Every scored result was registered before its data
existed or before it was read, and every deviation is recorded. The registration, its amendments, the analysis code and
its hashes are in `NOTES/vdipole-20261108/`. The ATSC 3.0 time field decoded from X310 captures that night has its own
page (owed; see Records).

## Why

NOAA Weather Radio and airport voice (ATIS) are vertically polarized. Every earlier NOAA and airband measurement in this
survey was taken on a horizontal dipole, so it carried an unknown cross-polarization loss. Bob installed a vertical dipole
beside the horizontal one so the two could be compared on the same receiver within one session, and the airport-voice and
NOAA runs could be repeated on the right polarization.

## Conditions

| | |
|---|---|
| receiver | RTL-SDR Blog V3 (rtl-BBG1) on TimeHat, tuner mode, under radiolock throughout |
| antennas | two 1.14 m VHF dipoles, 2–3 m apart horizontally at the same height: HORIZONTAL (in place since 10-29) and VERTICAL (new, 2026-11-10). Each has a 300→75 Ω balun, its own 75 Ω feedline (horizontal ~7–8 m, vertical ~5 m) and a short 50 Ω jumper. The idle dipole's feedline is terminated in 50 Ω at the bench. Lengths and placement are Bob's report |
| switching | one receiver, moved from H to V at the bench at ~23:44Z (Bob), so the receiver is common to both halves. The move was confirmed from the data (below) |
| feedline correction | the horizontal path carries ~0.3–0.8 dB more loss (2–3 m more 75 Ω coax at 162 MHz, typical datasheet values [A]); vertical-over-horizontal gains are scored after subtracting 0.8 dB |
| storage | raw IQ to RAM (/dev/shm) and pulled to gt with checksums, per the SD write budget; the first 100 airband cycles went to the SD card before this was caught, and were then moved and verified (Deviations) |

## Results

### 1. NOAA, horizontal against vertical (registered Part 1)

Ten minutes on each dipole at 162.475 MHz centre, 240 kS/s, gain 19.7 dB, the 9 most recent minutes scored. P = the
channel's power within ±7.5 kHz over the band median with every channel window excluded.

| channel | P horizontal | P vertical | gain V − H |
|---|---|---|---|
| 162.400 | 10.5 dB | 17.7 dB | +7.2 dB |
| 162.425 (KZZ81) | 22.5 dB | 35.2 dB | +12.8 dB |
| 162.475 (on the tuner's DC term) | 3.0 dB | 3.8 dB | +0.8 dB |
| 162.500 | 2.1 dB | 10.8 dB | +8.7 dB |
| 162.550 (KWO39) | 2.7 dB | 11.8 dB | +9.0 dB |
| band median | | | +0.7 dB |

- **Prediction V2, the median gain over channels with a station is at least 6 dB: CONFIRMED** (7.2 dB raw, 6.4 dB after the
  feedline correction).
- **Prediction V1, KWO39 gains at least 10 dB: NOT CONFIRMED** (9.0 dB raw, 8.2 dB corrected).
- **Control V3, the band median moves less than 3 dB: CONFIRMED** (+0.7 dB), so the gains are signal, not floor.

Every NOAA level this survey took on the horizontal dipole is therefore low by roughly 7 to 13 dB.

### 2. NOAA availability on the vertical dipole (registered Part 2)

Ninety minutes on 162.425 MHz (KZZ81), scored by the frozen pause analysis (`tools/noaapauses.py`, sha 490331ca), against
the same analysis of the horizontal dipole's 90 minutes on 11-04.

| | horizontal, 11-04 | vertical, 11-11 |
|---|---|---|
| clean fraction of 50 ms blocks | 25.2 % | 25.3 % |
| mean clean run | 0.312 s | 0.299 s |
| share of record in pauses ≥ 1 s | 4.25 % | 3.97 % |
| pauses ≥ 2 s | none | none |
| mechanism test (clean blocks are speech-quiet, ≥ 90 %) | 88.2 %, not confirmed | 77.6 %, not confirmed |
| repeat of the broadcast loop (r ≥ 0.30) | 0.130 at 253 s, not shown | 0.225 at 267.5 s, not shown |

- **The clean fraction did not move** although KZZ81's channel was 12.8 dB stronger. The prediction that it would rise is
  met by 0.1 point, which we score as **no meaningful change**: NOAA's availability is set by the gaps in its speech, not by
  signal strength.
- The pause structure reproduces, and the mechanism test fails again.

### 3. Two NOAA transmitters, one capture (registered Part 5)

KZZ81 (162.425) and KWO39 (162.550) are physically separate transmitters, so they could share a reference only by both being
steered to GNSS. From the 90-minute record, each carrier's frequency in its own clean blocks, as a median per 10-minute
window; the receiver's additive offset cancels in the difference and its scale error leaks at most 0.8 ppb.

- **The difference is −103.4 to −105.7 Hz in all 7 scorable windows, about −640 ppb: SEPARATE REFERENCES** (the registered
  criterion was agreement within 2 ppb). It held within about 14 ppb over 80 minutes.
- Which station is off nominal is not determined: BBG1 is not GNSS-referenced.
- Caveat: 162.550 MHz is shared by KWO39 and a second station (WNG536). The carrier measured is assumed to be the stronger
  KWO39, which was not shown. A mixture could bias it, but could not produce a 640 ppb offset held to 14 ppb.

### 4. Airport voice on the vertical dipole (registered Part 2)

The frozen v5a analysis (`tools/airbandcarriers5.py`, sha 12b7c2cf) on the night of 11-11, 637 cycles of four tunes, against
the same analysis of the horizontal dipole's night of 11-04. The ch22 television control was alive in every cycle at about
62 dB, so the night is valid. Detection = a voice-modulated carrier at the ATIS frequency, p ≤ 10⁻⁴.

| ATIS frequency | horizontal, 11-04 | vertical, 11-11 (537 cycles in RAM) |
|---|---|---|
| ARR 125.850 | not observed, 28.4 dB | **observed**, 33.4 dB, p 1 × 10⁻¹⁹ |
| MDW 132.750 | not observed, 22.3 dB | **observed**, 35.1 dB, p 2 × 10⁻¹⁴ |
| DPA 132.075 | not observed, 24.9 dB | not observed, 31.1 dB |
| ORD 135.400 | not observed, p 1.7 × 10⁻⁴ | not observed, p 4.5 × 10⁻⁴ |
| LOT, GYY, UGN | not observed | not observed |

- **Registered predictions: DPA observed, NOT CONFIRMED; ORD observed, NOT CONFIRMED** (again just short of the bar).
- **Unpredicted: ARR and MDW are now detected at overwhelming significance**, from none of seven on the horizontal dipole.
  The 100 cycles taken before the move to RAM agree (ARR observed, MDW p 7 × 10⁻⁴).
- The two nights differ, so propagation and broadcast content are not controlled between them. The controlled comparison
  is result 1, which points the same way.

### 5. VOR on both dipoles (registered Part 3)

Twenty minutes per dipole, tuned 50 kHz above the CGT VOR (114.200 MHz) so that its carrier was not on the receiver's DC
term.

- **Neither record shows a VOR**: no 9960 Hz subcarrier sidebands, and the strongest lines near 114.200 MHz do not form the
  carrier, 30 Hz and 1020 Hz ident structure. The frozen statistic therefore scored an unidentified line (17.2 dB
  horizontal, 24.1 dB vertical), and prediction V4 (horizontal beats vertical by ≥ 6 dB) **is NOT CONFIRMED but says nothing
  about VOR polarization**. Its timing stability is not attributed to VOR.

### 6. The ATSC 3.0 transmitter, RF 12 (registered Part 4 and the bootstrap tests)

- **Detected.** On the horizontal dipole RF 12 stood 10.4 dB over the floor with no 8VSB pilot; a stronger RF 10 station
  served as the required control. Its occupied width did not meet the registered 5.5–6.0 MHz rule (4.6 MHz, broken by one
  dipped bin).
- **Confirmed as ATSC 3.0** by the A/321 bootstrap on a capture taken after the confirmation test was registered: 118 frames,
  each at 594–723 times the correlation median, every spacing one frame period of 246.445 ms, and a wrong-root control
  silent. The first test, on the horizontal capture, FAILED its own threshold, which sat below the noise extreme of a
  70-million-lag search. It is recorded as a failure and was not re-scored.
- **Bootstrap signaling:** minor version 0; frame spacing 200–250 ms; 6 MHz; post-bootstrap rate 6.912 MS/s; preamble
  structure 112 (32K FFT, guard interval 1024, pilot spacing 12, L1-Basic Mode 3), the same in all 236 frames.
- **Arrival resolution on the dongle:** 45–67 ns per frame within 30 s, on the central ~2 MHz of the bootstrap (a bound).
- **Polarization:** the bootstrap is received equally well on both dipoles.

### Swap confirmed from the data

The NOAA gains of result 1 and the unchanged band median confirm that BBG1's input moved to the vertical dipole. The X310's
temporary move to the horizontal feedline for the RF 12 captures (01:59–02:12Z) and back is the lead's change notice.

## Deviations (each recorded before the data it affects)

- VOR tuned 50 kHz above the carrier, not centered on it.
- One antenna swap instead of the registered order, keeping Part 1's two halves adjacent.
- Separate feedlines instead of one cable, with the loss difference corrected as above.
- A second control (RF 10) added for the RF 12 test, and a single-reference confirmation test on new data with a 100×
  threshold after the first threshold failed.
- A float32 timing error in the first bootstrap-resolution run, voided and fixed.
- An ambiguous sign in the bootstrap signaling, fixed by the standard's derivation and checked by validity.
- The 90-minute NOAA capture's sidecar was lost when the capture script ran out of memory computing headroom, after the
  data were complete. On the analysis side, an I/O-only wrapper replaced the frozen tool's network streaming.
- The airband night ran its first 100 cycles to TimeHat's SD card at about 0.5 MB/s, 2.6 times the write budget, before
  it was moved to RAM; about 30 s were lost in the switch.
- BBG1 dropped off USB twice during bench handling: re-enumerating four times at the swap (~23:44Z, the first vertical
  attempt aborted and repeated) and for two cycles at 02:12Z.

## Bounds

- One site, one receiver, one session per comparison.
- The polarization comparison is controlled; the night-to-night airband comparison is not.
- BBG1 is not GNSS-referenced, so no absolute frequency is reported. The NOAA pair difference and the bootstrap spacing are
  differential within one capture.
- "Not observed" means not detected by the frozen rule at this site and on this night.

## Records

Raw on gt: ~/survey_vdipole/raw (TV tunes, VOR, NOAA 10-minute and 90-minute) and ~/survey_airband_v (seg1, seg2), each with
sha256 lists. NOTES/vdipole-20261108: REGISTRATION (ce3442c8), AMENDMENTS 1–4, DEVIATIONS, RESULT-part1/2/3/4/5, bootstrap
registration with its amendments and results, ANALYSIS_CODE.SHA256. ⚠ OWNER: the ATSC 3.0 time field (NOTES/atsc3-decode,
RESULT-rf12-timefield) needs its own page before the paper's section 5.9 is submitted.
