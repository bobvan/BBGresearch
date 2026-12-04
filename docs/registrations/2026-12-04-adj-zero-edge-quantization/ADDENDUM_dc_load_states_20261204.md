# Addendum to REGISTRATION_dc_load_sets_delta_20261204.md (67422322...), written BEFORE any reading of it
Bob (about 19:1xZ): "Jumpers are in now, caps shorted." So today's 0.05 to 0.14 ns was read with the blocks SHORTED.
That does NOT by itself kill the hypothesis: the hypothesis is about a DC LOAD while the pin is high, and today's line
(the DB8e, a resistive divider, a Wilkinson, three AC-coupled receiver inputs) may have NO DC path to ground, where
last night's had a 50 ohm load on the tee. So the jumpers alone do not vary the DC load on this chain, and the
registered X/Y/X would be uninformative. STATES NOW REGISTERED, the R2 at 30.5 and 91 MHz in each (gains 5/5/5; the
even integer-order ladder against the odd, as before):
 S1  as found: jumpers IN (blocks shorted), DB8e on the tee's antenna side.
 S2  jumpers IN, the tee's antenna side on a 50 ohm LOAD (a DC path: last night's condition).
 S3  jumpers OUT (100 nF blocks in circuit), the 50 ohm load still on.
 S4  jumpers IN again, load on (returns to S2).
PREDICTIONS if the DC load sets delta: S1 small (as read at 18:46Z: even family at the floor at 30.5 and 91 MHz);
S2 the even family RISES by more than 10 dB at 91 MHz (toward -10.6 dB, delta 1.0 ns); S3 it FALLS back to the floor;
S4 it rises again. Killed if S2 minus S3 is under 3 dB at 91 MHz. If S2 does not rise at all, last night's 1.0 ns is
not reproduced by a DC path here and the cause lies elsewhere (the receivers and dividers are still on the line in
S2 to S4, unlike last night: named as the remaining difference).
Bob's meter reading of the DC resistance from the tee's branch to ground in S1 and S2 is recorded if he takes it.
