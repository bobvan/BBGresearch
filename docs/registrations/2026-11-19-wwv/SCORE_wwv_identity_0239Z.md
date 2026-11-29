# Score of PREREGISTERED_wwv_identity_0239Z.md (sha256 898a00fe...), scored as written by score_wwv_identity.py (e0d06501...)
Caleb, 2026-11-19 02:45Z.  Captures: A stream 02:39:37.6 to 02:40:12.6Z; B stream 02:40:20.5 to 02:40:55.5Z; both clean,
27/27 comb lines, comb 313 at -48.9 / -49.0 dBFS.  Tables: prereg_0239Z_A/score.txt, prereg_0239Z_B/score.txt.

VERDICT AS WRITTEN: **FAIL.**
- Testable by the rule's letter: the per-piece peak within 0.5 Hz of 10 MHz is -95 to -99 dBFS, 11 to 15 dB over the
  pair measure's noise (-108 to -112 dBFS).
- OFF median (capture A, pieces wholly within seconds 47.5 to 60): 600 Hz pair about -110 dBFS each side.
- P1 (A before second 45: 600 Hz pair PRESENT): FALSE.  Pieces 37.6-40.1 and 40.1-42.6 read -108.1/-111.4 and
  -110.9/-109.8 dBFS: at the noise, nothing 5 dB above it.
- P2 (A after 47.5: both pairs ABSENT): true.
- P3 (B before second 45: 500 Hz pair PRESENT): FALSE.  -500 Hz is at the noise in every piece; +500 Hz alone rises to
  -99.9, -104.8, -100.5, -103.4 dBFS in four of ten pieces: one-sided and intermittent, not a pair.
- P4: not applicable, no PRESENT piece.

WHAT THE FAIL MEANS, stated after scoring and NOT a rescue of the verdict:
1. The rule's testability clause was badly written, by me: it compared the peak within 0.5 Hz of 10 MHz with the floor,
   and in 2.5 s pieces that peak is the laboratory line L (-99 dBFS over the whole capture), not a separate component.
   Over the whole capture the strongest other component is only -105 / -103.5 dBFS at +0.03 / -0.03 Hz, which may be
   L's own skirt.  So no drifting component like the one of 00:21Z (-90 dBFS, 0.06 Hz away, 2 dB ABOVE L) is evident.
2. With any WWV carrier at or below about -105 dBFS on this leg, 50 % tones would sit near -121 dBFS, 11 dB under the
   noise of the 2.5 s pieces.  The test had no power to see them.  A rule that asks first whether a second component
   is RESOLVED from L, and scores only then, would have returned "not testable".
3. So tonight's record is: at 00:21 to 00:22Z a drifting component with a 500 Hz pair that began at the top of the
   minute (seen after the fact, not pre-registered); at 02:39 to 02:41Z, no such component and no tones, under a
   pre-registered rule that returned FAIL.  The identification of WWV on this leg is NOT established.
INDEPENDENT, by ear (Bob, about 02:37Z, relayed by the lead): "I just listened on an SWL receiver and I can make out WWV
tonight at 10 MHz where it was previously inaudible. I could hear 5 MHz as well, on just a whip antenna."  Lab state:
Geppetto chain off, GNSSDO+ and its amplifier off.  That is WWV on the air and audible with the lab's carriers off; it
is not this leg receiving it.
