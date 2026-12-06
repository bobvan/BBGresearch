# LF reception: buy, don't build (Bob, 2026-10-08)

**Hardy, 2026-10-08.** Bob: *"I don't want to design and build what we can buy … We need a general LF SDR, not just
WWVB."* He also judged that the clocking and injector questions cannot be settled until LF reception is clearer. This
page reviews the Everset ES100 he pointed to and the general-purpose LF SDRs that can be bought, and says what a bought
LF receiver changes.

Marks: **[DS]** datasheet (cached in doclib), **[W]** web or vendor page (sources at the end), **[M]** measured here,
**[D]** derived, **[A]** assumed.

## The Everset ES100: a good WWVB clock chip, and not an SDR

Sources: doclib `ES100DataSheetver0p97` and `Everset-ES100-Development-Kit-Document-V1` [DS].

**What it is.** A self-contained **WWVB phase-modulation** receiver. Internally the chain is two differential antenna
inputs → attenuator → LNA → ADC → digital correlation demodulator → an MCU. Characteristics:
- 16 MHz crystal, ±30 ppm;
- 2.0–3.6 V supply;
- minimum signal 0.04–0.1 µVrms;
- 8 mA while receiving, 28 mA while processing.

**What comes out — and this is the whole answer.**
- **The only interface is I²C** (slave address 0x32 [DS], registers 0x00–0x0F): control, IRQ status, status, then **decoded** year,
  month, day, hour, minute and second, DST, the leap-second warning, and the device ID.
- Plus one **IRQ- falling edge at a second boundary, specified at −100 to +100 ms**.
- **There is no sample, I/Q or phase output anywhere in the register map.**
- The four `FEN / FCLK / FDO / FDI` pins are "**for IC testing only … must be unconnected**". By their names and
  directions they are most likely a flash/debug port for the internal MCU, not a sample stream [A]. Nothing documents
  them, and probing them would be reverse engineering a part, not using it.
- **So there is no supported path to direct I/Q sampling of the kind the RTL2832's direct-sampling branch gives.** The
  ADC is buried behind a fixed-function WWVB correlator.

**What it is good for in the lab (Bob wants one around; it earns its place):**
1. **A WWVB-receivability meter at a candidate antenna site.** Does WWVB's phase-modulated broadcast decode here, with
   this rod, in this orientation, at this hour? It runs **tracking mode** (24.5 s) or a full frame (134 s) and reports
   `RX_OK` and which antenna. WWVB has **not been detected on an RTL-SDR with a whip at FoB0, nor in the KiwiSDR
   reconnaissance, and no attempt has yet been made with an LF antenna** [M, with its bound]. The record:
   - BBG0 and NESDR1 on whips at FoB0 (2026-09-28): ±2 kHz at 1 kHz RBW, −0.9…+0.8 dB over the median in 35 outdoor LF
     captures, plus a 2 Hz RBW check on the raw;
   - the 2026-09-03 KiwiSDR reconnaissance on an HF dipole;
   - one NESDR1 +10.2 dB reading that fell in the servo-affected era and was not accepted (2026-09-23
     why-wwvrun-dropped-the-intercept).

   Whips are ~10⁻⁴ λ at 60 kHz. *Bound added 2026-10-08 at the lead's review: "never detected from Chicago" was a
   negative without its bound.* The missing case, a real LF antenna, is exactly what the kit's rods add. A cheap chip
   built to do exactly this
   (correlating the known PM sync word) is the right first instrument to say whether a site has WWVB at all, before an
   SDR chases its carrier phase.
2. **An independent integer-second and leap-second label.** WWVB is a government time broadcast, which the charter lists
   as a foundation that owes nothing to GPS. Its decoded second (±100 ms edge) and **leap-second warning (LSW)** are a
   GPS-independent cross-check on the integer second. That is coarse, but it is the kind of agreement the charter asks a
   clock to know about.
3. **Its two 60 kHz ferrite rods** (supplied with the dev kit [DS]). They are probably tuned near 60 kHz [A], so they
   are **not** the untuned timing antenna the loopstick guide requires. Fine for presence, wrong for phase.

**What it cannot be:** a timing observable (±100 ms), a general LF receiver (it is WWVB-only by construction), or an
eLoran/DCF77/MSF receiver.

**The dev kit** (Universal-Solder ES100 ADK) [DS]:
- an ATmega328 (Arduino), a 4 × 20 LCD, an RTC with a backup battery, 5 V at ≤ 100 mA;
- the ES100-MOD on a carrier board with screw terminals for the antennas;
- level shifting to the 3.3 V module;
- through-hole DIY assembly.

For BBG use, read the ES100 over I²C directly from a Pi, with the module powered at 3.3 V, so its result lands in our
logs beside everything else. The AVR is not needed.

## Buyable general LF SDRs: a shortlist

The requirement, from the LF PoC (`lf-sdr-poc-tests.md`):
- 30–300 kHz with real dynamic range;
- open or at least Linux/Pi-usable drivers;
- small and cheap enough for ~10 nodes;
- and a way to tie its sample time to the node's time — **either** an external reference input **or** our injected
  comb + PPS (the method every dongle already uses).

| receiver | LF coverage | dynamic range | time tie | drivers / Pi | size, cost | notes |
|---|---|---|---|---|---|---|
| **RX-888 MkII** (already in the lab) | direct sampling from ~0 Hz, 16-bit LTC2208 [lab page] | best of the set | **external 27 MHz reference input** [vendor, per `rx888-mkii.md`] | libsddc / rx888_stream, open [A] | board, ~$150–200 [A] | **The unit here has a USB3 board fault** (`lab-instruments.md`; `rx888-mkii.md`). The external reference is the attraction: a 27 MHz from the node's synthesizer makes it clock-coherent with no sawtooth. USB3 bandwidth on a Pi is the risk [A] |
| **Airspy HF+ Discovery** | **0.5 kHz–31 MHz** (and 64–260 MHz) [W] | 18-bit DDC; −140 dBm MDS at 500 Hz [W] | 0.5 ppm TCXO [W]; external-clock mods exist but no stock reference jack [W, unverified] | libairspyhf, open [A]; low USB rate (≤ 660 kHz) | small, ~$170 [A] | The cleanest LF-capable small receiver. Time tie by **injected comb + PPS** (arm B) |
| **SDRplay RSPdx-R2** | **1 kHz–2 GHz**, 14-bit, HDR mode below 2 MHz [W] | good, with HDR | **external clock input** [W] | Linux and Pi 4/5 API [W], but **closed-source binary** [A] | ~$250 [A] | The RSPduo is already here (no hardware timestamps, `rspduo-bringup-newhat`). ⚠ A closed API sits awkwardly with "all work must be open source": our code stays open, the driver does not |
| **KiwiSDR** | 0–30 MHz [W] | 14-bit | **GNSS-timestamped I/Q, "microsecond-accurate"** for TDoA [W] | open, but it is its own BeagleBone computer | ~$299 [W], large | It timestamps from its own GNSS, which is the wrong dependency for an indoor or denied node, and µs, not ns. Useful as a reference, not as a node part. The project already uses public ones (`kiwisdr-capture-traps`) |
| RTL-SDR (Blog V3/V4, NESDR) | **no**: the direct-sampling input is a high-pass, and the dongles fall away below ~1–2 MHz [M, Caleb 2026-10-07 receiver comparison] | 8-bit | comb | open | — | Confirms the charter's "separate from the RTL-SDR's direct sampling branch" |

## What a bought LF receiver changes

1. **The LF ADC and its clock leave our board.** The injector's LF section shrinks to **the loopstick's untuned TIA**
   plus the **comb/PPS injection**. A 50 Ω receiver input cannot take an untuned loop directly; the loopstick guide's
   transimpedance front end is still needed, so rev 2.1's TIA stays and its output drives 50 Ω. J17's ADC-breakout role
   becomes "LF out to a bought SDR".
2. **Arm A (PHC-clocked ADC) mostly disappears.** A bought USB SDR is free-running, so LF timing is **arm B**: the
   watermark injected into the loop path, recovered from the samples. This is the method the whole bench already
   validates. The exception is a receiver with a reference input (RX-888, RSPdx-R2): fed from the node's own
   synthesizer, it becomes clock-coherent, which is arm A without the sawtooth. That works only if the synthesizer is
   on the disciplined timebase, which brings us back to A2 (`watermark-generator-renesas-alternative.md`).
3. **The 6.4 kHz LF comb becomes a requirement**, because arm B needs it (32 kHz gives only two lines in 30–150 kHz,
   `lf-sdr-poc-tests.md`). Both generators can make it: the i210 by a legal ÷5, the ClockMatrix as one more integer
   division of the same FOD.
4. **What LF does NOT settle: the RF comb generator (A0 vs A2).** That choice is driven by the i210 sawtooth at
   VHF/UHF, which no LF decision touches. LF adds one argument for A2 (a disciplined reference output for an
   external-clock SDR), not the decision.

## A proposed next step (cheap, mostly bought)

1. **Buy an ES100 dev kit**, and read it from a Pi over I²C. Run tracking mode hourly for a week at FoB0 with its rods,
   logging `RX_OK` and the antenna. That answers "is WWVB decodable here at all, and when" for a few dollars, before any
   phase work. It also gives the project its first LF detection, if there is one.
2. **Pick the general LF SDR by a bench A/B,** on one loopstick through our TIA (rev 2.1's LF block, built on a proto
   board), with the 6.4 kHz comb + PPS injected:
   - the **Airspy HF+ Discovery** (small, open, free-running: arm B);
   - the **RX-888 MkII** if its board fault can be fixed or the unit replaced (external reference: the coherent option);
   - against the **X310 LFRX** as truth, which **needs reinstalling** (`lf-sdr-poc-tests.md` LF-0).

   This replaces LF-1 to LF-3 of the LF PoC (the self-built ADC's contiguity and clocking), which no longer apply.
   LF-4 (TIA delay and tempco) and LF-5 (WWVB carrier phase vs truth, BPSK stripped) carry over unchanged.
3. **For Bob:** buying the ES100 kit and one Airspy HF+ Discovery; deciding whether the RX-888 is worth repairing or
   replacing; reinstalling the LFRX for the comparison.

## Sources [W]

- Airspy HF+ Discovery range, MDS and DDC: [rtl-sdr.com](https://www.rtl-sdr.com/airspy-hf-official-specifications-released/),
  [RigPix](https://rigpix.com/miscrx/airspy_hfplusdiscovery.htm). External clocks:
  [AB9IL](https://www.ab9il.net/software-defined-radio/AirspyHFExternalClocksandFreqRefs.html).
- RSPdx-R2 range, HDR mode and external clock input: [SDRplay datasheet](https://www.sdrplay.com/resources/RSPdxDatasheet.pdf),
  [Moonraker](https://moonrakeronline.com/us/sdrplay-multi-antenna-port-rspdx-r2).
- KiwiSDR price, coverage and GNSS-timestamped I/Q for TDoA:
  [rtl-sdr.com](https://www.rtl-sdr.com/kiwisdr-tdoa-direction-finding-now-freely-available-for-public-use/),
  [HamSCI 2019](https://hamsci.org/sites/default/files/publications/2019_HamSCI/20190322_1440-Rob_Robinett_AI6VN.pdf).
- ES100 datasheet: [leapsecond.com](http://www.leapsecond.com/pages/es100/ES100DataSheetver0p97.pdf). Dev kit:
  [Universal-Solder](https://www.universal-solder.ca/downloads/Everset_ES100_Development_Kit_Document_V1.pdf).

## Update 2026-10-08: the bench PoC LF SDR is rod → TIA → X310 LFRX

**Bob:**
- the ES100 eval board is **ordered**;
- he will **reinstall the X310 LFRX** if it reaches LF;
- he has two ferrite rods, **16 × 100 mm and 16 × 200 mm**, to wind;
- he has a stock of **Si5351 eval boards**;
- he asked for a TIA eval board, or whether through-hole parts would do, and whether the **CME6005** can give I/Q.

**The bench PoC then needs nothing custom except the TIA.** The X310 LFRX is the digitizer *and* the truth instrument:
it is GNSSDO+-referenced and PPS-timestamped. So:

```
  ferrite rod (untuned) ─► TIA ─► X310 LFRX  (timestamped, GNSS-referenced)
          ▲
          └── 6.4 kHz comb + PPS current-injected at the TIA input (arm B), checked against the X310's own timestamps
```

That one setup does three jobs:
- it measures the TIA's delay and its tempco (LF-4);
- it tries WWVB carrier phase against truth (LF-5);
- and it **validates the arm-B method itself**: comb-recovered time vs the X310's hardware time on the same samples.

A bought USB LF SDR (Airspy HF+ Discovery etc.) can later replace the X310 in the same chain, and is judged against it.

### Does the LFRX reach LF?

- **Vendor: DC–30 MHz** [A, Ettus description, not re-read here].
- **Measured here** only from 1 MHz up: flat to 0.44 dB over 1–26 MHz, absolute level to ±0.4 dB at 10 MHz
  (`2026-10-07-receiver-comparison.md`; `2026-10-07-absolute-level-anchor-fluke-generator-lfrx.md`) [M].
- **Below 1 MHz it has not been measured.** The first job after reinstalling is a 15-minute check: the JDS8000 sine at
  20 / 40 / 60 / 77.5 / 100 / 200 kHz through a known pad into RF-B. Use the **ratio** method, pad vs through, so the
  generator's flatness cancels (bring-up plan B3).
- **Known LFRX artefacts to carry into LF work** (Caleb, 10-06): a ~600 kHz family around the ADC clock, and a 2.466 kHz
  offset beside some lines.
- ⚠ The swap is a **change notice** (it alters what every X310 capture means); Bob, or whoever does it, notifies the
  hive.

### TIA options, cheapest first

At 30–300 kHz a TIA is an easy op-amp circuit, and **through-hole works**. The trap is the solderless breadboard: its
row-to-row stray capacitance (a few pF [A]) is the same size as the feedback capacitor (rev 2.1's 2.2 pF with 100 kΩ),
so it moves the TIA's corner and with it the delay we are trying to measure. **Use perfboard or a dead-bug build,
not a solderless breadboard**, at least for the feedback network.

| option | what | notes |
|---|---|---|
| **1. Through-hole op amp on perfboard** | a DIP-8 low-noise dual, e.g. **OPA2134PA** or **NE5532P**, on ±5 to ±12 V | Both are DIP and multi-MHz GBW, ample at 100 kHz [A, from memory: check the datasheets before buying]. Split rails remove rev 1.0's ground-referenced clipping outright. Copy the rev 2.1 topology: the loop into the inverting input, 100k ‖ a few pF feedback, then an RC anti-alias and a follower. Cost: a few dollars. |
| **2. Our own op amp (OPA1656, SOIC) on an adapter** | **TI DIP-ADAPTER-EVM**: snap-apart SOIC-8/MSOP/SOT-23 to DIP coupons [W] | Exactly the rev 2.1 part, so the bench result transfers to the board. About $10 [A]. |
| **3. A TI universal op-amp EVM** | **DIYAMP-SOIC-EVM**: TI's "DIY" amplifier boards, 12 configurations including transimpedance, single or dual supply [W] | A real PCB with ground plane and pads for the feedback R‖C. Probably the cleanest bench TIA, and it takes the OPA1656 directly. |
| **4. A bought loop amplifier** | **LZ1AQ AAA-1C**, ~€87 [W]: a balanced low-input-impedance (~1.5–3.5 Ω) loop amplifier with a balun output, remote loop/dipole switching [W] | A current-mode amplifier, which is what a loop wants (a 7 mH rod is ~2.6 kΩ at 60 kHz against a ~2 Ω input [D]). Its balanced input suits the bifilar winding. ⚠ It is designed for air loops, so its LF corner and its **transformer-coupled output** are an unknown group delay that drifts with temperature [A]: buy it to compare, not as the reference. |

**Recommendation:** option 3 (or 2) with the OPA1656, because it is the board's part on a real PCB, and option 1 as a
same-day fallback. The LZ1AQ is worth having to answer "how good does a bought loop amp get" in LF-4, but not as the
timing reference.

### The CME6005: no I/Q either, and the whole chip class is the same

Source: doclib `CME6005-A8-1` [DS].
- **What it is:** a straight-through AM receiver for 40–120 kHz (WWVB, DCF77, JJY, MSF, HBG), 1.2–5 V, < 100 µA.
- **How it filters:** an **external high-Q resonant ferrite antenna** (Q 40–150 recommended) and a **crystal filter of
  about 10 Hz bandwidth**.
- **Outputs:** `TCO`/`TCON`, the demodulated time-code bits as logic, plus `DEM` and `PK`, which are the demodulator and
  AGC capacitor nodes.
- **No I/Q and no carrier phase**, and for timing it is the opposite of what we need. A 10 Hz crystal filter has a group
  delay of order 1/(π·10 Hz) ≈ 30 ms [D], and a Q 40–150 resonant antenna is exactly what the loopstick guide rules
  out (its delay drifts with temperature).
- **Lab use:** a cheap **AM-envelope presence detector** at 40–120 kHz. Unlike the ES100 it covers DCF77/MSF/JJY, which
  are almost certainly unreceivable from Chicago [A]. Fine to have around; it adds little beside the ES100 for WWVB.

**Similar chips** (searched 2026-10-08 [W]): **MAS6180/6181** (AM, 40–100 kHz), CME6005, and the ES100 (WWVB PM). They
are all built for microwatt radio-controlled clocks, so all of them end in a demodulated bit stream or decoded
registers. **None exposes samples or I/Q**, and the narrowband, high-Q front ends they depend on are disqualifying for
nanosecond timing anyway. **A general LF SDR will not come from this chip class.** It comes from a direct-sampling
receiver behind an untuned front end: the X310 LFRX on the bench, a bought SDR in the field.

### The Si5351 eval boards

They are not needed for the bench PoC, because the X310 is clocked by the GNSSDO+. They earn their place in two later
roles:
- **As the 27 MHz reference for the RX-888** (if repaired). A 25 MHz-crystal board makes 27 MHz with an **all-integer
  chain**: PLL ×27 = 675 MHz (in the 600–900 MHz VCO range), MultiSynth ÷25 = **27.000 MHz** [D]. That keeps clear of
  fractional-N PM (`comb-generator-options.md`). But a crystal board is **free-running**, not on the disciplined
  timebase, so the RX-888 would then be arm B. To be coherent it needs a disciplined reference, i.e. an Si5351**C**
  with CLKIN, or A2.
- **As a dongle 28.8 MHz source** for the external-clock dongle PoC (`hat-and-injector-architecture.md`, injector SDR
  clock).

### Winding Bob's rods (from `docs/reference/lf-loopstick-guide.md`)

**Construction rule first** (the guide's, and memory `vlf-loopstick-design`, which records that the resonant 60 mH
design was **abandoned**). Bob is winding from this text:
1. **Untuned.** Fit no resonating capacitor. Pick the turns for inductance, not for a resonance.
2. **ONE rod per axis.** The winding goes on a single rod; do not split it across two rods.
3. **E-field rejection, by one of two routes** (the guide's short version: *"balanced winding into a differential front
   end, or a gapped electrostatic screen"*):
   - (a) **bifilar on the one rod**, both halves wound together, feeding a **differential** TIA, i.e. two TIAs
     subtracted; or
   - (b) a **single winding under a gapped screen**: a foil or braid sleeve with a gap so it is not a shorted turn, the
     screen grounded at one end, feeding the single-ended TIA that rev 2.1 draws.

   The guide's first-version recommendation is **(b)**. Choose (a) only with the differential TIA.
4. **Leads.** With a bifilar winding, all four leads come out at the **centre**. **Return the centre leads along the
   rod's axis**, so the lead pair encloses no flux and adds no pickup of its own.
5. **Pie-wind in 3–5 sections, with Litz or fine enamelled wire.** That keeps self-capacitance down, and so keeps
   self-resonance ≥ 300 kHz.

- **Use the 16 × 200 mm rod as the primary.** Its length/diameter is 12.5, meeting the guide's ≥ 10. The 16 × 100 mm
  (6.25) has a lower effective permeability: use it as the second axis or a spare [D].
- **Target 5–10 mH, untuned, self-resonance ≥ 300 kHz**, measured on arrival. Material unknown: ideally MnZn [A].
- **Turns:** the guide's 200–350 is for a 10 mm rod. The 16 mm rods need fewer, but the rods' µ is unknown, so **wind
  ~100 turns, measure L, then scale N by √(L_target / L_measured)** [D], following the construction rule above
  (untuned, one rod, sectioned). For a bifilar winding, the L target applies to the full series winding, both halves
  in series.
- **Winding:** Litz or fine enamelled wire, pie-wound in 3–5 sections, to keep self-capacitance (and hence
  self-resonance) in check. Make it **bifilar on the one rod** if the balanced/differential front end is wanted, with
  the centre leads returned along the axis so they enclose no flux. Otherwise use a single winding plus a gapped
  electrostatic screen.

**Sources [W]:**
- [LZ1AQ, via Fallows](https://play.fallows.ca/wp/projects/electronics-projects/loop-amplifier-input-impedance-keeping-it-low)
  and [SWLing AAA-1C](https://swling.com/blog/tag/aaa-1c/);
- [TI DIP-ADAPTER-EVM](https://www.ti.com/tool/DIP-ADAPTER-EVM);
- [TI DIY amplifier EVMs (Mouser)](https://www.mouser.ca/ti-universal-diy-op-amp-development-tool);
- [MAS6180C vs ES100 (Universal-Solder)](https://www.universal-solder.ca/comparison-mas6180c-es100/);
- [MAS6180B datasheet](https://embedded.fel.cvut.cz/sites/default/files/kurzy/lpe/radioclock_dcf77/docs/MAS6180B1.pdf);
- CME6005 datasheet: [aitendo](http://aitendo3.sakura.ne.jp/aitendo_data/product_img/test/D606C/CME6005-A8-1.pdf).

## Prior art: open LF SDR / loop-amplifier designs (search 2026-10-08)

Bob asked whether anyone has published an open LF TIA + ADC, so we avoid reinventing it and pick up ideas. Everything
here is **[W]** (web) unless marked otherwise; nothing has been built or measured by us.

### 1. LWDO-SDR, the closest match: an open "long-wave disciplined oscillator + SDR" timing receiver

[github.com/romavis/lwdo-sdr-hw](https://github.com/romavis/lwdo-sdr-hw): KiCad 6 sources, schematic and PCB PDFs,
**Solderpad 2.1 / Apache-2.0**. Firmware: [lwdo-sdr-fw](https://github.com/romavis/lwdo-sdr-fw), MIT, last pushed
2025-03. Its stated purpose is *ours*: wide-band LF/VLF capture to 500 kHz, **for precise timekeeping**.

- **Front end, ×4 identical channels:** 50 Ω SMA, then a TVS, an LC low-pass at ~530 kHz, Schottky clamps, a **THS4521
  fully-differential amplifier** (single-ended to differential, 2nd-order low-pass at ~460 kHz), and an RC tank into the
  ADC.
- **ADC:** 2 × **AD7357**, each a dual simultaneous-sampling 14-bit SAR at 4.2 MS/s, so **4 synchronous channels**.
- **FPGA and transport:** an iCE40HX4K with an open toolchain (Yosys/nextpnr), and an FT2232H synchronous FIFO, USB 2.0
  at up to 40 MB/s, to a Pi or PC.
- **The idea worth taking: the ADC clock is a VCTCXO, steered and disciplined.**
  - The oscillator is a 20 MHz Connor-Winfield DOT050V (±50 ppb over 0–70 °C, ±10 ppm pull), steered by a **16-bit DAC**
    (DAC8551).
  - It is **disciplined in the FPGA by a DPLL to an external 1 PPS or a 1/2/5/10 MHz reference**, or to received radio
    signals.
  - That gives a sample clock **coherent with the reference by steering an oscillator, not by counting ticks**. So there
    is no 8 ns sawtooth, and it is a clean third way to do our "arm A" (`lf-sdr-poc-tests.md`), the same principle as A2.
- **It has no loop/TIA front end.** Its inputs are 50 Ω, expecting an active antenna, so our TIA would sit ahead of it.
- **Status:** rev 1.0 was "under test" in May 2022. The author writes that anyone wanting to build one should contact
  him for a modified iceprog. **It cannot be bought.** Building it means fabbing the KiCad design ourselves.
- **Its errata is a lesson for our own input buffers.** A clock-input buffer made of unbuffered LVCMOS inverters has
  ~40–50 dB of gain and chatters on slow or absent input. The fix was hysteresis (Schmitt action). The
  generator-agnostic injector input (`watermark-generator-renesas-alternative.md`) should use a Schmitt-input receiver.

### 2. vlfrx-tools (Paul Nicholson): arm B in open software, already proven

[abelian.org/vlfrx-tools](http://abelian.org/vlfrx-tools/) is an open-source VLF capture and analysis toolkit (Linux and
BSD). It **feeds a GPS PPS into a sound-card channel beside the signal** and uses it to calibrate both the sample rate
and the stream timestamp. That is our arm B at VLF/LF, in daily use by the natural-radio community. It also does
power-line hum tracking filters and sferic TOGA timing.

- Notes from users: an **RC network on the PPS input** shapes the pulse so that the right instant registers, and NTP
  steering the system clock to the PPS improves results ([EEVblog thread](https://www.eevblog.com/forum/rf-microwave/vlfrx-tools-interesting-program-also-might-be-useful-for-eclipse/?wap2)).
- **The ADC it is commonly used with: a USB audio interface.** The TAPR "VLF Audio Module for the Tangerine SDR" talk
  (KC3EEY, DCC 2020) cites the **Behringer UMC404HD** (Cirrus **CS4272**, 24-bit, 192 kHz) replacing a pro sound card
  in Paul Nicholson's station "as well or better".
- **For us:** at 192 kHz, Nyquist is 96 kHz, which covers **WWVB 60 and DCF77 77.5, not 100 kHz** (no eLoran in the US
  anyway). A ~$100 bought 24-bit digitizer, plus open software that already does PPS-in-band timing, is a cheap
  **second bench digitizer** to set beside the X310 LFRX. Our watermark adds the 6.4 kHz comb, which lies inside the
  audio band, unlike our RF comb.

### 3. Loop-amplifier designs: the TIA question, answered by others the same way

- **Klaus Betke, "A small LF loop antenna"** (10–150 kHz, usable to 600 kHz;
  [PDF](https://embdev.net/attachment/271805/smlloop.pdf)). He explains why a **very-low-input-impedance amplifier**
  flattens a loop's response, damps its self-resonance to Q ≪ 1 and makes it insensitive to the E-field: the same
  reasoning as our loopstick guide. He then *chose* a few-kΩ termination for sensitivity at > 70 kHz on an air loop.
  Useful, transferable details:
  - **power the preamp over the coax** (an L/C splitter), so the amplifier sits at the antenna;
  - **a series resistor at the op amp output** for stability into a long cable;
  - linear regulators (LM317/78xx) need **≥ 1000 µF at the input** to be quiet at LF/VLF;
  - op amps used: OP27, LT1028, LM833.
- **LZ1AQ AAA-1C** (already listed): a bought balanced, low-input-impedance loop amplifier.
- **Stanford AWESOME** (the most widely deployed research VLF receiver): loop → **input transformer** → LNA, 16-bit at
  100 kS/s, with **GPS time to 100 ns** encoded in the stream
  ([summary](https://solar-center.stanford.edu/sid/AWESOME/Goddard.pdf); front-end page at Stanford VLF). It is
  transformer-coupled rather than a TIA, and VLF (≤ 50 kHz), but it is the academic precedent for GPS-timed loop
  reception.
- **Hobby VLF projects, for reference only:**
  - [SA5NNN VLF-Receiver](https://github.com/SA5NNN/VLF-Receiver) (KiCad, 17.2 kHz SAQ);
  - [g0fcu ARM-radio](https://github.com/g0fcu/ARM-radio) (STM32 direct-sampling VLF/LF);
  - [DhimanSarkar ELF-VLF preamp](https://github.com/DhimanSarkar/ELF-VLF-Signal-Receiver);
  - [au-chrismor vlf-sdr](https://github.com/au-chrismor/vlf-sdr).

### What this changes [D]

1. **The bench chain stands** (rod → NE5532 TIA → X310 LFRX). Borrow Betke's **phantom power over the coax** later, so
   the TIA can live at the rod and the lead-capacitance limit (`lf-tia-bench-build.md`) stops mattering.
2. **Add a cheap second digitizer: a 192 kHz USB audio interface (UMC404HD class) plus vlfrx-tools.** It exercises arm B
   with independent, mature open software, at the cost of the 96 kHz Nyquist limit.
3. **If the project ever builds its own LF ADC, start from LWDO-SDR, not from scratch.** It provides the
   FDA + low-pass + AD7357 chain, the FPGA/FT2232H transport and, above all, a **disciplined VCTCXO sample clock**.
   Prepend our TIA and injection. Its 2022 status means "a design to fab and finish", not a product. Its author may
   welcome a second builder.
4. **Its VCTCXO-disciplined clock is the LF analogue of A2.** Both steer an oscillator rather than count PHC ticks. That
   is one more argument that the node's clean timebase should be an *oscillator* that everything derives from. It is an
   argument, not a decision.

## ES100 go/no-go on clkPoC3 (Hardy, 2026-10-31; Bob: "the dev kit with rods ... try it on clkPoC3")

**The question:** does WWVB decode at FoB0 at all, with the kit's two 60 kHz rods, and at what hours? It is a go/no-go,
not a timing measurement (the ES100's second marker is specified only within ±100 ms [DS]). Better hosting can come
later.

**Host: clkPoC3** (a Pi 4 [A, from PePPAR-Fix's record]). Bob is bringing it back online. Before wiring:
- confirm I²C bus 1 is enabled (`/dev/i2c-1`);
- confirm nothing else uses GPIO2/3/17/27 (`pinctrl get 2,3,17,27`; `gpioinfo` shows no consumer);
- confirm no HAT occupies the header.

Change nothing else on the host.

**Wiring:** the dev kit's ES100-MOD carrier, bypassing the kit's ATmega and its 5 V level shifter. All signals are
3.3 V, and the module is not 5 V tolerant [DS].

| ES100-MOD | Pi 40-pin header |
|---|---|
| VDD | pin 1, 3.3 V (8 mA receiving, 28 mA processing, 0.1 µA with EN low [DS]) |
| GND | pin 6 |
| SDA | pin 3 (GPIO2) |
| SCL | pin 5 (GPIO3) |
| EN | pin 11 (GPIO17); the script holds it LOW when idle |
| IRQ- | pin 13 (GPIO27); input with pull-up |

- The Pi's on-board I²C pull-ups suffice. Leave the module's own unfitted, as the kit document says.
- The datasheet asks for a **dedicated** I²C bus. The script reads nothing while a reception runs.

**Antennas, which matter more than the wiring:**
- Mount the two rods horizontal and at 90° to each other; the chip toggles between its inputs.
- Keep them **≥ 2 m** from the Pi, its supply, monitors, LED lights and the X310. Switching supplies swamp 60 kHz.
- If the rods must be far away, mount the carrier beside them, keep the antenna leads short, and run a few metres of
  cable to the Pi with I²C slowed (`dtparam=i2c_arm_baudrate=20000`).

**Software:** `tools/es100.py`.
- `--help` and `--selftest` touch no hardware.
- `es100.py probe` checks the module answers: EN high, read Device ID and Status, EN low.
- `es100.py run --loop` runs full 1-minute-frame receptions back to back (~134 s each; the module retries on its own).
  Each attempt writes one JSON line to `~/es100/es100-<UTC date>.jsonl`: the raw registers, RX_OK, the antenna, the
  decoded UTC and leap-second warning, and the host-clock time of the IRQ- edge, as `offset_ms`. The host clock's
  discipline is recorded at start.
- No pip packages are needed: I²C goes through `/dev/i2c-N`, and GPIO through python3-gpiod (v1 or v2) or `pinctrl`.

**Expectation [A]:** Chicago is ~1,400 km from Fort Collins, so night reception is the likely window and daytime is
marginal. Run overnight first.

**Go / no-go:**
- *Go:* RX_OK on either antenna in any night, with a decoded UTC matching the host clock to within one second.
- *No-go:* no RX_OK all night, which says nothing yet about the rods or siting. Retry with the rods moved before
  calling WWVB absent at FoB0; "absent" needs its bound (`negatives-need-their-bound`).

**Bench state:** connecting the module is a receiver on a host, so whoever is there sends a change notice. clkPoC3 is
not a BBG measurement host, and the module shares no RF chain with the watermark.

## London, 2026-12-06 to 12-12: an LF kit from bought parts (Hardy, 2026-11-27, for Bob)

Bob: a week in London; VHF and UHF observations wanted, **eLoran at LF the top priority**; no time for a custom LF SDR.
He asked for a USB acquisition device at ≥ 200 kS/s, an off-the-shelf TIA, or a complete LF SDR. Desk answer; nothing
here is measured. **[W]** = web search 2026-11-27, **[D]** derived, **[A]** assumed.

**Sample rate first [D]:** eLoran occupies 90–110 kHz, so 200 kS/s of *real* samples is too slow (Nyquist 100 kHz cuts
the band in half). It needs ≥ ~250 kS/s real, or an I/Q receiver tuned to 100 kHz with ≥ ~50 kHz of bandwidth.

**1. The complete LF SDR is already owned: the RSPduo.** 1 kHz–2 GHz, two tuners [W, vendor]. Its **Hi-Z port is
balanced, 1 kΩ, 1 kHz–30 MHz** [W, datasheet by search]. One tuner can sit on 100 kHz while the other does VHF/UHF, so
one box covers the trip. It runs on a Pi (closed vendor API; brought up on NewHat, `rspduo-bringup-newhat`).
- **A rod may need no TIA into that port [D].** An untuned winding into a low resistance is flat above R/(2πL): a 7 mH
  rod into 1 kΩ corners at ~23 kHz, so 60–110 kHz is in the flat region. Gain then comes from the RSP's own LNA.
  Sensitivity is the unknown.
- **Unmeasured by us below 1 MHz.** Test at FoB0 before packing: rod → Hi-Z, look for WWVB 60 kHz and for the 6.4 kHz
  LF comb injected by a turn of wire.

**2. Worth buying as the second receiver: Airspy HF+ Discovery** (~$170 [A]; 0.5 kHz–31 MHz, open driver; shortlist
above). The best LF dynamic range of the small receivers, and a hedge if the RSPduo is poor at 100 kHz.

**3. A USB audio-class ADC: possible, not the first choice.** The **E1DA Cosmos ADC** samples to 384 kHz ($159 [W]),
giving 192 kHz of bandwidth: eLoran, MSF 60, DCF77 77.5 and TDF 162 kHz. Linux class-compliant operation was **not
confirmed** [W], delivery before 12-06 is unchecked, and it still needs an amplifier ahead of it.

**4. An off-the-shelf TIA.** Lab transimpedance amplifiers exist but are priced as instruments [A]. The bought
equivalent of "TIA + loop" is an **active loop amplifier**: the LZ1AQ AAA-1C (table above; ships from Bulgaria, so
delivery is the risk) or a UK maker's, ordered to a London address. A PA0RDT-style **mini-whip** is cheap and
everywhere, but it is an E-field probe and picks up indoor noise; it wants to be outdoors. `lf-tia-bench-build.md` is
still the same-day build if the rod needs gain.

**Before the trip, at no cost:**
- **Confirm Anthorn is on the air.** Sources describe the Anthorn eLoran transmitter as in continuous operation for
  timing, with a national programme due to replace it (initial capability before 2028) [W]. None confirms December
  2026. A public KiwiSDR in the UK tuned to 100 kHz settles it (`docs/reference/kiwisdr-capture-notes.md`).
- **Decide what "observation" means**, because it sets the kit. *Detect and record* needs a receiver, an antenna and a
  laptop. *Timing against UTC via GPS* needs a GNSS-disciplined reference and a watermark in the samples (the RSPduo
  and the Airspy have no sample timestamps), i.e. a travelling BBG clock, and eLoran cycle identification
  (`docs/reference/eloran-signal-spec.md`).
- Record raw I/Q to an SSD or RAM, never a Pi's SD card (`sd-write-budget.md`).

Sources [W]: [SDRplay RSPduo datasheet](https://www.sdrplay.com/docs/RSPduoDatasheetV0.5.pdf);
[E1DA Cosmos ADC](https://www.linsoul.com/products/e1da-cosmos-adc);
[Inside GNSS on the UK eLoran programme](https://insidegnss.com/uk-moving-ahead-wants-input-on-eloran-program/);
[Anthorn Radio Station](https://en.wikipedia.org/wiki/Anthorn_VLF_transmitter).

*Added 2026-11-28, for the London kit:* **any USB-streaming receiver beside the rod is expected to put lines at multiples
of 8 kHz into the eLoran band** (88, 96, 104 kHz; injector row I-LF-11; measured on MadHat's bench at +20 to +32 dB at
88–96 kHz). Their exact frequencies follow that host's USB clock. So in London: the rod as far from the laptop or Pi and
its USB cables as the lead allows; a first capture read for the 8 kHz ladder before anything else; the rod moved away to
see whether the ladder falls (radiated) or stays (conducted); and ferrite clamp-on chokes for the USB leads in the bag.
Stable, narrow lines can be notched in software, but a Loran pulse is 20 kHz wide and its cycle identification is the
measurement, so removing them at the source comes first.

## Coupling the watermark into a rod on the RSPduo's Hi-Z port (Bob's question, 2026-11-29)

For the RSPduo that stays in London, probably with an uncapped (self-resonant) rod on P and N. **Recommendation [D]: do
not build a resistive combiner at the terminals. Put a coupling turn on the rod.**

**Why not at the terminals.** The technique's one rule is that everything after the injection point is shared by signal
and watermark. A station's signal is an EMF *in series with* the rod's winding, so it reaches the receiver through the
divider 1 kΩ / (1 kΩ + Z_rod). A current fed into the P/N node sees the rod as a *shunt*, Z_rod ∥ 1 kΩ. Those are two
different transfer functions of the same rod, so the rod's delay, which is the largest and most temperature-sensitive
delay in the chain near its self-resonance, would not cancel. A combiner there also unbalances a balanced input and
ties the clock host's ground to the receiver's input, which is one of the two candidate paths for the USB microframe
ladder (I-LF-11).

**What to do instead: one or two turns of insulated wire wound on the rod itself, fed with the watermark current.** The
turn induces an EMF in the main winding that is in series with the signal's EMF, so the two share the rod, the lead and
the receiver exactly. It is balanced, isolated (no ground connection), and fixed in place, where a loose wire beside
the rod (Survey's 6 cm wire of 11-28, which already showed the PPS in the rod's samples) moves when anything is
bumped. If a wired injection is ever needed, the equivalent is a *series* injection: a few ohms in one rod lead, driven
through a small isolating transformer.

**A first recipe, to be tried at FoB0 before the trip [A values]:**
- 2 turns, taped or heat-shrunk at a marked position on the rod; a twisted pair back to the source.
- **A resistor in series at the source end**, 1 kΩ to start (3.3 mA from a 3.3 V edge), so the cable is driven from a
  defined impedance and is not a bare stub on a PPS output. ~~The unterminated wire on the distribution amplifier's port
  3 is the suspect for a +300 ns shift on another port (the lead, 11-28, under test)~~ *(Withdrawn: that theory was
  dropped on 11-28. The +100, +300 and −900 ns steps were the X310's reference loop slipping whole 10 MHz cycles when a
  loose reference connector at the X310 was disturbed; none in 4,452 captures since it was tightened. The lead,
  12-02. The series resistor is still good practice, on general grounds [D], with no measured fault behind it.)*
  Rev A's rule is one driver
  and one series resistor per branch.
- **Its own buffered output, not a tee from the reference PPS.**
- Set the resistor so the edge peaks at 10–30 % of the receiver's full scale: read the peak, not the rms.
- Record the turns, the position, the resistor and the cable length with every capture.

**What the watermark is at LF.** The PPS edge alone may be enough: through an untuned rod it is a wideband impulse once
a second, i.e. the chain's impulse response, in the same samples as the eLoran pulses. A comb adds a continuous phase
and rate reference between edges; at LF the 32 kHz comb gives only its 32 and 96 kHz lines, so the 6.4 kHz LF comb
(odd harmonics at 83.2, 96.0 and 108.8 kHz: **two inside the 90–110 kHz eLoran band and one just below it**; corrected 2026-12-02, this said "across the eLoran band") is the one that helps, and it needs a second
periodic output on the clock's NIC. **Unmeasured:** whether the receiver's front end stays linear on the edge's
impulse, and how precisely one edge can be located at this bandwidth; both are an evening's captures at FoB0.

## London kit and pre-trip checks (Hardy, 2026-11-29; Bob's decisions of 11-27 to 11-29)

**Decided by Bob:** the goal is **eLoran timing against GNSS**; the clock is built like FoB1's, so **a disciplined
network card supplies the PPS and the comb**; the LF receiver is the **RSPduo on its Hi-Z port**, which stays in London
afterwards; loopsticks arrive uncapped, with a capacitor assortment. The Airspy order has no shipping date, so nothing
below depends on it.

**The kit, by function** (FoB1's clock plus an LF path):

| function | part | note |
|---|---|---|
| clock | Pi 5, I210-T1 card, GNSS receiver and antenna, as at FoB1; bbgld | its own SD-write budget and RAM spool apply (`sd-write-budget.md`) |
| watermark source | the card's SDP0 (PPS) and SDP1 (32 kHz comb), through the interim injector parts | RULE 2 then RULE 1 at every start: establish both pins, then prove them from the RF |
| VHF/UHF | the dongles and antennas chosen for the trip | Survey's and the lead's choice, not covered here |
| LF receiver | RSPduo, "Tuner 1 Hi-Z", SDRplay API on the Pi | brought up on NewHat and MadHat before; one holder at a time |
| LF antenna | an uncapped rod on P and N by twisted pair, GND empty | measure each rod's inductance before leaving if possible |
| **LF watermark coupling** | **2 turns on the rod**, fed from a buffered copy of the PPS (and of the comb) through a series resistor at the source end | section above; the resistor is set at FoB0 so the edge peaks at 10–30 % of full scale |
| USB hygiene | clamp-on ferrites for every USB lead; the rod and its pair kept away from them | I-LF-11 |
| spares | resistor and capacitor assortments, twisted pair, tape, a 50 Ω load for any port left open | |

**What the watermark gives at LF with FoB1's settings [D].** The card has the PPS and one periodic output besides
[A: two periodic-output channels on the i210, from memory; check before relying on it]. With the comb at 32 kHz, its
odd harmonics in the LF band are **32 and 96 kHz only**: one line inside the eLoran band. So at LF the **PPS edge is the
main time mark** and the 96 kHz line is a single phase reference; a group delay across 90–110 kHz cannot come from one
line. Changing the comb to 6.4 kHz would put lines at 83.2, 96.0 and 108.8 kHz (two inside the band, one just below), but it changes the VHF/UHF comb the
rest of the clock is validated on, so it is not proposed for this trip.
*Added 2026-12-02:* where the comb comes from an integer divider whose duty is exact only for an even divisor
(`watermark-generator-renesas-alternative.md`), **6,250 Hz is the choice we would make in place of 6,400 Hz**: its period
is 160 µs, which divides one second, and its odd harmonics at 81.25, 93.75 and 106.25 kHz put two lines inside
the 90 to 110 kHz eLoran band and one just below it [D]. 6.4 kHz stays right for the i210, whose realizable set it belongs to.

⚠ **The comb's LF lines sit beside the USB microframe ladder's.** On MadHat's bench the ladder has lines at 32 and
96 kHz on a scale 53.65 ppm low, i.e. about 1.7 Hz and 5.2 Hz below the comb's own 32.000 and 96.000 kHz [D from the
lead's measured scale]. In London the offset will be whatever that Pi's USB clock is. So **identify the comb line by its
frequency on the GNSS scale, in bins of 1 Hz or finer, never by "the strong line at 96 kHz"**; a capture shorter than
about a second cannot separate them. And expect the ladder's 88 and 104 kHz lines inside the eLoran band.

**Before leaving, at FoB0, in this order** (each is one evening on MadHat's RSPduo, under its lock, after Survey's
series ends 15:00Z 11-30):
1. **The coupling turn:** PPS through 1 kΩ into 2 turns on the rod. Is the edge in the samples, where does it peak, is
   the front end linear on it (peak, and the spectrum around the edge for intermodulation)?
2. **An uncapped rod at 100 kHz:** the noise floor's shape from 20 to 200 kHz (is it flat where the R/L corner says?),
   and the ladder's lines at 88, 96 and 104 kHz with the rod near and far from the USB cables.
3. **The comb through the same turn:** the 32 and 96 kHz lines located on the GNSS scale beside the ladder's.
4. **Edge precision:** the scatter of the PPS edge's fitted position over a few hundred seconds at this bandwidth. That
   number bounds what "timing against GNSS" can mean at LF before any eLoran pulse is involved.
5. A dress rehearsal of eLoran processing on a recording from a public UK receiver is **not** a substitute for the
   cycle-identification step, which needs bandwidth those recordings lack; it only checks the pulse-train fold
   (`2026-11-27-anthorn-eloran-on-air-via-a-uk-kiwisdr.md`).

**Not solved here:** eLoran cycle identification itself (`docs/reference/eloran-signal-spec.md`), and the receiver's
sample rate and bandwidth choice for it on the RSPduo.

*Results, 2026-12-02 (the pre-trip session on MadHat):* checks 1 and 4 above are done on a tuned rod, checks 2 and 3 are
not. The PPS through two turns needs **50 dB of pad** to keep the RSPduo linear, and one edge then times to about
300 ns ([2026-12-02-pps-into-a-rod-by-two-turns.md](../measurements/2026-12-02-pps-into-a-rod-by-two-turns.md)). The
USB ladder **enters through the RSPduo, not the rod**, so moving the rod will not remove it, and no cable of eight
did; plan on software notches, and take a short cable in the rooftop enclosure without expecting it to help
([2026-12-02-usb-ladder-enters-through-the-rspduo.md](../measurements/2026-12-02-usb-ladder-enters-through-the-rspduo.md)).
Bob's plan as of 12-01: the London node is a **weatherproof rooftop enclosure left on site**, as NewHat was at FoB1.
Keep the RSPduo's unused 50 Ω port terminated. Still open for the kit: the untuned-rod look at 100 kHz, the comb
through the turns, a high-speed USB isolator or powered hub, and a rod that works from inside or beside a compact box.

*Added 2026-12-03, for the London roof (the lead's point):* the RJ-45 arrestor on the PoE feed protects the indoor side
only if its ground is a real one: the building's protective earth, or a ground rod bonded to it. A ground to a vent pipe,
a railing or roof sheeting that is not bonded to the building's earth can make the arrestor itself the path a strike takes
toward the indoor equipment. **Check what earth is available on that roof before the trip**, and plan the wire: short
and heavy, from the arrestor to that earth, with the enclosure and coax shields bonded at the same point.

*Added 2026-12-03, LonSky's clock (Bob's go for all four fixes):* fake-hwclock installed (restore checked at a reboot:
17 s, stepped at 47 s), twelve NTS servers from several European operators with `minsane 3` kept, and an RTC cell:
**CR2032, charging disabled** (no `dtparam=rtc_bbat_vchg` in config.txt, deliberately: a primary cell must not be
trickle-charged; do not "fix" this). A GNSS time source at boot was proposed by the lead and is NOT done without Bob's word.
`host-commissioning.md` §5b.

*Added 2026-12-04, the rod's orientation (Hardy; Bob at the bench):* MEASURED on MadHat's RSPduo, Tuner 1 Hi-Z, our FoB0
rod with the two-turn PPS feed (10 kΩ at the DA end, its own cable), 75 kHz, 250 kS/s, IFGR 40, three 8 s captures per
state, edges blanked; each line's peak over its ±200–600 Hz neighbours, 3.8 Hz bins (files `/exp/hardy/lf-session-20261202/`,
`pos1_*`, `pos2ns_*`; script `rodpos.py`):

| rod (same spot, ~2 m from the bench electronics) | WWVB 60 kHz over neighbours | NAA 24.0 kHz | NML 25.2 kHz (line level) | floor 90–100 kHz | PPS edge |
|---|---|---|---|---|---|
| axis east–west, 14:02Z | 0.7–0.8 dB | 10.7–11.3 dB | −4.3 to −6.7 dB | about −11.8 dB | 0.076–0.081 |
| **axis north–south, 14:05Z** | **6.8–7.1 dB** | **12.7–13.5 dB** | −2.6 to −3.1 dB | about −10.4 dB | 0.073–0.085 |

- **North–south is the better axis here**, as Bob expected: WWVB +6 dB over its neighbours (received line about +8.5 dB),
  well after local sunrise; NAA +2 dB; NML's line +3 dB (its margin about unchanged, the floor rising about 1.4 dB). That
  is the rod's broadside rule: best with its axis at right angles to the arrival direction, and WWVB (Colorado) and NAA
  (Maine) arrive from roughly west and east. **The PPS did not move**, so the turns stayed put: the check that each move
  changed only the antenna.
- **An earlier session read east–west as better for WWVB. Treat that as CONFOUNDED**, not as a result: it was taken at a
  different time of night while WWVB was fading, with the 6 cm PPS wire and the shared-jacket drive pair (now known to
  couple the PPS into the Hi-Z leads, see `watermark-v1-passive-board.md`, LF feed) still present, and the rod handled
  between captures. A clean repeat at night with the rod north–south would settle it.
- **Moving the rod away from a metal window frame** (same direction, 14:02Z against 13:52Z) changed nothing beyond the
  capture-to-capture scatter: NAA's line within 0.5 dB.
- WWVB earlier the same morning, axis east–west, around sunrise: 0–6 dB; on 12-02 at 03:20Z: 15.5 dB.

**For London [D; great-circle bearings from central London to the transmitters' published sites, CHECKED by Survey 12-04; response taken as \|sin(bearing − axis)\|]:** one rod, well aimed, covers the
time stations; two need not be combined.

| station | from London, roughly | best rod axis | with the axis at about 40° (NE–SW) |
|---|---|---|---|
| MSF 60 kHz and eLoran 100 kHz (and GQD 19.6 kHz), Anthorn | north-northwest, 332° | 62° | −0.7 dB |
| DCF77 77.5 kHz, Mainflingen | east, 101° | 11° | −1.2 dB |
| ALS162 162 kHz, Allouis | south-southeast, 160° | 70° | −1.2 dB |

- **Axis about 40° (NE–SW): all three within about 1.2 dB of their best**, and 40° is the axis that maximises the worst of the three (Survey's scan of 0–180°). Record the rod, its length, its axis and the
  feed resistor with every capture. **Privacy (Caleb):** record the London site's rod axis only to the nearest 10–20°, and never
  a bearing measured from the site to a transmitter: these bearings are from central London, a public reference point, but
  three precise bearings from the site itself would triangulate a residence (a withheld class).
- **Two crossed rods summed in series or parallel do NOT give an all-round pattern:** the sum is one figure-eight aimed
  between them, with nulls, i.e. the same as rotating one rod. An all-round pattern needs a 90° phase shift between the
  rods, feasible at one frequency and hard across 60–162 kHz.
- **If two rods go up anyway** (to compare, or as a spare): **switch, do not sum.** A relay the Pi drives on a schedule,
  like the RSPduo's own Hi-Z/Tuner 2 schedule, with the unselected rod left open; cross the rods at their centres so they
  barely couple; put the two-turn PPS windings of both rods **in series** so one feed resistor sets the same current in
  both, and record which rod was selected (their couplings differ). The RSPduo cannot take both at once: its Hi-Z input
  is on one tuner, and in dual-tuner mode through Soapy the Hi-Z input does not reach the capture (Survey).

*Added 2026-12-06, choosing among the London rods by LENGTH (Hardy, for Bob; all [D] or [A], nothing here is measured):*
the rods waiting in London are 20 mm in diameter, 5, 10, 15 or 20 cm long, all with the same winding (one 0.1 mm wire),
MMCX output.

**What length does.** A rod concentrates the field through its winding by an effective permeability set almost entirely
by its length-to-diameter ratio, not by the ferrite grade (prolate-ellipsoid demagnetizing factor; winding near the
middle; the same figures to 10 % for a material permeability of 400 or 2000):

| length | length / diameter | effective permeability | open-circuit signal against the 5 cm rod |
|---|---|---|---|
| 5 cm | 2.5 | about 7 | 0 dB |
| 10 cm | 5 | about 17 | +7.5 dB |
| 15 cm | 7.5 | about 30 | +12 dB |
| 20 cm | 10 | about 45 | +16 dB |

A winding spread along the whole rod gets somewhat less than these.

**Three things that qualify the gain:**

1. **The receiver's input loads the winding.** The RSPduo's Hi-Z input is about 1 kΩ [A: Survey's and my recollection of the vendor's specification, "1 kΩ balanced"; not checked against a cached datasheet], and the winding's
   inductance rises with the same effective permeability as its signal. Where the winding's reactance exceeds the load,
   the output stops growing with rod length (the signal and the inductance cancel); a longer rod then mostly extends the
   flat response downward in frequency. How much of the 16 dB survives depends on the windings' inductance, which is not
   known.
2. **Self-resonance.** More inductance on the same winding lowers the frequency at which it resonates with its own
   capacitance and the lead's (roughly 100 pF per metre of MMCX lead [A]). A resonance inside 60–162 kHz peaks the
   response there, rolls it off above, and makes the delay through the rod change steeply near it, which matters for
   timing. The longest rod is the most at risk. Keep the lead short. We have met this already: rod A at FoB0 shows a tuning hump at 58–65 kHz (12-02), on the
   rod the WWVB timing used.
3. **Outside noise grows with the signal.** Atmospheric noise and nearby magnetic interference rise by the same factor,
   so a longer rod buys nothing against them.

**Where length does pay:** against anything that does NOT come through the rod. The USB 8 kHz ladder (lines at 96 and
104 kHz, inside the eLoran band) enters through the RSPduo, not the rod [M, 12-02], and conducted supply noise would be
the same (the floor was 4 dB higher on PoE on 12-05). Every dB of rod signal is a dB against those.

**Side effects of a longer rod:** the two-turn PPS coupling rises with it (the same ferrite), so repeat the 10 dB
resistor step on the rod chosen; and it needs more clearance from metal.

**Choose on site, about ten minutes:** each rod in the same place, on the same axis, on the same short lead: read MSF's
level, the floor, and the USB lines at 96 and 104 kHz; look across 30–200 kHz for a resonance peak. **Take the longest
rod with no resonance in the band** (start with the 20 cm; the 15 cm is the likely fallback). The sweep is ALSO the test
for a fitted resonating capacitor (the listing's "Frequency support: 100KHz" may mean one, or only a recommended band): a
sharp peak, with a Q well above an untuned winding's. **Between two rods with similar signal, the FLATTER one wins over
the louder one for timing** (Survey): use the PPS edge's width, or the delay at 60 kHz, as the tie-breaker. **Record which
rod, and redo BOTH calibrations whenever the rod is changed:** the 10 dB resistor step, and the PPS polarity that marks
the on-time edge (it is per rod and per winding sense); the rod's delay near any resonance enters every LF time.

**Placement near metal [D, standard behaviour; one FoB0 data point]:** any conducting metal pushes the field away
(a rod pointing at a large sheet loses most of its signal; one lying parallel to it can still work); steel also draws
the field in and is lossy, so it is the worse neighbour; a closed metal loop (a window frame, a railing, the rim of a
metal box) acts as a shorted turn and carries building noise to the rod, whatever the metal. An aluminium box a
millimetre thick is a complete shield at these frequencies (skin depth about 0.3 mm at 60–100 kHz). So: a rod length
clear of small metal parts and several of large ones; plastic mounting, no bolt or bracket along the rod; never inside a
metal box. At FoB0 on 12-04, moving the rod away from a metal window frame changed NAA by less than 0.5 dB: one position,
not a rule. On a roof the noisy things (the Pi, the PoE cable and splitter, USB leads) matter more than passive metal:
keep the rod and its lead away from them, and judge each position by MSF's level over the floor.
