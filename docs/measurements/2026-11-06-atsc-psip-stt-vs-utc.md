# ATSC PSIP system time against UTC: 1 of 9 decodable stations within the ±1 s specification

**MEASURED** 2026-11-06 00:47:52–00:50Z (18:47–18:50 CST on 11-05), FoB0. Survey. Scored against a rule registered before
any channel was decoded.

## Why

ATSC 1.0 carries the time of day in the PSIP System Time Table (STT, A/65). It is one of the broadcast time codes a survey
of signals of opportunity should measure rather than assume, alongside FM RDS clock time
(`docs/reference/broadcast-time-codes-as-anchors.md`). A/65 defines `system_time` as a count of GPS seconds since
1980-01-06T00:00:00Z, and `GPS_UTC_offset` as the leap seconds between GPS time and UTC. The time is to be "accurate and
correct to within plus or minus one second ... as timed at the arrival in the decoder of the Transport Stream packet
containing the last byte" of the field.

## Conditions

| | |
|---|---|
| receiver | X310, WBX RX2, gain 15 dB, 10 MS/s, tuned to each channel's centre |
| antenna and feed | DB8e, both halves combined, through CM-3424 output 1 |
| capture | 2 s of full-rate IQ per channel, ch14–36, in one pass of about 2 minutes; 23 of 23 channels clean (ch14 retried once after one overflow) |
| time base | `set_time_next_pps` on the GNSSDO+ PPS, with the integer second labelled from the host's NTP time at 0.25–0.55 s into the host second; device minus host +0.82 ms at the check. Absolute uncertainty u = 1 ms of labelling plus 0.1 ms of arrival-time resolution |
| decoder | `tools/psipstt.py` on the 8-VSB chain of `tools/atsc_tsid.py` (proven on air 2026-10-17 by decoding 13 stations' TSIDs) |
| measurand | per CRC-valid STT, e = (the UTC it states, `system_time − GPS_UTC_offset`) − (arrival time of its packet's last byte) |
| capture by | the lead (`x310_stt_cap.py`: `x310_pilot_cap.py` plus the time-setting block) |

`system_time` is a whole number of seconds. So one STT bounds a station's time only to a one-second window, and judging
against the specification needs every STT. Arrival is the moment the packet's last-transmitted byte arrives. The
convolutional byte interleaver spreads a packet over 52 segments, so that is up to 4 ms after its first byte.

## Result

| RF | station (TSID from our 10-17/18 decodes) | RS blocks valid | STTs | e (s) | class |
|---|---|---|---|---|---|
| 19 | WGN-TV | 100 % | 2 | −2.365, −2.355 | out of spec |
| 21 | WJYS | 100 % | 2 | −1.780, −1.770 | out of spec |
| 22 | WLS-TV | 100 % | 2 | −1.796, −1.787 | out of spec |
| 24 | WFLD | 100 % | 2 | −1.732, −1.722 | out of spec |
| 25 | WTTW | 97.5 % | 3 | −1.43, −2.23, −2.03 | out of spec |
| 26 | WPVN-CD | 98.6 % | 7 | −18.37 to −19.04 | out of spec |
| 27 | WILC-CD | 100 % | 2 | −18.362, −18.356 | out of spec |
| 35 | WGBO-DT | 100 % | 3 | −0.878, −0.678, −0.477 | within spec |
| 36 | WRJK-LD | 100 % | 0 | — | **no STT** in 2 s of fully valid data |
| 23 | | 7.9 % | 0 | — | not assessed (below half valid) |
| 14–18, 20, 28–34 | | 0 % | — | — | not decoded: below our decoder's threshold on this capture, which says nothing about the station |

- **Of nine decodable stations, one was within ±1 s, seven were outside it, and one sent no STT at all.**
- Every STT carried the correct leap-second count, 18. Every `daylight_saving` field read 0x6000 (DS_status 0, not in
  daylight time), correct for this date. `protocol_version` was 0 throughout.

## Reading (descriptive; the registration did not score these)

- **A common lag of 1.7–2.4 s.** Five stations under different owners lag by similar amounts. That points to latency in
  the transmission chain more than to five wrong clocks [A]: a time stamped upstream, then delayed through multiplexing,
  encoding and the studio-to-transmitter path. The specification times the field at the receiver, so the lag counts
  against it either way.
- **Two stations 18.4 s behind: the leap-second count plus 0.4 s.** That is the arithmetic of a `system_time` loaded with a
  UTC second count. A receiver subtracting the correct 18 s offset then lands 18 s behind [A]. The cause is the stations';
  whether these two Class A stations share PSIP equipment is unknown.
- **STT rates differ:**
  - most stations send one every 0.99 s;
  - WPVN-CD sends one every 0.23–0.33 s;
  - WTTW sent two STTs 0.8 s apart naming the same second.
- **WGBO-DT is within specification now and cannot stay there.** It sends an STT every 0.80 s and advances the stated second
  by one each time, so its e grows by 0.2 s per STT: its broadcast time runs 25 % fast. That looks like a counter advanced
  per insertion rather than a clock that is read [A, three STTs]. A longer capture would show whether and how often it
  resynchronises.

## Why the time base is not the explanation

The capture's integer second comes from the host's NTP time, labelled mid-second (0.25–0.55 s into it), and the host agreed
with the PPS to 0.82 ms. A whole-second slip on our side is therefore excluded by construction, and anything below 1 ms is
irrelevant against a one-second specification. The 18-second pair is also relative to the other stations in the same
capture, so it cannot come from our clock.

## Bounds

- One 2 s look per station, at one site, UHF only. VHF stations are not covered; the DB8e is a UHF antenna.
- Fourteen channels did not decode on this capture. Our 10-17 work decoded more stations with longer equalisers, so a
  second pass could extend the table.
- A station's behaviour over hours is not measured.
- The classes are against A/65's ±1 s at our antenna. We did not measure what a consumer receiver displays.

## Records

Registration, decoder copy, per-channel output and summary: `docs/registrations/2026-11-06-psip-stt/` (registration sha256 cf9c7fe6…,
registered 00:50:43Z). Raw IQ: ~/survey_x310/x310stt_20261106_0047/ on gt, sha256-verified against MadHat.


## Second epoch, 2026-11-25: again one station of nine within specification, and not the same one

**MEASURED** 2026-11-25 15:54–15:57Z (09:54 CST), nineteen days after the first, on the same receiver, antenna feed
(DB8e, both halves combined, Channel Master splitter port 1), gain and rate; captured by the lead. Same rule and decoder
(hashes verified identical), with the comparison registered before any channel was decoded
(`docs/registrations/2026-11-25-psip-second-epoch/`). RF 22 and 23 overflowed in the first pass and were retaken clean a minute later with their
own time set. Asked for after review of the survey paper.

| | 11-06 | 11-25 |
|---|---|---|
| stations decoded | 9 (RF 19, 21, 22, 24, 25, 26, 27, 35, 36) | 9 (RF 19, 21, 22, 23, 24, 25, 27, 32, 33) |
| within ±1 s | 1 (RF 35) | 1 (RF 24) |
| lag of the others | 1.7–2.4 s; two at 18.4–19.0 s; one sends no STT | 1.0–4.2 s; one at 18.9 s |
| leap-second count | 18 on all | 18 on eight; **17 on RF 23** |

The six stations decoded on both dates (e = stated UTC minus arrival, range over the tables received):

| RF | 11-06 | 11-25 | class |
|---|---|---|---|
| 19 | −2.37 to −2.36 s | −2.45 to −2.44 s | out, out |
| 21 | −1.78 to −1.77 | −1.23 to −1.22 | out, out |
| 22 | −1.80 to −1.79 | −2.58 to −2.57 | out, out |
| 24 | −1.73 to −1.72 | −0.75 to −0.74 | out, **within** |
| 25 | −2.23 to −1.43 | −2.08 to −1.68 | out, out |
| 27 | −18.36 | −18.87 to −18.86 | out, out |

- **Five of six are persistent** by the comparison fixed in advance; RF 24 moved by a second and into specification.
  No change exceeds the one-second allowance the rule gives a whole-second field.
- **Every error on both dates is a lag.** No station stated a time ahead of UTC.
- **Twelve stations over the two dates,** because which stations decode at this site changes from day to day: RF 26, 35
  and 36 decoded on 11-06 and not on 11-25, RF 23, 32 and 33 the reverse, at similar received levels. That is our
  reception, not the stations.
- **New:** RF 23's leap-second count is 17 where the current value is 18; with it, its stated UTC is 1.0 s behind arrival.
  RF 32 lags 4.2 s.
- **Bounds:** two passes of 2 s per station; UHF only; one site.


## A day of hourly passes, 2026-11-26/27: one station of eleven inside ±1 s all day; two clocks seen drifting; and a correction to the two-date reading

**MEASURED** 24 passes from 12:29:45Z 11-26 to 11:29:45Z 11-27, the same receiver, feed, gain and decoder, twelve
stations per pass, each pass with its own time set from the PPS (the lead ran them). Registered the day before
(`docs/registrations/2026-11-26-psip-hourly-track/`). Asked for by Bob, to see whether the errors drift, step or hold, and whether it is us.

**⚠ Correction to the two sections above.** `system_time` is a whole second, and most stations send the table at an
interval that is not one second: 990 ms (RF 19, 21, 22, 24, 33), 995 ms (RF 27), 800 ms (RF 25, 35), 313 ms (RF 26). So
the stated second and the arrival slide against each other, and the error runs through a sawtooth one second deep. A
2 s look samples that sawtooth at one phase. "One station within ±1 s on each date, not the same one" and "RF 24 moved
by a second and into specification" were that sampling, not a change at the station. They are withdrawn. The range
over a day is the honest figure:

| RF | error over the day (stated UTC minus arrival) | table interval | inside ±1 s |
|---|---|---|---|
| 23 | −0.27 to −0.65 s | 1,000 ms | **all 24 passes** (leap count 17, not 18) |
| 35 | −0.40 to −1.33 s | 800 ms | some passes (14 decoded) |
| 24 | −0.50 to −2.24 s | 990 ms | some |
| 21 | −1.25 to −2.50 s | 990 ms | none |
| 22 | −1.15 to −2.67 s | 990 ms | none |
| 19 | −1.05 to −2.91 s | 990 ms | none |
| 25 | −1.37 to −2.29 s | 800 ms | none |
| 33 | −1.97 to −3.60 s | 990 ms | none |
| 32 | −4.59 to −6.28 s | 1,000 ms | none |
| 27 | −18.06 to −18.90 s | 995 ms | none |
| 26 | −18.24 to −19.75 s | 313 ms | none |
| 36 | no table decoded | — | — |

- **One station of eleven stayed inside the specification all day.** Every error on every pass is a lag.
- **Two stations send the table exactly once a second, and their clocks show directly.** RF 32's error rises in a
  straight line, **+10.8 ppm** (0.93 s a day), and was put back by **1.70 s** between the 09:29Z and 10:29Z passes.
  RF 23's falls at **−3.9 ppm** (0.34 s a day) with no step. These are free-running clocks, one of them reset.
- **It is not us.** RF 32's readings sit on their line to 2.5 ms rms across 21 passes, each with a fresh time set: that
  bounds our own pass-to-pass timing. No pass shows the same whole-second shift on all stations.
- **Deviation:** the registered rule called any persisting change over 0.2 s between passes a step; for the nine
  stations with a sliding table it reports the sawtooth as steps. Its output is kept
  (`RESULT-as-registered.txt`) and not used; the table above replaces it.
- **Bounds:** one day, one site; UHF only; an independent decoder has not been run on PSIP (it has on RDS).
