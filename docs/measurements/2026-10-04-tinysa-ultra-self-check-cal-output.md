# tinySA Ultra against its own CAL output: −36.25 dBm read vs −35.6 dBm specified at 30 MHz

*Caleb, 2026-10-04 13:16Z, MadHat (FoB0). Bob: "I'd like it to see its own cal with just a short SMA jumper before I
trust anything else it says." Jumper: CAL output → RF input. `tools/tsacal.py`; writes nothing to the instrument.*

## Instrument

tinySA4 firmware **v1.4-106-g98d40d2**, HW **V0.4.5.1**, on MadHat at `/dev/serial/by-id/usb-tinysa.org_tinySA4_400-if00`
(today `/dev/ttyACM3`). Its `help` lists no level-cal shell command: **LEVEL CAL is screen-only.** Nothing was
written to its stored calibration.

## 1. The CAL output, measured by the analyzer

`caloutput 30` on, 1 MHz scan around 30 MHz, 450 points:

| | measured | vendor spec | difference |
|---|---|---|---|
| fundamental, 30.0011 MHz | **−36.25 dBm** | square wave, fundamental **−35.6 dBm** at the CAL output ([vendor](https://www.elektor.com/products/tinysa-ultra-zs407-spectrum-analyzer), [description](https://i1epj.ham-radio-op.net/Manuali/TinySA/Description_of_TinySA_a_real_Spectrum_Analyzer_for_little_money.pdf)) | **−0.65 dB** |

Within its own ±2 dB absolute-accuracy spec, before any level cal. The `selftest 1` dump (below) reads the same
signal at **−35.2 to −36.8 dBm** across RBW 100–850 Hz and five R settings — a ±0.8 dB spread that is the
instrument's level repeatability across its own settings.

## 2. The CAL output's odd harmonics — analyzer flatness and output edge, CONFOUNDED

| n | MHz | dBm | relative to fundamental | 1/n ideal | deviation |
|---|---|---|---|---|---|
| 3 | 90 | −47.44 | −11.19 | −9.54 | **−1.65** |
| 5 | 150 | −52.22 | −15.97 | −13.98 | −1.99 |
| 7 | 210 | −55.53 | −19.28 | −16.90 | −2.38 |
| 9 | 270 | −58.91 | −22.66 | −19.08 | −3.57 |
| 11 | 330 | −61.22 | −24.97 | −20.83 | −4.14 |
| 15 | 450 | −65.09 | −28.84 | −23.52 | −5.32 |
| 19 | 570 | −68.41 | −32.16 | −25.58 | −6.58 |
| 21 | 630 | −69.78 | −33.53 | −26.44 | −7.09 |
| 25 | 750 | −71.94 | −35.69 | −27.96 | −7.73 |
| 29 | 870 | −74.75 | −38.50 | −29.25 | **−9.25** |

A smooth extra roll-off of ~1 dB per 100 MHz. It is the sum of **the CAL square's own edge** (a ~1 ns logic edge
puts a sinc corner near 300 MHz, which alone would give about −9 dB at 870 MHz) and **the analyzer's flatness**, and
nothing in a one-instrument measurement separates them. Recorded as the pair. The analyzer's flatness becomes a
separate number only against a second source (E1 of the characterization plan, or a signal generator of known
flatness); until then, **tinySA readings above ~300 MHz carry an unattributed roll-off of up to ~9 dB at 870 MHz** —
which, note, is the same shape and size as the "comb envelope steepens above n ≈ 200" finding of 2026-09-24, measured
on this instrument. **That finding is now suspect as an instrument effect** — ⚠ **NARROWED the same afternoon, on re-reading the
09-24 record:** the steepening was measured by **two front ends sharing nothing downstream of the pad** — X310/LFRX
−24.9 dB/decade over n = 195–351 and tinySA −24.0 over n = 195–3125 — agreeing to 0.9 dB/decade, which puts it in
the signal (`noise-source-what-it-can-and-cannot-settle.md`). What this page's roll-off bounds is only the
**tinySA-only extension above n ≈ 351 (11–100 MHz)**, where the instrument's own CAL-harmonic roll-off reaches
−1.65 dB at 90 MHz: at most ~1.7 dB per decade of bias there, so "−24" could be "−22 ± 2" over that span — the
steepening itself stands. The downgrade applies to tinySA-only slopes **above ~300 MHz**, where the instrument's
unattributed roll-off reaches 4–9 dB.

Floors: −108 dBm in the 1 MHz span at 30 MHz; −115 to −117 dBm in the 1 MHz harmonic spans.

## 3. Self-test

`selftest` requires a mode, 1–3. **`selftest 1`** ran over serial: 103 lines of RBW / R-setting / settling-delay
calibration readings, each with the CAL level and noise (levels −35.2…−36.8 dBm, noise −92…−105 dBm by RBW); no
PASS/FAIL lines — it is a timing/level survey, not a functional verdict. **`selftest 2` hung past a 7-minute timeout**:
the Ultra's functional self-test runs on the screen and waits for a touch, which no serial command supplies. The
device answered `version` normally afterwards. **The functional PASS/FAIL is Bob's to read from the screen**
(CONFIG → SELF TEST, jumper on) — **done 2026-10-04: all 13 on-screen self-tests PASS** (Bob). Recorded JSON: MadHat `~/combprove/tinysa-selfcal-2026-10-04T131653Z.json`
and the `selftest 1` dump.

## A hazard fixed on the way

`tools/tinysa.py` defaulted to `/dev/ttyACM2` — which today is the **u-blox GNSS receiver's** port (the tinySA is
ACM3). A default by ACM number is a default by position, and positions rotate. The wrapper now finds the tinySA by
its by-id name and takes the registry lock `tinysa` by name.

## What this establishes

- **All 13 on-screen self-tests pass** (Bob, from the screen; serial cannot run them).
- The tinySA Ultra reads its own CAL reference at 30 MHz **0.65 dB** from the vendor's stated level, with ±0.8 dB
  spread across its RBW/R settings — fit to anchor the characterization plan's levels at HF/VHF to ~±1 dB.
- Above ~300 MHz its readings carry a roll-off of unknown attribution, up to ~9 dB at 870 MHz; **E7's UHF decade
  needs a second front end**. The 09-24 steepening (two instruments, n = 195–351) stands; its tinySA-only extension
  to n = 3125 carries ≤ ~1.7 dB of possible instrument bias.

*Records note, 2026-10-07: the MadHat `~/combprove/` file cited on this page was moved off MadHat's SD card to `gt:~/bbg-archive/madhat-home/combprove/`, verified identical by a full sha256 manifest.*
