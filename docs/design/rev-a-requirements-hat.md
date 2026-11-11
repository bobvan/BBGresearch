# Rev A requirements checklist: the HAT

**Hardy, 2026-11-03. Status: REVIEWED** (the lead, Caleb and Survey, 2026-11-03; their changes folded). Step 1 of `rev-a-five-board-build-plan.md`. This is the flat
list that the schematic and layout reviews check against. The reasoning, measurements and history live in the items
cited; this page only restates what the board must do.

**Types:** **MUST** = fitted and required; **DNP** = footprint required, part optional; **TEST** = a bring-up or
acceptance check the design must make possible; **SW** = software that must exist before power-on (the lead's).
**Sources:** "H*n*" = `hat-and-injector-architecture.md` HAT item *n*; "IF" = `rev-a-interface-v1.md`; "BO" =
`board-outline-and-enclosure.md`; "TP" = `test-points-and-bodge-provisions.md`.

## NIC and PCIe

| ID | type | requirement | source |
|---|---|---|---|
| H-NIC-1 | MUST | Intel i210, flashless, booting from iNVM (NVM_SO pull-up). The i211-AT reference schematic serves as the i210 reference; re-read the i210 datasheet before fab | H1 |
| H-NIC-2 | MUST | **iNVM must leave 0x29.15 (`en_pin_pcie_func_dis`) and 0x29.13 (`nvm_alt_aux_pwr_en`) at 0b.** The iNVM locks out after programming, so the image is reviewed before it is written | H1, H3 |
| H-NIC-3 | MUST | A per-board **MAC address plan**: an iNVM word, or a host-side assignment that igb accepts. ⚠ Open risk [A]; resolve before the schematic freeze | build plan |
| H-NIC-4 | MUST | PCIe x1 from the Pi 5 FFC, 100 Ω differential, short, locking connector, HAT rigidly stood off, nothing packed against the FFC | H9 |
| H-NIC-5 | MUST | MDI to a PoE-capable magjack (802.3at pairs) | H7 |
| H-NIC-6 | MUST | **Strap pins SDP1 (PCIe_DIS) and SDP3 (AUX_PWR):** nothing drives them at reset. In particular, no GNSS output and no externally driven signal reaches SDP3 at power-up, and their pull-downs are safe only under H-NIC-2 | H3, H6 |
| H-NIC-7 | TEST | u.FL at each SDP, at the driver, ahead of the pad (scope-able coax ground) | TP |

## PHC oscillator and thermal island

| ID | type | requirement | source |
|---|---|---|---|
| H-OSC-1 | MUST | 25.000 MHz **TCXO** on XTAL_IN, nominal (not parked off nominal), stock tolerance acceptable, **analog-compensated preferred**: a DCTCXO's update step must be ≪ 0.36 ppb and shown | H2 |
| H-OSC-2 | MUST | Design column τ_L 60 s: step ≤ 0.36 ppb, ramp ≤ 10 ppb/h, σ_y ≤ 1.7e-10 at τ_L, ≤ 1 °C/h at the part; σ_y ≤ 3e-10 over 30–300 s as the steady-capture check. Record the chosen part's dF/dT and compensation step | H2 (10-19 spec) |
| H-OSC-3 | MUST | Its own low-noise LDO, from a rail that does not carry the USB/SDR load; decoupled at the pin | H2 |
| H-OSC-4 | MUST | **Thermal island:** TCXO + TMP117 (I²C 0x48) + heater on one node, bridged by a copper slab or a shield-can frame; isolated top-layer pour joined by a neck; routed slots in the FR4; still-air cover; top side, away from the Pi SoC, the exhaust, the dongles and the DC/DC; out of the fan's airflow | H2, BO island §1–3 |
| H-OSC-5 | DNP | PWM heater on the island (GPIO12, default off) | H2, BO req 2 |
| H-OSC-6 | DNP | Second TMP117 (0x49) just outside the slots | BO island §2 |
| H-OSC-7 | DNP | REF_25M copy buffer → coax (Si5351 reference) | H2, IF §2 |
| H-OSC-8 | TEST | u.FL (or a ground-referenced pad) on the oscillator output | TP |
| H-OSC-9 | TEST | Island verification: heater step against sensor lag; gradient through the neck; frequency against island temperature; load steps (one core, all cores, and at HOLDOVER entry) scored in CALIBRATING against the column; fan toggled as the constructed failure | H2, BO island §4 |

## SDP0 (PPS) branches: gates, matched delays, EXTINT, PPS OUT

| ID | type | requirement | source |
|---|---|---|---|
| H-PPS-1 | MUST | SDP0 → **Schmitt input stage** → three branches: INJ (coax PPS), EXTINT, PPS OUT | H6, H11 |
| H-PPS-2 | MUST | **One 2-input gate per branch, all in one multi-gate package; one driver per branch, all in one package or the same part; the same series termination** (33–47 Ω). A branch that needs no gating still gets the gate | H11 |
| H-PPS-3 | MUST | Gating and pulse shaping act **only through a gate input that is static at the rising edge**. Nothing re-times the leading edge | H11 |
| H-PPS-4 | MUST | Weak pull-down on each SDP→gate input; the internal enable (PPS_INT_EN, GPIO20) is pulled LOW and raised only after `establish()` | H3, IF §5 |
| H-PPS-5 | MUST | Off = **driven low**, never tri-state | H3 |
| H-PPS-6 | MUST | **EXTINT:** its own CMOS buffer into the CMOS input alone (no DC load), from **the GNSS module's own 3.3 V rail**; a short trace, series-terminated; a u.FL test point at the EXTINT pin | H6 |
| H-PPS-7 | DNP | EXTINT physical delay match: driver → u.FL – 0 Ω – u.FL → EXTINT pad. Default 0 Ω fitted, with the ≤ 1 ns offset on the calibration sheet | H11 |
| H-PPS-8 | MUST | **PPS-out gate:** a retriggerable timeout (1–2 s, near 2 s) fed by HEARTBEAT (GPIO6); a D-FF (D = timeout, CLK = SDP0 falling edge, CLR_N = timeout AND KILL_N AND a power-on RC); FF Q ANDed with SDP0 in the matched gate package; its own 50 Ω driver; u.FL → SMA bulkhead | H10 |
| H-PPS-9 | MUST | KILL_N (GPIO16) externally pulled to **clear**; GATE_Q to GPIO7; no static level on any GPIO can open the gate | H10, IF §5 |
| H-PPS-10 | DNP | Front-panel LED following GATE_Q; a tail-only pulse-width one-shot | H10 |
| H-PPS-11 | MUST | The PEROUT buffers run from **their own LDO**, decoupled locally, off the dongles' rail; return currents kept off the dongles' ground path | injector req 7 |
| H-PPS-12 | TEST | **Matched delay:** all three reference planes (EXTINT pad CMOS; PPS OUT SMA into 50 Ω; the injection node as a group delay) within ≤ 0.5 ns, once per design at two temperatures, loaded and unloaded; PPS OUT − EXTINT per board | H11 |
| H-PPS-13 | TEST | **EXTINT integrity:** TM2 count +1 on ≥ 99.9 % of seconds; falling edge at **±500 ms, either sign** (MEASURED: the F9T reports +500, MadHat's X20P −500, both our pulse; as first written a correct F9T board would have failed); no −8 ns population; unchanged with the injector disconnected; no glitch-delay correction needed | H6, Caleb's review |
| H-PPS-16 | TEST | **TP1 → EXTINT crosstalk** (Caleb, from NewHat's week; the mechanism measured by the lead on 11-06, see H-GNSS-4). Run it with TP1's fall deliberately placed in SDP0's HIGH half (the worst case), not only at the operating width: at commissioning, set TP1 to a distinctive length (e.g. 100 ms, RAM layer) and require **zero TM2 edge pairs of that width over ≥ 1 h**, with the injector connected and the comb on. Also require EXTINT phase to **track the PHC against an independent reference** (NTP, or the H-SW-7 witness) within a few ms, never pinned to a constant while the PHC moves | Caleb's review |
| H-PPS-14 | TEST | **EXTINT level:** HIGH at the test point ≥ 0.8 × module VCC + 0.3 V | H6 |
| H-PPS-15 | TEST | **PPS-out gate fires:** closed through boot, a GPIO at its default, floating or driven high, bbgld SIGSTOP or crash, and a kernel hang; at most one pulse leaks after the heartbeat stops; enables only between pulses; KILL_N clears at once | H10 |

## SDP1 (comb): comb gate, divider bank, readback

| ID | type | requirement | source |
|---|---|---|---|
| H-COMB-1 | MUST | SDP1 → Schmitt → **comb gate in its own package**: the same gate type and driver part as the SDP0 set, from the same reel and lot, placed adjacent; its own decoupling | H11 (Bob's decision) |
| H-COMB-2 | MUST | Comb gate: an FF latches COMB_GATE_REQ (GPIO21, pulled low) on the comb's **falling** edge; Q to GPIO22; off = driven low; settles within one comb period | H11 |
| H-COMB-3 | MUST | **Divider bank:** synchronous logic clocked by the SDP edge itself (counters or a small CPLD), **never an MCU**. Arm B: COMB = SDP1 at 32 kHz; LF_COMB = **both-edge ÷5** = 6.4 kHz; counters reset synchronously on the PPS. Arm A footprints: SDP1 at 800 kHz; ADC_CLK = SDP1; COMB ÷25; LF_COMB ÷125 | H4, IF §2 |
| H-COMB-4 | MUST | LF_COMB output enable (GPIO23, pulled low = driven low). Divider outputs pass through the same final gate type (open, D) | LF item 4, H11 |
| H-COMB-5 | MUST | **Comb readback:** SDP1 ÷32000 → SDP3 (EXTTS1), counter reset on the PPS edge, so it measures the comb epoch. 0 Ω alternative: the external cross-connect u.FL to SDP3, exclusive per build | H5, IF §6 |
| H-COMB-6 | TEST | **Comb-gate coupling:** EXTINT and PPS OUT delay, comb on vs off, ≤ 50 ps | H11 (the lead) |
| H-COMB-7 | TEST | Comb-gate isolation off ≥ 50 dB at MF/HF (UHF stated); impedance change between states measured; `combverify` proves "off" | H11 (Survey, Caleb) |
| H-COMB-8 | TEST | Record the gate and driver parts (and lot) beside every δ measurement; re-measure δ once per design at the injection node; δ stable with temperature | H3, H11 |

## GNSS

| ID | type | requirement | source |
|---|---|---|---|
| H-GNSS-1 | DNP | ZED-F9T-class **timing** module footprint on all five; fitted on 2–3 (D5). Record the firmware version beside results | H6, build plan D5 |
| H-GNSS-2 | MUST | **UART1 → Pi UART0 (GPIO14/15): timing messages only** (TIM-TM2, NAV-TIMEUTC). **UART2 → Pi UART2 (GPIO4/5): bulk** (RAWX). Module USB is not the timing path | H6, IF §5 |
| H-GNSS-3 | MUST | TIMEPULSE (TP1) → SDP2 only; **no LED or other load on it**; fan-out from pad 53 with ground stitching between TIMEPULSE and EXTINT from the first via; **pad 52 (EXTINT2) left open**; TP2 (pad 54) disabled and unrouted or tied off | H6 |
| H-GNSS-4 | MUST | Never bundle, twist or run in parallel any pulse output with EXTINT; each timing signal is its own controlled trace with its own return. **The mechanism is now MEASURED** (the lead, 11-06, NewHat): TP1's falling edge, coupled while our EXTINT is HIGH, adds a later rising edge that TM2 reports instead of ours | H6 |
| H-GNSS-8 | MUST | **TP1's width is a documented configuration setting, never a default**, chosen so its **falling edge lands in SDP0's LOW half**: > 500 ms, e.g. **700 ms**, which removed every stray on NewHat. That is defense in depth beside H-GNSS-3/4. The H-SW-7 witness's declared pulse width must equal it. bbgld writes it at every start (RULE 2) and records it in the operating point | the lead, 11-06 |
| H-GNSS-5 | MUST | **VCC load switch** (GPIO17, pulled **ON**) and **RESET_N** (GPIO18, pulled to run); restarts are commanded and logged. A V_BCKP switch is open: footprint it (DNP) | H6a |
| H-GNSS-6 | MUST | Active-antenna bias supply with current limit, SMA (u.FL alternative); V_BCKP supercap or cell [A: bias circuit per the integration manual] | H6, build plan |
| H-GNSS-7 | TEST | **Latency classes:** SIGSTOP the reader for 2 × SHED; zero lost EXTTS events and zero rcvTow jumps; kernel EXTTS queue depth ≥ 60 s at 1 Hz verified | H6 |
| H-GNSS-9 | MUST | **Survive a common-mode GNSS event: no GNSS-derived witness may veto or confirm a GNSS phase move.** ~~MEASURED case (FoB0/MadHat, 2026-11-08, Caleb + the lead): the X20P and the GNSSDO+, on one antenna through the UFO1 splitter, **moved ~+32 µs together**. accEst rose to 1060 ns and then recovered to 80 ns at the offset phase, and flags stayed 0xf5. Three PN511 stations and NewHat showed no move. Cause open. So TM2, the TP1 → SDP2 witness (H-SW-7) and a second receiver sharing the antenna all agree with a wrong solution; only the broadcast arms vetoed.~~ *Corrected the same day (the lead): the 11-08 event is UNDER INVESTIGATION, not evidence for this row.* The Mosaic-T's own SBF shows its clock steady to 44 ps and no RF disturbance, so GNSS may not have moved at all. What the two observations share is **MadHat's PHC and its SDP pins**, and PN511 may simply not have seen a PHC move. This waits on Caleb's comb-to-PPS check. *Final (Caleb's PN511 analysis, confirmed by the lead, 2026-11-08) [M]:* **GNSS was right.** MadHat's i210 XO pulsed ~50 ppb during HOLDOVER and the PHC drifted ~31 µs. So the case stays struck: it was not a GNSS event. The real finding is H-SW-10. **The rule stands on its own reasoning [D], not on that event:** a fault common to one antenna path moves every receiver on it together, and each GNSS-derived witness (TM2, the TP1 → SDP2 witness of H-SW-7, a second receiver on the same antenna) then agrees with it. Only an arm on an independent RF path can vote against it. Board consequences: (a) the SoOP/watermark RF inputs share **no antenna, splitter, LNA or bias feed** with the GNSS input; (b) a second GNSS receiver counts as an independent witness only on its own antenna, so none on rev A does; (c) the board adds nothing that turns a GNSS-path fault into a broadcast-path one. The software half is bbgld's cross-check, which waits for a resolving arm (main 37c8fcd) | the lead's 11-08 notices (the event is under investigation) |

## Power

| ID | type | requirement | source |
|---|---|---|---|
| H-PWR-1 | DNP | **PoE+ 802.3at class 4 PD** + isolated DC/DC (footprints on all five; fitted on 2, D6) | H7, build plan D6 |
| H-PWR-2 | MUST | 12 V DC input through a P-FET ideal diode (fitted where PoE is not) | H7 |
| H-PWR-3 | MUST | **5.15 V** to Pi pins 2 + 4 (the Pi browns out at 4.79 V) | H7 |
| H-PWR-4 | MUST | **Every switching converter has an external SYNC pin, clocked from a crystal-derived frequency: the TCXO copy ÷ N** (Survey). A fixed frequency alone cannot keep harmonics clear at VHF/UHF: at ~2.2 MHz the 74th harmonic is 162.8 MHz, 250 kHz from NOAA, and a ±5 % tolerance smears it ±8 MHz across NOAA, airband and VHF TV. Synced, the harmonics sit on a known exact k·(25 MHz / N) grid, and **a predictable spur is maskable where a wandering one is not** (the +300.664 kHz RTL spur lesson).<br>- Pick N so the fundamental is clear of AM (530–1700 kHz) and LF (≤ 18–300 kHz); ~~the grid avoids the arm list in H-PWR-4a~~ *(clarified 2026-11-03, Survey: a ~2.3 MHz grid always has lines inside the wide bands)* grid lines sit **≥ ~10 kHz from every NARROWBAND arm frequency** in H-PWR-4a (each TV pilot at edge + 309.441 kHz, each NOAA channel, ~~GYY~~ the 120.625 MHz carrier, the WWV/CHU carriers, WWVB, the Navy VLF carriers; the 10 kHz is a placeholder, to be tied to each arm's search window, e.g. ±3 kHz for the pilot search), while **inside the WIDE bands (FM, airband, the TV channels) lines are accepted and masked**, which works because their frequencies are known exactly; harmonics stay a few hundred kHz from the dongles' **28.8 MHz** crystal and the **25 MHz** TCXO (the f_sb lesson); and the grid is not a multiple of the comb's 32 kHz [D]. Record the grid.<br>- Take SYNC from the buffered REF_25M copy (H-OSC-7, fitted for this), never from the TCXO pin directly. No spread-spectrum mode | H7, LF item 7, Survey's review |
| H-PWR-4a | MUST | **The keep-out list (Survey, 11-03):**<br>- LF: NPM 21.4, NAA 24.0, NLK 24.8, NML 25.2, NAU 40.75, WWVB 60.000 kHz; Loran 90–110 kHz.<br>- MF/HF: AM 530–1700 kHz; WWV 2.5/5/10/15/20/25 MHz (WWVH 2.5–15); CHU 3.330 / 7.850 / 14.670 MHz as candidate arms.<br>- VHF: FM 88–108 (the 19 kHz pilot arm); VOR 108–118; airband 118–137 (~~GYY~~ the 120.625 MHz carrier; *label corrected 2026-11-04, Survey: GYY is 134.575*); NOAA 162.400–162.550; TV pilots ch7–13 (174–216; ch9/ch10 locked).<br>- UHF: TV pilots ch14–36 (470–608 MHz) | Survey's review |
| H-PWR-5 | MUST | +5V_RAW to the ribbon, filtered | IF §3 |
| H-PWR-6 | MUST | INA226 power monitor (0x40) | H-diagram |
| H-PWR-7 | MUST | The Pi's 5 A signalling (`PSU_MAX_CURRENT` / `usb_max_current_enable`) handled by firmware config or the HAT+ EEPROM [A]. **Load data point (the lead, NewHat at FoB1, 2026-11-11) [M]:** a Pi 5 with **three RTL-SDRs** (NESDR1, NESDR2, BBG0, all USB 2.0 HS) **plus an EVK-F9T** on USB shows `throttled 0x0` since boot and EXT5V 5.14 V, with no over-current and no USB resets in dmesg. That is the rev A dongle count with margin, on the bench supply; the HAT's own 5.15 V rail must match it under the same load | H7, the lead's 11-11 notice |
| H-PWR-8 | DNP | Switchable VBUS for wedged dongles (a small hub), unless Pi 5 per-port switching is proven [A, open]. *2026-11-11:* NewHat's network is now wired eth0 (the USB Wi-Fi is removed), so a per-port VBUS test there can no longer strand the host. It is the first host where that test is safe to run remotely, with the lead's go and the radio locks | H7, the lead's 11-11 notice |

## Other on-board parts

| ID | type | requirement | source |
|---|---|---|---|
| H-MISC-1 | MUST | DS3231-class RTC (0x68) with backup. bbgld re-seeds the PHC; the RTC serves the system clock | H8 |
| H-MISC-2 | MUST | HAT+ ID EEPROM on I2C0 (GPIO0/1) only | IF §4 |
| H-MISC-3 | DNP | STATUS_LED on GPIO26 following the health key | H6, node storage |
| H-MISC-4 | MUST | All enables pulled to their safe state externally (table in IF §5) | IF §5 |

## Mechanical

| ID | type | requirement | source |
|---|---|---|---|
| H-MECH-1 | MUST | Outline **89 × 56 mm** (D8; 85 mm if Bob decides); Pi mounting holes Ø2.7 mm at 3.5 mm, 58 × 49 mm; a fifth support post near the magjack | H9 |
| H-MECH-2 | MUST | **Components on the top side only** (Bob); shield cans on top | LF item 6 |
| H-MECH-3 | MUST | Vent cut-out over the Pi cooler, **placed first**; ~18 mm standoff [A] | H9 |
| H-MECH-4 | MUST | The fan runs at a **fixed duty set at boot** (config, not runtime sysfs), sized so that no thermal trip is reached; fan state logged | H2, H9, BO |
| H-MECH-5 | MUST | **No antenna coax may load a dongle's USB plug.** Each dongle is held mechanically (a clamp, cradle or tie point on the enclosure or the injector's mounting), and its antenna coax is strain-relieved before it reaches the dongle's SMA. Then handling a cable at the enclosure cannot flex the dongle in its socket. Prompt [A]: TimeHat's BBG1 dropped off USB 4× while Bob moved only its coax (2026-11-10), a burst shaped like intermittent plug contact (Survey's read). **A second drop (Survey, 2026-11-11 02:12–02:13Z, ±1 min) [M timing, A cause]:** BBG1 returned "failed with -4" (no device) for two airband-scan cycles, then re-enumerated and recovered by itself. Bob was at the bench refitting a 50 Ω load on the *horizontal* dipole's spare feed, **not BBG1's own coax or USB**. So nearby handling was enough, which favors a marginal mechanical connection over static on BBG1's own port. **The full count (TimeHat kernel log, read by Hardy 2026-11-11) [M]:** 18 disconnects of `usb 3-1` in four clusters in 48 h: 22:59–23:00Z and 23:44Z on 11-10, then 02:12Z and 02:19–02:21Z on 11-11. All fit bench sessions [A]. The ESD half of the first event is I-LEG-10 | Survey's 11-10 notices |

## Node and OS requirements (not board parts; listed so rev A arrives with them)

| ID | type | requirement | source |
|---|---|---|---|
| H-SW-1 | SW | `establish()` at boot, inside bbgld in STARTING: coarse PHC from REALTIME → arm SDP0 → fine-step from TM2 → arm SDP1 (step first, then arm the frequency-mode comb); sets every DSA, the comb gate ON and the gate enables; returns its dict. **PPS_INT_EN (GPIO20) goes high only after `establish()` returns.** A **cold-start warm-up**: no phase-move adoption until the arms or the TP1 witness (H-SW-7) have observed for ~120 s (the lead: on 11-03 02:52Z a NewHat restart adopted a +10 ms run unverified in exactly that window) | H6 (node boot), H11, the lead's review |
| H-SW-2 | SW | PPS-out gate contract: a 1 Hz gate thread toggling only on fresh evidence; `may_export_pps()`; `do_step()` asserts KILL_N and waits for GATE_Q low first; defaults {LOCKED}, abs(bias) + 3σ ≤ 100 ns, 60 s qualification | H10 |
| H-SW-3 | SW | Comb gate: switched only between captures, at a fixed recorded offset clear of :000/:500, in whole-second blocks; Q, request and PHC time in every sidecar | H11 |
| H-SW-4 | SW | bbgld checks fall − rise = 500 ms every second, **either sign** (the F9T reads +500 ms, MadHat's X20P −500 ms); probes the PHC itself (`clock_gettime` on /dev/ptp0, PCIe link-loss line); detects its own tick stall; `mlockall`. ⚠ **The shape check is not sufficient on its own** (the lead, 11-03): 1,542 of 1,612 of NewHat's TP1-coupled +10 ms strays had our exact shape to 0.5 µs. Routing TP1 apart (H-GNSS-3/4) removes the coupling at its source, and H-SW-7 is the witness | H5, H6, the lead's review |
| H-SW-7 | SW | **TP1 phase witness for EXTINT** (the lead, 11-03). TIMEPULSE → SDP2 EXTTS (H-GNSS-3) gives an **absolute** PHC-vs-GNSS phase, independent of TM2 and of the EXTINT input: 8 ns quantized, no integer ambiguity within a second, no KF in the loop. Any EXTINT phase move must agree with it. That vetoes the +10 ms strays and confirms an honest step; the signet arms (15.625 µs cell, integer from the KF) can do neither. EXTTS on SDP2 needs **extts_polarity both** and a declared pulse width equal to TP1's configured length (the ts2phc pulsewidth trap). NTP-vs-REALTIME stays the receiver-independent fallback | H6, the lead's review |
| H-SW-10 | SW | **A PHC phase step leaves the comb behind, so every step is followed by re-establishing SDP1, or is forbidden while comb-referenced arms are in use.** ~~MEASURED (MadHat i210, 2026-11-08, Caleb + the lead): bbgld's re-acquire STEP (`ADJ_SETOFFSET`, ~24 µs) moved SYSTIM. SDP0's target-time PPS and SDP2's EXTTS followed it. The frequency-mode PEROUT on SDP1 kept running **unre-phased**, so the comb stayed ~31 µs off SYSTIM afterwards, silently. This is a different failure from 09-28, where `clock_settime` *killed* the comb. A step can therefore kill the comb or displace it, and neither errors.~~ *Corrected the same day (the lead) [M]: there was **no step** on 11-08, and the comb did not split from SYSTIM.* The 17:03 re-acquire was a **frequency slew**: +16.1 ppm for 1 s, then +8.3, tapering, integrating +34.0 µs. No `PHC STEPPED` line was logged, and `do_step` always writes one. A slew carries the comb with SYSTIM. The "~31 µs offset" was exactly 2 × 15,625 ns of pn511 unwrap taking the wrong branch (ch24 −2.000 cells, ch33 −2.003). **The rule stands on the 09-28 evidence** (Survey: a `clock_settime` step killed the frequency-mode comb while SDP0 kept pulsing, sysfs still `2 1`), and bbgld's `do_step` already re-establishes after a step. **What survives from 11-08 [M/D]:** an arm whose integer comes from tracking between sessions cannot follow a slew larger than half a cell (7.8 µs at 32 kHz) between two sessions. So a fast re-acquire slew is a comb-epoch event for those arms too, and it must be marked like a step. Same family as CLAUDE.md's wrapped-arm rows. So `do_step()` (H-SW-2) ends by re-arming SDP1 in the step-then-arm order of H-SW-1, proves the comb from the RF (RULE 1), and marks the comb epoch as changed in every arm's record. Comb-referenced arms are invalid across the step until that proof passes. **This is not the periodic re-arm RULE 2 forbids:** it is once per step, and a step is already a logged discontinuity. Open, recorded only: what pulled the XO ~50 ppb at 16:36–16:38Z, bigger and slower than the 10-15 fan cycling. Bob: the lab was unoccupied at 10:34 CST. A pull of that size is what H-OSC-2's step spec (≤ 0.36 ppb) exists to exclude [D]. It was measured on today's I210-T1 card XO, not on the HAT's TCXO | 09-28 clock_settime (Survey); the lead's 11-08 notices, the last correcting the earlier |
| H-SW-5 | SW | OS image: 4 GB Pi 5 (D9, decided 2026-11-07); `cgroup_disable=memory` removed and PSI on, with a fired `MemoryMax` test; zram or no swap, never SD swap; a persistent, capped journal; hardware watchdog timeout above the worst SD stall. **UART0 (GPIO14/15) carries the GNSS timing port, so no serial console and no getty on it:** no `console=serial0`/`ttyAMA0` on the cmdline, `uart0_console` left off (Pi 5 default; README), and `serial-getty@ttyAMA0` disabled. A kernel console there writes into the receiver's input | node memory, node boot, the lead's review |
| H-SW-6 | SW | Storage: **design backward from an SD write budget of 0.2 MB/s sustained, all writers together** (spool, logs, journald, contobs, swap; Bob, 2026-11-06, `sd-write-budget.md`). So **the capture spool does not go to the SD card**: decode from a RAM spool and write only kept captures. ~~A RAM spool sets the Pi's memory size, not only H-SW-5's ≥ 4 GB floor: the lead's sizing has 8 GB holding a 30 s cadence at a 600 s TTL, and 2 GB not; both hold at 120 s.~~ *Corrected 2026-11-06 (the lead): 120 s was the spool TTL, not the cadence.* The spool's working set is capture rate × TTL, so a 30 s cadence with a 120 s TTL is ~180 MB and fits even 2 GB; only the 600 s TTL needed 8 GB. Decode takes seconds, so the TTL can be short and **cadence does not force RAM size**. RAM size is build-plan D9: ~~4 GB default, pending Bob~~ **DECIDED 4 GB, with a RAM spool in bbgld (Bob, 2026-11-07, via the lead)**. **Spend CPU to save writes** (Bob, 2026-11-07, `sd-write-budget.md`): cores run 1–16 % busy on both hosts, and the load average is tasks blocked on the card, so demodulate in real time and write the observation, not the IQ (application-level reduction beats stream compression). Raw IQ moves between processes through shared memory, never through files on the card. The board assumes CPU is cheap and storage writes are scarce. *Live on NewHat (the lead, deploy/2026-11-07a, 01:53:48Z) [M]:* RAM spool on `/dev/shm`, capped at 256 MB, ran 172–220 MB. Total SD writes fell from ~420 to **65 kB/s**, a third of the budget. The radio worker fell from 367 to 0.6 kB/s. journald (24 kB/s) is now the largest SD writer, so the capped journal is next if the budget tightens. The tmpfs cap counts against the 4 GB of RAM. *Both hosts (the lead, deploy/2026-11-07b, ~03:05Z, 240 s cadence) [M]:* SD writes 64 kB/s (NewHat) and 74 kB/s (MadHat). The spool averaged 40 MB on NewHat but **peaked at 208 MB on MadHat when pn511, watermark and survey captures landed in the same slot**, tripping the 230 MB defer gate once. **Size the spool from the coincident-slot peak (~210–260 MB), not the average.** A USB SSD is not ruled out long-term, but it is not the rev A default (it costs a port and hardware); never the PCIe lane, which the i210 uses. An endurance-rated card for the OS and logs, not assumed to fix latency. A self-stop raises a health key. Measured basis: the same 2020 consumer card queued ~12 s per write at 1.9 MB/s and 2.5 s at 0.42 MB/s (NewHat), and hung `mmc_rescan` > 120 s (the lead, 2026-11-06) | node storage, `sd-write-budget.md` |
| H-SW-8 | SW | **One owner per I²C device:** the TCA9535 (0x20) through the kernel `gpio-pca953x` driver (a gpiochip) **or** raw I²C from bbgld, never both; the DS3231 (0x68) to the kernel RTC driver; INA226 and TMP117 to hwmon | the lead's review |
| H-SW-9 | TEST | **GPIO state when bbgld exits or crashes [A]:** whether released lines fall back to the external pulls or keep their last driven value depends on libgpiod and the RP1 driver. The safe-state table (IF §5) assumes reset, not crash. KILL_N and the PPS-out gate are covered by the heartbeat; COMB_GATE_REQ, LF_COMB_EN and PPS_INT_EN are not. Fire it: SIGKILL bbgld with each line driven high, then read the pins | the lead's review |

## Open, needs a decision or a datasheet read before the schematic freezes

H-NIC-3 (the MAC plan), H-OSC-1 (the TCXO part), the PPS-out timeout part (74LVC1G123 vs TPS3431), the gate and driver
families (skew specified), H-GNSS-6 (the antenna bias circuit), H-PWR-1/4 (the PD and converter parts and their
frequencies), H-PWR-7/8, the IF §5 GPIO checks, and D1–D8 in the build plan.
