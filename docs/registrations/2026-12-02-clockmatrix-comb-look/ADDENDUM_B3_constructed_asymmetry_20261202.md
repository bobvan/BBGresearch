# ADDENDUM, written before B3: a constructed asymmetry, so the detector is made to fire (Caleb, 2026-12-02)

Not part of FROZEN_PREDICTIONS_arm_B_20261202.md (165fa23d...), which stands with its result: P2 FAILED the look.
WHY: no even line has been seen on three configurations of this output (10 MHz, B1, B2), so nothing today shows that
this path and script CAN see an even family when one exists. An absence from a detector that has never fired is not
evidence (the lead's proposal; our own rule).
B3: 31,250 Hz (an even division) with the duty setting ONE COUNT off half. Same path, same script, same two passes
(RBW 1000 Hz and 200 Hz), --fc 31250. B1's odd medians are the reference: -92.6, -95.2, -97.6, -107.8 dBm at
91, 151, 251, 351 MHz. Three outcomes, written before the look (the law: even/odd = |tan(pi delta f)|, the odd family
scaled by |cos|, the even by |sin|):

OUTCOME X: the count is in whole source periods as PePPAR-Fix believes; delta = 2.0 ns (the odd family nulls at 250 MHz)
   91 MHz: even - odd   -3.8 dB; odd family changes by   -1.5 dB; even family at   -5.3 dB re B1's odd lines
  151 MHz: even - odd   +2.9 dB; odd family changes by   -4.7 dB; even family at   -1.8 dB re B1's odd lines
  251 MHz: even - odd  +44.0 dB; odd family changes by  -44.0 dB; even family at   -0.0 dB re B1's odd lines
  351 MHz: even - odd   +2.7 dB; odd family changes by   -4.5 dB; even family at   -1.9 dB re B1's odd lines
OUTCOME Y: the stage counts at twice that rate; delta = 1.0 ns (the old B2 table)
   91 MHz: even - odd  -10.6 dB; odd family changes by   -0.4 dB; even family at  -11.0 dB re B1's odd lines
  151 MHz: even - odd   -5.8 dB; odd family changes by   -1.0 dB; even family at   -6.8 dB re B1's odd lines
  251 MHz: even - odd   +0.1 dB; odd family changes by   -3.0 dB; even family at   -3.0 dB re B1's odd lines
  351 MHz: even - odd   +5.9 dB; odd family changes by   -6.9 dB; even family at   -1.0 dB re B1's odd lines
OUTCOME Z: no even line again and the odd family within 1 dB of B1 at 91, 151 and 251 MHz: the duty setting does not act
  on this output, and the absence at B2 says nothing about an odd division's symmetry beyond what was measured.

SCORING: the outcome is the one whose even - odd is within 3 dB at 91 and 151 MHz (both families should be readable
there under X and Y) AND whose odd-family change from B1 is within 2 dB at 251 MHz (X: the odd lines gone, more than
15 dB down; Y: 3 dB down). If none of X, Y, Z fits, that is reported, with the delta that fits each span.
WHAT B3 SETTLES: whether the path and script can see an even family (X or Y: yes, and then B2's absence is a real
bound, delta under about 0.15 ns at 32,000 Hz); and, for PePPAR-Fix, the size of one duty count in time, as a property.
After B3 the output is returned to 32,000 Hz (Bob wants it left there); one confirming sweep follows the restore.
