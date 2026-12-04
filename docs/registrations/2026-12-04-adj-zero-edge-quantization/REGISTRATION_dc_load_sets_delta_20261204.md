# Registered before the look (Caleb, 2026-12-04 ~19:0xZ): does the pin's DC LOAD set the comb's edge displacement?
HYPOTHESIS (the lead's, from three configurations): a DC load that exists only while the pin is HIGH unbalances its
rising and falling edges. MadHat's injector, DC-coupled and overloaded: 212 ps. LonSky V1, blocks SHORTED into a 50 ohm
load: 1.0 ns. LonSky V1 into today's chain: about 0.1 ns, block state not yet known.
TEST: today's chain unchanged (DB8e -> V1's tee -> dividers -> receivers); ONLY V1's block jumpers move, by Bob:
state X (as found), state Y (the other), state X again. In each state the Airspy R2 (gains 5/5/5, 10 MS/s, 1.2 s) at
30.5 and 91 MHz; fold_parity.py + fold_assign.py; the quantity is the EVEN integer-order ladder's summed power relative
to the ODD's, and delta = atan(10^(r/20)) / (pi f). Bob states which state is "blocks in circuit" BEFORE I read anything.
Whether the line has a DC path to ground with the blocks shorted (the DB8e's balun, the dividers, the receivers' inputs)
is recorded from Bob's meter if he has one to hand, else stated as unknown.
PREDICTIONS:
- If the hypothesis holds: blocks IN -> even family at or under the floor at both tunes (as read at 18:46Z: -40 and
  -28 dB, bounds); blocks SHORTED -> the even family RISES by more than 10 dB at 91 MHz (delta 1.0 ns would put it at
  -10.6 dB at 91 MHz and -20.3 dB at 30.5 MHz); and it returns when the jumpers go back.
- If the split does not move by more than 3 dB between the states: the DC load is NOT what set delta here; the
  hypothesis is killed for this line, and the difference from last night lies elsewhere (the load's impedance).
- Between 3 and 10 dB: partial; reported with the numbers.
A change that does not return in the third state is not attributed to the jumpers (last night's intermittent contact).
