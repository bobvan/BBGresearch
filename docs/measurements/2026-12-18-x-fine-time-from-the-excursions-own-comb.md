# Fine time inside an excursion comes from that excursion's own comb; the bridge carries only the cell integer

*Caleb, 2026-12-18 evening. Confidence: [M] measured, [D] derived, [A] assumed. One receiver (the Airspy Mini on TimeHat,
6 MS/s), one clean capture and three refusal records from the first production afternoon; the design change is Bob's go of
16:52Z. No position, no absolute PHC time: every figure is a difference in nanoseconds, a sample count or a dB.*

## Why it matters

A mark's time inside an excursion (an X segment, the station's tune) was carried from the anchors (the Q segments, 30.048 MHz,
where the comb and the PPS are proven). Two ways to carry it were in the code on 12-18: the Hermite bridge between the two
bracketing anchors (used to CHECK the comb at X), and a straight count from the NEAREST anchor's PPS edge at that anchor's
harmonic-fit rate (what `t_of`, and so every mark, actually used). Neither follows the receiver's clock across a 13 s
excursion. The watermark is present at the excursion tune (that is the point of injecting it), so the excursion's own comb
edges can supply fine time directly; the bridge is then needed only to say WHICH cell, a question with a 7.8 µs margin.

## What was found first (the afternoon's refusals)

1. TimeHat's arms refused 15:25Z and 15:35Z on test 4 closure (62.1 and 75.8 ns against 50) with every other test passing,
   then passed 16:25Z and 16:30Z (26 ns) and refused 16:35Z (−55.6 ns). Same plan every time: Q 5 s / X-fm 105.5 MHz 13 s /
   Q 5 s / X-rf12 207 MHz 5 s / Q 5 s.
2. Test 4 as written ran ONCE for three anchors, extrapolating Q2's fitted end phase and end RATE linearly across the 5 s
   X-rf12 gap to Q3's start; the 14 s X-fm gap was never tested, and the Hermite that the check was named for was never the
   predictor.
3. `t_of` did not use the bridge at all [M, from the code]: it took the nearest anchor's PPS-second edge and counted straight
   from it at that anchor's harmonic-fit rate, a rate read from the first 2^21 samples (0.35 s) of the anchor.

## Conditions

| | |
|---|---|
| receiver | Airspy Mini, `airspy-2E9C7DD7`, firmware v1.0.0-rc10, libairspy 1.0.11 direct (ctypes), INT16 IQ, 6 MS/s |
| host | TimeHat (Pi 5, i226 PHC `54494d45006b`, adj 0, free-running: PHC time is NOT UTC), bbgld as a service from 14:35Z, REMOTE mode |
| plan | item `coldstart`: Q 30.048 MHz 5 s (gains 11/8/5) / X-fm 105.5 MHz 13 s (11/8/5) / Q 5 s / X-rf12 207 MHz 5 s (14/8/5) / Q 5 s |
| watermark | SDP3 comb 32 kHz PEROUT, SDP0 PPS; proven at every anchor (64k over rivals) and, on 16:20Z, at both excursion tunes |
| captures | 16:20Z (id in the sidecar; copied by hand from the RAM spool, no drops, transport steps 178 / 335 / 34 / 178): the clean one. Refusal records 15:25Z, 15:35Z, 16:35Z (the last with the full `wms` record; raws expired) |
| analysis | `src/bbg/wms.py` on branch `feature/wms-x-fine-time` (version `2026-12-18-x-fine-time`), run on gt; look scripts in the archive |

## 1. The marks' error on 12-18, measured [M]

Old straight count MINUS the excursion's own comb fine time, 13 points across each excursion of the clean 16:20Z capture:

| excursion | across the excursion (ns) |
|---|---|
| X-fm 105.5 MHz, 12.7 s | −311, −374, −440, −509, −579 **\|** +104, +77, +51, +29, +10, −4, −12, −12 |
| X-rf12 207 MHz, 4.7 s | −3, −1, +2, −1, −2, −4, −5, −6, −7, −8, −9, −10, −11 |

The first half of X-fm is timed from Q0 and runs to −579 ns; at the midpoint the nearest anchor becomes Q2 and the carried
time jumps by about 680 ns; the second half decays to −12 ns. Q0 is the cause: its fitted rate ramps −56 ppb inside the
anchor (−3479 → −3535 ppb start to end; the same ramp on 16:00Z and 16:35Z), and the harmonic-fit rate used for the count
came from its first 0.35 s. Q2 and Q3 are steady (within 5 to 27 ppb), so the 207 marks were within about 10 ns.
**So the marks emitted at 16:25Z and 16:30Z on 105.5 MHz carry up to about 0.6 µs with a 0.7 µs discontinuity
mid-excursion; those on 207 MHz about 10 ns.** They are provisional in the record.

## 2. The bridge's error, measured by the comb at X [M]

Comb fine time minus the Hermite bridge, per 20 ms block, 16:20Z (and the 16:35Z record in brackets):

| excursion | blocks | coherence | median | sd | shape |
|---|---|---|---|---|---|
| X-fm 105.5 | 637 | 0.995 | +10.4 ns (−5.6) | 17.5 ns (12.2) | bowed: +9, +19, +27, +25, +20, +14, −3, −19, −19, −16 by tenths; 8.4 ns rms after a quadratic |
| X-rf12 207 | 237 | 0.989 | −13.8 ns (−25.9) | 3.4 ns (4.1) | flat, slope −0.7 ns/s |

Closure three ways on 16:20Z (16:35Z): gap 1, 14.1 s, X-fm, never tested as written: one-sided from Q0's end rate +338.5
(+352.9), from Q2's start rate −241.3 (+32.5), trapezoid +48.6 (+192.7) ns. Gap 2, 6.1 s, X-rf12: +26.5 (−55.6) / −0.3
(−25.2) / +13.1 (−40.4) ns. No rule from the anchors' end rates predicts the gap to better than tens of ns; the rate does
not move linearly between anchors. The per-tune constant at 207 moved from −13.8 to −25.9 ns between the two captures
(same gains, 15 min apart) and is not this morning's band delay (−3.9 ± 1.0 ns at other gains,
`2026-12-18-timehat-mini-band-delay-and-i226-tick.md`); whether the bridge or the receiver moved is open on two captures.

## 3. The change (Bob's go, 16:52Z; Survey's four conditions)

- **Fine time inside an X from the X's own comb edges.** For the strongest coherent family at the excursion tune, the per-block
  fine time minus the bridge is fitted by a robust low-order polynomial in time (degree 3 from 150 blocks, 2 from 60, else 1;
  4-MAD clipping). `t_of` evaluates T(n) = T(anchor edge) + (t − t_edge) − (Φ(t) − Φ(t_edge)), t the sample count in nominal
  seconds and Φ the unwrapped comb fine time: inside a Q from its fit, inside an X the bridge plus the fitted comb-minus-bridge.
  The bridge supplies the cell integer; the comb at X supplies the time within it.
- **Gated** (Survey): the family's coherence ≥ 0.9; the comb PROVEN at the excursion tune by the hive's detector
  (`require_signals.comb_grid_db`: carriers notched, MEDIAN over the fold rows, 64k over every rival by 3 dB, floor 4 dB at an
  X where the comb is weaker by design: 16.5 dB at 105.5 and 10.8 dB at 207 on 16:20Z, rivals under 3.6); agreement with the
  bridge to a quarter cell (3.9 µs); the in-X fit rms under 50 ns. Any gate failing → the fine time rides the bridge and the
  record says why.
- **Recorded, both ways, for the first weeks**: `fine_time.source` per excursion, one of `comb_at_X`, `bridge`, `count` (no anchor
  on one side), and `anchor` for a sample inside a Q; `wms.fine_time_source(rec, n)` for the arms' mark records;
  `wms.t_of_count(rec, n)` keeps the legacy model callable; the per-block comb-minus-bridge series stays in the record.
- **Test 4 on every gap**, trapezoid prediction (both end rates), both one-sided values recorded with the rate change; the
  tolerance is the quarter-cell integer check where every excursion in the gap has its own comb fine time, and 50 ns where a
  mark in the gap rides the bridge.
- **Band delay.** With the excursion's own comb as fine time, the excursion band's delay is common to comb and signal and
  cancels: `band_delay` = 0.0, source `comb_at_X` (the arms' contract already said so). On the bridge the carried calibration
  applies where one exists **at the segment's gains** (the lead's review: the morning's −3.9 ns was measured at 11/8/5, today's
  207 MHz excursions run at 14/8/5 and read −14 and −26 against the bridge, so a cal is a value at a configuration and is keyed
  by it), else the 50 ns `assumed0` bound with the non-applying cal named. The per-tune constant is recorded as `band_delay_measured`
  (comb minus bridge, with the segment's lna/mixer/vga and the note that it includes the bridge's error), a record, not a
  calibration.
- **A broken anchor is refused by name** (`fix/wms-anchor-gate`, same day): a Q whose fit rms exceeds 50 ns (the 16:00Z
  card-kept capture had a 1.44 M-sample reported drop inside Q3: fit rms 507 ns, rate 1,074 ppb off, and everything downstream
  failed without naming it).

### 3a. Which family: the sideband families carry the same edge time as the line [M]

Survey's review question: at an excursion tune the received comb energy is split between each line and its PM sidebands at
multiples of f_m, and a sideband family is as coherent with the bridge as the line (same clock) and on the same grid, so the
pick by coherence could take a sideband whose fine time differs from the edge by a fraction of the sawtooth. ⚠ **On TimeHat
the card is an i226: edges on a 3.2 ns grid, f_m = 12 kHz at adj 0, M at 207 MHz about 0.67** (re-derive M from the host's
grid; the i210 figures, 8 ns and 8 kHz, gave 1.7 and were the first number both of us reached for, the slip CLAUDE.md's
i226 row exists to stop). Measured from the records, every family with coherence ≥ 0.9 at each tune:

| capture | tune | families (offset Hz · coherence · D ns · sd ns) | spread in D |
|---|---|---|---|
| 16:20Z | 105.5 | +4,363 · 0.995 · +10.4 · 17.5; −7,637 · 0.986 · +10.9 · 18.4; +16,362 · 0.939 · +7.4 · 20.2 | 3.5 ns |
| 16:20Z | 207 | −3,279 · 0.989 · −13.8 · 3.4; +8,721 · 0.965 · −13.5 · 6.2 (−15,279 at 0.9 reads −14.0) | 0.3 ns |
| 16:35Z | 105.5 | +4,362 · 1.0 · −5.6 · 12.2; −7,638 · 1.0 · −6.4 · 13.5; +16,362 · 0.9 · −6.2 · 16.5 | 0.8 ns |
| 16:35Z | 207 | −3,278 · 1.0 · −25.9 · 4.1; +8,722 · 1.0 · −26.2 · 6.9; −15,278 · 0.9 · −26.6 · 13.5 | 0.7 ns |

The coherent families sit 12,000 Hz apart (f_m on this card) and agree in D within their own scatter, so on this receiver the
pick cannot move the time. One more family at 105.5 (+8,775 Hz, coherence 1.0, D +7,571 / −2,464 ns, sd 460 to 500) is the
square wave's OTHER edge, half a cell away: a real second edge, not a disagreement about this one; its sd excludes it from the
candidates, and the quarter-cell check against the bridge is what keeps the wrong edge out in general. The code now picks
deterministically (highest coherence; a tie within 0.02 to the smallest offset: the 105.5 pick on 16:20Z was by that rule),
records the usable candidates and their spread, and refuses the family (source `bridge`, "family ambiguous") when usable
families disagree by more than 50 ns. The selftest cannot exercise this: its excursion comb has no tick, so one family.

## 4. Results [M]

- **Clean 16:20Z**: PASS; both excursions `comb_at_X` (fit rms 4.2 ns at 105.5 over 637 blocks, cubic, peak-to-peak 47 ns of
  bridge correction; 3.2 ns at 207 over 237 blocks); test 4 both gaps (+48.6, +13.1 ns, integer tolerance); the old count's
  error in §1 is the difference between the two models on this capture.
- **Selftest** (constructed, as the lead asked): a 40 ns half-sine clock wander inside a 3 s excursion, zero at both ends so
  no anchor sees it: the comb at X carries `t_of` to within 4 ns of truth where the straight count is off by 56 ns at
  mid-excursion; the mirror, no comb at X (amplitude 0): PASS, source `bridge`, why recorded, the carried 207 MHz calibration
  applied as the band delay, `t_of` within 8 ns on the sim's smooth clock; a drop inside an anchor refuses by name. **And a gate
  the selftest forced:** a 6-sample (1 µs) slip inside an excursion left the 4-MAD-clipped fit reading 8 ns on its surviving
  blocks while the residual over ALL blocks was 264 ns (the clipped points carried the step), so that excursion would have taken
  its own comb and the gap's closure would have run at the quarter-cell tolerance. The fit now reports the all-block residual
  and the clipped count; over 50 ns with anything clipped, or more than 5 % clipped, the excursion rides the bridge, the
  tolerance drops to 50 ns and the closure catches the slip. Full run OK, 14m03 (commit 757e505).

## 4a. The cost, and the pre-pass [M]

Profiled on gt (cProfile, the 16:20Z capture, 208 M samples): 120 s of solve, of which 76 s was the excursion family
search, which ran the full per-block fine series for all six candidate families on each excursion and kept the best; the
three anchors 16 s, the five comb proofs 27 s (the median over eight rival grids), the folded families 14 s. On MadHat's
Pi 5 at 10 MS/s (330 M samples, one core, no threaded FFT) a solve took about 15 min, each arm solving the same capture,
against a 300 s cadence: the arms fell behind and raws expired (cadence 900 s as the interim).

The pre-pass: each candidate family is scored on the excursion's FIRST and LAST second (coherence, D, sd, and the drift of D
between the two); only the picked family gets the full series. Regression on the 16:20Z record: the fine time identical to the
printed digits at both tunes, the same family by the same rule; solve CPU 11m05 → 4m12 (2.6×), wall on gt 2m51 → 1m18.
**The last second is load-bearing.** The pre-pass's first version scored the first second only, and on the real capture the
+8,774 Hz family at 105.5 MHz read sd 36 ns over that second (464 ns over the excursion: its time against our comb slides
by about 1.5 µs), so it became a usable candidate, the ambiguity gate fired, and the real excursion went to the bridge. Scored
over first and last second it reads sd 741 ns with a drift of 1,483 ns and is excluded as the full series excluded it. The
selftest now carries that family: an edge train at the comb's level sliding 1.5 µs across a 3 s excursion, coherence 1.0,
sd 145 ns over its first second (admitted by a one-second score), sd 437 ns and drift 875 ns over the two (excluded), the
comb picked and `t_of` within 3 ns.

## 5. What this does NOT show

- The family question on an i210 host (MadHat: 8 ns grid, f_m moving with adj): the records keep every family, so the R2's first clean capture answers it.
- ~~Whether the −13.8 / −25.9 ns constant at 207 is the receiver or the bridge: one more clean capture with both fine times
  recorded decides it (the branch records both).~~ **CLOSED 2026-12-19 01:30Z, from TimeHat's own records:** over the 61
  PASS captures of 2026-12-18 16:35Z to 12-19 01:10Z (every X-rf12 timed from its own comb), comb minus bridge at 207 MHz is
  **−10.3 ns mean, sd 5.0, range −23.8 to +1.3**. The two values above sit inside that scatter, which is the bridge's error
  over the 6.1 s carry (the Mini's rate ramp), not a moving constant; one capture cannot read the constant to better than
  about ±5 ns, sixty read it to ±0.6. Two whip changes on TimeHat are in the same series and both moved the COMB, because the
  whip is the comb's load at the tee: Bob's antenna move at 20:41Z raised the 207 family from 25.9 to 32.9 dB and halved the
  in-X fit rms (3.6 → 1.8 ns); the cut to 34 cm at 01:02Z lowered it 32.9 → 30.0 dB (Survey measured −3.65 dB in absolute
  power). Across both, comb minus bridge did not move beyond the scatter (−10.8 ± 6.2 before the first, −10.1 ± 4.8 between,
  −10.8 ± 1.6 on the two captures after the second), so the band-delay calibration keyed on gains (mini207-1218, −3.9 ns)
  survives a load change of this size; the mean of −10 ns against the cal's −3.9 is the bridge's own bias on this plan (the
  anchors' rate ramp enters the Hermite one way), to be read again on the 10 s X-rf12 segment in force since 01:14Z.
- The same for the Mini's −50 ppb ramp inside Q0 on every capture: a stream-start transient by its shape; its origin
  (tuner dissipation after the stream opens, the Airspy's clock) was not tested. A longer first anchor, or a discarded first
  segment, would be the experiment.
- Anything on the R2 (MadHat): its producer was off for the afternoon after the memory failures.
- How the new fine time behaves at an excursion tune where the comb is NOT proven: it falls back, by design; which tunes
  those are at FoB0 is for the arms' records to show.

## Lessons

- **A score over a sub-span is a different statistic from the same score over the span.** The one-second pre-pass admitted a
  family the full-excursion score excluded, because what excluded it was its DRIFT, invisible inside one second. When a
  statistic is moved to a shorter span for speed, ask which of its exclusions depended on the length.
- **A check named for the method it does not use.** Test 4 was "Q-X-Q closure against the Hermite prediction" and extrapolated
  one anchor linearly; `t_of` was documented as "fine time from the comb" and counted straight from one edge. Both were right
  for the 0.8 to 2 s excursions they were written against and wrong by hundreds of ns at 13 s. Read what the function
  computes, not its docstring, when the excursion length changes.
- **The reference is in the signal; use it there.** The watermark exists so that a mark and its time reference pass through
  the same receiver chain; carrying time across an excursion from the anchors threw that away for the whole excursion and
  then needed a band-delay calibration to put part of it back.
- **The production path is the test the bench cannot run** (`2026-12-18-airspy-set-freq-loses-8192-samples.md`): the fourth
  defect of the day found by the first afternoon under bbgld.

## Archive

`/exp/caleb/timehat-keep-20261218T1620/` on gt: the clean raw (832,569,344 bytes, sha256 1b5ae1e1…), sidecar, and the
branch's record (`*.xfine.json`); `/exp/caleb/timehat-refusals-20261218/`: the 16:35Z record. Look scripts `closure_look.py`
and `xfine_look.py` beside them (to be committed under `tools/` with the branch). The morning's band delay:
`2026-12-18-timehat-mini-band-delay-and-i226-tick.md`.
