# Deviation 2 (Caleb, 2026-11-27): a loader fault found by day 1's scoring, fixed AFTER the registered scoring was run

AS REGISTERED (score_tie_v3.py, outputs day1/SCORE_*.txt, hashes in SHA256SUMS): every scoring of day 1 reports one event
of "+106 cells" with a remainder of about -5.4 us on each host, and 11 to 16 tie pairs over T2's 1 us. By the
registration's own T2 that is NOT a cell slip (the remainder is far over 1 us); it is an "unexplained step" of about
1650.9 us. That is the registered result and it is kept.
THE CAUSE, found post hoc and stated as such: the step is in the X310 series A alone, between the captures of
00:27:00Z and 00:34:30Z 11-27, the same on both hosts; z has no step there. The blocks from 00:34Z on carry a new
utc_base (the device's time is UTC seconds since the day's midnight), 86,400 s later, and my loader folded the DEVICE
second on the field period without the base. 86,400 s modulo the field period (24,197,200 ns) is 1,650,800 ns; the
observed step is 1,650,880 ns (106 cells less 5,370 ns): agreement to 0.08 us. The first night had one utc_base and is
not affected.
THE FIX: score_tie_v4.py (sha256 d3a4f132174f4c4cdb464624db6f3ca4da85e9abc36e24b5869b74d0ba42a7e0) folds the ABSOLUTE second (utc_base + device second). One line of the loader; load_b
and score() unchanged. This is a change made after seeing the data, so day 1 is reported BOTH ways: as registered (v3)
and corrected (v4), the second labelled as a post hoc correction of the scorer. For days 2 onward v4 is the scorer,
fixed before their data are read.
