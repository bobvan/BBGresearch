# Taking the comb method to an RTL-SDR: what works, and what does not

**2026-09-10.** The X310 was only ever a methodology check; the RTL-SDR is the
target. The splitter outputs were moved to the dongles and the two-rate τ separation
retried. Part of it transfers. The part that matters most does not — for two distinct
reasons, one fundamental and one probably fixable.

## Conditions

| | |
|---|---|
| receiver | RTL-SDR (RTL2832U + Rafael Micro **R820T**), 50 MHz, gain 40.2 dB, AGC **off** |
| source | i226 PHC, PEROUT SDP1, 50 kHz square, free-running |
| capture | `rtl_sdr` to stdout, first 2²⁰ samples discarded, drops checked on stderr |
| rates | 2.4 and 1.2 MS/s |

## What works: the comb is strong and clean on a cheap dongle

| | |
|---|---|
| lines found | **22 of 22**, at exactly 100 kHz spacing (all 21 gaps = 100.0 kHz) |
| per-line SNR | 33–41 dB, median ~39 dB |
| comb off | median falls to +11 dB; best +41.9 → the ON/OFF control is unambiguous |
| ADC clipping | 0.01 % at gain 40.2 |

That is the encouraging half: an injected comb is trivially detectable on a $30 receiver,
and the per-line SNR is within a few dB of what the X310 gave. The earlier finding that a
*single edge* is hopeless while *comb lines* are easy holds here too.

## Trap: SoapySDR overflowed every single capture

Through SoapySDR, **6 of 6 captures at both rates contained overflow flags** — continuous,
not just at stream start, and not fixed by flushing after `activateStream`. Since the
within-capture time axis is built as `block × BLK / R`, a dropped sample silently shortens
real elapsed time and fabricates an apparent drift.

Capturing with `rtl_sdr` to stdout instead gave **24 of 24 clean captures, zero drops**
(librtlsdr prints `lost at least N bytes` on stderr, which is a signal to check rather than
assume). Two related notes: both dongles enumerate with the **identical serial 00000001**,
so SoapySDR cannot select between them, and a hand-built args dict is refused with
`no match` — only the full enumerated dict opens a device.

## What does not work, part 1: the fringe function is multi-peaked

On the X310 the delay search produced one dominant peak, coherence 0.85–0.97. On the
RTL-SDR it produces **two peaks of nearly equal height**:

| delay | coherence |
|---|---|
| **+2.262 µs** | **0.678** |
| **−4.306 µs** (≡ +5.694 mod 10 µs) | **0.654** |

**3.43 µs apart and differing by only 4 %.** The `argmax` therefore flips between them from
one window to the next, and *that* produced every "drift" figure measured here.

The diagnostic that proved it: dicing **one capture** three ways gave three different
drifts, and the drift depended only on block spacing *in time*, identically at both sample
rates —

| block spacing | drift @2.4 MS/s | drift @1.2 MS/s |
|---|---|---|
| 6.83 ms | +477.392 µs/s | — |
| 13.65 ms | **−255.039** | **−255.022** |
| 27.31 ms | **+111.174** | **+111.165** |
| 54.61 ms | — | −71.891 µs/s |

A real clock offset cannot depend on how the data is diced. Stepping *overlapping* windows
as finely as 0.85 ms did not help: adjacent windows sharing 94 % of their samples still
differed by ~3.3 µs, which no genuine drift can do.

**Retracted:** the apparent clock errors (+72.93 and −80.43 ppm) and drifts (+111 and
−255 µs/s) reported earlier in this session. All artefacts of peak hopping.

Leading hypothesis for the second peak: **phase dispersion across the band**, i.e. the
R820T's IF filter group delay varying with frequency, so no single delay fits all 22 lines
and the fringe function develops a comparable sidelobe. Coherence of 0.68–0.87 rather than
near 1.0 is consistent with that. **Not proven** — the test is to fit phase against
frequency with a quadratic term and see whether the second peak collapses.

## What does not work, part 2: there is no epoch, and this one is fundamental

Even with the peak-hopping fixed, the two-rate method would not transfer as written. On the
X310 every capture's position in absolute time was known, because the device counter is
latched to the M600 pulse and `md.time_spec` is GPS-traceable; the comb epoch could be
removed exactly with `fmod(frac_secs, ambiguity)`. **The RTL-SDR has no hardware timestamps
at all**, so the comb epoch relative to an arbitrary capture start is unknown.

The data show it directly. Across captures the recovered delay scatters by **±2124 ns
(1.2 MS/s)** and **±2568 ns (2.4 MS/s)**, against **2887 ns** for a distribution uniform
over the whole 10 µs ambiguity. The naive τ difference came out **+2034 ns with a scatter of
±3333 ns** — larger than the quantity itself. That is not a measurement.

**This is exactly what the PPS is for.** The architecture already says so: the comb supplies
precision, the pulse supplies the integer. On the X310 a GPS-locked timestamp could stand in
for the pulse; on the RTL-SDR nothing can. The epoch has to come from the injected PPS, and
it only needs to be good to a few microseconds — far easier than the nanosecond-class
detection attempted earlier, and comfortably inside the 2.1 µs that published RTL-SDR pulse
work achieves.

## Retried 2026-09-11 in direct sampling, over the direct librtlsdr path

Both of the *fixable* obstacles are now gone, and the result isolates the one that is not.

| rate | n | coherence | top/2nd peak | delay across captures |
|---|---|---|---|---|
| 1.2 MS/s | 16 | **1.000** | 1.16 | −37 ± **2747** ns |
| 2.4 MS/s | 16 | **0.997** | 2.07 | +124 ± **2158** ns |

- **Fringe ambiguity: fixed.** Coherence 0.997–1.000 against 0.678 through the tuner.
- **Sample loss: fixed.** 32 clean captures out of 32 at 109 ms each, where SoapySDR could
  not deliver one.
- **The epoch: unchanged, and fundamental.** Across-capture scatter of ±2158 and ±2747 ns
  against **2887 ns** for a distribution uniform over the 10 µs ambiguity — the delay is
  still essentially random from capture to capture. The naive τ difference comes out
  **+161 ± 3494 ns**, scatter far exceeding the value.

So the conclusion of the original measurement stands unchanged, but for one reason instead
of two: **the RTL-SDR has no hardware timestamps, so each capture begins at an arbitrary
moment and the comb epoch is unrecoverable.** No improvement in the receiver, the capture
path, or the estimator can supply it.

**The epoch has to come from the injected PPS**, which is exactly what the architecture has
always said the pulse is for. That is now the single remaining blocker, and the case for
testing PPS detectability in direct sampling is correspondingly sharper.

One detail for the next attempt: at 1.2 MS/s the top/second-peak ratio is only **1.16**,
against 2.07 at 2.4 MS/s. The narrower band gives fewer comb lines and a broader fringe, so
the low-rate end of a two-rate pair is the weaker measurement and wants more averaging.

## Next

1. Test the dispersion hypothesis: fit φ(f) with a quadratic term; if the second peak
   collapses, the R820T's IF response is the cause and the fringe search should fit group
   delay plus dispersion rather than delay alone.
2. Inject the PPS alongside the comb and use it to resolve the comb's 10 µs ambiguity. Only
   then is a τ measurement — absolute or two-rate — meaningful on this receiver.

---

## Headline figure, added 2026-09-25 when the distilled memory graduated here

The comb **lines** transfer to an RTL-SDR cleanly — **22 of 22 at 33–41 dB** — but the **fringe delay
search does not**: two comparable peaks **3.43 µs apart** make the argmax hop between them, and with no
hardware timestamps there is no epoch to break the tie.

The 3.43 µs separation is the whole content of the negative result and was absent from this page.
