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

## Antenna fitted — still null, but now the control question bites

**Bob's observation, and it reframes the first run: the terminated sweep was the CONTROL,
not the measurement.** It establishes what the enclosure and cabling radiate. With a real
antenna on the injector's port, anything *extra* has come out of that port.

Repeated with the antenna fitted, identical settings and bands:

| band | terminated, ON−OFF | antenna, ON−OFF |
|---|---|---|
| 0.20–0.70 MHz | +0.72 dB | −0.50 dB |
| 1.00–1.50 MHz | −1.00 dB | +0.00 dB |
| 0.10–0.80 MHz | +1.64 dB | +2.05 dB |

Point-by-point median(ON−OFF) is **0.00 dB in every band in both runs**. Still null.

## ⚠ THE POSITIVE CONTROL FAILED, SO THIS NULL BOUNDS NOTHING

A null is only worth its demonstrated sensitivity, and this one has none.

The gigabit-PHY raster at 156.25 kHz spacing is the natural positive control — Survey
measured it at 37–45 dB over local median, and **NewHat has two gigabit PHYs linked at
1000 Mbit/s a few inches away** (`eth0` and `eth1`, both `carrier=1 speed=1000`), so the
source is definitely live. Testing the whip's sweeps on a 156.25 kHz grid:

| band | PHY raster 156.25 kHz | our comb 32 kHz |
|---|---|---|
| 88–92 MHz | +1.00 dB | −0.50 dB |
| 0.10–0.80 MHz | −0.36 dB | −0.62 dB |
| 520–524 MHz | +0.75 dB | +0.50 dB |

**The whip cannot see the PHY raster either.** An unbiased cepstral search over the same
sweeps finds no periodic line structure at any spacing that differs between comb on and
comb off.

So the measurement has not been shown capable of detecting a radiated comb, and
**"no leakage detected" cannot be distinguished from "no sensitivity".** No leakage bound
should be quoted from these runs.

## What it does suggest, and what to measure instead

That the raster is invisible to a whip a few inches from two live gigabit PHYs, while
Survey measured it strongly in the X310's RX2 coax — *and* recovered 18.9 dB by re-routing
that coax, and lost it entirely by terminating RX2 — points one way: **this class of
interference couples into cable, it does not radiate into the room.** Near-field coupling
into the antenna feed, not far-field emission.

If that holds, the injector's threat model is **conducted port isolation**, not radiated
emission — which is convenient, because conducted is the measurement with guaranteed
sensitivity: the comb level going in is known, so the level coming out the antenna port is
a direct number and a PCB-specifiable one.

**Next measurement:** tinySA on the injector's antenna port in place of the antenna, with
the comb level at the receiver as the reference. Needs an external pad first — the comb
through a resistive combiner with no pad could be strong, and a tinySA Ultra's damage
threshold is around +10 dBm.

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
