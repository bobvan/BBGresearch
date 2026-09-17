# Injector comb leakage: nothing detectable, conducted or radiated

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

## CONDUCTED at the antenna port — the measurement with guaranteed sensitivity

tinySA in place of the antenna, through a **30 dB external pad**, comb switched at the PHC.
Unlike the whip runs this has a known reference: the pad is a fixed offset, so a level here
converts directly to the power a fitted antenna would receive.

**Safety order.** Started at maximum internal attenuation (30 dB) and worked down, because
the comb reaches this port through a resistive combiner with no attenuation of its own and
a tinySA Ultra's damage threshold is ~+10 dBm.

**A real distribution check, not just extremes.** The probe's readings tracked internal
attenuation almost exactly (−31 dB from att30 to att0), which is the signature of an
instrument floor displayed input-referred, not of a signal. Confirmed by distribution:

| band | sd | distinct values | reading |
|---|---|---|---|
| 520–524 MHz | 1.73 dB | 21 | **instrument floor** (quantised, clustered at −115) |
| 88–92 MHz | 2.80 dB | 59 | floor plus a few real carriers |
| 0.2–0.7 MHz | **7.12 dB** | **311** | **real spectrum with structure** |

### Result — no comb at the port

| band | on−mid, comb ON | comb OFF | median(ON−OFF) | bound at the port |
|---|---|---|---|---|
| 0.2–0.7 MHz | −1.56 dB | +0.69 dB | +0.25 dB | **−56.6 dBm** |
| 1.0–1.5 MHz | +2.00 dB | +0.00 dB | +0.50 dB | **−86.1 dBm** |
| 88–92 MHz | +2.03 dB | +0.50 dB | +1.50 dB | **−86.7 dBm** |
| 520–524 MHz | +0.00 dB | −0.50 dB | +0.50 dB | **−85.5 dBm** |

The LF band does carry real structure, but it is **not comb-correlated**: on-grid changes
−1.22 dB between comb on and off while mid-grid changes +1.03 dB, and the largest
single-point excess (+17.5 dB, 0.3949 MHz) falls at **12.340 harmonics of 32 kHz** — not a
multiple, so not ours. It is ambient coupling, most likely AM broadcast.

**So: no comb escapes the antenna port above −86 dBm at VHF/UHF, or −57 dBm in the AM band.**

### The pad is now the binding limit

Sensitivity is set by the 30 dB pad, not by the instrument. It was the right call while the
port level was unknown, but the port has proven quiet: the largest real content is
≈ −42.8 dBm, which is ~53 dB below the tinySA's damage threshold. **Removing the pad buys
exactly 30 dB**, taking the bounds to ≈ −116 dBm at VHF/UHF and ≈ −87 dBm at LF.

### Gap: the PPS was not controlled for

Only the comb was switched. The PPS is present in both arms, it reaches the same port, and
a 1 Hz pulse is broadband with its energy weighted low — so it is a candidate for some of
the LF structure above. Testing it needs SDP0 switched the same way the comb was.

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
