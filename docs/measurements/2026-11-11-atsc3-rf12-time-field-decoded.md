# The ATSC 3.0 time field, decoded from the air: nanosecond-precise, at GPS rate, and 11.885 s from TAI

**MEASURED** 2026-11-11 01:59–02:12Z (captures) and 02:20–03:00Z (decoding), FoB0. Survey (decoder and analysis), the lead
(captures). Detection of the transmitter and its bootstrap is on the companion page
`2026-11-10-vertical-vhf-dipole-noaa-airband-vor-atsc3.md` §6.

## Why

ATSC 3.0 (A/322) lets each frame's preamble carry the TAI time at which that frame's bootstrap left the antenna, at up to
nanosecond precision. It is the field the Broadcast Positioning System uses (Mondal, Weller & Matheny 2021). A survey of
what stations send should read it from the air and compare it with GPS.

## Conditions

| | |
|---|---|
| transmitter | the market's one ATSC 3.0 station, RF 12 (204–210 MHz) |
| receiver | USRP X310, WBX-120, RX2, 12.5 MS/s at 207.000 MHz, gain 27.5 dB, ADC peak 0.143–0.154 FS, no overflows or gaps |
| reference | GNSSDO+ 10 MHz and PPS; device time set with `set_time_next_pps` to the UTC second on the PPS grid (the integer from MadHat's NTP-disciplined clock, held within 0.25 ms of a GPS server and checked whole-second after setting); TAI = UTC + 37 s. No PHC in the path, so the bbgld-era inter-receiver term does not enter |
| antenna | the horizontal 1.14 m VHF dipole's spare feedline, moved onto RX2 temporarily (the lead's change notice, both ways, read back from the data) |
| captures | 4 × 20 s, 01:59–02:12Z, raw sc16 with sidecars and sha256 (the lead's `rf12cap.py`) |
| decoder | Survey's Python decoder (`NOTES/atsc3-decode/`: `atsc3_preamble.py`, `atsc3_l1.py`, `atsc3_l1d.py`, hashes in `CODE.SHA256`), built from A/321 and A/322 and validated against the reference transmitter gr-atsc3 (drmpeg) by line-for-line ports of its encoders; on the air the arbiter is each block's CRC-32 |

## Method

1. Band-limit to RF 12's occupied ±2.92 MHz. A CW line at 210.000 MHz, 67 dB over the median bin, otherwise dominates every
   lag correlation.
2. Find each frame's bootstrap by correlation with the A/321 symbol-0 reference (major 0, minor 0) at 6.144 MS/s, and refine
   its arrival by parabolic interpolation.
3. Locate the first preamble symbol 2 ms later. The bootstrap signals preamble structure 112: 32K FFT, guard interval 1024,
   pilot spacing 12, L1-Basic Mode 3. Resample to 6.912 MS/s and estimate the carrier offset from the guard interval and the
   pilots.
4. Take the FFT. Equalize on the 2,177 preamble and 180 continual pilots (the first symbol uses 26,113 carriers and 23,756 data
   cells). Frequency-deinterleave and weight each cell by its channel gain.
5. Decode L1-Basic (16K LDPC rate 3/15, Type A, with shortening, puncturing and BCH) and check its CRC-32. Then decode
   L1-Detail in the FEC mode L1-Basic names (here mode 3: 6/15, Type B), check its CRC-32, and read the time fields.

## Results

- **322 of 324 frames passed both CRC-32 checks** over the four captures.
- **L1-Basic:** time_info_flag = 3, so time is sent at **nanosecond precision**. L1-Detail is 29 bytes in FEC mode 3 (644
  cells), and the preamble is one symbol.
- **The field steps exactly one frame period, 246.444444 ms, per frame.** That matches the bootstrap spacing measured on the
  GPS-referenced receiver.
- **Arrival minus stated emission time = 11.885 s on every frame** (quoted to the ms, see the caveat below).
  - Per-frame scatter within a 20 s capture: sd 12.4, 13.9, 14.7 and 15.0 ns. That combines the receiver and the transmitter.
  - Capture means over 261 s: 0, +3.3, −25.9 and −28.6 ns. Within-capture slopes run from −0.4 to +0.04 ns/s.
  - So **the station's frame clock runs at the GPS rate to about 0.1 ppb** over those 4.4 minutes. That cannot tell a
    GNSS-disciplined clock from a good free-running one.
- **The 11.885 s offset is not a leap-second confusion** (that would give 19 s or 37 s). Possible causes: a configured offset,
  an emission delay the station does not compensate, or a mis-set time source. The survey can measure it but not attribute it.
- **The capture side is bounded to whole seconds.** The device time's integer comes from a clock held to 0.25 ms of a GPS
  server, and its fraction is the GNSSDO+ PPS grid. Any error on our side is therefore a whole second, never 0.885 s.

## Locating caveat

The arrival time includes the radio path delay from the transmitter to the receive site. So the offset's value below a
millisecond is a locating quantity, and this page quotes it only to the millisecond. The full value is in the survey's
NOTES. Differences between frames and between captures are not locating, and are quoted in full.

## Bounds

- One station, one site and four minutes.
- The cause of the offset is not determined. The question has been put to a BPS contact, by Bob.
- Whether this station is configured for BPS is not known. The published BPS field tests (KWGN, Denver) report nanosecond
  offsets with initial offsets removed, and do not name this station.

## Records

- Raw: the lead's captures, gt `~/bbg-archive/rf12-x310-20261111/`, with SHA256SUMS.
- Decoder, per-frame results and the full offset: `NOTES/atsc3-decode/` (`rf12_timefield.jsonl`, `RESULT-rf12-timefield.md`).
- Standards: ATSC A/321:2024-04 and A/322:2024-04 (doclib).
- Reference transmitter: drmpeg/gr-atsc3, read only (GPL; not vendored).
