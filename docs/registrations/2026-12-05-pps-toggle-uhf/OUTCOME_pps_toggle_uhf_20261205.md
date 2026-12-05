# Outcome: is the PPS visible at UHF on J2 as built? Scored against a1c41c6c5e75474a. Caleb, 2026-12-05 03:47Z
Chain as registered: three-line board J2 (comb 1 kOhm + 15 pF, PPS 560 ohm + 33 pF), the Airspy R2 directly on the
tee, the DB8e through the CM amplifier/splitter on the antenna side (Bob's statement). The lead set each state with
establish() and gave the second; pins read 2 0 / 2 1 before each capture. pps_slot.py, 3.3 s, slots are comb-edge
positions in the half-second fold (32,000), indices relative to each capture's start.
| state | 30.5 MHz, gains 5/5/5 (the control) | 611 MHz, gains 10/10/10 |
| A 1 Hz, 03:36Z | ONE slot +5.1 dB; next +0.6 | largest +2.2, next +2.0, spread 0.81 dB |
| B 5 Hz, 03:44Z | FIVE slots at 787, 7187, 13587, 19987, 26387 (6,400 apart): +6.2, +6.4, +6.2, +7.1, +4.9 dB; next +0.7 | top five at 6541, 9529, 3023, 13241, 8269: +2.1 to +2.0 dB, NOT on the pattern |
| A 1 Hz, 03:46Z | ONE slot +6.6 dB; next +0.6 | largest +2.9, next +2.1, spread 0.85 dB |
CONTROL: passes as predicted in all three states (one, five 6,400 apart, one).
611 MHz: NOT VISIBLE, as registered: state B does not show the five-slot pattern. (The +2.9 dB slot in the last state A
is 0.8 dB over the next and is not counted: no pattern in B.)
BOUND: at 611 MHz in 3.3 s on this chain with an antenna on, a PPS edge adds less than about 2 dB to its comb-edge slot,
where it adds 5 to 7 dB from 30 to 75 MHz. NOT TESTED: 611 MHz with a 50 ohm load on the tee (antenna noise absent);
longer folds; other UHF tunes; why (less UHF content in SDP0's target-time edge than in SDP3's, or the two edges adding
with a varying RF phase) is not known.
SAME EVENING, for the VHF question (not registered; R2, same chain, gains 5/5/5, 03:38 to 03:43Z), largest / next:
40 MHz +6.4 / +1.1; 50 MHz +5.5 / +1.2; 60 MHz +6.1 / +1.3; 75 MHz +7.1 / +3.4; 91 MHz +0.7 / +0.6 with the converter
peak five times higher (0.173) and slot spread 0.15 dB: FM broadcast through the antenna, not the PPS's absence.
