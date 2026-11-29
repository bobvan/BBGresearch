# Common-view floor of the field sync, SECOND EVENING: registration (Survey, 2026-11-25T14:49Z, a day before the run)
Bob approved the schedule change on 2026-11-25. Purpose: a like-for-like repeat of the 10-11 measurement the survey paper
quotes in section 6.4 (TDEV 15-18 ns from 2 to 16 min; 33 / 19 / 18 / 17 / 17 / 15 ns at 30 to 960 s), which is one evening.

## Run (the lead sets and restores the schedule; his change notices give the true times)
Both hosts' pn511 arms at a 30 s cadence on RF 19, 24, 33, planned 23:00Z 11-26 to 03:00Z 11-27, both clocks LOCKED.
contobs is not touched. NewHat's RF 19 arm is scheduled but not promised.

## Analysis: the 10-11 tool, unchanged in its estimator (tools/soopcv.py + soopphase.py, copies hashed here)
- Data: each host's pn511 observation log for the window (the same files the 10-11 run used; pulled by the lead or read
  from bbgnd's cache on gt, whichever holds the 30 s sessions; I record which).
- Window used: from 20 minutes after the lead's "schedule set" notice to his "restored" notice. Any span either host was
  not LOCKED, plus 15 minutes after it, is excluded, taken from exec_mode in the hosts' EXTINT logs (the lead's rule).
- Common view per station: MadHat minus NewHat, each observation referred to its slot epoch by the station rate, unwrapped
  by rate prediction, a straight line removed per segment, segments of at least 20 pairs.
- STATION RATES for the unwrap are NOT the 10-11 constants: for each station the median of that evening's own in-session
  station rate (the logged station_rate column), fixed before any unwrapping. (A wrapped observable's rate must come from
  an independent in-session rate; CLAUDE.md, the wrapped-rate row.) This is the one change to the tool, made now.
- STATISTIC: soopphase.tdev (second differences of m-averages over 6; verified standard) at 30, 60, 120, 240, 480, 960 s,
  of the mean over the arms that deliver at BOTH hosts (at least two); the three-arm mean separately if RF 19 delivers
  (at least 80 % of sessions at both hosts). Per-station TDEV also reported. A point needs at least 10 terms.
- Reported with it: sessions used, unwrap breaks (count and times), segments.

## Decision words, fixed now
- "REPEATS" if the TDEV at 240, 480 and 960 s is each within a factor 1.5 of 10-11's 17, 17 and 15 ns.
- Otherwise "DOES NOT REPEAT": both evenings are reported and the paper's sentence gives the range of the two.
- If fewer than two arms deliver for at least 2 h: "NOT MEASURED", and the paper keeps "one evening".

## Disclosures
- The cell between sessions is still carried by a rate prediction and is not independently verified (section 6.4 says so);
  this repeat does not change that. A two-arm mean is noisier than a three-arm mean by about sqrt(3/2) if arms are independent.
- I have seen, from bbgnd's cache, only session counts and cadence for recent evenings (240 s cadence; NewHat RF 19 weak),
  no timing values.
