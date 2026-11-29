# AMENDMENT-2 to the scorer — POST HOC, registered 2026-11-13T21:54:59Z (Bob: "happy to analyze skipping the fades")
New scorer sha256: 5a8af61de692cfb790f85e3345251034fecef9ed6458ba3188b13c7aae1ea711
Seen before this was written: all three 30-minute tracks' frozen scores (none scored), and a descriptive look at each
(levels and peak frequency per 10 s; the 100 Hz amplitude distribution and flip times of the 114.55 MHz track).
Rule added, behind --skip-fades only (the frozen path is unchanged and still reports "PHASE NOT SCORED"):
cut the record at every 100 Hz phase step over 1.5 rad, drop 1 s either side, keep runs >= 30 s; score each run at 10 Hz
and pool OADEV/TDEV over runs with the number of terms as weight, a tau only from runs >= 4 tau long; the VOR checks run
on the longest run alone. Every number from it is to be labelled as amended after the data were seen.
Parameters (1.5 rad, 1 s, 30 s) were chosen once, from the flip statistics, and not varied to see their effect.
