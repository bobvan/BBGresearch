# BBG3 (Blog V4 clone) and BBG2 (R820T) against one known source: equal at UHF (NF ≈ 9–12 dB); BBG3 ≈ 8 dB worse at 161 MHz; same gain label ≠ same gain

**Date** 2026-10-06, 00:49–01:02Z · **host** TimeHat (3 A supply; BBG3's plug-in at 19:48:16 local reset the i226 twice, so SDP0
was re-armed 00:49:25Z and proven) · **source** TimeHat i226 SDP0 PEROUT **1.25 MHz** (tick-clean: 400 ns half-period = 50 ticks),
PHC adj 0 · **path** TimeHAT SMA out → 50 cm → **pad B (29.84 dB)** → DUT; the SAME path was read on the tinySA first, giving the
injected line levels **−62.89 / −68.36 / −73.95 dBm at 161.25 / 301.25 / 521.25 MHz** (each the mean of 3 reads; within 0.6 dB of
the 1/n prediction from the 1.25 MHz line; absolute ±1 dB, see `2026-10-05-tinysa-shape-from-a-1mhz-perout-square.md`) · **DUT**
`rtl-BBG3` (EEPROM serial read back, "Blog V4", R828D), tuner mode, 2.048 MS/s, tune 300 kHz above each line · **tools**
`tools/dongleuhf.py`, `tools/donglefloor.py` · **status: MEASURED**. Raw: `~/combprove/dongleuhf-BBG3-*.json`,
`donglefloor-BBG3-*.json` (TimeHat).

## Conversion gain (line dBFS − injected dBm), eight nominal gains

| nominal gain | 0.0 | 3.7 | 14.4 | 20.7 | 29.7 | 37.2 | 43.4 | 49.6 | span |
|---|---|---|---|---|---|---|---|---|---|
| 161.25 MHz | 3.0 | 14.0 | 21.2 | 30.4 | 38.9 | 46.3 | 50.9 | 55.4 | 52.4 |
| 301.25 MHz | 8.5 | 17.8 | 23.5 | 31.1 | 39.8 | 48.0 | 53.4 | 58.3 | 49.8 |
| 521.25 MHz | 11.0 | 19.9 | 26.9 | 33.5 | 41.7 | 49.6 | 55.9 | 60.2 | 49.1 |

Monotonic everywhere; no clipping (peak ≤ 0.53 FS at 49.6). Like BBG1's R820T, the nominal labels are not decibels (0 → 3.7
nominal delivers 9–11 dB). Conversion at a given gain rises ~5–8 dB from 161 to 521 MHz at the low end of the table, ~3 dB at 29.7.

## Noise floor — and the source-noise control

The floor was first measured beside the comb lines (lines and ±30 kHz excluded). Because a jittery square carries broadband noise
of its own, the floor was **re-measured with SDP0 driven at 1 Hz** (no UHF energy; driven, not NONE) at the same tunes and gains and
referred to the input through the conversion above. The two agree within ±2.5 dB everywhere (the comb adds ~1–2.4 dB at the top
gains at 301/521 MHz), so **the floors are BBG3's**. Receiver-only floor at 49.6 dB and NF = floor − (−174 dBm/Hz):

| line | floor (dBm/Hz) | **NF** | note |
|---|---|---|---|
| 161.25 MHz | −151.9 | **≈ 22 dB** | flat from 43.4 → 49.6: front-end-limited, so this IS the NF |
| 301.25 MHz | −163.6 | **≤ 10.4 dB** | still improving at the top step: an upper bound |
| 521.25 MHz | −161.7 | **≤ 12.3 dB** | still improving: an upper bound |

## Reading

- **BBG3 is an ordinary RTL-class UHF receiver** (NF ≈ 10–12 dB at 300–520 MHz) and **~10 dB worse at VHF (161 MHz)**. The V4
  design switches input filter paths by band; a VHF path with more loss ahead of the LNA is the candidate, NOT established.
- **Bob's question — why does NANO1 get UHF (PN511 field sync, PPS parity) and BBG3 not?** BBG3's UHF front end is not an obvious
  culprit: its UHF NF and gain are unremarkable. The comparison that raised the question crosses the MadHat antenna move (BBG3 only
  ever saw the ~10 dB weaker indoor feed; NANO1's 14–17σ field sync was run11's feed). The decisive datum is NANO1 through THIS
  same path, pending.
  ⚠ **CORRECTED 2026-10-08 (Bob, via the lead): there is only one TV antenna, and it was connected to nothing.** Since NANO1 was plugged into MadHat, its antenna port has carried the **VOR dipole or a 50 Ω load**, never the directional TV antenna. The "indoors, facing a window and a tree" feed in the state docs was wrong for MadHat's dongles (corrected at the top of `injector-rf-topology`). So the "antenna move" this bullet leans on is not the variable it was taken to be. The two receivers' off-air UHF difference crossed an antenna difference (the VOR dipole, cut for ~113 MHz, versus whatever run11 used), which still makes it a cross-configuration comparison. The same-source results on this page used no antenna and stand.
- dBm anchor: generator label ≈ tinySA to ~0.3 dB on two hosts, ±1 dB absolute; NF inherits it.

## BBG2 through the same path (2026-10-06 01:13–01:16Z)

BBG2 swapped in for BBG3 (USB swap → igc reset 20:08:21 local → SDP0 re-armed 01:13:45Z; the injected levels of 00:49Z reused —
same source frequency, same path, same pad). (Already registered as `rtl-BBG2`, 'RTL-SDR V3 (2022)' — an earlier line here said 'registered', from a duplicate entry made by misreading the registry's structure; merged.)

**Direct-sampling branch, with the comb's own HF lines as the stimulus** (no generator needed): `direct=2` LIVE at 3.75 / 5 / 6.25 /
10 MHz (67 / 13 / 59 / 11 codes; peak 0.40 at 3.75 MHz with a line mid-passband), `direct=1` stuck at 1 code everywhere → **Q wired,
I not** (measured, not inferred from BBG1).

**Terminated tuner baseline** (`birdies.py`, gains 0 / 29.7 / 49.6): floor −114.2 / −112.8 / −104.4 dB (tool scale); spurs 161.96 MHz
(also on BBG3 and NANO1 — host/environment), 518.40 MHz (= 18 × 28.8 MHz, its own crystal harmonic, +49 dB at 49.6), 520.00 MHz (also
on both other boards), ~300.0 MHz at 49.6 only.

| | BBG2 | BBG3 |
|---|---|---|
| conversion at nominal 0 dB (161 / 301 / 521 MHz) | **+18.5 / +19.4 / +18.7** | +3.0 / +8.5 / +11.0 |
| conversion at 29.7 | +53.0 / +53.1 / +51.7 | +38.9 / +39.8 / +41.7 |
| compression on this input (−63…−74 dBm) | from 37.2: line stops at −5.4 dBFS, floor degrades | none to 49.6 |
| receiver-only floor, best gain → NF, 161 MHz | −160.2 (29.7) → **≈ 14 dB** | −151.9 → **≈ 22 dB** |
| 301 MHz | −163.9 (43.4) → **≈ 10 dB** | −163.6 → ≤ 10.4 dB |
| 521 MHz | −165.0 (43.4) → **≈ 9 dB** | −161.7 → ≤ 12.3 dB |
| line offset (161 / 301 / 521 MHz) → crystal | +539 / +1023 / +1859 Hz → **+3.4 ppm** | −8 / −16 / +47 Hz → ≈ 0.1 ppm (TCXO) |

(Receiver-only floors with SDP0 at 1 Hz agree with the comb-on floors within 0.4–2.5 dB — receiver-own.)
⚠ **Amended 2026-10-06 (Caleb, after the X310 WBX run): "receiver-own" holds only where the floor is well above ≈ −163 dBm/Hz.**
The injected signal carries a noise pedestal at about −162 to −163 dBm/Hz at all three tunes; NANO1's comb-on floor flattens there
at its best gains while its 1 Hz floor goes 2.5–3 dB lower, and the WBX (NF 5.4–5.9 dB) hits the same ceiling. So a comb-on floor
caps NF at ≈ 11 dB on this path, and NF figures below that must come from the 1 Hz control — which NANO1's ≈ 8 dB did.
`2026-10-06-x310-wbx-and-lfrx-terminated-baseline.md`.

**Reading.** (1) **The same nominal gain is 7–15 dB more gain on BBG2 than on BBG3** — a gain label does not transfer between dongle
models, so a gain chosen on one is a different operating point on the other (and BBG2 compresses on a −63 dBm comb line from 37.2).
(2) **At UHF the two are equivalent** (NF ≈ 9–12 dB). (3) **At VHF BBG3 is ≈ 8 dB worse** — the V4-specific weakness the BBG3 section
suspected, now seen against an ordinary R820T through the identical path. (4) Frequency: the V4's TCXO ≈ 0.1 ppm; BBG2 +3.4 ppm.

## BBG2 passband shape with the noise source (2026-10-06 01:36–01:46Z)

Noise source (wall adapter) → pad A (30.00) → 10 dB (10.11) → BBG2, tuner mode; 3 s captures, 4096-point Hann periodogram, at tunes
100 / 161 / 301 / 521 MHz, gains 3.7 and 14.4, rates 2.048 and 2.4 MS/s (`tools/passband.py`; raw
`~/combprove/passband-BBG2-on3-*.json`, TimeHat). Source-off floor ≥ 26 dB below at these gains. Over any 2 MHz capture the source's
own slope (≈ −9 dB/decade, `noise-source-what-it-can-and-cannot-settle.md`) is < 0.1 dB, so the shape is the receiver's.

| rate | 10–50 % Nyq | 50–70 % | 70–80 % | 80–90 % | 90–100 % | −3 dB |
|---|---|---|---|---|---|---|
| 2.048 MS/s | −0.44 | −0.15 | −0.8 | −2.4 | −4.4 | **0.88 Nyq = ±0.90 MHz** |
| 2.4 MS/s | −0.47 | −0.35 | −1.3 | −3.2 | −5.6 | **0.85 Nyq = ±1.02 MHz** |

**Identical at all four tunes and both gains to within 0.1 dB** → the RTL2832's digital decimation filter, not the tuner's IF; very
likely the same on every RTL-SDR at these rates. No hi/lo tilt (< 0.2 dB), no DC dip, ripple ≲ 0.9 dB p-p over 10–70 % of Nyquist
(mostly averaging noise). **Consequences:** a line or carrier read beyond ~70 % of Nyquist reads LOW (−2.4 dB at 80–90 %, up to
−5.6 dB at the edge) — mask the outer 20–30 % or correct by this curve before comparing levels; usable flat band ≈ ±0.72 MHz at
2.048 MS/s, ≈ ±0.84 MHz at 2.4 MS/s. (Tonight's line levels sat at −300 kHz, ~30 % of Nyquist — unaffected.)

**Two incidents on the way, recorded:** (1) at gain 29.7 the noise **clipped** BBG2 (peak 1.414) — 40 dB of pad is not enough for
BBG2's hot gain table at 100 MHz; (2) the next capture delivered **zero buffers** (rtldirect `callbacks: 0`, stock `rtl_sdr` also
0 bytes once tuned; untuned `rtl_test` streamed), coincident with two TimeHat **undervoltage** events at 20:37 local; the noise
source was on a wall adapter, so not the cause. A BBG2 power cycle cleared it. Likeliest: a brownout on the 3 A supply left the
RTL2832/R820T half-initialised. One more argument for the 5 A supply.

## BBG2 direct sampling (Q) with the noise source (2026-10-06 01:48–01:51Z)

Noise source → 30 + 10 + **6 dB** → BBG2 `direct=2`, 2.048 MS/s, 3 s per tune, 0.5–14 MHz (`tools/dspassband.py`; raw
`~/combprove/dspassband-BBG2-on-*.json`). At 40 dB the 5 MHz tune touched the rails (peak 1.19) and — since the ADC sees the whole
band before the 2 MHz decimation — was probably clipping more than the output showed; with 46 dB the peak is ≤ 0.66, no rails.

| tune (MHz) | 0.5 | 1 | 2 | 3 | 4 | 6 | 8 | 10 | 12 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|
| centre (dBFS/bin) | −68.8 | −58.7 | −51.9 | **−50.7** | −50.8 | −51.9 | −53.5 | −55.0 | −56.1 | −56.5 |

1. **4–14 MHz: the in-capture shape is the tuner-mode one** (−0.9 / −2.5 / −4.5 dB at 70–80 / 80–90 / 90–100 % of Nyquist, vs
   −0.8 / −2.4 / −4.4) — the RTL2832 decimation filter, whatever the input path.
2–3. **Attributed (01:5xZ): BBG2's direct-sampling input is a HIGH-PASS with its −3 dB point near 6 MHz.** The source, read on the
   tinySA through the same 46 dB at each tune (RBW 10 kHz, attenuator 0; `~/combprove/ds-attribution-BBG2-*.json`), FALLS 16 dB from
   3 to 14 MHz while BBG2's output falls only 5.9 dB, so BBG2's own response RISES across HF:

   | MHz | 0.5 | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 | 12 | 14 |
   |---|---|---|---|---|---|---|---|---|---|---|---|
   | BBG2 response vs 14 MHz (dB) | **−26.5** | **−18.2** | −12.3 | −10.5 | −7.1 | −4.1 | −3.1 | −2.2 | −1.7 | −0.7 | 0 |

   **The AM band (0.5–1.7 MHz) is 18–26 dB less sensitive than 14 MHz; 2 MHz is 12 dB down.** (An earlier line here said "≥ 18 dB
   below 3 MHz" from the output alone, which understated it.) Caveats: tinySA flatness below 1.25 MHz is unverified (the PEROUT
   ladder starts there), so the 0.5 MHz point carries ~±2 dB more; one dongle's Q branch (BBG1, same model, likely shares it —
   untested). **Consequences:** any HF level comparison ACROSS frequency (WWV 5/10/15 MHz, AM vs HF, the comb's 1/f envelope) must
   correct by this curve; the cheap direct-sampling path suppresses strong MF broadcast by ~20 dB (helps overload) and costs MF
   sensitivity by the same (hurts MF timing work).

Source-off reference not taken: the converter floor (≈ −80 dBFS/bin) is 25–30 dB below these levels.

## BBG1 direct sampling (Q) through the same 46 dB noise chain (2026-10-06 01:56–01:58Z) — unit OR production revision

> ⚠ **Corrected 2026-10-06 02:5xZ (Caleb).** This section first concluded "per-UNIT, not per-model" from BBG1 and BBG2 sharing a tuner
> and a USB product string. The registry (`tools/radios.json`, which I misread by searching its top level instead of its `devices`
> section) records **BBG2 as an RTL-SDR V3 bought in 2022 and BBG1 as an RTL-SDR Blog unit from 2026** — four production years apart
> behind an identical 'RTL2838UHIDIR' descriptor. So the 12 dB MF difference is **unit-to-unit OR a board revision** between those
> vintages; the data cannot say which. What stands: the MF response must be MEASURED for each dongle, never inferred from the USB
> descriptor or the tuner chip.

BBG1 swapped in for BBG2 (serial read back; blacklist holds), same chain, same source (corrected with the 01:5xZ source readings;
`~/combprove/dspassband-BBG1-on-*.json`). In-capture shape 4–14 MHz = the RTL2832 filter again (−0.8 / −2.5 / −4.5 dB at the edges).

| MHz | 0.5 | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|
| **BBG1** vs 14 MHz (dB) | **−14.0** | **−6.0** | **−3.8** | −4.8 | −3.5 | −2.1 | −2.3 | −2.3 | −1.9 | 0 |
| BBG2 vs 14 MHz (dB) | −26.5 | −18.1 | −12.3 | −10.5 | −7.1 | −4.1 | −3.1 | −2.2 | −1.6 | 0 |
| BBG1 − BBG2 absolute (dB) | +11.9 | +11.5 | +7.9 | +5.2 | +3.0 | +1.3 | +0.2 | −0.8 | −0.8 | −0.6 |

- **Above 6 MHz the two agree within ~1 dB; below, BBG1 is up to 12 dB more sensitive** — nearly flat to ~1 MHz (−6 dB), −14 dB at
  0.5 MHz, where BBG2 is −18 / −26 dB.
- **Same tuner (R820T), same USB product string ('RTL2838UHIDIR'), 12 dB different at MF** — but different vintages (V3 2022 vs Blog
  2026, see the correction above), so unit OR revision. **MF/HF direct-sampling response must be measured for each dongle.** Consistent with Survey's NESDR1-hotter-than-BBG0 at MF (2026-09-27).
- Shared artefact: both curves step ~+1.5 dB between 10 and 11 MHz identically → from the source reading both corrections share;
  read each point as ±1 dB.
- BBG1 touched the rails at 2–3 MHz (peak 1.05, 8×10⁻⁸ of samples): if anything its MF response is slightly UNDER-stated here.

## BBG1 tuner-mode passband through the same noise chain (2026-10-06 02:00–02:01Z)

Same tunes / gains / rates as BBG2's (`tools/passband.py`, raw `~/combprove/passband-BBG1-on-*.json`), 46 dB chain (BBG2's run: 40 dB).
**Identical passband to BBG2:** −3 dB at 0.88 Nyquist (2.048 MS/s) / 0.85 (2.4 MS/s), edge bands −0.8 / −2.4 / −4.4 dB (2.048), tilt
< 0.2 dB, at 100 / 161 / 301 / 521 MHz — the RTL2832 filter on a third receiver path. One exception, explained: 521 MHz at gain 3.7
(peak 0.030, the lowest level of the set) shows shallower edges (−3.3 vs −4.3 dB at the edge) because the receiver's flat floor fills
them — a low-SNR effect, not a different filter. **Relative gain:** with 6 dB more pad, BBG1's centre level is 6.7–9.4 dB below BBG2's,
so **BBG1 has ≈ 0.7–3.4 dB less tuner gain than BBG2 at the same label** (least at 100 MHz, most at 521 MHz).

## BBG3 on the noise source (2026-10-06 02:07–02:14Z): same RTL2832 filter; an FM-band notch; and a TUNE-SWITCHED HF path at 3.55 MHz

Noise source → 30 + 10 + 6 dB → BBG3 (serial read back), tuner mode.

**VHF/UHF passband** (`tools/passband.py`, gains 29.7 / 40.2 — at 3.7 / 14.4 the noise sat at BBG3's quantisation floor, ≈ −81 dBFS/bin,
because BBG3 has 7–15 dB less gain per label than BBG2; those rows are floor-filled and discarded): **identical RTL2832 filter**
(−3 dB at 0.88 Nyq at 2.048 MS/s, 0.85 at 2.4 MS/s; every edge band within 0.1 dB of BBG1/BBG2), 17–31 dB above the floor.
**Level vs frequency on the same source, relative to 161 MHz:**

| | 100 MHz | 301 MHz | 521 MHz |
|---|---|---|---|
| BBG1 (R820T, g14.4) | +0.1 | −2.6 | −8.6 |
| BBG2 (R820T, g14.4) | −0.1 | −2.0 | −6.3 |
| **BBG3 (V4/R828D, g40.2)** | **−4.6** | −0.1 | −1.2 |

**BBG3 is 4.6 dB down at 100 MHz where both R820T boards are flat — the V4's FM-broadcast-band notch** (by design, against FM overload;
a +0.3 dB tilt across that capture fits a filter skirt). Correct ≈ −4.6 dB in 88–108 MHz or do not use a V4 for FM-pilot work. BBG3
holds level toward UHF far better than the R820T boards, matching its rising conversion gain in the comb runs.

**HF through the V4 upconverter** (`tools/hftuner.py`, tuner mode, gain 40.2; at 14.4 it was floor-limited), corrected with the
same source readings as BBG1/BBG2:

| MHz | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 | 12 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|
| BBG3 vs 14 MHz (dB) | −22.0 | −21.1 | −23.8 | −4.1 | −2.1 | −1.8 | −1.5 | −1.1 | −0.1 | 0 |
| BBG1 direct (dB) | −6.0 | −3.8 | −4.8 | −3.5 | −2.1 | −2.3 | −2.3 | −1.9 | −0.8 | 0 |
| BBG2 direct (dB) | −18.1 | −12.3 | −10.5 | −7.1 | −4.1 | −3.1 | −2.2 | −1.6 | −0.7 | 0 |

(0.5 MHz void: the input clipped, 40 % of samples on the rails.) **A ~16 dB STEP between 3 and 4 MHz, located at 100 kHz steps:**
flat at ≈ −74.5 dBFS/bin for tunes ≤ 3.1 MHz, ramping −73.2 / −69.9 / −67.4 / −64.9 at 3.2–3.5, then **−58.2 at 3.6 MHz and flat
above**. **The switch follows the TUNE, not the RF:** at tune 3.5 the whole 2.7–4.3 MHz capture reads ≈ −65; at tune 3.6 the whole
2.8–3.6 MHz lower half reads ≈ −58 — RF the 3.5 MHz tune had just measured 7 dB lower. So the V4's driver selects an HF front-end
setting from the commanded frequency (upconverter band filter or R828D tracking-filter selection — mechanism not examined), switch
point **3.55 ± 0.05 MHz**.

**Consequences:** BBG3 is ≈ 16–22 dB down across the AM band and up to 3 MHz (any tune that captures MF is below the switch), where
BBG1 is only −6 dB at 1 MHz; above 4 MHz the upconverter path is the flattest of the three (within ~4 dB, 4–14 MHz). **Any comparison
across 3.55 MHz on a V4 carries a 16 dB step** (WWV 2.5 vs 5 MHz meaningless uncorrected). It is a driver decision keyed to the tune,
so it may be changeable in software. **Bob's filter-switch hypothesis (from the NanoVNA at 900 MHz, tested and unsupported on the
tinySA below 1 GHz) is confirmed on the V4 SDR at 3.55 MHz.**

## BBG1 through the same comb path (2026-10-06 02:19–02:21Z) — the three-dongle table

BBG1 (serial read back) on SDP0 → 50 cm → pad B, SDP0 re-armed 1.25 MHz at 02:19:27Z after the swap's igc resets (21:18:49, 21:19:06
local); same injected levels; receiver-only control with SDP0 at 1 Hz (floors agree within 2.4 dB → BBG1's own).
Raw `~/combprove/dongleuhf-BBG1-*.json`, `donglefloor-BBG1-*.json`.

| | **BBG1** (R820T) | BBG2 (R820T) | BBG3 (V4, R828D) |
|---|---|---|---|
| conversion at nominal 0, 161 / 301 / 521 MHz (dB) | **+18.6 / +18.9 / +16.3** | +18.5 / +19.4 / +18.7 | +3.0 / +8.5 / +11.0 |
| best receiver-only NF, 161 MHz | **≈ 12 dB** (37.2) | ≈ 14 dB | ≈ 22 dB |
| 301 MHz | **≈ 10 dB** (37.2) | ≈ 10 dB | ≤ 10.4 dB |
| 521 MHz | **≈ 12 dB** (43.4) | ≈ 9 dB | ≤ 12.3 dB |
| compresses on −63…−74 dBm lines from | 37.2–43.4 | 37.2 | not to 49.6 | >20 on the unpadded comb (low tunes worst); with +10 dB pad, only 161 MHz at 37.5 |
| crystal (line offsets 161 / 301 / 521) | **≈ −1.0 ppm** (−172 / −312 / −469 Hz) | +3.4 ppm | ≈ 0.1 ppm (TCXO) |
| direct-sampling MF (vs 14 MHz, 1 MHz) | −6.0 dB (Q) | −18.1 dB (Q) | — (upconverter: −22 dB below the 3.55 MHz tune switch) |

**Reading.** The two R820T boards are twins at VHF/UHF (conversion within 0.5 dB at 161/301 MHz, BBG1 −2.4 dB at 521 MHz — matching
the noise source's ≈ −3 dB there); their 12 dB difference lives entirely in the direct-sampling MF input, not the tuner. All three
are ≈ 10 dB NF at 301 MHz; the V4 is the VHF outlier (22 dB at 161 MHz); at 521 MHz all sit within 9–12 dB, inside the method's
resolution (±1 dB anchor plus the ≤ bound on BBG3). For dongle choice: R820T boards are equivalent tuners and differ per unit at MF;
the V4 trades VHF NF, MF sensitivity (tune switch) and an FM notch for a TCXO and the flattest HF above 4 MHz.

## NANO1 through the same comb path (2026-10-06 12:32–12:34Z) — the five-receiver table

NANO1 (NooElec NESDR Nano 3, R820T2, 0.5 ppm TCXO; serial read back) on TimeHat, SDP0 → 50 cm → pad B, SDP0 re-armed 1.25 MHz at
12:32:21Z (≥ 30 s after its plug-in's igc reset at 07:24:37 local); same injected levels; receiver-only control with SDP0 at 1 Hz
(floors 1–3 dB lower at mid/high gain → the comb's own noise contributes slightly; NF from the receiver-only floors).
Raw `~/combprove/dongleuhf-NANO1-*.json`, `donglefloor-NANO1-*.json`.

| | **NANO1** | BBG1 | BBG2 | BBG3 (V4) | Pluto clone | X310 WBX-120 (added 10-06) |
|---|---|---|---|---|---|---|
| NF 161 MHz | **≈ 11.9 dB** (−162.1 @37.2) | ≈ 12 | ≈ 14 | ≈ 22 | ≈ 11 → **9.4** ⚠ | **≈ 3.2** (gain 31.5; ≈ 3.5 at 20) |
| NF 301 MHz | **≈ 9.7 dB** (−164.3 @37.2) | ≈ 10 | ≈ 10 | ≤ 10.4 | ≈ 11.4 → **9.8** ⚠ | **≈ 1.4** (31.5) |
| NF 521 MHz | **≈ 7.9 dB** (−166.1 @43.4) | ≈ 12 | ≈ 9 | ≤ 12.3 | ≈ 11.2 → **9.6** ⚠ | **≈ 1.9** (31.5) |
| conversion at nominal 0 (161 / 301 / 521) | +18.0 / +21.6 / +20.2 | +18.6 / +18.9 / +16.3 | +18.5 / +19.4 / +18.7 | +3.0 / +8.5 / +11.0 | +15 @20 … +60 @71, flat in f | +8.1 / +7.5 / +6.4 (gain 0) |
| compresses on −63…−74 dBm lines from | 37.2–43.4 | 37.2–43.4 | 37.2 | not to 49.6 | not seen to 71 |
| crystal | **+0.5 ppm** (+70 / +141 / +312 Hz → 0.43 / 0.47 / 0.60) | −1.0 | +3.4 | ≈ 0.1 (TCXO) | +17 → xo_correction → ≲ 0.5 | GNSSDO+-referenced |
| HF | none (tuner-only, both direct branches unwired) | Q direct, −6 dB @1 MHz | Q direct, −18 dB @1 MHz | upconverter, 16 dB step at tune 3.55 MHz | none (≥ 70 MHz, unlocked) | none (WBX ≥ 25 MHz; the LFRX covers HF) |

⚠ **Amended 2026-10-07:** the direct-sampling MF depths in this page used the tinySA's view of the noise source's slope. Re-divided by the LFRX-measured source spectrum (≈ −20 dB/decade), they are steeper: BBG1 ≈ −12 dB at 1 MHz and BBG2 ≈ −24 dB, relative to 10 MHz; below 2 MHz the source is extrapolated. Ordering unchanged. `2026-10-07-receiver-comparison.md`.

⚠ **Amended 2026-10-06 ~14:35Z:** the Pluto column read 1.59 dB high (an averaging bias in `plutouhf.py`, see the Pluto page) — corrected values in bold. The X310 WBX column is the lab receiver, added for scale; its absolute NF rests on the same tinySA level anchor (±1 dB below 450 MHz, ±3 dB to 1 GHz), and ≈ 1.4–1.9 dB is low enough for a WBX that the anchor itself is suspect — the *ranking* (same source, same levels) is the robust part. Corrected, the Pluto beats NANO1 at 161 MHz and ties it at 301; NANO1 still leads at 521.

**Reading.** NANO1 has the lowest UHF NF measured (≈ 8 dB at 521 MHz) and its TCXO earns its spec (+0.5 ppm). For a UHF/VHF timing
receiver on this evidence: NANO1 (or the Pluto, with its 12 bits, width and corrected XO) first; the R820T Blog/V3 boards equivalent
tuners with crystal errors of a few ppm and per-unit MF; the V4 for HF above 4 MHz and its TCXO, at a VHF/MF cost. All absolute NFs
carry the ±1 dB anchor; the comparisons between receivers are tighter (one path, one source).

## NANO1 tuner passband through the noise chain (2026-10-06 12:36–12:38Z)

Same 46 dB chain, tunes 100 / 161 / 301 / 521 MHz, rates 2.048 / 2.4 MS/s, gains 14.4 and 29.7 (`passband-NANO1-on-*.json`). **The same
RTL2832 filter** (−3 dB at 0.88 / 0.85 Nyquist, edge bands within 0.1 dB of the other dongles, tilt < 0.15 dB) — five receivers, six
input paths on one curve. Gain 29.7 clips slightly on this chain (peak 1.0–1.15); gain 14.4 is clean and gives the identical shape.
**Level vs frequency on the same source, rel. 161 MHz:** NANO1 +0.4 / +1.0 / −5.1 dB at 100 / 301 / 521 MHz (BBG1 +0.1 / −2.6 / −8.6;
BBG2 −0.1 / −2.0 / −6.3; BBG3 −4.6 / −0.1 / −1.2) — no FM notch, and it holds level toward UHF better than the other R820T-family
boards, consistent with its best UHF NF.
