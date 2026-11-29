# AMENDMENT 3 to REGISTRATION-fob1-friday (Survey, written 2026-11-20T15:10:11Z by gt's clock; AFTER the morning window was scored, BEFORE
# the noon window exists (first piece 18:11:28Z))

What the morning showed (RESULT-friday-am.md): the pilot scale FAILED the registered repeatability test (2.33 ppb against
1.0), and stays UNUSABLE for the morning by that test. But its fifteen minute-to-minute differences are not scatter: they
are a smooth decay, -13.4, -9.3, -7.6, -6.7, -5.2, -4.1, -2.5, -3.1, -2.2, -1.0, -1.6, -1.4, -1.4, -0.8, -0.1 ppb, the
dongle settling over the first ten minutes of the cycle. A first-difference test reads a smooth settling as failure, and a
linear interpolation between readings follows a smooth settling without trouble. Also: the D carrier's minute-to-minute
scatter (0.167 Hz) is seven times what the pilot allows the crystal (0.023 Hz), so it is not the crystal's.

FOR THE NOON WINDOW ONLY (the morning's verdicts stand as scored):
1. REPEATABILITY is tested on what interpolation cannot follow: the SECOND differences of consecutive-minute pilot
   readings over the 15 periodic minutes, 1.4826 x MAD, divided by sqrt(6) (the noise of one reading if readings are
   independent).  USABLE iff that is at most 1.0 ppb.  The first-difference figure is still reported.
2. A RESOLVED LOOK at the 10 MHz line in each 35 s identity D piece (Caleb's gate, his constants): in the dongle's frame,
   Hann, resolution r = 1/35 Hz; the strongest line L within +-100 Hz of 10 MHz; a SECOND COMPONENT is a local maximum
   between 2.5 r and 2.0 Hz from L, at least 10 dB over the floor (median within 45 Hz, excluding 2 Hz) and no more than
   25 dB below L.  Reported per piece: the number of second components, their offsets from L and levels.
     MORE THAN ONE CARRIER iff at least 4 of the 6 pieces show a second component;  ONE CARRIER iff at most 1 does;
     otherwise NOT DECIDED.
3. The time-of-day test of the registration needs the scale in BOTH windows; the morning's is unusable by the test in
   force when it was taken, so that test is NOT made as registered.  If noon passes test 1, the same test is applied to
   the morning's pilot readings and the morning-to-noon change is reported as a POST HOC figure, labelled so.
4. The same resolved look (item 2) is applied to the morning's five identity pieces, POST HOC, labelled so.
