# Extension 1 to the tie-test registration: more nights (Caleb, 2026-11-26, before any capture of a further night)

Bob, 11-26: repeat on more nights (and stations, if the lead can arrange it) up to the paper's deadline. The first night
is scored and reported and is NOT re-scored. For each further night, the SAME rule (registration, Amendments 1 to 3),
the SAME scorer (score_tie_v3.py, sha256 ac1230d4eef4f68b...; only the default utc_base may change with the run, given on
the command line or in the rows, recorded per night), gated and ungated as before, T3's injection first.
- Each night is reported by itself, pass or fail, and the POOLED count is reported too: total slip events over total
  later tie pairs, per site. A night that is inconclusive by the sufficiency rule is reported as such and still pooled.
- No night is left out for its result. A night left out for a fault (the X310's time not intact, contobs not running)
  is named with the fault, decided before its difference is formed.
- Another station (RF 19 or RF 24 on the consumer receivers) is scored the same way and reported separately; it is not
  pooled with RF 33.
- Not covered by this extension, and needing its own registration first: any test of a chain's ABSOLUTE cell.
