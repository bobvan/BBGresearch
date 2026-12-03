# Written before the look (Caleb, 2026-12-03): is the watermark's comb in the Airspy Mini's captures on the test leg?

Mini (airspy-2E9C7DD7) on the test leg's second split port since 03:01Z; the X310 BasicRX on the other port. The comb is
MadHat's (its i210 SDP1, established by bbgld in daemon mode; 32,000 Hz PEROUT, so 64 kHz line spacing where the even
family is weak). Capture: 1 s at 6 MS/s, gains 5/5/5, tunes 30.5, 91 and 587 MHz, tools/airspy_baseline.py at main
1b4aeb5 with --keep. Analysis on gt: skip the first 65,536 samples, resample 6 -> 2.4 MS/s (scipy resample_poly 2/5, so
the 32 kHz grid is a whole number of bins, as tools/combverify.py requires), then combverify --rate 2.4e6 --declared 32000.

P1 DETECTION: at every tune the best-scoring candidate is 32 kHz or 64 kHz, AND it beats every candidate that is not a
multiple or submultiple of 32 kHz (8, 12.5, 25, 50, 100 kHz) by at least 6 dB. (16 kHz scores partially by
construction on a 32 kHz comb and is not a rival.)
P2 WHICH GRID: 64 kHz wins at 30.5 and 91 MHz, where the i210's 212 ps puts the even family 34 and 24 dB under the odd.
At 587 MHz (evens about 8 dB under, and the sideband displacement at UHF) no prediction is made.
FAIL of P1 at a tune: the comb is not shown at that tune in this receiver; reported with the scores. Nothing is concluded
about the receiver from a failure at one tune alone: the test leg's level at that tune is not known.
Converter clip fraction is read and reported for each capture.
