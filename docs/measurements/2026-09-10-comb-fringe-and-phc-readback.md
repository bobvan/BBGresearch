# Comb phase by fringe search, and what the PHC frequency readback is good for

**2026-09-10.** The first clean result in this line of work. It also settles a
design question: given a free-running comb, can the PHC's own frequency adjustment —
which `ts2phc` updates continuously as the crystal's temperature changes — be read back
and used to carry the comb's phase between measurements?

## Conditions

| | |
|---|---|
| source | i226 PHC, PEROUT SDP1, **50 kHz** square (frequency mode, free-running) |
| receiver | USRP X310, WBX-120, RX2, 37.5 dB, LO 50 MHz, 12.5 MS/s |
| X310 reference | Meinberg M600, external 10 MHz + external PPS |
| analysis | N = 250 000 (20 ms), 50 Hz bins, **80 comb lines** across ±4 MHz at ~31 dB |
| path | SDP1 → 20 dB pad → combiner → RX2 |
| discipline | `ts2phc` from the same M600; PHC frequency adjustment −11.1135 ppm |

## Method: fringe search, not phase unwrapping

For a 50 %-duty square the line spacing is `2·f0`, so sequential phase unwrapping across
frequency is valid only for `|delay| < 1/(4·f0)` — a quarter of the comb period — while
the comb's own epoch offset ranges over the *whole* period. **Unwrapping therefore aliases
by construction**, and earlier attempts to fit a slope that way returned confident
nonsense (τ scattered over ±4 µs with fit residuals of microseconds).

Searching the delay directly cannot mis-unwrap, because it never unwraps:

```
score(t) = | Σ_k A_k · exp( j(φ_k + 2π f_k t) ) |
```

maximised over `t` — the standard VLBI fringe search. The answer is simply modulo
`1/spacing` (10 µs here). Coherence `score_max / Σ A_k` reports how well a single delay
explains every line at once: **0.85–0.87 throughout**, i.e. all 80 lines agree.

Two corrections were needed to make consecutive measurements comparable:

1. **The DFT's time origin is each capture's own first sample**, so the recovered delay is
   `(t_comb + τ) − t_start`. Between captures `t_start` wanders over the comb period and
   the delay jumps microseconds at *random* rather than drifting. Removing it in the phase
   domain fails — it needs each line frequency to better than 0.1 Hz, and a 0.5 Hz error
   over 0.8 s is radians (coherence fell 0.86 → 0.52). Removing it in the **delay domain**
   using the X310's exact GPS-locked timestamp works, and is exact: 1 s is a whole number
   of 10 µs ambiguities, so only `fmod(frac_secs, 10 µs)` contributes.
2. **Capture the whole burst before processing any of it.** Processing takes ~1.8 s per
   measurement, over which the comb slides ~20 µs — twice the ambiguity — so consecutive
   samples alias. Captures alone are 21 ms apart, giving 0.23 µs per step.

## Result 1: the comb's phase is measurable to nanoseconds

Within a burst of 20–40 captures spanning 0.4–0.8 s, the recovered delay tracks a straight
line with a residual of **1.2–2.4 ns RMS**.

The fitted slide is **−10.90 to −10.93 µs/s** across four independent bursts, and the
slope measured *after* a 20 s gap (−10.9277 µs/s) agrees with the one measured before it
(−10.9145 µs/s). The comb runs fast by ~10.9 ppm, which is why a 1 Hz output from the same
timebase smears any attempt to fold it.

## Result 2: what the readback can and cannot do

Burst A → gap → burst B. Fit the slide within A, extrapolate across the gap, compare
against what B actually measured. Because the comb determines phase only modulo 10 µs, the
figure of merit is the error *within* the period, and whether it is small enough
(< ±5 µs) to identify which wrap is correct.

| gap | predictor | slide used | phase error | implied wraps | resolves the wrap? |
|---|---|---|---|---|---|
| 5.02 s | comb's own fitted rate | −10.8991 µs/s | **+4.5 ns** | −6.00 | yes, 0 % of margin |
| 5.02 s | PHC readback | −11.1135 ppm | −1157 ns | −6.12 | yes, 23 % of margin |
| 20.02 s | comb's own fitted rate | −10.9145 µs/s | **+149.5 ns** | −21.99 | yes, 3 % of margin |
| 20.02 s | PHC readback | −11.1135 ppm | −3914 ns | −22.39 | yes, 78 % of margin |

Over a 20 s gap the comb wraps **21.9 times**, and both predictors still identify the
correct wrap.

**The readback is systematically off by ~0.2 ppm** (−11.1135 ppm read back against −10.90
to −10.93 µs/s observed — about 2 %). That error accumulates at roughly 200–230 ns per
second of gap, so extrapolating from the readback alone exhausts the ±5 µs margin at a
**gap of about 25 s**.

## The division of labour this implies

- **Comb phase measurement is the precision observable.** 1.2–2.4 ns within a burst.
- **The comb's own fitted rate carries phase across gaps** — 4.5 ns over 5 s, 150 ns over
  20 s, roughly 250× better than the readback.
- **The PHC readback resolves the integer wrap**, cheaply and with no RF at all, for gaps
  up to ~25 s. That is a real job: without it, 21.9 wraps have to be counted some other way.
- **And the readback is the alarm.** This is the point that matters for a crystal in a
  changing environment: `ts2phc` is continuously compensating for the tempco, so a change
  in the readback is the signal that the comb's rate has moved and the fitted slope is
  stale. A steady readback in a temperature-stable rack proves only that the rack is
  stable — it is not evidence the readback is unnecessary.

## Open: the 0.2 ppm discrepancy

The readback says −11.1135 ppm; the comb behaves as −10.90 to −10.93 ppm. The 500 kHz comb
measured earlier the same day gave +11.11 ppm, matching the readback, while two independent
50 kHz measurements (+10.87 ppm from line positions, −10.90 µs/s from this slide) agree
with each other and not with the readback. That hints the discrepancy depends on the
requested frequency — a `FREQOUT` quantisation effect would be the obvious suspect — but
this has not been tested and should not be assumed.

## What this does not yet give

The fringe delay is `T + τ`: the comb's epoch plus the receive-chain group delay, which a
single measurement cannot separate. **τ is static while T slides**, and τ additionally
depends on sample rate while T does not — so measuring at two sample rates in quick
succession should separate them. That is the route to calibrating the X310 from the comb
rather than from a pulse, and it is the obvious next experiment.

---

## Headline figure, added 2026-09-25 when the distilled memory graduated here

Fringe search recovers comb delay to **1.2–2.4 ns** where phase unwrapping aliases by construction. The
PHC frequency readback resolves the integer wrap and flags a rate change, but it is **250× too coarse to
carry the phase itself** — so it is a wrap resolver, never a phase source.

The 250× factor is the reason the readback cannot substitute for the fringe search, and it was absent
from this page.
