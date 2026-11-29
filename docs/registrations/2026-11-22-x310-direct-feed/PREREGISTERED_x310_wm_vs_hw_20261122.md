# Pre-registration: timestamps recovered from the watermark against the X310's hardware timestamps, fed directly
Caleb, 2026-11-22, written before any capture of this session.  Bob's "Caleb unfreeze" of the 11-20 data freeze, for
this one comparison, bounded to today.  The 11-16 result (2.1 ns within ten captures; 8-16 ns steps on a shared
splitter; about 1 ns over 13 min attenuated) STANDS in the record whatever today gives: BOTH are reported, never the better one.

## Fixed conditions (recorded, not assumed; read back before the first scored capture)
- Path: MadHat's comb+PPS combiner output -> pad(s) -> X310 input, DIRECT.  No splitter, no second receiver, no antenna;
  unused ports terminated.  Pads and cables as Bob reads them off the parts; I step the pad once to check its value.
- Start at 26 dB total (the lead's T2d of 11-16: 6 dB clipped the converter on the PPS edge, 6 + 20 dB did not).
  A DC-tune clip check (peak and clip fraction) comes before anything scored, in each front end.
- Generator: MadHat's PHC under bbgld, LOCKED, steered to the X20P.  Nothing is armed, released or re-armed by me.
- X310 on the GNSSDO+ 10 MHz and PPS.  ref_locked proves nothing (the distribution amplifier free-runs when unfed):
  the proof is SDP2 seeing 60 GNSSDO+ edges a minute at the start (stray edges counted) and the PPS latch in every capture.
- THE INTER-RECEIVER TERM IS MEASURED, NOT REMOVED: PHC minus GNSSDO+ from the SDP2 timestamps (8 ns grid, averaged
  around each capture), applied as D_corr = D + offset, exactly as on 11-16.  D and D_corr are both reported.
- Analysis: tools/wmcap_time.py as at feature/wmcap fd0ebd3 (sha256 of the file recorded beside this), unchanged, for
  every BasicRX run.  Any analysis written today (the WBX runs) is written and hashed BEFORE its data is read.

## What is varied, one thing at a time
R1 TIME.  BasicRX, tune argument 10e6, 6.25 MS/s, one 0.12 s capture every 10 s for 90 min (540 captures), no retune.
R2 TUNE AND RETUNING.  BasicRX, 6.25 MS/s, tunes 5, 10, 15, 25, 30, 40, 50 MHz, ten captures at each, the whole list
   visited three times in order (so every tune is left and returned to twice).
R3 SAMPLE RATE.  BasicRX, 10e6, at 5, 6.25 and 12.5 MS/s, twenty captures each.
R4 CAPTURE LENGTH.  BasicRX, 10e6, 6.25 MS/s, 0.12 s and 1.0 s captures alternating in tens, twenty of each.
R5 WBX (after Bob moves the cable; exploratory, see below): 50, 150 and 500 MHz, ten captures each, visited twice.

## What is reported, and the predictions (each scored PASS or FAIL as written; a FAIL is reported as a FAIL)
"Ten" = ten consecutive captures.  sd = standard deviation of D_corr.  Medians and MAD-sd are given beside every mean and sd.
P1 (R1) the mean over all tens of the within-ten sd is <= 3.0 ns.                      (11-16: 2.1 ns)
P2 (R1) the sd of the 54 ten-means over the 90 minutes is <= 3.0 ns.                    (11-16 idle pair: about 1 ns over 13 min)
P3 (R1) no two consecutive ten-means differ by more than 8 ns.                          (the 11-16 steps were 8-16 ns, on a shared splitter)
P4 (R2) at each tune, the three visits' ten-means span <= 4.0 ns.                       (retuning does not move it)
P5 (R3) D_corr minus the delay model (c + N T with c = -41 ns, N = 23.4 samples: 4639, 3703, 1831 ns at 5, 6.25,
        12.5 MS/s) is the SAME at the three rates within 6 ns (span of the three means).  Its common value is reported
        and NOT predicted: it holds the injection path and the comb edge's place against the PHC's second.
P6 (R4) the 0.12 s and 1.0 s means differ by <= 2.0 ns, and the 1.0 s captures' within-ten sd is not larger than the 0.12 s ones'.
Not predicted, reported: D_corr against tune in R2 (a real dependence is expected from cable and converter delay; its
size is the result); the PPS edge alone against the comb edge (t_p - t_wm) within tens in R1, which is the watermark's
own internal repeatability with no hardware timestamp in it; the SDP2 offset series and its own scatter, since an 8 ns
grid averaged over a few seconds may be what limits P1.

## R5, the WBX: exploratory, labelled so
At a VHF or UHF tune the PPS edge is not expected to be resolvable, so the watermark cannot supply coarse time there.
The comb edge is then chosen by the hardware timestamp (the comb edge nearest the hardware's whole second), and what is
compared is FINE time only, modulo the 15.625 us cell.  That analysis is written and hashed before the WBX data is
read.  No prediction is scored; the within-ten sd and the visit-to-visit span are reported, with whether the comb could
be fitted at all at each tune (at UHF its lines are sidebands; FIGURE 9d).

## Rules fixed in advance
- NOT CLEAN: a capture with an overflow, lost samples, a timestamp gap or a PPS latch fraction other than 0 is excluded
  and COUNTED; a ten with fewer than seven clean captures is reported and not scored.  Nothing is excluded for its value.
- A STEP: if the SDP2 offset series or D itself steps by more than 20 ns between adjacent captures, the run is reported
  in the segments either side of it AND as a whole, the step's size and time are stated, and P2 and P3 are scored on the
  whole run (so a step fails them).  The GNSSDO+ chain has an unexplained 100 ns step on record (11-16 13:55:35Z).
- If bbgld leaves LOCKED during a run, the captures after it are reported separately and not scored.
- If the pad must change after the clip check, that is recorded and every scored run uses one pad setting per front end.
- Section 4.1 and its figure are rewritten from BOTH days whatever the outcome.
