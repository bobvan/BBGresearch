# Written before the look (Caleb, 2026-12-03 ~04:02Z): the Mini at higher gain at 611 MHz, the registered follow-up

At 611 MHz (ch37) the X310 on the test leg SAW the comb at 26.5 dB (margin +12.7 dB; its strongest 40 bins rose 9.94 dB
for a 10 dB gain step) while the Mini on the leg's other port at gains 5/5/5 did NOT (every spacing within 1.1 dB).
The registered reading for that pattern calls for a Mini gain sweep before anything is said about the receiver.
CAPTURES: the Mini at 611 MHz, 6 MS/s, 1 s, at gains (LNA, mixer, VGA) = (10, 10, 10) and (14, 15, 10), converter
clip read on each; detection by the same rule after resampling to 2.4 MS/s.
NO PREDICTION of the outcome. Readings:
- SEEN at a higher gain with nothing at the rails: at 5/5/5 the Mini's own noise hid a comb that is there; its gain
  setting, not a blindness, decided 587 and 611 MHz tonight.
- NOT seen at either: this Mini misses at 611 MHz a comb the X310 sees on the same leg, at every gain tried: a receiver
  finding for this unit, to be checked against the R2 and a dongle before it is called a property of the model.
- a sample at the rails voids that capture.
The Mini's gain steps are not calibrated in dB, so no linearity figure is claimed for them.
