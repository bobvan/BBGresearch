<!-- SCAFFOLD placed by the lead 2026-09-28 from docs/design/charter-routing-proposal.md (Bob's decisions of 2026-09-25) and CLAUDE.md. Nothing in docs/charter/ is charter until Bob edits and commits it; only Bob merges here. -->

# BBG — project charter

**Owner: Bob.** Goals, mission and framing. Standing operational directives are in `rules.md`; agent mandates in `agents/`. Only Bob merges changes under `docs/charter/`; `git diff docs/charter/` answers "did the goalposts move?"

## Mission

This project exists to research the possible use of broadcast signals as a backup for GNSS. Hence, “BBG” for Broadcast-Backed GNSS.

The general area of study is GNSS failure resilience. Timing is the target application, but positioning is considered as well. Our primary goal is to see, through field experiments, if a metro-area network of clocks can be built that each continue to provide calibrated GNSS time 1) through local GNSS outages, and/or 2) inside buildings where GNSS is never available.

We consider wide-area broadcast time signals (e.g., WWV) for absolute time reference, but primarily focus on using metro-area broadcast signals (e.g., AM, FM, TV, etc.) for time transfer. We refer to broadcast signals not intended for timing as Signals of Opportunity, or SoOP. Sub-metro-area broadcasts (e.g. cell tower beacons) are also considered.

We hope our research shows that using metro-area broadcast signals for time transfer will allow a clock impacted by local GNSS jamming, spoofing, or meaconing to maintain accurate time. Moreover, we seek to understand the limits of providing accurate timing indoors, and in other environments where GNSS is never available, by using the excellent building penetration properties of broadcast signals for time transfer.

GNSS RTK techniques combine observations from a network of fixed “base” stations with those of a mobile “rover” over a short baseline to achieve positioning orders of magnitude more accurate than a rover could achieve based solely on its own observations. We note that a small network of metro-area BBG clocks communicating over the Internet is roughly analogous to an RTK network, in that clocks can exchange observations and corrections for consistency checking and to correlate GNSS observations with SoOP observations.

Our approach of using SoOP contrasts with that of BPS in that it requires expensive retrofits to a network of TV broadcast transmitters. By definition, SoOP transmitters require no such modification. We recognize that BPS could be implemented with radial fiber connections between NMI time labs and TV transmitters, but we see GNSS as a far more likely time transfer technique for eventual BPS deployment. Even with cesium reference holdover, such a BPS network would still be essentially backed by GNSS.

This research will be doomed to fail if suitable SoOP cannot be found or if they cannot be accurately timestamped against a calibrated reference. So the first two goals are to survey available SoOP to measure their suitability for time transfer and to understand the limits of accurately time-stamping their arrival times.

Our research is constrained by several factors:

* The work is self funded
* Our survey is limited to the Chicago metro area where Bob lives
* Clocks will be hosted by “Friends of Bob”
* All work must be open source
* Any hardware designs must work worldwide
* Our performance target for prototype clocks is 20 ns RMS accuracy to true GPS time

We envision an initial "bench clock" PoC phase using off-the-shelf hardware, followed by two such clocks at different sites in the Chicago metro. Results will drive the design of custom PCBs for BBG prototype clocks with a small production run (e.g. 10 units).

The core components of a BBG clock are a Raspberry Pi 5, an Intel timing NIC (i210/i225/i226), a GNSS receiver with event timestamping, RTL-SDRs, and a direct-sampling LF SDR. We expect to integrate these components in a weatherproof enclosure with GNSS, SoOP, and LF antennas. Combining the GNSS antenna and receiver allows recovery of calibrated GPS time, which can then be used to timestamp SoOP and LF observations. Clocks will be powered via PoE and use PTP for time transfer to client clocks. Clocks intended for indoor use without GNSS may differ.

Although a BBG clock could be built with a high quality oscillator for long holdover times, that's an explicit non-goal because:

* An outdoor environment will have wide temperature swings.
* A BBG clock is tracking an ensemble of stable broadcast clocks and continuously assessing their performance.
* Where local holdover is important, it is better to site precision oscillators indoors.
* Cost.

A BBG clock may be configured to only consume observations and corrections from other clocks, or to share its observations with other clocks in the network.

BBG clocks must track the provenance and traceability of the clocks in their ensembles. Solid foundations could be a cluster of NTP over NTS servers, local and bbgnd GNSS observations, and government time station broadcasts such as LF stations like eLoran/WWVB/DCF77/MSF and HF stations like WWV. Agreement across such time sources improves confidence.
[Claude to suggest better language here.]

---

## Framing — how we position the work relative to others

- **Local versus systemic GNSS denial** (`docs/design/gnss-failure-classes.md`): the routine threat is local/sub-metro denial, where the true time still exists elsewhere and broadcast time transfer carries it across the boundary — BBG's target. Metro-wide/systemic loss takes every site's reference at once, so BBG clocks can only extend holdover by tracking their enseble of breadcast clocks. A dispersed network of BBG clocks is necessarily limted by the geographic dispersion of the clocks and the reach of the SoOP.

- **BPS versus BBG:** BPS (NAB, ATSC 3.0) carries a purpose-built UTC-traceable timing signal; BBG timestamps *existing* broadcast signals of opportunity with a calibrated cheap receiver and moves the time over the Internet. Complementary, not competing.

- **Timing and positioning are separate budgets.** A source can be excellent for time and weak for position (co-sited full-power TV is a singular geometry; scattered LPTV supplies the HDOP).

- Our novelty is **engineering assembly, not invention** (Bob, 2026-09-19): VLBI's calibration comb, fibre metrology's coarse/fine ladder and GNSS metrology's injection-plus-pulse, assembled so that receivers with no timebase can timestamp signals they did not generate. Prior art is cited, not claimed.

## Real-world anchors (verify before citing)

Broadcast Positioning System (NAB / ATSC 3.0, NIST trials); eLoran; Signals of Opportunity (DTV, FM, cellular, LEO); LF time-signal stations; EO 13905 and the US PNT-resilience programme. Primary sources over summaries; durable references cached in doclib, not committed.
