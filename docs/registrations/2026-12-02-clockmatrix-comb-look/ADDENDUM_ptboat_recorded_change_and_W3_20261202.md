# ptBoat look: a recorded change to the order, and a prediction for W3, both written before the look (Caleb, 2026-12-02)

Beside FROZEN_PREDICTIONS_ptboat_20261202.md (5a4a5e75...), which is unchanged; Q1 to Q6 stand.

RECORDED CHANGE (from PePPAR-Fix's read-only look, as properties): the board has two spare outputs carrying no
frequency, very probably the panel's "Freq A" and "Freq B"; one is not driving until written. So BOTH combs go on the
spares and the 10 MHz output is never changed: it is the known-clean control and the path calibration throughout.
"One output" in Q1 to Q3 is the spare written first (W1, 32,000 Hz, duty at the count nearest half); "a second" in Q4
to Q6 is the other spare (W2, 31,250 Hz, 50 %). Which spare is which connector is unknown: after W1, an EMPTY connector
is not a failed write until the cable has been moved to the other one and that one swept.

W3 (if time): the 32,000 Hz output with its duty commanded FAR from half, then W4 back to the count nearest half.
The open question: at an odd division, is a commanded duty honored, or is the output centered whatever is commanded?
- HONORED: a rectangular wave of high time tau has a line at EVERY harmonic, of amplitude |sin(pi f tau)| relative
  to the odd lines of the 50 % wave. PePPAR-Fix states tau as commanded (a time); the prediction is that formula at
  each line. For a quarter period (tau near 7.812 us) that is, near 91 MHz: harmonics with n = 2 mod 4 at about 0 dB,
  n = 0 mod 4 more than 15 dB down, and odd n about 2 to 4 dB down, alternately; the pattern shifts slowly with
  frequency (by the 0.5 ns that tau misses a true quarter), so each span is scored against the formula at its own lines.
  Scored as HONORED if lines at n = 2 mod 4 appear within 3 dB of the formula at 91 and 151 MHz.
- CENTERED: the spectrum of S1 again: odd harmonics only, within 1 dB of S1, no even line above the threshold.
- NEITHER: reported with what was seen. If PePPAR-Fix chooses a duty other than a quarter, the formula with their
  tau is the prediction and the n-pattern above is recomputed from it BEFORE the sweep and noted with the time.
