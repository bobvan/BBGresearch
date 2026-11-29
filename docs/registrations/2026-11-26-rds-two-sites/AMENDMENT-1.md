# Amendment 1 (Survey, 2026-11-25T17:08Z, the day before; nothing captured)
The registration says NewHat's host time is "chrony on the PHC". WRONG (the lead's correction, measured 17:1xZ 11-25):
NewHat has no chrony; its REALTIME is disciplined by ntpsec over the Internet (selected peer offset +0.49 ms, others +0.2
to +6 ms, jitter 0.1 to 1.1 ms, poll 1024 s) and is NOT fed from the PHC. So FoB1's host time is good to about a
millisecond, the same class as TimeHat's timesyncd, not better. The comparison rule (abs(d) <= 0.1 s) is unaffected.
Script: fob1_rds_cap_v2.sh records "ntpq -pn" where v1 recorded "chronyc tracking" (three lines; nothing else changed).
rtldirect: the lead uses NewHat's installed copy (~/bbg/prod/tools) and reports its hash; TimeHat's side copy is recorded
here for comparison. A difference in rtldirect between the sites is a recorded difference, not a blocker.
a2cdfc4d0ccc9a12
