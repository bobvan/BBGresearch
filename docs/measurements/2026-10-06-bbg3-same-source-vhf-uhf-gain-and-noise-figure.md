# BBG3 (RTL-SDR Blog V4 clone) against a known source: NF ≈ 10–12 dB at 300–520 MHz, ≈ 22 dB at 161 MHz

**Date** 2026-10-06, 00:49–01:02Z · **host** TimeHat (3 A supply; BBG3's plug-in at 19:48:16 local reset the i226 twice, so SDP0
was re-armed 00:49:25Z and proven) · **source** TimeHat i226 SDP0 PEROUT **1.25 MHz** (tick-clean: 400 ns half-period = 50 ticks),
PHC adj 0 · **path** TimeHAT SMA out → 50 cm → **pad B (29.84 dB)** → DUT; the SAME path was read on the tinySA first, giving the
injected line levels **−62.89 / −68.36 / −73.95 dBm at 161.25 / 301.25 / 521.25 MHz** (each the mean of 3 reads; within 0.6 dB of
the 1/n prediction from the 1.25 MHz line; absolute ±1 dB, see `2026-10-05-tinysa-shape-from-a-1mhz-perout-square.md`) · **DUT**
`rtl-BBG3` (EEPROM serial read back, "Blog V4", R828D), tuner mode, 2.048 MS/s, tune 300 kHz above each line · **tools**
`tools/dongleuhf.py`, `tools/donglefloor.py` · **status: MEASURED**. Raw: `~/combprove/dongleuhf-BBG3-*.json`,
`donglefloor-BBG3-*.json` (TimeHat).

## Conversion gain (line dBFS − injected dBm), eight nominal gains

| nominal gain | 0.0 | 3.7 | 14.4 | 20.7 | 29.7 | 37.2 | 43.4 | 49.6 | span |
|---|---|---|---|---|---|---|---|---|---|
| 161.25 MHz | 3.0 | 14.0 | 21.2 | 30.4 | 38.9 | 46.3 | 50.9 | 55.4 | 52.4 |
| 301.25 MHz | 8.5 | 17.8 | 23.5 | 31.1 | 39.8 | 48.0 | 53.4 | 58.3 | 49.8 |
| 521.25 MHz | 11.0 | 19.9 | 26.9 | 33.5 | 41.7 | 49.6 | 55.9 | 60.2 | 49.1 |

Monotonic everywhere; no clipping (peak ≤ 0.53 FS at 49.6). Like BBG1's R820T, the nominal labels are not decibels (0 → 3.7
nominal delivers 9–11 dB). Conversion at a given gain rises ~5–8 dB from 161 to 521 MHz at the low end of the table, ~3 dB at 29.7.

## Noise floor — and the source-noise control

The floor was first measured beside the comb lines (lines and ±30 kHz excluded). Because a jittery square carries broadband noise
of its own, the floor was **re-measured with SDP0 driven at 1 Hz** (no UHF energy; driven, not NONE) at the same tunes and gains and
referred to the input through the conversion above. The two agree within ±2.5 dB everywhere (the comb adds ~1–2.4 dB at the top
gains at 301/521 MHz), so **the floors are BBG3's**. Receiver-only floor at 49.6 dB and NF = floor − (−174 dBm/Hz):

| line | floor (dBm/Hz) | **NF** | note |
|---|---|---|---|
| 161.25 MHz | −151.9 | **≈ 22 dB** | flat from 43.4 → 49.6: front-end-limited, so this IS the NF |
| 301.25 MHz | −163.6 | **≤ 10.4 dB** | still improving at the top step: an upper bound |
| 521.25 MHz | −161.7 | **≤ 12.3 dB** | still improving: an upper bound |

## Reading

- **BBG3 is an ordinary RTL-class UHF receiver** (NF ≈ 10–12 dB at 300–520 MHz) and **~10 dB worse at VHF (161 MHz)**. The V4
  design switches input filter paths by band; a VHF path with more loss ahead of the LNA is the candidate, NOT established.
- **Bob's question — why does NANO1 get UHF (PN511 field sync, PPS parity) and BBG3 not?** BBG3's UHF front end is not an obvious
  culprit: its UHF NF and gain are unremarkable. The comparison that raised the question crosses the MadHat antenna move (BBG3 only
  ever saw the ~10 dB weaker indoor feed; NANO1's 14–17σ field sync was run11's feed). The decisive datum is NANO1 through THIS
  same path, pending.
- dBm anchor: generator label ≈ tinySA to ~0.3 dB on two hosts, ±1 dB absolute; NF inherits it.
