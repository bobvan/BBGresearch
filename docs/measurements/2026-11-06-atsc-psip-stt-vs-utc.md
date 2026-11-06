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

Registration, decoder copy, per-channel output and summary: `NOTES/psip-stt-20261106/` (registration sha256 cf9c7fe6…,
registered 00:50:43Z). Raw IQ: ~/survey_x310/x310stt_20261106_0047/ on gt, sha256-verified against MadHat.
