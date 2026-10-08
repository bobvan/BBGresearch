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
