# ATSC PSIP system time against UTC, SECOND EPOCH: registration (Survey, 2026-11-25T16:03Z, before any channel is decoded)
Repeats the 11-06 measurement UNCHANGED after review of the survey paper (Bob lifted the data freeze, 11-25): the rule of
../psip-stt-20261106/REGISTRATION.md (cf9c7fe6) and the same decoder (psipstt.py add71a41, atsc_tsid.py 8cc1331e; hashes
verified identical today). Nothing read yet beyond one sidecar's keys.
## Data (the lead's capture, /exp/survey/psip_epoch2/)
MadHat X310, WBX RX2, DB8e both halves combined via Channel Master splitter port 1 (the 11-06 feed), gain 15 dB, 10 MS/s,
2 s per channel, RF 14-36, 15:54:27-15:56:45Z 11-25; RF 22 and 23 overflowed in that pass (three tries) and were retaken
clean at 15:57:10Z in a second invocation with its own time set. Time base as on 11-06 (set_time_next_pps on the SXT-D
PPS, second labelled from host UTC): u = 1 ms + 0.1 ms.
## Reported: exactly as on 11-06 (decodability, STT present or absent, every e, GPS_UTC_offset, the classes).
## The comparison, fixed now
For every station decoded on BOTH dates: its class on each, and the range of e on each. "PERSISTENT" if the class is the
same. Stations decoded on one date only are listed as such. system_time is a whole second, so a station's e moves by up
to 1 s with where the capture falls; a change of e is called a change only if the two dates' ranges of e do not overlap
after allowing that 1 s.
## Differences recorded: morning (09:54 CST) against evening; nineteen days later; RF 22/23 from a second time set.
