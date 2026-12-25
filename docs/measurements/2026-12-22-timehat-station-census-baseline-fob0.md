# TimeHat's station census at FoB0, the baseline before the road: 4 FM stations with RDS, 2 HD Radio, 23 ATSC 1.0 and 2 ATSC 3.0 on a 46 cm whip; and ch22's pilot is back near −1.19 ppm

**Survey, 2026-12-22.** Confidence marks: [M] measured, [D] derived, [A] assumed.

⚠ **Amended 2026-12-25 (Survey): every round here is recorded with the watermark injected, so this page's FM and HD Radio
counts are a LOWER bound for this receiver and antenna.** An A/B at a later site, on the same receiver and the same whip, found that the
32 kHz comb costs weak FM stations most of their RDS groups and stops HD Radio decoding (⚠ narrowed below, 2026-12-25 later:
not in every comb-on round), while strong stations are untouched.
See *Addendum 2026-12-25 (2)*. The TV counts are not known to be affected.

## The question

TimeHat was rebuilt on 2026-12-22 as a mobile configuration, and its job on the road is surveys. Bob's questions for it, with
stability secondary: at a site, **how many FM stations carry RDS, how many carry HD Radio, how many ATSC 1.0 stations and how
many ATSC 3.0 stations can it receive?** This page is the answer at FoB0 on the new configuration, the baseline the road
surveys will be compared with. There is no bbgnd on the road, so nothing here depends on one.

## Conditions

- **Host:** TimeHat in daemon mode; bbgld schedules the captures and `bbgad@census` (`src/bbg/bbgad_census.py`) reads them
  from the RAM spool and sends nothing back to bbgld.
- **Receiver:** Airspy Mini **2E794CD7** (stock firmware), 6 MS/s, fixed gains per tune (below), no AGC.
- **Feed:** a 46 cm whip on a window ledge at FoB0 (indoors), through a resistive splitter shared with a second Airspy Mini
  (2E9C7DD7, the cold-start series), with the watermark injected. The two receivers interact through the splitter: see
  *The splitter*, below.
- **Items**, each every 30 min on the UTC grid:

  | item | offset | tunes | per tune | gain (LNA, mixer, VGA) |
  |---|---|---|---|---|
  | census-fm | +1560 s | 90, 94, 98, 102, 106 MHz | 5 s | 14, 12, 8 (90 MHz: 11, 8, 5 from 05:56Z) |
  | census-tv-vhf | +300 s | ch2–13, each 0.4 MHz below the channel centre | 1 s | 14, 12, 8 |
  | census-tv-uhf-a | +600 s | ch14–25, as VHF | 1 s | 14, 12, 8 |
  | census-tv-uhf-b | +900 s | ch26–36, as VHF | 1 s | 14, 12, 8 |

  The TV tunes sit 0.4 MHz below the channel centre so the 8VSB pilot (309.440559 kHz above the lower edge) falls inside the
  Mini's passband.
- **Times:** 2026-12-22 05:17–13:40Z, 18 rounds, 74 captures. Two items were not dispatched (census-fm at 10:26Z,
  census-tv-uhf-b at 13:45Z) because bbgld was in HOLDOVER, where survey leases did not run; from 14:09:56Z they run in every
  mode (the lead's change notice), which is the road configuration [M].
- **Code:** the arm ran census1 until 05:30:36Z and census2 after; this page's figures are census4's `--summary` (31ca71d),
  which re-judges every record from its stored fields with the rules below.

## How a station is counted

- **FM with RDS:** at least two checkword-clean RDS groups carrying one PI, decoded from the first 4 s of the tune on any
  channel at least 6 dB over the band's median bin. **Counted by PI**: a PI decoded on several frequencies is one station at
  its strongest. RDS decoder `bbgad_rds`.
- **HD Radio:** decoded by nrsc5 (sync and at least one good PDU), on channels whose HD sidebands screen at least 1 dB up.
- **ATSC 1.0:** the 8VSB pilot, judged against the **receiver's own frequency offset**:
  - The offset comes from that capture's strong pilots (at least 25 dB, not comb lines, at least two agreeing within
    0.5 ppm), or from earlier captures on the receiver.
  - Each channel's pilot is then searched within ±1.2 kHz of its predicted frequency. It counts if it stands at least 12 dB
    over its ±60 kHz median there, in **22.9 Hz bins** (Welch, Hann, 2^18 points, about 1 s), and is not a comb line.
  - A line off that trend counts only on a channel whose occupancy is at least 6 dB over the band's quietest channel in the
    same capture (a precise carrier offset; the lead's review), and is flagged.
- **Comb line test:** the median, over the comb's grid through the line, of the local peak over the local median, at 32 kHz
  and at 64 kHz spacing, the larger of the two. The second is needed because at low harmonic numbers the comb's even
  harmonics are weak and its line spacing is 64 kHz.
- **ATSC 3.0:** at least one bootstrap at 100 × the median correlation (`atsc3_boot.find_bootstraps`).

## Results [M]

| question | stations | which, and in how many of the captures that tuned them |
|---|---|---|
| **FM with RDS** | **4** | WDCB 90.9 MHz 17/17, WMBI 90.1 14/17, 94.3 7/17 (its PI and its HD station name both read WAWE), WONC 89.1 1/17 |
| **HD Radio, decoded** | **2** | 90.1 17/17, 94.3 7/17; 10–15 more channels per round screened as HD and did not decode |
| **ATSC 1.0** | **23** | 15 in every capture: ch18–27 and ch33–35, plus ch7 17/18, ch28 17/18, ch31 16/17, ch32 16/17; near the 12 dB line: ch17 17/21, ch29 15/17, ch4 11/18, ch10 11/18, ch36 11/17, ch30 6/17 |
| **ATSC 3.0** | **2** | ch6 18/18, RF12 16/18 |

- **Per round:** RDS 1–3 PIs, HD 1–2, ATSC 1.0 17–22, ATSC 3.0 2 (1 in the last two rounds, when TimeHat lost RF12 at
  about 13:33Z while MadHat kept it; the lead).
- **FM is this configuration's weak band.** Every RDS station is between 89 and 94.3 MHz. On the 98, 102 and 106 MHz tunes,
  the best channels stood 8–14 dB over the band median and no RDS decoded on any of them, in 17 rounds. On this whip the band
  most likely sets the FM count, not the decoder [A: not tested with a second antenna on this receiver]. ⚠ *2026-12-25:* the comb is a
  second candidate, measured since at another site (Addendum (2)). This page's data cannot separate the two.
- **Receiver offset:** +4.20 to +4.29 ppm all night (Mini 2E794CD7, as estimated from the pilots). It moved by less than
  one 22.9 Hz bin at UHF.

## What the first round counted wrong, and why the rules above exist

The first round (05:17–05:20Z) ran census1, which judged a pilot only as the strongest line within ±20 kHz of nominal. It
counted **7 ATSC 1.0 on VHF**. Six of those lines (ch2–5, 9, 13) sat 5–15 kHz off the frequency where the genuine pilots
sat, at the receiver's offset, on channels with no occupancy over the floor. They were the watermark comb. The 32 kHz comb
test missed them, because at low harmonic numbers the comb's evens are weak and its spacing is 64 kHz: the 32 kHz figure read
13–19 dB against lines of 30–38 dB. census1 also counted WDCB's PI at 88.1, 90.9 and 91.7 MHz. That was one station imaged
by a 90 MHz tune at −10 dBFS rms (peak 0.55) at LNA 14, mixer 12, VGA 8; at 11, 8, 5 the copies stopped [M]. The census1
records are kept and re-judged by the summary.

One more gap was found in the night's data and fixed in census4. bbgld's series cycle restarts the arm every 90 minutes, which
emptied its memory of the receiver's offset. VHF has only one strong non-comb pilot (ch7), so 6 of the 18 VHF captures were
judged with no offset. They missed ch4, a weak pilot (25.8 dB, within 6 Hz of its prediction) under a comb line 14.8 kHz
away. That is why ch4 reads 11/18 and not 18/18. census4 re-seeds the offset from the arm's own records at start.

## The splitter: absolute levels move, the counts do not

Caleb measured that when this receiver streams, the cold-start receiver's floor, stations and comb all shift together: by
about −2 dB at 105.5 MHz and +1.4 dB at 30 MHz. The stations' level over the floor holds to 0.1 dB
(`2026-12-22-timehat-two-minis-on-one-splitter.md`) [M]. Every TV item here ran inside a cold-start stream and every FM
item outside one. Every count on this page is a ratio within one capture (a pilot over its local median, a channel over the
band's quietest, an FM channel over the band median). So if the effect is reciprocal [A], it reaches the counts only at a few
tenths of a dB, enough to move only the channels already flickering at the 12 dB line. **Do not compare this receiver's
absolute dBFS levels with another host's**; they carry the other Mini's state.

## The pilots' frequencies: ch22 has stepped back

Each strong pilot's frequency was measured against the GNSS-tracked stations in the same capture, so the Mini's own offset
cancels:

- in UHF-a, against the mean of ch19 and ch24;
- in UHF-b, against ch33.

Those references were then placed against GNSS with bbgnd's field-sync rates at 14:09Z: ch19 −94.48, ch24 −79.97, ch33
−22.73 ppb. This takes pilot and field rates as equal for those three stations, as measured earlier (≤ 2 ppb; GLOSSARY,
*SigClock*) [A].

The **X310 column** is the GNSS-referenced X310 of 10-29 (`2026-10-29-x310-gnss-referenced-atsc-pilot-offsets.md`), 54 days
earlier, as a cross-check.

| ch | item | n | vs reference, ppb [M] | sd | vs GNSS, ppb [D] | X310 10-29, ppb [M] | difference |
|---|---|---|---|---|---|---|---|
| ch18 | a | 20 | +109 | 16 | +21 | +23.7 | −2 |
| ch19 | a (ref) | 20 | −10 | 11 | −98 | −93.4 | −4 |
| ch20 | a | 20 | +142 | 17 | +55 | +58.7 | −4 |
| ch21 | a | 20 | +25 | 11 | −62 | −39.6 | −23 |
| **ch22** | a | 20 | **−1107** | 16 | **−1194** | −1161.4 (−304.9 on 11-04) | −32 |
| ch23 | a | 20 | +80 | 16 | −7 | +6.3 | −13 |
| ch24 | a (ref) | 20 | +10 | 11 | −77 | −78.4 | +1 |
| ch25 | a | 20 | −378 | 13 | −466 | −443.0 | −23 |
| ch26 | b | 16 | −7 | 0 | −30 | +13.4 | −43 |
| ch27 | b | 16 | +72 | 0 | +49 | +49.2 | 0 |
| ch28 | b | 15 | +231 | 0 | +209 | +119.7 | +89 |
| ch31 | b | 13 | −190 | 17 | −213 | −192.1 | −21 |
| ch32 | b | 14 | +44 | 16 | +22 | −2.5 | +24 |
| ch33 | b (ref) | 16 | 0 | 0 | −23 | −21.6 | −1 |
| ch34 | b | 16 | +34 | 13 | +11 | +3.5 | +8 |
| ch35 | b | 16 | −86 | 0 | −109 | −103.1 | −6 |

Columns: "vs reference" is the median over the captures; "sd" is in ppb; "difference" is vs GNSS minus the X310's value.

- **The method reproduces the X310.** For the 12 stations that are neither a reference nor ch22, the median difference is
  −5 ppb and the rms is 19 ppb without ch28 (32 with it).
  - That is about half a bin: 22.9 Hz is 40–46 ppb at these frequencies.
  - It is also within what 54 days of the slow pilot drift on record would give: ch30, for example, drifts about 2 ppb/day on
    the X310 page.
  - ch28's +89 ppb is the outlier. Its widest line is a comb line 4.9 kHz away, and its pilot stood only 18–24 dB in the
    predicted window.
- **ch22 is at −1194 ppb against GNSS [D], back near its September–October value, not the −304.9 ppb of 11-04.**
  - The −1107 ± 16 ppb behind it is measured [M]: one receiver, 20 captures. ch19 and ch24 agree with each other to
    −21 ± 22 ppb (bbgnd: 14.5).
  - It is the strongest line within ±20 kHz of nominal (42.6 dB), so there is no doubt which line it is.
  - The X310 tracked ch22 at −1134 (09-01), −1149 (09-26) and −1161 (10-29/31) ppb. Then it stepped +857.5 ppb by 11-04, with
    its PN511 field rate stepping with it. **So it has stepped back by about −890 ppb [D]** at a time unknown between
    2026-11-04 and 2026-12-22.
  - No GNSS-referenced producer observes ch22 today: pn511 covers ch19/24/33, and the X310 is off. So this rests on one
    receiver's differential against two GNSS-tracked stations.
  - For anyone using ch22: the 11-04 lesson stands, and now runs in both directions. A SigClock can step by ~1 ppm without
    warning, and back.

## An unidentified line on ch30, not counted

ch30 carries a 34 dB line 19.1 kHz below the nominal pilot (566.290 MHz) [M]:

- its comb test reads 0.6 dB;
- the channel shows no occupancy;
- its frequency stayed constant to one bin all night.

It is not counted. Caleb's arithmetic rules out a direct LO or clock harmonic of the other Mini [D].

It stepped one bin at the same time as the genuine pilots (05:17 to 05:45Z), when the receiver's offset moved. That weakly
favors an off-air or external source over a spur on this receiver's own clock [M, one event]. It cannot exclude a product
involving the other Mini, since both Minis drift together.

⚠ **Amended 2026-12-25: the line travels with TimeHat; it is not off-air.** At a later site, where none of the FM stations
heard at FoB0 is heard, the same receiver showed the same line at the same apparent offset to one 22.9 Hz bin (−19,132.9 Hz from
the nominal pilot, 44 dB), and an 8VSB demodulation there found no field syncs under it [M]. Since it also moved with the
genuine pilots here, it is not a spur on this receiver's own clock either [M, one event]. That leaves something TimeHat carries
with a fixed frequency of its own: the other Mini, the host or the injector [D]. It is still not counted.

Two checks would settle it:
- a TV item scheduled outside a cold-start stream;
- a UHF capture at MadHat looking for 566.290 MHz.

## Addendum 2026-12-25: the whole stay at FoB0, 31 hours [M]

The census kept running at FoB0 on the same configuration until 2026-12-23 12:28Z: 64 rounds (253 captures, 60 rounds
complete), not 18. The same code (`--summary`, main f2acd81) over all of them:

| question | stations | change from the first night |
|---|---|---|
| **FM with RDS** | **7** | WDCB 90.9 62/62, WMBI 90.1 54/62, 94.3 (WAWE) 26/62, WONC 89.1 18/62; and three new, each in 2–3 of 62: WXRT 93.1 (its station name decoded), WLEY 107.9, and 107.5 MHz, whose PI 14BC the call-sign rule reads as KBUQ with no station name decoded (a PI-derived call is only as good as the station's PI) |
| **HD Radio, decoded** | **2** | 90.1 62/62, 94.3 18/62 |
| **ATSC 1.0** | **23** | the same 23 channels; 15 in at least 62 of 63–65 captures |
| **ATSC 3.0** | **2, then 1** | ch6 62/62. **RF12 16/62: this receiver did not see it after about 13:33Z on 12-22**, while MadHat kept it (the lead). The first night's "2" is the first night's |

- **Per complete round:** RDS 1–4, HD 1–2, ATSC 1.0 17–23, ATSC 3.0 1–2 (2 in 15 of 60).
- **The three new RDS stations came in only at times:** 93.1 at 16:56 and 21:26Z on 12-22, 107.5 and 107.9 between 07:26 and
  08:56Z on 12-23, at 10–16 dB over the band median. So **a single round at a site undercounts its marginal FM stations**,
  and a road survey should run several rounds where it can.
- **The summary's HD list now keys on frequency** (this addendum's commit), as its count always did. Before it listed 94.3
  twice, once with its station name and once without.

## Addendum 2026-12-25 (2): the comb was on throughout, and it costs weak FM and HD Radio [M]

Every round on this page is recorded with the watermark injected (*Conditions*, and each record's antenna field). On 2026-12-25 TimeHat ran an A/B at a later site, a
weak-signal area. It used the same Airspy Mini 2E794CD7, the same census-fm item and the same 46 cm whip on a window ledge,
with TimeHat's tap-based watermark generator (Bob, 2026-12-25). The comb pin (SDP3) alternated between the 32 kHz comb and the
pin driven at 1 Hz, in 90-minute blocks. It was never released, and the PPS on SDP0 was unchanged.
The operating point: census-fm gain 14, 12, 8 (LNA, mixer, VGA) on the tunes carrying the weak stations, and comb lines
about 5 to 9 dB over their local floor at the 102 and 106 MHz tunes (5.1 and 4.7 dB at 01:56Z, 8.8 and 8.3 dB after the
04:38Z re-arm; the HD arm's `locate_comb` contrast) [M].

- **Weak FM stations lost most of their RDS groups whenever the comb was on, and recovered within one round when it went
  off.** Three switches each moved them the predicted way. One station read 44 and 44 groups of about 45 in 4 s before the
  comb was injected; 26, 27 and 18 with it; 44, 44, 45 and 45 with the pin at 1 Hz; and 3 in the round taken seconds after
  the comb's return (bbgld's restart at each switch runs due items at once), so the reversal was immediate. Strong stations stayed at about 45 throughout.
- **HD Radio decoded fully (PIDS 50 of 50) in every comb-free round, and in no comb-on round** beyond a partial 12 of 50 PIDS
  with no frame timing.
- **The HD arm's comb notch (`bbgad_hdradio.notch_comb`) is only a partial rescue.** Applied by the arm's rule, it gave that
  partial decode; forced, 0 of 16. With the comb off, a forced notch leaves HD at 50 of 50, so the notch itself does no harm.
  That the comb costs something a line notch does not remove (its sidebands or pedestal, across the channel) is a guess [A].

⚠ **Corrected 2026-12-25, later (Survey): the two HD bullets above hold for the first comb-on rounds only.** In the next comb-on
block, with the HD arm's notch applied by its own rule at the 102 MHz tune, HD decoded 0 of 0 PIDS at 04:56Z, then **46 of 51
with two frames and a label reading at 05:26Z**, then 23 of 32 with one frame at 05:56Z [M]. The 106 MHz tune, where the same
station sits near the band edge, read 0 to 3 in every mode. Those rounds had no un-notched pass, so whether the notch rescued HD
or the comb's cost varies from round to round is not yet separated. From the next comb-on block, each capture is decoded
un-notched, by the arm's rule and forced. **The notch is not harmless either:** forced with the comb off, it gave 38 and 49 of
50 at 06:08Z (50 of 50 at 04:26Z). A notch on the PM sideband families as well (±12 and ±24 kHz in every 32 kHz) removes about
31 % of the channel and stopped HD by itself (2 and 5 of 50 with the comb off), so it is no test of whether the sidebands are
what is left. The mechanism is under study separately (Caleb).

**Consequence for this page:** FoB0's RDS count (4 on the first night, 7 over 31 hours) and HD count (2) are lower bounds for
this receiver and whip. How much lower is not known: the cost depends on the comb's power against each station's, which the A/B
measured only at the weak-signal site, so its losses do not transfer to FoB0 as numbers [D]. The A/B does suggest a cause for
*FM is this configuration's weak band* above, where no RDS decoded on the 98, 102 and 106 MHz tunes in 17 rounds [A]. A comb-free census at FoB0 is needed for the comparison the road surveys were meant to make.

## What this does not say

- **Not a coverage map.** One indoor whip at one site: a better FM antenna, or outdoors, would raise the FM count [A].
- **ATSC 1.0 decodability is not tested.** "Decodable level" in the records means occupancy at least 15 dB over the band's
  quietest channel; three channels (ch19, 22, 23) met it in the first round. Nothing here demodulates 8VSB.
- **Timing quality is not measured.** Stability was secondary to Bob's question. The pilot frequencies above are a
  frequency result, not a timing one.

Raw records and the night's summary: the survey notes (census, 2026-12-22).
