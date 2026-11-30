# Conditions during the extension (Caleb; appended as notices arrive; no row read when written)

- 2026-11-26 22:47:42Z to about 03:00Z 11-27 (the lead's change notice, read back 22:52:32Z): both hosts' bbgld schedule
  item pn511 (rtl-NANO1 on MadHat, rtl-NESDR1 on NewHat) ran at 30 s in place of 240 s, for Survey's registered repeat.
  Not the tie test's receivers. Expected effects stated beforehand: MadHat's load about 3.5, so the X310's RF 33 blocks
  in that span may have more captures not clean than the afternoon's 104 to 106 of 106; NewHat's memory tight, with a
  watchdog that restores it early or if contobs stops. These hours are scored like any others; if contobs stopped, the
  rows it has are used.
- RESTORED (the lead, read back 03:00:17Z 11-27): pn511 back at 240 s on MadHat at 03:00:07Z and NewHat at 03:00:08Z. The
  memory guard did not fire; contobs on BBG2 and BBG0 ran through the whole window; both hosts LOCKED. So the 30 s
  cadence loaded MadHat from 22:47:42Z 11-26 to 03:00:07Z 11-27.
- INTENT (the lead, 11-27; nothing changed when written): Bob will touch the bench during the extension for one
  evening's LF test: a ferrite rod on the RSPduo's Hi-Z port, in place on MadHat; only that connector is touched; Hardy
  captures under the rspduo lock, short and lean. Possible costs named beforehand: a USB disturbance beside rtl-BBG2 (a
  reported drop and a chain break) or X310 captures lost to load; nanosecond-level steps on MadHat's shared network when
  the RSPduo's port or tune changes (irrelevant at the scale of a cell). The hours are scored like any others; Hardy
  sends the times. Decided now: no hour is left out of the tie test for this.
- 2026-11-27 about 17:44Z (Hardy's disclosure): `SoapySDRUtil --probe="driver=sdrplay"` on MadHat opened the RSPduo
  without the rspduo lock; a probe only, no stream. It may have changed for a moment what Tuner 1's 50 ohm port presents
  on MadHat's shared network. Mark 17:43 to 17:45Z. Read back by Hardy at 17:44:46Z: contobs on BBG2 running, no USB
  lines in the kernel log for 10 minutes. Scored like any other minutes.
- INTENT from another hive (the lead, 11-27; nothing changed when written): peppar-fix-charlie wants to add GPS L5, BDS
  B1C and B2a to the SXT-D's tracking (one reversible command), which may cause a brief re-acquisition and a PPS or
  10 MHz disturbance on the X310's reference. The lead asked them to wait until after 12:00Z 11-30; fallback only if it
  cannot wait: at minute :28:30 of a named hour, in the gap between blocks. Decided now: a block refused at its time
  check is left out and named (the addendum's rule); a block that ran is scored. The exact time is to be passed to me
  before it happens.
- INTENT (the lead, read 22:43:27Z 11-27): Bob is about to connect the loopstick to the RSPduo's Hi-Z port on MadHat.
  State just before: contobs on rtl-BBG2 running, the X310 block begun 22:34Z in progress, rspduo FREE, bbgld LOCKED.
  The measured times are to come from Hardy and the lead afterwards.
- MEASURED (the lead): Bob connected the loopstick to the RSPduo's Hi-Z port at 22:52Z 11-27 (his time). Read back
  22:53:34Z: contobs on rtl-BBG2 running with no drop event, all three USB radios enumerated, no USB kernel message,
  bbgld LOCKED, the X310 block begun 22:34Z clean (31 of 31 at 22:49:30Z). Hardy's captures follow under the rspduo
  lock: 8 s each, the device opened and closed per capture, antenna "Tuner 1 Hi-Z" while open and restored to "Tuner 1
  50 ohm" at the end; his log is MadHat ~/hardy-lf/captures.jsonl (times, port, frequency).
- MEASURED (Hardy's change notice): the RSPduo had "Tuner 1 Hi-Z" selected only while his handle was open, 22:53:48 to
  22:53:58Z and 22:54:16 to 22:54:26Z 11-27 (75.000 kHz, 250 kS/s, IFGR 40); a restore open 22:54:37 to 22:54:39Z read
  back "Tuner 1 50 ohm", which is how it is left; the ferrite rod stays connected to the Hi-Z terminals. All under the
  rspduo lock. Read back after: contobs on BBG2 running, three radios enumerated, no USB kernel lines. Mark 22:53:48 to
  22:54:39Z for possible nanosecond-level steps on BBG2's feed. Scored like any other minutes.
- INTENT (Survey, on Bob's instruction): three 70 s captures on MadHat's RSPduo "Tuner 1 Hi-Z" (ferrite rod, WWVB)
  between about 00:13Z and 00:25Z 11-28, "Tuner 1 50 ohm" restored after each; exact times to follow from her log. Also
  DISCLOSED: a probe of the RSPduo without the lock at about 00:08:50Z 11-28, a brief open on its default port.
  Scored like any other minutes.
- MEASURED (Survey): RSPduo "Tuner 1 Hi-Z" selected 00:11:00 to 00:12:11Z, 00:12:22 to 00:13:32Z and 00:15:15 to
  00:16:26Z 11-28 (75 kHz, 250 kS/s, 70 s each, written as read); "Tuner 1 50 ohm" restored with read-back at 00:12:14Z,
  00:13:35Z and 00:16:28Z and left there. Probe without the lock at about 00:08:50Z. MemAvailable 6.4 GB after; contobs
  on BBG2 running at 00:16:28Z.
- CHANGE (Bob, relayed by Survey through the lead; before 00:56Z 11-28, minute not known): a 6 cm wire carrying a PPS is
  about 12 cm from the ferrite rod at MadHat's bench, radiating a second mark into the rod for Survey's WWVB timing; it
  stays until he removes it. A new radiator near every MadHat receiver and cable.
- FINDING (Survey, in the rod's captures since 00:11Z 11-28): a strong 32 kHz square wave 53.65 ppm low against GNSS,
  beside MadHat's weak on-scale comb. CANDIDATE source: TimeHat's i226 SDP0, which I (Caleb) armed at 32 kHz on
  2026-10-12 03:23Z on a free-running PHC and never disarmed. Not proven until the pin is toggled while the line is
  watched. For the tie test: a second comb 54 ppm away is not coherent with ours and cannot move a count of whole cells.
- INTENT (Survey, on Bob's word): an overnight WWVB series on MadHat's RSPduo, 01:39Z to 15:00Z 11-28: "Tuner 1 Hi-Z"
  for one 70 s capture starting at second 53 of minutes 4, 9, 14, 19, 24, 39, 44, 49, 54, 59 of each hour (never :27 to
  :34), "Tuner 1 50 ohm" restored after each. The X310's RF 33 blocks overlap those windows all night. Decided now:
  nanosecond steps cannot move a count of whole cells; the hours are scored like any others, at her full cadence. The
  radiating PPS wire (the SXT-D's PPS, amplifier port 3, about 12 cm from the rod) stays until morning.
- X310 PPS LATCH (the lead, MEASURED from block 20261128T003400Z; written here before day 2 is read): from the capture
  commanded at 00:53:00Z 11-28 the X310's PPS latch reads +215 ns once and then +300 ns to the block's end (01:27:00Z);
  67 of that block's 106 RF 33 captures are flagged not clean for that alone (2 more also have an overflow). The PPS edge
  at the X310's input moved 300 ns later in the minute Bob attached his PPS wire to the distribution amplifier; MadHat's
  SDP2 leg did not move. The device time of that block was set at 00:34Z and counts the 10 MHz, so those samples'
  timestamps are unaffected. DECIDED NOW, before reading: the registration uses X310 captures marked clean, and a
  capture's clean flag is the capture script's; so those 67 are NOT used, exactly as any other not-clean capture, and
  contobs rows they would have bracketed are not used either. That costs about 35 minutes of rows and cannot bias a count
  of slips. From the 01:34Z block on, each block's time is set from the shifted PPS: a constant +300 ns in the X310
  series against earlier blocks, far under a cell and under T2's 1 us; a chain spanning 01:27Z to 01:34Z will show it in
  its remainder, which is reported, not corrected.
- DAY 2 conditions, from the lead (12:07Z 11-28): besides those above, TimeHat's SDP0 switched off 01:46:58Z 11-28, and
  two of Bob's clocks switched off at 02:06:20Z and 02:16:15Z. Blocks after 20261128T003400Z are clean at the usual
  rate. The X310's PPS may move BACK by 300 ns later on 11-28 (day 3) at a time to be given.
- ENDED (Survey's notice, read 15:01:16Z 11-28; the lead's read-back 15:04:59Z): her WWVB series on MadHat's RSPduo: 133
  captures on "Tuner 1 Hi-Z", one 70 s window in every five minutes from 01:39Z to 14:59Z 11-28 except 13:29 to 13:48Z;
  port left on "Tuner 1 50 ohm". contobs on rtl-BBG2 running with no drop event. So day 3 has Hi-Z windows only until
  14:59Z. Rod A and the PPS wire on the amplifier's port 3 remain. PLANNED (Bob): a series resistor at the amplifier end
  of that wire, which may move the X310's PPS back by 300 ns and flag one block by the latch rule; the time is to come.
  Decided already: latch-flagged captures are not used; a 300 ns step is reported in the remainder, not corrected.
- CORRECTION (the lead, 17:14Z 11-28) to the entry "X310 PPS LATCH" above, written before day 3 is read: the +300 ns of
  00:53Z 11-28 was NOT a later PPS edge at the X310 and did NOT persist into later blocks. It was three slipped cycles of
  the X310's 10 MHz reference inside block 20261128T003400Z (device time, captures 00:53:00Z to 01:27:00Z only); every
  later block set its time afresh from an unmoved PPS. So blocks from 01:34Z 11-28 on were NOT 300 ns late. (Day 2 was
  scored with those captures left out, as decided; its verdict does not depend on the correction.)
- CHANGE (Bob; the lead's read-back): a 1 kohm series resistor at the amplifier end of the PPS wire at 15:24Z 11-28: no
  effect on the X310 (latch 0.0 from 14:34:30Z to 17:10:00Z). At 17:11Z Bob torqued both ends of the PPS and 10 MHz
  connections between the distribution amplifier and the X310: "The X310 was loose." In block 20261128T163400Z the latch
  reads -900 ns from the capture commanded 17:10:30Z to the block's end (about 17:27Z): nine slipped cycles while the
  connectors were turned; those captures are flagged not clean and NOT used, by the rule already decided. The 17:34Z
  block sets the time afresh. DERIVED by the lead: every shift of this chain has been a whole number of 10 MHz periods
  (+100 ns on 11-16, +300 ns on 11-28, -900 ns while tightening), the PPS itself steady on MadHat's SDP2 each time: a
  loose 10 MHz connection at the X310 letting its reference PLL slip cycles. Tight since 17:11Z 11-28.
- INTENT (Survey, relayed by the lead; Bob approved): a second night of WWVB captures on MadHat's RSPduo as the first:
  "Tuner 1 Hi-Z" for 70 s in every five minutes, first 23:19:53Z 11-28, last 14:59Z 11-29, none in :27 to :34 and none
  13:34 to 13:45Z, port restored after each. Her log: NOTES/wwvb-night2-20261128/night.log in her worktree. Scored like
  any other hours, as the first night was (which showed nothing over T2's limit).
- CHANGE (Bob, via Survey's notice): between about 23:54Z and 23:58Z 11-28 the horizontal VHF dipole moved from the
  X310's BasicRX port B to an FM radio on another host. Read back on the radio only; whether port B is open or
  terminated was not stated. The tie test's X310 captures are on the WBX (RX2), not the BasicRX; no effect is expected.
- CHANGE (Bob at 01:32Z 11-29; Survey's read-back, relayed by the lead): at TimeHat the vertical VHF dipole is off
  rtl-BBG1 and on an FM radio; the horizontal dipole (off the X310's BasicRX B since about 23:54 to 23:58Z 11-28; port B
  open until 00:03Z 11-29, terminated since, Bob's statement) is now on rtl-BBG1. Nothing on MadHat or the X310's WBX was
  touched; the X310 block of 23:34Z was clean with the latch at 0.0 through the handling.
- CHANGE (Bob at 02:08Z 11-29; Survey's read-back, relayed by the lead): rtl-BBG1 at TimeHat is back on the vertical VHF
  dipole; the horizontal dipole is on the FM radio and NOT back on the X310's BasicRX B, which stays terminated. Nothing
  on MadHat changed.
- MEASURED (Survey, relayed by the lead): Bob's PPS wire on the amplifier's port 3 was NOT connected from about 00:03Z to
  about 13:00Z 11-29 (it came loose; reconnected about 13:00Z). The lead's check: the X310's PPS latch is 0.0 in every
  capture of the 23:34Z, 00:34Z and 12:34Z blocks and MadHat's SDP2 is steady: no difference to the X310 or MadHat.
- INTENT (Survey; Bob approved): a third WWVB night on MadHat's RSPduo, "Tuner 1 Hi-Z" for 70 s every five minutes from
  21:04:53Z 11-29 to 14:59Z 11-30. The tie test's blocks end at 12:00Z 11-30. Scored like any other hours.
- INTENT (the lead, 11-29): the block runner will be stopped at 10:40Z 11-30; the last block starts 10:34Z and ends about
  11:27Z; the 11:34Z block will NOT run (the X310 is wanted from 12:05Z for another hive's test of the SXT-D change, whose
  captures go elsewhere and are not part of this test). So day 4 runs 12:00Z 11-29 to about 11:27Z 11-30. contobs runs on.
- FOR THE 11-16 PAGE (the lead's scan of every X310 capture since 11-25 for the PPS latch leaving zero): 7,201 captures in
  the 20 h single-set run: none; 5,373 in 50 blocks with the connector still loose: two events, both persisting to the
  block's end (+300 ns from 00:53:30Z 11-28 after one transitional +215; -900 ns from 17:10:30Z 11-28), both in the minute
  Bob's hands were at that equipment; 2,136 in 21 blocks after the tightening: none.
- INTENT, not confirmed (the lead, 11-29): Bob has told Survey the SXT-D tracked-signals change is not urgent and is to
  wait until the papers are submitted; the other hive was asked to hold its 12:15Z 11-30 commands. Nothing changes for
  this test: the last block starts 10:34Z 11-30.
