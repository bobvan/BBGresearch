# Registered before the toggle (Caleb, 2026-12-05 ~03:4xZ): is the PPS visible at UHF on J2 as built?
Chain: three-line board J2 (comb 1 kOhm + 15 pF, PPS 560 ohm + 33 pF) on a tee; the Airspy R2 directly on the tee's
receiver side; antenna side as Bob last stated (DB8e through the CM amplifier/splitter). The lead toggles SDP0 between
two DRIVEN states with establish() (the comb's epoch moves each time; captures only after his word): A = 1 Hz, B = 5 Hz,
A again. In each state: R2, 3.3 s at 30.5 MHz (gains 5/5/5) and at 611 MHz (10/10/10); pps_slot.py with its top slots.
PREDICTIONS. A 1 Hz square has an edge every 0.5 s: ONE slot in the half-second fold. A 5 Hz square has an edge every
0.1 s: FIVE slots, 6,400 comb-edge slots apart.
- 30.5 MHz (the control): A: one slot 5 to 9 dB over the median, nothing else over 1.5 dB. B: five slots within 2 dB of
  each other, 6,400 apart (modulo 32,000), each 5 to 9 dB over the median. A again: one slot.
  If the control does not show this, the test is void and nothing is concluded at 611 MHz.
- 611 MHz: VISIBLE if state B shows five slots 6,400 apart, each above every slot outside that set, and state A one.
  NOT VISIBLE if in both states the largest slots are not on that pattern (as read at 03:29Z: largest equal to second).
  I expect NOT VISIBLE.
