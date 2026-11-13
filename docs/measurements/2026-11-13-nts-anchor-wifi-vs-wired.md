# NTS as a UTC anchor: within 1.28 ms of GPS over Wi-Fi, and 1.23 ms on wired Ethernet — the last hop is not the limit

**MEASURED**, registered analysis. FoB1 (NewHat), Wi-Fi window 2026-11-09 to 11-11, wired window 2026-11-12 to 11-13. Author:
Survey. The data comes from the lead's witness recorder. Registration 77e822b8, AMENDMENT-1 37da3037, the measured
Wi-Fi/wired boundary, `nts_anchor.py` (513fd5c6) and both results are in `NOTES/nts-anchor-20261109/`. The script was hashed
before any data was pulled and was not changed for the wired run.

## Why

The ambiguity chain (paper §6) needs an external anchor that is coarse but trustworthy, and a clock with Internet access
has NTS (authenticated NTP). The question is how close NTS's time comes to UTC via GPS when a clock acquires from it.
Before this run the record carried two wrong figures for it: 0.4 ms (an offset, corrected 11-09) and 3.3 ms (ntpsec's own
sys_jitter, which is not its error, corrected 11-11).

## Method (as registered)

- **Truth:** every 64 s the witness records ntpsec's combined offset (o_sys) and the GNSS-locked PHC's offset from the
  system clock (d = PHC − REALTIME − 37 s). The anchor error is **e = w = o_sys − d**: NTS's time against UTC via GPS.
- **Rows:** bbgld mode LOCKED only (GNSS truth valid). The first 2 h after any restart are excluded, a restart being a gap
  of more than 300 s. Rows with |w| > 1 s are failed reads and are excluded and counted.
- **Anchor resolution** = the 95th percentile of |e − median(e)|: the one-shot error around the median that a clock
  acquiring from NTS should expect. The median includes ntpsec's hand-set −2.5 ms per-server bias, so it is not reported
  as an error.
- **Boundary:** Wi-Fi and wired rows are analysed separately and never pooled. The Wi-Fi era ends at 20:38Z 2026-11-11, the
  lead's last pre-switch readback. Wired rows start at 00:00Z 11-12, after the reboots onto Ethernet and the 2 h exclusion.

## Results

| link at FoB1 | rows (span) | median* | sd | 5–95 % | max abs | **anchor resolution** |
|---|---|---|---|---|---|---|
| Wi-Fi | 2,947 (~52 h) | −2.005 ms | 0.605 ms | −3.228 to −1.457 ms | 4.51 ms | **1.275 ms** |
| wired Ethernet | 1,507 (~27 h) | −2.277 ms | 0.515 ms | −2.835 to −1.047 ms | 3.33 ms | **1.230 ms** |

\*Includes ntpsec's hand-set −2.5 ms per-server bias.

- **Failed reads:** three in the Wi-Fi era (one while the host was failing before the switch), none in the wired era.
- **Gaps:** none longer than 128 s in the wired window.
- **Per server** (95th percentile around each server's own median):

  | link at FoB1 | servers | range |
  |---|---|---|
  | Wi-Fi | 7 | 0.62–1.89 ms |
  | wired | 8 | 0.94–5.46 ms |

  - One server is much worse on the wired run (sd 2.47 vs 1.31 ms).
  - One server appears only partly (270 rows).
  - A second address from one operator joined.
  - FoB0, wired throughout, had 0.8–2.5 ms per server over the Wi-Fi window.

## Reading

**Replacing Wi-Fi with Ethernet did not materially change NTS's anchor resolution at FoB1: 1.23 ms against 1.28 ms.** The
per-server spreads at FoB1 on Wi-Fi, FoB1 on Ethernet and FoB0 on Ethernet all fall in the same 1–2.5 ms range, apart from
one outlier. So the error is set by the Internet path and the servers, not the last hop. An earlier reference entry expected
a wired link to do better; it did not, and that entry is corrected.

For the chain, either figure resolves the PN511 field sync's 12.1 ms half-cell by about 9.5× (Wi-Fi) to 9.8× (wired), and
the ATSC 3.0 bootstrap's 123 ms half-cell easily.

## Bounds and deviation

- **Bounds:** one site, one ISP, a public pool of 7–8 NTS servers. The two windows are consecutive, not simultaneous (52 h,
  then 27 h), so any change in Internet conditions between them is not controlled. This is not a statement about NTS in
  general.
- **Recorded deviation (Figure 6.1):** the registration drew separate Wi-Fi and wired bars. The two differ by 4 %, which
  cannot be seen on the figure's log axis. The figure therefore keeps one bar, labelled "NTS, Wi-Fi or wired", at 1.28 ms.
  The source comment carries both values.
