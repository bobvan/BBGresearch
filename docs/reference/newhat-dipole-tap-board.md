# A one-line watermark tap for NewHat's attic dipole (FoB1): build and install note

*Hardy, 2026-12-20, for Bob to build at home and fit on the next FoB1 visit. Marks: [M] measured, [D] derived, [A]
assumed. Background: why a tap board and not a split, in the lead's metro-network plan
(`docs/design/chicago-metro-network.md`) and the 12-20 messages summarised here.*

## Why

- **The attic vertical 1.14 m dipole hears ATSC 3.0 RF12 well** [M, Caleb, 2026-12-20 03:47Z, NESDR2 at 2.048 MS/s]:
  30.4 dB over the floor in a 1.8 MHz slice at 207 MHz, no clipping. It is the antenna for RF12 marks at FoB1.
- **It carries no watermark** [M, same capture]: the comb is not proved at 30.048 MHz, at an FM tune, or at 207 MHz and no PPS shows at
  30.048 MHz.
- **A split off an existing watermarked leg would not fix it** [M, Caleb]: the U leg (NESDR1, 14.4 cm whip) has no PPS
  cable at all (SDP0 goes only to the L leg's combiner and the F9T's EXTINT), so its PPS slot margin at 30.048 MHz is
  0.00 dB; anything split from it inherits no PPS.
- **A tap board fixes both:** it gives the dipole a watermark, and its tap values set the PPS-to-comb ratio we have
  measured to work: **J2's values gave a PPS +5 to +7 dB over a comb edge from 30 to 75 MHz** [M, FoB0, 2026-12-05].

## The board: one line, J2's values

This is the one-line V1 board already built twice (the FoB0 test board, and the one at FiL1 with TimeHat). Build it from
`docs/design/watermark-v1-build-sheet.md`: **Values** (the VHF row), **Parts**, **Build rules**, **Checks before it goes
in the box**. In short:

| part | value | note |
|---|---|---|
| comb tap | **1 kΩ + 15 pF** in series | 15 pF: 12–18 pF acceptable; write the fitted value on the board |
| PPS tap | **560 Ω + 33 pF** in series | 33 pF: 22–33 pF acceptable |
| connectors | one board-edge SMA (the line), two inputs (comb bus, PPS bus) | SMA, or a 3-way terminal as on V1 |
| tee | **one SMA tee** on the dipole's line, plus a spare | the board's line goes to the tee's branch |

Build rules that matter most here: parts off the connector (a 5–10 mm lead from the SMA pin), the SMA's ground legs
soldered on both faces, one ground, and **show the comb through each small capacitor after soldering it** (a meter reads
a 15 pF part as open whether it is good or not; the first one-line board's first 15 pF passed nothing).

**Check at home before packing it** (build sheet, *Checks*): the meter table, then, if a comb and PPS source is to hand
(TimeHat's pins only after its blind run ends, about 2026-12-21 02:25Z, and with the lead's go; **never MadHat's**: a tee on
its SDP leads changes the production chain for every MadHat receiver, a change notice and a re-proof, not a quick check;
otherwise the tinySA's sweep alone), the comb near 100 MHz and the PPS slot test at 30 MHz through a tee
with a 50 Ω load on the antenna side.

## How it connects at NewHat [A on the cabling: ask Bob what the existing leads end in]

NewHat's watermark today [M as recorded, `docs/design/fob1-rf-chain-configuration.md`, Bob-confirmed from photos]: the
I210-T1 header gives **SDP0 = 1 Hz PPS (pin 2)** and **SDP1 = 32 kHz comb (pin 4)**, grounds on pins 1 and 3 (**never
touch pins 5 and 6**: they are the card's NVM security strap). SDP1 feeds a resistive splitter to the U and L legs;
SDP0 feeds the L leg's combiner and the F9T's EXTINT, unpadded and DC-coupled.

- **Comb input:** an SMA tee in SDP1's lead AHEAD of its splitter, the tee's branch to the board's comb input.
- **PPS input:** a tee (or a parallel wire, as the lead allows) on SDP0's lead, to the board's PPS input.
- **The line:** the board's SMA **mated straight onto the branch** of an SMA tee in the dipole's coax, at the receiver end;
  the tee's through path joins the dipole to the receiver. **No jumper between the tee and the board.**
- **⚠ Stubs** [D, Caleb, lossless line at velocity factor 0.695; the taps read as high impedance, so any cable from a tee
  to the board is a nearly open stub that notches at its quarter wave]:
  - *on the dipole's tee:* a 20 cm jumper to the board would cost RF12 6.2 dB at 207 MHz and 7.8 dB at 300 MHz (its
    quarter wave is 261 MHz); 10 cm costs 1.3 and 2.4 dB; the board mated directly, about 0.6 dB to 600 MHz. So mate it
    directly and put the strain relief on the through path;
  - *on the SDP1 and SDP0 leads:* the cable from each tee to the board's comb or PPS input is a stub across the comb feed
    of EVERY NewHat leg (50 cm: 14 dB notch at 100 MHz, 6.7 dB at 300 MHz, NESDR1's watermark tune; 30 cm: 11 dB at
    163 MHz, its other tune), and SDP0's also carries the F9T's EXTINT, where a reflection could move GNSS timing by ns.
    **Fit a 51 Ω resistor in series at the TEE end of each branch cable** (source termination): the board's input still
    sees the full swing after one transit, the reflection returns into 51 Ω instead of the shared node, and there is no DC
    load added to SDP0 (build rule 9: never a 50 Ω load to ground on a pin). Keep the branch cables as short as the layout
    allows. Caleb's model of it [D, lossless line, vf 0.695, pin output 25 Ω, 30/50/100 cm]: the worst change at the
    shared node goes from about −18 dB (bare stub) to **−2.4 dB** at the cable's quarter wave; −1.2 to −2.3 dB at 162.55 MHz
    and −0.5 to −2.3 dB at 300 MHz (NESDR1's tunes), by length; and the level at the board is flat to −0.3 to −0.6 dB,
    where the bare stub swung up to +26 dB. **Measure and record each branch cable's length** beside the step-2 baseline,
    since the residual dip still lands at a length-dependent frequency.
    A 50 Ω termination at the board's input would match the cable too but would double the pins' load current
    (SDP1 already drives about 50 Ω through its splitter): do not.
  - **Check at home in minutes:** the tinySA swept through the dipole tee with the board on, and through a stand-in for
    the SDP1 tee with the branch cable and its 51 Ω fitted, looking for a notch below 600 MHz.
- **⚠ The tap's PPS will have two EQUAL edges, and today's wms refuses that** (Caleb, 2026-12-20, MEASURED on NewHat's L
  leg). The PPS tap is a series RC, a high-pass, so it passes the rising and the falling edge as equal spikes of opposite
  sign. wms currently treats the PPS's own other edge as the rival, so a symmetric PPS reads a margin of 0 and the capture
  is refused; MadHat passes only because its falling edge is 6.3 dB down. NewHat's L leg is the control: its unpadded
  PPS stands 15 dB over a comb edge on BBG0 and its two edges are equal. **So the board needs Caleb's wms fix before step 3 below can pass: keep picking the on-time edge from the PHC reads
  that bracket the capture (wms already does), and stop counting the PPS's own other edge as a rival** (excused only when
  it sits exactly 0.5 s away, a per-host constant; the chosen edge must sit within a few ms of 0 or 0.5 s by the PHC reads).
  A hardware workaround (a diode in the PPS tap to pass one polarity) is NOT recommended: the spike at the tap is a few
  hundred mV, near a Schottky's knee, so it would distort and attenuate the very edge being timed.
- **Expect lower levels than at FoB0** [D]: there the pins drove only the taps; here SDP1 and SDP0 already drive about
  50 Ω networks, so the pin voltage, and both the comb and the PPS at the tap, sit roughly 4 dB lower. The ratio, which
  is what the slot test needs, should survive.

## What to bring

- The built board, checked; **two SMA tees** (one for SDP1's lead, one for the dipole line) and a spare.
- SMA male–male barrels and short flexible jumpers for the THROUGH paths only (strain relief), never between a tee's
  branch and the board; two 51 Ω resistors (1 %) for the branch cables' tee ends, and a way to fit them in-line (a small
  SMA-to-SMA in-line holder, or soldered at the board's end of a pigtail mated to the tee).
- Whatever adapts SDP0's lead to the board's PPS input (its present connector is not recorded).
- **A 6 dB SMA pad** to try on the ANTENNA side of the dipole's tee: it makes the comb's level and delay depend less on
  the antenna (injector requirement I-ISO-6) at a cost of 6 dB of signal; RF12 has 30 dB to spare. Fit it or not on the
  RF read (below).
- The Airspy Mini, if bought, to replace NESDR2 on the dipole (it keeps NewHat's USB count and current where they are).
- Bob's USB current meter, for one reading with the Mini on.

## On site (hands)

1. Tell the lead before starting: unplugging SDP0's or SDP1's lead drops bbgld to HOLDOVER for the minutes it is off (it
   steers from EXTINT); it re-locks by itself. **Do not touch the card's header pins themselves**, only the leads.
2. Fit the SDP1 tee, then the SDP0 connection, then the dipole's tee and the board. Leads short and tied down.
3. Swap NESDR2 for the Mini, if that is the plan.

## After the install: the RULE 1 re-proof (remote)

Every NewHat leg's comb and PPS level changes, because the pins' loads change (CLAUDE.md RULE 2; the two-driven-states
finding). So in this order, by the lead and Caleb under the locks:

1. **Card and pins:** 0 `link lost` in dmesg; pins still `2 0 / 2 1` (an unplugged lead does not change the pin state, so
   no re-arm and no new comb epoch); bbgld back to LOCKED; TIM-TM2 one mark per second.
2. **The existing legs, as a NEW baseline:** NESDR1 (U) and BBG0 (L): watermark proof at their usual tunes, and the PPS
   by the SLOT TEST at 30.048 MHz. ⚠ Not by the PPS parity split the watermark arm reports: the comb dominates it (the
   lead, 2026-12-20: NESDR1 reads +6.4 dB there with no PPS cable at all, BBG0 +2.1 dB). A change against the pre-visit numbers is expected; record it as the new baseline in the change notice.
   **But compare at each leg's OWN tunes first** (162.55 and 300 MHz for NESDR1): a loss confined to one tune while the
   others hold is a stub notch, to fix, not a baseline to adopt.
3. **The new line:** the comb proved at 30.048 MHz and at the station tunes (FM, 207 MHz); **the PPS slot test at
   30.048 MHz: expect about +5 to +7 dB** (a ratio of PPS to comb edge, so the ~4 dB both lose cancels; it falls only where
   the comb edges sit under the noise in the slot bins); no clipping by the gate the watermark arm applies
   (`bbgad_watermark.clip_gate`: clip_frac at most 1e-4, deliberately not a peak figure; it counts rail codes after the
   DDC, so it is blind to an overload ahead of it, and the DC-tune clip check of CLAUDE.md still applies). A wms PASS on one full capture is the acceptance, **once the symmetric-edge fix is in wms** (see above); before that, the slot test alone shows the PPS is present.
4. **With and without the 6 dB pad** on the antenna side (if Bob fits it): keep whichever gives the PPS slot margin at
   30 MHz with RF12 still decoding; record the choice.
5. A change notice with the new baselines, and the state doc (`newhat-measurement-host`, `injector-rf-topology`).

Before the visit, take the reference numbers for step 2, so the change can be measured rather than remembered. The comb
half is already recorded: since 2026-12-20 04:29Z bbgld's report-only watermark-proof item reads BBG0 every 300 s at
30.048 MHz and six FM tunes (comb +31.3 dB at 30.048, +17.7 to +27.1 dB at the FM tunes on `comb_grid_db`, 04:32:45Z
cycle) [M, the lead]; take NESDR1's at 162.55 and 300 MHz, and one PPS slot test on each leg at 30.048 MHz, the week
before the visit.
