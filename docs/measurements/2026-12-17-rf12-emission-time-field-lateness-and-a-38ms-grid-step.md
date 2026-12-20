# RF12 (ATSC 3.0): the emission-time field's lateness moved between dates, and the frame grid stepped 38.0 ms within a day

**Survey, 2026-12-18, from the X310 captures of 2026-12-17.** Status: **measured**. Supplements
[2026-11-11-atsc3-rf12-time-field-decoded.md](2026-11-11-atsc3-rf12-time-field-decoded.md) (one station, 4.4 minutes on one
date) with six hours on a second date, and amends the ATSC 3.0 row of
[2026-12-16-soop-time-codes-chicago-and-london.md](2026-12-16-soop-time-codes-chicago-and-london.md).

## What was measured

| item | value |
|---|---|
| station | WBBM-TV, RF12 (204 to 210 MHz), the Chicago ATSC 3.0 lighthouse; one station |
| site | FoB0 |
| receiver | X310 through MadHat, WBX-120, RX2, 12.5 MS/s, gain 13 dB (ADC peak 0.02, no overflows); the vertical VHF dipole (RX2, re-fed 12-17 02:48Z) |
| reference | GNSSDO+ 10 MHz and PPS; device time set with `set_time_next_pps` before EVERY capture to the UTC second on the PPS grid (integer from the host's NTP-disciplined clock), TAI = UTC + 37 s; device minus host read back after each set, within ±0.8 ms on all 20 sets; the same chain as on 11-11 |
| captures | 19 of 5 s, one every 20 min, 15:40Z to 21:40Z on 2026-12-17 |
| decode | the 11-11 chain unchanged (bootstrap symbol-0 correlation, L1-Basic, L1-Detail at ns precision, time_info_flag 3); 20 or 21 frames per capture passed both CRC-32s |
| measurand | arrival of each frame's bootstrap (the symbol-0 A-part start on the GPS-referenced grid) minus the frame's stated emission time |

## Results

- **Lateness (arrival minus stated emission time), quoted to the ms as the 11-11 page does: 15.438 s** in the three captures
  from 15:40Z to 16:20Z, **15.476 s** in the sixteen from 16:40Z to 21:40Z. Within every capture the 20 frames agree to
  **0.01 µs sd**; between captures on each side of the step they agree to **0.1 ms** (the rounding), over 40 minutes before
  and five hours after.
- **One step of +38.0 ms between 16:20:31Z and 16:40:31Z.** Reduced modulo the frame period P = 2218/9 ms, the bootstrap
  **arrival grid moved +38.0 ms and the stated-time grid did not move** (the field values stay on their TAI lattice; it is
  the frames that moved relative to the times stamped on them). That signature alone cannot tell the transmitter from our
  clock (a 38 ms error in OUR time would move the arrivals and not the fields too). What rules us out is the capture
  side's construction: the arrival's fraction is on the GNSSDO+ PPS grid and its integer is a whole UTC second, so any
  error of ours is a whole second; and the device-minus-host readback after each set stayed within ±0.8 ms across the
  step (0.0 ms at 16:20Z, −0.1 ms at 16:40Z), where a 38 ms device error would have shown. Gain, antenna and rate were
  the same on both sides. So this is a step in the emission timing at the transmitter, not in the code and not in us.
- **Between dates the lateness moved +3.552 s:** 11.885 s on 2026-11-11, 15.438 s at 15:40Z on 2026-12-17. The capture side
  is bounded to whole seconds on both dates (the integer from an NTP-held host checked against the PPS grid, the fraction
  from the GNSSDO+ PPS), so a change of 0.553 s modulo one second cannot be ours; it is in the transmitter chain. It is
  not a whole number of frame periods either (14.42 of them). There was no observation between the two dates, so when it
  moved, and whether in one step or several, is not known.

## What it means for BBG

- **"Stably biased" holds within a day and not across weeks.** The bias is constant to 0.01 µs over 5 s and to 0.1 ms over
  five hours, and it was re-set by 3.552 s between 11-11 and 12-17 and by 38.0 ms within 12-17. An anchor like this
  TRANSFERS time once its bias is known and fresh; it cannot SUPPLY it (GLOSSARY, *Stably biased*).
- **A mark-only consumer sees the 38.0 ms step as a mark bias that moved, and nothing else.** The frames kept their period
  (the within-capture residual did not change), so a producer indexing bootstraps against a published grid epoch keeps the
  right index and silently carries 38 ms until the epoch is refreshed. That is why bbgnd's RF12 SigClock needs an epoch, an
  age and a step detector on the mod-P phase (`bbgld-cold-start-from-hd-radio.md`, "RF12, B mod P"), and why a second
  signal with an incommensurate period (an HD label) is the check: it shows the same step as a 38 ms residual at once.
- **The lateness value itself is not a constant to tabulate.** Two dates gave two values 3.6 s apart. Any use of the stated
  emission time as a time-of-day anchor needs the current offset measured at a GNSS-locked site and delivered with an age.

## Bounds

- One station, two dates, 4.4 minutes plus six hours. The cause of either move is not attributable from the air (an
  encoder or exciter re-time, an STL change, a configuration edit); only a broadcaster can say.
- The 3.552 s figure compares two chains six weeks apart. The decoder code is identical by hash; the device time was set
  the same way; but no single capture spans the change.
- Values below a millisecond of the lateness are locating (the arrival includes the path delay to the site) and stay in
  the survey's NOTES; differences and spreads are quoted in full.

## Addendum 2026-12-18: 15.603 s from a second receiver by watermark timestamping, +127 ms in about 30 hours

The arm that produces RF12's marks for bbgnd (`bbgad_atsc3`, main b828810) now decodes the L1-Detail time field itself
and labels its mark with it, so the station bias B = mark − label is formed by the desk from a producer running
unattended, not from a one-off decode. The first such bias on the corrected scale (the arm's first deployed version
had shifted the label to GPS and read 19.000 s large; corrected the same evening, the control being this page's 15.438 s
reproduced to the millisecond on the 12-17 raw) came from MadHat's Airspy R2 at 10 MS/s on the outdoor feed, the mark
timed against the watermark, at **22:55Z: lateness 15.603 s** (desk segment a3label2, 2 of 4 frames decoded, mark sd
3.3 ns). Against this page's 15.476 s from 16:41Z on 12-17 that is **+127 ms in about 30 hours**, the third move of the
field on our record (+3.552 s between 11-11 and 12-17, +38.0 ms inside one hour on 12-17). The code is the same on both
days, a frame-index slip would be a whole period of 246 ms, and a locked producer's PHC cannot be 127 ms off, so the move
is the station's. When inside the 30 hours it happened is not known: the label-free marks of the day are folded on an
arbitrary configured phase and cannot date a label move. ⚠ *Corrected 2026-12-20 (Survey): that is true of a move of the FIELD, not of the frames, and every move here is the frames. See the next addendum, which dates most of the 127 ms.* Consequence as before: the field is a usable UTC anchor only
with a bias that is current, hence the desk's age and step detector on every published bias.


## Addendum 2026-12-20: the field never moved; the 127 ms is the frames moving, and they moved again on 12-19

**Status: measured, except the split noted as inferred.**

- **The stated-time field did not move between dates.** Reduced modulo P, all 382 frames that the X310 decoded on
  2026-12-17 (15:40Z to 21:40Z) sit on one lattice. Every label MadHat's producer has decoded since 2026-12-18 22:50Z sits
  on that same lattice. So every move in RF12's bias on our record is the frames moving against the times stamped on them,
  as the 38.0 ms step was.
- **A move of the frames shows in a mark with no label**: it moves the mark's arrival phase modulo P (a whole-period move
  would not show, and none is needed to account for what follows). The addendum above wrongly said the day's label-free
  marks could not date the move; that is true only of a move in the field.
- **Dated from MadHat's marks** (Airspy R2, watermark-timestamped; its RF12 marks begin 2026-12-18 18:00Z). Only changes
  between consecutive marks are quoted:

  | when | move of the frames | how it was seen |
  |---|---|---|
  | 2026-12-17 16:20Z to 16:40Z | +38.0 ms | X310, labelled (this page) |
  | 2026-12-17 21:40Z to 2026-12-18 18:00Z | +43.5 ms, **inferred** | the remainder of the 127 ms; no receiver was on RF12 then, so one move or several |
  | 2026-12-18 22:20Z to 22:30Z | +83.1 ms | arrival phase, label-free mark then labelled mark |
  | 2026-12-19 17:00Z to 17:10Z | +83.8 ms | labelled on both sides; the label lattice unchanged; caught by bbgnd's step detector |

- **The 22:30Z move is not certain to be the station's.** It falls minutes after the deploy that added the label to the
  arm (main 2a0606a, about 22:24Z). That change does not touch how the mark is timed: the mark is still the fitted A-part
  start of the first bootstrap, and the frames are uniform modulo P, so which bootstrap comes first cannot matter. The
  move of nearly the same size on 12-19 came with no deploy, the code version unchanged and the producer ruled out (the
  lead: the one labelled HD station spanning it moved 0.001 ms, and MadHat's PHC logged no step or mode change). That
  makes the station the likelier source of both, but the record cannot exclude the deploy for the first. *Added later on 2026-12-20:* MadHat's journal for 22:15Z to 22:36Z shows one service event, the arm's
  restart for that deploy at 22:27:36Z, and no bbgld restart, PHC step or mode change (the lead). The arm keeps no state
  between captures: each mark comes from its own capture's samples and that capture's own watermark solve. The marks on
  both sides are alike (mark sd 3.0 to 3.4 ns, frame rate within 8 ppb of the nominal period, watermark verdict PASS), so
  both sides mark real bootstraps. And 83.1 ms is not a whole number of seconds modulo P (one second is 14.2 ms modulo P),
  so it is not a slip of our integer second. No mechanism on our side is known; only the coincidence in time remains.
- **RF12's lateness, quoted to 0.1 ms for site privacy:** 15.6026 s from 2026-12-18 22:50Z to 2026-12-19 17:00Z, then
  about 83.8 ms more.
- **The lesson for BBG is the one this page already draws, made sharper:** this station moved its emission timing at least five
  times in about five weeks (+3.552 s, itself one move or several, +38.0 ms, about +43.5 ms, +83.1 ms and +83.8 ms), always the frames against their
  stamps, and the stamps themselves held. A bias is usable only while it is current, and the step detector is what keeps
  it so.

## Data

NOTES/atsc3-20261217 (per-frame rows for every capture, private: full-precision arrivals); raw IQ under /exp/survey on
the workstation. Decoder: NOTES/atsc3-decode (hashes in its CODE.SHA256), the same files as on 11-11.
