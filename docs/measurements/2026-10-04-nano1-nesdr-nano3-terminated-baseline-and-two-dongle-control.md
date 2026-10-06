# NANO1 (NESDR Nano 3): tuner-only, terminated at three gains — and two dongles on one port make each other's control

*Caleb, 2026-10-04 00Z, MadHat (FoB0), port 1-2, the same port BBG3 occupied an hour earlier. Bob: "plugged in and
terminated" — so this time the 50 Ω load is STATED, not assumed.*

## The receiver

NooElec NESDR Nano 3 (vendor: RTL2832U + R820T2, 0.5 ppm TCXO, MCX connector, aluminium case; doclib
`nesdr-nano3-3090`). Generic Realtek EEPROM strings (`RTL2838UHIDIR`), librtlsdr reports `Rafael Micro R820T`.
Serial burned **`NANO1`** (Bob's name); the USB descriptor again needed a POWER cycle to show it (see the BBG3
page). It did not enumerate on the first insertion — its 17 mm body was not fully seated; no kernel log entry at
all is what "not making contact" looks like, as opposed to a descriptor-read error.

## 1. ADC liveness, both branches: unwired (expected — the Nano 3 has no direct-sampling mod)

`tools/adcsweep.py --serial NANO1 --branches 1 2`, 2.048 MS/s, 0.5–14 MHz, no comb, no antenna, pins read `2 0 / 2 1`.

| tune MHz | `direct=1` codes / rms LSB / peak | `direct=2` codes / rms LSB / peak |
|---|---|---|
| 0.5 | 4 / 2.72 / 0.0277 | 3 / 1.53 / 0.0166 |
| 1.0 | 3 / 1.47 / 0.0166 | **1 / 0.71 / 0.0055** |
| 2.0 – 14.0 | **1 / 0.71 / 0.0055 at every tune** | **1 / 0.71 / 0.0055 at every tune** |

The unwired signature on both — the same as BBG3 and as BBG0's known-unwired I branch. **Tuner-mode only**;
registry `direct_branch: 0`, measured. (librtlsdr prints `[R82XX] PLL not locked!` on every direct-mode open of
this board; it still touches the tuner in direct mode. Harmless here, but a line to recognise.)

## 2. Terminated baseline, tuner mode, 100 / 162.55 / 519 MHz, gains 0 / 29.7 / 49.6

`tools/birdies.py --serial NANO1 --mode tuner --gain G --tunes 100e6 162.55e6 519e6`, 2.4 MS/s, 2²¹ samples,
3 reps, gate +19.2 dB over the window median. Records: MadHat `~/birdies/rtl-NANO1-tuner-g{0,29.7,49.6}-2026-10-04T0004*Z.json`.

| gain dB | ADC peak → LSB | floor at 100 / 162.55 / 519 MHz (dB) | what the floor is |
|---|---|---|---|
| 0 | 0.0166 → **2.1** | −114.21 / −114.22 / −114.22 | the 8-bit converter |
| 29.7 | 0.0229 → **2.9** | −113.21 / −113.14 / −113.27 | still the converter |
| 49.6 | 0.056–0.069 → **7–9** | −106.41 / −105.99 / −104.86 | the front end |

Same lesson as BBG3, now on a second board: **a terminated RTL dongle at the standard gain gives ~3 LSB of noise,
and its "floor" is quantization.** The front end appears only at the top of the gain table.

### Spurs, sorted by gain scaling, and compared with BBG3 on the same port an hour earlier

| line (MHz) | NANO1 +dB over floor, g0 / 29.7 / 49.6 | BBG3, same | reads as | identity |
|---|---|---|---|---|
| **518.400** | — / **+47.0** / **+56.2** | — / +38.1 / +52.4 | input-referred, both boards | **18 × 28.8 MHz, the crystal.** NANO1 carries it **~5–9 dB hotter** than BBG3 |
| **100.800** | +15.5 / **+36.8** / **+46.6** | +13.2 / +16.1 / +24.6 | input-referred, both | **7 × 14.4 MHz**, the crystal's half-harmonic. NANO1 **~20 dB hotter** |
| **520.000** | +16.5 / +47.8 / +56.5 | — / +21.5 / +34.7 | input-referred, **both boards** | not the crystal (28.8 × 18.06). **Common to two different boards → environmental or host-borne (MadHat, port 1-2), not dongle-internal** |
| **161.960** | +35.9 / +33.2 / (below 163.2) | +39.6 / +35.7 / +23.8 | constant absolute, **both boards** | **common → environmental or host-borne.** 161.950 is marine VHF ch 25; a run at another hour decides |
| **163.200** | — / +32.7 / +42.4 | — / +23.0 / +31.1 | input-referred, **both** | common → environmental or host-borne; unattributed |
| 100.0074 / 99.9949 | +19.5 (29.7) / +33.1, +31.5 (49.6) | +23.1, +20.6 (49.6) | at the tune, both | tune-related structure, unattributed |
| **a 14.24 kHz raster, 149 lines, 100 MHz window, 49.6 only** | +20 to +30 dB | BBG3: 5 lines, modal 9.4 kHz | ~~NANO1-specific~~ **MadHat-borne — RETRACTED 2026-10-06** | a dense raster at max gain only. ~~this is the one line family that is this board's own~~ — **gone on TimeHat** (same NANO1, same load, same tunes and gains: 1 spur at 100 MHz / 49.6 vs 149), so it came from MadHat's host or bench, not the board. See the 2026-10-06 section below. |
| 21 lines, modal 9.84 kHz, 162.55 window, 49.6 | ~+27 | BBG3: 2 lines | NANO1-specific | unattributed |
| 518.30906 | — / — / +24.9 | — | NANO1 at 49.6 only | **within 300 Hz of the ATSC ch22 pilot (518.309441)** — with a 50 Ω load. Leakage of the real pilot through the load/shield at max gain is the first suspect; a run with the load swapped for a shield cap decides |

**The two-dongle control is the method result here.** With one receiver, 161.96 / 163.20 / 520.00 would have gone
into the record as "NANO1's spurs". With BBG3 measured on the same port an hour earlier, every line that appears
on *both* boards at comparable absolute level is shown to come from the environment or the host, and only the
14 kHz raster (and the crystal harmonics' *strength*) is NANO1's own. ⚠ *(Retracted 2026-10-06 for the raster: a two-HOST control showed it is
MadHat's, not NANO1's — the two-board control separates board from host only when the boards share a host, and both did.)* Same shape as *per-receiver claim vs per-leg
claim* in the glossary: the record names a source; the measurement constrains a sum; a second instrument separates
them. **Terminated baselines should be taken on two boards back to back whenever two are to hand.**

## ⚠ The crystal harmonics sit EXACTLY on the comb grid

28.8 MHz = **900 × 32 kHz**, so every harmonic of the dongle's crystal lands on a 32 kHz grid position:
518.400 MHz / 32 kHz = **16,200**, 100.800 / 32 kHz = **3,150**. Those are **even** n — the empty windows of the
PEROUT comb at HF, but at UHF the even family sits within ~1 dB of the odd and is fitted. A +47 to +56 dB line
sitting on grid position n = 16,200 **is a comb line to the harmonic fit** unless masked, and it is 90 kHz from
the ch22 pilot. This is the `comb-frequency-vs-receiver-adc-rate.md` degeneracy (28.8e6 / 32e3 = 900) wearing a
different coat: there the ADC-rate fold put harmonic m onto 900−m; here the crystal's own harmonics put a spur onto
n = 900k. **Any harmonic fit on an RTL dongle at UHF must exclude n ≡ 0 (mod 900) from the fit, by construction,
not by amplitude** — the two crystal lines above are both stronger than the comb lines around them would be.

## What this establishes, conditions inside the sentences

- NANO1 (NESDR Nano 3, R820T2) **reads the unwired signature on both direct-sampling branches, 1–14 MHz at
  2.048 MS/s**: tuner-mode only.
- **With a 50 Ω load at the dongle (stated by Bob)**, in tuner mode at 2.4 MS/s on MadHat port 1-2, its terminated
  floor is the converter's (−114 dB, 2–3 LSB) at gains 0 and 29.7 and the front end's (−105 to −106 dB) at 49.6.
- Its crystal harmonics 518.400 and 100.800 MHz are input-referred and **5–9 and ~20 dB hotter than BBG3's** on
  the same port.
- Lines at 161.96, 163.20 and 520.00 MHz are **common to two different boards on this port** and therefore not
  dongle-internal.

## What is NOT established

- The source of the common lines (environment vs host), of the 14 kHz raster, and of 518.309 at max gain.
- Anything about the comb on this receiver: not yet injected. Next: the watermark through the tuner with the
  combiner's antenna port terminated, comb proven from the RF at VHF/UHF (`require_signals` / `combverify`), with
  n ≡ 0 (mod 900) excluded from the fit.
- Whether the comb at the pads MadHat carries (3 dB PPS / 13 dB comb, set for BBG1 direct-sampling MF) is the right
  level for a tuner-only receiver at UHF.

## 2026-10-06 — the same NANO1 on a second host: floor reproduces to 0.1 dB, the 14 kHz raster does not (TimeHat)

Same dongle (serial read back), same kind of 50 Ω load, same tunes (100 / 162.55 / 519 MHz), same gains and rate, on **TimeHat**
instead of MadHat, 2.5 days later; `birdies.py` diffed against the 10-04 records (copied across).

| gain | 100 MHz floor (Δ) | 162.55 (Δ) | 519 (Δ) | spurs 100 / 162.55 / 519 now (was) |
|---|---|---|---|---|
| 0 | −114.21 (0.00) | −114.21 (0.00) | −114.21 (+0.01) | 0 / 1 / 0 (0 / 1 / 0) |
| 29.7 | −113.22 (−0.01) | −113.14 (0.00) | −113.18 (+0.10) | 1 / 3 / 4 (2 / 4 / 2) |
| 49.6 | −106.75 (−0.34) | −105.92 (+0.07) | −104.20 (+0.66) | **1** / 60 / 32 (**149** / 21 / 7) |

- **The terminated floor is a property of the receiver alone, to ≤ 0.1 dB through gain 29.7, across two hosts, supplies and USB
  ports** — the terminator-first method doing exactly what it is for.
- **The 14 kHz, 149-line raster at 100 MHz / 49.6 is NOT NANO1's** (retracted above): gone on TimeHat → MadHat-borne. The 10-04
  two-board control could not catch it, because BBG3 and NANO1 were measured on the SAME host; separating board from host takes a
  second HOST. TimeHat is noisier at full gain at 162.55 and 519 MHz (60 and 32 lines vs 21 and 7).
- Lines on both hosts and all four RTL boards measured (161.96, 163.20, 518.40, 520.00 MHz) are the dongles' own or the shared lab
  environment — not either host. 518.40 = 18 × 28.8 MHz is the crystal harmonic (+55.8 dB at 49.6).
