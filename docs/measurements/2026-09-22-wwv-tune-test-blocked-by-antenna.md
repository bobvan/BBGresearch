# The WWV tune test cannot run on the TV antenna — and a suggestive comb-fit result anyway

**2026-09-22, ~01:00 CDT · BBG0 direct sampling, 2.048 MS/s, 32 kHz comb, MadHat ·
Confidence: measured, toggle-proved · Bob-authorised**

## The blocking fact

**WWV is not receivable on the present antenna.** Carrier SNR ran **8.5–13.9 dB across all
24 blocks at both tunes**, against the 25 dB `wwvrun` requires. The antenna is the Mornixol
UHF/VHF TV directional aimed at Willis/Hancock; it has essentially no HF response.

Every apparent frequency from those blocks is therefore a **noise argmax, not a carrier**.
That is why they scatter from −9769 to +3219 ppb: a ±200 Hz search window gives a noise
argmax sd of `W/√3` ≈ 231 Hz ≈ 23,000 ppb at 10 MHz, which is the observed spread.
See [[windowed-argmax-returns-the-carrier]].

**So the +0.12 ppb vs +280 ppb question is untouched by this run and needs an HF-capable
antenna on the receiver that carries the injector.**

## The comb, by contrast, is healthy — and that was my error earlier tonight

Toggle-proved at 1.6 s captures, median of 5 per arm:

| tune | OFF | ON | OFF | delta | bracket drift |
|---|---|---|---|---|---|
| 9.984 MHz | 2.610 | 7.691 | 2.644 | +5.06 dB | 0.033 dB |
| 10.300 MHz | 2.614 | 13.814 | 2.372 | **+11.32 dB** | 0.242 dB |

Earlier in the evening I reported "no comb, the injector is not reaching BBG0" and sent Bob
to check his wiring at midnight. **That was wrong, and the cause was a detector I
hand-rolled** — RULE 1 says not to, in as many words. Mine had no carrier notch, so strong
MF broadcast carriers flattened the rival-grid spread into a confident false negative at
every frequency. The project's own `comb_grid_db` finds the comb immediately.

## Capture length: shorter is NOT better, and the optimum is 1.6 s

MEASURED, comb ON, 5 reps each, 9.984 MHz:

| capture s | median dB | spread dB |
|---|---|---|
| 0.2 | 2.06 | 0.81 |
| 0.4 | 3.88 | 3.71 |
| 0.8 | 9.31 | 5.24 |
| **1.6** | **11.45** | **4.85** |
| 3.2 | 10.39 | 12.98 |

This is the documented processing-gain curve ([[comb-processing-gain]]: +3 dB per doubling
to ~0.9 s, ragged by 1.7 s, lost by 7 s). 4.0 s captures sit past the knee, which explains
a toggle reading 12.56 dB and then 8.11 dB minutes apart with tight brackets both times.

**A selection trap, recorded because it nearly set the whole run:** an auto-selector that
picked the *smallest spread* chose 0.2 s — where the comb reads 2.06 dB against an OFF
baseline of ~2.2, i.e. absent. **A quantity that is best when the signal is GONE is not a
quality metric** ([[effort-is-not-error]]). It also seeded its best-so-far on the first
iteration unconditionally, so its usability floor never applied to that candidate.

## Suggestive, NOT established: the comb fit is noisier at the on-line tune

Caleb's mechanism concerns `clock_ratio`, which needs only the comb — so it is testable
here even though WWV is not.

| tune | median resid Hz | resid > 1 Hz | median discriminant | **r_clock scatter (ppm sd)** |
|---|---|---|---|---|
| 10.300 MHz (DC between lines) | 0.712 | 4/12 | 6.23 dB | **11.05** |
| 9.984 MHz (DC on line k = 0) | 1.038 | 6/12 | 3.25 dB | **103.52** |

**9.4× worse clock-ratio scatter at the tune where the DC spike lands on the reference
line** — the direction Caleb predicted.

**But it is confounded and must not be quoted as confirmation.** In this run the comb was
also *weaker* at 9.984 MHz (ON 7.69 dB vs 13.81 dB), and a weaker comb alone gives a
noisier fit. Tune and comb strength are not separated. Worse for the inference: in a run
twenty minutes earlier the strength ordering was **reversed** (9.984 at 12.56 dB, 10.3 at
7.46 dB), so the strength difference is not a stable property of the tune and is plausibly
just raggedness.

**To separate them:** many more reps per arm so comb strength varies *within* each arm, or
equalise the arms by injector level. Either is cheap once an HF antenna is on the receiver.

---

## RESOLVED the same night: it was the antenna AND the receiver, and the RSPduo can do it

The test was declared blocked above. It is not — it is blocked **on a dongle**.

Through the **same antenna and the same feed**, measured within the hour:

| receiver | WWV 10 MHz carrier SNR |
|---|---|
| BBG0, RTL-SDR direct sampling | **8.5–13.9 dB** (needs 25) |
| RSPduo, Tuner 1 50 Ω, IFGR 40 | **52–62 dB** |

**Direct sampling bypasses the tuner, so an RTL-SDR has no HF gain at all.** That is ~50 dB,
and it is the difference between a measurement and a noise argmax. The dongle remains fine
for the *injected* comb — strong and local — and is useless for a weak off-air HF carrier.

So the earlier conclusion needs splitting in two, because only one half survives:

- **"The TV directional has poor HF response"** — still true, and it is why 25 dB is not
  comfortably exceeded even on the RSPduo's own terms at some frequencies.
- **"Therefore the test cannot run"** — FALSE. It was a statement about the dongle
  generalised to the bench, which is the same shape as the 2026-09-21 error of inferring a
  frequency-independent property from a measurement at one frequency.

The comb is also stronger on the RSPduo, and shows the **same tune asymmetry on both
receivers**: +19.63 dB at 10.3 MHz against +11.17 dB at 9.984 MHz (RSPduo, bracket drifts
0.05 and 0.03), same direction as on BBG0. Two receivers, one sign — the direction the
DC-spike-on-line-k=0 mechanism predicts, now measured rather than inferred.

An overnight campaign is running on the RSPduo carrying **both** open items in the same
blocks, since they are the same measurement: Caleb's pre-registered lever 2 (proportional
predicts ≈ −9.7 ppb, fixed offset predicts +280 ppb) and the tune-dependence test,
interleaved block-by-block. Comb armed once, toggle-proved at both tunes, then untouched.
`~/NOTES/rspduo-wwv-night.jsonl`.

## CORRECTED again, same night — "dongles cannot do off-air HF" is FALSE

Caleb caught this and he is right. The section above concluded a dongle has *"no HF gain
whatever"* and *"cannot do off-air HF on a UHF/VHF antenna."* **The same dongle model read
WWV 10 MHz at 59–62 dB (BBG1, n=94) yesterday and 53–55 dB (BBG0) the night before** — and
the entire +280 ppb baseline rests on those captures.

What survives is the **comparison**, which is the useful part and is what was actually
measured: on tonight's antenna and feed, the RSPduo reads WWV at 52–62 dB where the dongle
reads 8.5–13.9 — about **45 dB of HF sensitivity difference**. So a dongle needs a far
better HF antenna and feed than the RSPduo does. The previous chain supplied that; tonight's
does not.

**The error is the same one this file already documents, committed again in the opposite
direction**: earlier I inferred a bench-wide property from one receiver; here I inferred a
receiver-class capability from one antenna. Generalising past the variable actually changed
is apparently not cured by having just written it down.

## The comb slope is the clock error — NOT the uncorrected carrier

Caleb proposed rescaling the pre-registered lever-2 prediction using the uncorrected
reading, taking `uncorrected +147 ppb → true clock error −147 ppb`, giving −56.3 ppb for
the proportional branch instead of the registered −9.7 ppb.

**The data says otherwise, and the reason is the LO.** From tonight's run:

| tune | comb-slope clock error (`r_clock`) | uncorrected carrier | `lo_err_hz` |
|---|---|---|---|
| 10.300 MHz | **−7.78 ppb** (sd 12.66) | +134.17 ppb | **−15,993.4 Hz** |
| 9.984 MHz | −1272 ppb (sd 2066) | +135.21 ppb | −1.5 Hz |

The uncorrected carrier is dominated by a **−16 kHz LO offset**, not by the sampling clock —
consistent with the RSPduo's documented LO behaviour (+0.9 Hz to −14.4 kHz across its
range). The sampling-clock error measured by the comb *slope* is **−7.78 ppb**, close to the
recorded −0.035 ppm and nowhere near −147.

This is precisely the separation the slope-not-intercept method exists for, and which the
PTTI abstract already claims: *the slope yields the sampling-clock ratio while the intercept
absorbs any fixed offset in the path.* Using the uncorrected carrier as the clock error
would have mis-set the prediction by about 19×.

With Caleb's own ratio (bias / true clock error = 0.3833) and a = −7.78 ppb, the branches
are **proportional ≈ −3.0 ppb** against **fixed ≈ +279 ppb** — ~90× apart and opposite in
sign, so the test is *more* decisive than registered, not less.

## Early and unconfounded support for the DC-spike mechanism

The same table carries the strongest evidence yet for Caleb's hypothesis. At the **on-line**
tune, where the receiver's DC offset lands on comb line k = 0 — the line `clock_ratio` takes
`n_ref` from — the clock-error estimate is **−1272 ppb with sd 2066**. At the off-line tune
it is **−7.78 ppb with sd 12.66**. That is a **163× difference in scatter**.

Comb strength still differs between the arms (+19.63 dB at 10.3 vs +11.17 dB at 9.984), so
strength and tune are not fully separated. But an 8.5 dB amplitude difference would move
SNR-limited scatter by roughly 2.7×, not 163×. **The effect is far too large to be comb
strength**, which is the confound that made the earlier dongle result uncitable.

Early: 22 blocks, 1 passing all gates per arm. Not a result yet — recorded so the reading is
fixed before the night's data lands, not after.
