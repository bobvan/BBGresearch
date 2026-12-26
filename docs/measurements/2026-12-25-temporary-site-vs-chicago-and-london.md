# A temporary site away from the metros, against Chicago and London: more FM than FoB0 on the same rig, under half its TV, no ATSC 3.0, and one HD Radio station as the only frame-stamped time

*Survey, 2026-12-25. Confidence: [M] measured, [D] derived, [A] assumed. One night, one indoor whip, one receiver pair.
Station list published with Bob's agreement of 2026-12-25 ("OK to publish the station list, without levels"), so this page
gives no signal levels, and no per-station decode rates either, since a rate shows which stations sit near this site's
detection edge (the lead's review). The comb's effect is given in aggregate.*

*Named **FoB99** on 2026-12-25 (GLOSSARY); this page predates the name and calls it "this site". The night of 2026-12-25
to 26 at a second window, and the HD Radio station timed against the watermark over 28.5 h, are in the
[Addendum of 2026-12-26](#addendum-2026-12-26-fob99s-second-window-and-the-night).*

## The question

Bob, 2026-12-25: *"One way to think of our goal in surveying this remote spot is to juxtapose it against Chicago and
London. I think we could reasonably hope to recover SoOP signals useful for timing in those major metros. Whether that's
possible or not at this remote spot, it would be helpful to quantify the difference in signals between those major metros
and this remote site."* And earlier: *"Can you go farther than a simple census to see if the timecodes can be heard?"*

## Short answer

- **The count of stations is not what separates this site from Chicago. Their timing value is.** On the same rig, this
  site gave **10 to 11 FM stations with RDS** against FoB0's 4 to 7. But it gave **8 to 10 ATSC 1.0 channels** against 23,
  **no ATSC 3.0** against 2, and **one HD Radio station** against 2 [M].
- **The one frame-stamped, GPS-type time source heard here is one HD Radio station, WCMW-FM 103.9.** Its frame label held
  constant to **0.04 ms sd over 2 h** (nine readings against GNSS, in both comb states) [M]. On this rig it decodes
  reliably with the watermark comb off and only intermittently with it on. *(Amended 2026-12-26: timed against the
  watermark, its frame edge held 0.4 µs sd overnight and 1.8 µs over 28.5 h, across both placements; the Addendum.)*
  - Chicago has more of everything in this class. RF12's ATSC 3.0 frames arrive within about 15 ns rms of a constant
    between steps, and 6 of 16 HD Radio stations' frame edges stay within 4.1 µs over 8 h.
  - London has DAB, whose time code is constant to 0.05 ms for a week at two sites.
- **The data-stream time codes are as poor here as in Chicago.**
  - **RDS clock time:** 1 of 12 RDS stations sends it, and it arrived **1.0 and 1.7 s early** at two minute edges 2 h
    apart [M].
  - **PSIP system time:** not decoded on this rig. Its field syncs (PN511) were heard on 3 channels, but the code itself
    was not, and whether the sample rate or the signal level is to blame is not separated [M].
- **Internet time looks worse here too, but it was not measured the same way.** In twelve readings, the eight NTS servers'
  offsets spanned 12 to 77 ms (median 23 ms), at 59 to 281 ms round-trip delay, through a link measured at 43 kB/s [M].
  At FoB1, NTS's 95 % error was 1.23 ms. A spread across servers is not a 95 % error, and this host's clock was not
  disciplined while it read them, so the two figures are not like for like.
- **So a BBG clock here would lean on one HD Radio station and its own oscillator [D].** In Chicago, PN511 and the ATSC
  1.0 pilots are usable because other BBG clocks see the same transmitters (common view). No other BBG clock is anywhere
  near this site, so here those marks have nothing to be compared against.

## Conditions

- **Rig:** TimeHat, the same receivers and antenna as the FoB0 baseline
  ([`2026-12-22-timehat-station-census-baseline-fob0.md`](2026-12-22-timehat-station-census-baseline-fob0.md)).
  - A 46 cm whip on a window ledge, indoors, through a resistive splitter feeding two Airspy Minis.
  - The census Mini, 2E794CD7, at 6 MS/s with the FoB0 page's tunes and gains.
  - The second Mini, 2E9C7DD7, for the cold-start series and this night's 65 s time-code looks.
  - TimeHat's watermark generator is tap-based, not a resistive combiner (Bob, 2026-12-25).
- **Site:** a temporary site away from any major metro, outside the FoB and FiL schemes. Under Bob's rule (2026-12-25), an
  observed station list may be published if the intersection of the stations' FCC coverage contours holds at least 100
  homes. For this list it holds **about 9,900 housing units, well over 100**. It was computed privately from the FCC's
  public contour files and Census 2020 block groups. That intersection is a derived position, so nothing about it but
  this verdict is published.
- **Times:** census captures 2026-12-25 00:42Z to 07:26Z, 20 rounds. The counts are the census arm's own records: 54
  captures, and one the arm skipped for RAM. bbgld also deferred seven catch-up items it queued after its restarts (six
  census-tv-vhf, one census-fm; the lead); they never reached the arm and are not counted. bbgld then ended its run on
  an undervoltage (07:40:44Z), and the survey items stopped.
- **Watermark:** the comb pin (SDP3) alternated between 32 kHz and a driven 1 Hz in 90-minute blocks, with Bob's agreement.
  The PPS on SDP0 stayed at 1 Hz from 01:29Z on. "Comb off" below means the 1 Hz blocks, plus the time from bbgld's
  restart at 00:42Z until the pins were first established at 01:29Z, when neither pin was driven and no watermark was
  injected. The comb's cost is measured in
  [the FoB0 page's Addendum (2)](2026-12-22-timehat-station-census-baseline-fob0.md): its edges raise the 102 MHz tune's
  empty-channel floor about 4 dB.
- **Counting:** the census arm's own `--summary` on main (`src/bbg/bbgad_census.py`), with the FoB0 page's rules
  unchanged. FM is counted by PI, so a PI heard on two frequencies is one station.
- **Time codes:** `tools/tclook.py` (main 9e83279), a diagnostic that reuses the arms' decoders on bbgld's captures.
  - **HD timing:** taken from the receiver's per-transfer PHC stamps (tclook's sample clock), not from the watermark.
  - **Stamp latency:** each capture's first 0.5 s sets the latency reference, and each retune adds whole 8,192-sample
    losses (Caleb's [`2026-12-25-airspy-mini-delivery-latency-follows-the-cpu-clock.md`](2026-12-25-airspy-mini-delivery-latency-follows-the-cpu-clock.md)).
  - **PHC to UTC:** through a GNSS PPS on the PHC, the F10N on SDP1 by EXTTS, logged from 04:29Z by the lead.
  - **Not removed:** the cable and pin delay, and the receiver's minimum latency (about 1.9 ms).

## The station list [M]

### FM

Every station below had RDS decoded by the census. Clock time and the bit clock are from tclook's 65 s looks.

| MHz | station | how identified | RDS clock time | RDS bit clock on the 19 kHz pilot |
|---|---|---|---|---|
| 88.1 | WBLW | the only licensed facility on 88.1 that fits the rest of the list; its PI 5B06 decodes to WCKS | 0 of 2 minute edges | locked |
| 88.5 | WIAB | its PS names it; its PI 69C8 is the network parent's (WIAA) | 0 of 2 | locked |
| 91.7 | WCML-FM | PI | 0 of 1 | not locked |
| 93.5 | WBCM | PI | 0 of 2 | not locked |
| 95.3 | WWSS | the only facility on 95.3 that fits; its PI 650F is a network PI (WGFN) | 0 of 2 | unclear |
| 96.3 | WLXT | PI | 0 of 2 | locked |
| 98.9 | WAWM | PI | 0 of 2 | not locked |
| 99.7 | W259AH (translator) | the only facility on 99.7 that fits; it shares PI 8461 with 100.9, so the census folds it into 100.9 | 0 of 2 | not locked |
| 100.9 | WQHN | the only facility on 100.9 that fits; its PI 8461 is a network PI (WSBX) | 0 of 2 | not locked |
| 102.9 | WMKC | PI | **2 of 2: 1.02 s early (03:49Z, on NTP) and 1.65 s early (05:49Z, on GNSS)** | not locked |
| 103.9 | WCMW-FM | PI; HD Radio, below | 0 of 2 | not locked |
| 105.9 | WKHQ-FM | PI | 0 of 2 | not locked |

- **The comb, in aggregate:** with the comb on, the census counted 10 of these 11 PIs, against 11 with it off. Four
  stations were decoded in a smaller share of captures with the comb on, and one of them in none.

- **Four more FM carriers with no RDS decoded:** 90.9 WTCK, 91.3 WJOG, 103.3 W277DY (a translator) and 106.7 WSRT. Each is
  identified by frequency alone, as the only licensed facility on its frequency that fits the rest of the list. Weaker
  carriers, and one PI seen in a single 65 s look that the census never counted, are not listed.
- **Two decodes that are not stations:** 92.1 MHz carried 96.3's PI and station name, and 97.9 carried 98.9's. No licensed
  facility on 92.1 or 97.9 fits the rest of the list. They are most likely spurious responses of the receiver to the
  stations 4.2 and 1.0 MHz away [inference, untested]. The census, counting by PI, already folds them in.
- **The RDS bit clock against the pilot:** this is the bit clock's frequency against 1/16 of the 19 kHz pilot, from tclook's
  65 s looks (one to six per station).
  - Three stations are locked to within 0.02 ppm, with the phase steady to 0.05 cycles sd: 88.1, 88.5 and 96.3.
  - 95.3 reads +0.06 ppm, but its phase wanders (0.17 cycles sd), so it is unclear.
  - The rest run 0.55 to 5.7 ppm off. The arm's pilot-cycle method for RDS needs the lock.

### HD Radio

- **One station decoded: 103.9 WCMW-FM.** It decoded reliably with the comb off, and only intermittently with it on.
- **Screening:** 5 to 16 channels per round screened as possible HD, and no other decoded.
- **FoB0, same rig, comb on:** 2 stations, 90.1 and 94.3.

### Television

Every channel below had its ATSC 1.0 pilot counted by the census.

| RF | station | field syncs (PN511) |
|---|---|---|
| 8 | WGTQ | not tried |
| 16 | WTOM-TV | not tried |
| 20 | W20DT-D | not tried |
| 22 | W22EL-D | not tried |
| 24 | WCML | not tried |
| 27 | W27DQ-D | **heard** (one look) |
| 29 | WGTU | not tried |
| 31 | W31FA-D | **heard** (two looks) |
| 34 | WCMV | not heard (one look) |
| 35 | WPBN-TV | **heard** (two looks) |

- **The comb, in aggregate:** 8 pilots with the comb on and 10 with it off.

- **How the stations are identified:** each channel has exactly one licensed digital facility that fits the rest of the list.
- **ATSC 3.0: none.**
  - No census capture found a bootstrap on any channel, VHF or UHF.
  - Four 10 s looks at the VHF channels 8, 9, 10 and 13 found none either.
  - RF12, FoB0's ATSC 3.0 station, is a Chicago station and was not expected here.
- **PSIP system time: not decoded.**
  - Five attempts on three channels with field syncs (two tunings, 1 to 2 s each) gave no Reed–Solomon-clean block.
  - The Minis offer only 6 and 3 MS/s, while the 8VSB demodulator wants 7 MS/s or more.
  - So whether the rate or the signal level is to blame is not separated.
- **ch30's line is not a station.**
  - The census counted ch30 in one capture.
  - It is the line the FoB0 page reports, at the same offset from the nominal pilot to one bin, and here an 8VSB
    demodulation found no field syncs under it.
  - It travels with TimeHat (another Mini, the host or the injector; the FoB0 page's amendment of 2026-12-25) and is not
    counted.

## Against FoB0, on the same rig [M]

| | FoB0, first night (comb on, 18 rounds) | FoB0, 31 h (comb on) | here, comb on (9 rounds) | here, comb off (11 rounds) |
|---|---|---|---|---|
| FM with RDS, by PI | 4 | 7 (3 of them in 2–3 of 62 captures) | **10** | **11** |
| HD Radio, decoded | 2 | 2 | 1, intermittently | 1, reliably |
| ATSC 1.0 | 23 | 23 | **8** | **10** (ch30's line not counted) |
| ATSC 3.0 | 2 | 2, then 1 | **0** | **0** |

- **Like for like is comb on against comb on.** FoB0 ran with the comb on throughout, and the comb costs weak FM and HD
  Radio here. So FoB0's FM and HD counts are lower bounds; a comb-off census at FoB0 is owed.
- **FM is the surprise.** The metro gave fewer RDS stations on this whip than a rural site. At FoB0, every RDS station sat
  between 89 and 94.3 MHz. On the upper tunes, channels 8–14 dB over the band median decoded no RDS in 17 rounds.
  - The FoB0 page reads this as the band limiting the count, not the decoder [A].
  - Here RDS decoded on every tune.
  - The comb is not the explanation: here RDS decoded 10 stations with the comb on.
  - Why the crowded band does worse is not tested. Candidates: overload of the Mini by many strong signals, or
    adjacent-channel crowding.
- **TV and ATSC 3.0 go the way the metro does.** Chicago's stations give 23 pilots on this whip; this site has 8 to 10,
  four of them low-power. ATSC 3.0 is absent.

## Time codes, by the role they can play

The Chicago and London figures are from
[`2026-12-16-soop-time-codes-chicago-and-london.md`](2026-12-16-soop-time-codes-chicago-and-london.md) and
[`../design/stably-biased-anchors-and-the-indoor-clock.md`](../design/stably-biased-anchors-and-the-indoor-clock.md).
They were measured on other receivers, so only the classes compare, not the digits.

| role | Chicago (FoB0, FoB1) | London (FiL0, FiL1) | this site |
|---|---|---|---|
| **frame-stamped time, GPS-type** | ATSC 3.0, RF12: time field 11.885 s late (15.44 to 15.48 s on a later date); arrival against GPS within about 15 ns rms between steps (+38.0 ms and +3.55 s steps seen). HD Radio: 6 of 16 stations' frame edges within 4.1 µs over 8 h (corrected 2026-12-21 from 6 of 17 within 4 µs); labels wrong by whole hours plus 15–19 s on most GPS-locked stations | DAB: 5 ensembles, 0.87–0.92 s late, each constant to 0.05 ms over 7 days at two sites | **HD Radio, one station (WCMW-FM):** label constant to 0.04 ms sd over 2 h, in both comb states; decoded reliably with the comb off, intermittently with it on. No ATSC 3.0, no DAB |
| **data-stream codes** | RDS CT: 7 of 22 stations send it, none within its ±0.1 s. PSIP: 1 of 11 inside its ±1 s all day | RDS: the BBC networks within ±0.1 s on median; 5 others 0.4–2.6 s late. DVB-T: arrival 0.7–1.6 s after the stated second | **RDS CT: 1 of 12 sends it (WMKC), 1.0 and 1.7 s early, moving 0.6 s in 2 h.** PSIP: not decoded on this rig |
| **marks with no code** (need common view or a calibrated SigClock) | 23 ATSC 1.0 pilots on this rig; PN511 in common view between FoB0 and FoB1: SoOP floor 15–17 ns | not measured | 8–10 ATSC 1.0 pilots; PN511 heard on 3 of the 4 stations looked at; 3 RDS bit clocks locked to their pilots. **No second BBG clock in range, so no common view** |
| **Internet** | NTS at FoB1: 95 % of errors within 1.23 ms of the median | not measured | NTS: 8 servers; offsets spanned 12–77 ms per reading (median 23 ms, twelve readings), at 59–281 ms round-trip delay, read by an undisciplined host clock; link 43 kB/s [M] |

### HD Radio at this site [M]

- **Label constancy:**
  - Nine readings of the frame label against GNSS, 05:26–07:26Z, across both comb states, on the 102 and 106 MHz tunes,
    agree to **0.04 ms sd (span 0.12 ms)**.
  - tclook records the lateness to 0.1 ms, so this is a constancy at the recording's resolution, not a µs figure.
  - A tenth reading, from a cold-start capture at 04:31:50Z on the other Mini, agrees.
- **The offset:**
  - The label states a time **29 h and about 5.07 s** earlier than the frame's arrival, in the HD arm's label convention
    (`bbgad_hdradio`).
  - That is the same kind of whole-hours-plus-seconds error the Chicago stations show.
  - The fraction of a second also holds the path delay, so it is given only to 10 ms.
- **What was not read:** the station's "time locked to GPS" flag (SIS bit 65). *(Read 2026-12-26: it says not locked,
  while the station's timing holds as if it were; the Addendum.)*
- **A correction on the way:** the raw readings spread over 4.2 ms. That spread was our sample clock, not the station.
  The Airspy loses 8,192 samples at some retunes, and its delivery latency follows the CPU clock. A single intercept per
  capture put later segments a step early (tclook's history; Caleb's latency page).

### Internet time at this site [M]

- **At boot:** NTS reached 1 of 8 servers, because DNS failed before Wi-Fi was up.
- **After a restart:** all 8 had keys but stayed silent. The site's network drops IPv6 NTP sent from source port 123, and
  the servers had resolved to IPv6.
- **The fix:** the lead preferred IPv4 in `gai.conf`. All 8 then answered.
- **The host clock:** TimeHat's REALTIME ran about 1.5 s slow and undisciplined all night (monitor-only ntpsec), drifting
  about 18 ppm. ntpq reports each server's offset from its last poll, so the drift adds to the spread across servers, and
  the 12–77 ms overstates what a disciplined client would see [D]. tclook took the whole second from the median of the
  servers, and from 04:29Z its timing from the PHC and the GNSS PPS.

## What it means for a BBG clock here [D]

- **Holdover from a single HD Radio station is possible here. Network GNSS is not** (*network GNSS* was *remote GNSS*
  until 2026-12-26, GLOSSARY).
  - A BBG clock that had GNSS once could learn WCMW-FM's label offset and keep time from its frame edges.
  - That holds to the station's own stability, which the two hours here bound only at 0.04 ms, and only while the offset
    stays put. *(2026-12-26: now 0.4 µs sd over 28.5 h, timed against the watermark; the Addendum.)*
  - This is the DAB recipe of the London page, with one transmitter in place of five ensembles.
  - Nothing else here offers it.
- **The marks that serve Chicago need a network that isn't here.**
  - PN511 and the 8VSB pilots are good marks: 15–17 ns common-view floors in Chicago.
  - But their transmitters' clocks wander, so they need another clock watching the same transmitter to cancel it.
  - With no BBG clock in range, a clock here can use them only for frequency.
- **The watermark costs exactly the signals this site depends on.** Here, the 32 kHz comb made the one HD Radio station
  intermittent, and cost the weaker FM stations RDS in some or all captures. That is Hardy's injector requirement I-WM-9, "the watermark must
  not cost an arm its decode" ([`../design/rev-a-requirements-injector.md`](../design/rev-a-requirements-injector.md)),
  and a clock at a site like this one is where it binds hardest.
- **"Quantify the difference," in one line:**
  - Chicago offers a timing chain, ATSC 3.0 or HD Radio → PN511 → watermark, plus a network to calibrate it.
  - London offers DAB.
  - This site offers one HD Radio station and a pile of FM carriers whose time codes are seconds off.

## What this does not say

- **One night at one window.** The whip sat on one ledge, through one splitter. Bob may move TimeHat to a better ledge,
  with better power and Internet, and the counts here could move with it. A census after the move is the comparison.
  *(2026-12-26: they moved, with the placement and the antenna state; the Addendum.)*
- **The comb's effect on TV is not measured.** With the comb off, two channels appear that the comb-on rounds never
  counted, and other channels move both ways. That is what round-to-round variation near the detection threshold looks
  like, so it is not read as a comb effect.
- **RDS clock time saw only one or two minute edges per station.** A station that sends CT only on some minutes could be
  missing from the tally.
- **PSIP was not given a fair test.** The sample rate was below the demodulator's.
- **The HD Radio constancy is two hours of one station, through a stamp path.** It is not a µs figure and not a
  GPS-lock claim. *(2026-12-26: the µs figure is in the Addendum. The GPS lock is still inferred from the timing, since
  the station's flag says otherwise.)*
- **London has no census on this rig.** Its column is time codes only.

## Addendum (2026-12-26): FoB99's second window and the night

*Survey, 2026-12-26. TimeHat moved to a second window at 17:57Z on 2026-12-25 and stayed until a clean halt at 14:03:29Z
on 2026-12-26: the same whip, cable and splitter, with a different power supply and a thicker cable from 18:19Z (GLOSSARY,
FoB99). Read from the lead's copy of TimeHat's bbgld records, made at the halt.*

### Three antenna states, and the hours excluded [M]

| state | the antenna state held | census used here | watermark comb |
|---|---|---|---|
| first ledge (the page above) | to the move at 17:57Z on 2026-12-25 | 00:42Z to 07:26Z (the page above) | 32 kHz and a driven 1 Hz, in 90-minute blocks |
| second window, evening | from 17:57Z (a new supply and a thicker cable at 18:19Z) to the step, which fell between 23:35:39Z and 23:53:56Z | 18:25Z to 21:56Z; none ran after 22:15Z | 32 kHz |
| second window, night | from the step to the halt at 14:03Z on 2026-12-26 | TV from 01:05Z, FM from 01:26Z, to 13:56Z | 32 kHz from 00:59:27Z, not driven before |

- **Evening to night is a change of antenna state, not of the receivers.**
  - At fixed gains, the census captures' ADC rms fell 5.7 to 6.7 dB at 98, 102 and 106 MHz, and 1.7 to 2.4 dB at 90 and
    94 MHz, between 23:35:39Z and 23:53:56Z (Caleb's bracket, rechecked here).
  - Stations moved both ways in the census's own level estimate, some up 6 to 13 dB and others down 7 to 14 dB. That is a
    change of pattern, not a loss.
  - Every receiver setting in the two bracketing sidecars matches (the lead).
  - The interval holds Bob's handling of the box, a keyboard at about 23:38Z, and a power cycle at 23:53:33Z. The monitor,
    the whip and TimeHat did not move (Bob, 2026-12-26), and the cause is not identified. A connector disturbed without a
    visible move is the lead's candidate [A].
- **The HDMI cable to a monitor is not the cause.** Unplugged at 02:57Z, it moved the levels −3.7 to +2.4 dB in one step.
  They then held to 0.9 dB, as they had for the 1.5 h before.
- **The outages:**
  - At 22:19:14Z the i226 lost its PCIe link and the Wi-Fi went with it; the last GNSS PPS was timestamped at 22:19:11Z.
    bbgld ended, so no census ran until a boot at 23:35:01Z.
  - At 23:49:06Z the lead's live ASPM change cost the Wi-Fi, with no link loss (H-NIC-9). From 00:00:40Z came three more
    link losses and reboots, then the change to 2.5 GT/s at the 00:57:18Z boot (H-NIC-8 and H-NIC-9 in
    [`../design/rev-a-requirements-hat.md`](../design/rev-a-requirements-hat.md)). There was no link loss after that boot.
  - The census captures taken at the starts of those boots, 23:35:39Z and 23:53:56Z, ran with the comb not driven. They
    are used below only for levels and for one comb-off count. No HD Radio mark is used from 22:19:11Z to 00:59:27Z.

### HD Radio: WCMW-FM timed against the watermark [M]

- **What is timed:**
  - The HD arm's mark (`bbgad_hdradio`): the L1 frame edge, timed against the watermark recovered from the same capture.
  - The captures are the cold-start series' on the second Mini, 2E9C7DD7, every 30 minutes.
  - Each mark is put on GNSS through the F10N's PPS on SDP1 (the truth log), and read as its phase on the GPS-aligned L1
    frame grid (65,536/44,100 s).
  - The constant (path, cable and pin delays) is neither removed nor given. The figures below are stability only.
- **Yield:**
  - First ledge: 4 stock decodes (one frame each) inside the truth log.
  - Night: 20 of 27 cold-start captures gave an accepted folded decode, of 4 or 8 frames. A fold is accepted only when the
    decoder's block timings inside it scatter by less than 1.5 µs. Two were refused, at 4.0 and 5.4 µs, and five gave no
    mark.
  - No other station gave a mark at FoB99.
- **Constancy:**
  - **The night: 0.40 µs sd** over 19 marks. One more mark sat 2.8 µs off, about eight times the scatter's MAD, and is
    excluded.
  - **All 23 remaining marks:** 2026-12-25 09:02Z to 2026-12-26 13:32Z, 28.5 h, across both placements, the reboots, the
    link-speed change and the antenna-state step. **Span 1.8 µs**; residual 0.41 µs sd about a straight line.
  - **The line's slope**, the station's frame rate against GPS: **−0.003 ± 0.003 ppb** (1σ).
  - **The two placements agree within 2σ:** the night's mean sits 0.3 ± 0.2 µs from the first ledge's (from the scatter).
    That is a change of one station's delay at one site, which is published at full precision
    ([`../reference/site-privacy-and-rounding.md`](../reference/site-privacy-and-rounding.md), "changes over time of any
    delay").
- **The decoder's own sd:**
  - The stock decode's reported sd matches its scatter (χ²/dof 1.2, 4 marks).
  - The folded decode's reported 1.65 µs is about 4× its scatter (χ²/dof 0.06, 19 marks, the outlier excluded).
- **The station's flag says it is not locked to GPS.** SIS bit 65 read 0 on all four stock decodes (the folded decode
  carries no SIS). The flag works in this arm: on TimeHat's own records from FoB0 it reads 1.0 for some stations and 0.0
  for others (352 and 730 marks; the lead, from `hdradio-marks.jsonl`). So the station holds like a GPS-locked one while
  flagging that it is not [D].
- **Against Chicago:** 4 of Chicago's 16 stations held within 1.5 µs over 8 h, on the X310. WCMW-FM held 1.8 µs over
  28.5 h, through an Airspy Mini and the watermark. Its edge sits about 0.72 s off the GPS frame grid (given to 10 ms,
  since it holds the path delay), within Chicago's range of 0.07 to 0.73 s.

### The census in each state [M]

| | first ledge, comb on (9 rounds) | first ledge, comb off (11 rounds) | second window, evening (7 FM rounds) | second window, night (26 FM rounds) |
|---|---|---|---|---|
| FM with RDS, by PI, over the state | 10 | 11 | **10** (10 in every round) | **8** (5 to 7 per round) |
| HD Radio, decoded | 1, intermittently | 1, reliably | **1, reliably** | **1, intermittently** |
| ATSC 1.0, over the state | 8 | 10 | **8** (6 to 7 per round) | **9** (7 to 9 per round) |
| ATSC 3.0 | 0 | 0 | 0 | 0 |

- **Counting** is the census arm's `--summary` on main, unchanged, run on each state's records. The night counts start
  once the comb was established at 00:59:27Z: the TV items from 01:05Z and the FM captures from 01:26Z.
- **The comb's cost to HD Radio depends on the placement.** On the first ledge, with the comb on, WCMW-FM decoded only
  intermittently. In the evening at the second window, also with the comb on, it decoded reliably, and in the night state
  intermittently again. So the comb costs a station near its decode edge, and the placement moves the station across
  that edge [D].
- **The night state decoded RDS from two fewer stations than the evening.** One comb-off capture at 23:53:56Z, in the
  night state, decoded RDS from 11.
- **Two stations newly heard.** The 100-homes check was rerun privately with them added, and its verdict is unchanged:
  about 9,900 housing units.
  - **FM 105.1, WGFM:** RDS, and its PI decodes to its own call. First decoded at 23:53:56Z, when the night state began.
  - **TV RF21, WFUP:** its ATSC 1.0 pilot was counted in both second-window states. Its field syncs were not heard in one
    0.7 s look, which does not settle it.
  - RF8 WGTQ and RF16 WTOM-TV, on the first ledge's list, were not counted at the second window.
- **RF22, W22EL-D, is ATSC 1.0 on the air, although the FCC's facility record flags it ATSC 3.0** ("Nextgen TV: Y" in the record). A
  0.7 s look found field syncs throughout, and no census capture found a bootstrap. What the flag records (an authorization, a
  host arrangement or a plan) was not checked.

### What changes above [D]

- **Holdover from WCMW-FM is bounded far more tightly:** 0.4 µs sd, and a frame rate within 3 parts in 10¹² (1σ), over
  28.5 h, against the 0.04 ms over 2 h that the stamp path gave. A BBG clock here that learned the station's offset while it had GNSS could keep
  µs-class time from that one station while the offset holds. That is well short of gen-1's 20 ns RMS, and about six
  orders of magnitude better than the RDS clock time here.
- **The counts move with the placement and the antenna state, about as much as with the comb.** The comparison with
  Chicago and London stands in class: many FM stations with poor time codes, few TV stations, no ATSC 3.0, and one HD
  Radio station that holds its timing.
- **Still not shown:** the station's offset over days, and its timing seen from a second BBG clock.

## Records

- Census rows, the night's tclook output and the private contour check are in NOTES, not committed. The Addendum's HD
  marks on GNSS, and the rerun of the contour check with the two newly heard stations, are there too.
- Code: `tools/tclook.py` and `src/bbg/bbgad_census.py`, main 9e83279.
