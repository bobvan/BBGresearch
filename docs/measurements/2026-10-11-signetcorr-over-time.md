# SigNetCorr over time: what the first rate and phase plots show

**2026-10-11 · the lead · MEASURED (bbgnd replay) · live at http://gt:8788/signals**

## What was built

Bob asked for rate and phase plots over time for the SigNetCorr, beside the deviation plots.

- **The page.** bbgnd's `/signals` page draws each SigClock's published rate (±1 sd) and its phase about a straight line.
- **The history.** bbgnd re-solves the last 12 h every 240 s and kept only the latest estimate, so a history was added.
  `solve()` now appends one row per SigClock per solve to `~/.cache/bbgnd/signetcorr-hist.csv`.
- **The backfill.** `bbgnd.py --backfill-h 72` replayed the solve at each past slot from the cache: 1,080 solves in
  68 s. Rows are marked `replay`. They show what bbgnd WOULD have published from today's cache, which can hold sessions
  that arrived late. Live rows are what it published.

### How the phase is drawn

- **Unwrapping.** Phase is published mod 15,625 ns and moves ~20 µs between solves, so it is unwrapped with the rate.
- **Where it breaks.** The line breaks wherever the unwrap is ambiguous:
  - a gap of more than 30 min;
  - the rate changing by more than H/4 over the interval;
  - the phase landing more than H/4 off the prediction.
- **The selftest showed the residual check alone is blind.** It cannot see a 100 ppb rate switch, which mis-unwraps by
  a whole cell and still lands inside H/4. So the rate-change guard is required, not optional.
- **Detrending.** Each unbroken piece is detrended by its own line. One line shared across pieces drew ±100 µs ramps
  for ch24, whose rate changes between reference states.

Code: `src/bbg/bbgnd_sig.py` (selftest), `src/bbg/bbgnd.py` (`load_all`/`run_filter` split out of `solve()` for the replay).

## Findings (replay over 10-08 20:48Z → 10-11 12:40Z)

1. **The published rate jumped between aliases on 10-08/09.**
   - ch19 read −115, −104 and −85 ppb for stretches, against a steady −92.9.
   - ch33 read −1 and −36, against −22.8.
   - ch24 flipped between −87.5 and −55 ppb on 10-09 (40 jumps of ±31–34 ppb, counted on the live history). 32.6 = H/480 s, a half-alias, so
     these are filter alias jumps, not ch24's two-state reference.
   - From 10-09 ~07Z the three rates are steady: ch19 −92.8 ± 0.2, ch33 −22.8 ± 0.1, ch24 −87.5 then −79.0 from
     10-10 ~05Z.
   - **A clock steered by SigNetCorr in those hours would have been steered by an aliased rate.** Nothing on the main
     page showed it; the time plot does.
2. **A 20-minute sawtooth in the published phase, ~+110 to +170 ns,** at every :00, :20 and :40 solve, relaxing over
   the next three. Those are the slots where MadHat's sessions start ~15 s late (behind watermark-proof).
   - During MadHat's free-run (10-10 16:44Z → 10-11 03:52Z), only NewHat fed the filter, and the solve-to-solve
     residual drops to ±20 ns.
   - So **bbgnd's transmitter filter does not account for the sessions' start-time difference.** The common-view
     analysis does (`bbgnd_dev`, `tools/cvdev.py`: drift × start-time difference with the unaliased rate). The filter
     uses the slot only.
   - **FIXED 2026-10-11 12:59:59Z (Bob's go-ahead; commit 582de59).** The filter now models each arrival at its
     observation time: y = θ(slot start) + ω·dt + b, with dt = session start − slot·240 + sU/fs.
   - Replay with the new model:
     - :00/:20/:40 step, post-reset: ch19 +159 → −1 ns, ch24 +125 → −2 ns.
     - Solve-to-solve sd, post-reset: ~26 → ~17 ns.
     - ch19 over 10-09 08Z → 10-10 16Z: 373 → 39 ns, and its 2 phase breaks are gone.
   - Selftest: a site 15 s late every 5th slot gives a −361 ns sawtooth with dt ignored and +2 ns with it.
   - **The published θ shifted** by ch19 −308, ch24 −454, ch33 −207 ns (measured on the same slots). That is
     ω × (NewHat's start offset + the segment's time into the session); predicted −357 / −490 / −196 ns. θ is now the
     phase at the slot start, which is what `bbgad_signet` already assumed when it evaluated θ at the observation time.
     MadHat's signet bias (a median of 30 sessions) relearns over ~1 h.
   - The pre-fix history is archived on gt as `signetcorr-hist-oldmodel-to-1259Z.csv`, and the page history was
     re-backfilled with the new model.
3. **ch19's phase wanders ~±3 µs over a day about its mean rate.** That is ~4e-11 in frequency: a free-running station
   oscillator, consistent with the OCXO-class stability seen before (`ch26-overnight-holdover`). ch24 and ch33 wander
   less over the same days (piece rms 371–381 ns, and ch24's pieces are short).

## Caveats

- **Replayed rows use today's cache and today's code,** including the smoothed-ε placement from 12:24Z. They are a
  reconstruction, not a record of what was sent. Live rows accumulate from 12:3x Z on.
- **The phase is relative to the reference clock's (NewHat's) receive path.** The per-piece detrend removes its level,
  not any slow change in it. A wander common to all three SigClocks would be the reference site, not the stations.
