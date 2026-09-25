# The comb's edge asymmetry is slaved to SDP0's logic level (2026-09-24)

**Status: measured, one capture, driven→driven, 68 σ. Supersedes three explanations offered
earlier the same day, all of mine, all wrong.**

## What was actually going on

Every δ (edge-asymmetry) figure this bench has produced — 246, 261, 273, 313, 329, 334, 356,
362, 372 ps — is a **window-average of a quantity that alternates between two values at 1 Hz**.
δ is not a property of the comb, the combiner, the load, the receiver gain, or the hour. It is a
two-state quantity, and the state is **SDP0's logic level**.

| SDP0 | even/odd split, 2.0–5.0 MHz | δ implied at 3.5 MHz | ODD level |
|---|---|---|---|
| **HIGH** | +45.93 dB | **437 ps** | −65.408 dBFS |
| **LOW** | +52.07 dB | **212 ps** | −65.452 dBFS |
| difference | **6.18 dB (68.4 σ)** | ~2.06× | **0.044 dB (70.3 σ)** |

`SDP1 ──[13 dB]──► combiner port A`, `SDP0 ──[3 dB]──► combiner port B`, out to LFRX RX A,
gain 0, 12.5 MS/s tuned to **DC**, 4 s, 25 ms windows, n = 63..156.

## Why this is a clean control and the earlier ones were not

**SDP0 drives throughout.** It supplies both arms of the comparison itself, 500 ms at a time, so
the two arms differ in SDP0's logic level and in *nothing else* — not its output impedance being
undefined (the `func=NONE` latch that killed the first attempt), not the wiring, not the gain,
not the receiver, not the temperature, not the hour. Both arms are interleaved 8 times inside one
4-second capture.

**SDP0's level is not in the samples, but its edges are — with their sign.** The LFRX's 30.36 Hz
high-pass removes the 500 ms plateau, so a first attempt that read the state from the mean of the
real part got r = −0.081, i.e. nothing. The edges survive as ±0.585 signed transients, 8 of them
500.0 ms apart and alternating, so the level is *reconstructable* even though it is not
measurable. A fact already measured (the high-pass corner) had to be applied, not just known.

## The effect has TWO components, and only one of them is duty

Fitting log(even/odd) against log(f) separately in each state, over 2.0–5.0 MHz:

| | log-log slope | interpretation |
|---|---|---|
| SDP0 **LOW** | **+1.045** | pure duty: even/odd = \|tan(πδf)\| ∝ f has slope exactly +1 |
| SDP0 **HIGH** | **+0.525** | a mixture |
| **the state-dependent part alone** (ratio_HIGH − ratio_LOW) | **+0.068** | **flat — not duty** |

So:

1. **There is a real edge asymmetry, and it is the SDP0-LOW state**: slope +1.045 is the
   fixed-time signature, and δ ≈ 212 ps. The "fixed time, not fixed fraction" correction stands
   and is if anything strengthened — this is the cleanest slope +1 measured here.
2. **On top of it, when SDP0 is HIGH, a frequency-FLAT even-harmonic contribution appears.** A
   flat even/odd ratio cannot be duty, which must rise as f.

**A flat ratio is what a second-order nonlinearity predicts.** Two ODD harmonics sum to an EVEN
one, so any second-order term populates exactly the even family; with the comb's 1/f envelope the
sum over pairs gives an even amplitude ∝ ln(n)/n against an odd ∝ 1/n, i.e. a ratio that is
nearly flat. This rival survives the argument that killed the combiner as a suspect — a linear
passive network cannot be parity-selective, but a *nonlinear* element can.

**Hypothesis for the nonlinear element (NOT established): SDP0's own output transistor.** It is
part of the comb's load through the resistive combiner, it is a nonlinear resistance, and the
device that is on differs between the two states — PMOS when high, NMOS when low, with different
on-resistance *and* different nonlinearity. That is Bob's mechanism (*"it can certainly change
rise times, which I'd think would show up in asymmetry"*) promoted from a linear-load story to a
nonlinear one. The 0.044 dB step in the **odd** family is the corroborating detail: a duty change
cannot move the odd family (its amplitude goes as cos(πδf) ≈ 1, insensitive to first order), so
that 0.044 dB is the combining node's loss genuinely differing between SDP0's two states.

## PRE-REGISTERED PREDICTION for the port-B OUT arm

Replacing SDP0 + 3 dB on port B with a **50 Ω resistor** replaces a nonlinear, state-switching
termination with a linear, fixed one. So, written down before the measurement:

1. The even/odd slope over 2.0–5.0 MHz will be **+1.0 ± 0.1** (pure duty), not +0.5.
2. **No 1 Hz modulation of the even level** — the peak-to-peak will fall from 4.78 dB to within
   the window-to-window scatter (≈0.3 dB).
3. δ will match the **SDP0-LOW** value, ≈ 212 ps at 3.5 MHz, not the 1 s average ≈ 310 ps.
4. The odd family will not move more than 0.05 dB from the SDP0-LOW level.

If (2) fails — the modulation persists with SDP0 physically disconnected from the combiner — then
the coupling is **inside the i210** rather than at the combining node, which is a materially
different design problem and would be the more important result.

## Supporting measurement: the modulation is a 1 Hz square wave

One 3 s capture at 6.25 MHz centre, 59 windows of 50 ms:

- EVEN level range **6.95 dB** (sd 2.47); ODD range **0.109 dB** (sd 0.036)
- best 50 % square fit: period **0.9865 s**, **4.78 dB** peak-to-peak, **94.8 % of variance
  explained**
- transitions at 425 / 925 / 1425 / 1925 / 2425 / 2925 ms — **500.0 ms apart**
- DFT of the sequence: **1.017, 3.051, 5.085, 9.153 Hz** — a square wave's odd-harmonic comb
- δ alternates between ≈250 and ≈390 ps at that band

and the scatter does **not** fall as the window lengthens (67 → 69 → 64 ps over a 4× range),
which rules out averaging down a white dither and forces a structured modulation.

## Three retractions, all from earlier the same day

1. **"The PPS raises the even harmonics 4.06 dB when a transient is in the window."** Retracted.
   That rested on absolute-time gating, and `rep['t0_secs']` came back as ≈1.624 s on *every*
   run — it is time since **device creation**, not GPS time, so the "PPS-containing" and
   "PPS-free" segments were not what they claimed. Seven repeats gave the difference a random
   sign. *A timestamp that exists is not a timestamp that is referenced.*
2. **"δ depends on load" (334 → 362 ps).** Retracted for a second reason: both numbers are
   window-averages over an unknown mixture of the two states.
3. **"The comb's even harmonics are contaminated by the PPS's 1 Hz harmonic grid landing on
   64000·k Hz."** The arithmetic is right and the effect is not what is being seen; the observed
   modulation is a *level* effect gated by SDP0's logic state, not energy deposited by its edges.

## Tooling

- `tools/deltaperiod.py` — period and duty of the modulation, by square-wave least squares and
  by DFT, two independent readings.
- `tools/combstate.py` — state reconstruction from SDP0's signed edges, and the log-log slope
  test that separates duty from second order.

Both refuse to reconstruct a state unless SDP0's edges form a clean alternating 500.0 ms
sequence, and that guard **fired twice on things it was written for**: a stream-**start**
settling transient at t = 0 with amplitude 0.100 against the real edges' 0.585, and a
stream-**stop** transient 42 ms after the last real edge. Either one, taken as a PPS edge, puts
every state boundary in the wrong place. They are excluded by time at both ends, with the
amplitude gap recorded as corroboration rather than as the test.

---

## AMENDMENT, same evening — floor-subtracted, and the numbers above are superseded

The figures in the sections above came from **25 ms windows with no floor subtraction**, and at
2–4 MHz the even lines there stand only ~7–15 dB above the noise. A windowed *maximum* that close
to the floor is biased upward, so anything modulating the FLOOR modulates the reported line too —
and a driver's output noise can differ between its two on-states as surely as its on-resistance
can. That rival has the same period, phase and duty as the real effect, so no amount of period or
duty evidence separates them. It had to be measured.

**Redone with 400 ms windows (one inside each 500 ms state interval, dropping the floor 12 dB) and
every line's floor power subtracted.** All 69 even harmonics are then ≥15 dB clear in *both*
states, 0.64–4.93 MHz:

| | SDP0 HIGH | SDP0 LOW | difference |
|---|---|---|---|
| noise floor | −146.2 dBFS/bin (sd 0.04) | −143.9 (sd 0.03) | **−2.25 dB** |
| ODD median | −63.58 dBFS | −63.63 | **+0.054 dB** |
| EVEN median | −110.44 dBFS | −117.55 | **+7.11 dB** |
| split | +46.85 dB | +53.91 dB | |

**The effect survives and grows, from 6.18 dB to 7.11 dB.** And the reason is worth keeping: the
**floor is itself modulated by 2.25 dB, in the opposite direction** — it is *quieter* when SDP0 is
high. So the floor bias was working *against* the even-line effect and the unsubtracted 25 ms
measurement **understated** it. The floor modulation is a real second finding: SDP0's driver noise
differs between its two on-states.

### With the floor subtracted, the two states are qualitatively different

| band | SDP0 LOW: slope, δ | SDP0 HIGH: slope, δ |
|---|---|---|
| 0.6–2.0 MHz | +0.517, **246.8 ps** | +0.178, 880.7 ps |
| 2.0–3.5 MHz | +1.158, **235.7 ps** | +0.458, 573.0 ps |
| 3.5–5.0 MHz | +0.961, **234.0 ps** | +0.468, 439.9 ps |
| 2.0–5.0 MHz | **+1.083**, 247.9 ps | +0.497, 512.4 ps |

**SDP0 LOW is a clean fixed-time result — the best this bench has produced.** δ is constant at
**235–248 ps across 1.3–5.0 MHz**, a 3.9:1 frequency range, and the slope is +1.0 as
`even/odd = |tan(πδf)|` requires. "Fixed time, not fixed fraction" is now demonstrated with δ
constant to ±6 ps rather than inferred from a slope alone.

**SDP0 HIGH is not a time offset at all.** δ *falls* with frequency, 881 → 573 → 440 ps, and the
slope is ≈+0.5. A fixed edge-time offset cannot do that.

**The state-dependent part is frequency-FLAT: slope −0.019 over 2.0–5.0 MHz, 46 harmonics,
floor-subtracted.** So the extra even energy that appears when SDP0 is high has *the same spectral
envelope as the comb itself* (both ∝1/f), sitting ≈52 dB below the odd family at every harmonic.
That is emphatically not duty, which must rise as f.

### What is NOT established, and the experiment that would settle it

The earlier attribution to **second-order distortion** remains a **candidate only**, and two things
that were offered as support for it are now withdrawn:

- the 5–11 MHz slopes (+0.257 amplitude / +0.619 power) were measured **without floor subtraction**
  and are superseded;
- a single fitted exponent from a 2.5:1 lever was over-read once already today.

**The discriminating experiment is a comb-level sweep, not another slope fit.** A second-order
(multiplicative) mechanism scales **2 dB per dB** of comb level; a linear/additive one scales
**1 dB per dB**; a duty mechanism does not scale with level at all. Stepping SDP1's pad
13 → 23 → 33 dB and measuring the state-dependent part at each step separates all three in one
sitting, and Bob has run exactly that sweep before. **This supersedes the OUT arm as the priority**
— the OUT arm says *where* the coupling happens, the pad sweep says *what it is*.

The pre-registered OUT-arm predictions stand, with prediction 3 restated against the corrected
number: δ should match SDP0-LOW at **≈235–248 ps, constant across 1.3–5 MHz**, not 212 ps.

Tool: `tools/combstatefloor.py`.

---

## SECOND AMENDMENT — δ constant over 8.4:1, and an independent corroboration

The 235–248 ps figure came from DC centre, the only tuning where SDP0's edges are visible and the
state can be read from SDP0's own signal — which caps the band at 5 MHz. At 6.25 MHz centre the
band runs **1.28–11.23 MHz**, 8.8:1, but the state has to be identified some other way.

**Identified without circularity:** the states are told apart by the even level in the **8–11 MHz**
harmonics, and δ's constancy is then tested on **1.34–8.0 MHz** — the harmonics that *define* the
partition are disjoint from those that *test* the claim. The existence of two states was already
established at DC against SDP0's signed edges; only the phase is recovered here.

| band (MHz) | n | SDP0 **LOW**: slope, δ | SDP0 **HIGH**: slope, δ |
|---|---|---|---|
| 1.28–2.00 | 11 | +0.926, **228.2 ± 19.0 ps** | +0.535, 732.9 ± 75.4 ps |
| 2.00–3.00 | 15 | +1.003, **210.6 ± 19.2** | +0.365, 562.7 ± 60.5 |
| 3.00–4.00 | 16 | +0.852, **233.5 ± 29.9** | +0.620, 476.2 ± 42.0 |
| 4.00–5.00 | 16 | +1.137, **233.4 ± 20.8** | +0.692, 419.7 ± 37.0 |
| 5.00–6.50 | 23 | +1.012, **241.6 ± 22.5** | +0.562, 404.4 ± 36.3 |
| 6.50–8.00 | 24 | +0.793, **246.3 ± 22.8** | +0.742, 380.1 ± 34.1 |
| 8.00–9.50 | 24 | +4.292, 251.4 ± 138.3 ⚠ | +1.301, 374.1 ± 34.1 |
| 9.50–11.30 | 27 | +1.240, **251.8 ± 23.8** | +0.829, 359.8 ± 32.9 |

**SDP0 LOW, test band 1.34–8.0 MHz: δ = 235.9 ± 24.6 ps — constant to 10.4 % over 6.0:1 in
frequency, slope +1.059.** Across the whole 1.34–11.20 MHz (8.4:1) δ drifts only 228 → 252 ps.

**SDP0 HIGH over the same band: δ falls 733 → 360 ps, slope ≈ +0.6.** A fixed edge-time offset
cannot fall by 2× across the band, so the HIGH state is definitively not a time offset.

**The corroboration matters as much as the number.** The DC-centre run identified the state from
SDP0's own signed edges and gave LOW δ = 235–248 ps over 1.3–5 MHz; this run identified it from the
even level at 8–11 MHz, at a different tuning, and gives **235.9 ps** over 1.34–8 MHz. Two
tunings, two independent state-identification methods, the same answer — which is the first thing
today that agreed with a previous number *and* had an independent route to it.

⚠ The 8.00–9.50 MHz LOW row is an outlier: slope +4.29 and a δ scatter of 138 ps against ~20 ps
everywhere else. It is excluded from the test band and **not explained**. Not chased.

**This is the strongest form of "fixed time, not fixed fraction" this bench has produced** — δ
measured directly as constant over 8.4:1 in frequency, in a named SDP0 state, rather than inferred
from a single fitted slope. It also sharpens what the pad sweep has to explain: a mechanism that
adds a frequency-flat even/odd contribution on top of a genuinely fixed 236 ps edge offset.

Tool: `tools/combwideband.py`.

---

## PRE-REGISTRATION for the comb-level sweep (written before the 23 dB measurement)

Bob moved SDP1's pad from **13 dB to 23 dB** — 10 dB less comb at the combining node and at the
receiver, and **no change at the i210's output driver**, because the pad is downstream of it. That
is what makes this sweep decide *where* the extra even energy is generated, not merely what its
order is.

Reference numbers at 13 dB (DC centre, 400 ms state windows, floor-subtracted, 0.64–4.93 MHz):

| | SDP0 HIGH | SDP0 LOW |
|---|---|---|
| ODD median | −63.58 dBFS | −63.63 |
| EVEN median | −110.44 dBFS | −117.55 |
| split | +46.85 dB | +53.91 dB |
| EVEN step | **+7.11 dB** | |

### The three hypotheses make different predictions, and they do not overlap

The even/odd **ratio** is what matters, because the pad changes both families equally.

| where the extra even energy is generated | how its even/odd ratio scales | **predicted EVEN step at 23 dB** |
|---|---|---|
| **at the source** — SDP0's state modulating SDP1's edge inside the i210 | it is part of the generated waveform, so it scales exactly like the comb: ratio **unchanged** | **+7.1 dB, unchanged** |
| **downstream of the pad** — a second-order nonlinearity at the combining node (SDP0's output transistor) or in the receiver | products go as (level)², odd as level, so the ratio falls **1 dB per dB** | **step collapses to ≈1 dB** |
| **downstream of the pad, but linear/additive** | ratio unchanged — *not* separated from the source case by this test, but already excluded for the HIGH state by its frequency slope (+0.5, and δ falling 733→360 ps, which no additive-with-the-comb's-envelope term produces) | — |

**So the single discriminating observable is whether the +7.11 dB step survives.**

### Built-in control

**δ in the SDP0-LOW state must not change.** It is a property of the generated waveform, so it
should stay at **236 ± 25 ps** independent of the pad. If δ_LOW moves with the pad, the model is
wrong and the step comparison means nothing — this is the arm that can invalidate the whole
measurement rather than merely answer it.

### One method change, and why it is not a thumb on the scale

10 dB less comb costs 10 dB of margin on the even lines, which are the weak ones. So the peak
search window in `measure_lines` is narrowed from **±400 Hz to ±25 Hz**. Justification is measured,
not assumed: the comb and the receiver are both GNSS-derived and the fitted line offsets run
**0.02–0.05 Hz** (odd family sd 0.017–0.039 dB, offsets |max| 0.08 Hz), so ±25 Hz is three orders
of margin over the observed wander. The benefit is that a windowed maximum over ~17 bins carries
~4 dB less extreme-value bias than one over ~268 bins, which is exactly the bias that matters when
a line is close to the floor. Results are reported at margins of both 15 dB and 10 dB so the
sensitivity to that choice is visible rather than buried.

---

## 23 dB pad — the ODD family answers, the EVEN family is not yet comparable

Bob moved SDP1's pad 13 → 23 dB. **The declared change is confirmed from the RF**: the odd family
fell **10.0 dB** (−63.6 → −73.6 dBFS), which is what a linear-in-level family must do.

### The result: SDP0's output stage is a NONLINEAR element in the comb's path

| comb pad | ODD step, SDP0 HIGH − LOW | scatter across 69 harmonics |
|---|---|---|
| 13 dB | **+0.054 dB** | — |
| 23 dB | **+0.424 dB** | **sd 0.017 dB** |

This is the cleanest number in the whole investigation, and it is clean for a structural reason:
**the odd family sits ~75 dB above the noise floor and ~60 dB above the spur background**, so no
weak-line, extreme-value or background-subtraction question touches it. It is also a *within-run*
differential between SDP0's two states, so the pad's own properties cancel — the pad is identical
in both arms.

Two things follow:

1. **SDP0's logic state changes the loss of the comb's path**, smoothly across frequency
   (sd 0.017 dB over 0.6–5 MHz). A frequency-independent loss change is what a change in port B's
   termination resistance looks like.
2. **That loss change is LEVEL-DEPENDENT — 8× larger with 10 dB less comb.** A linear resistance
   cannot do that: a linear divider's loss is independent of signal amplitude. So the element whose
   resistance differs between SDP0's two states is **nonlinear**, and at higher comb level the comb
   current drives its two states closer together. That is the nonlinear-termination hypothesis
   promoted from candidate to **measured, in the odd family, with no background caveat** — and it is
   Bob's pull-up/pull-down asymmetry (PMOS on when high, NMOS when low) with the nonlinearity made
   explicit.

### The EVEN comparison between pads is NOT interpretable, and I am not going to interpret it

The 13 dB run used a ±400 Hz search window with median-floor subtraction; the 23 dB run uses ±25 Hz
with a between-lines blank control. **Different estimators, so the difference between the runs
mixes a real effect with a method change**, and the even family is exactly where the estimator
matters — it is the weak one. Specifically at 23 dB:

| band (MHz) | SDP0 LOW: δ | SDP0 HIGH: δ |
|---|---|---|
| 0.60–1.50 | 1069.7 ± 315.4 ps | 1048.1 ± 280.5 ps |
| 1.50–2.50 | 568.8 ± 128.4 | 652.1 ± 95.6 |
| 2.50–3.50 | 318.3 ± 70.4 | 523.9 ± 52.1 |
| 3.50–5.00 | **159.4 ± 37.1** | 456.6 ± 47.1 |

The **HIGH** state behaves as it did at 13 dB (δ falling with frequency, 1048 → 457 against
881 → 440). The **LOW** state does not: δ falls 1070 → 159 where at 13 dB it was constant at
228–252. That is either a real pad effect or the estimator change, and **the two are not separable
from these two runs.**

It is not a sensitivity problem — even-harmonic mean/se runs 21–42 median with 0 of 69 below 5 in
the HIGH state — so more averaging will not fix it. What fixes it is **one estimator across all
pad values**, which means re-measuring 13 dB with the current tool.

The blank control is worth keeping regardless: the **background is 11–14 dB above the noise
median**, i.e. a forest of discrete receiver spurs that median-subtraction cannot see and cannot
remove. Any even-harmonic level within ~10 dB of −135 dBFS at this gain needs it.

### Next, in order

1. **SDP1 pad back to 13 dB**, re-measured with `tools/combstateavg.py` — gives the first
   like-for-like pair and makes the even-family scaling law readable.
2. **SDP1 pad to 33 dB**, same tool — the third point, and the one that tests whether the ODD step
   keeps growing (it should, if the nonlinearity story is right: predict **> +0.424 dB**, and
   roughly another 8× if the trend is geometric).

**Pre-registered for 33 dB: the ODD step will exceed +0.424 dB.** If it does not grow, the
level-dependence is not monotonic and the nonlinear-termination reading is wrong.

Tool: `tools/combstateavg.py` — per-segment floor-and-blank-subtracted net power kept *including
negative values* (gating each segment on being above the floor selects on the statistic being
measured and biases what survives upward), averaged across segments, reported only where the mean
exceeds 3× its own standard error.

---

## The anomalous even family IS comb-derived — and that resolves the whole picture

I claimed the 33 dB anomaly "cannot be comb-derived, because it rose 14 dB when the comb fell
10 dB". **That inference was wrong**, and the test that shows it is a comb-frequency change.

SDP1 re-armed 32 kHz → 100 kHz → 32 kHz (window closed, 32 kHz verified restored). The **fixed
64 kHz grid** — the even harmonics of a 32 kHz comb — measured at both frequencies:

| comb | bins significant on the fixed 64 kHz grid |
|---|---|
| 32 kHz | **69 of 69** |
| 100 kHz | **5 of 69** |

and the 5 survivors include **exactly the 3 predicted coincidences**, k = 25, 50, 75, where
64 kHz·k is also a multiple of the 100 kHz comb's 200 kHz line spacing. The family **follows the
comb**, and it reappears on the new comb's own even grid with the same signature (SDP0-LOW split
+31.35 dB against HIGH +44.98 dB).

### Why a comb-derived signal can rise while the comb falls

Because the element generating it has a **fixed-scale** nonlinearity, so its *relative*
contribution grows as the signal shrinks. That is not a hypothesis bolted on afterwards — it is the
same level dependence already measured independently in the odd family (step +0.054 → +0.424 →
+1.670 dB as the comb fell 20 dB). Measured, in the LOW state, with one estimator:

| pad | SDP0-LOW even/odd ratio |
|---|---|
| 23 dB | −49.69 dB |
| 33 dB | −32.76 dB |

**16.9 dB of ratio for 10 dB of level, i.e. ratio ∝ level^−1.69** — so even ∝ level^−0.69 and the
even level rises as the comb falls. A smooth square-law nonlinearity does the opposite (relative
distortion *falls* with level); a fixed kink in the I–V curve — a switching threshold, a subthreshold
or body-diode region — does exactly this.

### The consistency check that makes the picture hang together

Extrapolating the distortion term back from 23 dB at level^−1.69 predicts **−66.6 dB** at the 13 dB
pad. The measured 13 dB ratio is **−53.91 dB** — 12.7 dB *higher*, i.e. at 13 dB the distortion has
dropped **below** a level-independent term that dominates instead. A level-independent even/odd
ratio with slope +1 in frequency is precisely the genuine edge asymmetry, and −53.91 dB corresponds
to **δ ≈ 236 ps** — the number measured directly, constant over 8.4:1 in frequency, at two tunings
by two state-identification methods.

**The two contributions cross over just above the 13 dB pad.** Which explains everything that
looked contradictory today:

- at **13 dB** duty dominates (12.7 dB margin) → SDP0-LOW is the clean state, δ constant, slope +1.05
- at **23 dB** distortion has caught up → δ_LOW slope goes to −0.23, scatter explodes
- at **33 dB** distortion dominates by 21 dB → δ_LOW reads 3060 ps, meaningless
- the HIGH state moves only 1.5 dB between 23 and 33 dB, so **the strongly nonlinear side is the
  LOW one — NMOS conducting**

### The practical rule, which is the opposite of the instinct

**Measure δ at the HIGHEST comb level the ADC will take, not a comfortable one.** Backing the comb
off to be safe moves the measurement *into* the distortion-dominated regime. Padding down improves
headroom and destroys the quantity being measured.

It also means the 13 dB δ = 236 ps still carries roughly **1 dB of distortion in the ratio (~12 % of
δ)** — consistent with its ±25 ps scatter, and a floor on how well δ can be known in this
configuration rather than a refinable number.

### PRE-REGISTERED for the return to 13 dB

Measured with `tools/combstateavg.py` (the current estimator, so this is the first like-for-like
point):

1. SDP0-LOW even/odd ratio **−53.9 ± 1 dB**, i.e. split ≈ +53.9 dB.
2. δ_LOW ≈ **236 ps**, with a frequency slope of **+1.0 ± 0.15** — the return of duty dominance.
3. ODD step **≈ +0.05 dB**, resuming the +0.054 / +0.424 / +1.670 dB sequence.
4. δ_LOW scatter back to **≈ ±25 ps**, not the ±400 ps seen at 23 dB.

If (2) comes back with a flat or negative slope at 13 dB, the crossover model is wrong and the clean
13 dB result was luck.

### One more self-inflicted trap, for the record

The first version of the fixed-grid check sampled its background **+32 kHz** from each line — exactly
an *odd* comb harmonic at −85 dBFS. It subtracted a strong line and reported "0 of 69 bins
significant" for frequencies another estimator read at −118 dBFS. Same data, opposite verdict,
purely from where the background was sampled. **A background sample is a measurement and needs its
own grid checked.** Now four offsets and a median, so one collision cannot decide the answer.

And the re-arm failed the first time at `open('/dev/ptp0')` with EACCES — safe, nothing written, but
**the restore-on-exit path failed identically**, and a restore path that cannot run is not a restore
path. Both now go through `sudo -n`, and the restore is registered *before* the arm so an exception
between them still restores.

---

## Why this took five retractions, structurally — and the only method that worked

Worth stating plainly, because a reader seeing five retractions in one day will assume carelessness,
and the real cause is worse than carelessness: **the artefact and the measurand were the same
observable.**

The edge asymmetry δ is read from the comb's **even-harmonic family**. The contaminating distortion
from SDP0's output stage also lands **on the even-harmonic family**, at the same frequencies, phase-
coherent with the comb, with a similar 1/f envelope. There is no amount of care about the even family
that separates them, because every property that identifies a comb even-harmonic also identifies the
artefact. That is why each of the day's explanations *fitted* — a windowed maximum, a floor
modulation, a PPS transient, a coherent 1 Hz grid, a second-order product — and why agreement with
the data was worth so little.

**Survey's parallel is the same structure in the other remit**, and having it stated twice from
different directions is what makes it a general rule rather than an anecdote: *a stability-ranked
survey is selectively blind to precisely the artefacts that matter, because the ranking criterion and
the artefact signature are the same property* — coherence with the receiver's own reference. A
spurious internal carrier does not merely intrude; it ranks well.

### What actually worked, and it was never a better estimator

Every resolution today came from finding a **lever the artefact and the measurand respond to
differently**, never from measuring the same observable more carefully:

| lever | measurand response | artefact response | what it settled |
|---|---|---|---|
| **SDP0's logic level**, 500 ms at a time in one capture | unchanged | changes | δ is two-state; the co-driver matters |
| **comb level** (pad 13/23/33 dB) | ratio level-independent | ratio ∝ level^−1.69 | the crossover, hence which regime to trust |
| **comb frequency** (32 → 100 kHz) | lines move with it | — | the family is comb-derived (69/69 → 5/69 bins) |
| **receiver tuning** (DC vs 6.25 MHz centre) | same δ | — | corroboration by an independent state-identification route |

Three of those four are things the *generator* does, not things the analysis does. The one estimator
improvement that mattered — the between-lines blank — only removed a background; it never separated
the artefact from the signal, and could not have.

**The transferable rule: when an artefact shares its observable with the measurand, stop improving
the estimator and go find a parameter they differ in.** Better statistics on a degenerate observable
buys precision on the wrong quantity, which is exactly what a run of confident, mutually
contradictory explanations looks like from the inside.

---

## 13 dB like-for-like — all four pre-registered predictions pass, and the crossover gains a test it was not given

SDP1 pad returned to 13 dB, measured with `tools/combstateavg.py` — the same estimator as the 23 and
33 dB points, so this is the first like-for-like triple.

**On the band the predictions were quoted for, 2.0–5.0 MHz** (declared in the amendment above,
committed *before* this measurement — the sub-3 MHz excess is a pre-existing documented open item,
not a band chosen after seeing the answer):

| # | pre-registered | measured | |
|---|---|---|---|
| 1 | SDP0-LOW split ≈ +53.9 ± 1 dB | **+54.36 dB** | **pass**, 0.46 dB |
| 2 | δ_LOW ≈ 236 ps, slope +1.0 ± 0.15 | **212.3 ps, slope +1.123** | **pass** |
| 3 | ODD step ≈ +0.05 dB | **+0.040 dB** | **pass** |
| 4 | δ_LOW scatter ≈ ±25 ps | **±19.5 ps** | **pass**, better than predicted |

The falsification condition — *"if δ_LOW's slope comes back flat or negative at 13 dB the crossover
model is wrong and the clean result was luck"* — is **not met**: +1.123.

**Reported honestly, the default full band (0.64–4.93 MHz) gives slope +0.811 and scatter ±41.9 ps**,
both degraded by the sub-3 MHz excess. Prediction 2's stated band matters and is why it is stated.

### A confirmation the pre-registration did not ask for

The crossover model predicts something about the *composite* ratio that was never written down: its
level exponent should be **small where duty dominates and approach the distortion exponent where
distortion dominates.** Measured across the sweep, SDP0-LOW:

| pad | ratio | level exponent over the previous 10 dB |
|---|---|---|
| 13 dB | −54.36 dB | — |
| 23 dB | −49.69 dB | **level^−0.47** |
| 33 dB | −32.76 dB | **level^−1.69** |

A single mechanism cannot change its own exponent. Two, crossing over, must — and the exponent moves
from 0.47 to 1.69 in exactly the direction and over exactly the range the model requires.

Fitting it explicitly (duty level-independent at −54.36 dB, distortion ∝ level^−1.69 anchored at
33 dB) and adding in power:

| pad | duty | distortion | predicted | measured | residual |
|---|---|---|---|---|---|
| 13 dB | −54.36 | −66.56 | −54.11 | −54.36 | +0.25 dB |
| 23 dB | −54.36 | −49.66 | −48.39 | −49.69 | +1.30 dB |
| 33 dB | −54.36 | −32.76 | −32.73 | −32.76 | +0.03 dB |

Three parameters against three points, so this is a consistency check rather than a test — but the
residuals are ≤1.3 dB and the exponent came from the top two points alone while the 13 dB point was
predicted, not fitted.

### Settled numbers for this configuration

- **Genuine edge asymmetry, SDP0 LOW, 13 dB pad, 2–5 MHz: δ = 212 ± 20 ps**, slope +1.12, with the
  distortion term 12 dB below it. Consistent with the 235.9 ± 24.6 ps measured over 1.34–8 MHz by the
  independent state-identification route; the two agree inside their scatter.
- **ODD step, SDP0 HIGH − LOW: +0.040 / +0.424 / +1.670 dB** at 13 / 23 / 33 dB.
- **δ is unquotable without SDP0's logic state, the comb pad, and the analysis band.** Three
  conditions — which is why no δ figure goes in the PTTI abstract.
