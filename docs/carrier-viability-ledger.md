# Carrier viability ledger — what limits each signal, and what would move it

**Assembled 2026-09-15 from the existing record.** No new measurement: every number here was
measured earlier and is cited to the run that produced it. The companion to
[`results-matrix.md`](results-matrix.md) — that one indexes what the *instrument* can do, this
one indexes what the *sky* offers.

The question this answers is the one a survey has to answer before any of the timing work means
anything: **which carriers are limited by something we can fix, and which are limited by the
transmitter or by physics?** A signal that is merely weak is a purchase order. A signal whose own
clock wanders is a dead end no receiver can rescue.

## How the limits are named

Every row is assigned **one binding limit**. The classes are chosen so that each implies a
different action, and two of them imply *stop*:

| class | meaning | what moves it |
|---|---|---|
| **SNR-limited** | our noise floor, not the transmitter's stability, sets the number | antenna, gain, bandwidth, integration |
| **propagation-limited** | multipath or ionosphere, not the transmitter | directivity, siting, a second node, time of day |
| **transmitter-clock-limited** | the source's own reference wanders more than we need | nothing we own — pick a different transmitter |
| **observable-limited** | the quantity is coarse by construction, however well measured | a higher-frequency observable on the same signal |
| **physically absent** | there is no carrier there to track | nothing; stop |
| **availability-limited** | good when present, not present enough | scheduling, or a different signal |

The discriminator between the first and the third is the one the record keeps re-teaching:
**an ADEV still falling at the longest τ you measured means you have not reached the
transmitter yet.** The number is yours, not its.

## Roles — what a signal is FOR, before how good it is

*Added 2026-09-24, Bob's framing.* A single ranking hides the finding. Signals are not better or
worse in general; they are **fit or unfit for a role**, and the roles have different currencies.
Ranking everything on ADEV says the FM pilot is mediocre and AM is poor, which is true and
misses that one of them is the only rung in the whole survey that closes.

**⚠ A ROLE RANKING IS A REQUIREMENT MATCH, NOT A DEMONSTRATION** (charter v1.0, Bob 2026-09-30): the role descriptions below name what each role *requires* and which clock class it belongs to. Where a carrier is ranked well for a role, that means its measured numbers meet that role's requirement — it does **not** mean the role has been demonstrated, and the charter specifically forbids claiming that surveyed signals plus calibrated timestamps therefore transfer time. The phrase "genuine time transfer over SoOP" below defines the *class*, not a result of ours.

**Six roles, each with its own ranking currency** — and, since the v1.0 charter (2026-09-28), each maps onto one of the four clock classes in GLOSSARY: *holdover extension* is the **local-holdover** class (frequency holdover from a carrier's stability, no time input — it can extend, never correct); *outdoor→indoor transfer*, *positioning geometry* and *ambiguity bootstrap* are the **network-GNSS** class (genuine time transfer over SoOP from a clock that still has GNSS, across the wall or the denial boundary); *integrity cross-check* serves both; *cold bootstrap* is network GNSS with no prior. The distinction is the charter's — and it is why "holdover extension" and "carry a clock indoors" are ranked in different currencies below:

| role | what it must do | ranked by |
|---|---|---|
| **Holdover extension** | keep time at a node that has lost GNSS, using corrections computed elsewhere | ADEV/TDEV at the correction latency |
| **Ambiguity bootstrap** | supply the integer cycle of a finer observable | ambiguity cell, and precision against the next rung's half-cycle |
| **Positioning geometry** | TDOA across transmitters | HDOP, azimuth spread, transmitter separation |
| **Integrity cross-check** | detect a jammed, spoofed or **meaconed** GNSS solution | **continuity against a converged local frequency model, plus ≥3 independent sources** — see *Integrity cross-check, re-derived* below. Independence from GNSS infrastructure is required only against the *systemic* failure class; ~~precision barely matters~~ **CORRECTED 2026-09-25** |
| **Cold bootstrap** | absolute time from nothing, no GNSS ever | a **complete ladder** from an absolute mark to the target precision |
| **Outdoor→indoor transfer** | carry a clock that HAS a fix into a place that has none, without losing time | the **ambiguity cell against the displacement delay** (blind), or the **update rate against speed ÷ ½λ** (tracked) |

Two more properties cut **across** all six and belong in their own columns, because they are
set by physics rather than by role: **building penetration** (wavelength) and **availability**
(duty cycle, and diurnal behaviour).

### 6 — Outdoor→indoor transfer · the role that does NOT need a complete ladder

**Bob's use case, 2026-09-24:** stand a BBG clock in a datacenter's parking lot where the sky
view is good, join it to the network over cellular, then **run it on battery and carry it
inside** — a move of at most ~2000 ft. It is the indoor case that motivates the whole project,
approached by moving the clock rather than by pulling time through a wall.

**This role is the answer to the cold-bootstrap null, and that is why it matters.** The ladder in
§5 fails because a receiver that has *never* had time cannot climb from a millisecond mark to a
nanosecond one — one of four rungs closes. **Carrying a fix inside needs no ladder at all.** The
fix supplies the integer; the broadcast signal only has to avoid losing it. *A gap in the ladder
is a barrier to cold start and has no bearing on transferring time you already hold.*

**Blind move (signal dropped, re-acquired inside).** A displacement `d` changes the path delay by
`d/c`; 2000 ft = 609.6 m = **2.033 µs**. Compare each signal's half-cell:

| signal | half-cell | max blind move | 2000 ft costs | |
|---|---|---|---|---|
| **FM stereo pilot** 19 kHz | 26.3 µs | **7889 m** | 0.039 cell | **26× margin** |
| WWVB 60 kHz | 8.33 µs | 2498 m | 0.122 cell | 8× margin |
| AM 720 kHz | 694 ns | 208 m | 1.46 cells | **integer lost** |
| NOAA 162.55 MHz | 3.08 ns | 0.92 m | 331 cells | lost |
| UHF ATSC pilot 518 MHz | 0.965 ns | **0.29 m** | 1054 cells | lost after **11 inches** |

**The ranking inverts for the third time in this ledger.** The FM pilot is the *worst* surveyed
signal for holdover — TDEV 13 ns @ 1 s against the 8VSB pilot's 0.023 — and it is the *only* one
that carries an integer across a blind 2000 ft with margin. The 8VSB pilot, best for holdover,
loses it in under a foot. *Confidence: derived, from measured half-cells and geometry.*

**Tracked move (continuous observation).** Then the limit is a speed, not a distance: the phase
must not advance half a cycle between updates, i.e. `v < ½λ · rate`.

| signal | 1 Hz | 10 Hz | 100 Hz |
|---|---|---|---|
| FM pilot | 7889 m/s | 78 893 m/s | — |
| AM 720 kHz | 208 m/s | 2082 m/s | — |
| UHF ATSC pilot | **0.3 m/s** | **2.9 m/s** | 28.9 m/s |

Walking is ~1.4 m/s, so **at 10 Hz every signal here tracks a walk except the UHF pilot, which
needs ~100 Hz** — a cheap fix. On the FM pilot a 1.4 m/s cart has 5600× margin.

#### ⚠ But the ambiguity is not what binds, and the two things that do are both measurable

1. **You cannot coast.** A gen-1 TCXO at 10 ppb allows a **1.0 s** coast at a 10 ns budget; a
   move takes minutes (10 ppb × 300 s = 3 µs). **So the broadcast signal must be tracked
   *through* the move, not re-acquired after it** — which rules out the blind case above as an
   operating mode and leaves it only as a robustness margin.
2. **Tracking through the move makes the displacement a real phase change**, and from **one**
   transmitter "my clock drifted" and "I moved" are indistinguishable — 2000 ft looks exactly
   like 2033 ns of clock error, and 10 ft looks like 10.2 ns. **The displacement must be known to
   3.00 m for a 10 ns budget.**

   Two ways out. **Survey it** — a parking-lot-to-rack vector is fixed and 3 m is a tape measure;
   it is *not* the FM pilot's own job, which resolves 0.1° ≈ 4.4 m ≈ 14.6 ns at 19 kHz and so
   sits just short. Or **use ≥2 transmitters with angular separation**: the clock error is common
   to every arm while the path changes are not, because they project differently onto the motion.

**So this role depends on the positioning-geometry column**, and that is where this survey's
least convenient finding lives: Chicago's full-power towers are **co-sited**, a singular geometry,
~~and the scattered low-power stations supply all the angular diversity~~. Anyone reaching for the
strong transmitters for a carry-in clock will reach exactly backwards. *(Corrected 2026-12-26: most
of the low-power stations transmit from the same downtown buildings; "scattered" was their licence
cities. Chicago's angular diversity is in its suburban FM main sites, and NOAA's; see §4 and the
2026-08-31 page, §5.)*

**What is not yet measured.** Cycle-slip-free continuity over the duration of a move has never
been demonstrated here — we hold 3000 s of FM pilot ADEV and have never tracked a pilot for
hours. *That is the gap this role opens, and it is a cheap one to close.*

### Integrity cross-check, re-derived · the currency is CONTINUITY, not precision

*Bob's framing, 2026-09-25, and it lowers this role's bar substantially.* Spoofing and meaconing
both have a **temporal signature**: to move a clock they must step its time or change its frequency.
Neither is a quiet change to a clock that has been running. **So the integrity discriminator is
continuity against a converged local frequency model — not the precision of an absolute reference.**

A meacon replays the genuine signal, so its error is exactly the relay's path excess: 0.33 µs at
100 m, 3.3 µs at 1 km, 33 µs at 10 km, arriving as a **step**. Against our measured free-running
TCXO figures a 1 km meacon is **invisible within 1.7 s while the ±2 ppm crystal offset is unknown**
and **conspicuous for half an hour once the frequency is known to 1.81 ppb**. Full arithmetic, the
≥3-source falseticker threshold, the hours-scale convergence figures and the resulting
`clockClass` design rule are in
[`gnss-failure-classes.md`](design/gnss-failure-classes.md) § *Spoofing and meaconing have a
temporal signature*.

**What this means for the ledger specifically:**

1. **The independent source does not need to be precise.** ms-class NTP over the Internet is useless
   as an absolute reference at our target and *entirely sufficient* to estimate frequency over hours
   and to witness a µs-class step — **provided NTS asserts source identity**, without which the
   attacker holding your network path holds your integrity check too.
2. **Every broadcast source in the table gains integrity value against the LOCAL class**, including
   the GPS-disciplined ones, because a sub-metro attacker cannot reach the transmitter.
3. **The residual vulnerability is startup, and no signal in this survey fixes it.** It is not a
   detectability problem, so no antenna, receiver or carrier choice touches it. It is closed by
   *withholding the accuracy claim* until ≥3 sources and a converged frequency estimate exist.

> ### ⚠ A NULL I REPORTED THE SAME DAY, AND WHY IT WAS WRONG
>
> On 2026-09-25, on first reading the new *meaconing* definition, I reported that **meaconing
> detection is a second structural null** alongside cold bootstrap: detecting it appeared to need
> independence from GNSS *and* µs-class absolute time in one source, and every candidate here has one
> or the other — the precise sources are GPS-disciplined, and the independent one (WWV, ms-class)
> is coarse by three orders of magnitude. The arithmetic was right: **WWV resolves a meacon only if
> the relay's path excess exceeds ~300 km**, which no local meaconer looks like.
>
> **The null was an artefact of the question, not a property of the signals.** I had assumed a *cold
> absolute* comparison, in which the only available yardstick is the independent source itself. Given
> a running clock the yardstick is the **local oscillator**, and then the independent source supplies
> only the *independence* while the precision comes from the flywheel. **I required one source to
> carry both halves of a conjunction that two components satisfy jointly** — the same shape as
> demanding a single signal be both stable enough and strong enough when a ladder exists.
>
> Kept because the error is instructive and cheap to repeat: **when a requirement is a conjunction,
> check whether it must be met by one component before declaring a null.** Cold bootstrap is a real
> null precisely because there the conjunction *cannot* be split — a receiver that has never had time
> has no flywheel to appeal to. That contrast is the whole content of the distinction.

### The ranking, by role

| class | holdover | bootstrap rung | geometry | integrity | penetration | availability |
|---|---|---|---|---|---|---|
| **UHF ATSC pilot** | **best** — TDEV ~~0.023~~ **0.013 ns @1 s**, ADEV ~~9.3e−12~~ **5.0e−12 @30 s** (bounds vs the M600), re-observe ~~≈130 s~~ **~150 s** (⚠ DERIVED 2026-11-05 by the lead from the corrected TDEV crossing 1 ns; a TDEV figure, not holdover error, so an order of magnitude only) — ⚠ *corrected 2026-11-05 (the lead's recompute, `2026-09-02-ch26-ch27-overnight-recomputed.md`): the 09-02 analysis slipped 15 cycles on ch26 and used a non-standard TDEV; corrected ch26 TDEV **0.013 ns @1 s**, ADEV **5.0e-12 @30 s**, both BOUNDS against the M600 reference* | consumer only; nothing feeds its 1.9 ns cell | poor — co-sited majors are a **singular** geometry | weak — the disciplined ones are *GPS*-disciplined | moderate | continuous |
| **VHF ATSC pilot** | very good — 0.035 ns @0.1 s absolute | consumer only | ~~**good** — the scattered LPTV carry the HDOP~~ **poor** — VHF LPTV is mostly on the downtown buildings too (RF7 Trump, RF9 and RF10 Hancock; only RF13 is away), corrected 2026-12-26 | weak, same reason | good | continuous |
| **FM 19 kHz pilot** | poor — 13 ns @1 s → 157 ns @100 s, fails the 10 ns arm | **best in the survey** — 52.6 µs cell, resolves AM with **53× margin** | poor — narrowband, so an SFN cannot be resolved from one antenna | weak | good | continuous |
| **AM/MF carrier** | poor — 3.2e−9…2.0e−8, 66 s latency budget | good cell (1389 ns) but its 60 ns precision **misses VOR by 13×** | untested | moderate | **best** | **daylight only** |
| **NOAA 162 MHz** | availability-limited | — | ~~⚠ **NOT best. HDOP 1.07 unverified, and BEATEN by TV — see §4**~~ **good** — HDOP 1.07–1.17 from NWS's own sites at public stand-ins; the TV figure it lost to was licence-city geometry (corrected 2026-12-26, §4) | moderate | good | **28 % of 50 ms blocks** |
| **VOR 108–118** | AM class — 7e−9, minimum at τ≈20 s | nothing feeds its 9.1 ns cell | untested | moderate | **best of the VHF set** | continuous |
| **HF WWV** | poor — propagation-limited | supplies only ms-class absolute time | — | **best — caesium-referenced and shares NO infrastructure with GNSS** | good | diurnal |

**Read the integrity column against the holdover column.** The best holdover sources are the
GPS-disciplined television stations, and under **systemic** loss that is exactly why they are
worthless for integrity: a spoofed GNSS and a GPS-disciplined transmitter fail together. WWV is the
reverse — coarse, and the only thing here that could catch *that* failure. *A backup's value is not
only its accuracy.*

> ⚠ **CORRECTED 2026-09-25 — the integrity column is ONLY valid against the systemic class.** Every
> "weak — the disciplined ones are *GPS*-disciplined" cell above is a statement about **metro-wide**
> failure. Against **local** denial — the routine threat and BBG's actual target — a GNSS-disciplined
> transmitter 30 km away is *outside the attacker's footprint* and is therefore a perfectly good
> integrity witness: an attacker would have to compromise the site **and** the transmitter. **So the
> best holdover sources are also good local-integrity sources, and the column inverts by threat
> class exactly as everything else in this ledger inverts by role.** See *Integrity cross-check,
> re-derived* above and
> [`gnss-failure-classes.md`](design/gnss-failure-classes.md).

### ⚠ Cold bootstrap: the role we defined, searched for, and did not find

> *2026-09-29:* the ladder's convention (climbed upward from coarse to fine), its four limits (precision vs half-cell, epoch, path delay to the phase centre, simultaneity), and the reading of cold bootstrap, fly-in and short-baseline bootstrap as **one ladder entered at three heights** are written up for the paper in `docs/writeups/ptti-survey-paper-notes.md` §1. "Integers" is plural there — one per transmitter per observable, solved jointly with position.
> *Same day, Bob:* the epoch table a cold clock would need **is** what a BBG network publishes, so the useful bootstrap is **network-assisted** (link supplies epochs, transmitter positions and coarse time; the air supplies PN511 → pilot; the clock solves its position and integers) and the genuinely cold case yields millisecond time only. The first BBG clock in a metro must have GNSS; later ones need not — `ptti-survey-paper-notes.md` §1a.


Can a receiver with **no GNSS at all** reach nanoseconds from broadcast alone? That needs every
rung to resolve the next one's integer. Measured against this ledger's own figures:

| rung | cell | best precision | resolves the next? |
|---|---|---|---|
| WWV/WWVB time code | 1 s | ~1 ms | → FM pilot (26.3 µs) — **NO, short by 38×** |
| FM 19 kHz pilot | 52.6 µs | 13 ns | → AM (694 ns) — **YES, 53× margin** |
| AM 720 kHz | 1389 ns | 60 ns | → VOR (4.55 ns) — **NO, short by 13×** |

> ⚠ *Amended 2026-09-29 (Bob: "the carrier stability for AM can't be ~60 ns"):* the 60 ns in this row is a **resolution figure for a mixed station set, not a stability**, and it hides a range. The 2026-08-30 diurnal run gives the 720/1000 kHz groundwave pair a differential **TDEV of 2.0 ns at τ = 1 s in daylight (0.59 m), degrading to 10 ns (3.0 m) after dark, ~17 ns (5 m) at τ = 10 s all night**, while pairs including a distant skywave station blow up to 13.6 m (45 ns) — the source of "~60 ns". Median pairwise ADEV 1.3e−8. So the AM rung's precision is **2 ns (local pair, day) to 45+ ns (distant pair, night)**, and against VOR's 4.55 ns half-cell the daytime local case is **~2× margin — marginal, not 13× short**; the 13× stands for the mixed set and for night. Station selection and time of day are inputs to this rung, and the abstract should cite AM as a TDEV(τ) range rather than one number.

| VOR 110 MHz | 9.1 ns | 4.3 ns | → ATSC (0.97 ns) — **NO, short by 4×** |
| ATSC pilot 518 MHz | 1.93 ns | 2.4 ns | top of the ladder |

> **One of four rungs closes.** Cold bootstrap to nanoseconds is **not available from broadcast
> signals of opportunity alone** — and not because any one signal is poor. Every class here is
> individually useful; the ladder simply has three breaks, at the top, the middle and the bottom.

**This is the strongest argument in the survey for BACKING rather than REPLACING GNSS**, and it
is a measurement rather than a position. A network that can get time *in* — by GNSS at a
sky-view node, or over a link — can then hold and extend it very well indeed. A receiver that
has never had time cannot climb to nanoseconds from these signals. **That is what an injected
timing watermark is for: it spans in one step what no pair of broadcast observables spans
between them.**

## ⚠ The ranking axis, and the mistake it exists to prevent

*Added 2026-09-24 after making the mistake in this document's own summary.* Signals here are
ranked on **fractional** stability, never on absolute frequency scatter in Hz, and the reason is
worth stating because the Hz number is the one that falls out of every measurement first.

**Time error does not depend on carrier frequency.** `TDEV = τ·mod σ_y(τ)/√3` (⚠ *corrected 2026-11-24: the MODIFIED Allan deviation; this line wrote the ordinary one*) contains no `f₀`, so a
transmitter at `σ_y = 10⁻⁸` delivers **115.5 ns at τ = 20 s whether it is at 720 kHz, 110 MHz or
518 MHz**. Rank on σ_y.

Ranking on Hz inverts the answer. Measured here:

| | carrier sd | in Hz | fractional |
|---|---|---|---|
| AM 720 kHz | 0.008 Hz | *46× better* | **11.1 ppb** |
| VOR 110 MHz | 0.370 Hz | — | **3.4 ppb** — *3× better* |

Same two measurements, opposite verdicts. The Hz column is reporting the carrier frequency, not
the transmitter.

**Carrier frequency governs two other things, both real and neither stability:**

1. **Ambiguity — and lower is better.** One cycle is **1389 ns at 720 kHz, 9.1 ns at 110 MHz,
   1.9 ns at 518 MHz**, so the integer must be pinned to better than half of that from somewhere
   else. **This is why AM is in the ladder at all**: its value is the long cycle, not its
   stability. A row can be excellent on this axis and mediocre on the other.
2. **The measurement floor — and higher is better.** A fixed phase precision in degrees converts
   to time in proportion to `f₀`, so a higher carrier lets a better transmitter be *seen*. It
   buys nothing once the row is transmitter-limited, which AM and VOR both are.

So every row carries **two independent numbers**: where it sits on stability (σ_y) and where it
sits on ambiguity (the carrier period). ATSC wins because it is good on both — high frequency
*and* GPS-disciplined. AM is poor on stability and excellent on ambiguity. VOR is high-frequency
and free-running, so it has neither the discipline of television nor the easy integer of AM,
which is what makes it a weak row rather than an obviously bad signal.

⚠ **AND COMPARE LIKE WITH LIKE.** The AM figures above are from a **comb-free** run, so they
contain the receiver's own TCXO — 1.8–14.5 ppb over windows of this length, *the same order as
the numbers themselves*. They are **upper bounds on those transmitters**. The VOR figure is
comb-referenced and has the receiver divided out. The fair AM comparison is this ledger's
**pairwise** figure, 3.2×10⁻⁹–2.0×10⁻⁸, measured with the whole band in one window so the
receiver cancels exactly. Against that, VOR's 7×10⁻⁹ sits inside AM's range — the same
conclusion, but reached without comparing a referenced measurement to an unreferenced one.

## The ledger

Ranked by timing usefulness, best first. "Conditions" is compressed; each row cites the record
that carries the full set.

### 1 — UHF ATSC 8VSB pilot · the best timing observable in the project

| | |
|---|---|
| **best figure** | ch26 TDEV **0.023 ns @ τ=1 s**, ADEV 5.63e−12 @ 30 s **and still falling** (2026-08-31) |
| conditions | X310 + WBX-120, VHF dipole, gain 31.5 dB, 12.5 MS/s, 300 s, GPS-disciplined M600 reference, both pilots of a ch26/27 pair in one capture |
| overnight | 6 h: ADEV minimum **9.34e−12 @ 30 s** then rising — free-running, OCXO-class. Offset steady at **−5.30 ppb**, repeating to 0.01 ppb across 120 s / 2 h / 6 h runs |
| **binding limit** | **propagation-limited beyond ~100 s** (and SNR-limited on the *partner* channel, not on ch26) |

The 6 h run wandered **108 ns pk-pk** while amplitude swung **32 dB**, and one receiver cannot
separate transmitter instability from multipath — that separation is what a second node is for.
Attribution as far as it goes: the wander is the transmitter rather than the troposphere
(temperature correlation r = 0.47 explains only ~0.6 ns of the 108 ns), but beyond τ ≈ 100 s the
common-mode reference dominates the measurement and ch26's own TDEV(100 s) is ≈ 0.37 ns (⚠ *WITHDRAWN 2026-11-05: the three-cornered hat rested on ~16,300 slipped cycles on ch27; ch27 is not an ordinary crystal (3.5e-12 @100 s). See `2026-09-02-ch26-ch27-overnight-recomputed.md`*)
(*derived*).

**Holdover consequence, which is the number that sizes a node:** sub-ns needs re-observation
about every ~~**130 s**~~ **~150 s**, 10 ns about every ~~**900 s**~~ **~1,700 s** (⚠ *corrected 2026-11-05: from the recomputed ch26 TDEV (`2026-09-02-ch26-ch27-overnight-recomputed.md`) the 1 ns crossing is ~150 s and the 10 ns crossing ~1,700 s, log-interpolated; DERIVED, and TDEV rather than holdover error, so orders of magnitude only*).

*Do not quote the 4 ps differential.* It did not reproduce — 116 ps on repeat, SNR-limited by
ch27, which is 8.8 dB down on ch26. ch26 **alone** is the standout, and the pair is always
limited by whichever channel is worse.

### 2 — VHF ATSC 8VSB pilot · the disciplined ones, and the control

| | |
|---|---|
| **best figure** | ch10 TDEV **0.035 ns @ τ=0.1 s, absolute against GPS**; 0.061 ns @ 1 s |
| conditions | X310 + M600, one 12.5 MS/s capture centred 189.309441 MHz (ch9 at −3 MHz, ch10 at +3 MHz), 300 s, zero overflows, VHF dipole |
| discipline | ch9 **−0.086 ppb**, ch10 **−0.047 ppb** — GPS-locked exciters. ch7 (WCHU-LD) **+634 ppb** in the same capture on the same antenna |
| **binding limit** | **SNR on ch9** (its pilot is 14–15 dB below ch10's, and the differential tracks ch9) |

These are **low-power stations** — KPDS-LD and WTVK — and the counterintuitive result stands:
the LPTV operators are GPS-locked while the UHF majors run free. ch7 is the undisciplined control
in the same band, same antenna, same capture, 5,700× further off nominal.

> **2026-12-16 (Survey), from the FCC's licensing database:** WTVK's lock now has a likely explanation. LMS lists WTVK as a
> **full-service** station (not LPTV) holding an active **DTS (single-frequency) license**: 2 transmitters licensed, and a
> permit for 4 granted 2026-03-18. The rule requires a DTS station's transmitters to be synchronized. KPDS-LD has no DTS
> record, so its lock is still unexplained. Neither license proves the transmitters are on the air.
> [`reference/us-metros-frame-stamped-time-sources.md`](reference/us-metros-frame-stamped-time-sources.md) §2.

**ch9 and ch10 do not share a clock**, proven the hard way: their differential is *worse* than
either channel alone at long τ (12.5 ns vs 4.9 and 7.8 at 100 s). Independent wander adds.

### 3 — ⚠ STRUCK 2026-09-24 — VOR 112.0 was OUR OWN COMB, and this row is withdrawn

**The pre-registered toggle ran and 112.000 MHz is ours.** Measured on the VOR dipole Bob fitted,
BBG0, tuner mode, OFF → ON → OFF, median of 5 per arm:

| channel | grid | comb OFF | comb ON | comb OFF | Δ | verdict |
|---|---|---|---|---|---|---|
| **112.00** | ON-GRID | 28.17 | **39.86** | 30.01 | **+9.85** | **tracks the comb — OURS** |
| 108.40 ~~DPA~~ (unidentified navaid-band carrier) | MID-GRID | 37.30 | 36.97 | 37.71 | −0.74 | real off-air signal, comb-independent. ⚠ *corrected 2026-10-03:* **the 108.40 line is NOT DPA** — the FAA record puts the DuPage VOR/DME at **114.55 MHz** (TACAN 92Y) since **2025-07-11**, same site; 108.4 was its pre-2025 channel. The line is a real off-air navaid-band carrier of **unknown identity** until its Morse ident is read from the raw; its role as a comb-independent control is unaffected |
| 110.00 | MID-GRID | 70.06 | 69.53 | — | −0.53 | not the comb — but ⚠ *corrected 2026-09-30:* **UNIDENTIFIED**, not a VOR: no navaid at 110.00 was ever named, it sits on a round 100 kHz multiple like the 120.0/125.0 lines already called internal, and `vor_comb_check.py` lists it as "survey line, real navaid = False". The identified VORs in the same sweep (DPA 108.4, CGT 114.2) read ~38 dB over the local median at 1.1 Hz bins; **that is the VOR figure**. "Real" here meant only "survives the comb toggle" |
| 114.20 CGT | off-grid | 38.42 | 38.41 | — | −0.01 | real |

**The control did its job:** the 108.40 line (labelled DPA on 09-24; see the dated correction in the table — the DuPage VOR has been on 114.55 since 2025-07-11) is a real off-air signal received at 38.4 dB, sitting exactly mid-grid, so the
antenna is demonstrably working and the stop-condition did not fire. **Rank 3 rested on a
measurement of our own injector**, and the ranking above is renumbered accordingly.

**What is NOT withdrawn:** VOR as a *class*. It is continuous, reasonably powerful, and
penetrates buildings better than anything else surveyed — and **110.00 MHz returned 70.06 dB (⚠ an unidentified line, not a named VOR — see the corrected row above; identified VORs read ~38 dB),
comb-independent and stable**, which is the strongest carrier anywhere in this ledger. VOR may
well deserve a row. It has simply never had one built on a measurement of a VOR.

#### The withdrawn row, kept per the retraction rule — VOR 108–118 MHz

> **⚠ REGISTERED 2026-09-23, BEFORE THE TEST RUNS, so the doubt is on the record rather than
> retrofitted to the result.** This row rests on a single line at **112.0001 MHz, 41.4 dB**,
> measured 2026-09-01. Five things are now known that were not then:
>
> 1. **There is no VOR on 112.0 MHz in this region.** Nearest are Pullman 112.10 and Joliet
>    112.30. Checked against the navaid list for the Chicago area.
> 2. **112.000 MHz is exactly harmonic 3500 of the 32 kHz comb** — an exact hit, not a near one.
> 3. **The detection sat 100 Hz off a round MHz**, read through an X310 that was then running on
>    its internal TCXO at +1.35 ppm (±151 Hz at 112 MHz) — which is what an exactly-on-frequency
>    *internal* source looks like through an uncalibrated receiver.
> 4. **Every other line that survey reported in 108–137 MHz sits exactly on a 100 kHz grid**
>    (118.4, 120.0, 125.0, 128.4, 134.8), and the source document already calls 120.0000 and
>    125.0000 "almost certainly internal/reference" without extending the suspicion two lines up.
> 5. **A 100 kHz comb lands on half of every VOR channel in the band** — 100 of the 200 channels
>    on the 50 kHz VOR raster — so the collision is structural rather than bad luck.
>
> **SDP pin state was not logged before 2026-09-20**, so the comb state on 2026-09-01 is
> unrecoverable from the record and this cannot be settled by re-reading it. `tools/vor_comb_check.py`
> settles it with a toggle, using **the 108.40 line as the control** (called DPA at the time; *corrected 2026-10-03:* not DPA, which moved to 114.55 on 2025-07-11 — identity open, control role unaffected): a real off-air signal received at
> 38.4 dB and sits at `h=3387.5` — exactly mid-grid, where a comb cannot put energy whatever its duty cycle —
> so one channel is simultaneously a positive control and a null position.
>
> **Pre-registered outcomes.** 112.000 tracks the comb and the mid-grid channels do not → this
> row is our own comb and falls. Neither tracks → the row stands and the missing navaid needs
> another explanation. **Both track → the toggle is moving something bench-wide, and the test is
> VOID rather than negative.**
>
> Note what is *not* in doubt: VOR as a **class** may still be a good candidate — it is
> continuous, reasonably powerful, and penetrates buildings well. What is in doubt is whether we
> have ever measured one. The row's own caveat already said it had "never been measured on an
> antenna that suits it"; it may also never have been measured at all.

#### The original row, kept per the retraction rule — VOR 108–118 MHz · the best non-broadcast candidate, and unfinished

| | |
|---|---|
| **figure** | 112.000 MHz carrier: TDEV 4.71 ns @ 1 s, 18.2 ns @ 30 s — **but ADEV still falling at τ=30 s** |
| conditions | X310 + M600, **VHF dipole cut for ~190 MHz**, 140 s track, amplitude 9.4e−5 (far below the ATSC pilots), carrier +98 Hz (+880 ppb, well inside VOR's ±0.002%) |
| **binding limit** | **SNR-limited — explicitly not stability-limited** |

The falling ADEV is the whole point: **VOR's true stability is better than this measurement can
resolve**, and the antenna is four-fifths of an octave off-band. It is continuous (unlike
airband), reasonably powerful, carries real periodic structure (30 Hz reference plus a 9960 Hz
FM subcarrier), and at 110–118 MHz has the best building penetration of anything surveyed.

**This is the single row most likely to be re-ranked by an antenna.** It has never been measured
on an antenna that suits it.

### 4 — NOAA weather radio 162 MHz · the J0 escape, and the only shared-reference candidate

| | |
|---|---|
| **figure** | carrier line **33.8 dB** (vs 3–5 dB for broadcast FM); 4 of 7 channels carry real signals |
| conditions | RSPduo + rabbit ears at 46.11 cm/leg (a bent half-wave at 162.55 MHz — the one antenna in the record actually cut for its signal), passive, three repeat captures requiring the peak to recur within 10 Hz |
| **binding limit** | **availability-limited** — 28% of 50 ms blocks usable, mean clean run 0.30 s, longest 1.65 s in 15 min, **no useful periodicity** (autocorrelation +0.11 at three different lags)  ⚠ *(2026-11-04: bounded to lags < 5 min within 5-minute records; the minutes-long broadcast cycle is untested, see the 09-12 page)* |

Narrowband FM runs β ≈ 1–2 where J0(β) stays positive, so the carrier survives — the predictive
rule that broadcast FM (β ≈ 5–50) fails. This is the class prediction that was made before
measuring and then held.

> ⚠ **CORRECTED 2026-09-24 — the prediction held, but not for this reason.** β ≈ 1–2 is only the
> *top* of the voice band. NOAA's ±5 kHz deviation against speech energy at 300 Hz gives
> **β = 16.7, J0 = −0.19** — as destroyed as broadcast FM. What actually saves the carrier is
> **intermittency**: deviation falls to zero in the pauses of the speech, between words, sentences and broadcast-cycle segments (*corrected 2026-11-04, Bob: not between syllables, which are voiced and continuous*), and the carrier returns fully,
> which is exactly what "28 % of 50 ms blocks usable, mean clean run 0.30 s" measures. Broadcast
> FM has pauses too and does not benefit, because audio processing pins its deviation near
> maximum continuously.
>
> **The rule that does the work is one level up: a carrier survives where the modulation is on
> AMPLITUDE and dies where it is on FREQUENCY or PHASE.** That predicts every row in this ledger
> — AM/MF, VOR, airband and the 8VSB pilot keep carriers; FM services destroy theirs; NBFM
> destroys it and hands it back in the gaps. β then explains *how completely*, not *whether*.

Two things worth keeping:

- **The weaker transmitters give the cleaner carrier.** 162.400 and 162.500 repeat to **1.0 Hz**
  across three runs; the strong 162.425 spreads **441 Hz** because its sidebands stand above the
  noise and the peak hops onto one during speech. Strength is not quality.
- ~~**162.425 vs 162.525 sit 8.5 ppb apart** — against 6.7 ppm across the other channels. That is
  **the only candidate common reference anywhere in this project**, and it has never been tested
  directly.~~ **RETRACTED 2026-09-25 — see below.** Everything else surveyed has come back
  independent, and that negative is now *unbounded* rather than bounded by detectability.

> ### ⚠ RETRACTION 2026-09-25 — the 8.5 ppb candidate was not weak, it was ILL-DEFINED
>
> Bob supplied the NWS Chicago office's transmitter list (`weather.gov/lot/NWR`), and it dissolves
> the measurement rather than weakening it:
>
> | frequency | transmitters |
> |---|---|
> | 162.425 | KZZ-81 Lockport, 1000 W — **one** |
> | **162.525** | **KZZ-55 Dixon 300 W *and* KZZ-58 Kankakee 300 W — CO-CHANNEL PAIR** |
>
> So *"the frequency of 162.525"* was never a transmitter's frequency. It is an **argmax over two
> beating carriers** of comparable power at different distances, and the 8.5 ppb "agreement"
> compared one real transmitter against an artefact of two others. **No amount of re-measuring
> makes that comparison mean anything**, which is why this is a retraction and not a downgrade.
>
> **Four of the seven weather frequencies in this market are re-used by two sites** — 162.450
> (Hebron 300 W + Odell 1000 W), 162.500 (Crystal Lake + Crescent City), 162.525 (Dixon +
> Kankakee), 162.550 (**Chicago/Willis** + DeKalb). That is a standing confound for *any* carrier
> measurement on those four, and it was not in this record.
>
> **It also retires a claim of mine from the same day.** I argued 162.525 was not a live channel
> because it swings only 2.4 dB where a real NBFM channel swings 10–23 dB. A beat between two
> carriers **does not track either one's speech modulation**, so it reads steady — the observation
> was right and my explanation was wrong, and the liveness test additionally needs its own
> sensitivity condition stated: *it discriminates only where the carrier dominates its own
> measurement*, which a 300 W site at 60–95 miles does not.
>
> ### Geography makes a common standard implausible for this service — Bob, 2026-09-25
>
> Eleven transmitters at **eleven distinct sites** — Chicago (Willis), Lockport, Rockford, DeKalb,
> Dixon, Hebron, Crystal Lake, Plano, Odell, Crescent City, Kankakee — spanning **~130 miles**
> (*approximate, from the town locations*). Three ways to share a frequency standard across that:
>
> | mechanism | verdict |
> |---|---|
> | one physical reference distributed to every site | **not credible** — ~130 mi of cable or fibre to 300 W unattended sites |
> | **each site independently GNSS-disciplined** | **the only mechanism that scales** |
> | free-running per site | plausible, and gives **no** sharing |
>
> ### ⚠ CORRECTED SAME DAY — I had the middle row exactly backwards (Bob, 2026-09-25)
>
> I wrote that per-site GNSS discipline is "the one kind of sharing that is worthless for GNSS
> backup", because a spoofed GNSS takes every site together. **That is true only for one of the
> two failure classes, and it is the one BBG is not aimed at.** GNSS failures must be subdivided,
> and the split is Bob's own and is the project's central framing:
>
> | failure class | frequency | what a GNSS-referenced distributed network does |
> |---|---|---|
> | **local / sub-metro** — jamming, spoofing, urban canyon, indoors | **the routine threat** | **exactly what we want.** Sites outside the affected area keep good GNSS, and the broadcast carries that time **across the denial boundary**. The reference is not gone; it is *elsewhere*. |
> | metro-wide or systemic | rare | every site loses reference together; broadcast only extends holdover, and the circularity objection holds. Admitted. |
>
> **So geographic spread is the ASSET, not the obstacle.** Eleven weather transmitters over
> ~130 miles cannot all sit inside a sub-metro jamming footprint — that dispersion is precisely
> what guarantees a healthy reference somewhere in the network. A common *local* standard would be
> **worse** for this purpose, not better: it would be one more clock not traceable to UTC, when
> UTC is the thing we are trying to deliver.
>
> **Where my error came from is worth recording, because this ledger's whole organising device is
> the one I tripped over: I applied the INTEGRITY column's currency to the TRANSFER roles.**
> Independence from GNSS infrastructure is what integrity cross-check needs and the *only* role
> that needs it. Holdover extension, ambiguity bootstrap and outdoor→indoor transfer all want the
> opposite — a transmitter whose time *is* GNSS time, sited outside the outage. Ranked by role the
> orderings invert, and that includes the sign of "is GNSS discipline good news?"
>
> **What survives unchanged:** the 8.5 ppb retraction (162.525 is two co-channel transmitters, so
> the measurement was never well-defined), and the prediction of **where** a common *local*
> standard could exist — co-sited or campus-scale transmitters, which is where received strength
> makes them hardest to separate. That prediction is now a statement about a *different and rarer*
> benefit than the one that matters for intra-metro transfer.
>
> ⚠ **And note where this framing was living.** The local/global decomposition was recorded in the
> agent-facing memory store as "the most important framing in the document" and appeared **nowhere
> in `docs/`** — which is why it did not shape the abstract: the committed record never carried it.
> **Now written up in full at [`docs/design/gnss-failure-classes.md`](design/gnss-failure-classes.md)**,
> including the link-budget and jamming-asymmetry figures, so it survives outside a capped index.
> It belongs in `docs/charter/` if that lands, being directive framing rather than a finding.

Geometry bonus: four weather transmitters give **HDOP 1.07**, better than the TV sites
(*derived*).

> ⚠ **FLAGGED 2026-09-25 — that HDOP rests on positions this repo never recorded, and the one
> position now sourced is the worst case for it.** Bob asked for the transmitter behind 162.550
> and it is **KWO39, atop Willis Tower**, 300 W, ~40 mile nominal range — sourced from the NWS
> Chicago office's own page (`weather.gov/lot/KWO39`), against a fan wiki and a directory that
> disagreed with each other (one said Chicago Heights). **Willis is exactly where the co-sited
> full-power television majors are** — the arrangement this ledger calls *a SINGULAR geometry*.
>
> So one of the four weather transmitters carrying "best — HDOP 1.07" in the role table is
> **co-located with the transmitters whose co-siting makes the TV geometry singular.** That does
> not refute the figure: three other sites could still supply the angular spread. But **no NOAA
> site position appears anywhere in `docs/`**, so the HDOP has no sourced geometry behind it, and
> the first site to be checked turned out to sit on the singular structure. Until the other three
> are sourced, read the NOAA positioning row as *unverified* rather than as *best*.
>
> **⚠ AND IT IS NOT MERELY UNVERIFIED — IT IS BEATEN, found 2026-09-25 while graduating the TV
> geometry memory.** The comparison "better than the TV sites" was made against the *singular
> downtown subset*. The full television set gives **HDOP 0.70** across 11 sites with **297° of
> azimuth spread**, and even **four suburban TV sites alone give 1.03** — both better than NOAA's
> 1.07. So the role table's "best for positioning geometry" cell was wrong twice over: its own
> positions were never recorded, and the class it claimed to beat already beats it once the
> low-power stations are counted. **Corrected: TV holds the positioning-geometry role.**
> (And note **Plano carries both a TV site and NOAA's KXI-58 on 162.400** — the two
> services partly share sites, so their geometries are not independent either.)
> Full figures: [`2026-08-31-chicago-tv-survey-stability-geometry.md`](measurements/2026-08-31-chicago-tv-survey-stability-geometry.md).
>
> ⚠ **CORRECTED 2026-12-26 (Survey, from the lead's finding): this block's correction is itself wrong, and NOAA is not
> beaten.** The 0.70, the 297° and the 1.03 were computed from the TV stations' cities of licence. From the FCC's transmitter
> coordinates, the 2026-08-31 heard set has 5 distinct sites (four downtown buildings and Portage IN), giving HDOP 180 at
> O'Hare's reference point and 334 at Schaumburg: effectively singular. NWS's own NOAA sites (sourced 2026-11-06 from
> `weather.gov`) give 1.07 to 1.17 at the same points [D, every site assumed heard]. And Plano's TV station transmits from
> the Hancock Center, so the shared-site note falls too. **Among broadcast TV, the geometry role goes to no one**; FM's
> suburban main sites and NOAA carry it. Full figures: the 2026-08-31 page, §5.
>
> **The general shape, which is why this is flagged and not just fixed:** a *derived* figure was
> allowed to fill a role-table cell as "best" while the inputs it was derived from were never
> written down. `derived` marks how the number was obtained and says nothing about whether its
> inputs are recoverable — and a geometry claim whose positions are unrecoverable cannot be
> re-checked by anyone, including us.
>
> *Sourced 2026-09-25: <https://www.weather.gov/lot/KWO39>.*

### 5 — AM / MF broadcast carriers · the cold-start rung, daylight only

| | |
|---|---|
| **figure** | pairwise ADEV floors **3.19e−9 to 1.96e−8** across five carriers — a spread of only 6.1× |
| conditions | RTL-SDR V1 **direct sampling**, VHF dipole (≈ λ/400 — a floor, not a ceiling), 882 captures over 4.90 h daytime, whole band in one 2.048 MHz window so the receiver clock cancels exactly, Jacobsen interpolation on a 2²³ FFT |
| **binding limit** | **propagation-limited (skywave) at night; co-channel by day** |

The useful number is the **correction-latency budget: ~66 s**, roughly 10× FM's 3.2 s, because
the budget is half a carrier cycle and AM's cycles are long. That is exactly the property a
cold-start bootstrap rung wants.

Diurnal, measured across one sunset: differential TDEV @1 s goes **0.59 m → 3.02 m**, starting to
degrade about an hour *before* sunset as the D-layer decays. The threshold to fix the 1.85 m lane
at 162 MHz is 0.92 m, so **the rung closes in daylight and fails after dark** — an operational
constraint rather than a disqualification, since AM is only needed for cold start.

**37% of the band was lost to co-channel interference**, including one carrier proved to be two
signals 875 Hz apart (a histogram of 882 peak positions with exactly two occupied bins, 778 of
them on the wrong one).

#### The band gets LOUDER and LESS USABLE at the same time — measured across one sunset

2026-09-21/22, **810 blocks over 22:58–01:13 UTC**, RTL-SDR direct sampling, **comb disarmed
throughout**, zero not-clean blocks, contaminated blocks excluded. Sliding window n=12:

| stable-slot bar | pre-sunset | post-sunset | Δ |
|---|---|---|---|
| sd < 0.1 Hz | 64 | **38** | **−26** |
| sd < 1.0 Hz | 68 | 48 | −20 |
| sd < 5.0 Hz | 81 | 69 | −12 |

**Negative at every bar — while the band's median SNR RISES from 22.4 to 24.8 dB.** Over fixed
windows (23:15–23:45 against 00:40–01:14, 118 slots in both) stable slots fall **34 → 21**, and
the 23 that lost stability moved sd **0.053 → 8.589 Hz, a factor of 160, on a median SNR change
of only −5.4 dB**. A 160× scatter move on a 5 dB level move is not a noise effect.

> **This is the ledger's founding distinction measured directly, with the two axes moving in
> OPPOSITE directions in one dataset: +2.4 dB of signal, −38% of usable carriers.** Anyone
> ranking AM by night-time coverage gets the sign of the timing answer backwards.

**Two opposing mechanisms, separated by SNR.** Across the 29 slots surviving at sd < 5 Hz in
both windows the median sd ratio is 1.65 but spans **0.03 to 37.45** from the 10th to the 90th
percentile, and it splits cleanly: `corr(SNR, log10 ratio) = +0.315`, with

| population | n | median sd ratio |
|---|---|---|
| strong (SNR ≥ 35 dB) | 7 | **1.96** — coherence lost |
| weak (SNR < 25 dB) | 7 | **0.07** — coherence *gained* |
| controls 720 / 890 kHz | 2 | 1.90 / 1.96 |

- **Occupied channels lose coherence.** Arriving skywave lands *co-channel* on the 10 kHz
  raster and beats against the incumbent, so the composite peak wanders. The controls make this
  unarguable: 720 kHz holds SNR at 49.5 dB to a tenth of a dB and still doubles its sd, so the
  effect survives on a 49 dB local and is not a level effect.
- **Empty channels gain carriers.** A slot with no transmitter has a wandering argmax and a
  large sd; a distant arrival gives it something to lock onto and its sd *collapses* 14×.

The net is negative because the strong slots pushed up cross the 0.1 Hz bar while the
newly-arrived weak ones do not improve enough to reach it.

**So darkness does not rescue the AM counting argument — it worsens it.** The `N ≈ 40` arm
requirement was derived against a *daytime* census, and "more stations audible at night" is the
intuitive escape. More are audible; fewer are usable.

*Caveat, stated by the measurer: the "pre" window is 23:15–23:45 against a ~23:45 sunset, so it
is near-sunset rather than true daytime. The real contrast is probably larger, not smaller.*
*Confidence: measured. Mechanism: derived.*

### 6 — FM 19 kHz stereo pilot · usable, coarse, and not a shared reference

| | |
|---|---|
| **figure** | 0.10° RMS per station @ 1 s, **0.13–0.14° differential ≈ 20 ns**; differential TDEV 13 ns @ 1 s, 157 ns @ 100 s |
| conditions | RTL-SDR, folded-T dipole, both stations in one capture; 3000 s run for the ADEV/TDEV |
| **binding limit** | **observable-limited** (1° at 19 kHz is 146 ns; the same angular precision at 530 MHz is 5.2 ps — **28,000×** better) **and transmitter-clock-limited across stations** |

Six Chicago transmitters, **no two sharing a reference**: pairwise spreads 2.076 to 7.006 ppm,
which accumulates **25 ms per hour**. All are individually inside the FCC ±2 Hz pilot tolerance —
the spec was written for stereo decoding, not time transfer. Correction latency: **3.2 s**.

Not every station carries a pilot at all (100.1 MHz had none), so an FM-based scheme loses
stations for free.

**The antenna proof is in this row, and it is the most important negative in the ledger.** A
folded-T beat a 6" whip by ~47 dB of captured power (+29.9 dB SNR on 90.9) and the differential
phase scatter went 0.14° → 0.13° — *nothing*. The thermal limit at that pilot SNR is ~0.006°, so
the floor sits ~20× above thermal and is propagation plus transmitter. **Signal gain does not buy
timing unless the term was SNR-limited.**

### 7 — FM residual carrier · physically absent

| | |
|---|---|
| **binding limit** | **physically absent. Do not retry this.** |

β ≈ 5–50 on programme audio, so J0(β) oscillates through zero and there is no carrier to
average toward — integrating longer makes it worse. Confirmed from the other side by measuring
the stations' own instantaneous frequency: **127 Hz and 367 Hz RMS wander** at sub-Hz rates,
990 and 2631 Hz pk-pk. A designed 3-stage Kaiser filter chain (100 dB stopband, 0.5 Hz passband)
rejected 0–4 dB of the modulation, because there is no spectral gap between "modulation" and
"reference drift" to filter in.

**An external reference cannot fix this** — the wander is transmitter-side. Do not spend the Rb
on it.

### 8 — ATSC payload (PN511 field sync) · the ambiguity rung, bandwidth-hungry

| | |
|---|---|
| **figure** | **28–31σ** on UHF ch22/24, and **coherent with the pilot** (1.6σ and 0.5σ on two channels whose clock errors differ 15-fold) |
| **binding limit** | **SNR/bandwidth at the receiver** — graceful down to 2.0 MHz tapered, one dongle reaching 12.0σ |

Two standing corrections live here. The "bandwidth cliff below 3 MHz" was **retracted** — it was
a brick-wall mask, wrong by 2× in bandwidth. And **a strong pilot says nothing about the
payload**: ch10 has a 22.7 dB pilot and *no detectable 8-VSB payload at all*. The pilot is 6.9% of
total 8VSB power, so in an FFT of bin width `df` a noise-free channel must show the pilot standing
`(0.069/0.931)·(5.38e6/df)` above the payload PSD — predict that gap before believing a channel
is usable.

### 9 — ATSC 3.0 / RF12 WBBM-TV · the lighthouse, undetected, ANTENNA-limited

> ### ⚠ UPDATE 2026-11-10/11 (Survey) — DETECTED, and its bootstrap is confirmed
>
> On a horizontal 1.14 m VHF dipole at FoB0 (BBG1, 2.4 MS/s) RF12 stood **10.4 dB** over the floor with **no 8VSB pilot**,
> and the **A/321 bootstrap** correlated at every frame, **246.445 ms** apart, major version 0 / minor version 0; the
> confirmatory test, registered before its capture, passed on the vertical dipole with a wrong-root control clean
> (`NOTES/vdipole-20261108/RESULT-bootstrap.md`). One-shot arrival scatter 45–67 ns on ~2 MHz of the 4.5 MHz bootstrap.
> The antenna-limited reading below stands as the explanation of the earlier nulls. Still open: the A/322 L1 time field
> (TAI time of each bootstrap), which needs the full channel and the preamble decoder. Paper section 5.9.

| | |
|---|---|
| **binding limit** | **antenna/SNR-limited** — ~~detector-limited, not signal-limited~~ **CORRECTED 2026-09-25** |

> ### ⚠ CORRECTION 2026-09-25 — the binding limit was backwards
>
> This row read **"detector-limited, not signal-limited"**, and it is the wrong way round. The
> arithmetic that settles it: the antenna sits **~35 dB above a terminated load on ambient noise
> alone**, and working back from WTVK's **45 dB pilot** on RF 10 gives a wideband SNR of about
> **−6 dB** — six dB *below* the noise floor. **No detector recovers a signal that is not above the
> floor**, so the limit is aperture, not processing. The bootstrap correlator's ~25–30 dB over
> 500 µs is worth building, but only *after* the signal is above noise; built first it would have
> been a second null with a more expensive explanation.
>
> **Why the error was easy to make, and it is the reusable part:** every *individual* negative here
> is genuinely detector-shaped — a pilot detector on an OFDM signal must return nothing, a CP metric
> scoring the empty channel higher is a Rayleigh statistic, the odd-decimation occupancy metric
> measured the receiver's own skirt. Each one invites "build a better detector". The link-budget
> arithmetic was the only thing that could say they were all downstream of one cause, and it was
> never done. ⚠ **A stack of detector-shaped negatives is not evidence of a detector limit** —
> close the link budget before choosing what to build.
>
> **Consequence, and it is a hardware line item, not a preference:** RF 12 is the ATSC 3.0 / BPS
> lighthouse, so a node that must see BPS **needs a VHF-high directional aimed at the downtown
> antenna farm.** The remedy is aperture. WBBM is full power; with a real antenna it should be
> obvious rather than marginal. Detail and the two retracted occupancy claims:
> [`2026-09-01-tv-survey-method-and-three-receivers.md`](measurements/2026-09-01-tv-survey-method-and-three-receivers.md) §4.

No 8VSB pilot by construction — ATSC 3.0 is OFDM, so a pilot detector *must* return nothing, and
that null is correct rather than informative. Everything else tried came back honest-negative:
wideband power equal across RF10–13 within noise, a cyclic-prefix detector scoring the *empty*
channel as high or higher (Rayleigh statistics), and the antenna-minus-terminated difference
showing only the antenna's own smooth roll-off with no channel-shaped plateau anywhere.

**The control that matters:** RF10 is equally invisible by these tests, and WTVK demonstrably
transmits there. So "no haystack" proves nothing about occupancy. Detecting ATSC 3.0 needs the
**bootstrap** — a known 4.5 MHz synchronisation sequence — which is a different processing chain
and still unbuilt. This is the channel BPS actually rides on.

### 10 — Cellular LTE 700 / 1900 MHz · below broadcast, and structurally awkward

5 ms PSS frame structure weakly seen (+16.4 dB and +11.6 dB against a *local* baseline) on a VHF
dipole four octaves out of band. **Binding limit: SNR-limited**, but it ranks below broadcast for
structural reasons that no antenna changes — no metro coverage guarantee, FDD cells frequently
not GPS-synchronised, and **no bearing from a single antenna**. The first version of this
detector compared against a *global* median and "found" LTE structure in all four bands including
one it simultaneously classed as noise; always use a local baseline.

### 11 — HF WWV · coarse, but independent of GNSS infrastructure

Confirmed on 5 and 15 MHz by its 600 Hz tone (31.5 and 34.4 dB over local noise). **Binding
limit: propagation-limited (skywave ruins the phase).** Its value is not precision: it is a
UTC-traceable reference that **shares no infrastructure with GNSS**, which is what integrity
monitoring against a spoofed anchor needs. Buried at 10 MHz by the lab Rb's leak.

> ⚠ **CORRECTION 2026-11-17 (Survey): no FoB0 record shows WWV received at 10 MHz.** The strong, steady 10 MHz carrier
> that several pages took for WWV was an unmodulated carrier from the laboratory itself
> ([evidence](measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md)); its source is not identified, so "the lab Rb's
> leak" above is one candidate, not a finding. The "WWV 10" row of the
> [2026-09-24 HF survey](measurements/2026-09-24-hf-time-station-survey.md) (57 dB, 1.97 dB of tick structure) is
> unverified as WWV and presumed that carrier. **What stands:** this entry's reception claim, which rests on the 600 Hz
> tone at 5 and 15 MHz and not on 10 MHz; and its argument, which is about the service (a UTC source that shares no
> infrastructure with GNSS) and does not depend on any reception here. Wherever this ledger counts "WWV lost" under a
> comb choice, that is arithmetic on WWV's published frequencies and is unaffected. Rule from here on: a carrier on a
> WWV frequency is called WWV only when its ticks or tones are shown.

### 12 — Disqualified, with reasons

| signal | why |
|---|---|
| **Paging 929–932 MHz** | carriers are real (29–46.8 dB, continuous) but the 2441.9 Hz "symbol clock" was **RETRACTED** as a search artifact; no frame sync recovered |
| **Airband 118–137 MHz** | carrier exists only while someone is talking — **availability-limited** by design. Also: one wideband AM transmission reads as ~13 peaks to a 40 kHz dedup picker |
| **Low VHF ch2–6** | empty; US broadcasters abandoned it. ⚠ 2026-12-16: LMS lists WRME-LD as an ATSC 3.0 host on RF 6 (82–88 MHz) in the Chicago market; whether it reaches FoB0 or FoB1 is unchecked |
| **HD Radio** | test void — 99.94% clipping, autogain failed. ⚠ 2026-12-16: by its standard the frame number is GPS time and each station signals a "time locked to GPS" bit, so it deserves a proper test (`reference/us-metros-frame-stamped-time-sources.md` §5) |

## ⚠ Everything in this ledger is conditioned on detectability

*Added 2026-09-20.* Every row here describes a carrier **we could measure**, and the selection
is by received strength — which correlates with transmitter power and distance. The surviving
population is therefore not a random sample of transmitters, and any statement made *across*
rows inherits that.

This matters most for the claim the ledger leans on hardest:

> **"No two transmitters share a reference"** is established over the *detected* population.
> Six FM stations, ch9/ch10, ch26/ch27, five AM carriers — every pairwise test came back
> independent. But a selection by received strength preferentially removes **low-power and
> co-sited stations**, and those are arguably *where a shared reference is most likely* — one
> operator, one site, one house standard feeding several transmitters. ~~The one candidate shared
> pair anywhere in this record, NOAA 162.425/162.525 at 8.5 ppb, sits among the weaker signals,
> which is a hint in exactly that direction.~~ **That candidate is RETRACTED (see §4): 162.525 is
> two co-channel transmitters, so it was never a transmitter frequency.** The *reasoning* survives
> and is sharpened — sharing needs co-siting or campus scale, because ~130 miles of separation
> admits only GNSS discipline, and GNSS discipline is the one sharing that is useless here.

So the defensible form is **"no two transmitters strong enough to measure here share a
reference"**, and the untested question is whether the stations the selection removes behave
differently. That is a real gap in the common-reference map, not a quibble: differential
transfer would be deployed against whatever transmitters a site can hear, but the *architecture*
question is whether shared references exist at all.

The same conditioning applies to the geometry figures (HDOP is computed over detected sites) and
to the deficit ordering (six channels, all detected). Per-row statements are safe; statements
across rows carry the selection.

## What the ledger says when you stand back

**Three claims survive across every band measured, and they are what a survey talk is actually
for:**

1. **Strength and usability are close to unrelated.** 47 FM channels above threshold, none
   usable. A 22.7 dB pilot with no payload behind it. The weakest NOAA channels give the
   cleanest carriers. The strongest FM station forces the gain down and desensitises the band.

2. **Accuracy and stability are independent axes.** ch26 is 13.2 ppb off nominal and holds
   5.63e−12 at 30 s — free-running with an excellent oscillator. ch9/ch10 are inside 0.1 ppb and
   noisier — disciplined, carrying their loop's noise. *Offset from nominal diagnoses discipline;
   ADEV diagnoses the oscillator.* Inferring "GPS-locked" from stability alone is a mistake this
   project made.

3. **No two transmitters share a reference — anywhere, and the bound is now off.** Six FM
   stations, ch9/ch10, ch26/ch27, five AM carriers, and **ch23/ch24 continuously for 10.7 h**:
   every pairwise test has come back independent. ~~The one exception worth chasing is the NOAA
   162.425/162.525 pair at 8.5 ppb.~~ **RETRACTED 2026-09-25** — 162.525 is two co-channel
   transmitters, so the pair was never a comparison between two transmitter frequencies. This is
   the finding that decides whether common-view differential transfer is available at all, and the
   answer is no **without a standing exception**.

---

# The antenna change — registered 2026-09-15, before any capture

A **directional TV antenna** was fitted on 2026-09-15, replacing the VHF dipole that carried
every X310 row above. Bob has asked for a now-versus-then comparison. **This section is written
before the first capture on the new antenna** and is a prediction, not a summary — the project's
own rule, and the reason the load test was believable.

**Assumption to be filled in:** the antenna's band, gain *G* and front-to-back ratio *F/B* are not
yet recorded. Predictions below are stated in terms of them; the magnitudes firm up once the model
is known.

## What must move

| row | prediction | why |
|---|---|---|
| **VOR 112 MHz** | large improvement, or **nothing at all** | SNR-limited, so it moves with gain — *unless* the antenna is UHF-only, in which case VOR may get **worse**. This row is a thermometer for the antenna's low-VHF response |
| **ch9 pilot, ch9/ch10 differential** | improves toward ch10's figure | the differential is SNR-limited by ch9 specifically |
| **ch26/ch27 differential** | improves toward ch26's figure | same mechanism, ch27 is 8.8 dB down |
| **PN511 σ on ch22/24** | rises roughly with *G* | detection σ is a peak height against a MAD floor — the one quantity that scales cleanly with SNR |
| **RF12 occupancy** | **improves with aperture, and may well appear** | **CORRECTED 2026-09-25**: ~~detector-limited, not SNR-limited~~ — it is **antenna/SNR-limited** (WTVK's 45 dB pilot implies ~−6 dB wideband SNR), so a real VHF-high directional is exactly what should move it. The old form told you to *distrust* a detection on the better antenna; the corrected one expects it |
| **capture-to-capture differential residual (~250 ns)** | **falls by roughly *F/B*, or does not move at all** | this is priority 2, and it is the decisive one — see below |

## What must NOT move — these are the controls

If any of these changes, the antenna is not the only thing that changed, and the comparison is
void until that is explained:

**And every one of them carries a resolution, because a control without one is not a control.**
*Added 2026-09-15, after the radio holder and I reconciled a disagreement that turned out to be
his control's sensitivity floor rather than a conflict: his "even harmonics absent" could not
have detected even harmonics at the level I measured, because they sat 13 dB below his noise.
His rule, and it applies to this table one level up:* **"it did not move" means nothing until you
state what movement you could have resolved.**

| quantity | value it must keep | what I can actually resolve |
|---|---|---|
| ch9, ch10 offsets vs GPS | −0.086 ppb, −0.047 ppb | **~±1 Hz** — measured 2026-09-15, both returned to ±1 Hz after removing a known scale term |
| ch7 offset | +634 ppb | ~±4 Hz (≈7 ppb at VHF) |
| ch26 steady offset | −5.30 ppb | **~±4 Hz** — ch19/22/26/27 all reproduced their 2026-09-01 offsets within 4 Hz |
| FM 90.1 vs 90.9 pilot difference | +3.49 ppm | **0.006 ppm** — demonstrated across the last antenna swap, i.e. 0.17% of the value |
| "no two transmitters share a reference" | no pair near zero | a shared reference would show as a pair inside ~0.01 ppm; the closest measured pair is **2.076 ppm** |

That FM pair is the strongest control available: it has already survived a 47 dB antenna change
unmoved, so it is a known-good invariant rather than a hopeful one — *and* its resolution is
known, which is what makes the two claims separable.

## The decisive test, stated so it can fail

Timing is multipath-limited at ~19 ns *within* a capture and ~250 ns *capture-to-capture*, with
**flat TDEV — so averaging does not help.** (⚠ *WITHDRAWN 2026-11-24: the table behind this cannot be shown to be a standard TDEV, and its own lag-1 figure points to a near-white series that would average down; see the caution on `measurements/2026-09-13-pn511-two-transmitter-differential.md`*) A directional antenna should collapse the
capture-to-capture residual by roughly its front-to-back ratio while leaving the within-capture
SNR-limited scatter alone.

**If the 250 ns does not move, it is the transmitters**, and broadcast-differential timing carries
a hard correction-latency budget that belongs in the BBG design rather than in a list of things
to fix. That is a real result either way, which is why it is worth registering before looking.

**The floor on that test, stated in advance:** the within-capture scatter is ~19 ns and is
SNR-limited rather than multipath-limited, so it does not fall with directivity. A collapse of
the 250 ns can therefore be resolved down to about 19 ns — **a factor of ~13, no further.** If
the residual lands at the within-capture floor, the honest statement is "reduced to the limit of
this measurement", not "eliminated"; and a front-to-back ratio implying more than ~13× cannot be
confirmed by this test at all.

Willis and Hancock fall within a single beamwidth from here, so one directional antenna covers
both sites — the differential does not have to be sacrificed to point at one.

## How to run it so the comparison survives contact

Six traps, every one of them already paid for in this record:

1. **Re-optimise gain per antenna, and prove no clipping.** 49.6 dB was clean on the whip and gave
   **51.8% ADC clipping** on the dipole. A level comparison across antennas at a fixed gain
   setting is not a comparison. Record the clipping fraction alongside every number.
2. **Never compare antennas on a single FM channel-power reading.** Integrated FM channel power
   carries ~3 dB sd and ~10 dB span from programme material alone. Use the 19 kHz pilot, or ≥20
   repeats and compare distributions.
3. **Channel count is not a cross-antenna metric.** The noise floor is estimated as the 10th
   percentile of band PSD, which *rises* when the band is more occupied — the better antenna
   scored *fewer* channels above threshold last time.
4. **Interleave, do not sweep.** The lesson that cost a reference comparison: *a hardware swap
   does not look like a swept condition*, so the rule gets forgotten exactly when it applies. If
   the dipole can be re-fitted, run dipole → directional → dipole. If it cannot, at minimum
   bracket the directional run with the invariants above.
5. **Measure each pilot's offset first and pass it as a residual mix.** A 0.1 s block has only
   ~±5 Hz of bandwidth, so a pilot a few Hz off nominal is filtered out and the tracker follows
   noise — smoothly and believably. This has bitten twice.
6. **Peak height is trustworthy; peak position is not.** Expect σ to improve honestly; treat any
   timing improvement as suspect until it survives a rejecting line fit, a tight re-search,
   zero-padded interpolation, and a MAD scatter quoted beside the RMS.
7. **Set `clock_source` explicitly, and check it in the output.** Measured 2026-09-15: the X310
   on the current host was running on its **internal TCXO**, putting **+1.35 ppm** on every
   absolute frequency, and *no capture script on that host requests the external reference*.
   `ref_locked` reads `true` either way, so it is not a test. The dipole-era rows in this ledger
   were taken with the external reference in place on the previous host — so an A/B that does not
   set it is comparing an antenna change against a reference change.
8. **Run `tools/combcheck.py` over any log before quoting an absolute number from it.** The
   instrument's epoch is only trustworthy within a run where `comb−pps` holds its level, and that
   quantity is structurally pinned at zero — so every departure self-classifies (an integer
   multiple of 15625 ns is a cell slip, a fraction means the grid moved, a slope means the
   divisor was violated). It caught 31 cell slips and a fractional grid step in a four-hour run
   **whose every signal indicator read healthy.** An antenna comparison is exactly the situation
   where a run gets quoted for its levels and its epoch is never questioned.

## What the old-antenna baseline actually is

For the comparison to be a comparison, here is which antenna carried which row. This is the part
most likely to be wrong from memory, so it is written down:

| antenna | rows it carries |
|---|---|
| 6" whip | the first FM survey only (superseded) |
| folded-T FM dipole | FM pilot phase, multi-station FM, the 8 h overnight band survey |
| rabbit ears, 46.11 cm/leg (cut 162.55 MHz) | NOAA weather radio, the RSPduo VHF TV pilots |
| 39.4 / 46 cm dipole | AM and HF on the RSPduo |
| **VHF dipole (cut ~190 MHz)** | **all X310 ATSC work — ch7/9/10, ch26/27, the 6 h holdover, VOR, cellular, RF12 — and AM by direct sampling** |
| **directional TV antenna** (Mornixol, "70-mile", specs unpublished) | **from 2026-09-15** — first light measured: 8 pilots dual-LO confirmed, 26.3–54.4 dB. See [the sanity check](measurements/2026-09-15-directional-antenna-sanity-check.md) |

The bolded row is the one the A/B is against. Note what it means for the non-TV rows: VOR,
cellular and AM were all measured on an antenna cut for 190 MHz, which is *why* they are
SNR-limited, and the new antenna will not necessarily help them — it may hurt.

### ⚠ The table above is indexed by RESULT ROW, and that is the wrong shape

*Added 2026-09-23, after it failed the first question actually asked of it.* A peer asked which
antenna **BBG2** had on **2026-09-11**. The table cannot answer, because it maps *results* to
antennas rather than *dates* to chain state — its only HF entry is "on the RSPduo", which says
nothing about a dongle, and the source document
(`measurements/2026-09-11-wwv-external-truth-and-comb-choice.md`) records receiver, mode and
frequency but **no antenna, no pad and no splitter state**.

**A table you cannot query by "what was true on day X" cannot support a before/after comparison**,
which is the only reason to keep it. So, the chain chronology, with sources, and with the gaps
left visibly open rather than reconstructed:

| date | change | source | confidence |
|---|---|---|---|
| ≤ 2026-09-14 | Wilkinson divider feeds RSPduo **and** BBG0 | `injector-rf-topology` | measured |
| **2026-09-15** | **directional TV antenna (Mornixol) replaces the VHF dipole**, aimed Willis/Hancock | `2026-09-15-directional-antenna-sanity-check.md` | measured |
| 2026-09-15 | X310 found running on **internal TCXO, +1.35 ppm**, switched to external mid-session | same | measured |
| ~~~2026-09-18~~ | ~~comb pad 13 dB → 7 dB~~ **RETRACTED 2026-09-24** | abstract revision `f3a5c29` | ~~derived~~ **refuted** |
| 2026-09-21 | comb pad **13 dB** | Bob, in session | measured |
| **2026-09-24** | comb pad 13 dB → 33 dB, **then back to 13 within the hour** — transient, do not plan around it | change notices, Caleb | measured |
| 2026-09-24 | PPS pad **3 dB** — the PPS arrives **10 dB STRONGER than the comb**, opposite to what our diagrams suggest | change notice, Caleb | measured |
| **2026-09-22** | **Wilkinson removed — ONE feed, moved by hand**; bench consolidated on MadHat | change notice, Bob | measured |
| 2026-09-22 → 23 | receivers on USB change repeatedly: BBG0+BBG1 → BBG0 only → BBG2 only | measured each time | measured |

**The 7 dB row was the chronology failing in its own way, 2026-09-24.** Caleb reports the pad
was **13 dB, not 7**, and that its start date is unknown. I derived the 7 from a number written
in an abstract revision — i.e. from *prose about* the chain rather than from the chain. That is
the same class of error the table was built to prevent, committed while building it: a source
column that says `abstract revision f3a5c29` looks like provenance, but a document is only as
good as whatever *it* was reading, and nothing recorded that. **A chronology row needs a source
that touched the hardware.** Rows whose source is another document should be marked derived and
treated as a lead, which this one was — and it was still wrong for three days.

**And a RESTORED pad is not the same pad (Caleb, 2026-09-24).** After Bob removed the 13 dB pad,
fitted 23, fitted 33 and refitted 13, the even/odd split at the *same tune and same declared pad*
moved **+1.3 dB at n=63 and +2.5 dB at n=107**, against within-session repeatability of
0.05–0.30 dB. So a chronology row that returns to a previous value does **not** return to the
previous measurement: connector torque, a different physical part, contact resistance — the
handling event itself is material. **Record pad HANDLING, not just pad VALUE**, and treat a
before/after spanning one as uncontrolled even when the value is unchanged.

**Caleb's corollary, and it is the sharper half: for the injector, even a hardware-touching
source is a DECLARED value, because a pad has no readback.** Someone who sets a pad and writes
it down is reporting an intent, not a measurement. **What is verifiable is the DELTA** — the odd
harmonic family is linear in comb level, so it must fall 1 dB per dB of added pad, and a claimed
pad change that does not move it by that much did not happen. A chronology row for a pad should
carry the odd-family level it was checked against, which would have caught the 7-vs-13 error the
first time anything was measured through it.

**What is NOT recorded, and should not be guessed:** the antenna on any **dongle** before
2026-09-15, including BBG2 on 09-11. The directional arrived after that date, so it was *not*
the Mornixol; beyond that the record does not narrow it. Any A/B spanning 09-11 inherits this
as an uncontrolled variable and must say so.

**The general rule this cost us:** a conditions block that names the receiver and the signal but
not the *chain* is not a conditions block. Antenna, pad and splitter state belong in every one,
because they are exactly what a later comparison turns on.

## Comb/channel-grid collisions — which carriers the comb can and cannot audit

Added 2026-09-20, from a Survey/Caleb exchange. The comb is GNSS-disciplined, so its lines are
**known truth** and can audit an estimator in the same capture as the carrier. That only works
where a comb line does not land *on* the carrier being measured. Which carriers collide is pure
arithmetic on the channel grid, and it is decidable in advance.

**ATSC pilots are structurally immune to a 32 kHz comb — no channel can ever collide.**
Every US TV channel's lower edge is a multiple of 2 MHz (54, 174, 470 MHz, all in 6 MHz steps),
and 2 MHz = **62.5** comb spacings, so an edge always sits at fractional position **0 or 0.5** of
a comb interval. The pilot is the edge + 309,440.559 Hz = **9.670017** spacings, fractional part
**0.670017**. Adding 0 or 0.5 to 0.670017 cannot reach an integer, so the pilot is never on a
line. Across all VHF-high and UHF channels the pilot sits at exactly one of two distances from
the nearest comb line: **5440.6 Hz or 10559.4 Hz**. Both are ~10³ times any search window we use.

*This retroactively clears every ATSC result in this ledger of comb-collision risk* — the ch26/ch22
desense check and the whole UHF pilot survey included (ch22 and ch26 both sit 5440.6 Hz off).
It is a structural argument, not a measurement, so it does not need a run to confirm.

> ⚠ **AMENDED 2026-09-24 — the margin is 983.5 Hz, not 5440.6, because the comb is not only its
> lines.** The 2026-09-24 VOR toggle showed the comb contaminating channels **up to 16 kHz from
> the nearest line**, and the contaminating features are the **SYSTIM PM sidebands at
> ±k·4457.1 Hz**. Five channels were measured whose comb-ON peak landed on a sideband to within
> 30 Hz — k = +1, +1, +2, +3 — which a broadband pedestal cannot do, because a pedestal lifts the
> whole window rather than putting the argmax on a specific line.
>
> Applied to the pilot: 5440.6 − 4457.1 = **983.5 Hz** to the first-order sideband, and
> 10559.4 − 8914.2 = **1645.2 Hz** to the second. **The immunity survives** — every ATSC pilot
> search here uses a window far narrower than 983 Hz — but the claim "~10³ times any search
> window" was computed against the lines alone and the true clearance is **5.5× smaller**.
>
> **The general correction, which matters more than the ATSC case:** a collision table computed
> from grid arithmetic alone **understates the comb's reach**. Every entry below enumerates exact
> coincidences with comb *lines*; the sidebands extend contamination to a neighbourhood of
> roughly ±(k·4457) Hz around each of them, and the order k that lands inside a given search
> window depends on the window. Treat the tables as a lower bound on what is spoiled.

**AM and NOAA are not immune, and the collisions are enumerable:**

| comb | AM carriers lost (kHz) | NOAA channels lost |
|---|---|---|
| **32 kHz** (current, per `comb-frequency-choice`) | 7 — 640, 800, 960, 1120, 1280, 1440, 1600 | 1 — **162.400** |
| ~~64 kHz~~ | ~~4 — 640, 960, 1280, 1600~~ | ~~0~~ |

⚠ **The 64 kHz row is struck 2026-09-20: that frequency is not achievable on a PEROUT.** Its
period is 15625 ns, which is odd, so the half-period is 7812.5 ns; the part programs 7812 and
emits **64004.096 Hz (+64.00 ppm)** — the invisible scale error already recorded in
`comb-frequency-choice`. The achievable set is `f = 2^c·5^d` with **c ≤ 8** (the period must
divide one second *and* the half-period must be an integer ns), which between 5 and 300 kHz is
only: 5, 6.25, 6.4, 8, 10, 12.5, 15.625, 16, 20, 25, 31.25, 32, 40, 50, 62.5, 78.125, 80, 100,
125, 156.25, 160, 200, 250 kHz. **156.25 kHz is achievable and must be blacklisted** — it is
exactly the gigabit PHY raster (10 MHz/64) identified as this bench's interference source.

**Evaluated over the real achievable set** (all hits are *exact* coincidences, so the numbers do
not depend on a search-window choice):

| comb | AM lost | NOAA lost | FM lost | WWV lost | worst ATSC pilot |
|---|---|---|---|---|---|
| 6.4 / **32** / 160 kHz | 7 | 162.400 | 0 | 20 MHz | 5441 Hz |
| 15.625 / 31.25 / 62.5 / 125 kHz | 4 | 162.500 | 20 | all six | 3059 Hz |
| 78.125 kHz | **1** | 162.500 | 4 | all six | 3059 Hz |
| 80 kHz | 15 | 162.400 | 0 | 10, 20 MHz | 10559 Hz |

⚠ **CORRECTED 2026-09-20 (same day): most of the rows above are not available.** The table is
right about *collisions* and wrong about what can be *chosen* — see the constraint chain in the
next section. Every frequency in the 5-rich row (15.625 / 31.25 / 62.5 / 125 kHz) and 78.125 kHz
has `c ≤ 6`, which puts a PEROUT tick null at `adj = 0` and makes the phase artefact **worse as
the oscillator improves**. They are excluded on that ground regardless of their collision count.
Of everything below, only **6.4, 16, 32, 80, 160 kHz** survive, and only 32 kHz survives all five
constraints. *The same failure shape this ledger keeps recording: a table correct on the axis it
computed, presenting a menu that does not exist.*

Two facts fall out. **The trade is by prime family, not by band:** 2-rich frequencies (`2^8·5^d`)
keep FM and WWV and spend AM; 5-rich ones (multiples of 15625) spend FM and *all* of WWV to save
AM. AM and NOAA losses move together, so a per-band comb frequency buys far less than it appears
to. **And no achievable frequency clears all of NOAA:** 162.400 MHz = 2^8·5^5·7·29 divides by any
`f` with c ≤ 8, d ≤ 5, and escaping it (d ≥ 6) lands on 162.500 instead. One NOAA channel is
always lost — only *which* is a choice.

Note also that ATSC's immunity is a property of the **pair**, not of ATSC alone: the worst-case
pilot-to-line distance ranges from 559 Hz (a 5 or 10 kHz comb) to 90 kHz (200 kHz). It must be
recomputed for any new comb frequency, not assumed.

Consequence for the **NOAA shared-reference test** as scoped: the candidate pair 162.425 /
162.525 is clear (7.0 and 3.0 kHz from the nearest line), so the comb can be armed during that
run purely as an **estimator audit** without touching either arm. **162.400 must be excluded, or
measured comb-off.**

The general rule this came from (Caleb's): *a differential between two channels cancels a constant
offset by construction, so a differential can never audit its own estimator.* Keep at least one
observable with external truth in any campaign, or estimator bias is structurally undetectable —
the comb is unnecessary for the NOAA measurement and necessary for its audit.

## Why the comb is 32 kHz — the full constraint chain

Closed 2026-09-20, jointly with Caleb (who owns the null half and `comb-frequency-choice`; this
is the ledger half). **This supersedes the collision-only reasoning above as the basis for the
choice.** Five constraints, applied in order, reduce every candidate to one:

| # | constraint | rule | eliminates | kind |
|---|---|---|---|---|
| 1 | **period divides one second** | `1e9 mod per_ns = 0` | everything off the `2^a·5^b` lattice | arithmetic |
| 2 | **half-period an integer ns** | `c ≤ 8` | 12.8, 64 kHz (+12.80, +64.00 ppm, *invisible*) | arithmetic |
| 3 | **no tick null at `adj = 0`** | `c ≥ 7` | 5, 6.25, 8, 10, 12.5, 15.625, 20, 25, 31.25, 40, 50, 62.5, 78.125, 100, 125, 156.25, 200, 250 kHz | arithmetic |
| 4 | **c = 8 dominates c = 7** | — | 16, 80 kHz | arithmetic |
| 5 | **null must be far from the crystal**, and **ambiguity must exceed the fringe hop** | — | 6.4 kHz, 160 kHz | **measured** |

**Constraints 1–3 give `c ∈ {7, 8}`** — realisability bounds `c` from above, null-safety from
below. Since `per_ns = 2^(9−c)·5^(9−d)` and every power of five is odd, `per_ns mod 8` depends
**only on `c`**: `c ≤ 6` → divisible by 8 → null at `adj = 0`; `c = 7` → `r = 4`; `c = 8` → `r = 2`.
That cuts 23 realisable frequencies to five: **6.4, 16, 32, 80, 160 kHz**.

**Constraint 4** is a clean dominance, not a trade:

| | AM lost | WWV lost |
|---|---|---|
| c = 7 (16, 80 kHz) | **15** | **10 and 20 MHz** |
| c = 8 (6.4, 32, 160 kHz) | **7** | 20 MHz only |

(20 MHz = 2^8·5^7 divides by every `f` with `c ≤ 8`, so it is unavoidable either way.) No axis
favours `c = 7`.

**Constraint 5** decides among the three c = 8 candidates, and is the only empirical one:

| | null margin | ambiguity | fringe hop as % of a cell | ATSC clearance | reach/line |
|---|---|---|---|---|---|
| 6.4 kHz | **12.8 ppm** ⚠ | 156.25 µs | 2.2% | 959 Hz | −7.0 dB |
| **32 kHz** | 64 ppm | 31.25 µs | **11.0%** | 5441 Hz | — |
| 160 kHz | **320 ppm** | 6.25 µs | **54.9%** ⚠ | **10559 Hz** | **+7.0 dB** |

6.4 kHz puts its null at 12.8 ppm and our crystals sit at 28.6–28.8 ppm — a part that drifts onto
it, not a margin. 160 kHz wins on *every* theoretical axis, and is excluded because the measured
fringe-argmax hop of **3.43 µs** (`rtlsdr-comb-fringe`) is **55% of its ambiguity cell**; past half
a cell an integer error is unrecoverable. Note the σ figure (10.8σ against a 581 ns PPS) said
160 kHz was safe — *the σ was the wrong statistic, because the failure mode is a deterministic hop,
not noise.*

> ### ⚠ Constraint 5 is RECEIVER-SPECIFIC. The other four are not.
> Caleb's scope limit, and it is load-bearing. Constraints 1–4 are arithmetic and hold for any
> receiver forever. **The fringe hop was measured on an RTL-SDR**, and `rtlsdr-comb-fringe` ties it
> to that class — *"with no hardware timestamps there is no epoch at all."* The X310 has hardware
> timestamps and may not show it.
>
> **So the honest statement is: 160 kHz is excluded _for the cheap-dongle class_.** That binds for
> BBG, whose whole point is cheap nodes, so the conclusion stands. But a design built on a
> timestamping receiver must **re-derive** constraint 5 rather than inherit it — and might then
> prefer 160 kHz for its 5× null margin and +7 dB per line. Those are real advantages being given
> up for a receiver-specific reason, and that should be visible rather than buried in "160 kHz is
> out."

**What this changes about the stated reason.** `comb-frequency-choice` justified 32 kHz on the WWV
argument. That argument is sound but is **neither the only nor the binding constraint** — the
binding ones are null-safety (3) and a measured fringe hop (5). Anything citing WWV as *the* reason
is citing the weakest link in the chain.

## ⚠ THE RANKING CRITERION HAS CHANGED: an arm must beat ~10 ns RMS

2026-09-21. The multi-arm KF now sets a **spec** on this survey rather than consuming whatever
it is given (`docs/design/kf-holdover-arm-requirements.md`, the lead). This ledger has ranked
carriers by what *binds* them; that stays, but there is now a **pass/fail line** across it.

> **An arm must beat ~10 ns RMS to carry a 300 s holdover inside the gen-1 10 ns budget at p90.**
> A 10 ns arm gives 9.5 ns p90 — exactly on the line.

> ⚠ *Amended 2026-09-28: the v1.0 charter sets the gen-1 target at **20 ns RMS to UTC via GPS**, not 10 ns (`docs/charter/project.md`; rationale in `docs/design/accuracy-budget-shape.md`). The line above and every 10 ns figure in this section were derived at 10 ns and are kept as derived; at a 20 ns budget the pass/fail line moves to roughly an arm at ~20 ns RMS, pending the lead re-running the KF at 20 ns. The ranking by what BINDS each carrier is unaffected; which carriers clear the line is not, and AM in particular may clear it — see the √N paragraph, whose arithmetic scales with the budget.*

**Quantity does not substitute for quality.** Eight arms beat one by 2.4×, against an ideal
√8 = 2.83. Five arms at 50 ns match one arm at 10 ns *at the median* but sit at 18.6 ns at p90,
so against a **bound** rather than an average, more arms do not rescue a bad one.

### How the ledger sorts against it

| carrier | figure | verdict |
|---|---|---|
| **ATSC pilot, single channel** | **1–2.4 ns** | **passes with margin** |
| ATSC pilot differential (ch26/ch27) | 0.116 ns @ 0.1 s | passes |
| PN511 two-transmitter differential | ~250 ns (multipath) | **fails, by 25×** |
| AM transmitter differential | ~60 ns | **fails, by 6×** |
| FM 19 kHz pilot differential | 13 ns @ 1 s, 157 ns @ 100 s | fails at the τ that matters |

**And √N cannot rescue AM.** At the measured ρ below, reaching a 10 ns arm from 60 ns needs
**N ≈ 40** stations. The AM census found 2 real carriers of 38 detections.

> ⚠ **DENOMINATOR UNDER REVISION, 2026-09-21 — do not quote "2" as settled.** It is now known to
> be comb-contaminated in a *demonstrated* way rather than a suspected one. Four census channels
> (880 / 1200 / 1360 / 1680 kHz) shared `|offset| = 739.97 Hz` with sd 70.78–70.80, which four
> transmitters cannot do, and all four sit at `f mod 32000 = 16000` — exactly **mid-grid**, the
> position furthest from a comb line and most exposed to it. Re-measured **with the comb
> disarmed**, those four read **+30.581, −26.381, +1.006, +4.075**: the shared value has no
> successor, and *a coincidence cannot be deleted by a change of window, antenna or receiver.*
>
> **Three of the four flipped to REAL; 1360 did not.** So removing the comb does not shift
> everything — it reveals whether a carrier was underneath. And 720 kHz is *also* mid-grid and
> was REAL in the census, which completes the mechanism: **mid-grid is exposure, not doom**, and
> a strong carrier wins anyway.
>
> **The replacement number is NOT established and will not be tonight.** A pre-sunset snapshot
> showed 55 slots at sd < 0.1 Hz, but that comparison differs from the census in **four arms at
> once**: comb presence, window length (22 blocks against 100 — sd of integrated noise roughly
> *doubles* over that range), antenna (the census used a directional TV antenna, *λ/300 at 1 MHz*,
> so every level was a floor) and receiver (BasicRX against RTL-SDR direct sampling).
> **If the denominator turns out to be tens rather than 2, AM's problem was never the station
> count, and this row needs rewriting rather than confirming.**
>
> ---
>
> **UPDATE, 2026-09-21 later the same evening — the 55 was the window-length arm, and the
> denominator is converging on the census, not away from it.** Re-run on **216 clean blocks**
> instead of 22, same night, same comb-free receiver and antenna, same sd < 0.1 Hz bar:
>
> | sd bar | slots | median SNR |
> |---|---|---|
> | **< 0.1 Hz** | **7** | **44.4 dB** |
> | 0.1 – 5 Hz | 2 | 34.9 |
> | 5 – 50 Hz | 22 | 24.1 |
> | ≥ 50 Hz | 87 | 21.7 |
>
> **7, not 55** — so three of the four confounding arms are now closed in the direction the
> census predicted, and 7 at n=216 against 2 at n=560 is a *window-length* gap, not a physical
> one. **N ≈ 40 against a census of 2 is not refuted.** This row stands.
>
> **And the mechanism is now independent of the comb.** In that same comb-*disarmed* run,
> `corr(SNR, log10 sd) = −0.724`, and **0 of the 7 stable slots sit below 20 dB SNR**. Stability
> and occupancy are one population: a slot is stable because a transmitter is holding it, and
> where no transmitter is, the search window is empty and its argmax wanders. That is the same
> conclusion reached independently from the comb side — a peak search over a window containing a
> real carrier returns *the carrier*, so the census's shared-offset families can only ever have
> come from **empty** channels (see `docs/measurements/` for the positive-control record). Two
> routes, one with the comb and one without, agreeing.
>
> **And a third route, from the sensitivity to a known injection.** Three blocks of that run
> were contaminated by deliberate SDP toggles. Recomputed both ways the whole-run answer is
> **identical** — 239 blocks excluded and 242 included both give 7 / 8 / 9 at sd < 0.1 / 1 / 5 Hz
> — yet in a *sliding* n=100 analysis the same three blocks moved the count from **39 to 8**.
> Both are true, and the reason is the same split: **contamination's lever depends on where the
> population sits relative to the bar.** At n=239 only the most robust slots pass and a 44 dB
> carrier does not care about comb lines 32 kHz away; at n=100 most passing slots are marginal,
> and marginal slots are exactly what three bad blocks push across. The contaminated blocks
> perturbed the **artefact** population and left the **carrier** population untouched.
>
> **Still open, and deliberately not resolved here:** that run is not finished and its
> post-sunset half is still ahead, so 7 is provisional and skywave may move it. *Confidence:
> measured for the table and for the both-ways check, derived for the reconciliation with the
> census.*

Pending that, it stays what `datacenter-timing-case` says it is, a cold-start rung.

### Measured arm-to-arm correlation, because the KF assumes independence

`var(A−B) = var(A)+var(B) − 2ρ·σ_A·σ_B`, applied to pairs where this ledger records both arms
and their differential:

| pair | τ (s) | ρ |
|---|---|---|
| ch9/ch10 VHF | 0.1 / 1 / 10 | +0.123 / +0.141 / +0.140 |
| ch26/ch27 UHF | 0.1 / 1 | +0.049 / −0.220 |

**Median ρ = +0.123.** Two ATSC arms through one antenna are only weakly correlated, which
*supports* the independence assumption.

**SETTLED at 400 seeds** (the lead, `478780a` §3a), RMS phase error at 300 s with 10 ns arms:

| N | independent | ρ = 0.14 | ρ = 0.30 | `√(N/(1+(N−1)ρ))` @ 0.14 |
|---|---|---|---|---|
| 2 | 1.30× | 1.24× | 1.19× | 1.32× |
| 3 | 1.61× | 1.45× | 1.33× | 1.53× |
| 5 | 1.84× | 1.56× | 1.35× | 1.79× |
| **8** | **2.38×** | **1.80×** | 1.48× | 2.01× |

**Correlation costs 24% of the multi-arm benefit at N = 8** (2.38 → 1.80). Standard errors
0.10–0.24 ns, so converged.

*Two framings that sound opposite and are both true, because the baselines differ.* Against the
**filter's own independent case** (2.38×) the analytic 29% over-states the cost — the real cost
is 24%. Against **ideal √N** (2.83×) the analytic 2.01× over-states the achievable benefit — the
filter reaches 1.80×. The filter simply never achieves √N: it is at **84% of ideal** even with
independent arms, because it is also estimating a clock model across the outage.

**The cleanest fact is neither headline: the filter runs at 82–97% of the analytic bound across
every N and both correlations**, and the efficiency *rises* with ρ — when arms are correlated
there is less to gain and so less to lose. So `√(N/(1+(N−1)ρ))` is a sound planning tool for this
survey, within ~10–20%, and **it bounds the benefit from above** as an averaging argument must.

**Correlated BIAS costs nothing; correlated NOISE is what hurts.** Confirmed in simulation, identical
to the digit across both runs: while EXTINT is up, each arm's bias is observed individually as
`z_i − phase`, so a shared component in the true biases never enters. That means ρ above — a
*noise* correlation — is the quantity that matters, and it is the one measured here.

⚠ **The unmeasured danger is neither of those: correlated bias DRIFT.** All arms' biases
wandering together during an outage is indistinguishable from a clock phase error, which is the
degeneracy the filter depends on not happening. That is a correlated `Q_BIAS`, and single-arm
`Q_BIAS` is itself still unmeasured — so its correlation is doubly unmeasured. Not worth a
capture until the single-arm number exists.

⚠ **Multipath is NOT common-mode, and the intuition that it is should be resisted.** If it
were, it would cancel in a two-transmitter differential. It does not: the PN511 differential
retains **273.8 ns rms about a quadratic**, which is the multipath. Each transmitter has its own
path, so multipath **adds** — which is also why every differential above is worse than its
better arm alone.

⚠ **These ρ bound the NON-co-sited case.** ch9/ch10 are low-power stations and may not share a
tower. Two co-sited full-power arms could be worse and **have never been measured** — it needs
two co-sited pilots in one capture window, which the RSPduo's 8 MHz could have done and which
no receiver now on the bench can.

⚠ **The KF assumes an arm continuously available at 1 Hz through the whole outage.** No real
broadcast arm is. The ch22 overnight run reached 100.00% field-sync availability over 8 h, which
is the best evidence we have that the assumption is not absurd for ATSC — and it is a single
channel, single night, single antenna.

## Can the comb frequency be chosen per job?

Asked by Bob 2026-09-20. **Yes in principle, because the comb never leaves the node** — it is
injected into the local receiver's own antenna path and is never transmitted or shared, so unlike
the carrier it carries *no interoperability constraint*. Different nodes may use different comb
frequencies, and one node may change between jobs.

**Switching is cheap in the thing you would most fear.** Every achievable period divides one
second, so the comb epoch is re-pinned at zero after a change — there is no arbitrary phase to
re-acquire. And comb processing gain is spent by ~0.9 s, so time-multiplexing at multi-second
cadence costs almost no coherent gain.

**The cost is that each comb frequency is a distinct instrument state**, needing its own
calibration: envelope, UHF reach (`f_comb/f_RF` buys reach and spends ambiguity), desense, and
the LO placement that avoids the half-spacing fit degeneracy all change with it. The ambiguity
the pulse must resolve is `1/f`: 31.25 µs at 32 kHz is 54σ against a dongle's 581 ns PPS, but
4 µs at 250 kHz is only 6.9σ — so the top of the achievable range is not available on a cheap
node at all.

**Therefore: a validated table of allowed frequencies with per-frequency calibration, not free
choice** — plus an assertion before arming (`per_ns % 2 == 0 and 1e9 % per_ns == 0`) that makes
the +64 ppm trap unreachable. That guard matters far more once the frequency is a variable than
it did when it was a constant. A frequency change *inside* a measurement series is a hardware
swap and obeys the interleave rule, not the sweep.
