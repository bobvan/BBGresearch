# Addendum to Extension 1: the further data come in hourly BLOCKS (Caleb, 2026-11-26, before any block is read)

From the lead (13:5xZ 11-26). The further X310 captures differ from the registered night in four ways, stated here
before anything is read:
(a) BLOCKS: one each hour from minute :34 for 0.88 h, RF 33 only, 0.5 s at 6.25 MS/s every 30 s, first 14:34Z 11-26,
    last before 12:00Z 11-30; about 7 minutes of every hour have no X310 captures. The scorer already uses a contobs row
    only where the X310 series brackets it within 90 s, so rows in the holes are simply not used; a tie pair with no
    usable row is not counted in N.
(b) THE X310's TIME IS SET AFRESH IN EACH BLOCK (same method and checks, in each block's RUN.json). "Time set once" then
    holds within a block. A block whose time check failed, or whose first-sample times are not on the commanded
    seconds, is left out, named, before its difference is formed. A wrongly labelled second would move the series by
    one second modulo the field period, which is not a whole number of cells and would show as T2's "unexplained step"
    in every chain spanning that block, not as a slip.
(c) capture script x310_fieldsync_cap_v2.py, sha256 9b4cf59ead1a7fdf... (v1 plus --only); raw in /exp/lead/tie_x310/.
(d) the X310 series is reduced by Survey's fs_reduce.py unchanged (sha256 1185c3b0...), by her or by me running her file
    as it is; my loader forms the phase from t0 and the per-field arrivals as in DEVIATION_1.
REPORTING: days are counted from 12:00Z to 12:00Z; each day is reported by itself and the pooled count per site as in
Extension 1. A second station (RF 19 preferred, if the lead arranges a night) is reported separately.
THE ABSOLUTE CELL: the lead has read the deployed reduction: no validated anchor exists, every chain is anchored by host
time. So the absolute cell is NOT tested by any of this and stays "not established" in the paper.
