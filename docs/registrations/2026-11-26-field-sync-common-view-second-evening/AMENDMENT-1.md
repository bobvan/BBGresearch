# Amendment 1 (Survey, 2026-11-27T03:05Z): filed after reading session COUNTS and the station_rate column only; no y or z read
1. WINDOW: 23:12:32Z 11-26 to 03:00:07Z 11-27 (20 min after the lead's notice, as logged last night). Both hosts LOCKED
   for every second of it (the lead, from exec_mode). No exclusion.
2. ARMS: NewHat's RF 19 was detected in 31 of 455 sessions (7 %): the three-arm case does not exist. The primary result
   is the mean of RF 24 and RF 33, as the registration provides ("the arms that deliver at both hosts, at least two").
3. STATION RATES for the unwrap and the slot referral. The registration says: the median of the evening's own in-session
   station_rate column. Read now (rates only): that column is a per-session estimate from 2 s of capture, scattered by
   +-50 to 100 ppb, absent for NewHat's RF 24 (one row) and RF 19, and its medians disagree between hosts for the same
   station (RF 33: -32 at MadHat, -2 at NewHat). It is not a usable rate. An independent and far better one exists: the
   X310's hardware-timestamped field-sync rates of the night before (2026-11-26 page): RF 19 +93.76, RF 24 -10.29,
   RF 33 +22.69 ns/s, each good to about 0.01 ns/s. RF 19 and RF 33 agree with the 10-11 constants (92.8, 22.8); RF 24
   has changed since (it was +79.0). RULE, fixed before any y or z is read: the X310's three rates are used.
   Why this cannot steer the result: at a 30 s cadence the unwrap's alias spacing is 15,625 ns / 30 s = 521 ns/s, so
   any rate within 260 ns/s gives the same integers; and the two hosts' sessions start 0.2 s apart in their slots
   (0.7 s and 0.5 s), so a rate error of 10 ns/s moves the referral by 2 ns, the same every session.
4. TOOL: soopcv_v2.py = soopcv.py with (a) those rates, (b) the 10-11 observe-only windows removed (not this evening's),
   (c) the mean taken over RF 24 and RF 33. The estimator (soopphase.tdev) and everything else are unchanged.
