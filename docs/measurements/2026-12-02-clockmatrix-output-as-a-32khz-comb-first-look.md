# A Renesas ClockMatrix output as the 32 kHz comb: a first look on a spectrum analyzer

**2026-12-02, Caleb. MEASURED, with predictions frozen before the look. One prediction FAILED.**

The question behind it (Bob): can a Timebeat board's clock-generator output give a usable 32 kHz comb, in place of the
i210's? This page is a first look on a tinySA Ultra. It settles three predictions where the analyzer can reach them. It
does not answer "usable", which needs receivers: the harmonic-fit residual, the PPS, and the level through real pads.

The board is described here by its properties only. How it makes its outputs is not ours to publish.

## Result, the failure first

- **P2 FAILED.** We predicted that at exactly 32,000 Hz, an odd division of the board's source, the square wave would
  have an edge asymmetry δ of 1.0 ns, and so an even family 10.7 dB under the odd one at 90 MHz, equal to it at
  250 MHz and above it beyond. **No even family was seen.** The even harmonics are more than 24 dB under the odd ones
  at 91 MHz, 20 dB at 151 MHz and 18 dB at 251 MHz, where the prediction was "equal". By the same law that bounds δ at
  **under 0.15 ns** (0.21 ns at 91 and 151 MHz, 0.15 ns at 251 MHz). The prediction was wrong in our favor: the
  i210's δ is 0.212 ns.
  ⚠ **Corrected 2026-12-03:** "in our favor" claims too much. Under 0.15 ns is a BOUND, and a later measurement on
  the second board's 10 MHz output found 185 ps, which these bounds exclude only by 1 to 1.4 dB. The comb is not
  shown to be much better than the i210's 212 ps. See *Addendum, 2026-12-03*.
- **The absence is a real bound, because the detector was then made to fire.** With the output at 31,250 Hz and its
  duty deliberately set one count off half (run B3), an even family appeared at the level the law gives for
  δ = 2.0 ns, to under 1 dB at 91 and 151 MHz, and the odd family vanished at 251 MHz, its predicted null.
- **P1 (31,250 Hz at 50 %: evens at least 30 dB under) and P3 (no sideband ladder within 30 dB): consistent, not
  decided.** The analyzer's floor through this path gives bounds of 18 to 23 dB (P1) and 12 to 18 dB (P3). The
  i210's ladder at these frequencies is within a few dB of its lines and would have been plain.
- **Property, as measured:** at an odd division (32,000 Hz), with the duty set to the count nearest half, this output
  comes out symmetric to under 0.15 ns of edge displacement; at an even division (31,250 Hz) a duty count commanded
  off half is honored, one count moving the edge by 2.0 ns.

## Conditions

- **Source:** one single-ended output of a Renesas ClockMatrix on a Timebeat board (host otcBob1), left in
  synchronization with the board's other outputs throughout. All writes to the board were made by the PePPAR-Fix
  hive on Bob's go; the network link of that host did not move across four writes.
- **Path:** one 30 dB pad and a series capacitor (Bob: "15 something"). The capacitor **behaves as 15 pF**: the
  10 MHz output's odd harmonics arrive nearly level (the 3rd 1.2 dB and the 5th 1.9 dB under the fundamental, where a
  flat path gives 9.5 and 14 dB). That is a finding from the spectrum's shape, not from the part's marking. Absolute
  levels below are at the analyzer, through that path.
- **Analyzer:** tinySA Ultra (tinySA4 v1.4-106, hardware V0.4.5.1) on host clkPoC3, opened under the `tinysa` lock.
  Internal attenuator 10 dB. Two passes per state: RBW 1000 Hz, 224 kHz spans, 450 points, three scans
  power-averaged; and RBW 200 Hz, 80 kHz spans, two scans. Floors: about −115 dBm and −119 dBm.
- **Spans** centered at 91, 151, 251 and 351 MHz, one megahertz above the frozen file's round tunes, decided before
  the look: at 31,250 Hz every multiple of 10 MHz is an even-harmonic position, so a 10 MHz reference's harmonic
  would sit exactly on the weak family.
- **Reading rule, registered:** a split is read only where the weaker family clears the floor by 10 dB; otherwise it
  is a bound. Families are indexed by absolute harmonic number of the comb frequency.
- **Tool:** `tools/tinysa_look.py` as run, sha256 `12207dd2ef10637f…`. Its "strongest off-harmonic line" figure
  reports the noise floor when no line exists (corrected in the tool afterwards: it now lists off-harmonic peaks); every statement here about absent lines comes from a list of all
  local peaks more than 8 dB over the floor, made from the saved sweeps.
- **Registered files:** `docs/registrations/2026-12-02-clockmatrix-comb-look/` (frozen predictions `165fa23d…`,
  written 19:29Z; look order `f4812e10…`; B3 addendum `5e102d67…`, written 20:12Z, before B3).
- **Deviation, recorded before the first sweep:** the "before" step ran ahead of the load control, because the output
  was already cabled. The load control (the path's source end on 50 Ω) was not run on this day.
  **Taken 2026-12-03 02:09 to 02:12Z**, analyzer on a 50 Ω load, both passes: no line in any of the four spans (maxima
  4.8 to 7.1 dB over floors of −114 to −115.5 dBm at RBW 1000 Hz, three scans; 2.7 to 4.0 dB over −118 to −119.5 dBm
  at RBW 200 Hz, two scans). Nothing in these spans was the analyzer's.
- The analyzer host's system clock was poor that day (about 49 ms off); times are to the second at best.

## The runs

| run | state of the output | written (UTC) | swept (UTC) |
|---|---|---|---|
| before | 10 MHz, as found | — | 19:46–19:50 |
| B1 | 31,250 Hz, exact 50 % | 19:52:37 | 20:03–20:06 |
| B2 | 32,000 Hz, nearest duty count | 20:07:50 | 20:08–20:11 |
| B3 | 31,250 Hz, duty one count off half | 20:14:10 | 20:14–20:17 |
| restored | 32,000 Hz, as B2 (left so) | 20:18:42 | 20:19–20:20 |

### Before: the 10 MHz output

The fundamental reads −41.0 dBm. The four spans are empty (no line over the floor's own maxima). The 2nd harmonic at
20 MHz is −94.7 dBm; allowing the path's tilt that is about 59 dB under the fundamental at the source, **δ of about
18 ps** on an even division. This is the tightest symmetry number of the day.

⚠ **Corrected 2026-12-03: that figure was computed wrongly.** It took the 2nd harmonic against the FUNDAMENTAL. The law
compares an even line with its ODD NEIGHBORS at the same frequency, which at 20 MHz means the fundamental's level scaled
by 1/n. Done so from the same record it is **about 36 ps**, not 18.

### Odd-family medians, dBm at the analyzer (RBW 1000 Hz)

| span | B1 | B2 | B3 | restored |
|---|---|---|---|---|
| 91 MHz | −92.6 | −92.7 | −94.7 | −92.8 |
| 151 MHz | −95.2 | −95.1 | −100.6 | −95.5 |
| 251 MHz | −97.6 | −97.3 | not seen | −97.5 |
| 351 MHz | −107.8 | −107.7 | −108.3 | −106.1 |

B2 equals B1 within 0.3 dB at every span. With δ = 1 ns the odd family would have lost 3.0 dB at 251 MHz and 6.9 dB
at 351 MHz. This is a second sign that δ is small, and it does not depend on the floor.

### Even family relative to odd, dB

| span | B1 | B2 predicted (δ 1 ns) | B2 measured | B3 predicted (δ 2 ns) | B3 measured |
|---|---|---|---|---|---|
| 91 MHz | under −23 (bound) | −10.7 | under −24 (bound) | −3.8 | **−4.3** |
| 151 MHz | under −21 (bound) | −5.9 | under −20 (bound) | +2.9 | **+3.4** |
| 251 MHz | under −18 (bound) | 0.0 | under −18 (bound) | odd family nulls | odd gone (over 17 dB down); evens −98.0 dBm |
| 351 MHz | no useful bound | +5.9 | no useful bound | +2.7 | does not fit, see below |

Bounds are from the RBW 200 Hz pass. In B3 the odd family fell from B1 by 2.1 dB at 91 MHz and 5.4 dB at 151 MHz
(the law gives 1.5 and 4.7).

**B3 is what the result rests on.** Before it, the 0.15 ns at 32,000 Hz was an absence: no even line had been seen in
any state of this output, so nothing showed that this path and script could see one. After it, the same path and
script had read an even family at its predicted level, and the absence became a bound.

B3 was scored by the rule in its addendum as outcome X: one duty count is 2.0 ns of edge
displacement. The other two registered outcomes (1.0 ns; the duty setting not acting) are excluded.

### Sideband ladder

In no state and no span is there a discrete line off the harmonics more than 8 dB over the floor. Relative to the
comb's lines that is a bound of 18 dB at 91 MHz, 15 dB at 151 MHz and 12 dB at 251 MHz (RBW 200 Hz pass; the weaker of
B1 and B2). ⚠ Corrected the same day: this page first said 19, 16 and 13 dB, each rounded up from 18.6, 15.4 and 12.2;
a bound is rounded toward the weaker claim.

## What does not fit

- **351 MHz.** The lines there are 6 to 9 dB weaker than a 1/n fall from the lower spans predicts, in every state. In
  B3 the odd lines did not drop (the law says 4.5 dB) and no even line appeared where the law puts one. That span is
  within 7 to 10 dB of the floor and was not in B3's scoring. Not explained; it needs a look with less pad.
- **Why an odd division is symmetric** is not known. The duty setting read back as a whole count, which by the
  stated count size would leave the halves unequal by 2 ns, and they are not. A candidate, from Bob through
  PePPAR-Fix and untested: the part places a half-split it computes itself on a much finer time grid than the one a
  commanded count uses. It predicts a small but non-zero δ at 32,000 Hz, a few tens of ps, so an even family near
  50 dB under the odd one at HF and rising with frequency. A receiver can test that; this analyzer cannot.

## What this does and does not show

⚠ **Corrected 2026-12-03:** "more symmetric than the i210's" below is not shown; read it as "with an edge displacement
under 0.15 ns as a bound" (see the addendum).

It shows that the output, at the 32,000 Hz our software assumes, is a square wave more symmetric than the i210's, with
no sideband ladder down to the analyzer's bound, on one board, one output, one afternoon, through one path.

It does not show that the comb is usable for watermark timestamping. Not tested: the harmonic-fit residual and
intercept on a receiver; the comb edge against the board's PPS; HF and 519 MHz; levels through an injector's pads; any
change with temperature or over hours; the output taken out of synchronization; at an odd division, any duty setting
other than the count nearest half, and the automatic setting. Those are the receiver session's, with
its own registration.

## Addendum, 2026-12-03: a second board, and what the 10 MHz outputs say about symmetry

**A second board (host ptBoat), same analyzer, same 30 dB and capacitor** (its 10 MHz output's odd harmonics matched the
first board's within 0.4 dB to 150 MHz, so the path is the same in effect). Predictions frozen before the look
(`FROZEN_PREDICTIONS_ptboat_20261202.md`, `5a4a5e75…`), with recorded changes in `LOOK_ORDER_notes.md`.

- **The result repeats.** With that board's 10 MHz output written to 32,000 Hz at the duty count nearest half
  (21:45:04Z 12-02), its panel connector labeled 10 MHz showed odd harmonics only: −92.8, −95.7, −98.9 and −103.9 dBm at
  91, 151, 251 and 351 MHz (first board: −92.7, −95.1, −97.3, −107.7). No even line: bounds 21, 22 and 15 dB under the
  odd lines at 91, 151 and 251 MHz (RBW 200 Hz, two scans). No off-harmonic line in sweeps averaged over three to six
  scans. Q1 to Q3 hold; the registered 20 dB of Q1 is reached at 91 and 151 MHz, not at 251. 351 MHz, not scored, is
  3.8 dB stronger than on the first board.
- **Two-comb and crosstalk questions (Q4 to Q6): NOT TESTED.** A spare output written to 32,000 Hz produced nothing at
  the panel connectors labeled Freq A or Freq B. As first written the output was not enabled; once enabled, Freq A was
  still empty (seven spans, 1 to 251 MHz, four scans); Freq B was not swept in that state. Which outputs reach those
  connectors is not established. A 1 Hz output on them is not excluded by this instrument.
- **The board was returned to its prior state** at 23:48:58Z 12-02 (10 MHz on that connector; the spare as it was before).

**The 10 MHz output measured with a receiver** (an Airspy R2, 02:00 to 02:18Z 12-03; conditions and registered
predictions in `docs/registrations/2026-12-03-airspy-r2-on-ptboat/`):

1. **On ptBoat's 10 MHz output as it was that night, through 30 dB and the capacitor, at R2 gains 5/5/5: a fixed edge
   displacement of about 185 ps.** Nine even harmonics from 40 to 200 MHz, each against the mean of its two odd
   neighbors: −30.8, −29.9, −25.8, −24.8, −23.5, −21.7, −21.2, −19.5, −18.6 dB. Fitted exponent 0.91 ± 0.06 (a fixed
   displacement gives 1, a rise/fall-time difference 2). Every line read at two baseband offsets, agreeing within
   0.7 dB. The receiver's input stage was cleared as the origin **at 100 MHz only**, by a source-side step (the
   capacitor in and out: the ratio moved from −26.0 to −25.6 dB where a receiver-made product would have fallen 11 dB
   or more; ten gain settings without the capacitor gave −26.0 to −26.1 dB). The other eight even lines rest on the
   smoothness of the law, not on a step of their own.
2. **The tinySA on the same output five and a half hours earlier gave less: about 90 ps at 20 MHz and 65 ps at
   40 MHz** (corrected as above; this page's source said 45 ps). At 40 MHz the two instruments differ by 11 dB.
   **Unexplained.** They are two instruments and two source states: between them the output was written to 32,000 Hz
   and restored, and the board's software was restarted (02:06:27Z). They are not averaged and neither is preferred.
3. **For the comb:** 185 ps at 32,000 Hz would put the even family 25.5, 21.1 and 16.6 dB under the odd one at 91, 151
   and 251 MHz. The bounds exclude that by 1.4 dB at 251 MHz on the first board and by 1 dB at 151 MHz on ptBoat:
   marginally. So at 32,000 Hz the edge displacement is under 0.15 ns **as a bound**, and the comb is **not shown to be
   much better than the i210's 212 ps**. The candidate of one small fixed step of a few tens of ps is neither supported
   nor excluded by any of this. The absence of a sideband ladder, which is the larger difference from the i210, does
   not depend on it.
4. Without the capacitor, the R2 railed at gains 10/10/10 on this source through 30 dB: the gain ceiling there.
   ⚠ **Retracted 2026-12-03 03:10Z:** "railed" was a count of samples above 1/16 of full scale, from a wrong full scale
   in the tool (see the R2 baseline page's correction). Whether the R2's converter clipped there was never measured. For
   comparison, an Airspy Mini at gains 10/10/10 on a strong FM station on the test leg read its converter at 0.70 of full
   scale with no sample at the rails. The R2's ratio results above do not depend on this: they held across ten gain settings.

⚠ **Corrected 2026-12-03 02:28Z: item 2 is resolved, and not in the instruments.** The analyzer was put back on that
connector (same 30 dB and capacitor) and read all 21 harmonics from 10 to 210 MHz (40 kHz spans, RBW 1000 Hz, two
scans). It now AGREES with the receiver: even line against its odd neighbors −33.4, −29.7, −27.4, −24.8, −23.7, −21.4,
−21.3, −20.0, −18.5 dB at 40 to 200 MHz (the receiver: −30.8, −29.9, −25.8, −24.8, −23.5, −21.7, −21.2, −19.5, −18.6),
within 0.5 dB from 100 MHz up; exponent 1.08 ± 0.02; about 175 ps. **So the source changed:** the same analyzer on the
same path read the 40 MHz even line 41.8 dB under its neighbors at 20:44Z 12-02 and 33.4 dB under at 02:26Z 12-03.
Stated with its configuration: this board's 10 MHz output, nominally at one setting, had an edge displacement of
about 65 to 90 ps on 12-02 and about 175 ps on 12-03. Between the two it was written to 32,000 Hz and restored, the
board's software was restarted, and five and a half hours passed. Which of the three did it is not known; every
setting of that output that can be read back is reported identical before and after (PePPAR-Fix). So the edge
displacement of these outputs is **not a fixed property**, and a comb's symmetry may differ from one bring-up to the
next. For scale, the vendor guarantees the single-ended duty cycle only as 47 to 53 % at a 3.3 V or 2.5 V output supply
(45 to 55 % at 1.8 V or 1.5 V), and gives 20 % to 80 % rise and fall times at 3.3 V of 100 to 115 ps minimum, 254 to
275 ps typical and 380 to 510 ps maximum, by the output-impedance setting (Renesas 8A34002 data sheet, August 13, 2023,
Table 37, pages 89 to 90; figures as read from the table by the lead, not by me). At 3.3 V, which our measured level
indicates [derived], 47 to 53 % at 10 MHz is ±3 ns: 175 ps is about seventeen times inside the guarantee. A run reading the ratio every ten
minutes overnight, with nothing done to the board, was started at 02:32Z to test time and temperature alone.

**The overnight run's result** (added 2026-12-10; scored 2026-12-03 13:2xZ against a criterion written before the run,
`OVERNIGHT_RATIO_criterion_20261203.md` sha256 `b48afa13365f2930...`; outcome `ed875c46d9931e5e...`, log `ratio.jsonl`
`c16c4896edfe29f1...`, all kept under `~/bbg-archive/calibration-paper-sources/clockmatrix-comb-20261202/`). Same output, same
analyzer, path and settings as the 02:28Z reading above; nothing written to the board. **HELD, as registered:** 66 complete
readings from 02:32:50 to 13:20:54Z 12-03 (about 11 h). The 40 MHz even line against its odd neighbors ranged −33.92 to
−33.23 dB (sd 0.16 dB), the 100 MHz one −25.26 to −24.58 dB (sd 0.16 dB); successive-difference sd 0.20 and 0.23 dB, so
the registered 1.0 dB rule stood and was never crossed. Analyzer host 28.7 to 36.0 °C. **So, within one initialization of
the board's software, this output's edge displacement held to about 0.6 dB at 100 MHz over 11 h, against the 8.4 dB at
40 MHz to be explained.** Time and temperature over one night are excluded as the cause. **A restart was NOT tested:**
PePPAR-Fix read the board-software service as never restarted (NRestarts 0, running from 02:06:27Z), so the change
between bring-ups is still unexplained, and a write and a restart remain the two candidates.
