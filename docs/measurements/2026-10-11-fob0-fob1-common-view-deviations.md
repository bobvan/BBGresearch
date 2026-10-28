# FoB0–FoB1 common-view stability from bbgnd's pn511 cache

**2026-10-11 · the lead · MEASURED (post-processing only) · interactive page:
https://claude.ai/artifact/153KAy7hK7Y2H14LzdK8Ci**

## What was measured

bbgnd's cache on gt (`~/.cache/bbgnd/{NewHat,MadHat}-obs-rtcm.csv`) holds every pn511 session from both clocks.

- **Span:** 10-08 20:48Z → **10-10 16:15Z, 43.5 h, 514 common slots per channel**. It starts after the callback-timed
  sample-0 fix and NANO1's real antenna.
  ⚠ **CORRECTED 2026-10-11 ~11:50Z (the lead).** This line said "→ 10-11 01:55Z, ~53 h, ending at NewHat's
  glitch-correction deploy". That was wrong: `tools/cvdev.py` hard-codes T1 = 1791648900 = **10-10 16:15Z**, and every
  number on this page came from that run (re-computed: ch19 ADEV 4.52e-10 and TDEV 62.6 ns at 240 s, n = 510).
  By luck the real end sits 30 min before MadHat began free-running (10-10 16:44:39Z,
  `2026-10-11-madhat-x20p-tacc-1us-free-run.md`). Run to 01:55Z, the span includes 9 h of free-run, which gives 33
  wrapped steps and a ch19 TDEV of ~730 ns at 240 s. So the published numbers stand, but the stated span and its reason
  did not.
- **Series:** for each channel, **D = y_NewHat − y_MadHat** per 240 s slot.
- **D includes:** NewHat's PHC − MadHat's PHC, plus per-site receive terms, plus a geometry constant.
- **D is not a free-running clock.** Both PHCs are GNSS-steered, so the deviations are **link noise plus the
  difference between the two GNSS servos** (Caleb).

## Results

| series | ADEV 240 s | TDEV 240 s | TDEV ~1 h | TDEV ~6 h | ADEV ~15 h |
|---|---|---|---|---|---|
| ch19 | 4.5e−10 | 63 ns | 22 ns | 21 ns | 2.7e−12 |
| ch33 | 1.0e−9 | 144 ns | 53 ns | 59 ns | 6.0e−12 |
| inverse-variance weighted (0.84 ch19) | 5.1e−10 | 70 ns | 26 ns | 27 ns | 3.1e−12 |

- **ADEV** falls roughly as 1/τ, i.e. white phase noise.
- **ch19's TDEV** levels off at **~20–25 ns** from about 1 h.

## Method

- **Station drift.** MadHat's sessions start 15 s late at :00, :20 and :40, so each station's drift times the
  start-time difference must be removed. That uses the **unaliased** rate: +92.85 ns/s on ch19 and +22.82 ns/s on ch33,
  on which the two sites agree to 0.07 ns/s. It is chosen as the alias that flattens D; the wrong one adds 911 ns per
  late session (CLAUDE.md, *fit a RATE from a WRAPPED observable*).
- **Unwrapping.** D is unwrapped slot to slot; no step exceeds a quarter cell (0 of 514 per channel).
- **Estimators.** ADEV (overlapping) and TDEV (from m-averaged phases) skip any term that touches a missing slot.
- **Code:** `tools/cvdev.py`.

## ch24: excluded here, but NOT because the sites see different clocks (⚠ CORRECTED 2026-10-11, Survey)

**The original claim, kept for the record.** The two sites see different ch24 drift (+13.2 against −9.8 ns/s) and no
alias flattens D, *"so FoB0 and FoB1 are timing different ch24 clocks"*.

**That inference is RETRACTED.** Survey measured it from the same logs (`2026-10-11-rf24-reference-switches-between-two-states.md`
on docs/run6):
- ch24 is **one transmitter** whose reference **switches between two states**, at ~−90 and ~+10 ppb. station_rate is
  bimodal at both sites.
- In 569 shared slots both sites are in the same state **93 %** of the time (51 % if independent), in runs of hours.
- The pilot steps with it, by ~+50 Hz at both sites.

My per-site medians were the two modes in different proportions; comparing medians of a bimodal mixture is the error.
ch24 should rejoin the common view once it is **segmented by state**: the pilot frequency is a clean per-session state
detector, ±10 Hz MAD against a 50 Hz step. Until then it is left out of these curves.

## Caveats

- **Uncorrected glitch.** NewHat's EXTINT glitch (two populations 16 ns apart) was uncorrected in this span, which
  inflates short-τ noise.
- **Restarts.** No step is visible at the 10-10 03:03–03:16Z bbgld restarts, but ~100 ns per-session noise hides
  anything under ~50 ns.
- **Smoothing (checked by Caleb): none.** `bbgad_pn511` builds y with the session's own ep0 ε (`fse = fs*(1 - eps)`,
  one 2 s fit). Only bbgnd's solver loads the smoothed series, and cvdev does not. τ < 1 h is therefore not biased low.
- **Part of the ch19/ch33 difference is the arm's ε placement (DERIVED, Caleb).** A ~5 ppb per-fit ε error scales with
  each segment's offset from ep0: ch19 starts ~2.7 s in, giving ~19 ns in D; ch33 starts ~7.5 s in, giving ~53 ns in D.
  - ⚠ **Corrected the same night (Caleb): this is a SMALL part of ch33's excess.** In quadrature it is only ~1/7 of
    ch33's 144 ns variance at 240 s (53² against 144²), so the excess is mostly something else: weaker detection,
    multipath, or the channel's own fit.
  - ⚠⚠ **SUPERSEDED 2026-10-11 ~12:00Z by measurement (Caleb's paired test, below): placement was ~80 % of ch33's
    240 s variance, not ~1/7.** The 5 ppb per-fit figure under-estimated the real ε error.
  - **Deployed** as the ep0/ep1 mean (deploy/2026-10-11a, 02:24Z). It should cut placement noise ~30 %, so 63 → ~62 ns
    and 144 → ~139 ns. A null on the re-run is therefore expected, not a failed fix.
  - It is the same fix as the closure-noise item.

## Post-reset span, 10-11 03:53Z → 11:39Z (MEASURED, 7.8 h)

Re-run with `bbgnd_dev.common_view` and `deviations`, the same estimators bbgnd's `/deviations` page uses, on bbgnd's
cache.
- **Start:** after MadHat's X20P hot reset and re-lock (03:52:57Z). That reset is a ~21 ns phase event for MadHat
  (Caleb), so this span is NOT spliced to the one above.
- **Also in effect on both hosts:** the ε fix (ep0/ep1 mean, 10-11 02:24Z); on NewHat, the glitch correction (01:55Z).
- **Not in this span:** NewHat's 11:00Z F9T-reset timer. It did not act (0 strays in the prior 1800 s), so there is no
  phase event at 11:00Z.
- **Coverage:** 116 of 116 slots common on every channel, 0 unwrap steps.

| channel | rate, ns/s (site medians) | ADEV 240 s | TDEV 240 s | TDEV 24 min | TDEV 56 min | TDEV 88 min |
|---|---|---|---|---|---|---|
| ch19 post | +92.76 (+27.63 / +27.68 wrapped) | 4.03e-10 | 55.8 ns | 21.4 ns | 13.3 ns | 21.0 ns |
| ch19 pre (above) | +92.87 | 4.52e-10 | 62.6 ns | 26.0 ns | 22.1 ns | 20.6 ns |
| ch33 post | +22.84 | 6.94e-10 | 96.2 ns | 38.6 ns | 35.9 ns | 51.6 ns |
| ch33 pre (above) | +22.79 | 1.04e-09 | 143.5 ns | 58.8 ns | 53.0 ns | 50.5 ns |
| **ch24 post** | **+78.98** (+13.85 / +13.90 wrapped) | 5.30e-10 | 73.4 ns | 28.3 ns | 23.1 ns | 34.2 ns |

TDEV at 88 min rests on only 72 terms (46 at 140 min). Read the long-τ post figures as bounded, not measured.

**What changed, and what that does not establish:**
- **ch33 improved most at short τ:** TDEV −33 % at 240 s and at 24 min. The ε fix predicted only a ~30 % cut in
  placement noise and ~5 ns on these curves, because placement is ~1/7 of ch33's variance (Caleb). So the ε fix does
  not explain this on its own.
- **ch19 moved less:** −11 % at 240 s.
- **Confound:** the post span is one night (03:53–11:39Z = 22:53–06:39 CDT), while the pre span is 43.5 h of
  mixed day and night. A night-only span is a different condition (traffic, temperature, multipath). Attributing the
  gain to the ε fix needs a daytime post-fix span. The level comparison of ch19 at 56 min (13 vs 22 ns) is also on
  88 vs 458 terms.
- **ch24 is common in this span.** Both sites agree on its wrapped rate to 0.05 ns/s, D has no steps, and sd is
  95 ns. So ch24 stayed in one reference state for the whole 7.8 h.
- **The ch24 alias was checked against an independent rate,** per CLAUDE.md's wrapped-rate row. The in-session
  `station_rate_ppb` medians are −67 (NewHat) and −81 (MadHat) ppb. With y's sign convention (ch19: −80/−95 ppb ↔ +92.8
  ns/s), that selects +79, not +13.9 or −51.2. That is the station's ~−90 ppb state (Survey).
- **The level of D can't be compared with the pre span.** Post means are ch19 −5793, ch33 +4044 ns; pre means are
  −5766 and +4091. Between the two spans: NewHat's glitch correction (~7 ns), the ε fix, and MadHat's ~21 ns reset
  step. ch19 moved −27 ns and ch33 −47 ns; these are not separable here.


**Paired ε test: the confound is resolved (Caleb, MEASURED 2026-10-11 ~12:00Z; `tools/cvdev.py` `PLACEMENT=ep0`,
0f16197 on `papers/calibration-writeup`).** The same post-reset observations were re-placed with the old ep0-only ε,
using y_ep0 = y_used + (eps_ppb − eps_b_ppb)·dt and dt = (sU − sA)/fs + fields·T_field/2. The identity
eps_a = 2·eps − eps_b checks against pilot-v2's logged `eps_a_ppb` to 0.001 ppb on all 420 NewHat rows. TDEV at 240 s:

| channel | ep0 placement | ep0/ep1 mean (deployed) |
|---|---|---|
| ch19 | 58.4 ns | 55.9 ns (−4 %) |
| ch33 | 125.5 ns | 96.2 ns (**−23 %**) |
| ch33 at 960 s | 53.6 ns | 41.8 ns |

- **ch33's −33 % splits in two.** 143.5 → 125.5 ns is the night: re-placed with the old ε, this night reads 125.5,
  the bottom of the pre-fix window spread (125.4–162.2 ns). 125.5 → 96.2 ns is the fix. No other ch33-specific
  change is needed to explain it.
- **This retracts the ~1/7 share estimated above.** Placement was ~41 % of ch33's variance this night, and since the
  mean placement removes only about half of placement variance, single-fit ε placement was **~80 % of ch33's 240 s
  variance**.
- **The next lever on ch33 is a better ε,** ahead of anything else: a third epoch segment, or ε smoothed across
  sessions. The per-session correction sd is 57 ns on ch33, 40 on ch24 and 23 on ch19.

**bbgnd's live `/deviations` page splices across the reset.** It drops sessions where a clock was not GNSS-good, so
MadHat's free-run is excluded. But it joins the good stretches on either side, here 10-10 11:41–16:44Z and 10-11
03:53Z onward, across MadHat's ~21 ns reset step. Over the last 24 h it shows ch19 4.8e-10 / 66 ns at 240 s, slightly
worse than either span alone. Queued fix: treat every gap in a clock's GNSS-good history as a segment boundary, and
compute deviations per segment.

## Smoothed ε across sessions, deployed 2026-10-11 12:23Z (MEASURED offline; deploy/2026-10-11c)

Bob: "go ahead with the better epsilon work".

**Why smoothing works here (MEASURED, bbgnd cache):**

| site, span | sd(ep0 − ep1) | sd of consecutive session means | predicted from fit noise alone |
|---|---|---|---|
| NewHat, pre | 19.8 ppb | 13.8 ppb | 14.0 ppb |
| MadHat, pre | 12.2 ppb | 7.9 ppb | 8.6 ppb |

The session-to-session change in the ep0/ep1 mean is all fit noise: the true ε barely moves in 240 s. So the per-session
fit noise IS the placement error. At ch33's ~8 s from ep0, it is ~80 ns (NewHat) and ~50 ns (MadHat) per session in D,
which is nearly all of ch33's TDEV at 240 s. The per-fit noise is ~14 / 9 ppb, about 2–3× the "~5 ppb" assumed earlier.

**What was chosen:** `bbgad_pn511.smoothed_eps`.
- A causal mean of the last 15 sessions' own estimates (the ep0/ep1 mean), current session included, inside 1 h.
- The history is cleared when a session departs from its median by more than 60 ppb. That catches a PHC frequency
  change: a slew, a free-run, a restart.
- The session's own estimate is used until 3 are in the history.

**Re-placed offline,** same observations, TDEV in ns at 240 s / 960 s:

| span | ε | ch19 | ch24 | ch33 |
|---|---|---|---|---|
| pre (43.5 h) | ep0 | 62.6 / 31.5 | — | 143.5 / 75.0 |
| pre | ep0/ep1 mean | 56.3 / 28.1 | — | 110.9 / 58.3 |
| pre | **smoothed** | **44.8 / 23.7** | — | **56.1 / 30.0** |
| post-reset (03:53–12:14Z) | ep0 | 61.0 / 29.2 | 99.3 / 37.8 | 132.6 / 55.2 |
| post-reset | ep0/ep1 mean (deployed then) | 56.6 / 28.3 | 76.5 / 31.0 | 102.5 / 41.3 |
| post-reset | **smoothed** | **49.0 / 26.6** | **51.0 / 23.9** | **42.6 / 22.5** |

ch33 at 240 s: ADEV 4.05e-10 (pre), 3.07e-10 (post). ch19 and ch33 now sit near each other: the excess that made ch33
look like a weaker channel was ε placement.

**Alternatives tested and rejected:**
- **A causal local linear fit:** worse at 960 s (42 vs 30 ns pre). With little real drift, the slope only adds noise.
- **The existing median-of-15 without jump reset (bbgnd's 'smooth' prep):** equal pre. Post-reset, the hour after
  MadHat's free-run was worse than no smoothing (ch33 TDEV at 3360 s: 71 vs 25 ns with the reset).
- **A centered (non-causal) mean:** an upper bound, ~same at 240 s, better at 960 s post (24 vs 22.5 ns is within
  noise). Not worth a delay.
- **Jump thresholds:** 40–80 ppb all gave the same pre result. 40 ppb started clearing on NewHat's noise. With 60, the
  pre span never reset, and MadHat reset 26 times, all inside its 10-06 CALIBRATING free-run.

**Downstream: no re-smoothing.**
- `bbgad_signet.smooth_y` and `bbgnd_txfilter.load(prep='smooth')` replaced a session's ε by the median of the previous 15
  logged values. Applied to already-smoothed ε, that adds the median's lag (~3.5 ppb, ~28 ns on ch33) instead of removing
  noise.
- Both now skip sessions from `UPSTREAM_EPS_SMOOTH_T` = 12:24:00Z on. The cutoff is set before the 12:23:40Z restarts'
  first session, on the safe side: a session in the gap would merely be left unsmoothed.

**Logging change, for anyone re-placing offline:**
- `eps_ppb` is still the ε used, now the smoothed one.
- A session's own estimate is (`eps_a_ppb` from pn511-pilot-v2 + `eps_b_ppb`) / 2.
- The identity `eps_a = 2·eps_ppb − eps_b_ppb` (Caleb's paired test) holds ONLY for rows before 12:23Z.

**Not yet shown live:** this is an offline re-placement. The live check is the next common-view span after the first hour
of history (from ~13:25Z), segmented at MadHat's 12:15Z X20P reset.

**Refinements the same day.**
- **deploy/2026-10-11d (Caleb's review).** A jump is declared only on two consecutive agreeing sessions more than 60 ppb
  off. A lone one never enters or restarts the history. Estimates more than 4 robust sd off stay out of the history.
- **deploy/2026-10-11e (Bob: event-driven clearing).**
  - bbgld keeps a PHC frequency regime id (`boot:n`), bumped on bbgld start, an executive mode change, a slew start or
    end, and a step.
  - It stamps the id on every capture sidecar beside `adj_ppb` and shows it in `/api/state`.
  - bbgad@pn511 clears its ε history when a session's regime differs from the history's. The ε-inferred two-session rule
    stays as the fallback for a bbgld that stamps nothing.
  - **Verified on NewHat:** sidecars from 13:20Z on carry `1791724556:1`. At 13:28:24Z the ACQUIRING → LOCKED transition
    (regime `:2`) cleared the history ("cleared: bbgld PHC regime -> 1791724556:2").
  - **Limit:** a pn511 session is ONE `capture_seq` command carrying one stamp, so an event inside a session is not seen
    by the regime check. A slew there is caught by the ep0/ep1 agreement gate.
  - **Cost:** every mode change clears the history, including ones that leave the frequency alone (ACQUIRING → LOCKED
    without a slew). That costs about an hour of reduced averaging after each, which is rare enough to accept.
