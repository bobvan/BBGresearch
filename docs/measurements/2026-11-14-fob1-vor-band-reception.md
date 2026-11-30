# VOR band at FoB1 on a dongle and a vertical dipole: no VOR-like carrier on the 180 of 200 channels examined; most of what is there is our own comb

**MEASURED** 2026-11-14, 15:00–15:17Z and 19:23Z, at FoB1. Author: Survey; the lead ran the captures on NewHat. The rule was
registered and hashed before any capture (registration 232e3d3f, with one dated revision from the lead's safety review that
left the rule unchanged). Registration, scripts, hashes and the result note are in `docs/registrations/2026-11-14-fob1-vor-band/`. Results:
`/exp/survey/fob1_vor/results/`. Reception and identity only: this receiver has no timing watermark, so no frequency or
stability figure is given.

## Why

At FoB0 one carrier in the VOR band, at 114.55 MHz, carries a VOR's 30 Hz amplitude modulation
([2026-11-13](2026-11-13-x310-vor-candidates-and-11455-stability.md)). Bob asked whether FoB1 receives any VOR. The two
sites already receive different airport voice stations ([2026-11-12](2026-11-12-two-site-noaa-and-atis-reception.md)).

## Setup

| | |
|---|---|
| receiver | NESDR2 (NooElec NESDR SMArt v5), tuner mode, on NewHat |
| antenna | vertical 1.14 m wire dipole in an attic. ⚠ VOR is horizontally polarized, so this antenna is cross-polarized to it; the 2026-11-10 A/B measured 7–13 dB for the opposite mismatch |
| capture | 2.048 MS/s, 60 s per tune, gain 29.7 dB, raw to RAM, pulled to gt and reduced there |
| tunes | 109.025, 111.025, 113.025, 115.025 and 117.025 MHz (25 kHz off the 50 kHz channel raster, so the tuner's own DC term sits on no channel) |
| coverage | **180 of the band's 200 channels.** The reducer uses the central 90 % of each capture, and the tunes are 2 MHz apart, so four channels fall in each gap between pieces. Not examined: 108.00–108.10, 109.95–110.10, 111.95–112.10, 113.95–114.10, 115.95–116.10 and 117.95 MHz |
| not recorded | the state of FoB1's garage LED lights, which raise the floor when on |

**Deviations from the plan:**
- **Coverage was smaller than registered.** The registration said the five tunes together covered 108.0–118.05 MHz. That
  was wrong: it took each capture's full width, where the reducer keeps the central 90 %. Twenty channels were not examined.
- The fifth tune missed its window in the morning. Each piece took about five minutes to pull and reduce, longer than
  allowed for. It was taken at 19:23Z, four hours after the other four, so it is a different hour and possibly a different
  noise floor.
- All five pieces were clean: full length, return code 0, no lost-sample report, no clipping.

## Rule (as registered)

- **Candidate:** a line at least 15 dB over the piece's median in 1 Hz bins, within ±2.5 kHz of a 50 kHz VOR channel.
- **VOR-like:** a candidate whose carrier is at least 20 dB in 1 Hz after reduction, with 30 Hz amplitude modulation of at
  least 10 dB and the 9960 Hz subcarrier's in-band excess of at least 0.5 dB on both sides.
- **Excluded:** a candidate within 300 Hz of a comb-ladder line found in the same piece, or at 115.200 MHz ± 3 kHz, which is
  four times the dongle's 28.8 MHz crystal.

## Result

**No VOR-like carrier was received at FoB1 on the 180 channels examined** (108.15–117.90 MHz, less the four gaps listed under Setup).

Of 41 candidates:

| group | count | channels (MHz) |
|---|---|---|
| on the host's own comb, within 80 Hz of a ladder line in the same piece | 25 | 110.50, 110.70, 110.95, 111.15, 111.65, 112.55, 113.70, 114.15, 114.40, 114.70, 115.30, 115.35, 115.75, 115.80, 116.25, 116.30, 116.55, 116.65, 116.70, 116.90, 117.15, 117.20, 117.35, 117.60, 117.70 |
| on the comb, by extending the ladder (see below) | 2 | 108.90, 109.35 |
| the dongle's own crystal, 4 × 28.8 MHz | 1 | 115.20 (39 dB) |
| a steady carrier, scored, **not VOR-like** | 1 | 117.45: 21.7 dB in 1 Hz; 30 Hz modulation 0.2 dB; subcarrier excess 0.0 and −0.1 dB |
| weak, phase not trackable, origin unknown | 12 | 108.15, 108.85, 109.30, 109.90, 112.50, 113.50, 115.85, 116.75, 117.10, 117.50, 117.55, 117.65 |

- **Only one candidate had a carrier steady enough to score,** at 117.45 MHz, and it carries neither VOR signature.
- **The other 40 could not be scored.** Their phase could not be followed from one tenth of a second to the next, which is
  what a comb line with its sideband structure, or a weak intermittent signal, gives. By the rule none is VOR-like.
- **114.55 MHz,** the VOR-like carrier at FoB0, was not a candidate here (under 15 dB).

### The comb

- **NewHat's own comb reaches this antenna.** The four pieces from 110 to 118 MHz each hold 30 to 46 lines on a regular
  ladder, 64.000 kHz apart in the morning pieces and 32.000 kHz apart in the 19:23Z piece, with ladders of 8.000 kHz
  spacing beside them. That is the pattern of the 32 kHz comb and its edge-sawtooth sidebands (GLOSSARY, *f_m*).
- **The first piece (108–110 MHz) found no ladder of its own,** so its six candidates were not tested by the rule. Extending
  the 64 kHz ladder of the later pieces down into its band puts 108.90 and 109.35 MHz each 9 Hz from a ladder line. A
  match that close on a 64 kHz grid does not happen by chance, so those two are counted as comb. This step was not in the
  registration.
- **The finer 8 kHz ladders cannot be used the same way.** There are six of them with different offsets, and a random
  frequency falls within 300 Hz of one of them almost half the time. So the four other candidates in the first piece stay
  "origin unknown".

## Bounds

- **"Not received on this antenna in these minutes", not "not receivable at FoB1".** One 60 s look per tune, a
  cross-polarized dipole, a consumer dongle.
- **The comb is the larger obstacle than the noise.** In four of five pieces most lines above 15 dB are ours, and a weak
  VOR on or near a comb line would be excluded with it.
- **Twenty channels were not examined** (listed under Setup). All three of FoB0's candidate frequencies of 2026-11-13
  (113.90, 114.55 and 117.90 MHz) are among the 180 that were.
- The garage lights' state is unknown, and the fifth piece was taken at a different hour from the rest.

## What this changes

- **VOR joins airport voice as a class the two sites do not share.** FoB0 receives one VOR-like carrier; FoB1, on this
  antenna, receives none.
- **A horizontal antenna at FoB1 is the fair test.** Until then this is a bound, not a site property.
- **Side effect on the bench:** three dongles streaming at once on NewHat's USB did not disturb the continuous channel 33
  observation during the morning run (the lead's check: no drop events in 15:00–15:20Z).
