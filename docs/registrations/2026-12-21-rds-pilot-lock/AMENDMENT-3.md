# Amendment 3 (Survey, 2026-12-21 05:19Z, after tonight's first three capture slots, before any scoring)

**What I had seen of data set 2 when writing this.** The analysis lines of the captures at 05:06:56, 05:10:25 and 05:15:35Z
on both hosts:
- wms verdicts;
- groups per station;
- within-segment Psi mean and sd and the rate, for the stations with at least 30 groups. Those were 90.9 at MadHat, and
  91.5 and 101.1 at NewHat.

No value has been compared across captures, across sites or with the track, and no P1–P5 quantity has been computed.

1. **The schedule changed at 05:16:07Z** (the lead, on my proposal). The first capture under the new plan is the 05:20:55Z
   slot.
   - **Reason, from those lines:** no station reached 30 groups at both sites. MadHat's X-fm-90.8 also rode the bridge
     (comb coherence 0.46) and failed wms test 4 in one of the three captures, which removed that whole capture.
   - **New plan, read back by the lead:**
     - X-fm-90.8 → **X-fm-94.4** on both hosts, at 12.5 dB. 94.400 MHz is 1475 × 64 kHz, a comb line.
     - MadHat X-fm-101.4: 12.5 → **22.9 dB**.
     - Everything else unchanged: NewHat X-fm-101.4 8.7 dB; Q 19.7 dB on MadHat, 15.7 dB on NewHat.
   - The earlier lines did not inform the choice of window. 94.4 was chosen from the TRACK's stations (data set 1, already
     scored).
2. **Data gates, which apply to every capture:**
   - a copy is analysed only once its sha256 matches the sidecar's;
   - the two 05:06:56Z captures, taken at the schedule reload under the old gains, are excluded (the lead's word);
   - an X segment with more than 0.1 % of its samples at a rail is excluded. Any clipping at all is recorded.
3. **Gains are recorded per segment.** P4 is reported per gain epoch as well as pooled, since a gain change can move a
   receiver's delay.
4. **Block placement**, decided at 04:35Z before any capture:
   - the segment blocks are whole 0.5 s blocks at least 0.25 s clear of each end of the segment;
   - the PHC blocks are at half-second PHC times at least 0.5 s inside the segment.
5. **The registered thresholds and predictions are unchanged.** Captures under the old plan (05:10:25 and 05:15:35Z) are
   kept for P1 and P2, and they enter P3–P5 only if a station qualifies at both sites, which none does.
