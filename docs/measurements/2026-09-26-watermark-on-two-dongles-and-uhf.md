# The watermark on two dongles: the comb is DETECTABLE on a dongle tuned to UHF, and two models differ at MF

**2026-09-26, FoB0.** Directional TV antenna resistively split to **BBG0** (RTL-SDR Blog, Q
branch) and **NESDR1** (NooElec NESDR SMArt v5, I branch), with the injected watermark on the
same feed: **SDP0 PPS 3 dB pad, SDP1 comb 13 dB pad** (Bob, triple-checked after the attenuator
mislabelling described in [the terminated baseline](2026-09-26-nesdr1-terminated-baseline.md)).
2.4 MS/s. Every measurement declares the **other** dongle parked on the tuner branch, because
the resistive split couples them and that is a condition rather than a schedule.

## Headline: the comb is DETECTABLE on both dongles tuned to UHF

> ## ⚠ RESTATED 2026-09-26, same day — "REACHES UHF" WAS AN OVERCLAIM ABOUT THE PATH
>
> This originally read *"the comb reaches UHF through the tuner"*. The toggle proof establishes
> that **the comb is detectable when the dongle is tuned to 521 MHz** — it does **not** establish
> that the comb arrived **by the RF path through the tuner**, and toggling SDP1 cannot separate
> those, because it removes the comb from every path at once.
>
> **My own data argues against the RF reading, and the comparison is on ONE receiver.**
> *(Corrected 2026-09-26: an earlier version of this box compared an X310 against a dongle. Wrong
> — [2026-09-16-comb-reaches-uhf.md](2026-09-16-comb-reaches-uhf.md) was measured on **BBG0**, the
> same dongle. I asserted a cross-instrument comparison from memory inside a passage whose whole
> point was that I had failed to check something. The single-receiver version below is stronger.)*
>
> | same receiver, BBG0, 521 MHz | configuration | discriminant |
> |---|---|---|
> | 2026-09-16 | comb **no pad** + high-pass fitted, injector antenna port **terminated** | **+25.7 dB** |
> | 2026-09-26 | comb **13 dB pad**, no high-pass, TV antenna **live** | **+19.04 dB** |
>
> What the RF path predicts for the second configuration: **−13.0 dB** for the pad and **−25.6 dB**
> for losing the high-pass (that record measures the filter's UHF lift at +25.6 dB) — **−38.6 dB**
> in total, which puts the comb at −12.9 dB, i.e. **under the floor**. And swapping a terminator
> for a live antenna adds noise, making detection harder still.
>
> **Observed: +19.04 dB.** The discriminant saturates once the comb clears the noise, so this is
> not a level measurement — but it is a **threshold** argument, which is the one that bites: with
> 38.6 dB less comb the line should have vanished into the floor, and it did not.
>
> The harmonic arithmetic agrees independently: n ≈ 16,281 sits 20·log₁₀(16281) ≈ **84 dB** below
> the comb fundamental on a 1/f envelope.
>
> **Pre-registered consequence** (the lead's hypothesis, unconfirmed): if the comb is entering the
> RTL2832U's ADC directly through the permanently-connected direct-sampling tap, then because
> **28,800,000 / 32,000 = 900 exactly** every comb line aliases onto a 32 kHz grid, giving a
> tune-independent replica. That would make the +19 dB the replica rather than the RF comb.
> **The discriminating test is one minute: a replica's level is independent of TUNER GAIN and the
> pilot's is not.** Survey holds the locks for it.
>
> **What is unaffected either way:** the ATSC pilot at 518.309 MHz is a real off-air carrier at
> +46 to +49 dB. And `r_clock` survives, because the replica's line SPACING is still the PHC's —
> it is the slope, never the intercept, which is exactly what slope-not-intercept is for.
>
> The cheap-node claim therefore narrows but does not vanish: **a broadcast pilot and a
> GNSS-disciplined comb are measurable in one capture on a $30 receiver.** Whether the comb got
> there through the antenna or through the ADC is open, and it matters for the injector design
> rather than for the concept.

Toggle-proved at **521 MHz**, comb switched off and on with the bracket drift recorded:

| unit | OFF / OFF | ON | delta | bracket drift |
|---|---|---|---|---|
| BBG0 | +1.85 / +1.97 dB | +21.01 dB | **+19.04 dB** | 0.13 dB |
| NESDR1 | +1.88 / +2.15 dB | +21.28 dB | **+19.13 dB** | 0.27 dB |

**And a real ATSC pilot is in the same capture** — channel 22's pilot at **518.309 MHz**, at
**+46.25 dB** (BBG0) and **+49.20 dB** (NESDR1) over the window median, exactly where 518 MHz +
0.31 MHz puts it.

**That pair in one capture is the cheap-node concept demonstrated**: a broadcast carrier and the
local GNSS-disciplined timebase, measured against each other, on a $30 receiver. Previous UHF
comb reach was measured on the X310; this is the first on dongles, and it needed no high-pass
and no pad removal, contrary to the earlier X310 result's conditions.

## ~~The two models are NOT interchangeable, and the gap is 56 dB~~

> ## ⚠ WITHDRAWN 2026-09-26, same day — THE GAIN CONFIGURATION WAS NEVER CONTROLLED
>
> Bob asked whether BBG0 could simply have been in **AGC** while NESDR1 sat at a low fixed gain.
> Checking the tooling rather than reasoning about it: **`rtlsdr_set_agc_mode` was not bound in
> `tools/rtldirect.py` at all**, and `rtlsdr_set_tuner_gain_mode` was called **only when
> `direct == 0`** — so every direct-sampling capture inherited whatever gain state the device was
> last left in. `self.gain` was set to `None` in that mode, so the condition was not even
> recorded. And librtlsdr exports **`rtlsdr_set_agc_mode` with no getter**, so the prior state is
> not merely unrecorded but **unreadable**.
>
> **Two independent signatures point at an active AGC on BBG0:**
> - it read **peak exactly 1.0000** with modest rms, which is what an AGC does — it raises gain
>   until peaks hit the rail — where a fixed-gain receiver lands wherever the signal puts it;
> - its two PPS **OFF brackets disagreed by 3.75 dB** while NESDR1's were stable to 0.3 dB. An
>   AGC re-ranging between captures produces exactly that, and it is why the PPS test on BBG0
>   returned *inconclusive* rather than a verdict.
>
> **So 56.6 dB is not a receiver-path difference. It is a difference measured in an uncontrolled
> gain configuration, and it is fully consistent with one unit auto-ranging.** The number stands
> as an observation of what two differently-configured receivers reported; it establishes nothing
> about their relative sensitivity, and the FoB1 conclusions drawn from it below are suspended.
>
> Fixed in `tools/rtldirect.py`: `set_agc_mode` bound, AGC and tuner gain mode set
> **unconditionally** including in direct sampling, and both recorded in a `conditions` dict that
> labels the AGC value as *commanded* rather than confirmed — because no readback exists and
> implying one would be worse than admitting the gap.
>
> **The UHF result is unaffected**, and for a stated reason rather than by luck: it was taken on
> the **tuner branch with gain explicitly set to 20.7 dB on both units**, and both reported that
> value back. The comb reach at 521 MHz (+19.04 and +19.13 dB) and the ATSC pilot at 518.309 MHz
> stand.
>
> **Re-measurement needed:** repeat the 1 MHz comparison with AGC commanded off and the same
> configuration on both units. That needs the bench, which is currently released to Survey.

### The original claim, retained


At 1 MHz on each unit's own direct-sampling branch, same split, same watermark:

| | NESDR1 (I branch) | BBG0 (Q branch) | difference |
|---|---|---|---|
| I / Q peak | 0.043 / 0.043 | **1.0000** / 0.890 | |
| I rms | 0.027 | 0.111 | 12 dB |
| clipped (≥0.98, per channel) | 0.0000 % | 0.0001 % | |
| comb on-grid | −103.82 dB | **−47.22 dB** | |
| comb toggle delta | +12.87 dB | **+55.80 dB** | **42.9 dB** |

**BBG0's comb is 56.6 dB stronger on the same feed.** The coupling between the two dongles is
bounded at ~3.2 dB, so this is the receiver path and not the chain. **Note BBG0 is at the edge of
its converter** — peak exactly 1.0000 with 0.0001 % of samples at or above 0.98, i.e. touching
full scale rather than grossly clipping. NESDR1 is using 3 % of full scale at the same time.

**So one pad cannot serve both.** They sit on one splitter and one of them is 56 dB from where it
wants to be whichever value you choose.

**At UHF through the tuner they are equivalent** (+19.04 against +19.13 dB). The disparity belongs
entirely to the direct-sampling path, which is consistent with the branch asymmetry: the Blog
units tap HF through a dedicated transformer on Q, and whatever the NESDR does on I couples far
less well.

### Consequence for the FoB1 receiver choice, which is what this campaign is for

- **If FoB1 needs MF/HF** — the AM rung, WWV — **NESDR1 is a poor choice** and BBG0-class units
  are 56 dB better placed.
- **If FoB1 needs VHF/UHF only**, the two are equivalent and NESDR1 is fine.
- **Sending two DIFFERENT models to one node costs a per-receiver pad.** This tempers advice
  given earlier the same day that two different models are better because their failure modes
  are independent: that remains true, and it now carries a price — a single injector level cannot
  put both in range. Two of the same model share a failure mode but share an operating point.
  It is a genuine trade, not a preference.

## The PPS is still not recovered on a dongle

| unit | result |
|---|---|
| NESDR1 | **absent** — toggling changed the reading by −0.73 dB against 12.00 required |
| BBG0 | **inconclusive, and correctly so** — the two OFF brackets disagreed by 3.75 dB (> 3.00), so the test refused to conclude either way |

BBG0's unstable brackets are consistent with its converter sitting at full scale: a clipped
capture does not preserve pulse structure. The honest position is that the injected PPS has still
never been recovered on a dongle, and the next attempt wants BBG0 backed off from full scale
first.

**Both PPS attempts used ≥5 s captures deliberately.** `PPS_SPLIT_MIN_SECS` is 5 s for a measured
reason: at 3 s the 1 Hz harmonics overlap within ±2 bins and armed reads +5.9 against disarmed
+5.6 — no discrimination at all. Comb and PPS therefore need different capture lengths in the
same run.

## Open, with the puzzle stated rather than waved at

A strong narrow line sits within ~100 Hz of **520.000 MHz**, at +41 to +44 dB over the median on
both units. 520.000 MHz is exactly 16250 × 32 kHz, so a comb line is the obvious candidate.

**What does not fit:** the two dongles agree on its absolute frequency to about **120 Hz, i.e.
0.23 ppm**, while their measured clock errors differ by roughly **4 ppm** (BBG0 −3.04, a V3
+1.20). Two receivers 4 ppm apart should disagree by ~2 kHz on a 520 MHz absolute. Either the
line is not what I think, or my model of how a dongle's reported absolute frequency depends on
its crystal is wrong — and the second is squarely
[`rtlsdr-lo-offset-not-clock`](../design/lo-free-hf-timestamping.md) territory, where an
uncorrected carrier and a comb-slope clock error differed by a −15,993 Hz LO offset.

**A method note on why this is still open:** my discriminating test searched only ±20 bins
(±23 Hz) around 520.000 MHz, and the feature sits 40–80 Hz away, so the narrow window missed it
at two of three tunes and reported a weak neighbouring bin instead — while the *global* argmax
found it. A search window narrower than the thing's own frequency uncertainty is a test that can
only fail. Needs a ±5 kHz window across several tunes to settle.

**Also still open:** whether the comb pad now behaves linearly with the correctly-labelled
attenuators. That needs a pad step, and the pads cannot be changed remotely.
