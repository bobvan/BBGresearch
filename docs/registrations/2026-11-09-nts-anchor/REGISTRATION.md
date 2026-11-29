# Internet NTS as a UTC anchor, against GNSS truth: Wi-Fi (FoB1) vs wired (FoB0). Registered before the series is read.
Data: the lead's witness recorder, ~/witness/<host>-witness-YYYYMMDD.csv on NewHat (FoB1) and MadHat (FoB0), every 64 s
from ~16:14Z 2026-11-09. Read-only pulls (NewHat at bwlimit 2000). Columns as the lead described: t, mode, o_sys, sys_jitter,
d = PHC − REALTIME − 37 s, w = o_sys − d, and per-peer JSON (remote, tally, delay, offset, jitter).
Rows used: bbgld mode LOCKED only (GNSS truth valid). The first 2 h after any ntpsec/bbgld restart are excluded.
Window: ≥ 72 h, or until NewHat's wired Ethernet lands (Bob, later this week), whichever comes first. That change is a hard
BOUNDARY: Wi-Fi rows before it and wired rows after it are analysed separately, never pooled.
## Quantities
1. **Anchor error of ntpsec's combined time, e = w** (UTC(NTS via ntpsec) against UTC via GPS, sign as bbgad_ntp).
   - Report per host: sd, MAD, 5–95 % range, max abs.
   - The mean only with "includes ntpsec's hand-set −2.5 ms per-server bias" beside it.
   - The ANCHOR RESOLUTION for Figure 6.1 is the 95th percentile of abs(e − median(e)): the one-shot error a clock acquiring
     from NTS should expect, around the bias.
2. **Per server, against the host's own GNSS-locked PHC: e_i = offset_i − d**, the same sign convention as w (offset_i
   includes the same −2.5 ms bias).
   - Per server per host: sd and 5–95 %.
   - Wired (MadHat) = the server-plus-Internet term. Wi-Fi (NewHat) adds the last hop.
3. **The Wi-Fi last-hop term**, per server: e_i(NewHat) − e_i(MadHat), paired by nearest timestamp within 32 s. Report its
   sd and median per server (the Internet path is NOT common to both sites, so this is an upper bound on the last hop).
## Figure 6.1 consequence (registered now, applied mechanically)
- The NTS anchor bar is drawn from the median to the 95th-percentile resolution of quantity 1, separately for Wi-Fi
  (FoB1) and, once available, wired. If the wired 95th percentile is ≤ 12.1 ms / (3 × √3)… no: the join test in the
  figure is mechanical (√3 shortening). A wired NTS that resolves PN511 more comfortably than Wi-Fi does shows as a wider
  overlap. Nothing else about the figure changes.
- The caption carries "network jitter bounds these values" (Bob).
Bound: two sites, one ISP each, 7 (6 at FoB0) public NTS servers, a few days; not a statement about NTS in general.
