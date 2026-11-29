WWV observation run, 2026-11-19 from 13:19Z (wwv_id_1, wwv_series_1). Conditions as relayed by the lead from Bob and read back:
- Antenna: P-LOOP (Chameleon CHA P-LOOP 2.0, an electrically small tuned HF loop, high Q), INDOORS in a second bedroom at FoB0,
  PEAKED FOR 10 MHz (Bob, relayed 13:3xZ). On the test leg's SMA tee side port in place of the generator's cable.
- Leg: MadHat watermark -> split W -> test leg -> 6 dB (common) -> tee -> two-way -> 6 dB -> RSPduo Tuner 1 50 ohm, IFGR 40,
  2.0 MS/s, tune 10.3007 MHz. Reseated by Bob ~13:10Z (comb 313 -49.4..-50.5 dBFS before the loop, -53.4..-54.1 with it on).
  X310 powered but not brought up, not used. The joint in this leg has been marginal since 11-17.
- Lab 10 MHz sources: M600 ON, GNSSDO+ and its distribution amplifier ON, Geppetto chain OFF.
- MadHat bbgld LOCKED since 03:58:06Z; pins 2 0 / 2 1.
- LIGHTS (Bob, via the lead; his time, not observed by an agent): the lights in the P-LOOP's room (one CFL, one LED on an
  in-wall dimmer below full brightness) were ON until about 13:35Z and OFF after. So wwv_id_1 (13:19-13:25Z) and the
  series captures before about 13:35Z were taken with the dimmer on; later ones with it off. No capture is dropped for
  this; the condition is marked. Compare floor, the +-120 Hz pair about the carrier, and impulses across 13:35Z.

MIDDAY EPOCH (wwv_id_2 from 18:11:21.5Z; wwv_series_3 from about 18:19Z). State READ by the lead 17:56:09-17:56:57Z:
- MadHat bbgld LOCKED (phase 1 ns, accEst 30 ns, applied 29,159.6 ppb), pins 2 0 / 2 1, 6.7 GB available.
- RSPduo on the test leg, IFGR 40: 27/27 lines +39.3 dB, PEAK 0.402, comb 313 -49.0..-49.4 dBFS (4.5 dB ABOVE the morning's
  -53.7..-53.9: the leg's marginal joint is in a different state). Floor -109.3..-110.4 dBFS (about 8 dB above the morning).
- Bob's statements, not read back: P-LOOP indoors, peaked for 10 MHz, untouched since morning; room lights OFF since ~13:35Z;
  6 dB pad in front of the RSPduo still in; away and hands off until ~19:05Z.
- Lab sources as last known, not re-read: M600 on (outputs terminated), GNSSDO+ and amplifier on, Geppetto chain off, X310
  powered and not brought up, generator off and off the tee.
- GAIN DECISION, written 17:57:24Z (clock) before the captures: IFGR stays 40 for both wwv_id_2 and wwv_series_3, so the two epochs
  and Survey's tick measurement use one setting. The peak sits at the RSPduo's 0.4 operating envelope, not at clipping;
  peak and clip_frac are in every sidecar and are reported with the result.

15 MHz (wwv15_id_1 from 19:52Z): Bob, ~19:44Z: "Peaked for 15 MHz. The carrier was there, but hard to copy the voice. And
adjacent channels were noisy." UNKNOWN: whether the loop's cable was moved and the tee joint re-made; whether the room's
lights are on. The lead's read-back 19:45:43-19:46:16Z at tune 15.3 MHz, IFGR 40: 27/27 lines +31.3 dB, peak 0.623, comb 469
-56.4..-57.5 dBFS, floor -106.0..-106.7 dBFS. Caleb's looks 19:47Z: IFGR 46 peak 0.070; IFGR 40 peak 0.457, clip 0, rms
0.0122, 1 ms envelope median 0.053 (the peaks are rare impulses). GAIN: IFGR 40. Tune arg --tunes 15e6 (15.3 MHz).
- ADDED 20:4xZ, Bob's statement via the lead: when he peaked the loop for 15 MHz (~19:44Z) he DID move the antenna cable to
  his general coverage receiver and put it back afterwards. So the tee's side-port joint was RE-MADE between the 10 MHz
  sets and the 15 MHz sets (wwv15_id_1, wwv15_series_1). The lead's 19:45Z read-back found the comb at its normal level
  (27/27 lines). The room's lights during the 15 MHz sets remain UNKNOWN.

5 MHz, night (wwv5_id_1 from 03:52Z 11-20): Bob's statements via the lead: the P-LOOP has been ENLARGED to raise its
inductance and now resonates at 5 MHz; its cable is on the tee's side port. UNKNOWN: when the change was made, whether the
cable moved again, how it was peaked, the room's lights. This is a physically larger loop than took the 10 and 15 MHz sets.
The lead's read-back 03:47:40-03:48:44Z, tune 5.3 MHz, IFGR 40: 27/27 lines +45.3 dB, peak 0.408, comb line 157
-48.7..-49.4 dBFS, floor -115.9 dBFS; a carrier within 0.2 Hz of 5 MHz at -67 to -73 dBFS. Caleb's look 03:49Z: peak
0.413, clip 0, rms 0.0191, 1 ms envelope median 0.096. GAIN: IFGR 40. Tune arg --tunes 5e6 (5.3 MHz). bbgld LOCKED.
- ADDED, Bob's statements via the lead (~03:5xZ 11-20): the loop was rebuilt and peaked at about 03:45Z; the cable was changed
  at the ANTENNA end only (the tee's side-port joint was NOT re-made; the loop's own connector was); the room's lights were ON
  while he worked and OFF by about 03:55Z, earlier time not known, so the throwaway and the first scored 5 MHz captures may
  have had them on. The loop stays as it is overnight (larger, peaked for 5 MHz).

CORRECTION 2026-11-20 23:53Z (the lead, by read-back; the error was in the lead's state notices): the laboratory sources for
ALL sets of 11-19 and 11-20 were: "GNSSDO+ powered but not distributed; its distribution amplifier powered and free-running
on its own oscillator; M600 on with its outputs terminated; Geppetto chain off; X310 powered, without reference or PPS, not
opened".  Earlier lines here saying "GNSSDO+ and its distribution amplifier" on, or the X310 "on its external reference", are
wrong.  No result changes.  Reconnected by Bob about 23:47Z 11-20.
REFINED by the lead 11-21: for "X310 powered, without reference or PPS, not opened" read "X310 powered, without the GNSSDO+'s reference or PPS (the amplifier's own 10 MHz may have been on its REF input), not opened"; "free-running on its own oscillator" is Bob's statement, not measured; the wandering line is NOT identified.
