# FM RDS clock time against UTC: 7 of 22 RDS stations send it, and none within the ±0.1 s specification

**MEASURED** 2026-11-06 00:28–02:50Z (18:28–20:50 CST on 11-05), FoB0. Survey. Scored against a rule registered before
capture, with two amendments, each registered before any data it governs was scored.

## Why

FM stations can broadcast the time of day in RDS group 4A (Clock Time, CT). NRSC-4-B: *"The clock time group is inserted
so that the minute edge will occur within ±0.1 seconds of the end of the clock time group."* A survey of signals of
opportunity should measure what stations actually send, not assume it from the specification. This is the FM half of a
pair of time-code measurements; the ATSC half is `2026-11-06-atsc-psip-stt-vs-utc.md`. Lombardi (NIST 1843, 2003) gave the
RDS figure as "<100 ms", from the specification, with RDS on about 15 % of US stations.

## Conditions

| | |
|---|---|
| receiver | RTL-SDR Blog V3 (rtl-BBG1) on TimeHat, 2.4 MS/s, tuner gain 19.7 dB manual (3.7 dB for the 91.0 MHz window, see below), AGC off, radiolock held throughout |
| antenna | the 1.14 m VHF dipole in place since 10-29 |
| coverage | ten 2.4 MHz windows centred 89.0, 91.0 … 107.0 MHz, 185 s each, so every 200 kHz channel 88.1–107.9 MHz lies within ±0.95 MHz of a centre and each window spans at least three minute edges |
| time base | the host clock (systemd-timesyncd, offset −0.4 to +1.3 ms and jitter 1.9–2.2 ms across the runs) and a per-USB-callback (sample count, host time) record; the sample-time line is the lower envelope of host time minus count/rate |
| our uncertainty | u = abs(host offset) + host jitter + 10 ms (USB-latency floor, a late bias) ≤ 13.5 ms per group. RF propagation (< 0.5 ms) is not subtracted |
| decoder | `tools/rdsct.py`: pilot-locked RDS demodulation, block sync by checkword, group 4A version A. Selftest on a synthetic station recovers injected CT errors of +40 and −70 ms to its injected 4 ms latency floor ± 0.3 ms |
| measurand | per CT group, e = (time the group ends at our antenna) − (the UTC minute it names) |

## What went wrong in the first capture, and how it was handled

- **Overload at 91.0 MHz.** A strong local station put 55 % of that window's samples at the converter's limits at
  19.7 dB. By AMENDMENT-1, registered before decoding, the window was re-captured at the highest gain step with no
  clipping, 3.7 dB.
- **Dropped samples in seven windows.** A group-type census, run as a decoder check, found the decoder misses no 4A group.
  It also found that in seven windows the USB callbacks had fallen up to 2.5 s behind the sample count, so samples were
  dropped and those windows' timing was invalid. The cause was writing to TimeHat's SD card from the callback. AMENDMENT-2,
  registered before any CT timing was scored, set a timing gate: fitted rate within 10 ppm of nominal and
  median-minus-minimum latency ≤ 50 ms. The seven windows were re-captured to RAM. Every window used below passes the
  gate, at 0.01–2.3 ppm and 0.03–0.24 ms.

## Result

**Survey totals:**
- 100 FM channels searched;
- 35 with a stereo pilot near the full broadcast level (pilot ≥ 2.5 kHz deviation; this includes a few channels beside
  the strongest station that carry its leakage, and it does not count mono stations);
- **22 stations with RDS decoded** (≥ 20 valid groups in 185 s);
- **7 sending clock time**, 32 % of the RDS stations and about 20 % of the stereo stations received.

| MHz | PI | CT groups | e | local offset sent | class |
|---|---|---|---|---|---|
| 101.9 | 8823 | 1 | +0.252 s | −5.0 h (daylight time; CST since 11-01 is −6.0) | out of spec |
| 101.1 | A7C7 | 3 | +0.961, +0.953, +0.945 s | −6.0 h | out of spec |
| 104.7 | 57F3 | 4 | +1.607, +1.600, +1.680, +1.673 s | −6.0 h | out of spec |
| 94.3 | 56E8 | 3 | +7.286, +7.279, +7.273 s | −6.0 h | out of spec |
| 90.1 | 747A | 3 | +15.296, +15.288, +15.280 s | 0 | out of spec |
| 104.3 | 8475 | 4 | +6 h 0 min 2.17 s | −6.0 h | **wrong time**: sends local time in the UTC field |
| 91.5 | 57CD | 2 | +7 h 27 min 39 s | 0 | **wrong time** |

- **None of the seven is within ±0.1 s.** The closest is 0.25 s late, and five are a second or more late.
- Every e is positive: each station's clock-time group ends after the minute it names.
- The two wrong-time stations also name the wrong UTC date. That follows from the time error, not a separate fault.

## Reading (descriptive; not scored)

- **An 8 ms-per-minute drift common to five stations.** Within each station's three or four minutes, e falls by 7–8 ms a
  minute (94.3, 90.1, 91.5, 101.1, 104.3). An RDS group lasts exactly 104 bits ÷ 1187.5 bit/s = 87.58 ms, so an encoder
  that inserts CT every 685 groups (59.99 s) instead of at the actual minute drifts by −8.4 ms per minute [A]. 104.7 shows
  the complement: −7, then +80, then −7 ms. That is a jump of one group, 88 ms, which looks like an encoder correcting its
  schedule by one slot [A].
- **104.3 sends local time as UTC.** Its stated time is UTC + 6 h 0 min 2.2 s, with a −6.0 h local offset. A receiver
  applying the offset would display UTC, 2.2 s late, instead of local time.
- **101.9 still sends daylight time** (local offset −5.0 h) five days after the change.

## Bounds

- One site, one antenna, one evening, about 3 minutes per station.
- A station's behaviour over hours or days is not measured.
- Stations whose RDS we could not decode at this site are not assessed: absence of decoded RDS is not absence of RDS.
- Mono stations are not counted in the pilot total.
- The classes are against NRSC-4-B at our antenna. We did not measure what a consumer radio displays, which is the
  experience field reports describe.

## Records

Registration, two amendments, decoder and capture copies, census, per-window outputs: `docs/registrations/2026-11-05-rds-clock-time/`
(registration sha256 7fa27fba…, registered 2026-11-06 00:29:48Z). Raw (cleaned 2026-11-06 under the usual policy): a sample is kept on gt in ~/survey_rds_data/, with every sidecar
and three IQ files (the clean 101.0 and 91.0 windows, plus one failed-gate 101.0 window as the dropped-sample
example), listed with sha256 in `docs/registrations/2026-11-05-rds-clock-time/`. The other 15 IQ files were deleted
after being verified identical on gt and TimeHat; their checksums remain in `SHA256SUMS.gt`.


## Second epoch, 2026-11-25: the same seven stations, all still out of specification, every error moved

**MEASURED** 2026-11-25 12:44–13:21Z (06:44–07:21 CST), nineteen days after the first. Same rule, capture code and decoder
(hashes verified identical before the run), registered before capture with a comparison fixed in advance
(`docs/registrations/2026-11-25-rds-second-epoch/`). Asked for after review of the survey paper, to show what lies behind the finding.

**Recorded differences from 11-06:** the dongle's antenna is now the vertical 1.14 m VHF dipole; the hour is morning; the
host clock's jitter was 19.4 ms (2 ms on 11-06), so the uncertainty per group is 31 ms. All ten windows passed the timing
gate. The 91.0 MHz window overloaded again at 19.7 dB and was re-captured at 3.7 dB, as the rule requires.

| | 11-06 | 11-25 |
|---|---|---|
| channels with a stereo pilot | 35 | 37 |
| stations with RDS | 22 | 22 |
| stations sending clock time | 7 | 7 (the same seven) |
| within ±0.1 s | 0 | 0 |

| MHz | PI | e on 11-06 | e on 11-25 (groups) | class on both dates | change |
|---|---|---|---|---|---|
| 101.1 | A7C7 | +0.95 s | +1.11 s (2) | out of spec | +0.16 s |
| 104.7 | 57F3 | +1.64 s | +1.33 s (2) | out of spec | −0.31 s |
| 94.3 | 56E8 | +7.28 s | +2.51 s (3) | out of spec | −4.77 s |
| 90.1 | 747A | +15.29 s | +10.95 s (3) | out of spec | −4.34 s |
| 101.9 | 8823 | +0.25 s | ~~+11.57 s (1)~~ **+1.2 s** (first copy; see the correction below) | out of spec | ~~+11.32 s~~ **+1.0 s**; local offset now −6.0 h (was −5.0) |
| 104.3 | 8475 | +6 h 0 min 2.17 s | +6 h 0 min 1.75 s (3) | wrong time: local time in the UTC field | −0.42 s |
| 91.5 | 57CD | +7 h 27 min 39 s | +7 h 28 min 37 s (1) | wrong time | +58 s |

- **Persistent.** By the comparison fixed before capture, all seven stations fall in the same class on both dates.
- **Every error moved,** by 0.16 s to 11.3 s (and 58 s on 91.5). The station nearest the specification on 11-06
  (101.9, +0.25 s) is 11.6 s late nineteen days later, and its local offset has been corrected in between.
- **The cause is not established** (Bob's caution, 11-25). Two dates cannot tell a free-running encoder clock (a smooth
  drift) from a fixed delay in the station's audio and data chain that was changed between the dates (a step), or from
  a clock that is reset now and then. All seven errors are late, which a delay chain would give. What two dates do rule
  out is an error of ours common to all stations: stations in the SAME capture differ by seconds (101.1 and 101.9;
  104.3 and 104.7), each station's groups agree to milliseconds within a capture, and the changes between dates are not
  alike. A long track of each station is the test; it is running from 11-25.
- **Bounds:** two dates, three minutes per window each time, one site. Nothing is said about a station's behaviour
  between the dates.


## ⚠ Correction and independent check, 2026-11-25: our decoding agrees with redsea to 0.5 ms; 101.9 did not move by 11 s

Bob asked whether our decoding could make the stations' clocks seem to move. An independent decoder (redsea b16943e,
none of our code) was run on the same captures under a rule registered before it saw them
(`docs/registrations/2026-11-25-rds-independent-decoder/`; our FM demodulator feeds both decoders, everything after it is redsea's own).

- **Timing: PASS.** For all 24 clock-time groups found by both decoders (seven stations on 11-25, four on 11-06),
  redsea places the end of the group +0.24 to +0.47 ms from ours: one constant, the same on both dates. The pass mark was
  5 ms.
- **Fields: PASS.** Date, hour, minute and local offset are identical on every common group.
- **A second check found on the way:** each station's error falls about 8 ms per minute, the RDS group grid (87.58 ms)
  slipping against the minute, and the slip predicted from each station's own measured pilot matches the measured one to
  about 0.1 ms per minute.

**What the independent decoder showed that ours could not.** It corrects errors, so it recovers more groups from weak
stations. On 11-25, 101.1 and 101.9 send each clock-time group **twice, about 10.3 s apart** (101.9: 1.17 to 1.25 s and
again 11.33 to 11.57 s after the minute named). On 11-06 both sent it once. Our decoder caught a single group from 101.9
on 11-25, and it was a second copy. **So the "+11.32 s" change above is WITHDRAWN:** on first copies 101.9 went from
+0.25 s to +1.2 s. Changes between the dates, copy for copy: 101.1 +0.16 s, 101.9 +1.0 s, 104.7 −0.31 s, 104.3 −0.42 s,
90.1 −4.34 s, 94.3 −4.77 s, 91.5 +58 s. "Every error moved" stands; "by 0.16 to 11.3 s" becomes "by 0.2 to 5 s", with
58 s on one of the two stations that are hours wrong. The statement in the second-epoch section that the station nearest
the specification "is 11.6 s late nineteen days later" is wrong and is replaced by this paragraph.


## A one-day track, 2026-11-25/26: three station clocks drift at 17 to 35 ppm; the two-date changes were drift plus resets

**MEASURED** 16:55Z 11-25 to 19:03Z 11-26 at FoB0 (26 h, paused 12:23–14:30Z), same dongle, capture code and decoder,
each of the seven stations read about every ten minutes. Registered before the first capture with two amendments filed
before its output was read (`docs/registrations/2026-11-25-rds-one-day-track/`). Asked for by Bob, who doubted that many clocks could move by
seconds in days unless their rates were large or our observation was at fault.

| MHz | readings | what its error does over the day |
|---|---|---|
| 91.5 | 223 | drifts steadily: **+34.82 ± 0.06 ppm** (3.0 s a day) |
| 94.3 | 308 | drifts steadily: **+22.91 ± 0.05 ppm** (2.0 s a day) |
| 90.1 | 316 | drifts steadily: **+17.46 ± 0.06 ppm** (1.5 s a day) |
| 104.3 | 328 | holds within about half a second, with three steps (−0.15, −1.12, −0.15 s) |
| 101.1 | 237 | holds at about +1.0 s (203 of 237 readings within 0.9 to 1.2 s); the rest arrive late by up to 4.9 s, singly |
| 101.9 | 49 | as 101.1, about 0.8 s later, and moving with it; weak signal |
| 104.7 | 6 | too few readings to class |

- **The three drifts are clean.** Scatter about each straight line is 25–26 ms, which is the 88 ms group sawtooth and
  nothing more. A positive rate means the station's clock runs slow.
- **The drifts explain the two dates.** 91.5's rate carried over the 19.5 days between the epochs gives +58.7 s; we
  observed +58 s. It has free-run throughout. For 90.1 and 94.3 the same arithmetic gives +29 and +39 s where we
  observed −4.3 and −4.8 s: they drift a second or two a day and were put back at least once in between.
- **So the answer to "rates or discontinuities" is both.** The earlier estimate on this page's reasoning, 0.1 to 7 ppm
  from the two dates alone, was wrong: it assumed no resets.
- **Deviation, stated.** The registered rule called any persisting change over 0.15 s a step. Across the 130-minute
  pause, the three drifting stations each showed one, all at the same moment; by the registration's own common-mode
  rule that is ours (the pause). Their rates before and after agree. They are classed as drifting, without steps.
- **Bounds:** one day, one site. How often 90.1 and 94.3 are reset is not known; 101.9 and 104.7 are weak here.


## Two sites at once, 2026-11-26: the same groups arrive with the same error at FoB0 and FoB1, within 5 ms

**MEASURED** 12:30–14:29Z 11-26. Bob asked whether a second site could eliminate ours. Both sites captured on one UTC
timetable (40 slots of 130 s each; FoB0 on TimeHat as before, FoB1 on NewHat with a different dongle, antenna, host and
host clock, one station per capture at 240 kS/s; the lead ran FoB1). Registered the day before
(`docs/registrations/2026-11-26-rds-two-sites/`). Decoded at both sites by the independent decoder.

| MHz | clock-time groups decoded at both sites | error at FoB1 minus error at FoB0 | verdict (limit 100 ms) |
|---|---|---|---|
| 91.5 | 12 | median −2.1 ms, −4.1 to −0.8 ms | same at both sites |
| 101.1 | 4 | median −2.0 ms, −2.8 to −1.0 ms | same at both sites |
| 90.1, 94.3, 101.9, 104.7 | 0 | — | not compared: no RDS decoded at FoB1 |
| 104.3 | 0 | — | not compared: overloaded at FoB1 at the one fixed gain |

⚠ **2026-11-29 (Survey):** this table's difference column was removed for some hours on the lead's review, a
difference of arrival time between the sites being a withheld class, and restored the same day when Bob set the
project's floor: such a value may be published at 0.1 ms or coarser (30 km of path, which locates nothing in a metro),
never finer (see [site privacy and rounding](../reference/site-privacy-and-rounding.md)). The values are mostly the
two hosts' clocks.

- **Where a station is received at both sites, its clock-time error is the same to a few milliseconds.** The 2 ms
  constant is the two hosts' clocks and chains.
- **101.1's late groups are the station's.** In this window its groups arrived from 0.98 to 3.45 s after the minute
  they name, and each late one was late by the same amount at both sites.
- **Five of seven could not be compared,** for reception reasons at FoB1, not for any disagreement. Two stations is a
  thin sample.
- **Deviation:** the plan was our decoder at each site; the independent decoder was used at both, having agreed with
  ours to 0.5 ms the day before, because it recovers weaker signals.

## An independent receiver, 2026-11-29: a consumer FM tuner reads the same fields, and the same lateness to about 0.1 s on four stations

**MEASURED** 2026-11-29, 00:01–00:36Z, at FoB0. Author: Survey. The rule was registered before the radio arrived
(registration 5bd9bc8e, `docs/registrations/2026-11-28-rds-independent-receiver/`); the scoring script was written after the data were in, to that rule.

**Why.** Every earlier check used our own captures. Bob asked whether our decoding could be making station clocks appear
wrong. This check shares nothing with our chain: a different receiver, antenna, demodulator, decoder and host.

| | radio | ours |
|---|---|---|
| receiver | TEF6686 tuner, firmware "2.00.15 Mod16 by Megatron", 236 kHz IF filter | BBG1 (RTL-SDR Blog V3), 2.4 MS/s, `rdsct.py` |
| antenna | horizontal VHF dipole | vertical 1.14 m VHF dipole |
| host and its clock | clkPoc3, network time client, within 5 ms by its own report at both ends of the run | TimeHat |
| timestamps | host arrival time of each group's line over USB serial | sample count from the capture's start |
| observation | 5 minutes per station in turn | three 130 s captures per station, 00:01–00:31Z |

**Rule.** (a) Fields: the minute named and the local-offset field must agree. (b) Timing: the radio's own delay is
unknown, so each station's lateness is taken relative to 90.1 MHz on both chains; pass if the two differ by 0.15 s or less.

**Result.**

- **Fields agree on all six stations the radio decoded,** including the two that are wrong by hours (91.5 MHz by 449
  minutes, 104.3 MHz by 360 minutes on both chains) and the two that send a zero local offset.
- **Timing relative to 90.1 MHz:**

| station (MHz) | radio minus ours | verdict | clock groups, radio / ours |
|---|---|---|---|
| 91.5 | −0.02 s | pass | 5 / 4 |
| 94.3 | +0.03 s | pass | 5 / 6 |
| 104.3 | +0.11 s | pass | 4 / 6 |
| 104.7 | +0.09 s | pass | 3 / 1 |
| 101.9 | −0.25 s | **fail** | 4 (+1 second copy) / 2 (+1 second copy) |
| 101.1 | — | not compared | 0 / 5 |

- **101.9 MHz fails by the rule.** The radio's four groups agree to 22 ms; ours are two groups 0.5 s apart. The
  disagreement is as likely ours as the radio's and is not resolved.
- **101.1 MHz was not received by the radio** on its antenna (10 groups in five minutes, no clock group).
- The radio lags our chain by 1.85 s on the reference station. That is its decoder, the serial link and the host, and is
  not a result.

**Bounds and deviations.**

- One run, one evening, three to six groups per station; 104.7 MHz rests on one group on our side.
- The radio streams in a different line format from the one the registration assumed, and starts only when sent one
  character; it was tuned over USB, not by hand.
- The radio's host had been booted 27 minutes before the run.

**What this changes.** The seconds-to-hours errors in these stations' clock time are reproduced by a receiver that shares
nothing with ours, to about a tenth of a second on four stations. They are the stations' errors, not our decoder's.

