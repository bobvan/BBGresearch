# A PPS coupled into a ferrite rod by two turns: the RSPduo limits until the feed is 50 dB down, then the edge times to about 300 ns

**2026-12-02 02:44–04:04Z · Hardy (captures and analysis), Bob (wiring) · MEASURED on MadHat.** The first numbers for a
*fixed* PPS coupling into the LF path, replacing a loose 6 cm wire beside the rod. Companion page:
[2026-12-02-usb-ladder-enters-through-the-rspduo.md](2026-12-02-usb-ladder-enters-through-the-rspduo.md).

## Conditions

| | |
|---|---|
| receiver | SDRplay RSPduo on MadHat, "Tuner 1 Hi-Z", center 75.000 kHz, 250 kS/s (4 µs per sample), bandwidth 200 kHz, IFGR 40, RFGR 0, AGC off; the "Tuner 1 50 ohm" SMA unplugged |
| antenna | rod A (ES100 kit rod, 10 × 60 mm, tuned near 60 kHz) on P and N by ~2 m of twisted pair, GND empty |
| coupling | **two turns of wire wound on rod A** (position on the rod not recorded) |
| source | the GNSSDO+'s PPS from the distribution amplifier's port 3, a **5.000 ms pulse**, on 3–4 m of CAT5 ~~with **1 kΩ in series at the amplifier end**~~ *(CORRECTED 2026-12-04, Bob, from the bench, still wired: there was NO series 1 kΩ; the amplifier's 3.3 V output went straight into the pads)*, then SMA pads totalling **20, 30, 50 or 60 dB** (Bob's values, not stepped by me), then the two turns |
| analysis | band-limited to RF 15–170 kHz first (the receiver puts a strong line of its own at RF 0 Hz, which otherwise dominates the envelope); the edge pair found as two features exactly 1,250 samples apart in the 1 s fold |
| captures | 8 s each (`tools/lfrod.py`), and one of 70 s at 50 dB (Survey's capture tool); all clean |

## 1. The front end limits below ADC full scale

| pads | edge peak (of full scale) | shape | rising vs falling | after the edge |
|---|---|---|---|---|
| 20 dB | 0.64 (raw envelope flat at ~0.5 for six samples) | flat top, long tail | 0.635 / 0.608 | — |
| 30 dB | 0.43 (raw ~0.5 for two samples) | distorted | 0.434 / 0.398 | level falls to under half of normal and takes > 150 µs to recover |
| **50 dB** | **0.041–0.053** | clean, ~12 µs wide | equal to 1 % | no dip |
| **60 dB** | **0.010–0.011** | same | equal | no dip |

- **From 20 to 30 dB the edge fell 3 dB; from 50 to 60 dB it fell 11 to 12 dB.** The second is a 10 dB step within pad
  tolerance and the 4 µs sampling of a 12 µs edge; the first is limiting.
- **`clip_frac` was 0 in every capture, and the peak never passed about 0.55 of full scale.** The stage that limits is
  ahead of the converter. **A clip gate on the samples passes this.** The test that catches it is to step the source
  and require the response to scale.
- **Operating point: 50 dB**, with the edge at 4–5 % of full scale and about 17 to 25 times the between-edge level
  (0.0017–0.0019). At 60 dB the pair is only 5 to 6 times that level and a peak search misses it among noise maxima.
- With 3 ms blanked at each edge, the floor in 90–100 kHz was within 0.1 dB of unblanked at 50 dB (−22.3 dB on the
  capture's scale), against −24.6 dB on rod A before any PPS coupling that evening. At 20 dB of pad the floor had
  risen by about 9 dB.

## 2. Timing from the edge, 70 s at 50 dB (03:20:50–03:22:00Z)

| | |
|---|---|
| edges | 70 rising and 70 falling, all found; amplitude 0.032 / 0.032; noise rms 0.0019 (about 17×) |
| the receiver's sample clock against the PPS | **−318.3 ns/s and −319.0 ns/s** from the two edges separately (−0.32 ppm) |
| one edge, residual about that line | 310 ns sd (rising), 518 ns sd (falling; mad-based 355 ns; one outlier of 3.2 µs, not examined) |
| falling minus rising (the pulse width; the clock's drift cancels) | sd 544 ns, i.e. about 385 ns per edge if independent |
| both edges averaged, per second | 329 ns sd; **in 10 s blocks, 116 ns sd** |

**These are upper bounds from a crude estimator**: the envelope only, a template smeared by the 22 µs the edge drifts
across the capture, and a search of ±12 µs. A complex fit with the drift removed should do better; a stronger edge
(40 dB of pad, if the front end is still linear there) would help in proportion. The edge's 12 µs width is set by the
tuned rod and the 250 kS/s rate; an untuned rod and a wider capture would sharpen it.

## What this does not show

- **Not linear at 40 dB.** It was not tried; "linear from 50 dB" is the bound.
- **Not a calibrated delay.** The two turns' position, the rod's phase response and the cable's delay are in the edge's
  position; nothing here measures them.
- **Not the comb.** Only the PPS was coupled. The 32 kHz comb's LF lines (32 and 96 kHz) through the turns are untried.
- **Not 100 kHz on an untuned rod.** Rod A is tuned near 60 kHz.
- One receiver, one rod, one evening.

## Consequences for the boards

The LF watermark coupling is a winding on the rod fed through **about 50 to 60 dB of fixed attenuation** from a 3.3 V
edge; its linearity is proved by a pad step, never by a clip gate; and the edge should be blanked (a few ms) before
any spectral estimate of the band. Injector rows I-LF-12 and I-LF-13.


## Caution added 2026-12-05: the "after the edge" column is not, by itself, a limiting indicator (Survey and Hardy)

Re-read on the raw envelope (`abs(x − mean)`, no filtering; mean 0.1–0.6 ms after each edge over the median 20–80 ms
after), the excursion is **antisymmetric**: 30 dB pads **+0.65 dB after the first edge and −0.71 dB after the second**,
−0.01 dB between them; 50 dB pads +0.07 / −0.04; the 12-04 10 kΩ feed +0.08 / −0.09 (Survey's independent version:
+0.68 / −0.73, +0.05 / −0.09, and 0.08–0.09 on the night of 12-05). The 30 dB figure is ten times the 50 dB one for
20 dB more drive, i.e. it **scales linearly with the edge**: it is the edge's own slow tail adding to or subtracting from
the background, not a receiver gone deaf. My 12-04 "dip" statistic looked only after the stronger edge of each second,
which is why it read "−0.7 dB on every edge". So: **the evidence that 20 and 30 dB limited is the step that did not scale
(3 dB for 10) and the flat top, not this column**, and a "no dip" reading does not prove linearity; only a step does
(12-04: +9.3 dB for +10.1 on the 10 kΩ feed). The table's "level falls to under half of normal and takes > 150 µs to
recover" at 30 dB was read from the first samples after the edge and has not been re-examined.
