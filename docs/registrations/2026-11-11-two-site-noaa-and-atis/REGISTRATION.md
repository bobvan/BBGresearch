# Two-site NOAA and ATIS common view, FoB0 x FoB1 — registered before any FoB1 capture (Survey, 2026-11-11)
Bob, 2026-11-10: set up common-view runs for NOAA and ATIS; the hope is the vertical dipole gives ATIS at FoB0, which
had no ATIS common view before. Scope: BBG record, NOT the survey paper (Bob, 2026-11-09: common-view transfer stays out).
## Tier A — tonight, reception only (no timing): which stations are received at BOTH sites, and when
- FoB0: BBG1 on the VERTICAL dipole (TimeHat), vdipole Part 2 as registered: NOAA 90-min record at 162.475 MHz /
  240 kS/s (all seven channels), then the airband night (nightscan_v4, frozen v5a tunes and gain, 60 s cycle).
- FoB1: a NewHat receiver the lead assigns, on the same schedule and tunes, from the same UTC boundaries (the lead's
  call: NewHat's radios belong to bbgld). Raw to RAM only (SD budget).
- Per site, scored by the FROZEN tools unchanged: noaapauses.py (490331ca) per NOAA channel; airbandcarriers5.py
  (12b7c2cf) per ATIS target.
- Common view, per station: RECEIVED AT BOTH if each site's frozen verdict is OBSERVED. For NOAA additionally the
  co-occurrence of clean blocks: fraction of FoB0 clean 50 ms blocks whose UTC-matched FoB1 block (+-50 ms, host time)
  is also clean, against the product of the two clean fractions (independence). One transmitter's speech gaps should
  co-occur far above independence; (C1) per common NOAA station, co-occurrence >= 3 x the independence product.
- No timing claim: TimeHat's BBG1 is not watermarked, so FoB0 samples carry host time only (ms).
## Tier B — later, timing common view (NOT scheduled; needs Bob's wiring)
- Needs a watermarked receiver at FoB0 on the vertical dipole (e.g. the V feed into MadHat's comb/PPS combiner),
  and FoB1's watermarked chain. Then in-gap carrier phase at both sites, differenced: NOAA's common-view floor against
  PN511's 15-17 ns. Registered separately when the wiring exists.
