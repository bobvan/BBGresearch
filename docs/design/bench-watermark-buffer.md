# Bench watermark buffer and injection tee for MadHat (Bob, 2026-10-14)

**Hardy, 2026-10-14.** Bob asked whether the injector board's isolation could be prototyped at FoB0 from off-the-shelf
parts. This is that recipe, with its level budget. It replaces MadHat's ad hoc watermark chain (pads straight off the
SDP pins into resistive combiners) with what the injector board does: a buffered, source-terminated driver feeding a
high-value resistive tap.

Marks: **[DS]** datasheet, **[D]** derived, **[A]** assumed, **[M]** measured.

## Why, in one paragraph

On MadHat, every UHF channel's PN511 code timing carries a **1 Hz step of 0.3–0.7 ns that follows SDP0's state** [M].
- Caleb's model: SDP0's driver state changes the resistive combiner's antenna-port match. That modulates the echo
  between the bench and the roof antenna on the ~14 m, 75 Ω feedline (~113 ns round trip).
- Separately, the watermark level stepped twice from bumps (10-12 and 10-13).
- The board requirements this produced are in `hat-and-injector-architecture.md`, *The antenna port must not see the
  watermark drivers*. This page tests requirements 1–4 on the bench before the board exists.

## What changes in MadHat's chain

```
 today [A: the 09-26 topology; Bob to confirm]:
   SDP0 ─ 3 dB pad ─┐
                    ├─ resistive combiner ─┐
   SDP1 ─ 13 dB pad ┘                      ├─ resistive combiner ─ Wilkinson #1 ─ NANO1 / BBG2
   roof TV ant ── 14 m 75 Ω ───────────────┘

 bench recipe:
   SDP0 ┐  ≤ 5 cm   ┌ U1A ─ 47 Ω ─ SMA ═══ RG-316 (captive) ═══╗
   SDP1 ┘ (header)  └ U1B ─ 47 Ω ─ SMA ═══ RG-316 (captive) ═══╬═╗
                                                               ║ ║        injection tee box
   roof TV ant ── 14 m 75 Ω ── 75→50 min-loss pad ── SMA ──┬───╫─╫──┬── SMA ── Wilkinson #1 ── NANO1 / BBG2
                                                           │  4.7 nF│
                                                           │  R_PPS │      (both R's land ON the through line)
                                                           └ 10 nF ─┘
                                                              1 kΩ
```

Removed: the two SDP pads, both resistive combiners. Kept: Wilkinson #1, NANO1, BBG2, and the existing SDP0 → EXTINT
wire.

## Parts

| ref | part | notes |
|---|---|---|
| U1 | **SN74LVC2G17** (dual non-inverting Schmitt buffer), SOT-23-6 on a SOT-23-6-to-DIP breakout | VCC 3.3 V. 24 mA outputs, ~1 ns edges [DS, typical; verify on the scope]. Schmitt input, as on the HAT. Same 3.3 V swing as the SDP pins, so the UHF harmonic content should be no lower than today's, unless the i210's own edge is faster [A]. |
| — | 100 nF + 10 µF at U1 VCC | 3.3 V from the Pi header (pin 1 or 17); ground to the I210-T1 header GND (pins 1/3) |
| R_s ×2 | 47 Ω, 0805 or 1/8 W | source termination, ≈ 50 Ω with U1's R_on |
| J ×2 | SMA edge-launch on the buffer board | |
| W ×2 | RG-316 SMA–SMA, as short as the dressing allows | **captive:** tie both ends down; no flying leads (requirement 2) |
| tee box | Hammond 1590A die-cast (or a soldered copper-clad box), 4 × SMA bulkhead | ANT in, OUT, PPS in, COMB in |
| through line | ≤ 2 cm of stiff wire or 50 Ω microstrip, ANT pin to OUT pin | |
| R_PPS | **chosen from the table below** after measuring U1's ΔZ; 0805/0603 SMD | soldered **directly at the through line**, leads ≤ 2 mm. Coax between the R and the line would be an open stub on the antenna path. |
| C_PPS | **4.7 nF C0G** in series, coax side of R_PPS | high-pass at ~100 kHz: no PPS DC or LF content reaches a receiver input (requirement 4) |
| R_COMB, C_COMB | **1 kΩ**, **10 nF C0G** | ~15 kHz high-pass. 1 kΩ, because the comb is already hotter than it needs to be (see the budget) |
| P | **75 → 50 Ω minimum-loss pad**, e.g. Mini-Circuits UNMP-5075+ (BNC) [A: confirm the part and its band] plus F/BNC/SMA adapters | 5.7 dB. Matches the 75 Ω feedline to the 50 Ω chain, which removes the static echo bias (±3 ns per channel, Caleb) and attenuates any remaining modulated reflection twice over |

## Choosing R_PPS: measure U1 first

The isolation from requirement 1 is `ΔΓ ≈ 25 Ω · ΔZ / (R_tap + R_src + 25 Ω)²`:
- ΔZ is the change in U1's output impedance between high and low;
- R_src ≈ 54 Ω (47 Ω plus R_on).
The spec is ≤ 3 × 10⁻⁴ at the feedline. The min-loss pad attenuates the reflection path twice (−11.4 dB), so at the tee
the requirement is **≤ 1.1 × 10⁻³** [D].

**Measure ΔZ at DC** (5 minutes, a DMM):
- Output HIGH with 100 Ω to ground: `R_on,high = 100 Ω · (V_open / V_loaded − 1)`.
- Output LOW with 100 Ω to 3.3 V: likewise from the voltage drop.
- `ΔZ = abs(R_on,high − R_on,low)`.

At UHF, package inductance and output capacitance can add to the DC difference [A]. The fold test is the real check.

| ΔZ (measured) | R_PPS minimum, with the min-loss pad | without it |
|---|---|---|
| 1 Ω | 70 Ω | 210 Ω |
| 2 Ω | 132 Ω | 329 Ω |
| 3 Ω | 180 Ω | 421 Ω |
| 5 Ω | 255 Ω | 566 Ω |
| 10 Ω | 394 Ω | 834 Ω |

Round **up** to the next E12 value. The pad is what lets R_PPS stay low enough to keep the PPS level.

## Level budget [D]

Watermark voltage on the antenna line at the injection node, against today's estimate. Today's estimate assumes:
- each SDP is 3.3 V behind ~25 Ω (2.2 V into 50 Ω, `injector-level-budget.md`);
- two resistive combiners at 6 dB each;
- **0.39 V PPS, 0.12 V comb.**

This assumes the 09-26 topology. The 10-12 and 10-13 bumps changed the real levels, so treat "today" as an order of
magnitude and the before/after watermark proofs as the truth.

| R_tap | line V (3.3 V drive) | PPS vs today | comb vs today (if used for the comb) |
|---|---|---|---|
| 150 Ω | 0.36 V | −0.7 dB | +9.3 dB |
| 220 Ω | 0.28 V | −3.0 dB | +7.0 dB |
| 270 Ω | 0.24 V | −4.3 dB | +5.7 dB |
| 330 Ω | 0.20 V | −5.7 dB | +4.3 dB |
| 390 Ω | 0.18 V | −6.9 dB | +3.1 dB |
| **1 kΩ** | 0.076 V | −14.1 dB | **−4.1 dB** |

- **Antenna signal: net about −0.1 dB against today.** The resistive combiner's 6 dB loss goes, and the min-loss pad's
  5.7 dB and ~0.4 dB of tap loading come in. So the watermark-to-antenna ratios move by the same amounts as the
  columns above.
- **PPS:** with a measured ΔZ of 2–3 Ω, R_PPS = 150–220 Ω, and the PPS lands within **~1–3 dB of today**.
  - That answers Caleb's worry: a 1 kΩ tap alone would cost ~14 dB and lose the PPS parity at NANO1 (+1 to +7 dB
    since the 10-13 bump).
  - The min-loss pad is what makes a lower tap value safe.
  - If ΔZ comes out at 10 Ω, the PPS lands ~7 dB down. Then parallel the second gate of a second U1 onto the PPS
    output, which roughly halves ΔZ.
- **Comb at 1 kΩ: −4 dB.** That is welcome. The comb masked PN511 at UHF on NANO1 (10-05) and still runs 40+ dB over
  the floor at 162–300 MHz.
- **The edge rate matters as much as the swing at UHF.** If U1's edge is slower than the i210's, the PPS and comb
  lines at 500–600 MHz fall further than this table says. Scope both edges, U1's output against the bare SDP pin,
  before declaring a level.

## Bring-up, each step with a check that can fail

| step | must show | constructed failure first |
|---|---|---|
| 0. Baseline, before touching anything | NANO1 watermark proof (comb dB, PPS parity at 162.55 and 300 MHz); a PN511 1 Hz-step fold (Survey's method) over ≥ 30 min; MadHat's gnssdo-pps-vs-EXTINT arm | — |
| 1. U1 on the bench, no RF | both outputs follow SDP0/SDP1 on the scope; edges ≤ 2 ns; ΔZ measured | hold an input at a driven level: the output must stop toggling |
| 2. Tee box on a VNA, if one is available | through-line return loss ≥ 20 dB to 1 GHz with both taps terminated; S13 (PPS in → OUT) ≈ 20·log10(2·25/(R_PPS+75)) above the 100 kHz high-pass | remove R_PPS: S13 must fall into the noise |
| 3. Install, then a change notice | the watermark proven at NANO1 **and** BBG2 (`require_signals`), levels within the budget ±3 dB | SDP0 held at a driven constant: the PPS parity must collapse |
| 4. Acceptance (Caleb, Survey) | the PN511 1 Hz step down **≥ 10×** against step 0, with the watermark still proven at NANO1 | the same fold with SDP0 driven-constant: no step at all, which sets the floor |

## Side effects that need a change notice

- **The EXTINT edge on MadHat will move.** Today SDP0 drives the 3 dB pad and combiner, a heavy load, as well as the
  EXTINT wire. U1's input is ~5 pF. Removing the load sharpens and raises the edge at EXTINT, so the gnssdo-pps-vs-EXTINT
  arm (+142 to +147 ns since 10-13) should step [D].
  - That step is a measurement in its own right: how much the injector load was costing EXTINT, the FoB1 F9T glitch
    family (`hat-and-injector-architecture.md`, EXTINT section).
  - Record it; do not "fix" it.
- **The feedline's match changes** (the min-loss pad). This ends the current MadHat PN511 echo characterization by
  design. Era D starts at installation.
- **Bob's new TV antenna and active splitter** (arrived 10-13, not yet deployed) change the same chain. Do the two
  installs at different times, or the before/after cannot be split between them.

## What it does not test

- The injector's DSAs, so the 2A isolation term on the board is untested here.
- The HAT's real buffer part, whose ΔZ will differ. Measure it the same way.
- MF and HF behavior: MadHat's legs are tuner-only at UHF/VHF, apart from BBG2's HF direct sampling.

**Consequence for the board [D]:** rev 2's PPS tap is carried at 1 kΩ from rev 1.0. That would put the board's PPS
~14 dB under today's bench at the line, before its DSA. Choose the board's R_PPS by the same rule, from the HAT buffer's
measured ΔZ and whether the board has an antenna-side match. Recorded in `hat-and-injector-architecture.md`.
