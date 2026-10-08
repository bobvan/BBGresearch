# Receiver comparison across the FoB0 bench (2026-10-07)

**Caleb.** A cross-receiver summary built from the raw run files of 10-04 to 10-07. It adds one revision (HF direct sampling,
below) and no new measurement. Rendered view with plots: https://claude.ai/artifact/3UWPupeZzK2D8LT7zfqCfP (a convenience; this page
is the record). Data: `2026-10-07-receiver-comparison.json`. Reduction: `tools/sdrcompare/` (extract on TimeHat and MadHat,
then `build_data.py`).

## The common footing

50 Ω load first; then TimeHat SDP0 PEROUT 1.25 MHz (tick-clean) through pad B (29.84 dB) at tinySA-measured levels (−62.89 /
−68.36 / −73.95 dBm at 161.25 / 301.25 / 521.25 MHz); then the broadband noise source through 46 dB. **NF comes from the comb-off
floor (SDP0 at 1 Hz) referred through each receiver's own conversion**, at the best setting where the conversion still rises with
gain (ADC peak < 0.9 and ≥ 2 dB per step). Absolute levels: tinySA CW within 0.07 dB of a Fluke-117-traceable generator level at 10
MHz (`2026-10-07-absolute-level-anchor-fluke-generator-lfrx.md`); UHF rests on the tinySA's response there (±1.5 dB).

| receiver | NF 161 / 301 / 521 MHz | passband −3 dB | clock | HW timestamps |
|---|---|---|---|---|
| X310 WBX-120 (gain 20) | 3.5 / 3.5 / 4.1 dB (1.4–3.2 at gain 31.5) | > 0.95 Nyquist | GNSSDO+ | yes |
| SDRplay RSPduo | 8.0 / 8.1 / 4.5 | ≈ 0.78 | — | no |
| Pluto clone (bias-corrected) | 9.3 / 9.8 / 10.0 | 0.85–0.88 | +17 → ≲ 0.5 ppm | no |
| NANO1 | 11.9 / 9.7 / 7.9 | ≈ 0.86 | +0.5 ppm | no |
| BBG1 | 12.3 / 10.2 / 11.9 | ≈ 0.86 | −1.0 ppm | no |
| BBG2 | 12.1 / 9.2 / 9.0 | ≈ 0.86 | +3.4 ppm | no |
| BBG3 (V4 clone) | 21.5 / 10.4 / 12.3 | ≈ 0.86 | ≈ 0.1 ppm | no |
| X310 LFRX | ≈ 35 dB at HF; flat to 0.44 dB 1–26 MHz | > 0.95 | GNSSDO+ | yes |
| X310 BasicRX | ≈ 28–31 dB below 100 MHz; −9 dB at 242 MHz | > 0.95 | GNSSDO+ | yes |

The rule-based numbers reproduce the per-receiver pages within ~1 dB (BBG2 at 161 MHz reads 12.1 here against ≈ 14 there,
because this rule admits one more gain step). RX-888 MkII: not measured (board fault, `lab-instruments.md`).

## Revision: the dongles' direct-sampling HF response is steeper than the 10-06 page said

The 10-06 five-receiver page (`2026-10-06-bbg3-same-source-vhf-uhf-gain-and-noise-figure.md`) divided the noise-source levels by
the source's slope as the **tinySA** saw it. The **LFRX**, verified flat with a known-shape comb, later measured that source at
≈ −20 dB/decade over 6–30 MHz, steeper than the tinySA's −12.8. Re-divided by the LFRX spectrum, relative to each dongle's own
10 MHz value: **BBG1 ≈ −12 dB at 1 MHz, −27 at 0.5 MHz; BBG2 ≈ −24 dB at 1 MHz, −40 at 0.5 MHz.** Below 2 MHz the source spectrum
is EXTRAPOLATED from 2–6 MHz (−19 dB/decade), so those points carry that assumption. The ordering is unchanged: BBG1 is the better
MF unit, and both inputs act as a high-pass. Only the depth changed.
