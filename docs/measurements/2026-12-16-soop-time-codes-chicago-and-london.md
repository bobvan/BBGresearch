# SoOP time codes as UTC anchors in Chicago and London: coarse data-stream codes are good to 0.1 s at best and often seconds off; DAB's frame-stamped time is 0.9 s late and constant

**MEASURED** (each row's source and conditions are below; the Chicago rows were registered, the London rows are exploratory and
were not); the grouping into two kinds is **DERIVED**; every cause is **ASSUMED** unless stated otherwise. Survey, 2026-12-16,
on Bob's question: *"I think RDS time and the TV equivalent were effectively useless relative to NTS in Chicago, but DAB was
within milliseconds."*

## Short answer

Bob remembered most of it correctly. In Chicago, FM RDS clock time and ATSC 1.0 PSIP system time were off by seconds, sometimes
by many seconds, against about a millisecond for NTS. In London, DAB is different, but it is **not** within milliseconds: every
DAB ensemble that sends the time sends it **0.87 to 0.92 s late**. That lag is constant, though. Each ensemble kept its value to
better than 0.1 ms for a week, and the value was the same at both London sites.

**The split is less about the city than about how each standard defines the code's timing, in tolerance and in reference:**

- **Codes specified only to a coarse tolerance, against a position in the data stream.**
  - RDS clock time: the minute edge within ±0.1 s of the end of the clock-time group (NRSC-4-B).
  - PSIP system time: within ±1 s at the arrival of the last byte of its packet (A/65).
  - DVB-T's TDT and TOT: tolerance not checked here, because EN 300 468 and TR 101 211 were not read.

  None of these is an anchor at any level a BBG clock needs below a second. On the air they are good to 0.1 s at best, and
  often seconds off and moving. London's BBC RDS networks meet their ±0.1 s. No Chicago RDS station met its ±0.1 s, and one PSIP station of eleven stayed inside
  its ±1 s all day.
- **Codes defined exactly as the emission time of a feature of the frame.** DAB's time refers to the null symbol, and ATSC 3.0's
  to the bootstrap. The one measured example in each city was late by a constant amount: DAB in London, ATSC 3.0 in Chicago.
  One GNSS-equipped clock can learn that constant. With the offset learned earlier, or delivered over any link, a clock with no
  Internet can take UTC from DAB to 0.1 ms indoors. That is about ten times finer than NTS was in Chicago.

## The comparison

The "late" column is the arrival time minus the time the code states, so a positive value means the code is behind UTC.

| city, site | time code (field) | resolution of the field | how late it was | does it hold? | an anchor? | source |
|---|---|---|---|---|---|---|
| Chicago, FoB0 | FM RDS clock time (group 4A) | 1 minute, ±0.1 s by NRSC-4-B | 7 of 22 RDS stations send it; **none within ±0.1 s** on any date; 0.25 s to 15 s late; two are hours wrong | **no**: three drift at 17 to 35 ppm; the rest held for a day but moved by 0.2 to 5 s between dates | no | [RDS page](2026-11-06-fm-rds-clock-time-vs-utc.md) (two dates, a 26 h track, two sites) |
| Chicago, FoB0 | ATSC 1.0 PSIP system time | 1 s, ±1 s by A/65 | **1 of 11 inside ±1 s** all day; 0.27 to 19.75 s late over the day (11-26/27); one leap count wrong | **no**: drifts of +10.8 and −3.9 ppm, a 1.7 s reset | no | [PSIP page](2026-11-06-atsc-psip-stt-vs-utc.md) (two dates, 24 hourly passes) |
| Chicago, FoB0 | ATSC 3.0 emission time (L1-Detail) | 1 ns | **11.885 s** late, on every frame | yes over 4.4 minutes; longer not measured | **yes, after calibration** | [ATSC 3.0 page](2026-11-11-atsc3-rf12-time-field-decoded.md) (one station) |
| Chicago, FoB1 | NTS (authenticated NTP) | — | 95 % of errors within **1.23 ms** (wired) or 1.28 ms (Wi-Fi) of the median | yes | **yes** | [NTS page](2026-11-13-nts-anchor-wifi-vs-wired.md) (52 h and 27 h) |
| London, FiL0 and FiL1 | DAB date and time (FIG 0/10, long form) | 1 ms | 5 ensembles: **916.4, 916.4, 867.4, 867.4 and 866.4 ms** late | **yes**: every one of 1,291 captures over 7 days on its ensemble's value to within 0.05 ms | **yes, after calibration** | below |
| London, FiL1 | FM RDS clock time | 1 minute, ±0.1 s (NRSC-4-B wording; the European standard not checked) | BBC networks within ±0.1 s (101 of 107 groups); 5 others 0.4 to 2.6 s late (0 of 110) | the late ones scatter by 0.26 to 0.53 s sd | no; the BBC networks are good to about 0.1 s | below |
| London, FiL1 | DVB-T time tables (TDT, TOT) | 1 s; tolerance not checked | 0.7 to 1.6 s late (medians on three multiplexes); a fourth was mostly unreadable | not tested | no | below |

## London: DAB (FIG 0/10)

**What the standard says.** EN 300 401 V2.1.1 §14.3.3: *"The time information carried in the FIC shall be taken to be the time
of transmission of the start of the null symbol in the transmission frame carrying the time information."* So a correct ensemble
would show only the propagation delay, well under a millisecond. Every ensemble we measured is about 0.9 s late, so none meets
that definition. The standard also says *"Transmission systems shall always set the UTC flag = 1"*, which selects the long form
with milliseconds. Block 12B (EId CE15, recorded as BBC National) sends only the short form, which resolves the minute.

**Conditions.**
- **The measurand.** For each frame carrying a long-form FIG 0/10, the arrival of the start of its null symbol minus the time it
  states. Arrival is taken against the host's GNSS-disciplined PPS in one continuous capture: 5 s of the PPS on a quiet tune at
  55.008 MHz, then 20 s of the DAB block, then 5 s of the quiet tune again. The decoder is our own `dab_fic.py`, which checks
  every FIB's CRC.
- **FiL0** (LonSky, on the roof).
  - Receiver BBG1 (RTL-SDR Blog V3) at 2.048 MS/s. The DAB segment's gain was 20 until 00:40Z 12-10 (clipping since about
    12:00Z 12-09), and 7.7 from then on.
  - The PPS comes from the PHC's SDP0 through the watermark injector, and the PHC is disciplined from LonSky's own GNSS
    receiver.
  - 12-09 13:16Z to 12-16 14:26Z, one capture per block per hour.
- **FiL1** (TimeHat, in the hotel room).
  - Two receivers: the RSPduo from 12-08 10:46Z until its whip path failed at about 05:20Z 12-09, then the Airspy R2 at
    2.5 MS/s from 12-10 13:33Z.
  - The PPS comes from TimeHat's PHC under its GNSS servo, except during the remote-GNSS tests of 12-10 to 12-12.
  - Runs to 12-12 06:04Z.

**Result.**

| block | EId | late by (0.1 ms) | FiL0 captures on the value (±0.05 ms) | FiL1 captures on the value |
|---|---|---|---|---|
| 11A | C1CE (recorded as SDL National) | 916.4 ms | 258 of 258 | 145 of 150 |
| 11D | C181 | 916.4 ms | 260 of 260 | 145 of 150 |
| 11B | C199 | 867.4 ms | 259 of 259 | 143 of 148 |
| 12A | C186 | 867.4 ms | 257 of 257 | 141 of 145 |
| 12C | C185 | 866.4 ms | 257 of 257 | 141 of 147 |
| 12B | CE15 (recorded as BBC National) | short form only | — | — |

- **FiL0: all 1,291 captures sit on their ensemble's value**, over seven days. Within a capture, the frames agree to a few
  microseconds.
- **FiL1: the same five values, and 715 of 740 captures sit on them.** All 25 that do not have a cause on our side:
  - **20 captures** on 12-08 and 12-09 have fitted sample rates between 137 and 19,233 ppm off nominal. Samples were dropped,
    so the capture's timing is invalid.
  - **5 captures**, one per ensemble, were taken between 21:56Z and 22:36Z on 12-10. All five moved together, by about
    −0.1 ms. During those captures TimeHat's PHC was 51 to 73 µs late by its own GNSS (TM2 truth, measured by the lead),
    because its GNSS servo was stopped for a free-run test from 19:40Z to 22:40Z. The PHC crossed 50 µs at about 21:54Z, which
    is where the exclusions start. A late PPS makes the null arrive early against it, hence the negative sign.
  - **No other period of the remote-GNSS tests put the PHC more than 50 µs off.** The extremes were −28.5 µs and +17.4 µs.
    That agrees with no other capture leaving its value.
- **Three values from five ensembles.** Two ensembles share 916.4 ms, two share 867.4 ms, and one reads 866.4 ms. Which
  equipment or operator sets each value is not established.
- **A likely cause, not tested [A].** In a single-frequency network, every transmitter holds each frame for a fixed network delay
  so that they all emit together. A time stamped at the multiplexer and never advanced by that delay would arrive late by exactly
  that delay at every site, and it would hold as long as the network is unchanged.

## London: FM RDS clock time

**Conditions.**
- TimeHat at FiL1, 12-08 10:18Z to 12-11 07:29Z, with `rdsct.py` (the decoder used for the Chicago page).
- Arrival is timed by TimeHat's host clock (NTP), not by the PPS. We measured how good that is: on 12-08 the same host-clock
  route read DAB 11A between 12 ms early and 36 ms late against the PPS-timed value. So our side contributes up to about 40 ms
  here.
- 11 stations had RDS decoded, and 10 of them sent clock time. Two pairs of frequencies carry the same network: 88.8 and
  89.1 MHz, and 93.2 and 93.5 MHz.

**Result.**

| network (PI) | MHz | CT groups | within ±0.1 s | median late |
|---|---|---|---|---|
| C201 | 98.5 | 57 | 57 | +0.016 s |
| C204 | 93.2, 93.5 | 34, 1 | 31, 1 | +0.017, +0.053 s |
| C202 | 89.1, 88.8 | 13, 2 | 11, 1 | −0.011, −0.119 s |
| C478 | 97.3 | 27 | 0 | +2.62 s |
| C4B4 | 105.8 | 25 | 0 | +1.12 s |
| C5E3 | 100.0 | 52 | 0 | +1.10 s |
| C2A1 / C9A1 | 100.6 | 5 | 0 | +0.73 s |
| C479 | 95.8 | 1 | 0 | +0.39 s |

- **The three BBC national networks (PI C201, C202 and C204) meet the ±0.1 s specification** in 101 of 107 groups.
- **The five other networks are 0.4 to 2.6 s late** in all 110 of their groups. Within a station the error scatters by 0.26 to
  0.53 s sd.
- **No slow drift like Chicago's.** On the six stations tracked for more than a day, straight-line rates are within ±3 ppm.
  Chicago had three stations at 17 to 35 ppm. This rests on one track of 1.4 to 2.8 days.

## London: DVB-T time tables (TDT and TOT)

**Conditions.**
- TimeHat's RSPduo at FiL1, 12-08 10:15Z to 12-10 13:31Z.
- Transport streams were decoded by gr-dtv. Of 256 one-second captures, 39 carried a time table.
- A packet's arrival is the capture's start (host clock, NTP) plus the packet's position at the nominal TS rate. That treats the
  first decoded packet as arriving at the capture's start, ignoring the decoder's acquisition time. **These figures may therefore
  understate the lateness, by up to a few tenths of a second.**
- The fields carry whole seconds. So within each multiplex, arrival minus the stated time runs through a sawtooth up to a
  second deep, and the median is the honest summary.

**Result.**

| multiplex | TDT median late (10–90 %) | TOT median late (10–90 %) |
|---|---|---|
| ch22 | +0.71 s (+0.31 to +0.84) | +0.70 s (+0.33 to +0.84) |
| ch23 | +0.99 s (+0.88 to +1.11) | +0.77 s (+0.66 to +0.88) |
| ch26 | +1.41 s (+1.15 to +1.90) | +1.59 s (+1.22 to +2.12) |
| ch28 | 12 of 12 tables wild (decoded more than 60 s off) | 11 of 14 wild |

## What it means for a BBG clock

- **A code specified only to a coarse tolerance is not an anchor.** At best it supplies the date and the time of day. In Chicago that held for RDS
  and PSIP, and in London for DVB-T and most of RDS. Nothing in either city resolves the next link of the ambiguity resolution
  chain from these codes.
- **A frame-stamped code is an anchor once its offset is calibrated, and it must be watched.**
  - The offset is a property of the network. In London it was the same at two sites.
  - One clock that has GNSS can learn the offset and publish it beside its other corrections. A clock indoors can then take UTC
    from DAB to 0.1 ms, needing no Internet beyond receiving that offset once and keeping it current. It can receive the offset
    over any link, or it can have learned it earlier. That is also fine enough to resolve DAB's own 96 ms frame, so the code, the frame and
    the frame timing come from one signal.
  - **Uncalibrated, the same code is 0.9 s wrong**, which is worse than London's best RDS stations.
  - **Seven days of a constant is not a promise.** If an operator reconfigures the network, the offset can move without notice,
    so a GNSS-equipped clock has to keep measuring it.
- **NTS stays the default anchor for a clock with an Internet link.** Its 1.2 ms was measured in Chicago and reflects the
  Internet path. NTS was not measured in London.

## Bounds

- **London:** two sites and one week, in December. The DAB result rests on 2,031 PPS-timed captures. RDS and DVB-T rest on
  3 days at one site with a host-clock time base, and the DVB-T figures are biased early, as stated above.
- **ATSC 3.0:** one station, measured for 4.4 minutes on one date.
- **Different technologies in each city:** Chicago has no DAB and London has no ATSC. So **the comparison is between kinds of
  code, not between cities**, and there is one frame-stamped example in each city. That is thin for any generalisation. What
  the page claims is the two kinds of definition in the standards, and that both measured frame-stamped examples behaved as
  constants that can be calibrated.
- **No independent decoder** has been run on DAB or DVB-T. One has been run on RDS, in Chicago.
- **Every cause on this page is untested.** That includes the single-frequency-network delay above.

## Records

- **Script and output:** `NOTES/london-202612/soop/timecodes_summary.py` and `timecodes_summary_20261216.txt` (private:
  the output prints the DAB values to 10 µs). The script reads the per-capture results:
  - FiL0 DAB in `/exp/survey/london_fil0_red/seq*_dabpps.json`;
  - FiL1 DAB, RDS and DVB-T in `/exp/survey/london_fil1_final/survey-red/` (`seq*_dabpps.json`, `rds_fm*.json`,
    `dvb*_time.json`).
- **Archive copy:** the FiL1 results of 12-11 and 12-12 and the decoder scripts as run are also in
  gt `~/bbg-archive/london-remote-gnss-202612/survey/` (SHA256SUMS).
- **Site log:** `NOTES/london-202612/site/LOG.md`.
- **Standard:** ETSI EN 300 401 V2.1.1 (2017-01), §8.1.3.1 and §14.3.3 (doclib `en-300401v020101p`).
- **Older reference page:** `docs/reference/broadcast-time-codes-as-anchors.md` (2026-09-29) predates every measurement here. It
  now carries a dated note pointing to this page.
