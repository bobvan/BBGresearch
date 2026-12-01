# Comb-disciplined commodity SDRs: a research agenda

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

*Opened 2026-09-09, **substantially revised 2026-09-12**. The question is narrow enough to
answer and general enough to be worth answering: **can a commodity software-defined radio with a free-running oscillator be
disciplined to instrument-grade timing by injecting a traceable frequency comb and a
pulse-per-second into its antenna path — and what sets the limit?***

The comparison that frames it is a properly referenced instrument (external
GPS-disciplined 10 MHz and pulse-per-second) against an eight-bit dongle with a
temperature-compensated crystal and an injected comb. The expectation is that the dongle is
worse. The interest is in *how much* worse, and in *which mechanism* is responsible.

## Prior art this sits against

Injecting a calibration comb into a receiver's own signal path is established practice in
**very-long-baseline interferometry**, where phase calibration uses a comb at roughly 1 MHz
spacing held below the noise floor and extracted by folding. The idea is not new. What
appears unexamined is applying it to **commodity receivers for positioning and timing**, and
quantifying where such a receiver stops being limited by the injection and starts being
limited by itself.

## Status, 2026-09-12: the headline experiment is done

**RQ8 — the end-to-end test that decides whether the technique works — has been run and
passed.** Two receivers on one splitter, capturing simultaneously, agreeing about a real
broadcast carrier:

| comparison | result | where |
|---|---|---|
| X310 comb+PPS vs its own GPS reference, *identical samples* | **2.0–2.9 ns** | [overnight](../measurements/2026-09-12-overnight-three-way-multifrequency.md) |
| **RTL-SDR comb+PPS vs GNSS-disciplined X310**, WWV 10 MHz | **5.43 ns** (17 blocks, 425 captures) *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)* | same |
| the same at 720 kHz | 11.1 ns (n=20) | [HF closed](../measurements/2026-09-11-three-way-hf-closed.md) |
| external truth: WWV 10 MHz, comb-calibrated dongle | **+0.0012 Hz (+0.12 ppb)** | [WWV](../measurements/2026-09-11-wwv-external-truth-and-comb-choice.md) |
| external truth: GNSS-locked ATSC pilot, 192 MHz | **+0.0002 Hz (+0.00 ppb)** | [VHF](../measurements/2026-09-12-vhf-three-way.md) |

**The gap that framed this agenda has closed from ~200× to about 2×.** The dongle is 5.43 ns *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)*
against the instrument's 2.84 ns at 10 MHz, and that 5.43 matches the two receivers' own comb
epochs added in quadrature — so at 10 MHz the dongle is no longer limited by being a dongle.

## Established so far

All measured on this bench, with conditions in the linked records.

| | result | where |
|---|---|---|
| Measurement floor, single-clock two-channel instrument | **1.18 ns at τ=15 s**, falling as τ^−0.61 to 0.14 ns at 525 s | [tdev](../measurements/2026-09-09-comb-equalisation-overnight.md) |
| Dongle pair, splitter beside the processor | flat **~51 ns**, 15–90 s | same |
| Dongle pair, splitter moved, host idle | **falls 57 → 28.6 ns**, 15–90 s | [pickup](../measurements/2026-09-09-pickup-vs-oscillator.md) |
| Cost of processor activity | **2.3–2.8×**, switching within one sample of the load edge | same |
| Comb reach | lines 19–61 dB above the comb-off floor to **1.2 GHz** | [reach](../measurements/2026-09-08-comb-reach.md) |
| Comb timing optimum | **~200 MHz**, not UHF — SNR falls faster than frequency rises | same |
| Comb source tracks steering | commanded +10,000 ppb gave **+9948 ns/s** against GPS | [clock](../design/adc-clock-and-comb.md) |

*The ~200× gap quoted here on 2026-09-09 is superseded by the table above.*

## Open questions — revised

**RQ1 — What is the achievable accuracy, and what sets it?** **Largely answered.** 2.0–2.9 ns
instrument, 5.43 ns dongle, and the mechanism is now named: the **comb fringe itself measures
0.8 ns in a 5 ms window** and degrades to 9 ns over 1.5 s. What degrades it is not the
receiver but the **PHC servo** — ts2phc holds phase to 4.14 ns sd while its frequency
correction swings 52.6 ppb, and the loop is visibly under-damped (lag-1 autocorrelation
+0.572) on stock defaults. Below 10 MHz the dongle loses the carrier phase altogether: resolved at 57 dB (5.43 ns),
not resolved at 26 or 19 dB. *(Corrected 2026-11-05: this said "5.69 / 60.8 / 108.7 ns at 57 / 26 / 19 dB"; the
last two were the wrap ceiling P/√12 of a wrapped-phase sd, not agreements. Rayleigh test: 17/17 blocks resolved at
10 MHz, 0/16 at 5 and 2.5 MHz. A cliff, not a slope. `2026-09-12-overnight-three-way-multifrequency.md`)*

**RQ2 — Is the gap irreducible?** **Mostly answered: no, and it is nearly gone.** ~2× at
10 MHz, and attributable rather than merely observed.

**RQ3 — Which imperfections does the comb remove?** **Answered, with the most useful finding
of the programme.** It removes the frequency scale (two parameters: the LO is not where you
asked, −8.7 Hz on the dongle) *and* **the DDC LO phase, which is arbitrary on every capture
for any tuned receiver.** The fringe *delay* is blind to that — a delay is a phase slope, and
an LO error is a phase common to all lines — but the **argument of the fringe phasor** carries
it. Removing it took the cross-receiver comparison from **347 ns to 11 ns**. It does *not*
remove anything measured over a different time span from the signal, which is why comb and
signal must share one short window.

**RQ4 — What isolation does the injection network need?** Unchanged. One point measured.

**RQ5 — What is the temperature coefficient?** Indirectly advanced: the i226 PHC's disciplined
crystal wanders ±15 ppb on 1 s windows and 320 ppb over 4 h, which is now a measured quantity
rather than an inference. Deliberate thermal cycling still not done.

**RQ6 — How does performance scale with comb frequency and level?** **Now the priority, and
the subject of the PTTI abstract.** Frequency *choice* is settled by an exact rule: achievable
comb frequencies are 2^a·5^b with a ≤ 8 (the PEROUT half-period must be an integer ns and one
second must hold a whole number of cycles), and a collision with a target occurs exactly when
the target is an integer multiple — so **32 kHz** is recommended, clearing WWV, AM, ATSC,
WWVB and FM. Level is being swept now. Two early results: the comb **compresses** a WBX above
~24 dB gain, costing 7.4 dB of comb SNR and **15 dB of desense on a signal 3 MHz away**, while
never reaching the epoch; and **fringe precision is dominated by comb SPAN, not per-line SNR**
— the WBX reaches 0.4 ns over 11.2 MHz at 30 dB per line while a dongle in direct sampling
manages only 5.45 ns over 2.2 MHz at 45 dB.

**RQ7 — Is any of this reproducible across units?** **The other half of the abstract.** Now
covers three dongles, a BasicRX and a WBX, and both front-end kinds. A sharp early finding:
**the RTL's R820T2 at VHF is noise-figure-limited at ~9 dB comb SNR and no gain setting helps**
— its ADC level rises 20× across the sweep while comb SNR does not move.

**RQ8 — Do two independently disciplined receivers agree about a real signal?** **Answered —
see the table above.** This was the headline experiment and it is done.

**RQ9 (new) — Where does carrier-phase timestamping stop working?** Answered: while the
carrier period exceeds the epoch uncertainty. Resolved at 10 MHz (100 ns period, 5.43 ns
agreement *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)*); **wrapped at 192 MHz** (5.20 ns period, 1.25 ns against 1.50 by chance). No local
broadcast rung exists between them — FM's residual carrier is not a stable line, and low-VHF
ATSC is vacated here.

**RQ10 (new) — Can broadcast *features* be timestamped, not just carriers?** Answered
negatively and quantitatively: WWV's 5 ms tick is under 2 σ in one second and its BCD edges
are bounded near 10 ms, so feature timestamping is **millisecond-class against nanosecond
carrier phase — a factor of ~10⁶**, set by signal design rather than by our receivers.

## Method, which may be the more transferable contribution

Four techniques earned their place here by overturning a result that looked solid:

**Establish the measurement floor before believing any measurement.** A two-channel
instrument on a *single* clock has a structurally zero clock difference, so its differential
is pure measurement noise. This is what showed that a 51 ns "floor" was not the estimator —
the same code on the same comb reached 1.18 ns.

**Embed a common-mode step in any differential measurement.** Stepping the source by
+10 ppm must appear in the common mode and not in the difference. Without it, a differential
null has no validity check. It passed: +354.5 Hz common against +355 predicted, and
+0.0065 ppm differential against 0.0101 ppm of neighbouring scatter.

**Separate confounded causes by time constant, not by correlation.** Load and temperature
cannot be varied independently, and a passive correlation against temperature returned
r = −0.013 — which was mistaken for evidence of no pickup. Driving a *square wave* in load
separated them immediately: scatter stepped 2.9× within one sample (radiated), while the
mean drifted over minutes (thermal).

**Switch the injected signal off.** Every comb line must be measured with the comb on and
off, because injected and off-air signals are otherwise indistinguishable — an early
"54% duty-cycle error" was entirely broadcast pickup on integer-MHz harmonics.

## Programme, reordered for the abstract

1. **RQ6, the level sweep** — running. Injection level against performance for each receiver
   and both front-end kinds.
2. **RQ7, more units** — two more SDRs are available and would make "a variety" real.
3. **External verification of the absolute delay** — the one thing a calibration reviewer
   will ask for. Our figure is internally consistent across four sample rates but tied to no
   external standard. A TICC differential cable test closes it; see the
   [proposal](../writeups/ptti-sdr-calibration-proposal.md).
4. **Tighten the PHC servo** — it is what limits the epoch over any span beyond a few ms, and
   it is on stock linuxptp defaults with no tuning.
5. **RQ5, temperature coefficient** — deliberate cycling.
6. **RQ4, isolation curve.**
7. **RQ3 residual, two-frequency transfer.**

## Standing rules for data taken under this agenda

Record conditions with every number — instrument, antenna, gain, rate, duration, and
environment. Keep retractions and index them; several results here have been overturned and
a record of only the survivors would misrepresent how much confidence the survivors deserve.
State the measurement floor before stating a measurement. And prefer an active test over a
passive correlation whenever the suspected cause can be driven.

**Added 2026-09-12, each earned the hard way:**

- ~~**Never re-arm the comb inside a campaign.**~~ **REFUTED 2026-09-14.** Arming is
  deterministic when the period divides one second (15 armings, 6.8 ns of 15625, KS
  p = 1.8×10⁻⁵). The block-to-block shifts were **cell slips from weak pulse detection** — they
  moved in whole cells, which an arbitrary arming phase cannot produce. Replaced by the startup
  assertion `1e9 % per_ns == 0`.
- **Interleave every condition.** The epoch varies on a timescale of tens of seconds with the
  servo, so a sequential sweep attributes that variation to whatever was being swept. A paired
  interleaved test overturned an apparent gain effect.
- **Measure comb and signal in the same short window**, so the servo's wander is common-mode.
  Worth 0.8 ns against 9 ns on its own.
- **Check that a fold's structure survives being referenced to a physical epoch.** A fold at a
  non-integer period from a record's start manufactures periodic structure from uneven bin
  occupancy — convincingly enough that it was written up before the epoch-referenced version
  came back flat.
