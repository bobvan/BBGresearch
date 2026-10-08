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
