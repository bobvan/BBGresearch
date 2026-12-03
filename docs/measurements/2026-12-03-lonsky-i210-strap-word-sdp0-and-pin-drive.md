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
