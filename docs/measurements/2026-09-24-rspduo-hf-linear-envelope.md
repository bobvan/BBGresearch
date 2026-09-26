# The RSPduo's HF linear envelope: one gain does not fit the band, and 2.5 MHz is outside it

**Date:** 2026-09-24 · RSPduo 1905005D32, Tuner 1 50 Ω, single feed, VOR dipole (cut
~113 MHz) mounted · 2.000 MS/s (honoured), BW 1536 kHz, **2.0 s captures**, AGC off,
RFGR 0 · **Confidence:** measured, `tools/rspenvelope.py`, bisected per band.

## The envelope

Target ADC peak **0.30**, against the documented ceiling of 0.40
(`rspduo-compression-and-bands`). IFGR is a gain *reduction*: larger = less signal.

| tune | IFGR | ADC peak | status |
|---|---|---|---|
| **2.5 MHz** | **59.0 (maximum)** | **0.558** | **⛔ too hot at minimum gain** |
| 5 MHz | 58.1 | 0.297 | ok — but 0.9 dB from the limit |
| 7.85 MHz | 50.2 | 0.272 | ok |
| 10 MHz | 53.2 | 0.292 | ok |
| 15 MHz | 48.0 | 0.345 | ok |
| 20 MHz | 52.9 | 0.314 | ok |

## Three findings

**1. One gain does not fit HF.** The required IFGR spans **48.0 to beyond 59.0** — an
11 dB range across six bands. A single setting is wrong in both directions at once,
which is what Survey measured independently the same night (ADC peak 0.15 to 0.65 at
one IFGR 52 across eight bands). At 52, this table says 2.5 and 5 MHz are over the
ceiling while 15 MHz is 4 dB under-driven and wasting the converter. **There is one
internal compression limit spanning bands, so a hot low band costs headroom
everywhere** — the two facts compound rather than average.

**2. ⛔ 2.5 MHz CANNOT be brought into the linear region by IF gain alone.** At IFGR
59.0, the maximum reduction available, ADC peak is still **0.558** — 40% above the
0.40 ceiling. So on this antenna and feed the band is outside the envelope, and the
remedies are **RF gain reduction (RFGR, untried here)** or an **external pad**, not
IFGR.

**Consequence: any RSPduo measurement at 2.5 MHz on this configuration was taken in
compression.** Survey's HF survey found WWV on 2.5 MHz; those numbers need that
caveat attached. This is the same failure that cost the 2026-09-22 campaign, found
before rather than after.

**3. 5 MHz has 0.9 dB of headroom.** IFGR 58.1 against a 59.0 maximum. It is inside
the envelope tonight and would leave it on any increase in signal level — and HF
broadcast levels move by more than 1 dB over an evening. **Treat 5 MHz as
conditionally usable and re-check its gain per session**, not per campaign.

## Why this had to come before any frequency-response or group-delay sweep

**A sweep at fixed gain across these bands measures compression, not response.** With
an 11 dB spread in the required IFGR, a single-gain sweep would put the low bands past
the ceiling and the high bands under-driven, and the resulting "frequency response"
would be the compression curve of the front end. That is precisely how the 2026-09-22
RSPduo campaign went wrong: it ran at ADC peak 1.04 with 6.33% of samples over 0.4,
and correcting the gain moved the comb grid 16.47 → 38.73 dB and the gate pass rate
from 3% to 99%.

## Method notes that cost something

- **Calibrated at 2.0 s, the length a real block uses.** Survey measured a 0.25 s
  capture under-reading a 2 s one by **1.7–2.2×** — calibrate short and you run 4–5 dB
  hot.
- **The rate was read back, not assumed.** 2 MS/s was honoured here; Survey measured
  100 kS/s and 200 kS/s both silently promoted to 2 MS/s.
- **The envelope is per (band, rate), not per band.** Narrower bandwidth needs
  materially more gain — at 10 MHz, IFGR 52 at 2 MS/s against 36 at 500 kS/s and 32 at
  250 kS/s (Survey). This table is the 2 MS/s column only.
- **The RSPduo re-enumerated four times** during this work (USB dev 058→061). It
  recovers on its own. The tool now retries a dirty capture three times.

### ⚠ A tool defect this measurement created and then found

The first pass reported **7.85 MHz as "edge at 0.100"** — apparently a band the gain
range could not reach. It was not: its low-IFGR probe had been lost to a USB
re-enumeration, and comparing `NaN` against the target is always False, so a capture
failure was rendered as an unreachable target. **Two unrelated findings under one
label.** Re-run with retries, 7.85 MHz needs IFGR 50.2 for ADC 0.272 — comfortably
inside. 5 MHz likewise reported a NaN peak *and* "bracketed: yes" in the same row.

Fixed: `capture_failed`, `too_hot_at_min_gain`, `too_cold_at_max_gain` and `ok` are
now distinct statuses. **Only 2.5 MHz survives as genuinely out of range**, and it
does so with a real number at a known gain.
