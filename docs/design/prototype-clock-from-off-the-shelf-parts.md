# Could a prototype BBG clock be built from off-the-shelf parts alone? What each rev A board function was for

*Hardy, 2026-12-02. **A working paper, not policy.** The charter's Hardware section and Step 1 describe custom boards and
have not changed. This page exists because the bench has moved: an RSPduo with a ferrite rod receives LF with no
amplifier, and a ClockMatrix on a bought board may supply the comb. Bob's thought (through the lead, 12-02): prototype
clocks "from just antennas, passive splitter/combiner/attenuator networks, and off-the-shelf SDRs". The table asks, per
function, what the board was **for** and whether a bought part meets that. Tags: **[M]** measured here (page cited),
**[D]** derived, **[A]** assumed. Requirement IDs are from `rev-a-requirements-hat.md` and `rev-a-requirements-injector.md`.*

## The functions

| # | what the board function is FOR | rev A | off-the-shelf substitute | what we have measured about the substitute | does it meet the purpose? |
|---|---|---|---|---|---|
| 1 | **A comb and a PPS on one timebase that is disciplined to UTC via GPS** | i210 with our TCXO (H-NIC, H-OSC) | (a) the I210-T1 card, as at FoB0 and FoB1; (b) a ClockMatrix on a bought board | (a) works today; its edges sit on an 8 ns tick, so the comb carries a sawtooth phase modulation that makes the harmonic-fit intercept unusable at UHF [M, `2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`]. (b) untested; how many outputs are usable at once is not yet known (`watermark-generator-renesas-alternative.md`) | **(a) yes, with the known sawtooth. (b) open** |
| 2 | **An oscillator quiet enough that the clock holds 20 ns between observations** | TCXO on a thermal island with its own sensor (H-OSC-1 to 9) | the card's own crystal | 1.0 to 1.6 ppm daily cycle, ~10 ppb a minute in a morning ramp, about 60× the rev A ramp limit; the Pi's fan cycling pulls it [M, H-OSC-2; `pi-fan` finding 10-15] | **No.** This is the function a bought card does not supply. A different generator (row 1b) may bring its own oscillator; otherwise it is thermal care around the card: still air, a fan at fixed duty, mass |
| 3 | **Each generator output drives one defined load, so one output's state cannot move another's edge; and the PPS reaches EXTINT, the output connector and the injection point with matched delay** | a buffer and gate per branch, one package (H-PPS-1 to 3, H-COMB-1) | the card's pins straight into pads and a resistive combiner; a bought distribution amplifier | unbuffered: the comb's edge asymmetry is a two-state quantity slaved to SDP0's level (212 ps against 440–881 ps) and a released pin moves the comb by dB [M, `2026-09-24-comb-asymmetry-is-slaved-to-sdp0.md`]. The distribution amplifier free-runs its own PPS at an arbitrary phase if its input is lost [M, the lead, 2026-10-30]. ~~An unterminated wire on one of its ports is the suspect for +300 ns on another~~ *corrected 2026-12-02 (the lead):* that theory was withdrawn; the +100, +300 and −900 ns steps were the laboratory receiver's reference loop slipping whole 10 MHz cycles when a loose reference connector AT THE RECEIVER was disturbed (tight since 2026-11-28; none in 4,452 captures since; `2026-11-16-watermark-against-x310-hardware-timestamps.md`, addendum), so a hand-tightened connector, not the amplifier, was the fault [M] | **Partly.** A second copy of pads and combiner per generator keeps each load fixed. The delays are then whatever the cables are: measured per unit, not matched by design |
| 4 | **Inject the watermark without changing the antenna path and without radiating it** | taps, step attenuators, shield can (I-ISO, I-WM, I-SH) | SMA pads, resistive splitters and combiners, bought dividers | resistive splits do not isolate their legs: a split-mate's state moved a receiver by 2 dB, and a second receiver retuning moved comb timing 8–16 ns [M, 10-22, 11-16]. Open-microstrip dividers radiate the comb: +3 to +27 dB at a receiver with the feed unplugged [M, 11-14]. Re-making one SMA joint moved a comb delay reading by up to 6.5 ns, cause not established [M, same page]. A pad's recorded value disagreed with the bench three times in four days | **It works, and it is the least repeatable part.** Shielded dividers used in their band, pads stepped (never trusted from a label), and joints made once and left |
| 5 | **Receive LF and tie it to the same watermark** | rod, TIA, ADC (I-LF) | RSPduo's Hi-Z port with a rod; PPS by two turns on the rod through 50 dB | WWVB received and identified with no amplifier; the PPS edge times to ~300 ns per edge [M, `2026-11-27-wwvb…`, `2026-12-02-pps-into-a-rod-by-two-turns.md`]. Three faults: the 8 kHz USB ladder enters through the receiver and no cable removes it; the front end limits below ADC full scale; the unselected port leaks [M, `2026-12-02-usb-ladder…`] | **Yes for reception; open for timing at 100 kHz.** The three faults are handled by software notches, a fixed pad proved by a step, and a terminated spare port. The LF ADC (build plan D7) is not needed on this route |
| 6 | **A GNSS receiver whose time marks reach the clock uncorrupted** | module on the HAT, pulse routing rules (H-GNSS-3, 4, 8) | an evaluation board or breakout on jumper wires | TIMEPULSE coupled into EXTINT in the harness and produced false marks; cured by setting the pulse 700 ms wide [M, the lead, 11-06] | **Yes, with the configuration rule** and short, separated wires |
| 7 | **No wrong PPS ever leaves the box** | the hardware PPS-out gate (H-PPS item 10) | none | — | **Not met by any bought part.** A prototype that exports no PPS does not need it; one that does needs this small circuit or a statement that its PPS is not gated |
| 8 | **Power that does not put lines on the signals we measure** | converters synchronized to a crystal-derived clock, a keep-out list (H-PWR-4, 4a) | a bought PoE splitter or supply | not measured against the keep-out list. A Pi 5 with three dongles and a GNSS board runs unthrottled at 5.14 V [M, H-PWR-7] | **Adequate to run; unknown for interference.** One survey of each supply's lines settles it per model |
| 9 | **Radios that stay connected and can be recovered remotely** | clamped dongles, strain relief (H-MECH-5); H-PWR-8 | dongles in the Pi's sockets | a dongle dropped off USB 96 times in 17 days, in bursts at every antenna swap [M]; an all-ports power cycle un-wedges a dongle with no reboot [M, the lead, 11-19] | **Yes** with a clamp and a cable tie: mechanics, not a board |

## What a connectorized build costs: unit-to-unit repeatability

The watermark calibrates everything **after** the injection point, in every capture, on every unit. That is why a
build of bought parts can work at all. What it does **not** calibrate is the same on any build:
- the delay from the generator's pins to the injection point, and the comb-to-PPS skew inside it (cables, pads, combiner);
- the path from the antenna to the injection point;
- the coupling into the LF rod.

On a board these are fixed by layout and are the same on five units. On a connectorized unit they are that unit's own,
set by its cable lengths (about 5 ns per meter [A]) and its joints. So **each unit needs its constants measured in place
at commissioning and re-measured after any re-make**, and the 20 ns target then rests on those measurements staying
put. The evidence that they may not: the 6.5 ns re-make result (row 4), the pad disagreements, and **the strongest case on record: a hand-tightened SMA on the X310's reference line, disturbed, cost steps of +100, +300 and −900 ns**, whole 10 MHz cycles of its reference loop, until it was tightened on 11-28 (none in 4,452 captures since; the lead). The evidence that
they can: FoB1 has run for two months on such a build.

## Reading the table

- **Three functions have no bought substitute as things stand:** the oscillator (2), per-output isolation with matched
  delay (3), and the PPS-out gate (7). The first limits holdover and the 20 ns budget; the second and third limit what
  can be claimed, not whether the clock runs.
- **Two are met better than the plan assumed:** LF reception (5), which removes the least-proven circuit from the
  boards, and remote recovery (9).
- **One decides the rest:** the generator (1). If a bought generator brings a good oscillator and buffered outputs,
  rows 2 and 3 change with it.
- **So a bought-parts prototype is a reasonable Step 1 vehicle for learning, with stated limits**; whether it is a
  *prototype BBG clock* in the charter's sense depends on rows 2, 3 and 7, which is Bob's line to draw.
