# Finding the injected PPS on an RTL-SDR, with no timestamps at all

**2026-09-11, dongle BBG2 in direct sampling at 10 MHz.** The epoch has been the one
unfixable obstacle to absolute timing on a cheap receiver: the dongle has no hardware
timestamps, so every capture begins at an arbitrary moment and the comb resolves delay only
modulo its ambiguity. The architecture has always said the pulse supplies the epoch. This
tests whether it actually can.

## Method: fold at the dongle's own half-second, and search the period

There is no absolute time, so folding against a known second is impossible. Two properties
make it tractable anyway:

- **The 1 PPS is a 1 Hz *square* wave at 50 % duty**, so its rising and falling edges sit
  500 ms apart. Folding the envelope at a **half** second aligns both, doubling the folds
  available in a given capture.
- **The fold period is not known a priori** — it must be the *dongle's* half-second, and its
  clock is several ppm off. So the period is searched, and the search is itself diagnostic:
  a real periodic signal peaks at one period; noise does not peak anywhere.

Capture is 4 s contiguous (9.6 M samples, 19.2 MB) over the direct `librtlsdr` path, with
the three loss checks passing on every capture.

## Result: the PPS is clearly detected

| state | best | at period | folds |
|---|---|---|---|
| **PPS ON** | **91.9 σ** | −3.60 ppm | 8 |
| PPS OFF | 18.7 σ | +12.00 ppm | 7 |
| **PPS ON** (repeat) | **86.8 σ** | −3.00 ppm | 8 |

Two things make this more than a large number:

**The period is right.** The fold period that maximises the detection lands at −3.0 to
−3.6 ppm, and BBG2's clock error measured independently from comb line spacing is
**−3.48 ± 0.37 ppm**. The PPS detection and the comb-derived clock error agree without
either being told about the other.

**The control fails in the right way.** With the PPS off the best period is +12.00 ppm —
the edge of the search range. A search that finds its maximum at a boundary has found no
peak at all, which is exactly what absence should look like.

## Comb and PPS in the same capture: possible, but expensive

The architecture needs both at once — comb for precision, pulse for the epoch. With the comb
running, the PPS detection collapses: the comb is ~46 dB and swamps a single broadband edge
in the envelope.

They are separable in frequency, though: the comb is 22 narrow lines, the edge is broadband.
Zeroing the comb bins blockwise removes nearly all the comb's power while costing the edge
only the small fraction of its spectrum lying under those lines.

| | PPS ON | PPS OFF |
|---|---|---|
| comb ON, **lines notched** | **24.3 / 21.7 σ** | 7.9 σ |
| comb ON, un-notched | 11.3 / 8.1 σ | 7.6 σ |
| comb OFF | 91.9 / 86.8 σ | 18.7 σ |

So **the notch is what makes coexistence work** — roughly 3× discrimination where there was
none. But it is expensive: 24 σ with the comb present against 92 σ without.

## What this means, and what it does not

**The epoch is obtainable on a receiver with no timestamps.** That was the last of the three
obstacles to absolute timing on the dongle; the other two (fringe ambiguity, sample loss)
were cleared earlier the same day by direct sampling and by the direct `librtlsdr` path.

**It has not yet been used.** Detecting the pulse and *using* its position to pin the comb's
epoch are different steps, and the second has not been done. The honest status is that the
two-rate τ separation is now unblocked in principle, not that it has been demonstrated.

**There is a level-balance decision hiding here.** The comb currently runs through a 20 dB
pad and the PPS through 10 dB, and in that configuration the comb costs the pulse a factor
of four in significance. Since both are injected deliberately, their relative amplitude is a
design parameter, not a fact — and it now has a measured cost function attached to it.
Attenuating the comb further would buy back PPS margin at the expense of comb SNR, and the
optimum depends on how much of each the final measurement needs.

---

## Headline figure, added 2026-09-25 when the distilled memory graduated here

**The injected PPS is detectable on a timestamp-less RTL-SDR at 91.9 σ**, by folding the envelope at the
**dongle's own half-second** and searching the period. So the epoch is obtainable on a receiver that
cannot timestamp at all — and **the comb must be notched for the two to coexist** in one capture.

The 91.9 σ figure was absent from this page while the memory index carried it.
