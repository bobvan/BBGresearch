# Combining network: resistive versus Wilkinson, changing nothing else

*2026-09-09. Same ATSC channel, same attenuators, same topology, same code — only the
three combining elements swapped. Predictions were written down before the swap.*

## What was predicted, and what happened

| prediction | outcome |
|---|---|
| Pilot signal-to-noise falls ~6 dB from the extra loss | **−5.9 dB**, 56.7 → 50.8 ✓ |
| Pilot differential barely moves (it is *not* noise-limited) | 11.25 → 13.70 mHz ✓ |
| Comb differential roughly doubles (it *is* noise-limited) | 5.67 → 4.42 mHz ✗ |
| The 200–300 MHz hole disappears | **confirmed, emphatically** ✓ |
| The pulse-per-second becomes detectable | **failed** ✗ |
| If both differentials move little, the network was never the limit | **confirmed** ✓ |

The comb prediction failed only because its premise did: the comb's signal-to-noise fell by
0.7 dB rather than 6, so there was no reason for its differential to double.

**The asymmetry is the useful part.** The pilot lost 6 dB of signal-to-noise and its
differential barely changed, while the comb — which sits close to its theoretical bound —
tracked its own signal-to-noise. That independently confirms the earlier conclusion that the
pilot's excess is intrinsic to the signal rather than a noise limit.

## The Wilkinsons had a passband hole

Comb level above the comb-off floor, identical setup either side:

| comb line | Wilkinson | resistive |
|---|---|---|
| 60.5 MHz | +33.3 dB | +41.4 |
| 100.5 | +34.7 | +42.3 |
| **200.5** | **+0.9** | **+27.9** |
| **300.5** | **−3.0** | **+31.6** |
| 400.5 | +36.0 | +33.4 |
| 500.5 | +24.1 | +36.9 |
| 584.5 | +24.8 | +23.4 |
| 700.5 | +29.8 | +44.0 |

The dividers are specified from 500 MHz; below that their quarter-wave sections misbehave,
and around 200–300 MHz they block almost completely. Resistive dividers are flat from DC
upward and are **better at most frequencies despite costing 6 dB more insertion loss** —
because a hole in the response costs more than attenuation does.

**Consequence:** for a wideband injected reference, resistive combining beats a matched
divider outside its design band, and the design band is easy to leave without noticing. This
would have silently ruined any measurement below 500 MHz.

## The pulse-per-second is still not detectable

At 30 dB of attenuation, through this network, it is not there. The control settles it: a
folded profile with the pulse **on** peaks at 460 ms and 16.5σ; with it **off** the same
peak is at 463 ms and 16.5σ. It is an interferer whose folded phase wanders a few
milliseconds between captures, not the injected pulse. The two largest on-minus-off
differences sit **107 ms apart**, not the 500 ms that the rising and falling edges of a 1 Hz
square would produce.

**Why it is harder than the comb, by construction.** What is injected on the timing pin is a
1 Hz *square wave*, so its radio-frequency content is two edge impulses per second. A 1 ns
edge spreads that energy from DC to roughly 350 MHz, of which a 10 MHz capture collects
about 3%. The comb, by contrast, concentrates its energy into discrete lines — ten of them
inside the same 10 MHz window. The comb is intrinsically far easier to detect, and that is
not a defect of the setup.

**What to try:** reduce the pulse attenuator from 30 dB to 5–10 dB and re-run the same
on/off control. If it is still absent, the alternative worth considering is dropping the
pulse from the radio path altogether and bridging the ambiguity with a **second, much lower
comb frequency** instead — a comb at 1 kHz would give 500 µs of unambiguous range with
energy in lines rather than spread across a continuum.

## Method note

Both failures in this session were caught by the same discipline and neither would have been
caught without it: **switch the injected signal off and repeat.** The false pulse detection
looked like 10 to 15 σ until the control was run.
