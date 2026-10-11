# Hardware record review: what exists, what is stale, what is wrong

**Hardy, 2026-10-07.** This is assignment 2 of `docs/charter/agents/hardy.md`, covering the hardware design sources under
`hw/` and the design pages they rest on. It was written before any new design work, so that the prototype boards start
from a known record rather than an assumed one.

Each item carries a confidence mark:
- **[M]** measured, or read from a tool run against the sources: ERC/DRC with kicad-cli 9.0.2, or a netlist export;
- **[DS]** read from a datasheet cached in doclib;
- **[D]** derived;
- **[A]** assumed or unverified.

No hardware was touched.

## Decisions Bob settled on 2026-10-07 (recorded here first)

Bob's words, given in Hardy's session and relayed to the lead:

| question | decision |
|---|---|
| NIC | **Intel i210.** Chosen over the i226 because the i226's design documents sit behind an NDA. |
| Board partition | **Two boards, and this was always the intention.** An **injector board** carries every low-level signal. A **Pi HAT** carries the digital and power circuitry. |
| HAT outline | A classic HAT (about 65 mm) had no room for the connectors and PoE. The HAT therefore borrows **TimeHAT's physical form** (the *TimeHAT* is Time Appliances' i226 Pi 5 HAT, https://www.tindie.com/products/timeappliances/timehat-i226-nic-with-pps-inout-for-rpi5/ — not to be confused with the lab host *TimeHat*, which is a Pi 5 built with one): it rides about 18 mm above the Pi and overhangs the magjack and USB jacks to a length of **89 mm**. Two digital boards were discussed briefly before the overhanging HAT, and the overhanging HAT replaced that idea. |
| LF SDR | **The TIA plus an ADC clocked from the PHC.** It is a board-level front end, not a separate receiver product. |
| Sites | FoB1 is a remote site (an unconditioned indoor space). FoB0 is the timelab, mostly bench work, with antennas usually outside; one is currently inside and may move to an unconditioned indoor space. |

**How these decisions relate to the existing pages:**
- `board-outline-and-enclosure.md` (2026-09-07) says it *"supersedes the two-board hat stack split"*. The split it means is the **two-digital-board** stack (NIC board + BBG board). It is not the injector/HAT split, which stands. The page's "one digital board" and Bob's "two boards" are therefore consistent.
- ✅ *Resolved 2026-10-07 (Hardy):* 85 mm is the Pi 5's **PCB**; its jacks overhang ~3 mm (Pi 5 mechanical drawing, doclib), so Bob's **89 mm** HAT covers them. Adopted, [A] only until a TimeHAT is measured with calipers (its outline is unpublished). Details: `hat-and-injector-architecture.md` item 9. Original flag:
- ⚠ **Outline length: 85 or 89 mm?** That page computes against **85 × 56** (the Pi 5's own footprint). Bob gives **89 mm**, TimeHAT's length. Neither figure has been measured against a drawing. Treat both as **[A]** until the TimeHAT and Pi 5 mechanical drawings are read. The 89 mm overhang also has to clear the cooler vent keep-out the same page requires.
- ⚠ Memory `timehat-as-the-digital-board` said TimeHAT itself *replaces* the digital board. That conflicts with the i210 decision, because TimeHAT carries an i226. The memory is marked superseded, 2026-10-07.

## What exists under `hw/`

| project | what it is | state |
|---|---|---|
| `hw/injector/` (title rev 0.3, 2026-09-01; `hw/injector.yaml` rev 0.4) | **Superseded** all-in-one injector in HAT form. A PIC12F1572 running from a 20 MHz TCXO generates its own comb (100 kHz narrow pulse per the yaml) and its own PPS, through 74LVC2G04 buffers and PE4312 step attenuators, tapped through 1 kΩ onto two straight-through RF lines. **There is no connection to any PHC.** | Schematic ERC 0/0 [M]. PCB is 65 × 56 mm, 4 layers, all 68 footprints placed, only RF_LINE_A/B and part of +3V0 routed; DRC reports 254 unconnected items, 92 dangling vias and 20 edge-clearance errors [M]. Its own BOM disagrees with its schematic (TCXO 16 vs 20 MHz, about ten parts missing) [M]. |
| `hw/bbg-injector/` (rev 1.0, 2026-09-02; edited in `9cb9ea4` and `8df46ae`) | **Canonical** passive injector, the half of the split that carries low-level signals. Comb and PPS arrive on U.FL from the HAT. The comb path is a high-pass (C25 5.6 nF / L4 15 µH, about 550 kHz [D]; the commit message says 400 kHz), then a 3rd-order low-pass at about 700 MHz [D], then a PE4312, then 1 kΩ taps onto both lines. The PPS path is a PE4312 then 1 kΩ taps. Each RF line has an ADG918 selecting whip or AM loopstick (via a CLC low-pass at about 1.4 MHz [D]). The LF front end is OPA1656 TIA → OPA1656 → ADS8353, read over SPI through a 15-pin CTRL header. | Schematic ERC 0/0 [M]. **No PCB.** Single +3V0 supply from the HAT, no regulator [M]. |
| `hw/bbg-hat/` | **Never drawn.** There is no commit on any of the 61 refs [M]. The lead's worktree has an empty, untracked directory dated 09-02. The intended contents survive only in memory `bbg-two-board-split`. | Nothing exists. |

## Defects in `hw/bbg-injector`

These were found from the netlist and checked against datasheets before being stated as defects.

1. **U5 is miswired [M].** Net `TIA_A` joins U3 OUT_A, **U5 −IN_A** and R19 pin 1. Net `LF_A` joins R19 pin 2, **U5 OUT_A**, C14 and the ADC input (B channel the same). U5's inverting input is therefore driven straight from U3's low-impedance output, and R19 is its feedback. The loop cannot close, and U5 acts as a comparator against ground. The likely intent [D] was R19/C14 as an RC anti-alias filter followed by U5 as a follower, which would put +IN on the RC node and −IN on OUT.
2. **The RC corner is too low for eLoran [D].** R19 = 2.2 kΩ and C14 = 1 nF give **72 kHz**. A first-order pole there costs about 2.9 dB and about 54° at 100 kHz, and its temperature drift enters the group delay. The loopstick guide's whole case for an untuned front end is a small group delay that does not drift. The anti-alias filter belongs **well above** 100 kHz, set by the PHC-derived sample rate (800 kHz per `comb-divider-chain-and-adc-clock.md`, so a 400 kHz Nyquist).
3. **A bipolar loop current clips [M + D].** U3/U5 +IN and V− are both at GND, V+ is +3V0, and LOOP− is at GND. A loopstick current swings both ways, so a single-supply TIA referenced to ground keeps only half the waveform. It needs a mid-supply reference (VCM) or split rails.
4. **OPA1656 cannot run at 3.0 V [DS].** Its single-supply minimum is **4.5 V** (`doclib` `opa1656`, Recommended Operating Conditions).
5. **ADS8353 cannot run at 3.0 V [DS].** AVDD minimum is **4.5 V** (5.0 V nominal), and DVDD is 1.65–5.5 V (`doclib` `ads8353`, §7.8). The part is also **pseudo-differential**, with AINP_x/AINM_x pairs and REFIO_A/B in a 16-pin TSSOP/WQFN package. The schematic symbol has 12 pins with a single-ended `AIN_A`/`AIN_B` and one `REFIO`, and is marked "verify pinout". **The symbol is wrong, not merely unverified** [DS vs M]. ⚠ *Added 2026-10-07 (Hardy), two more ADS8353 facts that bind the DESIGN, not just the symbol [DS]:* **(i) there is no CONVST pin** — a conversion frame starts on the **CS falling edge** (datasheet: "The CS signal defines one conversion and serial transfer frame"), so the schematic's `CONVST` pin does not exist and the sample instant is tied to the SPI transaction; clocking conversions from a PHC SDP independently of the Pi's SPI master is therefore not possible with this part. **(ii) it is a 600 kSPS part**, so the 800 kHz sample rate of `comb-divider-chain-and-adc-clock.md` exceeds it. Either finding alone retires the ADS8353 for a PHC-clocked design; see `lf-sdr-poc-tests.md`, *The central question*. *Nuance (the lead, 2026-10-07):* the part **also supports single-ended input** (datasheet p.1), so single-ended use is not the defect; the defect is the **missing AINM_x, REFIO_B and REFGND_x pins** (AINM must still be tied off for single-ended use).
6. **The 3.0 V rail rests on a misread limit [DS].** `injector-shielding-and-attenuator.md` says the PE4312C's *"VDD operating maximum is 3.3 V, so the whole board runs at 3.0 V"*. The cached PE4312 product specification gives **VDD 2.3–5.5 V**, with digital inputs to **3.6 V** and 1.8 V-logic compatible. So nothing on this board needs 3.0 V, and the parts that do have a constraint need **≥ 4.5 V**. (The 3.6 V digital-input limit still matters: drive the control pins from 3.3 V logic, never 5 V.) A dated amendment is on that page. ⚠ It is possible the 3.3 V figure was carried from the obsolete PE4302, but that has not been checked.
7. **ADG918 supply range is unverified [A].** The usual recollection is VDD 1.65–2.75 V, which 3.0 V would exceed. The datasheet download failed and is still to be cached. Until then, treat the part as **suspect at 3.0 V and unverified**.

**Net effect: the LF chain on `bbg-injector` does not work as drawn.** This needs fixing no matter what else changes. The new board should take a 5 V analogue rail (which the HAT has, from the Pi supply) with local LDOs, rather than a single +3V0.

## Where the schematic is stale against later decisions

Every item is **[M]** against the schematic, with the deciding page named:

| # | later decision | page | `bbg-injector` today |
|---|---|---|---|
| 1 | Comb = i210 SDP1 32 kHz PEROUT square; PPS = SDP0 | `comb-frequency-choice.md`, CLAUDE.md | the high-pass and level budget were sized for a 50–100 kHz comb |
| 2 | LF ADC clocked from the same PHC edge: SDP 800 kHz ÷25 → 32 kHz comb | `comb-divider-chain-and-adc-clock.md` | CNV comes from a Pi GPIO, not the PHC |
| 3 | A **settable pad / DSA on each antenna leg, ahead of the injection point** | `board-outline-and-enclosure.md` field req. 4; `injector-level-budget.md` | none; the only DSAs are on comb and PPS |
| 4 | A **UHF-only comb branch** at a higher level than MF allows | same | a single 0.55–700 MHz comb path; the 700 MHz low-pass clips top-of-UHF |
| 5 | A dedicated LF receiver, separate from the SoOP dongles | field reqs (Bob 2026-10-01) | an LF ADC is present, but no comb or PPS reaches the LF path, so it cannot be calibrated by the watermark |
| 6 | Loopstick: bifilar winding on ONE rod into a differential TIA, or a single winding with a gapped screen | `lf-loopstick-guide.md` | two single-ended rods with one end grounded |
| 7 | SDR 28.8 MHz generated at a deliberate few-ppm offset (Si5351-class) | field req. 3 | absent |
| 8 | A u.FL plus 0 Ω bodge at every block boundary | `test-points-and-bodge-provisions.md` | none on the injector |
| 9 | Never present `func=NONE` to the resistive combiner; drive the pins | CLAUDE.md RULE 2 | comb/PPS come unbuffered from the HAT; a buffer belongs on the HAT |
| 10 | Pad vs cap: a series cap protects only below its corner, and in-band harmonics compress the receiver | Caleb, `2026-10-06-x310-wbx-and-lfrx-terminated-baseline.md` (on `papers/calibration-writeup`) | not yet considered |

Items 9 and 10 apply to whichever board carries the buffer. The rest are injector-board items.

**Items for the HAT,** recorded here so they are not lost before that board has a page. Each is from the PoC record:
- a temperature sensor on the PHC XO;
- a PWM heater beside it (field reqs 1–2);
- a hardware readback of the PEROUTs, because sysfs keeps reporting "armed" after an igb reset or a clock step;
- an RTC that seeds before igb;
- a GNSS V_BCKP;
- 5 V / 5 A input with switchable VBUS;
- a PoE converter whose switching frequency stays out of the AM band (one splitter's 186.59 kHz does not);
- storage that cannot stall the TM2 reader.

## A conflict between two design pages

`adc-clock-and-comb.md` (2026-09-08) recommends a **÷20** comb divider. `comb-divider-chain-and-adc-clock.md` shows ÷20 is
**illegal**, because N may contain at most one factor of 2, or the sawtooth null lands at adj = 0. The later page
governs; the lead agreed 2026-10-07. A dated pointer is on the older page, and its text is unedited.

## What this review does not settle

- The 85 vs 89 mm outline: read the drawings.
- The ADG918 supply range: cache the datasheet.
- Whether `hw/injector` should be deleted or kept as a reference. It is kept for now, because the record keeps superseded designs.
- Everything that needs a measurement, which is assignment 4: the PoC tests for the LF SDR.
