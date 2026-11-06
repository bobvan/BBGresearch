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

Registration, two amendments, decoder and capture copies, census, per-window outputs: `NOTES/rds-ct-20261105/`
(registration sha256 7fa27fba…, registered 2026-11-06 00:29:48Z). Raw (cleaned 2026-11-06 under the usual policy): a sample is kept on gt in ~/survey_rds_data/, with every sidecar
and three IQ files (the clean 101.0 and 91.0 windows, plus one failed-gate 101.0 window as the dropped-sample
example), listed with sha256 in `NOTES/rds-ct-20261105/RAW_SAMPLE_KEPT.sha256`. The other 15 IQ files were deleted
after being verified identical on gt and TimeHat; their checksums remain in `SHA256SUMS.gt`.
