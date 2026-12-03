# Written before the sweep (Caleb, 2026-12-03): which law the even harmonics of ptBoat's 10 MHz output follow

Sweep: the R2 on that output through 30 dB and the capacitor, gains 5/5/5, 10 MS/s. Every harmonic from 30 to 210 MHz
read at baseband offset -1 MHz (tune = harmonic + 1 MHz), and again at offset +2 MHz (tune = harmonic - 2 MHz) as a
check that a line is at its RF frequency and is not a response of the tuner at another one: the two readings of a real
line must agree within 2 dB; where they do not, that harmonic is not used. Each even harmonic is taken against the mean
(in dB) of its two odd neighbors, with the capacitor's computed loss (15 pF in series with 100 ohm) removed from all
three first. Peak and railed fraction are checked at every tune.

THE TWO LAWS, for the ratio R = even / odd against frequency f:
- A fixed EDGE DISPLACEMENT delta (one edge early or late): R = |tan(pi delta f)|, proportional to f while small:
  +6 dB per octave, exponent 1.
- A RISE-TIME / FALL-TIME DIFFERENCE with the 50 % crossings correctly placed: each edge of duration t shapes the
  spectrum by sin(pi f t)/(pi f t); the even harmonics are the DIFFERENCE of the two edges' factors and the odd ones the
  sum, so R is about (pi f)^2 |tr^2 - tf^2| / 12 while small: +12 dB per octave, exponent 2.
- Both present: an exponent between 1 and 2, or a change of slope.
FIT: a straight line of 20 log R against log f over the usable even harmonics; the exponent with its standard error.
Exponent within 0.3 of 1: displacement. Within 0.3 of 2: rise/fall difference. Otherwise: reported as found.

NOT BLIND, said plainly: three points were already seen before this was written (tinySA: about -45 dB at 20 MHz and
-42 dB at 40 MHz; R2: -26 dB at 100 MHz). 40 to 100 MHz across two instruments is about 12 dB per octave; 20 to 40 MHz
on one instrument is about 3. So the laws are stated from physics, but I have a reason to expect the steeper one above
40 MHz, and the sweep's value is that it is ONE instrument at ONE setting over more than two octaves.
