# Published GNSS timing-delay calibrations we could adopt as a transfer standard (2026-10-11)

**Caleb.** *Confidence: a literature search (a delegated search plus spot checks), not a measurement. Each number is
marked **M** (read from a primary document), **D** (the authors derived it by subtraction) or **A** (assumed). The URLs
are the record.*

**Question (Bob, 10-11).** Píriz (GMV) published delays for a Harxon CHX600A + u-blox F9T chain, but the CHX600A has been
hard to buy. Is there a published, calibrated antenna+receiver combination we could replicate instead, preferably with a
receiver we have (ZED-F9T, Leica GRX1200 GG Pro, Trimble NetRS)? Above all: is there a calibrated result *without* the
Harxon but *with* one of our receivers?

## Answer: no

No published calibrated result uses one of our receivers without the Harxon CHX600A.
- The only published F9T chain delay is Píriz's, and it uses the CHX600A.
- No delay was found for the GRX1200, the NetRS or its NetR5/R8/R9 relatives, or the ZED-X20P.

**Bound of that negative:**
- **BIPM GNSS calibration archive** (`webtai.bipm.org/ftp/pub/tai/publication/gnss-calibration/`): all 251 PDFs (group 1
  2014–2025, group 2 2013–2026, the absolute and other sections), text-extracted and grepped.
  - Leica appears there only as **antennas** (AR20, AR25). Trimble appears nowhere.
  - Scanned-image PDFs, and BIPM memos from before 2013, are not covered.
- **CCTF:** the 2006 list of geodetic receivers used for TAI, and the 2024 WG-GNSS proceedings.
- **Open web and literature search.**

## What is published

**Píriz, F9T + Harxon CHX600A** (GMV, LinkedIn, not peer reviewed):

| when | result | source |
|---|---|---|
| Aug 2019, GPS | chain **95.9 ns** (24 h), 95.0 ns (4 d) **M**; split antenna 16 + 10 m cable 52 + **F9T 28 ns**. The 28 ns is **D**, and the antenna's 16 ns has no stated method or uncertainty | [part 2](https://www.linkedin.com/pulse/testing-new-ublox-f9t-part-2-ricardo-p%C3%ADriz) |
| Dec 2019, 1 week, GPS L1/L2 | **93.9 ns**, day-to-day 0.3 ns (1σ), overall uncertainty "normally 1–2 ns"; relative method (counter on the PPS minus a calibrated receiver's CGGTTS) | [calibrating mass-market receivers](https://www.linkedin.com/pulse/calibrating-mass-market-gnss-timing-receivers-ricardo-p%C3%ADriz) |
| Galileo | GPS+Galileo 94.5 ns, Galileo-only 113 ns **M** | [adding Galileo](https://www.linkedin.com/pulse/ublox-f9t-adding-galileo-ricardo-p%C3%ADriz) |

*Derived:* Píriz attributes the ~18 ns Galileo gap to UTC(USNO) against European UTC. A receiver inter-system bias is a
more likely contributor; our inference.

**Píriz, Garbin, Díaz & Defraigne, "Scalable, Traceable Time for Datacenters Using GNSS and White Rabbit"**
([Inside GNSS, Feb 2019](https://insidegnss.com/?p=179994)).
- ⚠ **It is NOT about the F9T.** PePPAR-Fix's calibration plan already warns not to conflate the two.
- **Absolute golden chain (AKAL, ~1 ns):** a Septentrio PolaRx5TR on a Leica AR20.
- **Relatively calibrated chain:** a **u-blox LEA-M8F on a Tallysman TW2710**. Chain total 90 ns, matching PTB's 2017
  calibration of **90.3 ± 2.5 ns** **M**; receiver 68 ns **M**; antenna 22 ns **D**.

**Absolute antenna code-group delays at L1**, from anechoic chamber plus VNA (BIPM `absolute/` section, **M**):

| antenna (unit) | who, when | L1 | L2 | uncertainty |
|---|---|---|---|---|
| Leica AR20 (20146022) | GMV/ESTEC AKAL, 2018 | 23.42 ns at ARP | 19.90 ns | ~0.5 ns |
| Leica AR20 (22282006) | CNES, 2021 | 26.04 ns | — | 0.33 ns |
| NovAtel GNSS-750 (ESA) | AKAL, 2018 | 20.72 ns | 18.01 ns | — |
| NovAtel GNSS-750 (NIST) | ESTEC, 2019 | 19.61 ns | 17.98 ns | ~0.47 ns |
| SEPCHOKE_B3E6 | ESTEC, 2019 | 20.52 ns | 17.55 ns | — |
| SEPCHOKE_B3E6 | CNES, 2021 | 22.32 ns | — | — |

**Not found:** the CHX600A beyond Píriz's 16 ns, Harxon HX-CSX601A, SparkFun SPK6618H (UFO1), Tallysman beyond the derived
22 ns, Trimble Zephyr, Leica AX1202/AR10, and u-blox ANN-MB.
- ⚠ **UFO1's NGS calibration does not help.** NGS ANTEX gives carrier-phase PCO/PCV only and has no code group delay.
- Harxon datasheets give only the group-delay *ripple*: <15 ns for the CHX600A, <5 ns for the CSX601A.

## Why our two geodetic receivers are poor transfer standards

**The 1PPS problem.**
- Defraigne (ROB) classes "classical geodetic receivers" as having an internal clock "synchronized within 1 µs of GPS
  time". Their output is "very demanding for time transfer (many delays to be determined)" unless the 1PPS represents the
  internal clock.
  ([ICG 2010 talk](https://indico.in2p3.fr/event/23886/contributions/93610/attachments/63217/86887/Requirements%20on%20GNSS%20Receivers%20from%20the%20perspective%20of%20Timing%20Applications.pdf))
- PePPAR-Fix's zero-baseline plan assumes "the GRX1200's internal PPS delay is published in its specifications". This
  search found no such figure.

**GRX1200: external reference.**
[IGSMAIL-5799](https://lists.igs.org/pipermail/igsmail/2008/007170.html) (2008): GRX1200GG Pro units at H-maser IGS stations
were not actually slaving to the external frequency standard until firmware 6.0. The fix also needs a manual RX-controller
step.

**NetRS:**
- A PPP comparison found it unsuitable for time transfer: clock RMS ~6 ns, against ~2 ns for a TTS-4.
  ([ResearchGate](https://www.researchgate.net/publication/258488098_Time_Transfer_Realized_by_PPP_Technique_for_Trimble_Netrs_and_TTS-4_Receivers))
- Where it appears in F9T comparisons, it is an *uncalibrated* reference:
  [Doršic, MSR 2024](https://journals.savba.sk/index.php/msr/article/view/2090) and
  [N8UR, TAPR 2020](https://hamsci.org/sites/default/files/publications/2020_TAPR_DCC/N8UR_GPS_Evaluation_August2020.pdf).

## Transferability: how much a published number is worth to us

- **Same antenna model, two labs:** the two AR20s read 23.4 and 26.0 ns. *Derived:* expect a ~2–3 ns unit and lab spread
  for one model. That rests on two points.
- **Code dependence:** in calibrated chains L2 − L1 runs about −1 to −5 ns. A delay figure is valid only for its own signal
  set; Píriz's is GPS L1/L2.
- **The F9T:** there are no published unit-to-unit or firmware data.
  - u-blox's integration manual (UBX-21040375 R04) recommends calibrating *each* setup across GNSS modes and temperature.
  - *Assumed:* adopting a 2019-firmware 28 ns on TIM 2.20/2.25 carries an unbounded firmware term. Budget at least several
    ns.

## Ranked options

1. **Replicate Píriz's F9T + CHX600A** if the antenna can be found. Measure our own cable, adopt antenna 16 + F9T 28 ns.
   Realistic uncertainty **≥3–5 ns**: LinkedIn-only, an antenna figure with no method, and different firmware.
2. **Buy an absolutely calibrated antenna model** (Leica AR20 or NovAtel GNSS-750) and adopt its published L1 delay with a
   ~2–3 ns unit spread. The F9T's own delay still has to be borrowed (28 ns, Píriz) or measured.
3. **F9T + Tallysman TW2710, L1 only,** adopting the derived 22 ns antenna delay. This still needs the F9T's L1-only delay,
   which nobody has published.
4. **Not recommended:** the GRX1200 or NetRS as a transfer standard. There are no published delays, and their 1PPS is not
   tied to the clock their observables refer to.

**Bottom line:** no published route gets an absolute chain delay below ~3 ns without a real calibration.
- **The defensible path:** a BIPM group-2-style relative calibration against a travelling calibrated receiver, at an NMI or
  by a visiting unit.
- **What we can do ourselves:** relative calibration across our own chains. The GNSSDO+ (Septentrio mosaic-T) against the
  X20P already resolves single ns (`docs/measurements/2026-10-11-madhat-i210-xo-holdover-stability.md`). That makes the
  fleet self-consistent, which is all two-clock agreement needs. Only outward-facing UTC needs the absolute term, and
  generation 1 has a 20 ns budget for it.

## Update (Caleb, 10-11 ~14:10Z): the 2004–2012 era, the receivers' PPS outputs, and the M8F + TW2710 chain

**Bob's framing.** BBG's goal is 20 ns, not PePPAR-Fix's sub-ns, and the GRX1200 and NetRS date from an era when ~10–20 ns
time transfer was of interest. So we also searched the years they were new. The first search had covered BIPM's archive
only from 2013.

**Still no published delay for a GRX1200, a NetRS, or their relatives** (GRX1200+, GR10/25, NetR5/R8/R9).
- **Searched:** open-web and extended searches; the NIST P3 receiver-delay paper (Ashtech Z12 only); the OPERA/METAS 2008
  calibration (PolaRx2e); the NIST low-cost TAI receiver (an unnamed L1 OEM board, INT DLY 24.8 ns);
  [Doršic, MSR 2024](https://journals.savba.sk/index.php/msr/article/view/2090), which uses a NetRS as the *uncalibrated*
  reference against an M8T and an F9T, with hardware delays "not considered".
- **Bound:** paywalled 2003–2012 PTTI/EFTF/FCS full texts, and BIPM technical memos that are no longer online (one returns
  404), were not reached.

**The PPS outputs decide the question more than any old paper would.**
- **GRX1200 / GRX1200+ (Pro and GG Pro):**
  - The datasheet says the internal oscillator is **"aligned to GPS time within 10 nanoseconds"** and the PPS leading edge is
    **"coinciding with the beginning of each epoch"** (1 ms pulse, 3.3 V into 50 Ω). Both quotes were checked against the
    PDF.
  - That is a manufacturer spec, not a calibration, and it does not cover an externally referenced oscillator.
  - Source: [GRX1200+ technical data](https://ngc.com.ua/files/PDF/Leica%20GRX1200+%20Series%20TDA%201002%20746097%20en.pdf_Media.pdf)
- **NetRS: disqualified at 10–20 ns.**
  - **Trimble:** a sibling receiver's PPS page gives accuracy "approximately ±1 µs", ~40 ns resolution and ~100 ns edges.
    [Trimble pinout](https://help.fieldsystems.trimble.com/sps/pinout-1pps.htm)
  - **Users:**
    - a ±30 ns sawtooth, and **1–100 ms "zingers" 2–3 times an hour**;
      [time-nuts 2018-12](https://lists.febo.com/pipermail/time-nuts_lists.febo.com/2018-December/094991.html)
    - a receiver clock hundreds of µs off GPS, with a random offset at each power cycle;
      [time-nuts 2023-03](https://febo.com/pipermail/time-nuts_lists.febo.com/2023-March/107618.html)
    - two units on one antenna and one 10 MHz disagreeing.
      [time-nuts 2022-03](https://febo.com/pipermail/time-nuts_lists.febo.com/2022-March/105267.html)

**The LEA-M8F + Tallysman TW2710 chain is the only published chain we could replicate whole.**
- **PTB 2017** measured the receiver's 1PPS against UTC(PTB): **90.3 ± 2.5 ns, GPS only, C1 code**. The uncertainty includes
  the residual ionospheric error, which matters because this is an L1-only chain.
  ([Inside GNSS](https://insidegnss.com/scalable-traceable-time-for-datacenters-using-gnss-and-white-rabbit/))
- **GMV's relative calibration** gave a 90 ns total, split receiver 68 / antenna 22 ns. Both halves are derived.
- **No standalone PTB report** was found.
- **The calibrated antenna's exact variant is not stated.**
  - Tallysman's ordering code is `33-aaaa-xx-yyyy` = model / connector / cable length in mm (checked against the PDF).
  - So **33-2710-00-5000 is a TW2710 with a 5 m integral cable.**
  - Same model, but its LNA and firmware revision against the 2017 unit is unknown.
  - Source: [Tallysman ordering guide 2020](https://www.tallysman.com/app/uploads/2020/06/Tallysman-Ordering-Guide-June-24-2020.pdf)
- **Tallysman is now Calian**, acquired effective 2020-09-01.
- **The LEA-M8F-0 is listed Active at DigiKey,** about 1,400 in stock with a 20-week lead time, and is not on u-blox's
  December 2024 u-blox 8 end-of-life notice. Its official lifecycle status is unconfirmed.
  ([DigiKey](https://www.digikey.kr/en/products/detail/u-blox/LEA-M8F-0/9817984))

**No published L1-only delay exists for an F9T or an M8T.** The u-blox specs are accuracy only: M8T ≤20 ns, F9T <5 ns
absolute, after the user measures the delay and enters it in CFG-TP.

**Revised ranking, for a 20 ns BBG goal:**
1. **Replicate LEA-M8F + TW2710 whole.** Adopt 90.3 ± 2.5 ns (PTB, C1) less our own cable, measured. This is an
   antenna+receiver *combination* figure, Bob's preference, and the cable is the only part not adopted. Add a few ns for the
   unknown antenna revision.
   - ⚠ **The ionosphere is the real cost of an L1-only chain.** The broadcast model leaves several ns, more at midday near
     solar maximum.
   - This only *transfers* a calibration to a lab reference. A BBG clock in service would still prefer a dual-band
     receiver.
2. **F9T + CHX600A** (Píriz, ~94 ns): only if the antenna turns up.
3. **The GRX1200 as a cross-check, not a standard.** Its ≤10 ns PPS spec can bound the others, but it is not traceable.

## Update (Caleb, 10-11 ~17:40Z): buying the LEA-M8F + TW2710 chain (research only, nothing ordered)

**What the paper names** (Píriz et al., Inside GNSS 2019, "Manufacturers" section, read): *"The DOWR and the two receiver chains
calibrated at PTB in 2017 incorporate the single-frequency (L1) LEA-M8F receiver from u-blox, connected to a single-band Tallysman
TW2710 patch antenna."* The DOWR is a Seven Solutions + GMV grandmaster on the WR-LEN platform. The calibrated "receiver chains" were
GMV's own. **No EVK and no board is named**, and neither the antenna's connector/cable variant nor the cable length is given.

**Antenna, Calian (ex-Tallysman) TW2710.** Ordering code `33-2710-xx-yyyy` (ordering guide 2024-06-28, TW2000 family page, read).
- **Connector on the body, no cable: `33-2710-07`** = "SMA Female (jack) bulkhead", the only no-cable option in the TW2000 family.
  Add `NM` for no magnet (`33-2710NM-07`). Findchips (10-11): Braemac Americas lists it at **$94.16, stock 0**. No DigiKey or Mouser
  product page for this exact part was found; the datasheet says other connectors are "available upon inquiry". *Inferred:* the
  DigiKey picture Bob saw is probably another TW2000-family `-07` part (e.g. `33-2410-07`, `33-2600-07`, both listed at DigiKey),
  which share the TW2710's housing.
- **Integral 5 m cable, SMA male: `33-2710-00-5000`.** DigiKey `1526-1014-ND` **$94.16**, 38 in stock, mfr lead time 2 weeks (search
  snippet, not a live read). Newark `39AH1209` 21 in stock, CA$115.13 (Findchips, 10-11).
- **eBay (10-11):** no TW2710 listed; only other Tallysman models.

**Receiver.**
- **EVK-M8F (`EVK-M8F-0-01`)**, u-blox's time-and-frequency evaluation kit, built on the LEA-M8F. In a box with USB power, and the
  PPS/frequency outputs are on the EXT connectors (user guide UBX-15016541). It ships with its own active antenna and a 3 m cable.
  *Inferred* closest buyable match to "an LEA-M8F": it is the same module, but not the board PTB calibrated, so the PPS path differs.
  - Findchips (10-11): Richardson RFPD $381.82, Braemac $358.61, another $349.03, all **stock 0**.
  - DigiKey: mfr standard lead time **16 weeks** (search snippet); about 3 in stock in the UK and FR stores, earlier in the day.
  - eBay: one used `EVK-M8F-0-01` listing exists (item 127107937325); price not readable from here.
- **LEA-M8F breakout board, `ELT0019`** (ELTEHS, gnss.store): **€89.99, in stock (>10)**, 38 × 31.5 mm, 2.54 mm headers. A third-party
  carrier for the bare module.
- **Bare `LEA-M8F-0` module:** Rochester Electronics 4,463 in stock ($57.28 at 100); Bob prefers not to use a raw module.

**What a bought chain inherits** (*derived*): the 90.3 ± 2.5 ns covers GMV's 2017 antenna unit, cable and receiver board. A new
TW2710 (current LNA revision unknown against 2017), our own cable (measured) and an EVK's PPS routing each add an unknown of order a
few ns. That is fine against 20 ns, but quote it as a replica of the chain, not as the calibrated unit.
