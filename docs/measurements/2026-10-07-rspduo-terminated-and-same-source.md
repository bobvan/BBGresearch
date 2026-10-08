# RSPduo: terminated baseline and the same-source noise figure (2026-10-07)

**Receiver:** SDRplay RSPduo 1905005D32, API 3.15 via SoapySDRPlay3, `mode` ST, **Tuner 1, 50 Ω port**, AGC off, 2 MS/s, BW
1.536 MHz. Plugged into **MadHat** USB bus 3 by Bob ~23:15Z (no NIC or igb events; `get_throttled` 0x0). **Tool:**
`tools/rspchar.py` (the same arithmetic and median-over-segments estimator as `x310uhf.py`; one device per tune; every RFGR/IFGR
readback recorded) · **Confidence:** measured. The source levels are the tinySA's (now checked to 0.07 dB against a DMM at 10 MHz,
`2026-10-07-absolute-level-anchor-fluke-generator-lfrx.md`).

This brings the RSPduo onto the footing the five dongles, the Pluto and the X310 boards share. Its September record (capture
path, clock/LO, compression with the 13 dB pad, HF linear envelope) had no terminated baseline and no same-source NF.

## Terminated baseline (Tuner 1 on 50 Ω), floor in dBFS/Hz

| setting (RFGR : IFGR) | 1 MHz | 10 | 30 | 100 | 161 | 301 | 521 | 900 | 1500 | 2000 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 : 20 (most gain) | −96.3 | −98.1 | −104.6 | −89.2 | −87.7 | −99.4 | −89.7 | −93.9 | −101.5 | −104.4 |
| 0 : 40 | −116.1 | −117.9 | −124.0 | −109.2 | −107.6 | −119.1 | −109.7 | −113.8 | −121.1 | −123.7 |
| 4 : 40 | −129.5 | −129.7 | −129.8 | −123.0 | −121.9 | −120.6 | −121.0 | −122.4 | −125.6 | −124.5 |

- **IFGR is a gain REDUCTION and the floor tracks it 1:1**: +20 dB of IFGR lowers the floor 19.4–20.0 dB at every tune. At
  RFGR 0 the receiver's own front-end noise dominates, not the converter.
- **RFGR 4 with IFGR 40 bottoms at ≈ −121 to −130 dBFS/Hz,** apparently the converter floor; too little gain for NF work.
- **At a fixed setting the floor varies ~17 dB across the band** (−87.7 at 161 MHz to −104.6 at 30 MHz), consistent with the
  RSPduo switching band filters and front-end gain by frequency.
- Peaks ≤ 0.21 FS even at most gain on a terminated input.
- ⚠ **Soapy's aggregate "overall gain" behaves as a REDUCTION on this build**: it reads 0 at IFGR 20 / RFGR 0 and 39 at IFGR 59,
  and the conversion rises as it falls. `rspcap.py`'s docstring said the opposite; corrected there.

## Same source: TimeHat SDP0 1.25 MHz → pad B → Tuner 1 (23:23:54–23:24:16Z), then SDP0 at 1 Hz

Injected −62.89 / −68.36 / −73.95 dBm at 161.25 / 301.25 / 521.25 MHz. RFGR 0 throughout.

| tune | IFGR | conversion | line | floor, comb on | floor, SDP0 1 Hz | **NF** |
|---|---|---|---|---|---|---|
| 161.25 MHz | 59 | +39.7 dB | −23.2 dBFS | −162.0 | −165.0 | 9.0 |
| | **50** | +48.4 | −14.4 | −162.3 | **−166.0** | **8.0** |
| | 40 | +57.2 | −5.7 ⚠ | −163.7 | −164.8 | (9.2, near saturation) |
| | 30 / 20 | +57.8 / +57.8 | −5.0 ⚠ | | | saturated |
| 301.25 | 50 | +36.3 | −32.0 | −161.2 | −164.2 | 9.8 |
| | 40 | +46.4 | −22.0 | −162.1 | −165.6 | 8.4 |
| | **30** | +56.2 | −12.2 | −162.1 | **−165.9** | **8.1** |
| | 20 | +63.0 | −5.4 ⚠ | | | saturated |
| 521.25 | 50 | +49.8 | −24.1 | −164.2 | −169.4 | 4.6 |
| | **40** | +59.9 | −14.1 | −164.2 | **−169.5** | **4.5** |
| | 30 / 20 | +68.3 / +68.9 | −5.7 / −5.1 ⚠ | | | saturated |

- **Linear until the line reaches ≈ −5 dBFS, then it stops** (settled peak 0.55–0.60, the converter's ceiling for one tone in
  the 1.536 MHz band). At those settings the 1 Hz floor is referred through a capped conversion and reads 15–29 dB NF; those rows
  are excluded, not results.
- **Best NF: ≈ 8.0 dB at 161 MHz, 8.1 at 301, 4.5 at 521.** The comb-on floor stops at −162 to −166 dBm/Hz: the source's
  pedestal again (≈ −166 dBm/Hz at pad B), so NF below ~8 dB comes only from the 1 Hz control.

## Where it ranks (same source, 1 Hz floors)

| NF | 161 MHz | 301 MHz | 521 MHz |
|---|---|---|---|
| X310 WBX-120 (gain 20) | 3.5 | 3.5 | 4.1 |
| **RSPduo** | **8.0** | **8.1** | **4.5** |
| Pluto clone (amended) | 9.4 | 9.8 | 9.6 |
| NANO1 | 11.9 | 9.7 | 7.9 |
| BBG1 / BBG2 / BBG3 (comb-on, ≥) | ≈ 12 / 14 / 22 | ≈ 10 / 10 / ≤ 10 | ≈ 12 / 9 / ≤ 12 |

**The RSPduo is the quietest of the small receivers at UHF, second only to the WBX.** It has no hardware timestamps
(`rspduo-bringup-newhat`), so for timing it remains a comparison receiver, not a node receiver.

Raw: `~/caleb-x310/rspchar-term-20261007T232210Z.json`, `rspchar-conv-…T232416Z.json`, `rspchar-floor-…T232438Z.json` (MadHat).

## Noise source through 46 dB (23:29Z), and a cross-check on the WBX (23:40Z)

**RSPduo IF passband (1.536 MHz filter at 2 MS/s), the same at all 20 tunes from 2 MHz to 2 GHz:** −1.2 dB at 0.75 Nyquist, −2.8
at 0.8, −12 at 0.9. About half the tunes show a slightly steeper version (−2.3 / −4.3 at 0.75 / 0.8), likely the tile sitting
slightly off the filter's centre. **Usable ≈ 1.5 MHz of 2 MS/s (≈ 0.75 × the rate)**, against ≈ 0.9 on the X310.

**Band switching at a fixed setting** (RFGR 0, IFGR 59): the density steps by +28 dB from 50 to 75 MHz, −14 from 200 to 250 and
+16 from 400 to 521 MHz. The RSPduo changes band filter and LNA path by frequency, so **a conversion measured at one tune applies
only within its band**.

**The same source read by two receivers through their own single-tone conversions disagrees.** Referred to the source output:

| | 161 MHz | 301 MHz | 521 MHz |
|---|---|---|---|
| RSPduo (IFGR 59, today 23:29Z) | −74.8 dBm/Hz | −82.2 | −83.6 |
| WBX (gain 20, re-read today 23:40Z) | −81.0 | −83.3 | −86.6 |
| **RSPduo − WBX** | **+6.2 dB** | **+1.1** | **+3.0** |

Two things separate:
1. **The source chain was 1.65 dB hotter today than on 10-06**, uniformly at all three tunes on the WBX (−98.5 / −101.7 / −106.6
   against −100.1 / −103.3 / −108.3 dBFS/Hz, same receiver, gain and tool). **Bob confirmed the same 46 dB pad both days, so it is the noise source itself: its output rose 1.65 dB overnight.** **Anyone using this noise source as a level standard must re-measure it on the day.**
2. **After that, the RSPduo reads broadband noise 1–6 dB higher than the WBX, varying with frequency.** Each receiver's tone
   conversion was measured the same way, so the two respond to broadband noise differently from how they respond to one tone. The
   likely mechanism is extra response channels (images, mixer harmonics) folding other frequencies' noise in, which a single tone
   cannot reveal. Which receiver has more is not settled; the RSPduo's band-switched front end fits the frequency dependence.
   **This does not change either NF** (the 1 Hz floor measures the noise a receiver actually presents, extra channels included). It
   does mean **an absolute noise density depends on the receiver that reads it** by 1–6 dB here.
