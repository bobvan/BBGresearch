# Written before the look (Caleb, 2026-12-03): the R2 on ptBoat's connector labeled 10 MHz, through 30 dB

State of the output: NOT yet confirmed by PePPAR-Fix. One passive capture at 02:00:04Z (91 MHz, gains 0/0/0) showed a
single line at 90.000 MHz, -52 dBFS, and no comb: the output looks like 10 MHz again. Whether the series capacitor is in
line is not known (Bob named only the pad). Bias tee set off (-b 0) on every capture from here; before this the tool
left it at the program's default, which its help text gives as disabled.

PREDICTION, if the output is the 10 MHz square the tinySA saw at 20:44Z 12-02 (2nd harmonic about 51 dB under the
fundamental at the source, an edge asymmetry of about 45 ps): by even/odd = |tan(pi delta f)| the 10th harmonic
(100 MHz) is 37 dB under its odd neighbors (90 and 110 MHz). Measured as: the line at 100 MHz (tune 101 MHz, offset
-1 MHz) relative to the line at 90 MHz (tune 91 MHz, offset -1 MHz), same baseband offset, same gains. SUPPORTED if
between 33 and 41 dB under. The tinySA put 90 and 110 MHz within 1 dB of each other, so 90 alone serves as the odd level.

LINEARITY CHECK, registered with it (the lead's caution: a limiting front end makes even harmonics of its own): the
same ratio at gains 0/0/0 and at 5/5/5. If the two ratios differ by more than 3 dB, or the 90 MHz line does not rise
between the gain settings while no sample is at the rails, the receiver is not linear here and NO even/odd figure from
it is reported. A 10 dB pad step by Bob is the stronger test and is asked for before any comb bound is quoted.
