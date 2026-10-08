# SigNetCorr recovers a free-running clock: MadHat's CALIBRATE window as a real outage

> **AMENDED 2026-10-06 ~18:10Z, same day: the first analysis took truth at the SLOT START.** Each channel's observation
> is 2.4–7.1 s later, and MadHat free-ran at 50–260 ns/s, so that mismatch alone was 0.1–1.8 µs, growing with drift rate
> and channel time. Redone with truth and SigClock phase both at each observation's own time, over 172 observations to
> 18:5xZ: **median −668 ns, robust sd 344 ns**. The "−985 ns constant" was partly this artifact. A "common-mode drift" of
> −1 to −1.5 µs over 16–18Z, found while investigating Caleb's per-channel question, was mostly this artifact too. Per
> hour per channel, ch19 sits at −588 to −743 ns until 16Z, then −1.08 µs. ch24 wanders −478 to −908 ns, and ch33 +64 to
> −742 ns. The channel order is not stable between hours, which fits multipath at FoB0's indoor antenna (Caleb's reading).
> NewHat's PHC held +1 ns mean, 13 ns rms through 16–18Z, so FoB1's clock is not the source of what remains. The table
> below is kept as first written.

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
- **The −985 ns constant is unexplained.** ~~The likeliest candidate is the NANO1 replug.~~ Ruled out, along with an
  extra retune (below).
- **Two explanations for the −985 ns ruled out (same afternoon).**
  - **Not an extra retune.** Caleb's suggestion: each retune slips exactly 2 samples, 976.6 ns, close to −985. But
    MadHat's rows before 12:00Z (152 sessions) and after 12:50Z (78) have identical retune counts before each segment
    (ch19 1, ch24 2, ch33 3) and identical segment offsets. The epoch closure over 4 retunes is −3955 ns overnight
    against −3936 ns today, where an extra slip would move it ~977 ns.
  - **Not the replug.** The same closure agreement shows NANO1's timeline unchanged across it. Caleb's 15 fresh opens on
    BBG1 also showed no open-to-open shift.
  - **Remaining candidates:** smoothed-ε lag while the free-running comb rate changes, and drift in `b` across the
    training span.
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

## Two steered samples inside the CALIBRATE window (found 18:50Z, fixed `deploy/2026-10-06n`)

A bbgld restart inside the window went STARTING → ACQUIRING → CALIBRATING. Its one ACQUIRING sample was steered at the
re-acquire slew, +2000 ppb for ~1 s, which steps the phase by ~2 µs. It happened twice today: **12:49:46Z and 18:49:20Z**,
both visible in the dense EXTINT log (`applied_ppb` 29,538.97 against the held 27,538.97). Any analysis of MadHat's
free-run, including the drift table above, must treat those two instants as ~2 µs steps, not free-run behaviour. The
executive now enters CALIBRATING straight from STARTING (selftest U). The 18:51:31Z restart went straight in, with
nothing steered.

## Amendment 2026-10-07 (lead) — the live-*b* check could not settle the −668 ns, and why

The plan was to compare MadHat's *b*, learned live after re-lock, against the pre-noon seed used above. **Measured** (live
minus seed, wrapped mod 15.625 µs; the *b* values themselves stay private): ch19 **−6,457 ns**, ch24 **+5,426**, ch33
**−180**. That is no common shift.

**Most of it is the sites' own same-slot difference moving.** MadHat − NewHat PN511, per channel, 10-06 06:00–11:28Z
against 10-07 03:30–09:00Z (both clocks locked in both windows, n = 82–83 slots each) changed by ch19 **−5,818**, ch24
**+5,881** and ch33 **−83 ns**. Taken off the *b* change, that leaves −639 / −455 / −97 ns. That remainder is in the range
of the −668 ns but **not attributable**: three channels, a 540 ns spread.

**The ~5.9 µs steps are most likely PN511 MULTIPATH MODE FLIPS.** Before noon on 10-06, with no receiver re-open
anywhere, ch24's MadHat − NewHat difference alternated by −12 / +10 samples every ~20 min. That is the documented FoB0
ch24 echo, an off-air path ~6 µs late that wins some sessions. ⚠ A first reading of these steps as "±12 samples (5.859 µs)
at a receiver re-open" is **retracted**: 12 samples ≈ 6 µs is the echo delay seen on the fold's whole-sample grid, and the
steps occur without any re-open.

**Consequence:** a live *b* (a circular median) can sit on either path, and so can a seed. Comparing a *b* across days
compares path choices as much as clocks.

**What would settle it:** a fold that takes the EARLIEST significant peak (the direct path) rather than the strongest, so
the mode cannot flip; then repeat the free-run recovery. Queued.

### Second amendment, same day — the "multipath mode flip" reading is withdrawn too

**Survey measured the folded PN511 delay profiles directly:** 18 NANO1 captures at FoB0 and 9 BBG0 captures at FoB1 on
10-06 afternoon, ±80 samples around the main peak. **Nothing comes within 18 dB of the main peak.** The only stable
structure (+34 and +70 samples, −18 to −22 dB) sits at the same delay for stations on different towers and at both
sites, so it is the correlator's own sidelobes. There is no candidate second path for a flip.

**My own follow-up (measured)** turns away from the sky as well:
- The offset slots in the "before" window are **spread over all five slot phases**, so they are not schedule-locked.
- Their sizes **scatter** (+13, −7, +16, −12, −15, −9, +8 samples), so they are not one delay.
- In each slot, **MadHat's own y** jumps more than 2.5 µs from its neighbours (19/46, 10/25, 6/20 per channel) while
  NewHat's almost never does (3, 0, 0).

The "before" window (10-06 01:30–11:28Z) **predates the epoch gate** (12:50Z), the gate that now refuses sessions whose
ep0/ep1 sample-rate fits disagree. Such sessions misplace arrivals by microseconds. **So the baseline of the comparison
was itself contaminated**, and the per-channel "changes" (−5.8 / +5.9 / −0.1 µs) are not interpretable.

**Status:** the −668 ns stays open. A valid check needs epoch-gated data on both sides of any comparison and an
unchanged reference site. No fold change is supported by these data. Survey's two cautions for any future
earliest-peak rule stand: gate it against the strongest peak (she sees a −53-sample precursor at −22 to −25 dB on ch33
at FoB1), and beware a blocked direct path at FoB0, which looks through a window at a tree.

*Correction, 2026-10-08 (Bob): the "FoB0 antenna looks through a window at a tree" premise above came from a stale state record. MadHat's NANO1 has been on the **VOR dipole** (or a 50 Ω load) since it was plugged into MadHat; the directional TV antenna fed nothing. The blocked-direct-path caution therefore has no known instance at FoB0.*
