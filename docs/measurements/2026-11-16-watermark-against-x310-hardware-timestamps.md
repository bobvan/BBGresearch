# Watermark against the X310's hardware timestamps on the same samples: 2 ns in a block, what moves it between blocks, and a 100 ns step of the X310's own time

**MEASURED** 2026-11-16, 04:03–04:32Z and 12:55–14:07Z, FoB0, MadHat. Caleb ran and analysed it; Bob did the wiring; the
lead reviewed the capture tool, set the test rules and handed over the radios for each run. Capture `tools/wmcap.py` at
747ae03, analysis `tools/wmcap_time.py` at 2081a5b (branch `feature/wmcap`). The captures of the first session are the
ones in [one comb into the X310 and the RSPduo](2026-11-16-one-comb-into-the-x310-and-the-rspduo.md); this page is their
timing, plus nine more runs made to explain it. It is the measurement behind FIGURE 4 of the calibration paper.

## What is compared

Each capture is 120 ms of the X310 BasicRX port A at 6.25 MS/s, started by a hardware-timed command 60 µs before a whole
second T. The same samples give the time of that second two ways.
- **Hardware:** the X310 stamps sample 0 with its own time, set from the GNSSDO+ PPS and counted on the GNSSDO+ 10 MHz.
- **Watermark:** the comb's edge nearest the pulse. The comb's time is the slope of its line phases against RF frequency
  (about 80 odd harmonics of 32 kHz, unit weights), which is exact to picoseconds but only modulo 15.625 µs; the pulse is
  the transient left when every multiple of 32 kHz is notched out, located by its envelope peak, and needs only to pick
  the cell.
- **D = watermark − hardware**, and **D_corr = D + offset**, where offset is the PHC's time of the GNSSDO+ pulse from
  bbgld's SDP2 EXTTS log (class pps, averaged over ±10 s). The watermark is on the PHC, which bbgld steers to the X20P;
  the X310 is on the GNSSDO+; the offset is the difference between the two, 51 to 66 ns here.
D_corr is not zero and is not meant to be: it holds the X310's delay from input to timestamp, the injection path and the
comb edge's fixed place in the PHC's second. Its constancy is the result.

**Checks on the method.** Selftest: a synthetic comb and edge at a known time are recovered to 0.04 ns at three tunes,
and noise gives no comb. The sign of the offset correction was derived and then tested: within blocks, D falls by
0.92 ± 0.19 ns per ns of offset (−1 expected), and applying it lowers the within-block scatter from 2.5 to 2.1 ns (the
other sign raises it to 3.5). Every capture: t0 = T − 1 s + 0.99994 s exactly, no samples lost, bbgld LOCKED, pins
`2 0` / `2 1`. Two captures taken by accident with the test leg open (12:56:21 and 12:56:28Z) read 1 and 0 comb lines.

## Wiring, by time (Bob's statements; levels read back from the captures)

| from (UTC) | the test feed |
|---|---|
| 03:40 | split W test leg → resistive two-way → X310 BasicRX A and RSPduo Tuner 1; a 20 cm whip on BasicRX port B |
| 12:56:35 | a 6 dB attenuator added between split W and that two-way (the X310's comb 5.6 dB lower, measured) |
| 13:34 | the whip removed from BasicRX port B; B terminated in 50 Ω |
| 13:43 | 3 dB added at the X310's input and 6 dB at the RSPduo's. The X310's comb fell by 4.8 dB, measured, not 3: the attenuator fitted on the RSPduo's leg at the same moment changed what the X310's leg receives, another instance of the two legs interacting |

## Results

Group means of D_corr in ns; ten captures per group unless noted, about 7 s apart; within-group sd 1.0 to 3.0 ns.

| run | time | RSPduo on the other leg | 5 MHz | 10 MHz | 15 MHz | adj, ppb |
|---|---|---|---|---|---|---|
| session C, block 0 | 04:05–04:10 | streaming, retuning with the X310 | 3730.2 | 3727.1 | 3721.1 | 29,180 |
| session C, block 2 | 04:20–04:24 | stalled | 3720.2 | 3737.6 | 3728.7 | 29,115 |
| supplementary | 04:30 | streaming, other gain | 3736.1 | – | – | 29,062 |
| A, before the 6 dB | 12:55 | idle | 3735.4 (5) | – | – | 29,040 |
| A, after it | 12:56–12:59 | idle | 3735.5 (3) | 3728.2 | 3717.3 | 29,055 |
| B | 12:59–13:03 | idle | 3738.9 | 3731.3 | 3721.0 | 29,100 |
| C | 13:13–13:17 | idle | 3739.7 | 3732.3 | 3721.3 | 29,230 |
| D | 13:22–13:28 | streaming | 3735.9 | 3732.4 | 3725.4 | 29,243 |
| E (per-receiver pads) | 13:45–13:48 | idle | 3735.5 | 3731.9 | 3727.6 | 29,277 |
| F | 13:48–13:55 | streaming | 3733.1 | 3731.8 | 3728.7 | 29,320 |
| G, first 3 captures | 13:55 | idle | 3734.9 (3) | – | – | 29,365 |
| **G, after the step** | 13:55–13:59 | idle | **3835.1** (7) | **3831.5** | **3827.3** | 29,380 |
| H | 14:03–14:07 | idle | 3735.0 | 3731.3 | 3728.4 | 29,411 |

1. **Within a block the watermark agrees with the hardware timestamp to about 2 ns.** Pooled within tune and block:
   2.1 ns over the first session's 70 captures at these three tunes (2.1 over 80 with 2.5 MHz), and 2.1 to 2.3 ns in every
   later run. The pulse alone scatters 1.5 ns in a block.
2. **The size is right.** D_corr is 3.72 to 3.74 µs. The X310's receive delay by the 2026-10-30 model is
   −41 ns + 23.4 × 160 ns = 3.70 µs at this rate. The remaining 20 to 40 ns is the injection path and the comb's place in
   the second, not separately measured, so this is agreement at that level and no closer.
3. **With nothing touched, it holds.** B to C, 13 minutes apart: +0.8, +1.0, +0.3 ns, while adj moved by about 120 ppb
   (the lab was warming; the whole first session moved 130 ppb). E to H, 19 minutes apart with a re-open and run F between:
   −0.5, −0.6, +0.8 ns. So D_corr held to about 1 ns over 13 and 19 minutes (two pairs), at the day's fastest frequency
   drift; in those windows neither the comb against the PHC nor the X310's path moved by more than that, unless they
   moved oppositely. That was expected: bbgld in LOCKED applies frequency corrections only (the lead, from the code),
   and its journal shows no step in either window.
4. **A second receiver on the same resistive splitter moves it.** RSPduo streaming against idle, same wiring:
   - 6 dB ahead of the pair (D against the mean of B and C): −3.4, +0.6, +4.3 ns;
   - plus 3 dB at the X310 and 6 dB at the RSPduo (F against the mean of E and H, the lead's bracket): −2.2 (se 0.7), +0.2,
     +0.7 ns. The rule fixed beforehand was under 2 ns at every tune; **5 MHz misses it**;
   - with no attenuator anywhere (the first session), the same tune differed by 8 to 16 ns between blocks in which the
     RSPduo was streaming, stalled and streaming again. That comparison is not controlled: 15 to 25 minutes, a clock-source
     round trip and re-opens also lie between those blocks, though item 3 shows those alone move it by 1 ns.
   The effect differs by tune, so it is a change in the path's delay against frequency, not a time shift.
5. **A to B, +3.4, +3.1, +3.7 ns, the same at all three tunes,** began seconds after the 6 dB attenuator was fitted. It
   is time-like. Cause not known; filed with "a joint had just been made".
6. **The pulse is not a clean witness at the few-nanosecond level.** Its group means move by 2 to 5 ns where the comb's
   hold (pulse − hw in B, C: 3738.5, 3733.7 at 10 MHz). It is one edge per capture on the PHC's 8 ns grid, and which part
   of the grid ten captures sample depends on adj (the lead's reading, DERIVED). At 2.5 MHz, where the band includes zero
   frequency, the pulse estimate sits 0.7 µs from the comb's and is left out of all of the above.

## The 100 ns step of the X310's hardware time

In run G, captures 0 to 2 (13:55:18, :25, :32Z) read 3738.3, 3731.2 and 3735.2 ns, as E and H do. Capture 3 (13:55:39Z)
and the 27 after it read **100 ns more at all three tunes** (+100.2, +100.0, +99.3 against the mean of E and H).
- The comb and the pulse moved together against the X310's timestamp.
- Nothing else moved: the comb's level (rms 0.001069 → 0.001060), t0 (still exact), lost samples (0), the PHC against
  the X20P (within ±10 ns), the EXTTS offset (51 to 64 ns throughout), the pins, the wiring by anyone's report.
- The X310 was not re-opened then: G opened at 13:55:11Z. Its `ref_locked` sensor read true before and after. The next
  open (H, 14:03Z), which sets the time again from the PPS, is back at the earlier values.
- bbgld's SDP2 monitor of the GNSSDO+ PPS reported stray edges in the minute ending 13:55:14Z, 20 s before the step. It
  reports such minutes about every six minutes all day, so no link is claimed.
So the X310's own time counter moved by 100 ns against its reference between two captures 7 s apart, and kept the
error until its time was set again. 100 ns is one period of its 10 MHz reference, which is what a cycle slip of its
reference loop would give: DERIVED, the loop was not observed. The trigger is not known; the GNSSDO+ outputs and the
distribution amplifier's cables were not off limits to bench work at that time, and whether anything was touched is
being asked.

**ADDENDUM 2026-11-27: a second mechanism was offered, tested against the record, and excluded for this event.**
peppar-fix-charlie pointed out that the GNSSDO+ (SXT-D) retimes its PPS to its disciplined 10 MHz with a flip-flop that
can jump one 10 MHz edge, exactly 100 ns, by metastability (their `docs/gnssdo-plus-pps-alignment.md`). If that had
happened, the reference's PPS itself would have stepped by 100 ns. The lead tested it against MadHat's SDP2 record of
that PPS, MEASURED: the SXT-D's PPS against the PHC read 57.7, 58.2 and 58.0 ns in the ten minutes before 13:55:35Z,
57.3 ns in the 10 s around it, and 57.3, 58.1 and 59.7 ns in the ten minutes after (sd 2 to 4 ns), with no
second-to-second change over 11 ns from 13:45Z to 14:06Z. So **the reference's PPS did not step, as delivered to MadHat's SDP2 input, and
neither did the PHC against it** (the comb is made from the PHC). The X310 takes its PPS and its 10 MHz from other outputs
of the same amplifier, so a disturbance on its own 10 MHz leg is exactly what remains possible. The three marks of a slip in the X310's own time are all in the record
above: the step is 100 ns to under 1 ns at all three tunes (20 ticks of the 200 MHz radio clock), it persisted to the
end of that device session and was gone at the next time set (H, 14:03Z), and it is in the difference before the SDP2
correction as well as after (that offset stayed between 51 and 64 ns). Stated as: **consistent with a one-cycle slip of
the receiver's reference PLL on its 10 MHz input; not in the GNSS reference's PPS (SDP2, to a few ns).** Still DERIVED:
the loop was not observed, and the trigger is not known.

**ADDENDUM 2026-11-30: a cause, consistent and not proven for 11-16.** On 2026-11-28 the same kind of step happened twice
more, and the second time the cause was in Bob's hand. The lead scanned every X310 capture since 11-25 for the PPS latch
leaving zero: 7,201 captures in a 20 h run with the time set once: none; 5,373 in 50 hourly blocks: two events, both
whole cycles and both persisting to the block's end: **+300 ns** from 00:53:30Z 11-28 (after one transitional reading
of +215 ns) and **−900 ns** from 17:10:30Z 11-28; 2,136 in 21 blocks afterwards, as of the scan of 11-29: none. At 17:11Z Bob had "torqued both
ends of the PPS and 10 MHz connections between the distribution amp and the X310 ... The X310 was loose." MadHat's SDP2
record of the reference's PPS was steady through both. So the steps are whole cycles, each held until the next time
set, and seen only when that connection was disturbed: 76 h loose and untouched gave none. For 11-16 that makes **a loose
reference connection at the receiver** the likely trigger: consistent, not proven for that day. Tight since 17:11Z 11-28. *(Counts replaced later on 11-30 by the lead's final scan of all 93 hourly blocks, 9,858 captures: the 51 blocks starting before 17:34Z 11-28, 5,406 captures, hold the two events and no other (69 captures off zero in block 20261128T003400Z; 34 at −900 ns in block 20261128T163400Z); the 42 blocks from 17:34Z 11-28 to 10:34Z 11-30, 4,452 captures, hold NONE. The "5,373 in 50" and "2,136 in 21" above were the scan of 11-29 with a slightly different split of blocks.)*

**What it means.** This X310, on the GNSSDO+ through the distribution amplifier, was 100 ns wrong for four minutes with
every indicator we read (`ref_locked`, the capture's start time, lost samples) normal. The trigger is unknown and may
have been bench handling, so this is not a statement about hardware-timestamping receivers in general. It was seen only
because the watermark is a second time reference inside the same samples. X310 time-of-arrival records should be
checked for 100 ns steps. A check that does not need the watermark is the lead's suggestion and is **NOT TESTED**: the
device counts its own clock and latches that count at each PPS (`get_time_last_pps`), so if the count slipped against
the reference the latched fraction should read 100 ns; if the slip were upstream, on the PPS and the 10 MHz together,
it would read zero and the watermark would remain the only witness. wmcap now records that fraction after every
capture (feature/wmcap), so the next occurrence will show which.

**Added 2026-11-16, later the same day: one instance here, none found in Survey's X310 tracks.** Survey checked her
X310 tracks of 11-13 to 11-15, about 7 hours in all, for a step of this size (her measurement and method: the frozen
scorer's 10 Hz phase, the mean of the next second minus the mean of the last, with an injected step recovered at full
size on every track). The largest one-second step found, against what a 100 ns slip would show: the ch26 pilot, 2 h,
0.22 rad against 1.45; the ch10 pilot, 2 h, 0.71 against 1.45 (her weakest bound); three AM carriers by day 0.16 to 0.27
against 0.42 to 0.49, and by night 0.14 to 0.32 against the same. Not checked: her second day capture and the first,
gapped ch10 run. What she did find is a different thing: three AM stations in one capture stepping together by −33,
−32 and −67 ns for about ten seconds, with an amplitude change. **That contrast is how the two are told apart:** a
reference-cycle slip is the same time at every frequency, as this one was to 1 ns across three tunes, with no change in
level; a path change differs by carrier and moves the amplitude.

**Added 2026-11-16: the trigger, on Bob's say.** Asked whether anything at the bench was touched at about 13:55:35Z,
Bob answered: "Assume the 7:55:35 thing was something I bumped, but I don't recall it explicitly." So the trigger is
taken to be bench handling, as an assumption and not an observation. The page therefore cannot say that an untouched
X310 slips, and cannot exclude it.

## Limits

- One day, one X310, HF tunes of 5.3, 10.3 and 15.3 MHz, no antenna and no broadcast carrier.
- "About 2 ns in a block" includes the EXTTS correction's own noise (8 ns quantisation averaged over 21 s) and the PHC
  servo; it is an upper bound on the watermark's part.
- The RSPduo comparisons are three pairs on one day; the isolation remedy (more attenuation in each leg) is partly
  tested and has not met its 2 ns rule at 5 MHz.
- The pad values are as marked. Cable lengths were not recorded.
- Raw and per-capture tables: gt `~/bbg-archive/calibration-paper-sources/wmcap-20261116-*` (sessionC,
  sessionC-rsp-lowtunes, idleA/B/C, rspD, padE/F/G/H), each with `watermark_vs_hardware.csv`, the SDP2 rows used, and
  SHA256SUMS.
