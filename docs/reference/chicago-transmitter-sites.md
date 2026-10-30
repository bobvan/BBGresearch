# Chicago-area transmitter sites for the two-site common-view analysis — public FCC/FAA records

**Compiled 2026-10-03 (Survey)** for the run10 two-site analysis (FoB0 ↔ FoB1, 2026-10-03). Every coordinate here is a
**public regulatory record** of a broadcast or navaid transmitter — FCC LMS as mirrored by RabbitEars.info and
Wikipedia infoboxes, FAA NASR as mirrored by fltplan.com — and is fine to publish. ⚠ **What must NOT be derived into
this file:** the per-site geometric delays (transmitter → FoB*n*). A table of predicted delays to known transmitters is
a TDOA fix of a residence; the predictions live in `NOTES/`, and what publishes is the **residual**
(measured − predicted), which locates nothing. See CLAUDE.md, *Publishing*.

**Why these and not all:** run10's reduction found **15 ATSC RF channels usable (availability ≥ 0.9, pilot ≥ 8 dB over
median at 1 kHz RBW) at BOTH sites**: 7, 9, 11, 13, 17, 19, 21, 22, 23, 24, 25, 31, 33, 34, 35. Those, plus the navaids
and the NOAA transmitter the survey tracks, are the common-view set. MF was **not** a two-site observable in run10
(FoB0's BBG1 on the VOR dipole saw no AM carrier among its top lines), so the AM stations are not here yet.

## The two co-sited towers — and the two Willis masts

Nearly every Chicago full-power station is on one of two downtown structures. **The FCC records put stations on two
distinct Willis Tower masts ~50 m apart**, which is ~170 ns of path for a receiver off the baseline — so the record
carries the mast per station, not "Willis Tower".

| site | coordinates (FCC) | decimal | used by (RF) |
|---|---|---|---|
| **Willis Tower, mast A** | 41°52′44″N 87°38′08″W | 41.878889, −87.635556 | WLS 22, WJYS 21, WCPX 34, WXFT 22 (shared with WLS) |
| **Willis Tower, mast B** | 41°52′44.1″N 87°38′10.2″W | 41.878917, −87.636167 | WTTW 25, WCIU 23, WFLD 24 (+WPWR), WMAQ 33 (+WSNS), WGN 19 (record: 44″ / 10.2″ — mast B longitude, mast A latitude; use as given) |
| **John Hancock Center (875 N Michigan), east** | 41°53′56.1″N 87°37′23.2″W | 41.898917, −87.623111 | auxiliaries of several stations |
| **John Hancock Center, west mast** | 41°53′55.6″N 87°37′23.7″W | 41.898778, −87.623250 | WGBO 35 |
| **Trump International Hotel & Tower** | 41°53′20.7″N 87°37′36″W | 41.889083, −87.626667 | WCHU-LD 7, WPVN-CD 26 |
| **W31EZ-D site (near-north)** | 41°53′06.1″N 87°37′17.7″W | 41.885028, −87.621583 | W31EZ-D 31 |

## The 15 common ATSC channels

| RF | station | virtual | site | coordinates | ERP / HAAT | source | status |
|---|---|---|---|---|---|---|---|
| 7 | **WCHU-LD** (Oakwood Hills) | 3 | Trump Tower | 41°53′20.7″N 87°37′36″W | 3 kW DA / 1200′ AGL | RabbitEars fac 129745 (LPD-LIC) | identified |
| 9 | **WSLN** (Freeport, Rockford mkt) *or* **WILL-TV** (Urbana) | 19 / 12 | WSLN: WIFR site, N Meridian Rd, Rockford — 42°17′48.3″N 89°10′15″W (WIFR-LD record; WSLN shares). WILL: E 1700th Rd N, 5 mi W of Monticello IL — 40°02′18″N 88°40′10″W | WSLN 30 kW; WILL 30 kW / 302 m | RabbitEars Rockford mkt; Wikipedia infoboxes (WSLN fac ?, WIFR-LD 183744, WILL 68939) | ⚠ **two co-channel candidates, one out of metro to the north-west, one far downstate — the two-site differential delay decides** |
| 11 | **WLFI-TV** (Lafayette IN) — candidate | 18 | CR 700, NW Clinton Co. IN — 40°23′20″N 86°36′46″W | 30 kW / 214 m | Wikipedia (fac 73204) | ⚠ **candidate only** — no Chicago station holds RF 11; out of metro; the FoB0 pilot at 20.7 dB on a dipole is strong for that distance, so an unlisted LPTV is not excluded |
| 13 | **WODN-LD** (Portage IN) *or* **WREX** (Rockford) | 4 / 13 | WODN: 41°37′28.1″N 87°11′28.1″W, 3 kW DA / 108′ AGL. WREX: Auburn Rd, 8 mi W of Rockford — 42°17′48″N 89°14′22″W, 18 kW / 216 m | — | RabbitEars fac 63569; Wikipedia (WREX fac 73940) | ⚠ **two candidates, one in-region, one out of metro — differential delay decides** |
| 17 | **WYIN** (Gary IN, Lakeshore PBS) | 56 | near Lake Dalecarlia, S of Cedar Lake IN — **41°20′56″N 87°24′02″W** | 1000 kW / 290 m | Wikipedia (fac 49803) | identified — **the one common full-power NOT on a downtown tower**: the non-degenerate geometry in this set |
| 19 | **WGN-TV** | 9 | Willis (record 41°52′44″N 87°38′10.2″W) | 645 kW / 454 m | Wikipedia (fac 72115); repo | identified |
| 21 | **WJYS** (Hammond IN) | 62 | Willis mast A | 41°52′44″N 87°38′08″W | 140 kW / 510 m | Wikipedia (fac 32334) | identified |
| 22 | **WLS-TV** (+ WXFT-DT shared) | 7 (60) | Willis mast A | 41°52′44″N 87°38′08″W | 1000 kW / 518 m | Wikipedia (fac 73226, 60539); repo | identified |
| 23 | **WCIU-TV** | 26 | Willis mast B | 41°52′44.1″N 87°38′10.2″W | 1000 kW / 473 m | Wikipedia (fac 71428) | identified |
| 24 | **WFLD** (+ WPWR-TV shared) | 32 (50) | Willis mast B | 41°52′44.1″N 87°38′10.2″W | 435.5 kW STA / 509.5 m | Wikipedia (fac 22211, 48772); repo | identified |
| 25 | **WTTW** | 11 | Willis mast B | 41°52′44.1″N 87°38′10.2″W | 250 kW / 496 m | Wikipedia (fac 10802) | identified |
| 31 | **W31EZ-D** | 25 | near-north site | 41°53′06.1″N 87°37′17.7″W | — | Innovate Corp. station list (fac 61692) | identified; ERP/HAAT not captured |
| 33 | **WMAQ-TV** (+ WSNS-TV shared) | 5 (44) | Willis mast B (licensed main); aux on Hancock east and Willis mast A | 41°52′44.1″N 87°38′10.2″W | 398 kW / 509 m | RabbitEars fac 47905; Wikipedia (70119) | identified — ⚠ three licensed transmitters; which is on air at a given hour is not in the record |
| 34 | **WCPX-TV** | 38 | Willis mast A | 41°52′44″N 87°38′08″W | 400 kW / 510 m | Wikipedia (fac 10981) | identified |
| 35 | **WGBO-DT** (Joliet) | 66 | Hancock west mast | 41°53′55.6″N 87°37′23.7″W | 635 kW / 403 m | Wikipedia (fac 12498) | identified |

Not in the common set but recorded while here: **WBBM-TV RF 12** (Willis mast A, aux Hancock east; fac 9617);
**WWTO-TV RF 32** (Hancock east, 15 kW; fac 998); **WWME-CD RF 20** (Willis); **WMEU-CD RF 18** (Willis); **WPVN-CD RF 26**
(Trump Tower, fac 168237); **WEDE-CD RF 28** (Willis, fac 66978); **WOCK-CD RF 4** (Hancock).

## Navaids and NOAA

| signal | identity | coordinates (FAA NASR via fltplan.com, effective 2026-10-01) | note |
|---|---|---|---|
| **114.55 MHz** VOR/DME | **DPA — DuPage** | **41°53′25.337″N 088°21′00.639″W**, elev 801.6 ft, TACAN 92Y | ⚠ **DPA moved from 108.4 MHz (ch 21) to 114.55 MHz on 2025-07-11** (2023 chart supplement vs current record, same coordinates). The survey's 2026-09-24 "DPA 108.4" identification was by frequency against the stale allocation and is **corrected** (GLOSSARY, ledger, the 09-24 page). |
| **108.40 MHz** | **unidentified navaid-band carrier** | — | real, strong, off-air, comb-independent (its 09-24 control role stands); identity from the 1020 Hz Morse ident in the raw, not yet read |
| **114.20 MHz** VORTAC | **CGT — Chicago Heights** | **41°30′36.024″N 087°34′17.566″W**, elev 633.6 ft, TACAN 89 | confirmed by the same record |
| **162.550 MHz** NOAA Weather Radio | **KWO39 Chicago** | Willis Tower (NWS Chicago: 300 W, HAAT 452 m) — exact mast not in the NWS page; **use Willis mast A ± 50 m until the FCC NWR record is read** | the survey's 162.475 tune places it at +75 kHz |

## How this table is used, and what it cannot do

1. For each common observable, the **two-site differential arrival** `Δt = (d₁ − d₀)/c + Δ(receiver delay) + N·cell` is
   predicted from these coordinates and the two site positions (NAV solutions, `NOTES/`). Where the **half-cell exceeds the
   geometry uncertainty** (~tens of ns: ~3 m positions plus ~50 m mast ambiguity where unresolved), the integer N is
   resolved outright — PN511 field sync (24.2 ms), segment sync (77.3 µs), VOR/NOAA marks. **8VSB pilot phase (1.9–5.2 ns
   cells) is not resolvable by geometry** and needs the ladder.
2. **Where two candidates share a channel (RF 9, RF 13), the differential delay itself identifies the source**: a Rockford
   and an Urbana transmitter give two-site delay differences of different sign and size. The record above is the
   hypothesis set, not the answer.
3. The **residual** after N is fixed is the inter-receiver delay difference per band plus propagation — the calibration
   observable the analysis exists for. It publishes; the predictions do not.
4. ⚠ **WMAQ/WSNS have three licensed transmitters on two structures**; a channel whose on-air transmitter can change hour
   to hour carries a ~2.5 km geometry ambiguity (~8 µs) that no coordinate table resolves — the differential will show it
   as a step, and the step is the identification.

Sources: RabbitEars.info market 3 (Chicago) and station pages by facility id; Wikipedia station infoboxes (FCC-derived
coordinates); fltplan.com navaid records (FAA NASR, effective 2026-10-01); weather.gov/lot/KWO39; FAA chart supplements
(2023) for the pre-move DPA allocation.
