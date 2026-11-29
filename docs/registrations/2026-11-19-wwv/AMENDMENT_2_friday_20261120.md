# Amendment 2 to PREREGISTERED_friday_20261120.md, Caleb, 2026-11-20, before any Friday capture: if the bench is late
The morning needs Bob's hands (loop back to 10 MHz, BBG2 onto the two-way).  Decided now, before any data:
1. The morning IDENTITY set runs when the bench has been read back, whatever the time; it may slip past 13:19Z.
2. The morning SERIES launches at 14:14:06.5Z if an identity capture has passed by then.  If not, it launches at the first
   second-6.5 after an identity pass, runs its 45 captures, and is reported with its true start time.
3. P-morning was made for 14:14 to 14:58Z.  It is SCORED only if the series starts no later than 14:30:06.5Z.  A later
   start is reported as "P-morning not scored (window moved)", never as passed or failed.
4. P-pair does not depend on the hour and is scored on any series in which the dongle is obtained.
5. If no identity capture has passed by 15:30Z the morning series is not run, and that is reported.
6. FoB1's minutes are fixed by Survey; a late series is simply not paired with FoB1 for the minutes it misses.
Midday and afternoon are unchanged.
