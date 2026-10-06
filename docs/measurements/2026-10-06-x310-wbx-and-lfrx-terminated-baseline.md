# X310: WBX-120 and LFRX into 50 Ω loads — terminated baseline, 2026-10-06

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

## Next (needs hands)

1. **Known-source path into each board**, the same one the five dongles had: a tick-clean PEROUT through pad B
   (29.84 dB), with an SDP-at-1 Hz floor control. That gives absolute gain and noise figure for the WBX at
   161/301/521 MHz and the LFRX at HF, and the passband from the noise source. TimeHat's i226 eth1 RX path is
   dead (since boot, per PePPAR-Fix), so TimeHat cannot host the X310; its PEROUTs still work locally and can be
   the source.
2. **BasicRX swap.** Worth doing: it has no mixer and no LO, so it is the bench's LO-free reference
   (`2026-09-18-comb-offset-is-not-an-LO.md`), and with the X310's GNSSDO+-referenced timestamps it is the most
   direct route to an absolute receiver-delay anchor.
3. Recheck the 700 MHz raster with a second load, and identify the ~2.5 kHz modulation on the 10 MHz leak.
