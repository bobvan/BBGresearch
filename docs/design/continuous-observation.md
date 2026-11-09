# Continuous observation — the Step 1 lever

*Lead: BBGresearch. Pilot sections: Survey (co-lead). Started 2026-10-11. Status: **run5 live on BOTH hosts; run2's single-site code-minus-carrier result below; run5 two-site time transfer (2026-10-16): TDEV 11-12 ns at 2-16 min, 1.3-1.4× over duty-cycled, tie-limited.***

## The question

Step 1 of the charter asks for the limits of time transfer using SoOP. The pn511 arm today observes each channel for one
~2 s segment per 30 s slot across three channels. The radio is idle about 99 % of the time. That costs twice:

- **The clock has to bridge every gap.** The oscillator term of
  [oscillator-need-and-the-soop-floor.md](oscillator-need-and-the-soop-floor.md) is σ_y·T0, with T0 the gap between
  observations of one channel. Shrinking T0 from 30 s to ~0 removes that term for any oscillator, including the NIC XOs.
- **The data is mostly thrown away.** About 81 field syncs per channel per 30 s are observed, against the ~1,240 a continuous
  receiver gets (41.3 fields/s).

There is a third cost, and it is the one that matters most. **A carrier cannot be tracked across a gap.** The ATSC pilot is
very clean (carrier timing ~0.3 ns @1 s on the X310), but ambiguous every 1.89 ns at 530 MHz. PN511 is unambiguous to a
field but noisy (the SoOP floor, 15–17 ns in common view). That is the code/carrier pair a GNSS receiver combines with
carrier-smoothed code (a Hatch filter). The combination works only while the carrier is tracked without a break, because a
gap can hide a lost cycle.

⚠ **The pilot does not resolve absolute time** (Survey). Choosing the integer cycle needs code precision ≪ 0.9 ns, far
below PN511's. The flywheel is carrier-SMOOTHED code: the pilot carries a code-derived time forward and averages its
noise, but adds no absolute information of its own.

## Realtime vs batch is the wrong axis

What matters is **continuous vs duty-cycled sampling**, not when the arithmetic happens. A retuning receiver run by GNU Radio
has the same dead time we have; a gap-free stream processed in batches would be just as good. Our latency budget is seconds.
GNU Radio's value is a tested streaming scheduler, stock blocks and the GRC GUI. The prototype is plain numpy for the
reasons in *Architecture* below.

## Prediction, stated before run1's data

- **If PN511's per-field noise is white**, continuous observation gives ~15× more fields per 30 s, so the white part of
  TDEV falls by √15 ≈ 3.9. The per-arm 44–54 ns @30 s would become ~12–14 ns. *Derived.*
- **If the 15–17 ns floor is multipath or flicker** in the observable itself, more fields do not move it, and continuous
  observation helps only through the T0 term.
- **Code-minus-carrier on ONE receiver discriminates between these without a second site** (Survey). PN511 times and the
  pilot phase pass through the same dongle crystal, so their difference is free of the dongle's ε_scale, and the
  transmitter's code and carrier move together (ch24's +89.1 ppb and ch33's −21.7 ppb steps moved both). If that
  difference's TDEV keeps falling ∝ τ^−½ through 2–16 min, where the common-view floor sits, then the floor is not
  PN511 observation noise.

## run1 → run2 (live)

`tools/contobs.py` on NewHat (FoB1), **rtl-BBG0**:

| setting | value |
|---|---|
| channel | ch33 (Survey's pick: one reference step in days; ch24 is the deliberate step test) |
| tune | 584.809440 MHz, pilot at −0.5 MHz |
| sample rate | 2.048 MS/s |
| tuner gain | 22.9 dB (ADC peak 0.39, rms 0.12) |
| antenna | L leg, 72 cm whip |
| retunes | none |
| start | run1 02:30:37–02:36:32Z 2026-10-12; **run2 from 02:37:05Z**, 12 h to ~14:37Z (ps start time in UTC) |

Reduced live, 18 ms of CPU per 512 ms chunk:
- every field sync, as a sub-sample index and σ (median 15.4σ in the trial);
- the pilot at 2 kHz complex, phase-continuous across chunks;
- PPS edge windows;
- host time per chunk, for drop detection;
- one raw chunk every ~10 min.

The time axis is the global sample index.

**run1 was stopped after 6 min for a biased estimator (Survey, from run1's first 195 s).** The sub-sample field position was
a parabola on |corr|, and it pulled estimates toward whole samples by up to ~0.3 sample (~150 ns). The fractional parts of
the field positions clustered at 0 and 1 (histogram [1610 898 467 260 111 440 681 880 1154 1541]). The pilot exposed it:
binned by fraction, the code-minus-carrier residual ran from −257 to +108 ns. Because the field period is not a whole number
of samples, the fraction walks a full cycle every ~8 fields, so the bias looks like scatter and averages down slowly (10 s
means 95 ns against ~37 ns for white noise). run2 interpolates the complex correlation with a windowed sinc (selftest: worst
bias by true fraction 0.042 → 0.009 sample). Its fractional parts are close to flat ([476 491 485 457 311 347 449 461 463
468]), with a residual dip at 0.4–0.6 still to be sized against the pilot. run2 also keeps the 17 complex correlation lags
around every peak (`fields.c64`), so any estimator can be rerun offline. Survey's first reduction also found that
**code minus carrier cancels the dongle clock as predicted**: a warm-up curvature of 0.65 ppb/s² in both fields and pilot
fell to 0.0017 in the difference. It also showed field-only excursions with the pilot smooth: two 15 s episodes at
420–510 ns sd, detection σ unchanged.

**run2's first 168 s (Survey, 2026-10-12): the interpolation bias is gone, and the remaining scatter is peak-hopping.** In
calm 5 s windows the code-minus-carrier median is flat across fractional-sample deciles (70–85 ns, ±8 ns). The field
detector, though, picks between correlation peaks about 2 samples (~1.05 µs) apart. Measured against a running median,
6063 fields fall within ±100 ns, 558 at −1000 to −1100 ns and 310 at +1000 to +1100 ns, with nothing in between. This
comes in ~15 s episodes and accounts for most of the 402 ns per-field sd. The lags kept in `fields.c64` show the competing
peaks directly. **Cause open.** The band-limited PN511 template's own autocorrelation reaches only 0.15 at ±2 samples
(lags −4..+4: 0.08 0.10 0.15 0.50 1.00 0.50 0.15 0.10 0.08), against 0.37–0.95 observed, so the template's mask does not
make this structure. Still untested: the *received* passband (dongle IF response × the channel's spectrum) and multipath.
**Fix:** choose the peak nearest the predicted position, gated by the pilot flywheel, rather than the argmax. run2 is
reclassified offline from `fields.c64`, which keeps ±8 lags; the live gate goes into run3.

**Cause: two-path reception at FoB1, ~1 µs apart, of near-equal strength (Survey, 2026-10-12, from run1 and run2 raw).**
1. **Mean |corr| on the regular field grid** (no per-field argmax), lags −6..+6, shows two peaks 2 samples apart with a dip
   between them:
   - run1: 0.12 0.10 0.25 0.46 0.90 0.66 1.00 0.40 0.25 0.11 0.11 0.16 0.14
   - run2: 0.14 0.09 0.23 0.46 0.86 0.53 1.00 0.37 0.27 0.10 0.11 0.16 0.14
2. **The received magnitude response alone gives a shoulder, not a valley.** The template autocorrelation weighted by √PSD
   is 1.00/0.45/0.40 at lags 0..2.
3. **The received PSD has a ~13 dB in-band notch** about 0.6 MHz above the pilot. One notch per MHz is what a 1 µs echo
   produces. The R820T's DC artefact is not yet excluded; a notch that moves during a hop episode would settle it.

**Consequences:**
- **The gate must lock a CONSISTENT path, not the nearest peak.** run3 locks to the EARLIER of the pair; that it is the
  direct path is an assumption. Otherwise the site carries a 0 or ~1 µs bias set by acquisition, and common view inherits
  it. Record the locked path beside the result, like the gain.
- **The two main lobes overlap at 2.048 MS/s,** so each path's estimate is pulled by the other as the echo's phase moves.
  More bandwidth (2.4–3.2 MS/s) separates them.
- **The pilot is the same two-path sum.** Phase error ≤ asin(0.9) ≈ ±64°, ~0.3 ns at 584 MHz; fades toward −20 dB at the
  worst echo phase, which is where the slip risk lies.

**Interim reclassification of run2 (Survey, 2026-10-12; the first 15,246 fields, ~6 min; `fields.c64` rerun with a
consistent path choice).**
- **Path ratio:** two local maxima in 97.9 % of fields; the earlier path is the stronger in 32.2 %. The two are within 1 dB
  in 50.1 % of fields and within 3 dB in 86.5 %, so an argmax picker is a coin toss half the time.
- **Separation:** 2.112 samples median (1.031 µs, ~309 m excess path), IQR ±15 ns, no drift over 6 min. That fits a fixed
  reflector or a second on-channel emitter (booster/DTS) better than an aircraft. If it is a booster, "earlier = direct"
  may be wrong; the FCC record for ch33 is being checked.
- **Code minus carrier, dongle rate removed, by picker:**

  | picker | per-field sd | MAD-sd | 1 s | 10 s | 60 s |
  |---|---|---|---|---|---|
  | argmax (live) | 464 ns | 51 | 363 | 315 | 205 ns |
  | earlier path | 235 ns | 31 | 58 | 42 | **18 ns** |
  | later path | 210 ns | 28 | 74 | 56 | 27 ns |

  Locking one path gives 11× at 60 s and averages close to white. The two paths agree in rate to 0.3 ppb. The per-field
  sd is still outlier-dominated (fields where the pair merges), which is the innovation gate's job. *Measured, single
  site, 6 min; not a common-view result and not yet a time-transfer number.*

**Licence check (Survey; RabbitEars, LMS-derived, secondary):** ch33 is WMAQ-TV/WSNS-TV, fac 47905. It has a main at Willis
Tower and two auxiliaries (Hancock and Willis), with no DTS, booster or translator record. Auxiliaries are standby
licences, so a fixed reflector near FoB1 is the leading explanation for the second path. The position-free test for
simultaneous main+aux operation: a second path would appear at EVERY site, so look for one in FoB0's ch33. **Hazard for
the picker:** a main→aux switch steps every site's delay by a geometry-dependent amount, up to ~8 µs, that common view does
not cancel (`docs/reference/chicago-transmitter-sites.md`). run3 logs any whole-train step over 0.5 µs as a possible
transmitter switch, never as a hop.

**FoB0's ch33 is single-path, including at the same minutes as run2 (Survey, 2026-10-12).** The check used MadHat NANO1's
pn511 spool captures at the same tune and rate, analyzed the same way: mean |corr| on the field grid, no argmax.
- **Single path:** 7 of 7 captures since the 10-08 feed change (82–83/83 fields at 14–15σ), with the second-peak
  detector firing in 0–1 % of fields, against FoB1's 97.9 %.
- **Profile** at 02:45:16Z 10-12, lags −6..+6: 0.07 0.08 0.08 0.16 0.16 0.56 1.00 0.61 0.20 0.15 0.07 0.09 0.08. That is
  symmetric and within ~0.1 of the template's own autocorrelation.
- **Concurrent:** four of the captures fall during run2.

**Simultaneous main+aux operation is excluded at the hours tested, and FoB1's echo is local to FoB1.** Residual bound: a
second emitter could hide at FoB0 only if its delay difference there were under the ~0.5 µs main-lobe width. The
two-path handling is therefore a FoB1 receiver-site problem, with a fixed 1.031 µs separation, provided FoB1 always locks
the same path.

**What run1 cannot do: tie to the PHC.** Measured on BBG0 at UHF, read-only:
- **Comb absent.** The 32 kHz fold scores 0.3–1.0 dB, flat across rival grids, against +25.0 dB at a 30.048 MHz control.
- **PPS absent.** Folded at the half-second the fields measure, it scores 4.6σ, against 4.4/5.4/4.3σ for wrong-period
  controls (40 s at ch33). An earlier +9 to +10 dB PPS-parity reading at UHF was therefore not PPS evidence.

These bounds hold for the L leg as wired at FoB1, comb via a 20 dB pad. So run1 measures code against carrier, the
discriminating test above, and not time transfer.

## run3: HF epochs and a consistent-path picker, both hosts (live)

Bob chose option 2 below (epochs) for now, and added **rtl-BBG2 on MadHat**, sharing the TV antenna and watermark with
NANO1 through Wilkinson splitter #1 (2026-10-12 ~02:50Z).

**Measured before the start:** BBG2 at ch33 gets the pilot at 39.6 dB; the comb at UHF is marginal (1.9 dB). At 30.048 MHz
the comb is +25.2 dB and PPS parity +21.0. NANO1 stayed healthy after the split.

| | MadHat (FoB0) | NewHat (FoB1) |
|---|---|---|
| dongle | rtl-BBG2 | rtl-BBG0 |
| UHF tuner gain | 32.8 dB | 22.9 dB |
| HF tuner gain | 19.7 dB | 15.7 dB |
| start | 03:16:30Z 2026-10-12, 12 h | 03:16:31Z 2026-10-12, 12 h |

Each run holds ch33 and, every 300 s, retunes to 30.048 MHz for 10 s, keeping that raw in `epochs/`.

**What run3 changes in the logger:**
- **Tune state is classified from STREAM POSITION, not from the signal.** The first trial classified by pilot power and
  called every HF chunk UHF: at 30 MHz the comb's leakage into the 2 kHz pilot filter rivals the real pilot at UHF. The
  retune command brackets where the change lands: samples consumed plus queued, plus the 32-buffer libusb queue.
- **The path picker** locks the earliest candidate at acquisition, then takes the candidate nearest the prediction, never
  the highest. A field more than 1 sample off the prediction is flagged and not used; 20 in a row is a whole-train delay
  step.
- **Across an epoch** the field lock is carried on a fitted field step. It re-locks on the earliest path and logs the shift.

**Measured in the first epochs:**
- Every epoch carries the PHC: comb +24.9 dB, PPS parity +14 to +18 dB.
- **The PN511 field train comes back shifted by −1.78 to −1.94 µs, on both hosts.** That is about −0.95 µs per retune,
  matching bbgld's closure on MadHat (about −3.7 µs over 4 retunes), so it is a property of the RTL retune. Only the sum of
  the two retunes is observable from the field train, so how the shift divides between the retune out and the retune back
  is an uncertainty in the epoch's tie to the UHF stream. A dongle that never retunes, with a UHF watermark, avoids it
  (option 1).
- NewHat: two candidates in 4,125 of 4,232 fields, and the argmax was the later path in 3,054 of them. MadHat: 17 of 3,583.

**Known flaw, next revision:** a field counts as a miss when the chosen earlier path is weak even though the later is strong,
so NewHat lost lock once and re-acquired, on the earlier path again.

**USB headroom:** both hosts show multi-second processing stalls (NewHat run2: 75 chunks over 300 ms, up to 10 s). run2,
with 32 libusb buffers, lost nothing: host time tracked the sample count to within 4 ms over 37 min, and no gap among
94,382 fields was off by more than 3 samples. run3 keeps 32.

## run2 final: code minus carrier, single site (Survey, 2026-10-12)

NewHat BBG0, ch33, 02:37:05–03:16:00Z, 96,350 fields, reclassified from `fields.c64`. Rate removed, then a 3×MAD gate
about a 41-field running median.

| picker | kept | per field | 1 s | 4 s | 16 s | 60 s | 240 s | 600 s |
|---|---|---|---|---|---|---|---|---|
| earlier path | 94.3 % | 25.6 ns | 25.0 | 23.9 | 20.1 | 13.2 | **4.0** | 2.0 |
| later path | 97.3 % | 22.4 ns | 22.0 | 20.8 | 15.5 | 8.9 | 5.3 | 4.8 |
| argmax (as run live), ungated | — | — | 305 | — | — | 136 | — | — |

The table gives the sd of block means. CMC rate **−26.0 ppb** for all three pickers. *(Corrected 2026-10-12, Survey: this
line first read −3.92 ppb, and run1's −4.1. Both are 22.3 ppb off because Survey's scratch scripts used the symbol rate rounded
to 10.762238e6 instead of 4.5e6·684/286 = 10,762,237.76 Hz. Re-reduced on the exact rate, run2 gives −26.00 ppb. The sd and
block-mean columns are unaffected, since the rate is removed first. `pn511_core` and contobs always used the exact value.)*
- **Not white at 1–60 s.** 1 s means barely beat single fields, so a ~20 ns wander dominates there. The likely source is
  the inter-path pull: two overlapping lobes 1 µs apart, the pull moving with the echo's phase. More bandwidth is the
  lever. ⚠ *WITHDRAWN 2026-10-12 (Survey, run5): the wander is the same size at FoB0, where ch33 has a single path, so it is
  not the echo. See* run5 two-site *below.*
- **Down to ~2–5 ns by 240–600 s.** The 600 s value rests on 3 blocks and is not a stability figure.
- **The pilot never faded** (min −3.4 dB re median) and **never slipped.** At this geometry the echo's notch is ~0.6 MHz
  from the pilot.

**Measured, single site, 37 min.** This is code against carrier through one receiver, not time transfer and not common
view. It does show that the PN511 observable, observed continuously and with a consistent path, averages well below the
15–17 ns duty-cycled common-view floor.

## run5 two-site: code minus carrier at both sites (Survey, 2026-10-12)

NewHat BBG0 (FoB1) 03:26–11:37Z and MadHat BBG2 (FoB0) 03:36–11:51Z, ch33, ~8 h each, reduced from contobs output pulled
while the runs continued. Segment boundaries are every HF epoch, NewHat's three USB drops and MadHat's startup drop: 96 and
97 segments. The gate kept 99.4 % and 99.5 % of fields. Sign convention: x is time error, CMC = x_field − x_pilot.

- **The CMC rate is the transmitter's.** Per ~300 s segment, NewHat reads −26.00 ppb (sd 0.13, Allan at 300 s 0.10) and
  MadHat −25.96 ppb (sd 0.07, Allan 0.07). Those are different dongles, BBG0 at +0.41 ppm and BBG2 at −3.20 ppm, agreeing to
  0.04 ppb. So ch33's field (symbol) clock runs 26.0 ppb off its pilot, steadily over 8 h. Either code and carrier are not on
  one reference at the ppb level, or the symbol clock is synthesized with a fixed ratio error. **Measured.**
- **No pilot cycle slips at either site,** including through the fades. The deepest event was ~−5 dB for ~20 s at
  08:35Z, at FoB0 only. Its 0.5 s means ran −3 to −6 dB, with the deepest 0.5 s chunk median at −8.7 dB, while FoB1 stayed
  flat to ±0.5 dB through the same window. FoB0's pilot envelope wanders ±2–3 dB on ~10 s scales throughout, against FoB1's
  ±0.5 dB. FoB0 is below −3 dB in 1.17 % of chunks and below −6 dB in 0.03 %. The cause is unexplained. FoB0's CMC wander is
  the same size as FoB1's, so pilot fading does not drive it. *(Corrected 2026-10-12, Survey: this line first gave MadHat's
  worst fade as −15.3 dB. That figure was the minimum of single 0.25 ms pilot samples, which is one sample's noise, not a
  fade.)*
- **The ~20 ns wander is not the echo, the transmitter or the pilot.** Within-segment CMC (offset and rate removed per
  segment), NewHat / MadHat:

| averaging | per field | 1 s | 10 s | 30 s | 100 s |
|---|---|---|---|---|---|
| sd, ns | 22.1 / 23.3 | 21.0 / 19.5 | 17.1 / 16.8 | 12.1 / 12.2 | 5.3 / 5.1 |

  - It is the same size at the two-path and the single-path site, so it is not the echo. The run2 hypothesis is withdrawn.
  - The two sites are uncorrelated: −0.013 at 1 s (n 25,957) and −0.006 at 10 s (n 2,511). So it is not the transmitter.
  - It is red noise with τc ~5 s: autocorrelation 0.81 at 1 s, 0.44–0.51 at 5 s, 0.20 at 10 s and ~0 by 20 s, at both sites.
  - The pilot-derived dongle time wanders only 6.1 / 3.7 ns at 1 s and is uncorrelated with the CMC wander (−0.006 / −0.036).
  - So the field timing itself wanders ~20 ns, independently at each site. **Derived** leading candidate (Survey): code
    multipath from weak, time-varying local scatterers. At 2 MHz bandwidth, a −20 dB echo inside the ~0.5 µs main lobe pulls
    the code by tens of ns while moving the carrier ≲0.1 rad. That is the GNSS code/carrier multipath asymmetry, and the one a
    Hatch filter removes.
  - **Decisive test, proposed, not run:** two dongles on one antenna. NANO1 runs contobs beside BBG2 on Wilkinson #1 for ~1 h.
    Correlated wander points to antenna and propagation; independent wander points to the receivers. More bandwidth is the
    other lever either way.
  - A weak 1.0 Hz line appears in the CMC spectrum at both sites (−18 dB against −26 dB at 0.5 Hz). It may be PPS leaking
    into the field correlation.
- **bbgld's per-session ch33 `station_rate` wanders ~30 ppb over 8 h** (−40 → −10 ppb on both hosts) where contobs CMC holds
  to 0.1 ppb. The noise there is bbgld's per-session ε estimate, not the station.

Still not time transfer: CMC cancels each dongle's clock. The two-site time difference against the PHC is the next reduction.
Survey's scripts (`cmc5.py`, `cmc.py`, `reclass.py`, `run2deep.py`, all on the exact symbol rate) land on this branch when
Bob clears them.

## run5 two-site time transfer against each PHC (Survey, 2026-10-16) [M]

*Pre-registered in Survey's notes before any tie or difference was computed. Amendments (the lead's review, a sign
correction) were made before any TDEV. Every post-hoc rule is stated below.*

**Data.**
- MadHat rtl-BBG2 (FoB0) and NewHat rtl-BBG0 (FoB1), ch33 continuous with HF epochs every 300 s, 2026-10-12 03:36–11:51Z.
- Tie code: `tie5.py` (per-epoch comb phase) and `tt5.py` (map and pairing). They land with Survey's reduction scripts.

**Measurand.**
- D = T_FoB1(field) − T_FoB0(field): each transmitted field's arrival against its own host's PHC.
- E = D − (e_FoB1 − e_FoB0), where e = PHC − GNSS = −`phase_ns` from bbgld's EXTINT log (tm2servo: phase = GPS tow of our
  rising edge mod 1 s). e is taken at the ties and interpolated like the map.
- **E is GNSS time transferred by SoOP, minus truth.**
- D carries a constant set by the sites' geometry. It is removed in code and never printed.

**Method.**
- **Tie, per HF epoch.** The phases of 26 odd comb lines (±0.86 MHz around 30.048 MHz, DC excluded) at a reference sample
  give the PHC time mod 15.625 µs.
  - Spectrum orientation: from the chunk-to-chunk advance (−T·ε) against the pilot's ε.
  - Line SNR 40–71 dB; phase residual ~0.008 rad; chunk scatter ~0.3 ns.
- **Retunes.** The sample count is corrected by exactly 2 samples per retune, counted.
- **Between ties.** The pilot carries the sample count to carrier time, phase-continuous within a segment. One
  PHC-minus-carrier rate ν per site comes from a periodogram over the wrapped closures. Each segment's map passes through
  both of its ties.

**Checks, in registered order.**
- **Closure ≤ 5 ns rms: FAILED.**
  - Closures are dominated by the PHCs' own wander: correlation −0.91 (FoB0) and −0.92 (FoB1) with the EXTINT change
    between the ties.
  - After removing it, 7.4 ns (FoB0) and 17.2 ns (FoB1) remain **unresolved**.
  - FoB1's residual does not follow the TM2 latency state (N-N 14.4, S-S 19.1 ns).
- **Tie-implied dongle scale minus the pilot's: PASS.** −49.29 / −49.24 ppb at the two sites.
- **Per-site PHC-minus-carrier rate: PASS.** +48.83 / +48.86 ppb, agreeing to 0.04 ppb. **ch33's carrier sits ~48.8 ppb
  from nominal against GNSS**, seen identically at both sites.

**Post-hoc rules, stated.**
- **Tie gate.** An epoch is dropped if its 4 chunks disagree by >5 ns, or its phase residual is >0.05 rad: 5/139 at FoB0,
  15/140 at FoB1.
  - Most are **35–87 ns jumps inside one 2 s epoch, cause unknown**: a PHC step, the comb, or a partial chunk.
  - Results with and without this gate agree within ~1 ns at 2–16 min.
- **Segments ending < 60 s before a drop report** are dropped. A loss of ~285 whole comb cells preceded FoB1's 03:58:53Z
  report and aliased past the wrapped closure.
- **Path-hop / mis-pair gate:** drop |D − 61 s running median| > 500 ns. This removes 0.49 % of fields, mostly FoB1's second
  path at +1.03 µs.
- **Bugs fixed before any valid TDEV:**
  - float64 Unix-epoch quantization (238 ns);
  - a chain block mis-anchored by a host-time stall.

**Result, TDEV (ns), tie gate on (off).**

| τ | 1 s | 15 s | 30 s | 60 s | 2 min | 4 min | 8 min | 16 min | 32 min |
|---|---|---|---|---|---|---|---|---|---|
| **E** | 7.4 (7.2) | 17.7 (17.0) | 18.1 (17.3) | 15.3 (14.7) | **11.4 (10.9)** | **11.2 (11.6)** | **12.4 (12.8)** | **11.3 (9.8)** | 9.7 (7.3) |
| D (PHC terms in) | 7.4 | 17.7 | 18.1 | 15.3 | 12.4 | 16.9 | 23.6 | 22.0 | 19.5 |
| E, same fields duty-cycled 2 s / 30 s | — | — | 28.6 | 24.6 | 16.1 | 14.8 | — | — | — |

Coverage: 22,492 s in 9 pieces (gated). Per-field sd of E: 46 ns.

**Verdicts, against the registered lines (≤ 10 / 10–15 / ≥ 15 ns):**
- **Propagation, 2–4 min:** 11.3 ns, **modest**. Below the tie interval this tests the pilot and CMC between ties, not the
  clocks.
- **Clock-to-clock, 8–16 min:** 11.9 ns, **modest**.
- **The prediction of 4–9 ns missed, high.**

**What it means.**
- **The same-data duty-cycled control reproduces the 15–17 ns floor on record** (14.8–16.1 ns at 2–4 min). The pipeline
  agrees with the duty-cycled number from the same fields.
- **That control uses the SAME ties, so the tie residual is common to both arms.** The 1.3–1.4× at 2–4 min is therefore
  the propagation gain of continuous observation alone. Above ~5 min, the comparison is tie-limited on both sides.
- **Subtracting the measured PHC terms halves TDEV at 8–16 min** (D 22–24 → E 11–12 ns). Two GNSS-locked servos' noise is
  a large share of any two-site number that does not remove it.
- **E's floor above ~5 min is the same size as the unresolved tie residual** (~5–12 ns per tie). The binding term is likely
  the HF-epoch tie, not the PN511 observable. *Derived.*
- **The lever is option 1:** a watermark visible at UHF on the continuous leg, so there are no retunes and no epoch ties.
  The FoB0 rebuild plan now requires it on both continuous legs.
- **The 15–30 s hump** (17–18 ns) is the site-local field wander already measured in run5's CMC (~12 ns at 30 s per site),
  independent across sites.

*Measured, one night, one channel, two sites. Not yet repeated.*

> ⚠ **WITHDRAWN 2026-11-09 (Survey, from Caleb's measurement), the block below.** On kept HF epochs from both tie dongles
> there is **no SDP0 level step** (step_t 0.8–2.0). The `sdp0_rise_sample` that tie5 and contobs_tie report sits at the
> epoch start: the fold's first bin plus the code's +200-sample offset, at a ~16-sample power dip that looks like the retune
> transient. The real PPS edges are visible instead as single-sample impulses, 33–36 dB on NewHat BBG0, at half-second
> spacing, within ±0.5 µs of comb phase 0, and tie5's rise does not track them [M, Caleb, two NewHat epochs]. So the
> "scatter about the tau-predicted position" below most likely measures **where the retune lands relative to the comb**,
> not the PPS. **"0 of 941 ties picked a wrong cell" is therefore NOT evidence about the cell at all**, and is withdrawn.
> Whether run5's integers were right is OPEN. The TDEV above is a relative statistic, so a constant mislabel would not move
> it, but a varying one would. The lead's reducer is replaying rise-vs-epoch-start over all ties to settle the attribution.
> The block is kept as written because it was sent to peers.
>
> **ADDED 2026-11-08 (Survey, post hoc; Caleb asked for it on record): no tie picked a wrong cell, but the margin was thin.**
> - **How the cell is resolved:** the SDP0 transition, located as a step in the comb's envelope, picks each tie's 15.625 µs
>   cell. Its position about the tau-predicted value scatters far more than its 977 ns bin:
>   - run5: sd 1.62 µs (NewHat) and 1.81 µs (MadHat); max 6.92 and 3.27 µs;
>   - the live contobs rows, 10-29..11-08: NewHat 941 ties, sd 1.64 µs, **max 7.48 µs** against the 7.81 µs half-cell;
>     MadHat 81 ties, max 4.45 µs.
> - **[M] 0 of 941 NewHat and 0 of 81 MadHat live ties, and none in run5, exceeded the half-cell**, so the two-site TDEV above
>   does not rest on a slipped integer. The closest came within 0.33 µs of a wrong cell.
> - **Likely cause [D]:** tie5 and contobs_tie fold the envelope on a NOMINAL 1 s in dongle samples, ignoring the dongle's eps,
>   and threshold the edge at the median. A fix is with Caleb: fold at the eps-corrected period, with a sign test that fires,
>   and time the edge by a fit with a per-tie σ.
> - Rows and script: `NOTES/run5-sdp0-scatter/`, gt ~/survey_contobs_ties/.

## Wander test: two dongles on one antenna (pre-registered by Survey, 2026-10-12, before any data)

**Question.** Is run5's ~20 ns, τc ~5 s field-timing wander made in each receiver, or common to everything upstream of the
Wilkinson? Bob approved the run.

**Setup.** MadHat, NANO1 and BBG2 on Wilkinson #1, both running contobs on ch33 under bbgld leases, starting together,
~1 h. **HF epochs are DISABLED** (`--epoch-every 0`), for three reasons:
- aligned retunes would put the same transient into both series, a correlation built in by construction;
- a dongle tuned to 30 MHz on one Wilkinson port could leak into its partner;
- with epochs off the run is one segment, so wander slower than 300 s is visible too.

To record with the run: both applied gains, MadHat's SDP0/SDP1 at the start, the
start time per dongle, and any revoke. *(Port mapping dropped 2026-10-12: Bob says the Wilkinson's two output ports are
indistinguishable, a symmetric device, so a difference between them would take a hard look to find. The verdict is
symmetric in the two dongles anyway.)*

**Analysis.** Done offline, with nothing running on MadHat during the run.
- Per dongle, CMC per field on the exact symbol rate and the measured-mix pilot.
- far/relock fields dropped, a 3×MAD gate about a 41-field running median, then a linear detrend over the common span.
- **Primary statistic:** ρ5, the zero-lag correlation of 5 s block means between the two dongles. **Secondary:** 1 s blocks.
- **Null:** the same ρ with one series shifted ±60…600 s in 30 s steps, about 30 lags. Expected null sd ≈ 0.05
  (N_eff ≈ 360).

**Decision thresholds on ρ5, fixed now:**

| ρ5 | verdict | meaning |
|---|---|---|
| ≥ 0.6 and above every shifted-lag value | **COMMON** | >60 % of the wander is shared: upstream of the split or in the shared host |
| ≤ 0.2, with the 95 % CI excluding 0.4 | **RECEIVER** | each dongle makes its own |
| between | **MIXED** | report ρ5 and the shared-variance fraction; no winner called |

**Consistency checks.**
- Each dongle's own wander must reproduce ~20 ns sd at τc ~5 s. If it does not, the run is in a different regime, and that is
  said before ρ is read.
- The 1.0 Hz CMC line is tested for coherence between the two dongles. If it is coherent, the injected 1 Hz PPS becomes the
  lead suspect.

**Scope of COMMON, stated in advance.** COMMON does not prove antenna multipath. The two dongles also share the antenna,
the injected watermark (comb and PPS enter at the same Wilkinson input), and MadHat's USB, power and room. Separating
multipath from the watermark needs a follow-up run with no watermark. That run is a change notice and Bob's call.
Run5's cross-site −0.013 already excludes the transmitter.

### Result: COMMON, ρ5 = +0.999 (Survey, 2026-10-12) [M]

**Run (the lead).** MadHat, 15:47:10–16:56:26Z, both contobs started in the same second under bbgld leases
(`rtl-BBG2:12:…`, `rtl-NANO1:11:…`, returned 16:56:12/13Z, no revoke). Tool sha256 `db64b553…` for both.
- ch33, fc 584,809,440 Hz, 2.048 MS/s, `--epoch-every 0`.
- BBG2: gain 32.8 dB, crystal −3.151 ppm.
- NANO1: gain 40.2 dB (its bbgld pn511 ch33 gain), crystal −0.456 ppm.
- SDP0 `2 0`, SDP1 `2 1` (driver state).
- ~171,000 fields per dongle; 0 suspect_drop rows.
- Output: MadHat `~/contobs/wander1/`.

**Exclusions, reported first.**
- Both dongles dropped ~0.5 s at the SAME chunk (n0 32,505,856, ~16 s in). A simultaneous drop on two dongles points
  host-side (USB or load). The first 16 s are excluded; 4,124 s were analysed.
- The two series are two devices, not the index bug of 03:23Z: distinct crystals, gains and ADC levels.
- A field-wrap bug in Survey's script was fixed before any ρ was read. With no retunes the run is one segment, and BBG2's
  −3.15 ppm drifts 13 ms over it. run5's numbers are unchanged by the fix.

**Consistency check FAILED, as pre-registered.** Each dongle reads 38–41 ns sd at τc 44 s, not run5's ~20 ns at ~5 s.
The cause is the detrend span: one line over 4,124 s keeps the slow wander that run5's 300 s segments removed. With a
300 s detrend it reads 28–32 ns at τc 9 s, which is run5's DAYTIME regime (13–15Z, 36–41 ns), not its night.

**Result, by detrend span:**

| detrend | ρ5 | ρ1 | sd BBG2 / NANO1, 5 s | sd(BBG2 − NANO1), 5 s |
|---|---|---|---|---|
| one span, 4,124 s (registered) | **+0.999** | +0.998 | 38.3 / 37.4 ns | 2.0 ns |
| per 300 s (run5-matched) | +0.998 | +0.997 | 28.6 / 28.0 ns | 1.7 ns |
| per 60 s | +0.998 | +0.996 | 19.4 / 19.1 ns | 1.4 ns |

- Shifted-lag null: mean +0.045, sd 0.091, max +0.306.
- 95 % CI: +0.998 to +0.999 (Bartlett N_eff 114).
- **Verdict: COMMON under every span.** More than 99 % of the wander variance is shared between two receivers on one
  Wilkinson.

**What it means, within the registered scope.**
- The wander is upstream of the split or in the shared host.
- With run5's cross-site ρ ≈ 0, night and day, it is also SITE-LOCAL. The candidates are the antenna, feedline or local
  multipath, the injected watermark, or MadHat's host environment.
- Separating them needs a watermark-off run or a second antenna. Both are Bob's call and a change notice; neither is
  requested yet.
- It agrees with the peak-height result at MadHat (code tracks correlation-peak height, out of sample, at 21–25 ns/dB). A
  channel effect before the split moves both peaks together.

**The receivers' own contribution is the difference series:** 2.6 ns (1 s), 1.95 (5 s), 1.37 (30 s), 1.18 (60 s), 0.81
(300 s), 0.62 ns (600 s). It averages more slowly than white, with a ~0.6–0.8 ns floor.

**Consequences.**
- **The cross-dongle tie is far better than predicted.** This is the fallback on Hardy's i210 page, Q2. Survey predicted
  ~5 ns per 300 s tie if the wander were per-receiver; this pair measured 0.81 ns, because the common wander cancels. That
  is measured on two dongles sharing one antenna through a Wilkinson, so wander does not limit a flex dongle on the
  production dongle's antenna, as measured on this pair through Wilkinson #1, ch33, daytime, no retunes.
- **Averaging within one site cannot remove the wander.** A flywheel or Hatch filter on a single site's observable
  inherits it. It needs a second, independent observable: another site in common view (the wander is independent across
  sites), another channel, or a physical model. The peak-height aid removes ~42–51 % at MadHat.

**The 1 Hz SDP0-locked code step, measured in the same run (Caleb's test 3).** With one SDP0 driving both receivers:
- BBG2 +0.36 ± 0.17 ns / +0.015 dB; NANO1 +0.31 ± 0.16 ns / +0.018 dB.
- No gain dependence detected. The correlation-peak steps agree within ~20 % (se 0.0023 dB) across 7.4 dB of gain and
  8.4 dB of ADC level; the code steps agree within the larger ±70 % their size allows. So the step is PER-PATH, not
  per-receiver. With run5's flat ADC rms beside a stepping correlation peak, a gain-dependent mechanism is disfavoured at
  MadHat.
- The step had read ~0 at 13–15Z in run5, and is back at the morning's sign, small, with no sign reversal.
- **Edge-timing test (Survey, run5 MadHat 03:37–12:00Z, anchored by 6 epoch raws).**
  - SDP0's transitions were located in the sample count to ~±50–80 µs (edge-fit residuals). The implied BBG2 scale is
    −3.24 ppm, matching the pilot's −3.20.
  - A local before/after difference (±25 ms windows, so the wander cancels) puts the code step's edges within about
    ±20 ms of SDP0's transitions: peak jump −0.85 ns at +22 ms (whole night) and +3 ms (second half), 3σ, half-max span
    ~50 ms.
  - **INCONCLUSIVE:** it cannot separate SDP0 from a PPS 6.4 ms away. The +6.429 ms SDP0 offset is from the X310-era bench,
    not verified for MadHat's bbgld-established SDP0 today. If SDP0 and the GNSS PPS share an edge phase, no timing test
    can separate them.
  - The decisive test is Caleb's: move SDP0's phase. That is the lead's call and a change notice.

## run3 → run5: what broke and what changed

- **The retune shift is known and discrete.** Every tuner retune loses exactly 2 samples: −981.8 ns per retune at
  2.048 MS/s against 976.6 ns for 2 samples, to ~10–15 ns
  (`docs/measurements/2026-10-06-tuner-vs-direct-epoch-closure-bbg1.md`, Caleb). So it is corrected by counting retunes,
  not by calibrating a constant. run3's −3.64 and −3.98 samples per epoch (2 retunes) are the same effect.
- **USB drop in run3 (NewHat).** Host-minus-sample-count stepped +2.4 s and settled at a permanent +726.8 ms: ~1.49 M
  samples lost. The cause: the epoch summary's large FFT held the GIL, so the ctypes USB callback, in the same process,
  starved past the 2 s libusb queue. **Fix (run4+):** the USB reader runs in its own process and only enqueues buffers and
  obeys retune commands. The drop detector now watches the host-time FLOOR (min over 16 chunks against the 16 before);
  replayed on run3 it fires once, at 726.8 ms.
- **MadHat's pilot lost in run3** (Survey). BBG2's crystal is −3.31 ppm, so the pilot sat ~+1.93 kHz from the nominal mix,
  on the first null of the 2 kHz boxcar. **Fix (run5):** find the pilot in the first chunk and mix at its MEASURED offset
  (recorded in meta.json), and run the pilot stream at 4 kHz.
- **bbgld opened the wrong dongle on MadHat**, 03:23:30–03:31:12Z. Its rtl-NANO1 worker reopened by a stored libusb index,
  and adding and cycling BBG2 reordered the list, so it captured on BBG2 under NANO1's lock and name. pn511 eps went from
  +550 to +3,255 ppb, and the watermark read +15 dB against +47. Fixed on main (9beb769): open by serial every time, verify
  the serial read back from the opened handle, and refuse on a mismatch. MadHat pn511/watermark rows in that window are
  BBG2's and are excluded. *An index is a position, a serial is an identity* (GLOSSARY, radiolock).

| run5 | MadHat (FoB0) | NewHat (FoB1) |
|---|---|---|
| dongle | rtl-BBG2 | rtl-BBG0 |
| start | 03:36:06Z | 03:26:23Z |
| pilot mix | −498,132.1 Hz (−3.20 ppm, 53.4 dB) | −500,239.5 Hz (+0.41 ppm, 54.9 dB) |

Epochs every 300 s on both.

## Tying a continuous stream to the PHC (v2 — open)

1. **Watermark at UHF on every continuous leg.** Hardware: an injector-level question for Hardy. MadHat's NANO1 already
   sees the comb at UHF, strongly enough to mask PN511 at gain 40.2 (2026-10-05). FoB1's L leg does not.
2. **Brief HF epochs inside the stream.** Retune for ~1 s every N minutes to 30 MHz, where comb and PPS are strong. The ADC
   clock keeps running, so the sample count and PN511 timing stay continuous. The tuner's LO re-locks, so the pilot's cycle
   count does NOT survive, and the flywheel restarts every N minutes.
3. Option 1 is the design answer; option 2 is the bench workaround. The two-site run waits on one of them.

## Two-site continuous common view (next)

A second dedicated dongle on MadHat, on the same channel. MadHat's dongle splits the watermarked antenna feed with NANO1
(see *Hardware asks*). Common view of continuous PN511, against the 15–17 ns duty-cycled floor, is the Step 1 number.

## Pilot-phase reduction *(Survey — to draft)*

<!-- pilot.c64 against fields.jsonl; nominal-mix residual; per-second dongle scale beside the phase (Survey: raw ε wanders
     ±15 ppb hour to hour, common to all channels at a site) -->

## Cycle slips, steps and the flywheel *(Survey — to draft)*

<!-- slip detection; a USB drop is a forced slip and flywheel reset (cumulative sample counter, host-time residual);
     reference-step detector resetting the rate state (an 89 ppb step otherwise smears over the time constant) -->

## Architecture: numpy core, GNU Radio optional

- **The prototype is numpy on the librtlsdr async path** (`tools/rtldirect.py` lineage), which has a gap-free record on
  this bench. SoapySDR has not: 109 ms blocks were never clean against 5/5 for librtlsdr direct.
- **Measured:** full-chunk FFT correlation ran at 2× real time on a Pi 5. Direct correlation over ±64 lags at each
  predicted field runs at ~4 % of real time.
- **GNU Radio 3.10.12 is on both hosts;** gr-osmosdr only on MadHat. Its stock blocks cover the pilot PLL and the FM pilot.
  `corr_est_cc` is a PN511 candidate. The watermark recovery is ours in any framework.
- **Licensing:** GNU Radio is GPL-3.0-or-later and this repo is BSD-3. Keep the DSP cores BSD and any GNU Radio blocks thin
  wrappers in a separately licensed directory. A distributed combined work falls under GPLv3. *Not legal advice.*
- **Where it lands in bbgld is Bob's decision.** bbgld's radios produce capture files for the arm daemons. A continuous
  radio produces reduced streams instead, which changes that interface.

## Hardware asks

- **MadHat: one more dongle** for the two-site run, splitting the watermarked antenna feed with NANO1.
- **Injector: watermark at UHF on every leg that runs continuously** (v2 option 1).
- **HAT dongle count:** at least two per clock looks likely, one continuous and one for epochs and other bands. Not firm
  until run1 shows the payoff (Hardy holding).

## Confidence

Everything under *Prediction* is **derived**. The BBG0 UHF absences are **measured**, read-only, with the bounds stated.
The CPU figures are **measured** on NewHat. run1 has produced no result yet.
