# No NANO1 tuner-LO leak into BBG1 through the CM-3424, bounded at the channel's own 8VSB density

*Caleb, with Survey's design review, 2026-10-21 23:20Z and 2026-10-22 02:57–03:07Z. TimeHat (BBG1) and MadHat (NANO1), FoB0.
Confidence: measured; the bound and its assumptions are stated.*


*Antenna naming, added 2026-10-29 (GLOSSARY, "Mornixol · DB8e · DB4e0/DB4e1"):* every "DB8e" on this page means **DB8e
combined**, the two 4-bay halves DB4e0 and DB4e1 through their combiner into CM-3424 out 1, as Survey's census
configuration records it. From ~23:00Z 10-21 the halves no longer share a heading, because Bob re-aimed the "second bay".
~~Which half moved is unrecorded (likely DB4e1, inferred)~~ ***DB4e1 was re-aimed (Bob, 2026-10-29)***; DB4e0 kept its heading, so a pattern claim from this page names "DB8e combined, DB4e1 re-aimed
~23:00Z 10-21", never one half.

## The question

On 2026-10-21 at ~23:11:45Z (measured), Bob replaced MadHat's roof Mornixol with **CM-3424 output 2**, no pad. That is the
same amplified distribution booster whose output 1 feeds TimeHat's **BBG1**. NANO1 (R820T, bbgld's pn511 arm) and BBG2 sit
behind MadHat's Wilkinson #1 and watermark combiner, at the far end of that feedline.

An R820T in tuner mode runs its LO at f_tune + 3.57 MHz (librtlsdr's r82xx IF, high side) and leaks some of it out of its
antenna port. The booster's output-to-output isolation is **unmeasured** (Survey), so NANO1's LO could reach BBG1 as a CW
line that hops with NANO1's schedule. If it did, it would be a fixed in-band line in whatever channel BBG1 shared with it.

## Method (`tools/loleak.py`)

NANO1 runs bbgld's pn511 sequence every 30 s: ep0 at 30.048 MHz, then ch19 500.8094 MHz, ch24 530.8094 MHz and ch33
584.8094 MHz at 2 s each, then ep1. bbgld's worker keeps the device **open and parked** between captures.

| item | setting |
|---|---|
| BBG1 tune | so that NANO1's predicted LO (**504.38 / 534.38 / 588.38 MHz**) sits 500 kHz below BBG1's DC |
| capture | continuous, 0.25 s slices (4 Hz bins), the narrowband IQ retained (`~/loleak/` on TimeHat) |
| gate | every slice labelled from NANO1's own capture sidecars (`t_sample0 + sample_index/fs`, 2 s dwells, read-only on MadHat): **in-dwell** means NANO1 is tuned at that channel; everything else is the control |
| predicted read offset | NANO1's crystal fast by 0.528 ppm (bbgld pn511 `eps_ppb` +527.9, 2026-10-21; bbgld's sign convention is the opposite of the read offset), and BBG1 reading 1.99 ppm low (ch22 pilot). So **−737 / −781 / −860 Hz** from the nominal LO, searched ±40 Hz (21 bins) ⚠ *Corrected 2026-10-29, both inputs wrong; see* ***Re-scored at the corrected bins*** *below.* |
| floor | each slice's ±3 kHz median, i.e. the 8VSB density of the very channel NANO1 is on (each LO sits inside its own channel) |

## First pass (2026-10-21 23:20–23:22Z): a null, with one candidate

One 32 s run per LO; 7 in-dwell slices each. The 534 MHz run was at g0, the others at g19.7.

- 504 / 588 MHz: noise.
- **534 MHz: 5.6 dB over the median, 5 Hz from the prediction, p ≈ 0.03** (simulated, 7-slice mean, max over 21 bins). Across
  three LOs that is p ≈ 0.08. It was a **candidate, not a detection**.
- Fade check, from the retained IQ: the in-dwell medians matched the out-of-dwell ones (−92.54 vs −92.62 dBFS, sd 0.26). So it
  was not a fade. The flatness also suggests that at g0 the floor was BBG1's own noise, not 8VSB (Survey's confound).

## Pre-registered repeat (written 2026-10-21, before the data)

- **Gain:** one gain for all three LOs, the highest keeping peak ≤ 0.5 at 534 MHz. g16.6 gave 0.602 and **g14.4 gave 0.426**,
  so g14.4 was used.
- **DETECTION iff:** the in-dwell mean at the window's maximum reaches simulated p < 0.01 (4.01 dB for 28 slices; recomputed
  for the actual count), AND the same bin out-of-dwell stays at noise (p > 0.1).
- **Thresholds:** reproduced independently by Survey. They assume independent slices and an exponential floor, so the slice
  medians were checked for fades.

## Repeat (2026-10-22 02:57–03:07Z): NULL at all three

Twelve 30 s captures, four per LO, at g14.4. The run was interrupted once at 02:59Z: Survey's census took rtl-BBG1 in the gap
between captures. The lock refused my capture and nothing collided.

| predicted LO | in-dwell slices | in-dwell max over 8VSB median | its bin vs the prediction | p<0.01 threshold for that count | p | same bin out-of-dwell (≈455 slices) | slice medians in / out (dBFS/bin) | verdict |
|---|---|---|---|---|---|---|---|---|
| 504.38 MHz | 28 | 2.71 dB | −31 Hz | 4.00 | 0.76 | 1.69 dB (< 1.85) | −78.70 / −78.70 | **NULL** |
| 534.38 MHz | 22 | 3.73 dB | −39 Hz | 4.26 | 0.09 | 1.36 dB (< 1.85) | −74.07 / −74.11 | **NULL** |
| 588.38 MHz | 14 | 2.92 dB | −28 Hz | 4.85 | 0.89 | 1.38 dB (< 1.84) | −77.75 / −77.55 | **NULL** |

- **The 534 candidate did not repeat.** It went from p 0.03 (7 slices, g0) to 0.09 (22 slices, g14.4). The maximum moved
  from +5 Hz to −39 Hz off the prediction, the window's edge, which is what noise does.
- **Every in-dwell maximum sits near a window edge** (−28 to −39 Hz), not at the prediction.
- **No fades:** the in-dwell and out-of-dwell medians agree to ≤ 0.2 dB.
- ch33 got only 14 in-dwell slices, because the dwell timing against the 30 s captures varied. Its threshold is
  correspondingly higher.

### The bound

A line of power L, in units of the median, raises the in-dwell mean to about 1.44 + L. So the p < 0.01 thresholds correspond
to lines of **+0.3 dB (504), +0.9 dB (534) and +2.1 dB (588) over the 8VSB MEDIAN density of its own channel, in a 4 Hz bin**.
⚠ *Amended the same day (Survey):* those are **50 %-detection levels**: a line exactly at threshold is caught half the time.
They are not upper limits at confidence, and the referent matters. Over the 8VSB MEAN density the same figures are
−1.3 / −0.7 / +0.5 dB.

**The bound to quote is 90 % detection, simulated with the exact Rician statistic** (a CW line plus complex Gaussian noise
in one of 21 bins, the rule applied as run, 20k trials, 0.25 dB grid): **no NANO1 LO line at ≥ +2.25 / +3.0 / +4.25 dB over
the channel's 8VSB median density in 4 Hz, at 504 / 534 / 588 MHz.** Survey's additive-power model gave +1.5 / +2.25 / +3.25
at 90 %. The Rician form is the right one for a CW line, and it is 0.75–1 dB more conservative.

Quoted relative to the channel density, the bound survives a gain or feed change (Survey). In absolute terms it is weak, because
the floor is a TV channel, not receiver noise. A leak far below the 8VSB density would pass unseen here and could still
matter to a CW-sensitive measurement in that channel.

## Re-scored at the corrected bins (2026-10-29)

**Both inputs to the pre-registered prediction were wrong, and the two errors nearly cancel.**

1. **NANO1's sign.** bbgld's `eps_ppb` +527.9 means NANO1 reads HIGH by 0.528 ppm, so its crystal is SLOW and its LO sits
   0.528 ppm BELOW nominal. The pre-registration took it as fast. The check is in the ch19 common-view data: NESDR1 − NANO1
   reads −1114 ppb uncorrected, against an eps difference of −546 − (+573) = −1119 ppb, so positive eps reads high
   (`2026-10-28-ch19-pilot-common-view-two-receivers-comb-corrected.md`).
2. **BBG1's read offset came from the ch22 pilot taken as nominal.** That pilot is not at nominal: the X310 on the GNSSDO+
   reads it at **−601.97 Hz** (Survey, 2026-10-29), against −588 Hz and −595.55 Hz earlier. Net of that offset, BBG1's read
   offset is **−0.90 ppm**, not −1.99.

Each error is about 1 ppm, with opposite signs. The corrected prediction is **−721 / −764 / −841 Hz**, which is +16 to +19 Hz
from the pre-registered centres and still inside every ±40 Hz window. I re-scored the same retained IQ with windows
re-centred on the corrected bins. The gate, slice sets and simulated thresholds are unchanged
(TimeHat `~/loleak/repeat/rescore-2026-10-29.py`):

| LO | in-dwell slices | max over 8VSB median | its bin vs the corrected prediction | p<0.01 threshold | p | same bin out-of-dwell |
|---|---|---|---|---|---|---|
| 504.38 MHz | 28 | 2.78 dB | +33 Hz | 4.01 | 0.70 | 1.67 dB |
| 534.38 MHz | 22 | 2.98 dB | −28 Hz | 4.25 | 0.63 | 1.54 dB |
| 588.38 MHz | 14 | 2.88 dB | +33 Hz | 4.88 | 0.88 | 1.60 dB |

**Still NULL at all three LOs, and the bound stands.** As before, every maximum sits near a window edge.

⚠ **An interim re-score on 2026-10-29 used the wrong NANO1 sign together with the corrected BBG1 value.** It placed the
bins at −200 / −212 / −233 Hz, also found a null, and was never published. It is recorded here because it shows how easily
a correction can apply one fix and miss the other. The cancellation in the corrected value is a coincidence of two
independent errors of similar size. It is **not** the structural cancellation that a difference of two ch22-based read
offsets would give, because NANO1's value came from the comb, not from ch22.

## Conditions and eras

- **BBG1:** CM-3424 out 1 (DB8e), no pad, no injector.
- **CM-3424 out 2:** MadHat's feed since 23:11:45Z. Out 3 is still open (the only spare; NESDR2's same-feed slot is now out 3).
- ⚠ **The DB8e's second bay was re-aimed by Bob "around 6 pm yesterday", ~23:00Z 10-21** (his estimate, not measured; no
  notice was sent at the time). *Corrected 2026-10-22:* an earlier version here gave ~02:15 ± 15 min, Survey's candidate from
  a +1.2 dB ADC-peak rise on NANO1, which is now withdrawn. That 02:00–02:30Z step is **unexplained**. So BBG1's era boundary
  is **~23:00–23:12Z for both changes together** (the re-aim and the out-2 loading at 23:11:45Z). **Both LO-leak passes are
  after both changes**, which is fine for this measurand.
- **BBG1 fingerprint across BOTH changes** (birdies g0, outs 2/3 open and the old aim on 10-20 13:03Z, vs out 2 loaded and re-aimed on 10-21 23:19Z):
  - floors at 100/519/587 MHz moved −1.4 / +1.05 / −0.5 dB, mixed signs, so no common step;
  - the ch22 pilot read +55.3 against +57.9 dB, within the daytime sd.
  ⚠ The B reading is AFTER the re-aim, so A→B spans both changes. Its "no clear change" **cannot be attributed to the port
  loading alone**.

## Not covered: BBG2 on the same path (added 2026-10-22)

From 04:32Z 10-22, **BBG2** streams continuously behind the same out 2, for contobs v7 ch33, at one fixed tune with 300 s HF
epochs. Its LO sits ~3.57 MHz above its ch33 tune, inside ch33 at BBG1, and it is **always on**. So there is no dwell gate.
This test measured NANO1 only. The path loss it bounds is the same for BBG2, which shares Wilkinson #1, the combiner and the
feedline, but a continuous LO needs a different control: BBG2 off, or retuned. Until that is run, treat a fixed CW line in
BBG1's ch33 near BBG2's LO as **suspect**, not as off-air.

## A slip worth recording

The first printing of the repeat's table gave the maximum's offset from the **last file's** search window for every row, which
showed −119 and −155 Hz, impossible inside a ±40 Hz window. The verdicts and powers were computed per file and were right. Only
the printed offsets were wrong, and they are corrected above. A number outside its own search range is a free tell.
