# WWVB on a ferrite rod with a PPS pickup in the same samples: the time code reads correctly, the second mark matches the path to a millisecond, and the carrier phase holds to 0.2 µs over five minutes

**MEASURED** 2026-11-28 01:39–14:59Z (night 1), 2026-11-28 23:14Z – 2026-11-29 13:04Z (night 2), 2026-11-29 21:04Z –
2026-11-30 14:59Z (night 3, the registered repeat), 2026-12-01 03:07–14:59Z (night 4, dense) and 15:17–19:29Z (by day), at FoB0. Author:
Survey. First detection of WWVB on this rod and receiver was Hardy's, 2026-11-27 22:52Z. Night 1 was registered before
its first capture, with one amendment after the first three captures; night 2 was registered with predictions from
night 1 and lost its reference after 45 minutes. Registrations, scorers and hashes: available from the author (they state the
arrival finer than the project publishes, so they are not placed under `docs/registrations/`). A third night is running as this is written and will be added below.

## Why

The survey paper listed WWVB as not observed, for lack of an LF antenna. Bob fitted a ferrite rod and asked whether
WWVB's second mark lines up with our GNSS (GPS) second and the path delay, reproducibly across time.

## Setup

| | |
|---|---|
| receiver | SDRplay RSPduo on MadHat, "Tuner 1 Hi-Z" input, 250 kS/s centred on 75 kHz, IF gain reduction 40 dB, no timestamps |
| antenna | a ferrite loopstick (rod A of two; the other read WWVB 9 to 10 dB weaker), indoors |
| reference | a 6 cm wire carrying the SXT-D's PPS (distribution amplifier output, 5 ms pulse, rising edge on time) about 12 cm from the rod, so each capture holds WWVB's second mark and a GNSS second in the same samples; no host clock enters the timing |
| captures | 70 s, started at second 53 of ten fixed minutes each hour, so each holds one whole time-code frame; raw kept |
| change between nights | a 1 kΩ resistor in series with the PPS wire from 15:24Z 11-28 |

## Method

- **PPS:** spectral lines are removed, the power is folded at exactly 250,000 samples, and the pair of impulses 5.0 ms
  apart is found. The earlier one is the on-time edge.
- **Time code:** with seconds laid out from that edge, each second is classed by the envelope's power (±10 Hz) in four
  fixed windows: 0, 1 or frame marker. A frame is "correct" if all 60 symbols are read, the markers sit on seconds 0, 9,
  19, …, 59, and the decoded minute, hour, day of year and year equal the host clock's UTC minute.
- **Second mark:** the envelope (±100 Hz, 5 ms average) is stacked over seconds on the on-time edge; the start of the
  17 dB drop is fitted. The verdict against the path was fixed beforehand: "matches" if the fitted start is within
  +1.5 / −0.5 ms of the delay expected from the published positions of the transmitter and the city centre.

## Result, night 1 (133 captures, all clean, PPS pair in every one)

| | |
|---|---|
| WWVB carrier over the floor, ±5 Hz | +24 dB at 01:40Z, +35 to +40 dB from 03Z to 12Z, +22 dB after sunrise |
| frames decoded completely and correctly | **125 of 133**; 109 of 110 from 02Z to 12Z; 11 of 13 by day |
| a frame read cleanly that stated a wrong time | none |
| second mark against the PPS, hour to hour, 02Z to 12Z | **steady within 0.13 ms** |
| day (13:49–14:59Z) against night | 0.15 ms earlier by day, no larger than the two halves of the day set differ |
| against the path delay | see below |

**Against the path delay: the registered test failed, on a fault of the scorer; corrected, it passes.**

- **Expected:** 4.9 ms, the delay from the transmitter's published position to the city centre (±0.25 ms allowed for
  the site within the metro).
- **As registered, "does not match":** the fit put the start of the drop at 3.1 ms after the GNSS second, earlier than
  the path allows, in every hour.
- **The fault, found after reading that verdict:** the scorer blanks the PPS impulses out of the samples before forming
  WWVB's envelope and did not renormalise the average. That lowers the envelope by about 1 dB for several milliseconds
  around the PPS edges, which the fit took for an early start.
- **With that one fault corrected and nothing else changed, "matches":** the fitted start is 5.8 ms after the GNSS
  second for the night (5.7 to 5.8 ms in each hour from 02Z to 12Z) and 5.6 ms by day: 0.7 to 0.9 ms later than expected,
  inside the registered allowance. The excess is not explained; the response time of the transmitter's antenna and of
  the rod are candidates.
- **This is a post hoc result** and is to be quoted as one. Values are given to 0.1 ms, the project's floor for a delay
  from a public transmitter to a site (rounded for site privacy, see
  [site privacy and rounding](../reference/site-privacy-and-rounding.md)); the finer figures stay with the registration.
- **Limit of the fit:** through a 5 ms average it cannot separate how fast the drop falls from when it starts.

## Result, night 2: the reference was lost; time code and strength salvaged

The PPS wire came loose at about 00:03Z and was refitted at about 13:00Z. The PPS pair is in the first 8 captures and
absent from the next 125. **None of the night's three registered predictions could be tested.** The capture loop
checked that captures were clean and not that the reference was in them; that is corrected for the third night.

Salvaged afterwards, with seconds laid out on the host clock (on a capture that has both, this reads the same 60
symbols as the PPS-aligned scorer):

| | |
|---|---|
| frames decoded completely and correctly | **130 of 139**, from 23:14Z (early evening) to 13:04Z |
| a frame read cleanly that stated a wrong time | none |
| WWVB carrier over the floor | +25 dB in the first hour, +28 dB in the second, +33 to +42 dB from 01Z to 12Z |

## Result, night 3 (2026-11-29 21:04Z – 2026-11-30 14:59Z): the registered repeat. Time code, path and carrier phase pass; two predictions fail

**MEASURED**, registered before the first capture with the scorers frozen (the one corrected after night 1 among them)
and seven predictions drawn from night 1; three amendments, all filed before any capture was read. 177 captures, all
clean (one more lost in the taking); the PPS pair in every one, checked as each arrived. The PPS wire had been refitted
after night 2, with a weaker coupling. The lead's per-second record of the same PPS on another input shows no step
across sunrise (within 40 ns throughout 11:30–14:30Z).

| prediction, fixed beforehand | result | verdict |
|---|---|---|
| time code correct in ≥ 95 % of frames in hours with the carrier ≥ 30 dB over the floor; none read cleanly and wrong | 109 of 109; none (but see the correction below on what that clause can show) | **pass** |
| second mark, 03Z–12Z pooled, within 0.2 ms of night 1 | 5.7 ms after the GNSS second against 5.8 ms | pass |
| …and every hour of 03Z–12Z within 0.2 ms of night 1 | nine hours at 5.6 to 5.8 ms; the 03Z hour at 5.3 ms | **fail** |
| path: start of the drop within +1.5 / −0.5 ms of the expected 4.9 ms, fit residual ≤ 20 % | 0.9 ms later than expected; residual 0.5 % | **matches** |
| carrier phase, change between captures 5 minutes apart, 03Z–12Z, median ≤ 0.5 µs | 0.19 µs (90th percentile 0.45 µs) | **pass** |
| carrier phase stays within 8 µs over 03Z–12Z | 4.5 µs | **pass** |
| carrier phase, two halves of one capture, median difference ≤ 0.3 µs | 0.15 µs | **pass** |
| sunrise: the phase rises 14 to 30 µs between 11:30Z and 14:30Z, or agrees with night 1 modulo the 8.33 µs half-cycle | rose 10 µs with five uncertain joins; modulo the half-cycle it differs from night 1 by 3.5 µs | **fail** |

- **The time code** read correctly in every frame of the strong hours. Over the whole night, which began before the
  signal had risen, 147 of 177 frames were correct; the failures are in hours with the carrier 13 to 24 dB over the floor.
- **The path result is now a registered one.** The scorer corrected after night 1 was frozen before this night and
  gives the same answer. Values are rounded to 0.1 ms for site privacy
  ([site privacy and rounding](../reference/site-privacy-and-rounding.md)).
- **The second mark failed its hourly test on one hour.** Why the 03Z hour sits 0.5 ms early is not known; its fit is
  as good as the others'.
- **The carrier phase** is the fine result: against the PPS in the same samples, WWVB's 60 kHz carrier moves about
  0.2 µs in five minutes and stays within a few microseconds through the night. It is measured modulo 8.33 µs, because
  the station keys its phase by half a cycle, and it carries an unknown constant from the pickup wire, so it is a
  stability and not a time.
- **The sunrise step did not reproduce as registered.** On night 1 the phase rose smoothly by about 22 µs and then held.
  On night 3 it rose, fell back, rose again and was still moving by 14:30Z, with the signal weaker and several captures
  too smeared to follow the half-cycles. The reference did not move, so this is the signal or the estimator at low
  signal, and the 22 µs of night 1 stands as one unrepeated observation.
- **The Navy VLF test is void by its own rule:** a control frequency (27.4 kHz) showed the keying signature in 8 % of
  captures, over the 5 % allowed. It is a local signal 6.5 parts in 10⁶ off frequency. Descriptively, 25.2 kHz was
  present in 87 % of captures and in thirteen consecutive hours, its carrier a median 11 parts in 10⁹ from nominal with
  a scatter of 13 from one 70 s capture to the next.

## Result, night 4 (2026-12-01 03:07–14:59Z), dense: the sunrise step is 11.8 µs, and night 1's 22 µs was a half-cycle too many

**MEASURED**, registered before the first capture, scorers frozen; taken after the survey paper was submitted, so none
of it is in that paper. One capture every 2 minutes in place of every 5, with no hourly gap, so that the phase could be
followed through sunrise without losing a half-cycle. 347 captures, the PPS pair in every one; four captures lost; none
from 13:33 to 13:46Z (a daily excluded window, and one capture more by a scheduling fault of the author's).

| prediction, fixed beforehand | result | verdict |
|---|---|---|
| night steadiness, 04Z–11Z: median change between captures 2 minutes apart ≤ 0.3 µs | 0.13 µs (90th percentile 0.36 µs) | **pass** |
| no join through 11:30Z–14:30Z is uncertain, other than across the excluded window | none | **pass** |
| sunrise: from the median of 10–11Z to the median of 14–15Z the phase rises 10 to 30 µs | **11.8 µs** | **pass** |
| time code correct in ≥ 95 % of frames in hours with the carrier ≥ 30 dB over the floor | 235 of 236 | **pass** |

- **The sunrise step, followed capture by capture.** The phase sat within a fraction of a microsecond all night, began
  to move at about 12:30Z, rose between about 13:10Z and 13:35Z and then held within 1.9 µs for the daylight hour. The
  largest change between consecutive captures was 3.3 µs, under the 4.17 µs at which a half-cycle would be lost, and
  1.2 µs across the 16-minute gap. The carrier arrives earlier by day.
- ⚠ **This corrects night 1.** Its "about 22 µs" was read from captures 5 minutes apart with two steps near the limit;
  the page said then that it could be off by a multiple of 8.33 µs, and it was, by one. Night 3's failed sunrise test
  is explained the same way: too few captures in the fast part.
- **Time code over the whole run:** 339 of 347 frames correct, 7 with an unreadable symbol and 1 read in full with a
  wrong bit, all eight in the weak hour after sunrise.
- **Navy VLF stations, a valid test this time.** After night 3, "present" was made to require each keying line within
  ±0.1 Hz of its place on the GPS (GNSS) frequency scale, and a fresh control was chosen. Both controls: 0 of 347. The
  station at **25.2 kHz was received** in 289 captures and in ten consecutive hours; its carrier, inferred from the keying
  lines, read a median 11 parts in 10⁹ below nominal with a scatter of 10 from one 70 s capture to the next. The same
  11 appeared on night 3, so it may be a bias of this method; the claim is "on frequency to about a part in 10⁸".
  24.0 kHz showed the lines in 156 captures and does not meet the rule for "received". 24.8, 21.4 and 40.75 kHz: none.

## Result, by day (2026-12-01 15:17–19:29Z): a stability curve of the carrier phase

**MEASURED**, registered before the first capture. 127 captures 2 minutes apart, none lost, one unbroken series.

| averaging time | TDEV of WWVB's carrier phase against the PPS |
|---|---|
| 2 min | 0.23 µs |
| 4 min | 0.21 µs |
| 8 min | 0.18 µs |
| 16 min | 0.18 µs |
| 32 min | 0.22 µs |
| 64 min | 0.50 µs (32 terms) |

- The one prediction, 0.05 to 0.5 µs at 2 minutes, passed. Two independent calculations agree to three figures.
- Over the 4.2 hours the phase moved later by 0.7 µs per hour, about 4 µs in all: the daytime path changing, which is
  also what turns the curve upward at an hour.
- This is WWVB's carrier **as received**: transmitter, a 1,400 km path, the rod and the PPS pickup, against the SXT-D's
  PPS. It is modulo half a cycle with an unknown constant: a stability, not a time. One day.

## Conditions found afterwards, 2026-12-02 (Hardy's LF session on the same receiver)

- **The 8 kHz ladder is the receiver's own.** It is unchanged with the rod removed, with 1 kΩ across the antenna
  terminals and with the other antenna socket unplugged, so it enters through the RSPduo's USB side or inside it. The
  earlier attribution on this page to a streaming dongle on the same host is withdrawn (that dongle was stopped for
  seven minutes on night 4 and no line changed).
- **The unselected 50 Ω socket carried the watermark feed in every capture on this page,** and at LF the receiver's
  port isolation lets our own comb through: the weak line at exactly 96,000 Hz on the GPS scale was ours.
- **Neither touches the WWVB results.** They rest on the 60 kHz carrier and on the PPS radiated from the wire. That
  pair of impulses is the wire's and not the watermark's PPS leaking through the other socket: with the feed connected
  and no wire, the one-second fold showed nothing, and when the wire came loose on night 2 the pair vanished.
- Statements on this page about what else is or is not present at LF should be read with both in mind.
- The rod was disconnected and the receiver's USB cable changed on 2026-12-02: the configuration of these runs has ended.

## ⚠ Correction, 2026-11-30: "never read cleanly and wrong" said less than it seemed; six frames were misread

The tables above report "a frame read cleanly that stated a wrong time: none". By construction that cannot fail: the
scorer calls a frame "clean" only if every checked symbol agrees with the expected one. The question a reader means is
whether the reader ever returned a full frame of 60 symbols with a wrong bit in it, as a receiver with no truth to
compare would. It did (found on the lead's review):

| | frames | correct | a symbol unreadable | all 60 read, a time bit wrong |
|---|---|---|---|---|
| night 1 | 133 | 125 | 6 | 2 |
| night 2 (host clock) | 139 | 130 | 9 | 0 |
| night 3 | 177 | 147 | 26 | 4 |
| all | 449 | 402 | 41 | **6** |

All six misread frames, and all 41 unreadable ones, are in captures with the carrier under 30 dB over the floor. In
the strong hours of the registered night, 109 of 109 frames were correct. So the statement that stands is: the time
code read correctly whenever the signal was strong; in weak hours this reader sometimes returns a full frame with a
wrong bit, and a receiver would need the code's own redundancy across minutes to catch that.

## Other things in the same captures

- **A US Navy VLF station at 25.2 kHz** shows the line pair of 200-baud minimum-shift keying in every capture examined
  from 01Z to 12Z on both nights, and is gone after sunrise on night 1. 24.0 kHz shows it in some hours; 24.8 and
  21.4 kHz never. Station identities are from a frequency list, not decoded. A frequency test against the PPS is
  registered for the third night; on two night-1 captures tried while writing the scorer, 25.2 and 24.0 kHz read within
  about 15 parts in 10⁹ of nominal.
- **A ladder of lines at multiples of 8 kHz, 53.65 ppm low,** 20 to 43 dB over the floor: the USB 2.0 microframe rate.
  ⚠ It is the receiver's own (see *Conditions found afterwards*), not a dongle's as first written here. WWVB sits 4 kHz
  clear of it; two of its lines fall inside the 90 to 110 kHz eLoran band.

## Bounds

- One site, one rod, one receiver; three complete nights with a reference and one daytime run.
- The time-code check compares with the host's UTC minute, so it tests the minute, hour, day and year fields and the
  marker positions. DUT1, leap-second and daylight-saving bits were read and not checked against a source.
- The second mark's agreement with the path rested on a scorer corrected after night 1's registered test; night 3
  repeated it with that scorer registered beforehand.
- WWVB's phase modulation was not used.

## What this changes

- **WWVB moves from "not observed" to observed:** its time code is correct in every frame of the strong hours on the
  registered night and in 402 of 449 frames over three nights; its second mark matches the path to a millisecond; and
  its carrier phase holds to 0.2 µs over five minutes against GNSS.
- **A PPS pickup beside the antenna works as a timing watermark at LF:** a few centimetres of wire gives the capture a
  GNSS second at thousands of times the noise, with no connection to the receiver.
