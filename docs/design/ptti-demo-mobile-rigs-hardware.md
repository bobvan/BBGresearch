# PTTI demo: hardware for the two mobile rigs (car clock and backpack clock)

*Hardy, 2026-12-25, at the lead's request after Bob described the demo. **A plan, not a build record.** Tags: **[M]**
measured here (source given), **[D]** derived, **[A]** assumed or to be checked. The research side of the demo (what is
measured and what it shows) is the lead's; this page covers only what the rigs need in hardware.*

## The demo, as Bob put it (2026-12-25)

Three BBG clocks, to introduce the BBG clock idea gently at PTTI:

- a **car clock**: stationary, in a car in the parking lot, with GNSS;
- a **metro clock**: stationary, elsewhere in the metro;
- a **backpack clock**: roams the conference center with Bob, on a cellular link to bbgnd and the other clocks, and hears
  GNSS only some of the time.

The car and metro clocks talk through a bbgnd. The number Bob wants is how far the backpack clock has drifted when GNSS
comes back. He expects some indoor spots to sync up; in the worst case he steps out to the parking lot every few hours for
a fix. A rehearsal at a conference center near FoB0 comes first, "in the next few weeks", "to see how it works, if at all".

**What it is not:** the gen-1 accuracy goal. Bob expects 20 ns to be out of reach in a backpack, and the lead's position
arithmetic agrees: a roaming clock reads 3.3 ns per metre of unknown position along each transmitter's path [D], so the
position error of a walking clock outweighs the watermark and cable terms on this page by one to two orders of
magnitude. The oscillator's drift between fixes (section 2) is the one hardware term of the same size, and it is the
thing the demo measures. The
hardware's job is to keep the rigs **running, logged and honest**, not to reach 20 ns.

## 1. Power: the first item

**The failure is already measured.** TimeHat at its temporary spot logged two undervoltage events (2026-12-25 07:40:44Z,
4 s, and 07:40:50Z, 2 s; `get_throttled` 0x50000 afterwards) [M, the lead], and bbgld's run-ender stopped the census for
the rest of that boot (H-SW-17). A battery pack under walking load is the same situation, made worse.

**What the Pi 5 needs.** Its supply contract is 5.1 V at 5 A over USB-C PD. On a supply that negotiates only 3 A, the
firmware caps all USB ports together at 600 mA, which two Airspy Minis plus a GNSS receiver exceed. On a 5 A supply the
budget is 1.6 A, VERIFIED on MadHat from the device tree (memory `pi5-usb-current-budget`) [M].

**Two ways to power the backpack** [A, to be verified on the bench before the rehearsal]:

1. **A power bank whose specification lists 5 V at 5 A (25 W) PD for the Pi 5.** Few do; most offer 5 V at 3 A, and
   their higher-power PD modes are at 9–20 V, which the Pi 5 does not take. Read the specification, then prove it by the
   load test below.
2. **A PD power bank at 12 or 15 V, a PD trigger, and a 5.1 V buck converter rated at least 5 A** feeding the Pi's 5 V
   GPIO pins over short, heavy wires (18–20 AWG, under 20 cm). The Pi cannot negotiate over GPIO, so it must be told the
   supply's capacity in its bootloader configuration (`PSU_MAX_CURRENT=5000`; or `usb_max_current_enable=1` in
   `config.txt`) [A: check against the current Raspberry Pi documentation]. GPIO power bypasses the Pi's own input
   protection, so the buck needs output current limiting and a soft start.

**Supply and cable together** [M, TimeHat, 2026-12-25, the lead and Hardy]: swapping BOTH the supply and the USB-C cable (Bob changed the two at once; each still offered 3 A, `max_current` 3000, which does not identify a supply) raised EXT5V from 4.84–4.87 V to 5.11 V at idle and from 4.72–4.75 V to 5.07–5.09 V with bbgld streaming, and took the boot from 8 undervoltage events in 7 minutes to none in its first 18 minutes (to 18:37Z, through two coldstarts and the census). How much was the cable and how much the supply is not separated. Use a supply that holds 5.1 V and a short, heavy cable, and record both with the run.

**Keep the cellular link off the Pi's supply.** Use a phone's hotspot over Wi-Fi rather than a USB LTE modem. A modem's
transmit bursts draw current peaks that a marginal supply turns into brownouts, and it takes USB budget the receivers
need. (Joining a new network from the console is one `nmcli` command; never restart NetworkManager or bounce an interface
on these hosts, which un-arms the pins.)

**Put the hotspot on 5 GHz, and leave the NIC's link at its declared state** (Hardy and the lead, 2026-12-25; H-NIC-9). On TimeHat at FoB99, forcing the i226's PCIe link out of its L1 power state lost the 2.4 GHz Wi-Fi within 5 s, and scans then found no network at all [M]. A 5 GT/s link radiates broadband across the 2.4 GHz band, and much less across 5 GHz [D]. So set the phone's hotspot to 5 GHz if it offers one, never change ASPM live on a rig that reaches its network over Wi-Fi, and record the link state with the run. A rev-A board's i210 runs at 2.5 GT/s, which puts 2.4 GHz near a null in its emission [M speed, D spectrum], but TimeHat's i226 does not.

**Size it** [D, from estimates to be replaced by measurement]: the Pi 5 under decoding load, two Minis and a GNSS receiver
come to roughly 8–12 W, so about 100 Wh for an 8-hour day. Measure the real draw with a USB power meter during the load
test. ⚠ **If the rig flies to PTTI:** spare lithium batteries go in carry-on only, up to 100 Wh each without airline
approval, and 100–160 Wh with approval (two at most) [A: check the airline's current rule]. Two packs under 100 Wh are
easier than one larger pack.

**Car clock:** its own battery, not the car's starting battery, and no idling. A lithium iron phosphate pack or a
jump-starter pack with a 12 V output, then the same buck converter as option 2. In January the pack loses capacity in the
cold, and lithium cells must not be **charged** below 0 °C: charge indoors.

**The load test (before every outing):** on battery, every receiver streaming and every arm decoding, for at least an
hour, with the rig moved and handled. Log `vcgencmd pmic_read_adc EXT5V_V` every 10 s [A: that the command reads EXT5V
on this firmware], and require `get_throttled` to stay 0x0 and the kernel log to carry no undervoltage line. A rig that
passes on the desk and browns out on a walk is the expected failure, so walk it.

## 2. Temperature

**Between GNSS fixes the backpack's drift is mostly its oscillator's frequency, and that follows temperature** [D]. Walking
from a heated hall to a January parking lot and back, with body heat on one side of the pack, swings the board's
temperature by tens of degrees. Free-running, the London tests give the scale: 12.4 µs in 1 h free-running against
0.63 µs rms steered from DAB (2026-12-12, memory `timehat-holdover-tests-20261210`) [M].

- **Log the temperature at the oscillator** beside every observation (H-SW-15's rule), plus the CPU temperature, so the
  drift can be read against it afterwards. The crystal model and rate gate (GLOSSARY) are the long-term answer; for the
  demo, the log is what matters.
- **Put the rig in a vented box inside the pack**, away from the back panel. A Pi 5 under load dissipates several watts,
  and in a sealed box its fan removes none of it (memory `bbg-enclosure-and-cooling`), so the box needs vents and the Pi
  its active cooler. Slow temperature changes are easier on the oscillator than fast ones: some insulation around the
  vented box helps.
- **Car clock:** a parked car swings with the sun and the night. Same logging; keep the rig off the dashboard.

## 3. Antennas

| rig | FM / VHF | GNSS | why |
|---|---|---|---|
| **backpack** | a vertical half-wave sleeve dipole, about 1.45–1.48 m overall for 98 MHz, with a choke below it (a few turns of the coax, or ferrite beads); or a shortened dipole, giving up a few dB and the band edges | an active patch on top of the pack, facing up | a half-wave dipole needs no ground plane and covers 88–108 MHz untuned; a quarter-wave whip without one uses the coax and the body as its other half. Keep it above head height: the body absorbs around 100 MHz |
| **car** | a quarter-wave whip on a mag mount, about 73–75 cm for 98 MHz, near the middle of the roof (the roof is its ground plane); cut long and trim; passive, not amplified | a mag-mount active GNSS antenna, at least 30 cm from the FM whip | an amplified FM antenna adds a stage that strong stations can overload |

A 3-foot marine "no ground plane" whip is an end-fed half-wave for about 160 MHz (AIS is 161.975 and 162.025 MHz), with a
matching network in its base; at 98 MHz it is about 0.5 m short and its match is tuned far too high, so it is not worth
converting. Used as it is, it is a good NOAA weather-band antenna (162.40–162.55 MHz).

US FM stations commonly transmit circular or elliptical polarization for car reception, so vertical antennas are fine
[A, per station].

## 4. The watermark

TimeHat carries the V1 one-line tap board (comb tap 1 kΩ + 15 pF by the 2026-12-04 record; Bob confirmed the board,
2026-12-25), with **no pad between the antenna and the injection point**. Two hardware findings of this week bear on the
rigs:

- **The comb's level and timing at the receiver follow the antenna** (I-ISO-6: a tap injects a current, so the comb at
  the receiver is that current times the antenna and receiver impedances in parallel). The comb's timing then carries an
  error of about ± abs(Γ) × T_rt, where Γ is the antenna's reflection and T_rt the round trip from the tee to the antenna
  and back [D]:
  - **Backpack:** keep the cable from antenna to tee short. A 15 cm jumper gives T_rt ≈ 1.5 ns, so under about 1 ns; 1 m
    of cable gives ±5 ns at abs(Γ) = 0.5. Either is small against the position floor of hundreds of ns, so **do not
    spend a weak station's SNR on a pad** for the backpack.
  - **Car:** the mag mount's 3–5 m of cable gives T_rt ≈ 30–50 ns, so roughly ±10 ns, **constant while the car is
    parked**. The car clock is a producer: its error goes straight into what the backpack is told. So at setup, record the
    comb at each station's tune once with the antenna and once with a 50 Ω load in its place, and keep that difference
    with the car clock's records (I-ISO-6 option (b)). Bring an SMA 50 Ω load. Any antenna or cable change voids it.
- **At a weak site the comb costs weak stations their decode** (I-WM-9): at TimeHat's temporary spot the 32 kHz comb
  raised the floor at the weak stations' tune by about 4 dB, reproduced in three control rounds (Caleb, 2026-12-25) [M].
  Indoors at a conference center the FM stations will be weak, so **this is the demo's most likely RF failure**. The cause
  and the remedy are still being worked out (I-WM-9 is open); a decision for the rigs waits for them. The candidates for
  TimeHat as it is are a lower comb level (a larger tap resistor) or gating the comb off during FM captures, which needs
  bbgld support.

## 5. GNSS and the drift measurement

The measurement design is the lead's; the hardware has to make it possible:

- **Truth always logged:** the backpack's GNSS PPS timestamped against its PHC whenever the receiver has a fix, as
  TimeHat's truth log already does, and never used to steer until it passes a trust gate. Then "drift at return" is a time
  series of error against outage age.
- **The first fixes indoors are suspect.** Near a window the receiver may see only reflected signals and report a time
  off by more than the drift being measured. The gate needs the receiver's own accuracy estimate (accEst, never the flags,
  CLAUDE.md), a satellite count and a settling time; the offset is recorded at the first edge that passes, **before
  anything steps the PHC**, since a PHC step lands only approximately (H-SW-14).
- **Raw receiver messages logged** (TIM-TM2, TIM-TP, NAV-PVT), so that the gate can be re-run afterwards with other
  thresholds.

**Not on this page:** which broadcast marks the demo metro offers, and so what bbgnd can learn there, needs a station
survey before the trip, as London had (Survey's remit).

## 6. Storage

Every capture and log stays inside the host's SD write budget, 0.2 MB/s for all writers together
(`docs/design/sd-write-budget.md`): captures in a RAM spool, observations rather than samples on the card. Raw IQ is kept
only as a sample, and is pulled off after the outing.

## 7. Before each outing: the checklist

1. Battery charged (indoors); the load test passed on that battery, with its EXT5V log kept.
2. PHC stepped FIRST, then the pins established and the comb and PPS proved from the RF (RULE 2, then RULE 1).
3. GNSS truth log and raw receiver log running; temperatures logged.
4. Car clock only: the antenna-against-50 Ω comb record taken after parking.
5. The site has a label (never its name or location until Bob rules on public venues; the lead has asked), and its
   station list is not published before the private contour check.
6. Change notices sent for anything moved: which antenna, which host, which supply.

## Open decisions for Bob

- **Which hosts:** TimeHat is the natural backpack clock (it is already mobile). The car clock and the metro clock are
  not yet assigned: NewHat or MadHat at FoB0, or a new build.
- **Backpack power:** a 5 V 5 A power bank (if one is found and passes the load test) or the PD-trigger and buck
  converter.
- **Backpack antenna:** build the sleeve dipole or buy one; full size (about 1.45 m above the pack) or shortened.
- **The comb at weak sites:** waits for I-WM-9's result.
