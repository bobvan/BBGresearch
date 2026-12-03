DEVIATION in order, recorded before the first sweep (2026-12-02, the lead's instruction at 19:45Z): Bob had cabled the
output to the analyzer before the order reached him, so step 2 ("before") runs FIRST and step 1 (control_load) after it,
when he moves the cable to a load. Nothing frozen changes. Before any sweep: one reading at 10 MHz with the analyzer's
internal attenuator at its maximum, because it is not known that the DC block and 20 dB are in line; above about
-10 dBm I stop.
BEFORE (run first): 19:46:34Z safety read, attenuator 31: 10 MHz at -41.0 dBm. 19:46:39-19:47:57Z "before": 10 MHz line
-40.9 dBm (floor -112.9); spans at 91/151/251/351 MHz empty (floors -115.9/-116.2/-115.1/-114.8 dBm, maxima +5 to +7 dB).
19:48:32-19:50:18Z harmonics of the 10 MHz output at the analyzer (dBm): 10: -41.1; 20: -94.7; 30: -42.3; 50: -43.0;
70: -42.7; 90: -43.5; 110: -44.3; 130: -44.9; 150: -45.2; 210: -47.0; 310: -50.6. In line (Bob): one 30 dB pad and a
series capacitor, "15 something"; the nearly level odd harmonics say it behaves as 15 pF (finding, by shape). 2nd
harmonic about 59 dB under the fundamental at the source after the path's tilt: about 18 ps of asymmetry.
B1 WRITE: Bob chose to proceed WITHOUT taking the output out of synchronization (he accepts a link blip; at the box).
For the page: this output stays IN synchronization with the others for today's look.

ptBoat look, noted before any write (from PePPAR-Fix through the lead, about 20:36Z): W3's commanded high time is
7.8120 us against a 31.250 us period, the tau the W3 addendum (c399d267...) used: no recomputation. The spare that is
not driving is brought up with the SAME output settings as its driving sibling (a level difference between connectors
is then the path's). If Bob gives no instruction, both combs are left running at the end.

ptBoat, as it happened (times UTC 12-02): 20:43:52 safety read on "10 MHz"; 20:43:57-20:46:07 "before": 10 MHz at
-40.9 dBm, odd harmonics within 0.4 dB of the first board's, 2nd harmonic -85.8 dBm (about 45 ps), spans empty.
W1 written 20:46:48.6 (32,000 Hz on the spare whose driver was already enabled). "Freq A" swept 20:48-20:51: no comb.
"Freq B" swept 20:53-20:56 (safety read first, its own command): no comb; spans at 1, 5, 20 MHz added, empty.
W1 REVERTED 20:57:35.3 by PePPAR-Fix; ptBoat as before W1. W2 on hold. Q1-Q6 NOT scored.
WHAT THE EMPTY SWEEPS SAY, exactly: no 32 kHz comb at either connector; A 1 Hz OUTPUT IS NOT EXCLUDED BY THIS
INSTRUMENT (a 1 Hz pulse train has no line the analyzer can resolve), so they do not separate "a 1 PPS connector" from
"nothing connected". Bob to look with an oscilloscope before opening the case.
Procedure fault, mine: the Freq A safety read was chained ahead of the sweeps in one command and printed the
analyzer's zero-frequency response (+29.1 dBm at 0.10 MHz); corrected for Freq B.

RECORDED CHANGE, written before the sweep (12-02, after the lead's 21:15Z message): the cause of the empty connectors
is found: the spare written in W1 was not enabled. So W1 as first written could NOT have produced a comb at any
connector; the Freq A and Freq B sweeps bound NOTHING about routing. (The lead's 1 Hz reading of those connectors
remains untested.) ptBoat was powered down by Bob and booted 21:12:27Z. W1 is REPEATED with the output enabled; same
spare; Q1 to Q6 unchanged. Analyzer on Freq A, same 30 dB and capacitor. Safety read first, as its own command.

RECORDED CHANGE, before the sweep (from the lead, after 21:45Z): ptBoat's 10 MHz OUTPUT was written to 32,000 Hz,
nearest-half duty, at 21:45:04Z (Bob: nothing depends on it); the W1 spare is ALSO still at 32,000 Hz, read back
enabled at 21:21:53Z. Step (1): one sweep on whichever panel connector the cable is on now, unmoved; I was last TOLD
Freq A (21:18Z) and have no word of a move since, so the connector is recorded as "last told Freq A, not confirmed".
Freq B was NOT swept after the output was enabled. Step (2): S1 TAKEN ON THE 10 MHz OUTPUT, NOT A SPARE (Q1 to Q3),
on the connector labeled 10 MHz, whose "before" (20:43-20:46Z) is the path calibration.
