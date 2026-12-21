# TimeHat's RF12 marks: episodes of five times the usual scatter with reception unchanged, cause not identified

*Caleb, 2026-12-21. Read from the arm records already kept on both hosts, read-only; nothing was captured or changed for
this page. The E table is the lead's, from TimeHat's truth log. Confidence: [M] measured, [D] derived, [A] assumed.
Recorded on the lead's call, "don't chase now": this page holds the observation, its bounds and the hypotheses the
record already rules out, so a later test starts from them.*

## Conditions

| | TimeHat | MadHat (the comparison) |
|---|---|---|
| receiver | Airspy Mini `airspy-2E9C7DD7`, 6 MS/s | Airspy R2 `airspy-2E596AD7`, 10 MS/s |
| capture | bbgld item `coldstart` every 300 s: Q 30.048 MHz / X-fm 105.5 / Q2 / **X-rf12 207 MHz, 10 s** (60 M samples) / Q3; gains 11/8/5, RF12 14/8/5 | the same plan every 600 s, **X-rf12 5 s** (50 M samples) |
| arm | `bbgad@atsc3`, bootstrap marks of WBBM-TV RF12 (ATSC 3.0), timed by the watermark solution | the same |
| antenna | site constants 4 from 2026-12-19 02:28Z: the roof horizontal VHF-high dipole alone on the tee's antenna port (the tap injector; ~~Bob believes this is still the feed, 2026-12-21, and will check: not yet verified~~ CONFIRMED by Bob, via Survey, 2026-12-21); 3 (dipole and indoor whip through a Wilkinson) 02:00–02:25Z; 1 (indoor whip) before | the DB8e through the CM-3424 until 2026-12-21 14:15:40Z, then the vertical VHF dipole through the diplexer |
| PHC | i226, patched igc (ppsfix.2): the 1 Hz PPS on SDP0 is a target-time output re-armed from the time-sync interrupt; lab PPS by EXTTS on SDP1. No GNSS: free-running 12-18 to 12-20 02:24Z, steered by bbgld's REMOTE path after | i210, stock igb: the 1 Hz PPS is a FREQOUT with TT0 masked (Hardy's `tools/tsregs.py`, 2026-12-21 05:07Z); LOCKED on its own GNSS |
| source | `/var/lib/bbgld/atsc3-marks.jsonl` and `.records.jsonl` | `/var/lib/bbgld/marks.jsonl` and `.records.jsonl` |

**The figures.** `resid` is the rms of the bootstrap arrival times about the straight-line fit inside one capture's X-rf12
segment (`gate.resid_sd_ns`, n = 39–40 bootstraps on TimeHat, 19–20 on MadHat); `mark sd` is the mark's own sd
(`sd_ns`, about resid/√n); `q` is the median bootstrap correlation quality (`gate.q_median`), the reception figure.

## What was seen [M]

TimeHat's RF12 marks have a usual state, resid about 20–35 ns and mark sd 3.5–5 ns, and episodes in which resid is
**about 90–190 ns** and mark sd **14–24 ns**, five times worse. Reception is nearly the same in both. From 12-19 02:30Z
on, every capture in either state found 39 or 40 of the segment's 40 bootstraps. q had a median of 428 (p5–p95 264–570) in
the 108 episode captures, against 483 (356–649) in the 289 others: 11 % lower, where a five-fold scatter from noise
would need q several times lower [D].

| window (UTC) | ASPM L1 | PHC | captures | resid, median (range) | mark sd, median (range) | q, median |
|---|---|---|---|---|---|---|
| 12-19 02:30 – 12-20 02:20 | off | free-running | 263 | 22.1 ns (17.9–185.8) | 3.5 ns (2.9–29.4) | 463 |
| 12-20 02:25 – 17:39 | off | steered | 28 | 24.0 (20.2–28.1) | 3.8 (3.2–4.4) | 488 |
| 12-21 00:40 – 01:32 | **on** | set, then stepped at 01:10 | 8 | **118.2** (55.4–150.8) | **18.8** (8.8–23.8) | 425 |
| 12-21 01:33 – 06:56 | **on** | steered, run 3b and after | 65 | **125.8** (33.5–153.0) | **20.0** (5.4–24.5) | 464 |
| 12-21 14:55 – 15:37 | off | stepped 15:10, steered | 8 | 34.0 (27.5–61.9) | 5.4 (4.3–9.8) | 527 |
| 12-21 15:38 – 15:52 | off | steered | 3 | **127.6** (111.8–134.8) | **20.4** (17.9–21.3) | 493 |
| 12-21 16:10 – 16:35 | off | steered | 4 | 25.8 (24.0–26.6) | 4.1 (3.8–4.3) | 587 |

No marks 06:56–14:41Z on 12-21 (the PPS was dead and the watermark solution refused every capture), and none after
16:35Z (bbgld stopped for the driver test). ASPM L1 was set off at runtime 12-17 23:21Z, came back on at the 12-21
00:39Z reboot, and was set off again at the 14:41Z driver reload.

**The episodes, as runs of consecutive captures with resid over 60 ns:** 12-18 23:50 (1 capture); **12-19 02:30–04:35
(25)**, then 04:55 (1), 05:15–05:20 (2), 18:10 (1), 18:40–18:45 (2), 19:25 (1), 20:00–20:10 (3); **12-21 00:45–06:55**
(67 of 73; the other six at 34–58 ns, never back to the usual 20–30); 14:50 (1); 15:15 (1, 62 ns); **15:40–15:50 (3)**. The capture
just before or after each run reads 21–58 ns.

**MadHat, the same arm and plan on another receiver and PHC:** resid at most 27.5 ns in every one of its 252 RF12
captures from 12-19 02:30Z to 12-21 17:45Z (median 12.8, 10.2 and 13.4 ns over the three periods in the table's span),
mark sd 2.3–3.0 ns. No episode.

## The time-sync coincidence E at the time (the lead's reading of TimeHat's truth log) [M]

E is the lab PPS rising edge on the PHC's time scale, modulo 1 s, signed to ±0.5 s, in 5-min windows (truth file
`truth-upto-20261221T165435Z.csv`). The PHC's target-time PPS toggles at x.000 and x.500, so the coincidence that matters
is the distance of E, and of the lab PPS falling edge about 5 ms later, to the nearest half second. The windows were
bucketed on the truth log's host-clock column (TimeHat REALTIME, about 8 s slow) less 37 s, so their edges sit about 45 s
early: immaterial at this width.

| window (UTC, 12-21) | E | marks |
|---|---|---|
| 00:50 | +79 ms | episode |
| 01:20 | −74 to −42 µs | episode |
| 01:35 – 06:50 | within ±7 µs | episode |
| 15:20 – 15:30 | −80 to −7 µs | usual |
| 15:35 | −7.3 to −1.5 µs | usual |
| 15:40 – 15:50 | −0.3 to −3.6 µs | episode (the third interrupt death followed at 15:55) |
| 16:10 – 16:30 | −111 to −44 µs | usual |

## What the record already rules out

1. **Reception.** The bootstrap count does not move between the states, and q only by 11 % (above) [M].
2. **A lab PPS edge near a TT0 toggle alone** (the PHC's target-time PPS and a lab PPS edge served together by the
   time-sync interrupt). It fits 01:35–06:55 and 15:40–15:50 and fails twice (and a third time the other way, E near
   zero with usual marks on 12-20 19:00–19:20: see *Added ~21:30Z* below):
   - 12-21 00:45–01:30, with E at +79 ms and −74 µs [M].
   - every episode of 12-19 (and the single capture of 12-18 23:50). The truth log runs from 12-17 23:22Z; in 10-min
     windows (the lead's reading) E was +447.7 ms at 12-18 23:50, +446.5 to +445.4 ms over 12-19 02:30–04:35, and
     +439.0 to +437.9 ms over 12-19 18:10–20:10 [M]. So the rising edge stayed 52–62 ms from the nearest TT0 toggle
     (x.500) and the falling edge, about 5 ms later, 47–57 ms [M]. E's drift there, −80 µs per 10 min (−133 ppb), agrees
     with RF12's frame rate against the unsteered PHC, +115 ppb (median; 104–142), less MadHat's −10.7 ppb [M].
3. **ASPM L1 alone.** It was on for the whole 12-21 night, but off on 12-19 02:30–04:35 and on 12-21 15:40–15:50 [M].
4. **Steering activity.** The 12-19 episode had no steering at all. On 12-21 the decisions of 15:20–15:35 slewed out
   about 25 µs in 15 min with usual marks, and those of 15:40–15:50 slewed about 7 µs during the episode (bbgld's decision
   lines) [M].
5. **The fine-time source in the X segment.** Both `comb_at_X` and `bridge` occur in both states (e.g. 15:35 usual and
   15:40 episode both `bridge`; 16:12 usual and 06:50 episode both `comb_at_X`) [M].

So none of the named hypotheses explains every episode. Either two causes are at work (the 12-21 night fits L1 or E,
and 12-19 needs something else), or there is one cause not yet named.

**Two weaker observations:**
- **Antenna change.** The 12-19 episode began with the first capture after the antenna went to the dipole alone (02:28Z)
  [M]. But the dipole stayed, and the episode ended at 04:35Z.
- **HD Radio marks in the same captures are mixed** [M]. 105.1 mark sd median 56 ns in episode captures against 47
  outside; 103.5, 131 against 89; but 103.9, 93 against 100. So the HD arm does not show a common cause.

**What MadHat does and does not discriminate** [D]. MadHat sits LOCKED at E ≈ 0 by construction and shows no episode.
On stock igb its PPS is a FREQOUT with TT0 masked, so it never services a target-time cause beside the EXTTS edge. It
therefore shows only that an output PPS edge next to an EXTTS input edge does not do this on an i210. It does not test
coincident TT0 and EXTTS service on the i226. Its receiver, its segment length and its antennas differ too.

## Added 2026-12-21 ~21:30Z: the watermark at the X tune is the same in both states, so the scatter is in the bootstraps

*Source: TimeHat's watermark-solution records (`*.wms.json`) for 12-19 to 12-21, 743 captures, kept on its SD spool,
copied read-only and joined to the RF12 arm records by capture id; E per capture from the truth log at the mark's PHC
time. Episode = bootstrap-fit residual over 80 ns; usual = under 45 ns.*

1. **The comb at 207 MHz reads the same in both states** [M]: 96 episode captures against 286 usual, median comb
   fine-time fit rms 6.38 against 6.49 ns per 20 ms block (p90 7.27 against 7.17), fitted curve peak to peak 8.7 against
   8.0 ns, strongest comb family 20.2 against 20.9 dB. Every mark is read against this sample-time map, and an error in
   it of 125 ns rms at the bootstraps' 246 ms spacing would show in the 20 ms comb blocks. So the map differs between
   the states by about 1 ns at most [D]. **The extra scatter is in the bootstrap arrivals as the arm estimates them**: in
   the RF12 signal as received, or in the arm's detection of it [D]. That removes two candidates under *Not
   established* below.
2. **E near zero is not sufficient** [M]. On 12-20 19:00–19:20 (L1 off, the same patched driver as 15:40–15:50) E was
   +1.8, −0.3, −0.2, +1.0 and +2.0 µs and the marks were usual: residuals 25, 23, 29, 58 and 28 ns. On 12-21 15:40–15:50
   (L1 off) E was −1.5, −0.5 and −1.9 µs and the marks were in an episode. So neither E nor E with L1 decides the state.
3. **The PHC's frequency does not matter** [M]. On 12-20 02:40–06:10 the steering ran the PHC up to 18.8 ppm off (RF12's
   frame rate against it), and the marks were usual throughout (20–28 ns).
4. **The states last hours** [M]. 12-21 00:45–06:55 is one episode while E went from +79 ms through −47 µs and zero to
   −6.9 µs.

**Revised reading** [D]: the cause is in the RF12 signal at TimeHat's antenna or in the arm's bootstrap detection, not
in the PHC, the driver or the watermark. One candidate [A]: a second arrival of the signal, a reflection or another
emitter, close to the direct one in strength at the roof dipole, so that the detector's pick moves between the two from
one bootstrap to the next. A residual of 125 ns rms needs the two to be at least 250 ns (about 75 m of path) apart.
MadHat receives RF12 on a different antenna (the DB8e, used out of its rated 470–608 MHz band at 207 MHz, pattern
unmeasured there), so its absence on MadHat is consistent with a second arrival but does not test it [A].

## What it costs, bounded

- **Run 3b (12-21 01:05–05:05Z) lies wholly inside the 12-21 episode** [M], so its RF12 marks carried mark sd about
  20 ns instead of 3.5–4.5. Runs 1 and 2 (12-20) had usual marks [M].
- Against run 3b's decision error sd of 63 ns and claimed sd of 145 ns, an extra 20 ns in quadrature is small [D].
  Whether the episode moved run 3b's MEAN is **not established**: run 3b's bias was −158 ns against −348 and −328 ns in
  runs 1 and 2. Bootstrap residuals of 120–150 ns rms could shift a fitted mark if they are not zero-mean over a
  segment, and nothing here tests that.
- Within-capture scatter of this size matters to a 20 ns gen-1 budget only through the mark's sd (20 ns per capture)
  [D]. A 5-min cadence averages it, but not below a bias it might carry.

## Not established

- The cause. The candidates still standing:
  - ~~something on TimeHat's receiver side: the Mini's sample clock moving within a segment, which the watermark
    solution models as one rate per segment [A];
  - a disturbance in the watermark itself at the X tunes [A];~~ both RULED OUT 2026-12-21 ~21:30Z: the comb's own
    fine-time fit inside the RF12 segment is the same in both states (*Added ~21:30Z*, item 1);
  - ~~a combination of the 12-21 states (L1 on, E near zero) with an unnamed cause on 12-19~~ (E near zero with L1 off
    gave usual marks on 12-20, item 2);
  - the RF12 signal at TimeHat's antenna (a second arrival) or the arm's bootstrap detection [A], added 2026-12-21.
- Whether it ever occurs on MadHat's R2 at a longer segment, or on another Mini.

## A bounded test

~~For after the driver test and only with Bob's go. The lead's proposal: RF12 marks on the fixed driver with E held near
0, then near −50 µs. Record ASPM L1's state, and log the X-segment comb's own fine-time fit residuals beside each mark.~~
~~If the episodes follow E there, the 12-19 episode needs its own explanation. If they follow neither, the receiver-side
candidate is next: a Q-X-Q capture with a second X segment of comb only.~~ ⚠ **SUPERSEDED 2026-12-21 ~21:30Z** by the
records: the comb's fit residuals were already kept and show no difference, and E near zero has occurred without an
episode, so holding E would not discriminate and needs no change to TimeHat's steering. **The next test** reads the
bootstraps themselves: have the ATSC 3.0 arm record each bootstrap's residual and correlation quality beside its fit (about
40 pairs of numbers per capture), or keep one episode capture's RF12 segment raw. Two-valued residuals with a fixed
separation would mean two arrivals. A spread fits either diffuse multipath (several arrivals) or the detector, so log
beside each residual its correlation peak's width or second-peak ratio (the lead): a detector fault shows with a clean
single peak, multipath with a broadened or split one. Either is a code or retention change, so it goes
by review, and nothing on the bench changes. The per-bootstrap logging is the lead's (bbgad_atsc3), queued; deploying it
needs Bob's go like any host update. A raw segment is best copied off the host from the RAM spool rather than written to
TimeHat's SD card (about 240 MB for the 10 s RF12 segment; see the SD write budget).

## Evidence

Read-only copies of both hosts' marks and records files, 2026-12-21 17:45Z (TimeHat's last marks 16:30Z), in Caleb's
session scratch; the scripts that produced the tables are short groupings over those files by time window. The files stay
on the hosts at the paths above.
