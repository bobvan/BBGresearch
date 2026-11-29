# Pre-registered: WWV's 5 MHz carrier through the night of 2026-11-20 UTC (Caleb, written 03:53Z, before any series)
Runs ONLY if an identity capture of wwv5_id_1 (03:52-03:57Z) returns TONE PASS under PREREGISTERED_wwv_5_and_15MHz.md.
Rule and script: PREREGISTERED_wwv_carrier_series.md with --carrier-mhz 5 (series_wwv_carrier_p.py, sha256 76f7fb6f...).
FOUR SERIES, each 45 captures of 9 s, one a minute, launched at second 6.5 (captures within seconds ~9.5 to 18.5):
  N1 from about 04:01Z     N2 from 07:00Z     N3 from 10:00Z     N4 from 12:30Z (through local sunrise)
RSPduo, IFGR 40, tune 5.3 MHz; the enlarged P-LOOP left as Bob peaked it for 5 MHz at about 03:45Z; rspduo free between.
REPORTED for each series, whatever it is: captures taken, used, and not used with the reason; the mean, standard
deviation and range of the carrier (midpoint of the scheduled tone's sidebands) on the comb's scale; the comb line's level
and the receiver's scale; bbgld's mode from the sidecars.  A series in which bbgld is not LOCKED is listed and not used.
A series with fewer than 10 captures used is reported as "not obtained".
NO PREDICTION is made for the size or sign of the offset in N1 to N3.  ONE prediction, for N4 only, from the morning of
2026-11-19 at 10 MHz (+0.160 Hz at 10 MHz, i.e. +16 ppb, on a path shortening after sunrise): if N4 is obtained, its mean
is POSITIVE.  If it is negative or within one standard error (sd / sqrt(n/3)) of zero, the prediction FAILED and is
reported so.  Nothing here is a test of the comb's scale, and nothing is claimed about September.
Identity is not re-scored before N2 to N4; each used capture carries its own tone pair, which is what marks the carrier.
