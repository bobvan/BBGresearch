# BBG — project charter

**Owner: Bob.** Goals, mission and framing. Standing operational directives are in `rules.md`; agent mandates in `agents/`. Only Bob merges changes under `docs/charter/`; `git diff docs/charter/` answers "did the goalposts move?"

## Mission

This project exists to research whether broadcast signals can keep a clock on UTC via GPS through local GNSS outages and indoors — hence BBG, Broadcast-Backed GNSS.

The general area of study is GNSS failure resilience. Timing is the target application, but positioning is considered as well. Our primary goal is to see, through field experiments, if a metro-area network of clocks can be built that each continue to provide receiver-delay-calibrated UTC via GPS 1) through local GNSS outages, and/or 2) inside buildings where GNSS is never available.

We consider wide-area broadcast time signals (e.g., WWV) and NTS for absolute time reference, but primarily focus on using metro-area broadcast signals (e.g., AM, FM, TV, etc.) for time transfer. We refer to broadcast signals not intended for timing as Signals of Opportunity, or SoOP. Sub-metro-area broadcasts (e.g. cell tower beacons) are also considered, but limitied by the geographic reach.

We hope our research shows that using metro-area broadcast signals for time transfer will allow a clock impacted by local GNSS jamming, spoofing, or meaconing to maintain accurate time. Moreover, we seek to understand the limits of providing accurate timing indoors, and in other environments where GNSS is never available, by using the excellent building penetration properties of broadcast signals for time transfer.

GNSS RTK techniques combine observations from a network of fixed “base” stations with those of a mobile “rover” over a short baseline to achieve positioning orders of magnitude more accurate than a rover could achieve based solely on its own observations. We note that a small network of metro-area BBG clocks communicating over the Internet is roughly analogous to an RTK network, in that clocks can exchange observations and corrections for consistency checking and to correlate GNSS observations with SoOP observations.

Our approach of using SoOP contrasts with that of BPS in that BPS requires expensive retrofits to a network of TV broadcast transmitters. By definition, SoOP transmitters require no such modification.

A network of BBG clocks may have some independence from GNSS when it has access to other time references (e.g. LF or HF time stations or NTP over NTS). However, none of these sources can match the precision of GNSS that is required by many applications, so we are careful not to frame BBG as independent of GNSS. And we note that even BPS stations with cesium references have no independence from GNSS unless they have some other traceable path to an NMI.

**Trust**. A clock that takes its time from one source has to believe that source. A BBG clock does not. It checks every
time and frequency reference it has against the others, and against its own running clock, and it keeps a reference
only while they agree.

At startup a BBG clock takes the time of day from the Internet using Network Time Security (NTS), which proves the
answer came from the server it asked and was not altered on the way.
It forms a consensus from a configurable list of NTS servers, then compares that with GNSS, with what other
BBG clocks report, and with broadcast time signals where it can receive them. There is a window at startup when a clock
has little history of its own and must accept what its references tell it. We acknowledge that window and work to keep
it short.

After startup the clock has something a spoofer cannot easily fake: its own recent past, and an ensemble of broadcast
transmitters whose clocks are independent of one another. A reference that suddenly disagrees with the clock's own
stability, or with the ensemble, is treated as suspect and set aside, whether it is a broadcast signal or GNSS itself.

So our aim is more than backing GNSS with broadcast signals. It is to deliver a realization of UTC that is more
trustworthy than GNSS alone, because it does not depend on any single source being honest.

## Constraints

Our research is constrained by several factors:

* The work is self funded
* Our survey is limited to the Chicago metro area where Bob lives, and London where he visits
* Clocks will be hosted by “Friends of Bob”
* All work must be open source
* Any hardware designs must work worldwide, though signal ledgers will differ by metro and region
* Our performance target for prototype clocks is 20 ns RMS accuracy to UTC via GPS whether its dominant time source is its own GNSS or GNSS time transfer over SoOP

## Hardware Components and Architecture

The core components of a BBG clock are a Raspberry Pi 5, an Intel timing NIC (i210/i225/i226), a GNSS receiver with event timestamping, RTL-SDRs, and a direct-sampling LF SDR separate from the RTL-SDR's direct sampling branch. We expect to integrate these components in a weatherproof enclosure with GNSS, SoOP, and LF antennas. Combining the GNSS antenna and receiver allows recovery of receiver-delay-calibrated UTC via GPS, which can then be used to timestamp SoOP and LF observations. Clocks will be powered via PoE and use PTP for time transfer to client clocks. Clocks intended for indoor use without GNSS may use different hardware. Don't get hung up on the differences now. We'll figure that out as we go.

Although a BBG clock could be built with a high quality oscillator for long holdover times, that's an explicit non-goal because:

* An outdoor environment will have wide temperature swings.
* A BBG clock is tracking an ensemble of stable broadcast clocks and continuously assessing their performance.
* Where local holdover is important, it is better to site precision oscillators indoors.
* Cost.

## Project steps

### Step 0

This research was doomed to fail if suitable SoOP could not be found or if they could not be accurately timestamped against a calibrated reference. Call these foundational requirements.

The first two goals were to survey available SoOP to measure their suitability for time transfer and to understand the limits of accurately time-stamping their arrival times. This work was completed in September 2026, demonstrating that the foundational requirements had been met. We submitted abstracts on these topics for consideration for the PTTI 2027 conference. This work **did not** demonstrate that time transfer could be done with SoOP, it only showed that the foundational requirements were present.

The first hardware steps were to build two "bench clocks" that could be used to test for the presence of the foundational requirements. These used entirely off-the-shelf hardware and were deployed at two different sites in the Chicago metro area.

### Step 1

As of October 2026, we are using the two bench clocks for time transfer experiments leading to the developent and refinement of time transfer demonstrations.

The data gathered in building the bench clocks is being feed into hardware design of custom PCBs for BBG prototype clocks with a small production run (e.g. 10 units) targeted for the fall of 2026.

## BBG Clock Distinctions

A BBG clock may be configured to only consume observations and corrections from other clocks, or to share its observations with other clocks in the network.

Someday, Bob has to think harder about distinctions like sky-view or not, contributor or not, anchor vs contributor, and clarify such terms. For now, flag ambiguities and conflicts when you see them.

## Time source provenance

Every BBG clock tracks the provenance of each source in its ensemble and reports it as a weighted, ordered list: for each source, how it reaches UTC (the clock's own GNSS; GNSS time transfer over SoOP from other BBG clocks; a government time broadcast; BPS; a feed from a national metrology institute; NTS), how old that tie is, and its present weight for time and for frequency. Confidence is continuous: fresh observations raise it, and it decays as a source, or that source's tie to UTC, goes stale. Having had GNSS is one way for a clock to reach GNSS-quality confidence, not the only one. The heaviest sources in the list are the clock's dominant time source and dominant frequency source. Named classes (local GNSS · network GNSS · network holdover · local holdover) and PTP clockClass values are labels derived from the list, not states the clock is in, and neither a metro nor a network daemon has a state. We report provenance rather than NTP-style strata because provenance and accuracy are independent here: a source reached through the network can be more accurate than a local one. Confidence is not integrity: a source that disagrees with independent sources beyond its bound is refused by name, whatever confidence it claims. Foundations that owe nothing to each other are what make agreement meaningful: NTS-authenticated NTP from public servers, the clock's own GNSS observations, GNSS observations relayed by other BBG clocks, and government time broadcasts (LF: eLoran, WWVB, DCF77, MSF; HF: WWV). Agreement across sources that share no infrastructure raises confidence; agreement among sources that all descend from GPS does not, and a BBG clock must know which case it is in.

## Framing — how we position the work relative to others

- **Broadcast-backed, not GNSS backup** Even though this work falls within the area of GNSS failure resilience, it is not positioned as an alternative or "backup" for GNSS. The time delivered by a BBG clock **is** UTC via GPS, backed by broadcast time transfer.

- **Local versus systemic GNSS denial** (`docs/design/gnss-failure-classes.md`): the routine threat is local/sub-metro denial, where UTC via GPS still exists elsewhere and broadcast time transfer carries it across the boundary — BBG's target. Metro-wide/systemic loss takes every site's reference at once, so BBG clocks can only extend frequency holdover by tracking their ensemble of broadcast clocks. It is possible that normally accurate SoOP signals could start to drift with a GNSS outage, however it is unlikely that they would drift together. A dispersed network of BBG clocks is necessarily limited by the geographic dispersion of the clocks and the reach of the SoOP.

- **BPS versus BBG:** BPS (NAB, ATSC 3.0) carries a purpose-built UTC-traceable timing signal; BBG timestamps *existing* broadcast signals of opportunity with a calibrated cheap receiver and moves the time over the Internet. Complementary, not competing. It's theoretically possible that BPS signals could feed into BBG clocks.

- **Timing and positioning are separate budgets.** A source can be excellent for time and weak for position (co-sited full-power TV is a singular geometry, and in Chicago most low-power TV transmits from the same buildings; the suburban FM main sites and NOAA weather radio supply the HDOP).

- Our novelty is **engineering assembly, not invention** (Bob, 2026-09-19): VLBI's calibration comb, fibre metrology's coarse/fine ladder and GNSS metrology's injection-plus-pulse, assembled so that receivers with no timebase can timestamp signals they did not generate. Prior art is cited, not claimed.

## Real-world anchors (verify before citing)

Broadcast Positioning System (NAB / ATSC 3.0, NIST trials); eLoran; Signals of Opportunity (DTV, FM, cellular, LEO); LF time-signal stations; EO 13905 and the US PNT-resilience programme. Primary sources over summaries; durable references cached in doclib, not committed.

## Relationship between BBG and PTTI 2027 papers

We started work on BBG with a vision and the objective to see if it
would work. The opportunity to submit abstracts describing our work
for the 2027 PTTI conference is an unexpected surprise. But we are
not submitting an abstract on BBG, tempting though that may be. We
are intentionally carving off two sub-objectives on which BBG depends,
but which do not depend on BBG. We know our motive in doing this work
is in support of BBG, but this work may have value to others pursuing
other objectives. We must maintain separation from BBG with our interim
abstracts and papers. Survey establishes that required signals are
present. Caleb shows that calibrated timestamping is possible. But we
cannot claim we are demonstrating broadcast time transfer using surveyed
signals and calibrated timestamps.
