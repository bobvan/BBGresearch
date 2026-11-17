# Why `wwvrun` dropped the intercept — decided from the commit history, not from judgement

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** The carrier `wwvrun` measured at 10 MHz on this bench was the laboratory carrier, not WWV (SHOWN for the 09-23 captures). The history of the tool told here is unaffected. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Date:** 2026-09-23 · **Confidence:** the cause is quoted from the tool's own header at the
commit that created it. · Survey's method: *whether the 09-11 analysis applied the intercept
is decidable from the code of the day.* It is, and so is why the tool stopped applying it.

## The timeline, from `git log`

| date | event |
|---|---|
| **2026-09-11** | the WWV +0.12 ppb run. **No `tools/` in the repo at all** — earliest `tools/` commit is 09-13, `combrun.py` is 09-17. So it ran on an ad-hoc script, and **its own doc states a two-parameter fit** (`f_true = A + B·f_baseband`, with the pure-scale model rejected by name at a 3.7 Hz residual). |
| **2026-09-17** | `5d6d8c9` — *"separate the dongle's clock from its LO error with a two-parameter fit"*. `combrun.clock_ratio` gains the model. |
| **2026-09-18** | `2e8dd26` creates `wwvrun.py`. It corrects the carrier by **scale only.** |

## THE CAUSE, in the tool's own words at creation

`wwvrun.py` header, `2e8dd26`, listing why the X310's BasicRX would be a better instrument:

> * **LO-free** — no mixer, no synthesiser, so the intercept cannot hide a tuning error and
>   **the two-parameter fit degenerates to slope alone.**

**That reasoning is correct for the BasicRX. `wwvrun` was then used with an RTL-SDR in direct
sampling** — and the same header says the BasicRX "was not available then."

**The inference was "direct sampling means no LO, therefore no intercept." It is nearly
right and wrong where it matters.** There is no *analog* LO in direct sampling. But the
RTL2832 still programs a **digital** NCO, into a 22-bit register, by integer division — and
that truncation *is* an intercept. **"LO-free" does not imply "intercept-free": the tuning
error survives as a digital one when the mixer is removed.**

So the defect is not an oversight. It is a **correct simplification for one receiver applied
to another where its premise fails** — the same shape as the pad condition, the branch
setting, the compression argument and the crystal default, all this week.

## What that settles about +0.12 ppb

**The 09-11 number is a full-model number** — its doc says so explicitly, and no repo tooling
existed to have done otherwise. So the comparison is like-for-like:

    2026-09-11   full model   +0.12 ppb   (n=8, conditions unrecorded)
    2026-09-23   full model   +14 to +17 ppb  (4 arms, 2 units, 2 tunes)

**A ~15 ppb gap, not 2300×.** That is now small enough to be the unrecorded 09-11 conditions
(antenna, pad, splitter) rather than a methodological contradiction.

## ⚠ THE TRUNCATION IS BOUNDED IN Hz, SO IT EXPLODES AS A FRACTION AT LOW FREQUENCY

The error is bounded by one grid step — `xtal/2²² = 6.8665 Hz` — **independent of frequency.**
As a fraction of the reading it therefore grows without limit as frequency falls:

| band | tune | truncation | as ppb | worst case |
|---|---|---|---|---|
| **WWVB / LF** | 60 kHz | 0.916 Hz | **15 259** | **114 441** |
| **eLoran** | 100 kHz | 3.815 Hz | **38 147** | 68 665 |
| AM 720 kHz | 720 kHz | 4.120 Hz | 5 722 | 9 537 |
| WWV 2.5 MHz | 2.5 MHz | 6.104 Hz | **2 441** | 2 747 |
| WWV 10 MHz | 10 MHz | 3.815 Hz | 381 | 687 |
| our tune | 10.300 MHz | 1.526 Hz | **148** | 667 |
| WWV 20 MHz | 20 MHz | 0.763 Hz | 38 | 343 |

**It is not a constant offset.** It varies with the requested tune and grows toward low
frequency — **which is precisely the signature a reader would attribute to propagation.**
Point and numbers: Survey.

### Consequence for the PCB's LF path

**At 60 kHz the worst case is 114 ppm and the value at an exact 60 kHz tune is 15 ppm.** The
LF/eLoran direct-sampling plan cannot use an RTL2832 DDC uncorrected: the truncation alone
would dominate every other error term by orders of magnitude. It is *deterministic* and
computable from the tune and the board's crystal, so it can be removed exactly — but it must
be removed, and the crystal must be read rather than assumed
(`rtlsdr_get_xtal_freq`, bound 2026-09-23; a 28.0 vs 28.8 MHz board differs by 3.8 Hz).

This sits alongside the other structural constraint on that path: **every realisable comb
spacing divides the ADC rate exactly**, so aliases from above Nyquist land on comb lines
(`comb-frequency-vs-receiver-adc-rate.md`). Both argue the same way — a direct-sampling LF
front end needs its own anti-alias filtering and its own DDC correction, not a dongle's.

## For the abstract

One sentence is warranted and it is a strength, not a caveat: **the comb measures the
receiver's frequency-axis offset as well as its scale, and on a direct-sampling dongle that
offset is a computable 22-bit register truncation reaching 6.87 Hz — 148 ppb at 10.3 MHz and
2441 ppb at 2.5 MHz — which a scale-only correction leaves in the answer and which would
otherwise read as propagation.**
