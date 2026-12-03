# Written before the capacitor goes back in (Caleb, 2026-12-03): what the R2's 100 MHz line will do

Measured without it, ten gain settings: the 100 MHz line 26.0 dB under the 90 MHz line (tunes 101 and 91 MHz, offset
-1 MHz). The capacitor is Bob's "15 something", which behaved as 15 pF on the tinySA. Computed for 15 pF:

loss of 15 pF in series with 100 ohm, dB: {10: 20.6, 30: 11.3, 50: 7.4, 70: 5.2, 90: 3.8, 100: 3.3, 110: 2.9}
SOURCE-made 100 MHz line: ratio to 90 MHz changes by +0.5 dB (to about -25.5 dB)
RECEIVER-made from 50+50 MHz: ratio changes by -11.0 dB (to about -37.0 dB)
RECEIVER-made from 30+70 MHz: ratio changes by -12.7 dB (to about -38.7 dB)
RECEIVER-made from 10+90 MHz: ratio changes by -20.6 dB (to about -46.6 dB)
RECEIVER-made from 10+110 MHz: ratio changes by -19.6 dB (to about -45.6 dB)

DECISION RULE: with the capacitor, at gains 5/5/5 and two others, the ratio is read again. Within 3 dB of -26: the
100 MHz line is the SOURCE's. Lower by 10 dB or more: the R2's input stage made it (or most of it). Between: both
contribute, reported with the number. The 90 MHz line itself must fall by 2 to 6 dB, or the part is not 15 pF in
this path and the arithmetic above does not apply. If the 100 MHz line falls under the spur threshold, the result is
a bound and says so.
