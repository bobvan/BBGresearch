# Outcomes: the DC-load test (67422322... + addendum 87e32f02...) and the adj = 0 test (73ad5106...). Caleb, 2026-12-04
All on LonSky's London i210 through the one-line V1 board, the Airspy R2 at gains 5/5/5, 1.2 s captures, fold_parity.py
(00ee1983..., with the comb's rate fitted) and fold_assign.py; the quantity is the EVEN harmonics against the ODD.
DC LOAD (jumpers IN = blocks shorted, Bob's statement):
 S1 DB8e on the tee, 18:56Z: -39.3 dB at 30.5 MHz, -28.1 dB at 91 MHz (floors).
 S2 a 50 ohm LOAD on the tee, 19:01Z: -38.3 and -35.3 dB. No rise (a rise of more than 10 dB at 91 MHz was predicted).
 The hypothesis that the pin's DC load sets delta FAILS at S2 on this line. S3 and S4 not yet taken.
ADJ = 0 (the lead holding the servo; the bench in state S2 throughout):
 Z1 servo running, adj about -19.3 ppm: -38.3 and -35.3 dB (S2 above); f_m 10,389 to 10,423 Hz.
 Z2 servo stopped, adj exactly 0 (read back 0.000000 ppb), 19:04 to 19:06Z: the even-harmonic position against the odd
    carrier -20.4 dB at 30.5 MHz and -10.6 dB at 91 MHz; PREDICTED -20.3 and -10.6 (delta 1.0 ns); f_m 7,999.5 Hz
    (predicted 8,000). The comb's rate +19.3 ppm in the R2's time, fitted.
 Z3 servo running again (stepped, pins re-established 19:08:56Z), 19:09 to 19:11Z: -41.2 and -29.3 dB (floors).
SUPPORTED, both ways, to 0.1 dB: the 1.0 ns measured on 12-04 02:18Z was the truncation of the comb's edges onto the
8 ns tick at a frequency adjustment of exactly zero, where the rising edges' sub-tick phases (0, .25, .5, .75) and the
falling edges' (.125, .375, .625, .875) have mean truncations 1.000 ns apart. At a generic adjustment the two means are
equal and what remains (0.05 to 0.14 ns here) is the pin's own asymmetry. At adj = 0, f_m = 32 kHz / 4, so the even
harmonics coincide with the odd ladder's fourth-order sidebands: the same thing seen two ways.
NOT TESTED: other rational points (any adj where the half-period's tick count has a small denominator); adj = 0 on
MadHat's card.
