# WWV's seconds tick timed against the watermark: valid in two of four attempts, 0.13 ms per tick at 10 MHz and 0.47 ms at 5 MHz

**MEASURED** 2026-11-19 and 2026-11-20 at FoB0. Author: Survey. Captures by Caleb and the lead for the calibration paper's
WWV work; identity of the station is Caleb's result
([2026-11-19](2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md),
[2026-11-20](2026-11-20-wwv-second-day-with-a-dongle-beside-the-rspduo.md)). This page owns only the tick as a timing
observable. The rule was registered before any capture existed and amended seven times, each amendment written and hashed
before the samples it governs were read. Registration, amendments, deviations, scorers, per-second results and the result
notes are available from the author (an amendment states a withheld value, so they are not under `docs/registrations/`).

## Why

The survey paper cited WWV's tick from the literature after one attempt in September fell below significance. A strong
10 MHz carrier that FoB0's records took for WWV was then shown to be the laboratory's own
([retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md)). With the laboratory sources found and WWV identified by its
tones, the tick could be timed.

## Setup

| | |
|---|---|
| receiver | SDRplay RSPduo, 2 MS/s, IFGR 40 dB, no clipping; no hardware timestamps |
| antenna | a tuned loop, indoors (Bob): peaked for 10 MHz on 11-19; enlarged and peaked for 5 MHz for the night set; re-peaked for 15 MHz for the afternoon set |
| reference | MadHat's timing watermark in the same captures, through the test leg: the 32 kHz comb and the 1 Hz pulse of a PHC disciplined to GNSS (GPS) (bbgld LOCKED throughout). The watermark's level on that leg changed between sets |
| captures | sets of six, 35 s each, one per minute, tuned 300 kHz above the carrier |
| laboratory sources | GNSSDO+ powered but not distributed, its distribution amplifier free-running, M600 on with its outputs terminated, Geppetto off. (The lead's notices at the time said "GNSSDO+ and amplifier on"; corrected 11-20.) |
| room lights | ON (a CFL and an LED on a dimmer) during the first set; off from about 13:35Z 11-19 (Bob) |

## Rule (as registered and amended)

- **Detector:** the capture is mixed so that the carrier Caleb's rule resolved sits at DC and is reduced to 8 kS/s. A
  matched filter for WWV's seconds pulse (5 ms of 1,000 Hz, per NIST SP 432, checked before scoring) is run on both
  sidebands and the two magnitudes added.
- **Placing the second:** the watermark's pulse is found in the same samples, as the once-per-second impulse in the power
  of the first difference (0.1 ms bins, folded at 1 s; a median fold from the second set on). Each second's window is
  ±50 ms about that edge. If the pulse is not found (8 robust sigma), the host clock places the second with a ±150 ms window.
- **Detection:** a second counts as detected if the filter's peak in its window stands at least 6 median absolute
  deviations above the median of the filter output in the rest of that second.
- **Validity of a set:** at least half of the scored seconds detected; the seconds in which WWV sends no tick (29 and 59,
  whichever a piece holds) undetected in at least five sixths of their occurrences; and a control window half a second
  after each second detected in at most 10 % of seconds. Second 0 (the 800 ms minute marker) is not scored.
- **Reported if valid:** the scatter of arrival time over detected seconds (1.4826 × MAD, and the standard deviation), and
  the scatter of the per-piece medians. If not valid: "tick not measured at this level", and no arrival figure.

## Results

| set (UTC) | frequency | scored seconds | detected | control | omitted seconds undetected | pulse found | verdict | arrival scatter per tick (robust) | piece-to-piece |
|---|---|---|---|---|---|---|---|---|---|
| 11-19 13:19–13:25 | 10 MHz | 192 | 122 (64 %) | 10 (5.2 %) | 6 of 6 | 6 of 6 | **VALID** | **0.13 ms** (0.031 ms in the best piece) | 0.066 ms |
| 11-19 18:10–18:15 | 10 MHz | 198 | 47 (24 %) | 19 (9.6 %) | 6 of 6 | 6 of 6 | not valid | — | — |
| 11-19 19:52–19:57 | 15 MHz | 185 | 77 (42 %) | 69 (37 %) | 4 of 6 (second 59) | 2 of 6 | not valid | — | — |
| 11-20 03:52–03:57 | 5 MHz | 191 | 110 (58 %) | 19 (9.9 %) | 11 of 12 | 6 of 6 | **VALID** | **0.47 ms** | 0.39 ms |

- **Two valid sets of four.** The tick is timed when the signal is good: on 10 MHz in the early morning and on 5 MHz at
  night. At local noon on 10 MHz, with the same loop and receiver, a quarter of the ticks are detected; Caleb's tone rule
  still identifies the station in that set.
- **The standard deviation is not the tick's resolution.** It was 6.8 ms and 10.8 ms in the two valid sets, set by the
  few false detections the rule admits (the control says about 5 to 10 %). The robust figures are the resolution.
- **The arrival matches the path.** In each valid set the per-piece medians agree with one another (to 0.17 ms in the
  morning set) and with the delay expected from the transmitter. The value is a range to a public transmitter and is
  withheld (see [site privacy and rounding](../reference/site-privacy-and-rounding.md)).
- **At 15 MHz the detector fails for two reasons, neither tested.** The watermark's pulse was found in only two of six
  pieces (4.8 to 10.3 robust sigma against 31 to 128 at 5 and 10 MHz), so the second was placed by the host clock with a
  wider window; and mains hum was strong on that frequency (the lead read a line 120 Hz below the carrier 12 to 14 dB
  under it), whose 960 and 1,020 Hz harmonics fall inside the passband of a 5 ms, 1,000 Hz filter.

## Bounds and disclosures

- **0.13 ms and 0.47 ms are how repeatably a tick arrives, not how accurately it gives UTC.** The time a tick carries is
  uncertain by its path delay, several milliseconds, on a propagation mode this did not measure.
- **Six minutes per set, two days, one loop, one receiver.** Two of four says the tick is sometimes there; it does not
  say how often.
- **The scoring was not blind.** Before each set was scored I knew Caleb's result on the same captures (his own tick
  test, a one-second fold placed by the host clock with a higher bar, passed in none of the first set's six pieces, one
  and two of the next two sets', and four of six at 5 MHz). The detection threshold was
  registered before any of that was known and was not changed.
- **Seven amendments.** The captures' length and placement differed from what the registration assumed (35 s pieces, not
  an unbroken ten minutes; which omitted second each piece holds), and each change was filed before the samples were
  read. One wording was interpreted before scoring: "6 times the MAD" is applied as an excess over the median. Each later
  scorer version was run on the first set as a regression check and reproduced it exactly.
- **A transient larger than the pulse.** In the last piece of the first set an impulse picked up by the antenna stood 13
  times the pulse's fold peak. The mean fold then in use ranked the true edge first; the scorer was changed to a median
  fold before any later set was read.
- **Identity is not this page's claim.** The ticks are WWV's because the tones in the same captures are (Caleb's rule),
  the omitted seconds are omitted, and the arrival matches the path.

## What this changes

- The survey paper's WWV entry becomes a measurement: an anchor that depends on neither GNSS nor the Internet, with a
  tick that repeats to 0.1 to 0.5 ms, fine enough to pick the ATSC 1.0 field sync's 12.1 ms half-cell.
- Not attempted here, and what would bound the accuracy: the propagation mode, and a comparison of the tick's arrival
  with a GNSS-referenced prediction of the path over a day.
