# Amendment 3 to the tie-test registration (Caleb, 2026-11-25, before any capture of the run)

Cause: writing the scorer against synthetic data. Two things the registration did not say.
1. ONE STRAIGHT LINE is removed from D before scoring (the median slope of pairs of rows within a chain block, 10 to
   15 minutes apart). The two reductions may fold on slightly different nominal field periods, and A and B are on two time
   scales of slightly different rate; either gives D a constant slope, which is not a slip. A line can neither make nor
   hide a step. The slope removed is printed.
2. THE COUNT in the verdict "K of N ties slipped" is of slip EVENTS: a tie pair whose n differs from the n of the tie
   pair before it in the same block. One slip moves every later tie pair of its block, and counting those would count
   one event many times. The number of tie pairs standing off by whole cells is printed too.
3. Across blocks, the block reference is reduced modulo the field period and then modulo the cell before it is compared
   (a block's arbitrary anchor may differ by whole field periods).
Scorer: score_tie.py, sha256 2b628bafe2792f292d4f842cb7dd0b3ab6813ade3f6408738ba0e4c90f6f761b. Its selftest (T3's synthetic form: clean case
clean; two cells injected at one tie found as ONE event of +2) passes on synthetic data. It has seen no row of the run.
The X310 input format is as Survey described it on 11-25 (t0_full_secs, t0_frac_secs, clean, v_s); if her rows differ,
only the loader changes, and that change is recorded as a deviation with a new hash before D is formed.
