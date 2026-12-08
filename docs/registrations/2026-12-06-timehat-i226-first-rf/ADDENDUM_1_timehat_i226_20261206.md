# Addendum 1 to REGISTRATION_timehat_i226_first_rf_20261206.md (e2209a72...), BEFORE any read. Caleb, 2026-12-06
From peppar-fix-8f via Hardy (about 12:3xZ):
(a) The 500 ms measured-minus-requested question is DROPPED for now (not answerable from RF anyway).
(b) R2 gains a third registered outcome: INTERMEDIATE PULSE: two standout slots (3 dB or more over the median, the rest
    under 2 dB) whose spacing is neither 32,000 +- 2 (a 50 % square) nor 0 or 1 (narrow). Then the spacing is REPORTED AS
    A NUMBER: slots x 15.625 us = the pulse width (modulo 1 s; the smaller of the two arcs), not as a verdict.
    Resolution of this test: one slot, 15.625 us; widths under about 30 us read as NARROW.
(c) R3 becomes a NULL test, their design, if Bob allows frequency writes on that card (Hardy writes adj, under the comb
    lock; I write nothing): by f_m = 32,000 x frac(3906.25 / (1 + adj)):
      adj 0: f_m 8,000 Hz;  +10 ppm: 6,750 Hz;  +64,004 ppb: 0 (the ladder VANISHES: 32,000 Hz becomes tick-clean).
    Their sign caution: on igc the null may sit at -64,004 ppb; both are tried, and which one nulls is recorded.
    PREDICTIONS (theirs): an 8 ns grid -> a ladder at adj 0 and at +10 ppm (at the law's spacing, either sign: 6,750 or
    9,250 Hz) and NO ladder at one of +-64,004 ppb; no 8 ns grid -> no ladder at any setting.
    MY CRITERIA: "ladder" = the odd ladder's order +-1 lines within 20 dB of its order 0 at 30.5 MHz; "no ladder" = those
    lines more than 30 dB under order 0 (or at the fold floor). "Follows the law" = fitted f_m within 50 Hz of the
    predicted value at each adj. At the null the even family should also fall to the floor (both edges on ticks).
    The comb's rate moves by the adj applied (up to 64 ppm): the fold's rate scan is widened to +-120 ppm for these reads.
