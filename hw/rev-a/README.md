# Rev A: schematic plan (build plan step 3, started 2026-11-14)

**Status: plan and toolchain check only. No rev A schematic exists yet.** Fab: JLCPCB (D2). Routing: Hardy, with three
checks (D3). Requirements: `docs/design/rev-a-requirements-{hat,injector}.md`; interface: `rev-a-interface-v1.md` (frozen).

## Method

Both schematics are **generated**, as rev 2.2 was: a Python script is the source of truth, it writes the `.kicad_sch`,
symbol library and BOM, and `check_netlist.py --selftest` compares the netlist with the intended one after firing on a
deliberately broken copy. Hand edits to a generated schematic are lost.

Toolchain check, 2026-11-14, on gt with KiCad 9.0.2 [M]: a scratch copy of `hw/bbg-injector` regenerated cleanly
(76 nets), the selftest fired and then matched 76/76, and `kicad-cli sch erc` reported 0 violations.

Every component carries its **requirement ID** in a schematic field, so the BOM can be checked against the checklists
in both directions: no requirement without a part, no part without a requirement.

## Order of work

1. **Injector rev A** first: `hw/rev-a/injector/gen/injector_reva.py`, forked from `hw/bbg-injector/gen/injector_rev2.py`.
   It is the smaller change and it exercises the method.
2. **HAT rev A**: `hw/rev-a/hat/gen/hat_reva.py`, new. It waits on D4 (full i210 HAT or rev A-lite) and D5 (GNSS module).
3. Stackup and net classes from JLCPCB's published 4-layer stackup, before any routing.

## Injector: what changes from rev 2.2

| block | change | requirement |
|---|---|---|
| inputs | PPS, COMB, LF_COMB on u.FL with clips; no active buffer; 50 Ω shunt at each DSA output | I-WM-1, 3, 3a, 6 |
| PPS path | DC block ≥ 0.47 µF, then DSA, shunt, 4.7 nF C0G ≤ 2 %, R_PPS tap; 0 Ω/DNP select per leg | I-WM-1, 2 |
| comb path | UHF-only branch on the U leg (10 pF high-pass, stepped-pad tap); fifth PE43711 footprint in the L leg's comb tap, DNP with a 0 Ω bypass | I-WM-4, I-LEG-9a |
| legs | fixed-pad footprint in series with each antenna DSA; 75→50 Ω pad and F-connector options; U-leg filter by DNP; splitter footprint with pads on both outputs | I-LEG-2, 3, 3a, 5, 6 |
| antenna ports | DC bleed behind a select, low-capacitance TVS, ground at the connector | I-LEG-10 |
| control | TCA9535 at 0x20 for every DSA and select (count the lines with the fifth DSA); 24LC32 at 0x50; INT_N and RESET_N to the ribbon | I-CTL-1, 2 |
| test access | u.FL – 0 Ω – u.FL at every block boundary | I-TP-1 |
| LF | passband down to ≤ 18 kHz (one coupling capacitor sets the corner); ADC with one SDO; rails on a load switch | I-LF, build plan D7 |
| power | +5V_RAW from the ribbon, LC filter, three LDOs | I-PWR-1 |

## HAT: blocks

i210 with PCIe FFC, magnetics and RJ45 (or the rev A-lite SDP inputs, D4); TCXO on its thermal island; SDP0 fan-out
with matched branches, the PPS-out gate and the comb gate; GNSS module with load switch and reset; power input, 5.15 V
converter with SYNC, INA226; RTC, ID EEPROM, ribbon and coax to the injector.

## Open before the HAT schematic can be finished

D4 (full HAT or A-lite), D5 (GNSS module: NEO-F10N recommended), D6 (PoE count), D8 (89 or 85 mm), I1 (u.FL or MMCX).
The injector needs only I1 and D7.
