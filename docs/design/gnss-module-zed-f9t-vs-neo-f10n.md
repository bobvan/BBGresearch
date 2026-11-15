# GNSS module for the rev A HAT: ZED-F9T or NEO-F10N-00B-20

*Hardy, 2026-11-14, at Bob's request (he owns five NEO-F10N-00B-20). A desk comparison from the vendor documents; nothing
here is measured. Tags: **[DS]** datasheet or integration manual, **[D]** derived, **[A]** assumed. Sources in doclib
(group `bbg`): `NEO-F10N-DataSheet-UBX-23002117` (R05), `NEO-F10N-IntegrationManual-UBXDOC-963802114-12193` (R04),
`NEO-F10T-IntegrationManual-UBX-22018271`, `ZED-F9T-00B-DataSheet-UBX-18053713`.*

## Bob's two questions

1. **Does the NEO-F10N have an EXTINT input? Yes [DS].** Pin 4. With UBX-TIM-TM2 enabled, an edge on EXTINT is reported
   at the next epoch, with rising and falling marks, validity, a count and an accuracy estimate (integration manual
   §3.7). That is the mechanism bbgld uses today.
2. **What resolution is it stamped at? Not stated [DS, a negative with its bound].** Neither the data sheet nor the
   integration manual gives a time-mark resolution or jitter for the F10N. I did not read the SPG 6.00 interface
   description. The ZED-F9T states 8 ns [DS]. So this is the first thing to measure.

## Side by side

| | ZED-F9T-00B | NEO-F10N-00B-20 | consequence |
|---|---|---|---|
| EXTINT + TIM-TM2 | yes; **time-mark resolution 8 ns** [DS] | yes; **resolution not stated** [DS] | measure it |
| time pulse accuracy | **5 ns** (1-sigma, absolute), jitter ±4 ns [DS] | **30 ns RMS, 60 ns 99 %** [DS] | see "Does 30 ns matter" |
| fixed-position time mode | yes (a timing product) | **no time-mode section in its manual** [DS]; "stationary" dynamic model only | its time comes from a full navigation solution, so position wander maps into time [D] |
| raw carrier phase | RXM-RAWX | **RXM-RAWX on the -20 only** [DS] | Bob's five are the -20 |
| bands and systems | L1/L2/E5b class, GLONASS included | **L1/L5 only**: GPS, Galileo, BeiDou, QZSS, NavIC L5; **no GLONASS**. GPS L5 is flagged unhealthy and unused by default, with a documented override [DS] | decide the L5 override knowingly |
| ports | 2 UARTs, USB, SPI, I²C | **one UART** (pins 20/21); no USB [DS] | H-GNSS-2's split of timing and bulk across two UARTs is not possible |
| time pulses | TIMEPULSE and TIMEPULSE2 | **one**, and it **shares SAFEBOOT_N**: any load that pulls it low at start-up puts the module in safeboot [DS] | no pull-down, LED or low-impedance load on that net |
| EXTINT input | per its data sheet | internal **pull-up**; VCC-referenced levels [DS] | fine for a driven SDP0 branch; state it in the EXTINT level-margin row |
| supply | 2.7–3.6 V | 2.7–3.6 V [DS] | same rail and load switch |
| package | 17 × 22 mm, 54 pads | NEO form, 24 pads; 12.2 mm wide [DS, Table 19]; 16 mm long [A: the standard NEO outline, to confirm on the drawing] | about half the area [D] |
| cost | the costliest part on the HAT | owned (five) | |

**A third part falls out of this: the NEO-F10T.** It is u-blox's F10 *timing* module in the **same 24-pad NEO pinout** as
the F10N (pins 1–13 and 20–24 identical in the two manuals; pin 14 is LNA_EN on the F10N and reserved on the F10T) [DS].
It claims 5 ns with jitter removed, has time mode and survey-in, RXM-RAWX, and a UBX-RXM-TM "time mark for common-view
time transfer" tied to the receiver's local time [DS]. So **a NEO footprint takes Bob's F10N now and an F10T later with
no board change** [D, to confirm pad by pad at layout].

## Does 30 ns matter for a BBG clock?

It bears on TM2 as much as on the time pulse. bbgld never uses the module's time pulse to steer: it sends the PHC's
SDP0 into EXTINT and reads TM2. But TM2 reports the mark **in the receiver's own time solution**, so it inherits that
solution's error, whatever the mark's resolution [D]. On a non-timing receiver with no fixed-position mode, 30 ns RMS
is the class to expect, against a gen-1 target of 20 ns RMS.

Two things can rescue it, and both are measurements, not arguments:
- **If the error is mostly white**, the KF averages it (30 ns over 60 s is ~4 ns [D]). The part that does not average
  is the slow error from position wander and from the L1-only fallback when L5 is unused.
- **Bob's own interest: compute the clock ourselves from RXM-RAWX**, with a fixed position, as PePPAR does. Then the
  module is a measurement engine and its 30 ns figure stops applying. That needs the EXTINT mark expressed in the
  receiver's *local* time (rcvTow). The F10T documents a message for exactly that (RXM-TM); whether the F10N has it, or
  whether TM2 plus NAV-CLOCK recovers it, is open.

## Recommendation (pending Bob)

**Put a NEO footprint on the rev A HAT and fit the owned NEO-F10N-00B-20.** The ZED-F9T leaves rev A. Reasons: the parts
are in hand, the area halves, the raw carrier phase Bob wants is there, and the F10T is a drop-in if the F10N's timing
falls short. The risk is confined to one question, how good TM2 is on an F10N, and the board does not change with the
answer. NewHat's EVK-F9T stays as the lab's comparison receiver.

**And yes, buy two breakouts.** The tests need no HAT, and they should run before the HAT's GNSS software is written:

| # | test | decides |
|---|---|---|
| 1 | Enable TIM-TM2 on SPG 6.00 and feed EXTINT a GNSSDO+ PPS | that it works at all on this firmware |
| 2 | Histogram TM2 of a PPS that slides slowly against the receiver's clock; read the tick from the comb in the histogram | **the time-mark resolution** |
| 3 | F10N and the EVK-F9T on **one antenna through a splitter**, the same PPS into both EXTINTs; difference the TM2 series | F10N's TM2 noise and TDEV against the F9T's, common-mode GNSS removed |
| 4 | Run test 3 for 24 h | the slow, non-averaging part (position wander, L5 on vs off) |
| 5 | RAWX + TM2 + NAV-CLOCK at 1 Hz on the one UART, at 115200 and 460800 baud | that one port carries timing and bulk without loss |
| 6 | Poll for UBX-RXM-TM; else compare TM2 + NAV-CLOCK with rcvTow | whether a PePPAR-style own solution can use the mark |
| 7 | **Antenna pull (the lead):** remove the antenna for 2 min; log TM2 flags, accEst and NAV-PVT tAcc at 1 Hz | whether accEst rises within seconds, and whether TM2 keeps arriving with no fix. bbgld's GNSS trust rests on accEst, because the X20P's valid flags stayed set on a dead fix |
| 8 | **Per-start bias (the lead):** in the test 3 setup, restart the F10N five times, cold and warm; report the F10N − F9T mean per start | a constant that changes at each start. Two receivers at FoB0 ranged 115 ns over five starts (`2026-11-13-gnss-anchor-resolution-and-accuracy.md`); for a 20 ns product this matters more than the 30 ns pulse figure |
| 9 | **Tick autocorrelation (the lead):** TM2 of a STABLE source (the GNSSDO+ PPS, not a sliding one); how long do runs on one tick last? | whether the quantisation averages. TM2 has no qErr; on the HAT's good crystal the mark can sit on one tick for many seconds and bias the servo |
| 10 | **TM2 latency (the lead):** in test 5, log each TM2's arrival time after its edge with RAWX on, at both baud rates: median and worst case. Also look for the F9T's short-TOW quirk (`2026-10-08-f9t-tm2-tow-short-900ms.md`) on this firmware | bbgld must hold second N's mark before it acts on second N+1 (about 30 ms on MadHat today) |

⚠ **Check the breakout's variant before buying.** Tests 1–4 run on either variant, but 5 and 6 need the **-20**;
the -00 has no carrier phase [DS]. If a breakout carries the -00, fit one of the five -20 modules to it, or ask the vendor.

## What changes on the board if Bob agrees

- H-GNSS-1: NEO footprint (F10N-00B-20 fitted; F10T-compatible), on all five boards, since the modules are owned (D5).
- H-GNSS-2: one UART. Timing and bulk share Pi UART0; UART2 (GPIO4/5) is freed. Interface v1.0 is the HAT's own pin
  map, so this is a HAT-side change and the frozen HAT-to-injector interface is untouched.
- H-GNSS-3: TIMEPULSE (pin 3) → SDP2 with **no pull-down and no load**, because of SAFEBOOT_N. SAFEBOOT_N (pin 1) to a
  test pad. There is no second time pulse and no EXTINT2 to guard.
- H-GNSS-6: LNA_EN (pin 14) is available to switch an external LNA or antenna bias [DS].
- **SAFEBOOT_N and the NIC's pin state (the lead):** "no load" on the TIMEPULSE net must include SDP2's *state*. An SDP
  left as an output driving low, from an earlier PEROUT or a mis-set pin function, at the module's reset would put the
  module in safeboot. So **buffer the net**: a single-gate buffer between TIMEPULSE and SDP2, input high-impedance, so
  nothing the NIC does can reach pin 3. Its delay joins the fixed-delay inventory. A rule that the module resets only
  while SDP2 is an input would depend on driver state, which RULE 1 says not to trust.
- **Software (the lead):** bbgld's receiver setup is written for the F9T and X20P. Porting it to SPG 6.00 is ordinary
  work, and it goes in rev A's plan.

*Reviewed by the lead from bbgld's side, 2026-11-14: no reason it cannot work; tests 7–10 and the two notes above are his.*

## Breakout boards (web search, 2026-11-14)

- **SparkFun GNSS L1/L5 Breakout – NEO-F10N, SMA (GPS-24114), $41.50 at SparkFun** [vendor page, by search]. Its hardware
  guide lists the pins the tests need: **EVENT** (the module's interrupt pin, i.e. EXTINT), **PPS**, **SAFE**, **RST**,
  the UART, an SMA and a backup battery; USB-C goes through a CH340 serial bridge, with cut jumpers (USB-TX, USB-RX) to
  free the UART, and a PPS LED with its own cut jumper. **Which variant it carries (-00 or -20) was not found.** If it
  is the -00, tests 5 and 6 need one of Bob's -20 modules swapped on.
- **Cut the PPS LED jumper before timing tests.** The LED hangs on the TIMEPULSE net, which this page says must carry no
  load (SAFEBOOT_N), and an LED on a pulse output is what H-GNSS-3 forbids on the HAT.
- **"Any NEO breakout would work" (Bob): the outline is shared, the pin functions are not.** The 24-pad NEO outline is
  common, and power, ground, RF, UART, TIMEPULSE, EXTINT, RESET_N and V_BCKP sit on the same pads on the F10N and F10T
  [DS]. But the F10N marks pads 2, 5–7 and 15–19 **Reserved, not connected** [DS], and on older NEO modules those pads
  carry USB, I²C and a port-select pin [A, from memory of the NEO-M8/M9 pinouts]. A breakout for one of those ties
  them to a USB connector, I²C pull-ups or a strap. And an **L1-only breakout may have an L1 filter or LNA in the
  antenna path, which removes L5** [A]. So a swap onto another NEO breakout can work, after checking its schematic for
  those pads and for the RF path. The F10N's own breakout avoids both questions.
