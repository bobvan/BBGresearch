# Amendment 3 (Survey, 2026-11-26T12:02Z): a scorer bug, found on the FIRST scoring of the run. Filed after seeing output.
The hashed scorer's first and only run on the whole data (RESULT-raw.txt, kept) gave fitted "rates" of +150,000 ns/s and
TDEV of milliseconds: nonsense. Cause: fs_reduce.value() folds (t0_frac_secs + arrival) by the field period and DROPS
the integer second t0_full_secs. The registration defines arrival time as "first-sample time_spec + index / rate", the
whole time. With captures 30 s apart (1239.81 field periods), the dropped seconds move the folded value by 0.81 of a
field per capture, which the scorer then tried to unwrap. My selftest generated values already referred to full time,
so it could not see this. The bug is in my code, not in the capture.
FIX, fixed by the registration's own definition and not by any result: the scorer adds the integer seconds back before
unwrapping: v_full = (v + ((t0_full_secs - s0) mod FIELD_T)) mod FIELD_T, s0 the first capture's second. Nothing else
changes: same unwrap, line, outlier rule, TDEV and decision words. New scorer fs_score_v2.py, hashed below, with a
selftest case that fails the old code (values folded without the integer second) and passes the new.
DISCLOSURE: I saw the nonsense output before writing this. I had not seen any correct TDEV of this run.
