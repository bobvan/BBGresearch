# Two receivers, two sites, one pilot: comb-corrected ch19 frequency agrees to 0.0 ± 3.4 ppb, from a 1.1 ppm raw disagreement

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

*Caleb, 2026-10-28. Reduction only: no bench time, nothing touched on either host. Data extracted read-only by the lead.
Confidence: measured (the agreement), derived (its interpretation), assumed where marked [A].*

## Why

The calibration paper's abstract claims results "across four SDRs". The X310, BBG0 and BBG1 have results. This adds
two more units from data the live pn511 arms already record. One ATSC pilot is read by two receivers of different models
at two sites, so the transmitter's own frequency cancels in their difference, and what is left is the calibration.

## Data

`gt ~/contobs_archive/ch19cv/`, the lead's extract with its README and script. sha256 (first 16 hex):
- `ch19cv-NewHat.csv` `8afd219210763ad0`
- `ch19cv-MadHat.csv` `29b6531f2ff04c3a`

| | NESDR1 | NANO1 |
|---|---|---|
| model | NooElec NESDR SMArt v5 (R820T) | NooElec NESDR Nano 3 (R820T2) |
| site / host | FoB1 / NewHat, U leg, 12 dB whip-side pad | FoB0 / MadHat, CM-3424 out 2 |
| arm | bbgld pn511, 30 s sessions | the same |
| ch19 tune / gain | 500.809440 MHz / 8.7 dB | 500.809440 MHz / 19.7 dB |
| sample-clock scale eps (comb fit at the 30.048 MHz tuner-mode epochs, ep0/ep1) | median **−545.6 ppb** | median **+573.0 ppb** |

**Window:** 2026-10-25 00:50Z (after NewHat's comb re-arm and U-pad change) to ~20:15Z 10-28.

**Gate:** exec_mode LOCKED, zero TP1 strays within ±60 s, epoch_ok on both arms. Gated sessions: NESDR1 4,536 of 10,617
(NewHat's ~3 h stray cycle) and NANO1 6,433 of 6,433. **Same-slot pairs** (start times within 15 s): **2,598**.

## Reduction (`tools/ch19cv_reduce.py`; selftest fires a pilot read through two clocks 1.1 ppm apart)

Per session, `f_corr = (fc_hz + pilot_bb_hz) · (1 − eps)`, with eps the session's own ep0/ep1 mean. The sign convention
is the code's: true rate = fs·(1 − eps). The LO and the baseband share one crystal, so one factor scales both.

**The sign is checked by the data itself:** the two eps values are opposite in sign and ±560 ppb in size. With the
correct sign the receivers converge to within 1.2 Hz of each other; with the wrong sign they would sit 1.1 ppm further
apart.

## Result

| quantity | NESDR1 − NANO1 |
|---|---|
| uncorrected, median per pair | **−557.5 Hz = −1114 ppb** |
| **comb-corrected, mean of 41 clean hourly medians** | **+0.01 ± 1.72 Hz (se) = 0.0 ± 3.4 ppb** |
| comb-corrected, median per pair | +1.51 Hz = +3.0 ppb |
| comb-corrected, sd of hourly medians | 11.0 Hz = **22 ppb** (range −19 to +20 Hz) |
| uncorrected, sd of hourly medians | 9.9 Hz = 20 ppb |

1. **The comb correction removes a 1114 ppb disagreement between two receivers to 0.0 ± 3.4 ppb.** That is the same
   form of result as the WWV +15 ppb external-truth test, but here the reference is a second calibrated receiver on the
   same transmitter, not a caesium carrier.
2. **It does NOT reduce the hour-to-hour scatter of the difference** (22 ppb corrected against 20 ppb uncorrected).
   Individually, the corrected hourly sd is 7.1 Hz (NESDR1) and 7.1 Hz (NANO1), against 12.3 and 3.0 Hz uncorrected.
   So the correction helps NESDR1, whose attic crystal wanders, and adds ~7 Hz (14 ppb) of hour-scale noise to NANO1,
   whose crystal is quiet. The two receivers' corrected wanders are uncorrelated (√2 × 7.1 ≈ 10 ≈ the 11 Hz difference
   sd), so the added noise is per-receiver, not the transmitter. Its source is **open**. Candidates are the ep0/ep1
   comb-fit noise (ep0 − ep1 sd 7.7 / 6.4 ppb per session) and an hour-scale bias in the epoch fits. It is consistent with
   the abstract's "correction adds noise at short τ" for a long-τ instrument.
3. **Both receivers see the pilot at −139 Hz (−278 ppb) from nominal**, NESDR1 −139.74 and NANO1 −138.54 Hz. That is
   common-mode and cancels in common view. It is either the transmitter's own offset or a tune intercept common to two
   R820T boards at the same fc with 28.8 MHz crystals [A]. **Not attributed**; `fc_hz` is the integer readback, not the
   realised PLL tune.
   *Added 2026-10-28 (Survey, from osmocom librtlsdr's `r82xx_set_pll` on paper, [D], not measured):* the predicted
   COMMON tune intercept at this fc is **≈ −34 Hz (−68 ppb), ±6 Hz**. That is the realised LO +27.8 Hz high (219.7 Hz LO
   step, mix_div 4), plus the RTL2832 DDC's 22-bit IF truncation of −6.4 Hz with its sign unverified. ⚠ *(Survey, the
   same day: this assumed a 3.57 MHz IF. At 2.048 MS/s osmocom's auto-bandwidth path sets **IF 1.625 MHz**, and no
   IF × sign variant reproduces the −9.06 Hz measured below. So the −34 Hz is withdrawn as a specific intercept. Every
   variant keeps the ch19 tune intercept within ~±34 Hz, so the attribution survives only as ~~"**≥ ~100 Hz of the −139 Hz
   is the transmitter**" [D]~~ *(retracted 2026-10-29, measured below)*. Settling the model needs the INSTALLED librtlsdr (Debian 2.0.1) and rtldirect's open
   sequence read, not osmocom master. Open, and needed for no claim.)* It is shared exactly
   by identical boards at the same fc and nominal crystal, but it is only ~¼ of the −139 Hz, ~~**leaving ≈ −105 Hz
   (≈ −210 ppb) that points to the transmitter**~~ *(retracted 2026-10-29)*. The same arithmetic predicts **+39 Hz at ch24 and ch33**, opposite in
   sign, which is a consistency check if anyone reduces those channels. Caveat: the rtl-sdr-blog fork's `set_pll` should
   be checked if either host runs it. Not pursued further: the offset is common-mode, so it changes no claim.

   ⚠ ***MEASURED 2026-10-29 (Survey): the transmitter accounts for only −47 Hz; ≈ −92 Hz is INSTRUMENTAL.*** The X310
   on the GNSSDO+ 10 MHz/PPS (ref_locked 5/5), WBX A RX2 on the DB8e via CM-3424 out 1, 10 MS/s, 2 s, the line +60.7 dB
   at 0.5 Hz, reads the **ch19 pilot at −46.75 Hz (−93 ppb) from nominal**. The method checks against ch22: it reads
   **−601.97 Hz**, against −588 Hz (X310, 08-31) and −595.55 Hz (a dongle against the comb, 09-26). So of the common
   −139 Hz that both R820T boards read after comb correction, **≈ −92 Hz (≈ −185 ppb) is in the receiver path, common
   to the two boards** [M, one X310 epoch against 15 h of dongle data a day earlier; this assumes ch19's own frequency
   did not move ~90 Hz in a day, which ch22's month-scale stability makes unlikely but does not show for ch19].
   - **The on-paper models miss it by 60–80 Hz at UHF.** They predict −13.6 Hz (IF 1.625 MHz) or −34 Hz (IF 3.57 MHz).
     At 30.048 MHz the miss was ~3–10 Hz (point 2 below). A missing term that GROWS with frequency fits either a
     scale-like error that the comb correction did not remove, or an intercept proportional to the LO (a PLL-reference
     or fractional-N effect at mix_div 4). Note −185 ppb is not either board's eps, which are +573 and −546 ppb, so it
     is not a failed scale correction of one board's own crystal.
   - **More intercept points exist:** Survey's X310 truth for ch24 is −41.59 Hz and for ch33 −12.63 Hz. bbgld's pn511
     arm captures both channels on both boards, so the intercept versus fc (500.8 / 530.8 / 584.8 MHz) can be measured
     from data already taken. ~~Open.~~ *Done the same evening, below (*Intercept versus tune*).*

   **Intercept versus tune (2026-10-29, reduction only, nothing touched).** `tools/pn511_pilot_offsets.py`, run read-only
   on each host over 19:30–23:30Z 10-29, which brackets Survey's X310 captures at ~22:3xZ. The gate is LOCKED, zero TP1
   strays within ±60 s, and epoch_ok, and the frequency is comb-corrected as above. The intercept is the corrected offset
   minus the X310 truth.

   | channel, fc | X310 truth | NANO1 (MadHat, n 209) | NESDR1 (NewHat, n 219) | intercept NANO1 / NESDR1 |
   |---|---|---|---|---|
   | ch19, 500.809 MHz | −46.75 Hz | −139.53 Hz (se 0.3) | −141.47 Hz (se 0.2) | **−92.8 / −94.7 Hz** |
   | ch24, 530.809 MHz | −41.59 Hz | −61.54 Hz (se 0.3) | *−19,420 Hz: a different line* | **−20.0** / — |
   | ch33, 584.809 MHz | −12.63 Hz | −33.10 Hz (se 0.4) | −34.98 Hz (se 0.2) | **−20.5 / −22.4 Hz** |

   - **Common to the two boards to ~2 Hz at both tunes where both see the pilot.** That is two R820T models on two hosts,
     with eps +565 and −574 ppb. So the intercept is a deterministic property of the tune, as at 30 MHz.
   - **It is NOT monotone in frequency:** −93 Hz at 500.8 MHz, then −20 Hz at both 530.8 and 584.8 MHz. That rules out
     both readings above. A scale-like error would grow with frequency, and an intercept proportional to the LO would too.
     What fits is a tune-specific residual, such as fractional-N rounding at that particular LO, which can differ from one
     tune to the next by tens of Hz [A]. Survey's on-paper model predicted −34 / +39 / +39 Hz and misses all three.
   - **NESDR1 at ch24 locked onto a line 19.4 kHz below the pilot.** FoB1 likely receives a different station, or a
     stronger in-channel line, on RF 24. It is excluded and not interpreted.
   - **The ch19 outlier rests on ONE 2 s X310 capture.** ch24 and ch33 would read about −20 Hz too if the ch19 truth were
     ≈ −120 Hz instead. The dongles read ch19 at −139 Hz on both 10-28 and 10-29, so the dongle side is stable over a day.
     The truth side is not checked. **A second X310 ch19 capture would settle it**: a bench request, not urgent.
     ✓ ***Settled the same evening (Survey's reduction of the lead's 22:51Z captures; same config: DB8e alone on WBX A
     RX2, ext ref locked; gt `~/survey_x310/x310p_2tune/`).*** ch19 reads **−46.72 Hz at fc 501.0 and −46.69 Hz at
     503.0 MHz**, and ch24 reads **−41.36 / −41.33 Hz at 531.0 / 533.0 MHz**. Moving the LO 2 MHz changes nothing to
     0.03 Hz, and both repeat the 22:27:28Z capture to 0.06 / 0.26 Hz about 24 minutes later (sidecar times, Survey); this is repeatability over 24 min, not over a day. So the X310 has no
     tune-specific residual, and ch19's own offset is −46.7 Hz [M]. **The −93 Hz dongle intercept at ch19 is real**, and
     the ≈ −120 Hz alternative is excluded. The non-monotone −93 / −20 / −20 stands.
     ✓ ***A second, LO-free truth (noted 2026-10-30):*** the transmitters' PN511 field rates, GPS-referenced from warm
     bbgld sessions (the lead, `2026-10-06-fob0-fob1-pn511-common-view-overnight.md`), are **ch19 −95.1 ± 4.1, ch24
     −78.8 ± 4.1 and ch33 −22.4 ± 5.0 ppb**. The X310 pilots convert to **−93.3, −78.0 and −21.6 ppb**: agreement ≤ 2 ppb,
     three weeks apart, by a method that never touches an LO. So ch19's −46.7 Hz is the transmitter's, on two independent
     methods. That is also evidence that each station's pilot and symbol clock share one reference, which is Survey's to
     report.
   - Pilots drift tens of Hz over weeks (Survey; ch22 moved ~6–14 Hz in a month). That is the uncertainty on any truth
     not taken within hours of the dongle data. Here the gap is under 3 h.
   - **For the paper (T2):** a tuner-mode correction is **measured per tune, per receiver class**, and not predicted.
     Between same-class boards at the same tune it cancels to ~2 Hz (4 ppb at UHF).
   - ⚠ *Qualified 2026-10-31 (Survey's data, `2026-10-31-airband-confirmatory-night-gyy-mdw-not-confirmed.md`):* a
     tune-specific term is **not always stable**. On BBG1 (RTL-SDR Blog V3, R820T) at its 120.3 MHz tune, two unrelated
     carriers in the same captures (JOT and the 120.625 MHz carrier, misnamed "GYY" until 2026-11-04; its identity is open) moved together by ~40 Hz overnight (correlation +0.97), while BBG1's other
     tunes held 2–3 Hz. So the term is common to every signal at that tune, and it can WANDER. The cancellation above
     (same class, same tune, same time) still holds; a correction carried across hours at one tune does not.

## Does eps track the scale the pilot sees? (added 2026-10-28, from the lead's question)

**The smoother's lag is ruled out:** correcting with bbgld's causal 1 h eps_ppb instead of the session's own fit gives
the same hourly scatter (NANO1 7.0 against 7.1 Hz; smooth − own sd 3.3 ppb per session).

**The test:** regress the hourly UNCORRECTED pilot offset on the hourly eps. If eps measured the scale that governs the
pilot, the slope would be +0.500 Hz/ppb (500.3 MHz × 1 ppb).

| receiver | hours | hourly eps sd | hourly uncorrected sd (ppb-equivalent) | slope | r |
|---|---|---|---|---|---|
| NESDR1 | 54 | 29.2 ppb | 24.6 | **+0.367** | **+0.87** |
| NANO1 | 91 | 9.1 ppb | 6.0 | **−0.241** | **−0.73** |

- **NESDR1's eps mostly tracks the real crystal** (the attic swings it by tens of ppb).
- **NANO1's eps moves OPPOSITE to what its 500 MHz pilot sees.** Fit noise alone would give r ≈ 0. A strong negative r
  means the epoch fit measures something real that is not the scale governing the UHF pilot.
- **Interpretation [A], to be tested:**
  - The epoch fit measures the ADC sample clock; the pilot's frequency is set by the tuner LO.
  - If those two references differ on NANO1 (a separate tuner reference, or different thermal pulling), eps is right for
    sample-domain TIME placement and wrong for carrier FREQUENCY correction.
  - Then the ~14 ppb hour-scale noise in point 2 above is a frequency-correction term, not a timing term.
  - The discriminating test is an ADC-domain rate against the transmitter: the hourly PN511 field interval counted in
    samples, against eps (passed to the lead, whose remit covers PN511 placement).
  - ⚠ ***REFUTED the same day by that test*** (the lead, `2026-10-28-pn511-eps-hour-scale-error-on-nano1.md`). NANO1's
    eps-corrected field rates on three independent transmitters share a 13.9 ppb common wander, anticorrelated with eps.
    The ADC clock (the field cadence) and the LO (this pilot) AGREE with each other; **eps is the odd one out, for TIME as
    well as frequency.** Its MEAN is right (the common-view convergence above to 0.0 ppb), but its hour-scale variation is
    wrong by ~0.10 × the PHC's adj. The ADC-versus-LO hypothesis is withdrawn.
  - Whether NANO1's R820T2 is clocked from the RTL2832's 28.8 MHz is not in the record.

## The R820T tune intercept MEASURED at the 30.048 MHz epoch (added 2026-10-28, Survey's suggestion)

At HF the comb's fundamental dominates its sidebands (n ≈ 940, so M·f_m is negligible), and the harmonic-fit intercept
IS the tune offset. The capture set is the 12 retained ep0/ep1 captures in the lead's `raw/`: three session pairs,
10-27 23:36Z to 10-28 14:04Z, both hosts LOCKED and stray-free, tuner mode, gain 19.7. Each capture is a 2 s FFT
(0.5 Hz bins, Hann, parabolic peak) of 26 odd comb lines within ±0.86 MHz, with the fit residual **0.01 Hz** on every
capture.

**The crystal's scale is removed from the intercept:** in tuner mode the LO shares the crystal, so the intercept carries
`fc·ε` (±17 Hz here), and that term is subtracted.

| | captures | slope − 1 | tune intercept, net of `fc·ε` |
|---|---|---|---|
| NANO1 (FoB0) | 6 | +562 to +568 ppb (matches its eps, +573) | **−9.09 ± 0.09 Hz** |
| NESDR1 (FoB1) | 6 | −571 to −527 ppb (matches its eps) | **−9.02 ± 0.10 Hz** |

1. **The tune intercept is COMMON to the two boards to 0.07 Hz**: two models, two hosts, crystal scales 1.1 ppm apart,
   15 h. It is deterministic, as a fractional-N plus DDC truncation should be. That MEASURES the "shared R820T intercept"
   kind that point 3 above could only assume.
2. **Survey's on-paper prediction was −5.7 Hz** (DDC −6.4 if the IF register truncates, PLL +0.73), or +7.1 with the
   other DDC sign. *(At the corrected 1.625 MHz IF it is +1.19 Hz, further off; all four IF × sign variants miss.)* **The measurement, −9.06 Hz, matches neither: it is 3.4 Hz beyond the truncating case.** So the paper
   arithmetic is incomplete. Candidates are the IF value the driver actually programs, or the fork's `set_pll` rounding.
   **Open**; the measured number stands either way.
3. So T2's tuner-mode row can quote a MEASURED intercept at this tune (−9.06 Hz at 30.048 MHz on two R820T boards), and
   the ch19 −34 Hz prediction stays [D] with a known ≥ 3 Hz modelling gap. *(2026-10-29: at ch19 the gap is ~60–80 Hz,
   MEASURED against the X310 (point 3 above). At UHF the intercept is NOT predicted by the r82xx/DDC arithmetic.)*

## Estimator check on identical captures (added 2026-10-29)

The lead's amended eps page attributed an adj-coupled error to bbgad's frequency-fit `comb_epoch`. I tested that
read-only on MadHat. Tools: `tools/ce_variants.py` and `tools/ce_phase.py`. Data: BBG2's kept epochs from segment
20261023T150434Z, and NANO1's kept ep0 captures.

- **The search window and weighting change nothing.** ±400 Hz and ±40 Hz (centred on each line's predicted position),
  unweighted and SNR-weighted, give identical slopes on both receivers. ±10 Hz fails outright. So no feature inside the
  window is pulling the lines.
- **BBG2's "20 ppb, −0.122·adj, r −0.64" came from ONE epoch:** the segment's first, at ~15:05Z 10-23, ~90 ppb off the
  rest. **Both** estimators see it (bbgad 3271 against ~3180 ppb; contobs's live tie −3.266 against ~−3.183 ppm), so it
  is a real start-up point, not an estimator artefact. Without it (19 epochs):

  | estimator | sd | slope vs adj | r |
  |---|---|---|---|
  | bbgad frequency fit | 4.6 ppb | +0.023 | +0.37 |
  | contobs live tie (phases, pilot-NCO prior) | 2.9 ppb | +0.016 | +0.40 |
  | frequency fit − live tie | **2.4 ppb** | +0.007 | +0.22 |

  **On identical captures the frequency fit and the phase tie agree, and BBG2 is clean.** The estimator is exonerated.
  NANO1's 92-hour hourly result (the lead's page, before its amendment) is again the only evidence, and stands as
  NANO1-specific.
- ⚠ **A control that controlled nothing, caught:** my first phase rerun gave the tie the frequency-fit eps as its prior,
  and `tie_epoch`'s eps_tie inherits its prior. It reproduced the coupling for that reason alone. The valid comparison
  uses the live ties' independent pilot-NCO prior.
- NANO1's kept ep0 set cannot test it: 11 of 19 captures cluster at 20:55–21:04Z 10-28, around MadHat's contobs restart
  (21:00:56Z). Their eps sits ~35 ppb low and adj was rising, so a per-capture regression on that set is confounded by an
  event. The dip itself is not attributed.
- **Rule worth keeping:** drop a segment's first epoch from any eps series. One start-up point drove r −0.64 out of 20.

## The sampling-clock beat f_sb, seen in TUNER mode (added 2026-10-29)

In NESDR1's retained ep0 at 30.048 MHz (tuner mode, 25 lines averaged), the strongest near-line feature is at
**−16.5 Hz, −23 dBc**. That matches f_sb ≈ 28.8 MHz × abs(ε_d) ≈ 28.8 × 0.55 ≈ 15.8 Hz, with the PHC disciplined
(adj + ε_XO ≈ 0). It is the first sighting of f_sb in tuner mode; the GLOSSARY entry describes direct sampling only.
NANO1's ep0 shows nothing near its lines above −40 dBc within ±300 Hz. One capture per receiver, so this is a sighting,
not a law.

## Conditions that matter, and what this is not

- Two different R820T-family boards, so a deterministic PLL/DDC truncation is expected to be common and cancel. The
  near-zero difference is consistent with that but doesn't prove it [A].
- NewHat contributes only its LOCKED, stray-free hours, so the result covers 41 hours spread over 3.8 days, not a
  continuous run.
- This is a **frequency** result, not timing. It is a receiver-to-receiver consistency, not an external truth; the WWV
  result remains the external-truth test.
- For the paper it adds NESDR1 and NANO1 as units with a comb-corrected frequency result (claim register row S, the
  "four SDRs").
