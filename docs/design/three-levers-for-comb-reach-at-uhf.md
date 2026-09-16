# Comb reach at UHF: three levers against a ~24 dB deficit, and which of them are conditional

**Design note, 2026-09-16.** Taken over from Survey's bench work, which established the problem
and most of the numbers; this adds the lever arithmetic and **corrects one caution that would
have blocked the cheapest option.**

## The problem, in one line

An RTL-SDR receives the **ATSC payload** at 518 MHz comfortably — PN511 at 20.2σ on 83 of 83
field syncs — while **the comb is not detectable there at all** (odd-vs-even discriminant −0.12 /
−0.14 / −0.18 dB at 20 / 30 / 40 dB tuner gain, 30 dB comb pad). The same comb on the same
dongle in **direct sampling reads +21.3 dB**, so neither the comb nor the dongle is at fault.

**The cheap node can use the signal but cannot be calibrated at the frequency where it lives.**
That is why this matters to BBG and not merely to the bench: either the calibration is taken
lower and carried up the ladder, or the comb needs far more UHF drive.

## Sizing the deficit

| comb path | result at ~545 MHz |
|---|---|
| 30 dB flat pad | **undetectable** |
| 6 dB flat pad | **+10.2 dB** discriminant — but the receiver is nonlinear |

24 dB of extra drive bought roughly 24 dB of discriminant, so **call the deficit ~24 dB** to a
usable margin. Everything below is measured against that.

## The three levers

```
high-pass + 0 dB pad    +30.0 dB on UHF lines   and −13.6 dB TOTAL power   UNCONDITIONAL
comb 32 k → 200 kHz     +15.9 dB                 costs ambiguity            UNCONDITIONAL
edge 9 ns → 0.3 ns      +34.0 dB at 545 MHz      only if edge-limited       CONDITIONAL
```

**Any one of the three covers the deficit.** That is the useful shape of the answer, and it is
more encouraging than the bench result alone suggests.

### 1. The high-pass, and why it improves linearity rather than trading against it

A 50% square at 32 kHz puts **99.9957%** of its power below 300 MHz (harmonic power ∝ 1/n²,
summed over odd n below n = 9375, against π²/8). So relative to today's 30 dB flat pad, a
high-pass with **no** pad delivers

```
  power above 300 MHz / power through a 30 dB pad  =  4.323e-5 / 1e-3  =  −13.64 dB
```

**13.6 dB less total power into the front end, while every UHF line rises 30 dB.** The pad and
the filter are not two ways of doing the same thing: the pad attenuates what we want along with
what we do not, and the filter removes only what we do not. *Confirms Survey's arithmetic
independently; both figures reproduce.*

This is what makes the measured nonlinearity tractable. At 190 MHz and 31.5 dB gain, changing
only the pad, odd lines went **+26.42 → +20.79 dB** while the even control went
**+14.73 → +23.44** — 24 dB more drive made the *wanted* lines weaker and the *control* stronger,
with ADC peak at 0.78 of full scale. That is compression manufacturing harmonics into exactly
the positions the control depends on being empty.

### 2. The comb-frequency lever — and the caution against it is wrong

> **Correcting a caution carried into this handover.** It was suggested that "a frequency-flat
> drive deficit is not fixed by a higher comb frequency, whereas a knee-limited one partly is",
> and therefore that the frequency lever should wait on resolving drive-versus-edges.
> **It should not. The lever is unconditional.**

For a trapezoidal wave of fundamental `f0`, 50% duty, rise time `t_r`:

```
    A(f) = (2V/π) · (f0/f) · sinc(π · t_r · f)
```

The edge term **depends on `f` alone, not on `f0`**. The `1/n` term is `f0/f`, i.e. directly
proportional to `f0` at a fixed observing frequency. So raising the comb frequency by *k* raises
every line at a given frequency by `20·log₁₀(k)` **whatever the rise time is**. Checked
numerically at t_r = 9, 1 and 0.3 ns: **+15.92 dB for 32 k → 200 k in all three cases**, identical
to three decimals.

The cost is ambiguity, and the binding constraint is the **pulse**, not the comb:

| comb | gain | ambiguity | pulse window | margin vs 250 ns pulse noise |
|---|---|---|---|---|
| 32 kHz | — | 15.625 µs | ±7812 ns | **31×** |
| **200 kHz** | **+15.9 dB** | 2.5 µs | ±1250 ns | **5.0×** |
| 500 kHz | +23.9 dB | 1.0 µs | ±500 ns | **2.0×** |

All satisfy `1e9 % per_ns == 0`. **200 kHz is the defensible one** — 5× margin keeps cell
selection a rare failure, where 500 kHz at 2× converts it into a common one.

### 3. The edge lever — large, and the one that actually depends on the open question

`sinc(π·t_r·f)` evaluated at the frequencies that matter:

| t_r | 190 MHz | 545 MHz |
|---|---|---|
| 9 ns | −16.6 dB | **−34.4 dB** |
| 3 ns | −5.3 | −15.0 |
| 1 ns | −0.5 | −4.8 |
| 0.3 ns | −0.0 | **−0.4** |

If the edge really is ~9 ns — which the design note's own −59 dBm at 100 MHz against −85 at
500 MHz implies, 26 dB where 1/f alone gives 14 — then **the edge buffer alone is worth 34 dB at
545 MHz**, more than the whole deficit. If the edge is already ~1 ns, it is worth only 4.4 dB and
is not the answer.

**So drive-versus-edges decides whether the edge lever exists. It does not decide whether the
frequency lever works.** Those had been coupled, and uncoupling them means the design need not
wait on the measurement.

## What this does not rest on

- **No conclusion here uses the "100 MHz high-pass" part.** Its own control caught it: at 80 MHz,
  *below* cutoff, the comb was still present at +20.89 dB while 190 and 545 MHz went absent —
  loss rising with frequency, which is low-pass behaviour. Nothing about comb reach should be
  concluded from any run with that part in line.
- **No absolute-level figure is cited.** The −85 dBm/line number is withdrawn as circular: it
  already embeds ~12 dB of edge roll-off, so using it to predict edge roll-off assumes the
  answer. It appears in no committed document.
- **No even-harmonic ratio is quoted quantitatively.** That method is prohibited in this fixture
  (`2026-09-08-comb-reach.md`), because it measured evens *stronger* than odds at 400 MHz, which
  exceeds the bound for both duty asymmetry (|cos πd| ≤ 1) and edge asymmetry
  (|A₊−A₋|/(A₊+A₋) ≤ 1). Only unmatched-path ripple can do that. **The detection use survives** —
  no off-air signal preferentially lands on odd multiples of 32 kHz, so a consistent odd-over-even
  *separation* is real evidence of a square-wave comb.

## Recommendation

1. **Fit the high-pass and drop the pad.** It is the only change that raises the UHF lines and
   *reduces* total front-end power, so it attacks the deficit and the compression together. It
   needs a part that is actually a high-pass — the current one is not, and is on a VNA.
2. **Move the comb to 200 kHz** if more is wanted. Unconditional +15.9 dB, 5× pulse margin
   retained, and it does not wait on any open measurement.
3. **Measure the edge at the pad with a scope, on a matched path.** It is gain-independent,
   unlike every spectral route, and it is the only thing that says whether a 34 dB lever is
   sitting there unused. A terminated-antenna-port spectral test is the alternative: a flat drive
   deficit gives exactly the 16.7 dB 1/f envelope and slow edges give more.
