# X310 BasicRX: terminated baseline, known source, and why a 1.25 MHz comb cannot test it above 100 MHz (2026-10-07)

**Receiver:** X310 (MadHat's PTP switch, GNSSDO+-referenced), **slot B = `Basic RX (0x6301)`** (genuine Ettus ID, two frontends,
antennas A/B, ±250 MHz, no gain elements; UHD reports `gain 6.0/6.0` as on the LFRX). Slot A unchanged (WBX-120 F4B1A3). Swapped in
by Bob ~22:15Z, probed 22:20Z. **Tools:** `rxbaseline.py`, `x310dcclip.py`, `x310uhf.py` (median estimator), all at ≤ 6.25 MS/s on
MadHat with `usrp` per run · **Confidence:** measured, except where marked derived.

## Terminated baseline (both inputs on 50 Ω)

| | input A | input B |
|---|---|---|
| floor at gain 6, 6.25 MS/s | −145.5 dBFS/bin at 3 MHz; −148.4 to −150.9 from 10 to 95 MHz | 1.5–3 dB higher |
| features over floor + 20 dB per tile | 0–6 | up to 13 (near 50 MHz) |
| floor step for the 6 dB gain step (input A, 10/50/90 MHz) | **5.2 / 5.2 / 4.9 dB** | — |

**Input A is the cleaner input; use it.** The floor tracks the gain step, so the BasicRX is input-noise-limited like the LFRX,
≈ 5 dB lower in dBFS (no amplifier). **Tunes above 100 MHz are reported folded** (UHD: 110 → −90 MHz, 200 → 0): the board passes
1–250 MHz with **no anti-alias filter**, and the ADC samples at 200 MS/s.

## Known source, 1.25 MHz comb (22:30–22:35Z): good below ~30 MHz, confounded above

TimeHat SDP0 PEROUT 1.25 MHz → pad B (29.84) → 10 dB (10.11) → input A. DC clip check: settled peak 0.011 / 0.022 FS at gain 0 / 6.

| line (MHz) | 1.25 | 3.75 | 11.25 | 26.25 | 51.25 | 76.25 | 98.75 |
|---|---|---|---|---|---|---|---|
| conversion, gain 0 | −14.26 | −14.23 | −14.31 | −14.71 | −15.70 | −16.13 | −14.79 |
| conversion, gain 6 | −8.24 | −8.21 | −8.30 | −8.71 | −9.63 | −9.91 | −9.67 |
| NF from the 1 Hz floor, gain 6 | 33.0 | 30.7 | 30.2 | 28.5 | 28.9 | 28.8 | 28.4 |

**Gain step 6.0 dB. NF ≈ 28–31 dB** (no LNA; and with no anti-alias filter the 100–200 MHz zone's noise folds onto the measured
one, so ≈ 3 dB of that is the second zone's thermal noise, derived).

**Above 100 MHz this source tests nothing, and the reason generalises.** 200 MS/s is exactly 160 × 1.25 MHz, so the comb's grid of
odd harmonics is **symmetric about 100 MHz**: every line at f > 100 MHz folds exactly onto the line at 200 − f. The 201.25 MHz
"reading" was the 1.25 MHz fundamental (−45.31 dBFS both times), 161.25 sat on 38.75, and 241.25 on 41.25. **The same mirror
contaminates zone 1**: the line at f carries its image at 200 − f, negligible below ~30 MHz (the image is ≥ 16 dB down at 26 MHz)
but nearly equal at 98.75 MHz (image 101.25), which is why that reading rises. **Rule: to test any unfiltered, direct-sampling
receiver across Nyquist, pick a comb whose grid does NOT mirror onto itself (f_ADC / f_comb not an integer).**

## Known source, 7.8125 MHz comb (22:36–22:37Z): the response across both zones

7.8125 MHz is tick-clean (64 ns half-period = 8 ticks) and 200 / 7.8125 = 25.6, so every image falls 0.6 of a spacing off the
grid. Same cable, SDP0 re-armed 22:35:56Z, back to 1 Hz 22:37:42Z. Levels **relative to the fundamental** (its absolute level
was not measured at this frequency; the 1/n source model is DERIVED, and checked for this PEROUT's edges to 0.26 dB at 161 MHz by
the tinySA on 10-06):

| MHz | 23.4 | 39.1 | 54.7 | 70.3 | 85.9 | 101.6 | 117.2 | 132.8 | 148.4 | 164.1 | 179.7 | 195.3 | 210.9 | 226.6 | 242.2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dB re 7.8 MHz | −0.42 | −1.14 | −2.02 | −2.93 | −3.81 | −4.57 | −5.30 | −5.86 | −6.29 | −6.68 | −7.09 | −7.52 | −7.98 | −8.52 | −8.98 |

**A smooth roll-off with no step at the zone boundary**: −3 dB near 75 MHz, −6.7 dB at 164, −9 dB at 242 MHz. It agrees with
the 1.25 MHz run where that was clean (−0.42 here vs −0.45 at 26 MHz). In absolute terms (gain 0) the BasicRX converts at
≈ **−14.3 dB below ~25 MHz**, falling to ≈ −21 dB at 164 MHz and −23 dB at 242 MHz (derived: the flat-band absolute value
plus this table). That roll-off is the BasicRX / X310 ADC front end, not the source.

## What the BasicRX is for

**An LO-free, phase-simple receiver below ~30 MHz**: flat to 0.45 dB there, no mixer, no synthesiser, GNSSDO+-timestamped, which
makes it the cleanest delay reference on the bench at HF. Above that, **only with an external anti-alias filter**, or with a
source chosen so images land off-grid, as here. Its NF (≈ 30 dB) makes it a reference, not a sensitive receiver, like the LFRX.
Not run: input B with a source, and the noise-source passband (its unfiltered folding makes a noise measurement the sum of two
zones, so it would need a filter to mean anything).

Raw: `~/caleb-x310/basicrx-term-20261007.jsonl`, `x310uhf-basic-conv-20261007T2233*.json` / `…T2237*.json`,
`x310uhf-basic-floor-…T2235*.json` (MadHat).
