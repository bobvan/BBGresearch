# Six roles × twelve signal classes — the fitness-for-role matrix

*Survey, 2026-09-28, on Bob's request ("prepare a table showing your six roles on one axis and the categories of signals we've surveyed on the other; include GNSS, NTP, and LF & HF time stations for contrast; include some kind of relative accuracy scale"). Rendered version with the log accuracy scale: the artifact linked from the session (a convenience visualisation, not the record; this page is the record). Every cell's number comes from `docs/carrier-viability-ledger.md` and the measurement pages it cites; **lit.** marks a literature value, not measured here.*

**⚠ WHAT A CELL IN THIS TABLE IS, AND IS NOT** (charter v1.0, *"Relationship between BBG and PTTI 2027 papers"*,
Bob 2026-09-30). Every cell is a **REQUIREMENT MATCH**: it says whether the class's *measured* stability, cell
size, availability and geometry meet the numeric requirement that role imposes. It is **not** a demonstration
that the role is served. The charter is explicit that the survey *"establishes that required signals are
present"* and that we **cannot claim to be demonstrating broadcast time transfer using surveyed signals and
calibrated timestamps** — the forbidden claim is that conjunction, not either half. So read **fit** as *"meets
the requirement"*, never as *"works"*, and a column heading names a role's requirements, not an achieved
capability. Wording that follows this rule: *"signal class X meets role R's stability, cell and availability
requirement"*. Wording that does not: *"X serves role R"*, or any sentence in which the table's columns add up
to a working system.

**Cell vocabulary:** fit · usable (with a stated limit) · poor · unfit · n/m (not measured / not applicable) · REF (the reference itself). The accuracy column is one-shot precision of the class's best observable — not field strength, not availability, and not fitness: a class can be precise and unfit for five of six roles. Gen-1 target for contrast: **20 ns RMS to UTC via GPS** (charter v1.0).

| class | accuracy (one-shot) | holdover extension (local-holdover class) | ambiguity bootstrap | positioning geometry | integrity cross-check (local / systemic) | cold bootstrap (ladder) | outdoor→indoor transfer (half-cell vs 2000 ft = 2.03 µs) | penetration · availability |
|---|---|---|---|---|---|---|---|---|
| **UHF ATSC pilot** + PN511, 470–608 MHz | TDEV ~~0.023~~ 0.013 ns @1 s | **fit** — best measured; ADEV ~~9.3e-12~~ 5.0e-12 @30 s (bounds vs the M600), re-observe ~~≈130 s~~ ~150 s to hold a ns (⚠ DERIVED 2026-11-05 from the corrected TDEV crossing 1 ns; TDEV, not holdover error: an order of magnitude only) — ⚠ *corrected 2026-11-05 (the lead's recompute, `2026-09-02-ch26-ch27-overnight-recomputed.md`): the 09-02 analysis slipped 15 cycles on ch26 and used a non-standard TDEV; corrected ch26 TDEV **0.013 ns @1 s**, ADEV **5.0e-12 @30 s**, both BOUNDS against the M600 reference* | ⚠ **unfit, CORRECTED 2026-09-30** — consumer only: the 1.9 ns UHF cell needs ≤0.95 ns and **PN511's measured arrival jitter is 95–176 ns (MAD), multipath-limited (~250 ns, flat TDEV 127–172 ns over 46 s–25 min)**, so it is ~150× too coarse to feed the pilot. It resolves the **comb's 15.6 µs** cell, every field. This cell previously read *"PN511 at 28–31σ resolves it"* — a **detection significance quoted where a timing uncertainty belongs**, the exact conflation GLOSSARY's σ rows warn about. Caught by reviewer AB on the PTTI abstract; nothing coarser feeds the pilot either | poor — full-power majors co-sited on two towers, a singular geometry | usable — good witness against local denial (outside the footprint); fails with GNSS systemically | **unfit** — bottom rung unfed (VOR misses its cell by 4×) | **unfit** — loses the integer at 0.29 m; tracked needs ~100 Hz | moderate · continuous |
| **VHF ATSC pilot**, 174–216 MHz (LPTV) | TDEV 0.035 ns @0.1 s | **fit** — very good; LPTV GPS-disciplined to −0.09 / −0.05 ppb | usable — consumer, ~5 ns cell unfed | ~~**fit** — scattered LPTV carry the HDOP~~ **poor** — most LPTV transmit from the downtown buildings, so the heard TV is near-singular at FCC sites (HDOP 47 to 334 at public stand-ins; corrected 2026-12-26, Survey) | usable — as UHF | unfit — unfed | poor — loses the integer at ~0.9 m; tracked at 10 Hz follows a walk | good · continuous |
| **FM 19 kHz stereo pilot**, 88–108 MHz | 13 ns @1 s → 157 ns @100 s | poor — fails a 10 ns arm, borderline at 20 | **fit** — best in the survey: 52.6 µs cell resolves AM with 53× margin | poor — narrowband; an SFN cannot be resolved from one antenna | usable — transmitters free-run (7 ppm spread): independent of GNSS but wandering | unfit — top rung unfed: a ms code misses its 26.3 µs half-cell by 38× | **fit** — 26× margin at 2000 ft | good · continuous |
| **AM/MF carrier**, 530–1700 kHz | ~60 ns | poor — 3e-9…2e-8; 66 s latency budget | usable — 1389 ns cell, but 60 ns precision misses VOR's half-cell by 13× | n/m | usable — moderate; carriers independent of each other | poor — middle rung: fed by FM, cannot feed VOR | usable — blind to ~680 ft (half-cell 694 ns); tracked at 10 Hz fine | **best** penetration · daylight only |
| **VOR carrier**, 108–118 MHz | ~20 ns (3× AM fractionally) | poor — AM-class 7e-9, minimum at τ ≈ 20 s | poor — 9.1 ns cell, unfed (identified navaids DPA 108.4 / CGT 114.2 at ~38 dB over the local median at 1.1 Hz bins; the 69–70 dB line at 110.00 MHz is unidentified and on a round 100 kHz multiple — corrected 2026-09-30) | n/m as TDOA (VOR's own bearing service out of scope) | usable — moderate | unfit — unfed and cannot feed (misses UHF by 4×) | poor — loses the integer at ~1.4 m | best of VHF · continuous |
| **NOAA weather radio**, 162.4–162.55 MHz | availability-limited, precision not quoted | poor — carrier clean 28 % of 50 ms blocks, runs 0.30 s | n/m | ~~poor — HDOP 1.07 unverified, beaten by TV~~ usable for geometry, limited by availability — HDOP 1.07 to 1.17 at two public stand-ins from NWS's own sites, every site assumed heard [D] (corrected 2026-12-26, Survey: "beaten by TV" rested on the retracted 0.70); 4 of 7 frequencies re-used by two sites | usable — per-site GNSS discipline, 11 sites over ~130 mi | n/m | poor — gated by speech | good · 28 % duty |
| **Paging**, 929–930 MHz | detected only (+9…25 dB), intermittent | unfit — bursty, undisciplined | n/m | n/m | n/m | n/m | n/m | moderate · intermittent |
| **Cellular downlink**, LTE 700–1975 MHz | detected only (15 cells); noise-like at 1 kHz RBW | n/m — base stations GNSS-timed (lit.) | n/m | n/m — candidate: many sites, nothing beyond detection | n/m | n/m | n/m | moderate · continuous |
| *HF time station* — WWV | tick ≈ 1 ms (propagation); carrier phase destroyed by skywave | poor — propagation-limited | usable — top rung, ms class; misses the FM pilot by 38× | n/m | **fit** — best against systemic loss: caesium, shares no infrastructure with GNSS | poor — top rung only | n/m | good · diurnal |
| *LF time station* — WWVB 60 kHz | code ~100 µs–1 ms; carrier ~1–10 µs (lit.) | n/m — ~1e-11 with diurnal phase steps (lit.); not received on whips here, needs the loopstick | usable — ms → 100 µs rung (lit.) | n/m | **fit** — UTC(NIST) directly, independent of GNSS | poor — top rung, still 4× short of the FM pilot's half-cell | n/m | **best** penetration · continuous |
| *NTP/NTS over the Internet* | offset −0.4 ms, jitter 3.3 ms (NewHat over WiFi, 2026-09-28) | unfit — ms class | usable — top rung, ms class (same 38× gap) | n/m | **fit** with NTS — source identity + no in-flight corruption; ≥3 servers clear the continuity bar | poor — top rung only | n/a — needs the network, not a carrier | n/a · where the network is |
| *GNSS* — the thing being backed | tAcc 25 ns outdoors, 31 ns on the bench (F9T) | REF | REF — supplies every integer while a fix exists | REF | REF — the thing to be checked; spoofing/meaconing are the threats | REF | REF — supplies the fix that is carried | **none indoors** — the reason for the project |

## Reading it

- **The orderings invert by role.** The UHF pilot is the best holdover source and the worst carrier to move with (11 inches); the FM pilot is the worst holdover source and the best to move with (26× at 2000 ft). Rank on fractional stability, never in hertz — in Hz AM beats VOR by 46×, fractionally VOR wins by 3×.
- **Integrity inverts by threat class.** Against local, sub-metro denial a GPS-disciplined transmitter outside the footprint is a good witness; against systemic loss only the time stations and NTS remain. The currency is continuity against a converged local frequency model with ≥3 sources.
- **Cold bootstrap has no complete ladder:** ms mark → FM pilot ✗ (38×), FM → AM ✓ (53×), AM → VOR ✗ (13×), VOR → UHF ✗ (4×). One rung of four closes — the measured argument for broadcast *backing* GNSS.
- **Contrast rows earn their place** by holding the two ends the SoOP classes cannot: an absolute mark (time stations, NTS) and the reference itself (GNSS). None of them is a signal of opportunity and none needs to be.

Sources: `docs/carrier-viability-ledger.md` (roles, ranking by role, cold-bootstrap ladder, outdoor→indoor role), `docs/design/gnss-failure-classes.md` (threat classes), `docs/measurements/` (every number), `docs/reference/host-commissioning.md` §5a (NTS figures), `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md` (paging, cellular, GNSS tAcc).

## ⚠ Correction, 2026-09-30 — one cell said σ where it meant seconds

The UHF ATSC ambiguity-bootstrap cell claimed PN511 "resolves" the pilot's 1.9–5.2 ns cell **on the strength of
a detection significance** (28–31σ). Detection significance is dimensionless and says how confidently a
correlation peak is distinguished from noise; resolving an ambiguity needs a **timing uncertainty in seconds**.
Ours is measured: **95–176 ns MAD arrival jitter** on a dongle (`2026-09-16-pn511-on-a-dongle.md`) and a flat
**127–172 ns** two-transmitter differential TDEV, multipath-limited at ~250 ns = 75 m of excess path
(`2026-09-13-pn511-two-transmitter-differential.md`). Against a 1.9 ns cell needing ≤0.95 ns that is ~150×
short, so the cell is **unfit**, not usable — while remaining entirely sufficient for the comb's 15.6 µs cell,
which is what it is actually used for.

This matters beyond one cell: the corrected reading **strengthens** the survey's headline conclusion that the
measured signals do not close an autonomous bootstrap ladder. The error made a rung look fed that is not.
Credit: reviewer AB, on the PTTI survey abstract. GLOSSARY already separates σ (detection, dimensionless) from
σ_x (time deviation, seconds) and warns that a reader cannot tell them apart without the surrounding sentence —
this is that warning coming true inside our own table.
