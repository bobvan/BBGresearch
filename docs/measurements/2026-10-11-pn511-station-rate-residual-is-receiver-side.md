# The PN511 station-rate residual is a receiver-side wander, not a per-site constant (2026-10-11)

**Caleb.** *Confidence: measured, from bbgnd's pn511 cache (`<site>-obs-rtcm.csv`), sessions 10-06 12:52Z → 10-11 16:16Z, all
before the lead's deploy 11f/11g.* Context: `2026-10-11-pn511-station-rates-and-unwrap-alias.md` (the lead) found the in-session
`station_rate_ppb` biased per site, about −12 ppb at NewHat and +15 ppb at MadHat, the same sign on every channel.

**Residual** here is `|station_rate_ppb| − true rate`, with true rates 92.85 / 78.94 / 22.87 ns/s for ch19 / ch24 / ch33 (MadHat's
learned z-rates, ±0.27, matching SigNetCorr). It is the negative of the lead's sign. Sessions need `detected = epoch_ok = 1`.
MadHat 10-10 18Z → 10-11 04Z is excluded, because the X20P's 1 µs state put the residual at +48 to +115 ppb.

## Results

- **Common to all channels at a site.** In every window, ch19, ch24 and ch33 agree within ~1 ppb. Three transmitters measured to
  share no reference cannot co-vary, so the term is on the receiving side, in whatever converts SDR samples to PHC time.
- **Not a constant.** Hourly medians wander with sd **11.7 ppb (NewHat)** and **11.9 ppb (MadHat)**, between −20 and +18 ppb,
  on a timescale of hours. The "±15 ppb per site" is a snapshot. Splitting at deploy 11c (12:23Z 10-11) appears to show it starting
  there: 00–12:23Z reads −4 to −6 at both sites, and 12:23–16:16Z reads +12 (NewHat) and −15 (MadHat). That split is confounded
  with the time of day, and the 2 h medians from 10-06 on show the same excursions long before 11c.
- **Time-of-day structure, clearest at MadHat.** Median by UTC hour, MadHat: +10 to +18 ppb at 03–07Z, −9 to −19 at 09–14Z.
  NewHat is weaker: −10 at 09–11Z, +8 at 18–19Z. Cross-site correlation of the hourly residuals is 0.13 at zero lag and 0.39–0.40
  with MadHat lagged 1–2 h. So the two sites share part of a driver (the diurnal cycle?), but this does not establish it.
- **Session ε dependence, single-fit era only** (00Z–12:23Z 10-11): the residual tracks the session's `eps_ppb` with slope 0.90–0.96
  at NewHat (corr 0.63–0.69) and 1.36–1.41 at MadHat (corr 0.93–0.96). A slope of ~1 is what noise in the placed ε predicts,
  because the rate is corrected at full weight with `fse = fs·(1 − eps)` (the lead). **MadHat's slope above 1 is unexplained.**
- **Tested and rejected: lag of the causal-mean ε** (11c). ε trends are −10 and +2 ppb/h, median(eps_b − eps) ≈ −1 ppb, and the
  residual does not correlate with eps_b − eps (−0.23, +0.01).

## What it means (derived)

The rate the PN511 field train shows in PHC time, after the comb's ε correction, is off by ~12 ppb rms on hour timescales, and
equally for every channel. So **the comb-derived ε and the scale actually seen by the PN511 path disagree by that much**, unless
the PHC itself is off GPS rate by that much for hours. It cannot be: a phase-locked PHC sustaining 12 ppb for an hour would be
43 µs off.

An ε error enters the placed phase as ε·dt. At dt of ~10 s, 12 ppb is ~120 ns, the same order as ch33's TDEV(240 s) of 96–125 ns
(`2026-10-11-fob0-fob1-common-view-deviations.md`). Conversely, with the transmitter rates known to ±0.27 ppb, the three channels'
residual is a per-session, PN511-derived **check on ε** at roughly 4 ppb per session (per-channel sd 6–8 ppb, three channels). That
is not yet validated against anything independent.

## Open

- Where the comb ε and the PN511 scale come apart: comb fit vs field timing, tune dependence, or temperature.
- MadHat's ε slope of 1.4.
- Survey's within-site ch24 step (+94.0 / +94.6 ppb from station_rate against 89.1–89.2 ns/s from the unwrapped phase slope). A
  per-site additive term cancels in a within-site step, so that one needs a scale term. This page does not explain it.
  **RESOLVED (Survey, via the lead, a670f3c): no scale term is needed.** The paired pilot differential (ch24 − ch19 and ch24 − ch33,
  same site and session, so ε cancels exactly) gives +89.1 ± 0.2 ppb at both sites, which equals the phase slope. The ~94–95 came
  from per-state medians taken in different hours, i.e. this page's hourly ε wander. That station_rate's ~94 step has the same
  cause is plausible but untested.
