# FM RDS Clock Time (group 4A) vs UTC: survey of every receivable station. Registered BEFORE capture.
Bob, 2026-11-05: a spectrum survey should be comprehensive, so get time from FM (and later ATSC PSIP) and document the
observed inaccuracy. Spec (NRSC-4-B): the minute edge within ±0.1 s of the END of the CT group.
## Capture (rdscap.py, sha in SHA256)
TimeHat, rtl-BBG1 (radiolock held for the whole run), 1.14 m VHF dipole (as in place since 10-29), 2.4 MS/s, tuner gain
19.7 dB manual, AGC off. Ten 2.4 MHz windows centred 89.0, 91.0 … 107.0 MHz, 185 s each, so every 200 kHz channel
88.1–107.9 MHz is inside ±0.95 MHz of some centre, and each window spans ≥ 3 minute edges. Host time: systemd-timesyncd
(status recorded before and after each window).
## Decode (rdsct.py, selftest passing: synthetic CT errors +40/−70 ms recovered to the injected 4 ms latency floor ± 0.3 ms)
Per 200 kHz channel in each window: pilot-locked RDS demodulation, block sync by checkword, every group 4A version A.
## Per group: e = (time the CT group ends at our antenna) − (the UTC minute it names)
Our timing uncertainty u per group = abs(timesyncd offset) + timesyncd jitter + 10 ms (USB-latency floor, a LATE bias of
unknown size ≤ 10 ms, plus the line fit). Propagation delay (< 0.5 ms) is not subtracted.
## Per station, reported (descriptive, every station with a pilot):
- CT PRESENT if ≥ 1 valid 4A group is decoded; otherwise ABSENT with the number of other RDS groups decoded (0 groups =
  NO RDS DECODED, which is not the same as "no RDS": bounded by our SNR).
- For CT PRESENT: median e and the range over its groups; local-offset field; date correct (MJD = UTC date at the group).
- Class:
  - WITHIN SPEC iff abs(median e) + u ≤ 0.1 s;
  - OUT OF SPEC iff abs(median e) − u > 0.1 s;
  - otherwise MARGINAL.
  - WRONG TIME if abs(e) > 30 s (wrong minute or hour); WRONG DATE if the MJD ≠ the UTC date; and a local offset other
    than −6.0 h (CST since 11-01) is recorded as is.
- Also: the fraction of stations with a pilot that carry CT.
Not claimed: a station's typical behaviour beyond the 3 minutes observed. Bound: one site, one antenna, one afternoon.
