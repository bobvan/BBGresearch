# FM RDS clock time against UTC, SECOND EPOCH: registration (Survey, 2026-11-25T12:44Z, before capture)
Bob lifted the data freeze on 2026-11-25 to strengthen the survey paper after review ("add measurement details behind the
RDS and PSIP findings"). This repeats the 11-06 measurement UNCHANGED: the rule of ../rds-ct-20261105/REGISTRATION.md
(7fa27fba) with its two amendments applied from the start, the same capture and decode code (rdscap.py 6d4469a9,
rdsct.py 7c546fe2, both verified identical on TimeHat and gt before the run).
- Capture: TimeHat, rtl-BBG1 under radiolock, 2.4 MS/s, ten 185 s windows 89.0 ... 107.0 MHz at 19.7 dB, each written to
  /dev/shm, pulled to gt /exp/survey/rds_epoch2/ (bulk tier), verified by sha256, deleted from the host (amendment 2's method).
- Headroom (amendment 1): a window with clip fraction > 1e-3 is re-captured at the highest step of 14.4, 8.7, 3.7, 0.0 dB
  whose clip fraction is <= 1e-4; only the re-capture is decoded.
- Timing gate (amendment 2): a window is scored only if abs(fitted rate - nominal) <= 10 ppm and median-minus-minimum
  latency <= 50 ms; a failing window is re-captured ONCE; a second failure is reported as failed.
- Classes, uncertainty and what is reported: exactly as on 11-06.
## Recorded differences from 11-06
- ANTENNA: BBG1 is now on the VERTICAL 1.14 m VHF dipole (since 11-10 23:47Z); on 11-06 it was the dipole as then
  mounted. FM broadcast is mixed polarisation; station count and levels may differ for that reason alone.
- Hour: morning (about 13Z) against evening (00:28-02:50Z). Host time: timesyncd as found (status recorded per window).
## The comparison, fixed now
For every station that sent CT in BOTH epochs: its class in each, and the change of its median e. "Persistent" if the
class is the same in both. Stations with CT in one epoch only are listed with the reason if known (not received, no
4A group in 185 s). No station is dropped from either list.
