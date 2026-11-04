# Survey plan — continuous voice weather channels at Chicago-area airports (ATIS · ASOS · AWOS)

*Survey, 2026-09-28, on Bob's request: "Research the continuous voice announcement channels for things like weather that should be common at busy airports. These should be AM modulated at VHF frequencies, so would have good building penetration and good carrier recoverability. Write a survey plan if you can find where to look for such signals in our area. How many could we expect to hear? How is our position relative to their transmitter sites?"* Confidence marked per item: **measured** (our data), **sourced** (public frequency listings / regulation), **assumed** (engineering expectation to be tested).

## 1 · What the signals are, and why they fit the survey's rule

Three services broadcast a continuous voice on a fixed VHF airband channel, 24 hours a day:

| service | what it carries | how it is produced | update cadence | where |
|---|---|---|---|---|
| **ATIS** — Automatic Terminal Information Service | weather, active runways, NOTAMs | a recorded or synthesized voice loop, repeated continuously | re-recorded hourly and on significant change | towered airports (ORD, MDW, PWK, DPA, ARR, UGN, GYY, ENW) |
| **ASOS** — Automated Surface Observing System (voice) | METAR-style weather | computer voice, continuous | one-minute observations | often shares the ATIS frequency at towered fields; standalone at others |
| **AWOS-3** — Automated Weather Observing System | weather | computer voice, continuous | one-minute | non-towered fields (LOT, JOT, IGQ) |

All three are **double-sideband AM on the 25 kHz airband raster, 117.975–137 MHz** (47 CFR Part 87; the 136–137 MHz segment is reserved for FAA ATIS/AWOS/FIS). Under the survey's founding rule — *a carrier survives where the modulation is on amplitude and dies where it is on frequency or phase* — these are the **best-behaved carriers in the VHF set**: continuously keyed (unlike a tower's push-to-talk voice channel, which is silent between transmissions), amplitude-modulated (the carrier is never nulled), and narrow (voice ±3 kHz), so a carrier sits in the middle of each channel every second of every day. **Availability, the survey's own quantity, is nominally 100 %** — a property no other VHF class here has except the ATSC pilots.

**Frequency tolerance (sourced):** 47 CFR §87.133 sets aeronautical ground stations in 108–137 MHz at **20 ppm** (transmitters installed after 1985; 50 ppm before). That is a spec ceiling, not a stability; the transmitters are crystal-class, undisciplined, and their actual wander is exactly what the survey measures. Expect them to sit anywhere within ±2.5 kHz of nominal and to drift with temperature — the carrier must be *found*, not assumed, and then tracked.

**Building penetration (assumed):** at 120–135 MHz, comparable to FM broadcast (2.3–2.5 m wavelength) — good, and the survey already hears FM and VOR carriers indoors on a whip.

## 2 · Where to look — the Chicago-area channels (sourced, ourairports.com, read 2026-09-28; verify against the current FAA Chart Supplement before a campaign)

> ⚠ **CORRECTED 2026-11-04: four of the eleven frequencies below were WRONG.** This table was taken from ourairports.com on
> 2026-09-28, and the "verify against the FAA Chart Supplement" step was never done before the three airband campaigns
> (10-29, 10-31, 11-01). Checked on 2026-11-04 against AirNav, citing FAA information effective 2026-10-29. Bob caught DuPage:
> - **DPA:** ATIS 132.075, not 124.800.
> - **GYY:** D-ATIS / AWOS-3PT 134.575, not 120.625.
> - **LOT:** D-ATIS / AWOS-3PT 126.675, not 118.525.
> - **IGQ:** AWOS-3PT 124.925, not 119.275.
> - ORD, MDW, PWK, ARR, UGN, ENW and JOT match.
>
> **Consequences:**
> - The campaigns' verdicts for "DPA", "LOT" and "IGQ" are verdicts on frequencies that are not those services.
> - The carrier **measured as voice-modulated at 120.625 MHz is real, but it is NOT GYY's ATIS**, and its identity is open. The
>   measurement pages carry the correction.
> - All four correct frequencies fall inside tunes the campaigns recorded, so the retained raw samples can be re-examined.
> - **PITFALL (Caleb):** a frequency list from a secondary database is a claim until checked against the regulator's own data (FAA,
>   FCC ULS), and it must be checked BEFORE the campaign, not after. Here the cost was three nights' channel list. It is the
>   project's cite-primary-sources rule, failing on an input that did not feel like a citation.

| airport | service | MHz | comb coincidence (32 kHz grid) | in a run5 span? |
|---|---|---|---|---|
| **ORD** O'Hare | ATIS / ASOS (shared) | **135.400** | 4231.25 — clear | no |
| **MDW** Midway | ATIS / ASOS | **132.750** | 4148.44 — clear | yes (133 MHz tune) |
| **PWK** Chicago Executive | ATIS | **124.200** | 3881.25 — clear | no |
| **DPA** DuPage | ATIS | ~~124.800~~ **132.075** ⚠ | ~~3900.00~~ 4127.34 — clear | ~~no~~ inside the 132.6 MHz tune |
| **ARR** Aurora | ATIS / ASOS | **125.850** | 3932.81 — clear | no |
| **UGN** Waukegan | ATIS | **132.400** | 4137.50 — mid-grid, clear of the ±8 kHz satellites | yes (133 MHz tune) |
| **GYY** Gary/Chicago | D-ATIS / AWOS-3PT | ~~120.625~~ **134.575** ⚠ | ~~3769.53~~ 4205.47 — mid-grid, clear | inside the 135.2 MHz tune |
| **ENW** Kenosha | ATIS / ASOS | **127.175** | 3974.22 — clear | yes (127 MHz tune) |
| **LOT** Lewis University | D-ATIS / AWOS-3PT | ~~118.525~~ **126.675** ⚠ | ~~3703.91~~ 3958.59 — clear | inside the 127.0 MHz tune |
| **JOT** Joliet | AWOS-3 | **119.975** | 3749.22 — clear | no |
| **IGQ** Lansing | AWOS-3PT | ~~119.275~~ **124.925** ⚠ | ~~3727.34~~ 3903.91 — 2.9 kHz from a comb line where a watermark is present | inside the 124.5 MHz tune |

Eleven continuous voice-weather transmitters within the metro, each at a different airport — **eleven distinct sites ringing the city**: two north along the lakeshore (UGN, ENW), two north-west (ORD, PWK), two west (DPA, ARR), two south-west (LOT, JOT), one south (MDW), two south-east (IGQ, GYY). For the *positioning-geometry* role that azimuth spread is the asset the ledger says co-sited television lacks. ⚠ **Ranges and bearings from FoB0 to these sites are a NEVER-row item** (a set of ranges is a position): they belong in `NOTES/`, computed by Bob from his own coordinates, never in `docs/`. What this page can say is that all eleven are within the metropolitan area and that airport ground transmitters are **low** — antennas on tower cabs or masts of order 20–40 m (assumed) — so reception from a receiver at ground level is line-of-sight limited to roughly 25–35 km and favours the nearer, larger fields.

⚠ *(2026-11-04: moot. DPA's ATIS is 132.075 MHz, see the correction above; 124.800 is not DPA's.)* **DPA's 124.800 MHz is exactly 3900 × 32 kHz**: with the watermark on it will be buried under (or mistaken for) a comb line — the collision table's first entry for this campaign. Capture it with the comb off, or on a comb-free dongle.

## 3 · What our data already say (measured, run5, 2026-09-28, outdoors on the whips, 0.512 s captures at 1 kHz RBW, comb masked adaptively)

Four of the eleven channels fell inside run5's 2 MHz airband spans. None shows a line:

| channel | BBG0 + 72 cm whip (n 35) | NESDR1 + 14.4 cm whip (n 124) |
|---|---|---|
| GYY ATIS 120.625 | +0.9 dB over local median, present > 6 dB in 0 % | +0.1 dB, 0 % |
| ENW ATIS/ASOS 127.175 | +2.7 dB (p90 5.9), 9 % | +2.6 dB, 0 % |
| UGN ATIS 132.400 | +1.1 dB, 0 % | +0.5 dB, 0 % |
| MDW ATIS/ASOS 132.750 | +0.5 dB, 0 % | +0.2 dB, 0 % |

So at a whip on a back-yard table, 0.5 s of integration and 1 kHz bins, **none of the four is detected**; ENW is the only one with a hint (2.7 dB median, 9 % of captures over 6 dB on the longer whip). That is a bound on the *method*, not on the signals: a CW carrier gains 10·log10(1000) = **+30 dB** against noise going from 1 kHz to 1 Hz bins (a 1 s FFT), and a 10 s coherent integration another +10 dB if the carrier holds to 0.1 Hz over 10 s — which a 20 ppm crystal at 130 MHz (2.6 kHz off, drifting) may not; the FM transmitters here wander 127–367 Hz RMS, so expect to need a carrier tracker rather than a long FFT. Also none of the spans contained the busiest fields (ORD, PWK, DPA).

## 4 · The plan

**Instrument.** Both dongles in tuner mode, gain 29.7 dB stepped down on clip as `nightscan.py` does; **the 72 cm whip (λ/4 near 104 MHz) or, better, a half-wave dipole cut for 125 MHz (1.14 m tip to tip) raised as high as the site allows** — elevation buys more than gain against low airport antennas (assumed). Record the antenna in `--antenna` as a claim, as now. NESDR1 on the 14.4 cm whip is the control for "is it the antenna".

**Tunes.** `nightscan.py --tunes` (added 2026-09-28) replaces the band plan with an explicit list; seven 2 MHz spans cover all eleven channels:

```
--tunes "AWOS LOT/IGQ/JOT@119.25@0@1,ATIS GYY@120.6@0@1,ATIS PWK+DPA@124.5@0@1,ATIS ARR@125.5@0@1,ATIS ENW@127.2@0@1,ATIS MDW+UGN@132.6@0@1,ATIS ORD@135.4@0@1"
```

(`@0` = tuner mode, `@1` = keep raw every cycle.) Keep the raw for every capture: a targeted campaign of seven tunes at 0.5 s is 14 MB per cycle, trivially retainable, and the carrier search below wants it.

**Capture length.** Two passes: the standard 0.512 s captures on the 4-minute cadence for availability (does the carrier exist, all night, both dongles), and a **10 s capture per tune once per hour** (`--nsamp 20480000`, ~40 MB u8 each) for the carrier search at 1 Hz RBW and the drift measurement.

**Comb.** Off, or on a dongle whose leg is not fed: the airband raster and the 32 kHz grid coincide every 800 kHz, DPA sits on a line, and the sawtooth satellites spoil ±10 kHz around every line. If the watermark must stay on (RULE 1 arms it for everything else), run the analysis with the adaptive fold mask (`nightreduce.py`) **and** verify each detected carrier with an AM tell no comb line can fake: symmetric voice sidebands 300–3000 Hz either side of the carrier, present continuously, absent from a comb line.

**Analysis per tune (new tool, `airbandcarriers.py`, to write):** 1 Hz-bin spectrum of each 10 s capture; for each channel of the 25 kHz raster in the span, search ±3 kHz of nominal for the strongest line (20 ppm tolerance), report its offset from nominal, its level over the local median, the sideband asymmetry and the 300–3000 Hz sideband power as the AM tell, and the extreme-value threshold for a ±3 kHz window at 1 Hz bins (6000 bins → max-of-noise ≈ +9.5 dB over the median; require ≥ +15). Track the carrier across the night's 10 s captures for **drift** (Hz/hour) and **short-term stability** (ADEV at 1–10 s from within-capture phase), which places the class in the ledger's holdover column. Report duty cycle from the 0.5 s captures.

**Timing.** One night, both dongles, plus one daytime hour as the diurnal control (VHF should show none; a difference would be traffic-dependent transmitter behaviour or our own site).

**Bench state to record:** pins, `clock_name`, PHC discipline state (servo running or not), antenna claim, gains — as `nightscan.py` already does — plus the comb state as *measured* (fold on one capture), not as armed.

## 5 · How many could we expect to hear? (assumed, to be tested)

- **Likely (2–4):** the large fields with the highest transmitter sites and nearest to the metro core — ORD and MDW first, PWK and DPA next. ORD's ATIS is the one channel everyone in the region can receive on a handheld; if we cannot hear it from the yard with a dipole, the site or the method is the problem, not the signal.
- **Possible (2–4):** ARR, LOT, JOT, IGQ — low-power AWOS/ASOS at small fields, line-of-sight limited from a ground-level receiver; hearing them would say more about the antenna height than about the transmitters.
- **Unlikely from a low receiver:** UGN, ENW, GYY at the metro's edges — and run5 already put their in-span channels at ≤ 1 dB over the median on both whips.

So: **expect 3–6 of 11 with an elevated dipole and 1 Hz-bin processing, 0–2 with a whip on a table** (the measured result so far is 0 of 4). The value of the class does not depend on the count: even three continuous AM carriers at three widely separated airports would be a positioning-geometry set no television group here provides, with 100 % nominal availability and VHF penetration.

## 6 · Where this class would sit in the role matrix (predicted, to be replaced by measurement)

| role | expectation | why |
|---|---|---|
| holdover extension | poor | 20 ppm crystal-class transmitters, undisciplined; the currency is ADEV at correction latency and a crystal wanders |
| ambiguity bootstrap | usable rung | cell ≈ 8 ns at 125 MHz; needs a coarse mark from above (AM at 60 ns misses by ~4×, as VOR does) |
| positioning geometry | **good** — the point of the class | eleven sites ringing the metro, one transmitter per site, no co-siting |
| integrity cross-check | moderate | independent of GNSS (crystals), so they survive systemic loss but also wander; continuity-checkable |
| cold bootstrap | no | same ladder gap as every VHF carrier |
| outdoor→indoor transfer | usable | half-cell 1.25 m blind; tracked at 10 Hz follows a walk |
| availability · penetration | **best of VHF** · good | continuously keyed AM voice, 24/7 |

## Sources

- Frequencies: ourairports.com pages for [KORD](https://ourairports.com/airports/KORD/frequencies.html), [KMDW](https://ourairports.com/airports/KMDW/frequencies.html), [KPWK](https://ourairports.com/airports/KPWK/frequencies.html), [KDPA](https://ourairports.com/airports/KDPA/frequencies.html), [KARR](https://ourairports.com/airports/KARR/frequencies.html), [KUGN](https://ourairports.com/airports/KUGN/frequencies.html), [KGYY](https://ourairports.com/airports/KGYY/frequencies.html), [KLOT](https://ourairports.com/airports/KLOT/frequencies.html), [KJOT](https://ourairports.com/airports/KJOT/frequencies.html), [KENW](https://ourairports.com/airports/KENW/frequencies.html), [KIGQ](https://ourairports.com/airports/KIGQ/frequencies.html) (read 2026-09-28; authoritative source is the FAA Chart Supplement / [ADIP](https://adip.faa.gov/agis/public/#/airportData/ORD)).
- Tolerance: [47 CFR §87.133](https://www.law.cornell.edu/cfr/text/47/87.133) (aeronautical stations, 108–137 MHz: 20 ppm post-1985); band allocation [47 CFR Part 87](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-87), [Subpart S AWOS/ASOS](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-87/subpart-S).
- Our data: `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`, run5 airband spans; `docs/carrier-viability-ledger.md` for the roles and the carrier-survival rule.
