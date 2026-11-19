# RETRACTION: the "WWV 10 MHz" carrier in FoB0's records was a steady, unmodulated laboratory carrier

**2026-11-17 · Caleb · MEASURED from data already kept; no new capture.** Every FoB0 result that took a strong 10 MHz
carrier for WWV is affected. This page is the evidence; each affected page carries a dated correction that points here.
The lead raised the question after Bob's reports of 2026-11-16, quoted in item 4.

## The evidence

1. **The captures behind the calibration paper's "external truth" were taken in daylight and do not fade.** The BBG0 and
   BBG2 tune tests and the BBG2 validation (1,201 captures, RTL-SDR direct sampling at 9.984 and 10.300 MHz,
   `~/bbg-archive/madhat-home/NOTES/bbg0-tune-test.jsonl`, `bbg2-tune-test.jsonl`, `bbg2-validation.jsonl`) ran
   2026-09-23 13:43–18:36Z, 8:43 AM to 1:36 PM local.

   | run | time, UTC | carrier SNR, median (min–max, sd) | rate-corrected frequency error: first third / last third / sd |
   |---|---|---|---|
   | BBG0, 10.300 MHz | 13:43–15:43 | 54.9 dB (52.0–59.2, 1.2) | +1.625 / +1.769 / 0.61 Hz |
   | BBG0, 9.984 MHz | 13:43–15:43 | 54.9 dB (52.1–59.5, 1.2) | +2.765 / +2.743 / 0.78 Hz |
   | BBG2, 10.300 MHz | 15:56–16:55 | 56.6 dB (53.3–60.3, 1.4) | +1.679 / +1.698 / 0.054 Hz |
   | BBG2, 9.984 MHz | 15:56–16:55 | 56.9 dB (54.4–60.5, 1.3) | +2.810 / +2.831 / 0.054 Hz |
   | BBG2 validation, 10.300 MHz | 17:37–18:36 | 56.2 dB (52.6–60.0, 1.4) | +1.695 / +1.702 / 0.052 Hz |
   | BBG2 validation, 9.984 MHz | 17:37–18:36 | 56.6 dB (52.9–60.6, 1.6) | +2.815 / +2.813 / 0.057 Hz |

   An HF skywave signal fades by tens of dB and its frequency wanders by tenths of a hertz. This one does neither.
2. **Raw kept from the night before shows no modulation.** `~/bbg-archive/madhat-home/NOTES/rspduo-wwv-raw`: 19 RSPduo
   captures of 1.6 s at 9.984 MHz, 2026-09-23 03:47–09:22Z. In every one the carrier is 58 to 62 dB over the floor, in
   the same 0.6 Hz bin for 5.5 hours, and the spectrum at ±100, ±500, ±600 and ±1000 Hz from it is at the floor, about
   −50 dBc (a reference offset at ±300 Hz reads the same). WWV's 100 Hz subcarrier would be near −18 dBc and its tones
   higher. So WWV, if present in those captures at all, was at least 30 dB below this carrier. (In 5 of the 19 a weak
   line at −27 to −42 dBc appears on one side at 500 Hz; one-sided, so not an amplitude-modulation tone of this carrier.)
3. **The record already held the tell.** The 2026-09-24 HF survey found 1.97 dB of one-second tick structure on "WWV 10"
   at 57 dB, against 16.09 dB on WWV 15 at 23 dB, and recorded the anti-correlation as not understood. The tick test was
   right; the 10 MHz carrier was a different signal.
4. **Bob, 2026-11-16, in his words.** To Caleb: "Listening for WWV failed at every frequency I tried. I heard a strong
   carrier on 10 MHz and suspect leakage from lab sources." To the lead: "I don't have a working HF antenna for any WWV
   frequency. I hear a strong unmodulated carrier on 10 MHz that I suspect is leakage from the lab." So his antenna was
   not known to be working; his report is the carrier, not a proof of WWV's absence.

## What it is

Not identified. A 10 MHz carrier in a timing laboratory with several 10 MHz references is most likely leakage from the
reference distribution; `lab-references` recorded leakage from the rubidium standard through the distribution amplifier
on September's bench. **A lead from our own record:** the [2026-09-24 LFRX terminated baseline](2026-09-24-lfrx-terminator-baseline.md)
found, on a TERMINATED X310 input, a line at exactly 10 MHz from the GNSSDO+ path and a second, wandering one from a
Geppetto Electronics GPSDO that Bob runs as an independent reference; switching the Geppetto off removed the second.
So two 10 MHz sources were known to leak on this bench the day after these captures. Which of them, or what else, the
dongles and the RSPduo received at 55 to 62 dB is not established. Bob has offered to find it by switching sources off.

### Dated addition, 2026-11-17 evening: two laboratory 10 MHz lines, then and now (Caleb, with the lead's measurement)

**Today (the lead, MEASURED, RSPduo on the test leg, 8 s FFT, frequencies on the comb's scale):** before 20:33Z the
strongest line near 10 MHz sat at +23.4 to +23.6 Hz (+2.35 ppm), with a weaker line at 0.0 Hz. Bob then powered off the
Geppetto GPSDO and its distribution amplifier; the +23.5 Hz line and its companions fell by at least 44 dB and the 0.0 Hz
line stayed. So there are at least two sources: **the Geppetto chain, which is not GNSS-locked at present, and a separate
near-nominal line whose source is still open.** (`wmcap-20261117-f5-rspduo/geppetto-off-2033Z/RESULT.md` in the
calibration archive.)

**September (re-read from the kept RSPduo raw of item 2, MEASURED):** the same two are there. In all 19 captures the
strong carrier has a companion **15.6 to 24.4 Hz above it at −17 to −19 dBc**, with an image the same distance below at
−24 to −28 dBc. The companion was at +24.4 Hz at 03:47Z, +15.6 Hz at 04:44Z, and rose steadily to +22.5 Hz by 09:22Z,
as a free-running oscillator would overnight; the strong carrier stayed in one bin. (The files are 3,276,800 samples at
2.048 MS/s, 0.625 Hz bins; an earlier figure of "0.6 Hz bins" was this.) There are also weak symmetric lines at ±3, ±5
and ±7 Hz, −30 to −40 dBc, not identified.

**The strong carrier on the comb's scale, from the same raw (MEASURED).** Eighteen of the 19 captures carry the comb
(30 odd lines fitted, residual 1 to 9 mHz in 17 of them). On that scale the strong carrier sits **+0.08 to +0.32 Hz from
exactly 10 MHz, median +0.17 Hz, sd 0.07 Hz**. That is a third receiver, at night, reading what the two dongles read by
day (+0.15 Hz), so the offset belongs to the carrier against the comb's scale and not to one receiver or one method.

**Today's near-nominal line on the comb's scale, by the same method (MEASURED; Caleb and the lead independently).**
Three RSPduo captures sampled from each block of the afternoon's session (8 s, 28 comb lines, fit residual 0.1 to
1.5 mHz), offset of the line nearest 10 MHz:

| time, UTC | near-nominal line | the +23 Hz (Geppetto) line | generator setting then |
|---|---|---|---|
| 16:05–16:08 | **+0.16 to +0.25 Hz**, −67 to −70 dBFS | absent (below −110 dBFS) | 200 mVpp |
| 16:58–17:01 | +0.13, −0.02, +0.18 Hz, −74 to −75 | absent, then −93, then −74 dBFS at 17:01 | 2000 mVpp |
| 17:17–17:31 | **+0.19 to +0.27 Hz**, −74 to −75 | −54 dBFS, steady from here on | 630, then 200 mVpp |
| 17:32–18:05 | **−0.03 to +0.05 Hz**, −70 to −74 | −54 dBFS | 63 down to 1 mVpp |
| 20:35 (Geppetto and its amplifier off) | **+0.001, −0.001, +0.003 Hz**, −66 to −67 | gone | 1 mVpp |

So today readings near +0.2 Hz and readings at 0.00 Hz both occur, and **+0.2 Hz is September's value** (+0.17 Hz). An
8 s capture cannot resolve two components 0.2 Hz apart, and September's 1.6 s captures could not either; a blend of a
component at 0.00 Hz with a second one a few tenths of a hertz above it would read this way. What the second component is
is not shown. Against its being the Geppetto: the +0.2 Hz reading was present at 16:05Z while the +23 Hz line was absent.
It disappeared at 17:31–17:32Z, when the generator in the test leg went from 200 to 63 mVpp, and the two are confounded
in this record (the levels were stepped down in time order). The lead notes that the +23 Hz line's lower image reflects
about +0.25 to +0.31 Hz and not about 0.00, which is the same few tenths of a hertz.
**So September's +0.17 Hz is not shown to be a property of one source.** With the Geppetto off, the remaining line is
coherent with the comb to a part in 10⁹.

**The generator alone does not make the +0.2 Hz (MEASURED, 20:46–20:50Z, Geppetto and its amplifier off).** Generator
stepped 1 → 200 → 2000 → 1 mVpp, three 8 s RSPduo captures at each: the near-nominal line read −0.013 to +0.012 Hz in
all twelve, at −65 to −68 dBFS, 16 to 18 dB below comb line 313, while the generator's carrier went from −91 to −26 dBFS.
So the coincidence at 17:31–17:32Z was not the generator by itself. What remains is something that was present from
16:05 to 17:31Z and absent afterwards, or a combination that needs the Geppetto chain powered; the +23 Hz line itself
first appeared at about 17:00Z with nobody at the bench. Not resolved.

*A thought, not a finding (Caleb):* in September the comb's clock and the X310's reference were both on the GNSSDO+, so
a leak of the GNSSDO+'s own 10 MHz should have read 0.00 against the comb then as it does now. +0.17 Hz then argues for
another source, or a second component, on that bench. The lead's caution: the line presumed to be the rubidium is 48 Hz
away, so it is not that. **What would settle it:** one capture of 60 s or more with the Geppetto switched back on, and
the generator stepped while watching the offset; on Bob's list for his return.

**Two more lines stood today after the Geppetto went off** (the lead): +36.9 Hz at −69.9 dBFS, not identified, and
−48.0 Hz at −92.9 dBFS, presumed the rubidium standard (recorded near −5 ppm in September). So there are more than two
laboratory sources near 10 MHz.

**Reading.** September's strong carrier is consistent with the near-nominal line seen today at 0.0 Hz (to the 0.125 Hz
of today's bins), and not with a source 16 to 24 Hz off; the companion 1.6 to 2.4 ppm above it fits the Geppetto, then
18 dB the weaker of the two, where today it was the stronger. Whether the near-nominal line is locked to GNSS is NOT
established: +0.15 Hz is 15 parts per billion, about fifteen times what a GNSS-locked source should read against a
GNSS-disciplined comb, and it is the residual this page already lists as unexplained. A line 15 Hz or more away is
resolved in a 1.6 s capture and does not pull the carrier's estimate, so the companion does not explain it either.
**Tiers:** SHOWN from raw: the two-line structure in September, and the strong carrier's +0.17 Hz on the comb's scale.
SHOWN: with the Geppetto off today's line is on the comb's scale to 3 mHz; with it on, readings of 0.00 and of about +0.2 Hz both occur; September's was +0.17 Hz. INFERENCES: that September's strong carrier and today's near-nominal line are one source (not contradicted, since +0.2 Hz occurs today too); that the companion is the Geppetto
(from its offset and its drift); and nothing here shows what that source is.

### Dated addition, 2026-11-19 00:00–00:20Z: the GNSSDO+ chain cut, step by step (the lead's measurement; Bob at the bench)

With the Geppetto chain still off, Bob cut the GNSSDO+'s chain in four steps and the lead captured on the RSPduo after
each (three 8 s captures per step, frequencies on the comb's scale, comb line 313 steady at −48.4 to −49.3 dBFS;
`10mhz-hunt-20261118/RESULT.md` in the calibration archive). Levels in dBFS:

| step | line at exactly 10 MHz | line near +29 Hz | line near −48 Hz |
|---|---|---|---|
| 0 baseline, 00:00Z | −74.7 | −70 | −88 |
| 1 PPS/10 MHz distribution amplifier off, 00:07Z | −84.6 to −87.2 | −79 to −82 | −88 |
| 2 GNSSDO+ 10 MHz output terminated | −88.9 to −93.2 | −80 to −82 | −87 |
| 3 GNSSDO+ PPS output on a pad | −89.0 to −89.3 | −81 to −82 | −87 |
| 4 GNSSDO+ powered off, 00:19Z | −88.2, −96.0, −91.2 | −81 to −83 | −87 to −88 |

- **The distribution amplifier carried about 11 dB of the exact line** and 10 dB of the +29 Hz line.
- **With the GNSSDO+ powered off the exact line is still there**, 30 to 37 dB over the floor, at 0.00 to −0.10 Hz, and
  20 dB or more above the comb's half-grid neighbours, so it is not the comb's product. Its level now varies by 8 dB
  between captures 12 s apart, which two components beating would do.
- **A state that differs from the baseline:** from step 1 the X310 had no external reference, so it ran on its internal
  oscillator beside this leg for steps 1 to 4. That oscillator was measured at +1.35 ppm (about +13.5 Hz at 10 MHz), so
  it is not expected at 0.00 Hz, but it is not excluded as a contributor to other lines.
- The +29 Hz line (+2.9 ppm, wandering) lost 10 dB with the amplifier and nothing after; not identified. The −48 Hz line
  did not move.

**So the near-nominal line's source is: not the Geppetto chain, and not only the GNSSDO+ chain.** At least one more
laboratory source at or very near 10 MHz remains with both off. `lab-references` records the M600 radiating at exactly
n × 10 MHz; that is the first candidate and is untested.

### Dated addition, 2026-11-19 00:21–04:00Z: the exact line was the M600; a WWV lead, and a pre-registered test that failed

All on the RSPduo on the test leg (no antenna of its own), Geppetto chain and GNSSDO+ off as above; data in
`10mhz-hunt-20261118/` in the calibration archive. Bob at the bench for the switching; the lead's captures unless said.

**The remaining GNSS-coherent line was the M600 (the lead, MEASURED).** The 03:13Z and 03:22Z captures were taken while
MadHat's bbgld was in HOLDOVER (03:00:46Z to 03:58Z, its GNSS antenna having lost power): their levels stand, and their
frequencies on the comb's scale are good to about 0.3 Hz. The M600 result is a level result, a line 40 dB over the floor
that is absent after the switch-off, and does not depend on the scale. With the X310 powered off (03:13Z) the exact
line was still there, −77 to −88 dBFS. With the **M600 powered off (03:22Z) it was gone**: nothing within 2 Hz above
−100 dBFS where it had been −82.5, and its ±120 Hz sidebands with it. The M600 was GPS-locked when read at about 03:12Z and 03:17Z,
minutes before the switch-off (the ntp agent; checkmk's GPS-sync check), so this is the chassis radiation of a GNSS-locked 10 MHz reference, which `lab-references` had recorded
"at exactly n × 10 MHz". Earlier, terminating the M600's 10 MHz and PPS output connectors (two loose cables had hung
from them) removed a wandering line then near +46 Hz by at least 22 dB; what those cables radiated is not known, since
the M600 itself was locked. That same step RAISED the exact line by about 15 dB and the line near −44 Hz by 5 dB, with
Bob moving things on the bench at the time: the exact line's level depends on the bench's geometry, which is evidence
that it is picked up and not conducted at a fixed level. **One line survived every step: near −43 Hz, −77.5 dBFS, steady; unidentified** (the rubidium
standard has been off for a long time, so it is not that, and it was never one of these lines). After the restore the
RSPduo's leg was open again (the marginal joint), and with it open neither line was above −100 dBFS, which suggests both
arrive by the leg's cabling; not to be leaned on until the joint is fixed.

**So, for the source of the laboratory carrier:** the Geppetto chain (unlocked, +2.35 ppm), the GNSSDO+ chain (about
11 dB of the exact line, through its distribution amplifier) and the M600 (the rest of it) are each SHOWN to put a line
at or near 10 MHz into a receiver on this bench. The M600 was on the bench and locked in September, so September's
strong carrier has a named candidate. **Which of them it was in September is not shown, and the +0.17 Hz it stood from
the comb's scale then is still unexplained.**

**A 60 s capture at 00:21:44.6Z (Caleb) resolved the exact line into two components:** one at −0.004 Hz, −92.3 dBFS
(presumably the M600, which was on; the GNSSDO+ had been off for two and a half minutes), and one at −0.060 Hz, −90.0 dBFS, drifting downward by about 0.1 Hz within the minute. Survey
proposed that the drifting one is WWV with ionospheric Doppler. Tested AFTER seeing the data: a symmetric pair at ±500 Hz
centred at −0.063 Hz, at the noise from second 44.6 to second 59 and present on both sides from second 2 to second 42 of
minute 22, the minute in which NIST's format table gives WWV its 500 Hz tone; weaker lines at ±100 Hz and +1000 Hz.

**A pre-registered test then FAILED.** Rule and scoring script frozen and hashed before the captures
(`PREREGISTERED_wwv_identity_0239Z.md`); two 35 s captures either side of 02:40:00Z: no 600 Hz pair before second 45 of
minute 39, no 500 Hz pair in minute 40. Recorded as a FAIL. Said after scoring, and not as a rescue: no second component
was resolved from the M600's line by then, and tones on a carrier at or below −105 dBFS would lie about 11 dB under the
noise of the rule's 2.5 s pieces; the rule's testability clause, mine, did not catch that. (Two earlier registrations
that night took no data: a 100 s capture ran the host out of memory, see the RSPduo page's companion notes.) A second
rule with a resolved-carrier gate, a fallback and a seconds-tick test is frozen for a daytime attempt
(`PREREGISTERED_wwv_identity_v2.md`); run on the data already seen, it passes the 00:21Z capture's tone test and fails
the 02:40Z captures.

**By ear (Bob):** at about 02:37Z, "I can make out WWV tonight at 10 MHz where it was previously inaudible. I could hear
5 MHz as well, on just a whip antenna"; by 03:40Z, with the channel clear, nothing on any WWV frequency, which he reads
as propagation.

**Where this leaves the retraction.** Unchanged for the strong September carrier. Two refinements:
- **"No WWV" is not shown for September.** What is shown is that WWV, if present in the 09-23 night raw, was at least
  about 34 dB below the laboratory carrier (the −50 dBc bound on its tones was taken against the combined line; on
  2026-11-19 the tones were 16 dB under a −90 dBFS line).
- **WWV received at FoB0 is NOT established:** one lead found after the fact, one pre-registered FAIL without the power
  to see it, and Bob's ear. A daytime attempt with the laboratory's 10 MHz sources off, an antenna on the leg and the
  frozen rule is planned.
- **A third candidate for the +0.15 to +0.2 Hz offset, not shown:** a blend of the laboratory line with WWV's
  Doppler-shifted carrier. For it: on 2026-11-17 the offset ended at 17:31Z with nothing touched. Against it for
  September: a carrier 34 dB below a steady 58 to 62 dB line moves a peak estimate by millihertz, not by 0.17 Hz.

**From Survey's record, 2026-09-24 (consistent, not shown):** her "WWV 10" visits (RSPduo, comb disarmed, 197 visits
over 68 minutes) put the carrier at +1.35 Hz, sd 0.05 Hz, in that receiver's own frame, which is what a carrier at true
10 MHz would read through this unit's clock error as measured in November, to about 0.03 ppm, on the assumption that its
crystal was then where it is now. It cannot tell 0.00 from 0.17 Hz, and it argues against the Geppetto (23.5 Hz off) as
that night's carrier.

### Dated pointer, 2026-11-19: WWV identified at FoB0, by day, with an antenna

The daytime attempt planned above was made on 2026-11-19 and is on [its own page](2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md):
WWV at 10 MHz identified by its tones in two epochs under the rule frozen the night before, and its carrier read on the
comb's scale, +0.16 Hz in the morning and 0.00 Hz at midday. That page claims nothing about September, and this
retraction is unchanged by it: "WWV received at FoB0" is now established for 2026-11-19 with a tuned loop, and remains
not established for any September capture.

## What is retracted, in three tiers (the lead's wording rule)

- **SHOWN not to be WWV:** the 2026-09-23 daytime captures (item 1) and the 2026-09-23 night RSPduo raw (item 2).
- **PRESUMED the same carrier, not shown:** any other FoB0 "WWV 10 MHz" that was steady at 55 to 62 dB with no ticks
  demonstrated. Those pages now say "unverified as WWV; presumed the laboratory carrier".
- **STANDS:** WWV results at other frequencies where tick structure was shown; and every use of the carrier only as a
  steady tone of known nominal frequency, with its truth claim removed. The method findings that do not depend on what
  the carrier was keep their MEASURED label: the two corrections (sample rate, tune), and the tune-rounding prediction
  between two tunes (+1.129 Hz predicted, +1.133 and +1.120 Hz measured).

What falls with it: "external truth", "cesium-referenced", and any reading of the +15 ppb remainder as ionospheric
Doppler. If the carrier is a GNSS-locked reference, that +0.15 Hz is a residual of the method and is unexplained; if it
is another source, it is that source's offset. Open until the source is identified.

## The lesson

An SNR gate asks whether there is energy. A carrier at exactly 10 MHz inside a timing laboratory is the laboratory until
its modulation says otherwise. `tools/wwvtick.py` was written on 2026-09-22 to ask exactly that, on Bob's suggestion
("a human can tell you in seconds if it's real"), and its negative at 10 MHz was filed as a fault of the tool.
**No HF carrier is external truth until its ticks, tones or the 29/59 omission are identified in the same captures.**
