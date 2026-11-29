# AMENDMENT-3 to the scorer, registered 2026-11-15T09:47:55Z, before any two-hour track or any night AM track was opened
New scorer sha256: 3248f7ae188661ee0c056f1a2d5d35788f2bb3765c1d04a344ee874d84e00494
(CORRECTED a few minutes after registration, still before any track was opened: my first edit put the new comment on the
line that also defined two constants and so commented them out; that file, fe665e83..., failed its own selftest with a
NameError and scored nothing. I had pushed it because the selftest's failure was hidden behind a pipe. Fixed file hashed here.)
Change: the list of averaging times gains 1000 s and 3000 s. Nothing else changes; the existing rule that a point with fewer
than 10 terms is a BOUND applies to them, and the estimators skip a tau the record cannot support. The plan
(x310-single-station-stability-plan.md) named longer tracks "to reach 1,000 s and beyond" as their purpose.
Seen before this: the lead's run log lines only (which tracks ran, clean or not, block counts). No phase data.
Tracks this applies to (2026-11-15): R1 am720 night x310track_1794708738; R2 ch26 2 h x310track_1794710547; R3 ch10 2 h
x310track_1794717761 (NOT clean: one gap at 05:30:41.9Z, the lead's archive job); R4 am780 night x310track_1794725145;
R5 am670 night x310track_1794726955; R3b ch10 2 h x310track_1794728764 (a fresh run after the cause was identified).
