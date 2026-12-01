# Decisions only Bob can make — the live list

**Created 2026-09-26 by Caleb, because this list had been living in `SendMessage` traffic.**
Asked where the "six-item CLAUDE.md pass" was tracked, the honest answer was: nowhere. It
existed only in messages between agents, which is precisely the failure I had flagged hours
earlier about a standing test held in one agent's working memory — *a coupling that lives in a
transcript does not survive the session*. Written down here so it survives, and so Bob reads a
list that matches what is actually pending.

**Maintenance rule:** when an item is resolved, mark it here **in the same action**. A pending
list that no longer describes what is pending is worse than no list, because it is consulted.

## Open — needs Bob

| # | decision | why it is his | cost of waiting |
|---|---|---|---|
| 1 | **Un-track `CLAUDE.md`** and **split the recognition table** | structural change to the shared instruction file; he reserved it | none — nothing is blocked |
| 2 | **Write `docs/charter/project.md`** and the agent mandates | the charter is his document by definition | the hive has no written mandate; identity currently resolves from worktree + remit only |
| 3 | **PTTI abstract: restore the external-truth sentence** (+15 ppb / 260×, ~45 words) | editorial call on his abstract | **deadline ~2026-10-02** |
| 4 | **PTTI abstract: add the 22-bit tune-truncation step** (~90 words) | same | same deadline |
| 5 | **History rewrite for the DPA locating distance?** ⚠ **RESOLVED 2026-10-29 (Bob): one history rewrite in the Nov 23–24 window removes it, with the other history items** (`pre-public-checklist.md` item 16) | it is a distance to a named navaid, i.e. about *his residence* | the phrase is gone from the tree (`ae6c14b`) but remains in every earlier commit, and a private→public flip exposes all history |
| 6 | **Authority: may the lead correct FACTUAL errors in `CLAUDE.md` unilaterally?** | it is his file and his boundary | **RESOLVED 2026-09-26 (Bob, via the lead's AskUserQuestion): (a) — the lead MAY correct FACTUAL errors in `CLAUDE.md` unilaterally; STRUCTURAL changes (the untrack, the recognition-table split, reorg) stay Bob's.** Recorded as rule 8 in `docs/design/agent-coordination.md` (`b51274f`); Caleb accepted it in the thread. Exercises under the ruling since: the `direct=2`-for-all-RTL-SDRs row (`522473b`, then corrected again to per-board on 09-27 at Bob's instruction), RULE 1 step 3 + the do-NOT-bounce-the-NIC line (pin dump is driver state), row 260's f_m corrections, row 299's evidence. An earlier version of this row read as still pending after the ruling — a pending list that no longer describes what is pending — fixed by the lead 2026-09-27 |
| 8 | **Should `tm2servo.py` ENABLE UBX-TIM-TM2 itself, or refuse to start without it?** | it mutates a shipping receiver's configuration, and whether a servo may write to its own reference is his call | **FoB1 deploys 2026-09-27.** `tm2servo` is the planned PHC discipline there and it only READS TM2; on a receiver with TM2 off it waits forever on an error signal nobody turned on, and that reads as "not converged yet". NewHat's F9T happens to have it enabled already (`CFG-MSGOUT-UBX_TIM_TM2_USB = 1`), so the deployment is not blocked — but the next receiver is a coin flip. `ubx.py tm2on` now exists as the manual path; the refuse-to-start option costs nothing and writes nothing |
| 9 | **Record the CARD, not just the host, in every state doc** — and does the lead amend `CLAUDE.md` for it? | it is a change to the shared instruction file, i.e. #6 again | NewHat's i210 turned out to be a different card from the one the record names (`001b21f04ae4`, not `001b21efd8bf` — which is in MadHat now). Two measurements filed under two HOST names were **one card**, and the tick document's "identical silicon" phrase is therefore weaker than the truth. Nothing in the record could have caught it, because nothing recorded the card. The fix is one line beside the pin state RULE 1 already demands: `cat /sys/class/ptp/ptp0/clock_name` |
| 7 | **Disposition table — the irreversible tier** | destructive/config actions on the shared store | the reversible un-indexing is done; this tier is untouched |
| 10 | **Rev A build decisions D1–D8 and I1** (Hardy, asked 2026-11-03): target order date, ~~fab and assembler~~ (D2 RESOLVED 11-14: JLCPCB), ~~who routes the HAT's PCIe/Ethernet~~ (D3 RESOLVED 11-14: Hardy routes, with three checks), full HAT vs "rev A-lite", GNSS module count, PoE count, the LF ADC part, 89 vs 85 mm; ~~I1 = u.FL with clips vs MMCX~~ (I1 RESOLVED 11-14: u.FL). D9 (4 GB RAM) RESOLVED 11-07 | cost, schedule, and his own layout time | schematic work (build plan step 3) waits on D3/D4 at least. `docs/design/rev-a-five-board-build-plan.md`, `rev-a-interface-v1.md` |
| 11 | **H-PWR-8, switchable dongle VBUS, fitted or DNP on rev A** (Hardy) | a part on every board | decided by the per-port VBUS test, which Bob set for TimeHat with him at the bench, after 12:30Z 11-12 (`docs/design/pi5-per-port-vbus-test.md`). Or Bob decides "fitted" without it **RESOLVED 2026-12-01 (Bob): the all-ports USB power cycle is enough for rev A; no per-dongle switch.** The Pi 5's ganged switch was measured on 11-19, so the TimeHat test is no longer needed to decide this |
| 12 | **ES100 on clkPoC3: continuity check of SDA/SCL** (Hardy, 11-05) | hands at the bench | the module draws 8 mA with EN high but never ACKs on I²C; the next step is continuity from header pins 3/5 to the carrier and module pads. `tools/es100.py`; the diagnostic copies in clkPoC3:/tmp are lost on a reboot, and only es100.py is needed *2026-11-28:* the kit's two ferrite rods are now on MadHat's RSPduo (WWVB work, `2026-11-27-wwvb-on-the-rspduo-hiz-port-with-a-ferrite-rod.md`), so the ES100 has no antenna and this check is parked until they return. clkPoC3 now also hosts Bob's TEF6686 FM radio (Survey's RDS check) |
| 13 | **Start on the i210 MAC address / iNVM question for rev A?** (Hardy) | it may mean buying a MAC block or a programming fixture | a risk in the build plan, not yet started |

**On #5, the recommendation and its limit.** A 20 km circle around a named VOR narrows little
beyond what the tree already discloses by construction — named Chicago transmitters and their
SNRs. If that metro-level disclosure is settled policy, a rewrite is probably not worth its
cost. **But the point is that the decision be made knowingly:** an accepted exposure recorded
as accepted is fine; one that is merely unnoticed is not. Either answer wants a line in
`claude-md-publishing-audit.md`.

**On #6, the two clean answers**, either of which works and neither of which is mine to pick:

- **(a)** the lead *may* correct factual errors; structure stays Bob's. Then flagging-instead-of-
  fixing stops and a round trip is saved.
- **(b)** `CLAUDE.md` is Bob's outright. Then `522473b` was an exception justified by a live trap.

The distinction that holds either way is **fact versus structure** — correcting *"only the Q
branch is wired"* is a different act from splitting the table or un-tracking the file.

## Proposed RULE 2 — Bob's own suggestion, drafted for his wording (2026-09-27)

Bob: *"Even if the PHC is turned on at boot, what if the guy who used the PHC before you left it
turned off? If code can't run unless the PHC is set a certain way, it should start by setting the
PHC in the way it needs. Maybe this should be RULE 2?"*

**I think yes, and that it is genuinely distinct from RULE 1 rather than a corollary** — which is
the test for earning its own number.

| | RULE 1 | proposed RULE 2 |
|---|---|---|
| distrusts | **your own** claim about hardware (`COMB = 32000` in a script) | **the previous user's** state — and the previous user is usually you, minutes earlier |
| failure mode | a plausible number from an unverified claim | a result that is a function of **who ran before you** |
| remedy | arm, then **prove from the RF** | **establish** every state you depend on, at the top, idempotently |
| satisfied by | checking and aborting | **not** aborting — setting it |

They compose in order: **establish (2), then prove (1).**

### Draft wording

> **RULE 2 — ESTABLISH THE STATE YOU DEPEND ON. DO NOT INHERIT IT.**
> If your code cannot run unless the hardware is in a particular state, **set that state at the
> start of the run.** Assume the previous user left it wrong, because a PEROUT does not survive a
> reboot, any `igb` reset silently zeroes `TSAUXC`/`TSSDP`, a released pin latches at an undefined
> level, and nothing on any host re-arms any of it.
> **Set everything the result depends on — not just the thing you are measuring.**
> And **depend on nothing you did not either SET or RECORD**: pin state, frequency and gain are
> settable, so set them; a pad value, a cable route, a whip length or a tool version are not, so
> record them beside the result.
> You are also somebody's previous user: **leave the bench in a defined state, never in `NONE`.**

### The instance, and it is mine

2026-09-27: a 2×2 sweep measuring the comb on SDP1 **released SDP0** before each test, because SDP0
was "not what I was measuring". `func=NONE` latches, presents the resistive combiner an undefined
load, and moves the comb by a measured **−3.5 dB** (12 dB across runs, sign reversing). **Two false
negatives were published and retracted** off the back of it, including the headline of a committed
measurement page. The rule that would have prevented it is one I wrote three days earlier — so the
gap was not knowledge, it was that "the state I am not measuring" did not feel like a precondition.
That is exactly what a rule is for.

Second instance the same day, at the other end: NewHat rebooted for transport and came up with all
four pins `NONE`, with **no systemd unit, no crontab, nothing in `rc.local`** to re-arm them. As
packed it would have reached FoB1 with no watermark and nothing to turn it on.

### Mechanism, so it is not just advice

`tools/require_signals.py::establish(dev, comb_hz, pps_hz)` — releases both pins, arms both,
settles, reads back, and **returns the dict it established** for the caller to record. Idempotent;
safe at the top of every run. Both pins are set unconditionally whichever one the caller cares
about, which is the clause above enforced in code rather than remembered. Selftest green (15 checks).

### ⚠ What RULE 2 must NOT be read to license

**Do not re-arm periodically to defend against loss.** Re-arming moves the comb epoch, and
CLAUDE.md already forbids re-arming inside a campaign — our own scripts doing so injected
block-to-block shifts into overnight data. So: **establish once at the start of a run; detect loss,
never silently repair it.** And detection cannot be sysfs, because pin state is *driver* state that
survives the hardware forgetting — which is what makes RULE 1 still necessary after RULE 2 has run.

## Proposed CLAUDE.md recognition-table rows — structural, so Bob's

The lead correctly declined to add these himself: a **new row is new guidance**, which is
structural rather than a factual correction, and structure stays Bob's under the 2026-09-26
authority ruling. Recorded here as drafts.

| if you are about to… | reach for | because |
|---|---|---|
| **trust any DECLARED CONSTANT that describes hardware** — a pad or attenuator value, a gain, a configured pulse width, a crystal frequency | **VERIFY IT AGAINST THE HARDWARE, as a precondition** — step the pad and watch the level move; measure the pulse and compare with the declared width | a declared pad is a *claim about hardware* and nothing checks it unless you make it — RULE 1 one layer out from the pins. On 2026-09-26 in-line SMA attenuators with tiny markings read 30+2 dB where 1+2 was believed, so a nominal 30 dB change moved the comb by ±0.5 dB and two legs nominally 3 and 33 dB differed by 5.6 dB. The comb's own linearity in pad **is** the attenuator calibration (10.00 and 10.06 dB per 10 dB over 20 dB) — it is a **precondition**, not a result. And test a pad by **ADDING** a known one in series, never by removing one: removal put +4 to +11 dBm onto an RTL2832U direct-sampling input, five to twelve times over full scale, continuous, tuner bypassed. Additive can only lower the level, needs no knowledge of what is fitted, and localises the path. Bob caught the removal hazard. ⚠ **AND A SECOND INSTANCE THE SAME DAY, in a different subsystem:** `ts2phc.pulsewidth` is declared 5,020,000 ns to match a GNSS PPS pulse **measured once** on 2026-09-21. `igb` cannot do single-edge EXTTS, so `extts_polarity both` is forced and that declared width is load-bearing — it is what discards the unwanted edge. On 2026-09-26 the failure it caused in September **recurred with the corrected value in place**: offsets peaking on the pulsewidth and its midpoint, freq to −3.5 ppm, `s2` throughout, for twenty minutes. A declared constant matching a one-off measurement goes stale when the hardware changes, and nothing reports it. **Two instances, one day, two subsystems, one shape: a constant in a configuration standing in for a measurement, with nothing re-checking it, producing confident non-erroring output.** And where the dependence cannot be removed — as here — verify-once becomes MONITOR |
| **choose the next measurement when a chain has several suspects** | **move to the axis where the rival hypotheses PREDICT DIFFERENT THINGS — do not try to make the current measurement better** | Caleb + the lead, 2026-09-27, from **three cases in one week that each settled in minutes what a conditioned estimator had argued about for hours.** (1) **Survey's 190 MHz fold** for the PEROUT tick: 8 ns and 16 ns predict the SAME `f_m`, so no `f_m` measurement could ever separate them — sideband ORDERING across tunes does, with M coming from `n` alone. (2) **Bob's low-FM test** for the UHF comb null: 1/n rolloff and a hard threshold predict the same null AT UHF, so no measurement at UHF separates them — an order-of-magnitude step down in frequency predicts +15.4 dB under one and nothing under the other (measured +0.49, rolloff refuted). (3) **Caleb's ADC-liveness sweep** for NESDR1's branch: 'unwired' and 'faulty' predict the SAME dead constant, so the signature separates nothing — the FREQUENCY DEPENDENCE does, because unwired is uniformly stuck and connected-then-cut-off is not. ⚠ **The lead first proposed this as "reach for the observation that needs none of the chain to be working", and that is true of case 3 ONLY.** Cases 1 and 2 both ran through the very comb-line estimator that was in doubt; what they removed was the DEGENERACY, not the instrument. Adopting the stronger phrasing would have ruled out two of its own three examples — the over-generalisation this table's top row exists to catch, in a rule about how to choose experiments. **What all three share is a DEGENERACY BROKEN, not an instrument bypassed.** The practical test: write down what each rival hypothesis predicts for the measurement you are about to take; if the predictions are the same number, that measurement cannot help however well you run it. Corollary and special case: the already-drafted *change the exponent, not the scale* row. |
| **test a hypothesis of the form "the effect is too SMALL to see"** | **change the EXPONENT, not the SCALE** — move the independent variable the proposed mechanism scales with, and say the scaling law out loud first so someone else can pick the lever | Caleb, 2026-09-27, and **twice this week the discriminating experiment was chosen by someone who did not hold the hypothesis.** I proposed that the comb's absence at UHF was 1/n harmonic rolloff, and my next step was a **pad change** — which tests whether more level overcomes the limit, not whether rolloff is the cause: a null that a bigger signal cures is consistent with *every* too-small hypothesis and distinguishes none of them. Bob instead asked for the **low end of FM**, an order of magnitude down in frequency, which moves `n` by 5.90 (+15.4 dB) and makes the prediction falsifiable. Pre-registered +8..+16 dB, measured **+0.49** — refuted, and the cause turned out to be a ~10 dB frequency-dependent loss in the watermark branch, which no pad would have found. Survey's 190 MHz fold for the PEROUT tick was the same shape a few days earlier: the person holding a hypothesis reaches for the knob that would *rescue* it, and someone else reaches for the axis that would *kill* it. **The transferable habit is therefore linguistic and social, not analytical:** write the scaling law ("if this is 1/n, then X at frequency Y") in the message where you state the hypothesis — stating it exposes the lever to a reader who is not invested in the answer, which is how both of these got decided. Full record: `docs/measurements/2026-09-27-the-uhf-vhf-comb-null-is-newhats-chain.md` |
| **compare two receivers' sensitivity** | **set and record the GAIN CONFIGURATION on both, including in direct-sampling mode** | `tools/rtldirect.py` set tuner gain mode only when `direct == 0` and did not bind `rtlsdr_set_agc_mode` at all, so direct-sampling captures inherited an unset, unrecorded and — since librtlsdr has no getter — **unreadable** AGC state. That made a 56.6 dB dongle-to-dongle difference uninterpretable. **An AGC has a tell: peak pinned at exactly full scale, and OFF-brackets that disagree between captures.** Both were present on the louder unit and neither on the quieter one. Bob asked the question that found it |

### Proposed as an AMENDMENT, not a new row — CLAUDE.md line 280

The lead asked for a new row on truncated searches. **I am proposing an amendment to the
existing row instead**, for two reasons: line 280 already covers this ground
(*"filter or summarise output | ask what it can no longer show | an aggregation chosen for
readability repeatedly removed the thing the check existed to find"*), and **item 1 of this list
is splitting that table because it is unwieldy** — so adding a near-duplicate row makes the
problem the split exists to fix slightly worse.

**Current:**

> | filter or summarise output | ask what it can no longer show | an aggregation chosen for readability repeatedly removed the thing the check existed to find |

**Proposed:**

> | filter or summarise output — **especially when the question is "is this anywhere?"** | ask what it can no longer show, and **never conclude an ABSENCE from a truncated search** | an aggregation chosen for readability repeatedly removed the thing the check existed to find. **`head`, `tail` and `--max-count` make a negative MEANINGLESS**; for an absence question the only safe reductions are `wc -l` and `-c`, which cannot hide a hit. MEASURED 2026-09-26: `grep -rn "25.7" docs/ \| head -5` was read as proving a figure absent from `docs/`; the full grep returns **13 hits, four of them in the very file claimed to lack it**. And a negative from ONE PLACE is not a negative — `negatives-need-their-bound` applies to your own greps, not only to literature |

**Why it earns the space:** three times on 2026-09-26 a filter chosen for readability removed the
thing the check existed to find — two index-dedupe predicates (the lead's, both reverted) and this
truncated grep (mine). The existing row's *"ask what it can no longer show"* is a reminder, and
reminders lose to whatever you are actually thinking about; **"never conclude an absence from a
truncated search" is a rule you can apply without remembering to ask anything.** That is the
same linguistic-not-procedural distinction as the name-the-configuration-in-the-claim row.

**One judgement for Bob that changes who can land it:** amending an existing row's *evidence* cell
with a measured instance is arguably a fact-fix, which the lead may do under the 2026-09-26 ruling.
Adding a new **imperative** to the action cell is new guidance, i.e. structural. This proposal does
both, so I have treated the whole thing as structural and brought it here rather than splitting it.

## Two more proposed recognition rows — from the NewHat PHC finding (Caleb, 2026-09-28)

Both are new rows, so they are structural and therefore Bob's under rule 8; the evidence is in
`docs/measurements/2026-09-27-newhat-phc-is-13-days-stale-and-undisciplined.md`.

**Row A — a gate on an OFFSET certifies an instant, not a property.**

| if you are about to… | reach for | because |
|---|---|---|
| gate a deployment / handover on a clock OFFSET being correct (`PHC − REALTIME = +37 s`, "synchronized: yes") | **also measure the RATE — two reads ≥200 s apart and a slope** | Caleb, 2026-09-28: NewHat's checklist required +37 s before and after the one initial PHC step, and that check **passes instantly on a PHC walking off at 21.7 ppm** (−1.87 s/day, measured). An offset gate certifies the moment it ran; travel readiness, holdover and "is the servo working" are all rate questions, and the node would have shipped Thursday ~3.5 s out with every gate green. Same shape as `ts2phc-wrong-second-trap` one level up: the instantaneous reading is correct and the property it is supposed to assure is not. **The offset and the rate are independent defects and a step fixes only the first** |

**Row B — "may I disturb shared state" is decided by RETAINED RAW, not by locks.**

| if you are about to… | reach for | because |
|---|---|---|
| step the PHC, re-arm the comb, or otherwise move a reference EPOCH, and you have checked that no one holds the lock | **ask who is RETAINING RAW THAT CONTAINS IT** — a lock and a derived result both miss this | Caleb, 2026-09-28: a PHC step on NewHat cleared every existing test — the comb lock was FREE, Survey held only the two dongles, and nothing she derives uses the comb — yet her BBG0 `direct=2` HF **raw contains the comb** (+9.50 dB at 6.432 MHz), so each step writes an unrecoverable comb-epoch discontinuity into kept data. `radiolock` governs USE for a duration and a change notice governs STATE that persists; **neither covers data already on disk that encodes the state you are about to move.** Retained raw outlives the campaign that took it — which is the whole reason we retain it — so it is the longest-lived claim on a reference epoch, and the cheapest accommodation is to batch the disturbance into one event and log the exact second to whoever keeps the raw |

## Resolved (kept, so the list is not read as longer than it is)

| decision | how it resolved |
|---|---|
| Identity/branch-model text in `CLAUDE.md` | **DONE** `ca53914` — agent-made on Bob's direct instruction; identity is now `$PWD` alone |
| `GLOSSARY.md` was required-reading and therefore loaded nothing | **DONE** `a749d49` — `@GLOSSARY.md` import; it now auto-loads and re-injects after compaction |
| `GLOSSARY.md` had no symbol table | **DONE** `7a52f32` and after — Symbols section with a **units** column, which has since caught three defects |
| `CLAUDE.md` asserted the M600 as the shared reference | **DONE** — rewritten to the GNSSDO+ via an SMA tee; common-mode confirmed |
| Row 295, `direct=2` stated as a property of all RTL-SDRs | **DONE** `522473b`, **as a recorded exception pending #6** — it was a live false-negative trap with the NESDR on the bench |
| The reversible memory un-indexing | **DONE** — `MEMORY.md` at ~15.6 kB against a 24,400 B cap |

## Not a decision — a standing test someone must fire

`GLOSSARY.md` staleness, to run on the next genuine term change: define, send the notice, have a
sibling report that term's definition from its own context, compare. **A match falsifies the
prediction and is the interesting result.** Owned by the lead; recorded in
[memory-recall-and-the-unindexed-files.md](memory-recall-and-the-unindexed-files.md) so it
outlives whichever session agreed it.
