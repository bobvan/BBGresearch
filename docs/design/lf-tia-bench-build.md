# Bench LF TIA: a through-hole perfboard build (Bob, 2026-10-08)

**Hardy, 2026-10-08.** Bob chose **a through-hole op amp on perfboard** for the bench LF SDR's front end:

```
rod  ─►  this TIA  ─►  X310 LFRX
```

(`lf-receiver-buy-not-build.md`). One axis is described; build a second identical one for the second rod.

Marks: **[DS]** datasheet (doclib), **[D]** derived, **[A]** assumed.

## Two design findings first: both also apply to injector rev 2.1

1. **A TIA on an inductive loop has huge DC gain unless the loop is DC-blocked** [D].
   - At DC the rod's winding is a few ohms (R_w), so the TIA's noise gain is `1 + R_f/R_w`: ~10⁴ for 100 kΩ over 5 Ω.
   - The op amp's offset voltage times 10⁴ is volts, so **the output rails before any signal arrives**.
   - Fix: a **series DC-blocking capacitor C_b in the loop return**, with **R_d across it** to keep a modest DC gain
     (`1 + R_f/R_d`).
   - In band, C_b's reactance (2.2 µF: 1.2 Ω at 60 kHz) is ~0.05 % of the winding's ~2.6 kΩ (7 mH), and purely reactive.
     So the current stays in quadrature with the EMF and **no phase or delay is added**. Only a negligible amplitude term
     ∝ (f₀/f)² remains, where f₀ ≈ 1.3 kHz is the C_b–L series resonance, far below band.
   - R_d's thermal noise is shunted in band by C_b's ~1 Ω, so it adds nothing there.
   - **Rev 2.1 wires the loop straight to the summing node, so this defect is there.** It is fixed in rev 2.2
     (`hw/bbg-injector/REV2-NOTES.md`).
2. **Stability sets the feedback, not the corner we would like** [D].
   - Above the winding's self-resonance the rod looks **capacitive**: a C_in of order 100–300 pF with the cable [A].
   - That is the photodiode-TIA case. It needs `C_f ≥ √(C_in / (2π · R_f · GBW))` for phase margin.
   - With **R_f = 100 kΩ** (rev 2.1) and a 10 MHz GBW, C_in = 300 pF demands **C_f ≥ 6.9 pF**. That puts the TIA corner
     at ≤ 230 kHz, near the band, which is exactly what the delay budget forbids. Rev 2.1's 2.2 pF is likely to
     **oscillate** on a real rod.
   - **R_f = 10 kΩ** needs C_f ≥ 21.9 pF on the NE5532, so drop the TIA gain 10× and make it up in a second stage.
   - *Amended 2026-10-08 (the lead's check):* **22 pF sits exactly at that limit, with zero margin.** The bench build
     therefore uses **C_f = 33 pF** (corner ≈ 480 kHz), which tolerates C_in up to ~680 pF.
   - **What bounds C_in.** The rod itself is capped by its own acceptance spec: SRF ≥ 300 kHz means the winding C is
     ≤ 56 pF at 5 mH and ≤ 28 pF at 10 mH. So **C_in is mostly the lead** (~100 pF/m of coax), and 300 pF is ~2.5 m.
     **Keep the rod lead ≤ 1 m, and measure C_in** (rod + lead, at 1 MHz) before the build is final.
   - **On the injector board's OPA1656** (53 MHz): 10 kΩ needs ≥ 9.5 pF, so its 22 pF has margin. The lead's check also
     shows rev 2.1's 100k‖2.2p failed on the OPA1656 too (needs ≥ 3.0 pF).
   - **The RC is a fixed delay, not a budget item:** R_f·C_f = 330 ns here (220 ns on the board), plus the ×10.1 stage's
     roll-off. Because the injection enters at the TIA input, the comb and PPS pass through the **same** filter, and arm
     B **calibrates it out**. Do not also add it to a delay budget.

## The circuit (one axis)

```
                         C_f 33p C0G
                       ┌────||─────┐
                       │  R_f 10k  │
                       ├───/\/\────┤
  ROD (winding) ──┐    │           │                       R_f2 9.1k ‖ C_f2 33p
       one end ───┼────┤ –         │                     ┌────/\/\──────┐
                  │    │   U1A ────┴── TIA_OUT ──────────┤ +            │
  C_b 2.2µF PP ‖  │  ┌─┤ +  NE5532          (gain 10k/Ω)  │    U1B ──────┴──[49.9]── OUT (SMA) ─► LFRX
  R_d 10k         │  │ │                                 ┌┤ –           │
       other end ─┘  │                                   │└──────────────┘
  (C_b‖R_d in series │                                  R_g 1k
   with the winding, │                                   │
   to GND)           GND                                GND
                       ▲
  INJ (SMA) ──[100n film]──[1M]──┘ (to U1A –, the summing node: comb + PPS current injection, arm B)
```

- **U1A, the TIA.** −IN is the summing node. +IN goes to ground. The winding runs from −IN through C_b‖R_d to ground.
  Transimpedance: 10 kΩ, so V_out = −I_loop · 10 kΩ. The corner is 1/(2π·R_f·C_f) ≈ 480 kHz (33 pF).
- **U1B, a non-inverting gain stage** with gain = 1 + 9.1k/1k = **10.1**. Its feedback cap gives a **first-order
  roll-off at ~530 kHz** (9.1 kΩ, 33 pF). That trims AM-band (530–1700 kHz) overload going into the LFRX, at a small,
  stable delay (C0G).
- **Output:** 49.9 Ω series back-termination into the LFRX. Its 50 Ω input is [A]; confirm when it is reinstalled.
- **Total transimpedance ≈ 101 kΩ**, matching rev 2.1's intent, but split across two stable stages.
- **Injection:** INJ goes through 100 nF film, then 1 MΩ, into the summing node. A 3.3 V SDP square gives ~3.3 µA,
  about 33 mV at TIA_OUT and ~0.33 V at OUT. Use a pad at the SDP end to set the level. **Leave INJ terminated, or the
  source driven, never floating** (RULE 2: a floating or `func=NONE` source is an undefined injection).
- **Supplies:** **±9 V from two 9 V batteries** for the first tests: no mains, no ground loop to the X310. A ±12 V
  bench supply is fine later. The NE5532's recommended range is ±5 to ±15 V [DS]. Decouple each rail at the chip with
  100 nF ceramic + 10 µF electrolytic.

## Parts (through-hole)

| ref | part | why this part |
|---|---|---|
| U1 | **NE5532P**, DIP-8, plus a socket | 12 MHz unity-gain bandwidth, 5 nV/√Hz, drives 600 Ω and is short-circuit protected; ±5 to ±15 V [DS, doclib `ne5532`]. Input voltage noise matters most here, because the rod's ~2.6 kΩ source keeps the noise gain at ~5 |
| R_f | 10 kΩ 1 % metal film | TIA gain |
| C_f | **33 pF** **C0G/NP0** (or silver mica): stability margin to C_in ≈ 680 pF | **must be C0G**: its temperature coefficient moves the TIA corner, and with it the delay |
| C_b | 2.2 µF **polypropylene film** (e.g. an MKP box cap) | DC block in the loop; film is stable and low-loss |
| R_d | 10 kΩ metal film | DC gain = 1 + R_f/R_d = 2, so the offset stays in millivolts |
| R_f2, R_g | 9.1 kΩ, 1 kΩ, 1 % metal film | stage-2 gain 10.1 |
| C_f2 | 33 pF C0G | ~530 kHz roll-off |
| R_o | 49.9 Ω (or 51 Ω) | back-termination |
| C_inj, R_inj | 100 nF film, 1 MΩ | injection port |
| C (×4) | 100 nF ceramic, 10 µF electrolytic, two per rail | decoupling |
| J | 2 × SMA (INJ, OUT), a 2-pin terminal for the rod, battery clips | the X310 RF-B input is SMA |

## Build notes that decide whether it measures right

1. **Perfboard, not a solderless breadboard.** Keep the summing node (U1 pin 2, R_f, C_f, the rod lead, R_inj) **tiny
   and away from the output**. Its stray capacitance is in the same pF range as C_f, and it is what the corner and the
   delay depend on.
2. **A ground plane helps.** Copper-clad board under the perfboard, or dead-bug on bare copper-clad. Ground every
   return to one point near U1.
3. **The rod cable, ≤ 1 m:** a short twisted pair, or the bifilar-centre-lead rule (`lf-receiver-buy-not-build.md`, winding).
   The cable's capacitance is part of C_in, so stability item 2 above depends on it.
4. **Shield the board** (a tin box) once it works: the rod is the antenna; the board must not be one.

## Bring-up checks: each pre-registered, each fired first

| step | must show | constructed failure first |
|---|---|---|
| 1. Power, no rod, input open | TIA_OUT and OUT within ±50 mV of 0 V | fit the rod **without** C_b (shorted): the output must go to a rail. This demonstrates the DC-gain trap the C_b fixes |
| 2. Dummy loop (7 mH inductor + 2 Ω) in place of the rod | OUT DC still ≈ 0; **no oscillation** (scope, 10 MHz span) | remove C_f: the stage should oscillate or ring visibly, proving the scope check can see instability |
| 3. Injection | the 6.4 kHz (or 32 kHz) comb lines at OUT, at the level predicted from R_inj and the source amplitude ±1 dB | disconnect INJ: the lines must drop to the floor |
| 4. Into the LFRX, rod connected | the LF floor rises above the dummy-loop floor (the rod hears something); AM-band level below the LFRX's clip at its DC-tuned check | — |

LF-4 (delay vs temperature) and LF-5 (WWVB) then run as written in `lf-sdr-poc-tests.md`, through this board, with the
X310 as truth.
