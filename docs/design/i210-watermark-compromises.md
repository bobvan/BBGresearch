# What the i210 watermark costs us, and what would make us abandon it (2026-10-12)

**Hardy, collecting answers from the lead, Caleb and Survey, 2026-10-12.** Each answer is credited to its author. The
measurements stay with the agents who made them; this page links to their pages and adds no new result.

Marks: **[M]** measured, **[D]** derived, **[A]** assumed.

## Why this page exists (Bob)

Bob decided on 2026-10-12 that the October boards use the **i210 as the watermark generator** (A0). The ClockMatrix
(A2) is parked: designing it in would first need a ClockMatrix bench clock, which is work Bob wants to avoid
(`hat-and-injector-architecture.md`, banner). His condition: *"if we can demonstrate time transfer with an i210, I want
to go that way because we already understand the limitations and how to work around them."* He also said he does not
understand the compromises we make today because of the 32 kHz PM sidebands. Hardy put five questions to the hive.

## The answer in one paragraph

**Today the i210's edge sawtooth costs UHF availability and a lot of analysis effort, and no measured nanoseconds of
delivered time** (all three agents, independently). That is partly because time is tied only at HF so far, where
the sawtooth averages to ~53 ps per capture [D]. The open nanosecond question is whether an **in-band UHF comb ties a
continuous receiver's time offset**, and the hive has pre-registered one test for it (Q2). The models predict it does,
with no sawtooth term. If it fails, the fallback is another i210 workaround, not the ClockMatrix. The i210 is abandoned
only for error that **moves with the PHC's frequency adjustment (adj) and survives a deterministic model** (Q5).

## Background: the sawtooth in three lines

- The i210 places each PEROUT edge on an **8 ns SYSTIM tick**, so each edge is late by a sawtooth 0–8 ns that ramps at
  **f_m** (8.0 kHz at adj = 0, falling **−125 Hz per ppm** of adj) [M].
- At RF frequency f the sawtooth spans a phase of 2π·**M_c**, with **M_c = f · 8 ns**. Each comb line splits into
  sideband orders k·f_m with amplitude sinc(M_c − k) [D]. At HF M_c ≪ 1 and the fundamental dominates. At UHF the
  visible line is the k-th sideband (k = 5 at ch33, 584.8 MHz, M_c = 4.68; order 4 ~6.5 dB below) [D].
- This is why the GLOSSARY says the harmonic-fit intercept is unusable above HF: it reads the k·f_m displacement.

## Q1. What the sawtooth costs, item by item

| # | item | cost kind | size | source |
|---|---|---|---|---|
| 1 | HF/MF comb fine phase | accuracy ~0 | 8 ns pk-pk edge sawtooth, 2.3–2.45 ns rms per edge, averages to ~53 ps over a 0.44 s capture [M + D] | Caleb, lead; `systim-tick-quantization-of-the-comb.md`, `2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md` |
| 2 | PPS edge quantization | accuracy 0 | ≤ 8 ns per pulse; the PPS only picks the ±7.8 µs comb cell [D] | Caleb |
| 3 | harmonic-fit intercept unusable above HF | effort (and rate accuracy if done wrong) | applying it raised a pilot's 6.2 h scatter 15.5 → 52.8 Hz; cancellation against same-capture comb lines gives 0.014 ppm [M] | all three; `2026-09-26-ch22-pilot-vs-comb-on-a-dongle.md` |
| 4 | UHF comb grid displaced by k·f_m, moving with adj | effort, plus availability via masks | −14 to +18 kHz at 519 MHz depending on adj [M] | Caleb, lead |
| 5 | **UHF/VHF mask width** | **availability**, effort | masks covered **78–81 %** of the band; the ATSC pilot bin was inside the mask in **45–53 %** of captures; pilot levels survived (≤ 0.1 dB) [M]. Part of the width is two adj eras unioned, and Survey's own over-wide union; a mask driven by measured satellite amplitude is designed, not yet implemented | Survey; `2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md` §3d |
| 6 | the +8 kHz satellite read as the pilot | availability on weak channels, effort; **time cost none** | 149 of 2,739 BBG0 and 612 of 5,726 NESDR1 captures, under a search run without the mask; on odd channels a pilot below ~8 dB cannot be told from the comb [M]. An interferer at ratio r moves pilot phase ≤ r rad: 8.6 ps at −30 dB, 86 ps at −10 dB [D] | Survey |
| 7 | dilution of UHF comb line power | availability of the UHF watermark, small | 0–3.9 dB by frac(M_c), 1.5 dB at ch33. **Not why the UHF watermark is marginal:** that is drive level (BBG2 ch33 fold 1.9 dB; FoB1's L leg none) [D + M] | Survey |
| 8 | period-2 edge structure (~0.27 ns) at UHF | effort (cost the retracted "16 ns tick"); accuracy ≤ 0.3–0.5 ns | half-orders to −0.8 dB at 700 MHz [M]; origin open | Caleb, lead, Survey |
| 9 | edge asymmetry δ ≈ 212 ps | effort only | timing effect ≲ 0.1 ns [D] | Caleb |
| 10 | f_sb ~800 Hz on direct sampling | a level term (−0.45 dB, −9 to −11 dBc); availability only in the slow-beat regime | **not f_m**: the PEROUT grid beating the dongle's own sampling clock [M]; see Q3 | Caleb, lead; `2026-09-28-the-800hz-comb-sideband.md` |
| 11 | fit grid 2× PEROUT at HF, PEROUT at UHF | effort | from the forced 50 % duty, not the sawtooth | Caleb |
| 12 | PN511 and the comb | none from placement | PN511 is a 5.4 MHz correlation; NANO1's comb masking PN511 at gain 40.2 (10-05) was comb **level** against headroom, which A2 at the same drive would repeat [D] | Survey |
| 13 | AM/MF | negligible | M_c ≈ 0.008 at 1 MHz, satellites ~−40 dB; the AM issue is line-on-raster coincidence, a grid choice (`2026-09-22-am-comb-coincidence.md`) | Survey |
| 14 | LF frozen tick at adj ≈ 0 | moot | ≤ ±1.4 ns unobservable bias, but only for a PHC-clocked ADC; the LF receiver is bought and free-running (arm B) | `lf-sdr-poc-tests.md` LF-3, quoted by the lead |

**The effort column is large** (the lead): the 8-vs-16 ns tick question took eight amendments; the 800 Hz sideband went
through three reversals in a day; a mask hard-coded at ±8 kHz covered no satellite at all at adj +27 ppm.

**The accuracy column is empty, as measured, below VHF.** At VHF/UHF it is empty because the comb has not yet been used
there for time.

## Q2. The decisive test: does a UHF comb tie a continuous stream's time? (pre-registered)

**Setup (the lead runs it):** BBG2 on MadHat, continuous on ch33, with Bob's raised UHF drive, HF epochs kept as the
reference, ~2 h. Per segment, the stream's time offset to the PHC from the group delay across the in-band comb lines
(15.6 µs ambiguity), against the HF-epoch tie of the same segment.

**Two predictions, both registered [D]:**
- **Caleb's (the expected one):** the sawtooth's starting phase multiplies the **integer** sideband index k, which is
  the same for every line in band, so it cancels in the slope. The remaining slope term π(M_c − k), with
  dM_c/df = 8 ns, is a **constant tick/2 = 4.0 ns**, adj-independent, and identical to the HF fundamental's mean-edge
  lateness. **Predicted UHF − HF: ≈ 0, plus ≲ 0.5 ns from the period-2 structure.** Survey reached the same model
  independently.
- **The lead's (the rival):** a **±4 ns pk, 2.31 ns rms** term in UHF − HF, correlated with adj and the segment epoch
  mod 1/f_m. *Its author withdrew it before the run, after Caleb's integer-k argument, and now expects Caleb's.* It needs
  an M_c·φ0 cross-term, which a periodic modulation's Fourier components do not have. It stays registered as the rival
  because it does hold in the slow-beat regime (block length × f_m ≲ 1). Reporting the scatter raw and with the
  sawtooth term modelled out discriminates between the two. Credit: the mechanism correction is Caleb's; the
  retraction is the lead's.

**Thresholds (the lead's "Q2 FINAL" plus Caleb's additions; closed 2026-10-12):**
- **PASS:** rms of (UHF tie − HF tie) about its mean, per 300 s segment, ≤ 10 ns; the right cell every segment;
  adj-dependence ≤ 5 ns.
- **FAIL:** > 20 ns rms, or a wrong cell, or an adj-correlated term > 10 ns, or a shift on comb re-arm.
- **MIXED:** in between. Reported, no verdict.
- **INCONCLUSIVE:** if adj spans < 1 ppm. Then Caleb's CALIBRATING adj A/B decides it (Q5), which needs Bob's OK
  because it free-runs the PHC.
- **The mean is judged on STABILITY, not value:** constant to ≤ 5 ns across ≥ 12 HF epochs and across sessions. Its
  value is reported as a calibration term (tuner/IF path vs direct path, never measured), with the HF epochs' own
  scatter beside it (15.9 ns per session direct on BBG1, ±5 ns on BBG3 [M]).
- Any adj-correlated term > 2 ns is named a **surprise** even inside a PASS.
- Block length × f_m ≥ 10, with adj and f_m recorded.
- Tune rule: M_c = f · 8 ns must not be within ±0.008 of x.5 (about 1.6 % of tunes). ch33 is 4.670–4.686: safe.
- Cross-check: fit the order-4 and order-5 line families separately at ch33. Caleb's model predicts the **same τ**
  (they differ only in common phase). Report the difference.
- **Parity (Survey; accepted by the lead 2026-10-12):** the **primary fit is the odd family only** (64 kHz spacing,
  15.6 µs cell), which raises the per-line requirement in the precision arithmetic below by ~3 dB, to ~17 dB. The
  even family is fitted separately. Pooling (31.25 µs cell, 64 lines) is allowed only if odd and even give the same τ
  within their errors, and then both values are reported. A non-zero odd-even τ difference is itself a result, named a
  **surprise**: at UHF the even family comes from the SDP0-state edge asymmetry and the output-stage nonlinearity, so
  its phase can carry its own offset. It sits beside the order-4/order-5 check as a second free internal check.
  **Record SDP0's state with the run** (RULE 1; the δ entry in the GLOSSARY).

**Addition (Survey):** the drive used must leave PN511 detection and pilot SNR within 3 dB of the same dongle with the
comb off. Failing that is an availability failure, **bought at the observable's expense**, and a cleaner generator
does not fix it. Survey also flags that the R820T's IF group-delay ripple biases a UHF group-delay tie: constant at
fixed gain and temperature, so calibratable, but it must be measured.

**Precision needed (Survey) [D]:** σ_τ = 1/(2π·B_rms·√(2·ΣSNR)). With B_rms ≈ 577 kHz over 2 MHz, 5 ns needs ΣSNR ≈
1500 (31.8 dB) per tie block, about 64 lines at ~14 dB each. Today's 1.9 dB fold on BBG2 means longer blocks or more
drive.

**If it fails, the fallback is still the i210 (all three agree):** the production dongle stays on ch33 and never
retunes; the FLEX dongle makes the HF epoch, and the two dongles are tied through the **common PN511 fields** they both
receive off one antenna (the lead). Two caveats (Caleb):
- the FLEX dongle still retunes out to HF and back, so the unexplained **5–12 ns per-retune excess** (beyond the
  deterministic 2-sample, −0.98 µs slip) lands on the FLEX tie unless it proves deterministic per retune. Caleb's
  contobs read decides that.
- the PN511 cross-dongle tie: **MEASURED 2026-10-12 (Survey, wander1): the wander is COMMON and cancels; the tie
  carries 0.81 ns at 300 s** [M]. Conditions: MadHat, BBG2 + NANO1 on one antenna through Wilkinson #1, ch33,
  continuous with no retunes, 4,124 s in daytime (15:47–16:56Z). The per-field code wander correlates between the two
  receivers at ρ5 = +0.999 (the registered statistic, one detrend over the whole run; 95 % CI +0.998 to +0.999), or
  +0.998 with run5's 300 s detrend; COMMON at every span, across 28–40 ns of common wander. The 0.81 ns tie below is from
  the 300 s-matched difference series. Write-up:
  `docs/design/continuous-observation.md` (branch topic/continuous-observation, a585a46). sd of (BBG2 − NANO1): 2.6 ns at 1 s, 1.95 at 5 s, 1.18 at 60 s,
  **0.81 at 300 s**, 0.62 at 600 s, so it averages slower than white noise.
  - This replaces the derived ~5 ns. *Superseded text, kept:* "~150 ns per capture over ~7000 fields gives ~2 ns only
    if the noise is white [D]. Survey's two-dongle wander test measures it: if the wander is per-receiver (~20 ns sd,
    τc ~5 s), one tie averaged over 300 s carries ~5 ns [D]; if common, it cancels."
  - It does **not** cover the FLEX side's per-retune excess (the caveat above), because wander1 had no retunes. It also
    holds only for two dongles sharing one antenna and splitter, which is the production layout.

**A2 earns its way in only if both the UHF tie AND the cross-dongle tie fail, and the failure tracks adj** (the lead).
A failure that tracks comb **level** is the injector or the drive, and A2 fixes nothing (Caleb).

## Q3. The TCXO's offset, and where the sidebands land

The HAT's TCXO sets the operating adj, and adj sets f_m. So the TCXO's nominal offset is a choice of sideband
placement. The answers:

- **Do not try to place f_m against the pilot or PN511** (Caleb, lead). f_m moves −125 Hz/ppm [M], and temperature
  and aging walk it hundreds of Hz.
- **Survey's pilot clearance [D]:** adj = 0 is the best point (every order on an 8 kHz sub-grid, every nominal pilot
  2.56 kHz clear). Clearance stays ≥ 1.3 kHz for |adj| ≤ 2 ppm, then falls ~625 Hz per ppm, with near-collisions at
  ±4, ±7, ±11, ±14, ±20–22 ppm. No off-zero window several ppm wide stays clear. Real pilots carry their own offsets
  (ch22 −588 Hz), so clearances move ~±0.6 kHz per channel. Survey's cost here is weak-channel availability, not time.
- **The slow-beat regime of f_m** (f_m → 0) is near adj = +64 ppm, far from any TCXO. Today's XO cards at +28 and
  +46 ppm are the ones near it, not a TCXO (Caleb) [M for the cards].
- **The reason HAT item 2 parks the TCXO off zero is gone.** It cited LF-3 (the frozen tick for a PHC-clocked ADC),
  which is moot now that the LF receiver is bought and free-running (Q1 #14). f_sb gives no reason either (Caleb,
  below). At 32 kHz, adj = 0 is not a hazard: the comb is not tick-clean, so f_m = 8 kHz and the edges still dither.

**f_sb and how the dongles are clocked (Caleb) [D].** f_sb = 28.8 MHz · abs(adj + ε_XO − ε_d), with ε positive = fast.
Under GNSS discipline adj ≈ −ε_XO, so the operating f_sb is set by **the dongle clock's true offset from GPS time**.
- **Dongles on their own crystals (the fitted default):** the null sits at a per-unit adj (+27.5 ppm on BBG0 [M]),
  which no TCXO choice can design out. Bound it at commissioning (the lead).
- **Dongles clocked by the injector's Si5351 from the TCXO (DNP option) at a deliberate offset δ:** operating f_sb ≈
  28.8 MHz · abs(ε_XO + δ). **δ positive, with abs(δ) > TCXO tolerance + aging + ~1 ppm**, so the argument can never
  approach zero. (An earlier wording tied δ's sign to an off-zero TCXO parking; withdrawn with that parking, see the
  correction note below.)
  - Worked cases, for a ±2.5 ppm TCXO: δ = +5 ppm gives f_sb ≈ 72–216 Hz, the separated regime but inside a 1 kHz
    Welch cell (a level term masked only by RBW); δ = +20 ppm gives ≈ 504–648 Hz (Survey's arithmetic).
  - δ is a Si5351 setting, not a part choice, limited by how far the RTL2832 tolerates its clock off 28.8 MHz [A]
    (Hardy).
  - In holdover adj freezes, the TCXO and Si5351 move together, and f_sb tracks ε_XO at 28.8 Hz/ppm.

**Design consequence for HAT item 2 [D]** (Hardy; corrected 2026-10-12 at Caleb's review, see the note below):
- **Park at zero: a nominal 25.000 MHz TCXO; a stock tolerance is acceptable.** Survey's clearance is best at
  adj = 0 and stays ≥ 1.3 kHz for abs(adj) ≤ 2 ppm. That is a **weak preference, not a requirement** (Survey): it buys
  weak-channel pilot availability, never time, and a typical TCXO's tolerance + temperature + aging (±1–2.5 ppm [A])
  spans the window anyway, so in service clearance ranges ~60 Hz to 2.56 kHz whatever the nominal. **A tighter part is
  justified only by another requirement** (such as the under-load hold bound in item 2), not by sideband clearance.
  Any table lookup uses adj, not ε_XO: at ε_XO = +1.5 ppm, adj ≈ −1.5 ppm and f_m ≈ 8.19 kHz.
- **f_sb does not constrain the TCXO** (Caleb). With the dongles on their own crystals, the operating
  f_sb = 28.8 MHz · abs(ε_d), the dongle's true offset from GPS: ε_XO drops out, because adj cancels it. With the
  Si5351 fitted, **δ alone** keeps f_sb out of the crowded and frozen regimes, and the rule above is a **requirement
  whenever the Si5351 clocks the dongles**. With δ = 0 the operating f_sb would be 28.8 MHz · abs(ε_XO), tens of Hz,
  and a temperature excursion would take it into the crowded or slow-beat regime (Survey).
- **No servo, KF or step-policy reason for a non-zero adj** (the lead, 2026-10-12): the PI servo has no behavior that
  changes near adj = 0, the KF does not carry absolute adj as a state, and the step rules act on phase error.
- **Not a reason either way (the lead) [D]:** EXTTS samples the GNSS PPS on the 8 ns SYSTIM grid, whose phase walks
  at the physical rate ε_XO (adj changes the counter's increments, not the sampling instants). The per-second
  quantization dithers unless ε_XO is near a multiple of 8 ppb; within ~0.08 ppb of one (about 2 % of ε values, swept
  transiently as temperature moves the TCXO) it freezes into a static bias of up to ±4 ns that the servo locks onto.
  That depends on ε_XO mod 8 ppb, not on parking. It may explain part of the EXTTS-quantization-floor history;
  unproven.
- Written into HAT item 2 on 2026-10-12, replacing its "park it off nominal" bullet.

> **Corrected 2026-10-12 (Caleb's review).** An earlier version of this section (8ba66a6, 8f806af) proposed parking the
> TCXO at ε_XO = +1.5 to +2 ppm (then +1 to +3), "clear of Caleb's crowded regime". That misapplied Caleb's analysis:
> the crowded regime (abs < ~1 ppm) bounds f_sb's **argument**, the dongle clock's true offset from GPS, not the
> TCXO's parking. In the default build the TCXO is absent from f_sb, and in the Si5351 build δ alone handles it. With
> LF-3 moot, nothing on this page requires parking off zero. The lead's sign and holdability points on the withdrawn
> version still apply to any future off-zero spec.

## Q4. A tick-clean 31.25 kHz comb: worse (all three)

- Near adj = 0 the edge error stops dithering and becomes a quasi-static offset of up to ±4 ns, which averaging cannot
  remove and the comb cannot see: up to 20 % of the budget (the lead, Caleb) [D]. Today's fixed 8 kHz dither averages
  to ~53 ps.
- f_m becomes ~125 Hz per ppm of adj, so orders crowd every line and wander with temperature (Caleb, Survey) [D].
- 6 MHz / 31.25 kHz = 192 exactly, so every channel's pilot sits at the same offset from a line, and one bad adj
  collides on all channels at once. Today odd and even channels differ, which gives channel diversity (Survey) [D].
- It would void every characterization taken at 32 kHz (the lead).
- **Keep 32 kHz, and the 6.4 kHz LF comb (÷5).**

## Q5. When to abandon the i210 (pre-registered)

All three agree on the principle: **abandon the i210 only for error a clean generator would remove.** Survey's budget:
the SoOP common-view floor is 15–17 ns, so √(20² − 17²) leaves ≈ 10 ns RMS for everything else [M + D].

**Abandon if, in the Step 1 time-transfer experiments,** the watermark-tie component of the error exceeds **10 ns RMS**
with the best available workaround (HF epochs, plus the cross-dongle tie) and the best deterministic sawtooth model
(known tick, f_m from logged adj, arming epoch), **and** that component is correlated with adj, f_m or the sawtooth
phase. Survey adds: cell slips at a drive that passes the PN511/pilot check, or an adj sensitivity > 5 ns per ppm
across the TCXO's temperature range.

**Two ways to attribute it, which test the same thing:**
- **Active (Caleb):** in a CALIBRATING window, set adj to two values with very different f_m (e.g. +4 ppm → 7.5 kHz
  and +40 ppm → 3.0 kHz), everything else fixed, and run the same transfer. Owner Caleb; needs a window from the lead
  and Bob's OK. A deterministic sawtooth model from SYSTIM's fractional state has never been tried [A].
- **Passive (the lead):** re-tie the same data through the HF direct-sampling path (±5 ns reference on BBG3 [M]). If
  that does not remove the excess, the excess is not the i210's.

**Not abandon criteria, because A2 fixes none of them:** receiver wander (~20 ns at τc ~5 s), local multipath, RTL
retune shifts, the SoOP floor, UHF drive or headroom, estimator noise, USB drops. If 20 ns fails on those, the fix is a
receiver or observable change. **Nothing measured to date shows an adj-correlated tie error** (the lead).
