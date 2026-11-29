# Pre-registered: the WWV carrier's frequency on the comb's scale, a time series (Caleb, 2026-11-19, before the series)
Runs ONLY if a capture under PREREGISTERED_wwv_identity_v2.md has returned TONE PASS today.  Script:
series_wwv_carrier.py (sha256 sent to the lead with this file's, before the first series capture).

CAPTURES: RSPduo, tune 10.3007 MHz, the gain used for the scored identity captures, 9 s each, one a minute, launched at
second 8 so that each lies within seconds ~9 to ~19 of its minute, for 30 to 60 minutes, in one or more invocations.
WHICH LINE IS WWV'S CARRIER: decided by the tones.  In each capture the scheduled WWV tone (NIST table) must show a
sideband on each side, each at least 8 dB over its local floor, the two separated by twice the tone to within 1 Hz, about
a centre within 2 Hz of 10 MHz.  The MIDPOINT of the two sidebands is the carrier's frequency, on the comb's scale.
Captures without that (including every minute in which WWV has no tone: 0, 8-10, 18, 29-30, 43-51, 59) are listed and
NOT USED.  No capture is dropped for any other reason, and none is dropped after its value is seen.
REPORTED: the midpoint per capture; its mean, standard deviation and range over the used captures; the number used of
the number taken; the laboratory line's offset and level beside each; the comb's level and the receiver's scale.
WHAT IT CAN SUPPORT: "WWV's carrier as received read X +- Y Hz from nominal on the comb's scale over N minutes", with
the scatter being ionospheric Doppler plus measurement noise, not separated.  The mean is NOT a test of the comb's scale
to better than the Doppler's mean over the interval, which is not zero in general.  Nothing is claimed about September.
STOP CONDITIONS: MadHat's bbgld leaving LOCKED (its captures are then listed and not used); comb line 313 moving by more
than 6 dB from its level at the start (the leg's joint), reported and the series continued.
