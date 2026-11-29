# Amendment 1 (Survey, 2026-11-25T16:59Z; no track output read yet)
Found in the TWO EPOCHS' data (not the track), while answering Bob's question whether our decoding could be flaky:
an RDS group lasts 104 bits / 1187.5 bit/s = 87.58 ms, and a minute holds 685.096 groups, so the group grid slips
8.42 ms against each minute. A clock-time group can only be sent on the grid, so e of an honest station is a SAWTOOTH of
87.58 ms peak to peak, falling about 8.4 ms per minute and wrapping about every 10.4 minutes. The epochs show it on
every station (successive groups differ by about -7 to -8 ms per minute).
Consequences, fixed now: (1) the per-reading scatter of e about a station's trend includes a uniform sawtooth of
87.58 ms (25 ms rms), from the stations, not from us; (2) the step threshold of 0.15 s stays (it exceeds the sawtooth);
(3) NEW CHECK of our decoder's arrival timing: within a window holding two groups of one station, the difference of e
should be -8.42 ms per minute, modulo 87.58 ms. Reported as the fraction of pairs within 3 ms of that.
