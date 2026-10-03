# BBG3, a "Blog V4" clone: tuner-mode only, and a terminated baseline whose loudest spurs are the crystal

*Caleb, 2026-10-03, MadHat (FoB0). First characterization of a new receiver, in the order the record now
requires: identify → prove the wired branch by ADC liveness → terminated baseline on what is live.*

## The receiver

Bob's words: *"Chinese clone of an RTL-SDR Blog V4. Definitely not genuine. May be a V3 inside."* Named **BBG3**
(Bob). Plugged into MadHat in place of **BBG1, which is OUT** (Bob's swap, confirmed; change notice sent).

| | measured |
|---|---|
| EEPROM strings | `RTLSDRBlog` / `Blog V4`, PID 0x2838 |
| tuner (librtlsdr) | **Rafael Micro R828D**; driver prints *"RTL-SDR Blog V4 Detected"* |
| serial | was `00000001` (the vendor default `radiolock` refuses); burned **`BBG3`** with `rtl_eeprom -d 0 -s BBG3` |
| direct-sampling branches | **both read the unwired signature** (below) |

**So "V3 inside" is ruled out:** the tuner is the R828D and the HF path is V4-architecture — through the
upconverter into the tuner — whatever the board's provenance. Whether the upconverter is a faithful copy is
*not* established here.

**A lesson on the way (cost two failed runs):** after `rtl_eeprom -s`, the EEPROM reads back the new serial
immediately, but **the USB string descriptor keeps the old one until the device is POWER-cycled**. A
`USBDEVFS_RESET` port reset re-enumerates without reloading the RTL2832U's descriptors from EEPROM, and the
sysfs `authorized` toggle does not either. So `serial_of()` — which reads the descriptor — kept returning
`00000001` and the tool reported "BBG3 NOT ATTACHED" with the dongle plugged in. A physical replug fixed it.
`uhubctl` would do it remotely; it is not on MadHat.

**A second lesson, the fossil row of CLAUDE.md applied:** the first sweep died with `RadioUnknown('rtl-BBG3')`
*after* the registry had BBG3 in it — because `adcsweep.py` inserted `/home/bob` into `sys.path` ahead of
`/home/bob/tools`, and `/home/bob/radiolock.py` is a stale copy whose `radios.json` predates even NESDR1.
`/home/bob` on MadHat still holds stale `radiolock.py`, `radios.json`, `rtldirect.py`; the tool now imports
from `~/tools` only, and the fossils are left for Bob to retire.

## 1. ADC liveness, both branches: unwired

`tools/adcsweep.py --serial BBG3 --branches 1 2`, 2.048 MS/s, 1 s per point, **no comb, no antenna** (the test
does not need them; pins read `2 0 / 2 1`, not re-armed). Whatever was on the connector during this test does
not change its answer.

| tune MHz | `direct=1` codes / rms LSB / peak | `direct=2` codes / rms LSB / peak |
|---|---|---|
| 0.5 | 5 / 3.73 / 0.0355 | 4 / 2.73 / 0.0277 |
| 1.0 | 3 / 1.72 / 0.0200 | 3 / 1.47 / 0.0166 |
| 2.0 – 14.0 (7 tunes) | **1 / 0.71 / 0.0055 at every tune** | **1 / 0.71 / 0.0055 at every tune** |

That is **bit-identical to BBG0's known-unwired I branch** (1 code, 0.71 LSB rms, peak 0.0055 at every tune,
`2026-09-27-nesdr1-wired-branch-is-Q.md`) from 2 MHz up, with a few codes of coupling at 0.5–1 MHz on both —
the *uniformly stuck* pattern that the record says is what UNWIRED looks like, as opposed to live-then-cut-off
(a fault). Both branches, same pattern. **Verdict: no direct-sampling input is wired; BBG3 is tuner-mode only,
and its HF is the V4 upconverter path in tuner mode.** Registry: `direct_branch: 0`, basis recorded.

Consequence Survey drew, and it belongs here: **the comb reaches this receiver only through the tuner.** The
MF/HF comb rows that were BBG1's RF proof on this chain (+69/+66/+54/+39 dB) have no counterpart on BBG3; the
UHF comb through the tuner is its proof path — the same path the antenna-leg pad decision concerns.

## 2. Terminated baseline, tuner mode, at three gains

`tools/birdies.py --serial BBG3 --mode tuner --gain G --tunes 5e6 10e6 100e6 162.55e6 519e6`, 2.4 MS/s,
2²¹ samples, 3 reps per window, gate +19.2 dB over the window median (expected noise maximum +13.2 dB for
2²¹ bins, +6 dB margin), DC ±3 kHz and the outer 6 % of each band edge excluded. Records persisted on MadHat
as `~/birdies/rtl-BBG3-tuner-g{0,29.7,49.6}-2026-10-03T22*Z.json`; later runs at the same gain diff against them.

⚠ **Input: a 50 Ω load at the dongle, ASSUMED** — Bob's instruction was *"start with one of those terminated"*
and he replied *"Continue"* when asked to confirm; the operator did not see the connector. Recorded as such in
every JSON (`--input`). If no load was fitted, the floors below are still the converter's at the two lower
gains, but the gain-49.6 floor and every spur attribution must be re-taken.

### Floors — and why the two lower gains are the converter, not the receiver

| gain dB | ADC peak (× 127.5 = LSB) | floor at 5 / 10 / 100 / 162.55 / 519 MHz (dB) |
|---|---|---|
| 0 | 0.0124 – 0.0166 → **1.6 – 2.1 LSB** | −114.44 / −114.46 / −114.47 / −114.48 / −114.48 |
| 29.7 | 0.0166 – 0.0200 → **2.1 – 2.5 LSB** | −113.59 / −113.82 / −114.05 / −113.39 / −113.87 |
| 49.6 | 0.047 – 0.084 → **6 – 10.7 LSB** | −106.44 / −107.09 / −106.56 / **−102.16** / −107.14 |

At gain 0 the five floors agree to ±0.04 dB and the converter sees ~2 LSB of noise: **that is the 8-bit
quantization floor, not the front end.** At 29.7 dB — this project's standard tuner gain — the floor rises
less than 1 dB and the peak is 2.5 LSB: *still* quantization-dominated. Only at 49.6 dB does the terminated
front-end noise clear the converter, by 7–12 dB, and only then does the floor differ between bands — highest
at 162.55 MHz, where two lines also sit. **Method consequence:** a terminated baseline on an RTL dongle must
include the top of the gain table, or it characterizes the ADC and calls it the receiver.

### Spurs, and which side of the gain stage each sits on

A spur **ahead of** the tuner's gain stage scales with gain (input-referred); one **after** it (ADC, DDC, USB,
coupling into baseband) holds a fixed absolute level, so its dB-over-floor *falls* as the floor rises. Three
gains separate them:

| line (MHz) | window | +dB over floor at g0 / g29.7 / g49.6 | reads as | identity |
|---|---|---|---|---|
| **518.400** | 519 | — / **+38.1** / **+52.4** | input-referred (+14 for +20 dB gain) | **= 18 × 28.8 MHz exactly — the crystal.** 90 kHz above the ch22 pilot (518.309441) |
| **100.800** | 100 | +13.2 (sub-gate) / +16.1 / +24.6 | input-referred | **= 7 × 14.4 MHz — half-harmonic of the crystal** |
| 520.000 | 519 | — / +21.5 / +34.7 | input-referred (+13) | round 520.0; unattributed |
| 5.480 | 5 | — / +36.6 / +50.6 | input-referred (+14) | upconverter path; unattributed |
| 9.960 | 10 | — / +34.8 / +44.5 | input-referred (+10) | upconverter path, 40 kHz below the tune; unattributed |
| 163.200 | 162.55 | — / +23.0 / +31.1 | input-referred (+8) | unattributed |
| **9.090** | 10 | **+32.6 / +28.9 / (below top-4 at 49.6)** | **after the gain stage** (constant absolute) | internal; unattributed |
| **161.960** | 162.55 | **+39.6 / +35.7 / +23.8** | **after the gain stage** (constant absolute ≈ −75 dB) | internal, OR off-air leakage through the load (161.950 is marine VHF ch 25); a re-run at another hour separates them |
| 10.25, 10.80, 9.60, 4.78, 4.08 | 5, 10 | appear only at 49.6 | input-referred, weak | unattributed |
| 100.007 / 99.995 / 100.004 | 100 | only at 49.6, +19 to +23 | a cluster at the tune | likely the tune's own structure; unattributed |

**The one that matters operationally is 518.400 MHz.** It is the crystal's 18th harmonic, input-referred,
+38 dB over the floor at the standard gain and +52 at maximum, **90 kHz from the ATSC ch22 pilot**. Any ch22
work on BBG3 that widens its pilot window past ±90 kHz, or masks by a fixed offset, will meet it; the
mask-by-measured-amplitude rule (`2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md` §3d) handles it, a
fixed-width mask does not. Whether BBG0/NESDR1 carry the same line at the same strength is one `birdies` run
each; the 28.8 MHz crystal is common to all three, the coupling into the tuner input is not.

## What this establishes, with its conditions inside the sentences

- BBG3 (`RTLSDRBlog / Blog V4` EEPROM, R828D) **reads the unwired signature on both direct-sampling branches
  over 0.5–14 MHz at 2.048 MS/s**, so it is tuner-mode only; HF is the upconverter path.
- **With a 50 Ω load assumed at the dongle**, in tuner mode at 2.4 MS/s, the terminated floor is the converter's
  (−114.5 dB, ~2 LSB) at gains 0 and 29.7 and the front end's (−102 to −107 dB) at 49.6.
- Its two loudest input-referred spurs are the crystal: **518.400 = 18 × 28.8 MHz** and **100.800 = 7 × 14.4 MHz**.

## What is NOT established

- The board's provenance (genuine V4 or clone), and whether the upconverter path performs as a genuine V4's.
- Whether the load was fitted (assumed), and therefore the 49.6 dB floors and every spur's absolute level.
- The identity of 161.96, 163.20, 520.0, 5.48, 9.96 MHz. 161.96 needs a second run at another time of day.
- Anything about the comb on this receiver: not injected, not measured. The UHF-through-the-tuner path is next,
  and it is the path the antenna-leg pad decision concerns.
- The NESDR Nano 3 (R820T2, 0.5 ppm TCXO per vendor) — not yet plugged in; same order of work applies.
