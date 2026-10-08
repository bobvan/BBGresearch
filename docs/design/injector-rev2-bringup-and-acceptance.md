# Injector rev 2.1 — bring-up and acceptance test plan

**Hardy, 2026-10-07.** A plan only: no board exists yet. It covers `hw/bbg-injector` rev 2.1 (`REV2-NOTES.md`). Each test
states **beforehand what it must show** to pass. Each check is first **made to fire on a constructed failure**, before
its pass on the real board counts (house rule: a check that has never fired is not evidence; the netlist check in
`hw/bbg-injector/gen/check_netlist.py --selftest` is the pattern).

**Bench rules apply in full.**
- Every test holds `radiolock` on each receiver it uses, and on the instrument it borrows (`tinysa`, `fgen`, `usrp`).
- Anything that changes the RF chain on a shared host sends a change notice.
- The board is never hot-plugged into a live measurement chain.

Confidence marks: **[DS]** datasheet, **[D]** derived, **[A]** assumed. Pass limits marked [A] get tightened once the
first board's numbers exist.

**Tool to write first: `tools/injctl.py`.** It talks to the TCA9535 at 0x20 over I²C. It must:
- set one DSA by name with the PE43711 word: 8 bits, LSB first, D[7] = 0 [DS];
- read back the **expander's output latch** — not the DSA, which has no readback;
- read and write the 24LC32 at 0x50 (board ID, delay tables, stepped pad values).

It also needs a `--help` that touches nothing (CLAUDE.md: `rspgain.py --help` once ran a sweep).

## ⚠ Requirement on bbgld (from the lead's review): the deaf-receiver failure

Every PE43711 powers up at **31.75 dB** in serial mode [DS]. So after any power cycle, **both receivers sit ~32 dB deaf
until software sets the antenna DSAs**, and nothing logs it. That is the silent shape this project keeps paying for.

- `establish()` **must set every DSA** (comb, PPS, ANT_A, ANT_B) at every start, and record the four settings.
- A **read-only** RF check must then confirm signal at each receiver: the comb via `require_signals`, plus an off-air
  floor above the terminated floor.
- Test B2.4 below makes this check fire on a constructed case.

## B0 — power and rails

| check | must show | constructed failure first |
|---|---|---|
| **B0.1** current at +5V_RAW, from a current-limited supply (limit 300 mA) | quiescent current within [A] 30–120 mA (TCA9535, LDO, 2 × OPA1656, XO); no thermal hot spot | power a board with the LDO footprint empty: the rail check must flag +3V3 absent |
| **B0.2** rails | +5V_F ≥ 4.75 V at full load (OPA1656 needs ≥ 4.5 V [DS]; REV2-NOTES flags the ~0.6 V margin); +3V3 3.2–3.4 V; VCM = +5V_F/2 ± 2 % | read with the board unpowered: the logger must record FAIL, not a stale value |
| **B0.3** +5V_F droop under a 100 mA step | droop < 100 mV [A] | — |

## B1 — I²C and the control path

| check | must show | constructed failure first |
|---|---|---|
| **B1.1** bus scan | 0x20 (expander) and 0x50 (EEPROM) present; 0x60 only if the Si5351 is fitted; no collision with the HAT's devices (0x40, 0x48, 0x68) | scan an unpopulated address (0x21): it must read absent |
| **B1.2** expander outputs | each P0x pin toggles at its DSA pin (scope or logic probe at LE/CLK/SI) | invert the expected pattern: the comparison must fail |
| **B1.3** EEPROM | a write/read round-trip of the board-ID record | a deliberately corrupted checksum must be rejected |

## B2 — DSA function, the power-up state, and the deaf-receiver check

Source: tinySA as generator (100 kHz–900 MHz, ±2 dB, `lab-instruments.md`) at a fixed level. Receiver: X310 WBX at a
fixed gain (relative measurements only), fresh device per setting (CLAUDE.md: `set_rx_gain` readback lies).
Through-path: ANT_x → SDR_x.

| check | must show | constructed failure first |
|---|---|---|
| **B2.1** power-up loss, before any software | loss = IL + **31.75 dB** ± 1.5 dB on all four DSAs [DS + A] | measure with the DSA deliberately set to 0 dB: the check must call it "not at power-up state" |
| **B2.2** set 0 dB | through loss = DSA IL (1.3–1.5 dB to 1 GHz [DS]) + board losses, ≤ 3 dB [A] at 10/100/500 MHz | send a word with **D[7] = 1, or MSB first**: the measured state must NOT match the requested one (this proves the check sees word-format errors) |
| **B2.3** the six main steps (16/8/4/2/1/0.5) and 0.25 | each step within the datasheet's accuracy at 10 and 100 MHz [DS] | request 16 dB, apply 15.75: a 1-step error must be detected (sets the measurement repeatability needed, < 0.1 dB) |
| **B2.4** deaf-receiver detector (bbgld requirement above) | after `establish()`, each receiver's comb and floor checks pass | **skip `establish()` after a power cycle: the detector must report both receivers deaf**, naming the DSA state as the likely cause |

## B3 — DSA insertion loss and step accuracy at MF (the reason for 2.1)

- **Source:** JDS8000 sine at 0.5 / 1 / 2 MHz (isolated DC supply; displayed amplitude is open-circuit,
  `lab-instruments.md`), plus tinySA at 10 / 100 / 500 MHz.
- **Receiver:** the X310 **LFRX if reinstalled** (DC–30 MHz, absolute level ±0.4 dB at 10 MHz), otherwise BasicRX input
  A only at ≥ 1.25 MHz where it is measured (`lf-sdr-poc-tests.md` LF-0).
- **Must show:** insertion loss and every step within the datasheet's figures at all six frequencies [DS]. **The 0.5 MHz
  row is the one the PE4312 could not promise**, and its numbers go in the EEPROM.
- **Constructed failure first:** substitute a known pad for the board and require the method to return the pad's value
  within ± 0.2 dB **at each test frequency**.
  ⚠ *Amended 2026-10-07 (the lead):* pad A's 30.00 dB is measured **at 10 MHz only**, and a pad's value is a claim at any
  frequency where it has not been measured (RULE 2, clause 2). A pad that is not flat at MF would pass a broken DSA. So
  **measure the control pad itself at 0.5 / 1 / 2 MHz first**, as a **ratio**: the same generator setting, through the
  pad and through a through-connector, into the same receiver, at the same frequency. The generator's own flatness
  cancels in that ratio, which matters because the Fluke anchor only covers ≤ 2 kHz and the generator's 2 kHz–1 MHz
  flatness is assumed (`2026-10-07-absolute-level-anchor-fluke-generator-lfrx.md`). Only then use it as the control.

## B4 — DSA delay vs setting (insertion phase): mandatory before any DSA sits in a timing path

The datasheet gives no insertion phase vs setting, so a setting change silently moves every timing measurement made
through it (`injector-shielding-and-attenuator.md`).

- **Method:** the X310, GNSSDO+-referenced and PPS-timestamped. Inject the **comb** through the DSA under test and step
  the DSA through its states. At each state, read each comb line's phase relative to an unattenuated reference path
  captured simultaneously on the X310's other channel, so drift is common-mode. The group delay comes from the slope of
  phase vs frequency (CLAUDE.md: inject a GROUP delay, and correct for bin offset).
- **Must show:** a table of Δτ(setting) at ≥ 3 frequency bands, repeatable to < 20 ps [A], stored in the EEPROM. No
  pass/fail on the size of Δτ, which is a calibration, not a defect. **Any setting whose Δτ is not repeatable is marked
  unusable for timing.**
- **Constructed failure first (positive control):** insert a known extra cable (~20 cm, its delay measured with the
  TICC) in the DUT path at a fixed setting. The method must return that delay within 20 ps. A method that cannot see a
  known delay cannot be trusted to report a small one.
- **And predecessor-state invariance:** reach each setting from above and from below. The table must not depend on the
  direction (RULE 2's test).

## B5 — comb path response

| check | must show | constructed failure first |
|---|---|---|
| **B5.1** high-pass (5n6 / 15 µH) | −3 dB near 550 kHz [D]; MF comb lines from ~700 kHz present at TP_COMB_B | measure with the 0R bodge removed (path broken): TP_COMB_B must read the floor |
| **B5.2** ~1 GHz low-pass | comb lines to 610 MHz within 1 dB of the low-pass-bypassed configuration; the line nearest **1575 MHz ≥ 20 dB down** relative to bypassed [D] | the bypassed configuration (0R for L, caps DNP) IS the control. The 1575 line must be visibly higher there, or the measurement cannot see the low-pass |
| **B5.3** TP A/B bodge | injecting a known tone at TP_COMB_B with the 0R removed reaches the comb DSA | — |

## B6 — injection levels and tap acceptance (per leg, per band)

- **Must show:** each leg's comb lines sit inside the level window of `injector-level-budget.md`: ≥ 20 dB per line over
  the floor, ≳ 28 dB where < 5 ns is wanted, and the receiver's DC-tuned ADC peak below its operating envelope. Use the
  comb DSA's setting per band to reach it, and record the settings.
- **Acceptance by depopulation:** with a leg's comb tap removed, its comb lines must fall by ≥ 30 dB [A]. This is the
  board's equivalent of "unplug the cable" (`injector-shielding-and-attenuator.md`), and it is a constructed failure by
  definition.
- **SDP state recorded** beside every level (CLAUDE.md: SDP0's state moves the comb's even family). The source's pins
  are driven, never `NONE`.

## B7 — isolation and leakage

| check | must show | constructed failure first |
|---|---|---|
| **B7.1** leg-to-leg: inject at ANT_A, measure at SDR_B (and the reverse), DSAs at 0 dB | isolation ≥ 40 dB [A] across 0.5–600 MHz. The taps share the comb and PPS nodes, so this is the coupling path that per-receiver vs per-leg claims depend on (GLOSSARY) | short TAP_A to TAP_B with a 0R: isolation must collapse |
| **B7.2** leakage, the rubidium lesson: board powered, every input on 50 Ω loads, SDR ports scanned 0.5–1000 MHz | **no line above floor + 6 dB that is not explained** by a named internal source (XO, expander, Si5351 if fitted). 27 of 230 lines in an earlier sweep were our own rubidium | power the XO off (XO_EN low): its harmonics must disappear, proving the scan can attribute a line |

## B8 — predecessor-state invariance of the whole board (RULE 2's test)

Leave the board in each of these states:
- (a) power-cycled, unset;
- (b) all DSAs at maximum;
- (c) at the target settings;
- (d) the source's pins at the wrong frequency.

Then run `establish()` and a 1.6 s comb measurement at each receiver.

- **Must show:** the measured comb level and the harmonic-fit slope do **not move beyond the run's own repeatability**
  across (a)–(d).
- **Constructed failure:** run the same measurement **without** `establish()` after (a). It must differ by about 32 dB,
  so the test can see a predecessor effect when one exists.

## B9 — LF front end (rev 2.1 fits the TIA, not an ADC)

| check | must show | constructed failure first |
|---|---|---|
| **B9.1** DC | TIA and follower outputs at VCM ± 50 mV [A] with the dummy loop (7 mH + R) fitted | open the loop connector: the outputs must stay at VCM, not rail (proves the VCM reference, defect 3) |
| **B9.2** floor | output noise vs frequency 10–300 kHz recorded through the J17 breakout ADC | swap the dummy loop for a 50 Ω load: the floor must change in the direction the TIA model predicts |
| **B9.3** group delay and its tempco (lf-sdr-poc-tests LF-4.3) | < 1 ns change per 10 °C at 60 and 100 kHz [D target] | — (LF-4 owns the method) |
| **B9.4** injection, if the 1 MΩ resistors are fitted | the LF comb lines appear at the TIA output at the predicted current × 100k | DNP the resistor: the lines must vanish |

## What gets recorded, and where

Every result carries, with the result:
- the board serial;
- DSA part and lot;
- the four DSA settings;
- tap and pad parts **as stepped**;
- the source of the watermark (i210 HAT, ClockMatrix, or lab);
- the source's pin states;
- `adj`;
- the receiver and its gain/branch;
- temperature.

That is CLAUDE.md's "record the operating point beside every result". The calibration tables (B3, B4) also go into the
board's own EEPROM, so the board carries its calibration with it.

## Questions for Bob that gate the PCB layout (not this plan)

1. **Connector exits.** Where do the antenna SMAs and the SDR leads leave the enclosure? Does the injector sit at the
   wall, or inside with pigtails?
2. **Placement.** Does the injector board mount beside the Pi stack, or below it?
3. **Shield cans.** Per-module cans (synthesizer, digital/expander, DC entry) as `injector-shielding-and-attenuator.md`
   recommends, and which can family? Their footprints fix the layout's zoning.
