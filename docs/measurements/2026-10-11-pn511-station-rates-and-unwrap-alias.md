# PN511 station rates, the unwrap alias, and the arm re-acquires

**2026-10-11 · the lead · MEASURED (replay of the logged sessions) + DEPLOYED (deploy/2026-10-11f NewHat 16:32Z,
deploy/2026-10-11g MadHat 16:34Z)**

## The symptom

bbgld's per-site PN511 arms (`pn511:ch19/24/33`) were refused by the innovation gate and re-acquired about every 2 h at
both sites, with innovations of −85 to −170 µs (MadHat and NewHat journals, 10-11). The queued diagnosis was that a
bias-only arm cannot follow a station's rate. That was right, and there was a second cause underneath it.

## The station rates (MEASURED)

Conditions: the `pn511-obs-v3.csv` logs of both FoB sites, 10-06 12:52Z → 10-11 16:20Z, ATSC field-sync phase `y`
(known mod 15,625 ns, the comb half-cell), PHC GNSS-disciplined. Rates in y sign, ns/s (= ppb):

| channel | true y-rate | how it was settled |
|---|---|---|
| ch19 | **+92.8** | both sites; agrees with bbgnd's SigNetCorr −92.88 ± 0.11 ppb (opposite sign convention) |
| ch24 | **+79.0** (and **−10.1** for a stretch on 10-08/09) | both sites; SigNetCorr −78.94 ± 0.12 |
| ch33 | **+22.8** (and **+1.1** before 10-08 13–14Z) | both sites; SigNetCorr −22.82 ± 0.12 |

- They are steady: per-2 h-block rates repeat to ~0.1 ns/s on the locked spans.
- ch24 really switches rate (by ~89 ns/s on 10-08). Both sites saw it at the same time, so it is the transmitter.
- **Sign convention:** this table is in **y sign** (field arrival phase, + = arriving later). The station-rate, z and
  SigNetCorr convention is the NEGATIVE: there ch24's states are **−79.0 and +10.1 ppb**. The fast state is +10.1 in that
  sign, the same state Survey's RF24 page gives as +10.7 (MadHat) / +14.4 (NewHat) from `station_rate_ppb`. Here it
  comes from the phase slope, which carries no per-site bias, so it reads the same at both sites.
- **The step between the two states, measured at the same time (MEASURED, hourly phase-slope rates):**
  - NewHat: +79.0 at 10-08 04Z, −10.1/−10.2 every hour from 10-08 10Z to 10-09 16Z, then +79.0 from 19Z.
  - MadHat: −10.1 every hour from 10-08 23Z to 10-09 16Z.
  - The step is **+89.1 to +89.2 ns/s**, from hour-adjacent blocks with the transition hours excluded. A 4 h fit either
    side of 10-09 18:52Z gives +88.5.
- **RESOLVED the same day (Survey, MEASURED):** the gap was in the other estimators, not here. A session-paired pilot
  differential (ch24 − ch19 and ch24 − ch33, same site and session, so ε cancels exactly) gives a step of **+89.1 ±
  ~0.2 ppb** at both sites. So ch24's carrier and field clock step together to ~0.1 ppb. Her earlier ~94/95 inherited
  hour-to-hour ε wander (±15 ppb in raw ep0, common to all channels at a site), because the two states sit in different
  hours. `station_rate_ppb` is ε-scaled per session and plausibly carries the same error (not yet tested).
- **ch33 has a second state too:** +1.1 ns/s in y every hour on 10-08 until 13Z, then +22.7 from 14Z, at both sites. That
  is a −21.6 ppb step in carrier sign, matching the −21.7 ppb step in Survey's ch19 − ch33 pilot differential at the same
  hour. So ch33's carrier and field clock also step together. ch24's switch (08–09Z) and ch33's (13–14Z) are different
  events.
- **The superseded reading of the gap** (kept as the record): Survey's within-site steps from `station_rate_ppb` are +94.0 (NewHat) and +94.6 (MadHat), and the
  pilot step is +93/+95 ppb.
  - *Amended the same day:* an earlier line here put the ~5 ppb gap down to `station_rate_ppb`'s per-site bias. Wrong:
    an additive bias cancels in a within-site step (Survey).
  - Both estimators read the same field (symbol) clock, so the gap needs a scale-type or state-dependent term in one of
    them. Caleb has `station_rate_ppb`'s ε dependence open (MadHat's bias tracks ε with slope 1.36–1.41).

## The alias (MEASURED)

- **The unwrap took the nearest branch to the previous session.** One 240 s session moves the station 22.3 / 19.0 / 5.5 µs,
  against a half-cell of 7.8 µs. So ch19 and ch24 landed on an ALIAS one cell per 240 s from the truth: **+27.7 and
  +13.9 ns/s**. The alias spacing is HALF/240 s = 65.1 ns/s.
- **The alias is self-consistent while sessions are exactly 240 s apart.** That is why NewHat's series looked clean
  (2 h-block residual sd ~70 ns) on the wrong rate.
- **It fails off the grid.** Every MadHat session that starts 15 s early or late carries a ~1 µs error (15 s × 65.1 ns/s).
  A late or missed session takes a wrong branch: **282 of 1,488 MadHat ch19 steps**. MadHat ch19's 2 h residual sd was
  ~4 µs.
- This is the CLAUDE.md row *fit a RATE from a WRAPPED observable* again: the 10-09 ch19 retraction was the same alias.

### The independent rate

The in-session `station_rate_ppb` (the field walk within one 2 s segment) is independent of the unwrap. It is biased per
site: NewHat reads ~12 ppb and MadHat ~15 ppb away from the true rate, with the same sign on all three channels at each
site. That is far inside half the alias spacing (32.5 ns/s), so it picks the alias, but it is too biased to use as the
rate itself. **Why it is biased is open.**

## The fix (DEPLOYED)

- **pn511 unwrap** (`bbgad_pn511.unwrap_next`, `unwrap_rate`): pick the branch nearest `prev + rate·dt`.
  - The rate is the series' own median step rate over the last 15 steps.
  - That rate is gated against the smoothed station rate; it is used only while within 30 ns/s of it, else the station
    rate is used.
  - Steps longer than 900 s, or across a bbgld PHC regime change, do not teach the rate.
- **bbgkf rate state**: an arm declaring `rate` carries r, with tx(t+T) = tx + r·T and r a slow random walk.
  - RATE_Q is 1e-5 (ns/s)²/s, about 0.2 ns/s of growth per hour. That is generous against the ~0.1 ns/s block-to-block
    repeat, because an overconfident rate is the dangerous direction.
  - Rate is observable only while EXTINT pins the phase, the same warm-arm rule as the bias.
- **bbgld re-acquire on a line**: for a rate arm, ten refusals that agree on a LINE move the bias and the rate. A rate
  switch ramps the innovations, and a median test would lock the arm out for good.
- **Upgrade**: an existing bias-only arm declared again with `rate` is upgraded in place. Its bias value is kept, but
  widened to 2 ms, because a bias-only arm on a drifting station carries no usable bias. NewHat on 11f showed the need:
  its first rate-arm sessions sat −152 and −99 µs from the stale bias and were refused.

## Replay through the real KF and gate (MEASURED)

Method: each site's logged sessions, re-unwrapped, then the three channels fed to `BBGKalman` and bbgld's own `_gate_log`,
with EXTINT pinning phase at 0, σ 150 ns, `tx_q` 1 ns²/s.

| span | site | old: accepted / refused / re-acquired | new: accepted / refused / re-acquired |
|---|---|---|---|
| 10-08 20:48Z → 10-10 16:15Z (the common-view span) | NewHat | 16 / 1,926 / 71 | 1,922 / 20 / 2 |
| | MadHat | 19 / 1,506 / 55 | 1,484 / 41 / 4 |
| 10-11 04:00Z → 12:15Z (post-reset) | NewHat | 10 / 358 / 11 | 368 / 0 / 0 |
| | MadHat | 12 / 331 / 9 | 343 / 0 / 0 |

- The few new refusals on the common-view span are ch24's real rate switch, and the line re-acquire handled them.
- The learned z-rates agree between sites to 0.05 ns/s: −92.8 / −79.0 / −22.8.
- The replay's "old" column is harsher than the live journal, because the replay's σ and gate differ from the live
  arms'. The live pattern was a re-acquire about every 2 h, not every few sessions. Read the old column as the shape of
  the failure, not its live rate.

## Live, after deploy (MEASURED)

- **MadHat (11g, upgraded 16:34:55Z):** no pn511 refusals. At ~16:55Z the learned z-rates were −92.89 / −78.94 /
  −22.87 ns/s, each ±0.27, matching SigNetCorr.
- **NewHat (11f, upgraded 16:32:39Z), and why 11g exists:**
  - 11f upgraded the arm without widening its stale bias, which stayed tight while the new rate was wide (±150 ns/s).
  - ch24 was fine (−79.09 ± 0.24).
  - On ch19 and ch33 the first session was refused (−152 / −99 µs). The second fell just inside a gate widened by the
    rate's own uncertainty over 240 s, and the KF put the whole bias error into the RATE: −427 and −436 ns/s.
  - Those arms were refused, and the LINE re-acquire corrected them, the first live firing of that path:
    - ch33 at 17:16:24Z, ten refusals on a line with spread 62 ns, slope +413.5 ns/s, rate set to −22.94 ns/s;
    - ch19 at 17:20:24Z, spread 77 ns, slope +334.1, rate −92.94.
  - Both were accepted afterwards: innovations −13 and +74 ns at ~17:30Z. ch24 stayed accepted throughout at −78.95 ±
    0.12.
  - ch19's rate sd still read 24 ns/s after the re-acquire, because `reacquire` keeps the LARGER of the old and new
    variance. That errs wide and shrinks with observations.
  - 11g widens the bias on upgrade, so the bias absorbs that error and the rate does not.
  - **Lesson:** never pair a tight stale state with a wide new one that the same observation can move; widen together.

## What this changes

- **For holdover:** the per-site PN511 arms can now carry phase through a GNSS outage on a learned transmitter rate. A
  bias-only arm could not, because its bias was always on its way to the next refusal.
- **What it does not change:** a residual rate error δ still costs δ·t in holdover, and the transmitter-rate
  uncertainty is still degenerate with the clock frequency once EXTINT is gone. That is why the network SigNetCorr exists.
- **bbgnd and the SigNetCorr are untouched.** They read `y_ns`, not the arm's `z_ns`, and the network filter already
  unwrapped with its own ω, which is why it published the right rates all along.

Open:
- the `station_rate_ppb` per-site bias;
- the seed-sensitivity of pn511's fold selftest. Its noise draw is shared with later tests; the new test uses its own
  generator for that reason.
