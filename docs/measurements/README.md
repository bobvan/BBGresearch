# Measurement record

Every result this project has produced, with its status. Entries marked **retracted** are
kept deliberately: a record showing only the findings that survived would overstate how
much confidence the survivors deserve.

Instruments referred to below: a **USRP X310** with WBX-120 receivers, GPSDO-locked; an
**RTL-SDR** (Blog V1, later V3); an **SDRplay RSPduo**; and public **KiwiSDR** receivers
for observations outside the local metro. Unless stated otherwise, measurements are from a
single site in the Chicago metropolitan area.

## Signal surveys

| Date | Result | Status |
|---|---|---|
| 2026-09-28 | [sawtooth PM signature at HF/VHF/UHF](2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md) | NewHat, run1 raw, BBG0+NESDR1 | the PHC's 8 ns edge sawtooth read as a comb SIGNATURE: predicted sideband ladder found at 10 MHz (±8000.0 Hz, −22 dBc), 175 MHz (M=1/M=2 split, family +8 kHz off-grid) and buried at 519 MHz as predicted; f_m = 8000.0 Hz → adj was 0; two rival explanations (USB 8 kHz, fold quarter-period) excluded; "recover ch22" prediction withdrawn as mis-specified; open ~800 Hz receiver-side sideband |
| 2026-09-27 | **WGN 720 vs WBBM 780 / WSCR 670 before the WGN tower moves, on the X310 LFRX via a VOR dipole at FoB0** ([full record](2026-09-27-am-broadcast-band-fob0-night-and-morning.md)). Same antenna, same second, RBW 1.91 Hz: WGN +5.6 dB over WBBM and +8.3 over WSCR at night, +4.7 / +6.6 by day, steady to ±2 dB; WSM 650 in for 64 % of night minutes (peak 27 dB), WLW 700 in patches (10 %); WSM's carrier sits +9.5 Hz relative to the Chicago stations. Valid 03:42–16:28Z; an unannounced antenna-path change at 16:29:57Z (11:29 CDT) collapsed the band and is excluded — cause open. For a broadcast engineer; ratios not absolutes. | measured |
| 2026-08-29 | **FM band survey.** Strongest local carrier 32.7 dB SNR; relative levels verified linear across 24 dB of gain, so cross-channel comparison is sound. | measured |
| 2026-08-29 | **FM residual carrier is unusable for phase.** The 19 kHz stereo pilot gives 0.1°/s; two stations 800 kHz apart drift independently by 3.5 ppm. | measured |
| 2026-08-30 | **FM carrier phase is not recoverable at all.** A station's own frequency wanders 127–367 Hz RMS at sub-Hz rates. This is fundamental to the transmitter; an external rubidium reference cannot fix it. | measured |
| 2026-08-30 | **Six FM transmitters, no two sharing a reference.** 7 ppm spread across the band — 25 ms per hour. | measured |
| 2026-08-31 | **ATSC 8VSB pilot survey.** ~20 pilots located against a GPS reference. The pilot sits **309,440.559 Hz** above the lower band edge. | measured |
| 2026-08-31 | **VHF band, complete.** RF 7/9/10 are genuine low-power stations. **RF 12 carries no 8VSB pilot** — it is the ATSC 3.0 lighthouse, which is exactly why it is the interesting channel. | measured |
| 2026-09-01 | **Transmitter drift bounded.** Over 2 h every clean ATSC channel stayed within 0.87 ppb (best 0.13 ppb); drift −0.41 to +0.16 ppb/hr. | measured |
| 2026-09-02 | **Overnight band survey.** 23 ATSC pilots giving TDEV 0.275 ns at 1 s — **33× better than FM**. 15 cellular cells; weather-radio modulation index confirmed. | measured |
| 2026-09-01 | **[Survey method, and the same channels on three receivers](2026-09-01-tv-survey-method-and-three-receivers.md).** Four failed survey designs, each of which produced plausible wrong answers (retuning kills the X310 at ~280 requests; round LO offsets put identical "offsets" on three channels at once). **The survey CANNOT measure drift** — two independent attempts reported *exactly* 0.000 Hz on 7 of 8 and then 4 of 5 channels, both times the FFT bin rather than stability. Also carries the two **RETRACTED** RF 12 occupancy claims, and the corrected comb-coincidence formula: solve on the line set, not the PEROUT frequency, and the even-harmonic suppression goes as \|tan(πnδ)\| so it is 6–23 dB at VHF, not 43. | measured |
| 2026-09-03 | **[Wider window, first true transmitter-to-transmitter differential](2026-09-01-tv-survey-method-and-three-receivers.md).** An 8 MHz window gives TDEV 299 ps at 1 s, 44× better than FM. ⭐ **Independently confirmed 26 days later on the X310**: the same ch23/ch24 pair read −44.80 Hz then and −44.38 Hz on 2026-09-25, agreeing to **0.78 ppb** across a different receiver, antenna, rate and analysis chain. | measured |
| 2026-09-26 | **[A $30 dongle reads an ATSC pilot against the GNSS-disciplined comb to 0.014 ppm](2026-09-26-ch22-pilot-vs-comb-on-a-dongle.md).** 360 blocks, 2 h, BBG0 tuner branch at 519 MHz with the injected comb. Naive nearest-harmonic indexing is **13,950 Hz wrong at UHF and always will be**: the received lines are the 8th sub-harmonic sideband of the PEROUT's sub-tick sawtooth, whose `f_m` follows the PHC servo's applied correction with no free parameter (fold − journal −0.04 ± 0.87 Hz over 340 blocks). Corrected for it, **ch22 = −595.55 ± 2.99 Hz** against the X310's 26-day-old −588.23 ± 4, retune-invariant to 7 Hz across a 168 Hz LO swing. Settles the PEROUT edge tick at **8 ns on both hosts** (16 ns retracted: a 16 ns ladder predicts the wrong *ordering* by 12–13 dB at 190 and 700 MHz); finds a small period-2 edge modulation growing with n; records a `ts2phc` pulsewidth-midpoint event 18:30–18:50Z that made the comb silently unusable, detected only by a fit-health gate. | measured |
| 2026-09-09 | **[Resistive versus Wilkinson combining](2026-09-09-resistive-vs-wilkinson.md).** Predictions written before the swap; four of six held. ~~The Wilkinsons had a **200–300 MHz hole**~~ **REFUTED 2026-09-17**: swept on a calibrated VNA the divider passes 200 MHz at −2.64 dB and 300 MHz at −2.43 dB, flat across 10–900 MHz. What is band-limited is the ISOLATION (25.6 dB at 519 MHz, 5.7 dB at 100 MHz), not the transmission; the 2026-09-09 run cascaded THREE dividers. The PPS is still undetectable at 30 dB — the apparent 16σ detection was an interferer, exposed by the on/off control. | measured |
| 2026-09-09 | **[End-to-end floor with a real pilot](2026-09-09-atsc-pilot-floor.md).** Two channels on ONE clock, so the true differential is zero by construction. ATSC RF33 pilot minus comb gives **0.64 ns over 30 s** — the reference floor for the dongle comparison. Records three traps that each produced plausible wrong numbers, including a comb line 6.4 kHz off nominal because the timing oscillator runs +11 ppm. | measured |
| 2026-09-09 | **[The 51 ns floor was largely environmental](2026-09-09-pickup-vs-oscillator.md).** Driving the host CPU in a 5-min square wave separates two mechanisms by time constant: scatter steps **2.9x within one sample** of the load edge (radiated pickup) while the mean drifts slowly with temperature. With the splitter moved and the CPU idle, TDEV **falls** 57 → 28.6 ns instead of sitting flat — a floor that becomes a slope was interference, not a floor. | measured |
| 2026-09-09 | **[Comb equalisation across two receivers](2026-09-09-comb-equalisation-overnight.md).** 7.5 h, embedded control passed. Floor **51 ns** — but **PROVISIONAL**: that is ~1100x the estimator's thermal limit and TDEV is flat, so it looks method-limited rather than hardware-limited, and TDEV is FLAT 15–60 s so faster correction does not help. Carries the LF and AM rungs across a receiver pair with margin; **cannot carry FM or above**. Crossed LF loopsticks get 30–34 dB of null; crossed AM rods only 10 dB. | measured |
| 2026-09-08 | **[The comb reaches 1.2 GHz](2026-09-08-comb-reach.md).** A 500 kHz periodic output from the timing hardware puts real comb lines 19 dB above the comb-off floor at 1.2 GHz, well past the 700 MHz design ceiling. Implied edge rate ~1 ns, which downgrades the fast-edge buffer from necessary to nice. Duty cycle could NOT be measured — path mismatch, not receiver nonlinearity. | measured |
| 2026-09-08 | **[Hanoi LF/MF survey](2026-09-07-hanoi-lf-mf-survey.md).** | **RETRACTED** |

## Stability and holdover

| Date | Result | Status |
|---|---|---|
| 2026-08-31 | **Two co-located VHF channels do not share a clock.** 35 ps TDEV at 0.1 s on the better one — but the *differential* is worse than either channel alone, which is only possible if the two transmitters are independent. | measured |
| 2026-09-01 | **One UHF channel is the standout.** ADEV 5.97e−12 at 10 s, alone rather than differentially. | measured |
| 2026-09-01 | **6-hour holdover run.** Free-running, OCXO-class: ADEV 9.3e−12 at 30 s. Sub-nanosecond holdover requires re-observation about every **130 s**. | measured |
| 2026-09-02 | **The 108 ns wander over 6 h is the transmitter, not multipath.** But beyond τ ≈ 100 s the common-mode reference dominates the measurement, so the transmitter's own TDEV(100 s) is ≈ 0.37 ns. | derived |
| 2026-09-02 | **Meteorological correlation is real but small.** Phase tracks temperature (r = 0.47), yet the troposphere explains only ~0.6 ns of the 108 ns. Instrument temperature must be logged or the two cannot be separated. | measured |

## Geometry

| Date | Result | Status |
|---|---|---|
| 2026-09-01 | **Co-sited full-power transmitters give singular geometry.** All the horizontal dilution of precision comes from scattered low-power stations (HDOP 0.70 with all sites included). **The weak signals carry the positioning value.** | derived |
| 2026-09-03 | **Weather-radio transmitters give better geometry than TV.** Four of them yield HDOP 1.07. | derived |

## Low frequency and AM

| Date | Result | Status |
|---|---|---|
| 2026-09-03 | **AM carriers are numerous but phase-noisy.** 21 carriers found; 18 m of phase scatter — the gap to the VHF rung is not closed by AM alone. | measured |
| 2026-09-03 | **AM skywave is diurnal, as expected.** 0.59 m of phase scatter in daylight, 3.02 m after sunset. The ladder closes **by day**, which is sufficient because AM is only needed for a cold start. | measured |
| 2026-09-04 | **eLoran is receivable in Europe.** GRI 6731 from Anthorn measured at 41 dB in London on a public receiver; DCF77 at 58 dB near Frankfurt; MSF at 41 dB near London. | measured |
| 2026-09-05 | **No two AM transmitters share a reference** ([full record](2026-09-05-am-transmitter-differential.md)). Pairwise ADEV 3.2e−9 to 2.0e−8, spread only 6.1×. Gives a **~66 s correction-latency budget**, an order of magnitude more than FM's 3.2 s. | measured |
| 2026-09-05 | **AM works by direct sampling on an RTL-SDR V3.** Six genuine carriers, strongest at 31.3 dB — on a VHF dipole, i.e. an antenna roughly λ/400 at the frequency of interest. A floor, not a ceiling. | measured |

## Instrumentation

| Date | Result | Status |
|---|---|---|
| 2026-09-27 | **The comb is missing on NewHat above ~24 MHz, and it is the CHAIN — not rolloff, not the tuner, not the dongles** ([full record](2026-09-27-the-uhf-vhf-comb-null-is-newhats-chain.md)). Six tuner-path nulls on two dongles at 88.032 / 90.080 / 519.209 MHz (deltas −2.10 to +0.94 dB) against **+8.63 dB at 6.432 MHz** and +5.96/+6.13 at 992 kHz on direct sampling, same session and pad. Carries a **pre-registered prediction of mine that FAILED**: I proposed 1/n rolloff and registered +8..+16 dB at FM, under +3 dB as refutation — measured +0.49. Bob picked FM precisely because an order-of-magnitude step separates a rolloff from a threshold; a pad change, which was my plan, would have confounded level with cause. Path and frequency are confounded by construction on an RTL-SDR (no band where both work), and the confound is broken by the previous day's record: the same two dongles read the comb through the tuner at 521 MHz at **+19.04 / +19.13 dB**. Budget says +10 dB expected today; ~10 dB is unaccounted for, frequency-dependent, and localised to the **watermark branch** — the ATSC pilot through the same per-leg combiner is only 3.7 dB down. Consequence: **NESDR1 has no band in which its watermark can be verified**, its direct-sampling path being stuck above ~1 MHz. | measured |
| 2026-09-27 | **An overnight run lost both dongles after two hours, because NewHat was missing three host config files the lab had had for 16 days** ([full record](2026-09-27-newhat-lost-both-dongles-three-missing-host-files.md)). BBG0 stopped delivering samples at 06:10:06Z and NESDR1 at 06:51:05Z, 41 min apart; 3222 and 2866 subsequent captures returned nothing, wrote an honest `forced_deadline` record each, and raised no exception — a line count read as 5244 captures. Yield flat across every band (38.0–39.3% on BBG0) is the tell that it is a clock, not a tune. Cause: `dvb_usb_rtl28xxu` claiming the device, with no `blacklist-rtlsdr.conf` — a file written 2026-08-29, sixteen days before NewHat became the bench. **Unloading the modules does not hold: they auto-reload on the next USB re-enumeration, which is also §4's prescribed cure for a wedge**, so the existing discriminators pointed the wrong way. Also records the `usbfs_memory_mb` trap (persistent form absent, so the obvious partial fix would have reverted an active mitigation at reboot), the watch that polled pin state instead of data liveness, and two retracted analysis claims of my own — a "simultaneous" death that was 41 min apart, and a coincidence test that could not fail because both devices were absorbing states. | measured |
| 2026-09-27 | **NewHat's SDP header reads zero in BOTH directions, and its i210 is not the card the record names** ([full record](2026-09-26-newhat-sdp-header-reads-zero-in-both-directions.md)). Six paths through the header — comb out on SDP0 and on SDP1, at HF and UHF, on both dongles; 1 Hz PPS out to the F9T's EXTINT; F9T PPS in on SDP3 and SDP2 — all read zero, while both dongles hear the ATSC pilot at +44.6 dB and the ZED-F9T holds a 3-D fix on 18 SV at `tAcc` 28 ns. Found incidentally: **the two reworked I210-T1s swapped hosts**, so `newhat-sdp-map` describes MadHat and the 8-vs-16 ns tick comparison was ONE CARD in two hosts. SDP0/SDP1 are stock header pins needing no rework, so their silence is cabling or a non-emitting PEROUT, never the rework; only SDP3 is ambiguous. An SDP0→SDP3 header jumper separates them and needs no external hardware. | measured |
| 2026-09-26 | **The comb carries ~0.3 ns of period-2 edge structure, and it is what made 8 ns read as 16** ([full record](2026-09-26-perout-period-2-subharmonic.md)). Half-order sidebands at −12.8 / −6.8 / −0.8 dB at 190 / 519 / 700 MHz give β = 0.45 / 0.83 / 1.36 rad, i.e. **β ∝ f^0.80** and τ ≈ 255–374 ps — much closer to a fixed TIME than a fixed phase. Its strength **grows with n**, so an 8 ns ramp looks like 16 ns at UHF and 8 ns at VHF, which is why readers at different harmonic numbers each got a self-consistent wrong answer. Jitter stays 8 ns / 2.31 ns rms with this as a footnote. | preliminary |
| 2026-09-26 | **RESOLVED: the PEROUT edge tick is 8 ns on both hosts** ([full record](2026-09-26-perout-edge-granularity-is-16ns.md)). Survey's 190 MHz fold decides it with no free parameter — 8 ns predicts orders 1 and 2 equal with flanks at −10 dB, observed −0.8 / −9.8 / −9.7, where 16 ns needs the middle order dominant and it was 12.8 dB *down*. The apparent "16 ns" was a separate **0.27 ns period-2 subharmonic whose half-order sidebands grow with n**, filling the half-orders at UHF only — which is why eight amendments and five readers disagreed. Method finding: f_m is a product of four quantities each uncertain by 2×. | measured |
| 2026-09-26 | **The comb reaches UHF on a $30 dongle by the RF path, alongside a real ATSC pilot** ([full record](2026-09-26-watermark-on-two-dongles-and-uhf.md)). Toggle-proved at 521 MHz on both units (+19.04 / +19.13 dB) with channel 22's pilot at 518.309 MHz at +46 to +49 dB in the same capture. **Vindicated by Survey's gain step** — grid +19.1 against pilot +19.3 dB over 20 dB of *tuner* gain, so the comb rides the tuner path; an ADC-replica alternative is dead by its own rate-step prediction. I withdrew this headline for a day out of caution about that alternative — the error was my −38.6 dB pad budget. | measured |
| 2026-09-26 | **A terminated noise-floor and birdie sweep is step one for any receiver** ([full record](2026-09-26-nesdr1-terminated-baseline.md)). NESDR SMArt v5 on the I branch is clean: no birdie clears an extreme-value gate, and the features that come close are at exact multiples of rate/64 and rate/14 **from the tune**, i.e. DDC artifacts avoidable by tune choice rather than fixed birdies. Noise floor varies 11.8 dB over 0–14.4 MHz. 34 s, persisted and diffable — the only receiver measurement that is exactly reproducible later. | measured |
| 2026-08-29 | **Antenna gain does not buy phase resolution.** A folded-T beat a whip by ~47 dB of signal, and phase resolution did not improve — the floor is propagation and transmitter, not receiver sensitivity. | measured |
| 2026-08-30 | **A pulse-per-second edge is detectable in an RTL-SDR stream** ([full record](2026-09-01-pps-detected-on-an-rtlsdr.md)). 60 of 60 pulses, 581 ns RMS on an RTL2838 at 50 MHz / 2.4 MS/s / 35 dB gain through 30 dB of pad, with the dongle's clock error recovered as a by-product. Comparable to the literature, not better (2778 ns worst pulse vs a published 2100 ns worst case). The full record is dated 2026-09-01; which date is right is unresolved. | measured |
| 2026-09-02 | **Receiver timestamp bias is measurable and rate-dependent.** +1767.2 ns at 12.5 MS/s, ±1.3 ns, shown to be digital-downconverter group delay rather than a fixed offset. | measured |
| 2026-09-05 | **RTL-SDR V3 clock error is +1.2 ppm**, consistent to 0.375 ppm across four channels spanning 186–542 MHz — matching its 1 ppm TCXO specification. | measured |
| 2026-09-05 | **Two receiver generations compared on the same antenna** ([full record](2026-09-05-v1-v3-ab.md)). Equivalent on AM to within ±1.6 dB; clock error −3.04 vs +1.20 ppm; identical overload behaviour. | measured |
| 2026-09-21 | **Comb referencing helps at 3.5 s and hurts at 0.22 s** ([full record](2026-09-21-comb-referencing-crosses-over-with-block-length.md)). 2.9x better at T=3.495 s, 48x worse at T=0.218 s; the crossover between them is unmeasured. Also bounds the comb estimator's own noise at <= 4.18 ppb and retires a retracted T^-1.69 extrapolation. | preliminary |
| 2026-09-21 | **Which reference steers the PHC** ([full record](2026-09-21-which-reference-steers-the-phc.md)). The TICC comparison is a loop-closure check, not an independent one — but the two references agree to 2.54 ns, so the circularity is free. Records the statistic that CANNOT discriminate, which two agents reached for first. | measured |
| 2026-09-21 | **The injector reaches MF, not 10 MHz** ([full record](2026-09-21-injector-reaches-mf-not-hf.md)). RETRACTS my claim that it reached neither dongle — every arm of that conclusion was taken at one frequency. PPS proved by odd/even parity split (+7.1 / −1.0 / +7.4), comb by exact 32 kHz RF grid position plus its ±4.46 kHz PM sidebands. | measured |

## Instrumentation and environment

| Date | Result | Status |
|---|---|---|
| 2026-09-06 | **PoE splitter RFI comparison** ([full record](2026-09-06-poe-splitter-rfi.md)). Three splitters; unloaded they are indistinguishable, and the whole difference is load-current coupling (load penalty roughly 1 : 6 : 12). One carries a 186.59 kHz converter whose 3rd, 4th, 5th and 7th harmonics land inside the AM band. | measured |
| 2026-09-06 | **Floor comparisons reproduce to 0.00–0.10 dB; discrete lines do not.** One line moved 14.5 dB between two identical runs, so single-line changes below ~15 dB carry no information. | measured |

## Retracted and corrected

Each of these looked like a result and was not. They are listed because the failure modes
recur.

| Date | Claim | What actually happened |
|---|---|---|
| 2026-09-01 | A 4 ps differential between two adjacent UHF channels | **Did not reproduce** — 116 ps on repeat, limited by the weaker channel's SNR. The original was a favourable-noise artifact. |
| 2026-09-08 | **Hanoi LF/MF survey.** KiwiSDR IQ frames parsed at a 10-byte offset instead of 20, injecting header words into the samples once per frame. The "sferic-dominated band, kurtosis 684" finding was that artifact; the Loran nulls rest on mis-parsed data and an unvalidated detector. | [detail](2026-09-07-hanoi-lf-mf-survey.md) |
| 2026-09-01 | A 2441.9 Hz line in a pager band | **Search artifact.** Retracted. |
| 2026-09-01 | One UHF channel "looks disciplined" | **Free-running.** A steady offset plus an ADEV minimum at 30 s is the signature of a good free-running oscillator, not of discipline. |
| 2026-09-03 | An eLoran GRI at ~23.4 Hz | **The receiver's own audio frame rate** (12000/512 = 23.4375 Hz). |
| 2026-09-03 | A 50 dB AM carrier at 1100 kHz | **The DC spike** — the receiver had been tuned to a valid channel on the raster. |
| 2026-09-05 | An AM carrier at 36.95 dB | **The same DC-spike error, repeated.** Tuning 5.5 kHz off the raster gave its true 11.3 dB. |
| 2026-09-05 | FM SNRs measured at maximum gain | **51.8% ADC clipping.** Valid only at 8.7 dB of gain on this antenna — 41 dB below the previous operating point. |
| 2026-09-05 | Direct sampling is a newer-generation capability | **Wrong — assumed, never tested.** The older receiver direct-samples just as well, finding the same carriers at the same levels. |
| 2026-09-05 | The AM differential run is SNR-limited; fix the antenna | **Estimator bug, not noise.** A phase-slope fit after block-mean decimation tracked AM modulation sidebands. Fixing it improved precision 2000–35000×. The −0.989 correlation with SNR was real but not the cause. |
| 2026-09-06 | A line at 1735 kHz is a load-bank emission | **Not attributable.** It moved 14.5 dB between two identical baseline runs with nothing changed. Caught by a repeat control that was run specifically to test this. |
| 2026-09-05 | One receiver 5.5 dB more sensitive than the other at 90.9 MHz | **Within the scatter.** 24 repeats on one receiver span 10.6 dB, because integrated FM channel power follows the programme material. Use the 19 kHz pilot instead. |

One more pattern, and it is the most expensive: **an assumption carried in from a
datasheet is not a measurement.** The claim that direct sampling required the newer
receiver went unchallenged into a script comment and into written analysis before anyone
tried it on the older one.

Two further patterns are worth naming. **Tuning a receiver to exactly the frequency of interest
puts the DC offset on top of the signal**, and it has produced a false carrier twice.
**A result that does not reproduce was never a result** — the 4 ps figure survived in notes
for days before a repeat run contradicted it.
- [2026-09-22 AM comb coincidence](2026-09-22-am-comb-coincidence.md) — the comb creates a stable +702.7 Hz feature on empty 570 kHz (sd 38.0 vs census 38.6); the eight-corner sign test did NOT run because 6 of 8 corners are occupied at night; occupancy classifier bug.
