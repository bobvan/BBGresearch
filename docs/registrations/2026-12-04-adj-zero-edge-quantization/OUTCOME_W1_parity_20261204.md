# Outcome W1 (which comb family carries UHF), scored against the frozen registration (ecdbfb44...). Caleb, 2026-12-04 18:5xZ
Method (as agreed with the lead before any look: from the FOLDED spectrum, not the nominal lines): fold_parity.py
(723cb703...) folds the fine power spectrum modulo 64 kHz, median over the periods in band; fold_assign.py (ab985ca0...)
fits the sawtooth rate f_m and a common offset and sums each ladder: base 32 kHz (ODD harmonics) or 0 (EVEN), orders
integer or half-integer. Chain as frozen (DB8e -> V1's tee -> dividers); V1's block jumpers: state NOT known to me.
LonSky's servo at about -19.26 ppm; fitted f_m 10,367 to 10,409 Hz.
REGISTERED PREDICTION: at 587 MHz the EVEN family dominates by 8 to 14 dB (delta = 1.0 ns, from the HF run of 12-04
02:18Z). RESULT: FAILED, on every receiver. The ODD family, integer orders, dominates; the even integer orders are 20 to
22 dB BELOW it:
| tune | receiver | dominant: odd, order | even, integer orders | even, half orders | odd, half orders |
| 611 MHz | X310 (17:43Z) | +5, 42.9 dB over the fold floor | -22.1 dB | -2.9 dB | -24.4 dB |
| 611 MHz | R2 | +5, 41.5 | -21.2 | -3.7 | -21.6 |
| 611 MHz | RSPduo | +5, 40.3 | -20.4 | -3.4 | -22.4 |
| 587 MHz (inside ch33) | R2 | +5, 28.6 | -19.9 | -3.9 | -22.4 |
| 587 MHz | RSPduo | +5, 27.9 | -21.1 | -3.8 | -23.2 |
| 519 MHz | R2 | +4, 32.3 | -21.6 | -5.3 | -24.7 |
| 519 MHz | RSPduo | +4, 32.4 | -22.0 | -5.3 | -24.2 |
| 251 MHz | R2 (gains 5/5/5) | +2, 33.7 | -23.5 | -14.8 | -29.3 |
| 91 MHz | R2 | +1 (and 0), 31.5 | -28.2 (at the floor: a bound) | -19.0 | -29.5 |
| 30.5 MHz | R2 | 0 (and 1), 42.3 | -39.8 (at the floor: a bound) | -29.0 | -40.3 |
(captures 18:43 to 18:46Z except the X310's.)
WHAT IT SHOWS:
1. In THIS configuration the even/odd split read as an edge displacement is about 0.05 to 0.14 ns (51 ps at 519 MHz,
   85 at 251, at most 136 at 91 and 107 at 30.5 MHz), NOT 1.0 ns. So delta on this card moved by about a factor of ten
   between last night's line (V1 into a 50 ohm load and the X310's BasicRX, blocks shorted) and today's (V1 into the
   DB8e and two dividers; block state unknown). Third time the load has set it: delta is a property of the pin WITH its
   line, and must be measured on each London line as built. The 1.0 ns table for London (odd null near 500 MHz) does
   NOT apply to this chain; it is withdrawn as a general statement.
2. The dominant odd line at UHF is a SIDEBAND, of order M = f x 8 ns to within rounding (4 at 519 MHz: 4.15; 5 at 587 and
   611: 4.70, 4.89; 2 at 251: 2.01; 1 at 91; 0 at 30.5): the 8 ns edge tick again, on a second card and host. A search
   at the nominal n x 32 kHz positions looks at a weak component: at UHF use the 32 kHz fold (combverify), and for any
   line frequency identify the order.
3. A second ladder, 3 to 5 dB under the dominant one at 519 to 611 MHz and falling away below (-15 dB at 251, -19 at 91,
   -29 at 30.5 MHz), sits at half orders from the even base: the period-2 subharmonic already recorded on MadHat's card
   (its half orders -6.8 dB at 519 MHz, -0.8 at 700 MHz), growing with frequency the same way.
4. All three receivers agree within 2 dB on every ladder: the pattern is the comb's, not a receiver's.
