# The method's floor against caesium: −0.06 ppb at 20 MHz

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** **Unverified as WWV at every frequency; presumed the laboratory carrier at 10 MHz, and suspect at 20 MHz**, which is the second harmonic of a 10 MHz reference: a measurement referenced to the comb (which is on the GNSS-disciplined PHC) of a GNSS-locked laboratory carrier would read within a part in 10^10 of nominal whatever the receiver's own clock was doing, as the headline does. No ticks were demonstrated in these captures (X310 BasicRX, night of 2026-09-18/19). "Against caesium" is withdrawn until a capture with WWV's modulation supports it. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Night of 2026-09-18/19, 22:28–05:40, 7.2 h, 2755 blocks.** X310 **BasicRX** —
LO-free, GNSS-disciplined, hardware-timestamped — 2.0 MS/s, 1.05 s analysed,
32 kHz comb, 7 dB pad, **TV antenna with no HF resonance**. All five WWV
frequencies scanned throughout. `tools/wwvrun.py`. **Confidence:** measured.

Every frequency is below 62.5 MHz, so k = 0 and the comb's sideband artefact
([the 4.4 kHz comb sideband](2026-09-18-comb-phase-modulation-4.4kHz.md)) is identically absent. This is the only band
where an absolute comb-referenced number is safe, which is why the test was run
here.

## THE RESULT — 20 MHz, blocks with a trusted comb fit (n = 277)

| | median | spread (p16–p84)/2 |
|---|---|---|
| **uncorrected** | −2.88 ppb | 2.55 ppb |
| **comb-corrected** | **−0.06 ppb** | **0.89 ppb** |

The correction improves the median **48-fold** and the spread **2.9-fold**,
against a caesium reference owing nothing to this laboratory. That is the
**floor** of the technique — how closely it agrees with truth when the carrier is
strong and the comb fit is sound. It is consistent with, and measured far better
than, the +0.12 ppb the abstract quotes from an RTL-SDR.

**What it is NOT:** a demonstration that the comb removes a receiver's error. The
X310 is already GNSS-disciplined, so the uncorrected error is only −2.88 ppb and
there is almost nothing to remove. The abstract's +3.6 ppm → +0.12 ppb claim needs
a receiver with a real error, and that still wants the dongle on HF.

## A DEFECT IN MY OWN TOOL, and it inverted the conclusion

`wwvrun.py` shipped **without a discriminant gate** — the check every other tool
in this series carries. A negative discriminant means the grid landed on the
**midpoints between comb lines**, so the clock ratio from it is a fit to empty
spectrum.

| MHz | usable blocks | fraction with discriminant < 6 dB | min | median | max |
|---|---|---|---|---|---|
| 10.0 | 407 | **100%** | −28.9 | **−23.5** | −21.3 |
| 15.0 | 62 | 0% | 17.1 | 18.6 | 22.0 |
| 20.0 | 551 | **50%** | 4.1 | 6.0 | 10.5 |

**Every single 10 MHz block was on the midpoints** and all 407 are void. Half the
20 MHz blocks were too.

Ungated, the analysis said the correction **made things worse** — 10 MHz spread
going from 2.42 ppb uncorrected to 11.82 corrected, 20 MHz from 2.85 to 1.15 and
"comb noise 3.17 vs receiver error 2.85, correction HURTS". Gated, 20 MHz becomes
2.55 → 0.89 and the median improves 48-fold. **The gate did not refine the answer,
it reversed it.** The gate is now in the tool with that measurement as its
justification.

### RESOLVED, same morning: tuning exactly half a comb spacing from a line

`fit_grid` references the grid phase to **band centre**. When the centre sits
exactly **half a comb spacing** from a line the phase is degenerate, and the fit
locks onto the midpoints. It follows the fractional offset, not the frequency:

| tuned | offset, in spacings | discriminant | lines found |
|---|---|---|---|
| **10.0000 MHz** | **0.500** | **−24.4 dB** | **0** |
| 10.0040 MHz | 0.625 | +23.4 dB | 63 |
| 10.0080 MHz | 0.750 | +21.3 dB | 63 |
| 10.0160 MHz | 0.000 | +21.7 dB | 63 |
| 20.0000 MHz | 0.000 | +5.6 dB | 63 |
| **20.0160 MHz** | **0.500** | **+0.5 dB** | **0** |

**20.016 MHz fails where 20.000 works**, and 10.004 works where 10.000 fails.
WWV at 10 MHz is exactly 312.5 spacings, so tuning to the carrier put every
single block on the degenerate point — all 407 of them.

**Fix: tune to the nearest comb LINE, never to the carrier.** It costs nothing —
the carrier is then at most half a spacing (16 kHz) away and sits well inside the
passband. Verified: retuned to 9.984 MHz, 10 MHz now returns +5.6, +2.2, +2.9,
−2.8, +7.2, −0.5 ppb where it previously returned nothing usable.
`tools/combfold.py` already snapped the centre this way; `wwvrun.py` did not, and
now does.

**A second observation from the same test:** 20 MHz returns a discriminant of only
**5.6–6.0 dB** — the comb is weak up there, consistent with its 1/f envelope — so
the 6 dB gate cuts straight through the 20 MHz distribution and explains the 50%
rejection rate. The gate is doing its job but its threshold sits in the worst
possible place for the one frequency with a 74 dB carrier. Worth revisiting
whether fit residual is the better discriminator: it separated broken from sound
fits by a factor of twenty (0.0084 Hz against 0.0003–0.0004) where the
discriminant separated them by sign alone.

## AVAILABILITY ACROSS THE NIGHT (% of blocks passing all gates)

| hour | 2.5 MHz | 5 MHz | 10 MHz | 15 MHz | 20 MHz |
|---|---|---|---|---|---|
| 22:28 | 0% | 0% | 78% | 12% | **100%** |
| 23:28 | 0% | 1% | 92% | 16% | **100%** |
| 00:28 | 0% | 1% | 64% | 8% | **100%** |
| 01:28 | 0% | 5% | 68% | 9% | **100%** |
| 02:28 | 0% | **14%** | 84% | 16% | **100%** |
| 03:28 | 0% | 11% | 57% | 13% | **100%** |
| 04:28 | 0% | 8% | 73% | 5% | **100%** |
| 05:28 | **7%** | 0% | 80% | 13% | **100%** |

(10 MHz percentages count blocks passing the *carrier* gates; all of them fail the
discriminant gate added afterwards.)

**Bob was right to insist no frequency be dropped.** An earlier version removed
2.5 and 5 MHz on early-evening reception. 5 MHz rose from 0–1% to **14% around
02:28**, and 2.5 MHz first appeared at all in the **final hour**. Judging a band
before midnight and deleting it would have missed both.

**20 MHz at 100% all night on an antenna with no HF resonance** is the surprise
of the run, and it is the frequency the abstract should lean on.

## THE LIMIT IS CARRIER SNR

Pooled across frequencies, corrected error against carrier SNR:

| SNR | n | median abs error | spread |
|---|---|---|---|
| 25–28 dB | 181 | 5.32 ppb | 8.95 ppb |
| 28–31 dB | 161 | 9.75 ppb | 17.90 ppb |
| 31–35 dB | 158 | 8.37 ppb | 12.85 ppb |
| **70–80 dB** | 551 | **0.74 ppb** | **1.15 ppb** |

An order of magnitude of accuracy between a marginal carrier and a strong one.
The technique is **carrier-SNR-limited, and on this antenna the antenna sets it** —
which is a statement about the antenna, not about the frequencies.

## GATES, AND WHAT THEY CAUGHT

Two gates were added during the night and both earned their place immediately:

* **carrier SNR ≥ 25 dB** — 2.5 MHz rejected 509 times.
* **|offset| ≤ 1 ppm** — **5 MHz rejected 490 times**, repeatedly showing a strong
  carrier 8–32 ppm from nominal at 30 dB SNR. A caesium-referenced transmitter
  cannot be 32 ppm off, so something else sits within ±200 Hz of 5.000 MHz on this
  antenna. **Unidentified, and worth identifying** — it would have contributed
  hundreds of fabricated measurements.

## Conditions

X310 F4BF0A · BasicRX RF B connector B, antenna `B` · `clock_source`/`time_source`
external, asserted per block · 2.000 MS/s · nfft 2^21 (1.05 s) · 32 kHz
GNSS-disciplined comb, 7 dB pad · TV antenna, no HF resonance · NewHat ·
`~/wwv-overnight.jsonl`. The evening's earlier three-frequency run is kept
separately as `~/wwv-evening-3freq.jsonl` — different gates, different frequency
list, not to be pooled.
