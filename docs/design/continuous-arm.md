# The continuous arm: PN511 tracked without gaps, as a bbgld arm

*Lead: BBGresearch, 2026-11-08 (Bob's go to design it). Builds on [continuous-observation.md](continuous-observation.md),
which holds the measurements; this page is the integration. Tags: **[M]** measured, **[D]** derived, **[A]** assumed.*

## Why now

The pn511 arm observes three stations in one ~2 s session per slot on one dongle, then sits idle. Between sessions it knows
each station only modulo a 15,625 ns cell, and it has to guess the cell. That guess has now failed three ways:

- **Cadence.** At 240 s (adopted 11-06 for the SD write budget) a rate error over ±32.6 ppb wraps. NewHat cannot measure
  ch19/ch24's rate in-session at all (rate_fields 2 and 0), and MadHat's in-session rates moved ~30 ppb together overnight
  with the dongle crystal. The shadow-KF time transfer degraded from ~1 µs to tens of µs at 4 h [M, 11-07/08].
- **bbgld's own moves.** A +34 µs re-acquire slew between two sessions put MadHat's unwrap exactly 2 cells off [M, 11-08].
  (Fixed in code for slews and steps, `fix/pn511-unwrap-across-slew`; a fix for a symptom of the gap, not the gap.)
- **As a witness.** An arm whose integer comes from its own tracking cannot vouch for a move larger than half a cell, which
  is the job the phase-move cross-check gives it.

A receiver that never stops tracking never guesses a cell. contobs has run that way on both hosts since 10-11, and its
two-site time transfer measured **TDEV 11–12 ns at 2–16 min, 1.3–1.4× better than duty-cycled, limited by the PHC tie**
[M, run5, Survey 10-16]. It is research data today; nothing feeds it to the clock.

## What the arm delivers

One observation per tie interval (default 30 s) per continuous station:

> **z = (transmitter field-sync time) − (PHC time), in ns, with the whole-cell integer resolved INSIDE the stream.**

- **Field sync:** every field (41.3/s) placed on the stream's sample axis (contobs `fields.jsonl` today). Averaged over the
  interval: ~1,240 fields per 30 s against ~81 for a pn511 session [D].
- **PHC time:** the watermark's comb gives PHC time mod 15.625 µs at a reference sample; the PPS edge in the same stream
  gives the second, and so the cell. **Both come from the same samples as the fields, so no integer is ever carried across a
  gap or predicted** [D]. This is what makes it a resolving witness for the cross-check (the [M] lesson of 11-08).
- **σ:** from the interval's field scatter, floored at the measured multipath level (150–250 ns per field, flat in τ) [M].

## The PHC tie: two options, one now and one for the board

1. **HF epochs inside the stream (works on today's bench).** Retune for ~1 s every N min to 30.048 MHz, where comb and PPS
   are strong on every dongle here. The ADC clock keeps running, so the sample count and field timing stay continuous; the
   retune costs a counted 2 samples [M, run5]. Between epochs the stream's own field train carries PHC time forward at the
   PHC-minus-carrier rate. This is contobs v6 with `contobs_tie` [M]. Cost: the pilot's cycle count does not survive a
   retune, so carrier smoothing restarts each epoch.
2. **Watermark at UHF on the continuous leg (the HAT design answer).** No retune: comb and PPS in band. MadHat's NANO1 sees
   the comb at UHF [M, 10-05]; FoB1's leg does not. An injector question (Hardy, rev A).

Start with option 1; it needs no hardware.

## Where it lives in bbgld

bbgld owns radios and the PHC; arm daemons produce observations over its socket (`bbgld-process-architecture.md`). A
continuous radio does not fit the capture-file interface, so:

- **A new radio class, `continuous`, in bbgld's radio manager.** bbgld leases the dongle to one long-lived worker and
  never schedules captures on it. The worker is contobs's core (`pn511_core`, the async librtlsdr path, which is gap-free
  where SoapySDR is not [M]).
- **The worker reduces in RAM and writes observations, not samples** (`sd-write-budget.md`: spend CPU to save writes;
  stream through shared memory, never through files on the card). Writes: the observation rows (~kB/min) plus the
  budgeted raw sample (1 chunk/h, 1-in-K epochs) [D: well inside 0.2 MB/s].
- **`bbgad@pn511c`, an arm daemon, turns the reduced stream into arm observations** over the existing socket protocol
  (`arm` registration with `bias: True`, then joint observations with `t_obs`). Restartable on its own, like every bbgad.
- **pn511 (sessions) keeps running** on bbgld's scheduled dongle for the other stations and as the comparison. The KF sees
  two arms per shared station; their disagreement is a check on both.

## Robustness the stream must own

- **USB drops.** Invisible to the sample count; detected as a PPS edge jumping by the lost count, host time running ahead
  of index/rate, and the PN511 field grid (contobs `drop` / `drop_verdict`) [M]. A drop invalidates the stream's integer
  until the next tie: the arm reports nothing, never a guess.
- **Reference steps.** Stations re-reference (ch22 +857.5 ppb; ch24's 89 ppb two-state switch) [M]. Rate state resets on a
  detected step; carried in the bias's rate state, not hidden.
- **bbgld's own PHC moves.** Ties are taken against the PHC as it is, so a slew or step is simply seen. No prediction
  crosses it, so nothing slips.
- **Health.** `pn511c:<station>` FAIL when no valid tie for 2 intervals, on a drop, or when z leaves the KF's prediction by
  more than its gate without a commanded move to explain it.

## Radios

One dongle follows one station: a TV channel is 6 MHz and an RTL-SDR sees ~2 MHz. Today each host already has a second
dongle running contobs on ch33 (MadHat BBG2, NewHat BBG0), so **step 1 needs no new hardware**: one continuous station per
host. More continuous stations mean more dongles (the HAT plan already expects at least two per clock).

## Rollout

| step | what | gate to the next step |
|---|---|---|
| 1 | contobs emits its tie-resolved z every 30 s to a file and to bbgld as an **observe-only** arm (logged, KF weight 0) | 3 days on both hosts: z against EXTINT within the run5 TDEV; no unexplained cell changes |
| 2 | bbgld's radio manager owns the continuous radio (lease, radiolock, restart); contobs's standing loop retires | a bbgld restart and a dongle replug both recover with no operator |
| 3 | weight in the KF, and count as a resolving arm in the phase-move cross-check | a replayed 11-08 holdover: the arm confirms the move by its own integer |
| 4 | shadow-KF time transfer re-measured against the 10-16 campaign (window rms at 1/2/4 h) | report to Bob |

Each step needs Bob's go before it touches a host. Step 1 changes contobs and adds a bbgld arm in observe-only mode.

## Open questions

- **Tie interval and HF-epoch period.** 30 s observations from a 300 s epoch period carry the PHC forward on the field
  train between epochs; the run5 closure failure was PHC wander, not the carry [M]. Whether a shorter epoch period buys
  anything is a measurement for step 1.
- **Pilot flywheel.** Carrier-smoothed code needs no retune (option 2); with option 1 it restarts each epoch.
- **Which station per host.** ch33 now. The strongest stable station at each site is the choice; Survey's ledger decides.

## Confidence

The 11–12 ns TDEV, gap-free capture, drop detection and tie method are **measured** (contobs run5, both hosts). The arm
design, interval and write rates are **derived**. Nothing here has run as a bbgld arm yet.
