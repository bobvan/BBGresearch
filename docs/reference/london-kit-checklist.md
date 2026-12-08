# London kit checklist (trip 2026-12-06 to 12-12)

*Hardy, 2026-12-05, for Bob's packing. A list to tick, not a design. Sources: `docs/design/watermark-v1-build-sheet.md`,
`watermark-v1-passive-board.md` (revision 3), `lf-receiver-buy-not-build.md` (London kit), Survey's frequency plan, the
lead's two-day plan. Items marked **?** are not decided or not known to me: fill them in or strike them.*

## 0. On site, FIRST, before anything is trusted

**FOR THE MORNING VISIT, 12-09 (state 18:12Z 12-08: LonSky OFF; Bob: "The enclosure is plastic. We will have to wait
for morning to repair LonSky.")** What 12-08 found [M]: Bob's rewiring at 12:28Z made the F9P's PPS reach SDP1 (the
supervisor locks) and SDP0 reach EXTINT (one mark a second, +22 ns; the falling edge weak, ~5 dB under the rising one
in the RF on J1). After BOXING (17:05Z) SDP0's PPS was gone everywhere: absent on J1 and J2 (Caleb), absent on the rod
(Survey), EXTINT silent (the lead; the F9P's config is unchanged, so not a lost setting). So the break is SDP0 to the
board's PPS terminal, disturbed in boxing; the comb (SDP3) and SDP1 were fine. In order:

1. **Pi out, power OFF. SDP0's wire and joints, card header pin to the board's PPS input terminal:** ohm it (under
   1 Ω), re-make the open one, and **secure BOTH ends** (glue or a tie): this joint has now let go twice.
2. **The PCIe ribbon and both latches** while the Pi is out: reseat and close firmly (two link-losses on TimeHat's
   ribbon 12-07/08; LonSky's on 12-05).
3. **The rod: INSIDE the plastic box first** (Bob's choice), about 35 cm from the Pi and PoE gear, where Survey's 17:16Z
   capture saw the LF floor up 25 to 38 dB. Cheap tries first: the rod END-ON to the electronics while keeping its
   axis at about 75°; ferrites on the USB and PoE leads. **Fallback: an outside mount**, at least a rod length from the
   Pi and PoE gear. The deciding capture can be taken on the roof.
4. **Power-up, then the checks, in order:** Hardy and the lead watch the supervisor's journal (ESTABLISHED, a NEW comb
   epoch) and dmesg for "link lost"; the lead reads TIM-TM2 (one mark a second); then ONE capture each: Caleb J1 (PPS
   back, about +15 dB) and J3 (a channel Survey has seen at FiL0, a little more attenuation: peak was 0.53); Survey the
   rod (stations back, PPS about 0.058 FS, and its polarity).

The 12-07 record below is kept as found; its four-step fix was done on 12-08 and held until boxing.

**OPEN FAULT on LonSky, 2026-12-07 (found in London; NOT fixed when Bob left the site):** nothing on LonSky is timed.

- **SDP0's PPS does not reach the board's PPS bus.** With SDP0 armed (1 kHz, and 1 Hz) Bob's DC meter read the comb bus
  at 1.63 V (right) and the **PPS bus at a steady 2.55 V**, where a driven bus averages 1.65 V and, at 1 Hz, swings
  between about 0 and 3.3 V each half second. Read [D]: the pin is not driving the bus: an open, or nearly open, between
  SDP0's header pin and the PPS terminal; not located (card joint, wire, or board). The other reading, an output fighting
  an output (the two F9P wires swapped at the receiver), is not excluded.
- **The F9P's PPS does not reach SDP1+SDP2** (the supervisor logs "no EXTTS event"): the wire that already needed
  reseating in the box on 12-06, or no pulse from the receiver indoors.
- So the PHC is undisciplined, the supervisor has not established the pins, and any armed output is free-running.
- **State left 17:47:31Z 12-07 (the lead, verified):** SDP0 RELEASED (it reached nothing, the break is unlocated in a box
  that has travelled, and an output fighting an output is not ruled out); pins `0 0 / 1 0 / 0 0 / 2 1`; the comb on SDP3
  stays armed at 32,000 Hz on the free-running PHC (adj 0: nothing is timed, and even/odd figures are suspect). TIM-TM2
  on the F9P read THOUSANDS of edges per second that day: the comb crossing EXTINT's threshold on a floating PPS bus.
  **If the F9P's pulse returns by itself, the supervisor steps and ESTABLISHES both pins again: check its journal for an
  ESTABLISHED line before assuming this state.**

**The fix, next visit, about 20 minutes, in this order:**

1. Power OFF. Ohm-check SDP0's header pin to the board's PPS terminal (under 1 Ω), and the F9P's PPS pin to the bridged
   SDP1+SDP2 joint. Re-make whichever is open. Check the two F9P wires are not swapped at the receiver: its PPS OUT goes to
   SDP1+SDP2; its EXTINT comes FROM the board's PPS terminal. **Look at the connector or joint that SDP0 and SDP1 SHARE at
   the card:** both let go on one trip (the lead).
2. Secure both wires and the card's reworked joints (a tie, or a dab of glue).
3. Power on. Then, for the F9P's pulse on SDP1+SDP2: **read the supervisor's journal first** (added 12-08, Hardy and the
   lead): its servo already holds the EXTTS channel, and a second reader would split the event queue with it. The pass is
   the "no EXTTS event in 2 s" line stopping and edge pairs 100 ms apart. Run `sdpin.py --pins 1,2` (on LonSky at
   `~/bbg/prod/tools/`) only if the journal is unclear, with the service stopped and that announced first. Also: TIM-TM2 shows SDP0's 500 ms pulse at **ONE edge pair per second** (the count is the pass, not only the width); the meter
   on the PPS bus averages 1.65 V (and swings at 1 Hz).
4. One boot to the supervisor's ESTABLISHED line; then the RF proof per line (step 7).
5. **The 10 kΩ → 32 kΩ step on LonSky's rod** (step 2 of the ten below; 47 kΩ ∥ 100 kΩ, expect about −10 dB), on the
   same visit, because it needs hands (added 12-08, the lead). The question is open on BOTH rods: on TimeHat's rod at FiL1
   Survey measured the PPS pair at about three times FoB0's level through 10 kΩ on 12-08 [M, hers], so the step is owed
   there too. No edge timing on either rod before its own step passes.
   **FiL1's rod, 12-08 (Survey MEASURED, Hi-Z, 75 kHz, 250 kS/s, IFGR 40, 70 s, median fold; Bob's hands):** the PPS
   pair read 0.164/0.161 FS with two turns (07:23Z); one LOOSE larger turn 0.042/0.033 (07:52Z); one SNUG turn
   0.053/0.039 (08:01Z); two turns re-wound 0.079/0.074 FS, edges equal (08:12Z). MSF, DCF77 and band floors steady
   throughout, so the rod and site did not move. **Two lessons [D]:** the turn count does not set the level alone (one turn
   cost 10–12 dB, not 6; re-winding two turns did NOT return the first level), so **WHERE the turns sit is worth about
   6 dB: tape them once placed, and re-measure after any touch**. Hardy's predictions failed three times; read the level,
   do not predict it. **State left 08:12Z: two turns, 10 kΩ, 0.079 FS (about 1.5× FoB0's level), a sensible operating
   point; the 32 kΩ step on THIS configuration is still owed.**
   **DEFERRED (Bob, 12-08):** the step needs soldering, which cannot be done at FiL1, and doing it at FiL0 would stop
   FiL1's observations; Bob put observations first and Hardy agreed. So LF edge timing at FiL1 proceeds, every result
   flagged *linearity not proven on this rod*, raw kept for re-reading. Evidence short of proof [D]: about 1.5× FoB0's
   level, where the step passed; far below the ~0.5 FS where the Hi-Z front end limited on 12-02; edges equal.


**ONE order on site: Survey's ten steps, inlined here** (source: Survey, 2026-12-06; she checked it carries no
position, bearing, address or network name). Everything in it is UNTESTED on LonSky: her dry run there did not happen.
Captures to `/tmp` (never `/dev/shm` on LonSky). Lock before any open. Record with every capture: the rod (which, its
axis to the nearest 10–20°), the whip (which, length, orientation, tail), pad values, `adj`, and the comb's epoch (the
unit's journal line).

INDOORS, receivers attached one at a time:

0. **Inventory, measured not remembered:** `lsusb`, `/dev/serial/by-id`, `radiolock --status`, the watermark unit's
   journal line, `adj`.
1. **RSPduo alone, single tuner, Hi-Z + rod:** one 20 s capture. Is the PPS pair present? The edges are 500 ms apart
   here (LonSky's SDP0), not 5 ms: scorers need gap = 500. The on-time edge by the host clock; calibrate the polarity once.
2. **The 10 kΩ → 32 kΩ resistor step** on the rod chosen (expect −10 dB). No edge timing before it passes.
3. **Rod choice** (ten minutes): the longest rod with no resonance in 30–200 kHz; the flatter rod wins for timing.
4. **Tuner 2 leak test:** UHF tap on Tuner 2, capture Hi-Z; comb 32,000 → 31,250 → 32,000 Hz (`sdpout.py`): do the lines
   at 96 / 160 kHz follow to 93.75 / 156.25 kHz? Three captures per state. If they do: Tuner 2 unplugged for LF, or accept
   and notch. **See the caution below.**
5. **Switching test** (`rsp_switch.py --out /tmp/survey-lf`): 1.4 s on MadHat; confirm here.
6. **The USB ladder's line scale on this host** (k × 8 kHz × (1 + e)): measure e.
7. **Each receiver with its whip:** the comb's level on J1 / J2 / J3 with the REAL whip on; J1's pad at night, peak < 0.4.
   **The read that decides the J2 / J3 resistor question (Caleb):** with the real whip on its tee, read the converter's
   PEAK at the gain the stations need (J2: BBG1 in tuner mode; J3: the RSPduo). Under 0.4, and the PPS slot still present
   at 30 MHz, means the taps stay as built; otherwise fit the larger resistors (J2: 4.7 kΩ / 2.2 kΩ; J3: 2.2 kΩ / 1 kΩ).
8. **The quiet tune for coarse time:** PPS slot test at a few tunes in 30–75 MHz (≤ 60 MHz on J3); pick by measurement.
9. **All three receivers together:** one full cycle; `EXT5V` and throttling read (`usb_max_current_enable=1` is set);
   bytes written per cycle; the card's write rate.
10. **Signal looks, each for presence only:** MSF 60, DCF77 77.5, eLoran 100, Allouis 162, GQD 19.6 kHz; DAB blocks;
    DVB-T multiplexes (whip horizontal against vertical, once); FM and RDS (the TEF radio as the check, indoors).

THEN the roof: repeat 0, 1 and 7 (levels change with the site), and start the schedule.

**The hardware's condition for each step** (not a second list):

| Survey's step | what it is | the hardware's condition for it |
|---|---|---|
| 0 | inventory, measured | `dmesg` has no "PCIe link lost"; `lspci -vv` shows the card `Mem+ BusMaster+`; `bbg-watermark` active with an ESTABLISHED line; the F9P's PPS arriving (no "no EXTTS event" lines); TIM-TM2 shows SDP0's 500 ms pulse |
| 1 | RSPduo alone, Hi-Z, the rod: PPS pair present | the pair is 500 ms apart (LonSky's PPS), not 5 ms; the drive pair in its own cable, ends marked, never reversed |
| 2 | the 10 kΩ → 32 kΩ step on the rod | 47 kΩ ∥ 100 kΩ; expect about −10 dB; redo it, and the polarity calibration, whenever the rod changes |
| 3 | rod choice | the longest rod with no resonance in 30–200 kHz; the flatter one wins for timing |
| 4 | the Tuner 2 → Hi-Z leak test, comb moved 32,000 → 31,250 → 32,000 Hz | **see the caution below** |
| 5, 6 | switching; the USB ladder's scale | Tuner 1's socket on its 50 Ω load, Tuner 2 on J3; open every receiver by serial |
| 7 | each line's comb level with its real whip; J1's pad at night | prove the comb and PPS from the RF per line first; J2 and J3 carry the as-built taps (too strong: the resistor change is a London step); J1's two level states (±1 dB) |
| 8 | the quiet tune for coarse time, 30–75 MHz, slot test | at or below 60 MHz on J3 (the EXTINT wire costs 2.6 dB at 75 MHz) |
| 9 | all three together | read `EXT5V` and `get_throttled`, and `dmesg` for "over-current"; bench reference on an 802.3at port, worst case: min 4.888 V, `0x0`, none. Then PoE against the bench 5 V supply for the floor (4 dB higher on PoE on 12-05) |
| 10 | presence looks | nothing beyond step 7's |

**CAUTION for step 4 (the lead): the comb's frequency is changed by hand while `bbg-watermark.service` owns the pins.**
The supervisor will not undo it (it arms only at first lock and after a step), but: take LonSky's `comb` lock; use
`sdpout.py` on pin 3, channel 1 (the guard refuses pins 1 and 2); send a change notice with each new epoch; **restore
32,000 Hz and prove it from the RF afterwards**; and know that **if the supervisor or its servo restarts with a step
mid-test, it silently puts 32,000 Hz back**, so read the unit's journal for an ESTABLISHED line before believing which
frequency a capture was taken at.

*Last proven on the bench:* the comb and PPS on J1 / BBG4 at 02:03:52Z 12-06, on PoE; all three lines at 23:55Z 12-05.
In the roof enclosure (03:37Z 12-06, no receivers attached): card on the bus, F9P locked indoors, PPS in and out
proven by the servo and TIM-TM2 (+14 ns, 4.5 ns sd), pins established; no RF.

**Before the roof box is closed (Bob, the lead):** the PCIe ribbon reseated, both latches looked at; the F9P's PPS wire
and the EXTINT wire SECURED (the PPS wire needed reseating in the box on 12-06 before any edge arrived); ONE boot; the
kernel log checked for "link lost"; strain relief on the card and ribbon.

## 1. The rooftop node (LonSky)

| ✓ | item | note |
|---|---|---|
| ☐ | LonSky (Pi 5) with the London i210 card fitted | SDP0 PPS out, SDP3 comb out, SDP1+SDP2 bridged = GNSS PPS in; `/etc/bbg/sdp-no-output` in place |
| ☐ | its travel power supply (5 V 5 A) and PoE parts: **the PoE source and the splitter must be 802.3at (25 W) or better** | `usb_max_current_enable=1` is set in config.txt (12-06): on PoE the Pi otherwise holds USB to 600 mA and a heavy radio load power-cycles every USB device. On an 802.3af (15 W) source that flag risks a rail sag. **London's injector: Bob has ordered one that supports 802.3at** (12-06), the class the flag was tested on. Still to check on site: the injector's model and rated output once in hand, and the roof Ethernet run's length (a long run's loss comes out of the same 25 W) |
| ☐ | SD card as commissioned, and a cloned spare | |
| ☑ | **CR2032 on J5** | FITTED 12-05 (3.36 V; clock right to 0.16 s after 6 min off). Charging stays DISABLED (no `rtc_bbat_vchg`); do not "fix" this |
| ☐ | GNSS receiver (the F9P), its antenna and cable | PPS to SDP1+SDP2: **measure its pulse width there before configuring**; SDP0 to its EXTINT from the pin side |
| ☐ | RJ-45 lightning arrestor and an earth lead | needs a real, bonded earth at the roof: check on arrival |
| ☐ | weatherproof enclosure, glands, mounting | plastic: no ground plane, hence dipoles |
| ☐ | Ethernet cable for the roof run | **?** length |

**Cold-start check (do once before packing, and again on site):** `lspci -vv` shows the i210 with `Mem+ BusMaster+`;
`dmesg` has no `PCIe link lost`; the card found by `clock_name` 98b78523d913; the receiver's PPS on SDP1+SDP2 (100 ms
pulse) by `sdpin.py`; the servo locked; THEN the pins established, and the comb and PPS proven from the RF and by
TIM-TM2. On 12-05 the card dropped off PCIe during wiring and sysfs, `phc_ctl` and `sdpin.py` all kept answering over a
dead card for 49 minutes. Reseat the PCIe ribbon at both ends, check its latches, and give the card and ribbon strain
relief before the roof.

## 2. Watermark V1

| ✓ | item | note |
|---|---|---|
| ☐ | the three-line board (J1 MF, J2 VHF, J3 UHF), labeled | J2 built and passed 12-05; J3, J1 **?** |
| ☐ | 3 SMA tees + 1 spare | |
| ☐ | the wires from the card to the board | lengths written down |
| ☐ | spares: 4.7 kΩ and 1.0 nF (spares for the MF comb tap; the +6 dB bridge is NOT wanted, measured 12-05), 10 kΩ (the MF comb tap's likely change is a LARGER resistor), 1 kΩ, 560 Ω, 220 Ω; 15 pF, 33 pF, 1.0 nF, 4.7 nF (a few of each) | 220 Ω only if the PPS is to be pushed harder (0.8 dB of antenna loss) |
| ☐ | soldering iron, solder, perfboard offcut, side cutters | a tap value may change on site |
| ☐ | 50 Ω loads × 4 | antenna stand-ins; one for any unused line |
| ☐ | SMA pads: 3, 6, 10, 20 dB (two of each if possible) | the MF dongle needs one ahead of it |
| ☐ | FM band-stop filter | 90.9 MHz drove a dongle's tuner to the rails here; a London roof will be worse |
| ☐ | SMA cables, assorted, and adapters (SMA–MCX, SMA–BNC, barrels) | |

## 3. LF (the rod on the RSPduo's Hi-Z input)

| ✓ | item | note |
|---|---|---|
| ☐ | MMCX-to-SMA lead | the London rods have MMCX outputs |
| ☐ | twisted pair in ITS OWN jacket for the PPS feed | never in the rod's output cable (measured 12-04) |
| ☐ | insulated wire for two turns on the rod | wound over the rod's own winding |
| ☐ | feed resistors: **10 kΩ** fitted (the measured value); for the 10 dB step 47 kΩ ∥ 100 kΩ = 32 kΩ; 22 kΩ; 4.7 kΩ (untested: step from it first; never lower) | LonSky's PPS is a 500 ms pulse: the edges are 500 ms apart, not 5 ms. **Mark the drive pair's ends and the turns' sense; never reverse it** (a silent 500 ms error) |
| ☐ | (rods are waiting in London: 20 mm, 5/10/15/20 cm) | one rod, axis about 40° (NE–SW); record the axis to the nearest 10–20° only |
| ☐ | a compass (or phone) | for the rod's axis |

## 4. Receivers and antennas

*Roof line map decided 12-05 (Bob, through Survey): one RSPduo, TWO Blog V3 dongles (BBG1 and a second, serial being set), the F9P; whips of 44 cm (MF), 59 cm (VHF) and 15 cm (UHF) with ground tails and ferrites; a 50 Ω load on the RSPduo's Tuner 1 socket always. The Airspy R2 and the TEF6686 are NOT on the roof. Full map: `watermark-v1-build-sheet.md`.*

| ✓ | item | note |
|---|---|---|
| ☐ | RSPduo, serial **?** (MadHat's 1905005D32 is running Survey's series until 13:30Z 12-05) | LF on Hi-Z, DVB-T on the 50 Ω port, switched on a schedule |
| ☐ | RTL-SDR for VHF (FM, DAB, airband): BBG1 | on LonSky since 12-04 |
| ☐ | second RTL-SDR: **BBG4** (Blog V3c, USB-C; serial written 12-05; `direct=2` verified live) | unique EEPROM serial before it joins |
| ☐ | USB cables (short, good) and a spare | |
| ☐ | half-wave dipoles: DAB vertical 64 cm tip to tip; UHF TV horizontal 26–30 cm; FM about 1.5 m | telescopic rabbit ears cover all three; record length and orientation |
| ☐ | ferrite clamps or 1:1 baluns for each dipole feed | |
| ☐ | MF antenna: **?** (a small loop or a few metres of wire; not the rod) | Bob's call |
| ☐ | TEF6686 radio and its USB lead | indoor RDS verification only |

## 5. TimeHat: a possible second, indoor observation point (the lead, 12-05; pack now, build in London if time allows)

*Needs PePPAR-Fix's leave to use that host's clock card (the lead is asking). Until given, the card is off-limits.*

| ✓ | item | note |
|---|---|---|
| ☐ | TimeHat with its power supply | |
| ☐ | whatever lead brings out its i226 SDP pins | **?** which pins are reachable |
| ☐ | one more dongle: serial **?** | BBG1 is LonSky's now |
| ☐ | two telescoping whips | hotel room, indoors |
| ☐ | a resistive combiner, or two SMA tees | |
| ☐ | pads 3, 10 and 13 dB | |
| ☐ | spare 1 kΩ and 560 Ω resistors and DC-block capacitors (15 pF, 33 pF; 100 nF) | in case taps are preferred to a combiner |
| ☐ | three 50 Ω loads | |
| ☐ | SMA cables and adapters to spare | |
| ☐ | tinySA Ultra with a 30 dB pad and a DC block | the quickest proof on site that a comb comes out |

**TimeHat's state for the trip (2026-12-06; Bob: PePPAR-Fix's work there is mothballed, and the BBGresearch hive
supervises the host for at least this trip).** Kernel 6.18.50+rpt-rpi-2712 (booted 12:05:32Z by PePPAR-Fix on Bob's word;
clean). `ptp4l@eth1` stopped (PePPAR-Fix) and DISABLED 12:18:39Z (Hardy); the peppar-supervisor line in user bob's
crontab COMMENTED OUT 12:20Z (it relaunches their engine, which takes ptp0 and the pins); `phc-pps-out.service` left
disabled. Pins armed 12:18:54Z with `sdpout.py` under the host's comb lock, replacing PePPAR-Fix's hand arming: **SDP0
(SMA1 / J4) = 1 Hz PPS, SDP3 = 32,000 Hz comb**, SDP1 and SDP2 unused; the i226's PHC free-running at a frequency offset
of exactly 0 ppb, disciplined by nothing, not stepped. `usb_max_current_enable=1` already set. `~/bbg/prod` at main.
**Driver state only: nothing is proven from the RF yet**, and `sdpout.py`'s alignment rules (which edge the START field
names) were learned on the i210 and are untested on this i226. Not touched: `~/peppar-fix`, `~/igc-wedge-data`, the igc
module and its parameters, the 6.12.75 fallback kernel. The host carries a note of all this, with the undo list:
`~/BBG-REHEARSAL-20261206-README.txt`.

**NOTHING ARMS TIMEHAT'S PINS AT BOOT (Bob accepts a manual restart).** The tell: no comb on the dongle after a power
cut, and the pins read `0 0`. To re-arm, from `~/bbg/prod/tools` on TimeHat, in this order:

```
systemctl is-active ptp4l@eth1                                    # must say: inactive
sudo python3 sdpout.py /dev/ptp0 perout --pin 0 --chan 0 --freq 1
sudo python3 sdpout.py /dev/ptp0 perout --pin 3 --chan 1 --freq 32000
cat /sys/class/ptp/ptp0/pins/*                                    # expect 2 0 / 0 0 / 0 0 / 2 1
```

then PROVE the comb and the PPS from the RF on a dongle (the fold for the comb; the slot test for the PPS at a quiet
tune from 30 MHz up). The pin table is not proof.

**Updates on TimeHat (Bob allows them; PePPAR-Fix's caution):** an update may stage a kernel that takes effect only at
the next boot, and the card's driver there is a patched igc built by DKMS. After ANY update that touches `linux-image`,
BEFORE the next reboot: `uname -r`, `ls /lib/modules`, and `dkms status | grep igc` must show a build for the new
version; otherwise a power cycle brings up a kernel with no `ptp0`. No upgrade is to be run before the rehearsal.

**To give the host back to PePPAR-Fix:** `sudo systemctl enable --now ptp4l@eth1`; uncomment the peppar-supervisor line
in user bob's crontab (backup: `~/crontab.bak-20261206-bbg`); `phc-pps-out.service` stays disabled.

**The plan for TimeHat's watermark (Bob, 12-06): the ONE-LINE V1 board, one antenna, one splitter, two receivers.** *[D] for the board; UNTESTED for the source: everything measured on this board was driven by LonSky's i210, and TimeHat's card is an i226.*

```
 i226 PPS pin ──┐                         antenna (whip)
 i226 comb pin ─┴─ one-line V1 board ──(branch)──[ tee ]── splitter ──┬── receiver 1
                   (comb 1 kΩ + 15 pF,                                └── receiver 2
                    PPS 560 Ω + 33 pF)
```

- The tee's node still sees the antenna in parallel with one 50 Ω input (the splitter's), so the tap levels are as
  designed. The splitter then divides the stations and the watermark TOGETHER, so their ratio at each receiver is that
  of a single line. This arrangement is the one measured at FoB0 on 12-04: the one-line board through a resistive
  two-way and a Wilkinson (about 10 dB) to two receivers gave the comb **40 to 43 dB** over the folded floor at 611 MHz
  (41.5 dB on the R2 and 40.3 dB on the RSPduo at 18:43Z; 42.7 dB on the R2 at 20:25Z). *Corrected 12-06 (Caleb): this
  first said "41–47 dB"; the 47 was J2 of the three-line board.*
- **Resistive or Wilkinson [D]:** a **resistive** two-way (6 dB to each receiver, only 6 dB between them) is flat from
  VHF to UHF: use it if either receiver works below about 300 MHz. Our **Wilkinson** loses 3.5 dB and isolates the
  receivers by 25.6 dB at 519 MHz but only 5.7 dB at 100 MHz (CLAUDE.md): use it only if both receivers are at UHF.
  Either way two dongles on one splitter see each other's leakage; a spur common to both is the tell.
- **Not two antennas from one board through a splitter on the BRANCH side:** a splitter port is 50 Ω, so hanging one on
  each tee's branch loads each antenna line by about 3.5 dB and couples the two antennas together. Two antennas need two
  tap pairs (four more parts, which can be built dead-bug on a second edge SMA with the iron in the kit).
- **No MF from this board:** its taps are high-passed at about 10 MHz. Its values are the same as J2's and J3's, so the
  same on-site read applies (kit list step 7: the converter's peak at the gain the stations need).
- **The one-line board's values are KNOWN** (*corrected 12-06, Caleb; this first said "15 or 30 pF, unknown"*): comb
  tap 1 kΩ + ONE 15 pF (Bob, 12-04 about 20:40Z: "One 15 pF removed, joints re-flowed, comb jumper out"), **measured
  corner 9 ± 1 MHz**; PPS tap 560 Ω + 33 pF
  (`docs/measurements/2026-12-04-v1-one-line-board-vhf-uhf-values-and-comb-corner.md`, section 3).
- **Its last known state is a FAULT; fix and check it before trusting it on TimeHat (Caleb).** At 20:47Z 12-04, after
  its comb jumper was pulled, the comb read 3.3 to 4.0 dB low in every band (resistive, not located); at 02:43Z 12-05
  it read 42.7 / 36.9 / 36.8 dB at 30.5 / 91 / 611 MHz against 43.8 / 38.9 / 42.7 at its best: 2 dB low at 91 MHz and
  6 dB low at 611 MHz. It still carries its two bypass JUMPER headers, where its contact faults lived: **both jumpers
  OUT**. So: re-flow the comb tap's joints and the header, then one read through it at 91 and 611 MHz against the "best"
  figures.
- **TimeHat's source is an i226, not the i210 everything here was measured with.** Its pins' drive, its edge tick and
  which pins are free are not in our record for this purpose; its SDPs have been NONE since 11-28; the host is
  PePPAR-Fix's (hands off their tree; who arms the pins there is the lead's to settle). **The first step on TimeHat is
  RULE 1: arm, then prove the comb and the PPS from the RF, and read the sideband spacing before assuming the i210's
  8 ns structure.**

**What this week taught that applies to a watermark built on site:**

1. **Keep the pins within their rating: never a bare 50 Ω load or pad on a pin.** An i210 pin into 50 Ω ran at about
   five times its rating (12-03). The i226's rating is not in our record: assume no more than the i210's, so at least
   560 Ω in series with each pin before any pad or combiner.
2. **Never measure a comb with the clock's frequency adjustment at exactly zero.** A free-running card at adj = 0 shows
   a false 1 ns edge asymmetry (12-04). If the clock is not disciplined, set its adjustment a few ppm off zero and
   record it.
3. **Step first, then arm.** A clock step kills the comb while the pin still reads as armed. Establish the pins after
   the last step, and nothing re-arms them after a reboot.
4. **Prove both signals from the RF.** The comb: by the 32 kHz fold, or a line within about 10 kHz of n × 32 kHz. The
   PPS: by the slot test or an off/on toggle, never `pps_sigma` alone, at a QUIET tune from 30 MHz up (75 MHz worked
   here; 91 MHz did not, the FM band buries every edge; UHF not shown).
5. **A loose connector looks like noise, not like a dead line.** After tightening anything, re-read the level and the
   floor.
6. Our tools were exercised on the i210 driver; on the i226 their support is inherited, not verified. Read the pin
   table before and after every command.

## 5b. Backups and spares decided 12-05 (Bob, through the lead)

| ✓ | item | note |
|---|---|---|
| ☐ | second RSPduo, 1905005D32 (MadHat's) | BACKUP; 24051EF434 is the primary, on LonSky |
| ☐ | rod A with its PPS pair (from FoB0) | BACKUP LF antenna; its FoB0 orientation mark is void once moved: orient on a known station (MSF 60 kHz, DCF77) |
| ☐ | clkPoC3 as a spare Pi | a Compute Module 4 class board, 905 MB RAM, USB 2 only |
| ☐ | tinySA Ultra | TRAVELS (Bob, 12-05): the quickest comb check for TimeHat |
| ☐ | the bench 5 V 5 A supply | for the first-night PoE-against-5 V floor comparison (12-05: the floor rose 4 to 8 dB on PoE at the sensitive settings) |
| ☐ | ferrite clamps, a handful | PoE cable at the box; each receiver's USB lead; antenna feeds |

## 6. Tools and records

| ✓ | item |
|---|---|
| ☐ | tinySA Ultra, NanoVNA, multimeter, scope **?** |
| ☐ | SMA torque wrench or a firm hand, and the habit of re-reading after tightening |
| ☐ | laptop with ssh to LonSky; the repository at the current main |
| ☐ | a notebook for what the tools cannot record: wire lengths, fitted part values, pad values, antenna lengths and orientations, which receiver is on which line |
