# Amendment 2 (Survey, 2026-11-25T12:43Z, before any capture): the lead's capture details, accepted
- Device time is UTC seconds since UTC midnight with the base recorded; a run crossing 00:00Z runs past 86,400 (no reset).
  The reducer already carries integer second and fraction separately; nothing changes.
- The lead reads get_time_last_pps before every capture and records it. A capture after a missed or extra pulse is marked
  and the time is NOT re-set. Rule added now: captures after such an event are scored as a SEPARATE segment (a whole
  second's step would otherwise be folded by the field period into an arbitrary phase step); TDEV is computed within
  segments only and pooled by terms.
- PRECONDITION (the lead, measured 12:50Z): MadHat's record of the SXT-D PPS has been broken since 04:40Z 11-25. No run
  starts until Bob has checked the PPS tee and cable and both legs have been clean for an hour.

## Added 2026-11-25T14:52Z, before any capture
Antenna on the X310's WBX RX2, from Bob directly: the DB8e, both halves combined, via Channel Master splitter port 1 (the
feed of the 11-06 PSIP pass). The lead's correction: device time counts the 10 MHz after ONE PPS set, so later stray
pulses do not move it; they show only in the recorded latch. MadHat's SDP2 PPS record went clean about 14:45Z after ten
broken hours; the lead reads a one-hour watch at about 15:55Z before deciding on tonight.

## Added 2026-11-25T14:55Z, before any capture: start hour and settled conditions (the lead)
- Start moved from evening to about 15:55Z 11-25 if the PPS watch is clean (Bob's question; no rule depends on the hour).
  Planned 20 h, to about 12:00Z 11-26. Day and night halves will be reported separately as well as pooled (added now:
  split at local sunset/sunrise is NOT used; the split is simply first half / second half of the clean run by time).
- Gain 15 dB (headroom at 14:52Z: ADC peaks 0.08 to 0.14 on RF 33/19/24). Antenna: DB8e, both halves combined, via
  Channel Master splitter port 1. Device time = UTC seconds since 00:00Z 11-25, running past 86,400.
- Files: /exp/survey/fieldsync_x310/fs_rf<NN>_<t_cmd>.ci16 with .json, RUN.json, pull.log. The reducer reads .ci16 as
  interleaved int16 I,Q (same as it was written for).
- I may reduce captures as they arrive to check the capture is sound (fields detected, clean flags, ADC peak). The
  TDEV and the verdict are computed once, on the whole run, after it ends; an interim look at the first three hours is
  for fault-finding only and its TDEV will not be quoted.
