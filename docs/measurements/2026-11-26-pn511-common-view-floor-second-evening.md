# Field-sync common view between FoB0 and FoB1, a second evening at 30 s cadence: 22–29 ns, not the 15–18 ns of the first

**MEASURED** 2026-11-26 23:12Z to 2026-11-27 03:00Z. Author: Survey; the lead set and restored the schedule on both
hosts (his change notices give the times). Registered a day ahead with decision words; one amendment filed after
reading session counts and before reading any timing value (`docs/registrations/2026-11-26-field-sync-common-view-second-evening/`). Bob approved the schedule
change.

## Why

The survey paper quotes one evening (2026-10-11) for how far the field sync averages in common view between two sites:
TDEV 33 / 19 / 18 / 17 / 17 / 15 ns at 30 to 960 s, the mean of three stations
(`docs/design/oscillator-need-and-the-soop-floor.md`). One evening is one evening.

## Setup

As on 10-11: both hosts' pn511 arms at a 30 s cadence (240 s is the standing value), RF 19, 24 and 33, both clocks
LOCKED for every second of the window; consumer dongles with the timing watermark; the same tool
(`tools/soopcv.py`, estimator `soopphase.tdev`).

| difference from 10-11 | |
|---|---|
| stations | **two, RF 24 and RF 33.** FoB1's RF 19 was detected in 7 % of sessions, so the three-station mean does not exist |
| unwrap and slot rates | the X310's hardware-timestamped field-sync rates of the night before (RF 24 −10.29, RF 33 +22.69 ns/s), not the 10-11 constants: RF 24's rate has changed since October (+79.0 then). The log's own per-session rate column was read first, as registered, and is not usable (scattered by ±50 to 100 ppb, absent for RF 24 at FoB1, and different between the hosts for one station). At a 30 s cadence the choice cannot change an integer: the alias spacing is 521 ns/s |
| coverage | MadHat produced rows in 84 % of sessions, so the series breaks into segments; the longest, 309 sessions (2.6 h), is scored |

## Result

| τ | 2026-10-11, three stations | 2026-11-26, two stations |
|---|---|---|
| 30 s | 33 ns | 49 ns |
| 60 s | 19 | 41 |
| 2 min | 18 | 26 |
| 4 min | 17 | 22 |
| 8 min | 17 | 23 |
| 16 min | 15 | 29 |
| 32 min | — | 29 |

- **By the words fixed in advance it does not repeat.** The test was agreement within a factor 1.5 at 4, 8 and 16 min.
  It holds at 4 and 8 min (1.29, 1.35) and fails at 16 min (1.93).
- **So the common-view figure is a range, 15 to 29 ns from 4 to 16 minutes,** over two evenings six weeks apart.
- Two stations averaged should be noisier than three by about 1.22 if the stations' errors are independent. That
  accounts for the 4 and 8 minute values and not for the 16 minute one. Not explained.
- Per station, the common view scatters by 60 to 90 ns per session on both.

## Bounds and disclosures

- The count of whole comb cells between sessions is carried by a rate prediction, as on 10-11. Caleb's tie test of
  2026-11-26 found no whole-cell slip within a chain of continuous observations on RF 33; these pn511 sessions are a
  different chain and were not part of that test.
- The window used starts 20 minutes after the lead's notice (23:12:32Z), fixed before any data; the lead's own
  reckoning was five minutes earlier.
- A single-station measurement on the X310 the night before reached 2 ns at 16 min on RF 24
  ([page](2026-11-26-x310-field-sync-single-station-tdev.md)): the common-view figure belongs to the consumer receivers
  and their watermark, not to the signal. Derived, not tested.
