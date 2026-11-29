# Deviation 1, Friday 2026-11-20 afternoon (15 MHz), Caleb, written 20:55Z, before any afternoon series capture was read
WHAT HAPPENED: the identity set fri_id_afternoon ran 20:45:26Z to 20:51:00Z, minutes 45 to 50.  WWV sends no tone in
minutes 43 to 51 (NIST table), so the frozen scorer (score_wwv_identity_v2p.py --carrier-mhz 15) returned TONE TEST NOT
TESTABLE on all six; no identity capture passed.  The fault is mine: I placed the set in the first free minutes after the
lead's go (20:43Z) without checking the tone table.  The tick test FAILED on all six (2.6 to 4.1 robust sigma), as it
did at 15 MHz on Thursday.
WHAT I DID: the series fri_series_afternoon was launched as scheduled at 20:54:06.5Z, inside Amendment 3's window, so
P-afternoon can be scored.  A second identity set, fri_id_afternoon2, is queued to run directly AFTER the series
(about 21:36Z to 21:42Z, minutes 36 to 41, all tone minutes), same receiver, same settings, same frozen scorer.
RULE APPLIED, unchanged: Amendment 3 says the series is run and reported "if an identity capture passes by 21:45Z".  If
no capture of the second set passes, the afternoon series is reported as "identity not established" and P-afternoon as
"not scored".  The order (identity after the series, not before) departs from the registered order and is reported so.
Each series capture is still gated on WWV's scheduled tone by series_wwv_carrier_rx2.py, as registered.
