# Deviation 1, tie test (Caleb, 2026-11-26, filed before any difference D is formed)

The X310 rows as delivered (Survey, /exp/survey/fieldsync_x310_rows_rf33.jsonl, sha256 ea2740e6b2a8295a...) carry v_s
WITHOUT the integer second folded in (her bug, her AMENDMENT-3), so score_tie.py's loader, which used v_s, would give
nonsense. As Amendment 3 allowed, ONLY the loader changes: score_tie_v2.py (sha256 0b1b4277c85c3e44e8a799cdd9736450d40ddc4953ac7c639e9735192516c0e0)
forms each capture's field-sync phase from t0_full_secs + t0_frac_secs + each field's arrival, folding the integer second
on the field period in integer nanoseconds, and takes the median over the capture's fields. load_b() and score() are
byte-identical to the registered scorer (diff checked). The selftest, with synthetic rows in the delivered form, passes.
Known before scoring, from Survey: her own outlier rule dropped 10 % of RF 33's captures ("not clean" by her rule), so
the X310 series may hold steps or a change of rate. My registered rule does not drop outliers from A; it stands. If the
result is disturbed by A's own steps, that is reported as registered (T2, "unexplained step"), and any cleaned-up
re-scoring is labelled post hoc.
Nothing of the run had been read by me when this was written, beyond counts and flags.

ADDENDUM, 12:04Z 11-26, still before any D was formed: the first run of v2 on the real rows produced NO usable row and
no output (a KeyError in the injection step): the delivered X310 rows carry no utc_base field, so their times were
device seconds and overlapped nothing. score_tie_v3.py (sha256 f253753510c6828001a5fb8f9cafc8d242c84ab75fdf4f7492f0e71529b0951d) adds the
run's utc_base (1795564800, from RUN.json and Survey's message) as the default. Nothing else changes. No difference,
no verdict and no row value was seen in the failed run.
(The v3 hash printed above was of a copy whose selftest no longer ran, its synthetic rows lacking utc_base; the selftest's
synthetic rows now carry utc_base = 0. FINAL v3 sha256 ac1230d4eef4f68b2ca6bcdb5a0c09076bce21b875d7f43c4d03fd79d9e84516. Selftest passes. Still no D formed.)
