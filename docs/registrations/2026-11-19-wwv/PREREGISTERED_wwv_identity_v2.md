# Pre-registered identity rule for WWV at 10 MHz, version 2 (Caleb, 2026-11-19, written before any antenna capture)
Supersedes the three earlier files for NEW captures; those stay as they are (two took no data; the 02:39Z one scored FAIL,
with a testability clause that let the laboratory line stand in for a second carrier).  Scored by
score_wwv_identity_v2.py; the sha256 of this file and of the script are sent to the lead before the first capture.

SCHEDULE: NIST, "WWV and WWVH Digital Time Code and Broadcast Format" (page dated 2024-09-03, fetched 2026-11-19), the
tone table for every minute, for WWV and WWVH both, copied into the script.  No tone on WWV in minutes 0, 8-10, 18,
29-30, 43-51, 59.  Seconds pulses: 5 ms of 1000 Hz (WWV) / 1200 Hz (WWVH) each second except seconds 29 and 59, 100 %
modulation.  From my memory of NIST SP 432, unverified: tones occupy seconds 0 to 45 of the minute.
CAPTURES: RSPduo, 2.0 MS/s, tune 10.3007 MHz, 35 s each (memory guard), any number; each is scored alone.  A capture
must be placed so that it holds at least 4 whole 2.5 s pieces between seconds 2.5 and 45 of a minute in which WWV has a
tone, and at least 2 whole pieces between seconds 47.5 and 60: i.e. started at about second 22 to 28 of such a minute.

GATE 1 (second carriers).  On the whole capture, comb's scale, Hann, resolution r = 1/T:  L = the peak within r of
exactly 10 MHz.  A RESOLVED second carrier is a local maximum between 2.5 r and 2.0 Hz from L that is at least 10 dB over
the floor (median within 45 Hz, excluding 2 Hz) AND no more than 25 dB below L (a Hann skirt is lower than that).  Up to
THREE are taken, strongest first, at least 2.5 r apart, because the laboratory has other lines within 2 Hz; the tone and
tick tests are run about EACH, and each is reported.  If there is none, the FALLBACK applies about the blended peak.
TONE TEST, per carrier C (each resolved one; or the blended peak in the FALLBACK).  Per 2.5 s piece, the power in 2 Hz at C + T
and C - T for T = 500, 600, 440 Hz.  Control level = the median over all pieces of the same measure at +-550 and +-650
Hz.  PRESENT = BOTH sides at least 5 dB over the control (6 dB in the fallback).  A one-sided line never counts.
  PASS: the tone the table gives WWV for that minute is PRESENT in at least 70 % of the on-pieces (whole pieces within
  seconds 2.5 to 45), AND any pair is PRESENT in at most 10 % of the off-pieces (within 47.5 to 60).  In the FALLBACK,
  additionally: PRESENT in a piece after second 35 and in no off-piece of the same minute (the switch at second 45).
  NOT TESTABLE: fewer than 4 on-pieces in a WWV tone minute, or fewer than 2 off-pieces.   Otherwise FAIL.
  WWVH's tone for the minute is printed beside each piece and is not scored.
TICK TEST (independent).  The power within +-100 Hz of C + 1000 and C - 1000 Hz, in 5 ms bins, folded at one second on
the host's clock.  Controls: the same at 700 and 1300 Hz; any fold bin where a control stands 5 robust sigma or more over
its median, and two bins either side, is masked as broadband (the watermark's own pulse edges are broadband and repeat
each second).  PASS: the 1000 Hz fold's peak outside the mask is at least 8 robust sigma AND within 100 ms of the UTC
second.  Otherwise FAIL.
VERDICT per capture: "WWV identified" = TONE PASS about at least one carrier (a resolved one, or the blended peak by the
fallback); with up to three carriers tried, that is three chances, and it is said so in the report.  TICK PASS is reported
beside it and does not by itself identify the station; TONE "not testable" with TICK PASS is reported as "ticks only".
A FAIL is reported as a FAIL.  The script's run on the 02:39Z captures (already seen) is a run check only.

POWER CHECK, on data already seen (not a registration): the script is run on the 00:21Z capture, where a 500 Hz pair was
seen by eye after the fact, to learn whether this rule would have passed it.  Its outcome is recorded with the hashes.
OUTCOME OF THE POWER CHECK (03:0xZ, before any antenna capture): on the 00:21Z capture the TONE TEST returns PASS (the
scheduled 500 Hz pair present in 81 % of 16 on-pieces, no pair in 4 off-pieces) and the TICK TEST returns FAIL (3.1
robust sigma).  It passes about all three resolved carriers alike, because a 2 Hz measure cannot tell carriers within
about 1 Hz of each other apart: **the tone test identifies WWV in the capture, not which carrier is WWV's.**  Which
carrier is a separate, finer question (pair centring), outside this rule.  On the 02:39Z captures both tests FAIL.
