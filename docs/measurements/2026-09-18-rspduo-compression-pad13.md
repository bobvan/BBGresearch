# RSPduo compression with the 13 dB pad, and evidence of a receiver band filter

**Date:** 2026-09-18 · **Instrument:** SDRplay RSPduo 1905005D32, `mode=ST`,
Tuner 1 50 Ω, RFGR 0, AGC off, 2.000 MS/s, 1.536 MHz filter, 2.2 s captured /
524 ms analysed, 2 blocks per point. **Chain:** injector comb at 32 kHz through
the **13 dB pad** — declared, not verified by the script. **Tool:**
`tools/rspclock.py --ifgr 59,…,26`. **Data:** `rspgain-pad13.jsonl` on NewHat.
**Confidence:** measured.

## The compression test is the transfer slope, not the discriminant

Sweeping IFGR (a gain *reduction*: larger = less gain) and plotting the comb line
level against −IFGR gives 1.00 dB/dB while the receiver is linear. The
**discriminant is not a compression detector** — the intermodulation products of a
comb fall on the comb grid, so they lift the lines and the discriminant together.
The even/odd ratio is not one either; it is dead for an independent reason
(`even-harmonic-method-prohibited`).

## 1 dB compression point

Fitted on IFGR 59–53, which is linear at every centre (slopes 1.001, 0.974,
0.957, 1.003), then extrapolated:

| centre | comb level at IFGR 59 | **P1dB (IFGR)** | usable range below 59 | extrapolated line level at P1dB |
|---|---|---|---|---|
| 10 MHz | 53.74 dB | **43.4** | 15.6 dB | 69.4 dB |
| 80 MHz | 50.63 dB | **43.0** | 16.0 dB | 66.2 dB |
| 190 MHz | 36.07 dB | **28.7** | 30.3 dB | 65.1 dB |
| 521 MHz | 45.88 dB | **37.4** | 21.6 dB | 67.5 dB |

**The internal limit is the same everywhere.** Compression sets in at a line level
of 65.1–69.4 dB across a 52:1 span of RF — constant to 4.3 dB, which is what a
fixed internal limit must look like and is the main reason to believe the
measurement. What changes with frequency is not the limit, it is how much comb
arrives to run into it.

`clip_frac` is **0.000 at every point**, including ADC peak 0.912. This is soft IF
compression well before the ADC rails, so a clipping check alone would have
reported a clean receiver throughout.

### The operating rule

**Keep the ADC peak below ~0.4.** At P1dB the peak is 0.54–0.72 at all four
centres, so 0.4 is a real margin, it is one number for every frequency, and it
appears in the capture report without any comb analysis.

### Consequence for the numbers already published

`docs/measurements/2026-09-18-rspduo-clock-and-lo.md` was taken at **IFGR 40**,
which is past P1dB at three of the four centres. Those results are expected to
stand, because compression is an amplitude effect and the frequency estimator is
insensitive to it — the fit residuals there were 0.001–0.095 Hz. **This is an
expectation, not yet a check**: re-derive the clock and LO from the IFGR 56 rows
of this sweep and compare before treating it as settled.

## Evidence for a receiver band filter

Received comb level at fixed gain (IFGR 59, linear at every point):

| 10 MHz | 80 MHz | 190 MHz | 521 MHz |
|---|---|---|---|
| 53.74 dB | −3.11 | **−17.67** | −7.87 |

This is **non-monotonic**: 521 MHz arrives 9.8 dB *stronger* than 190 MHz. The
comb's envelope falls as 1/f (`comb-envelope-one-over-f`) and every cable, pad and
mismatch loss rises with frequency, so nothing on the injector side can produce a
*rise* from 190 to 521 MHz. Something frequency-selective inside the receiver is
suppressing 190 MHz by roughly 15 dB relative to its neighbours — and the
compression headroom tracks it exactly (30.3 dB of range at 190 MHz against 15.6
at 10 MHz), which is the mechanism by which a preselect filter changes the
compression budget.

The RSPduo advertises "11 band filters", software-switched from the LO frequency.

### The driver will not name them — measured, not assumed

The API defines per-band LNA table sizes (`RSPDUO_NUM_LNA_STATES` 10, `_AM` 7,
`_LBAND` 9), which suggested a free exact probe: retune and watch
`getGainRange("RFGR")` change. **It does not change.** SoapySDR reports a fixed
0–9 at every frequency from 1 MHz to 2 GHz, 254 points, zero transitions. The
boundaries have to be measured.

### The discriminating idea, and its confounders

Scan RF at fixed gain and measure the comb line level. Everything on the injector
side varies *smoothly* with frequency; a filter switch is a **step**. So a
discontinuity can only be the receiver, while a smooth slope proves nothing.
`tools/rspbands.py` does this, measuring each point at two IFGR values 9 dB apart
and rejecting any point where the levels do not differ by 9 dB — because a
compressed point flattens, and a flattened plateau has edges that are not filter
edges.

A first coarse pass showed the received level swinging ±10 dB between
log-spaced points, **repeatable to 0.17–1.90 dB over three blocks**, so the
structure is real. Two consequences: a step detector that compares each gap to
the *global* median gap can never fire (the global median is itself ~10 dB), so
gaps are judged against their local neighbourhood instead; and the scan is
linear rather than logarithmic in frequency, because antenna/cable standing-wave
ripple — a live confounder given the 7–16 Ω input impedance measured at UHF
(`dongle-input-impedance`) — is periodic in linear frequency and a filter edge
sits at a frequency.

### Result: one boundary located, at 419.92 MHz

200 points, 5–1000 MHz, 5 MHz spacing, IFGR 59 and 50, 131 ms analysed, two
blocks per gain. 143/200 usable (19 compressed, 38 untrusted grid).

```
EDGE at 419.9219 MHz +-78 kHz     level steps 19.6 -> 33.8 dB   (+14.2 dB)
```

The step is +14.2 dB against a **local median change between neighbouring points
of 0.42 dB** — a ratio of 34, by far the sharpest feature in the scan, and
420 MHz is where the RSP family's band plan is usually described as switching.

**Five other candidates were found and all five collapsed under bisection.** The
grid fit fails between 685 and 875 MHz (discriminants −0.2 to +3.3 dB), so those
candidates were artefacts of untrustworthy neighbours. The trust gate refusing to
manufacture five boundaries is the gate working.

**This matters to us directly.** A 14 dB step in how much comb reaches the
receiver is a 14 dB change in the compression budget, and the UHF work at
521 MHz sits *above* this edge while all the VHF work sits below it. It is
consistent with the P1dB table: 21.6 dB of headroom at 521 MHz against 30.3 dB at
190 MHz, with this boundary between them.

### No boundary detectable between 5 and 260 MHz

Re-scanned at **four times the processing gain** (1M-point FFT, 524 ms analysed)
over 5–260 MHz at 5 MHz spacing. The measurement got cleaner — median level change
between adjacent points fell from ~4 to 2.23 dB — and **no step cleared the
threshold**. The band plan would put edges near 12, 30, 60, 120 and 250 MHz; none
of them produces a step comparable to 420 MHz at this resolution. They are not
excluded, but they are not there at the size 420 MHz is.

### An unexplained hole: no comb between about 20 and 75 MHz

Eleven consecutive points from 25 to 75 MHz return a discriminant of **−2.1 to
+3.2 dB** — the grid is landing on the midpoints, meaning there is no comb line
structure to find. This is **not** a sensitivity limit: quadrupling the processing
gain did not improve it, while the same fit gives 22.6 dB at 10 MHz and 24.1 dB at
125 MHz. There is plenty of *power* in the band (levels 28–49 dB, and 42–49 dB
from 60–75 MHz) — it simply is not our comb.

| 5–15 MHz | 20–75 MHz | 80–140 MHz |
|---|---|---|
| 48.8–53.8 dB, discriminant 16–23 | 28–49 dB, discriminant ≈ **0** | 48–57 dB, discriminant 6–24 |

**Ruled out: the receiver's notch filters.** The RSPduo has switchable FM (RF) and
DAB notches, and `SoapySDRUtil --probe` annotates both `default=true`. Read back
from the live device, `rfnotch_ctrl` and `dabnotch_ctrl` are both **`false`** —
they are off. (Note the trap for later: the probe's `default=` annotation does not
describe the live state. Read the setting, do not infer it.) Neither notch covers
20–75 MHz in any case.

**Not yet distinguished:** whether the hole is in the injected comb or in the
receiver. The scan measures the whole path. The decisive test needs no new
hardware — run the same scan with an RTL-SDR on the *same* chain, which covers
roughly 24 MHz upward, and see whether the hole moves. Whatever moves is the
receiver.

## Two bugs of mine, both silent, both corrected

1. **`setFrequency(0, 0, f)` retunes nothing.** The positional `0` is
   `SOAPY_SDR_TX`; on a receive-only device the call succeeds and does nothing.
   An entire 56-point scan ran at one frequency while printing the frequencies it
   had been asked for. Fixed by adding `Rsp.set_freq_checked()`, which retunes via
   a named constant and **refuses to continue if the readback is not where it was
   sent**. The readback cannot detect the real LO offset — the comb measures up to
   −14.4 kHz that the tuner never reports — but it does catch a retune that never
   happened.
2. **Grid fits that land on the midpoints.** At 45 MHz the fit returned a
   discriminant of −2.14 dB, meaning the "comb lines" it measured were the empty
   positions between them; its level was a noise level wearing the right name.
   Points are now rejected below a 6 dB discriminant.

## Conditions

RSPduo 1905005D32 · `mode=ST` · Tuner 1 50 Ω · RFGR 0 · AGC off · 2.000 MS/s ·
1.536 MHz bandwidth · CS16 native · 2.2 s captured, 524 ms analysed, 2 blocks per
point · 32 kHz GNSS-disciplined comb, **13 dB pad** · NewHat · `tools/rspclock.py`
and `tools/rspbands.py` at this commit.

---

## Headline figure, added 2026-09-25 when the distilled memory graduated here

The RSPduo's compression is set by **one fixed internal limit at a 65–69 dB line level**, not by a
per-band threshold: P1dB sits at IFGR 43 / 43 / 29 / 37 for 10 / 80 / 190 / 521 MHz, which are four
different gain settings reaching the **same** internal ceiling. Operationally: **keep ADC peak under
0.4.**

The 65–69 dB internal-limit figure is what makes the four P1dB numbers one fact rather than four, and it
was absent from this page.
