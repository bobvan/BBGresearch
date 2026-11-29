CONDITIONS, 2026-11-22, X310 direct rerun (Caleb).  Times by the clock unless marked as Bob's.
- contobs on MadHat stopped by its STOP file 14:20:18Z (the lead's read-back 14:20:22Z).  MadHat's own receivers have NO watermark from Bob's cable move until the restore.
- BOB, wired, "finished at 8:54" CST = 14:54Z: MadHat's comb+PPS combiner output -> 6 dB -> 20 dB -> X310 BasicRX A, direct.  "I torqued all the SMA connectors that
  weren't on flimsy PCBs."  Generator pads: PPS 3 dB, comb 13 dB (the lead's 11-14 record says 12 dB; Bob read 13 today).  Pads to the i210: about 90 cm, of which about
  20 cm twisted pair and about 70 cm RG316.  Both WBX ports carry a terminator or a 30 dB pad; no antenna anywhere on the X310.
- NOT DONE, a deviation from the registration: I did not step the pad to check its value (it needs Bob's hands on a wiring I do not want disturbed).  The level agrees
  with the lead's T2d of 11-16 on the same 26 dB: DC-tune peak 0.110 today against 0.156 then.
- Read back 15:02-15:03Z: bbgld LOCKED, applied +29,371 ppb; pins 2 0 / 2 1 / 1 0 / 0 0; usrp, comb, rspduo FREE.  SDP2: 113 GNSSDO+ pps rows in 112 s, offsets 56 to 94 ns
  (classes seen in the last 240 rows: pps, falling, stray).  X310: Radio 1x clock 200 MHz.
- DC-tune clip check 15:03Z (dccheck-basicrx/, 3 captures, 6.25 MS/s, tune 0 Hz): 41/41 lines, +51.6 to +52.5 dB, peak 0.110, clip fraction 0, clean 3 of 3.
- BasicRX runs R1 to R4 finished 17:12:30Z (R1 540 of 540 clean).
- BOB, "Moved to WBX RX2, finished at 12:07" CST = 18:07Z: the same cable and 6 + 20 dB now on the WBX's RX2; I had asked for TX/RX to stay terminated and a
  terminator on the freed BasicRX input (he did not restate those; assumed done, NOT read back).
- WBX level check 18:11-18:12Z (wbx-levelcheck/, one capture per tune, 12.5 MS/s, WBX gain 37.5 dB as wmcap sets it): peak 0.427 / 0.314 / 0.157 / 0.054 at
  30.048 / 50 / 150 / 500 MHz, clip fraction 0 at all four, PPS latch fraction 0.0; lines on the NOMINAL harmonics 164 / 165 / 128 / 2 (on-over-mid 27.9 / 23.7 / 11.1 / -0.1 dB).
  No DC-tune check is possible on a tuner (lowest tune 25 MHz); the check is the peak at the lowest tune used.
- R5 started 18:13Z, three visits, to about 18:35Z.
- Bob, ~19:3xZ: "All unused ports on the X310 were terminated at all times."
- Bob at the bench, about 23:1xZ (via the lead): "The comb's pad is a 10, 2, and a 1": three parts, 13 dB. The 11-14 record's 12 dB either missed the 1 dB part or predates it; not known which.
