# The candidate comb high-pass, measured: it passes, and the cutoff is a feature

**2026-09-16.** SOLT-calibrated S21/S11 of the high-pass under consideration for the comb
injection path, on a NanoVNA-F V3 (fw 0.5.8), 1–900 MHz, 801 points, calibration held in
RAM and verified before use.

**Calibration quality, stated because the previous two attempts produced unusable cal and
said they had not:** short reads **−0.01 dB at +179.9°**, thru reads **−0.00 dB mean,
−0.04 dB worst**, and **no point exceeds |S11| = 1**. That is a good SOLT.

## The part

| quantity | measured |
|---|---|
| −3 dB point | **89.8 MHz** |
| −20 dB point | 40.3 MHz |
| −40 dB point | 16.7 MHz |
| implied order | ~50 dB/decade, i.e. 2nd–3rd order |
| passband loss 450–700 MHz | **−0.29 dB mean, −0.35 dB worst** |
| passband match | **−17.8 dB worst** |
| stopband below 100 MHz | **≥ 55 dB, instrument-limited** — see below |

## It does what the design needs

**UHF lines rise 29.7 dB.** Removing the 30 dB pad and inserting this filter costs only
0.29 dB of passband loss, so the net gain on the UHF comb lines is **+29.7 dB** against a
measured deficit of ~24 dB. That alone closes the gap.

**And total front-end power falls.** Weighting the comb's 1/n² harmonic power by the
measured |S21|²:

```
filter passes   −38.90 dB of total comb power
30 dB flat pad  −30.00 dB
                −8.90 dB  -> the filter delivers 8.9 dB LESS power to the front end
```

So it lifts the wanted lines ~30 dB **and** reduces total power — the pad and the filter
are not two ways of doing the same thing, now measured rather than argued.

## Where the passed power comes from, and why the low cutoff is probably right

| band | share of the power reaching the front end |
|---|---|
| below 1 MHz (modelled) | 1.07% |
| 1–30 MHz | 0.15% |
| **30–100 MHz** | **20.84%** |
| **100–300 MHz** | **57.02%** |
| 300 MHz – top | 20.93% |

**78% of what gets through is comb energy between 30 and 300 MHz**, which is the price of
a 90 MHz cutoff rather than a 300 MHz one. An ideal 3rd-order part at 300 MHz would give
−44.1 dB instead of −38.9, i.e. **5.2 dB better**.

**But that 5.2 dB would be bought by destroying VHF comb work.** We detect and use the
comb at 150 and 190 MHz, and this filter passes 190 MHz at **−0.40 dB**. A 300 MHz cutoff
would put those lines deep in the stopband. Given the ladder needs VHF rungs, a cutoff
below the VHF comb band is a **feature**, and the 5.2 dB is the right thing to give up.

## What this measurement cannot say

**The stopband figure is instrument-limited and must not be quoted as the filter's.** The
deepest reading is −70.70 dB at 4.37 MHz against a measured VNA floor of −68.03 dB there
— 2.7 dB of headroom, which is noise. The honest statement is **rejection ≥ ~55 dB below
30 MHz**, bounded by the instrument. The analysis refuses the number rather than printing
it, which is the intent.

It does not matter here: the conservative and optimistic treatments of the unmeasured
sub-1 MHz tail differ by **0.04 dB** (−38.90 vs −38.94), because a high-pass only rejects
harder as frequency falls. That also settles, empirically, an alarm raised earlier in this
work that the VNA's 1 MHz floor would prevent measuring the total-power question. It does
not.

## Still to do — the VNA cannot answer it

Whether the front end stays **linear** with the pad removed is a property of the real
chain, not of the filter, and the acceptance test already exists: the odd/even compression
signature. At 190 MHz, changing only the pad, odd lines went **+26.42 → +20.79 dB** while
the even control went **+14.73 → +23.44**, with ADC peak at 0.78 of full scale. Repeat
that with the filter fitted and the pad removed. Total power is 8.9 dB *lower* than today,
so the expectation is that compression improves — but expectation is not measurement.
