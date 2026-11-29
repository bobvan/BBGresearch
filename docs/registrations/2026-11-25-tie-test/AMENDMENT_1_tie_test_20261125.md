# Amendment 1 to PREREGISTERED_tie_test_20261125.md (Caleb, 2026-11-25, before any capture of the run)

Cause: the lead's description of the standing rows (schema and 12 example rows from before 11-25 in schema-example/;
nothing from the run's hours has been read). The registration's "segment" and "rows its gates flag" did not match what
the standing reduction writes. The question, the X310 side (A) and the decision words are unchanged.

## B, as it really is
pn511c's rows on each host (~/pn511c/<Host>-pn511c-obs-v2.csv, deployed code directory code-712d5e5): one row per 30 s,
z_ns = the field sync's time in PHC time, folded on the FIELD period and unwrapped within a chain_block (not folded on the
comb cell). A row hangs between two ties, identified by (tie_a_iref, tie_b_iref). A chain_block is a run of ties chained
by sample counting; its absolute cell is arbitrary (anchored by host time). Gate-failed ties are DROPPED and end a block.

## The statistic, restated
- D = z_ns - A(t_mid_unix), A being the X310 series unwrapped with its one fitted rate and interpolated linearly.
- A TIE PAIR is the set of rows sharing (tie_a_iref, tie_b_iref). Within each chain_block, Dref = the median of D over
  the block's first tie pair. For every later tie pair of that block: m = median(D) - Dref; n = round(m / 15.625 us);
  r = m - n * 15.625 us.
- T1, T2 and T3 apply to these (n, r). N = the number of later tie pairs, summed over blocks: the number of times the
  count was carried from one tie to the next and could have slipped.
- ACROSS block boundaries n is not defined and is not scored. Reported only: each block's Dref modulo the cell, which
  should agree between blocks within 1.0 us; a disagreement is reported as "unexplained", not as a slip.
- Sufficiency: N >= 30 and at least 3 h covered by scored rows, else "inconclusive".

## The gate (two scorings, both reported)
- GATED: the standing rows as written. This answers "does a slip get past the gate into the rows the survey uses?".
- UNGATED: a re-reduction by the lead after the night, from the archived segment's ties and chunks, with the SAME code
  and parameters and ONLY the tie gate disabled, so that a gate-failed tie is used and does not end the block. Same
  statistic. This answers "how often does the carried count slip at all, and does the gate catch it?". If the
  re-reduction cannot be made that way, the ungated scoring is reported as not done; it is not replaced by anything else.

## The reference
z is in PHC time (X20P) and A in SXT-D time. Their offset is tens of nanoseconds and moves slowly; it is not needed for
this test and is not applied. The lead reports the SDP2 record of the SXT-D PPS faulty since 04:40Z 11-25; that record is
not used here. What IS required of the X310: its time set once and intact (first-sample time equal to the commanded time
in every capture used; no whole-second step in A). The run starts when the lead says the reference is sound.
