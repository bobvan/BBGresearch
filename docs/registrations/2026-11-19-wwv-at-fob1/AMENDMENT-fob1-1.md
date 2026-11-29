# AMENDMENT 1 to REGISTRATION-fob1 (Survey, written 2026-11-19T15:36:39Z by gt's clock)

Filed BEFORE any FoB1 HF sample was read. What I know of the step-1 capture is the lead's log line only (clean, codes
135/131, peak 0.638, rms 0.0352, implied rate +7.5 ppm). The capture has been PULLED to gt and not opened.

Reason: my scorer's selftest, on synthetic noise, showed the registered CARRIER threshold is an extreme-value test in
disguise. "A line at least 10 dB over the median within +-50 Hz", when the line is the LARGEST of N bins searched, is met
by noise alone about one time in eight for the +-2 Hz search and always for the +-100 Hz search (the largest of N
exponential bins sits near (ln N + 0.58) / ln 2 times the median). CLAUDE.md has this trap by name.

Changes:
1. CARRIER PRESENT iff the strongest line searched is at least
       10 log10( (ln N + 0.577) / ln 2 )  +  6 dB
   over the median within +-50 Hz, N = 2 x (search half-width in Hz) x (piece length in s), the number of independent bins
   searched. For a 35 s piece that is 14.9 dB for the +-2 Hz search on the comb's scale and 17.3 dB for the +-100 Hz search
   in the dongle's frame; for a 13 s piece 14.0 and 16.6 dB. This REPLACES "10 dB" wherever the carrier is judged
   (step 1, the noon verdict's CARRIER ONLY, and the series).
2. COMB LINE PRESENT stays "at least 10 dB over the median within +-2 kHz at 1 Hz resolution", and it is now stated HOW,
   because the same trap applies to a single spectrum: the spectrum is the AVERAGE of the piece's one-second periodograms
   (35 of them), in which the largest of the 600 bins searched sits about 2.5 dB over the median by chance. A present
   line's frequency is then refined coherently within +-1.5 Hz of that peak.
3. Nothing else changes. The tone rule is Caleb's and already compares both sidebands against a control level.
