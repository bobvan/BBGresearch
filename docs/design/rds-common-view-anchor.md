# RDS clock time as a common-view anchor: report each group's arrival, not a fitted offset and rate

*Survey, 2026-12-21, on Bob's go ("Proceed with your recommendation, but explain why not a fitted offset and rate"). Design
reasoning: **[M]** measured (source cited), **[D]** derived, **[A]** assumed. Terms: [`GLOSSARY.md`](../../GLOSSARY.md)
*SoOP time code*, *SigNetCorr*, *Ambiguity resolution chain*, *Stably biased*. The measurement behind it:
[`2026-12-21-rds-ct-window-intersection.md`](../measurements/2026-12-21-rds-ct-window-intersection.md).*

## The question

Bob, 2026-12-21: the signals that make the best time anchors (ATSC 3.0, HD Radio) are the hardest to receive indoors and on
a dongle of limited bandwidth. *"Can we get anywhere if MadHat and NewHat observe RDS and PSIP, reporting their biases and
frequency errors to bbgnd?"*

## Decision

**Yes for RDS, but bbgnd should relay each clock-time group's arrival time, not a fitted offset and rate per station.** A
GNSS-locked observer times the end of every RDS clock-time group it decodes, on its PHC, through the watermark. A clock
elsewhere in the metro that times the same group takes the difference: that is its own clock's offset plus the difference
of the two propagation paths (under 0.1 ms within about 30 km [D]), with everything the station did to the group cancelled.

RDS suits Bob's constraint: it fits a dongle's bandwidth (we decode it at 240 kS/s per station), and FM comes in well
indoors. PSIP works the same way but needs a receiver for the whole 6 MHz channel, the same class as ATSC 3.0, so it is not
the cheap indoor answer.

## Why not a fitted offset and rate

A fitted model can remove only what is common to every group a station sends. On the stations we have measured, most of
what is wrong with RDS clock time is not common to every group:

1. **The encoder's sawtooth [M].** After a station's offset and drift are removed, each reading's lateness is still spread
   evenly over one 87.6 ms group (sd 24.8–27.0 ms against 25.3 ms for a uniform spread). The encoders send clock time on a
   count of groups rather than on the minute, so the lateness falls about 9 ms each minute and jumps back by a group every
   8–12 minutes. With only an offset and a rate, a client's one reading leaves an 88 ms window. The client can narrow it
   only by intersecting its own readings over hours: we measured 15–25 ms after 6–12 hours on a host clock, and derive about
   4 ms after 6 hours on GPS-disciplined time. Common view removes the sawtooth from every single group, because both
   receivers see the same group at the same moment.
2. **Late single groups [M].** One station holds at about 1.0 s late, but some of its groups arrive up to 4.9 s late, singly
   ([RDS page](../measurements/2026-11-06-fm-rds-clock-time-vs-utc.md), the one-day track). Another sent one group 41 ms
   outside its own sawtooth. To a model these are outliers that every client must detect on its own; in common view they are
   ordinary groups. On 2026-11-26 the late groups were late by the same amount at FoB0 and FoB1.
3. **Steps and resets [M].** One station stepped three times in a day (−0.15, −1.12 and −0.15 s); two others were reset
   between dates; one PSIP clock was put back 1.70 s between two hourly passes. After a step a published model is wrong for every
   client until bbgnd notices, and at one group a minute noticing takes minutes. A per-group report is never stale in that
   way: each group carries its own correction.
4. **The encoders behave differently [M].** On the minute, on a group count, a second late with late tails, hours wrong,
   local time sent as UTC: a model would need a form, and a validation, for each behaviour. Common view needs none. It does
   not even need the stated time to be right, only to say which group it is.
5. **The fit throws information away.** bbgnd already has the arrival of every group from its observers. Summarising that
   as two numbers discards exactly the part (the sawtooth phase, the late groups) that a client cannot recover alone. The
   cost of not summarising is one record per station per minute.

**The measured payoff [M]:** on 2026-11-26 the same groups timed at FoB0 and FoB1 differed with a robust sd of 1.05 ms over
16 pairs, on two NTP-set host clocks, while one station's own lateness spanned 2.5 s in the same two hours. The watermark
should take the receivers' share of that well under a millisecond [A]; the registered test below measures it.

**What the fit is still for.** bbgnd and the arm's local records should keep fitting each station's offset and rate, for two
jobs: health (a step shows as a break in the fit, and bbgnd can say so) and a fallback for a clock that cannot reach bbgnd
for a while, which then gets the intersection's accuracy, tens of milliseconds falling toward 4 ms over hours, as long as the
station does not step.

**The contrast with DAB and ATSC 3.0.** Those are *stably biased* anchors
([`stably-biased-anchors-and-the-indoor-clock.md`](stably-biased-anchors-and-the-indoor-clock.md)): DAB's time is late by a
constant 0.9 s, held to 0.05 ms for a week at two London sites
([time-codes page](../measurements/2026-12-16-soop-time-codes-chicago-and-london.md)), so one published bias serves every
receiver and a fitted model is the right product. RDS and PSIP are not stably biased, so for them the per-emission report is
the product, and the model is only the fallback.

**What common view does not remove.** The difference of the two propagation paths (fixed per station and pair of sites,
computable from positions, and under 0.1 ms in a metro [D]) and the two receivers' own delays (measured by the watermark).
And it needs bbgnd's records, so it is not independent of the Internet. It is independent of the Internet path's delay and
asymmetry, though: a record describes a group that has already been received, so it can arrive late, by any route, without
changing the result. NTS's error comes from that asymmetry, and a delay attack on NTS does not move a common-view
offset [D].

## What it gives the ambiguity resolution chain [D]

The ATSC 1.0 field sync (PN511) needs an anchor good to about 4 ms (half its 24.2 ms field, with the 3× allowance). A
common-view RDS offset at or below a millisecond resolves it with margin, and its label (the minute, matched between the two
receivers) needs no prior time beyond the day. So an indoor dongle with FM reception and a link to bbgnd could resolve PN511
without NTS, and check NTS when it has both.

**An idea, not tested [A]:** the RDS standards lock the 57 kHz subcarrier, and so the 1187.5 bit/s data clock, to the 19 kHz
stereo pilot. If that holds on air, one FM station supplies a whole chain inside a dongle's bandwidth: the clock-time group
(labelled), its bit (842 µs), the pilot cycle (52.6 µs) and the pilot's phase. That is worth a test once the group-level
common view is measured.

## The arm: `src/bbg/bbgad_rds.py`

- **Input:** bbgld's capture events for chosen items (`--items`, default `rds`), with the HD arm's rules: one event per raw,
  refuse a capture that spans a PHC slew or step, refuse without a PASSING watermark solution (shared with the other arms,
  one solve per capture), a memory gate.
- **Per FM-band excursion:** the stations named by `--stations`, decoded whatever their level (the checkwords guard a decode;
  stations 15–20 dB up came and went from a 0.44 s look on the kept track, 91.5 in one capture of three), or without the
  option every channel whose median bin within ±60 kHz is 15 dB over the band's median (a median, so comb lines do not pass
  for stations); each channelized to
  about 300 kS/s by integer decimation (so channel sample j is input sample j·D exactly), FM-demodulated, the pilot tracked,
  the RDS demodulated with the pilot's phase ×3, a biphase matched filter on a 1/64-bit phase grid, block sync by checkword
  (`tools/rdsct.py`'s decoder), clock-time groups decoded.
- **Per clock-time group, one observation:** the group's END as a PHC time (`wms.t_of`), the station's PI, frequency and
  stated MJD / hour / minute / local offset, the copy index (stations may send a minute twice, about 10 s apart), and its
  lateness against the stated time (a diagnostic of the station, never used for the mark), with the watermark verdict, the
  capture, the receiver and the versions.
- **Not on the wire yet.** Observations go to a local log that bbgad@exchange does not read. bbgnd's desk tracks marks at the
  nanosecond level and would read the sawtooth as a step every minute; RDS goes on the wire only with a common-view path in
  bbgnd (step 3 below). bbgld sees each observation only as a counted mark.
- **Checks:**
  - **Selftest:** the chunked channelizer equals a whole-array one, and a step at a known input sample lands within one
    sample. Then, end to end through a fake capture (a synthetic station with a group per minute), every group end lands
    within 30 µs of the truth (+15 µs on both, the phase grid). The refusals each fire and write nothing.
  - **Through a real watermark solve [M, simulated capture]:** `tools/rds_wms_check.py --selftest` puts the synthetic
    station into wms's own simulated one-stream u8 capture (2.4 MS/s, Q 2 s / X 8 s / Q 2 s, the RTL retune slip): wms
    PASSES, the X rides the bridge, and the group end lands 27 µs from the simulator's truth, with t_of and the straight
    count agreeing to 0.04 µs. Run on a kept real capture, the same tool is the check to repeat after any change to wms or to
    the arm's timing path (Caleb's rule for wms's callers).
  - **On real data [M]:** the arm's chain against `rdsct.py` on the 36 kept captures of the 26 h track (TimeHat, BBG1,
    2.4 MS/s, 130 s each, read in place), on the same sample-time line, so a difference is the two chains'. 82 clock-time
    groups were found by both, and their ends agree to a median of +1.7 µs (range −11.7 to +15.0 µs, sd 8.5 µs; the two
    phase grids are 13 and 26 µs). 3 groups were found only by the arm and 1 only by `rdsct.py`. In all, the arm decoded
    1.4 % fewer groups (60,041 against 60,890). A decode took 74 s per station on a 130 s raw on gt, four at a time.
    Script and output: `NOTES/rds-arm-20261221/validate_track.py`, `.out`.
- **Options:** `--items` (item-id prefixes) and `--stations` (MHz to decode; default every station found).
- **Pairing:** `tools/rds_commonview.py` pairs two observation logs by PI, stated time and copy, and reports each station's
  difference. By default it rounds the median to 0.1 ms, because a between-site difference is a delay
  ([`site-privacy-and-rounding.md`](../reference/site-privacy-and-rounding.md)); the scatter is printed in full.

## Captures: the constraint the schedule must meet

A station sends clock time once a minute, at a phase of the minute that is its own and moves (91.5 drifts 3 s a day). So an
FM excursion catches a station's group only if it covers that phase. The schedules in use do not: MadHat's cold-start item
covers 5–18 s past every tenth minute, and NewHat's BBG0 item looks at each FM tune for 2 s. Two ways to cover the phase:

- an excursion longer than a minute (about 150 MB at 1.2 MS/s, 300 MB at 2.4), which meets bbgld's 256 MB RAM-spool cap
  only alone and is heavy on NewHat's 2 GB; or
- **a short excursion whose start sweeps the minute (proposed):** period 620 s on the UTC grid, so each capture starts 20 s
  later in the minute than the last, and an excursion of 25 s covers every phase once every three captures (31 minutes).
  The grid is the same at both hosts, so both catch the same groups.

**Proposed item, one per host, for the first test (the lead's review; Bob's go given 2026-12-21):** `rds-cv`, 2.4 MS/s
(Caleb's recommendation for one-stream RTL items: at 2.048 MS/s a lost USB transfer is invisible to fine time),
Q 30.048 MHz 2 s / X 25 s / Q2 2 s, about 140 MB a capture in the RAM spool, never kept. The X centre is 90.8 MHz, which
holds 90.1 and 91.5; 91.5 was decoded at both sites on 2026-11-26. Radios: MadHat rtl-BBG2 (an idle bbgld worker on the
watermarked feed, beside NANO1) and NewHat rtl-BBG0 (its leg carries the PPS, and its comb is provable at FM: the
[NewHat legs page](../measurements/2026-12-20-newhat-rtl-legs-pps-edges-and-the-low-rate-comb.md)). Whether wms proves the
watermark at 90.8 MHz on each is the first capture's positive control.

## Steps

1. **The arm and the pairing tool** (branch `feature/rds-common-view`), reviewed.
2. **Observers on MadHat and NewHat, and a registered two-site run** (`docs/registrations/2026-12-21-rds-common-view/`):
   both hosts LOCKED, the same item on the same grid, a day of data, scored by `rds_commonview.py` against predictions filed
   before the data.
3. **If the precision holds:** RDS on the 1313 wire as a common-view observable that bbgnd relays per group (not through the
   desk), and bbgld's remote path differencing its own groups against it; then a client test on TimeHat.
4. **The pilot chain idea**, tested on the same captures.

## Bounds

The arguments for per-group reporting rest on seven stations at one site over two dates and a day, and one two-hour,
two-site run (16 pairs, two stations). The dedicated-receiver figures are a model. The sub-millisecond expectation for the
watermark-timed version is an assumption until step 2 measures it.
