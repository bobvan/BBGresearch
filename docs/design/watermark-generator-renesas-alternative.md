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
