# The comb reaches UHF — and the test that was supposed to prove it was measuring noise

**Date:** 2026-09-16 · **Confidence:** the method faults are *measured and derived*; the
UHF comb result is *measured*; the pad-vs-filter A/B is **not yet delivered**

## Summary

Removing the 30 dB comb pad and fitting the high-pass filter puts the comb clearly into
UHF: at 521 MHz the comb lines stand **25.7 dB** above a duty-cycle-independent control,
with no compression at any gain up to 40.2 dB. Our standing record said *"the comb is
INVISIBLE at UHF so nothing is calibrated there."* It is not invisible any more.

Getting that number required finding that `combcompress.py` had two independent faults,
either of which alone voids every reading it had ever produced.

## Conditions

| | |
|---|---|
| Host | NewHat (the live bench); comb and PPS from the i210 PHC, ts2phc locked, offsets 2–9 ns |
| Receiver | RTL-SDR BBG0, 2.4 MS/s, 2²¹ samples per capture, all captures loss-checked clean |
| Chain | comb → high-pass, **no pad**; PPS → 3 dB pad; combined in a resistive splitter; injector combiner with the **antenna port terminated** |
| Gains | 0.0, 8.7, 16.6, 22.9, 32.8, 40.2 dB — real R820T2 steps |
| Comb | 32 kHz from PEROUT |

Note on comparability, from Bob: earlier 30 dB-pad measurements combined comb and PPS with
an **SMA tee**, where this chain uses a **resistive splitter**. A pad arm taken now is a
fair A/B against a filter arm taken now; **neither is comparable to the historical pad
data**, which is why the old numbers are not reused below.

## Fault 1 — the comb grid was assumed, never fitted

`lines()` computed bin positions as `n·32 kHz − fc_reported`, trusting the dongle's
reported centre frequency and sample rate to be exact. They derive from one crystal and are
both off by its clock error. The displacement put the real lines **thousands of bins** from
a search window of ±3 bins (±6.9 Hz at 2.29 Hz resolution).

So every reading was noise at both the "signal" and "control" positions. That is exactly
why the discriminants came out near zero with no consistent sign, and why they sometimes
went negative — the signature of comparing two noise estimates.

## Fault 2 — the odd/even control was not a control

The premise: a 50% square carries only odd harmonics, so even positions are empty by
construction and anything appearing there is made by the receiver.

**Measured:** the comb's line spacing is **32.000 kHz, not 64 kHz.** Cepstrum of the
captured spectrum at 521 and 545 MHz gives a dominant period of 32.000 kHz with its 32/2
and 32/3 submultiples and no 64 kHz term. Odd minus even measures **+1.1 dB at 521 MHz,
+1.3 at 545, +6.2 at 190, −6.0 at 80** — no separation at all.

**And the bound that justified blaming path ripple is wrong.** For duty `D = 0.5 + e`,
harmonic `n` has amplitude `|sinc(π·n·D)|`; expanding about `D = 0.5`, evens go as
`|sin(π·n·e)|` and odds as `|cos(π·n·e)|`, so

> **even/odd = |tan(π·n·e)|, which is unbounded, diverging as n·e → 0.5.**

| n·e | 0.10 | 0.25 | 0.45 | 0.49 |
|---|---|---|---|---|
| even/odd | −9.8 dB | 0 dB | +16.0 dB | +30.1 dB |

The `|cos(πd)| ≤ 1 = 0 dB` bound recorded on 2026-09-08 holds only where `n·e` is tiny —
at low harmonic number. This bench runs at `n = f_RF / 32 kHz`: **2500 at 80 MHz, 5938 at
190 MHz, 17031 at 545 MHz.** The 2026-09-08 observation of +4.7…+7.0 dB at 400 MHz
(n ≈ 12500) needs only `e ≈ 2.4×10⁻⁵` — **24 ppm of duty error.** It does not refute duty
error and does not single out path ripple.

The i210 **cannot set PEROUT duty at all** (EOPNOTSUPP), so whatever `igb` emits is what we
get, and nothing un-settable lands within 3×10⁻⁵ of 50% by luck. The method cannot work at
these harmonic numbers even in principle.

## The replacement control: on-grid versus mid-grid

A comb has energy only at multiples of its spacing **whatever its duty cycle**, so the
positions empty by construction are the **midpoints**, `n·32 kHz + 16 kHz`. On the same
captures:

| tune | on-grid vs mid-grid | old odd vs even |
|---|---|---|
| 521 MHz | **+24.9 dB** | +1.1 dB |
| 545 MHz | **+19.5 dB** | +1.3 dB |
| 190 MHz | +12.0 dB | +6.2 dB |
| 80 MHz | +14.6 dB | −6.0 dB |

## Result — the comb reaches UHF, and the front end stays linear

Filter arm, on-grid minus mid-grid, fitted spacings all 31999–32003 Hz:

| tune | 8.7 dB | 16.6 | 22.9 | 32.8 | 40.2 | ADC peak @40.2 | clipped |
|---|---|---|---|---|---|---|---|
| 521 MHz | +23.3 | +23.8 | +24.8 | **+25.7** | +25.2 | 0.702 | none |
| 545 MHz | +1.8 | +19.2 | +19.6 | +19.2 | +18.6 | 0.671 | none |

The pre-registered **LINEAR** prediction is met at UHF: the comb lines rise with gain and
plateau, the control does not overtake them, and ADC peak stays well below the rail with
zero clipped samples. Removing the pad did **not** drive the front end into compression —
consistent with the VNA measurement that the high-pass passes 8.9 dB *less* total comb
power than the 30 dB pad while lifting UHF.

At minimum gain the comb is under the noise (discriminant ≈ 0 at 0.0 dB, and at 545 MHz
still marginal at 8.7 dB). Useful gain at UHF starts around 16.6 dB.

## How the quoted numbers are sampled

A discriminant like "+25.7 dB" is **one capture, one periodogram — no temporal
averaging — but the median across ~75 comb lines.** Concretely: 2²¹ samples (0.87 s), FFT
of the first 2²⁰ (0.437 s), Hanning, single periodogram; for each grid point the peak
within its window; the quoted figure is the median over all ~75 grid points in the band,
and the control is the same over the ~75 midpoints. So it folds across **frequency**, not
across time.

That means the original figures carried **no error bar**. Every point is now **three
independent captures** with the full spread recorded. Measured spreads are 0.2–2.9 dB,
tightest where the comb is strongest (0.28 dB at 521 MHz / 32.8 dB gain).

## The pad arm, and a matched-gain A/B

**Update 2026-09-17.** The grid-phase fault described below is fixed (band-centre
referencing; see the tool commit), validated against three known answers — a half-spacing
shift flips the discriminant's sign exactly, synthetic noise reads +0.25 dB, and synthetic
combs at 32000.0 and 31985.0 Hz are recovered to 0.03 and 0.00 Hz with zero phase error.

The pad arm then ran cleanly: **15 of 24 rows usable**, the rejects being every gain-0.0
row (no comb: 15–23 lines fitted, absurd spacings such as 34656 Hz) and all of 190 MHz
(off-air signals capture the line picker, 4.7–6.1% residuals throughout).

Re-running the saved filter-config spectra through the *same* code gives a matched-gain
comparison. **Caveat: the filter side is a single capture; the pad side is the median of
three.** A full A/B needs the high-pass refitted and the filter arm re-run under the
current tool.

| tune | gain | pad line | filter line | **lift** | pad control | filter control |
|---|---|---|---|---|---|---|
| 521 MHz | 22.9 dB | 37.1 | 62.7 | **+25.6 dB** | 21.4 | 38.5 |
| 545 MHz | 22.9 dB | 33.9 | 56.1 | **+22.2 dB** | 20.9 | 38.8 |
| 80 MHz | 16.6 dB | 38.9 | 65.6 | +26.7 dB | 27.6 | 52.1 |

**The filter delivers close to what the VNA predicted.** Its measured S21 against a 30 dB
flat pad predicts **+29.7 dB** at UHF; the comb lines actually lift **+25.6 dB at 521 MHz**
and +22.2 dB at 545.

**But the control lifts too — by +17.1 dB at 521 MHz — and that is a finding in itself.**
The discriminant therefore moves only +8.4 dB while the line moves +25.6 dB. With the pad
in, the between-line region sits ~11 dB above the median floor, which is what the
max-over-window statistic gives for pure noise. With the filter in, it sits ~21 dB above
the floor: about **10 dB more energy between the lines than receiver noise accounts for.**

It is not the PPS, which passes through its own unchanged 3 dB pad in both arms. It is not
window leakage, which is negligible half a spacing away from a Hanning-windowed line. The
straightforward reading is that **the comb carries its own broadband pedestal, roughly
24 dB below its line level**, which the 30 dB pad previously buried under receiver noise.
If that holds up it caps the achievable on/mid contrast at ~24 dB regardless of drive —
consistent with the 521 MHz discriminant plateauing at 25.7 dB. It should be confirmed
against a comb-off capture before being relied on.

## Superseded: the earlier grid-phase failure

The pad arm was taken (Bob refitted the 30 dB pad in place of the high-pass, changing
nothing else) but **its numbers are not usable**, and the reason is in the analysis, not
the bench:

- A phase-coherent scan over trial spacings cannot pin the grid. In absolute frequency the
  grid realigns whenever the spacing changes by `sp²/fc` — about 2 Hz at 521 MHz — so the
  scan is a picket fence of ~50 equally good aliases; `argmax` lands on an arbitrary one,
  often at a scan boundary.
- Estimating the spacing from the median gap between detected lines removes the alias
  ambiguity, but the gap estimate is quantised to the 2.29 Hz bin width, and the absolute
  grid **phase** needs the spacing to better than ~1 Hz (`sp²/2fc`). The grid consequently
  landed on the midpoints in several pad-arm rows — 521 MHz at 40.2 dB read on = 11.67,
  mid = 31.81 dB, a clean half-spacing error.

**Resolved 2026-09-17** — see "The pad arm, and a matched-gain A/B" above.
scores 22–41 when a comb is present and ~2 when it is not, so rows without a comb are now
flagged rather than reported as numbers. What is still needed is a grid **phase** that is
robust when the comb is weak. Until then the A/B is open.

Also unresolved: at 80 MHz the cepstrum's dominant period is **16 kHz**, not 32 kHz, with a
16/3 submultiple — a structure at half the comb spacing that we have no account for. It may
be why 80 MHz gives negative discriminants. It is a real feature of the data, not a fitting
artefact, and it wants explaining before any 80 MHz number is quoted.

## Retracted

- The pad-arm discriminants recorded previously (−0.12 / −0.14 / −0.18 dB at 20/30/40 dB
  gain) are **withdrawn**: assumed grid, so they measured noise at both positions.
- The first `--config filter` run of 2026-09-16 (`filter-VOID-oddeven.jsonl`) is
  **withdrawn**: same assumed grid, plus the invalid odd/even control.
- The 2026-09-08 conclusion that evens stronger than odds implicates **unmatched-path
  ripple** is **withdrawn** as unsupported — see Fault 2. Ripple may be present; the
  even/odd ratio was never evidence for it.
