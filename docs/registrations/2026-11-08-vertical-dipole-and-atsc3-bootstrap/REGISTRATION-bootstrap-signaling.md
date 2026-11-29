# Decode ATSC 3.0 bootstrap symbols 1-3 (A/321 minor version 0) from H_tv207 / V_tv207 — registered before decoding
Method: for each confirmed bootstrap (fib/0x019D, peak >= 100 x median), take part A of symbols 1-3 (BCA: A begins 1024
samples @6.144 MS/s into the symbol; symbol length 3072 = 1200 samples @2.4 MS/s), 800-point FFT (3 kHz bins = the
subcarriers), multiply by conj of the known symbol-n subcarrier values (ZC root 137 x PN continued for symbol n), and
search the cyclic shift M in 0..2047 (both signs of the phase ramp) maximising |sum|. The common fractional-timing
ramp is taken from symbol 0 the same way and removed. Relative shift M~n = (Mn - Mn-1) mod 2048.
## Predictions (each CONFIRMED or NOT)
- (S1) structure: in >= 90 % of bootstraps, every M~n has its low three bits = 100 (A/321 5.3.2 with N_b = 8: m2 = 1,
  m1 = m0 = 0). This also fixes the sign convention; if neither sign meets it, the decode is VOID.
- (S2) min_time_to_next decodes to X = 3 (window 200-250 ms) in >= 90 %, consistent with the measured 246.445 ms.
- (S3) system_bandwidth = 00 (6 MHz) in >= 90 %.
- (S4) bsr_coefficient in 0..80 and preamble_structure identical in >= 90 % (they describe the station's configuration).
Reported: the decoded post-bootstrap sample rate (N + 16) x 0.384 MHz, preamble_structure (to be looked up in A/322),
and the ea_wake_up bits.
