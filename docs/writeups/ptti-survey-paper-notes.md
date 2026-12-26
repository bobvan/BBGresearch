# PTTI survey paper — content beyond the abstract

*Material that belongs in the paper `ptti-survey-abstract-draft.md` is the abstract of, kept here as it is settled. Each section names its source; numbers come from the ledger and the measurement pages. Started 2026-09-29 with the ladder framing (Bob: "This is important framing. File it along with other content that would be included in a PTTI paper.").*

## 1 · The ladder: what climbing is, what its limits are, and why two of the six roles never climb

**Convention (fixed here because the ledger and one session's prose had it both ways):** the ladder is climbed **upward from coarse to fine**. The bottom rung is an absolute mark — a signal that carries UTC itself (WWV tick, WWVB code, eLoran, NTS). Each rung above is a finer observable whose integer ambiguity the rung below must resolve. The top is the finest cycle in play — the UHF 8VSB pilot at 1.9 ns. "Height on the ladder" is therefore *how fine an observable you hold unambiguously*.

**What a broadcast carrier cannot give a clock.** A carrier phase gives fractional cycles. Turning that into time needs, per transmitter: (a) the **integer** — which cycle; (b) the **epoch** — which cycle is UTC's, i.e. the transmitter's carrier phase at UTC seconds, which for a signal of opportunity is arbitrary and unknown until measured; (c) the **path delay** — range from the transmitter's **antenna phase centre** (plus its feed and transmitter electrical delay) to the receiver's, known to better than half a wavelength for that carrier. None of these is in the signal. **Integers is plural**: every transmitter used contributes one integer per observable, and they are solved jointly with position exactly as GNSS ambiguities are — the geometry constrains the set, which is why the positioning-geometry role and the timing roles are not separable at the fine rungs. Phase-centre positions of licensed broadcast antennas are public to the tower (FCC registration); the phase centre itself and the electrical delay behind it are a calibration per transmitter, the same class of quantity as eLoran's ASFs.

**Three places the integers and epochs can come from, and only one of them climbs:**

| case | where the integers/epochs come from | height at which the clock starts | what remains to do |
|---|---|---|---|
| **Cold bootstrap** (role 5) | constructed from the air: an absolute mark at the bottom, then rung by rung | the bottom — a ms-class mark, and *no position* | climb every rung; know every transmitter's epoch and phase centre from a table, because no network exists to supply them |
| **Fly-in / outdoor→indoor transfer** (role 6) | the clock's own GNSS fix before the move: every integer, the epoch of every carrier it is tracking (measured against its own UTC while it had it), its position | as high as the **displacement delay** leaves intact: every rung whose half-cell exceeds the delay uncertainty of the move is kept | re-resolve only the rungs *above* that height; nothing if tracked continuously |
| **Short-baseline bootstrap** (the `lost-integer-recovery` case; network-GNSS class in miniature) | a neighbour with GNSS, a short surveyed baseline, a link: the neighbour's measured epochs and its integers, transferred by differencing the same carriers | as high as the **baseline uncertainty** leaves intact: every rung whose half-cell exceeds the differential-path-delay error is handed over | re-resolve only the rungs above that height |

So Bob's reading is right and can be made exact: **the three cases are one ladder entered at three heights.** The height is set by the clock's uncertainty in path delay when it starts — a millisecond and an unknown position for the cold clock; the delay equivalent of the move for the carried clock (2000 ft → 2.03 µs); the delay equivalent of the baseline error for the neighbour case (1 m → 3.3 ns). Everything above that height is the *same* ladder with the *same* gaps, and the information handed over (epochs, phase centres, integers) is precisely what "skips the lower rungs and the lower gaps."

**What that implies, worked with the ledger's numbers** (half-cells: FM pilot 26.3 µs, AM 694 ns, VOR 4.55 ns, UHF pilot 0.96 ns; precisions: FM 13 ns, AM ~60 ns, VOR ~20 ns, PN511 ~150 ns — ⚠ *PN511 corrected 2026-10-04 from "~1 ns", a within-capture X310 self-consistency figure mistaken for a precision; its TDEV is flat at 127–172 ns*):

- A **blind 2000 ft move** (2.03 µs) keeps the FM pilot's integer (26.3 µs half-cell, 13× margin) and loses AM's, VOR's and the UHF pilot's. The climb from FM-pilot height goes FM → AM ✓ (53×), AM → VOR ✗ (13×): **a blind fly-in cannot recover the UHF pilot from the air by way of AM and VOR** — the same middle gap as the cold case. It recovers it only through the coarse/fine pair *inside* ATSC: PN511's field cell (24.2 ms) is untouched by any move, and PN511 at ~1 ns re-resolves the pilot's 0.96 ns half-cell at ~1× — marginal at 10 s, closing with integration. **Tracked** through the move (10 Hz for everything here, ~100 Hz for the UHF pilot) nothing is lost and there is no climb at all.
- A **1 m baseline error** (3.3 ns) hands over everything up to VOR marginally (4.55 ns half-cell, 1.4×) and not the UHF pilot; a **0.3 m** survey hands over the UHF pilot too. The neighbour case's height is bought with a tape measure — or with PN511, which resolves the geometry and then the pilot.
- The **cold** clock starts at the bottom with no position. Its climb has four limits, and the ledger's arithmetic shows only the first: precision vs half-cell at each rung (38× / 13× / 4× short); epoch — climbing yields the cycle, not UTC's cycle, so each rung's epoch must come from a published table when no network exists; path delay — nanosecond time from a carrier needs range to its phase centre to 0.3 m, i.e. position from ≥3 transmitters solved simultaneously; simultaneity — every rung must be receivable at once, and the AM band leaves at night.

**What eLoran and WWVB change** (Bob's hypotheticals, 2026-09-28): eLoran at 100 ns is an absolute mark that replaces the bottom rungs up to AM (694 ns half-cell, ~7×) and does nothing for the middle gap (VOR 22× short, UHF 100× short); with it the shortest path to nanoseconds from cold is **eLoran → PN511 → 8VSB pilot**, with FM, AM and VOR out of the path, and absolute time then limited by the epoch problem: a GPS-disciplined transmitter's epoch offset is a *constant* and could be published once (hypothesis; the 26-day −7 Hz ch22 agreement and the 10.7 h ch23/ch24 run are the first evidence). WWVB with a loopstick is the region's only GNSS-independent UTC(NIST) anchor and the systemic-integrity witness; as a bottom rung its tracked carrier (~1–10 µs by day, lit.) turns the 38× miss at the FM pilot into a ~2.6× marginal close and reaches no higher.

**The paper's sentence:** *broadcast alone can hold and carry GNSS time superbly and cannot originate it* — because the two ways a clock avoids climbing (carrying its integers in time, or receiving them across space from a clock that has GNSS) are exactly the two things a network of GNSS-referenced clocks provides, and the cold case is what remains when it cannot.

Sources: `docs/carrier-viability-ledger.md` (roles, ranking by role, cold-bootstrap ladder, outdoor→indoor role); `docs/design/gnss-failure-classes.md`; memories `lost-integer-recovery`, `datacenter-timing-case`; the survey abstract.

## 2 · Figure: the ambiguity ladder as a blob chart (2026-09-29)

**Artifact:** https://claude.ai/artifact/2KaJJ4M5hXAaGnLJ44PmbA — **regenerated 2026-10-04** from the corrected tables (Bob's instruction via the lead): PN511's blob top moved from 1.0 ns to ~150 ns (height 7.4 → 5.2 decades); it no longer spans the AM→VOR gap; pilot blobs unchanged; the chart carries a dated correction line naming the 2026-09-29 version. The URL was not recorded in the 2026-09-29 version of this section.

*Rendered as an artifact for Bob (a convenience visualisation; the data below are the record). Log vertical scale, cell in time on the right and the same cell as a distance (c·t) on the left, 100 ms at the bottom to 10 ps at the top — up is fine, a clock climbs upward. One blob per class: its lower edge is the class's ambiguity cell (one cycle, or one code element; a tick marks the half-cell a coarser rung must beat), its upper edge is its one-shot precision — how far up the ladder it can reach. Shaded bands are the gaps of the classic path; dashed lines are the entry heights of the three bootstrap cases; the solid line is the gen-1 target.*

| class | cell (one cycle) | as distance | precision (reach) | as distance | status |
|---|---|---|---|---|---|
| ms time mark (WWV tick, WWVB code, NTS) | absolute | — | ~1 ms | 300 km | reference; carries UTC |
| WWVB carrier, 60 kHz | 16.7 µs | 5.0 km | ~5 µs (1–10, lit.) | 1.5 km | literature |
| eLoran (hypothetical) | absolute | — | 100 ns | 30 m | hypothetical; carries UTC |
| FM 19 kHz pilot | 52.6 µs | 15.8 km | 13 ns @1 s | 3.9 m | measured |
| AM/MF carrier (~720 kHz) | 1389 ns | 416 m | ~60 ns | 18 m | measured |
| VOR carrier (~110 MHz) | 9.1 ns | 2.7 m | ~4 ns (from the ledger's 4× ratio to the UHF half-cell) | 1.2 m | measured (ratio) |
| airport ATIS/AWOS (~125 MHz) | 8 ns | 2.4 m | ~4 ns (predicted, VOR class) | 1.2 m | planned |
| ATSC PN511 field sync | 24.2 ms | 7,260 km | **~150 ns** (TDEV flat 127–172 ns, 46 s–25 min, X310 two-transmitter differential 2026-09-13; dongle arrival jitter 95–187 ns MAD, 2026-09-16 / run11) | ~45 m | measured — ⚠ **corrected 2026-10-04:** this row said *1.0 ns @10 s*, which was the X310's **within-capture** scatter of arrivals about a quadratic (1.38–3.02 ns per field, 41 fields) averaged — an instrument self-consistency figure, not a precision against any reference; the same page's TDEV never fell below 127 ns. PN511 has NEVER measured sub-ns; the record's sub-ns figures are the PILOT carrier's |
| VHF ATSC pilot (192 MHz) | 5.2 ns | 1.56 m | 0.035 ns @0.1 s | 1.0 cm | measured |
| UHF ATSC pilot (518 MHz) | 1.93 ns | 0.58 m | 0.013 ns @1 s (⚠ corrected 2026-11-05: was 0.023 ns / 9.3e−12; `2026-09-02-ch26-ch27-overnight-recomputed.md`) | 0.4 cm | measured (bound) |
| GNSS timing receiver | absolute | — | 25 ns (tAcc, F9T outdoors) | 7.5 m | reference; carries UTC |

**Gaps drawn** (a rung is closed at ≥ 3× margin, so the gap runs from the next half-cell up to a third of the reaching rung's precision): 26 µs → 330 µs (a ms mark to the FM pilot, 38× short); 4.5 ns → 20 ns (AM to VOR, 13× short). PN511 spans the first and closes AM's 694 ns half-cell (4.6×) but **not** VOR's 4.55 ns — ⚠ *corrected 2026-10-04; this read "PN511 spans both" on the mistaken 1 ns figure.* **Entry heights drawn:** cold 1 ms (and no position); blind fly-in 2000 ft → 2.03 µs; short baseline 1 m → 3.3 ns and 0.3 m → 1 ns. **Target:** 20 ns.

**What the figure is meant to make obvious:** the FM pilot is a short blob that reaches far; the pilots are already at the top and barely need to reach; PN511 is the one blob that spans the whole ladder; and the two shaded bands are where the classic path has no blob top above the next blob's half-cell — eLoran erases the lower band, only PN511 (inside ATSC) crosses the upper one.

### 1a · Bob's correction (2026-09-29): the epoch table IS the network — so there are two cases, not three

*"The epoch table would most likely come through a BBG clock network, so I don't see the value in separating it. Around Chicago, you'd still want to have a network to get the epochs and positions so you could work out the integers for a new clock."*

Taken. Separating "a published epoch table" from "the network" invented a case that does not exist in practice: the table is what the network publishes, and a node that can read the table has a link. So the taxonomy above collapses:

| the new clock has… | what the link supplies | what the air supplies | what the clock computes | result |
|---|---|---|---|---|
| **a network link, no GNSS** — the practical bootstrap of a new Chicago clock | coarse time (NTS over the same link: ms, enough to fix PN511's 12 ms half-cell — WWV is not needed), every transmitter's **epoch** and **phase-centre position**, and their current corrections | PN511 (0.3 m ranging) from ≥ 3 transmitters at good HDOP, then the pilots | its own **position** and the **integers**, jointly, by TDOA on PN511 and then joint fixing of the pilot integers | nanoseconds, absolute to UTC via the network's GNSS. Fly-in and short-baseline are two shortcuts to the same solve: one brings the integers from its own past, the other from a neighbour's present. Network-GNSS class. |
| **no network** — genuinely cold | nothing | a UTC-carrying mark (WWV ~1 ms, or eLoran 100 ns if it existed) plus the SoOP carriers | integers within ATSC (PN511 → pilot), position from TDOA *relative to arbitrary epochs* | **coarse absolute time only** (ms, or 100 ns with eLoran), with a nanosecond-coherent local solution that is not UTC. The ladder's middle gaps are irrelevant here because the epoch problem binds first. |

So the paper should say: **bootstrapping a GNSS-less clock is a network function** — the network supplies the epochs and the transmitter positions, the clock supplies its own position and integers from the air — and "cold bootstrap from broadcast alone" is the degenerate case that produces millisecond time, which the survey's ladder arithmetic shows and the epoch argument shows twice over. The six-role table keeps *cold bootstrap* as the null it measured; the design conclusion it points to is that **the first BBG clock in a metro must have GNSS**, and every later one need not.

## 3 · Ranking signals individually by ladder height, with the UTC anchor as a separate flag (Bob, 2026-09-29)

*"When we're ranking SoOP, is that individually or grouped to form a ladder? I'm thinking individually, and ranked by the total height of their blob on your chart. Separately, do they have a UTC anchor."*

Individually. **Height = log10(cell / reach)** — the decades of the ladder one signal covers by itself, i.e. its bootstrap value — with the **reach** (where its top sits) reported beside it, because a tall blob low on the ladder and a short one at the top are worth different things, and with the **UTC anchor** as a separate boolean that no amount of height substitutes for. Forming a ladder is then a design step, not a ranking: choose the smallest set whose blobs overlap with ≥ 3× margin from an anchor to the target. Heights depend on the integration time behind the precision (state the τ) and on the cell convention (one cycle, or one code element).

| signal | cell | reach (precision) | height = log10(cell/reach), decades | UTC anchor | status |
|---|---|---|---|---|---|
| eLoran (hypothetical) | absolute | 100 ns | ∞ (anchor) | yes — UTC on the signal | hypothetical |
| ms time mark: WWV tick / WWVB code / NTS | absolute | 1 ms | ∞ (anchor) | yes | reference |
| GNSS timing receiver | absolute | 25 ns | ∞ (anchor) | yes | reference |
| ATSC PN511 field sync | 24.2 ms | ~150 ns | 5.2 | no | measured — ⚠ corrected 2026-10-04 from *1 ns / 7.4*; see the table above. Still reaches the FM pilot's 26.3 µs half-cell with 175× margin, so the ladder's structure is unchanged |
| FM 19 kHz pilot | 52.6 µs | 13 ns | 3.6 | no | measured |
| VHF ATSC pilot | 5.2 ns | 0.035 ns | 2.2 | no | measured |
| UHF ATSC pilot | 1.93 ns | 0.013 ns | 2.2 (⚠ corrected 2026-11-05: was 0.023 ns / 9.3e−12; `2026-09-02-ch26-ch27-overnight-recomputed.md`) | no | measured (bound) |
| AM/MF carrier | 1.39 µs | 60 ns | 1.4 | no | measured |
| WWVB carrier (lit.) | 16.7 µs | 5 µs | 0.5 | yes — UTC(NIST) code on the same signal | literature |
| VOR carrier | 9.1 ns | 4 ns | 0.4 | no | ledger ratio |
| airport ATIS/AWOS (planned) | 8 ns | 4 ns | 0.3 | no | predicted |

**Read:** PN511 covers 7.4 decades on its own — more than the rest of the survey combined — and is the reason ATSC is the ladder; the FM pilot is the only other signal that covers more than three; the pilots are short because they are already at the top (their value is reach, not height); AM, VOR and airport voice channels cover under 1.5 decades each and none of them is an anchor. The anchors are all references, not signals of opportunity; among SoOP, only the WWVB *carrier* rides on a signal that also carries UTC, and it is the shortest blob in the table.

## 4 · Rank by characteristics, then map roles onto required characteristics (Bob, 2026-09-29)

*Bob: what I called "reach" is **resolution**; what I called "height" is **span**, and span matters more. And: "Maybe we rank SoOP by characteristics like stability, trueness, resolution, span, and HDOP. We could still define roles and map the required characteristics onto them."* Adopted — it separates what is measured (a signal's physics, one table) from what is wanted (a role's requirements, a second table), which the ledger's role-by-role currencies were doing implicitly and inconsistently. Terms below are proposed for the GLOSSARY once Bob settles them; the abstract is his to edit.

**Characteristics — measured per signal class (per transmitter where they differ), each with a unit and a stated condition:**

| characteristic | definition | unit | condition to state | measured by |
|---|---|---|---|---|
| **stability** | fractional frequency stability of the received observable (transmitter + path) | ADEV / TDEV at τ | τ; single-station or differential | phase series vs a GNSS-referenced receiver |
| **trueness** | closeness of the observable's *mean* to UTC: **frequency trueness** (offset from nominal, ppb, and its drift) and **epoch trueness** (does the signal carry UTC — an anchor — or is its epoch arbitrary until a network measures it) | ppb; boolean/ns | vs which reference, over what interval | GNSS-referenced receiver; or the signal's own time code |
| **resolution** | one-shot precision of the observable — the finest cell it can fix in a rung above it (the blob's top) | s (ns) at τ | τ; SNR/antenna | TDEV at short τ, or the fit's residual |
| **span** | log10(cell ÷ resolution): the decades of the ladder the signal covers alone (the blob's height) | decades | cell convention (one cycle / one code element); τ of the resolution | derived |
| **cell** | the ambiguity: one cycle of a carrier, one element of a code, one field of a frame | s, and as distance c·t | which observable of the signal | derived from the signal's structure |
| **geometry** | distribution of the class's transmitting antennas about the site: HDOP for position, TDOP for time | dimensionless | which transmitters are receivable at this site (conditioned on detectability) | phase-centre positions of the received set |
| **reference independence** | whether the transmitter's clock shares infrastructure with GNSS (GPS-disciplined) or not | class | per transmitter | the trueness measurement's own result (a GPS-disciplined station is true to ppb; a free-runner is not) |
| **availability** | duty cycle and run length of a usable observable; diurnal behaviour | fraction, s | block length; threshold; time of day | census over a night |
| **penetration** | building penetration by wavelength/frequency, and antenna size at that wavelength | qualitative / dB | — | indoor-vs-outdoor pairs (the FoB0 baseline page) |

**Roles — Bob's current six — mapped onto the characteristics they require:**

| role (Bob's draft wording) | requires | ranked on |
|---|---|---|
| 1 frequency holdover extension — continue disciplining a local oscillator's frequency from a received SoOP | stability at the correction latency; availability; (frequency trueness only if uncorrected) | stability |
| 2 integer ambiguity rung — combinations of signals fixing integers for overlapping, successively smaller cells | resolution of this signal vs the half-cell of the next; span | span (and where the resolution sits) |
| 3 integer ambiguity bootstrap — a complete chain of overlapping cells from an absolute mark | a set property: an anchor (epoch trueness) plus spans overlapping at ≥ 3× margin to the target; epochs and phase centres of every rung — which is why it is network-assisted in practice (§1a) | the set's coverage, not a signal's |
| 4 outdoor-to-indoor transfer — carry time to an indoor clock from an outdoor one within the radius where the integer does not change (or tracked faster than speed ÷ half-cell) | cell (as distance) vs displacement; stability over the move; penetration; availability | cell, then stability |
| 5 integrity check — suitability for assessing other signals' integrity | reference independence by threat class; trueness; stability (the continuity model); ≥ 3 sources | independence, then stability |
| 6 transmitter geometry — favourable distribution of transmitting antennas lowering TDOP and HDOP | geometry of the receivable set; resolution (ranging precision) | HDOP / TDOP |

Two things the mapping makes explicit that the role-first ledger hid: **geometry and availability are properties of the receivable set at a site, not of a signal** — they move when the antenna or the site does; and **the same measurement (trueness vs GNSS) feeds two roles with opposite signs** — a GPS-disciplined transmitter is best for holdover and transfer and worst for systemic integrity, which is the inversion the survey keeps finding, now visible as one row read two ways.

## 5 · Reminders for the paper (running list)

- **Mention the coarse SoOP time codes** (was "broadcast time codes"; renamed 2026-11-29) — RBDS Clock Time (0.1 s by spec, unreliable on air) and ATSC PSIP System Time Table (±1 s at the last CRC byte, with the leap-second count) — as UTC anchors that are present indoors and continuously but do not reach the PN511 field; and ATSC 3.0's bootstrap as the anchor that would. Source and specs: `docs/reference/broadcast-time-codes-as-anchors.md`. (Bob, 2026-09-29: "Make a note so we remember to mention those coarse FM and ATSC time signals in the paper.")
- **Cellular beacons are a special case because of frequency re-use**: the same downlink frequency is transmitted from many cells, so a "carrier" at that frequency is a maximum over several beating transmitters — the NOAA re-use confound generalised. Per-transmitter identification needs the cell's own reference signal (physical-cell identity), not the carrier. (Bob, 2026-09-29.)
- **WWVB will be observed by submission time** (loopstick); the abstract may state it as observed once it is.
  ⚠ **AMENDED 2026-10-01 — do not plan on this.** Bob: *"We won't have LF loopsticks on the current 'bench prototype' clocks that're just made from off-the-shelf parts. When we lay out our own PCB, we'll have a place for a loopstick and a dedicated LF SDR."* So the loopstick arrives with the custom board, not before submission. The whips are ~10⁻⁴ of a wavelength at 60 kHz and WWVB was not detected at FoB0 or FoB1 even after the capacitor took 16 dB off NESDR1's LF floor — an antenna that cannot capture the signal is not helped by a quieter receiver. **The paper should state WWVB as NOT OBSERVED, with the reason (antenna, not sensitivity) and the bound**, which is a cleaner claim than a hoped-for detection and is already measured. Requirement recorded in `docs/design/board-outline-and-enclosure.md`.
- Numbers to carry as ranges rather than one-per-sentence (Bob wants some back): pilots TDEV 0.013–0.039 ns at τ = 0.1–1 s and ADEV 5.0e-12 at 30 s (bounds) (⚠ corrected 2026-11-05: was 0.023 ns / 9.3e−12; `2026-09-02-ch26-ch27-overnight-recomputed.md`); FM pilot 13 → 157 ns (1 → 100 s); AM ~60 ns; cells 52.6 µs (15.8 km) → 1.9 ns (0.58 m); spans 0.4 → 7.4 decades; NOAA 28 % / 0.30 s; ATSC trueness < 0.1 ppb where disciplined; ladder margins 38× / 53× / 13× / 4×; pilots available ≥ 90 % of cycles: 18–20 of 30 indoors and out; no shared reference at 0.033 / 0.198 ppb.

- **Stability is a function of τ — cite it as a range per class, never one number** (Bob, 2026-09-29: "the carrier stability for AM can't be ~60 ns"). The 60 ns was the AM rung's *resolution* for a mixed station set; the record's TDEV(τ) per class, from the measurement pages: UHF ATSC pilot ~~0.023~~ 0.013 ns @1 s, ADEV ~~9.3e-12~~ 5.0e-12 @30 s (bounds; corrected 2026-11-05, `2026-09-02-ch26-ch27-overnight-recomputed.md`); VHF ATSC pilot 0.035 ns @0.1 s; FM pilot 13 ns @1 s, 15 ns @10 s, 157 ns @100 s; AM 720/1000 groundwave pair differential 2.0 ns @1 s by day → 10 ns after dark, ~17 ns @10 s all night, 45 ns for pairs with a skywave station, pairwise ADEV 1.3e-8; VOR 112 MHz 1.5 ns @0.1 s, 4.7 ns @1 s, 13.8 ns @10 s, 18.2 ns @30 s with ADEV still falling (SNR-limited, so a bound); PN511 1.0 ns @10 s; NOAA availability-limited, no TDEV. Keep *resolution* (one-shot, at a stated τ) and *stability* (TDEV/ADEV over the τ range) as separate metrics in the abstract's list, as Bob's draft already does. Consequence for the ladder: AM's daytime local-pair resolution reaches VOR's half-cell at ~2× (marginal), not 13× short — ledger amended in place.

## 6 · Acknowledgements and related work, from the first external review (2026-09-30)

**ACKNOWLEDGE AB FOR THE REVIEW** (Bob's instruction, 2026-09-30). The paper's acknowledgements section should
thank him by name for reviewing the abstract. Two practical notes for whoever writes that section: ask him first
how he wants to be named and whether an affiliation should appear, and ask before the paper is submitted rather
than after, since a reviewer thanked without being asked may reasonably object. What the review actually
contributed, so the acknowledgement is specific rather than formulaic:

- He caught a **detection significance standing where a timing uncertainty belongs** — the abstract claimed PN511
  "resolves" the 1.9 ns pilot cell on the strength of 28–31σ. Measured arrival scatter is 95–176 ns, so the rung
  is ~150× short and the gap is unfilled. The same error was in `docs/design/role-signal-matrix.md` and is
  corrected there. **This strengthened the paper's own main negative result**, which is the most useful kind of
  review comment.
- He refused the **shared-reference argument as it was written** (unequal wander amplitudes), which was right:
  different synthesizers, loops or propagation paths can produce unequal fluctuations from a common reference.
  The conclusion survived on better evidence that was in the same measurement and had not been led with — an
  84 ppb carrier-offset difference held overnight, which no propagation effect produces.
- He asked for **GNSS dependence to be qualified by which failure is considered**, which is the local-versus-
  systemic split already in `docs/design/gnss-failure-classes.md` and absent from the abstract.
- He pointed at the **PTTI 2023 HDTV common-view paper**, which prompted reading it in full; four substantive
  facts entered `docs/reference/prior-art-lineage.md` as a result, including that its 210 m baseline is
  cable-tied and that its authors disclaim absolute traceability in print.

**WHERE THE PTTI 2023 PAPER IS CITED IN THE FULL PAPER** (worked out 2026-09-30; the abstract has no home for it,
which is why attempting to cite it there kept turning into positioning). Three places, none of them a benchmark:

1. **Related work.** The section an abstract does not have. Cite it there with Boehm 2009 (11 km, ~1 ns at 1 day
   — the nearest genuinely independent metro-scale point).
2. **Fitness of the field-sync class.** Their observable *is* the ATSC field-sync sequence, one of our ten
   classes — so their work is external evidence that a class we rank as usable has been used for time transfer in
   practice. This citation strengthens our own assessment instead of competing with it.
3. **Limitations.** Their printed statement that receiver delay was uncalibrated, and that absolute accuracy
   would need differential delays measured and positions known to centimetres, supports our account of why a
   survey's metrics stop short of absolute accuracy.

⚠ **The discipline in all three: never tabulate their numbers beside ours.** A two-clock link including the
propagation path and a single receiver measured against a local reference are different quantities, and the
related-work section is exactly where that temptation lives (`prior-art-lineage.md` carries the caution in full).
**And a prerequisite if any comparison is ever wanted:** our stability headline is at τ = 1 s while that
literature quotes τ from 10² to 10⁵ s, so the paper needs our own TDEV(τ) extended across that range — a
measurement to add, not a citation.
