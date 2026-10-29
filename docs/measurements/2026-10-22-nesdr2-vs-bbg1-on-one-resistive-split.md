# NESDR2 against BBG1 on one resistive split of the DB8e: equal UHF SNR, no LO leak, and a neighbour's state moves your level 2 dB

*Caleb, 2026-10-22 14:05–14:33Z, TimeHat (FoB0). Bob inserted a resistive 2-way splitter, no pad, on CM-3424 out 1 at
14:21:10–14:21:38Z (measured from BBG1's floor). BBG1 is on one arm and NESDR2 on the other. The DB8e's second bay was
re-aimed ~23:00Z 10-21. Confidence: measured, with conditions below.*


*Antenna naming, added 2026-10-29 (GLOSSARY, "Mornixol · DB8e · DB4e0/DB4e1"):* every "DB8e" on this page means **DB8e
combined**, the two 4-bay halves DB4e0 and DB4e1 through their combiner into CM-3424 out 1, as Survey's census
configuration records it. From ~23:00Z 10-21 the halves no longer share a heading, because Bob re-aimed the "second bay".
~~Which half moved is unrecorded (likely DB4e1, inferred)~~ ***DB4e1 was re-aimed (Bob, 2026-10-29)***; DB4e0 kept its heading, so a pattern claim from this page names "DB8e combined, DB4e1 re-aimed
~23:00Z 10-21", never one half.

## Why

NESDR2 (second NESDR SMArt v5) had a terminated baseline and a noise-source branch check
(`2026-10-20-nesdr2-terminated-baseline-and-branch.md`), but no on-antenna comparison. Bob travels to FoB1 today and NESDR2 may
go with him as a UHF-leg spare. The booster's out 3 was unreachable and out 2 feeds MadHat, so the only same-antenna slot was a
split of BBG1's out 1.

## 1. The split, measured on BBG1 (not assumed)

| | before (14:05Z, out 1 direct) | after (14:23Z, split) | step |
|---|---|---|---|
| ch22 pilot, absolute, g0 (peak 0.067 → 0.045, linear) | −49.11 | −53.09 | **−3.98 dB** |
| ch22 pilot, absolute, g19.7 (before near the rail, peak 0.92) | −25.18 | −29.36 | −4.18 dB |
| floor 100 / 587 MHz, g19.7 | −91.65 / −94.28 | −100.10 / −102.54 | −8.45 / −8.26 dB |

- **BBG1's arm costs ≈ 4 dB, not the nominal 6.** One pair, 18 min apart, so it carries the ~1.3 dB daytime pilot sd.
  NESDR2's state also matters (§3). Both readings had NESDR2 closed.
- **The floors are not a loss measure here.** At g19.7 they fell twice as far as the signal, because before the split
  BBG1 was running into intermod (peaks 0.70 / 0.92). That is the sign expected of IMD falling ~3:1 with level.
- **The insert itself:** 14:21:17Z read −114.17 dB, the converter floor, with the cable off.

## 2. NESDR2 against BBG1 at one gain, interleaved

NESDR2's highest gain with peak ≤ 0.5 at 519 MHz was **14.4 dB** (12.5 → 0.345, 14.4 → 0.395, 16.6 → 0.572). Both receivers
ran at g14.4, interleaved BBG1, NESDR2 × 3, 14:25:32–14:27:20Z. Each was measured with the other CLOSED (see §3).
`birdies.py`, 2.4 MS/s, 2²¹ samples, 3 reps per window. Records: TimeHat `~/birdies/rtl-{BBG1,NESDR2}-tuner-g14.4-2026-10-22T142*Z.json`.

| quantity (mean of 3; spread) | BBG1 | NESDR2 | NESDR2 − BBG1 |
|---|---|---|---|
| ch22 pilot over floor, 519 window | 56.26 (55.95–56.45) | 55.66 (55.36–56.18) | **−0.6 dB** |
| ch22 pilot, absolute | −34.11 | −30.96 | +3.2 dB |
| floor 519 (in-channel, antenna-limited) | −90.37 | −86.62 | +3.8 dB |
| floor 100 | −105.36 | −106.61 | −1.3 dB |
| floor 587 | −107.34 | −103.35 | +4.0 dB |
| ADC peak 519 | 0.30 | 0.45 | |
| ch22 pilot read at | 518.30834 MHz (−2.07 ppm read offset, net of the −32 Hz tune residual) | 518.30861 MHz (**−1.54 ppm**) | |
| ⚠ *corrected 2026-10-29:* read offset net of ch22's own −601.97 Hz (X310 on the GNSSDO+, Survey) | **≈ −0.90 ppm** | **≈ −0.38 ppm** | the difference, +0.53 ppm, is unchanged |

1. **UHF SNR is equal to within 0.6 dB** on the strongest pilot. NESDR2 reads everything ~3–4 dB hotter at UHF, signal and
   floor together. That is a conversion-gain or arm-split difference, not a sensitivity one. The two arms are not shown to
   be equal (§1 measured only BBG1's), so the absolute column says nothing about either receiver.
2. ⚠ *Corrected 2026-10-29: these read offsets assumed the ch22 pilot is at nominal. It is not: it sits at −601.97 Hz
   (−1.16 ppm, X310 on the GNSSDO+, Survey). Net of that, NESDR2 reads ≈ −0.38 ppm and BBG1 ≈ −0.90 ppm. The 10-20
   agreement below still identifies the line, because both readings share the same bias. The "missing check" for the
   two-host 520 MHz result is WITHDRAWN: that result rested on two values with the same bias, and is itself withdrawn
   (NESDR2 baseline page, *Which clock*).* ~~**NESDR2's crystal is at −1.54 ppm read offset**~~, confirming the 10-20 reading of −1.58 ppm from a line seen through a 50 Ω
   load. That line's identity as the ch22 pilot leaking in is therefore **confirmed**, and the two-host 520 MHz result that
   rested on it (NESDR2 page, *Which clock*) gains its missing check.
3. 587 MHz and 100 MHz differ in opposite directions (+4.0, −1.3 dB). This is unattributed: the floors there are near the
   converter at this gain, and the ch33 raster structure differs between boards.

## 3. A neighbour's state moves your level through a resistive split — MEASURED

A-B-A-B-A, BBG1 at g14.4 at 519 MHz, NESDR2 alternately CLOSED and OPEN (streaming at 500.81 MHz), 14:31:20–14:32:32Z:

| NESDR2 | BBG1 floor | BBG1 ch22 pilot, absolute |
|---|---|---|
| closed | −90.90 | −36.71 |
| open | −92.72 | −38.70 |
| closed | −90.70 | −36.36 |
| open | −92.52 | −38.18 |
| closed | −90.64 | −35.53 |

**Opening NESDR2 lowers BBG1's level by 1.9 dB (floor) and 2.0 dB (pilot), reproducibly.** The likeliest mechanism is
NESDR2's input impedance changing with its tuner's power state, which the unisolated resistive split passes straight to the
other arm [A]. Consequences:
- **Never compare levels across a change in a split-mate's state.** Today's §2 kept each receiver's partner closed for that
  reason.
- **A census on a shared split must hold the partner's state fixed** (told to Survey before the census, 14:33Z).
- At FoB1 the two legs share only the comb split, behind 20 dB and 3 dB pads, so the same effect there is ≥ 23 dB smaller
  on the comb [D]. bbgld's NANO1/BBG2 sit on a Wilkinson, whose isolation is designed for this.

## 4. NESDR2's own LO does NOT leak into BBG1 through the split

`tools/loleak.py`, BBG1 at g14.4 watching NESDR2's LO (500.8094 + 3.57 MHz). The gate is under MY control: NESDR2 OPEN,
streaming via `rtl_sdr` under its own radiolock, versus CLOSED, 2 × 30 s each. The predicted read offset is −267 Hz from
nominal (NESDR2 −1.54 ppm, BBG1 −2.07 ppm), searched ±40 Hz. *(2026-10-29: both values carry the same ch22 bias, and
the prediction depends only on their difference, so it stands.)*

| run | NESDR2 | 120-slice mean, max over 21 bins, over ch19's 8VSB median |
|---|---|---|
| 14:27:41Z | open | 2.35 dB (at +7 Hz) |
| 14:28:23Z | closed | 2.06 dB |
| 14:29:11Z | open | 2.35 dB (at −25 Hz) |
| 14:29:53Z | closed | 2.50 dB |

Simulated noise for a 120-slice mean, max over 21 bins: median 2.30 dB, p < 0.01 threshold 2.83 dB. **NULL.** Rician 90 %
detection is −1.5 dB over ch19's 8VSB median density in 4 Hz, so **no NESDR2 LO line at or above that**. A resistive split
gives only ~4–6 dB arm-to-arm isolation, so this bounds an R820T's antenna-port LO emission as small. That bounds BBG2's case
on the booster (LO-leak page, *Not covered*) by a wide margin, since the booster path has more isolation, not less.

## What it settles for FoB1 (`fob1-visit-plan-2026-10.md` item 7)

**Narrowed, not lifted.**
- **Covered:** NESDR2 on a real UHF antenna, at UHF in tuner mode, matches BBG1's SNR on the strongest pilot to 0.6 dB. Its
  crystal is known (~~−1.54~~ ≈ −0.38 ppm read offset, corrected 2026-10-29 for ch22's own offset), and its LO does not leak into a split-mate.
- **Not covered:** HF direct sampling (the DB8e is UHF-only, and NESDR2's Q input rails through 46 dB on the noise source),
  stability beyond ~30 min, weak-channel sensitivity, and the zero-sample-wedge propensity, which is BBG0's actual failure.
- **So:** a reasonable UHF-leg spare; not the L-leg replacement.
