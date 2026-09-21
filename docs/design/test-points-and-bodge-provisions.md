# Test points and bodge provisions

**2026-09-17.** Where to put u.FL connectors on the BBG boards, argued from a specific list:
**the measurements this project could not make in the week before the design started.** Each
one below cost real time, and each has a footprint that would have resolved it.

## The list, from failures rather than from imagination

| what we could not measure | cost incurred | test point that resolves it |
|---|---|---|
| **Is this SDP actually driving?** | most of a day. Two remote proxies were built and both read flat, because a muxed-and-programmed pin looks identical to a driving one from the far end | **u.FL on each SDP, at the driver, ahead of its pad** |
| **The comb's edge rate and duty** | the drive-versus-edges fork is still open; duty is inferred from harmonic ratios rather than measured | same point — but it must be **scope-able**, i.e. a real coax ground, not a probe with a flying lead |
| **Comb level before and after the pad** | the 30 dB pad was blamed for a deficit that turned out not to exist | **u.FL either side of the comb attenuator** |
| **Comb level before and after the high-pass** | the filter's benefit is known from a VNA, not from the assembled chain | **u.FL either side of the filter** |
| **What actually leaves the antenna port** | port isolation is a PCB requirement with no number attached to it | **u.FL at the combiner output** |
| **Receiver conversion gain vs frequency** | a 24 dB-wide bound on comb reach that no amount of analysis could narrow | **u.FL at the receiver side of the combiner**, so a known level can be injected |
| **Is the GNSS PPS arriving at the pin?** | diagnosed by software timestamping because there was nowhere to look | **u.FL on the PPS input** |
| **The 25 MHz oscillator** | the spur-steering proposal has no way to verify the offset it applies | **u.FL or at minimum a ground-referenced pad on the oscillator output** |

**One entry that is NOT a test point:** the 156.25 kHz PHY raster radiating into the coax. That
is a shielding and layout problem — 18.9 dB of it came from re-routing one cable — and a
connector does not help. Do not let a test point stand in for a keepout.

## The bodge provision: series 0 Ω between two u.FL

The pattern that buys the most:

```
   ──────[ u.FL A ]────[ 0R ]────[ u.FL B ]──────
```

- **Both fitted, 0 Ω in place** — either connector is a tap.
- **0 Ω removed** — the path is broken with no trace cutting. Inject at B, or take the signal
  out at A into external kit and back in at B.

That is what turns a design goof into an afternoon rather than a respin. Every block boundary
in the injector chain deserves one: driver → pad → filter → combiner → port.

## u.FL specifics that matter here

- **Stub effects are not a real concern at our frequencies.** A u.FL tap is a few millimetres.
  At 545 MHz, one wavelength in microstrip is roughly 275 mm, so a 3 mm stub is about **1% of a
  wavelength** — electrically invisible. The added capacitance (~0.2 pF) is likewise negligible
  into 50 Ω. This objection comes up and it does not apply below a gigahertz or so.
- **~30 mating cycles** is the rated life. These are bring-up and calibration connectors, not
  operational ones. Anything touched routinely should be SMA.
- **The ground is the point.** At UHF a scope probe's ground lead is an inductor and a loop; a
  u.FL gives a proper coaxial return. That difference is exactly why the edge-rate measurement
  keeps being deferred.
- **Populate on prototypes, DNP on production, keep the footprints.** The footprint costs
  nothing on a board already routed for it; the connector costs cents. Losing the footprint
  costs a respin.

## What to check before committing the placement

- **Does the u.FL sit where a 50 Ω environment actually exists?** Tapping a CMOS output
  directly is useful for a scope but the reading is not a level in dBm. Say on the silkscreen
  or in the doc which points are calibrated and which are indicative.
- **Can the antenna port be terminated?** It can today, and that single capability is what makes
  the receiver-gain calibration possible at all. Keep it.
- **Is there a point where the injector can be fully disconnected** so the receiver sees only the
  antenna? That is the other half of the same measurement and is currently done by unplugging.

## Related

- [hardware self-tests](../reference/hardware-self-tests.md) — several Tier-3 calibrations in
  that list are blocked precisely on the points above.
- [steering the PHY spurs](steering-the-phy-spurs.md) — needs the oscillator test point to verify.
