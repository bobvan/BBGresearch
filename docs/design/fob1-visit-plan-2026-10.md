# FoB1 visit plan, week of 2026-10-19

**Caleb, 2026-10-19, merged from the lead's, Survey's and Hardy's input. Bob asked for it.** Bob will visit FoB1 once
or twice this week, a day or two apart, so an overnight result can decide the second visit. The goals are to
demonstrate time transfer and to settle design questions for the prototype clock hardware. Marks: **[M]** measured,
**[D]** derived, **[A]** assumed. This is a plan, not a result. It is amended in place as tonight's tests read out.

## What FoB1 has taught us, in one table

| finding | evidence | consequence for this visit |
|---|---|---|
| **The UHF comb is lost on both legs, to dynamic range** | run9 ch22: NESDR1 contrast 0.98 dB, 0 of 278 captures (15.7 dB at FoB0), ADC peak median 0.82, max 1.00 at its lowest gain; BBG0 0.43 dB. The 8VSB payload fills the 8-bit converter, 29 dB hotter than at FoB0 [M] | Gain cannot fix a between-signals ratio. Only an **antenna-side pad** (whip → pad → combiner) raises comb-over-TV |
| **So ch33 contobs ties through 30.048 MHz HF epochs** | 143 retunes in 12 h. About 7 % of ties fail the gate, with fallback tau of 9–15 µs (the lead, live segment 10-19 12:27Z) [M] | The replay puts each hour's worst instant at these holes. A UHF-visible watermark removes them (lever i) |
| **ch33 at FoB1 has two arrivals ~1 µs apart** | 7 whole-train delay_steps of 1.0–1.07 µs in 12 h, each re-acquire finding 2 paths (the lead) [M]. Multipath vs a transmitter switch not yet sorted | A single-station transfer carries those hops as phase steps. Argues for a **second concurrent UHF channel** (lever ii) |
| **ch19 is the better common-view channel** | FoB0–FoB1 43.5 h: ch19 TDEV 63 ns at 240 s and 22 ns at ~1 h, against ch33 at 144 / 53 ns (the lead) [M]. Strongest pilot at FoB1 on both receivers (Survey) | Second UHF leg on **ch19**, ch23 as alternate. Avoid ch24 (its reference switches) and ch22 (field timing ~1.17 ppm off) |
| **No FoB1 timing product from MF, VHF or broadcast HF; the HF-epoch watermark tie IS the demo's timing path** | contobs ties at 30.048 MHz, gain 15.7, every 300 s (meta.json). WWV was not searched for at FoB1 (run9 lists only the top-2 lines per cell at 1 kHz RBW), so it is not shown absent. FM is frequency-only; VOR lines ~+10 dB at 1 kHz RBW; VHF ATSC adds nothing ch33 lacks (Survey) [M] | The L leg's 72 cm whip carries the demo's HF epochs, so it stays until a UHF watermark exists. *(Corrected 2026-10-19, Survey: the first version said no HF timing product and "no WWV detection".)* |
| **BBG0 has the largest 1 Hz PN511 step seen**, −3.2 ns | run5 10-12 [M]. Its PPS goes in unpadded and DC-coupled; NESDR1's leg is behind 15 pF | Tests injector requirement 4, a high-pass in the PPS path (Hardy) |
| **BBG0 is a suspect unit** | zero-sample lockouts, R820T PLL lockout 10-06, first to die on both bad nights (Survey, the lead) [M] | Bring it home, at a segment boundary, for a replacement already characterized at FoB0 |
| **The F9T bundles TP1 with EXTINT** | TP1 measured on SDP3, 10.000 ms (the lead, 10-19 00:40Z). The +100 / +10 ms strays track TP1's width [M] | ~~Remove TP1 if tonight's in-RAM TP1-off test confirms it~~ *(10-21: the in-RAM test stopped ALL TIM-TM2, so it was reverted with nothing to score; see item 2)*. Pull the wire at visit 1, which is now itself the test |
| **No pad at FoB1 has ever been stepped** | the L-leg 20 dB comb pad, the unpadded PPS and the U-leg 15 pF are all values from the record [M: never measured in place] | Step one pad in place before changing any value |

## Bob's questions, answered

1. **Attenuators in front of the watermark combiners? Yes, on the antenna side only.**
   - Put a pad between whip and combiner, so the comb is not attenuated along with the TV.
   - **Start at 15 dB on the U leg.** ch22 has ~29 dB to spare; the comb gate is 8 dB and FoB0's contrast was 15.7 dB.
     So 15 dB restores ~16 dB of contrast and leaves ~14 dB of margin on ch22 [D].
   - Step it on site: the in-channel floor must drop by the pad's value.
   - It does not block the time-transfer demo, which ties through the PPS and HF epochs. It is the test of lever (i)
     and the field number for the injector's antenna-side DSA range.
   - ⚠ **One record conflict, Bob to resolve:** `fob1-rf-chain-configuration.md` (10-04) records "a 20 dB pad" as
     installed under the WHIP-side option. Bob's 10-18 confirmation lists only the L leg's 20 dB COMB pad. Probably
     the same pad, but say which: **is there any pad between either whip and its combiner today?**
     ***Resolved 2026-10-22 (Bob, from the installation photos; not stepped): no pad between either whip and its combiner,
     still so.*** The 10-04 "20 dB" was the L leg's comb pad. `fob1-rf-chain-configuration.md` is corrected in place.
2. **Disconnect the TP1 wire? Yes, at visit 1, at the F9T end, and the pull is itself the test (amended 2026-10-21, Caleb).**
   - ⚠ **What happened (the lead, verified 10-21 00:08–00:12Z):** `CFG-TP-TP1_ENA` 1 → 0 in RAM, ACKed and read back.
     **TIM-TM2 then stopped entirely**: `extint-20261021T001005Z.csv` has zero rows, and bbgld logged "no TIM-TM2 in 10 s"
     twice. It was reverted to 1 at ~00:10:47Z, and bbgld was LOCKED by 00:11:00Z. With no TM2 rows after the switch,
     the pre-registered score below is **moot**, not negative. The struck text that follows is kept as written.
   - **Two readings, not yet separated:** (A) the firmware ties TIM-TM2 to the timepulse configuration. The manual
     says so in part [DS]: TM2's time source and delays are set in the **CFG-TP-\*** group (ZED-F9T Integration Manual
     UBX-21040375 R04 §3.10.3). (B) EXTINT's edges depend electrically on the TP1 wire they are twisted with. Against
     (B) [M, the lead]: after ~57 s unsteered, TM2's first phase read −365 ns, tracking the PHC, which a TM2 of TP1 itself
     could not do. And no circuit is known in which a static TP1 removes SDP0's edges.
   - **Pulling the wire with TP1 still ENABLED in config separates them at no extra cost.** (A) predicts TM2 keeps
     flowing and the +10 ms strays stop. (B) predicts TM2 stops within ~10 s. bbgld logs "no TIM-TM2 in 10 s", which Bob
     or an agent watches live. If TM2 stops, **reconnect at once**, which is the revert. The GNSS input is lost only for
     the seconds that takes. Do not repeat the remote RAM-off window to settle this: it costs bbgld its GNSS input for
     the whole window, and the pull answers the same question for free.
   - The lead's open question, whether other UBX traffic continued during the off window, does NOT separate (A) from
     (B). Both predict the port stays alive; that question separates only "receiver or port dead" from both.
   - ~~Tonight, after the ch33 segment ends (10-20 00:07Z, 7:07 PM CDT), TP1 is switched off in the receiver's RAM.
     The result is in by ~12Z 10-20 (7 AM CDT Tuesday).~~
   - Tonight, after the ch33 segment ends (10-20 00:07Z, 7:07 PM CDT), TP1 is switched off in the receiver's RAM.
     The result is in by ~12Z 10-20 (7 AM CDT Tuesday).
   - Remove the wire at the **EVK-F9T header, pin 8** (Hardy). Unplugging only at SDP3 leaves a
     driven, open-ended conductor in the twisted bundle, which can still couple. Removing it at the EVK end also takes a
     driven signal off SDP3, an i210 strap pin whose NVM setting is unverified on this card.
   - ~~If Bob's first visit is before 7 AM CDT Tuesday, leave TP1 for visit 2.~~
   - ~~If the overnight has no late TM2 rows, the stray prediction stays unscored, and the decision rests on the glitch
     result alone.~~
   - **After the pull,** score the pre-registration (newhat-measurement-host) on the post-pull rows, if TM2 is flowing:
     late-row count, then the on-time glitch fraction (baseline 16.4 %, predicted ~0), then strays per late row (only if
     late rows exist), then the late fraction before and after. Caleb and the lead score it blind.
3. **Change the existing pad values? Not until one is stepped in place.**
   - Survey: leave the L leg alone while it carries the demo, since changing it breaks continuity with run5 and
     segments 1–6.
   - The lead: first add one pad Bob is certain of (10 dB) on the L leg's comb path at a segment boundary. Require a
     10 ± 0.5 dB comb drop at the HF-epoch tune (contobs' own per-tie SNR reads it), then remove it and require it back.
4. **Swap in characterized dongles? BBG0 yes, but after the SDP0 split has had its overnight, at a segment boundary.**
   If only two visits happen this week, the swap waits (Hardy; see Sequencing).
   - BBG0 is the suspect unit. Neither BBG0 nor NESDR1 has had the 10-07 same-source noise-figure measurement, so
     bringing BBG0 home also closes that gap.
   - Its replacement should be a receiver already characterized at FoB0, ideally the same model as its FoB0 common-view
     partner on that channel, so receiver type cancels (Survey).
     - FoB0's ch33 contobs partner is BBG2, a Blog V3.
     - BBG1 is out, because its ch33 desensitization watch is unresolved.
   - Keep NESDR1 at FoB1. It is healthy, and it becomes the second UHF leg below.
   - Swap one thing at a time, never mid-segment (the lead).
5. **Replace the VHF path with a second UHF path? Turn the U leg into it, and keep the L leg's VHF whip for now.**
   - The U leg already is a UHF path: NESDR1 on a 14.4 cm whip. What it lacks is a PPS and continuous observation.
   - So the change is to run NESDR1 **continuously on ch19**, with an antenna-side pad and a PPS.
   - Keep the L leg's 72 cm whip and HF epochs until a UHF watermark is shown. The HF-epoch ties need HF on whichever
     dongle has no UHF watermark (the lead).
   - Hardy's reason to want this: two UHF receivers on one comb are the HAT's real layout (two RF lines, one watermark).
     A same-channel pair on them would show whether the ~28 ns transfer floor is receiver-limited, which decides whether
     the oscillator's 10 ns share in the HAT spec can grow.
   - ⚠ **The U-leg PPS must come from splitting SDP0** [D]. The i210 has two periodic outputs (igb's n_per_out = 2 [A, from the
     driver, not re-read]), and both are used (PPS and comb). So a PPS on both legs costs the L leg ~6 dB of PPS level: a noticed era break on the demo leg, done at a segment
     boundary. Read the PPS/epoch per-tie SNR before and after, and require the ~6 dB drop to be SEEN: the splitter's loss is
     a claim until stepped, like a pad (Survey).
     This is also the HAT question "one PPS into two RF lines".
   - Feed the U leg's branch through a **4.7 nF series C0G** (corner ~100 kHz), which is injector requirement 4. That
     night then compares a DC-coupled PPS (L) against a high-passed one (U), confounded by the different dongle and whip.
6. **Change the whip lengths? No.**
   - 14.4 cm is λ/4 at 521 MHz and broad enough for ch19–36. At this site a whip resonant on one channel only adds
     overload; don't cut one for ch33's 12.8 cm (Survey).
   - Any new UHF leg gets a second 14.4 cm whip.
   - Whip length is not a HAT question worth a visit (Hardy).
7. **A second NESDR? Yes, order it now.**
   - It gives the two-UHF-leg layout a matched pair, and it is a candidate BBG0 replacement once characterized at FoB0.
   - ~~It will not be characterized in time for the first visit.~~ *Update 2026-10-22 (Caleb):* **NESDR2 arrived on 10-20 and
     is partly characterized** (`docs/measurements/2026-10-20-nesdr2-terminated-baseline-and-branch.md`).
     - Its terminated floors match the other R820T boards, and the tuner path is live at 100/162.55/519 MHz.
     - Its direct-sampling branch is **Q**, and that input is **much hotter than a Blog V3's**: it rails at 0.5–3 MHz through
       46 dB of pad on the noise source, where BBG2 peaked ≤ 0.66. So it is **not** a drop-in for BBG0 on the L leg without more
       antenna-side pad.
     - It has **not** had an on-antenna or same-feed comparison. CM-3424 out 3 is the only spare for that, since out 2 now
       feeds MadHat.
     - So for this visit it is at most a **spare for a UHF leg** (tuner mode), not BBG0's replacement.
     - *Update 14:33Z 10-22:* the on-antenna comparison is done (`2026-10-22-nesdr2-vs-bbg1-on-one-resistive-split.md`). UHF SNR matches BBG1 to 0.6 dB, and there is no LO leak into a split-mate. The caveat is narrowed to HF, long-term stability and wedge propensity, and the conclusion is unchanged: a UHF-leg spare.
   - If model pairing with FoB0's BBG2 matters more, a Blog V3 is the like-for-like replacement for BBG0. Both are ~$40.
8. **Other RF-path changes:**
   - On a UHF-only leg, add a UHF high-pass, or the UHF port of a UVSJ diplexer. At FoB0 it removed FM/VHF compression
     of the R820T at gains ≥ 40 (Survey, A-B-A).
   - The Wilkinson-for-splitter question needs two UHF legs, so it comes after.

## Sequencing

| when | what | read out by |
|---|---|---|
| **tonight, remote** (after 10-20 00:07Z) | ch33 segment ends; TP1 off in F9T RAM (Bob approved). ⚠ *DONE 10-21 00:09Z: TM2 stopped and the change was reverted; see item 2.* ⚠ RAM only: anything that power-cycles the EVK-F9T (a harness swap, a USB re-seat, a NewHat reboot) turns TP1 back on (the lead) | ~12Z 10-20: Caleb and the lead score it independently. Order: late-row count, on-time glitch, strays per late row, late fraction |
| **visit 1** (Tuesday after 7 AM CDT, or later) *(2026-10-23: Bob went to FoB1 on 10-22 but changed NOTHING there; visit 1's actions are now planned for **Saturday 10-24**. NewHat's TP1, pads and dongles are as before)* | **measure in place first, each with a change notice** (list below: item 1 inside a segment, items 2–5 at a segment boundary). Then: TP1 removed at EVK pin 8 **with TP1 still enabled in config**, watching for "no TIM-TM2 in 10 s" and reconnecting at once if it appears (item 2; note whether the F9T was power-cycled); **15 dB antenna-side pad on the U leg** (stepped), comb **left as is (SDP1 `2 1`), NOT re-armed** (a re-arm moves the epoch under the L leg's live contobs; anything that must be re-armed waits for a segment boundary, with a notice), NESDR1 run on ch33 and ch19 | the overnight: is the UHF comb visible on NESDR1 through the night, at what contrast, and do ch19's pilot and PN511 survive the pad? |
| **between visits** | ch33 contobs 24 h on the L leg, unchanged. A nightscan pass at gain floor 0.0, with full raw 1-in-40, on the padded U leg (Survey). ⚠ **This is already two concurrent radio processes on NewHat's 2 GB** (the lead): start it attended, and log contobs' worker RSS and MemAvailable beside it, because the contobs guard does not watch memory. contobs processes carry oom_score_adj 1000, so an OOM kills them before bbgld | the morning after |
| **visit 2**, chosen from the overnight | **if the U-leg UHF comb shows:** split SDP0 to both legs (the U branch through 4.7 nF) and start NESDR1 continuous on ch19 with no retunes. That tests levers (i) and (ii) and requirement 4 together. Read U's comb contrast **before and after** the split in the same visit: PPS and comb then share U's combiner node, so U's comb level may move (the κ term, injector item 6), and that must not be mistaken for the UHF-watermark result (Hardy). **Pre-registered (Hardy):** the split halves the PPS voltage on L, LF content included. If BBG0's 1 Hz PN511 step scales with PPS level, it goes from −3.2 to about −1.6 ns; if it does not move, the PPS is not the driver on L. That does not separate DC from edge harmonics, since both scale. ⚠ **SDP0 drives EXTINT in parallel (Bob's belief, 10-24; item 3).** If so, the split changes the shared node's load, so it can
shift EXTINT's threshold crossing. The servo then moves the PHC by that shift, and everything timed against the PHC moves
with it. A rough size is ~0.3–1 ns [D: edge ~2 ns × a 15–50 % change in node amplitude]. ~~That is the SAME ORDER as the
pre-registered 1.6 ns PN511 change, so it is a confound for that prediction.~~ *Corrected 2026-10-24 (Hardy):* it is
**not** a confound for the pre-registered 1 Hz step. That step is the PN511 timing difference between the PPS-high and
PPS-low halves of each second, both timed against the same PHC, so a PHC shift cancels. Even during the transient, the
servo moves the PHC only ~0.008 ns between adjacent halves [D]. The prediction (−3.2 → ~−1.6 ns) stands uncorrected. The
shift IS a real step in the **absolute** record: the FoB0 common-view tie, and any ch19/ch33 phase series spliced across
the split. Placing the split "after the EXTINT tap" does
NOT isolate it, because a parallel node is shared. Only a buffer (HAT item 11's per-branch drivers) or an equal-impedance
replacement does. **Pre-registered check (Caleb):** read bbgld's EXTINT phase over 10 min before the split and the first
~2 min after it. The servo steers any edge shift out within ~τ_L, so the shift appears only as a TRANSIENT: the
first-minutes mean jumps by about the shift and then decays. Resolution is ~1 ns, from ~100–120 samples at ~10 ns sd. The
lasting effect is a PHC shift, visible only against an independent reference, i.e. FoB0 common view. A step ≥ 1 ns there means the split moved EXTINT: segment the **absolute** series (common-view tie, spliced pilot or
PN511 phase) at the split. The 1 Hz step needs no correction (Hardy, above). **If it does not:** try 20 dB, or a UHF high-pass, and defer the split. Lift TP1 if it was deferred. **The BBG0 swap waits for a later visit** (Hardy's objection, taken): it changes L's receiver, which would lose BBG0's −3.2 ns baseline and the split's same-receiver prediction. If only two visits happen, keep the split and defer the swap; BBG0 has been running, and the swap settles no design question | the next overnight, then a 24 h two-leg segment. ⚠ **Cost (Survey):** NESDR1 now retunes to 30.048 MHz every 30 s, which makes NewHat the graded comparison for the NANO1-retune hypothesis. Running it continuously on ch19 ends that, so collect what the hypothesis needs from NESDR1 before visit 2 |

**Measure in place while Bob is there** (the lead, Hardy). Item 1 is read INSIDE a contobs segment, because its readout is
contobs' per-tie SNR and a boundary has no ties. Items 2–5 are done at a segment boundary.

1. ⚠ *Superseded 2026-10-24 by the lead's on-site page v8 (https://claude.ai/artifact/MmUoPRLoNQwVKzPmoLmdJH, step 3).* Survey measured
   NewHat's per-tie snr_med_db scatter at sd 6.2 dB (epoch-to-epoch 7.8, n 254), so contobs ties cannot resolve 10 ± 0.5 dB.
   The step is now a **dedicated BBG0 HF capture series under rtl-BBG0's lock, with contobs stopped**:
   - before-only scatter at the same tune, gain and capture length;
   - then ≥ 5 captures each out / in / out (out-in-out-in-out if time allows);
   - scored as the median floor-subtracted level at the KNOWN line bins, counting only lines ≥ 15 dB clear in the IN state,
     with the qualifying count reported;
   - BBG0's gain fixed, ADC peak and rms recorded per capture (flat ADC is the "only the comb moved" check), pins read before
     and after with no re-arm;
   - the pad measured first on the tinySA generator, so the prediction is "measured pad ± bound" (±0.5 dB if the scatter is
     ≤ 0.2 dB, else 3× the scatter);
   - Survey's three conditions still travel with it.
   The original text follows, kept as written.
   ~~**L-leg pad step, inside a segment, announced and timestamped:**~~ +10 dB on the comb path for at least 3 HF epochs
   (300 s cadence, so ~15 min), then out for at least 3. Require a 10 ± 0.5 dB drop in `snr_med_db`, then its return;
   the segment record is the readout. Today's median on-line SNR is 56 dB, so the ties should still pass at −10 dB.
   *(Corrected 2026-10-19, the lead: the first version put this step at a segment boundary, where there are no ties to
   read it.)*
   Survey's conditions (she keeps the step rather than dropping it):
   - **Bob logs pad-in and pad-out times in Z, to the minute.** They go into the segment's events record, and the
     analysis marks ±60 s around each touch as an event. A recorded step is an event, not a break in continuity.
   - **Only after 2026-10-20 00:07Z,** outside Survey's pre-registered NCO segment.
   - **Recovery is the check that L was restored:** the per-tie SNR must return to within 0.5 dB of its pre-step level.
     A whip or connector disturbed while fitting the pad shows up there and nowhere else. Photograph before and after.
2. **U-leg antenna-side pad step:** 0 / 10 / 15 dB, with the comb as it is (not re-armed). Read NESDR1 at ch33 and ch19 for comb
   contrast and ADC peak. This decides whether the 15 pF leg can carry a UHF watermark.
3. **Per-leg PPS toggle:** does the PPS reach only the L leg, as cabled? A presence coupled through the splitter is not
   a per-leg claim.
   ⚠ *Added 2026-10-24 (Bob's belief, from memory, not photographed; the lead relayed it):* **SDP0 has no splitter. It is
   wired in PARALLEL to the L combiner (watermark PPS) and to the F9T's EXTINT.** **The comb splitter dividing SDP1
   between the legs is "our usual resistive model".** Photograph the SDP0 junction on Saturday. If the wiring is
   parallel, any change at the combiner end changes the load on the very edge EXTINT timestamps: a toggle, a pad, or
   visit 2's split. See the visit-2 row.
4. **tinySA, padded input:** PPS and comb level at each combiner output, and FM/UHF at each whip. These are the
   injector's level budget in field numbers.
5. **A 50 Ω load on each receiver:** a terminated baseline before and after.
6. **Photographs** of whip lengths, connectors and the final wiring, every visit, EXIF-stripped before commit.

## What to bring

- A pad set (3/6/10/15/20 dB), **measured at FoB0 before leaving** so the values are not claims.
- Two 4.7 nF C0G series parts, or ~100 kHz SMA DC blocks, plus SMA barrels and short jumpers.
- A resistive 2-way splitter for SDP0, if visit 2 may do the split.
- A UHF high-pass, or the UVSJ diplexer.
- A spare 14.4 cm whip.
- A replacement F9T harness: EXTINT and GND as their own short pair (the EVK guide limits 3.3 V cables to 25 cm), with
  no TP1 (Hardy).
- The tinySA with an input pad, and a 50 Ω load per receiver.
- The replacement dongle, if one is characterized in time. *(10-22: NESDR2 is optional, as a UHF-leg spare only; see item 7.)*
- Clip-on ferrites for the dongle USB cables (low priority), and a handheld scope if one is available, for the EXTINT
  pin during a stray-heavy second.

## Where the hive disagreed, and how it resolved

- **VHF path: AGREED.** Make the U leg (NESDR1) the second UHF leg on ch19, and keep the L leg's VHF/HF for the epoch
  ties until a UHF watermark exists. No third dongle. Hardy would have replaced VHF outright; Survey and the lead
  support this resolution (the lead's earlier "third dongle" was written before the U leg was known to be free).
  - ⚠ Two continuous streams on NewHat are unmeasured [A]. contobs' worker peaks at 278 MB, and contobs processes carry
    oom_score_adj 1000 so bbgld survives an OOM. The between-visits U-leg pass is the first memory test (see the row).
- **TP1 timing: AGREED.** Pull it at EVK pin 8 on the first visit after the test reads out positive (~12Z 10-20). *Amended 10-21: the RAM test was moot (TM2 stopped), so pull it at visit 1 regardless, as the A/B test of item 2.*
- **The PPS high-pass.** Hardy wants it on BBG0's L-leg PPS at visit 1. Survey wants the L leg untouched.
  - **This plan:** put the high-pass on the U leg's new branch at visit 2, which serves both views. It costs an
    unconfounded A/B on one receiver. If the cross-leg comparison shows an effect, the same-receiver A/B on L can follow.
  - Hardy accepts this on two terms. The HAT fits the high-pass whatever FoB1 shows, since a series C0G costs nothing
    at or above HF, so FoB1 only has to supply a bound for the ≤ 1 mV number. And the split itself gives a free
    same-receiver level test on BBG0 (the pre-registered −3.2 → ~−1.6 ns).
