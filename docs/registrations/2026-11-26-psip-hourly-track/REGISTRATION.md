# PSIP system time: hourly passes for a day (Survey, 2026-11-25T17:07Z, the day before)
Bob, 11-25: do the offsets shift, independently or together, or is it us? The two epochs gave one station of nine in
specification each time, a different one, with changes of up to a second in a whole-second field.
## Capture (the lead; MadHat X310, WBX RX2, DB8e combined via Channel Master port 1, 15 dB, 10 MS/s)
From about 12:30Z 11-26 for about 24 h, one pass an hour over RF 19, 21, 22, 23, 24, 25, 26, 27, 32, 33, 35, 36 (every
station that has decoded on either date), 2 s each, each pass with its own set_time_next_pps and check as on 11-25. A
channel that overflows is retried once in a second invocation, else recorded missing. To /exp/survey/psip_track/.
## Decode: psipstt.py add71a41 unchanged; every CRC-valid STT; e = stated UTC - arrival; u = 1.1 ms per pass.
## Per station, from e over the passes (using each pass's STT nearest the capture start, and the range over its STTs)
- "CONSTANT" if every pass's e lies within 50 ms of the station's median.
- "STEPS" if e changes between consecutive decoded passes by more than 0.2 s and stays (sizes and times listed; whether
  each step is a whole number of seconds within 20 ms is stated).
- "DRIFTS" if a straight line fits with a slope at least 3 times its uncertainty and no step; rate in ppm.
- "WANDERS" otherwise (range given).
## Ours or theirs
- A change shared by EVERY decoded station in one pass is OURS (that pass's second label or time set): the pass is
  flagged, and the median over stations of each pass's change is the test. Each pass has its own time set, so a
  mislabelled second would show as exactly 1 s on all stations of that pass.
- Decodability per station per pass is reported (it changed between the two epochs); a station is classed only if it
  decodes in at least 8 passes.
## Not claimed: why a station lags (encoder and multiplexer latency or a clock). One site, one day.
