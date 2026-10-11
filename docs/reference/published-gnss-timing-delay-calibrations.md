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
