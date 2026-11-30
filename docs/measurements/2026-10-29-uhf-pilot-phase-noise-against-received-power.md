# Phase noise of 23 UHF pilots against received power: stronger stops being quieter, at about 2.9 ps in 1 ms

**MEASURED** from the captures of 2026-10-29 (22:27Z) and tracks of 2026-11-13; a generator test on 2026-11-14 was
inconclusive. Author: Survey. Written 2026-11-20 as the owner page for the survey paper's Figure 2
(the figure's script and numbers are available from the author); the figure existed before this page did.

## Why

A louder carrier should resolve phase more finely, ten times per 20 dB, until something other than receiver noise sets
the floor. The survey's figure asks where that happens for television pilots.

## Setup

| | |
|---|---|
| receiver | X310, WBX, fixed gain 15 dB, on the GNSSDO+ reference; one session, so one gain and one feed for all stations |
| antenna | the 8-bay UHF array (DB8e combined) |
| data | 2 s per channel, RF 14 to 36, the kept narrowband captures of the 10-29 census ([owner page](2026-10-29-x310-gnss-referenced-atsc-pilot-offsets.md)) |
| x axis | received pilot power, dB above the weakest station |
| y axis | phase noise in 1 ms: the scatter of first differences of adjacent 1 ms block phases (robust), expressed as time at the carrier |

First differences reject slow wander and a set of 25 to 43 Hz lines that the reference chain put on every station that day
(the same offsets and levels on three stations: an instrument artefact, absent on 11-13). An earlier version of the figure
used a statistic those lines dominated and showed a floor near 15 ps; that floor was the artefact.

## Result

- **The three weakest stations follow the receiver-noise slope.** Phase noise falls ten times per 20 dB of power.
- **The twelve stations more than 40 dB above the weakest do not.** Their phase noise in 1 ms has a median of **2.9 ps**
  and ranges from 2.6 to 7.4 ps, with no trend against power over that range.
- So received power predicts phase noise only for weak stations. Above about 40 dB something else sets it.

## What sets the floor: supported, not shown

A track of the RF 26 pilot on 2026-11-13 (another day, another pipeline) reads 2.2 ps in 1 ms, and RF 10's reads 7.5 ps
(7.5 and 9.1 mrad). Each is about three times BELOW what the noise density beside the pilot predicts for additive noise
(7.7 and 21.7 ps). Additive receiver noise or oscillator phase noise cannot make a carrier's phase quieter than the
surrounding noise implies; noise that is mostly in phase with the pilot can, and a vestigial-sideband signal's own data
near its pilot is of that kind. That supports "the floor is the station's own modulation". It does not prove it: the two
pilots are different transmitters through different antennas and ports (the lead's caution, 2026-11-14).

**The receiver's own floor was not measured.** A 60 MHz generator's ninth harmonic at 540 MHz, tracked on 2026-11-14
under a rule registered first, read 9.5 ps in 1 ms: noisier than the pilots, so it cannot show whether the receiver is
cleaner than 2.9 ps. The receiver's contribution at 542 MHz is at most 2.2 ps, since it measured that on a pilot.
Registration and result: `docs/registrations/2026-11-13-x310-single-station-tracks/`, `RESULT-generator-floor.md`.

## Bounds

- One evening, one array pointing, 2 s per station. The power axis is received power at this site, not transmitted power.
- "Floor" is a median over twelve stations with a spread of nearly three to one; the figure's label "the same for every
  strong station" is looser than the data, and the paper's text gives the range.
- A check not run: one pilot captured at two tunes that put it at very different local-oscillator settings.
