# Written before the look (Caleb, 2026-12-03 ~04:0xZ): the comb at an EMPTY UHF tune, X310 and Mini on the same test leg

Why: at 587 MHz (inside ch33) neither receiver saw the comb, which is "not seen by this detector inside an occupied
channel", not a finding about the leg or the Mini. Tune: 611 MHz, the centre of ch37 (608-614 MHz), Survey's pick BY RULE
(US radio-astronomy channel, no TV allocation; LTE band 71 starts at 617; shared with low-power WMTS near hospitals);
she has no measurement that vouches for it. 3 MHz clear each side, not 4.
CAPTURES: X310 WBX TX/RX (the test leg, direct), 4 MS/s, 2 s, WBX gains 16.5 and 26.5 dB, fresh device per gain,
external reference asserted, RX only. Airspy Mini on the leg's other port, 6 MS/s, 1 s, gains 5/5/5, resampled to
2.4 MS/s. Comb pad 13 dB (restored 03:48Z). In gaps of the overnight run.
EMPTINESS, looked at once and reported: the X310's in-band mean power at 611 MHz against 587 MHz at the same gain
(26.5 dB: -91.1 dB at 587), and any line more than 10 dB over the median other than on the comb's grid. If 611 MHz is
NOT quiet by that look, the detection below is reported but not interpreted.
LINEARITY: X310 in-band mean power rises 10 +-1.5 dB between its two gains (the method of the 587 MHz deviation, now
registered), and no converter sample at the rails on the Mini.
DETECTION: combverify, SEEN = best is 32 or 64 kHz AND beats each of 12.5, 25, 50 and 100 kHz by 6 dB. X310 scored at
26.5 dB; Mini at 5/5/5.
EXPECTATION, without a number: SEEN on the X310, because the 587 MHz failure is attributed to the 8VSB signal; the Mini
not predicted. Readings:
- both SEEN: 587 MHz was the channel, not the leg or the receiver; at this level the Mini detects a UHF comb.
- X310 SEEN, Mini not: this Mini at 5/5/5 misses a UHF comb that the X310 sees on the same leg (then a Mini gain sweep).
- neither: the leg's comb at 611 MHz is too weak for 2 s and 1 s captures by this detector; not separated further.
- Mini SEEN, X310 not: reported as it stands.
