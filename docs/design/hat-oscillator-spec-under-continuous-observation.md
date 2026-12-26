# HAT oscillator spec, assuming continuous observation works

**Caleb, 2026-10-19, for Hardy (HAT item 2 in `hat-and-injector-architecture.md`).** This is a spec input, not a
compensator: no software corrects a poor crystal (Bob, 2026-10-15, `no-software-for-a-poor-crystal`). Marks: **[M]**
measured, **[D]** derived, **[A]** assumed. Cells measured by the lead are credited to the lead.

**The assumption (Bob, 2026-10-19):** continuous observation works in production. In a GNSS outage the clock is steered
by unbroken PN511 time transfer from clocks that still have GNSS (`continuous-observation.md`), not by 30 s duty-cycled
sessions. So the oscillator's job is to let that steering loop run **slowly**, and to bridge the short gaps a continuous
stream still has. It is not a holdover oscillator: holdover across a joint GNSS + SoOP loss belongs to the indoor
holdover clock (`rooftop-clocks-and-indoor-holdover.md`).

## The spec lines

The design point is a steering loop with time constant **τ_L = 60 s**, with **120 s as the stretch** and the oscillator
allowed **≤ 10 ns** of the 20 ns budget. The next section says why. *(Amended 2026-10-19 after Hardy's review, and again the same day after the lead's: the CPU-step onset is a lower bound, ≥ 1.25e-10/s, because −75 ppb was still climbing at 10 min; MadHat's fan-edge cells use +120 / +60 s windows. Hardy's amendment: the first
version put the design point at 60–120 s and scored 120 s. At 120 s the outdoor diurnal ramp binds (row 6), so 120 s
is now the stretch, tied to a measured part slope.)* Each line is a limit on the frequency at the oscillator, in the
installed enclosure, under capture load.

| # | requirement | **at τ_L 60 s (design)** | at τ_L 120 s (stretch) | today's i210 XO [M] | factor over |
|---|---|---|---|---|---|
| 1 | **frequency step** (a fan edge, a load edge, a compensation-table update) | **≤ 0.36 ppb** | ≤ 0.18 ppb | NewHat fan edge −142 ppb (single lag), −282 at 60 s (FIR); MadHat ±5 ppb after foam (−21/+13 before) | 14× (foamed) to 780× at 60 s; 30–1,600× at 120 s |
| 2 | **frequency ramp** (a thermal ramp at the part) | **≤ 10 ppb/h (2.8e-12/s)** | ≤ 2.5 ppb/h (6.9e-13/s) | CPU load −75 ppb per core in 10 min, still climbing (time constant > 10 min): **≥ 1.25e-10/s at onset**, ≤ ~2.0e-10/s (the lead; sign convention unchecked, see HAT item 2) | ≥ 45× at 60 s; ≥ 180× at 120 s |
| 3 | **random wander**, σ_y at τ_L | **≤ 1.7e-10** | ≤ 8e-11 | minute-band sd 4.0 ppb (MadHat, foamed), 13.6 ppb at 90–300 s (NewHat, fan pinned); σ_y(30 s) 8e-9 to 1.1e-8 before both fixes | ~24–80× at 60 s; ~50–170× at 120 s |
| 4a | **gap survival**: mean rate error across a 5 min gap, held integral | ≤ 9e-9 (3× margin on the 7.8 µs half-cell) | same | gap end at 300 s: MadHat 2.0 µs (passes), NewHat 10–15 µs (fails) (the lead's replay) | NewHat ~2× |
| 4b | **gap accuracy**: stay inside 20 ns across a gap | 1.7e-10 mean over 2 min | same | — | — |
| 5 | **thermal condition at the part**, from 1–2 at an assumed 10 ppb/°C local slope [A] | **≤ 1 °C/h, no step > 0.04 °C** | ≤ 0.25 °C/h, no step > 0.02 °C | bare crystal 50–240 ppb/°C (below) | — |
| 6 | **diurnal ramp at the part** (Hardy) [D]: ~10 °C p-p outdoors peaks at π·10/24 ≈ 1.3 °C/h in air; an enclosure attenuates a 24 h period only a few times, so ~0.3–0.6 °C/h at the part | fits at 10 ppb/°C (allowed 1 °C/h) | **binds** unless dF/dT ≤ ~5 ppb/°C or the enclosure gives ≥ ~5× at 24 h | not measured at the part; the TMP117 will | — |

How to read them:

- **Rows 1–3 are the oscillator's share of accuracy** while the stream is up. They are derived limits [D], each one
  spending the whole 10 ns.
  - **Rows 1 and 2 set a PEAK of 10 ns inside an RMS budget** (Hardy). For a rare event, such as one step a day, that
    is conservative: its contribution to an hour's rms is small.
  - A **sustained** ramp, such as the diurnal one in row 6, holds its D·τ_L² offset for hours, so it counts nearly in
    full.
  - So √(F² + C²) below is exact only for sustained terms, and conservative for rare ones. When several are present together they add roughly in quadrature, so a part that sits at
  every limit at once misses by √3. Leave margin on whichever term the enclosure cannot pin down.
- **Row 4 is about gaps** (retunes, restarts, chain breaks). 4a keeps the comb cell, and any shielded TCXO meets it
  with ease. 4b is the much tighter accuracy line. A part that meets row 3 holds 20 ns across gaps up to ~2 min, and a
  longer gap should be flagged as degraded rather than designed away.
- **Row 6 is why 60 s is the design point.** At 120 s the outdoor diurnal ramp alone uses the whole ramp allowance at
  10 ppb/°C. So 120 s is a stretch, open only to a part with a measured slope of ≤ ~5 ppb/°C or an enclosure measured
  to give ≥ ~5× at a 24 h period.
- **Row 5 restates 1–2 as temperature,** and the slope is an assumption until a part is chosen. Choose the part by
  its datasheet frequency slope (dF/dT) and its ADEV at 10–100 s. A part with half the slope doubles the allowed ramp.
- **These limits are tighter than HAT item 2's σ_y ≤ 3e-10 over 30–300 s:** ~2× on σ_y at the 60 s design point
  (~4× at the stretch), and more on steps and ramps once they are scored in physical units (proposal 2 below). That bound came from the 30 s
  duty-cycled cadence's knee. Continuous observation lowers the transfer floor, so the oscillator can matter down to
  ~1e-10. It is the same family of requirement, made stricter by a better transfer.

## Why τ_L 60 s (120 s stretch) and 10 ns

The lead's holdover replay (`2026-10-18-holdover-replay-continuous-vs-duty-cycled.md`, corrected d0 run, same 9
outages) puts numbers on the trade [M, replay]. It steers a simulated denied clock with continuous ch33 PN511 transfer,
using a type-2 PI loop with time constant τ_L.

- **With a perfect crystal**, the error is the transfer's own noise, and it falls as the loop slows:
  **44.6 ns at τ_L 3 s, 28.2 ns at 60 s, 25.5 ns at 120 s.**
- **With today's crystals** the best loop is fast, because a noisy crystal forces it there:
  - MadHat (not yet foamed) is best at τ_L 3 s, at 50.3 ns.
  - NewHat (fan cycling) is best at τ_L 2 s, at 84.9 ns.
  - In quadrature, the crystal adds ~23 ns (MadHat) and ~71 ns (NewHat) [D].
- **So the oscillator's value is not the error it adds at a fast loop. It is permission to slow the loop down.**
  - At τ_L 3 s, even a perfect crystal leaves 45 ns.
  - At τ_L 120 s it leaves 25.5 ns, and that is today's one-channel, HF-epoch-tied transfer.
  - The replay page says 20 ns needs both a quieter crystal and a better transfer: more channels and no HF-epoch
    ties. With a transfer floor F, the clock reads about √(F² + C²), C being the crystal's term. F = 15 ns and
    C = 10 ns give 18 ns. F = 17 ns and C = 10 ns give 19.7 ns.
- **10 ns is the share this page gives the oscillator.** It is a budget choice [D], made because the transfer floor is
  the term that is harder to move. If the transfer improves past F ≈ 15 ns, the oscillator's share can grow. If it does
  not, no oscillator reaches 20 ns, and the spec should not chase it.

## The loop arithmetic [D]

`tools/loopconst.py` simulates the replay's loop: type-2 PI at 1 Hz, ζ = 0.7, kp = 2ζ/τ_L, ki = 1/τ_L². It asserts the
two constants below.

- **A frequency step Δy** gives a peak phase error of **0.46 · Δy · τ_L** (0.46–0.50 over τ_L 3–120 s). For example,
  1 ppb gives 27.6 ns at τ_L 60 s and 55.1 ns at 120 s.
- **A frequency ramp D** gives a steady phase error of **D · τ_L²**, because ki = 1/τ_L² is the loop's acceleration
  constant. For example, 1e-12/s gives 3.6 ns at 60 s and 14.4 ns at 120 s.
- **Random wander** gives about σ_y(τ_L) · τ_L. This is the usual order-of-magnitude form: the constant depends on
  the noise type.

**Rows 1–3 are these three set equal to 10 ns.**

Two checks against the replay:

- **The CPU step.** It is −75 ppb per core at the END of a 10 min step, still climbing, so a ramp of ≥ 1.25e-10/s at
  onset (1.25–2.0e-10/s for a first-order time constant ≥ 10 min; the replay models it as exactly 10 min).
  - At τ_L 30 s, D · τ_L² predicts a peak of ~110–180 ns.
  - The replay's 1 h rms rose by +40 ns. An rms over an hour should sit below the peak, so the two are consistent.
  - At τ_L 5–10 s the formula gives 3–12 ns, against < 1 ns of rms in the replay.
  - So the formula is an upper estimate. The ramp decays before the loop settles.
- **The 300 s gap.** A held integral turns the rate error into a phase error that grows linearly. NewHat's 10–15 µs
  over 300 s is a mean rate error of 3–5e-8, at the scale of its fan edge, as it should be.

## Measured inputs: today's i210 cards

These are the PoC cards, not the HAT's TCXO, so they show the hazards and their sizes, not our part's. All are
**[M]** and from the campaign and its aftermath (`time-transfer-campaign` memory, `pi-fan-cycles-the-nic-crystal`,
`board-outline-and-enclosure.md`, HAT item 2).

| input | MadHat (lab, i210 card, foamed 10-15 18:35Z) | NewHat (outdoor table, i210 card, fan pinned 10-15) |
|---|---|---|
| **ppb/°C** | no board sensor (ds3231 reads nan) | +239 ppb/°C at the HAT-stack DS3231 (r 0.967, 14.7 h); +105 the next night (r 0.62); −50 ppb/°C lower bound from the load steps at fan state 1 (the lead). The sources use different sign conventions; the magnitude is **50–240 ppb/°C** |
| **fan-edge step**, rate(edge+60 s) − rate(edge−20 s), median ≥ 20 edges | ⚠ **different windows from the header:** on at +120 s, off at +60 s (the on-response is slower). Before foam: on +13, off −21 ppb (n 43/42); after foam: −1 / +5 ppb (n 22/22), −4 / −0 in holdover (the lead) | single-lag −142 ppb fan-on minus fan-off; FIR cumulative −172 / −282 / −406 ppb at 30 / 60 / 120 s (Caleb, replicated by the lead); removed by pinning the fan |
| **load step** | survey load explains < 1.5 % of 5 min frequency variance (the lead, 22 h) | −75 ppb at 1 core, −155 at 2 (heat, not contention); the fan's upper trip is in the loop at 4 cores (the lead) |
| **bursts** | holdover oo-mh-1: −144 / −220 / −119 ppb in 5–8 min bursts, unexplained; LOCKED 300 s-mean step-to-step 43.6 ppb rms, p99 172, max 272 (the lead) | the one-sided bursts were the fan (retracted 10-15); none since the pin |
| **wander, after the fix** | minute-band sd 4.0 ppb LOCKED, 9.6 in holdover; 10 min high-passed rate sd 14.5 → 2.4 ppb in tt0003 | 90–300 s band 13.6 ppb (74–84 in fan episodes); ±30 ppb over 10–60 min in tt0003 with no logged driver |

**What each one costs at τ_L 120 s** [D, from the arithmetic above]. At the 60 s design point a step costs half as much and a ramp a quarter, which changes no conclusion:

| input | cost at τ_L 120 s |
|---|---|
| NewHat fan edge, if unpinned (FIR −282 ppb, a 1–5 min low-pass) | several µs, up to a ~15 µs step bound |
| MadHat foamed fan edge, ±5 ppb | ~0.3 µs |
| one-core load step, onset ramp ≥ 1.25e-10/s | ~1.8–2.9 µs (an upper estimate for the ramp given, see the checks) |
| a MadHat-class burst (−220 ppb over 5–8 min) | ~7–11 µs |
| foamed MadHat wander (4 ppb) | ~0.5 µs |
| pinned NewHat wander (13.6 ppb) | ~1.6 µs |

This table is why today's crystals cannot run a slow loop, and why the replay's optimum sat at τ_L 2–3 s.

**Caveat on NewHat's applied-frequency statistics:** since at least 10-07, about half of NewHat's rows were in the F9T's
stale-TM2 regime, where each edge arrives 1 s late (`newhat-measurement-host`, 10-18). The loop then steered on 1 s old
phase and lost the glitch seconds. That inflates NewHat's in-loop phase residuals (the lead: 21.8 against 11.6 ns median),
but it should move minute-band frequency statistics little, because a 1 s plant delay is small against 1–10 min. It is
unmeasured, and NewHat's rows above may carry it.

## What the board has to do, given these inputs

These follow from rows 1, 2 and 5 against the measured inputs. Most are already in `board-outline-and-enclosure.md`;
this page sets how far each must go.

1. **The fan must not switch.** A fan edge at the part must be ≤ 0.36 ppb (0.18 at the stretch) against −142 ppb measured on a
   bare card in airflow: ~400× (~800×), with no thermal design shown able to attenuate that much. So the fan duty is **fixed at boot**
   (already required) and the TCXO sits under the still-air cover. Foam gave ~30× on MadHat: needed, not sufficient. Two more requirements from Hardy's review:
   - **The still-air cover is required even with a fixed fan,** not belt-and-braces. A TCXO is itself
     airflow-sensitive: a fast draft puts a temperature gradient between its internal sensor and its crystal, and the
     compensation cannot follow it.
   - **"Fixed at boot" holds only if nothing overrides it.** The Pi firmware's over-temperature behavior, or any
     thermal trip, would produce exactly a fan-edge step. So size the fixed duty so that the worst-case enclosure never
     reaches a trip. A trip that does occur is logged as an event, and the clock is flagged degraded across it, not
     silently absorbed.
2. **The TCXO must not see CPU load heat.** One core moved the bare card by −75 ppb in 10 min, still climbing. Row 2
   needs a ≥ 45–180× smaller ramp at the part. This is what the oscillator thermal island (isolated, slotted copper,
   TMP117 bonded beside the TCXO) is for, and the HAT item 2 load-step acceptance test is the screen. Score it with the
   peak local Allan statistic against row 2's ramp, not only record ADEV.
3. **The part's own slope and steps.**
   - A bare crystal at 50–240 ppb/°C would need ≤ 0.01–0.05 °C/h at τ_L 120 s, which no outdoor enclosure gives. That
     is what the TCXO is for.
   - Prefer a part whose datasheet states dF/dT. At ≤ 10 ppb/°C, row 5 allows 0.25 °C/h; at 5 ppb/°C, 0.5 °C/h.
   - For a digitally compensated part, the update step must be ≪ 0.36 ppb (row 1), or its effect must be shown
     by the jump screen in HAT item 2. At these limits, "prefer analog compensation" is close to a requirement
     (Hardy).
4. **Bursts like MadHat's oo-mh-1 cost ~7–11 µs at τ_L 120 s.** The cause is unknown on that card. The HAT's TMP117
   beside the frequency is what will show whether a TCXO under the cover has them at all, and that is part of the
   acceptance test, not an assumption.

## Holdover, in the industry's phrasing

Per `docs/reference/holdover-specs-industry-context.md`, state error after a fixed duration with the temperature
condition in the line, and keep broadcast-aided and oscillator-alone in separate sentences.

**Broadcast-aided** (network GNSS through continuous observation, transfer chain unbroken):

- **Projected for a part that meets rows 1–3** [D]: √(F² + 10²) ns rms, held for the length of the outage. With today's
  one-channel transfer floor, that is **~30 ns rms at τ_L 60 s** (F = 28.2 ns), or ~27 ns at the 120 s stretch
  (F = 25.5 ns). Condition: fan fixed, ramp at the part ≤ 1 °C/h (≤ 0.25 °C/h for the stretch).
- **Replayed with today's crystals** (the lead [M, replay], 1 h outages, run5 of 10-12): **50 ns** rms on MadHat and
  **85 ns** on NewHat.
- **Measured with duty-cycled 30 s sessions**, the time-transfer campaign's SPEC LINE v3 (cells: MadHat tt0005 Caleb,
  NewHat tt0005 the lead) [M]: **0.79 µs** rms on MadHat and **1.18 µs** on NewHat at 2 h. Both are ~40× and ~59× over
  20 ns.

**Oscillator alone** (a joint GNSS + SoOP loss, no broadcast input):

- **Measured for today's cards** (the oracle hold, the best single constant frequency over the window, MadHat tt0005)
  [M]: 0.61 µs at 15 min, 7.97 µs at 60 min and 20.7 µs at 2 h. NewHat tt0005 reached 184 µs at 2 h (the lead).
- **A part that meets the 120 s column's rows 2–3 exactly** [D, worst case at the ramp limit, holding from a correct
  frequency]: σ_y·T plus ½·D·T². That is **~60 ns at 5 min, ~0.4 µs at 15 min, ~5 µs at 1 h and ~19 µs at 2 h**, with the
  ramp term dominating past ~10 min. At the 60 s column's limits it is ~4× worse past ~10 min.
- **So the TCXO holds 20 ns alone for well under 5 min.** This is not a HAT requirement. It is the reason holdover
  lives in the indoor holdover clock.

The two oscillator-alone lines are not one comparison. The first is a measured rms over a real afternoon. The second is a
bound at a ramp the enclosure is required not to exceed.

## The transfer's own stability (the broadcast arm)

For scale: the arm the oscillator is being steered by. These figures are the lead's replay and Survey's ties [M].

- **Its noise:** the transfer error E has a TDEV of 11.18 / 10.99 / 11.54 / 11.39 ns at 2 / 4 / 8 / 16 min (run5, ch33,
  d0-refined).
- **The perfect-crystal floor's ADEV:** 2.4e-10 at 300 s and τ_L 3 s, and 1.4e-10 at τ_L 30 s.
- **Consequence:** below ~1e-10 the oscillator is better than the arm at minutes, and more oscillator buys nothing.
  That is the knee of `oscillator-need-and-the-soop-floor.md`, now measured on the continuous stream. It is why row 3
  stops at 1.7e-10 (8e-11 for the stretch) and does not ask for an OCXO.

## Changes this proposes for HAT item 2 (for Hardy to accept or not)

1. **Add rows 1–3 and 6, both columns, with 60 s as the design point,** as the oscillator's share under continuous
   observation, beside the existing
   σ_y ≤ 3e-10 over 30–300 s. That bound stays as the duty-cycled fallback.
2. **Score the load-step and fan tests in physical units** (Hardy's form).
   - Fit a step and a ramp to the free-run frequency across each load event, with the TMP117 aligned.
   - Accept on row 1 and row 2 of the chosen column.
   - Keep the peak local Allan statistic as the detector, with its thresholds converted. One step gives a single Allan
     pair of Δy/√2, so 0.36 / 0.18 ppb is ~2.5e-10 / 1.3e-10. A ramp gives D·τ/√2, per column:
     - **design (60 s), 2.8e-12/s:** 5.9e-10 at 300 s and 5.9e-11 at 30 s;
     - **stretch (120 s), 6.9e-13/s:** 1.5e-10 at 300 s and 1.5e-11 at 30 s.

     Against item 2's 3e-10 at both τ: at the design point item 2 is ~2× TIGHTER than row 2 at 300 s and ~5× looser at
     30 s. At the stretch it is ~2× (300 s) and ~20× (30 s) looser. *(Corrected 2026-10-19, Hardy: f9de350 gave only the
     stretch conversion and read it as if it held for both columns.)*
   - **Run it in CALIBRATING** (free-run, GNSS measured and not applied), not on LOCKED applied frequency, which carries
     the loop's own noise. Resolution is not the limit [D, Hardy]: at ~5 ns of white phase noise, a 300 s-vs-300 s rate
     difference resolves to ~0.003 ppb.
   - The constructed failure (the heater driven in a core-step shape) must show up in the fitted step and ramp.
3. **Record the part's dF/dT and compensation step size** beside the spec, so row 5 has a measured slope instead of the
   assumed 10 ppb/°C.

## Open

- **The 10 ns share and the 60 s design point are choices** [D]. They depend on the transfer floor, which is not this
  page's to set. If multi-channel transfer lowers F, the oscillator's share can grow and the rows relax with it.
- **The diurnal ramp at the part is unmeasured.** Row 6's 0.3–0.6 °C/h is Hardy's estimate from a ~10 °C p-p outdoor day
  and a few-fold enclosure attenuation. The TMP117 on the first outdoor HAT replaces it.
- **The constants are order-of-magnitude.** The wander form σ_y·τ_L in particular depends on the noise type. The HAT's
  acceptance test on the assembled board is the arbiter, not this arithmetic.
- **The replay is one night, one channel, 9–10 overlapping outages** (the lead's page lists the limits). The projected
  ~27 ns inherits all of them.
