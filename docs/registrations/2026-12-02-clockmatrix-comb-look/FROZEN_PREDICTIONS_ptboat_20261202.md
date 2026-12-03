# FROZEN before any look at the second board (ptBoat): predictions and order (Caleb, 2026-12-02)

A second Timebeat host, outputs "10 MHz", "Freq A", "Freq B" at its panel, on the same tinySA Ultra (clkPoC3, moved to
the bench: the by-id path is re-read, not assumed). Tool: tools/tinysa_look.py at main 286c1e4 (the commit on the host
is stated in the record), and crosstalk_from_records.py (hash below in the notice) on the saved sweeps. Properties
only. PePPAR-Fix makes every write, on Bob's go to them. Two questions: does the first board's result repeat; can two
outputs carry two different combs at once (what a vernier pair needs).

## Order
0. Re-read the analyzer's path; a safety read at the fundamental with the internal attenuator at 31 dB (stop above
   -10 dBm). 
1. control_load: the path's source end on 50 ohm, the four spans, both passes. THIS is also the load control owed from
   the first look, and it supplies the line threshold: its own maximum in each span plus 3 dB.
2. before: each output AS IT IS, at its fundamental and odd harmonics to 150 MHz (the path's shape: the pad and the
   capacitor are RE-DETERMINED from this, not assumed to be the parts of the first look), and the four spans.
3. S1: one output written to 32,000 Hz. Sweep that connector.
4. S2: a second output written to 31,250 Hz, the first left running. Sweep EACH connector.
Spans as before: 224 kHz at 91, 151, 251, 351 MHz, RBW 1000 Hz, three scans; then 80 kHz, RBW 200 Hz, two scans. In
these spans every odd line of one comb is at least 5.8 kHz from every harmonic of the other (computed, all four).

## Predictions
- Q1 (S1, the first board's MEASURED property as the prediction): lines at the odd harmonics of 32,000 Hz only. No
  even line above the threshold; where the odd lines are at least 20 dB over it, that is evens at least 20 dB under.
  FAILS if an even line is seen within 20 dB of the odd ones at 91, 151 or 251 MHz.
- Q2 (S1): no off-harmonic line above the threshold in any span.
- Q3 (S1, level): odd lines within 3 dB of the first board's (-92.7, -95.1, -97.3 dBm at 91, 151, 251 MHz) AFTER
  correcting for the difference in path found at step 2; if the path cannot be determined to 2 dB, Q3 is not scored.
  351 MHz is reported, not scored (it did not fit on the first board).
- Q4 (S2, each connector shows its own comb): on the 32,000 Hz connector the lines are those of S1, at the same level
  within 1 dB; on the 31,250 Hz connector, odd harmonics of 31,250 Hz only.
- Q5 (S2, crosstalk, the new thing): on each connector, NO line at the other comb's odd-harmonic positions above the
  threshold. I have no basis for a number, so this is registered as an expectation with its bound reported, and the
  decision level is stated instead: a leak WEAKER than 30 dB under the connector's own lines is negligible for a
  vernier pair; a leak STRONGER than 20 dB under is a finding that matters; between, it is reported. If the analyzer's
  bound through this path is weaker than 20 dB, I say so and ask for less pad before anything is concluded.
- Q6 (S2 against S1): writing the second output does not move the first: its odd lines within 1 dB of S1.

## Not decided by this look
Usability (receivers); the combs' relative phase and whether it is fixed (a vernier needs that: a receiver's job);
anything above 351 MHz; behavior over time.
