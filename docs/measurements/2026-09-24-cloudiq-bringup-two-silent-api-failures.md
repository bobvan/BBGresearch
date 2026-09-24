# The Cloud-IQ works, and both of its API failure modes are silent

**Date:** 2026-09-24 · **Receiver:** RFSPACE Cloud-IQ, SN CI000023, BOOT 2 FW 16 HW 2
FPGA 1/7 · **Host:** MadHat · **Antenna:** VOR dipole (cut for ~108–118 MHz, used across
2–50 MHz, i.e. an octave-plus below resonance) · **Chain:** the single antenna + comb + PPS
feed, resistively combined, on antenna 1 · **Confidence:** measured unless marked

Bob moved the feed onto the Cloud-IQ overnight for an initial calibration. The receiver
works. What this note is really about is that **its two failure modes both produce
confident wrong numbers and neither raises anything**, and one of them invalidated a
complete analysis before it was caught.

## What it is, and what it cannot do

| | |
|---|---|
| Coverage | 0–56 MHz, direct sampling, **no tuner** — one analogue configuration across all of HF |
| Gain | **attenuator ONLY**, −30…0 dB in 10 dB steps, four settings. No LNA, `Supports AGC: NO` |
| Rates | discrete list to 1.80706 MS/s max |
| Format | **CF32 only**, native, full-scale 1 |
| Timestamps | none |
| External reference | none — see `receivers-without-reference-ports`; and do NOT confuse it with the **CloudSDR**, which does have 10 MHz and 1 PPS in |
| Addressing | **network**, `driver=rfspace,cloudiq=<host>:<port>` |

**The devargs key is `cloudiq=`, not `addr=` or `address=`.** Both of those silently find
nothing; the key was read off the module's own strings. UDP discovery on 48321 does not
answer on this network either, so bare `SoapySDRUtil --find` reports **zero devices, and
that is not evidence of absence** — the device answers a direct devargs perfectly.

**Being on the network means opening it proves nothing about the chain.** Every other
receiver here is at least in the room. This one answers from any host that can route to it
and will return a beautifully clean capture of an antenna port with nothing on it. RULE 1
is load-bearing here rather than ceremonial.

**No gain means a poor antenna cannot be compensated.** At ATT 0 dB on the VOR dipole at
10 MHz the ADC peak is 0.094 — 20 dB of converter unused with nothing left to turn up.
On the RSPduo you answer a weak antenna with IFGR; here there is no such move.

## Trap 1 — the IQ path is UDP, and loss is reported to a stderr nobody reads

TCP 50000 is **control only**. The samples arrive over UDP, and when packets go missing
the module prints `Lost N packets from <host>:<port>` to **stderr**, where `readStream`'s
return code knows nothing about it.

Driven both ways, 5 captures each, 10 MHz / 1.024 MS/s / 2 s:

| | packets lost | blocks dirty |
|---|---|---|
| stream **cycled** per capture | **262,144** | 4 of 5 |
| stream **held** across captures | 0 | 0 of 5 |

And on the cycled blocks **every check we owned passed**: overflows 0, timeouts 0,
wall-clock rate error **+1 ppm**, while 65,536 packets per capture were gone. Kernel
counters read `0 receive buffer errors` and `306,004 packets to unknown port`, so this is
the stream **transition** — the device keeps sending after the stop and the socket is gone
— and **not** buffer pressure. Raising `rmem_max` would have done nothing.

Three details that make this hard to notice:

1. **The first capture in a fresh process is always clean.** The loss starts from the
   second cycle, so a first look looks perfect. Ours did.
2. **Activation itself loses packets**, ~4,000 per `activateStream`. Wrapping the read loop
   alone left 11,789 lost packets unaccounted for in an attenuator sweep that printed
   `Lost 4126 / 3984 / 3679` *before its first row* while every row reported `lost=0`. The
   rule is therefore **no path that talks to the device may write a loss report to a
   stderr nobody reads** — `capture`, `activate`, `set_att` and `set_freq` are all wrapped
   — and **discard the first block after an activate** rather than trusting it.
3. The writer is C++, so reassigning `sys.stderr` does nothing. Capture must be at the
   **file-descriptor** level.

`tools/cloudiq.py` now makes reported loss vote on `clean`. The check was made to **fire**
on a constructed case before being trusted, because a safeguard that exists and passes is
not evidence.

## Trap 2 — `getFrequency` returns the reply to a PREVIOUS query, and the lag grows

This one is worse, because it inverts the house rule.

Retuning on a live stream with captures between, asking and reading back:

```
asked   5.000 MHz -> agreed after 3 reads:  0.335877, 0.335877, 5.0
asked   7.000 MHz -> agreed after 6 reads:  5.0 x3, 0.335877 x2, 7.0
asked  10.000 MHz -> agreed after 8 reads:  7.0 x5, 0.335877 x2, 10.0
asked  20.000 MHz -> NEVER agreed in 8:     10.0 returned all 8 times
asked  50.000 MHz -> NEVER agreed in 8:     20.0 returned all 8 times
```

The replies are **the values we asked for, in order, arriving late**. So `setFrequency` is
honoured and the control channel's reply pipeline runs behind, with the lag **growing per
retune** on one connection. `0.335877 MHz` is a mis-parsed reply that appears between them.
The same off-by-one appeared earlier the same day reading the target name and serial over
raw SDR-IP, where the first `recv` timed out and every later read returned the previous
item's reply — one fault, met twice, and not connected until it had cost something.

**This receiver is the exception to "read back what the hardware took, never what you
asked for."** That rule is right for the RSPduo, whose rate request is silently promoted to
2 MS/s. Here the **request is the reliable half and the readback is the broken one.**

**A flush loop is not a fix**, because the lag is unbounded. `set_freq` now RAISES on an
unconfirmed retune rather than caching a stale value.

### It is the CAPTURE that desynchronises the readback, not the retune

Corrected the same day, before this note was used for anything: an earlier draft of this
paragraph said the readback fails after several retunes on one connection. That is not what
the evidence says. Three controls, each 5 tunes on one connection:

| | retunes | readback |
|---|---|---|
| stream never activated | 5 | **5/5 correct** |
| stream active, no capture between | 5 | **5/5 correct** |
| deactivate → retune → reactivate | 5 | **5/5 correct** |
| stream active, **one capture between each** | 8 | correct for 2, then **fails from the 3rd** |

So **15 of 15 retunes read back correctly with no capture in the loop**, and adding a
capture between them is what breaks it. The retune count is not the variable; the capture
is. Mechanism not established — plausibly `readStream` issues control traffic of its own
that the reply pipeline then serves out of order — and stated as *derived*, not measured.

**The working pattern is therefore a fresh device per tune**, and it works for a sharper
reason than "no accumulated queue": each connection performs exactly **one** retune
*before* its first capture, which is the case all three controls show to be safe. The same
reasoning gives a cheaper alternative where a caller must retune in place — **read the
frequency back before capturing on that connection, never after** — which is untested here
and should be treated as a hypothesis.

### What it cost, recorded because the near-miss is the lesson

A 10-tune HF sweep reported **0.336 MHz for every tune after the first**, and a full
analysis was computed on top of it: `e` ranging 20 to 2873 ppm, a fitted law `e ~ n^-1.728`
against a model predicting `n^0`, a verdict of "NOT a pure duty error", and a **clock error
of −5921 ppm**. Every number was attached to a frequency that was never verified. The tell
was not any of the absurd values — it was the **second column repeating 0.336**, which is
the kind of thing an aggregated summary would not have shown. `Rsp.set_freq_checked` exists
for precisely this failure and was not used.

## The attenuator envelope, and a result that fell out of it

10 MHz, 1.024 MS/s, 5 s, stream held, `adj` +27.87 ppm, null verdict OK (distance 36.13 ppm),
SDP0 `2 0` / SDP1 `2 1`:

| ATT dB | ADC peak | clip % | odd-n dB | even-n dB | split dB | e ppm | clean |
|---|---|---|---|---|---|---|---|
| −30 | 0.0057 | 0.000 | +73.77 | +32.89 | +40.87 | 9.197 | ✓ |
| −20 | 0.0182 | 0.000 | +77.17 | +35.76 | +41.41 | 8.641 | ✓ |
| −10 | 0.0489 | 0.000 | +77.88 | +36.61 | +41.27 | 8.781 | ✓ |
| 0 | 0.0939 | 0.000 | +78.04 | +36.95 | +41.09 | 8.972 | ✓ |

**The even/odd harmonic split is flat to 0.54 dB across 24.4 dB of ADC drive.** A
second-order product scales as amplitude² while the odd family scales as amplitude¹, so a
ratio produced *after the attenuator* must move the full 24.4 dB. It moved 0.54. **Even-order
nonlinearity downstream of the attenuator therefore accounts for at most 0.54/24.4 = 2.2% of
the split** — a bound, not a hand-wave.

> **Scope correction, same day.** This was first written, and relayed, as excluding "receiver
> even-order nonlinearity" without qualification. That overstates it. **The attenuator is
> inside the receiver, so stepping it bounds only what lies downstream of the attenuator.**
> Anything generating even harmonics *upstream* — the injector, the resistive combiner, the
> pads, the cabling — scales with **comb** level, not receiver level, and this control is
> blind to it. The artefact is correct; the scope was wrong
> (`nothing-wrong-only-the-scope`). The missing control is a **comb-level sweep**, which
> needs the pad changed by hand: no software control of the injector attenuators exists on
> the host.

Implied duty error **e = 8.90 ± 0.24 ppm** (n = 4 settings, sd 2.7%) at harmonic n ≈ 313.
Conditions that bound it: **one tune, one receiver, one adj.** The attenuator does not move
n, so these rows test level and nothing else.

Against the other two legs of the open question, all at adj ≈ 28 ppm: BasicRX **14 ppm**,
which equals the tick model's `0.5002 × adj` = 13.94 almost exactly; dongle **238 ppm**,
which would need adj = 476 ppm and is therefore *not* the tick model at all. The Cloud-IQ's
8.90 is 64% of the model's prediction and **1.57× from the BasicRX — that is not
agreement**, and it relocates the anomaly to a receiver-dependent even/odd bias at one adj
rather than resolving it.

## The frequency axis: clock error and fixed path offset

**This is the calibration result the receiver was brought up to get, and it is separable
from a single sweep** because a clock error and a path offset have different signatures: a
clock error is a constant *ppm* and so grows in Hz with the tune, while an LO/DDC offset is a
constant number of *Hz*. Fitting the comb's grid offset against tune frequency therefore
splits them — the same two-parameter logic as the comb-line fit, one level up.

Ten tunes 2–50 MHz, 1.024 MS/s, ATT 0 dB, 5 s, fresh device per tune with the frequency
confirmed against the request, all rows clean with 0 packets lost, `adj` +27.95 ppm:

| tune MHz | n | geometry Hz | measured Hz | receiver Hz | receiver ppm |
|---|---|---|---|---|---|
| 2.0 | 63 | −16000 | −15997.803 | +2.197 | +1.0986 |
| 3.5 | 109 | −12000 | −11996.094 | +3.906 | +1.1161 |
| 5.0 | 157 | −8000 | −7994.141 | +5.859 | +1.1719 |
| 7.0 | 219 | +8000 | +8008.057 | +8.057 | +1.1509 |
| 10.0 | 313 | −16000 | −15988.281 | +11.719 | +1.1719 |
| 14.0 | 437 | +16000 | −15984.131 | +15.869 | +1.1335 |
| 20.0 | 625 | 0 | +22.217 | +22.217 | +1.1108 |
| 28.0 | 875 | 0 | +30.273 | +30.273 | +1.0812 |
| 40.0 | 1249 | 0 | +41.748 | +41.748 | +1.0437 |
| 50.0 | 1563 | −16000 | −15949.707 | +50.293 | +1.0059 |

Fitted over the eight tunes 2–28 MHz that pass the even-family floor gate:

```
clock error   +1.0814 ppm
fixed offset  +0.4144 Hz
residual       0.3614 Hz  over a 28.1 Hz span
```

**The interesting half is the intercept.** +0.41 Hz against a 0.36 Hz residual is consistent
with zero at about 1.1σ, so this receiver shows **no significant fixed path offset** —
contrast the RTL2832's −2.655 Hz DDC truncation, which is 6× larger and unambiguous, and is
computable from its 22-bit register width. Consistent with an NCO of adequate word length.

Two limits on that, both real: the measured offsets are **quantised to one FFT bin**
(0.2441 Hz) and all eight land on exact bin multiples, so the intercept is only marginally
resolved by the coarse fold — `combrun`'s fine line fit is the instrument for precision, and
until then "intercept ≈ 0" is a **bound, not a measurement**. And the fresh-device-per-tune
pattern means each tune is a separate connection, so a level difference between tunes is a
per-connection difference too; the *offsets* are unaffected by that, the dB columns elsewhere
in this note are not.

### The geometry term is not optional

The `geometry Hz` column above is `round(f_tune / f_comb) · f_comb − f_tune`: how far the tune
happens to sit from the nearest comb line. The fold locates the comb only *modulo* the
spacing, so **the raw offset is dominated by that arithmetic and not by the receiver.** At
10 MHz the geometry is −16,000 Hz and the receiver's own error is +11.7 Hz — a factor of
**1365** between nuisance and signal. Omitting the subtraction produced a fitted "clock error
of **+50.9 ppm** with a 9436 Hz residual" from data that actually carries +1.08 ppm at
0.36 Hz. Same shape as the DDC-intercept work: the geometry is arithmetic, and the receiver
term is what is left once it is removed.

## Two measurement notes worth keeping

**`comb_grid_db` is sign-blind.** It takes `on = argmax(fold)`, so its score says one
parity family is N dB above the other and **not which one**. A +17.1 dB reading at a
declared 64 kHz does not identify the spacing.

**10 MHz is exactly half a comb spacing from a line** — 10e6/32000 = 312.5 — so every
WWV-at-10-MHz measurement with a 32 kHz comb sits precisely on the
`comb-grid-half-spacing-degeneracy` condition. The fold handles it; `fit_grid` can lock
onto midpoints there. The fitted offset decomposes as −15,987.79 Hz = −16,000.00 (geometry)
+ **12.21 Hz**, and that residual is ≈ **+1.22 ppm** apparent at 10 MHz — *preliminary*,
and not yet separated into clock slope versus DDC intercept.

## Rate choice

Prefer **1.024 MS/s** (or 0.512). At a 32 kHz PEROUT both 1024000/32000 = 32 and
1024000/64000 = 16 are exact and **even**, so the fold preserves harmonic parity and cannot
wash an even/odd ratio toward equality. Avoid **0.096 MS/s** — ratio 3, **odd**, which
flips parity — and the non-integer ratios (1.2288, 0.24, 1.80706).

## The n-sweep: the duty-error law is flat above n ≈ 79 and breaks at n = 63

Sweeping the tune sweeps the harmonic number, and a constant duty error requires the
extracted `e` to be constant in n. 18 captures, 10 tunes 2–28 MHz, all tunes confirmed, all
rows clean with 0 packets lost:

| n | tune MHz | split dB | e ppm | reps |
|---|---|---|---|---|
| 63 | 2.0 | +47.88 | **20.398** | 3, spread 3.4% |
| 79 | 2.5 | +51.05 | 11.285 | 2, 0.5% |
| 93 | 3.0 | +49.85 | 11.010 | 2, 3.0% |
| 109 | 3.5 | +48.81 | 10.590 | 3, 2.4% |
| 157 | 5.0 | +46.44 | 9.655 | |
| 219 | 7.0 | +43.84 | 9.338 | |
| 313 | 10.0 | +41.46 | 8.604 | 3, 6.8% |
| 437 | 14.0 | +36.61 | 10.762 | |
| 625 | 20.0 | +34.53 | 9.557 | |
| 875 | 28.0 | +32.13 | 8.998 | |

A whole-set power-law fit gives `e ~ n^−0.238`, four times its own uncertainty against a
worst within-tune repeatability of 6.8% — so the deviation is not noise. **But quoting that
exponent flatters the data.** For n ≥ 79 the values are *flat*: 11.29 → 9.00 over an 11×
range, `n^−0.094`, with scatter comparable to the repeatability. **The entire slope is one
step**, n = 63 → 79, a factor of 1.81.

And n = 63 breaks the model's monotonicity outright. `|tan(πne)|` grows with n, so the split
must be **largest at the smallest n** — and 2 MHz reads +47.9 against 2.5 MHz's +51.1.
Something adds to the even family at 2 MHz, and it repeats to 3.4% over three captures.

**A hypothesis raised and killed by its own selftest**, kept because the refutation is the
reusable part. 2 MHz is the only tune whose 1.024 MS/s window (1.488–2.512 MHz) contains any
of the AM broadcast band, and an AM 10 kHz raster meets a 32 kHz comb grid every 160 kHz —
about 6 hits per window, ~3 on even rungs. So: carrier contamination, fixed by notching.
Neither half survived:

* **A few contaminated rungs cannot move the answer.** The family figure is a median over 16
  rungs, so inflating the top 3 never reaches the 8th/9th. Verified synthetically: median
  unmoved to 0.0 dB.
* **A notch cannot help where it would matter.** A carrier landing exactly *on* a comb line
  is indistinguishable from the line by position, and the notch must spare on-grid bins or it
  eats a comb sitting +78 dB over its floor. An off-grid carrier reaches the answer only via
  the row's floor — a median over ~131,000 bins — and 12 of them moved neither family by
  0.0 dB.

So notching is **off by default** in `combladder`, and its selftest asserts the *robustness*
rather than pretending the notch fires. A safeguard that cannot be made to fire on a case
where it would help is not protection but false confidence — the "a safeguard must fire once"
rule read in the other direction.

**The live candidate is upstream distortion — as a hypothesis with no supporting evidence
here.** Even-harmonic content generated before the receiver's attenuator would be worst where
the comb is strongest, and absolute comb power at the injector *is* 1/f, so the lowest tune
is where to look.

> **Corrected, same day, after a peer challenge.** This paragraph first argued the mechanism
> from the comb's over-floor level: "2 MHz has the strongest odd family of any row (+89.4 dB,
> against +80.3 at 2.5 MHz and +78.0 at 10 MHz)". That was **selective comparison** — it
> quoted the two rows that supported the claim and omitted 5 MHz at +87.1 dB, nearly as
> strong and with an entirely in-family `e` of 9.66 ppm. The full column refutes the argument
> outright:
>
> | tune MHz | 2.0 | 2.5 | 3.0 | 3.5 | 5.0 | 7.0 | 10 | 14 | 20 | 28 |
> |---|---|---|---|---|---|---|---|---|---|---|
> | odd over floor, dB | +89.3 | +80.2 | +74.9 | +72.7 | +87.1 | +84.3 | +77.8 | +79.3 | +82.3 | +80.4 |
> | e, ppm | 20.40 | 11.29 | 11.01 | 10.59 | 9.66 | 9.34 | 8.60 | 10.76 | 9.56 | 9.00 |
>
> It spans 16.6 dB with **no trend in frequency at all** — it bounces. 3.5 MHz has the
> *lowest* comb-to-floor and an in-family `e`; 5 MHz has nearly the highest and also an
> in-family `e`. Correlation of `e` against over-floor level is r = +0.471 over all ten
> tunes and **r = −0.394 with 2 MHz excluded — the sign flips**, so the correlation was
> entirely one point.
>
> The reason the column cannot carry the mechanism is structural: it is a comb-to-**local
> floor** ratio, and across HF that floor varies enormously with band occupancy and with the
> VOR dipole's wild off-resonance response. It measures the antenna and the band, not comb
> power. Until a comb-level sweep separates that, **this receiver's `e` should not
be used as a third leg of the BasicRX-vs-dongle comparison**: the flat 8.6–11.3 ppm is a real
measurement of *something* sitting 25–40% below the tick model's 0.5002 × 27.95 = 13.98, but
whether that something is the PEROUT's duty or the injector's second order is exactly what is
untested. Note this confound is *not* removed by choosing a filtered, LO-free receiver — the
injector is upstream of every receiver on the bench.

## RULE 1 satisfied: both generators proved by toggling

Comb and PPS were confirmed *present* early — but presence is not proof, since anything
periodic in the band scores on a grid. Switching each generator off and on, 3 reps per arm,
5 s blocks, stream held:

```
COMB 32 kHz:  OFF +2.20 / +2.39 dB -> ON +29.06 dB   delta +26.67, bracket drift 0.19  PROVED
PPS 1 Hz:     OFF +5.62 / +4.48 dB -> ON +18.40 dB   delta +12.78, bracket drift 1.14  PROVED
```

Both left armed (`SDP0 2 0`, `SDP1 2 1`). **The entire 18-capture proof ran with 0 packets
lost** and all three checks having power, against a first attempt that was killed by its own
560 s timeout after losing 20,004 packets — and that kill left SDP1 disarmed until it was
re-armed and re-verified. Holding the stream fixed both the loss and the throughput
(1.4 minutes of toggling versus 9+).

Note the OFF arms: the comb reads +2.2/+2.4 dB disarmed and the PPS +5.6/+4.5 dB, both
comfortably below their gates, and the brackets agree to 0.19 and 1.14 dB. That is what makes
the ON readings attributable to our generators rather than to the band.

## A third unreliable readback: bandwidth

`getBandwidth(SOAPY_SDR_RX, 0)` returns **0.0 Hz**, while the probe lists 34 MHz as the
device's only filter bandwidth. This is *not* the TX-direction mistake that produced a 0.0
once before — the direction constant is correct here and the module simply does not report it.
So the anti-alias filter is a **known constant from the probe, not a recorded readback**, and
`bandwidth_hz` in this receiver's conditions should be read as "not reported" rather than
"zero". Together with the frequency pipeline, that is three of this module's readbacks that
cannot be trusted; the request and the probe are the reliable sources.

## Still open on this receiver

- **The comb-pad sweep — the one control nothing here can substitute for**, and it needs the
  pad moved by hand (no software control of the injector attenuators exists on the host, and
  moving it is a change notice). The form matters: **2 MHz *and* an in-family tune such as
  5 MHz, at each pad setting, receiver ATT held fixed.** One tune cannot separate the three
  outcomes — both splits move → the injector is generating the even family generally; only
  2 MHz moves → the effect is specific to low harmonic number; neither moves → the pad is not
  the variable and 2 MHz needs a third explanation. Until this runs, this receiver's `e`
  **must not** be used as a third leg against the BasicRX's 14 ppm and the dongle's 238.
- **The fine fit for the intercept.** `clock_ratio`'s two-parameter fit on individual line
  positions, rather than the coarse fold, is what turns "intercept ≈ 0 within 0.36 Hz" from a
  bound into a measurement.
- **What 2 MHz is.** Reproducible to 3.4%, breaks the duty model's monotonicity, and not
  explained by carrier contamination (the medians are immune) nor by comb-to-floor level (the
  correlation's sign flips without it). Genuinely unexplained.

### Closed by this note

- RULE 1's toggle half — **both generators PROVED ours**, see above.
- Clock error and fixed path offset — **measured**, +1.0814 ppm and +0.4144 Hz, see above.
- Whether the split is receiver even-order nonlinearity *downstream of the attenuator* —
  **bounded to ≤2.2%**. Upstream of it is untested and is the pad sweep's job.
