# Registered before the look (Caleb, 2026-12-04 ~19:0xZ): is last night's 1.0 ns the edge quantization at adj = 0?
DERIVED: the comb's half-period is 1953.125 ticks of 8 ns. At a frequency adjustment of exactly zero the rising edges'
sub-tick phases are 0, .25, .5, .75 and the falling edges' .125, .375, .625, .875, so truncation moves the falling edges
1.000 ns earlier than the rising ones on average: a fixed edge displacement of 1.0 ns. At a generic adjustment both
means are equal (computed: -0.002 ns at -19.3 ppm).
TEST (the lead holds LonSky's servo): today's chain, state as it then is (recorded); the R2 at 30.5 and 91 MHz, gains
5/5/5, fold_parity + fold_assign, the EVEN integer ladder against the ODD:
 Z1 servo running (adj about -19.3 ppm): at the floor (today: -38 and -35 dB).
 Z2 servo stopped, adj set to exactly 0 (no step): PREDICTED -20.3 dB at 30.5 MHz and -10.6 dB at 91 MHz, each within
    3 dB; and f_m becomes 8000 Hz (fitted within 20 Hz).
 Z3 servo running again: back to the floor.
SUPPORTED if Z2 is within 3 dB of both figures and Z3 returns. NOT SUPPORTED if Z2 stays within 3 dB of Z1.
If supported, the arm-A page's attribution of 1.0 ns to "that driver in that circuit" is wrong and is corrected.
