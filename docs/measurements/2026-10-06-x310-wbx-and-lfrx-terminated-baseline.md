# X310: WBX-120 and LFRX into 50 Ω loads — terminated baseline, 2026-10-06

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** "WWV work at 10 MHz" on this bench was work on a laboratory carrier; the caution this page gives about a sideband near the carrier stands for any 10 MHz measurement. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Date:** 2026-10-06, **13:44–13:48Z** by MadHat's clock (LFRX run ended 13:45:09Z, WBX 13:46:31Z, peak check ~13:47Z; an earlier message of mine said 13:50–14:15Z, which was wrong) · **Host:** MadHat (X310 on the lab PTP switch; MadHat's i210 eth1 at 192.168.10.1,
lead-approved window, no PHC/pin/link changes) · **Receiver:** USRP X310 mboard serial **F4BF0A** (from
`uhd_find_devices`; the `x310-bringup` memory says F4C016 — the record and the hardware disagree, hardware
wins), FPGA 39.3 `8e780be`, HG image, UHD 4.8.0 · **Slot A:** WBX-120 RX (serial F4B1A3), antenna **RX2** ·
**Slot B:** LFRX `LF RX (0x630f)`, frontend 0, antenna **A** · **Inputs:** both on 50 Ω loads (Bob) ·
**Reference:** clock and time source asserted `external` (GNSSDO+), `ref_locked=true` · **Rate:** 12.5 MS/s,
0.5 s per tile, 2²² point Hann FFT (2.98 Hz bins) · **Tool:** `tools/rxbaseline.py` (run from a private copy,
`~/caleb-x310/`, so MadHat's `~/tools` was not touched) · **Confidence:** measured

The first step of putting the X310 through the same characterization the dongles had: what each board
produces with nothing connected. Absolute gain and noise figure need a known injected signal and are the next
step (below).

## LFRX — reproduces the 09-24 baseline

| tile centre | floor, gain 6 dB | floor, gain 0 dB | step |
|---|---|---|---|
| 6 MHz | −144.1 dBFS/bin | −150.0 | 5.9 dB |
| 12 | −144.8 | −150.5 | 5.7 |
| 18 | −145.2 | −150.9 | 5.7 |
| 24 | −145.5 | −151.2 | 5.7 |
| 30 | −145.8 | −151.7 | 5.9 |

- **The floor tracks the 6 dB gain step to within 0.3 dB**, so the LFRX is still input-noise-limited, not
  ADC-limited — the 09-24 conclusion (−145.7 → −151.5) reproduced to ≤ 1.6 dB per tile after twelve days.
- **Reference-coherent lines are where they were:** 9.999999 MHz (−96 dBFS), 15.999999, 19.99999,
  32.000001 MHz. The non-integer **24.99411 MHz** line (−103.5) is ~200 Hz above its 09-24 position
  (24.993893), so it is a free-running source, as before.
- **The 0–11 MHz tile is no longer capped** (37 features at gain 6; 09-24 had > 200).
- **New in the 10 MHz neighbourhood:** sidebands at 9.997406 / 10.002509 MHz (−2594 / +2509 Hz, −100.7 and
  −106 dBFS) and at 10.008055 / 9.991768 MHz, plus the same **+2.466 kHz** offset beside 1.0 MHz and
  20.0 MHz (1.002466, 20.002466). Something near 2.5 kHz is modulating a 10 MHz leak. Not chased; it matters
  for WWV work at 10 MHz, where a sideband 2.5 kHz off the carrier would read as the receiver's own.
- **30.000005 MHz (−98.7 dBFS on 09-24) is absent** from today's 30 MHz tile (none above −126 dBFS near 30
  MHz). Whatever produced it is off or unplugged.

## WBX-120 — floor and internal lines, 30 MHz to 2.1 GHz

Gain is the WBX's total rx gain as UHD reports it (`37.5` max, which includes a fixed ~6 dB stage beyond the
PGA's 0–31.5). Captures were clean (timestamp-continuous) at every tile.

| tile centre | floor, gain 31.5 | floor, gain 15.5 | step (of 16 dB) | strongest line in tile |
|---|---|---|---|---|
| 30 MHz | −131.0 dBFS/bin | −140.5 | 9.5 | 25.000000 MHz, −70 dBFS, **does not scale** |
| 50 | −128.3 | −140.1 | 11.8 | 50.1504, −86 |
| 100 | −125.6 | −139.8 | 14.2 | 96.000000, −80 |
| 150 | −126.5 | −140.2 | 13.7 | 149.8496, −81 |
| 200 | −127.4 | −140.5 | 13.1 | 200.5997, −75 |
| 300 | −128.7 | −141.1 | 12.4 | 299.9794, −90 |
| 400 | −129.7 | −141.6 | 11.9 | 401.2030, −95 |
| 521 | −130.5 | −142.0 | 11.5 | 520.000000, −86 |
| 600 | −130.1 | −141.9 | 11.8 | **599.4003, −66** (strongest anywhere) |
| 700 | −130.5 | −142.0 | 11.5 | ~1 MHz raster 698–705 MHz, −85 to −87 (181 features) |
| 800 | −131.9 | −142.6 | 10.7 | 799.9552, −82 |
| 900 | −132.8 | −142.5 | 10.3 | 899.9583, −96 |
| 1000 | −133.1 | −142.7 | 9.6 | 998.9975, −89 |
| 1200 | −133.9 | −143.5 | 9.6 | 1198.7970, −84 |
| 1500 | −136.2 | −143.5 | 7.3 | 1499.9794, −77 |
| 1800 | −137.0 | −143.5 | 6.5 | 1798.2008, −95 |
| 2100 | −138.6 | −143.9 | 5.3 | 2099.9711, −97 |

What it says:

- **At gain 15.5 the floor sits at −140 to −144 dBFS/bin at every tune, close to the ADC's own floor.** The
  step falls from 14 dB at 100 MHz to 5 dB at 2.1 GHz, so at mid gain the WBX is front-end-noise-limited only
  below ~1 GHz. **For noise-figure work, use gain ≥ 31.5**, where the floor rises 5–18 dB over the ADC's.
- **At full gain the floor falls 13 dB from 100 MHz to 2.1 GHz** — the WBX's gain rolls off with frequency.
  The absolute gain curve needs the injected source.
- **Lines on round frequencies are internal.** 25.000000 MHz (−70 dBFS at *both* gains, so made after the gain
  stage: ADC/digital, 200 MHz ÷ 8), 96.000000, 520.000000, 525.000000, 35.000000 and 48.000000 MHz scale with
  gain and so couple in at the front end — synthesiser/reference harmonics. **520.000 MHz is 1 MHz from the
  521 MHz UHF tune the dongles were characterised at**, and it is the X310's, not the comb's.
- **A ~600 kHz family around the 200 MHz ADC clock:** 200.5997 (−75), 599.4003 (−66), 1198.797 (−84),
  1499.9794 MHz. Offsets of ±0.5997 MHz from multiples of 200 MHz, and the LFRX's 09-24 catalogue had a line at
  0.599498 MHz. A ~600 kHz source is mixing with the sample clock. Not chased.
- **700 MHz tile:** a raster of lines ~1 MHz apart, 698–705 MHz, at −85 to −87 dBFS on a terminated input,
  scaling with gain. Internal to the board or leaking past the load, from this run alone; worth a second load.

## A tool fault this run found: the X310 ADC peak was the stream-start transient

`rxbaseline.py` reported ADC peaks of 0.14–0.53 on a terminated WBX — impossible from features at −66 dBFS
and below. A direct check (`x310peak.py`, same session):

| tune, gain | peak | at | first 5 ms | rest of capture |
|---|---|---|---|---|
| 50 MHz, 31.5 | 0.529 / 0.520 | sample 26 (2 µs) | 0.529 | **0.008 / 0.003** |
| 50 MHz, 15.5 | 0.180 / 0.181 | sample 26 | 0.180 | 0.0009 |
| 30 MHz, 31.5 | 0.153 / 0.140 | sample 26–27 | 0.153 | 0.0026 |
| 600 MHz, 31.5 | 0.052 / 0.049 | sample 26 | 0.052 | 0.0056 |

**Every X310 stream opens with a transient at sample ~26**, reproducible to a sample across tunes and gains, up
to half of full scale, gone within microseconds. So the whole-capture maximum measured the stream start, not
the headroom — the same failure as *the statistic must match the question*, in a new place. `rxbaseline.py`
now reports the **settled** peak (after 5 ms) as `adc_peak` and the transient beside it. **The feature
catalogue is unaffected** (the Hann window is ~0 at sample 26). **Any earlier X310 clip/headroom gate built on a
whole-capture max carries this transient** — on a strong input it could have read a clean capture as clipped;
it could not have hidden a real clip. Records using `x310cap` captures should be read with that in mind.

## WBX against the known source (14:12–14:16Z): NF 5.4–5.9 dB, and two limits of the source

⚠ **AMENDED ~14:35Z — read the next section first; three statements in this one were wrong or overstated.**
(1) **Every floor and NF below reads 1.59 dB high**: `x310uhf.py` averaged segments with a mean and then applied a /ln 2 meant for a
single spectrum (simulated +1.59 dB). Gain-20 NF is **3.8–4.3 dB**, not 5.4–5.9. (2) The **rising floors at gain ≥ 31.5** were partly
**impulses** — the 1 Hz PEROUT's edges reach the WBX through the pad, and one edge in one segment lifted the mean at every bin (with
SDP0 at 1 Hz the settled ADC peak was 0.05–0.19 against 0.008 on a load). (3) **The pedestal is −166 dBm/Hz, not −162 to −163**: the
−162/−163 figures are the comb-on floor (receiver plus pedestal), and the pedestal alone, after removing the receiver, is ≈ −166 on
both the WBX (bias-corrected) and NANO1 (never biased). The **compression finding stands and was confirmed by the pad test**.


**Path:** TimeHat SDP0 PEROUT at **1.25 MHz** (tick-clean, armed 14:12:02Z via `sdpout.py`, SDP1 left NONE as in the dongle
runs) → cable → **pad B (29.84 dB)** → WBX RF-A **RX2**. Injected levels are the tinySA-measured ones from
`injected-levels-1p25M-20261006T005015Z.json` (**−62.89 / −68.36 / −73.95 dBm** at 161.25 / 301.25 / 521.25 MHz), measured with
a **50 cm** SDP0→pad cable. ⚠ Today's cable from TimeHat to the X310 was Bob's and its length is not recorded; any loss beyond
the 50 cm one lowers the true injected level and makes the conversions below read low by that amount (it cancels in NF only in
the floor control). **Tool:** `tools/x310uhf.py` (fresh device per gain, first 5 ms discarded, 3.125 MS/s, 8192-pt Hann,
arithmetic copied from `plutouhf.py`). Gain readback matched every request. **Control:** SDP0 re-armed **driven→driven** to
**1 Hz** (14:15Z) for the receiver-only floor, referred through the comb-on conversion.

| tune | gain | conversion (line dBFS − inj dBm) | floor, comb on | floor, SDP0 at 1 Hz | NF from the 1 Hz floor |
|---|---|---|---|---|---|
| 161.25 MHz | 0 | 8.0 dB | −152.2 dBm/Hz | −152.6 | 21.4 dB |
| | 10 | 18.2 | −159.5 | −162.2 | 11.8 |
| | **20** | **28.0** | −161.9 | **−168.4** | **5.6** |
| | 31.5 | 31.9 ⚠ | −158.2 | (−161.8) | (12.2) ⚠ |
| | 37.5 | 32.7 ⚠ | −154.1 | (−156.6) | (17.4) ⚠ |
| 301.25 | 0 | 7.4 | −151.9 | −152.3 | 21.7 |
| | 10 | 17.4 | −159.6 | −161.8 | 12.2 |
| | **20** | **27.4** | −162.6 | **−168.6** | **5.4** |
| | 31.5 | 33.6 ⚠ | −161.3 | (−165.5) | (8.5) ⚠ |
| | 37.5 | 35.9 ⚠ | −158.8 | (−161.7) | (12.3) ⚠ |
| 521.25 | 0 | 6.3 | −151.7 | −152.0 | 22.0 |
| | 10 | 15.9 | −159.5 | −161.3 | 12.7 |
| | **20** | **25.7** | −163.0 | **−168.1** | **5.9** |
| | 31.5 | 33.1 ⚠ | −162.5 | (−166.4) | (7.6) ⚠ |
| | 37.5 | 39.1 | −162.4 | (−166.2) | (7.8) |

**1. The WBX's own noise figure is 5.4–5.9 dB at 161–521 MHz** (gain 20, where the conversion still scales 9.6–9.8 dB per 10 dB
step). That is within the WBX's published range and **2–3 dB better than NANO1, the best dongle (≈ 8 dB at 521 MHz)**.

**2. Above gain 20 the conversion stops scaling with this source on — worst at the LOW tunes.** 20 → 31.5 should add 11.5 dB and
adds **3.9 / 6.2 / 7.4 dB** at 161 / 301 / 521 MHz; ADC peak stays ≤ 0.05, so it is not the converter. The frequency ordering
points at **front-end compression by the comb's total power**, which is concentrated at low harmonics (the 1.25 MHz fundamental
reaches the WBX input at about −21 dBm, below its 25 MHz tuning range but not below its front end). Not proved: the test is to
add 10 dB of pad and see the gain-31.5 conversion rise by the missing ~8 dB. **Until then, rows marked ⚠ are not
characterisations of the WBX**, and their 1 Hz floors (bracketed) are referred through a compressed conversion, so they read
high. Use gain ≤ 20 with this source.

**3. The source carries a noise pedestal at about −162 to −163 dBm/Hz, and it caps every comb-on noise figure at ≈ 11 dB.** With
the comb on, the WBX's best floor is −161.9 / −162.6 / −163.0 dBm/Hz, 5–6.5 dB above its own −168. **NANO1 this morning hit the
same ceiling**: its comb-on floor flattened at −162.4 to −163.0 at 521 MHz while its 1 Hz floor went to −166.1
(`dongleuhf-NANO1-20261006T123307Z.json`, `donglefloor-…123350Z.json`). Two receivers with different noise figures stopping at the
same level, **at all three tunes within ~1 dB**, is the signature of something in the injected signal, not in either receiver.
Flatness across frequency is what edge-jitter phase noise on a square wave predicts (line power falls as 1/f², the jitter
pedestal relative to a line rises as f², so the product is flat) — **derived, not measured**; the mechanism is open.
Consequence: **with this source, a comb-on floor is the receiver's own only where it is well above ~−163 dBm/Hz**; any NF below
~11 dB must come from the 1 Hz control. NANO1's ≈ 8 dB did; the five-receiver page's blanket "receiver-own" sentence was too
strong and is amended there.

## WBX with +10 dB pad and the corrected estimator (14:27–14:31Z) — the result to use

Same path plus **a 10 dB pad ahead of the WBX** (E2: **10.11 dB** at 10 MHz; its UHF value is not measured, and conversions at gain
≤ 20 match the unpadded run to ≤ 0.6 dB, so it is ≈ 10.1 dB at UHF too). Injected: **−73.00 / −78.47 / −84.06 dBm**. `x310uhf.py`
now takes the **median over segments**, which is immune to impulses and makes the /ln 2 correct (simulated: one impulse moves a
mean-based floor +1.63 dB and the median-based one +0.02 dB). SDP0 1.25 MHz 14:27:34–14:29:04Z, then 1 Hz.

| tune | gain | conversion | expected from gain 20 | floor, comb on | floor, SDP0 1 Hz | **NF** |
|---|---|---|---|---|---|---|
| 161.25 MHz | 20 | 28.5 dB | — | −169.1 dBm/Hz | −170.5 | **3.5 dB** |
| | 31.5 | 39.3 | 40.0 | −169.1 | −170.8 | **3.2** |
| | 37.5 | 41.2 ⚠ | 46.0 | −165.6 | −166.7 | (7.3, compressed) |
| 301.25 | 20 | 27.6 | — | −169.2 | −170.5 | **3.5** |
| | 31.5 | 39.1 | 39.1 | −170.7 | −172.6 | **1.4** |
| | 37.5 | 44.5 | 45.1 | −170.1 | −172.0 | **2.0** |
| 521.25 | 20 | 26.0 | — | −168.9 | −169.9 | **4.1** |
| | 31.5 | 37.2 | 37.5 | −170.6 | −172.1 | **1.9** |
| | 37.5 | 43.2 | 43.5 | −170.6 | −172.0 | **2.0** |

1. **Compression confirmed as source-driven.** 10 dB less source power and the conversion now rises the full step at 301 and 521 MHz
   (within 0.6 dB of expected at 31.5 and 37.5). Only **161 MHz at 37.5** still compresses (4.8 dB short), the tune nearest the comb's
   strong low harmonics. **Use gain ≤ 31.5, or more pad, with this source.**
2. **The WBX's own NF: ≈ 3.5 dB at gain 20, ≈ 1.4–3.2 dB at 31.5.** ⚠ **The high-gain figures are suspiciously low for a WBX**, and
   the absolute level rests on the tinySA anchor (±1 dB below 450 MHz, ±3 dB to 1 GHz) plus an unmeasured UHF pad value and an
   unrecorded TimeHat→X310 cable. A too-high assumed injected level would make NF read low. **The robust result is the
   comparison**: the same source and levels give NANO1 ≈ 8–12 dB and the Pluto ≈ 9.4–9.8, so the WBX is **6–8 dB quieter than any
   dongle** on this bench. An absolute NF needs a second level anchor (the noise source's ENR, if known, or the DMM AC-volts anchor).
3. **The pedestal is source-borne, confirmed by scaling.** Unpadded, the bias-corrected WBX comb-on floor exceeds its own by enough to
   imply a pedestal of **≈ −166 dBm/Hz** at the pad-B output, and NANO1's unbiased data imply the same. +10 dB pad should put it at
   ≈ −176; combined with the WBX's own −172 that predicts a comb-on floor of **−170.6**, and the measurement reads **−170.6** (521 MHz)
   and −170.7 / −170.1 (301 MHz). So a comb-on floor on this path caps NF at ≈ **8 dB** (pedestal over kT), and any lower NF must
   come from the 1 Hz control. Mechanism still open; edge-jitter phase noise predicts the flatness in frequency (derived only).
4. **The 1 Hz control has a hazard of its own on a fast front end:** its edges are impulses. On a mean-averaged estimator they lift
   the floor. With the median they do not.

## WBX with a 15 pF series cap (2026-10-07, 23:00–23:16Z): the cap barely helps, so it is IN-BAND comb power that compresses

**Question (Bob, 10-06):** is the WBX's compression above gain 20 caused by the comb's LOW-frequency power, so that a series cap
(a high-pass) would cure it where a pad costs the wanted lines? Same path as the unpadded run: TimeHat SDP0 1.25 MHz → pad B
(29.84) → **15 pF** → WBX RX2, no extra pad. `x310uhf.py` (median estimator), with the 1 Hz floor control.

**First wiring, cap at the WBX input (23:00Z): CONFOUNDED.** The floor with SDP0 at **1 Hz** rose ~20 dB (gain 20: −148.3 / −150.0
/ −149.8 dBm/Hz against −170.5 / −170.5 / −169.9 on 10-06), and the settled ADC peak doubled. Something broadband reached the WBX
whether or not the comb ran: a **bare capacitor right at a receiver input picks up the bench** (a powered noise source was nearby).
**Second wiring, cap at the SDP0 side and pad B between it and the WBX (23:12Z):** the 1 Hz floor came back to −169.3 / −168.9 /
−167.8 dBm/Hz. Pickup into the cap now passes 30 dB of pad. **Put any bare filter part on the SOURCE side of the pad.**

| shortfall of the conversion at gain 31.5 below (gain 20 + 11.5 dB) | 161.25 MHz | 301.25 MHz | 521.25 MHz |
|---|---|---|---|
| pad B only (10-06) | 7.6 dB | 5.3 dB | 4.1 dB |
| **pad B + 15 pF cap** | **6.0** | **2.8** | **2.0** |
| pad B + 10 dB pad (10-06) | 0.8 | 0.0 | 0.3 |

At gain 37.5 the cap run is short by 11.0 / 7.3 / 2.5 dB. **The cap removes ≈ 39 dB of the 1.25 MHz fundamental (calculated) and
only ~2 dB of the compression; a flat 10 dB pad removes nearly all of it.** So the WBX is compressed by the comb's harmonics INSIDE
its own RF passband (≥ 25 MHz), not by the fundamental below it. Derived: on the 1/n model, odd harmonics above 100 MHz sum to
≈ −43 dBm at the WBX input (≈ 23 dB below the whole comb), and a cap with its corner at 100–200 MHz leaves them nearly intact.

**The design rule this gives (cap vs pad in an injector):** a series cap protects only a receiver that LISTENS where the cap
cuts. That is why the 15 pF cap fixed the MF overload on FoB1's U leg (`fob1-rf-chain-configuration.md`): that receiver's own
band held the strong low harmonics. For a receiver whose passband sits above the cap's corner, only lowering the comb's in-band
total helps: a pad, or a lower comb level.

**Side results.** (1) The cap's **measured** loss at gain 20, against the unpadded run: 0.1 / 0.3 / 1.7 dB at 161 / 301 / 521 MHz.
That is not a simple high-pass (an ideal 15 pF into 50 Ω would lose most at 161); the part's lead inductance, and the source
impedance now that the cap sits at the PEROUT, change it, so use the measured figures. (2) The comb-on floor sits 4–6 dB above the
1 Hz floor at gain 20, matching the source's ≈ −166 dBm/Hz pedestal after the cap: a third confirmation of the pedestal.
(3) TimeHat SDP0: 1.25 MHz 23:00:35–23:02:04Z and 23:12:49–23:14:21Z, otherwise 1 Hz.

## LFRX against the known source at HF (14:45–14:49Z): flat to 0.4 dB, NF ≈ 35 dB, gain exactly 6.0 dB

**Path:** TimeHat SDP0 1.25 MHz → cable → pad B (29.84 dB) → 10 dB pad (10.11 dB) → LFRX **RF-B CH-A**. Both pad values were measured
at 10 MHz (E2), i.e. in this band. **Injected:** fundamental −31.05 dBm (tinySA-**measured** at pad B, minus 10.11); harmonics
**derived** as fundamental − 20 log₁₀ n for an ideal 50 % square (−40.6 dBm at 3.75 MHz … −57.5 at 26.25 MHz). **DC clip check
first** (tuned to 0 Hz, `x310dcclip.py`): settled peak **0.017–0.018 FS** at gain 0 and 6, nothing near full scale — about 35 dB of
headroom on this path. SDP0 1.25 MHz 14:45:35–14:47:28Z, then 1 Hz for the control. `x310uhf.py` with the median estimator.

| line | conversion, gain 0 | gain 6 | floor (comb on / SDP0 1 Hz), gain 6 | NF |
|---|---|---|---|---|
| 1.25 MHz | −15.96 dB | −9.94 | −138.4 / −138.3 dBm/Hz | 35.7 dB |
| 3.75 | −16.01 | −9.99 | −139.2 / −139.3 | 34.7 |
| 6.25 | −16.03 | −10.00 | −139.5 / −139.7 | 34.3 |
| 8.75 | −16.03 | −10.02 | −139.8 / −139.5 | 34.5 |
| 11.25 | −16.09 | −10.07 | −138.8 / −138.8 | 35.2 |
| 16.25 | −16.17 | −10.15 | −139.6 / −139.8 | 34.2 |
| 21.25 | −16.27 | −10.26 | −139.9 / −140.0 | 34.0 |
| 26.25 | −16.40 | −10.39 | −139.7 / −139.7 | 34.3 |

1. **Flat to 0.44 dB from 1.25 to 26.25 MHz**, sloping gently toward the 32 MHz corner. That one number tests the LFRX's response
   and the ideal-1/n harmonic model *jointly*. Both being flat is the simple reading, but a matched tilt in each would also pass.
   For calibration, this is the property the LFRX is here for: **no LO and a flat HF response**.
2. **The gain step is 6.00–6.02 dB at every line.** The `gain 6.0 of 6.0` that the probe's "Gain Elements: None" denies is real.
3. **Scale: a line at the input reads 16 dB lower in dBFS at gain 0** (10 at gain 6). So 0 dBFS corresponds to about +16 dBm of CW at
   gain 0, for a real input on this complex-baseband convention.
4. **NF ≈ 34–36 dB, the receiver's own.** The comb-on and 1 Hz floors agree to ≤ 0.4 dB, so the source pedestal (≈ −176 dBm/Hz after
   this pad) is irrelevant here. The input-referred floor barely moves with the 6 dB gain step (0.5 dB), so the noise is made ahead of
   the gain stage. That fits a board with no LNA, and the 09-24 terminated finding that the floor tracks gain. **It does not bind off
   air**: on an antenna, HF external noise sits tens of dB above kT, so a 35 dB NF matters only on a terminated or padded input.
   It sets the LFRX's role: an LO-free, flat, timestamped *reference*, not a sensitive receiver.

## LFRX with the broadband noise source through 46 dB (18:49Z): DDC passband, and the source's own HF spectrum

**Path:** noise source (wall adapter) → **46 dB of pad** (Bob; composition not recorded, so ±0.5 dB-class) → LFRX RF-B CH-A, gain 6.
`tools/x310passband.py`: Hann PSD with the median over segments, 100 kHz bands, first 5 ms dropped. Input density is referred
through the **known-source conversion at gain 6, −10.0 dB** (previous section, flat to 0.44 dB over 1.25–26.25 MHz).

**DDC passband (shape within one tile, relative to |offset| ≤ 0.1 Nyquist, median over tiles):**

| | 0.50 | 0.70 | 0.80 | 0.85 | 0.90 | 0.95 Nyquist |
|---|---|---|---|---|---|---|
| 12.5 MS/s, 8 tiles | −0.11 | −0.06 | −0.03 | 0.00 | **−0.16** | **−1.11 dB** |
| 3.125 MS/s, 3 tiles | −0.94 | −0.08 | — | +1.21 | −0.26 | −2.85 |

At 12.5 MS/s the X310's decimation filter is **flat to 0.9 Nyquist** (−3 dB well beyond 0.95), against the RTL2832's −3 dB at
0.88. The 3.125 MS/s row scatters ±1 dB because each tile is narrow against the source's own structure, so read only its edge.
**Usable bandwidth on the X310 is ≈ 0.9 × the sample rate; on the dongles ≈ 0.75.**

**The noise source's spectrum at HF, through a receiver verified flat:**

| MHz | 2 | 6 | 10 | 14 | 18 | 22 | 26 | 30 |
|---|---|---|---|---|---|---|---|---|
| at the LFRX input, dBm/Hz | −99.8 | −108.9 | −114.7 | −117.9 | −120.0 | −121.3 | −122.4 | −123.2 |
| at the source (+46 dB) | −53.8 | −62.9 | −68.7 | −71.9 | −74.0 | −75.3 | −76.4 | −77.2 |

**About −20 dB/decade from 6 to 30 MHz** (−14.3 dB over 0.70 decade), steeper than the −12.8 dB/decade the tinySA saw from 6 to
100 MHz on 09-24 through a different chain. The two bands overlap only from 6 to 30 MHz. The LFRX is the better instrument here: its
conversion was verified flat with a known-shape source, while the tinySA's HF detector and RBW conventions were not. **So for any
receiver's HF response from this source, divide by THIS spectrum, not the tinySA's.** Mechanism (the source's own diode or amplifier
roll-off) not investigated; the 2.25 MHz tone the tinySA found falls inside the 2 MHz tile and does not move its median.

## WBX with the noise source through 46 dB (18:55–19:00Z): DDC passband, the absolute anchor, and a hump in the SOURCE at 1.18 GHz

**Path:** noise source → 46 dB of pad → WBX RF-A RX2. `x310passband.py`, 12.5 MS/s, 24 tiles from 35 MHz to 2.1 GHz at gain 20 and
again at 31.5. Three gain-20 tiles (1000, 1400, 2000 MHz) hit UHD overflows (`O`, capture not clean) and were redone cleanly.
Overflow at 12.5 MS/s had not happened in any earlier run today; it is MadHat's host throughput, so watch it.

**DDC passband:** −0.36 dB at 0.90 Nyquist and −1.66 at 0.95, the same at both gains and close to the LFRX's (−0.16 / −1.11).
**The X310's usable width is ≈ 0.9 × the sample rate on both boards.**

**Gain 31.5 is too hot for this source below ~150 MHz:** the ADC peak reaches 0.64–0.84 at 35–100 MHz, and the 20 → 31.5 step is
8.8 dB at 35 MHz and 10.1 at 50, against 11.3–12.3 elsewhere. Gain 20 is the clean one here.

**The absolute anchor, cross-checked (and the WBX NF it implies).** At the three tunes where the WBX's gain-20 conversion is known
from the comb (28.54 / 27.58 / 25.98 dB), the noise reads:

| tune | dBFS/Hz | input dBm/Hz | at the source (+46) | tinySA's own noise reading |
|---|---|---|---|---|
| 161.25 MHz | −100.1 | −128.6 | −82.6 | — |
| 301.25 | −103.3 | −130.9 | **−84.9** | **≈ −82** (±2 dB detector convention) |
| 521.25 | −108.3 | −134.3 | −88.3 | — |

Both columns trace back to the tinySA. The WBX column goes through the tinySA's **CW** reading of a comb line; the last column is the
tinySA's **noise** reading. They differ by **≈ 3 dB at 301 MHz**, which is the size of a detector-convention error. **If the noise
reading is the right one, the comb levels were read 3 dB low.** The WBX's conversion would then be 3 dB lower, and its NF 3 dB
higher: **≈ 4.3–5 dB at gain 31.5 and ≈ 6.5 dB at gain 20, instead of 1.4–2.0 and 3.5.** That is the range expected of a WBX,
which is why the low figures looked wrong. *(2026-10-07: the independent reference was done, `2026-10-07-absolute-level-anchor-fluke-generator-lfrx.md`. The tinySA's CW reading is within 0.4 dB of a DMM-traceable level at HF, so the disagreement is more likely in its NOISE reading and the low NF figures more likely stand, ±1.5 dB at UHF.)* **So the WBX NF is uncertain by about +3 dB in the upward direction, and the anchor
needs a second, independent reference** (the DMM AC-volts reading at 1 kHz, or a power meter) before any absolute NF here is
quoted. The ranking against the dongles is unaffected: they share the same anchor.

**The source's spectrum, as the WBX sees it (gain 20, input dBm/Hz with conv 0, i.e. dBFS/Hz):** −97.3 at 35 MHz, −100.1 at 161,
−103.3 at 301, −108.3 at 521, −111.1 at 700, −114.6 at 1000, −118.7 at 1400, −124.9 at 1800, −127.9 at 2100. This is the source's
slope times the WBX's own response, and separating them needs one or the other known. The WBX's response falls only 2.6 dB from 161
to 521 MHz (from the comb conversions), so most of the 8 dB fall over that span is the source (≈ −11 dB/decade, against the tinySA's
≈ −9 over 75–425 MHz).

**A hump in the noise source at 1.18 GHz.** Tiles at 1175, 1187.5 and 1200 MHz all show the same feature at the same ABSOLUTE
frequency: a broad peak at **1183.7 MHz, −84.9 dBFS/Hz, about 29 dB above the source's continuum** (−114 at 1150 and 1225 MHz),
−3 dB from ≤ 1181.9 to 1187.9 MHz, with a slow fall to ~1205 MHz. It moves with the input, not the tune, so it is not the WBX. The
WBX's terminated baseline shows a normal floor there, so it is not the X310. It is the noise source's: a resonance or parasitic
oscillation in its amplifier is the usual cause. The tinySA scan stopped at 1 GHz and never saw it. **The noise source must not
be used as a flat reference from about 1.15 to 1.21 GHz**, and any receiver response measured with it there is the hump, not the
receiver. Worth knowing for anyone characterising an L-band (GNSS L5/E5, 1176–1207 MHz) front end with it.

**Bench state after the LFRX known-source run (14:49Z; at 18:49Z the LFRX was on the noise source instead):** TimeHat SDP0 left **PEROUT at 1 Hz** (defined, quieter for NANO1's 162.55 MHz proof than 1.25 MHz,
whose 130th harmonic is 162.50 MHz — the lead's point); SDP1 NONE; cable TimeHat SDP0 → pad B → +10 dB pad → **X310 LFRX RF-B CH-A** (moved from the WBX ~14:40Z); WBX RX2 unconnected.

## Next (needs hands)

1. **Known-source path into each board** — done for the WBX (above); pad test and LFRX done; remaining: the 15 pF series-cap test on the WBX (Bob), a second absolute level anchor, and the WBX passband from the noise source. The path is the one the five dongles had: a tick-clean PEROUT through pad B
   (29.84 dB), with an SDP-at-1 Hz floor control. That gives absolute gain and noise figure for the WBX at
   161/301/521 MHz and the LFRX at HF, and the passband from the noise source. TimeHat's i226 eth1 RX path is
   dead (since boot, per PePPAR-Fix), so TimeHat cannot host the X310; its PEROUTs still work locally and can be
   the source.
2. **BasicRX swap.** Worth doing: it has no mixer and no LO, so it is the bench's LO-free reference
   (`2026-09-18-comb-offset-is-not-an-LO.md`), and with the X310's GNSSDO+-referenced timestamps it is the most
   direct route to an absolute receiver-delay anchor.
3. Recheck the 700 MHz raster with a second load, and identify the ~2.5 kHz modulation on the 10 MHz leak.
