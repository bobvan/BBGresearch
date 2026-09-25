# First true transmitter-to-transmitter differential: two ATSC pilots in one capture (2026-08-30)

**Conditions.** SDRplay RSPduo (`1df7:3020`, serial 1905005D32) on MadHat, folded-T antenna through a
3 dB resistive splitter to both tuner inputs. Graduated from memory 2026-09-25.

## Mode determines bandwidth — the fact the result rests on

| mode | channels | max rate |
|---|---|---|
| `MA` (Master) | 1 | 2 MSps |
| `DT` (Dual Tuner) | 2 coherent | 2 MSps each |
| *(omit mode)* single tuner | 1 | **10.66 MSps** |

At **8 MSps** the capture spans **523.309–531.309 MHz — an 8 MHz window** — holding ATSC **ch23 and ch24**
(6 MHz apart) in **one capture through one LO**. **The 8 MHz window is the enabling fact**: it is wider
than the channel spacing, which is what makes a true transmitter-to-transmitter differential possible at
all, and it is the one thing the RTL-SDR cannot do. Pilots at −2.9 Hz and −47.7 Hz from nominal, lines at 54 and 58 dB.

## Results

- **Static differential:** measured spacing − 6 MHz = **−44.8 Hz ≈ 85 ppb** of carrier. FM's two stations
  were 3500 ppb apart, so **ATSC is ~40× tighter**, measured directly rather than inferred.
- **Accidental validation of the architecture.** Between runs the RSPduo LO drifted ~18 Hz — both pilots
  moved together — but the **difference reproduced to 0.1 Hz** (−44.56 vs −44.44). That is exactly the
  common-mode cancellation the differential architecture rests on, obtained for free.
- **720 s phase run: differential TDEV 299 ps at τ = 1 s** (ADEV 5.18×10⁻¹⁰) against FM's 13,300 ps —
  **44× better.** Differential ADEV is roughly **flat at 3–5×10⁻¹⁰ from τ = 1 to 200 s**, the signature of
  flicker frequency noise.
- **Still not LO-limited.** Per-station scatter 243° and 148° gave a differential of **264°** — *worse than
  either arm*, combining in quadrature. Independent per-transmitter and propagation effects dominate, as
  with FM.
- **Availability is the weak point, not precision.** Pilot amplitude fades with p10/median ≈ 0.3.

## Bring-up facts worth keeping

Debian ships nothing for SDRplay. Needs SDRplay API **3.15.2** (the standalone API, *not* the `install.sh`
on the downloads page, which installs the SDRconnect GUI) plus **SoapySDRPlay3 0.5.2** built from source
(`cmake`, `libsoapysdr-dev`). Two gotchas:

1. `SoapySDR.Device(<enumerate dict>)` fails with "no match" — use the **string** form `"driver=sdrplay"`.
2. **Gain is inverted.** Soapy's gain value behaves as gain *reduction*: gain 0 → −12.6 dBFS, gain 48 →
   −64.8 dBFS. **Low number = sensitive.** An autogain written for the RTL-SDR picks exactly the wrong end.

**External reference caveat:** the RSPduo's reference input expects **24 MHz**, not the 10 MHz a lab
rubidium typically provides. A converter is needed — verify before wiring.

**Implementation constraint:** the analysis must accumulate the single-frequency DFT **chunk by chunk**.
Buffering a whole second of 8 MSps (64 MB) and concatenating cannot keep up and the stream overflows.
Runs at 0.99× realtime with 1 discarded chunk in 720 s.
