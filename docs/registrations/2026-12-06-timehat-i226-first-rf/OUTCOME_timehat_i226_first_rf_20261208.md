# Outcome: TimeHat's i226 at FiL1, first RF reads. Scored against the registration e2209a72896733f0 and addenda
# b589a98215d5d0aa, 8026b0a86ace4373. Caleb, 2026-12-08 07:5xZ.
CONDITIONS (changed from the registration, stated first): the PHC is NOT free at adj exactly 0: tm2servo steers it
from the F9P's TIM-TM2 (phc_ctl read +24.475 ppb at 07:24Z). Pins read 2 0 / 0 0 / 0 0 / 2 1. dmesg carries one
"igc ... PCIe link lost, device now detached" at 3173 s uptime (about 21:20Z 12-07); the comb below proves the card
was emitting at 07:25-07:40Z. Receiver: Airspy R2 (airspy-2E596AD7, under its lock), 10 MS/s, on the one-line board's
line per the topology Bob gave the lead (whip on a tee with the one-line watermark; resistive divider; the Wilkinson
leg to the two Airspys). Analysis: fold_parity.py (rate scan), pps_slot.py (1 s fold), and a simulation of a 32 kHz
square whose edges are truncated onto a T-ns grid.
R1 COMB: PRESENT. 30.5 MHz (gains 5/5/5, 07:25Z): odd line 35.0 dB over the fold floor; 50 MHz 24.2 dB; 75 MHz 20.5 dB;
611 MHz (10/10/10) 31.7 dB, energy spread over a 4 kHz-spaced ladder. 530 MHz: no comb resolved, floor 14 dB above
611 MHz's (a multiplex in band, not identified). Fitted comb rate: 0.0 ppm.
R3 SIDEBANDS: NEITHER registered outcome. Not an 8 kHz ladder (+-8 kHz at or under the fold floor at 30.5 MHz, where an
8 ns grid predicts -9.7 and -13.8 dB) and not clean: a ladder at +-12 kHz and +-24 kHz from each line.
   measured, re the line: 30.5 MHz -18.4 / -20.7 dB at -/+12 kHz, -25.8 / -26.1 at -/+24 kHz;
                         50 MHz   -13.8 / -17.0 at -/+12 kHz;  75 MHz -11.2 / -13.6 at -/+12 kHz.
   simulated, 3.2 ns or 6.4 ns grid (identical at this adj): 30.5 MHz -19.3 / -21.0, -25.6 / -26.4;
                         50 MHz -14.4 / -17.1;  75 MHz -10.0 / -14.2.  8 ns and 16 ns grids: no match.
   So the i226's PEROUT edges sit on a 3.2 or 6.4 ns grid [M by the match across three tunes; the two are not
   separated at this adj]. Discriminating test (needs Bob's word: tm2servo stopped, a frequency write): at
   adj = -38.4 ppm a 3.2 ns grid becomes tick-clean (ladder gone) while a 6.4 ns grid gives a period-2 pattern.
   The registered null at +-64,004 ppb assumed 8 ns and is moot.
R2 PPS SHAPE: by its registered rule, NARROW: one slot in the 1 s fold, +7.6 dB (+7.1 to +7.9 in each of six
   seconds), next +2.7; the slot 32,000 away (500 ms) at -0.1 dB (6-second fold), 0.4 to 3.8 dB in single seconds.
   CAVEAT that the rule did not foresee: Survey's rod at LF shows a PAIR of transitions 500.000 ms apart from the same
   output. Together: two transitions a second, of which only ONE carries detectable energy at 30.5 MHz (the other
   at least about 7 dB weaker there). So this result does NOT by itself establish a narrow pulse; it is equally a
   500 ms pulse with one slow edge. PePPAR-Fix's patch question is NOT settled by it.
NOT ANSWERABLE from RF, as registered: where either edge falls in the PHC second.
