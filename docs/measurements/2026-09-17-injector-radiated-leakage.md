# The injector radiates no detectable comb — a null, with its sensitivity stated

**Date:** 2026-09-17 · **Confidence:** measured (null result)

## Conditions

| | |
|---|---|
| Instrument | tinySA Ultra (tinySA4, v1.4-106), whip antenna, on NewHat |
| Settings | RBW 3 kHz, attenuator 0 dB, spur off, ext_gain 0 |
| Chain under test | comb → high-pass, no pad; PPS → 3 dB pad; resistive splitter; **injector antenna port terminated** |
| Control | comb switched at the PHC (SDP1 chan 1, 32 kHz), restored from the record |
| Geometry | whip on the bench at whatever coupling it happened to have — **not a calibrated antenna factor** |

This is a **radiated** measurement, not conducted. Conducted at the antenna port would give
port isolation; this gives the thing a neighbour actually experiences.

## Method: the control is comb on/off, and the detector is on-grid vs mid-grid

A whip on a bench sees a band full of broadcast, so no absolute level attributes anything
to us. Switching our own comb off and differencing is the only way.

Comparing maxima is a weak detector — ambient FM varies ~10 dB with programme material on
its own. So the same **on-grid versus mid-grid** statistic used on the dongle is applied to
the tinySA's own sweep: the midpoints between comb lines are empty for any duty cycle, so a
comb shows as a positive on-minus-mid with the comb on and ~0 with it off.

First attempt used `rbw auto`, which chose **850 kHz** — at that resolution a 32 kHz comb is
26 lines inside one filter and cannot appear as lines at all. Repeated at 3 kHz.

## Result: null

| band | on-grid − mid-grid, comb ON | comb OFF | difference |
|---|---|---|---|
| 0.202–0.700 MHz | +0.38 dB | −0.34 dB | **+0.72 dB** |
| 1.002–1.500 MHz | −1.00 dB | +0.00 dB | **−1.00 dB** |
| 0.103–0.800 MHz | −0.02 dB | −1.66 dB | **+1.64 dB** |

And point-by-point, median(ON − OFF) is **+0.00 dB in every band** (−0.50 dB in one).
Large individual differences (up to +29 dB at 90.9 MHz) are ambient broadcast varying
between sweeps, not us — 90.9 MHz is our known strongest FM carrier and FM channel power is
already recorded as unusable for exactly this reason.

**No radiated comb is detectable.** Low frequency was chosen deliberately: the comb envelope
is 1/f, so if it radiates anywhere it radiates hardest there.

## What the null is worth — the sensitivity, stated

| band | noise/ambient floor |
|---|---|
| 0.1–0.8 MHz | −86.5 dBm (ambient-limited) |
| 1.0–1.5 MHz | **−108.8 dBm** (the quietest band, instrument-limited) |
| 88–92 MHz | −107.9 dBm |
| 520–524 MHz | −99.7 dBm |

So the statement is: *no comb above roughly −87 dBm at the whip in the AM band, or
−109 dBm at 1–1.5 MHz, at this coupling.*

## What this does not establish

- **No antenna factor.** Without a calibrated antenna and a known distance this cannot be
  converted to field strength or compared against an emissions limit. It is a
  same-instrument, same-geometry null, which is what makes the comb on/off difference
  meaningful and the absolute number not.
- The low bands are **ambient-limited**, not instrument-limited, so a quieter site would
  push the bound down.
- Tested with the injector's antenna port **terminated**. Fitting a real antenna is the case
  that matters and has not been measured.
- `attenuate` on a tinySA is internal and the display is input-referred, so the reading
  correctly does not move when it changes — it is **not** a linearity check. An external pad
  is required for that and was not available.
