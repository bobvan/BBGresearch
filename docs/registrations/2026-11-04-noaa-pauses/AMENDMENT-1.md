# Pre-read amendment 1 to noaapauses.py (sha 490331ca...), registered BEFORE the 2026-11-04 NOAA record is read

Source: Caleb's review. The tool is unchanged. This governs how its P2 is READ, computed by `noaa_amend1.py` (read-only, importing
the frozen scorer).

**Rule.** P2 reads CYCLE-PREDICTABLE only if, on the clean-block sequence with a 10 s moving mean subtracted:
- r_hp(L) >= 0.30 at the best lag L in [60 s, 20 min];
- its excess over the median of r_hp at L ± 10–30 s is >= 0.15;
- and likewise at 2L when 2L <= record/2 (r_hp(2L) >= 0.20, excess >= 0.15).

Otherwise NOT SHOWN, whatever the frozen tool's own P2 prints.

**Why.** Real speech's density changes segment to segment, so the autocorrelation is broadly positive out to minutes. A verbatim
loop repeats sample for sample and makes a sharp peak; slow modulation makes shoulders.

**Fired before the read (helper selftest plus harsher controls):**
- verbatim 150 s loop: frozen r 0.913 / amended r_hp 0.912, excess 0.912. CYCLE-PREDICTABLE both.
- non-repeating, slow density: frozen 0.045 / amended 0.037. NOT SHOWN both.
- harsh alternating density, irregular segments: frozen r 0.189 (r_2L 0.121) / amended 0.036.
- harsh alternating density, quasi-periodic ~120 s segments, no verbatim repeat: frozen r 0.257, r_2L 0.209 (within 0.04 of its
  bar) / amended 0.040.

So density modulation pushes the frozen statistic toward its threshold, and the amended read is immune to it here.
