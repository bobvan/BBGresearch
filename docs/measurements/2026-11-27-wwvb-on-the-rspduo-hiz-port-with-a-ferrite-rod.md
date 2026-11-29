# WWVB received on the RSPduo's Hi-Z port with a small ferrite rod, and identified by its pulse-width code

**2026-11-27 22:53–22:55Z · Hardy (captures), Bob (wiring) · MEASURED.** A pre-trip check for London (12-06 to 12-12):
can the RSPduo, which we own, serve as the LF receiver with a rod and no amplifier? At 60 kHz, on this evening, yes.
**An existence result, not a sensitivity figure:** one evening, indoors, beside a working bench.

## Conditions

| | |
|---|---|
| receiver | SDRplay RSPduo (serial 1905005D32) on MadHat, single-tuner mode, antenna read back **"Tuner 1 Hi-Z"** |
| antenna | one ferrite rod from the Everset ES100 kit, **10 mm × 60 mm**, winding lumped at one end, 2.7 Ω DC, a tuning capacitor presumed under the heat-shrink (see the noise hump below). Axis **north–south** (Bob's words), i.e. roughly broadside to Fort Collins. (Withheld for a day under the site-privacy policy and restored 2026-11-29: the policy as clarified keeps directions to *nearby* things and anything to the degree out, and this says only that Fort Collins lies roughly east–west of the Chicago metro.) On a window ledge ~2 m from the receiver, on twisted pair to terminals **P and N; GND empty** |
| settings | centre 75.000 kHz, 250 kS/s, bandwidth 200 kHz, IFGR 40 dB, RFGR 0, AGC off (all read back) |
| captures | c1 opened 22:53:48Z, closed 22:53:58Z; c2 opened 22:54:16Z, closed 22:54:26Z. 2,000,000 samples (8.0 s) each, both **clean** (0 overflows, 0 timeouts; wall-clock rate error +38 and −8 ppm) |
| headroom | peak 0.030 of full scale, rms 0.012, clip fraction 0 [c2; c1's printed levels were mis-scaled by 32768, a script error fixed between the captures; its ratios are unaffected] |
| reference state | no comb or PPS involved in the measurement; MadHat's own comb and PPS were running as usual |
| tool | `tools/lfrod.py` (takes the `rspduo` lock before opening; refuses in the bench's blackout minutes; raw to RAM only) |
| raw | gt `/exp/hardy/wwvb-rspduo-20261127/` (both captures, the per-capture JSON, the capture log; unreplicated bulk storage) |

## Result

| statistic | c1 | c2 | controls |
|---|---|---|---|
| **band power, ±5 Hz at 60.000 kHz**, over the same band at 57.0 / 58.5 / 61.5 kHz | **+21.1 / +19.9 / +14.3 dB** | **+21.0 / +20.7 / +13.2 dB** | the three control bands are the comparison |
| **narrowband squared line** (mix to 0, boxcar to 200 Hz, square, FFT; max over median of 1,600 bins) | **19.4 dB**, carrier offset +0.5 Hz | **19.4 dB**, +0.5 Hz | 9.8–11.0 dB at 57.0 and 61.5 kHz, at scattered offsets |
| plain-carrier score (max of 321 bins within ±20 Hz, over the median of ±200 Hz) | 22.3 dB at +0.6 Hz | 22.4 dB at +0.25 Hz | 7.2–12.1 dB. ⚠ The maximum of 321 noise bins is itself ~8–10 dB over the median, so only the excess counts |

**Identification: the 60 kHz envelope carries a pulse-width code, one pulse per second, in three widths.** In 50 ms steps
(about ±10 Hz), the envelope drops 6–10 dB below its median once a second, and the drop lasts:
- c2: 0.5, 0.2, **0.8**, 0.25, 0.2, 0.5, 0.5, 0.25 s in its eight seconds;
- c1: mostly 0.2 s, with one of 0.5 s.

Folded at 1 s, c1 shows a −6 to −8 dB notch over 0.2 s and c2 a −4 to −9 dB notch over 0.25 s. The same envelope at 57.0
and 58.5 kHz shows no such structure in either capture. Widths of 0.2, 0.5 and 0.8 s are WWVB's amplitude time code
(0, 1 and marker) [A: the three widths and the 17 dB drop are from memory and from the hive; NIST's format documents
confirm the legacy AM/pulse-width code continues alongside a 180° phase modulation added in 2012, but the search did
not return the figures themselves]. **A lab source with a 1 Hz square wave, such as our own PPS, has one width, not
three**, which is what separates this from the "WWV 10 MHz" that turned out to be a laboratory carrier
(`2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`; Caleb's caution on this result).

**The rod is tuned.** The noise floor has a hump of ~16–17 dB over 58–65 kHz (median of 30 Hz cells, against 30–40 kHz),
strongest in 62–65 kHz. So the capacitor is there, the resonance sits near 62–64 kHz with the 2 m lead and the 1 kΩ
port loading it, and it is broad.

## What this does not show

- **No rod-disconnected capture was taken** (it would have meant more handling at a bench that is mid-run). The 57,
  58.5 and 61.5 kHz bands control for broadband noise. They do **not** control for something at 60 kHz entering by
  another path; the three pulse widths do that job instead.
- **The drops are 6–10 dB, not WWVB's nominal depth.** The filter's noise sets the floor of the notch: the line is
  only ~14–21 dB over the neighbouring noise.
- **The notches were not aligned to the UTC second.** The log records each capture's start to 1 s only, so alignment
  to tens of ms could not be checked. A later capture should record the first sample's host time.
- **The phase modulation was not decoded.** A squared line is given by a plain carrier too, so the squaring test
  shows a carrier that survives squaring, not the BPSK itself.
- **Nothing about 100 kHz.** This rod is tuned near 60 kHz; eLoran needs it untuned (capacitor removed) or another rod.
  The floor at 90–110 kHz here is 16–18 dB below the hump.
- **Not timing.** No comb or PPS was injected into the rod's path, and the RSPduo has no sample timestamps.
- Selecting the Hi-Z port takes Tuner 1 off its 50 Ω port, which sits on MadHat's shared resistive network. Its
  neighbours may have seen nanosecond-level steps at 22:53:48–58Z and 22:54:16–26Z; the RSPduo was restored to
  "Tuner 1 50 ohm" (read back 22:54:39Z).

Sources: [NIST enhanced WWVB broadcast format](https://www.nist.gov/document/nist-enhanced-wwvb-broadcast-format-101-2013-11-06pdf).

*Added 2026-11-28 (from Survey's and the lead's notices; their measurement, not mine):* later captures on the same rod
show **a strong 32 kHz square wave about 53.65 ppm low of the GNSS scale**, so not MadHat's disciplined comb. ~~The
candidate is TimeHat's i226, whose SDP0 has been armed at 32 kHz since 2026-10-12 on a PHC nobody steers.~~ *Corrected
2026-11-28 (the lead, measured on Survey's 02:19:51Z capture): it is not a comb from any PHC.* It is a train of pulses at
**8 kHz, the USB 2.0 high-speed microframe rate**, about 15 µs wide, with a line at every multiple of 8 kHz and nulls at
64/72 and 112/120 kHz. TimeHat's SDP0, a nixie clock and an ESP32 clock were each switched off with no change. Which
device and host emit it, and whether it arrives by radiation or by conduction through the receiver, are not established. This page
never attributes a line to MadHat's comb, and its controls (57.0, 58.5, 61.5 kHz) were chosen clear of 64 kHz; but a
reader should take any 32/64/96 kHz line in these two captures as **probably that free-running source, not ours**.
The noise hump over 58–70 kHz is a median over 30 Hz cells across a 12 kHz span, which single lines cannot move, so
the "rod is tuned" reading does not depend on it. Survey's follow-up (rod A against rod B, the frame read off the air,
a PPS picked up from a wire beside the rod) is hers to report.

**The same ladder is in this page's two captures (re-read 2026-11-28, mine) [M]:** maximum within ±1 Hz of each multiple
of 8 kHz on the 53.65 ppm-low scale, over the median of ±150 Hz, 0.125 Hz bins:

| | 32 k | 40 k | 48 k | 56 k | 64 k | 72 k | 80 k | 88 k | 96 k | 104 k | 112 k | 120 k | 128 k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c1, dB | +34 | +28 | +16 | +8 | +9 | +7 | +18 | +24 | +22 | +10 | +8 | +6 | +8 |
| c2, dB | +34 | +28 | +15 | +11 | +9 | +9 | +21 | +24 | +20 | +13 | +10 | +9 | +8 |

Half-way controls (44, 52, 68, … 132 kHz, the same statistic) read +1 to +12 dB, so values under ~12 dB are not
detections; 60 kHz reads +22 dB there because it is WWVB. The nulls at 64/72 and 112/120 kHz are as the lead found. So
**88 and 96 kHz carry lines 20–24 dB over the floor inside the eLoran band** on this bench, and "the floor at
90–110 kHz" quoted above is a median that those lines do not move.
