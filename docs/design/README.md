# Design record

Decisions and the reasoning behind them. A decision without its reasoning cannot be
revisited safely later, so each entry records *why*, and what would have to change for the
answer to change.

| Document | Covers |
|---|---|
| [fob0-rebuild-2026-10-16.md](fob0-rebuild-2026-10-16.md) | **Today's bench plan** (Friday 2026-10-16): PiFace back up, MadHat's comb and injection rebuilt robustly, TimeHat as a never-GNSS BBG clock, where each dongle and antenna goes, the UHF watermark requirements and gates, and the decisions waiting on Bob |
| [fob0-interim-injector-build.md](fob0-interim-injector-build.md) | Hardy's hardware half of that plan: the interim injector build for MadHat and TimeHat |
| [oscillator-need-and-the-soop-floor.md](oscillator-need-and-the-soop-floor.md) | How much oscillator a BBG clock needs: the measured common-view SoOP floor (15–17 ns at minutes), the knee at σ_y ≈ 1e-10, one SDR vs two, and the continuous pilot carrier as the cheap flywheel |
| [hat-oscillator-spec-under-continuous-observation.md](hat-oscillator-spec-under-continuous-observation.md) | HAT TCXO spec assuming continuous observation works: at a 60 s steering loop (120 s stretch), a step ≤ 0.36 ppb, a ramp ≤ 10 ppb/h and σ_y ≤ 1.7e-10 keep the oscillator to 10 ns; the diurnal ramp binds at 120 s; today's i210 cards measured against each; holdover in industry phrasing |
| [fob1-visit-plan-2026-10.md](fob1-visit-plan-2026-10.md) | Bob's FoB1 visits, week of 10-19: antenna-side pad on the U leg (the UHF comb is lost to dynamic range), TP1 removed at the EVK if tonight's test confirms, U leg made the second UHF leg on ch19, BBG0 swapped at a segment boundary; in-place pad steps; what to bring |
| [continuous-observation.md](continuous-observation.md) | Step 1's lever: observe one channel with no dead time, so PN511 averages and the pilot carrier can smooth it (Hatch-style); run1 on NewHat BBG0 (code vs carrier, no PHC tie at UHF there), the PHC-tie options, numpy core vs GNU Radio, licensing |
| [flight-procedure.md](flight-procedure.md) | Calibrating a clock outdoors and carrying it into a building without sky view |
| [indoor-commissioning-alternatives.md](indoor-commissioning-alternatives.md) | Two ways to commission an indoor clock's integer — fly a disciplined oven in, or transfer it in place from a neighbour within a radius — with the choice left to datacentre experiments |
| [stably-biased-anchors-and-the-indoor-clock.md](stably-biased-anchors-and-the-indoor-clock.md) | What a stably biased time anchor (a labeled frame mark with a published bias) removes for an indoor clock — the integer, so no carried clock for it — and what it cannot: the site's own path delay, including the building excess. ATSC 3.0 is the only anchor in the 20 ns class and it steps, so the bias must come from a network that keeps measuring it. |
| [rds-common-view-anchor.md](rds-common-view-anchor.md) | RDS clock time as an anchor through COMMON VIEW: bbgnd relays each clock-time group's arrival, not a fitted offset and rate (why: the encoder sawtooth, late single groups, steps and mixed encoder behaviour are all in the emission and cancel only per group); the arm `bbgad_rds.py`, the pairing tool, the capture-phase constraint and the proposed `rds-cv` item, the registered two-site test |
| [timehat-cold-start-from-bbgnd-experiment.md](timehat-cold-start-from-bbgnd-experiment.md) | Plan: cold-start TimeHat indoors with no GNSS, let bbgnd set its clock, watch its PPS against the lab PPS on a TICC, and test whether its own confidence would have opened the PPS-out gate honestly. Arm A with NTS (existing parts), arm B broadcast-only via HD Radio (new work). |
| [ptti-demo-mobile-rigs-hardware.md](ptti-demo-mobile-rigs-hardware.md) | Hardy's hardware plan for Bob's PTTI demo (2026-12-25): the car clock and the roaming backpack clock: battery power (the first item, after TimeHat's brownouts), temperature, antennas, the unpadded tap's antenna-dependent comb, the GNSS trust gate, and a checklist per outing |
| [why-bps-is-television.md](why-bps-is-television.md) | Why a broadcast timing standard landed on television rather than radio — the economics, not the physics |
| [injector-rev2-bringup-and-acceptance.md](injector-rev2-bringup-and-acceptance.md) | Pre-registered bring-up and acceptance tests for injector rev 2.1, each made to fire on a constructed failure first; the deaf-receiver requirement on bbgld |
| [hat-and-injector-architecture.md](hat-and-injector-architecture.md) | Block diagrams and interface spec for the prototype HAT (i210, TCXO, PoE+, GNSS on UART, buffered PEROUTs) and injector board (per-leg DSAs, SDR clock, dual-arm LF SDR) |
| [i210-watermark-compromises.md](i210-watermark-compromises.md) | What the i210 PEROUT sawtooth costs (UHF availability and effort; no measured ns yet), the pre-registered UHF time-tie test, TCXO parking and f_sb, and when to abandon the i210 for the ClockMatrix (hive answers, 2026-10-12) |
| [bench-watermark-buffer.md](bench-watermark-buffer.md) | Bench recipe for MadHat: LVC Schmitt buffer + captive coax + resistive-tap injection tee + 75→50 min-loss pad, replacing pads-into-combiners; R_PPS chosen from the buffer's measured ΔZ; level budget; fold acceptance |
| [lf-tia-bench-build.md](lf-tia-bench-build.md) | Bob's through-hole perfboard LF TIA (NE5532, ±9 V): circuit, parts, build notes, fired bring-up checks; the DC-gain and stability findings that also fix injector rev 2.2 |
| [lf-receiver-buy-not-build.md](lf-receiver-buy-not-build.md) | Buy, don't build the LF SDR (Bob): the ES100 is a WWVB decoder with no I/Q path (useful as a site meter); shortlist of bought LF SDRs; what a bought receiver changes for the injector and clocking |
| [lf-sdr-poc-tests.md](lf-sdr-poc-tests.md) | Proposed PoC tests for the LF SDR (TIA + PHC-clocked ADC): contiguity, PHC grid, the 8 ns tick in an ADC clock, TIA delay, WWVB, coexistence |
| [poc-clock-review-for-hardware.md](poc-clock-review-for-hardware.md) | The FoB0/FoB1 PoC clock record read for what it requires of the HAT and the injector board |
| [hardware-record-review.md](hardware-record-review.md) | What exists under `hw/`, what is stale, the datasheet-checked defects, and Bob's 2026-10-07 board decisions (i210; injector board + TimeHAT-form HAT; LF SDR = TIA + PHC-clocked ADC) |
| [board-outline-and-enclosure.md](board-outline-and-enclosure.md) | Why one board rather than a stack, and why the enclosure — not the fan — does the cooling |
| [antenna-leg-attenuation-fixed-pad-not-dsa.md](antenna-leg-attenuation-fixed-pad-not-dsa.md) | DECIDED 2026-10-02: a fixed pad per site on the antenna leg, DSAs only on comb and PPS — the antenna path is upstream of the injection point, outside the calibrated path, so a DSA's delay there is unobservable; near the full-power towers it is front-end IMD, not 8-bit range, that hides the LPTVs, and a fixed pad helps them 2 dB per dB |
| [adc-clock-and-comb.md](adc-clock-and-comb.md) | The 500 kHz conversion clock and the ÷20 comb (÷20 since shown illegal — see the divider-chain page), measured on hardware against GPS |
| [lan743x-as-an-i210-alternative.md](lan743x-as-an-i210-alternative.md) | Microchip LAN743x as the timing part: periodic outputs yes, external timestamps refused by the driver |
| [ax88279-as-an-i226-alternative.md](ax88279-as-an-i226-alternative.md) | ASIX AX88279 USB 2.5GbE as the timing part: zero timing pins in the shipping driver |
| [source-trust-and-warm.md](source-trust-and-warm.md) | Bob 2026-10-08/09: every time source is suspect; STARTING vs WARM; WARM defined by phase/frequency agreement across INDEPENDENT kinds (one kind with >=3 independent sources), not elapsed time; 500 ppm absolute bound; falsetickers re-admitted by CLI; supersedes the 08d jump override |
| [chicago-metro-network.md](chicago-metro-network.md) | Bob's goal (2026-12-20): distributed Chicago-metro clocks in metro frequency and time ensembles. Where we are (one mark producer; reference-relative theta), what blocks what (geometry in the intake, producer combination and the three-producer quorum, labelling vs label-free producers as the cost lever, the producer kit, validation by withholding a GNSS-holding producer), milestones M1-M5, and Bob's decisions (NewHat's route, an Airspy Mini, revisit D9, FoB2/FoB3) |
| [bbgnd-as-an-analysis-center.md](bbgnd-as-an-analysis-center.md) | bbgnd as an **analysis center** for broadcast signals (Bob's question, 2026-12-19): the IGS mapping (bbgld = observation site, SigNetCorr = clock product over NTRIP, network ensemble = the IGS-style steered timescale, transmitter phase centers = orbits), where it bends (static sources: position and bias degenerate from one site, static multipath never averages), raw GNSS observations from the sites, and the one-sentence form for the PTTI slides |
| [bbg-time-distribution-and-trust.md](bbg-time-distribution-and-trust.md) | Bob's trust/distribution layer: a bbgld host with GNSS runs phc2sys and serves NTS; bbgnd clusters every bbgld feed against its own timebase; two per metro. Carries the phc2sys gap NewHat demonstrated (good PHC, 13-day-wrong system clock), the quorum arithmetic (two DETECTS, three RESOLVES), the NTS/TLS bootstrap circularity and a key-pinning fix, and one addition that closes Bob's named metro-wide-gradual-spoof exception |

## Decisions settled so far

**Generation 1 targets 10 ns, over PTP.** It is hard to do better than 10 ns with PTP, so
10 ns is the target, and the oscillator class should track the wire-transfer technology
rather than being chosen independently. White Rabbit gives well sub-nanosecond transfer but
needs fibre and an FPGA, so it is explicitly out of scope for the first generation.

**The oscillator is chosen by the AM rung, and only by the AM rung.** Allowed average
fractional frequency error over a flight is simply tolerance ÷ duration. At 60 minutes the
VHF rung needs 8.6e−13 — unreachable by any oven that could be carried — while the AM rung
needs 2.3e−10, which an OCXO meets and a TCXO misses by about 100×. So: **oven on any clock
that will be carried, temperature-compensated crystal on one that will not.** This does not
contradict the 10 ns target above; holdover during a flight and accuracy while locked are
different requirements.

**The conversion clock and the comb come from the timing hardware, and they track it.**
Measured: a periodic output drives 500 kHz on a software-defined pin, an edge coincides with
the pulse-per-second, and both outputs follow frequency steering — commanding +10,000 ppb
gave +9948 ns/s against GPS. The period must divide one second exactly, which rules out
450 kHz. Divide by **20**, not 10: a 50 kHz comb puts every line on a broadcast carrier,
while 25 kHz puts every line mid-channel. See
[adc-clock-and-comb.md](adc-clock-and-comb.md).

**The comb is local metrology, not a time source.** Its job is to tie a receiver's sample
stream to the node's timebase. It is free-running by design, and nothing about it needs to
be traceable.

**Sky view and network contribution are independent properties.** Whether a clock is sited
expecting sky view is a consequence of location and fitted hardware; whether it contributes
observations is a policy choice by its owner. Every combination is legitimate, and
conflating the two produced a design error early on.

**Untuned, not resonant, at low frequency.** Group delay through a second-order bandpass is
2Q/ω₀, so a fractional resonance shift ε produces 2Qε radians of phase. A Q of 200 turns
ordinary component drift into roughly 106 ns of timing error — which would consume the whole
budget of a rung whose purpose is a ~100 ns bootstrap. See
[../reference/lf-loopstick-guide.md](../reference/lf-loopstick-guide.md).

**The 65 mm expansion-board outline is a clearance rule, not a size limit.** It exists to
clear the host computer's Ethernet and USB stack; an 18 mm standoff already does. The usable
outline is the host's own footprint, 85 × 56 mm, which takes a single combined board from
60% fill to 46% and removes the reason to split it into a stack. See
[board-outline-and-enclosure.md](board-outline-and-enclosure.md).

**Inside a sealed enclosure, a processor fan removes no heat.** It moves heat off the die
into the internal air; every watt still leaves through the walls. The enclosure is the
heatsink and has to be sized as one — which a large plastic box does by brute force, before
any vent is cut. Mixing the internal air is separately good for the oscillator, because a
well-stirred box is isothermal and gradients are what an oscillator responds to.

**~~Weak signals carry the positioning value.~~ Scattered sites carry the positioning value, whatever their
power.** Co-sited high-power transmitters give
singular geometry no matter how strong they are; ~~the dilution of precision comes entirely
from scattered low-power sites.~~ *(Corrected 2026-12-26, Survey: in Chicago most low-power TV transmits from the
same downtown buildings, and the spread comes from the suburban FM main sites; the `2026-08-31` page §5.)*

## Instrumentation built into the hardware

**Two clocks can measure each other.** The network controller's second timestamp channel is
brought out to a coaxial connector alongside a buffered copy of the node's own
pulse-per-second output, so a pair of clocks can cross-connect and timestamp each other.
That yields the pair's relative time directly, independent of any broadcast path — the
measurement calibration and performance testing actually need, and the input to any
three-cornered-hat analysis.

Two consequences follow. The pulse output now has three destinations, so it needs a fanout
buffer rather than a single driver. And the incoming connector is the **only externally
exposed input on the board**, arriving from another chassis over a cable, so it needs
clamping and protection that none of the internal signals require.

**Power monitoring is a control input, not telemetry.** With under a watt of headroom
against the power budget, the useful behaviour is shedding load *before* the supply trips —
stop charging, then drop to one receiver — which needs a current monitor with an alert
output rather than a periodic reading.

## Powering a single-board computer through its expansion header

Feeding 5.0 V exactly is not enough. Measured on a machine already powered this way: the
input rail sits at **4.786 V**, 214 mV below nominal, and the processor reports
**under-voltage and throttling simultaneously**, with over 1300 such events across five
weeks of uptime and still cycling.

The manufacturer's own supply outputs **5.1 V**, deliberately, to leave headroom for drop
through connectors and traces. So a board that powers the computer through its header should
regulate to about **5.15 V** — comfortably inside the 5 V +5% ceiling, with margin the
nominal value does not give — and should use every available supply and ground pin, since
the header typically provides only two contacts for the positive rail.

**Reverse polarity on a DC input barrel or terminal is worth a transistor, not a diode.** A
series silicon diode wastes 700 mV and over a watt at 1.5 A; a high-side P-channel MOSFET
with its gate pulled to the ground rail conducts at a few tens of millivolts and blocks
completely when the supply is reversed, because both the channel and the body diode are then
reverse-biased.
