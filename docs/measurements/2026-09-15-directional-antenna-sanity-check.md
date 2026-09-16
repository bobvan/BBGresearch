# Directional TV antenna: first light, and the receiver was not on its reference

**2026-09-15.** A directional TV antenna replaced the VHF dipole that had carried every X310
result since 2026-08-31. This is the sanity check before any before/after comparison: are we
hearing television on both receivers, and is the injected comb still arriving?

Both answers are yes. The check also found that **the X310 has been running on its internal
TCXO, not the lab's GPS-disciplined 10 MHz**, which puts a +1.35 ppm scale error on every
absolute frequency measured on this host — and which nearly caused this document to report,
wrongly, that the comb had stopped arriving.

## Conditions

| | |
|---|---|
| antenna | Mornixol outdoor TV antenna, "70-mile range", fitted 2026-09-15, **aimed at Willis/Hancock**. Type, gain and front-to-back are **not published by the vendor** and are not yet measured |
| X310 | WBX-120, RX2, gain **31.5 dB**, 12.5 MS/s (decimation 16, even), 0.45 s per capture, 2²² point FFT = **2.98 Hz bins** |
| X310 reference | **`internal` as found**; switched to `external` mid-session (see below) |
| dongle | RTL-SDR `BBG2`, 2.4 MS/s; tuner mode at gain 30 dB for television, direct sampling for the comb |
| comb | 32 kHz on the i210's SDP1, armed aligned 02:55:01 UTC the same day by the radio holder; **not re-armed or toggled for this work** |
| discipline | `ts2phc` holding `s2` at ±1–24 ns throughout |
| method | dual-LO spur rejection (211 kHz, non-round); pilot never placed at DC; `get_rx_freq()` for the actual LO; one streamer; 12 tune requests total |

Saturation was nil everywhere: peak |I| ≤ 0.35 on the TV slices, 0.83 at 80 MHz, and **0.000%
of samples above 0.95 of full scale** on every capture. No overflows. So these levels are not
clipped, and the gain is not yet the limit.

## 1 — Eight ATSC pilots, every one dual-LO confirmed

| ch | station | pilot SNR | dual-LO RF agreement |
|---|---|---|---|
| 22 | WLS-TV | **54.4 dB** | 2.5 Hz |
| 19 | WGN-TV | 52.6 dB | 0.4 Hz |
| 27 | — | 52.3 dB | 2.5 Hz |
| 33 | WMAQ-TV | 48.9 dB | 0.4 Hz |
| 34 | — | 48.5 dB | 0.4 Hz |
| 26 | — | 46.9 dB | 2.5 Hz |
| 10 | WTVK | 43.1 dB | 0.4 Hz |
| 9 | KPDS-LD | 26.3 dB | 0.4 Hz |

A receiver spur sits at a fixed *baseband* offset and moves in RF when the LO moves; all eight
lines held the same absolute RF across a 211 kHz LO step, to within 2.5 Hz.

## 2 — The receiver was not on its reference, and the pilots proved it

Every measured offset was **positive**, and in fractional terms they clustered hard:

| ch | offset | ppm |
|---|---|---|
| 9 | +253.20 Hz | +1.3590 |
| 10 | +259.40 Hz | +1.3489 |
| 19 | +634.67 Hz | +1.2686 |
| 22 | +108.66 Hz | +0.2096 |
| 26 | +743.45 Hz | +1.3709 |
| 27 | +770.51 Hz | +1.4052 |
| 33 | +780.70 Hz | +1.3361 |
| 34 | +804.78 Hz | +1.3633 |

**Median +1.3539 ppm, MAD 0.017 ppm.** Eight independently-referenced transmitters cannot drift
together, so a common fractional term is the receiver's own frequency scale.

Remove it and each channel returns to its own recorded character:

| ch | residual | the 2026-09-01 record |
|---|---|---|
| 9 | +0.95 Hz | −0.086 ppb — GPS-locked |
| 10 | −0.98 Hz | −0.047 ppb — GPS-locked |
| 19 | −42.72 Hz | **−46.31 Hz** |
| 22 | −593.10 Hz | **−589.14 Hz** |
| 26 | +9.19 Hz | **+8.0 Hz** |
| 27 | +28.13 Hz | **+29.1 Hz** |

Four channels reproduce their historical offsets to within 4 Hz across a fortnight, and the two
GPS-locked LPTV stations come back to ±1 Hz. That is simultaneously a **confirmation that these
are genuine pilots** — a spur does not reproduce a per-channel signature measured two weeks
earlier — and a confirmation that the common term is ours.

**Cause: `clock_source = internal`, `time_source = internal`.** No capture script on this host
sets either. +1.35 ppm is TCXO-grade, consistent with an X310 running free.

**`ref_locked` read `true` the whole time.** It reports the internal PLL locked to *whatever
source is selected*, so it is `true` on the internal TCXO as well. An indicator that is green in
both states is not a test — which is why the clock source was never questioned.

### The reference is connected; it was only never requested

Requesting `external` locked immediately, and two independent quantities confirmed it:

| | internal | external |
|---|---|---|
| WLS-TV pilot offset | +110.37 Hz (+0.2129 ppm) | **−592.97 Hz (−1.1440 ppm)** — historical −589.14 |
| comb lines vs exact 32 kHz multiples | +108.08 Hz = **+1.3525 ppm** | **−0.56 Hz = −0.0071 ppm**, spread 0.9 Hz |

The comb check is the stronger of the two, because the comb comes from the GNSS-disciplined PHC
and has no transmitter in the path: with a traceable receiver scale its lines must land on exact
multiples of 32 kHz, and they do, to **half a hertz at 80 MHz**. The +1.3525 ppm it reports on
the internal TCXO agrees with the +1.3539 ppm derived from eight transmitters — two entirely
separate routes to the same number.

**The X310 was left on `external`.** Every absolute frequency taken on this host before today,
by anyone, carries the +1.35 ppm unless its script set the source — and none does.

## 3 — The comb arrives, and the first pass said it did not

| receiver | where | odd harmonics | even (control) | discriminant |
|---|---|---|---|---|
| X310 | 80 MHz | **+34.97 dB** over local median, 32 of 32 lines > 10 dB | +15.57 dB | **+19.40 dB** |
| X310 | 545 MHz | +7.31 dB | +6.05 dB | +1.25 dB — **not detected** |
| dongle | direct sampling, 0.1–1.1 MHz | **+49 to +50 dB**, 15 of 15 lines | +29 to +31 dB | **+19 to +20 dB** |

A 50% square carries odd harmonics only, and no off-air signal preferentially lands on odd
multiples of 32 kHz, so a consistent odd-over-even **separation** across 32 lines is real evidence
of a square-wave comb — a control that a gain change cannot fake and that needs no ON/OFF toggle.

**Stated precisely, because the loose wording is the error this document elsewhere corrects:**
what is ~19 dB here is the *separation*, not the absence. The even lines lift too (+15.57 dB over
local median on the X310, +29 to +31 dB on the dongle). And the control carries a validity
condition: **both line sets must be above the noise floor**, or the "even" figure is a floor
rather than a measurement and the difference is a **lower bound on the ratio, not the ratio**.
That is why the ON−OFF discriminants of 2026-09-14 (+7.08 dB) and the same evening (+5.55 dB)
are bounds and not ratios — their even lines sat ~13 dB under the floor. **The ratio to carry
forward is the 19.4 dB measured here**, where both sets are above it.

**The first pass reported no comb anywhere, including at 80 MHz where the radio holder had
measured +7.08 dB that morning.** The detector searched within ±6 Hz of each line's nominal
frequency, and the receiver's 1.35 ppm scale error displaces an 80 MHz line by 108 Hz and a
545 MHz line by 738 Hz. **It was looking between the lines.** Corrected, the odd lines land
−0.6 ± 0.9 Hz from prediction and stand 35 dB up.

This is the project's own standing trap arriving from a new direction: *a detector that has only
ever said no is indistinguishable from a broken one.* It was caught only because the same scale
error had already been measured on the pilots — had the comb been checked first, "the comb
stopped arriving after the antenna change" is exactly the wrong conclusion that would have been
reported, and it would have looked like an RF-distribution fault.

**Confirmed by inversion after the reference was corrected.** Re-run on `external`, the comb
stands **+34.71 dB at the nominal positions** with an odd-line residual of **+0.0 Hz (spread
0.8 Hz), 32 of 32 lines** — while the +1.3539 ppm correction that had been necessary an hour
earlier now finds nothing (−1.95 dB). The correction and the reference are the same fact seen
twice, and each is wrong exactly where the other is right.

**Not detected at 545 MHz** — and the radio holder measured the absolute levels the same
evening, which upgrades this from a bound to a result. The obvious alternative (the directional
antenna raised the noise floor and depressed a ratio) is refuted by the floors themselves: the
545 MHz floor is **24 dB lower** than the 80 MHz one, so the detector is *more* sensitive up
there, not less. The comb arrives through the injector while the floor is set by antenna and
front-end noise — independent paths, which is what lets absolute levels arbitrate.

| | OFF floor | comb ON−OFF | implied line |
|---|---|---|---|
| 80 MHz | +13.3 dB | +5.73 dB | **+17.7 dB** |
| 545 MHz | −11.1 dB | +0.19 dB | **below −24.6 dB** |

Implied roll-off **> 42 dB**, against the 16.7 dB the 1/f envelope predicts over 80 → 545 MHz —
about **25 dB of excess low-pass** between the pin and the receiver. *So the comb does not reach
the UHF frequencies where the best timing observable in this project lives*, and that is a
measured fact rather than a bound.

### But the prior that framed it does not transfer, and the even-harmonic question is already settled

Two corrections from the 2026-09-08 record, neither of which either agent reached for at the
time:

**The 1.2 GHz reach was measured with a 500 kHz comb, not this 32 kHz one.** A square's harmonic
amplitude falls as 1/n and n = f_RF/f_comb, so at the *same* RF a 500 kHz comb's line stands
`20·log₁₀(500/32) = 23.9 dB` above a 32 kHz comb's. Propagating that, 2026-09-08's **+18.8 dB at
1.2 GHz becomes −5.1 dB for a 32 kHz comb** — undetectable. It was also a different receiver
(RTL-SDR through 40 dB of in-line attenuators, not a WBX at 30 dB), and a different NIC. So
"the i226 bench reached 1.2 GHz and the i210 does not reach 545 MHz" is **not** evidence about
the i210's edge rate; the two measurements never overlapped in comb frequency, receiver or path.
*The 23.9 dB is not the explanation of the 25 dB excess either* — that excess is measured within
one comb, where f_comb cancels. The two numbers being close is a coincidence worth not tripping
over.

**The even harmonics were characterised a week ago, and the fixture was ruled unfit to measure
them.** 2026-09-08 measured even-to-odd at **−13.4 to −15.4 dB at 100 MHz and +4.7 to +7.0 dB at
400 MHz** — the even harmonic *stronger* than its odd neighbour, which **duty error cannot
produce, since duty can only make evens weaker.** Receiver nonlinearity was excluded by
gain-invariance across 30 dB. The explanation recorded there is **path mismatch**: a CMOS output
driving coax through attenuators is badly mismatched, and standing waves put frequency-dependent
ripple on the comb envelope — which also explains why that document's implied rise times
scattered 0.65–1.6 ns with one point *negative*.

That document ends with a standing instruction: *"To measure duty cycle this way the path has to
be matched. Until then the even-harmonic method should not be used, and no duty figure should be
quoted from this setup."* Tonight both agents used exactly that method and proposed mechanisms
for its result — duty asymmetry, then edge asymmetry — for a quantity the project had already
ruled uninterpretable in this fixture. **A rule filed under the conditions that taught it does
not fire under conditions that look different**, which is the failure this repo added to its
claim index the same morning.

**Consequences.** Frequency-dependent envelope ripple from an unmatched path is a fourth
candidate for the 545 MHz excess, alongside the rewired distribution, the i210's edge rate and
UHF cable loss — and it is the one the existing record already supports. The scope test both
questions point at therefore needs a **matched** path, or it will characterise the fixture again.
And if the comb is wanted at UHF, **comb frequency is a lever worth up to 23.9 dB** — but
"costs nothing but ambiguity" understated it, and the ambiguity is the whole cost:

| comb | gain vs 32 kHz | ambiguity | the pulse must land within |
|---|---|---|---|
| 32 kHz | — | 15.625 µs | ±7.81 µs |
| 100 kHz | +9.9 dB | 5 µs | ±2.5 µs |
| 200 kHz | +15.9 dB | 2.5 µs | ±1.25 µs |
| 500 kHz | +23.9 dB | 1 µs | ±500 ns |

All four satisfy the divisor rule. **The binding number is the pulse, not the comb:** fringe
slips are driven by weak pulse detection (20.6% in the lowest pulse-sigma decile against 0.3%
otherwise), and pulse-edge location noise has been quoted around ±250 ns under unfavourable
conditions. At 500 kHz that is ~2× margin against the present ~30×, which converts a rare
failure into a common one. **200 kHz is the interesting point** — 15.9 dB of reach while keeping
5× margin on the worst quoted pulse noise. A design question for Bob rather than a
recommendation, and one that should be settled against a *matched* path, since the reach
measurement motivating it is currently confounded by the fixture.

## 4 — The dongle hears television, and cross-validates the X310

| ch | pilot SNR through the tuner |
|---|---|
| 19 | **57.1 dB** |
| 22 | **58.1 dB** |

Higher than the X310's figures, though the two are not comparable — different gains, bandwidths,
and integration times.

The ch19 line was confirmed off-air by stepping the requested LO over 334 kHz in three
non-round places: the baseband position moved **333,988 Hz** while the implied RF held to
**50 Hz**. A fixed-baseband spur cannot do that.

**The one apparent inconsistency resolved into a cross-check.** The dongle's implied clock error
came out +3.45 ppm on ch19 and +2.41 ppm on ch22 — 1 ppm apart, where one crystal should give
one number. The difference is **WLS-TV's own −593 Hz**, which the X310 had measured independently
against GPS an hour earlier. Predicting the dongle's ch22 reading from its ch19-derived scale
*and* the X310's transmitter offset leaves a residual of **+15.6 Hz** at 518 MHz. Two receivers
on two unrelated clocks agree about one transmitter to 16 Hz.

## What this does not show

- **No before/after.** Nothing here is comparable to the dipole-era numbers: the antenna changed,
  and so did the clock source, and the dipole-era X310 work ran with the external reference in
  place on the previous host. A comparison needs matched conditions on both arms.
- **No timing.** Detection and level only. No TDEV, no differential, no epoch.
- **Nothing about the antenna itself.** Gain, pattern and front-to-back are unmeasured and
  unpublished; "we hear eight pilots" is not an antenna characterisation.
- **Levels are single captures**, 0.45 s, not a characterisation of anything.

## Loose ends, recorded rather than explained

- **Even harmonics are present on both receivers**, 19–20 dB below the odd ones, where a 50%
  square should produce none.

  **Reconciled with the 2026-09-14 ON/OFF measurement the same evening, and there was never a
  disagreement.** That run reported odd +7.35 dB and even +0.27 dB ON−OFF. Propagating the ratio
  measured here: odd +7.35 dB is a line/noise of `10^0.735 − 1 = 4.43`, so even lines 19.4 dB
  down give `4.43 × 10^−1.94 = 0.0509`, predicting an even ON−OFF of **+0.22 dB** against the
  **+0.27 dB** measured. The even lines were in that data too, at exactly the level this result
  predicts — they sat 13 dB below its noise floor and could not have appeared whatever the truth
  was. *The two numbers are also not directly comparable:* this is line-over-local-median in a
  single capture, that was an armed/disarmed difference.

  > **CORRECTION, 2026-09-15 (same evening): both mechanisms below are refuted, by the same
  > bound.** The paragraph is kept as written because the reasoning in it is the trap, not the
  > conclusion. A duty error `d` gives even/odd `= |cos(πd)|`; a high-passed square arriving as
  > impulses `A₊` and `A₋` at the two edges gives even/odd `= |A₊ − A₋|/(A₊ + A₋)` — *both
  > bounded by 1, i.e. 0 dB*, with equality only if one edge vanishes entirely. The 2026-09-08
  > measurement of **+4.7 to +7.0 dB at 400 MHz** exceeds that bound, so neither duty error nor
  > edge asymmetry can be the general explanation. **Only path ripple survives**, because it
  > suppresses one line and lifts another independently and is therefore not bounded at all.
  > Two agents proposed two mechanisms from the same excluded family and reconciled to 0.05 dB
  > between them — agreement between two wrong models is not evidence for either.

  **Mechanism (SUPERSEDED — see the correction above): edge asymmetry in the injector path, not
  duty cycle.** The ratio implies ~3.4%
  duty error (`even/odd ≈ |cos(πd)| ≈ πΔ`), but the i210 cannot produce one — `igb` writes
  FREQOUT as an exact half-period and `PTP_PEROUT_DUTY_CYCLE` is rejected outright, so 50% is the
  only duty the part will give and no software can perturb it. The injector path is high-passed,
  so what reaches either receiver is an **impulse at each edge** rather than a square; any
  difference between the rising and falling edge — slew, amplitude, or the driver's asymmetric
  source impedance into an AC-coupled load — puts energy straight onto the even harmonics with
  the duty cycle perfectly correct, and would do so identically on both receivers, which is what
  was observed. **Open, with a decisive test named:** compare the rise and fall edges of the
  32 kHz square at the pad on a scope. This is a scope measurement, not a spectrum one.

  **The general rule this produced**, which matters more than the harmonics: *a control that
  cannot fail is not a control.* An even-harmonic "control" whose noise floor sits above the
  level it is controlling for can only ever return "absent". **State a control's detection floor,
  or "it did not move" means nothing.**

- **The RF distribution may have moved under both of us.** An 80 MHz re-run the same evening gave
  **+5.60 dB** odd ON−OFF where the morning gave +7.35 dB. Nobody has confirmed the current
  splitter arrangement, so treat cross-run level comparisons on this bench as provisional.
- **The comb sits −0.0071 ppm from exact** under the external reference. Small, but both sources
  are meant to be traceable, so it is not obviously zero.
- The R820T's programmed LO is not its synthesised LO (`rtlsdr_get_center_freq` returns what was
  requested), so the dongle cannot give an absolute RF without calibrating its actual LO — which
  is what the comb is for, and the comb is present on the dongle at ~+50 dB.

---

## Addendum, same evening: the RF path is known, and it points at the edge rate

Bob supplied the distribution: **SDP0 (1 PPS) → 3 dB pad, SDP1 (32 kHz comb) → 30 dB pad;
antenna + injected signals → 2-way resistive combiner → 2-way resistive divider → X310 and
dongle.** That removes one candidate and promotes another.

**Path ripple is now the weak candidate, not the strong one.** Resistive combiners and dividers
are flat to well past UHF and — unlike reactive ones — present a good match on every port; and a
30 dB pad shows ~60 dB of return loss looking back at the CMOS driver. There is no high-Q
mismatch left in the comb path to ring. The 2026-09-08 ripple attribution was made about a
*different* fixture (40 dB of in-line attenuators into an RTL-SDR's poorly-matched input), and
should not be carried across to this one without re-measuring.

**Which means I was wrong to tell the radio holder to drop the edge-rate candidate**, and the
correction is worth stating precisely because my objection was half right. His raw comparison —
"+18.8 dB at 1.2 GHz on the i226 versus nothing at 545 MHz on the i210" — *is* confounded by comb
frequency, and that objection stands. But the **excess over the 1/f envelope** is a
comb-frequency-independent quantity, and comparing *those* is legitimate:

| | fixture | implied edge |
|---|---|---|
| 2026-09-08, i226 | 500 kHz comb, 40 dB pad, RTL-SDR | fitted **0.9–1.0 ns** |
| 2026-09-15, i210 | 32 kHz comb, 30 dB pad, WBX | **several ns to tens of ns** (below) |

Two independent routes to the same conclusion:

**1. Absolute level.** The design note estimates a 3.3 V CMOS 50% square at **−85 dBm per line at
500 MHz**. Through 30 dB of pad and 12 dB of resistive combiner-plus-divider that is −127 dBm at
each receiver, against a −161 dBm noise floor in a 2.98 Hz bin at 8 dB NF — **+34 dB of SNR, and
it would have been unmissable.** Observed: at best a few dB over local median. **~30 dB missing.**

**2. Shape.** A trapezoidal edge adds a breakpoint at `f_k = 1/(π·t_r)`, above which the envelope
falls an extra 20 dB/decade. At `t_r = 1 ns` the knee is 318 MHz and 545 MHz sits only 4.7 dB
into it; at `t_r ≳ 5 ns` both 80 and 545 MHz are above the knee and the roll-off between them
doubles to 33.4 dB against the envelope's 16.7 dB.

The measured roll-off is **> 42 dB**, so even a fully-above-knee trapezoid does not account for
all of it — the remainder is plausibly cable and connector loss at UHF, and the fact that a real
edge falls off faster than a first-order trapezoid. **The data cannot pin `t_r`**, because the
model saturates once both frequencies are above the knee; what it does establish is that the edge
is an order of magnitude slower than the i226-era figure and is the dominant term.

**A buffer would recover ~20 dB** at 545 MHz (74LVC1G04, ~1 ns, knee ~320 MHz), which the board
design already specifies — *"edge speed is a first-order design parameter, not a detail"*. That
line was written before this measurement and is now supported by one.

### The three levers, ranked, with what the record already says about each

| lever | worth | cost | status |
|---|---|---|---|
| **comb frequency 32 → 200 kHz** | **+15.9 dB** | ambiguity ±7.81 → ±1.25 µs | no hardware; testable immediately |
| **high-pass + smaller pad** | **~+30 dB** | one capacitor; loses the comb below the corner | **already the board design decision** |
| **edge buffer** | **~+20 dB** | a part and a rework | gated on the scope trace |
| smaller pad *alone* | +30 dB on every line | **compression** | **measured bad — do not** |

**Why the smaller pad alone is the wrong lever, and why the high-pass makes it the right one.**
The comb's *total* power drives the front end into compression — 15 dB of desense on a signal
3 MHz away at 31.5 dB WBX gain, with the ADC at 2% of full scale, so this is analog compression
and not converter clipping. The comb also already runs with ~30 dB of headroom it does not need
(usable to ~20 dB per line, running at 58 dB). So dropping the pad spends dynamic range on lines
that are 38 dB too strong at VHF in order to fix UHF.

A high-pass removes the problem rather than trading against it, because the power and the signal
live at opposite ends of the spectrum. For a 32 kHz comb, **99.996% of the total power lies below
300 MHz** (everything above it sums to −43.7 dB). So a high-pass at 300 MHz plus a 0 dB pad
delivers **13.7 dB *less* total power to the front end than today while raising every UHF line by
30 dB.** The design note reaches the same place from the radiated-emissions side and names the
part: *"a single 100 pF series capacitor costs <0.5 dB at 100 MHz and nothing at UHF, but is
−30 dB at 1 MHz and −56 dB at 50 kHz … right filter, wrong instinct to pad."*

**The one thing a high-pass costs is the low-frequency rungs.** The AM and LF work uses comb lines
at 0.1–1.5 MHz, which is exactly what the filter removes — so this wants a diplexer, or the
acceptance that the UHF and MF configurations are different setups. That is a real tradeoff, not
a detail.

**A stub does not do this job.** A stub is a narrowband element — it notches or peaks at one
frequency and its odd multiples — whereas what is wanted is a broadband change to the envelope's
corner frequency. That is an active buffer.

### Correction to the addendum, same evening: both routes above are weaker than stated

The radio holder flagged a gain confound in his number; working it through, it is worse than he
put it, and it also breaks one of my two "independent" routes.

**The absolute-level route was partly circular, and that is my error.** I used **−85 dBm/line at
500 MHz** from the board design note as the "fast-edge" prediction. But that note's own pair of
figures — **−59 dBm at 100 MHz and −85 dBm at 500 MHz** — differ by 26 dB where a 1/f envelope
over a 5× frequency ratio gives 14 dB. **It already embeds ~12 dB of edge roll-off**, so it is
not an ideal-square figure at all. Using it to argue that the edges are slow assumes part of the
conclusion. A clean ideal-square value from the documented drive (a transient at 2.2 V into 50 Ω,
`docs/design/injector-level-budget.md`) is **−71.0 dBm/line at 500 MHz** — 14 dB higher — which
makes the missing amount larger but the argument no longer independent of the shape route.

**And the shape route is uncalibrated in receiver gain.** The excess compares arbitrary FFT units
at two frequencies, which assumes the WBX's conversion gain is flat from 80 to 545 MHz. It is
not, and this is the trap the RF12 occupancy work already recorded — *wideband power comparison
measures antenna response, not occupancy*. The measured floors differ by 24.4 dB, and that figure
is **conversion gain and input-referred noise mixed together**:

| if this much of the 24.4 dB is input noise | comb roll-off | excess over the 16.7 dB envelope |
|---|---|---|
| 24.4 dB | 42.3 dB | **+25.6 dB** |
| 16.0 dB | 33.9 dB | +17.2 dB |
| 8.0 dB | 25.9 dB | +9.2 dB |
| 0.0 dB | 17.9 dB | **+1.2 dB** |

**So the excess is somewhere between ~1 and ~25 dB and the anomaly may not exist at all.**

### What survives, and it is the part that matters here

**The drop in the comb's line-to-noise ratio is gain-free.** Conversion gain multiplies the line
and the noise equally, so it cancels exactly in an ON−OFF ratio:

    line/noise  80 MHz   2.741  (+4.4 dB)
    line/noise 545 MHz  <0.045  (−13.5 dB)
    drop                 17.9 dB — measured, with no gain assumption anywhere

And line-to-noise is precisely what decides the question this survey cares about: **whether the
comb can be detected and phase-measured at UHF.** It cannot — that conclusion needs no
calibration and stands unchanged. What is confounded is the *attribution*: how much of the drop
is the injector rolling off versus the noise environment improving.

### The gain-free spectral test, which does not need a scope

The holder's point that a scope trace is gain-independent is right, but "the only clean route
available" is too strong. **Terminate the receiver input.** The floor then becomes `kTB·NF`,
which is flat in *absolute* terms to the flatness of NF, and it passes through the same `G(f)` as
the comb line — so **line-over-terminated-floor at 80 and 545 MHz gives the comb's roll-off
directly, with gain cancelled.** That is the same manoeuvre as the antenna-minus-terminated
measurement that settled the RF12 occupancy question, pointed at the injector instead of the sky,
and it costs one termination and two captures.

The scope still answers what the spectrum cannot: it separates **slow edges** (deficit grows with
frequency) from **weak drive** (deficit flat with frequency). Both are i210 SDP limits and both
are fixed by a buffer, so the ranking of levers is unaffected — but the distinction decides
whether moving the comb to 200 kHz is *sufficient* or merely *helps*, since a frequency-flat
deficit is not fixed by moving the comb up.

### Two further corrections: the test as I stated it does not work, and my last piece of support is gone

**The terminated-floor test must terminate the COMBINER'S ANTENNA PORT, not the receiver input.**
As I first wrote it, it would have terminated the comb along with the sky and left nothing to
measure — the injection and the antenna share a combiner, so killing the receiver input kills
both. Terminating the combiner's antenna port with 50 Ω leaves the injector connected, removes
the off-air noise, and makes the floor the receivers' own `kTB·NF` plus the resistive network's
flat loss. Line and floor still pass through the same `G(f)`, so it cancels; NF varies a few dB
over 80–545 MHz against the 24.4 dB being removed. **One terminator, two captures**, and it
retires the widest uncertainty in this document.

It also separates the two failure modes *spectrally*, which had been assigned to the scope alone:
a **weak-drive** deficit is frequency-flat and gives a drop of exactly the 16.7 dB envelope, while
**slow edges** give more. The scope is still better — it measures `t_r` directly rather than
inferring it, and it cannot saturate the way the knee model does — but it is no longer the only
route.

**And the design note's −59/−85 dBm pair should not have been cited as support.** I offered it as
independent evidence of a growing deficit "from a source with no stake in tonight's argument".
Checking: **the pair appears nowhere in `docs/`, `hw/` or `NOTES/`** — its only home is a memory
entry, phrased derivationally ("from a 3.3 V CMOS 50% square"). And it fits a model: against an
ideal 1/n line from a 3.3 V square (fundamental +16.4 dBm) the pair implies deficits of 9.4 dB at
100 MHz and 21.4 dB at 500 MHz, which a single **`t_r ≈ 9 ns`** reproduces as 9.0 and 23.0 dB.

So it is almost certainly an assumed rise time coming back out — **the same circularity as the
absolute-level route, one level further back**, and its agreement with the ~10 ns my shape route
inferred is not two numbers agreeing but one number twice. Withdrawn as support; the memory
entry now carries a provenance warning. **Only Bob can say whether it was ever measured.** If it
was, it is the only frequency-resolved data on this injector that predates the argument, and it
becomes the most valuable number in the discussion.

---

## The terminated-port test: the control failed, and the result survives as a bound

**2026-09-15, later.** Bob terminated the combiner's antenna port and the test was run. **Its
own control failed**, so nothing here is the clean measurement that was designed — but the
failure biases in a known direction, so a bound survives.

### The control, which is the most important line in this section

| | on the antenna | "terminated" |
|---|---|---|
| ch22 WLS-TV pilot | +54.4 dB | **+40.8 dB** |

**13.6 dB down is not gone.** Off-air signal is still reaching the receiver, so the floor is not
the receiver's own `kTB·NF` and the precondition of the whole test is unmet. Either the
terminator is not on the port we think, or the disconnected antenna feed is coupling — a
resistive combiner offers only a few dB of port-to-port isolation, and a live feedline lying
beside it is a real path.

*My script printed its own verdict — "STILL ON THE ANTENNA — stop here" — and then continued and
printed the numbers anyway. It should have exited. A control that is evaluated and then ignored
is worse than no control, because the output looks the same as a passing run.*

### What the numbers say despite that

| | 80 MHz | 545.4 MHz |
|---|---|---|
| floor (arbitrary units) | +23.36 dB | +11.20 dB |
| odd lines over floor | **+36.84 dB** (32 of 32 > 10 dB) | +10.53 dB |
| even control over floor | +10.85 dB | +8.71 dB |
| **discriminant** | **+25.99 dB — real** | **+1.82 dB — not detected** |

**The +10.53 dB at 545 MHz is not a line.** The matched even control reads +8.71 dB, which is
the max-of-window bias for an 81-bin search (≈6.4 dB expected for exponential noise), and the
odd set is 1.82 dB from it. There is still no comb at 545 MHz.

**The gain confound is now partly decomposed**, which is the one thing the run did deliver:
the floor difference between 80 and 545 MHz falls from **+24.40 dB** with the antenna to
**+12.16 dB** here. So **ambient noise accounted for at least 12.2 dB** of the original figure,
and conversion gain for at most 12.2 dB.

### The bound

Treating the 545 MHz noise as if it were a line understates the roll-off. With a generous
detection bound of S/N ≤ 5 dB there:

| assumed S/N at 545 MHz | comb roll-off | excess over the 16.7 dB envelope |
|---|---|---|
| 10.53 dB (noise read as a line) | 26.3 dB | +9.6 dB |
| **5 dB (detection bound)** | **31.8 dB** | **+15.1 dB** |
| 3 dB | 33.8 dB | +17.1 dB |

**And the failed control biases the same way**: residual off-air noise inflates the 80 MHz floor,
which overstates the gain difference, which subtracts too much, which understates the roll-off.
Both errors point in one direction.

**So the excess is ≥ ~10 dB and most likely ≥ 15 dB.** That excludes the "no anomaly" end of the
earlier +1.2 to +25.6 dB bound, and it rules out a **frequency-flat drive deficit as the whole
story**, since that predicts an excess near zero. A genuine frequency-dependent roll-off is
present. How much of the remainder is drive rather than edges is still open, because that needs a
real detection at 545 MHz rather than a bound.

---

## After removing the coax stub: 5 dB of OTA gone, and the 10 MHz comb is the elephant

**Same evening**, after a short length of antenna coax running a few inches from the terminated
combiner was removed.

### OTA pickup is down, not out

| | on the antenna | terminated | stub removed |
|---|---|---|---|
| ch22 WLS-TV pilot, over floor | +54.4 dB | +40.8 dB | **+35.6 dB** |

About 5 dB from removing the stub, ~19 dB from the whole exercise, and **35 dB of pilot still
arriving**. VHF is the same story: ch9 and ch10 still read +25.4 and +24.3 dB over floor. The
combiner is unshielded and the local signals are strong, so case and connector pickup is
plausible, but nothing here identifies the entry point — that needs the components stripped one
at a time.

### The dominant signal in every capture is the free-running rubidium

| slice | line | over local median |
|---|---|---|
| 189.397 MHz | **190 MHz, −924.5 Hz = −4.866 ppm** | **+70.63 dB** |
| | 190 MHz, −0.7 Hz — exact | +49.29 dB |
| 545.397 MHz | **550 MHz, −2677.8 Hz = −4.869 ppm** | **+61.27 dB** |
| | 550 MHz, +1.5 Hz — exact | +47.95 dB |

**The offset line is the free-running Rb and the discriminator is airtight:** −4.866 ppm at
190 MHz against −4.869 ppm at 550 MHz, agreeing to **0.003 ppm across a 2.9× frequency ratio**.
A true comb's offset scales linearly with frequency; nothing else does. It is consistent with the
−5.009 ppm measured on 2026-08-31, allowing for this unit's known day-to-day drift.

**This changes the priority of shutting it down.** At 190 MHz the Rb line stands **+70.6 dB over
the floor while the injected comb's own lines stand at +22.1 dB** — the contaminant is 48 dB
stronger than the signal the injector exists to provide. The comb's *total* power is what drives
a front end into compression (15 dB of desense measured on a signal 3 MHz away), and the Rb's
comb is far stronger than ours. So removing it is not only hygiene: it may recover front-end
headroom that the UHF comb detection actually needs.

**But it will not remove everything.** The line at *exactly* n × 10 MHz — +49.3 dB at 190 MHz,
+48.0 dB at 550 — is either the disciplined reference radiating or the X310's own spur, since the
receiver's clocks are derived from that same 10 MHz. Switching the Rb off cannot touch it, and
**the test that separates those two is a 50 Ω load directly on the receiver's RX2 input**: an
internal spur survives it and a radiated one does not.

Also present and unexplained: lines at **+4.075 ppm** and at **±13 ppm** (190 MHz), and a cluster
within a few kHz of the Rb line at 550 MHz that is most likely its sidebands.

### Comb status across the band, same run

| | discriminant (odd − even) | |
|---|---|---|
| 80 MHz *(earlier run)* | **+25.99 dB** | detected |
| 150.137 MHz | **+7.22 dB** | detected |
| 189.397 MHz | **+7.90 dB** | detected |
| 521.397 MHz | −0.15 dB | **not detected** |
| 545.397 MHz | +2.77 dB | **not detected** |

150 MHz is chosen deliberately: it sits **above the planned 100 MHz high-pass**, so it remains a
valid reference point after that filter is fitted, where 80 MHz does not.

---

## After the Rb was switched off: it is still radiating, and the pickup got worse

**Same evening.** Same script, same gain, same rate, so the arbitrary-unit columns are directly
comparable between runs.

### The free-running 10 MHz source is still on

| | before | after "off" |
|---|---|---|
| 190 MHz offset line | −4.866 ppm, **+70.63 dB** | **−5.023 ppm, +70.93 dB** |
| 550 MHz offset line | −4.869 ppm, +61.27 dB | **−5.020 ppm, +59.70 dB** |
| exact n × 10 MHz line | +49.29 / +47.95 dB | +44.02 / +46.04 dB |

**Unchanged in level, and still a single true comb** — −5.023 against −5.020 ppm across a 2.9×
frequency ratio, agreeing to 0.003 ppm exactly as before. Whatever was switched off is not the
source feeding the radiator.

The offset moved by **0.157 ppm** between the two runs, which is either this unit's known
hour-to-hour drift or **a second unit with a similar offset** — the lab inventory lists *two*
rubidium oscillators, and the documented radiator is the distribution amplifier they feed, not
the oscillator itself. Two samples an hour apart cannot separate "same unit, drifted" from
"different unit, switched". A third measurement after identifying the source would.

### The off-air pickup got ~10 dB worse, and that is the useful signal

| | stub removed | after Rb work |
|---|---|---|
| ch22 pilot, absolute | +48.46 dB | **+58.22 dB** |
| ch22 pilot, over floor | +35.58 dB | **+46.26 dB** |

Nothing in the RF path was changed between these two runs — only work around the bench. **A
10 dB swing in off-air coupling from physical activity near the chassis is itself a measurement**,
and it points at a pickup path that is sensitive to what is near it rather than to what is
connected to it.

**The X310 is running with its lid off**, exposing the WBX daughterboard's own front end and the
unused BasicRX inputs. That is consistent with everything seen: an unshielded receiver front end
picking up strong local television directly, with a coupling that changes by ~10 dB when things
move nearby. It also explains why removing the antenna feed, the coax stub and 19 dB of pilot
still left 35–46 dB of it — the signal was never arriving through the RF path being stripped.

**Replacing the lid is now the top candidate and is free.** If it removes the pilots, the entire
OTA problem was the open chassis and none of the RF-path stripping was needed.

### Everything else, unchanged

The comb is still detected at 150 and 190 MHz and still absent at 521 and 545 MHz
(discriminants −0.39 and −0.10). Nothing in this run touched the injector, so that is expected;
it is recorded to show the UHF question is untouched by the Rb work.

### Distribution amp off as well: still there, and now the pattern identifies it

| config | 190 MHz | 550 MHz | agreement | level |
|---|---|---|---|---|
| Rb on, amp on | −4.866 ppm | −4.869 ppm | 0.003 ppm | +70.63 dB |
| Rb off, amp on | −5.023 ppm | −5.020 ppm | 0.003 ppm | +70.93 dB |
| **Rb off, amp off** | **−5.070 ppm** | **−5.069 ppm** | 0.001 ppm | **+71.97 dB** |

**Neither the rubidium nor the distribution amplifier is the radiator.** And the three runs
together say more than any one of them:

- **It is ONE source, not two.** The offset moves **−0.157 then −0.047 ppm** — monotonic and
  decelerating. Switching between two units gives a discontinuous step that can go either way;
  a single oscillator drifting gives exactly this.
- **It is thermally coupled to what was switched off.** Monotonic, decelerating drift is the
  signature of a thermal transient, and two heat sources in the rack were removed between the
  first and last run. That localises the source to the same enclosure or rack rather than
  identifying it.
- **The measured level rose slightly (+70.63 → +71.97 dB) while floors fell 1–4 dB**, which is
  what a front end coming out of compression looks like — consistent with the total-power
  desense mechanism, though 1.3 dB is small enough to be run-to-run variation.

Candidates, from the lab's own reference chain: the **TICC reference oscillators** (five TICCs,
each needing a 10 MHz reference), the **"2nd OCXO" in each clock prototype** — documented as
free-running and existing only so a TICC has a usable reference — the **second rubidium**, and
any bench instrument with a 10 MHz output. −5 ppm is crystal-grade, which fits a free-running
XO or TCXO far better than it fits a rubidium's physics package.

**Method note worth keeping:** measuring the offset at two widely separated harmonics identifies
a free-running source in a single capture and separates it from a disciplined one, and the
agreement to 0.001–0.003 ppm across a 2.9× frequency ratio is what makes the identification
airtight rather than suggestive. This works on any radiator with a periodic output.

---

## The radiator found: a 156.25 kHz comb, not a 10 MHz one

**The mistake was in the question.** Every measurement so far tested points that are multiples of
10 MHz and found lines there — which never established that the source *was* a 10 MHz source,
because 190 and 550 MHz are also multiples of 1, 2 and 5 MHz. Looking at every strong line in a
full 12.5 MHz window instead of only at the points we expected settles it immediately.

**37 lines spanning 11.9 MHz fit a single comb:**

| | |
|---|---|
| spacing | **156,249.2039 Hz** |
| residual | **0.9 Hz rms over 37 lines** — a fit to 6 parts in 10⁹ |
| intercept | −3.6 Hz, i.e. the comb runs from DC: a true harmonic series |
| offset from nominal | **−5.095 ppm**, matching the "10 MHz" offset exactly |
| level | 37–45 dB over local median, every 156.25 kHz, right across the VHF TV band |

**156,250 Hz is 10 MHz / 64.** So every 64th line of this comb lands exactly on a multiple of
10 MHz — which is the entire reason it has been read as a 10 MHz reference leak. The lines at
190 and 550 MHz are members of this comb (190 MHz = 1216 × 156.25 kHz exactly), not a separate
phenomenon.

The 192.000000 MHz line in the same capture sits +0.4 Hz from a 32 kHz multiple and is **our own
injected comb**, cleanly separated by its 0 ppm offset.

### What it is not

- **Not the rubidium, and not the distribution amplifier** — both powered off, line unchanged.
- **Not PiFace or PiPuss** — PiFace off changed only the *exact* n × 10 MHz line (−11.1 dB at
  190 MHz); PiPuss has been down for weeks.
- **Not the i210 in the host.** `ts2phc` runs a frequency correction of ≈ −29,330 ppb, implying
  its crystal is tens of ppm from nominal, against this comb's −5.095 ppm.

### What it almost certainly is

**156,250 Hz = 125 MHz / 800 = 25 MHz / 160** — the clock tree of a gigabit Ethernet PHY. A PHY's
25 MHz crystal is free-running, independent of any timing reference, and −5 ppm is an entirely
ordinary value for one. It also explains every otherwise puzzling observation at once:

- switching off every 10 MHz source in the lab changed nothing;
- the level is enormous (+71 dB) because **the X310's lid is off** and the source is inside or
  beside the chassis rather than across the room;
- the drift is a decelerating thermal transient, which is what a crystal does as its enclosure
  settles.

**The test is the lid.** If this comb collapses when the chassis is closed, it is radiated into
an open receiver and the whole thing is an artifact of the current bench state.

### ⚠ Consequence for every band survey this project has done

The standing rule has been *"reject the Rb and M600 comb lines at n × 10 MHz before believing any
narrow line"*. **That rule rejects one line in sixty-four.** The contaminating comb is spaced
156.25 kHz, so in any 6 MHz television channel there are ~38 of its lines, at 37–45 dB over local
median — comfortably strong enough to be logged as a signal.

This does not overturn the ATSC pilot results, which are identified by a *different* signature
(a pilot sits 309,440.559 Hz above a channel's lower edge, and 156.25 kHz multiples do not land
there systematically). But **any survey that accepted narrow lines on strength alone needs
re-checking against a 156.25 kHz raster**, and the rejection rule in the shared memory is
corrected accordingly.

### The comb is generated inside the X310 — the lid was not the answer

**Closing the lid changed nothing** (lines at 46.9, 41.3, 47.0 dB against 43.6, 38.7, 43.3 before
— slightly *higher*, consistent with the floor falling rather than the line rising). So it is not
radiated pickup through an open chassis.

The decisive test uses the **dongle as a control**, because both receivers sit on the same
combiner and divider: anything conducted reaches both. **Our injected 32 kHz comb is conducted by
construction**, which makes it the natural normaliser — path loss, receiver gain and antenna
response all cancel in the difference:

| receiver | our 32 kHz comb | 156.25 kHz comb | **mystery − ours** |
|---|---|---|---|
| **X310** (1 GbE on a copper SFP inside the box) | +9.56 dB excess | +27.29 dB excess | **+17.73 dB** |
| **dongle** (USB only, no Ethernet) | +13.70 dB excess | +9.57 dB excess | **−4.14 dB** |

**Difference: 21.9 dB.** Every set is measured against a matched offset control — the even
multiples for our comb, the half-spacing points for the mystery one — so the max-of-window bias
is subtracted rather than assumed. The two rasters coincide only every 40 MHz
(`lcm(64 kHz, 156.25 kHz)`), and such lines are dropped.

**The 156.25 kHz comb reaches the X310 about 22 dB more efficiently than a conducted signal
does.** It is generated inside or couples internally into that receiver, and the copper SFP
carrying 1 GbE *into the enclosure* is the obvious source: a 1000BASE-T PHY runs a 125 MHz clock
tree, **125 MHz / 800 = 156.25 kHz**, from its own free-running 25 MHz crystal — which explains
the −5.095 ppm offset, independent of the X310's 10 MHz reference, and explains why the lid is
irrelevant when the emitter is inside it.

**Not zero on the dongle**, though: +9.57 dB of excess at the same raster. Either some of the
X310's emission leaks back into the shared RF path, or the dongle's own USB clocking produces a
similar raster. This measurement cannot separate those.

### What this means for the survey work

**Every X310 capture this project has taken is contaminated by lines every 156.25 kHz at up to
+47 dB over local median**, and they are not the lab reference. The confirmation test is a
**different SFP — ideally fibre rather than copper** — which moves or removes the emitter without
touching anything else in the chain.

---

## 50 Ω on RX2: the control passes, and it overturns the previous section

| LO | floor | our 32 kHz comb − control | 156.25 kHz comb − control | exact n×10 MHz | pilots |
|---|---|---|---|---|---|
| 80.137 | +1.08 | +0.24 | −0.34 | — | — |
| 150.137 | −0.12 | +0.22 | −0.04 | — | — |
| 189.397 | −0.69 | +0.16 | −0.20 | **+20.89** | ch9 +11.5, ch10 +10.9 |
| 521.397 | −4.25 | −0.03 | +1.06 | **+26.45** | **ch22 +24.5** |
| 545.397 | −4.44 | −0.26 | +0.51 | **+36.97** | — |

**The control passes.** Our injected 32 kHz comb is conducted by construction and it is **gone** —
every reading sits within 0.3 dB of its matched control. The termination is real, which is
exactly what the earlier "antenna terminated" test could not say.

### The 156.25 kHz comb is NOT internal to the X310 — I had that wrong

It vanishes too. So it does not survive a terminated input, and **the dongle-ratio conclusion that
it is "generated inside the X310" is withdrawn.** It arrives *through the RX2 connector*.

**What survives of the hypothesis, and it is most of it.** The 21.9 dB dongle-vs-X310 asymmetry
is still real and still needs explaining, and conducted arrival through the shared divider cannot
explain it — that would reach both receivers equally. The reading that fits both results is that
the emitter is still the X310's copper SFP, but the **victim is the RX2 coax just outside the
box** rather than anything inside it: a short cable running beside the Ethernet, radiated into,
and removed the instant a terminator replaces it at the connector. That preserves the frequency
evidence (156.25 kHz = 125 MHz/800, −5.095 ppm from a free-running PHY crystal) while correcting
the coupling path from *internal* to *radiation into the attached cable*.

It also predicts the fix, and it is a better one than shielding the box: **route the RX2 coax away
from the Ethernet, or use fibre.**

### What genuinely is internal

- **The lines at exactly n × 10 MHz survive**: +20.9 dB at 190 MHz, +26.5 at 521, **+37.0 at
  545**. With the Rb and the distribution amp off and RX2 terminated, nothing external can
  explain them. **These are the X310's own spurs**, derived from the 10 MHz reference it needs,
  so they cannot be switched off. That answers the question left open earlier, and it means any
  narrow line within a few Hz of a 10 MHz multiple on this receiver is suspect by default.
- **Off-air pickup partly survives**: ch22's pilot still reads **+24.5 dB** with the input
  terminated, against +46.3 dB with the RF path connected. So ~22 dB of the pickup was the RF
  path and the rest gets into the box by another route — case, power, or the Ethernet. Real, but
  secondary. (ch9 and ch10 at +11.5 and +10.9 dB are only ~2 dB above this estimator's
  max-of-window bias and should not be called detections.)

### The receiver response, which is the number this evening has been missing

With a genuine termination the floor is the receiver's own `kTB·NF` through its own gain, so its
shape *is* the gain-versus-frequency curve:

| | 80 MHz | 150 MHz | 190 MHz | 521 MHz | 545 MHz |
|---|---|---|---|---|---|
| floor, relative to 80 MHz | 0.00 | −1.19 | −1.77 | −5.33 | **−5.51 dB** |

**The WBX falls only 5.5 dB from 80 to 545 MHz.** The floor difference measured with the antenna
connected was 24.40 dB — so **18.9 dB of that was ambient noise and only 5.5 dB was receiver
response.** The gain confound that made the comb's excess roll-off a 24 dB-wide bound is now
measured and it is small.

Re-deriving the comb roll-off with it, from the lid-on capture pair:

| assumed S/N at 545 MHz | line difference 150 → 545 | − receiver response | roll-off | − envelope | **excess** |
|---|---|---|---|---|---|
| ≤ 5 dB | 28.36 dB | 4.32 dB | 24.04 dB | 11.20 dB | **≥ +12.8 dB** |
| ≤ 3 dB | 30.36 dB | 4.32 dB | 26.04 dB | 11.20 dB | **≥ +14.8 dB** |

So the excess roll-off is **real and at least ~13 dB**, against an earlier bound that spanned
+1.2 to +25.6 dB and could not exclude zero. The frequency-flat "weak drive alone" explanation is
excluded; something genuinely rolls off with frequency between the i210's pin and the receiver.

---

## Reference swap: which spurs are the receiver's own

**RX2 still terminated** (our injected comb absent in every state, within 0.13 dB of its control),
so this measures only what gets into the box by routes other than the RF connector. The X310's
10 MHz now comes from the GNSSDO through the distribution amplifier.

**The discriminator, and why a reference swap is a clean one:** the receiver's measurement scale
comes from the same clock as its internal spurs. An internal spur therefore lands at *exactly*
n × 10 MHz in the receiver's own scale **whichever reference is selected**, while an external
signal shifts by the difference between the two references.

**It validates against an independent number.** The external lines shift by **+1.333 ppm** between
states, against the X310's internal TCXO error of **+1.354 ppm** measured earlier from eight ATSC
pilots — agreement to 0.02 ppm.

| line | level | behaviour across the swap | verdict |
|---|---|---|---|
| 550 MHz, +0.003 ppm | **+38.3 dB** | unmoved | **internal X310 spur** |
| 190 MHz, −5.023 → −3.690 ppm | +27.2 dB | shifts by the TCXO error | **external** |
| 190 MHz, −0.004 ppm | +13.5 dB | unmoved | **internal X310 spur** |
| 550 MHz, −5.64 → −4.31 ppm | +21.5 dB | shifts | external |

### Two conclusions, and they point in different directions

**The strongest spur at UHF is the receiver's own.** +38.3 dB at 550 MHz, unmoved by the swap,
present with the input terminated and with both lab 10 MHz sources off. No amount of lab hygiene
will remove it — it is generated from the reference the X310 requires in order to work. Any narrow
line within a few hertz of a 10 MHz multiple on this receiver is its own until proven otherwise.

**And there is a second external radiator that does not enter through the RF path.** The
−5.02 ppm line survives a terminated RX2 at +27 dB, so it arrives through the case, the power, or
the Ethernet. Critically, **the dense 156.25 kHz comb is gone while its 10 MHz members remain** —
so this surviving comb is spaced **10 MHz, not 156.25 kHz**. That makes it a *different source*
from the SFP comb, which entered through the RX2 cable and disappeared with it.

Two distinct radiators, both near −5 ppm, which is a coincidence only in the sense that both are
ordinary crystals.

**A specific candidate for the 10 MHz one, worth checking while the bench is open:** the
distribution amplifier has been documented as *running on its own internal TCXO* since its GPSDO
was lost to a storm. If it is still doing so — or if it is not actually locking to the GNSSDO feed
just rewired into it — then its internal TCXO is exactly the kind of free-running crystal-grade
10 MHz source this line looks like. **The test is now free: after a successful rewire the amp's
radiated comb should sit at 0 ppm, not −5.** It does not, which says either the lock has not taken
or the amplifier is not the source.

### The distribution amp's own TCXO, measured — and it is not the radiator

The amplifier was switched to its internal TCXO deliberately, to see it come off frequency. It
does, but the amount matters more than the fact.

**The trap in this configuration:** the amp feeds the X310's reference, so when the X310 locks to
it, the amp's own radiated comb lands at exactly 0 ppm and is indistinguishable from an internal
spur. The offsets measured in external mode are all referred to the amp's TCXO, not to GPS, so
they cannot be read at face value.

**An off-air transmitter breaks the circularity**, because its frequency does not care what our
reference does. WLS-TV's ch22 pilot was pinned at **−592.97 Hz (−1.144 ppm)** against the
GPS-disciplined reference earlier tonight, and it still leaks into the terminated receiver at
~18 dB:

| receiver reference | ch22 pilot reads | implied error of that clock |
|---|---|---|
| external = the amp's TCXO | −515.48 Hz (−0.995 ppm) | **−0.149 ppm** |
| internal = the X310's TCXO | +98.45 Hz (+0.190 ppm) | **−1.334 ppm** |

The second row is a free check on the method: **−1.334 ppm against the +1.354 ppm** measured
independently from eight ATSC pilots hours earlier, on a completely different signal set.

**So the distribution amp's internal TCXO sits at 10 MHz − 1.49 Hz, i.e. −0.149 ppm.** Confirmed
off frequency — and a good TCXO, better than its class typically manages.

**But that rules it out as the radiator we have been chasing.** The mystery comb is at about
**−5.1 ppm**, which is **34× further off** than the amp's TCXO. Whatever is putting a −5 ppm
10 MHz comb into the X310 through its case, power or Ethernet, it is not this amplifier — on
either of its two sources.

**One line did get identified.** With the amp on its TCXO, a new line appeared at 550 MHz at
**+1.336 ppm in the X310-internal scale**, which is exactly where a GPS-locked signal sits in that
scale (+1.334 ppm by the row above). That is the GNSSDO's 10 MHz radiating directly — visible now
that the amplifier is no longer passing it, and distinguishable only because a swap was available
to move the scale under it.

---

## 100 MHz high-pass + 6 dB pad: the control failed, and it failed informatively

Configuration: antenna port of the combiner terminated, both SDRs connected, comb path now
**100 MHz high-pass + 6 dB pad** in place of the 30 dB pad, RX2 coax rerouted away from the
Ethernet as far as a workbench allows.

**The filter carries its own control: at 80 MHz, below the cutoff, the comb must be GONE.**

| | comb discriminant | verdict |
|---|---|---|
| 80.137 MHz — *below* the filter | **+20.89 dB** | **present** |
| 189.397 MHz — in the passband | **−2.79 dB** | **absent** |
| 545.397 MHz — in the passband | +1.95 dB | absent |

That is a high-pass filter's response **inverted**. Putting it on an absolute scale — line level
is floor plus line-over-floor, in the same arbitrary units throughout — and against the +24 dB
that dropping the pad from 30 to 6 dB must deliver:

| | before (30 dB pad, no filter) | now | change | expected | **implied loss** |
|---|---|---|---|---|---|
| 80 MHz | +60.20 | +66.61 | +6.41 | +24.00 | **17.6 dB** |
| 190 MHz | +43.99 | <+34.64 | <−9.35 | +24.00 | **≥ 33.4 dB** |

**Loss increases with frequency.** A 100 MHz high-pass must do the opposite — heavy loss at
80 MHz, none at 190 or 545. Whatever is in the comb line behaves as a **low-pass**, and the
likeliest explanations are a mislabelled or misidentified part, or a filter installed in a line
it was not intended for. It is worth reading the markings before drawing any conclusion about
comb reach from this run, because at present the filter is attenuating exactly the band the
exercise exists to improve.

**Nothing here bears on the comb-reach question yet.** The 545 MHz non-detection in this
configuration is the filter's doing, not the injector's, so the ~13 dB excess roll-off bounded
earlier is untouched — neither confirmed nor refuted.

**The compression check is also void** for the same reason: the comb is not detected at either
gain in the passband, so the 4.8 dB difference between 31.5 and 24 dB of gain is a comparison of
two noise readings.

### One thing that did work: the cable rerouting

| | before | after rerouting |
|---|---|---|
| 156.25 kHz SFP comb at 190 MHz | **+27.29 dB** | **+8.36 dB** |

**18.9 dB better.** That comb is picked up on the RX2 coax and passes through neither the comb pad
nor the filter, so the improvement is the cable routing alone — which is also the strongest
confirmation yet that the coupling path is radiation from the chassis into the attached coax,
exactly as the terminated-RX2 result implied.

### And a reminder that the RF path is a pickup route too

With RX2 reconnected the n × 10 MHz lines jump to **+61.7 dB at 190 MHz and +56.8 dB at 545**,
against +27 and +38 dB with the input terminated. So the −5 ppm radiator couples into the RF
network as well as into the box, and reconnecting the receivers restores most of it.

---

## Filter removed, 6 dB pad alone: the first UHF comb detection, in an overloaded receiver

With the filter pulled the comb path is a flat 6 dB pad — 24 dB more drive than the 30 dB pad
that carried every earlier measurement.

### The headline: the comb reaches 545 MHz

**Discriminant +10.20 dB at 545.397 MHz, 24 dB of WBX gain** (odd lines +18.18, even control
+7.98). It has never been detected there before tonight. The 24 dB of pad really does buy UHF
reach.

### But the receiver is no longer linear, and the control says so

A gain sweep at three frequencies, three tunes with gain changed underneath each:

| | 6 dB | 12 dB | 18 dB | 24 dB | 31.5 dB |
|---|---|---|---|---|---|
| 80 MHz discriminant | +3.83 | +4.79 | **+8.28** | +6.53 | +1.27 |
| 190 MHz | **+8.56** | **+8.68** | −3.09 | +0.47 | −2.65 |
| 545 MHz | −0.53 | +1.63 | +2.28 | **+10.20** | +7.49 |

**The tell is in the control, not the signal.** At 190 MHz with 31.5 dB of gain, comparing the
two pad settings on the same receiver with everything else unchanged:

| pad | odd lines | even control (should be noise) |
|---|---|---|
| 30 dB | **+26.42** | +14.73 |
| 6 dB | +20.79 | **+23.44** |

**24 dB more drive made the wanted lines 5.6 dB weaker and the control 8.7 dB stronger.** A 50%
square puts nothing on the even positions, so that energy is being *manufactured in the
receiver* — compression generating harmonics and intermodulation, filling in exactly the
positions the control depends on being empty. ADC peak reaches 0.78 of full scale at 80 MHz.

**And the usable gain differs by frequency, which it should not if the instrument were linear.**
190 MHz wants 6–12 dB and collapses above; 545 MHz wants 24 dB and is invisible below. There is
**no single gain at which both are linear and detected.**

### What this settles

The level-budget work predicted this — *"the comb has 30 dB of headroom and that excess is not
free"* — and the board design note reached the same place from the emissions side: *"right
filter, wrong instinct to pad."* **Both halves are now measured rather than argued:**

- **30 dB of flat pad**: linear, but no comb at UHF.
- **6 dB of flat pad**: comb at UHF, but an overloaded receiver whose own control is
  contaminated.
- **A high-pass is the only way to have both**, because it removes the low-frequency power that
  forces the compression while leaving the UHF lines that need the gain untouched.

**No roll-off figure should be taken from this run.** The linear regime differs by frequency and
the control is contaminated at precisely the gains where the low-frequency comb is strong, so the
~13 dB excess bounded earlier stands unchanged — still neither confirmed nor refuted, and now
waiting on a filter that does what it says.
