# AMENDMENT-2 to c46608a2 — NOAA co-occurrence alignment (registered 2026-11-12 ~02:20Z, after capture, BEFORE any block array
# was read; the arrays exist on gt but no statistic has been computed from them)
Problem: each piece's start time is the host clock read BEFORE rtl_sdr opens the radio, so the first sample's time is
uncertain by up to a few hundred ms, larger than the registered +-50 ms matching window; host-time matching would dilute C1.
Fix (cross-validated, so the alignment cannot flatter its own test):
- Pair pieces across sites by nearest start time (both sites started pieces within ~7 s of each other).
- For each pair, the lag L is the integer number of 50 ms blocks in [-40, +40] (+-2 s) maximising the count of jointly clean
  blocks of ONE station (the "aligner"); C1 is then evaluated on the OTHER station (the "tested") at that L.
- Run both ways: align on KZZ81 and test KWO39; align on KWO39 and test KZZ81.
- C1 (unchanged): co-occurrence of clean blocks at the tested station >= 3 x the independence product (fA x fB), pooled
  over pairs. Also reported: the same statistic at a lag shifted by +10 s (a null that keeps both sequences' structure).
- Recorded deviation: 12 pieces per site (60 of 90 min) because the backlog rule waited for each pull (~7.3 min cadence).
