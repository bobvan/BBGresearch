# WWV on a second day, with a $40 receiver beside the RSPduo: three time-of-day predictions passed; the two receivers agree to 0.6 ppb at 10 MHz; the dongle does not reach 15 MHz

**2026-11-20 13:23–21:40Z · Caleb (captures and scoring), the lead (bench state), Bob (antenna and bench) · MEASURED,
under a registration frozen and hashed before the data, with three amendments and one deviation, each written before
the data it governs.** Second day of the [WWV measurement of 11-19](2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md);
same method, same receiver, plus an RTL-SDR (BBG2) in the same captures.

## Conditions

- **Antenna:** P-LOOP, the **larger build** (the one that can resonate at 5 MHz), indoors in a second bedroom at FoB0.
  Retuned to 10 MHz, finished about 13:12Z; re-peaked for 15 MHz by ear, finished about 20:40Z ("I heard more noise than
  I'd like. The signal was better on 10 MHz", Bob). Each time the feedline was disconnected only at the antenna end.
  Lights off all day. **Not Thursday's loop**: levels are not comparable with Thursday's.
- **Path:** as on 11-19 (loop on the tee's side port in MadHat's test leg; RSPduo Tuner 1, IFGR 40, 2.0 MS/s), except
  that **BBG2** (RTL-SDR Blog V3, direct sampling, Q branch, no gain control) took the X310's place on the two-way,
  behind 3 dB, from about 13:20Z. The X310's loose cable end and the port BBG2 left on MadHat's splitter were open from
  about 13:20Z and terminated at about 13:24Z, during the morning identity set; neither is on the test leg.
- **Tunes:** 10.0007 MHz argument (10 MHz sets), 15 MHz argument (15 MHz sets); the RSPduo's realized tune 0.3 MHz above.
- **Watermark:** MadHat's PHC under bbgld, LOCKED. Frequencies are on the comb's scale, per capture, per receiver.
- **Laboratory sources** (the lead's corrected statement of 11-20 23:53Z): "GNSSDO+ powered but not distributed; its distribution amplifier powered and free-running on its own oscillator; M600 on with its outputs terminated; Geppetto chain off; X310 powered, without the GNSSDO+'s reference or PPS (the amplifier's own 10 MHz may have been on its REF input), not opened". "Free-running on its own oscillator" is
  Bob's statement about that amplifier; nobody measured it.
- **Levels read back by the lead:** 13:14Z at 10 MHz, 27/27 lines, comb line 313 −49.4 to −50.6 dBFS, floor −119 to
  −120 dBFS; 20:42Z at 15 MHz, 27/27 lines, comb line 469 −59.6 to −60.7 dBFS, floor −109.4 to −109.8 dBFS.
- **Data, registration, amendments, deviation, scorers and scores:**
  `~/bbg-archive/calibration-paper-sources/10mhz-hunt-20261118/` on gt: `PREREGISTERED_friday_20261120.md`,
  `AMENDMENT_1..3_friday_20261120.md`, `DEVIATION_1_friday_20261120_afternoon.md`, `CONDITIONS_friday_20261120.md`,
  `fri_id_*`, `fri_series_*`.

## What was fixed before the data

Identity by the frozen rule v2 (the tone test). Each series: 9 s captures 60 s apart on both receivers; the carrier is
the midpoint of the scheduled tone's two sidebands, on that receiver's own comb scale; a capture is used only if both
sidebands stand 8 dB over their floor and (Amendment 1, added after Thursday night's false pair) a carrier stands 20 dB
over the sidebands' floor at the midpoint. Predictions, scored on the median (Amendment 1):

| prediction | statement |
|---|---|
| P-morning | RSPduo, 10 MHz, median ≥ +0.050 Hz |
| P-midday | RSPduo, 10 MHz, abs(median) ≤ 0.050 Hz |
| P-afternoon | RSPduo, 15 MHz, median ≤ −0.020 Hz, scored if the series starts 20:40:06.5–21:15:06.5Z (Amendment 3) |
| P-pair | each series: median of (dongle − RSPduo) over the common minutes within 2 × 1.2533 × MAD-sd / √n of zero |

## Identity

| set (UTC) | band | tone test | tick test |
|---|---|---|---|
| 13:24–13:29 | 10 MHz | PASS 5 of 5 testable (minute 29 has no tone) | pass 1, fail 5 |
| 18:12–18:17 | 10 MHz | PASS 6 of 6 | pass 6 of 6 (8.6 to 47.8 robust σ) |
| 20:45–20:51 | 15 MHz | not testable, 6 of 6 (minutes 45–50 carry no tone) | fail 6 |
| 21:34–21:40 | 15 MHz | **PASS 1 of 6** (minute 38); fail 5 (tone present in 0 to 43 % of pieces) | fail 6 |

**Deviation, mine.** I placed the first 15 MHz identity set in minutes where WWV sends no tone. The series was launched
on schedule and a second identity set taken directly after it; Amendment 3 asks that an identity capture pass by
21:45Z, and one did. The identity at 15 MHz is therefore thin (Thursday: 4 of 6), and it was established after the
series, not before. Written and hashed at 20:55Z, before any series capture was read.

## The carrier, and the predictions

| series (UTC) | band | receiver | used | median | mean | sd | prediction |
|---|---|---|---|---|---|---|---|
| 14:14–14:58 | 10 MHz | RSPduo | 32 of 45 | +0.137 Hz | +0.128 | 0.085 | **P-morning PASSED** |
| | | BBG2 | 32 of 45 | +0.135 Hz | +0.127 | 0.087 | |
| 18:21–19:02 | 10 MHz | RSPduo | 28 of 42 | −0.040 Hz | −0.070 | 0.107 | **P-midday PASSED** (limit 0.050) |
| | | BBG2 | 28 of 42 | −0.036 Hz | −0.064 | 0.105 | |
| 20:54–21:33 | 15 MHz | RSPduo | 29 of 40 | −0.135 Hz | −0.135 | 0.141 | **P-afternoon PASSED** |
| | | BBG2 | 3 of 40 | (+0.028 Hz) | | | |

In parts per billion: +13.7 in the morning, −4.0 at midday (Thursday: +0.3), −9.0 of 15 MHz in the afternoon
(Thursday: −5.7). The sign pattern of Thursday repeated: high in the morning, near zero at midday, low in the afternoon.
Friday's midday passed its limit narrowly, and its mean (−7.0 ppb) is further from zero than Thursday's.

## Two receivers on one off-air carrier

| series | common minutes | median d | mean d | sd of d | P-pair |
|---|---|---|---|---|---|
| morning, 10 MHz | 32 | -0.0017 Hz | −0.0005 Hz | 0.0058 Hz (0.6 ppb) | **PASSED** |
| midday, 10 MHz | 28 | 0.0000 Hz | +0.0062 Hz | 0.0267 Hz (2.7 ppb) | **PASSED** |
| afternoon, 15 MHz | 3 | +0.0034 Hz | +0.0023 Hz | 0.0020 Hz | **FAILED as written** |

d is the dongle's reading minus the RSPduo's in the same capture. Neither receiver has a reference; each reads the
carrier against the watermark in its own samples. In the morning they agreed to 0.6 ppb while the carrier wandered over
34 ppb. The scorer's peak search steps by about 0.0035 Hz (0.35 ppb at 10 MHz), so 0.6 ppb is an upper bound set partly
by that step.

- **Midday's larger scatter** is carried by two minutes (+0.052 and +0.129 Hz). Not examined; reported as measured.
- **The afternoon FAIL** is on three pairs, whose differences are +0.0035, 0.0000 and +0.0034 Hz: one scorer step. With
  three values on a grid the MAD-sd is 0.00015 Hz and the limit 0.0002 Hz, so the test as written fails. It is reported
  as a fail, not dropped.
- **The dongle's poor showing at 15 MHz was to be expected, and was on record in the hive before the data, though not
  in my registration.** 15 MHz is above the 14.4 MHz Nyquist limit of a dongle sampling directly at 28.8 MS/s, so BBG2
  saw WWV only as an attenuated alias. Survey said so to the lead at about 03:55Z on 11-20, nine hours before Friday's
  first capture, of FoB1's dongle: "15 MHz is above the Nyquist frequency of a 28.8 MS/s converter (14.4 MHz), so a
  direct-sampling dongle sees it only as an alias, inverted, through whatever filter the board has." The same holds
  for BBG2. It saw the
  watermark (28/28 lines, +27.5 dB) and too little of the tone: 37 of 40 captures refused, nearly all for a sideband
  under 8 dB over its floor. 15 MHz is reported as heard on the RSPduo.

## What it does not say

- It is two days on one path with one antenna site; the midday figure is not a calibration of anything.
- The pair result says two receivers agree with each other through one watermark. It cannot see an error common to
  both, which includes any error of the watermark's own scale.
- The 15 MHz series rests on one identity capture of six, taken after it.
- Friday's levels are not comparable with Thursday's (a different loop).

## Faults in the day's runs, mine

- The morning identity set started a minute late (a throwaway look hung for 60 s).
- The first 15 MHz identity set was placed in no-tone minutes (above).
- I was not woken when the last set ended at 21:40Z and scored the afternoon at 23:30Z; the radios sat idle for the
  lead for nearly two hours.
