# Pre-registered: Friday 2026-11-20, WWV by day again, with a $40 receiver beside the RSPduo (Caleb, before any Friday data)
PURPOSE (Bob): reproducibility of Thursday's result, and the same measurement on a consumer receiver.
RECEIVERS on the test leg: the RSPduo as on Thursday (IFGR 40), and BBG2 (RTL-SDR Blog V3, direct sampling, Q branch,
2.048 MS/s) in the X310's place on the two-way, its standing run paused.  The wiring, the loop's state and the comb's level
are read back by the lead before each set and recorded; an unscored look at BBG2 comes first.

A. IDENTITY, RSPduo alone, rule and scorer as frozen (PREREGISTERED_wwv_identity_v2.md 50a7c03f..., score_wwv_identity_v2.py
   1100685c... at 10 MHz; the --carrier-mhz 15 copy d96e4be3... at 15 MHz): six 35 s captures placed from a throwaway
   capture, in minutes that carry WWV tones, before each series.  Reported per capture, pass or fail.
B. SERIES, BOTH RECEIVERS IN THE SAME 9 s CAPTURES (wmcap --receivers rsp,rtl; about 1.5 GB, inside the memory guard),
   launched at second 6.5 so each lies within seconds ~9.5 to 18.6:
      morning   10 MHz   14:14:06.5Z, 45 captures (to 14:58Z)
      midday    10 MHz   18:21:06.5Z, 42 captures (to 19:02Z)
      afternoon 15 MHz   20:01:06.5Z, 40 captures (to 20:40Z), the loop re-peaked for 15 MHz before it
   Scorer: series_wwv_carrier_rx.py (--rx rsp, --rx rtl), which is Thursday's series scorer with the receiver as a parameter;
   CHECKED: with --rx rsp it reproduces Thursday's midday series exactly (28 of 42, +0.0027 Hz, sd 0.0439 Hz), and with
   --rx rtl it runs on a dongle capture of 11-17.  In each receiver WWV's carrier is the midpoint of the scheduled tone's two
   sidebands (each 8 dB over its floor), on the comb's scale from two comb lines in the SAME capture, which takes out that
   receiver's sample rate and its tune rounding together.  A series runs only after a tone pass in A that day on that band.
   Not used, and listed: no tone scheduled; a sideband under 8 dB; bbgld not LOCKED.  Under 10 used = "not obtained".

PREDICTIONS, fixed now, each scored pass or fail by itself.  se = sd / sqrt(n / 3) for a series mean.
 P-morning   RSPduo, 10 MHz, 14:14-14:58Z:  mean >= +0.050 Hz.            (Thursday: +0.160 Hz)
 P-midday    RSPduo, 10 MHz, 18:21-19:02Z:  abs(mean) <= 0.050 Hz.        (Thursday: +0.003 Hz)
 P-afternoon RSPduo, 15 MHz, 20:01-20:40Z:  mean <= -0.020 Hz.            (Thursday: -0.085 Hz)
 P-pair      for each series in which the dongle is obtained: over the minutes used by BOTH receivers (pair_two_receivers.py),
             the mean of (dongle - RSPduo) lies within 2 standard errors (sd / sqrt(n), the differences being measurement
             noise) of ZERO.  Reported with it: the sd of the differences, which is the two receivers' combined noise.
 A prediction that cannot be scored (a series not run or not obtained) is reported as "not scored", never as passed.
WHAT A PASS OF P-pair WOULD SUPPORT: a $40 receiver and a mid-priced one, neither with a reference, measure one off-air
carrier against the watermark and agree, minute by minute, with the ionosphere common to both.  WHAT THE DAY CANNOT SHOW:
the scale to better than the midday Doppler's own mean; anything about September.
THE RISK, stated: in direct sampling the dongle has no gain control and 8 bits, and its sidebands may not reach 8 dB in
9 s.  Then its series are "not obtained" and P-pair is "not scored".  The 9 s length is NOT changed after the look.
