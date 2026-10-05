# An alternative watermark generator: the Renesas 8A34002 ClockMatrix on Timebeat clocks

**Bob, 2026-10-05:** *"We have Timebeat clocks with the Renesas clockgen; they have a PPS output and a second frequency
output commonly used for 10 MHz that could be our comb. Far more programmable than the Intel PHC. I want to understand the
potential benefits — and whether the injector board should work with the i210 Pi HAT or a Timebeat clock."*
Status: exploration. Facts from PePPAR-Fix (consulted 2026-10-05) are marked as theirs; nothing here is measured by us.

## What PePPAR-Fix established (their records)
- The part is the **Renesas 8A34002 ClockMatrix**, on both the Open Time Card (OTC) and the OTC Mini PT; the 8A34xxx family
  shares one register set. Programmed over **I2C from the host** (the access details are board-specific and
  kept private); the register map is Renesas's public programming guide
  for the 8A3xxxx family.
- **Coherence — the deciding property — is YES on the OTC:** the PHC and the ClockMatrix are on one timebase there (how is board wiring, kept private), so the PHC
  that serves time and any comb synthesised by the ClockMatrix share **one timebase by construction**. ⚠ Documented for the
  OTC only; the Mini's wiring differs and is **not** known to do the same — verify per board (Bob holds the private wiring
  notes).
- They use it as a **servo** (DCO frequency writes, hitless, 0.11 fppb resolution, ±244 ppm), never as a frequency
  generator: **no output spectra, no spur or phase-noise measurement exists**, and whether an output-divider change is hitless
  is unknown. A 1 PPS reference forces DPLL bandwidth ≤ 20 mHz (alignment is a one-shot phase snap, not tracking). The chip
  can come up unconfigured (all registers 0xFF) after a physical move.

## Why it could matter (derived, against the i210 limits we measured)
| i210 PEROUT limit | measured cost | ClockMatrix, if its output stage behaves |
|---|---|---|
| edges on an 8 ns tick → sawtooth PM, f_m, M·f_m | −14 kHz comb displacement at 519 MHz; harmonic-fit intercept unusable above VHF | **if** the output is an integer divider off a ~13 GHz VCO, the tick is ~75 ps — the PM order at 519 MHz is M ≈ f_RF·tick ≈ 0.04 instead of ~4, so the sidebands become negligible; **if** a true phase interpolator, none at all |
| realisable set 2^c·5^d; period must divide 1 s | 64/12.8 kHz impossible | near-arbitrary frequency |
| 28.8 MHz = 900 × 32 kHz | dongle crystal harmonics exactly on the comb grid | choose a spacing incommensurate with 28.8 MHz |
| one fixed comb | spurs and comb lines indistinguishable | move the comb and watch which lines move; spacing per observation; two combs as a vernier (speculative) |
| forced 50 % duty, SDP0-slaved δ | the δ saga | specified outputs |

**PePPAR-Fix's sharpening, adopted as the first datasheet question:** is the output edge placed by a **counter in a clocked
domain** or by a **phase interpolator**? A counter gives a finer tick and the same sawtooth disease (`f_m = f_out ·
frac(period/tick)`), worst in the middle regime where it sweeps once across a run and masquerades as drift. The ~75 ps
figure above is the counter case and is still ~100× better than 8 ns; the interpolator case is better still. Fractional-
divider spurs are the other unknown.

## Injector board: generator-agnostic (lead's recommendation)
Design the injector around **SMA inputs for "PPS" and "comb"** with a defined input standard (3.3 V LVCMOS covers the i210
SDP; an LVDS/HCSL receiver or AC coupling as a footprint option for a ClockMatrix output), not a hard-wired pin header.
The same board then takes the i210 Pi HAT, a Timebeat output, or the function generator as a lab reference, permits A/B of
generators without rework, and fits the two PPS IN/OUT comparison pairs. Cost: connectors and an input buffer.

## First experiment, when a Timebeat box is on the bench
Same dongle, same tune, same injector: i210 comb vs ClockMatrix comb. Read line purity (sidebands), the harmonic-fit
intercept at UHF, and the envelope. One capture pair decides whether to design around it.

## Amendment 2026-10-05 — a REGIME change, not a 100× improvement (PePPAR-Fix's framing, our measured model)

PePPAR-Fix pointed out that the i210's failure was never "sidebands present" but **the dominant line not being the
carrier** — the fitter locking onto the wrong order — and that a ~100× finer tick moves that failure out of the band
rather than scaling it. Their numbers used sinusoidal PM (Bessel J₁/J₀). Our edge-truncation PM is a **sawtooth**, whose
order weights are `sinc²(f_RF·tick − M)` — **measured**: it predicts the HF satellites at −21.8 dBc at 9.4 MHz, where
−22 dBc was observed (2026-09-28 sawtooth page). Recomputed with that model (order spacing in cycles, `f_RF·tick`):

| tick | 9.4 MHz | 90 MHz | 519 MHz | dominant order at 519 MHz |
|---|---|---|---|---|
| i210, 8 ns | next order −21.8 dB | **order 1 dominant, next −8.2 dB** | order 4 dominant, next −14.9 dB | **M = 4** — the carrier is gone |
| ClockMatrix, 76.9 ps (if counter off a ~13 GHz VCO) | −62.8 dB | −43.1 dB | **−27.6 dB** | **M = 0** — the carrier dominates |

**Crossover (first order equals the carrier, f_RF·tick = 0.5): 62.5 MHz for the i210, ~6.5 GHz for a 76.9 ps tick.** The
i210 is past it over most of our band, where the dominant order hops with frequency and `adj` — the mechanism behind the
UHF intercept failure. A 76.9 ps counter keeps the carrier dominant to ~6.5 GHz, with a bounded, predictable, subtractable
first-order sideband (−28 dB at UHF) — a qualitatively different thing to design against. The conclusion is PePPAR-Fix's;
the numbers are the measured sawtooth model's (their Bessel figures overstate the sideband — 0.126 amplitude at 519 MHz vs
0.042 here — but agree on the regime). **Load-bearing assumption, theirs to flag and ours to confirm from the datasheet:**
the ~13 GHz VCO and that the output divider runs off it directly; the crossover scales as 1/tick. Interpolator vs counter
remains the first question — the regime argument says how much a counter would cost, not whether to ask.
