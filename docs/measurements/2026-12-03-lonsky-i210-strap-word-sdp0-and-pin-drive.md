# LonSky's London i210: the strap word, SDP0 proven from the RF, and an SDP pin into 50 Ω runs ~5× its rating

*Hardy, 2026-12-03. Card: the London i210 (Intel I210-T1 class, PHC `clock_name` 98b78523d913, firmware 3.25
0x800005cd) in LonSky, ad hoc mode. Confidence marks: [M] measured, [D] derived, [A] assumed.*

## The card as reworked (Bob, 2026-12-03)

Three connections, not four: **SDP0** one wire; **SDP1 + SDP2** solder-bridged; **SDP3** one wire. The map (Bob's):

| pin | function | note |
|---|---|---|
| SDP0 | PPS out (PEROUT) | not a strap pin |
| SDP3 | comb out (PEROUT) | a strap pin (AUX_PWR option 2), gated off, below |
| SDP1 + SDP2 | GNSS PPS in, both EXTTS, one used | **never an output**: the bridge puts a PEROUT straight into the GNSS receiver's PPS output |

The no-output rule is enforced, not remembered: `/etc/bbg/sdp-no-output` on LonSky declares pins 1 and 2 for this
card's clock_name, and `phcguard.require_output_allowed` makes `sdpout.py` and `require_signals.establish()` refuse
before anything is opened or released. **Fired on LonSky [M]:** `sdpout --pin 1`, `sdpout --pin 2` and `establish()`
with its MadHat defaults (`comb_pin=(1, 1)`) all refused, pins read `0 0` on all four before and after. Not guarded:
a hand `echo "2 1" > /sys/class/ptp/ptp0/pins/SDP1`, and bbgld's own pin map (to be added before bbgld runs here).

## The strap word [M]

`sudo ethtool -e eth1 offset 0x52 length 2` (NVM word 0x29, "PCIe Control 3") reads `3c 00` = **0x003C** on this card,
and the same on MadHat's and NewHat's cards (firmware 0x800006eb). Datasheet 333016 v3.7, Table 2-11 and §6.2.26:

| bit | name | value | effect when set |
|---|---|---|---|
| 15 | `en_pin_pcie_func_dis` | 0 | SDP1 **driven low** at power-up or PCIe reset disables the PCIe function (§4.4.3) |
| 13 | `nvm_alt_aux_pwr_en` | 0 | SDP3 high signals auxiliary power (AUX_PWR option 2, needs 0x1E.15 = 0 and 0x29.10 = 0) |
| 10 | `nvm_aux_pwr_en` | 0 | DEV_OFF_N selects AUX power (option 1) |

So **neither SDP1's PCIe-disable strap nor SDP3's AUX_PWR strap can act on this card**: an external GNSS PPS on the
bridged SDP1 at power-up cannot switch off PCIe. Had bit 15 been set, a PPS (low ~90 % of each second) on SDP1 would
fail most boots. The read is of stored settings only; it does not reset the link or touch the pins.

## SDP0 proven from the RF [M]

SDP0 → Bob's 30 dB pad (value not stepped) → tinySA Ultra on clkPoC3 (attenuate 10, RBW 10 kHz, ±50 kHz scans, peak
bin), locks held (`tinysa` on clkPoC3, `comb` on LonSky). PEROUT 1.25 MHz (tick-clean: 400 ns half-period = 50 × 8 ns),
SDP0 only, 23:14Z:

| | 1.25 MHz | 2.5 MHz | 3.75 MHz | 6.25 MHz | 8.75 MHz |
|---|---|---|---|---|---|
| pins all `0 0` (23:14:31Z) | −97.1 | −97.7 | −101.2 | −98.8 | −99.9 dBm |
| SDP0 at 1.25 MHz (23:14:52Z) | **−17.6** | −82.2 | **−26.7** | **−31.8** | **−34.4** dBm |
| square-wave 1/n from the fundamental | — | (none) | −27.1 | −31.6 | −34.5 dBm |
| after `sdprelease --pin 0` (23:15:44Z) | −97.6 | −99.2 | −99.2 | −99.8 | −101.4 dBm |

Odd harmonics at 1/n to 0.4 dB, even 64.6 dB down: the wire is on SDP0 and it carries a clean square. Left: all four
pins `0 0`, SDP0 released through EXTTS (output enable cleared: an input with its pull-up). Nothing armed.

## An SDP pin into a bare 50 Ω load runs at ~5× its rated current [D]

From the fundamental: −17.6 dBm + 30 dB = +12.4 dBm into 50 Ω at the pad input = 17.4 mW, so the fundamental's
amplitude is √(2·50·0.0174) = 1.32 V; a square's fundamental is 4/π of its half-swing, so the swing is
1.32 × π/4 × 2 = **2.07 V pk-pk**, and the high level drives **2.07 V / 50 Ω ≈ 41 mA**. The datasheet's rating for the
SDPs (Table 11-4, Digital I/O) is **VOH ≥ 2.4 V at IOH = −8 mA**. So the pin delivered ~5× its rated current, sagging to
2.07 V (effective driver resistance (3.3 − 2.07) V / 41 mA ≈ 30 Ω). Uncertainty: the pad is unstepped and the tinySA is
good to 1–2 dB, so the current is 33–52 mA for ±2 dB; it is over the rating at any of those values.

**This is the interim injector's normal state on MadHat and NewHat, and has been for months** [D, by topology, not
measured there]: on MadHat SDP0 → 3 dB pad and SDP1 → 12 dB pad, each into a resistive combiner, i.e. each pin into
≈ 50 Ω (`injector-rf-topology`). So those pins have run at several times their rating throughout. Two consequences:

1. **Reliability.** No absolute-maximum output current is given for these pins; sustained overload is a wear risk on
   the bench hosts now. The fix is a series resistor at the pin, which is exactly what V1's taps are (560 Ω PPS, 1 kΩ
   comb: ≤ 5.9 and ≤ 3.3 mA).
2. **The earlier comb results may describe the overload.** An overloaded CMOS driver has a current-dependent,
   state-dependent output resistance (its PMOS and NMOS halves differ), which is a nonlinear, two-state element in the
   comb path. That would produce: SDP0's logic state moving the comb's even family by ~7 dB (09-24); "SDP0's output stage
   is a nonlinear element" with a fixed-kink I-V (the pad sweep); δ's two states (LOW 212 ps, HIGH falling 881→440 ps);
   and a released pin moving the comb 12 dB. **A hypothesis, not a finding** (Caleb's framing, which I share). The test
   is Caleb's registered T5 on the V1 DC-block run: δ on SDP3 at rated current through 1 kΩ, against the September
   212 ps, and its dependence on SDP0's state read from SDP0's own 1 Hz cycle within each capture. If δ differs and does
   not follow SDP0's state, the September numbers describe the overload, not the i210's timing. 212 ps is in the
   calibration paper, so the result goes to the lead.

**Until then, don't leave a bare pad on a pin**: on LonSky the pin was armed ~1 min and released; a PPS left running
into the pad would source ~41 mA for half of each second.

## Addendum 23:25Z: SDP3 and the bridged EXTTS pair proven [M]

**SDP1 + SDP2, the lab distribution amplifier's 1 PPS** (Bob), `sdpin.py --pins 1,2 --seconds 12` under the `comb`
lock, inputs only: EXTTS chan 0 on SDP1 and chan 1 on SDP2 each logged **24 events (12 pulses, both edges), pulse width
5.000 ms, period 1.000019030 s** (the PHC is free-running, −19.03 ppm against the source), and **the two channels'
timestamps are identical to the nanosecond** (e.g. 1796340007.327560425 on both). So the bridge carries the PPS to both
pins and both channels timestamp it. Either can be ts2phc's input; the other stays an input nothing arms (the
no-output marker refuses it as a PEROUT).

⚠ **5 ms is the lab distribution amplifier's pulse width, not a property of this card: set and verify it per source**
(the lead). In London the EXTTS source is the node's own GNSS receiver, whose PPS width is its own setting (u-blox
CFG-TP; not 5 ms by default). ts2phc needs `extts_polarity both` and a DECLARED pulsewidth equal to the MEASURED one,
or it alternates edges and parks at the midpoint (`ts2phc-pulsewidth-midpoint`, recurred twice). When that receiver is
wired to SDP1+SDP2, measure its width there with `sdpin.py --pins 1,2` before configuring anything.

**SDP0 has two loads in London** (the lead): the injector's PPS tap and the GNSS receiver's EXTINT (TIM-TM2, for
bbgld's EXTINT discipline). Take the EXTINT feed from the PIN side, ahead of V1's 560 Ω and its DC block, so EXTINT sees
the full logic swing rather than the tapped and AC-coupled copy; an EXTINT input is high impedance, so it adds no
meaningful current to the pin [D]. Record that cable's length beside the EXTINT results, since it delays the edge EXTINT
timestamps.

**SDP3** → tinySA on clkPoC3 (pad as Bob cabled it, not stepped), same method as SDP0 above, PEROUT chan 1 at 1.25 MHz,
armed 23:26:0xZ for about 15 s:

| | 1.25 MHz | 2.5 MHz | 3.75 MHz | 6.25 MHz | 8.75 MHz |
|---|---|---|---|---|---|
| pins all `0 0` (23:25:52Z) | −96.1 | −99.2 | −98.7 | −98.3 | −99.4 dBm |
| SDP3 at 1.25 MHz (23:26:07Z) | **−18.6** | −80.2 | **−26.7** | **−31.8** | **−35.4** dBm |
| after `sdprelease --pin 3` (23:26:21Z) | −96.1 | −98.2 | −97.2 | −100.8 | −99.4 dBm |

A clean square (odd harmonics within 1.4 dB of 1/n, even 61.6 dB down). So all three of the card's connections work as
mapped: SDP0 out, SDP3 out, SDP1+SDP2 in. Pins left `0 0` on all four, nothing armed.

**What the even line says about δ, read correctly [D] (Caleb's arithmetic, checked).** "Even 61.6 dB down" above is
against the FUNDAMENTAL, which is the wrong reference for the asymmetry law: `|tan(π·δ·f)|` compares an even line with
the ODD ENVELOPE AT ITS OWN FREQUENCY, i.e. for a square the fundamental − 20 log n (−6.0 dB at n = 2). On that basis the
2.5 MHz line is 55.6 dB under for SDP3 (ratio 1.66e−3) and 58.6 dB under for SDP0 (1.17e−3), so δ = ratio/(π·2.5 MHz) ≈
**212 ps (SDP3) and 150 ps (SDP0)** at a 1.25 MHz PEROUT. Conditions inside the claim: each pin driving a bare 30 dB pad
(the ~5× overload above), tinySA at 10 kHz RBW, ±1–2 dB, so about ±25 % in δ. Two caveats beyond the level error: the even
lines sat only ~10–12 dB over the local ±50 kHz median, which is marginal for this instrument (`tinysa.py`: require the
weak family ~10 dB clear); and the tinySA's own second-order distortion at −18 dBm input is not bounded here, and would
add to an even line. So these are UPPER-ish estimates of δ under overload, not measurements of δ proper. They are the
overloaded reference Caleb's T5 compares against at rated current. The same fundamental-versus-envelope slip cost a 2×
on 12-02 (10 MHz outputs: 18 and 45 ps quoted where 36 and 65–90 ps were right), hence spelling it out.

## Addendum 2026-12-04: at rated current the SDP0-state effect almost vanishes (Caleb's measurement, reported here)

From Caleb's DC-block run on this card through V1 (`docs/measurements/2026-12-04-london-i210-comb-at-rated-current-dcblock-arm-a.md`; the numbers are his [M]): with SDP3 at rated current, through 1 kΩ into the ~25 Ω line node, **SDP0's logic state moves the comb by under
0.2 dB**, against **+7.1 dB** in September with the pins driving pads directly (the ~5× overload above), and ~~**δ = 1.0 ns**~~.
That is the direction the overload hypothesis predicts for the state dependence: the two-state behaviour largely went
away when the overload did. Two conditions inside that claim: the δ figures are not like for like (the September
212 ps was SDP0-LOW, 1.3–11.2 MHz, through a 13 dB pad and a combiner; Caleb's page carries tonight's conditions), and
the run was on a single-line perfboard whose DC blocks failed partway through (see `watermark-v1-passive-board.md`).
The calibration paper's revision list carries it (Caleb).

*CORRECTED 2026-12-04 (Caleb, measured and registered first): **"δ = 1.0 ns" is WITHDRAWN as a property of the pin or its
line.** It was the truncation of the comb's edges onto the 8 ns tick when the PHC's frequency adjustment is EXACTLY zero:
LonSky was free-running at 0.000000 ppb that night. On the same card and one-line board, even against odd harmonics at
30.5 / 91 MHz: servo running −38 / −35 dB (floors); adj set to 0, −20.4 / −10.6 dB (predicted −20.3 / −10.6 for 1.0 ns),
sideband spacing 7,999.5 Hz; servo back, −41 / −29 dB. Under discipline the split reads 0.05 to 0.14 ns from 30 to 611 MHz.
The DC-load explanation also FAILED its test: a 50 Ω load on the tee with the blocks shorted gave no rise. **The SDP0-state
result above (under 0.2 dB at rated current) STANDS.** See the correction on Caleb's arm-A page
(`2026-12-04-london-i210-comb-at-rated-current-dcblock-arm-a.md`). Lesson for anyone measuring a comb's even/odd split on
a free-running card: record `adj`, and never measure at adj = 0.*

## Addendum 2026-12-04 02:56Z: LonSky disciplined, and the ADJ_SETOFFSET sign on kernel 6.18 (the lead's finding)

The lead disciplined LonSky's PHC to the lab PPS on SDP1 with `tools/extts_servo.py` (locked about 02:53:40Z, phase
within ±27 ns, frequency about −18,780 ppb, consistent with the −19.03 ppm free-run sdpin measured at 23:25Z), after
`ts2phc` with the same pin skipped every pulse, reading each about 340 ms late (cause open; it is not cleared by the
sdpin result above, which records timestamps and not delivery time). Then the comb (SDP3, 32 kHz) and PPS (SDP0) were
established after the last step, and Caleb proved the comb from the RF on BBG1 by causality (32 → 31.25 → 32 kHz). SDP0's
PPS has NOT been shown from the RF since. [M, the lead and Caleb]

**On this host's kernel (6.18.65) the i210's `ADJ_SETOFFSET` is NOT sign-inverted** [M, the lead]: `tm2servo` assumes it
is, from an older kernel. Verify the sign on every host and kernel, never assume it: step by a known small offset and read
PHC − REALTIME back. Two other lessons from the same hour: a hand PHC step after the pins are armed kills the comb on SDP3
while sysfs still prints `2 1` (step first, then arm), and the servo here is a transient unit, so a reboot ends it and
nothing re-arms the pins.

## Addendum 2026-12-05: the card dropped off PCIe under the driver, and everything kept "reading" for 49 minutes

**What happened [M].** At **18:38:30Z** LonSky's kernel logged `igb 0001:01:00.0 eth1: PCIe link lost` with an `igb_rd32`
warning trace, while Bob was wiring J1 and the GNSS receiver's leads. `lspci` afterwards showed the card with `Mem−
BusMaster−` (its command register cleared: the device had been reset or lost power under the driver). From that second
there was **no comb on SDP3 and no PPS on SDP0**, while:

- sysfs kept printing the pin table (`SDP0 2 0`, `SDP3 2 1`);
- `phc_ctl` kept answering with a frequency offset (−18,848 ppb), the driver's memory, not the card;
- `sdpin.py` armed EXTTS without error and reported **0 events** on SDP1+SDP2 (twice) and on SDP0;
- `sdprelease.py` reported a pin "genuinely released".

**What I got wrong in that interval (18:41–18:44Z), all WITHDRAWN:** three zero-event reads taken as evidence that the
F9P's PPS was not reaching the card; a "protective release" of SDP0 against a suspected output-to-output fight, which
changed driver state only; and "a wire swap is not supported", inferred from a read of a dead device. The lead's
TIM-TM2 silence at 18:42:48Z and Caleb's state read (pins, adj) in the same minutes have the same explanation. The
truthful sources were **`dmesg` and `lspci`**; an RF read would have been the third. Bob, at the bench, saw nothing on
SDP0 on his scope and suspected the card had reset: he was right.

**Recovery [M].** PCI remove + rescan of that device only at 19:27:22–27Z (no reboot, USB untouched): igb re-probed,
`Mem+ BusMaster+`; the PHC restarts from system time with zero adjustment and all four pins `0 0`. Identify the card by
`clock_name` after a rescan, never by `ptp0` (the RP1's clock is also a ptp device here); it was still `/dev/ptp0`.

**The GNSS receiver's PPS on the bridged pair [M], 19:27:4xZ,** `sdpin.py --pins 1,2`, 12 s: 24 events on each channel,
**pulse width 100.002 ms**, period 1.000018423 s (PHC free at −18.42 ppm), the two channels identical to the ns. The lead
then restarted the servo on it (declared width 100 ms): one step of −2.99 ms, locked at +5.6 ns mean, 7.9 ns sd, and a
whole +37 s step to put the PHC on TAI; both steps with no output armed. **LonSky is disciplined by its own receiver:
the London configuration.**

**Not known: the cause.** Candidates: the Pi 5's PCIe ribbon or its latches, or the card's seating, disturbed by hands
on the board (the lead's first suspect); a momentary short on a bus during wiring (Caleb's). So before the outputs are
driven again: the build sheet's meter checks on the board as it stands, and the ribbon reseated at both ends. Outputs
held undriven until then.

**Rules this adds:**
1. **A pin table and a PHC that answer are not a live card.** Before believing any zero from this card, check
   `dmesg | grep -i "link lost"` and `lspci -vv` (`Mem+ BusMaster+`). A detector that returns zero on a dead device is
   the "null without a positive control" case again.
2. **Health item for an unattended node:** watch the kernel log for `PCIe link lost`; nothing else reports it, and
   nothing re-arms the pins after it.
3. **Strain relief on the card and its ribbon** before it goes on a roof.
