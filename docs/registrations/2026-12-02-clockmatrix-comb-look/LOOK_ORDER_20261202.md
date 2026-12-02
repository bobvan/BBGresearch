# The order of the tinySA look (Caleb, written before the look; the predictions are in FROZEN_PREDICTIONS_arm_B_20261202.md)

Analyzer: tinySA Ultra on clkPoC3, public clone ~/bbg/main (0ff95f8), opened only by its /dev/serial/by-id path and only
under the `tinysa` lock; the other by-id device there (a CH340) is another instrument and is never opened. I read the
analyzer; PePPAR-Fix makes every write to the board, on Bob's go to them; Hardy sets the pad (a DC block and at least
20 dB: the output is expected at +5 to +10 dBm with DC on it, the analyzer's limit is +6 dBm). Script: tinysa_look.py.
Spans: 224 kHz, 450 points, RBW 1 kHz requested (the readback is recorded), three scans power-averaged, centred at
91, 151, 251 and 351 MHz: ONE MHz above the frozen file's round tunes, so that no multiple of 10 MHz falls in a span
(at 31,250 Hz every multiple of 10 MHz is an even-harmonic position). The prediction is evaluated at each span's own
centre by the same law; the difference from the round tunes is under 0.2 dB.

1. control_load: the pad's source end on a 50 ohm load, all four spans (the analyzer's own lines and floor).
2. before: the output AS IT IS (believed 10 MHz), one span at 10 MHz and the four spans (its harmonics sit 1 MHz
   below each centre, outside the spans; anything inside them is noted). Level read here sets Hardy's final pad.
3. B1: after PePPAR-Fix writes 31,250 Hz with 50 % duty: the four spans with --fc 31250.
4. B2: after they write 32,000 Hz: the four spans with --fc 32000 --delta-ns 1.0.
5. control_load again, to show the analyzer did not change.
Each step is announced by the lead with the time of the write; I report what the analyzer read, as registered: a split
is READ only where the weak family clears the floor by 10 dB; P2 passes the look if within 3 dB at every readable span
and at least two are readable; P3 fails if any off-harmonic line is within 30 dB of the comb's lines.
