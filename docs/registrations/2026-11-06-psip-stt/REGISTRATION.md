# ATSC PSIP System Time Table vs UTC, every UHF channel received. Registered BEFORE any channel is decoded.
Bob, 2026-11-05: a comprehensive survey documents the observed inaccuracy of broadcast time codes. A/65: system_time
(GPS seconds) is "accurate and correct to within ±1 second … as timed at the arrival in the decoder of the Transport
Stream packet containing the last byte of the system_time field"; GPS_UTC_offset is the leap-second count (18 now).
## Data (the lead's capture; nothing read yet beyond the sidecar keys)
MadHat X310, WBX RX2, DB8e combined via CM-3424 out 1, gain 15 dB, 10 MS/s, 2 s full-rate per channel, ch14–36, 2026-11-06
00:47:52–00:50Z. utc_sample0 from set_time_next_pps on the GNSSDO PPS, integer second labelled from host UTC (device −
host +0.82 ms at the check): absolute u = 1 ms (labelling) + 0.1 ms (arrival-time resolution, one segment).
## Decode (psipstt.py, sha in SHA256; selftest passing)
Each channel's 2 s, through atsc_tsid's chain; every CRC-valid STT section; e = (UTC the STT states) − (arrival).
## Per channel, reported:
- Decodability:
  - NOT DECODED if no RS block is valid (below threshold: bounded by our SNR, says nothing about the station);
  - else the RS-valid fraction.
- For decoded channels:
  - STT ABSENT if no CRC-valid STT in a decode with ≥ 50 % RS-valid blocks (A/65 sends STT about once a second, so absence
    over ~2 s of good data is itself a finding);
  - else n_STT, min(e), max(e), GPS_UTC_offset, protocol_version and the daylight_saving field as broadcast.
- Class (system_time is an INTEGER second, so judge every STT):
  - WITHIN SPEC iff every e lies within [−1 − u, +1 + u] s;
  - OUT OF SPEC iff any abs(e) > 1 + u;
  - WRONG TIME if any abs(e) > 30 s;
  - LEAP-SECOND COUNT WRONG if GPS_UTC_offset ≠ 18.
- Descriptive, not scored: e's sub-second position (whether stations appear to truncate, round, or lead).
- Bound: one capture, one site, 2 s per station; VHF not covered.
