# SigNetCorr recovers a free-running clock: MadHat's CALIBRATE window as a real outage

**Confidence:** measured, offline, on live data. The sign convention is pinned by this data. The −985 ns constant is
unexplained.

## Conditions

- **MadHat (FoB0) free-ran from 12:00Z on 2026-10-06** in its scheduled CALIBRATE window: no steering, frequency held at
  the noon value (27,538.97 ppb applied), EXTINT measured and logged but not applied. By 15:54Z its PHC was
  **+1.65 ms** off, drifting at 50–330 ppb (table below). So its comb, PPS and every PN511 arrival it measured carried
  a clock error that is known exactly from its own logged EXTINT. That makes it a real outage with truth available.
- **NewHat (FoB1)** stayed GNSS-disciplined (bbgld, STEADY) and supplied the SigNetCorr.
- **Code:** `bbgnd_txfilter` with smoothed-ε input. NewHat is the reference. MadHat's path constants `b` are calibrated
  from its GNSS-good observations, 2026-10-06 01:24–11:31Z (NANO1 on the indoor TV feed). From 12:00Z MadHat is
  withheld. Its clock error is estimated each session from its own three PN511 arrivals and the predicted SigClocks
  (ch19, ch24, ch33). NANO1 was off MadHat 11:31–12:47Z, so the test runs 12:50–15:56Z.
- **Truth:** MadHat's logged EXTINT phase at each session. PN511 resolves the clock only modulo the 15.625 µs comb cell,
  so the comparison is modulo the cell.

## Result (47 sessions; truth spanning +0.41 to +1.67 ms)

| sign | estimate − truth, mod 15.625 µs |
|---|---|
| estimate = −EXTINT phase | **constant −985 ns, robust sd 333 ns**, 5 of 47 sessions beyond 1 µs |
| estimate = +EXTINT phase | robust sd 4.8 µs, 36 of 47 beyond 1 µs, i.e. noise |

- **The mechanism works in a real outage.** A clock whose PHC wandered 1.25 ms over 3 hours had its error recovered,
  modulo the cell, to **~330 ns per 4-minute session** from its own PN511 observations plus NewHat's SigNetCorr.
- **Sign convention, pinned:** the SigNetCorr-derived clock error is **minus** bbgld's EXTINT phase.
- **The −985 ns constant is unexplained.** The likeliest candidate is that **NANO1 was unplugged and replugged**
  (11:31 and 12:47Z) between the calibration span and the test, which may have shifted its fixed receiver and retune
  delays. A b calibrated after the replug, which needs a GNSS-good span, would test it.
- **Not tested:** whole cells. MadHat's free-run moved its clock 24–80 µs per 4-minute slot, more than a cell, so PN511
  alone cannot follow its clock across slots. That needs the clock's own frequency holdover, the local estimate, to
  carry the integer. Here each session stands alone.

## MadHat's free-run drift (for CALIBRATE's own purpose)

| UTC | rate |
|---|---|
| 13:49–14:10 | ~50 ppb |
| 14:10–14:20 | ~90 ppb |
| **14:20–14:40** | **~280–330 ppb** |
| 14:40–15:44 | ~150 falling to ~90 ppb |

The six-fold rise for 20 minutes coincided with bench work: the X310 runs and the TimeHat cable. It looks thermal, but
**MadHat logs no temperature**, so that is unmeasured. The prototype spec's crystal temperature sensor is the
instrument this needs.
