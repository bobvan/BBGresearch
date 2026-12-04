# DEVIATION 2, filed 2026-12-04 01:4xZ BEFORE arm 1 (the run has not started; this is setup)
Between 23:51Z (pad 10 dB: comb line n=167 at 5.344 MHz -80.0 dBFS, narrow, +101 Hz) and 23:55Z, the comb at the X310
changed: with the 10 dB pad back (23:59Z) the same line is at -14.74 kHz from nominal, its power spread over +-16 kHz
(-83.3 dB in +-16 kHz against -78.2 before), the per-bin floor up 15 dB. Bob (01:3xZ): every joint torqued when the pad
went back and "still good". LonSky: no process steering the PHC, phc_ctl reads a frequency offset of 0 ppb, no kernel or
igb event, pins read "2 0" / "2 1". The comb looks changed AT THE SOURCE while the driver state says nothing changed
(the RULE 1 caveat: pin dump is driver state).
CHANGE: before arm 1, (a) one capture at 5 MHz to record the state now; (b) stop the holder and re-run it, which
releases and re-establishes SDP0 and SDP3 (comb_pin (3,1), pps_pin (0,0)) once; (c) the same capture again. If the comb
returns to -80 dBFS narrow, the source's PEROUT had degraded silently and the run proceeds from the re-established
state (the 10 -> 20 dB step repeated). If not, the cause is elsewhere and the run stays held. Nothing scored changes.
