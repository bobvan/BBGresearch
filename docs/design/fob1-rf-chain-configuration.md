# How the RF chain should be configured when NewHat goes to FoB1 — recommendation, with the measurement that decides it

**2026-10-01 ~00:30Z, lead, answering Bob's question.** *Confidence: **measured**, from run7's own retained
raw — no bench time, no radio lock, nothing interrupted. Analysis is read-only on Survey's run dir with
`tools/uhfcombfold.py` (selftest green: synthetic comb 23.5 dB, lone carrier 0.3, noise 0.3).*

## The framing (Bob, 2026-10-01) — what the rebuild actually changed

**Before, one watermark budget was SHARED across two dongles over their entire frequency ranges. Now that budget is
SELECTIVELY ROUTED, ATTENUATED AND FILTERED per leg, to match the different antennas already assigned to each dongle.**
That is the organising idea of the whole rebuild, and it reframes every asymmetry in this page as a **design parameter**
rather than a defect or an accident:

| | shared budget (before) | specialised budget (now) |
|---|---|---|
| routing | one comb+PPS composite, split two ways | **split first**, then each leg treated separately |
| attenuation | one pad for both receivers (10 dB) | **20 dB** on the L leg, **3 dB** on the U leg |
| filtering | none | **series 15 pF high-pass** on the U leg |
| PPS | combined into both legs | **cabled to the L leg only**; the U leg uses PN511 as its coarse rung |
| consequence | every band compromised on both receivers | each leg matched to its antenna and its job |

Read that way, the three findings below stop being a mixed report and become one coherent result: the U leg's MF overload
was the *old* shared-budget level arriving at a receiver that no longer needed it (fixed by the filter); the L leg's weaker
UHF comb is the *price of the 20 dB* that protects its MF direct path; and the 15–20 dB spread between legs at any one band
is the specialisation working rather than an imbalance to correct. **The remaining question is never "are the legs equal" but
"is each leg right for its antenna and its role"** — and the measurements below say yes, with one documented exception that
is out of scope for this deployment.

## Recommendation in one line

**Ship it as now built. Do not touch the pads.** Every band we need has a comb on the leg that needs
it, the capacitor fixed the only defect, and the two remaining actions are a label and a line in the
record rather than a soldering iron.

## The chain as built (Bob's words, 2026-09-30, plus the capacitor he fitted ~23:00Z)

*Photographed at FoB1 on 2026-10-02, with a reading of what the picture does and does not settle: [`2026-10-02-fob1-clock-photo-what-it-settles.md`](../measurements/2026-10-02-fob1-clock-photo-what-it-settles.md) — whips terminate on the combiners, receivers mount on them, under 2 ns of propagation across the base.*

```
SDP1 (32 kHz comb) ──┬── 20 dB pad ──┬── resistive combiner ── 72 cm VHF whip ──→ BBG0   "L leg"
                     │               └── + CABLED, UNPADDED PPS (SDP0)
                     └── 3 dB pad ── series capacitor (10/15/22 pF — VALUE UNSTATED) ──
                                     resistive combiner ── 14.4 cm UHF whip ──→ NESDR1  "U leg"
```

⚠ ***Added 2026-10-24 (Bob's belief, from memory; not measured or photographed; relayed by the lead):*** *the "┬" on SDP1
above is "our usual resistive" splitter. **SDP0 has NO splitter: it is wired in parallel to the L combiner and to the F9T
EXTINT**, so the watermark PPS and the GNSS time mark share one node. Any load change at the combiner end therefore also
changes the edge EXTINT timestamps (`fob1-visit-plan-2026-10.md`, item 3 and the visit-2 row). A photograph of the junction
is requested for 10-24.*

## The measurement — comb discriminant per leg per band, post-capacitor

Four post-capacitor captures per cell from run7 (relaunched 23:03:24Z; **all 525 retained raws are
post-capacitor**, so there is no pre/post mixing in the file). Median of the 32 kHz fold / the 64 kHz
fold, and the count of periods carrying a bin ≥ 8 dB over the band median. **Rival grids (30 and
34 kHz) read 0.4–1.4 dB in every cell**, so every one of these is a real comb and not a carrier
masquerading — that is the test that matters, and it passes eight times out of eight.

| band | BBG0 — L leg, 20 dB + PPS | NESDR1 — U leg, 3 dB + cap | U − L |
|---|---|---|---|
| MF 1 MHz (`direct=2`) | **42.0** / 51.4 dB, 53/53 | 37.6 / 39.1 dB, 53/53 | **−4.4** |
| HF 10 MHz (`direct=2`) | 16.7 / 22.5 dB, 44/53 | **25.0** / 26.9 dB, 54/53 | +8.3 |
| VHF 175 MHz, ch7 (tuner) | 10.8 / 12.4 dB, 27/53 | **26.2** / 27.9 dB, 53/53 | +15.5 |
| UHF 519 MHz, ch22 (tuner) | ⚠ **5.86** / 8.9 dB, 22/53 | **15.1** / 22.0 dB, 53/53 | +9.2 |

## What this settles

1. **The VHF/UHF comb question that has dogged this chain all week is answered, affirmatively, on BOTH
   legs.** Comb present at every band tested on both receivers, with rival grids at the floor. The
   twelve-zero-cell episode, the reseat, the withdrawn branch-loss hypothesis and the detector false
   negatives all end here: the chain carries the comb from 1 MHz to 519 MHz on both legs.
2. **The capacitor is a better fix than more pad would have been, and the data shows why.** It removed
   the overload (NESDR1 at DC: rms 0.780 → 0.077, 52 % of samples at full scale → 0.000 %, Caleb) **and
   left the U leg's MF comb at 37.6 dB** — still far above anything a detector needs. More pad would
   have bought the same headroom by throwing the MF comb away. The high-pass is **consistent with** the
   U − L column — **−4.4 dB at MF rising to +15.5 dB at VHF** — where a pure 17 dB pad difference would
   have been flat.

   ⚠ **CORRECTED (Survey, 2026-09-30): "consistent with" is as far as this goes, and my "the high-pass signature IS visible
   in the U − L column" is withdrawn.** The capacitor's loss falls monotonically with frequency, so the capacitor ALONE
   predicts a monotonic rise in U − L — and the measurement is not monotonic:

   | | MF → HF | HF → VHF | **VHF → UHF** | MF → VHF total |
   |---|---|---|---|---|
   | cap alone predicts | +20.0 dB | +19.2 dB | **+1.2 dB** | **+39.2 dB** |
   | measured U − L | +12.7 dB | +7.2 dB | **−6.3 dB** | **+19.9 dB** |

   So the capacitor accounts for neither the magnitude (the measured rise is **half** its prediction — the discriminant
   being a contrast capped by the comb's pedestal) nor the sign at UHF (**7.5 dB the capacitor cannot produce**). At least
   one further term is active, and the whips are the obvious candidate: **NESDR1's 14.4 cm whip is λ/4 at 520.8 MHz, i.e.
   0.249 λ at the 518.8 MHz tune, while BBG0's 72 cm whip is 1.245 λ there** — so the two antennas' relative capture swings
   by something of the same order as the shape being attributed, and the antenna sets the floor the contrast is read
   against. **Both mechanisms predict the same sign, so the sign is not evidence; the non-monotonicity is the evidence that
   more than one term is active.** A within-leg run6→run7 comparison does not rescue it either: NESDR1 kept its whip and
   dongle, but the pre-rebuild injector path is poorly documented and its pads were mislabelled, so that comparison measures
   the whole rebuild. **Isolating the capacitor needs it swapped in and out with everything else held — Bob's hands — and
   that is NOT worth bench time before travel, because no decision depends on the attribution:** the capacitor's effect is
   established by the DC-tuned clip check (52 % → 0.000 %), which needs no attribution argument at all.

   ### ⚠ The withdrawn claim PASSED REVIEW, and that is the part worth keeping

   The attribution was not asserted unreviewed. It was put to Caleb explicitly to check against design, and **his review
   affirmed it** — *"your U − L shape is that curve's signature and not a pad's"* — while mis-stating its only quantitative
   support (the −0.5 dB cell, which is −1.36). His own diagnosis, recorded in his words because it generalises: **he checked
   one of four cells, by eye, and got that one wrong, so the review validated the conclusion and added no protection. A
   reviewer who agrees with the shape of a claim and spot-checks a single number is not reviewing.** What would have caught it
   is three lines of arithmetic nobody ran until Survey did — **differencing the predicted loss between bands and comparing
   increments**:

   | step | cap predicts | measured | residual |
   |---|---|---|---|
   | 1 → 10 MHz | +19.96 dB | +12.7 dB | −7.3 |
   | 10 → 174.8 MHz | +19.19 dB | +7.2 dB | −12.0 |
   | **174.8 → 518.8 MHz** | **+1.18 dB** | **−6.3 dB** | **−7.5** |

   Same family as *safeguards that never fire*: a review that cannot fail is not a check, and the empty review was less
   visible than the wrong number inside it.

   ### The generalised principle, now with three independent instances

   **When two mechanisms predict the same SIGN, the sign is not evidence — find the quantity on which they disagree.**
   Survey's wording, and it states CLAUDE.md's rival-predictions row (*write down what each rival predicts; if the same
   number, the measurement cannot discriminate*) better than the row does. Three instances from this project, each one a case
   where the available statistic was consistent with the favoured story **and** with its rival:

   | instance | both mechanisms agree on | the discriminating quantity |
   |---|---|---|
   | capacitor vs whips in the U − L shape (here) | the **sign** of the rise | the **non-monotonicity** at UHF |
   | 8 ns vs 16 ns PEROUT tick | the sideband **spacing** at one tune | the **ordering** of orders across tunes |
   | a trend vs an oscillation in a short series (Survey) | the **direction** over three periods | **more than three periods** |

   Candidate for CLAUDE.md's recognition table as a row in its own right — structural, so Bob's call.

   **✅ The value is now CONFIRMED by Bob — 15 pF C0G — and the shape checks against design rather than against a
   recommendation** (Caleb's check, arithmetic re-verified here). A series 15 pF between a 50 Ω leg and a 50 Ω port is a
   high-pass at **f_c = 1/(2πC(R_s+R_L)) = 106.1 MHz**, giving `1/sqrt(1+(f_c/f)^2)`:

   | f | 0.5 MHz | 1 MHz | 10 MHz | 174.8 MHz | 518.8 MHz |
   |---|---|---|---|---|---|
   | design loss | −46.5 dB | −40.5 dB | −20.6 dB | **−1.36 dB** | −0.18 dB |

   ⚠ One figure corrected in passing: Caleb's check quoted **−0.5 dB at 174.8 MHz**; it is **−1.36 dB** (f_c/f = 0.607).
   −0.5 dB there would need f_c = 61.1 MHz, i.e. 26 pF. Conclusions are unaffected — both are small — but the number itself
   should not be re-quoted. **And the magnitudes of the U − L column are NOT the capacitor's rejection:** the discriminant is
   a contrast capped by the comb's pedestal, so −4.4 dB at MF sits against ~−40 dB of actual design loss. *The shape is the
   evidence; the levels are not.*

   ⚠ **U-leg budget caution (Caleb):** the DC-tuned rms fell **20.1 dB** against ≥ 40 dB of design loss, because once the
   comb is 40 dB down what remains is **antenna plus receiver noise**, not comb. A future U-leg level budget that quotes the
   observed 20 dB as the capacitor's insertion loss would be wrong by half.
3. **The asymmetric build is the right one for the mission**, and each leg is strong where its job is:
   BBG0 is the broadband/direct-sampling node (MF 42 dB, HF 16.7 dB) and carries the PPS; NESDR1 is the
   UHF node (ch22 at 15.1 dB, 53/53 periods) on the whip that is λ/4 there. For NESDR1 the coarse rung
   is **PN511, which resolves the comb's 15.6 µs cell** — the use Survey's 2026-09-30 correction
   confirms is PN511's real one — so the absence of a PPS on the U leg is a design choice with a
   substitute, not a gap.
   *(Clarified 2026-10-16, the lead, from Hardy's question: PN511 resolves the cell **given a predicted SigClock**. A
   field is 24.2 ms and ~20 ns precise, so PN511 can pick the 15.6 µs cell, but only once the transmitter's offset is
   known to better than ±7.8 µs. That offset is arbitrary per transmitter, and bbgnd supplies it by prediction: it logs
   `y` mod 15,625 ns and unwraps against `station_rate`·Δt (`bbgnd-transmitter-filter.md`). So the survival bound
   still applies across a gap: the local clock's drift plus the SigClock rate error must stay inside ±7.8 µs [D].)*

## ⚠ The one weakness, and why the answer is still "do not touch the pads"

**BBG0's UHF comb is marginal: 5.86 dB on the 32 kHz grid, below `require_signals`'s 8.0 dB gate, with
only 22 of 53 periods populated.** It is a real comb (rivals 0.44/0.52) but it is the weakest cell in
the table.

- **Why it is acceptable, and the framing matters (Caleb):** UHF is not BBG0's job — the L leg has **no requirement** for a
  UHF comb. BBG0 carries the 72 cm whip and the MF/HF direct-sampling work; NESDR1 carries the λ/4-at-519 MHz whip and reads
  15.1 dB on 53 of 53 periods. **So this is coverage the design never specified, not a defect being tolerated** — say it that
  way round, because it decides whether a later reader thinks something is owed.
- ✅ **SUPERSEDED BY THE FULL NIGHT (Survey, run7 close-out, 3dab239), and the disposition survives.** My four-capture
  5.86 dB becomes **3.73 dB median, sd 0.91, 0 of 36 captures above the gate**, at gain 29.7 dB in every run so no gain
  confound — and **stable rather than drifting** (contrast–SoC −0.39, contrast–adj −0.24 over 43.6–47.4 °C), so the
  disposition-changing outcome (stable and comfortably above the gate) did **not** occur. The three-series decomposition also
  names the cause, which the contrast alone could not: **BBG0's comb LINE sits 14.4 dB below NESDR1's while BBG0's floor is
  2.9 dB QUIETER** — a weak comb, not a busy band.
- ⚠⚠ **AND ONE CLAIM THAT WOULD REFRAME THIS SECTION, RECORDED AS *REPORTED, NOT ESTABLISHED*.** Survey's run6→run7
  comparison finds BBG0 above the gate on **26 of 36** captures in run6 and **0 of 36** now, its comb line **down 7.18 dB**,
  while NESDR1 moved **+5.01 dB**. If that holds, the L leg's UHF comb is a **regression across the rebuild**, not coverage
  the design never specified — a different object, which would make a capacitor in the L leg a *recovery* rather than an
  enhancement. **The check it is pending (lead):** run6 records **no adj**, so that reduction falls back to **f_m = 8000 Hz**
  (the adj = 0 case) — but `tm2servo-conv.log` shows the servo running continuously through run6 holding adjfine
  **+23,992 … +27,415 ppb**, so run6's true f_m was **≈ 4.6–5.0 kHz**. At adj = 0 the dominant order (M = 4 at 519 MHz) lands
  **on** the nominal grid; at the servo's operating point it is displaced **≈ 18–20 kHz**. So unless the comb-line median is
  taken at a per-capture LOCATED phase, run6's "comb line" may be a different ORDER from run7's, and 7.18 dB is well inside
  what that would produce. Resolvable without any recorded adj by **fitting f_m from run6's own raw** (satellite spacing, the
  sawtooth method).

- ✅ **RESOLVED (Survey, 2026-10-01): the 7.18 dB STANDS — my confound does not apply — and the loss is EXPLAINED by a
  deliberate pad change, which is the third and final framing of this section.** Two parts:

  **(a) The measurement is sound and needs no f_m.** `combcell_series` takes the on-grid median as a max over all 128
  **located** phase cells per capture, with no f_m input and no nominal-grid reference. The recorded phases prove location
  rather than assumption: run6 BBG0 sits at **17,125 Hz in 35 of 36** captures and run7 BBG0 at **17,875 Hz in 35 of 36**,
  both NESDR1 columns 36 of 36 — different phases between runs, tight within each, found without being told anything. So the
  fold followed the dominant order on both sides. **And it settles the premise by a second route:** at adj = 0 the dominant
  order would land at 4 × 8,000 = 32,000 Hz, i.e. phase 0; run6's sits at 17,125 Hz, so the servo *was* running through run6
  — confirming from the data what the servo log could only suggest.

  **(b) The cause is the pad, and the arithmetic matches to 0.7 dB.** Pre-rebuild, **NewHat's comb pad was 10 dB** (this
  checklist, §1) and the comb reached BBG0 through the PPS combiner, a 2-way split and the antenna combiner. The rebuild put
  the split *before* a **20 dB** pad and took the PPS combiner out of the comb's path on that leg:

  | | path | total |
  |---|---|---|
  | pre-rebuild | 10 dB pad + 3.5 PPS combiner + 6 split + 6 antenna combiner | 25.5 dB |
  | now | 6 split + **20 dB pad** + 6 antenna combiner | 32.0 dB |
  | **predicted change** | | **−6.5 dB** |
  | measured comb-line change | | **−7.18 dB** (residual 0.68 dB) |

  **So the L leg's UHF comb was not lost to a fault — it was spent, deliberately, on the 20 dB pad that keeps BBG0's MF
  direct-sampling path clean** (rms 0.082, no rail, against NESDR1's 52 % before its capacitor). That is the correct framing:
  not *coverage the design never specified* (my and Caleb's first reading, too generous) and not *a regression to recover*
  (too alarming), but **a trade made on purpose, whose price is now measured**. And it makes the capacitor-in-the-L-leg
  suggestion exactly right rather than merely available: a high-pass recovers UHF comb **without giving back the MF
  protection the pad was bought for**, which less pad cannot do. The U leg is the existence proof that it works.

  The recommendation is unchanged and now rests on a complete account rather than on the trade being unexamined.
- ⚠ **CONDITION, stated loudly: do NOT lower `COMB_MIN_DB` from 8.0.** That is the one wrong response available, and it is the
  one that would feel like tidying up. The gate flagged a marginal cell, which is the gate **working**; moving it to 5.5 so the
  cell passes would silently weaken every future check on every leg to accommodate one cell we have decided we do not need.
  **Record the cell as OUT OF SCOPE, not as passing** — a documented gate failure that is designed around is a different
  object from a waved-through one, and only the first survives someone re-reading it in six months.
- **Why the obvious fix is wrong:** dropping the L leg's pad 20 → 13 dB would lift its UHF comb ~7 dB —
  and would also lift its MF comb ~7 dB, where BBG0 already reads **ADC peak 1.21 at DC**. No sample
  rails today, but 7 dB more would rail it, so the fix for the weakest cell would break the strongest
  one. The L leg is where the clean direct-sampling path lives; do not spend it on a band it is not
  for.
- **What to record instead:** nobody should plan a **BBG0 UHF** measurement at FoB1 expecting a usable
  reference. If UHF-on-both-receivers is ever wanted, the change is a capacitor in the L leg too (so
  less pad can be used without re-railing MF), which is a bench change for another day, not a
  travel-day change.

## Actions before travel

| # | action | whose | cost |
|---|---|---|---|
| 1 | **State the capacitor's value** — 10, 15 or 22 pF. 15 pF C0G was Caleb's recommendation, not a report of what was fitted. A component value in the record is unverified until the fitter says so (the pads lesson, applied) | **Bob** | one sentence |
| 2 | Record that BBG0's UHF reference is marginal (above) so no FoB1 plan depends on it | lead, done here | — |
| 3 | Nothing else. No pad change, no re-wiring, no further bench time | — | — |

## What run7 adds by 11:00Z, and why nothing needs changing overnight

This recommendation rests on **four** captures per cell. Run7 is retaining **46 per key tune on each
dongle** and runs to 11:00Z, so by morning the same table arrives with statistics instead of a sample,
plus the SoC-temperature and `adj` series beside it — which is the one thing four captures cannot
give: whether a marginal cell like BBG0's UHF drifts with temperature overnight. **So the overnight
plan is to change nothing**: run7 is already collecting exactly what the question needs, it is night
two of the open-once wedge experiment, and interrupting it would cost both.

## FoB1 run9 (2026-10-02): the UHF comb is lost to DYNAMIC RANGE against ch22, and the lever is the ANTENNA leg

**Survey's measurement, `combcell_series` at ch22 (519 MHz), run7 (FoB0) → run9 (FoB1), gain as nightscan commanded:**

| | NESDR1 (14.4 cm UHF whip, U leg) | BBG0 (72 cm whip, L leg, 20 dB comb pad) |
|---|---|---|
| gain | 29.7 → **15.7 dB** (199/278), 16.6 (78) — backed off 14 dB | 29.7 → 25.4 |
| ADC peak, median / max | 0.44 / 0.67 → **0.82 / 1.00 — still at the rail** | 0.15 / 0.26 → 0.66 / 1.00 |
| in-channel floor | 7.47 → 22.94 — **+29 dB at the antenna port** | +21 dB at the port |
| on-grid | 23.06 → 23.94 (= floor) | — |
| contrast | **15.68 dB, 179/179 above gate → 0.98 dB, 0/278** | 3.89 → 0.43 (already under the 8 dB gate at FoB0) |

**Reading (Survey's, and I agree with it):** the comb sits at a fixed level at the port. The 8VSB payload — noise-like
across its 6 MHz, i.e. *the* floor a comb line competes with inside a TV channel — is **29 dB stronger** at FoB1 on the
UHF whip. A line that stood 15.7 dB over it at FoB0 now sits ~14 dB under it, and an 8-bit converter with the whole
6 MHz in it is railing at the lowest gain the run went to. **Gain cannot help: it scales comb and TV together.** Her run9
page's earlier "swamped by a floor 7–14 dB higher" was from other bands and mis-stated the mechanism; its §3d now carries
this table. Same family as the CLAUDE.md level rule: *comb versus a received signal is a BETWEEN ratio — pad it down* — and
the thing to pad is the signal's leg, not the comb's.

**Requirement (Caleb, the level budget being my instrument):** raise comb-over-TV at the antenna port by attenuating the
**antenna leg before the combiner**. Two options, in order:

1. **A fixed pad between the UHF whip and its combiner — start at 15 dB, not 20.** Arithmetic: ch22 has ~29 dB to spare,
   the gate is 8 dB and FoB0's contrast was 15.7, so 15 dB restores ~16 dB of contrast with 14 dB of ch22 margin still in
   hand, and leaves VHF on that leg (ch7–13 pilots, FM) less exposed than a 20 dB pad would. The pad goes **on the whip
   side** — physically between the whip's SMA and the combiner, which on the FoB1 build means a barrel between the two
   (photo page) — so the comb is untouched. **Then STEP it:** the ch22 in-channel floor must drop by the pad's value
   (−15 dB expected); a pad value in this project's record has disagreed with the bench three times, so the number
   is a claim until that step is seen. Check VHF availability on NESDR1 after, and if VHF pilots fall under the gate, the
   pad is too large for a shared whip and option 2 is the answer.
   **What is actually installed (Bob, 2026-10-04 22:05Z, from his notes): a 20 dB pad**, chosen from 10/15/20 when the FoB1
   kit was built — the 15 dB above was my recommendation, not the bench. The FoB1 pads are a second set of the same kit
   measured in `2026-10-04-e2-pad-values-at-10mhz-by-aba-substitution.md` (its 20 dB read 20.20 at 10 MHz), so expect ~20.2;
   still a claim at FoB1 until stepped there. With 20 dB rather than 15 the VHF-exposure concern above is the live one.
   ⚠ ***Corrected 2026-10-22 (Bob, from the FoB1 installation photos; not stepped): there is NO pad between either whip and
   its combiner, and that is still the case.*** *The "20 dB pad" above was read as installed on the whip side, and that
   reading was wrong. FoB1's only 20 dB pad is the L leg's COMB pad (SDP1 → 20 dB → combiner, as in the diagram at the top
   of this page). So option 1 has never been fitted at FoB1, and the antenna-side pad remains the open lever
   (`fob1-visit-plan-2026-10.md` item 1). The text above is kept as written.*
2. **A UHF-only injector path** — a high-passed comb branch injected at a higher level than the MF budget allows, so UHF
   gets more comb without moving the MF level that the 15 pF cap and the 20 dB pad were set for. **This does not replace
   option 1**: the converter is railing on the *TV*, and adding comb at UHF adds to a full converter. Option 1 buys the
   headroom; option 2 then buys contrast if 15 dB of pad is not enough or costs VHF.

**On nightscan's gain floor (Survey's tool; my opinion only):** the R820T step table in `nightscan.py` reaches **0.0 dB**;
stopping at 15.7 was policy. For UHF at a strong site the floor should be allowed to 0.0 — it removes the compression
(0.82 median peak is not a linear measurement, so run9's strongest-channel dB levels are lower bounds and some of the
"multipath" spread is clipping, as her page now says) — **but it will not recover the comb**, because the ratio is
unchanged by gain. Lower gain makes the numbers honest; the pad makes the comb findable.

**What this changes in the record:** the "do not touch the pads" conclusion above was about the *comb* pads and the MF
budget, and stands. This is a new element — attenuation on the **antenna** leg, per site and per band — which the
level-budget doc now carries as its third element and the hardware notes carry as a per-leg provision.

## What is NOT established here

- **These are contrasts, not levels.** The discriminant is on-grid minus mid-grid within one capture,
  capped by the comb's own pedestal and sensitive to how busy the band is — a strong ATSC band raises
  the floor and lowers the contrast for the same comb. So the table decides **presence and margin per
  cell**, which is what the chain decision needs, and must not be read as a per-band chain response or
  as a pad calibration.
- **The pads and the capacitor remain unverified as values** (stepping only).
- **Per-leg attribution of the PPS** is Bob's report, not a measurement: a resistive split means a
  per-receiver measurement cannot establish which leg carries what (GLOSSARY, *per-receiver claim vs
  per-leg claim*).
