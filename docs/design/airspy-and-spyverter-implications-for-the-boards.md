# Airspy receivers and the SpyVerter: what they would change on the HAT and injector

*Hardy, 2026-11-27, from the lead's notes passed on at Bob's instruction. **Design inputs, not requirements:** the parts
have not arrived and nothing here is measured by us. **[V]** vendor's page as Bob pasted it to the lead, **[L]** the
lead's memory or derivation, **[D]** my derivation, **[A]** assumed. Rev A's hardware decisions are on hold (Bob,
11-27), so nothing in the requirement checklists changes yet.*

## What Bob ordered (2026-11-27)

2 × Airspy Mini, 1 × Airspy R2, 1 × Airspy HF+ Discovery, 2 × SpyVerter R2. His reasoning: the receivers are the smaller
part of a node's cost, so twice a dongle's price is acceptable for future builds.

| part | figures | tag |
|---|---|---|
| Airspy Mini | 12-bit, 6 MS/s, ~5 MHz alias-free, tuner floor ~24 MHz, **no direct sampling** | [L, to verify] |
| Airspy R2 | 10 MS/s, an external clock input | [L, to verify] |
| SpyVerter R2 | RF in 1 kHz–60 MHz, up-converted to 120–180 MHz (f_IF = f_RF + 120 MHz); switched double-balanced mixer, conversion loss 5.2 dB typ, IIP3 +35 dBm, max RF +10 dBm; LO from an Si5351C on a 0.5 ppm VCTCXO; **a 10 MHz reference input**; LO leakage −42 dBm typ; RF low-pass 65 MHz, IF band-pass 120–180 MHz; powered from the receiver's bias tee, ~10 mA | [V] |

## The lead's seven points, with what each means for our boards

| # | the lead's point [L] | what the boards already have, and what would change [D] |
|---|---|---|
| 1 | **Inject the watermark ahead of the up-converter**, so comb and signal share the mixer and its LO, and a carrier measured against the comb cancels the LO whether or not it is locked | This is the injector's L leg as designed: antenna → DSA → filter → tap → out. Only the load changes, from a direct-sampling dongle to the converter's 50 Ω input. **New check:** the PPS edge's peak and the comb's level at that port against the converter's +10 dBm limit [V] and its mixer's linearity, set by the PPS and comb DSAs |
| 2 | **A 10 MHz output becomes worth a provision**, for the SpyVerter's reference input and the R2's clock input; not required for comb-relative work | ⚠ **The HAT has no disciplined oscillator to make it from.** Its 25 MHz TCXO runs free; the PHC is disciplined by a software rate correction inside the i210, and the crystal is never steered. A 10 MHz made from REF_25M (the injector's DNP Si5351 can do it in integer mode: ×32, ÷80 [D]) is **coherent with the TCXO, not with GNSS**, off by the TCXO's error, which bbgld knows as its applied correction. Still useful (every converter on the node shares one LO reference), but it must be described that way. ⚠ And **10 MHz is a WWV frequency**: a board-made 10 MHz is the leaked-carrier trap of H-OSC-10 by construction, so it needs that row's containment and test. The lead's caution stands: a shared reference for an up-converter's LO is a different question from one for a receiver's sampling clock (the "park the SDR clock a few ppm off" rule) |
| 3 | **The loopstick needs a buffer with a defined 50 Ω output**: the converter has 50 Ω in, no gain and 5 dB of loss, where the RSPduo's Hi-Z port has its own buffer | The injector's LF chain already is this: the TIA and ×10 stage (I-LF-1) with an analog output SMA (I-LF-8, DNP today). **That output would become fitted, and specified to drive 50 Ω** |
| 4 | **An LF/MF filter provision**, so AM broadcast does not eat the converter's and the 12-bit ADC's range | Already there for LF: the 4th-order low-pass at ~150 kHz after the summing node (I-LF-3). For a wide 0–5 MHz capture it would need a **bypass or a second, higher corner**, switchable |
| 5 | **LO leakage, −42 dBm at 120 MHz, comes back out of the converter's RF port** into anything shared, including the aircraft band and the comb path | The L and U legs have separate antenna ports on rev A, and the comb reaches each leg through its own 1 kΩ tap. So the path from the converter's input to the U leg is through two taps and the comb split [D]; the number needs working out against I-ISO. A low-pass at the L leg's output (below 65 MHz) costs little and removes it at the source |
| 6 | **USB:** an Airspy at 6–10 MS/s is 24–40 MB/s, so two on one USB 2 bus may not fit | A port-allocation rule for the HAT/node: one Airspy per USB bus, or on the Pi 5's USB 3 ports. It joins H-PWR-7/8 and H-MECH-5 as a node-level constraint. The data never touches the SD card (`sd-write-budget.md`) |
| 7 | **A free self-check to keep:** 30.048 MHz is reachable directly by an Airspy's tuner and through the converter (at 150.048 MHz); one comb line seen both ways measures the converter's LO error and delay | Keep both paths selectable: a 0 Ω/DNP or relay option that sends the L leg either to the converter or straight to the receiver |

## What I would hold open because of this

- **The injector's band plan and the L leg's load.** The lead's evaluation test 2 (is the PPS edge resolvable at UHF
  with 5–8 MHz of bandwidth?) could remove the HF retune from the design. Do not freeze the L leg before it runs.
- **D7, the LF ADC.** If an up-converter and a 12-bit receiver carry LF to the host, the board needs no LF ADC at all:
  the "bits cross the ribbon" requirement (I-LF-5) and the unproven Pi SPI readout both fall away, and the LF section
  shrinks to the TIA, the filter and a 50 Ω output. That is the buy-not-build route of `lf-receiver-buy-not-build.md`,
  now with parts on order.
- **The dongle count and type on a node** (H-PWR-7's load point was three RTL-SDRs; an Airspy draws more and streams
  more).

## For the London trip (12-06 to 12-12)

A SpyVerter ahead of an Airspy Mini covers 1 kHz–60 MHz with ~5 MHz of bandwidth [V/L], which is what eLoran cycle
identification wants and the RSPduo's narrow LF modes may not give. Whether they arrive in time, and whether a rod
needs gain ahead of a 50 Ω mixer input, are the two open questions; the RSPduo's Hi-Z port is the proven fallback
(`2026-11-27-wwvb-on-the-rspduo-hiz-port-with-a-ferrite-rod.md`).

## Is an up-converter an alternative to a dedicated LF SDR? (Bob's question, 2026-11-27)

**Yes, it should be evaluated as one, and it has a real chance of winning** [D]. Three ways to get LF into the host:

| route | for | against |
|---|---|---|
| **Up-converter ahead of the node's ordinary VHF/UHF receiver** | one receiver type for every band; the watermark injected ahead of the mixer makes the LO's error and the converter's delay common to comb and signal; several MHz of bandwidth, which eLoran cycle identification wants; nothing custom on our board beyond the amplifier and filter | **the LO sits 60–100 kHz from the wanted signal after conversion** (WWVB lands at 120.060 MHz, eLoran at 120.100 MHz), so the LO's feedthrough and its phase-noise skirt share the passband with a weak signal, and the feedthrough spends the ADC's range [D; the vendor quotes leakage at the RF port, not at the IF port]. 5 dB of loss and a 50 Ω input mean **gain is needed ahead of it**. The AM band is in the same capture unless filtered |
| **A receiver that tunes LF natively** (HF+ Discovery, RSPduo) | no LO beside the signal; the RSPduo's Hi-Z port took a rod directly and received WWVB (11-27) | narrower: well under 1 MHz of bandwidth; two more receiver types on a node; the RSPduo's vendor API is closed |
| **A baseband converter with no mixer** (our own ADC, or a 384 kS/s USB audio-class ADC) | the cleanest path: no LO, no tuner | our own ADC's gap-free readout into a Pi is unproven (build plan D7); a bought audio ADC stops at 192 kHz and was not confirmed on Linux |

**How to decide: one bench comparison, all three on the same rod and amplifier with the LF comb injected**, scored on
the comb-referenced timing noise at 60 and 100 kHz and on the floor beside the LO. The parts for all three are owned or
on order (RSPduo; HF+ Discovery; SpyVerter + Airspy Mini). The first thing to look at on the converter is the level of
the 120.000 MHz line at the receiver with the input terminated: that one number says how much range the LO costs.
