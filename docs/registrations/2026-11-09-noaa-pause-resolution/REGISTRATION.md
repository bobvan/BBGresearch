# NOAA Weather Radio in-pause carrier-phase RESOLUTION (Survey, 2026-11-09, Bob's request). Registered before computing.
Data (the only kept NOAA-band raw): MadHat NANO1 watermark-proof captures, 2026-11-08 16:00:00Z and 20:00:00Z, 6.0 s each,
2.048 MS/s, tuned 162.55 MHz, gain 29.7 dB, DB8e feed. Primary channel KZZ81 162.425 MHz (21.7 dB channel power over
median). Secondary KWO39 162.550 MHz (17.4 dB; at the tune centre, so DC-offset-exposed; reported, flagged).
Method:
1. Narrow lines > 25 dB over a ±2 kHz running median, outside ±400 Hz of the channel centre, are notched (the watermark comb
   and its sidebands), as in noaa_twosite.py.
2. Channel to baseband; resample to 15 kS/s; low-pass ±7.5 kHz.
3. 50 ms blocks: coherent fraction cf = abs(Σ z·e^(−j2πf̂t))² / (N Σ abs(z)²), with f̂ the block's FFT peak. Clean iff
   cf ≥ 0.60 (noaapauses.py's frozen CF_THR).
4. A RUN is ≥ 2 consecutive clean blocks. Per run:
   - unwrap the phase after removing the run's own frequency;
   - estimate the phase at the run's midpoint separately from its first and second halves (linear fit each);
   - d = the difference.
5. Resolution at τ = the run length = sd(d)/2 over runs, as phase in radians, converted to time as σ_t = σ_φ / (2π × 162.425 MHz).
   Report n runs, the median run length, and σ_t in ps and ns. Also report the cell (6.157 ns) and dynamic range
   log10(cell / σ_t).
Bound: two 6 s captures, one site, the DB8e (UHF antenna) feed; the precision is SNR-limited for this receiver and antenna,
and the transmitter's frequency wander inside a run is removed by the per-run frequency fit, not measured.
