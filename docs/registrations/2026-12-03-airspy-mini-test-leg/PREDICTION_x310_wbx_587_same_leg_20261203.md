# Written before the look (Caleb, 2026-12-03 03:5xZ): the X310 on the test leg at 587 MHz, as the same-leg control

Context: the Airspy Mini on the test leg's second split port did NOT see the comb at 587 MHz at comb pad 13 dB (03:09Z,
03:37Z) nor at 3 dB (03:43Z), while S1 held (+10.3 dB at 30.5 MHz; restored at 03:49Z within 0.1 dB). Pad restored
03:48Z, a re-made joint. Bob may move the test leg's X310 cable from the BasicRX to a WBX input (which port and what it
displaces: not yet known to me; recorded when he says).
CAPTURE: X310 WBX at 587 MHz, 4 MS/s (200 MHz / 50, so the 32 kHz grid is a whole 125 bins), external 10 MHz and PPS,
2 s, at two WBX gains 10 dB apart, chosen low first; read the strongest carrier in band at both (it must rise 10 +-1.5 dB,
or that pair is not linear and is not scored) and the sample peak. The Mini on the other port at 5/5/5 throughout,
recorded as such (the lead's caveat: the X310's network now includes the Mini's input).
RULE: tools/combverify.py --rate 4e6 --declared 32000; SEEN = best is 32 or 64 kHz AND beats each of 12.5, 25, 50 and
100 kHz by 6 dB. Scored at the higher gain of the linear pair.
NO PREDICTION OF THE OUTCOME: I have no level for the comb at 587 MHz on this leg. Readings:
- X310 SEEN, Mini not: the leg carries the comb at 587 MHz, and this Mini at gains 5/5/5 misses it at that level: a
  receiver finding at UHF for this unit and setting, to be followed by a gain sweep on the Mini before it is called a
  limit of the receiver.
- X310 NOT seen: the leg carries too little comb at 587 MHz for either receiver; the Mini is not implicated, and the
  comparison needs more comb (or a different leg) to say anything.
- X310 seen only at the lower gain or not linear: void, reported.
