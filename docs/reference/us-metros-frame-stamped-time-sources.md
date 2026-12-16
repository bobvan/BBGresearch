# US metros: where a GPS-locked, frame-stamped time source exists (single-frequency TV, ATSC 3.0, HD Radio)

*Survey, 2026-12-16. Written to answer two questions from Bob: "Look at other US major metro licenses for single-frequency
and ATSC 3.0. Are there metros more like Europe?" and, for four metros he asked about (Los Angeles, Washington DC,
St. Louis, New York), "Are any of them ahead of Chicago in this regard?" Reviewed by the lead and Caleb.*

*Marks: **[R]** read by us from a primary public record (the FCC's licensing database, a rule, a standard); **[M]** measured
by this project; **[S]** a secondary source (trade press, RabbitEars); **[D]** derived; **[A]** assumed.*

## Short answer

- **"Like Europe" means two things that London's DAB has and Chicago's TV mostly lacks.** The first is transmitters locked to GPS,
  which a single-frequency network forces. The second is a time code defined as the emission time of a frame feature, not
  carried as data (comparison: [`2026-12-16-soop-time-codes-chicago-and-london.md`](../measurements/2026-12-16-soop-time-codes-chicago-and-london.md)).
  In US television the first is a **DTS license** (distributed transmission system, the FCC's term for a single-frequency
  network). The second is the **ATSC 3.0** time field.
- **38 US TV stations hold an active DTS license**: several transmitters on one channel, required to be "synchronized" [R].
  **Three of them are also ATSC 3.0 hosts: WNUV (Baltimore), KASW (Phoenix) and KVCW (Las Vegas)** [R].
- **Of the metros examined here, Washington–Baltimore is the most like Europe** [D]. It has the SFN-plus-ATSC 3.0
  station WNUV, two Broadcast Positioning System (BPS) stations (WNUV and WHUT), and two ATSC 3.0 time fields seen set
  on the air (WHUT, WIAV-CD) [R][S]. Phoenix (KASW) and Las Vegas (KVCW) also pair a DTS license with an ATSC 3.0 host.
  Washington's edge over them rests on BPS and on those two [S] time fields.
- **Chicago is closer than our record said.** WTVK (RF 10) holds a DTS license for 2 transmitters, granted 2023-09-25,
  and a permit for 4 [R]. RF 10's pilot measured within 0.2 ppb of GPS on 2026-08-31 [M], which our ledger had left
  unexplained. The license **may** explain it; it does not prove both transmitters are on the air.
- **Of the four metros Bob asked about, only Washington is clearly ahead.** New York's and Los Angeles's DTS licenses
  are at the edges of their markets, and St. Louis has none. All three have had ATSC 3.0 since 2021–2023, as Chicago
  has since 2024. None has BPS, and whether their time fields are set is unknown.
- **HD Radio may be the US's frame-stamped time source on FM.** By the NRSC-5 design, every frame edge is a GPS-time mark,
  and each station signals whether it is locked [R]. Nothing is measured yet: §5 describes what a test needs.

## 1 · Why these three systems

A **code** says which second it is; a **mark** says exactly when (GLOSSARY, *SoOP time code*). London's DAB gives both at
once. Every multiplex is in an SFN, so every transmitter is GPS-locked. FIG 0/10 is defined as the time of a frame feature,
so the code is late by a constant: 0.87–0.92 s, unchanged to 0.05 ms for a week [M]. Chicago's PSIP and RDS codes are
data with a ±1 s or ±0.1 s tolerance, and they were off by seconds [M].

| system | GPS-locked transmitters? | frame-stamped time? | US record of it |
|---|---|---|---|
| ATSC 1.0 DTS | required in practice: an SFN cannot work otherwise [A]; the rule says "synchronized" [R] | no (PSIP is data) | FCC DTS licenses, §2 |
| ATSC 3.0 | only if the station chooses, or runs an SFN [A] | yes, if the L1 time field is sent (`L1B_time_info_flag`) | FCC ATSC 3.0 host records, §3 |
| HD Radio (NRSC-5) | per station, and **signaled** by a "Time locked to GPS" bit [R] | yes: the frame number is GPS time by definition [R] | none here; §5 |

## 2 · Single-frequency TV: the FCC's DTS licenses [R]

**Rule.** 47 CFR 73.626(a): *"A TV station may be authorized to operate multiple synchronized transmitters on its assigned
channel … Such operation is called a distributed transmission system (DTS)."* The rule text says nothing about GPS (eCFR,
read 2026-12-16). ATSC's synchronization standards (A/110:2011, "ATSC Standard for Transmitter Synchronization", for
ATSC 1.0; A/324 for 3.0) were not read: ATSC's site refused the automated download of A/110 (HTTP 403, 2026-12-16).
That synchronization means GPS in practice is therefore [A].

**Method.** The source is the FCC's public licensing (LMS) database dump, `Current_LMS_Dump.zip`, downloaded 2026-12-16
21:39Z. Its newest file is dated 2026-12-16, and its sha256 begins `0d4e874c9eb7342db390`.
- **What counts.** A station counts if it has an active, granted license version with a DTS service code (DTS, CADTS,
  LDTS or TDTS) whose application lists **at least three location records: the reference point plus two or more
  transmitters**.
- **Transmitters.** The count is location records minus one. The DTS reference point has its own record in all nine
  stations checked. That holds even where the reference coincides with a transmitter site (WNUV, WVPY), because the
  reference keeps its own record there too.
- **Market.** Taken from LMS's own market fields.
- **Scripts and outputs** are in `NOTES/us-metros-202612/`.

**Result: 38 US stations (plus one Mexican record).** Most are in rural or mountain markets, where an SFN fills terrain
gaps. The metros of interest:

| market | DTS stations (RF, transmitters licensed) | ATSC 3.0 host? |
|---|---|---|
| New York | WEDW and WZME (RF 21, a channel-sharing pair in Stamford and Bridgeport, CT, on the same 2 sites) | no |
| Los Angeles | KVMD (RF 23, Twentynine Palms, in the desert about 200 km east of Los Angeles; 2) | no |
| **Chicago** | **WTVK (RF 10, Oswego; 2 licensed, 4 in a permit granted 2026-03-18)** | no |
| Washington DC | WVPY (RF 15, New Market, VA, about 150 km west of Washington; 3) | no |
| Baltimore | **WNUV (RF 25; 2)** | **yes, with 12 guest stations** |
| St. Louis | none | — |
| Phoenix | **KASW (RF 27; 2)** | **yes** |
| Las Vegas | **KVCW (RF 29; 2)**; KMCC (RF 32, Laughlin; 2) | KVCW yes |
| San Antonio | KCWX (RF 8; 6) | no (its 3.0 service is hosted elsewhere) |

All 38: AL WHOT-TV; AZ KASW; CA KQSL, KVMD; CT WEDW, WZME; FL WFBD; HI KKAI, KPXO-TV, KUPU; ID KAID (4), KIPT, KISU-TV;
IL WTVK; KY WAGV; MD WNUV; MT KBZK, KUSM-TV; NC WUNF-TV, WUNW (6), WWJS; NJ WSJT-LD; NM KKAB (3), KRWG-TV; NV KMCC, KVCW;
PA WPSU-TV; PR WCLO-TV, WIPR-TV (3), WORA-TV, WQTO, WSTE-DT (5); SC WGGS-TV (3); TX KCWX (6); VA WJKB, WVPT (3), WVPY (3);
VT WVER (4). Two transmitters unless a count is shown.

**WTVK may explain our ch10 measurement.** Two X310 runs on 2026-08-31, both against GPS [M]:
- **The survey capture:** ch9 −0.086 ppb and ch10 −0.047 ppb, against +634 ppb for ch7 in the same capture
  ([`2026-08-31-chicago-tv-survey-stability-geometry.md`](../measurements/2026-08-31-chicago-tv-survey-stability-geometry.md)).
- **The 300 s run** (recomputed 2026-11-05): ch9 −0.011 and ch10 +0.190 ppb; ch7 was outside that capture
  ([`2026-08-31-ch9-ch10-gps-referenced.md`](../measurements/2026-08-31-ch9-ch10-gps-referenced.md)).

So both pilots are **within 0.2 ppb of GPS**. That fits a GPS lock, but over spans of a few minutes it would also fit a
rubidium.
- **The ledger's record.** It called both "low-power stations" and left the lock unexplained.
- **The license** [R]. LMS lists WTVK as a **full-service** station (service code DTV). Its two-transmitter DTS license
  (a license to cover) was granted **2023-09-25, before the measurement**, so it was in force on 2026-08-31.
- **Other DTS records.**
  - A special temporary authority of 2026-04-21 lists 3 location records. It is no longer active, and its purpose was
    not read; it does not change which license was in force.
  - A permit for 4 transmitters was granted 2026-03-18.
- **What the rule implies.** DTS transmitters must be synchronized, which makes the license a likely reason for the lock
  [D]. It is not proof that both transmitters are on the air.
- **ch9 (KPDS-LD)** has no DTS record, so its lock remains a choice of the operator's.
- **A PN511 test for a second transmitter.** A second path in ch10's PN511 correlation would show one, but only if its
  delay difference at the receiving site exceeds about one chip (93 ns) and it is not far weaker. A missing second
  peak would not show the transmitter is off.
  - Privacy: publish only the second path's presence. Its delay is a difference of arrival between two transmitters,
    a withheld class finer than 0.1 ms.

**Not in LMS.** Sinclair's SFN trials in Washington and Baltimore (from 2015, a six-node test planned on channel 30 for
2021 [S]) ran under special or experimental authority. Experimental licenses are not in this database, and WIAV-CD
(the Class A station on channel 30) has no DTS record.

## 3 · ATSC 3.0 hosts per metro [R], and whether their time field is set [M][S]

An ATSC 3.0 **host** is the transmitter that actually emits 3.0 (an `H3` record in LMS's `atsc3_facility` table).
Stations whose 3.0 service rides on a host are guests. Start dates are the 3.0 commencement dates on file.

"Set" below means the field is sent, at its stated **resolution**. It says nothing about **accuracy**: WBBM's field
has nanosecond resolution and is 11.885 s late.

| market | 3.0 hosts (RF, guests on it, start) | time field seen? |
|---|---|---|
| Chicago | WBBM-TV (RF 12, 5, 2024-02-05); WRME-LD (RF 6) | **WBBM: set, nanosecond resolution, 11.885 s late, constant [M]** |
| New York | WLIW (RF 32, 4, 2023-10-16); WPIX (RF 11, 2, 2023-12-13); WMBQ-CD; WNYZ-LD (RF 6) | WNYZ-LD: "Not included" (2025-11-07) [S]; hosts unknown |
| Los Angeles | KCOP-TV (RF 13, 5, 2022); KTTV (RF 11, 3, 2021-12-07); KFLA-LD (RF 8); KZNO-LD (RF 6) | unknown |
| Washington DC | WHUT-TV (RF 33, 4, 2021); WIAV-CD (RF 30, 2021-03-25); WDCN-LD (RF 6) | **WHUT: set, nanosecond resolution (2026-11-24) [S]; WIAV: set (2026-01-16) [S]; accuracy unknown** |
| St. Louis | KPLR-TV (RF 26, 4, 2021-09-23) | unknown |
| Baltimore | WNUV (RF 25, 12, 2021) | unknown |
| Denver | KWGN-TV (RF 34, 3, 2020-12-21); three LD hosts | unknown |

- **[S] RabbitEars "RENDER" reports**: decoded signalling captured by a third party.
  - WIAV's report of 2026-01-16 shows `L1B_time_info_flag: ns precision` with all four `L1D_time_*` fields.
  - The WHUT-hosted signal's report of 2026-11-24 shows `ns precision`, plus a BPS timing table listing TxID 201 for
    facility 65670. LMS lists that facility as WETA-TV.
  - Its 2026-11-17 captures in all seven markets carry no L1 signalling, which is why most rows say unknown.
  - Only part of each report was read.
- **A lead for the ledger.** LMS records WRME-LD as an ATSC 3.0 host on **RF 6** (82–88 MHz) in the Chicago market. The
  ledger lists "Low VHF ch2–6: empty"; whether WRME-LD reaches FoB0 or FoB1 has not been checked.

## 4 · BPS [S]

- **On the air:** WHUT (Washington), WNUV (Baltimore) and KWGN (Denver), and Toronto. WIAV-CD is used to test relay hops.
- **Around Washington:** NAB holds a Department of Transportation contract for BPS service. A 45-day trial at a Dominion
  Energy substation was reported to the FCC in December 2026.
- **Planned:** New York.
- **Organization:** NAB spun off Merkhet Solutions in June 2026 to sell the service.
- **Nationwide:** needs a hard ATSC 1.0 shutoff date (NAB's own statement).

Nothing found places BPS in Chicago, Los Angeles or St. Louis.

## 5 · HD Radio: the US's frame-stamped time source on FM, untested [R]

From the NRSC-5 reference design descriptions, Layer 1 FM (SY_IDD_1011s rev. G, 2011) and SIS Transport (SY_IDD_1020s
rev. J, 2016), both in doclib:
- **The frame number is GPS time** (1011s §6.3): *"the start of ALFN 0 occurred at 00:00:00 Coordinated Universal Time
  (UTC) on January 6, 1980. The start of every subsequent L1 frame occurs at an exact integer multiple of Tf after that
  instant in time."*
  - Tf = 65536/44100 s = 1.486 s.
  - UTC = (65536/44100)·ALFN − leap seconds (1020s §5.4.1).
  - The leap-second count, and the frame number of a pending leap second, are sent in a SIS message.
- **Synchronization is required of Layer 1** (1020s §5.3.3): *"Layer 1 must ensure proper synchronization of the ALFN
  being sent relative to absolute GPS time."*
- **Each station says whether it is locked** (1020s §5.4): bit 65 of the SIS PDU, "Time locked to GPS".
  - Clock data *"is optional if the ALFN is locked to GPS time (Bit 65 of the SIS PDU set to one), and forbidden if it
    is not."*
  - So, unlike PSIP or RDS, the signal declares whether its own time is trustworthy.
- **Tolerance: no primary figure.** One engineer quoted in Radio World gives ±3 samples (about ±4 µs at 744 kHz); another
  says the FCC does not enforce the alignment [S].

**What it would give.**
- **At the transmitter:** at a station that sets the bit, every frame edge (1.486 s apart) is a mark at a known GPS time,
  to within the station's own chain delay and its tolerance. **Unlike DAB**, whose time code was 0.9 s late and needs
  each ensemble's offset calibrated, the standard leaves no offset to calibrate.
- **At the receiver:** the edge arrives later by the path delay, microseconds to hundreds of microseconds. A clock
  removes that using the transmitter's public position and its own.
- **One transmitter, one declaration:** a US FM station is usually a single transmitter, so the lock is the station's own
  choice and the bit is its only declaration of it.

**Our record:** one attempt, void (ledger §12: "99.94% clipping, autogain failed").

**What a test needs** (Caleb's additions in review are folded in):
1. **Decode.** For each Chicago HD station: the lock bit, the ALFN and the leap-second count.
   - Any receiver on an FM antenna, at about 1.5 MS/s, decoded off the host.
   - Run the open-source `nrsc5` decoder beside ours as an independent check, after confirming it exposes bit 65 and the
     ALFN.
   - Set the gain by hand and keep the clip check; the void attempt clipped.
2. **Edge timing.** Each locked station's frame-edge time against GPS, on the X310 with hardware timestamps, which
   avoids resolving a comb cell at FM.
   - **Reference and time.** Set the clock and time sources external and call `set_time_next_pps`, then verify both:
     without that, the timestamp is device uptime, and `ref_locked` proves nothing. Prove the reference in the same
     session from a GPS-locked carrier (ch9 or ch10, within 0.2 ppb), and the time from a PPS edge.
   - **Rate.** The X310's rates are 200 MS/s divided by an integer, so HD Radio's 1.488375 MS/s is not exact. Capture at
     a rate it can make (200/128 = 1.5625 MS/s) and resample in software.
   - **The X310's own delay at FM.** Its timestamps do not include the decimation filter's delay, which can be
     microseconds. Control: inject a GPS-locked PPS through a coupler into the same input, at the same rate and
     settings, and time its edge with the same code. Repeat at a second rate: a filter delay scales with the decimation,
     a fixed delay does not.
   - **Leap seconds.** The frame grid is GPS time and the X310 runs on UTC. 18 s modulo Tf is 167 ms, so a wrong leap
     count moves every edge by 167 ms and reads as a station offset. Apply the offset explicitly and check it against
     the SIS leap-second count.
   - **Repeats.** Measure each station that claims the lock over hours, and against at least one other. A station that
     sets bit 65 but drifts by microseconds falsifies its own claim.
   - **Privacy.** A raw edge offset against a named transmitter is an arrival time, publishable only at 0.1 ms. The
     publishable result is the residual after the path delay is removed (the station's emission offset). Withhold the
     propagation term.

Step 1 alone says which stations claim the lock. Step 2 says whether the claim holds, and to how many microseconds.

## 6 · The four metros Bob asked about, against Chicago

| metro | DTS in market | ATSC 3.0 hosts | 3.0 time field | BPS | against Chicago |
|---|---|---|---|---|---|
| Chicago | **WTVK; its pilot within 0.2 ppb of GPS** | 2 (2024) | set, 11.885 s late [M] | no | — |
| **Washington DC** | WVPY, 150 km away; **WNUV in Baltimore** | 3 (2021) | **set; accuracy unknown** [S] | **WHUT; WNUV nearby; DOT contract** | **ahead** |
| New York | WEDW/WZME, Connecticut edge | 4 (2023) | one LD: not included [S]; hosts unknown | planned [S] | level; may move ahead |
| Los Angeles | KVMD, desert edge | 4 (2021–22) | unknown | no | level |
| St. Louis | none | 1 (2021) | unknown | no | level or behind |

The HD Radio question (§5) applies to every one of these metros equally, and is open in all of them.

## Bounds

- **LMS is a licensing record.** A DTS license says the transmitters are authorized, not that they are on the air. Only
  WTVK's lock is measured, and that is consistent with DTS operation but does not prove it.
- **Experimental authorizations are not in LMS**, so SFN trials under them are invisible here.
- **Markets** come from LMS's market fields, which are sparse. Distances to market edges are from community-of-license
  names, not engineering data.
- **Transmitter counts** assume the reference point is a separate record. That was checked on 9 stations, not all 38.
- **GPS as the means of DTS synchronization is [A].** A/110 (refused to an automated download) and A/324 were not read.
- **"Most like Europe" is [D]** and covers only the metros examined here.
- **RabbitEars captures** are a third party's, partial, and mostly without L1 signalling.
- **BPS facts are trade press.**
- **HD Radio:** quoted from iBiquity's 2011 and 2016 design descriptions (NRSC-5-D era). NRSC-5-E was not read, and nothing
  here is measured.

## Records

- **Dump:** `/exp/survey/fcc_lms_20261216/` holds the dump and its `.sha256`, plus the extracted tables. `/exp` is
  unreplicated; the dump is public and can be fetched again, but the FCC replaces it daily.
- **Scripts and outputs** (private notes): `NOTES/us-metros-202612/`.
  - `dts_active_licences.py` → `.txt`: the 38.
  - `dts_by_market2.py` → `dts_stations.txt`: every station with any granted multi-site DTS record, including lapsed ones.
  - `dts_site_check.txt`: the reference-point check.
  - `atsc3_by_market.py` → `.txt`.
- **Sources:**
  - [47 CFR 73.626](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-C/part-73/subpart-E/section-73.626)
  - [FCC LMS public database files](https://enterpriseefiling.fcc.gov/dataentry/api/download/dbfile/Current_LMS_Dump.zip)
  - [NRSC-5 Layer 1 FM, 1011s](https://www.nrscstandards.org/standards-and-guidelines/documents/archive/nrsc-5-d/reference-docs/1011s.pdf)
  - [NRSC-5 SIS Transport, 1020s](https://www.nrscstandards.org/standards-and-guidelines/documents/archive/nrsc-5-d/reference-docs/1020s.pdf)
  - [RabbitEars WIAV report](https://www.rabbitears.info/a3data/dc-dca/168063-0-20260116-212102-p0p1-alp.html)
  - [RabbitEars WHUT-hosted report](https://www.rabbitears.info/a3data/dc-dca/27772-0-20261124-192725-p0p16p1-alp.html)
  - [RabbitEars WNYZ-LD report](https://www.rabbitears.info/a3data/ny-nyc/56043-0-20251107-112102-p0-alp.html)
  - [TV Tech: BPS gaining traction](https://www.tvtechnology.com/platform/broadcast/bps-gaining-traction-in-broadcast-and-other-sectors)
  - [TV Tech: NAB launches Merkhet](https://www.tvtechnology.com/platform/broadcast/nab-launches-merkhet-solutions-to-advance-deployment-of-the-bps)
  - [NAB: Dominion Energy field trial](https://www.blog.nab.org/2026/12/03/successful-bps-field-trial-highlights-broadcasters-role-in-strengthening-the-power-grid/)
  - [TV Tech: Sinclair's six-node SFN test](https://www.tvtechnology.com/news/sbg-watchtv-ready-for-new-rounds-of-30-sfn-testing)
  - [Radio World on HD Radio time alignment](https://www.radioworld.com/?p=6415)
