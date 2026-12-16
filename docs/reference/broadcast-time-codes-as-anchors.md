# Time codes inside broadcast signals — RBDS CT, PSIP STT, ATSC 3.0 — and whether they are anchors

*Survey, 2026-09-29, on Bob's question: "Research time acquisition by FM RBDS and ATSC PSIP. Do either of those give us an anchor?" In the characteristics vocabulary of `docs/writeups/ptti-survey-paper-notes.md` §4: an **anchor** is a signal with epoch trueness — it carries UTC itself — and what matters next is its **resolution**, i.e. how far down the ladder the anchor reaches by itself.*

**Short answer: yes, both are anchors, and both are coarse ones — RBDS CT to 0.1 s by specification (worse in practice), PSIP STT to 1 s — so neither resolves the next rung below the second (the ATSC PN511 field, 24.2 ms cell), and a millisecond-class mark (WWV, NTS over a link, or an ATSC 3.0 bootstrap) is still needed between them and the ladder. What they add that WWV does not: they are present 24 h/day indoors on the signals we already receive, and PSIP carries the leap-second count.**

> ⚠ **2026-12-16 (Survey): measured since, and this page's answer is narrowed.** Everything above was written from the standards
> before any measurement. On the air in Chicago, no RDS station met its ±0.1 s: clock time was 0.25 s to 15 s late. Only one
> PSIP station of eleven stayed inside its ±1 s all day, and the rest were up to 19.75 s late. Both codes showed drifts and
> resets. That makes them **not anchors at all**, not merely coarse ones. Two codes
> that this page did not cover, or covered only from the standard, behave differently. Each is defined as the emission time of
> a frame feature, and each is late by a **constant**: ATSC 3.0's time field in Chicago (11.885 s), and DAB's FIG 0/10 in
> London (0.87 to 0.92 s, unchanged to within 0.05 ms for a week at two sites). Once that constant is calibrated by one clock
> with GNSS, and delivered to other clocks and kept current, DAB is an anchor at 0.1 ms. The comparison, with London's RDS and DVB-T measured as well:
> [`2026-12-16-soop-time-codes-chicago-and-london.md`](../measurements/2026-12-16-soop-time-codes-chicago-and-london.md).
>
> **Also 2026-12-16:** a third frame-stamped code exists on US FM. HD Radio's frame number (ALFN) counts frames from the
> GPS epoch, so each frame edge is a GPS-time mark. Each station also signals a "time locked to GPS" bit, and must not send
> clock data without it (NRSC-5 SIS Transport §5.4). Unmeasured here: [`us-metros-frame-stamped-time-sources.md`](us-metros-frame-stamped-time-sources.md) §5.

## FM RBDS Clock Time (group 4A)

| item | value | source |
|---|---|---|
| carrier | 57 kHz subcarrier (3 × the 19 kHz pilot), BPSK at 1187.5 bit/s, groups of 104 bits (~87.6 ms) | NRSC-4-B / IEC 62106 |
| content | Modified Julian Day, hour, minute, local-time offset in half-hours — UTC by construction | NRSC-4-B §3.1.5.6 |
| cadence | one CT group per minute, at the minute | NRSC-4-B |
| **timing definition** | *"The clock time group is inserted so that the minute edge will occur within ±0.1 seconds of the end of the clock time group."* | NRSC-4-B ([standard](https://www.nrscstandards.org/standards-and-guidelines/documents/archive/nrsc-4-b-standard-2005.pdf)) |
| **resolution as an anchor** | **0.1 s** by specification; **in practice unreliable** — field reports show stations with wrong hours, premature date rollover at 00:00 UTC, and receivers that "update repeatedly … not necessarily to the correct time" as they scan ([SWLing, 2024](https://swling.com/blog/2024/02/guest-post-bobs-conundrum-with-the-radio-data-system-rds/)); CT is optional and many stations omit it | sourced |
| what it reaches | nothing on the ladder: 0.1 s vs the PN511 half-cell of 12 ms is 8× short, vs the FM pilot's 26 µs half-cell 3,800× short | derived |
| what it does give | date and time of day to a receiver that has none, indoors, continuously — and a per-station **trueness measurement** (a station whose CT minute edge is right to 0.1 s is disciplined to something) | derived |
| can we receive it | yes: the 57 kHz subcarrier sits inside every FM capture we take; decoding needs ≥ 60–70 s of a single station at ~250 kHz bandwidth and an RDS decoder (e.g. `redsea` on our IQ). Our 0.5 s captures cannot catch a once-a-minute group; the stored 1 kHz PSDs cannot even resolve the subcarrier reliably against the FM modulation (a 57 kHz-band-vs-66 kHz-shoulder test on run5 gave +1.5…+3.7 dB on the four stations whose pilot showed, negative elsewhere — inconclusive). RDS presence per Chicago station is common knowledge to verify, not a measurement we have | measured (inconclusive) |

## ATSC 1.0 PSIP System Time Table (STT)

| item | value | source |
|---|---|---|
| carrier | a one-packet table on PID 0x1FFB in the 8VSB transport stream | A/65:2013 §6.1 |
| content | `system_time`: GPS seconds since 1980-01-06 00:00:00 UTC (1 s resolution); `GPS_UTC_offset`: the leap-second count; daylight-saving bytes | A/65:2013 §6.1 |
| cadence | at least once per second (recommended) | A/65 / A/69 |
| **timing definition** | *"The count of GPS seconds and leap second count shall be accurate and correct to within plus or minus one second, for a direct main broadcast signal RF receiving device, as timed at the arrival in the decoder of the Transport Stream packet carrying the last byte of the CRC."* And: *"The STT seconds count should be set to the next second and sent approximately 2T milliseconds before the seconds count is due to increment, where T represents the average number of milliseconds between TS packets identified with the SI base_PID."* Translators/repeaters that add delay *should* re-time it. | [A/65:2013](https://www.atsc.org/wp-content/uploads/2021/04/A65_2013.pdf) §6.1 (extracted 2026-09-29) |
| **resolution as an anchor** | **1 s** guaranteed; a GPS-locked, well-implemented STT is in practice timed to tens of ms (the "2T ms before the increment" recommendation), but nothing in the standard promises it; A/69 says the system time "should be checked daily and, ideally, locked to GPS" ([A/69](https://www.atsc.org/wp-content/uploads/2021/04/A69-2009.pdf)) | sourced |
| what it reaches | nothing below the second: 1 s vs the PN511 half-cell of 12 ms is 80× short. So **the STT tells you which second; PN511 tells you where in the field you are; nothing in ATSC 1.0 ties the field to the second better than ±1 s** — that link is exactly the per-transmitter epoch the network must supply | derived |
| what it does give | the **leap-second count** (`GPS_UTC_offset`) without GNSS, date and time of day, and — because the recommendation is GPS lock — a second, independent per-station trueness check against our pilot/PN511 measurements | derived |
| can we receive it | **not with the RTL dongles**: 8VSB needs the full 6 MHz channel demodulated (10.76 Msym/s), beyond a dongle's 2.4 MS/s. Routes: (a) a consumer ATSC USB tuner or HDHomeRun with a PSIP dump — cheap and certain; (b) the X310 at ≥ 12.5 MS/s complex (MadHat's macb link limit) with a software 8VSB demodulator (GNU Radio `dtv` blocks) — possible, heavy | assumed |

## ATSC 3.0 (for contrast — the BPS lighthouse)

ATSC 3.0 moves the anchor to the physical layer: the **bootstrap** (A/321) is emitted at a known system time, receivers assume arrival within 1 ms of emission over a 20-mile radius (1 ms granularity by design), and a GPS-locked ATSC 3.0 exciter's emission time is known to the nanosecond class — the property the NAB/NIST **Broadcast Positioning System** builds on ([NAB BPS mesh](https://www.nab.org/bps/ATSC_3_0_BPS_Mesh_Network.pdf), [NIST PNT background](https://www.nist.gov/system/files/documents/2020/07/13/pnt-0019-attach1.pdf), [A/321](https://www.atsc.org/atsc-documents/a3212016-system-discovery-signaling/), [A/300](https://www.atsc.org/wp-content/uploads/2025/08/A300-2025-07-ATSC-3-System-Standard.pdf)). That is an anchor with resolution in the ms class from the signalling alone and ns class with the BPS timing payload — i.e. the missing millisecond rung, *inside* a television signal, with a nanosecond epoch on the same carrier. Whether any ATSC 3.0 signal is receivable at FoB0 is unresolved in our record (`atsc3-rf12-search`: occupancy unresolved; wideband power measured the antenna, not occupancy).

## Where they sit in the characteristics table

| signal / code | epoch trueness (anchor) | resolution | span | reaches the next rung? |
|---|---|---|---|---|
| RBDS CT (spec) | yes | 0.1 s | ∞ (anchor) | no — 8× short of the PN511 field; unreliable on air |
| PSIP STT | yes, plus the leap-second count | 1 s | ∞ | no — 80× short of the PN511 field |
| WWV tick | yes | ~1 ms (HF path) | ∞ | yes — PN511 field at 12× |
| NTS over a link | yes | ~~~0.4 ms~~ ~~3.3 ms jitter~~ **1.28 ms** (95th percentile of its error against GPS, around the median; ntpsec over Wi-Fi at FoB1, 52 h, registered analysis 2026-11-11). 0.4 ms was the OFFSET (corrected 11-09); 3.3 ms was ntpsec's own sys_jitter, not its error (corrected 11-11) | ∞ | yes, ~~at 30×~~ ~~only at ~3.7×~~ at **~9.5×** (Wi-Fi) / **~9.8×** (wired) against the PN511 field's 12.1 ms half-cell, as half-cell ÷ resolution, the paper's convention (the 3.7× was 12.1 ÷ the retracted 3.3 ms sys_jitter, left behind when that figure was corrected 11-11; corrected 2026-11-13); ~~a wired link would do better~~ a wired link did NOT do better: **1.23 ms** at the same host on Ethernet, 27 h (registered analysis 2026-11-13, `2026-11-13-nts-anchor-wifi-vs-wired.md`); the limit is the Internet path and the servers |
| ATSC 3.0 bootstrap / BPS | yes | ~1 ms (signalling) → ns (BPS) | ∞ | yes, and potentially the whole ladder in one signal |

**Design consequence:** for a GNSS-less clock with a network link, NTS over the link is a better anchor than either broadcast code (finer, and it resolves the field). For a genuinely cold clock, RBDS CT and PSIP STT give date, time of day and the leap-second count indoors and continuously — which WWV cannot always — but not the field, so they do not shorten the cold ladder; ATSC 3.0, if receivable, would.
