# AMENDMENT-3 to c46608a2 (corrects AMENDMENT-2) — registered 2026-11-12 ~02:30Z
AMENDMENT-2's scoring is VOID by a design error, recorded with its numbers (RESULT-noaa-cv-VOID-design-error.json): it
searched the lag within +-2 s of each piece's START, but paired pieces at the two sites started 7 to 24 s apart, so the true
alignment always lay outside the search (the chosen lags hit the +-40-block edge or scattered). The intent, stated in the
original registration, was host-time matching. Corrected rule, everything else in AMENDMENT-2 unchanged:
- For each pair, the lag search is centred on the host-time start difference converted to blocks, L0 = round((tb - ta)/0.05),
  and covers L0 +- 40 blocks (+-2 s, the residual radio-open uncertainty).
- Cross-validation as before: the lag is fitted on one station and C1 tested on the other, both ways; null at +10 s.
