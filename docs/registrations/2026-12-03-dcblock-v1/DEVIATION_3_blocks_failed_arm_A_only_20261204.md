# DEVIATION 3, filed 2026-12-04 02:2xZ BEFORE the arm-A captures are taken or read
The DC blocks FAILED during the pad handling (Bob's scope, about 01:5xZ: "the signal is lost in the DC blocks"; at
23:50-23:51Z with the blocks in, the comb and PPS reached the X310 normally). Bob shorted them at 20:08 CST (02:08Z). The
10 -> 20 dB linearity step passed with them shorted (9.8 dB at 5.3 MHz, 10.0 dB at 10.3 MHz, 02:15Z); pad back to 10 dB
at 20:18 CST (02:18Z).
CONSEQUENCE: arm B cannot be run tonight, so the A-B comparison (T12 and T4 between arms, and the PASS for Bob's
question) is NOT made; it waits for replaced capacitors and a new run under this registration. What runs now: ARM A
ONLY, 6 repetitions at 5 and 10 MHz, window --x310-pre 0.813 --x310-span 0.6 (the PHC-second edge placed 0.3 s in).
Scored from it, unchanged in definition: T3 (delta by SDP0 state), T4 (levels, sample peak), T12 (the PPS-to-comb
offset and its scatter within the arm), and T5, which the registration placed in arm B "with the pins near rating":
in arm A the pins are ALSO within rating (DC through 560 ohm and 1 kOhm: about 5.6 mA and 1.6 mA average), so T5 is
evaluated in arm A with the same numeric readings (HIGH-minus-LOW even-family difference at 5 MHz: under 2.0 dB
SHRINKS, 5.1 to 9.1 dB STAYS, between PARTIAL), labeled as arm A. T0 (Bob's meter) is taken later in arm A.
