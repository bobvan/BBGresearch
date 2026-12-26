# HAT + injector board: block diagrams and the interface between them

**Hardy, 2026-10-07.** Assignment 5, first part. This sets the **architecture and the interface spec** for the two
prototype boards **before any KiCad**, so the partition can be reviewed while it is still cheap to change.

It rests on four documents:
- the decisions recorded in `hardware-record-review.md` (i210; an injector board plus a HAT in the physical form of the
  Time Appliances TimeHAT; LF SDR = TIA plus ADC);
- the PoC-derived requirements in `poc-clock-review-for-hardware.md`;
- the LF clocking question in `lf-sdr-poc-tests.md`, where the board carries **both** arms;
- the field requirements in `board-outline-and-enclosure.md`.

Confidence marks: **[M]** measured (in the record), **[DS]** datasheet, **[D]** derived, **[A]** assumed.
**Nothing here is frozen.**

> **2026-10-12, DECIDED for the October boards (Bob): the i210 is the watermark generator (A0).** Bob: *"We have a lot
> of experience with watermark generation coming from i210 and zero experience with ClockMatrix."* A ClockMatrix design
> (A2) would first need at least one ClockMatrix bench clock, as the charter defines one, and that is work Bob wants to
> avoid. **The condition:** if time transfer can be demonstrated with the i210, the project stays with it, because its
> limitations and their workarounds are already understood. What the i210's PM sidebands cost is a system-level
> question across all agents, put to them on 10-12. A2 is parked, not designed in; no ClockMatrix footprints.
>
> *Superseded banner, kept:* ⚠ **2026-10-07, the watermark GENERATOR is an open architectural question (Bob).** The HAT below is drawn as **A0**
> (i210 PEROUTs make the PPS and comb). A Timebeat/ClockMatrix PoC may move it to **A2**: a ClockMatrix as the
> disciplined oscillator, feeding the i210's 25 MHz and the PPS, comb, LF-comb and ADC-clock outputs. Options, costs
> and the PoC sequence are in `watermark-generator-renesas-alternative.md`, *Hardware concerns*. **The injector board is
> generator-agnostic and does not change either way.**

## The partition rule

> **The HAT owns time, power and the network. The injector board owns every signal below a volt.**

Bob's split is: an injector board for all low-level signals, and a HAT for the digital and power circuitry. The two
connect only through:
1. **Buffered, defined-state logic edges on coax.** These are the watermark sources and the arm-A ADC clock. Each
   driver has a *driven* off state and is never left floating (RULE 2; `func=NONE` latches).
2. **One ribbon** carrying filtered power, I²C and the ADC's SPI.

No analog signal crosses between the boards, and no PHC pin leaves the HAT unbuffered.

## HAT (digital + power), TimeHAT-form

```
   PoE (802.3at) ──magjack──► PD + isolated DC/DC ──┐            12 V DC in (indoor, DNP alt) ─► ideal-diode ─┐
                     │                              ├─► 5.15 V ──► Pi 5 (40-pin pins 2+4) ; ──► +5V_RAW ─►(ribbon, filtered)
                     │                              └────────────────────────────────────────────────────────┘
                     └─ MDI ─► i210 (flashless iNVM) ◄──PCIe x1 FPC── Pi 5
                                 │ XTAL_IN ◄── 25 MHz TCXO ──► copy (DNP buffer) ─► coax REF_25M to injector (Si5351 ref)
                                 │           [TMP117 on TCXO copper]  [DNP PWM heater, Pi PWM]
                (⚠ 2026-10-09: EXTINT must get its OWN driver; see item 6. This fan-out is superseded)
                SDP0 PEROUT 1 PPS ─► 74LVC1G08 (EN) ─┬─► GNSS EXTINT (TIM-TM2 = hardware readback of SDP0)
                                                      ├─► coax PPS ───────────────────────────────► injector
                                                      └─► u.FL TP
                                (2026-10-19) └─► PPS-out gate (heartbeat timeout + FF) ─► own 50 Ω driver ─► SMA PPS OUT (item 10)
                (2026-10-20: every SDP0 branch gets the same gate + driver + pigtail length, delays matched; item 11)
                SDP1 PEROUT comb  ─► 74LVC1G08 (EN) ─► synchronous divider bank ─┬─► coax COMB (32 kHz) ─► injector
                                                                                  ├─► coax LF_COMB (6.4 kHz) ─► injector
                                                                                  ├─► coax ADC_CLK (arm A only, DNP) ─► injector
                                                                                  └─► ÷N to 1 Hz ─► SDP3 EXTTS1 (comb readback)
                SDP2 EXTTS0 ◄── GNSS TIMEPULSE                                    (0R alt: SDP3 ◄ external cross-connect u.FL)
   GNSS module (ZED-F9T class, DNP indoor) ── UART ── Pi ; V_BCKP supercap/cell ; antenna SMA/u.FL
   I²C: HAT ID EEPROM (GPIO0/1 only) · RTC + backup · INA226 power monitor · TMP117(s)
```

**The decisions in that diagram:**
1. **NIC: i210, flashless.**
   - It boots on internal iNVM with a pull-UP on NVM_SO, so it needs no SPI flash and no signed image (memory
     `i210-vs-i226`) [DS, by memory; re-read the datasheet before fab].
   - SDP1 doubles as a PCIe_DIS strap and SDP3 as an AUX_PWR strap. Both are **NVM-gated** (0x29.15, 0x29.13), so the iNVM
     image must leave them disabled (memory `i210-pinout-verified`) [DS, by memory].
   - The i211-AT reference schematic serves as the i210 reference (22/22 pins agree) [M, by memory].
2. **The PHC oscillator is a 25 MHz TCXO on XTAL_IN,** not a crystal.
   - **Why:** the bare crystal's +239 ppb/°C [M] is the dominant disturbance in the PoC record.
   - **Sensor:** a TMP117 on the same copper, bonded to the TCXO by a copper slab on a soft gap pad, on an isolated,
     slotted island under a still-air cover (`board-outline-and-enclosure.md`, *The oscillator thermal island*).
   - **Heater:** a DNP PWM heater pad beside it (field reqs 1–2). It is not a holdover feature; see below.
   - **Not a holdover oscillator (Bob, 2026-10-11).** A rooftop clock is expected to fail from weather, so holdover
     belongs in an indoor PTP holdover clock fed by two or three rooftop clocks. The TCXO only has to be good enough
     to complement the radios, which is the under-load bound below. On a roof the thermal *ramp rate* matters, not the
     range. `rooftop-clocks-and-indoor-holdover.md`.
   - **Nominal 25.000 MHz, stock tolerance acceptable; do not park it off nominal** (corrected
     2026-10-12, `i210-watermark-compromises.md` Q3). adj = 0 is the best point for pilot clearance (Survey), f_sb
     does not depend on the TCXO in the default build (Caleb), and nothing in the servo, KF or step policy wants a
     non-zero adj (the lead). Staying within ~2 ppm of nominal helps pilot clearance, a weak preference that does not justify a tighter part on its own. If the Si5351 clocks the dongles,
     its offset δ must be positive and exceed the TCXO's tolerance + aging + ~1 ppm.
     *Superseded text, kept:* ⚠ **Park it off nominal.** A good TCXO drives `adj` toward 0, which is the LF-3 hazard (the tick freezes; a 1 ns
     latency step) and the comb's own adj = 0 regime. Specify the TCXO's nominal frequency **deliberately a few ppm off
     25.000 MHz**, or confirm the part's tolerance places it there. This is the same lesson as the SDR clock: prefer a known
     non-zero offset [D]. *Why it was withdrawn:* LF-3 applies only to a PHC-clocked ADC, and the LF receiver is bought
     and free-running; at 32 kHz adj = 0 still dithers (f_m = 8 kHz).
   - **Hold frequency under load: ≤ 32 ppb change per 240 s session interval while capturing, design target ≤ 10 ppb**
     (added 2026-10-11, from the lead's time-transfer campaign).
     - ⚠ **RESTATED 2026-10-16 (Bob, via the lead): the 240 s denominator is stale.** It came from the 240 s pn511
       cadence of 10-10/11. The cadence went to **30 s** on 10-11, the same day this item was written
       (`oscillator-need-and-the-soop-floor.md`, 3-arm mean at 30 s from 20:20Z). Hardy repeated the 240 s figure to
       Bob on 10-16 without catching it. The original text below is kept; every comparison against "32 ppb per 240 s"
       is superseded by the three points here.
       1. **Survival, against the real observation gap [D].** The half-cell derivation stands: the clock must not
          wander more than ±7.8 µs, unpredicted, between two observations, or the next one is unwrapped into the wrong
          15.6 µs cell. The unwrap is against a *predicted* SigClock, so the budget is the local clock's drift **plus**
          the SigClock rate error across the gap (the lead). PN511 picks the cell only given that prediction, so it does
          not loosen this. The oscillator's share is at most `7.8 µs / T_gap`:
          - **30 s cadence (today):** ≈ **260 ppb** per 30 s, target ~85 ppb at the same 3× margin.
          - **Continuous observation in production** (`continuous-observation.md`): only real gaps count, which are
            retunes, restarts and a joint GNSS + SoOP loss. Retunes and restarts are seconds, so the bound is ppm-scale
            there and does not bind.
          - **A joint GNSS + SoOP loss** is plain holdover. The cell survives while the unpredicted walk stays under
            7.8 µs: ~13 min at 10 ppb of unpredicted frequency error, ~2.2 h at 1 ppb [D].
       2. **The binding oscillator requirement is accuracy: σ_y ≤ 3e-10 over 30–300 s** (the next item, from
          `oscillator-need-and-the-soop-floor.md`). At a 30 s gap the survival bound (2.6e-7) is roughly 900× looser.
          That ratio compares a maximum change with an Allan deviation, so read it as an order of magnitude. It was
          ~100× against the stale 32 ppb. The accuracy bound is what sizes the TCXO and the thermal island.
       3. **Hold frequency under load stays a requirement in its own right, scored against the accuracy bound [D].**
          A load step heats the crystal, which gives a frequency ramp. A linear drift D gives σ_y(τ) ≈ D·τ/√2, so
          σ_y ≤ 3e-10 needs, while a ramp lasts:
          - **D ≤ 1.4e-11/s at τ = 30 s**, i.e. ≤ 0.42 ppb per 30 s;
          - **D ≤ 1.4e-12/s at τ = 300 s**, i.e. ≤ 0.85 ppb per 10 min.

          At an assumed TCXO local slope of 10 ppb/°C [A, until a part is chosen], the 300 s figure is ≤ ~0.085 °C
          per 10 min at the TCXO under a load step. The TMP117's 7.8 m°C LSB resolves that ~10×. The re-scored
          load-step numbers and acceptance test are in the 2026-10-16 amendments below.

          Two limits on D·τ/√2 as a scoring rule for a transient (the lead, in review):
          - **It holds only while the ramp stays linear across the 2τ span.** A first-order thermal step with time
            constant T_th looks like a ramp for t ≪ T_th and like a step for τ ≳ T_th. At 300 s, with T_th only bounded
            above 10 min, treat the figure as an upper estimate.
          - **A whole-record ADEV dilutes a one-off event**, roughly as 1/√(record/τ). A part can pass on record ADEV
            while failing badly during the ramp. So score load steps on the **peak local Allan statistic**,
            \|Δ²x\|/(√2·τ) over windows spanning the step, not on the record ADEV.
     - **Measured [M]:** on NewHat, the NIC crystal's frequency follows the 240 s capture/processing cycle:
       - 27.2 ppb pk-pk folded on the session period;
       - 86 moves of more than 30 ppb within 60 s in 4.3 h, the largest 112 ppb.

       MadHat over 3.0 h shows 4.9 ppb, near its SEM, and no such moves. In a GNSS observe-only window NewHat's crystal
       rose ~100 ppb within 100 s, and the KF refused every broadcast arm. Source:
       `docs/measurements/2026-10-11-time-transfer-campaign-first-windows.md` (`36583dc`).
     - **Amended 2026-10-14: MadHat's card misses the bound too [M]** (the lead, from MadHat and NewHat `extint-*.csv`,
       ~22 h of LOCKED rows, 79k). The figure is the step-to-step change of 300 s means of the locked applied frequency,
       which is the crystal error the servo cancels:

       | host | rms | p99 | max |
       |---|---|---|---|
       | MadHat | 43.6 ppb | 172 ppb | 272 ppb |
       | NewHat | 22.5 ppb | 70 ppb | 80 ppb |

       So MadHat misses ≤ 32 ppb per 240 s *(stale yardstick, see the 2026-10-16 restatement; the table stands)* in ordinary locked operation, about 1.4× at rms and 5× at p99. The
       "MadHat 4.9 ppb, no such moves" line above was a 3.0 h folded pk-pk, a different statistic over a shorter span.
       It shows no 240 s periodicity on MadHat; it does not show a quiet crystal.
       - **MadHat in holdover (oo-mh-1, 14:59:47–15:59:47Z, applied frequency held at the 300 s mean, entered at phase
         ~0, so no frozen servo kick) [M]:** the rate moved in **bursts of 5–8 min**: −144/−220/−119 ppb in the first
         7.5 min, then −93/−55 at 25–30 min, then −53/−88/−106 at 32–40 min, then +84 at 55 min. In between it was
         quiet, near 0. The dongle-vs-PHC pn511 ε moved with it, so the crystal moved, not the GNSS side.
       - **Load is a candidate, not an explanation [D].** HOLDOVER stops the survey schedule, which changed NANO1's
         capture mix (147–152 captures per 10 min dropping to 100, pn511 only). That fits the first burst. But the
         bursts at 25–40 min came while the load was constant at pn511 only. So at least some of the movement is
         not driven by the capture load: candidates are room air (HVAC cycling) or the crystal itself. No board or
         CPU temperature was logged, which is the gap the TMP117 closes on the HAT.
       - **Load ruled out on MadHat, same day [M]** (the lead, read-only). Over 22 h of LOCKED data in 5-min bins
         (n ≈ 275), the survey capture count per bin (mean 36, sd 23, pn511 excluded) was compared with the 5-min change
         in applied frequency at lags from −10 to +20 min, and with the deviation from a 1 h running mean. Every r was
         within ±0.10, inside the ±0.12 null band. **Bound: the survey load explains under ~1.5 % of the 5-min
         frequency-change variance on MadHat's card, in the lab, in LOCKED operation.** The toggle test was dropped.
         So MadHat's 44 ppb rms is room or crystal, not load. The first holdover burst at entry is unexplained.
         - Unlike MadHat, NewHat's 240 s fold (above) did track its capture cycle, outdoors. Load is a property of the
           host and enclosure, not of the card class, and the HAT test must separate the two (TMP117 beside the
           frequency).
     - **Why the bound [D]:** broadcast time transfer resolves phase only modulo the 15.6 µs cell. So between sessions
       the clock must stay inside ±7.8 µs, and 7.8 µs / 240 s ≈ 32 ppb. That spends the whole half-cell on the
       oscillator, so the design target takes ~3× margin: ≤ 10 ppb, i.e. ≤ 2.4 µs per session.
     - **Mechanism open [A]:** heat or supply load from the SDR capture and the CPU-heavy pn511 fold reaching the
       crystal. NewHat is outdoors and MadHat in the lab, so the enclosure is confounded with the load. This is a
       bare-crystal i210 card, not the TCXO this item specifies, so the measurement shows the hazard, not our part's
       size of it.
     - ⚠ **RETRACTED the same day (2026-10-15, the lead, from Caleb's fit): NewHat's wander is NOT bursts — it is
       the fan.** The single-lag fan regression below underfit it. Fitting fan state as an FIR at lags 0–360 s
       (applied frequency, 10 min high-pass) gives R² 0.90 (Caleb) and 0.80 (the lead, independent extraction);
       **out of sample** (train first half, test second) the sd falls 65 → 27 ppb and 67 → 25 ppb. The skewed tail
       mostly goes (residual p1/p99 −130/+99, was −283/+142): it was the fan's ~1–5 min thermal low-pass, which one
       30 s lag only partly catches. Cumulative fan taps: −172 / **−282** / −406 ppb at 30 / 60 / 120 s. The single-lag
       step understates the pull, **by roughly 2× at 60 s**; the long-lag sum is poorly constrained (a ~40 s on-time,
       the 10 min high-pass removing the slow part, and servo lag folded into taps fitted on applied frequency).
       **The fan accounts for the EXCESS, not all the wander:** after the FIR ~25 ppb (high-passed) remains, the
       clean-block level, which is real crystal wander plus servo noise. What stands instead:
       - **NewHat's 30–40 ns LOCKED degradation is fan forcing** at ~40 s on / ~110 s off, with the CPU sitting on
         the fan's thresholds (Caleb's regime inference; not measured before 11:30Z 10-15).
       - **It is not evidence of crystal jumps.** The jump screen and analog-TCXO preference below may still be
         good practice, but this data no longer supports them. They are kept as [A], not [D].
       - **MadHat's holdover bursts (oo-mh-1, ~250 ppb) are still unexplained and a separate item.** NewHat no
         longer stands in for them, in either direction.
       - **The servo bound below was sized against the fan-forced crystal.** It is a bound against fan forcing,
         and it overstates what a fan-free crystal needs, so the "~8× less wander" target is withdrawn as a TCXO
         requirement. The fix it actually supports is the fixed fan duty and the TCXO out of the airflow
         (`board-outline-and-enclosure.md`), which is now the dominant oscillator-side requirement on the evidence.
       The original text follows unchanged.
     - **Amended 2026-10-15: a second, unexplained term — one-sided bursts [M]** (the lead, NewHat 4.0 h LOCKED,
       10 s applied frequency, sd 95 ppb). The fan explains R² 0.32. Adding board temperature (DS3231) level and rate
       and CPU temperature brings it only to 0.43. The residual (sd 72 ppb) is not a ramp:
       - block-mean sd 69/53/40 ppb at 1/10/60 min, autocorrelation 0.65 at 1 min and 0.23 at 10 min;
       - **skewed toward the crystal running fast** (p1 −283, p99 +142 ppb applied);
       - the same signature as MadHat's holdover bursts, so treat them as one open item on two different cards.
       Bound on the "not thermal" reading: the DS3231 is 0.25 °C-quantised and sits on the board, not at the NIC
       crystal, so it cannot exclude a ramp at the crystal itself. NewHat's locked phase rms rose to 30–40 ns
       (from 6–15) since ~02–04Z 10-15 with no host change logged.
       - **Consequence for part choice [D → A, see the retraction above]:** if these are crystal frequency jumps, servo bandwidth cannot fix
         them and the oscillator must. So the TCXO choice must screen for jumps, not only temperature curve:
         - **prefer an analog-compensated TCXO.** A digitally compensated part updates its correction in discrete
           steps, a ppb-scale jump on each temperature-table update [A, check per datasheet]; if a DCTCXO is used,
           its step size and update rate must be known and below the 32 ppb / 240 s bound with margin;
           *(re-scored 2026-10-16: the yardstick is the accuracy bound. One step Δy gives a single Allan pair of
           Δy/√2, so steps must be well under 1 ppb. Screen them with the peak local Allan statistic, since over M
           pairs a lone step dilutes to ~Δy/√(2(M−1)))*
         - ask for a frequency-perturbation or micro-jump figure; most datasheets omit it, so the item-2
           acceptance test (count of 60 s moves > 30 ppb) is the screen of record.
       - **Servo bound (the lead, same data) [D, simulated and calibrated against the live loop]:** a 2nd-order
         PI loop driven by this crystal's reconstructed wander gives a true phase rms of about 11 / 19 / 72 / 277 ns
         at natural periods of 10 / 20 / 40 / 80 s. The sim reads ~1.7× optimistic against the live loop (35 ns
         measured vs ~20 predicted at bbgld's T ≈ 22 s). So on this crystal 20 ns needs T ≈ 12 s, with no margin,
         and the PPS noise is then already about half the budget. **The oscillator is the fix, not the gains.** Read
         as a HAT target: the TCXO's wander should let a loop at T ≥ 40 s, which averages the PPS noise down, stay
         well inside 20 ns. The wander term scales linearly with wander amplitude: at T = 40 s it is ~72 ns
         simulated, ~120 ns scaled to live, so reaching ~15 ns needs **roughly 8× less wander than this card** over
         1–10 min [D, to be checked on the assembled HAT].
     - **What a TCXO does and does not buy [A, until a part is chosen]:** its compensation flattens the slow,
       wide-range temperature curve. But the residual local slope can still be tens of ppb/°C, and supply pushing of
       order 0.1 ppm per 5 % VDD is ~20 ppb per 1 %. So the board still has to keep both off it:
       - **Thermal:** a temperature step at the TCXO of no more than ~0.2–0.5 °C per 240 s under the capture cycle.
         *(Re-scored 2026-10-16: the accuracy bound sets it, ≤ ~0.085 °C per 10 min at 10 ppb/°C [A]; see the
         restatement above.)*
         That means the TCXO is away from the Pi's SoC, the dongles and the DC/DC (mechanical list below). It gets a
         thermal relief cut or slot in the copper around it, and sits under the TMP117 so the temperature is recorded
         beside the frequency.
       - **Electrical:** its own low-noise LDO from a rail that does not carry the USB/SDR load, with the PSRR to
         match. No shared regulator with the Pi's 5 V USB current. Decouple at the pin.
     - **Verification (pre-registered, fired first):** the campaign's own discriminator. Fold the locked applied
       frequency on t mod 240 s and count moves of more than 30 ppb within 60 s. Do it on the assembled HAT, in the
       enclosure, with captures and the pn511 fold running.
       - Accept: **≤ 10 ppb pk-pk folded** and **no 60 s move above 32 ppb**.
       - ⚠ **Re-scored 2026-10-16:** fold on the **real capture cadence** (30 s today, none under continuous
         observation), not 240 s. Add a **one-core and an all-core load step**, fan fixed, with the TMP117 logged.
         Accept on **σ_y ≤ 3e-10 over 30–300 s** in steady capture, and on the **peak local Allan statistic** ≤ 3e-10
         in windows spanning each step (record ADEV dilutes a one-off step). Keep the count of
         60 s moves as a jump screen, thresholded from the accuracy bound (sub-ppb) instead of 32 ppb. The
         constructed failure drives the heater at the capture cadence and in a core-step shape; the test must see both.
       - ⚠ **Re-scored 2026-10-19 (oscillator spec above):** score each load step and fan event **in physical units**.
         Run in **CALIBRATING** (free-run, GNSS measured and not applied), not on LOCKED applied frequency. Fit a step
         and a ramp to the frequency across each event, with the TMP117 aligned, and accept on the chosen column:
         ≤ 0.36 ppb and ≤ 10 ppb/h at the design point. Resolution is not the limit: at ~5 ns of white phase noise, a
         300 s-vs-300 s rate difference resolves to ~0.003 ppb [D]. The peak local Allan statistic stays as the
         detector, with thresholds per column:
         - step: Δy/√2, i.e. 2.5e-10 (design) / 1.3e-10 (stretch);
         - ramp: D·τ/√2, i.e. 5.9e-10 at 300 s / 5.9e-11 at 30 s (design), 1.5e-10 / 1.5e-11 (stretch).

         The 3e-10 detector threshold above is therefore ~5× too loose at 30 s for the design ramp. At 300 s it is
         ~2× tighter than needed, and it stays as the steady-capture σ_y line. The constructed failure must show up in
         the fitted step and ramp.
       - **Constructed failure first:** run the same test with the TCXO deliberately heated in step with the capture
         cycle (the DNP heater pad driven from the capture start). The fold must show it. A test that cannot see an
         imposed 240 s thermal cycle cannot clear the board.
       - **Separating the two causes:** log the TMP117 beside the frequency. A fold that tracks temperature is
         thermal. One that appears with the CPU fold running and the dongles unplugged (or the reverse) points at
         supply or CPU heat.
     - **Amended 2026-10-15: the Pi fan's on/off cycling is a measured driver [M]** (the lead, outage-campaign
       temperature loggers, ~1 h per host). The stock fan control toggles 0 ↔ ~2500 rpm every 2–3 min near 47 °C CPU.
       Applied frequency follows it with the fan leading by ~30 s: NewHat r −0.74, **−142 ppb** fan-on minus fan-off;
       MadHat r −0.50, **−25 ppb**. These are *applied* frequency, so the negative sign means fan ON makes the crystal run
       **faster** (sign convention in `board-outline-and-enclosure.md`). In holdover NewHat's held PHC swung ±120 ppb with it, which put the
       broadcast-only estimate 8.5 µs off at 5 min. That is ~4× the 32 ppb bound on its own. *(Re-scored 2026-10-16:
       ±120 ppb is inside the 30 s survival bound; against the accuracy bound it is ~400× over. The fix stands.)*
       - **Fix on the HAT:** fixed fan duty; TCXO out of the fan's airflow; fan state logged beside frequency
         (`board-outline-and-enclosure.md`, amended the same day).
       - **A possible reconciliation [D, unverified]:** NewHat's 240 s fold may be load acting *through* the fan
         (the pn511 fold heats the CPU, the CPU crosses the fan threshold). MadHat's weaker coupling (−25 ppb) would
         fit its null load test. Pinning the fan on a current host would test both at once: the 142 ppb term should
         vanish and so should NewHat's fold.
       - **Acceptance test, added:** run the item-2 verification with the fan at its production setting, and once
         with it deliberately toggled, as the constructed failure.
     - **Amended 2026-10-16: CPU load moves the crystal by heat [M]** (the lead, NewHat load steps ending 00:28Z;
       MadHat's run, cut at 01:30Z, is not yet reduced). About **−75 ppb per loaded core over 10 min**, with a time
       constant longer than 10 min, so 75 ppb is not the settled value. Caleb has the coefficient against the DS3231
       sensor at a fixed fan state: about **−50 ppb/°C**. So one core is worth roughly 1.5 °C at the crystal in 10 min
       [D]. The sign is quoted as the lead gave it; check its convention before using it.
       - **Against the bound [D]:** a first-order rise that is still climbing at 10 min has moved at least 240/600 of
         its 10-min change in its first 240 s. So **one core stepping on moves this bare crystal ≥ 30 ppb in one session
         interval**: at the 32 ppb bound by itself, and 3× the 10 ppb target. A pn511 fold that starts and stops is
         exactly such a step.
         - ⚠ **Re-scored 2026-10-16 (same day): the 240 s yardstick is stale** (restatement at the top of this item).
           The initial slope is at least 75 ppb / 600 s ≈ 1.25e-10/s. **Survival:** ≥ 3.75 ppb per 30 s, far inside
           260 ppb, so a core step does not threaten the cell. **Accuracy:** σ_y ≈ D·τ/√2 gives ≥ 2.7e-9 at 30 s
           and ≥ 2.7e-8 at 300 s while the ramp lasts, i.e. **~9× and ~90× over 3e-10**. The conclusion stands, for
           the accuracy reason: on this bare crystal a single core step breaks the binding requirement.
       - **For the HAT:** the TCXO's lower temperature slope and the thermal island are the protection
         (`board-outline-and-enclosure.md`, *The oscillator thermal island*). The acceptance test should include a
         one-core and an all-core step, with the fan fixed, scored in ppb per 240 s against the TMP117.
         *(Re-scored 2026-10-16: scored as σ_y over 30–300 s and drift rate against the TMP117, not ppb per 240 s;
         see the Verification bullet.)*
       - **Added 2026-10-22, a holdover that changes its own workload (the lead, MadHat) ~~[D, one hypothesis, untested]~~
         — TESTED the same day and NOT the main cause; see the result at the end of this bullet:**
         - **What happened:** at HOLDOVER entry (16:57:27Z) bbgld held the 300 s average applied frequency
           (+29454.46 ppb), and contobs's lease was revoked one second later. The PHC then averaged ~104 ppb of error
           over 11.8 h (+4.42 ms).
         - **The hypothesis:** the held frequency was learned *under* contobs's CPU load, and the revoke is a load step
           *down*. At ~75 ppb per core, one to two cores account for the 104 ppb. Temperature is the rival. The test is
           the TM2 phase rate in the first hour against later hours, with the ≥ 10 min load time constant.
         - **The requirement, whichever way it comes out [D]: CPU workload must not change at a mode transition.** A
           clock that drops work on entering HOLDOVER moves its own crystal just as it stops being able to measure it.
           Revoking leases on HOLDOVER is bbgld policy (the lead's), and arguably wrong for timing. Either keep the
           load running or replace it with a constant one.
         - On the HAT, the TCXO's thermal island shrinks the coefficient but does not remove it, so the HAT acceptance
           test should include a **load step at HOLDOVER entry**, not only steady-state load steps.
         - **Result (the lead, 2026-10-22) [M]: the load step explains at most ~±10 ppb of the 104.**
           - Sign: phase_ns = GNSS − PHC, so +4.42 ms means the PHC ran **slow**, a mean of −104 ppb against its hold.
           - Drift rate by window from 16:57:18Z (positive = PHC slow): 0–10 min −5.9 ppb; 10–60 min +39.6; 1–3 h
             +109.1; 3–8 h **+184.4**; 8–11.8 h +21.5.
           - A step at revocation would show within ~10–30 min and then flatten. Instead the first 10 min is near zero,
             and the error grows for hours, peaks 3–8 h in (~15–20 CDT), then relaxes. That is a slow thermal or
             diurnal excursion of up to ~185 ppb on MadHat's foamed crystal.
           - Load-up cross-check at contobs start (04:32Z, LOCKED applied_ppb): +8 ppb at 20–50 min, then confounded
             by the same slow drift. That fits MadHat's weaker load coupling.
           - **Open:** what changed in MadHat's environment that day (lab door, HVAC, sun)? Bob was in the lab in the
             morning.
           - **The requirement above stays as hygiene, not as a lesson from this event.** The lesson that does follow is
             item 2's own: the multi-hour excursion ramps at ~50 ppb/h at its steepest [D, 0 → +184 ppb over ~3–4 h].
             That is ~5× the 60 s column's ≤ 10 ppb/h on MadHat's **foamed** i210 XO (under foam since 10-15; the
             lead's wording check). So insulation alone did not hold a lab day under ~50 ppb/h, which is the reason
             the HAT gets a TCXO on a thermal island, not just insulation.
   - **Stability target, the accuracy bound: σ_y ≤ 3e-10 over 30–300 s, measured in the sealed enclosure under capture
     load** (added 2026-10-11, from the lead's `oscillator-need-and-the-soop-floor.md`, `4a15da3`). **Provisional until
     the 24 h re-measure:** the floor comes from one evening (2.9 h), one pair of clocks and three ATSC 1.0 arms, and a
     longer run may move the knee.
     - **Two bounds, two jobs.** The 32 ppb per 240 s bound above is about *survival*: staying inside the ±7.8 µs
       half-cell so the broadcast arms are usable at all. This one is about *accuracy* once they are, and it is ~100×
       tighter. *(2026-10-16: at the real 30 s cadence the survival bound is ~260 ppb, so this one is ~900× tighter
       and is the binding oscillator requirement.)*
     - **Why 3e-10 [D, from that page]:** in a GNSS outage, the clock's error is the larger of the oscillator's walk
       between observations (≈ σ_y × 30 s) and the common-view SoOP floor, 15–17 ns [M]. The knee is σ_y ≈ 1e-10.
       Getting under ~3e-10 is worth ~20 ns; going below 1e-10 buys almost nothing, so OCXO or Rb stays off the roof.
     - **Necessary, not sufficient, for 20 ns.** At 3e-10 the page gives ~26 ns: 3e-10 brings the oscillator term down
       to the floor, and meeting 20 ns then rests on the SoOP side (more arms, the pilot flywheel). Do not read 3e-10
       as the 20 ns spec.
     - **Where parts sit:** a TCXO class is 3e-10 to 1e-9 [A], giving 26–45 ns, so it straddles the target. Today's NIC
       crystals measure 1.4e-8 to 3e-8 [M], giving 400–900 ns.
     - **So the TCXO's figure is a number to measure, not to look up.** Datasheet Allan deviation is taken on a quiet
       bench, while the rooftop part sits in a sealed box with sun ramps and the capture load (the thermal and supply
       isolation above is what protects it).
     - **Amended 2026-10-15: measured holdover error against crystal wander [M]** (Caleb, within each host: shadow
       KFs on arms plus the known steering, never GNSS, scored against EXTINT; ~500 ten-minute LOCKED blocks per host,
       10-11 → 10-15; shadows aged ≥ 1800 s; regressor = sd of 60 s means of applied frequency, detrended; Theil-Sen;
       a shadow readout bug the lead found corrected for).

       | 60 s rate sd | NewHat block rms | MadHat block rms |
       |---|---|---|
       | 5–10 ppb | 435 ns | 645 ns |
       | 10–20 ppb | 610 ns | 1025 ns |
       | 20–40 ppb | 842 ns | 1421 ns |
       | 40–80 ppb (NewHat fan episodes) | 2711 ns | — |

       Slopes 35 s (NewHat, r 0.82) and 43 s (MadHat, r 0.32; 15 % of its blocks dropped for > 10 µs shadow
       divergence). **Read for the HAT [D]:**
       - **Today the crystal is the lever only down to a floor of ~0.4–0.6 µs**, set by the arms, the network and the
         KF's Q, not the XO. Below ~10 ppb of 60 s wander (σ_y of order 1e-8 at a minute), a better crystal buys
         little holdover *at today's arm floor*. A plain TCXO already sits far below that knee.
       - **So isolation matters as much as crystal grade:** fan cycling took NewHat to 50–60 ppb and ~3 µs. The
         fixed fan duty and still air at the TCXO are what keep a TCXO-class part below the knee in a Pi enclosure.
       - **The 3e-10 target above is not withdrawn.** It is sized for the arms reaching their 15–17 ns common-view
         floor, and today's 0.4–0.6 µs holdover floor is ~30× above that. The gap is on the arm/KF side, and with a
         quieter crystal the KF could average the arms longer (untested). Until that gap closes, 3e-10 is a
         target the oscillator should meet so that it is not the next limit, not the binding one today.
         **Kept, Caleb concurring (2026-10-15) [D]:** today's floor is not independent of the crystal. It is measured
         at a Q tuned for these XOs, which forces a ~35–40 s effective time constant; a 3e-10 part would let the KF
         average the arms for minutes, ~√10 or more lower on white arm noise alone. The remaining unknown is **arm
         bias drift during holdover**: b is learnable only while EXTINT is up, and how far it wanders over an outage
         (diurnal, transmitter) is unmeasured. So the gap partly closes by construction and the rest is open, and
         3e-10 at 30–300 s costs little over a plain TCXO.
       - **Foam test (2026-10-15) [M]:** covering MadHat's NIC in foam cut its minute-band XO sd from 15.6 to 4.0 ppb
         at an unchanged fan-edge rate (per-edge steps to noise), which puts the crystal term at ~150 ns, below the
         arm floor. Full table: `board-outline-and-enclosure.md`. Shielding the TCXO from airflow is confirmed as a
         first-order requirement.
       - **Bounds:** two hosts, 4.5 days, one KF tuning, MadHat's fit weak. 20 ns in holdover is not reachable
         through the crystal alone; that is a system finding (arm floor), the lead's and Caleb's, not a HAT one.
     - **Amended 2026-10-18: with CONTINUOUS observation, the requirement is set at 30 s by the crystal itself, and it
       needs a slow loop [M replay, D for the HAT]** (`docs/measurements/2026-10-18-holdover-replay-continuous-vs-duty-cycled.md`,
       the lead, reviewed by Caleb and Hardy). The setup is run5 (10-12): a simulated clock steered only by continuous ch33
       from the other site, over 1 h outages, scored only where the transfer chain was unbroken. It broke 8 times in 8 h (6 times on the d0-refined ties, below).
       - **Corrected 2026-10-18 evening (the lead's rerun on Survey's d0-refined ties, replay page *Correction*) [M
         replay]:** the coarse d0 had leaked eps into NewHat's ties (2.39 ns rms). The figures below now read rerun
         first, original in brackets. Every conclusion in this bullet stands. ⚠ *Reframed the same evening (Caleb's
         review of the rerun):* **on the same 9 outages the d0 fix moves the replay by ≤ 0.6 ns** (50.3 / 84.9 ns; floor
         44.6 / 46.6 ns), and the gap ends and free hold by ≤ 0.1 %. The rerun's chain breaks 6 times, not 8, so a 10th
         outage now scores (t0 = 20,350 s). **Every bracketed difference larger than ~1 ns is that added outage, not the
         fix.** Read the bracket pairs as a sample-size spread, not a correction.
       - **Steered error at the best loop:** MadHat (bare i210) 50.9 ns [was 50] at τ_L 3 s, against a perfect-crystal
         floor of 45.6 ns [45]. NewHat (fan cycling) 82.2 ns [86] at τ_L 2 s, against 46.7 ns [original 9 outages; 46.6 rerun on
         the same 9, 48.8 on all 10]. The floor falls to **28.2 / 25.5 ns at τ_L 60 / 120 s on the same 9 outages** [28 / 25 original; 29.8 / 27.7 on
         all 10]. **So a noisy crystal forces a fast loop, and a fast loop passes the transfer's ~44 ns-per-second
         noise.** The crystal's value is that it lets the loop slow down.
       - **3e-10 at 30 s cannot come from the steering.** Even with a perfect crystal, the steered ADEV at 30 s is 2.29e-9
         at τ_L 3 s and 8.9e-10 [8.8e-10] at τ_L 30 s. So **the 30 s end of the target must be met by the oscillator's own
         stability, with τ_L ≫ 30 s**, which also means stability out to τ_L, minutes. At 300 s, MadHat-steered is
         ≈ at the limit (2.79e-10, interval wide) and NewHat misses by ~1.7× (5.20e-10); both unchanged in the rerun.
       - **This replaces the mechanism in *Why 3e-10* above, but not the number.** That derivation assumed observations
         every 30 s with the crystal walking in between. With continuous observation, the walk-between-observations term
         is gone, and the crystal requirement comes from the loop it permits.
       - **The gaps do not set the spec [D].** Bridging a 5-min gap needs a mean rate error over the gap ≤ 2.6e-8
         (break-even, local term only). With margin that is ~9e-9, less the SigClock rate-prediction error. A part
         meeting 3e-10 at 30–300 s clears it by more than an order of magnitude unless it drifts or steps. MadHat's bare
         crystal already bridges 5 min with ~4× margin (2.02–2.46 µs at τ_L 5–10 s, measured). NewHat's does not: its
         gap end is a ~10–15 µs band against the 7.8 µs half-cell (12.0–14.6 µs on the original 9 outages, unchanged by
         the d0 fix; 10.5–10.8 µs with the 10th outage added).
       - **The CPU step and the slow loop are in tension, so the thermal fixes stay required [D].** A −75 or −300 ppb
         core step (10-min time constant) moves the rms by < 1 ns at τ_L 5–10 s, so it is absorbed. At τ_L 30 s it moves
         it by +40 ns (original run; the rerun re-checked only τ_L 5–10 s, still < 1 ns). The slow loop that the floor wants is exactly the loop that cannot absorb a load step. So the
         ~9×/~90× core-step excess on a bare crystal (above) remains a HAT requirement to remove at the oscillator:
         thermal island, fixed fan, still air.
       - **20 ns is not reachable through the crystal alone:** even a perfect crystal with a 2-min loop gives 25.5 ns on the same 9
         outages (27.7 on all 10) on one channel. The rest is transfer engineering: more channels, UHF watermark, no HF-epoch ties. That is the
         lead's and Survey's, not a HAT item.
       - **Bounds:** one night, one channel, two sites, the crystals as on 10-12 (MadHat pre-foam), 10 scorable
         outages per host on the rerun [9 originally], conditional on an unbroken chain.
     - **Amended 2026-10-19: the oscillator spec under continuous observation (Caleb, reviewed by Hardy) [D]**
       (`hat-oscillator-spec-under-continuous-observation.md`, `tools/loopconst.py`). Premise (Bob, 10-19): continuous
       observation works, so the oscillator's job is to let the steering loop run slowly. The oscillator gets **10 ns**
       of the 20 ns budget, a budget choice. The design point is **τ_L 60 s**, with **120 s as a stretch**. Loop constants
       (type-2 PI, ζ 0.7, simulated): a step Δy gives a peak of 0.46·Δy·τ_L, and a ramp D gives D·τ_L².

       | line | **design, τ_L 60 s** | stretch, τ_L 120 s |
       |---|---|---|
       | frequency step at the part | **≤ 0.36 ppb** | ≤ 0.18 ppb |
       | frequency ramp at the part | **≤ 10 ppb/h** (2.8e-12/s) | ≤ 2.5 ppb/h (6.9e-13/s) |
       | σ_y at τ_L | **≤ 1.7e-10** | ≤ 8e-11 |
       | thermal at the part, at 10 ppb/°C [A] | **≤ 1 °C/h**, no step > 0.04 °C | ≤ 0.25 °C/h, no step > 0.02 °C |

       - **Why 60 s and not 120 s:** the outdoor diurnal ramp, ~0.3–0.6 °C/h at the part [D, unmeasured], fits the 60 s
         column at 10 ppb/°C and uses up the 120 s one. 120 s opens only with a measured dF/dT ≤ ~5 ppb/°C, or an
         enclosure measured to give ≥ ~5× at a 24 h period.
       - **Peak inside an rms budget:** the step and ramp lines bound a peak. That is conservative for rare events and
         near-full for sustained ones such as the diurnal ramp.
       - **Relation to σ_y ≤ 3e-10 over 30–300 s:** that line stays, as the duty-cycled fallback and as an independent
         steady-capture check. The new lines are stricter on σ_y (~2×) and are what steps and ramps are scored against.
       - **Projected, broadcast-aided, for a part meeting the 60 s column:** ~30 ns rms on today's one-channel transfer
         (F = 28.2 ns), ~27 ns at the stretch. 20 ns needs a better transfer too; that is not a HAT item.
       - **Today's i210 cards against the 60 s column [M inputs]:** fan edge 14–780× over, CPU-load ramp ≥ 45× (the onset is a lower bound: −75 ppb was still climbing, unsettled at 10 min; amended 10-19, the lead via Caleb, f99c993),
         wander 24–80×.
       - **Board consequences, all [D]:**
         - the fan never switches: duty fixed at boot, and sized so that no thermal trip is reached in the worst-case
           enclosure. Any trip is logged as an event and the clock is flagged degraded across it;
         - the still-air cover is required even with a fixed fan, because a TCXO is itself airflow-sensitive (sensor-to-
           crystal gradient);
         - an analog-compensated TCXO is now close to a requirement: a DCTCXO's update step must be ≪ 0.36 ppb and
           shown by the screen below;
         - record the chosen part's dF/dT and compensation step size beside the spec, to replace the assumed
           10 ppb/°C.
     - **Verification:** `tools/xoadev.py` on the assembled HAT, in the enclosure, LOCKED rows, with captures running
       and through at least one sun/shade cycle at FoB1. Report σ_y at 30, 100 and 300 s with the TMP117 trace beside it.
     - This does not change the charter's OCXO non-goal. That page argues for a continuous ATSC pilot carrier on the
       second SDR as the flywheel instead [D, pending the pilot frequency arm]. *Amended 2026-10-11 (the lead's
       5e03a82/fb1266d, from Survey's measurements):* on one RTL-SDR today the pilot flywheel is ~2e-10. That
       **reaches the knee (~23 ns), not OCXO class**; the floor needs ~10× better single-dongle frequency recovery. The
       transmitters are fine (≲ 1e-11 at 1 h); the receiver chain is the cost.
3. **Every PEROUT is buffered by a 74LVC1G08 (AND) with an enable from the Pi.** The enable gives a *driven-low* off state.
   **Not a tri-state buffer**: high-Z is exactly the undefined load RULE 2 forbids. The fast gate also sets the edge rate
   that the UHF comb level depends on (memory `bbg-two-board-split`).
   *Amended 2026-10-07 (the lead's review), two caveats on the buffer:*
   - **The enable alone is not a defined state.** With the enable HIGH and the SDP at `func=NONE`, the output follows
     whatever the pin latched: high, low or high-Z. A **weak pull-down on each SDP→gate input** settles the high-Z case.
     It cannot override a pin that latched *driven* high, so **the enable must stay low until `establish()` has armed the
     pin**. That is software discipline the board can only support, not enforce.
     ⚠ **Strap interaction [DS, checked 2026-10-07 in doclib `333016-…I210-Datasheet-v-3-7`, Table 2-11 and word 0x29]:** PCIe disable needs SDP1 low **and** `en_pin_pcie_func_dis` (0x29.15) = 1b; SDP3 controls AUX_PWR only if `nvm_alt_aux_pwr_en` (0x29.13) = 1b; **both default to 0b**, and flash-less mode runs on defaults unless the iNVM sets them. So the pull-down is safe **provided the iNVM image leaves 0x29.15 and 0x29.13 at 0b** — and the iNVM has a lock-out after programming (§1.4.4), so get that image right the first time. Original caution: that pull-down sits on the **SDP1 (PCIe_DIS) and SDP3 (AUX_PWR) strap
     nets**, which have internal pull-ups and are sampled at reset. It is safe **only if the iNVM disables both strap
     functions** (0x29.15, 0x29.13). Otherwise a pull-down on SDP1 can come up with PCIe disabled. Confirm in the
     datasheet and the iNVM image before fab, or isolate the pull-down behind a reset-released switch.
   - **The gate is in the comb's edge path, so it is part of δ.** The 74LVC1G08's tPLH ≠ tPHL adds directly into the
     edge asymmetry (212 ± 20 ps at SDP0 LOW), and it varies by part, lot and temperature. So: **record the buffer part
     (and lot, where known) beside every δ measurement** (CLAUDE.md: "record what you did not set"). Prefer a gate family
     with a small, specified skew, and lay out the comb's edge path so both polarities see the same gate.
4. **The divider bank is synchronous logic clocked by the SDP edge itself:** counters or a small CPLD. **Never an MCU that
   resamples the edge**, which would add its own clock's jitter.
   - **Arm B (default):** SDP1 = **32 kHz** (bench-validated); COMB = SDP1; LF_COMB = **÷5 → 6.4 kHz**.
   - **Arm A:** SDP1 = 800 kHz; ADC_CLK = SDP1; COMB = ÷25; LF_COMB = ÷125.
   - All of these are legal per `comb-divider-chain-and-adc-clock.md` (N has at most one factor of 2; both combs null-safe).
   - ⚠ **Open:** an odd divider (÷5, ÷25) does not give 50 % duty from one edge. Duty matters to the δ / even-odd work, so
     the divider's final stage must be designed for duty (a both-edge or ÷2-last stage, while keeping N legal), not left to
     chance [D].
   - *Resolved for ÷5, 2026-10-12 [D]:* clock the counter on **both** edges of SDP1 (64,000 edges/s) and toggle LF_COMB
     every 5 edges, giving 6.4 kHz. Each output half-period is 5 SDP1 half-periods: 3 high + 2 low, then 2 high +
     3 low. So the output's duty error is one SDP1 asymmetry δ in absolute time (~212 ps), no worse than the comb's
     own. **Reset the counter synchronously on the PPS** so LF_COMB's phase is defined each second; otherwise a
     free-running ÷5 has five possible phases and the one it lands on depends on power-up.
5. **Hardware readback of both PEROUTs,** because sysfs keeps saying "armed" after an igb reset or a step [M]:
   - **SDP0 is already read back** by the GNSS receiver's EXTINT (TIM-TM2 timestamps it every second);
   - **SDP1** is divided to 1 Hz into **SDP3 (EXTTS1)**.

   *Amended 2026-10-07 (the lead): the ÷N readback needs a defined phase.* A free-running SDP1÷32000 shows that the
   comb has been **lost**, but not its **epoch**. **Reset the readback counter synchronously at a PPS edge (SDP0)**, so the
   EXTTS1 timestamp also measures the comb's phase against the second. That turns a liveness check into a
   comb-epoch monitor, the hardware counterpart of `comb-pulse-offset-monitor.md` [D]. The same PPS-gated reset is the
   natural way to give the comb dividers themselves a defined phase.

   *Added 2026-10-25 (the lead, FoB1) [M; Bob attributes the cause to the unbracketed card rocking in its slot, item 9]:* after a PCIe link loss, sysfs kept printing the pins armed (`2 0` / `2 1`)
   with nothing behind them, and EXTINT going silent was bbgld's only symptom. That is the case this readback exists
   for. bbgld should also probe the PHC itself, not only its pin configuration: a `clock_gettime` on /dev/ptp0 that
   errors or stops advancing, plus the kernel's PCIe link-loss line, so the alarm says *PCIe lost* rather than
   *GNSS lost* [D].

   That uses both EXTTS channels (SDP2 = GNSS, SDP3 = readback). Bob's clock-to-clock cross-connect takes SDP3 back
   through a 0 Ω option, so the two uses are exclusive per build [D].
6. **GNSS on a UART, not USB.**
   *Field evidence, 2026-10-29 (the lead) [M]: radio lease handovers punch holes in EXTINT while LOCKED.*
   - **NewHat** (EVK-F9T over USB): 5.7 s (03:36:13–18Z), 1 s after a contobs segment started at 03:36:12Z; and 6.1 s
     (03:37:58–38:04Z), at that segment's kill.
   - **MadHat:** 2.6 s at 04:02:58Z, 1 s after its 04:02:57Z segment start. It showed no gap at three other starts or
     ends since 10-28 21:00Z.
   - All of these are under bbgld's ~10.5 s HOLDOVER trip, and none is SD-related; it is a timing-path effect of the
     handover itself.
   - **Two candidate mechanisms [A]:** (i) bbgld's worker teardown and reopen blocking the TM2 reader; (ii) USB bus
     contention while a dongle closes or opens, stalling a **USB-attached** GNSS receiver's TIM-TM2 stream.
   - **How to separate them [D]:** run N handovers, with no SD load, against tm2raw. If the *raw frames' arrival
     times* gap too, it is the transport (ii). If raw frames arrive continuously while bbgld's rows gap, it is bbgld
     (i).
   - ~~**For the HAT:** (ii) is exactly what this item's UART decision removes. The receiver is not on the same USB root
     as the dongles, so a dongle open or close cannot stall TIM-TM2.~~ *Narrowed 2026-10-29 (the lead's sysfs topology)
     [M]:*
     - On both hosts the handed-over dongle sits on the OTHER RP1 xHCI controller from the GNSS receiver. NewHat: the F9T
       is on bus 1 with NESDR1, and BBG0 on bus 3 with the USB Wi-Fi. MadHat: the X20P is on bus 1, BBG2 on bus 3.
     - So a transport stall at the receiver would have to be **RP1-wide or host-side** (IRQ, CPU, a kernel lock at device
       close), not same-bus contention.
     - **The Pi 5's UARTs are on RP1 too, and a UART FIFO holds tens of bytes, not seconds** [A]. ~~A host-side stall would
       overrun a UART GNSS link *faster* than a USB one.~~ *Narrowed 2026-10-29 (Hardy):* that holds only for a stall
       that blocks **interrupt servicing**. A process-level stall (a blocked reader, or userspace zram thrash) leaves the
       UART ISR draining the FIFO into the kernel's ~64 kB tty buffer, which holds ~10 s of UBX [A]. Which kind the
       10-29 stalls were is open, so the acceptance test below decides it, not this argument. So the UART decision does
       **not** by itself protect TIM-TM2 from this, and
       the HAT's protection has to be the **i210's hardware EXTTS** (SDP2 ← TIMEPULSE). That latches the edge in the NIC
       independently of host stalls, provided the kernel EXTTS queue is deep enough to ride out ~10 s at 1 Hz (open [A]
       item: queue depth). TM2 over the UART becomes the secondary path.
     - Also: NewHat's bus 3 carries the Wi-Fi, so a dongle close there could stall the network of a remote site.
   - **Latency classes as hardware requirements (2026-10-29, for the lead's `realtime-latency-budget.md`) [D]:**
     1. **Every timing measurement is latched in hardware at its source:** EXTTS in the i210, and TIM-TM2's EXTINT
        timestamp in the receiver. Host latency can then only **delay** a measurement, never **change** it. This is
        what makes the latency plan's "the decision goes stale, not the data" true on this board.
     2. **Every link between a latch and bbgld buffers at least 2 × its path's SHED time at its data rate, without
        loss:** the kernel EXTTS queue (the open [A] item, queue depth) and the GNSS serial path, for both UBX and TM2.
        **Acceptance FIRES it:** SIGSTOP the reader for 2 × SHED, then require zero lost EXTTS events and zero rcvTow
        jumps. That test also decides the UART-vs-host-stall question above.
     3. **The GNSS link shares no path with dongle USB traffic** (the UART), pending the usbmon result on whether a
        dongle close stalls the other xHCI. (i) is software, and the UART does not help it; it
     goes on bbgld's queued list (the radio handover must not share a lock or thread with the TM2 reader).
   - **First look from tm2raw (the lead, 2026-10-29) [M; mechanism D/A]:**
     - **IN** (lease grant, 03:36:13Z): a 5.697 s read pause, then 5 frames in ~100 ms with **consecutive** rcvTow.
       The data was delayed, not lost.
     - **OUT** (contobs killed, 03:37:58Z): a 6.087 s pause, then rcvTow jumps by 5, so **4 epochs, and their TM2,
       were lost**.
     - tm2raw records bbgld's read time, so it is not decisive on its own. But a ~64 kB kernel tty buffer [A] would hold
       ~6 s of a few-kB/s UBX stream [A]. So loss suggests the receiver's own TX buffer overflowed because the host
       stopped polling the bus, while delay-only suggests a blocked reader.
     - The hypothesis [D]: **IN = bbgld reader block, OUT = USB transport stall.**
     - usbmon on the F9T's and the dongle's endpoints across ~5 handovers decides it (a scoped bench test for Bob).
       The F9T's TX buffer size is undocumented in UBX-21040375 [checked].
   ⚠ **Requirement added 2026-10-09: EXTINT gets its own clean, monotonic edge, isolated from the injector**
   (`docs/measurements/2026-10-08-f9t-tm2-tow-short-900ms.md`, last sections).
   - **What was measured on NewHat's bench wiring.** There, i210 SDP0 drives the ZED-F9T's EXTINT **and** the
     injector/combiner. On **~44 % of seconds** the F9T saw rise, fall and rise again within one 8 ns tick: `count`
     stepped +2, and the falling edge sat −8 ns from the reported rise. TIM-TM2 reports the last rise, so those seconds
     read **16.3 ns later** than clean ones, leaving a **~7 ns bias** in the steered PHC plus inflated EXTINT scatter
     [M, the lead].
   - **A candidate mechanism [D, Caleb, 2026-10-09].** On the bench, SDP0 is **teed** to the high-Z EXTINT input and the
     ~50 Ω injector leg. The reflection from the mismatched branch puts a dip on the edge near threshold (a stub of
     ≈ 1.6 m is implied), and an input quantized to 8 ns catches it or not depending on the sub-tick phase. That predicts
     a bench test: unplug the injector leg from SDP0 and the glitch rate should collapse. *Caveats (Caleb, 2026-10-09):*
     - It needs hands at FoB1, and it is a **change notice**: it removes the PPS from BBG0's L leg, so NewHat's watermark
       PPS proof fails for the duration. That is expected, not a fault. Tell Survey and the lead first.
     - **Record the cable lengths first** (fixed-delay inventory G4/W2).
     - **Read the result per configuration.** A collapse places the reflection on the injector branch. **No collapse**
       places the mismatch on the EXTINT cable itself (an open end at the high-Z input, ringing back); only a
       cable-length change separates those. The HAT's Schmitt input plus source termination covers both. **The general rule it
     gives: never tee a PPS to destinations of different impedance.**
   - **What was not seen.** MadHat's ZED-X20P on different wiring shows no such glitch [M]. So the cause (drive, line
     or receiver input) is **not yet known**.
   - **Requirements on the HAT [D]:**
     - **A dedicated driver for EXTINT, separate from the injector's PPS driver.** Two gates fed from SDP0, not one gate
       fanned out (diagram above, to be revised), so the coax and combiner load and its reflections never sit on the
       EXTINT net.
     - **Clean up the edge on the way in:** a Schmitt-trigger input stage between SDP0 and both drivers, which also
       covers the LWDO-SDR chatter lesson.
     - **A short trace from the driver to EXTINT, series-terminated at the driver** (~22–47 Ω; Caleb suggests 33–47 Ω), so the edge is
       monotonic at the receiver pin. The u-blox input is 3V3 and not 5 V-tolerant (`logic-level-interfaces.md`).
     - **A u.FL test point at the EXTINT pin,** so the edge can be scoped where the receiver sees it. Ringing that is
       invisible at the driver is the expected failure.
     - **Logic-level margin at EXTINT (added 2026-10-24, from Caleb's FoB1 hypothesis) [DS]:**
       - The ZED-F9T needs **Vih ≥ 0.8 × VCC**, which is **2.64 V** at 3.3 V (datasheet UBX-18053713).
       - The i210 guarantees its SDP outputs only **VOH ≥ 2.4 V at −6 mA**, and ≥ VCC3P3 − 0.2 V (≥ 2.77 V at its
         2.97 V minimum supply) at −100 µA (datasheet 333016 rev 3.7, Table 11-4, note 3).
       - Interpolating between those two points, the guaranteed SDP HIGH falls below the F9T's Vih at roughly
         **2 mA of DC load** [D, worst-case corner]. So **an SDP pin that also feeds a DC-coupled RF load cannot be
         guaranteed to clock a ZED-F9T EXTINT at all.** That is FoB1's wiring today, and MadHat's SDP0 sources
         ~33 mA there (`bench-watermark-buffer.md`).
       - **HAT requirement:** EXTINT is driven by its own CMOS buffer into the CMOS input alone, with no DC load, so
         VOH ≈ VCC − 0.1 V. The buffer runs from **the same 3.3 V rail as the GNSS module**, so Vih tracks the
         driver. Acceptance measures the HIGH level at the EXTINT test point against 0.8 × the module's VCC, with
         ≥ 0.3 V of margin [A on the margin].
   - **The same rule for every PEROUT destination:** each destination (EXTINT, injector PPS coax, comb coax, the
     readback counter) hangs off **its own** buffer output, each source-terminated. The injector legs especially get
     their own drivers.
   - **Separate drivers isolate the edges, not the phase (the lead, 2026-10-13).** On MadHat a +250 ms SDP0 phase shift,
     meant to move the watermark PPS, also moved EXTINT and forced HOLDOVER for ~2 min (reverted, no step). Today both
     are one pin.
     - **A third PEROUT for EXTINT is not available:** the igb driver exposes two periodic outputs on the i210, and they
       are SDP0 (PPS) and SDP1 (comb) [checked 2026-10-13: mainline `igb.h` defines `IGB_N_PEROUT 2`, `IGB_N_EXTTS 2`,
       `IGB_N_SDP 4`, and `igb_ptp.c` uses them for the i210].
     - **The requirement is narrower than a movable PPS (the lead, 2026-10-13):** the injector PPS must not share a
       driver with the EXTINT PPS, so either can be changed or diagnosed without disturbing GNSS discipline. The
       +250 ms shift was a diagnostic, not a product need: it tested whether a 1 Hz step of 0.3–3 ns in PN511 timing
       comes from SDP0 conducted into the RF path or from the GNSSDO PPS on SDP2. Both are 50 % squares with edges at
       :000/:500, so only moving SDP0 separates them. Caleb runs that test on today's hardware in CALIBRATING mode.
       **So the movable PPS below is an OPTION, not a requirement.**
     - **Option [D]: derive the injector's PPS from the divider bank, with a programmable delay.** The bank is
       already clocked by SDP1 and reset synchronously by SDP0 (item 4, ÷5 resolution). A counter that fires a 1 Hz
       pulse a set number of SDP1 edges after the SDP0 reset gives an injector PPS whose phase is settable over I²C in
       15.625 µs steps (one SDP1 half-period). A 250 ms shift is 16,000 edges, so a 16-bit count covers the whole
       second. EXTINT stays on SDP0, untouched.
     - **What it costs:** the injector's PPS edge becomes an SDP1 edge, not an SDP0 edge. That is acceptable because the
       PPS's job is to say *which* comb edge is the second, and this pulse is a comb edge with a known count from SDP0.
       The count must be **recorded beside every capture**, in bbgld's operating-point sidecar beside the pin state
       (RULE 2: set it, then record it). The pulse's width is a
       further count.
     - **Fallback:** a 0 Ω select between this and SDP0's own driver, so the bench-proven arrangement stays available.
       *Note 2026-10-20:* under item 11 (matched SDP0 delays, Bob), this option's PPS cannot be delay-matched to EXTINT,
       so the matched SDP0 branch is the default; see item 11.
   - **Acceptance [D]:** on the assembled HAT, the TIM-TM2 `count` steps **+1 on ≥ 99.9 % of seconds**, and the falling
     edge sits at −500 ms, with **no −8 ns population**. That is the same per-sample discriminator that found the fault.
     Run it with the injector connected **and** disconnected; the result must not change (RULE 2's invariance).
   - ⚠ **Added 2026-10-16 (the lead, NewHat), mechanism CORRECTED the same evening:** read the EXTINT pulse width back
     from TM2 every second.
     - **What happened [M].** NewHat's EXTINT is driven by the i210 SDP0 PEROUT, a 1 Hz 50 % square (pins: SDP0 `2 0`,
       SDP1 `2 1`). Neither the card nor bbgld sets a width, and igb offers no other duty. Normal rows read fall − rise =
       ±500,000,0xx ns (2,955 rows from 20:00Z; the sign is the N/S state). From 09:22Z, some rows read
       **+489,999,98x ns** with the phase at **+10,000,0xx ns**, and TM2 `towMsR` ending in …010. In those rows **TM2's
       RISING timestamp is displaced by +10 ms** while the falling edge stays in place. They occur in the S state, at a
       latency of ~1025–1041 ms. bbgld refuses them, but each one forces a frequency hold.
     - ⚠ **Retracted wording.** Both the first notice and the first version of this bullet called it *"falling-edge
       pairing of a 10 ms pulse"*. **There is no 10 ms pulse, and the flagged rows are not falling-edge pairing.** A
       falling edge taken as the phase would read +500 ms, not +10. An earlier clause here, *"pair on TM2's
       rising-edge flag"*, is withdrawn as a fix: the flag was set on those rows.
     - **Cause open [the lead].** Either there is something on the EXTINT line at +10 ms, or it is a receiver artefact.
       TM2 reports the last rise, so **a spurious second rising edge ~10 ms after the true one** would produce exactly
       this signature [D]. That is the same family as the 10-09 ringing finding above, on a longer timescale. The HAT's
       dedicated, series-terminated EXTINT driver and the u.FL test point at the EXTINT pin are the provisions that
       separate the two causes: put a scope on the test point during a flagged second.
     - **Live suspect: TIMEPULSE coupling onto EXTINT (the lead, read-only F9T readback 2026-10-18 ~21:32Z) [M config,
       D mechanism, not proven].** NewHat's F9T has **TP1 at a 10 ms pulse width** (RAM config) and TP2 enabled at
       100 ms. The stray rises sit at exactly +10 ms, which is TP1's falling edge. A TP1 edge coupling onto the EXTINT
       line (shared ground return, adjacent routing, or a crosstalk path in NewHat's ad-hoc wiring) would put a
       spurious rise there. ⚠ This would correct the *"there is no 10 ms pulse"* in the retraction above: no 10 ms
       pulse on the EXTINT *drive*, but there is one on the module's TP1 output.
       - **Width-tracking evidence (the lead, 2026-10-18) [M, NewHat TM2 logs]:** strays at **+100 ms** ran 1,100–2,100
         rows per file until the 10-09 15:06Z RAM write of TP1 from 100 to 10 ms, then never recurred. Strays at exactly
         **+10.0 ms** appeared from 10-16 09:22Z (13k+ rows). So the stray offset has followed TP1's width once already.
         That makes TP1 the leading suspect, not yet proven by a scope or a second width step. It does not yet say
         whether the path is the module's firmware or coupling on the wiring.
       - **What the record says about NewHat's TP1 wiring [D, bounded].** The FoB1 bring-up plan
         (`fob1-bringup-checklist.md`) draws **F9T PPS out → i210 SDP2** as an optional EXTTS cross-check. SDP2 has read
         unarmed (`0 0`) since at least 10-09, so if that wire exists it is a TP1 run ending in an undefined,
         unterminated input. That is the worst case for edge ringing and crosstalk. Bob's 10-18 confirmation of the FoB1
         RF chain (via Survey) covers the injector legs and does not mention it either way. The carrier board is not
         named anywhere in the record. The 10-02 photo shows the module in an aluminium case beside the Pi, and its
         wiring cannot be read from it. So whether a TP1 wire exists and runs beside EXTINT is a question for Bob.
         *Update, 2026-10-19 ~00:10Z (Bob, via the lead):* the board is a **u-blox EVK-F9T**, and **TP1 sits next to
         EXTINT on its pinout** [Bob; the lead is checking it against the u-blox docs, and nothing is cached in doclib
         yet]. If confirmed, the adjacency is on the evaluation kit's own connector, not only in our wiring. So the
         HAT rule below applies at the module and connector, not just to trace routing. Whether the ZED-F9T's own
         TIMEPULSE and EXTINT pads are adjacent is [A] until checked against the integration manual.
         *Verified 2026-10-19 (the lead; re-read by Hardy from the cached docs, doclib group bbg) [M, datasheet]:*
         - **EVK-F9T-20 user guide (UBX-21040453 R02), 14-pin front connector:** pin 6 TP2, **pin 7 EXTINT**
           ("connected directly to the module pins"), **pin 8 TP1**, pin 9 EXTINT2. So TP1 is next to EXTINT, as Bob
           said. But EXTINT sits **between** TP1 and TP2, and TP2 (100 ms, enabled) has never produced a stray. So
           adjacency at this header does not on its own explain why only TP1 couples [D].
         - **What is TP1-only on the EVK:** TP1 also drives a buffered SMA ("Time pulse connector"; J7 raises its drive)
           and the blue TP1 LED. A candidate [D, untested]: TP1's falling edge switches the LED and SMA-buffer current, and
           the resulting ground bounce on the EVK moves EXTINT's threshold. The other candidate is whatever is actually
           wired to TP1 at FoB1, e.g. a cable from the TP1 SMA to the unarmed SDP2. The guide also limits 3.3 V interface
           cables to **25 cm**. Whether NewHat's EXTINT comes off this header at all is still Bob's to say.
         - **ZED-F9T-00B datasheet (UBX-18053713 R08), pad order along one edge:** 50 SAFEBOOT_N, **51 EXTINT**, 52 EXTINT2,
           **53 TIMEPULSE**, 54 TIMEPULSE2 (corner). So at the module, EXTINT and TIMEPULSE are **next-but-one, with
           EXTINT2 between them**, and TIMEPULSE2 is adjacent to TIMEPULSE. The ground pads are central, so no ground pad
           can be placed between 51 and 53.
         - ~~**HAT rule at the footprint [D]:** use EXTINT2 (pad 52) as the guard. If unused, tie it to a defined level,
           as the integration manual specifies for an unused EXTINT2 [A until that manual is read; it is not yet
           cached].~~ ⚠ **Retracted 2026-10-19 (the lead; re-read by Hardy):** the ZED-F9T integration manual
           (UBX-21040375 R04, §3.6.5) says of EXTINT and EXTINT2: *"Leave open if unused, this function is disabled by
           default."* It gives no level to tie pad 52 to, and an open pad is not a guard. The [A] resolved [M] in the
           other direction.
         - **HAT rule at the footprint, corrected [D]:** leave pad 52 open, per the manual. The separation comes
           entirely from routing: fan EXTINT and TIMEPULSE apart right at the pads, with ground-pour stitching between
           the two traces from the first via. Using EXTINT2 for some other signal would not help, because a driven
           neighbor is the problem, not the cure. TIMEPULSE2 (pad 54) is disabled in config and left unrouted or tied off. Give the HAT no
           LED or other load switched by the TIMEPULSE that feeds SDP2. A status LED, if wanted, comes from a separate
           buffered copy with its own return, away from EXTINT.
       - **How FoB1 is actually wired, from Bob's recall of his 10-02 photos (2026-10-19 ~00:40Z, via the lead) [Bob,
         unmeasured]:** EXTINT (header pin 7) and TP1 (pin 8) both come off the EVK-F9T's 14-pin header. Bob **twisted
         EXTINT, TP1 and GND together** for the run to the i210 SDPs. He believes TP1 lands on **SDP3** (unarmed, `0 0`),
         not SDP2 as the bring-up plan drew it. This supersedes the "record says SDP2" reading above.
         *Measured 2026-10-19 00:40:20Z (the lead, Bob-approved) [M]:* with SDP3 armed as EXTTS for 12 s (`sdpin.py`),
         then released, it read 24 events: width 10.000 ms, period 1.000000 s, rise on the PHC second. So **TP1 is on
         SDP3**, and SDP2 is unwired. Pins were left at SDP0 `2 0`, SDP1 `2 1`, SDP2/SDP3 `0 0`, and EXTINT rows were
         unbroken. Full-resolution FoB1 photos (main dfe15bb) show the EVK-F9T and a white/maroon/black lead leaving
         its 14-pin connector toward the NIC. The twist itself is still Bob's account.
         - **Leading mechanism now [D]:** TP1→EXTINT crosstalk inside the twisted bundle. A twist puts the two signal
           wires in contact along the whole run, and TP1's falling edge reaches an unterminated, unarmed input at the
           far end. It explains TP1-only: TP2 is not in the bundle. The LED/SMA ground-bounce candidate is outranked,
           not excluded.
         - **A second hazard on that wiring [D]:** SDP3 is an i210 strapping pin (`i210-pinout-verified`). A GNSS PPS
           driven onto it means its level at i210 power-up or reset is whatever phase TP1 happens to be in. That is a
           boot-time strap risk on NewHat, separate from the strays, and a further reason the HAT never routes a
           GNSS output to a strap pin. Two qualifiers (the lead): `i210-pinout-verified` records the straps as
           NVM-controlled, which would dissolve the concern, but that is not verified for SDP3 on NewHat's card
           (`001b21f04ae4`). And NewHat has booted on this wiring since bring-up with no PCIe failure on record. That is
           evidence, not proof, because a strap error would be intermittent, set by TP1's phase at reset.
         - **The TP1-off test now carries two predictions (Caleb, 2026-10-19) [D]:** the +10 ms strays vanish, **and so
           does the ns-scale double edge** (the 16 ns glitch, the 10-09 finding above). The reasoning: TP1's *rising*
           edge falls at the top of the second, the same instant as SDP0's edge on EXTINT, so crosstalk in the bundle
           would produce a coincident double edge. Today on-time rows glitch at 16.4 % and late rows at 0 %. If both
           vanish, the interim 16.3 ns glitch-delay workaround was compensating for the same bundle, not for SDP0's
           wiring alone.
         - **Result 2026-10-21 00:09–00:11Z (the lead) [M, NewHat, EVK-F9T, TP1 disabled in RAM]: TP1 off stopped ALL
           TIM-TM2, not just the strays.** There were 0 rows in 44 s. TP1 was reverted to ON, and bbgld was LOCKED again
           from 00:11:00Z; it had no GNSS input from 00:09:53 to 00:10:50Z. **Neither prediction above could be scored.**
           - **The datasheet does not explain it [DS, checked 2026-10-21]:** integration manual UBX-21040375 §3.10.3 says
             TIM-TM2 is output when the message is enabled and an EXTINT edge occurred. It takes its time source and
             delays from the CFG-TP-* group, but it states **no dependence on TP1 being enabled**.
           - So the two open mechanisms are **firmware gating**, where disabling TP1 also disables the time mark
             (undocumented), and **the bundle**. The bundle can't explain zero rows unless EXTINT itself depends on TP1,
             which the measured −500 ms falling edge (SDP0's own 50 % duty) argues against [D].
           - ~~**A RAM test that separates them [D]:** keep TP1 *enabled* but set its pulse length to 0, so the pin stays
             idle. If TIM-TM2 continues and the strays vanish, it is crosstalk. If TIM-TM2 stops, the time mark is gated
             on TP1's output state. The exact keys disabled on 10-21 should be recorded beside it.~~
             *Narrowed 2026-10-21 (the lead):* LEN = 0 with ENA = 1 separates only "gated on the **ENA config**" from
             "gated on TP1's **output edges**". It cannot separate firmware that watches its own output from the
             electrical bundle, because both go quiet when the pin idles. So it is an optional pre-visit step at most.
             **Only the pin-8 wire pull isolates the electrical path:** TP1 stays enabled and toggling, with the wire
             disconnected.
           - **The keys written on 10-21 (the lead) [M]:** only `CFG-TP-TP1_ENA` (0x10050007), RAM layer. It went 1 → 0 at
             ~00:09:55–57Z and back at ~00:10:45–47Z, both ACKed. LEN_TP1 = LEN_LOCK_TP1 = 10000 µs and PERIOD_TP1 = 1 s
             read the same in all four VALGETs.
           - **Physically removing TP1 at EVK pin 8** (FoB1 visit 1) keeps TP1 enabled in firmware. So it tests the
             bundle *without* the firmware question, and is cleaner than the RAM disable was.
           - **Result, FoB1 visit 1 (the lead, 2026-10-24) [M]: outcome (B).** The TP1 wire was pulled at EVK pin 8 at
             ~22:31Z with TP1 still enabled. TM2 kept flowing **~80 s**, then stopped at 22:32:19Z. It resumed within
             seconds of reconnecting at ~22:38Z. The wire was left connected, and the replacement harness waits for the
             visit-2 scope.
             - **Firmware gating on the ENA config is excluded,** because TP1 stayed enabled and driven.
             - **Open rivals:** TP1 coupling; a ground return shared with the TP1 conductor; pin-7 seating.
               - The ~80 s delay argues against seating, which would act at once.
               - The EVK is also USB-grounded to the Pi, which weakens the shared-ground rival [D, check the photo].
               - The 10-21 RAM disable stopped TM2 within ≲ 6 s, so the two removals did not act alike. That
                 difference is itself a clue.
             - **Separating receiver from bbgld first [D]:** check whether the receiver stopped *emitting* TIM-TM2 or
               bbgld stopped *accepting* it. The raw TM2 frame log (tm2raw) for 22:31–22:38Z answers that, along with
               the last frames' edge flags, count and accEst. An 80 s delay is more like a gate or filter settling
               than a wire.
               *Answered (the lead, tm2raw) [M]:* **the receiver stopped emitting.** Frames came every second until
               22:32:19Z (~~count +2 per frame~~, flags 0xcd, accEst 14), then none for 360 s, while RAWX continued (303
               lines in the gap). The ~80 s of post-pull rows tracked the PHC normally (−18 to +10 ns), so SDP0's edges
               still reached EXTINT after the pin-8 conductor came off. The record reads "stops ~80 s after the pin-8
               conductor is removed; mechanism open". Bob has been asked whether the harness was handled at ~22:32Z.
               *Later evidence (the lead, NewHat, 2026-10-31/11-01) [M]:*
               - EXTINT phase sat at **exactly +10.000 ms for 12 h** (03Z–15Z 10-31) while the PHC drifted 13.6 ms. Since
                 then it has wandered ±7 ms off the network arms. fall − rise reads 490–500 ms.
               - An edge held to the GPS second while our PHC moves is **not SDP0's**: TM2 was timestamping a
                 receiver-locked edge at +10 ms, TP1's width. So the F9T's EXTINT is still not reliably clocked by our
                 pulse on this wiring.
               - That fits the level-margin mechanism (SDP0's HIGH below Vih, with TP1's edge coupling in) [D], and makes
                 the visit's pin-7 DMM reading and SDP0 isolation the deciding fix.
               *Corrected (the lead):* "+2 per frame" was the last three frames only. The count deltas are mixed in
               both windows: pre-pull (22:25–22:31Z) 185 × 1 and 174 × 2; post-pull 48 × 1 and 31 × 2. That is 51 %
               vs 60 % singles, ~1.6σ on 80 samples [D], so indistinguishable. **Every frame in both windows is in the
               LATE regime** (fall − rise ≈ +500 ms), so the on-time −8 ns double-edge signature cannot occur in
               either. Caleb's second prediction (the double edge vanishes without TP1) is **untested**: there are no
               on-time rows.           - **HAT consequence:** none for the design. On the HAT, TIMEPULSE is always enabled because it is SDP2's
             EXTTS input, and it is never bundled with EXTINT. But **never disable TP1 to cure an EXTINT problem** on
             this receiver family until the mechanism is known; on 10-21 it cost ~1 min of GNSS input to a LOCKED clock.
         - **MECHANISM FOUND (the lead, NewHat, 2026-11-06 02:30Z, Bob's go) [M]:** TP1's **falling** edge couples into
           the EXTINT conductor through the twisted EXTINT/TP1/GND run.
           - While our SDP0 drive is HIGH, the coupled kick dips EXTINT below threshold, and its recovery registers as
             a second rising edge after ours. TIM-TM2 reports the LAST rising edge, so the stray masks our pulse.
           - While our line is LOW, the same kick does nothing.
           - Evidence: the TM2 edge count is +1/s or +2..3/s depending on our phase, and stray fall − rise =
             490 ms + h.
           - **The test that closed it:** TP1's width set 10 → **700 ms** (RAM only; it reverts on a power cycle), which
             moves its falling edge into our LOW half. Result: **0 strays, 188/188 honest EXTINT.**
           - It is consistent with the marginal-VOH reading [D]: a weak HIGH is what a small kick can dip below Vih.
           - It also explains outcome (B) of the pin-8 pull only partly. The ~80 s delay before TM2 stopped is still
             unexplained.
         - **HAT rule [D]:** never bundle or twist a pulse output with EXTINT. Each timing signal runs as its own
           controlled trace or coax with its own ground return: signal plus GND, never signal plus signal. On the HAT
           the board-level rule above already covers this, and on any bench wiring it applies to the cables.
       - **A discriminating test needs no scope [D]:** change TP1's width again (RAM only; the lead proposes 7 ms, a value
         no population has occupied). If the stray offset follows it, coupling is confirmed. If it stays at +10 ms, TP1 is cleared. If TP1 drives nothing, disabling it is then the candidate fix. It is a receiver config
         change, so it needs a change notice and is Bob's call while NewHat is deployed.
       - **Layout requirement for the HAT, whatever the outcome [D]:** route TIMEPULSE/TP2 and EXTINT as separated,
         ground-guarded traces with their own return vias at the module. Do not run them adjacent or in a shared
         connector pair. Configure every TIMEPULSE output the HAT does not use as disabled, and record the TP1/TP2
         width and enable state with the operating point. The HAT uses only TP1→SDP2 (item 6 routing), so TP2 is off.
         Acceptance: the TM2 +1 edge count holds at ~100 % with TP1 at its operating width.
     - **TM2 edge count, remote [D, the lead, NewHat `extint-20261013T133830Z.csv`]:**

       | rows | count +1 | +2 | +3 |
       |---|---|---|---|
       | good | 58 % | 42 % | ~1 % |
       | bad | 0.8 % | 77 % | 22 % |

       So bad seconds carry about one extra edge, as a spurious rise predicts.
       **The good rows' +2 population is not new:** it matches the 10-09 finding above, where on ~44 % of seconds there
       was a rise, a fall and a second rise within one 8 ns tick, on the same host and the same tee'd wiring. So the
       baseline already carries the ns-scale double edge, and the bad seconds add one more edge at ~10 ms. **Both
       point at the EXTINT line's edge integrity on NewHat's wiring**, which is what the dedicated driver is for.
       Suggestive, not settled: check the +1/+2 split on MadHat's TM2 too. The scope test waits about a week,
       because NewHat is at FoB1.
       **MadHat contrast, checked the same evening [M, the lead, `extint-20261013T133808Z.csv`, on gt at `/exp/lead/bbgld-archive/madhat-20261219/` since 2026-12-19]:** 268,676 increments of
       +1 and only **38 of +2**. There is also a tail of +3..+15 (~2.8k), which reads as logging gaps, not edges. So the
       F9T counts one rise per second when its wiring is clean. NewHat's 42 % +2 baseline belongs to **NewHat's EXTINT
       wiring**, not to TM2 semantics. That supports the dedicated EXTINT driver as a requirement [D]. The scope check
       on NewHat's line is still the confirming test.
     - **Interim software workaround on NewHat (Bob's call, the lead, verified 2026-10-17 16:23:41Z):** bbgld's EXTINT
       glitch delay is pinned at **16.3 ns** in `/etc/bbg/policy.json`, applied in the N TM2 state only. There was no
       hardware or pin change. It corrects the known double-edge offset on NewHat's wiring and nothing else. **The HAT
       must not need it [D]:** the acceptance line above requires no −8 ns population, so a HAT build that only
       passes with a glitch-delay correction has failed acceptance.
     - **Requirement [D]:** bbgld checks **fall − rise = the configured width (500 ms on the i210) within a stated
       tolerance**, every second, and flags any mismatch. The check costs nothing, because TM2 already timestamps both
       edges, and it is what caught these rows (490 ≠ 500 ms). Record the width beside the pin state in the sidecar
       (RULE 2). The acceptance line above stands as written: the falling edge sits at −500 ms on the i210.
   - **Why:** TM2-over-USB latency was irregular, and latency sets the loop's gain margin [M]; the root cause of the stall
     is open.
   - ⚠ **Added 2026-10-18 (the lead, MadHat, read-only): the "EXTINT gaps" are whole-stream DELIVERY stalls [M].**
     - **The count:** 274 gaps (EXTINT csv rows more than 2.5 s apart) in the 6 h before 13:31Z plus the contobs trial.
       In every one, the receiver's **entire** serial stream stopped reaching bbgld, RAWX as well as TM2.
     - **On resume:** `rcvTow` usually jumps by the gap length, so those epochs were lost. Some resume at tow+1, so
       those were delivered late.
     - **Lengths:** p50 6 s, p90 13 s, p99 24 s, max 36 s. There were 33–47 s stalls on 10-17 before any contobs ran.
     - **The suspect:** the lead's is a host-wide stall on MadHat, which contobs' own 3–13 s main-loop stalls also
       suggest [D]. These logs cannot separate the host-read side from the receiver's output side.
       ⚠ **Superseded the same day (Caleb) [M]: the stall is on bbgld's side, not the host's.** bbgld blocks on its LOCK
       or KF thread: the API's BrokenPipe tracebacks end in the same second as each gap, and the host was not frozen.
       The receiver counted every edge, and in the dropped class its TX buffer overflowed while bbgld was not reading.
       Caleb's lead suspect [D] is **MadHat's SD card**: mmc hung tasks in dmesg, 79 % full, ~23 MB stuck in writeback.
       NewHat has the same card model and is healthy.
       ⚠ **Narrowed later on 10-18 (Caleb's NewHat sampler) [M]: the mechanism reproduces on NewHat's healthy card.**
       The stall is the ticker's **retention `unlink`**, which deletes old files on the discipline path. The DiskWriter
       alone makes no gaps. So this is a bbgld design fault on both hosts, not one bad card. The software requirement
       below (no blocking I/O on the discipline loop, file deletion included) applies everywhere.
     - **Source:** recorded so far only in the shared memory (`madhat-research-host`, 10-18 entry). Cite the lead's
       measurement page once it lands.
   - **What the HAT does about it [D]:**
     - **Keep discipline off the serial path's timeliness.** TIMEPULSE on SDP2 is latched by the PHC in hardware, so a
       host stall delays an EXTTS event but does not move it, provided the kernel's EXTTS queue holds the stall. The
       queue depth is [A], to verify against the running kernel; it must cover ≥ 60 s at 1 Hz. TM2 rows carry the
       receiver's own time, so **a late row is still a valid row**. bbgld should accept and back-fill late rows by
       `rcvTow`, never treat lateness as loss.
     - **Make the timing port's payload small enough to survive a stall in the receiver's own transmit buffer.** Put
       TM2 and the timing messages alone on UART1. Move RAWX and other bulk output to a second port (UART2, or USB used
       only for bulk). A long stall then overflows the bulk port, not the timing port. The buffer size is [A], from the
       F9T integration manual, which still needs reading.
     - **UART, not USB, stands.** It removes the USB-CDC half of the suspect. It cannot fix a host-wide stall, which is
       why the two points above are needed as well.
     - **Software requirement beside the hardware ones (the lead) [D]: the discipline loop never does blocking I/O.**
       No disk write, log flush or API reply may sit on the thread that reads the receiver or steers the PHC. Logs go
       through a bounded in-memory queue drained by another thread, which drops and counts entries when full rather than
       blocking. If the SD card is confirmed as the cause, separate ports alone would not have prevented this.
     - **Node boot and forensics (added 2026-10-29, the lead, MadHat) [M]:** MadHat rebooted twice, at 12:46Z (planned,
       to clear the NANO1 wedge) and at ~13:01Z (cause unknown). It came up with SDP0 and SDP1 at `0 0`, so no PPS and
       no comb, and bbgld was STARTING with no EXTINT edges. MadHat has **no bbg-startup service, so nothing re-arms
       after a boot**, and **no persistent journal, so the unexplained reboot left no trace**. The node image therefore:
       - runs `establish()` (both pins, both DSAs, the comb gate ON) from a boot service ahead of bbgld (RULE 2);
         *Why it is not optional (the lead, 2026-10-29) [M]:* booting with pins at NONE is a **deadlock**. No PPS on
         SDP0 means no EXTINT edge, so no TIM-TM2, so nothing to step the PHC from, so nothing ever arms the pins. MadHat
         sat in STARTING until a human ran bbg-startup at 13:20Z. Now enabled there: PHC to TAI, both PEROUTs armed,
         TM2 fine step, LOCKED 13:20:54Z, comb proven from the RF. Better still, **bbgld establishes the pins itself in
         STARTING**: ~~coarse PHC from REALTIME, arm, then fine-step from TM2.~~ *(order corrected 2026-10-29, Caleb via the
         lead: a PHC step kills the frequency-mode comb)* coarse PHC from REALTIME, arm **SDP0** (PPS) so TM2 has an
         edge, fine-step from TM2, and only then arm **SDP1** (comb). Then no node depends on a separate unit
         having been installed [D].
       - keeps a **persistent, size-capped journal** (`Storage=persistent`, `SystemMaxUse=`), so a reboot or a freeze
         leaves its evidence.
       - **Sets the hardware watchdog above the worst storage stall (the lead and Caleb, 2026-10-29) [M config, D risk].**
         Both hosts run RPi OS's `RuntimeWatchdogSec=1m` on the BCM2835 timer, so a stall that starves PID 1's kick for
         60 s reboots the host **with no shutdown record**. mmc hangs have been reported at **> 120 s**. That makes the
         watchdog a candidate for MadHat's unexplained 13:01Z reboot [A, unproven]. ⚠ ~~**And the persistent journal makes
         this coupling tighter, not looser:** journald now fsyncs to the same congested card, and PID 1 logs through
         journald.~~ *Narrowed the same day (the lead):* systemd's PID 1 is believed to log to journald **non-blocking**,
         precisely so that a stuck journald cannot wedge its supervisor, and the kick and the disk write live in
         different processes. So "journald blocks → PID 1 misses its kick" is **[A], unverified**. What is certain is
         only that journald's fsyncs now land on the congested card. Either the watchdog timeout sits above the worst measured SD stall with margin, or the storage fix
         comes first. Keep the watchdog itself: it is the only recovery from a true hang. *Done on MadHat and NewHat 2026-10-29 (Bob's go):* `journald.conf.d/persistent.conf` with Storage=persistent,
         SystemMaxUse=200M and SystemKeepFree=2G overrides RPi OS's `40-rpi-volatile-storage.conf`. The HAT image ships
         it. A pstore/ramoops console on the Pi is worth a look for kernel panics [A].
     - **Node memory (added 2026-10-29, from the lead's NewHat overnight) [M event; cause A, strongly supported]:**
       - **The event:** at 05:11:45Z the whole NewHat host froze for ~31 s, 64 min into a contobs segment.
         - EXTINT went 31.1 s without a sample, LOCKED → LOCKED, with **no mode change logged**: bbgld's executive was
           frozen too, so its ~10.5 s HOLDOVER trip never ran.
         - tm2raw lost ~27 epochs.
         - contobs's chunk processing took 31,071 ms on a raw-kept tie epoch.
         - The gt → NewHat TCP probe failed throughout.
         - 646 MB of swap was in use on the 2 GB board. ~~The leading cause is swap thrash from contobs's tie worker
           (~278 MB per epoch).~~ *Narrowed 2026-10-29 (the lead) [M]:* the swap is **zram** (2 GB, 659 MB used), not the
           SD, so this was CPU/compression thrash, not card I/O. The **largest** consumer is **bbgad@pn511 at VmHWM
           734 MB**, spiking every 30 s session, ~2.5× contobs's tie worker. The freeze is best read as the two peaks
           coinciding on a 2 GB host [D].
           - The lead's PN511 memory fix (feature/pn511-arm-memory, Bob-approved, deploy pending) takes the arm's
             steady-state HWM from **585 to 261 MB**. It caches the ~390 MB reference and uses overlap-save complex64.
         - The guard's interior-gap rule stopped contobs, correctly.
       - **Requirements [D]:**
         - **A BBG clock is not a 2 GB Pi 5** when it hosts observation work: specify **≥ 4 GB** (8 GB preferred) [A on
           the exact figure].
         - **Hard memory caps on every observation or arm process** (systemd `MemoryMax=` per unit or cgroup). That way an
           over-budget worker is killed inside its own cgroup and never pushes the host into reclaim. `oom_score_adj`
           alone acts only at exhaustion, after the thrash has already begun.
           ⚠ **MEASURED 2026-10-29 (the lead): on both hosts the cgroup memory controller is DISABLED.** The Raspberry Pi
           kernel command line carries `cgroup_disable=memory`, and `cgroup.controllers` lists only cpuset cpu io pids.
           So `MemoryMax=` would be **silently ignored**, a safeguard that cannot fire.
           - **The HAT's OS image drops `cgroup_disable=memory` and enables PSI**, and its acceptance test FIRES a cap:
             start a deliberate allocator under `MemoryMax=` and require it to be killed.
           - On today's hosts this is a cmdline edit plus a reboot, which is Bob's call.
           - Measured after the PN511 fix was deployed (prod cffd196): NewHat's arm VmHWM is **318 MB** (was 734).
         - **No swap on the SD card.** It stalls the whole host and adds writes to the card this item is already
           protecting. Use zram or no swap. (NewHat already uses zram, so this did not cause the 10-29 freeze. zram
           just moves the thrash from I/O to CPU, so the **caps** are the actual fix.)
         - **bbgld pins its memory** (`mlockall`) and runs its timing threads at elevated priority, so its own pages
           are never swapped out from under the discipline loop [D]. It is cheap: bbgld's RSS is 34 MB, plus 21 MB that
           was swapped out [M].
         - **bbgld detects its own stall** (the lead's queued candidate): on each tick, if more than ~5 s of monotonic
           time has passed since the last tick, force a HOLDOVER evaluation and log a self-stall. Today a resumed
           bbgld's fresh samples reset the EXTINT age, so a 31 s freeze leaves no trace in its mode history.
         - **The guard reads memory pressure** (`/proc/pressure/memory`), which is review item N3, so it can stop
           contobs **before** a thrash rather than after the EXTINT gap. ⚠ **NewHat's kernel has no PSI** (no
           /proc/pressure, and no /proc/config.gz to say whether `psi=1` would enable it) [M]. So the rule needs a
           fallback: MemAvailable plus swap-in rate from /proc/vmstat. **The HAT's OS image should enable PSI.**
         - On the HAT, the i210's hardware EXTTS (SDP2 ← TIMEPULSE) latches edges through a host freeze, if the kernel
           EXTTS queue is deep enough (open [A]). TM2 over a serial link does not survive one.
     - **Node storage [D]:** a high-endurance card. Keep logs and spool well below full, and record writeback depth as a
       health metric. That is a node-build item, not a HAT part, but it is the same failure.
       - **Write load (the lead, 2026-10-18 ~16:40Z, read-only device counters) [M]:** device writes are 99 GB/day on
         MadHat and 122 GB/day on NewHat. About 118 GB/day of that comes from `bbgld_radio.py` captures. Only ~20–24 GB of
         spool survives an hour, so most captures are written and then deleted. On the 32 GB consumer SD cards both
         hosts run, that is 3–4 full-card writes a day.
       - **What it implies [D/A]:** over a 5-year life at 122 GB/day the card would take ~220 TB of writes [D].
         Consumer SD endurance is not published per part; at an assumed ~1000 full-card writes [A], a 32 GB card lasts
         under a year. So "high-endurance card" alone is not the answer at this load. Either the capture path stops
         writing short-lived captures to flash (decode from a RAM ring and write only what is kept), or the spool moves
         to storage rated for it. A spool device must not take the Pi 5's only external PCIe lane, which the i210
         uses (`pi5-pcie-and-rp1`), so the options are a USB SSD or a reduced write path. The write path is bbgld's
         call (the lead), not a HAT part. Until it is settled, the node build specifies an endurance-rated card [A]
         and the record should carry a card-wear figure beside writeback depth. The arithmetic was checked by the lead:
         1000 × 32 GB = 32 TB, ≈ 260 days at 122 GB/day.
       - **NewHat's stall cause #2 was its SD card (the lead, 2026-11-06, NewHat rebooted 23:04:40Z) [M per the lead].**
         The NESDR1 capture spool wrote ~1.5 MB/s, ~1.6 TB in 12 days. Each write queued ~12 s, and the kernel hung
         `mmc_rescan` for more than 120 s. The card is the same 2020 SanDisk SB32G as MadHat's. pn511 cadence went from
         30 s to 240 s as the interim cure. **What changes for the node build [D]:** a consumer SD card is not enough for
         a capture spool, on **latency** as well as wear. So the spool comes off the SD card (a RAM ring with only kept
         captures written, or a USB SSD). An endurance-rated card is still specified for the OS and logs, but it is not
         assumed to fix spool latency: it sits on the same SD interface, and no card has been tested at this load.
         *Superseded the same day by Bob's rule (`docs/design/sd-write-budget.md`, bcec8ba):* design backward from
         **0.2 MB/s sustained SD writes, all writers together**. A USB SSD is not the default for now (it costs a port and
         hardware), so the spool goes to RAM. ~~That makes Pi memory size a storage decision: 8 GB holds a 30 s cadence at a
         600 s TTL and 2 GB does not (the lead) [D].~~ *Corrected the same day (the lead):* the spool's working set is capture
         rate × TTL, ~180 MB at a 30 s cadence with a 120 s TTL, so a short TTL makes RAM size independent of cadence [D].
         RAM size is build-plan D9, 4 GB default, pending Bob.
       - **Fill, separately from wear (the lead, 2026-10-18) [M]:** kept raw (`keep_every_k` 248) is never expired.
         NewHat holds 5.5 GB of it since 10-06, growing ~0.5 GB/day. "Keep spool well below full" therefore needs a
         retention bound on kept raw too, not only on the short-lived spool. bbgld deploy/2026-10-18b added that
         bound, 7 d or 2 GB (Caleb, running on both hosts from ~17:49Z 10-18).
       - **Fix-10 result (Caleb, 2026-10-18) [M, first hour after deploy/2026-10-18a, both hosts]:** EXTINT gaps went
         from 44.5/h (MadHat) and 6.0/h (NewHat) to **0** (0 in 1.05 h on MadHat; 0 in 0.97 h on NewHat with the contobs load on) once the retention unlink was moved off the lock. The card
         stalls themselves remain: the DiskWriter's slowest single job was 23.8 s on MadHat. So the no-blocking-I/O
         rule is what protects timing, and the storage line above is still needed for endurance and write latency.
         One hour is a short sample against gaps that came at 6/h on NewHat. A longer count should confirm it.
         **Stress check (the lead, 2026-10-18 20:46–20:50Z) [M, NewHat]:** writeback ran 20–36 MB for five consecutive minutes
         (31.9, 19.7, 23.7, 36.0, 23.6 MB), enough to trip the contobs Writeback guard, and EXTINT's largest gap stayed 2.93 s. So with fix 10 in place,
         sustained writeback did not reach the discipline path.
       - **24 h contobs load (the lead, read 2026-10-20 11:54Z) [M, NewHat, segment NewHat-BBG0-ch33-20261019T000732Z,
         00:07:32Z 10-19 to 00:08Z 10-20, normal stop]:**
         - **Contobs's own write load is small:** its segment is 1,587 MB per 24 h (~66 MB/h), and segment 2 is at the
           same rate. That is ~1.6 GB/day against the ~118 GB/day the capture path wrote on 10-18.
         - ~~**Whole-device rate:** one 7.5 s sample of mmcblk0 sectors gave ≈ 30 kB/s ≈ 2.6 GB/day, ~1.6× the
           segment, with the rest going to bbgld logs and journald. One short sample is a rough bound only.~~
           *Retracted 2026-10-20 (the lead): that sample fell in a lull between captures.*
           Since boot (10-06 20:55Z, 13.6 d) the card has taken 1.14 TB, an ~84 GB/day average.
         - **Attributed (the lead, 2026-10-20 ~12:00Z) [M, NewHat, /proc/<pid>/io write_bytes]:**
           - The capture worker `bbgld_radio.py --device rtl-NESDR1` wrote 189.08 GB in 138,213 s, which is 1.37 MB/s ≈
             **118 GB/day**. It writes to /var/lib/bbgld/spool and sweeps it continuously; 3.2 GB is retained.
           - Others: contobs_standing 1.87 GB, contobs v6 0.93 GB, bbgld.py 1.22 GB, tailscaled 3.1 GB.
           - The device counter agrees: 165,264 sectors in 52.1 s = 1.6 MB/s. The since-boot 84 GB/day now fits as
             the capture spool.
           - **So the capture spool dominates by ~2 orders of magnitude over contobs,** at ~4 full-card writes a day on
             a 29 GB card. It is the wear and writeback driver to design against.
         - **The wear figure above stands:** it is set by the capture path, now attributed per process. Still open:
           MadHat's equivalent, whether today's NESDR1 bench schedule represents a production clock, and a
           captures-on vs captures-off delta over hours.
         - **Writeback over 24 h:** max 80.7 MB, max Dirty 83.2 MB, 0 new hung-task lines. That is 2–4× the 10-18
           stress check.
         - **EXTINT over the same 24 h:** 2 interior gaps over 2.5 s, both known (7.28 s at startup, 5.04 s at 00:40Z),
           and 0 so far in segment 2. That extends the fix-10 result from ~1 h to 24 h at a higher writeback depth.
         - ~~**Fill:** 76 % full, 6.7 GB free. With `--min-free-gb 3.0`, the loop stops itself after ~2.3 d, at
           ~20Z 10-22 [D, from 66 MB/h].~~ *Superseded 2026-10-20 (Hardy's review of feature/contobs-standing, B1,
           confirmed by the lead):*
           - **bbgld's 80 % disk budget is reached first.** Its budget pass evicts the oldest raw, kept samples
             included. bbgld counts the 1.30 GB root reservation as used, so NewHat was at 78.23 % at 16:46Z, 0.55 GB
             from the line [M].
           - At 66 MB/h contobs crosses it at ~01Z 10-21 [D], and its growth is then paid for by evicting bbgld's
             2.69 GB of kept raw.
           - **Design rule:** a co-resident writer's disk floor must sit below the daemon's budget line, measured the
             way the daemon measures it. Absolute free GB is not enough. The lead's fix stops contobs at used ≥ 0.78,
             in bbgld's measure.
           - **Fired live (the lead, 2026-10-21) [M, NewHat]:** v7 (main 6c8d298) was deployed at the 00:08Z boundary.
             Its first segment stopped after 7 s on "used 78.53 % >= 78 %", standing_stop came at 00:12:00Z, and contobs
             is **not running**. The disk was at 78.5 % at 00:12Z, by bbgld's measure. The five 10-18 segments
             (531 MB) had been deleted at 18:58Z (Bob), but the old segment's own writes until 00:08Z used up that
             margin. ~~**On this ~28 GB card a standing contobs run has at most ~1 day of room whatever is deleted,** so
             the storage line above (USB SSD or a reduced write path) is what a standing run on a production clock
             needs.~~ *Corrected 2026-10-22:* "whatever is deleted" was wrong. I counted only the 10-19 segment and
             overlooked run5, ~5.9 GB per host. The storage line's conclusion stands: a standing run's room is set
             by how much research data is kept on the clock's own card, and that does not scale.
           - **MadHat too (the lead, 2026-10-21 23:18Z) [M]:** 79.04 % by bbgld's measure, so v7 cannot start there
             either. On both hosts most of the disk is run5 (~5.9 GB each); archive-then-delete is Bob's call.
           - **Space freed (the lead, verified 2026-10-22 04:31–04:33Z, Bob-approved) [M]:**
             - run5 was archived to gt, sha256-matched per file, and deleted from both hosts at 04:31:32Z.
             - Both disks are now ~59 % used by bbgld's measure (MadHat 58.98 %, NewHat 58.87 %), ~12.6 GB free each.
             - contobs v7 is running on both, ch33: NewHat on BBG0, and MadHat on BBG2 via CM-3424 out 2.
             - **Room to the 0.78 floor:** ~19 % of the ~30.6 GB filesystem ≈ 5.9 GB, which is ~3.7 d at 66 MB/h, less
               whatever the bbgld spool adds [D].
           - **Stops that nobody saw (the lead, 2026-10-28) [M]:** MadHat's contobs sat on an uncleared guard STOP from
             10-24 10:59Z to 10-28 21:00Z. NewHat's stopped on the disk floor at 10-25 23:17Z (79 %) and is still stopped,
             ~3.4 d after space was freed: the room was ~3.7 d, gone in about that time. Two stops each went unseen for
             days.
             - **Node requirement [D]: a stop is an ALARM, not a file.** Any self-stop (a guard STOP, the disk floor, a
               lease that can't be re-acquired) sets a health key in bbgld's heartbeat, which the web UI and bbgnd
               show, so an unattended clock reports it within one heartbeat.
             - On the HAT, a front-panel status LED (DNP, beside item 10's gate LED) can follow that key, for a site
               visit with no laptop.
             - This is also review items N4 and N5 (nothing watches the guard; nothing survives a reboot) seen in the
               field.
           - **Writeback attribution (the lead, MadHat, 2026-10-29) [M]: the capture spool sets the writeback condition,
             not contobs.**
             - With contobs stopped (58 one-minute samples, no contobs process in any): Writeback median 3.8 MB, > 10 MB
               in 34 % of minutes, longest run 4 min. Device writes were 1.21 MB/s ≈ 104 GB/day.
             - With contobs running (91 min): median 7.1 MB, > 10 MB in 43 %, and a 5-min run that fired the old rule.
             - contobs is ~1.5 % of the bytes. Its bursts roughly double the median depth, but the spool alone sits at the
               10 MB / 5 min threshold.
             - **Consequences:**
               - The guard's Writeback rule is now log-only (main 7d3576d, Bob's go). The DiskWriter **queue** (≥ 50 % of
                 20,000) is the STOP, because it sits where drops would start. Measured headroom: a peak of 542 lines,
                 and ≤ 5.4 lines/s of net growth, so ~31 min from the trigger against a 1-min poll.
               - A slow single write (≥ 120 s) is an alarm only, because it costs log latency, not data.
               - The rule kept being met because **~1.2 MB/s of short-lived capture writes to an SD card is the
                 production clock's own storage problem**. That is why this item's storage line calls for a USB SSD or a
                 reduced write path, not a contobs fix.
           - **First latency-instrumentation data (the lead, deploy/2026-10-29a, both hosts) [M]:**
             - MadHat's DiskWriter job WAIT exceeded 30 s on **510 of 1,775 jobs** (max 56.8 s). The write itself is p99
               ≤ 8 s, so this is **queueing behind the card**. NewHat's max was 8.1 s, with no WARN.
             - MadHat card writes ≈ 1.5 MB/s with contobs stopped, i.e. bbgld's spool.
             - The persistent journal is ~8 MB since its first flush: not a contributor at this resolution. A one-day
               check is pending.
             - The TM2 path is clean on both hosts: MadHat sample age ≤ 64 ms; NewHat ≤ 1.056 s, the known late regime.
             - So the same spool load costs MadHat ~7× NewHat's worst write wait. ~~The two **cards** may differ (model,
               or wear after weeks at ~100 GB/day) [A]; compare their make, model and age.~~ *Read the same day (the lead)
               [M]:* **the same part.** Both are SanDisk SB32G (manfid 0x03, oemid 'SD'), dated 03/2020. SD exposes no
               wear counter. What differs is **fill** (MadHat 74 %, NewHat 51 %), MadHat's extra arms and second radio,
               and unreadable wear. A 74 %-full card doing garbage collection is enough to explain it, so "worn" needs a
               card-swap test before anyone says it. Design note: **keep the spool's filesystem well below full**,
               because SD write latency degrades with fill, not just with rate [A, consistent with this pair].
             - **The hung-task rule is the next proxy to check.** The guard stopped MadHat's contobs at 13:34Z on an
               mmc_rescan hang whose onset fell inside the segment. But mmc_rescan hangs recur under the spool alone
               (10-16/17, 10-29 03:37Z), so being inside a segment is not causation when stalls are continual. Apply the
               writeback-attribution method: compare the hang rate with contobs stopped and running. If they match,
               hung-task becomes an alarm, as Writeback did.
         - **Guard artifact (the lead):** ~45 minutes show max_gap 2.5–9.5 s with gaps_gt2p5 = 0. That is the guard's
           open-tail term, the CSV flush lag from the newest row to the minute's end, not missing edges. It feeds the
           30 s stop rule, so judge it separately from interior gaps if the Writeback stop rule is ever re-armed.
   - **Module and power:** a ZED-F9T-class module (DNP indoors), with V_BCKP.
     *Added 2026-10-23 (the lead, MadHat) [M]:* MadHat's ZED-X20P runs **HPG 2.02 positioning firmware, not a timing
     build**, and its fixed-position TMODE persists only in RAM+BBR; a flash write is NAKed. **So the HAT specifies a
     timing-grade module and firmware** (the F9T is a timing product), and records the firmware version beside every
     result. **bbgld re-applies the receiver's timing configuration at every start** (RULE 2) rather than trusting
     persistence, whatever the firmware.
   - **Signal routing:** TIMEPULSE goes to SDP2. EXTINT is driven from the buffered SDP0. Every timing interface is 3.3 V,
     and both the i210 SDP and u-blox EXTINT inputs are not 5 V-tolerant (`logic-level-interfaces.md`) [DS].
6a. **GNSS module restart control** (added 2026-10-11, from Caleb's MadHat ZED-X20P resets; revised at the lead's
   review).
   - **Measured [M, n = 4 resets, five starts; two in navigation mode, two in fixed-position time mode]:** a receiver restart **steps the
     clock's time by tens of ns**. Hot software resets of MadHat's ZED-X20P (UBX-CFG-RST, navBbrMask 0x0000,
     battery-backed RAM kept), as GNSSDO+ − X20P:
     - **−20.9 ns**, nav mode (03:50Z, from a tAcc ≈ 1 µs state: +56.7 → +35.8 ns);
     - **+71.3 ns**, nav mode (12:15Z, good state → good state: +36.1 → +107.4 ns, flat to ±2 ns over the 34 min after);
     - **−33.6 ns**, fixed-position time mode (14:20Z: +110.2 → +76.6 ns, sd 4.6 ns each side; correlation with the
       PHC rate 0.15, so not bbgld's re-lock);
     - **+74.1 ns**, fixed-position time mode (15:20Z: +76.6 → +150.7 ns, sd 4.5 ns; 5-min blocks 149.7–151.3 ns).

     **The five starts span 115 ns** (+35.8 to +150.7 ns, sd ≈ 45 ns over the five values) (Caleb, `6526c5c` on
     `papers/calibration-writeup`). An X20P start is therefore a phase event of order **±75 ns**, several times
     the 20 ns RMS gen-1 budget.

     *Corrected 2026-10-11:* the first step was written **+20.9 ns** here; the series +56.7 → +35.8 ns makes it
     **−20.9 ns** in the GNSSDO+ − X20P convention. The size was right, the sign was not.
     The nav → fixed switch itself moved the PPS only **+3.2 ns** (+107.0 → +110.2 ns), so fixing the position is not
     where the bias lives.

     No self-reported figure flagged any of them (nav mode: tAcc 27–30 ns, NAV-TIMEGPS tAcc 7–10 ns; fixed mode: tAcc 22 ns, NAV-TIMEGPS tAcc 2 ns). Source: Caleb,
     `docs/measurements/2026-10-11-madhat-i210-xo-holdover-stability.md` (`2a5f663` on `papers/calibration-writeup`); the lead's summary is `docs/measurements/2026-10-11-madhat-x20p-tacc-1us-free-run.md`. The 71.3 ns step has sd ~5 ns either side (3,280 s before, 1,851 s after).
     **Fixed-position time mode does not cure it [M, n = 2]** (Caleb). The per-start bias is in the receiver's timing
     output, not its navigation solution, so **"configure fixed/survey-in mode" is not a mitigation for 6a.** Fixed
     mode is still the right timing configuration for other reasons; it just does not remove this step. The signs so
     far (−, +, −, +) suggest a fresh draw per start rather than a drift [A, n = 4].
   - **The step is invisible to the receiver's own outputs [M].** TM2 flags stayed 0xf5, accEst read 30–32 ns before
     and after, and the TM2 edges were smooth. Only an **independent reference** (the GNSSDO+ on EXTTS) saw it.
     NAV-CLOCK bias did jump (−272 µs → +374 µs), but that is the receiver clock re-initializing: it **marks** a
     restart, not the size of the PPS step.
   - **V_BCKP does not protect against it.** All four resets kept the battery-backed RAM and still stepped. Keep V_BCKP for
     **time-to-first-fix**, not for bias continuity.
   - **Requirements [D]:**
     - **Every restart is commanded and logged:** the module's RESET_N and power are under software control.
       *Bench data point (the lead, 2026-10-23):* MadHat's X20P board enumerates with bMaxPower 0 mA, so it declares
       itself self-powered [M, USB descriptor]. Switching the Pi's USB VBUS therefore cannot be relied on to
       power-cycle it [D; the descriptor states intent, not whether VBUS feeds anything]. Remotely, UBX-CFG-RST is the
       only path today. **So on the HAT, "power under software control" means a dedicated load switch on the module's
       VCC (GPIO-driven, defaulting ON), plus RESET_N on a GPIO, never a USB-port power trick.** A hardware power cycle
       with V_BCKP held is still a warm start; only removing V_BCKP as well gives a true cold start. Whether V_BCKP
       gets its own switch is open [D]. Restarts
       the receiver does on its own (e.g. a watchdog) are **detected** from a NAV-CLOCK re-initialization or a TM2
       `count` discontinuity, and logged the same way.
     - **bbgld treats a restart as a phase event of unknown size,** up to ~±100 ns on the trials so far (−20.9, +71.3, −33.6, +74.1 ns; five starts span 115 ns). It
       re-establishes phase against an **independent** source (SoOP arms, NTS, or a second receiver) rather than
       averaging across the restart.
     - **Where a second timing reference fits** (on the HAT, or on the bench), this cross-check is exactly its value:
       the receiver cannot report its own step.
     - **Never treat the GNSS PPS bias as a constant across receiver restarts.** Either re-reference after every start
       (above), or choose a timing receiver **shown to repeat** across starts by the same edge-by-edge test against an
       independent reference. The ZED-F9T is **untested** on this so far; until it is measured, the module choice does
       not relax the re-reference requirement.

7. **Power.**
   - **PoE+ (802.3at, class 4, 25.5 W at the PD) is required** [D]. Rough budget: Pi 5 under load ~10–12 W [A], three
     dongles ~4–5 W, i210 ~1 W, GNSS ~0.5 W, injector ~1 W, plus ~15 % conversion loss, giving ~20 W. 802.3af's 12.95 W
     does not cover it.
   - **Pi output:** 5.15 V on both 5 V pins (memory `bbg-two-hat-stack`: the Pi browns out at 4.79 V) [M].
   - **Converter switching frequency** chosen clear of the AM band and its harmonics: one splitter's 186.59 kHz landed in
     it [M].
   - **Indoor builds** take 12 V DC through a P-FET ideal diode, with PoE DNP.
   - ⚠ **Open:** the Pi 5's 1.6 A USB budget needs the 5 A capability to be signalled (`usb_max_current_enable` /
     `PSU_MAX_CURRENT`) [A], and **switchable VBUS** for wedged dongles needs either per-port switching on the Pi (to be
     verified) or a small hub on the HAT.
8. **RTC.** The kernel seeds the PHC at igb probe, before the RTC driver binds [M]. A hardware RTC cannot fix that
   ordering, so **bbgld re-seeds the PHC** and the RTC serves the system clock. Fit a backed RTC (DS3231 class) anyway.
9. **Outline: 89 × 56 mm, adopted 2026-10-07** (Hardy, from the Pi 5 mechanical drawing, doclib
   `raspberry-pi-5-mechanical-drawing`, plus Bob's figure) [DS + A]:
   - The Pi 5 **PCB** is **85 × 56 mm**, but its USB and Ethernet jacks **overhang the board edge by ~3 mm**, so the
     connector stack reaches ~88 mm.
   - A HAT that ends at 85 mm stops short of the jacks. **Bob's 89 mm covers them with ~1 mm to spare.** That reconciles
     the two figures: `board-outline-and-enclosure.md`'s 85 is the Pi's PCB, and 89 is the overhanging HAT.
   - TimeHAT's own outline is **not published** (no mechanical files on its Tindie page or in its GitHub repo), so
     **89 mm stays [A] until someone measures a TimeHAT with calipers.** Bob owns one.
   - **Mounting holes** follow the Pi: Ø2.7 mm at 3.5 mm from the edges, 58 × 49 mm apart. The last hole column is at
     x = 61.5 mm, so the HAT **cantilevers ~27.5 mm** past it. Add a fifth support post near the magjack (which is
     plugged by hand), or use 2.0 mm stock.
   - **Area: 4,984 mm²** (vs 4,760 at 85 mm). That moves `board-outline-and-enclosure.md`'s one-board 2,180 mm² from 46 %
     to **44 %**.

   **Mechanical items still open** [A until the drawings are read]:
   - ~18 mm standoff; **89 mm (Bob) vs 85 mm (`board-outline-and-enclosure.md`) is still open**;
   - a fifth support post or 2.0 mm stock under the cantilevered magjack;
   - a vent cut-out over the Pi cooler, **placed first**;
   - the Pi FPC for PCIe. *Field evidence, 2026-10-25 (the lead, FoB1/NewHat) [M]:* applying foam around the i210
     card dropped the PCIe link ("igb … PCIe link lost", 00:18:13Z). The PHC, PPS and comb were dead until a clean power
     cycle ~~with the ribbon reseated~~ (*corrected 2026-10-25, Bob: the ribbon was **not** reseated, only the card*).
     ~~**The Pi 5 has no board-to-board PCIe:** the 16-pin FFC is the only path, so "ribbon-free" is not available.
     The HAT instead makes the FFC **short, fixed and strain-relieved**…~~
     *Corrected 2026-10-25 (Bob):* Bob worked well away from the ribbon. His hypothesis is that **the I210-T1 card
     rocked in its PCIe slot**, because it has no bracket to square it in the connector. The power cycle then brought
     the link back. ~~[A, Bob's hypothesis; the ribbon reseat came with the same power cycle, so the event cannot
     separate the two]~~ *(Bob, same day: the ribbon was never touched, only the card was reseated.)* So the ribbon
     is not implicated, and the card edge is the leading cause [A, Bob's hypothesis, strongly supported].
     - **For the HAT this is the stronger argument for its architecture:** the i210 is soldered on the HAT, so there
       is no card edge to rock. The FFC is the only connector left in the PCIe path. It still gets the cheap
       precautions: short, locking, the HAT rigidly stood off, nothing packed against it [D].
     - **For today's bench builds** (an I210-T1 in a slot adapter, on NewHat and MadHat): brace the card with a bracket
       or a standoff to the plate before anything else is done around it. Treat any packing near the card on a live
       clock as a PCIe event risk [D];
   - TCXO on the top side, away from the exhaust and the DC/DC;
   - fan at a fixed duty — **now MEASURED as required (2026-10-15)**: the stock 0/2500 rpm cycling pulls the NIC
     crystal by −142 ppb (NewHat) and −25 ppb (MadHat); see item 2 and `board-outline-and-enclosure.md`.

10. **External PPS output: off by default in hardware, on only while software keeps proving it is right (Bob,
    2026-10-19).** Bob: *"It's generally worse to produce a PPS that's wrong than to produce no pulse at all."* An
    internal PPS may run when it is known to be far from UTC: the watermark and EXTINT need it during ACQUIRING and
    CALIBRATING. **Any PPS that leaves the enclosure must default to off.** It passes our pulse only while a
    configurable confidence and accuracy test passes. The rules below are [D] unless marked; no part is selected yet.
    - **Two classes of PPS, separated in hardware.** *Internal* PPS (the injector coax, GNSS EXTINT, the u.FL test
      point) is item 3's gate, enabled once `establish()` has armed SDP0. *External* PPS is any connector reachable
      from outside the box. It gets its **own branch off SDP0** with its own gate and its own 50 Ω driver. It shares no
      driver with the injector or EXTINT (item 6: a cable's load or ESD must not reach the watermark path), and it is
      never bundled with EXTINT.
    - **The enable is a heartbeat, not a level.** A static GPIO level enables nothing. bbgld toggles a GPIO once a
      second, and only after that second's checks have passed. A retriggerable timeout (a 74LVC1G123 one-shot or a
      TPS3431-class watchdog [A, unselected]) holds ENABLE high while toggles arrive. Its timeout is set between one
      and two PPS periods, so **at most one pulse leaks after the toggling stops.** *(2026-10-20, the lead: set it near
      the 2 s end. A toggle that arrives late costs a 60 s requalification, and NewHat's max EXTINT gap in the current
      contobs run is 1.01 s [M]. bbgld logs a drop caused by its own lateness separately from a drop caused by a
      failed check.)* That way the external PPS is off,
      with no reliance on software, in every one of these cases:
      - the Pi has no power or is booting;
      - a GPIO is left at its reset default pull (Pi 5 bank defaults [A]);
      - a pin is left floating or driven high;
      - bbgld has crashed or hung;
      - the kernel has panicked.

      This matters because **the i210 keeps pulsing after the daemon dies**. The PHC free-runs with SDP0 still armed,
      so a latched-level enable would export an undisciplined PPS indefinitely. That is the exact case Bob's rule
      exists for.
    - **Enable only at a pulse boundary; disable at once.** A D flip-flop (74LVC1G74 class) gates the output:
      - **D** = the heartbeat timeout;
      - **CLK** = SDP0's *falling* edge, the mid-second point at 50 % duty;
      - **CLR_N** = the timeout too, plus a power-on RC, and *(added 2026-10-20, the lead)* **KILL_N**, a second GPIO
        that clears the gate at once. It is pulled to the clearing state, so a static level can only *disable*, which is
        fail-safe and leaves the heartbeat rule intact: KILL_N high permits, but does not enable.

      So **enabling** takes effect only between pulses, and the first rising edge out is always a whole pulse.
      **Disabling** is asynchronous and immediate. It can cut a pulse's tail short, but it can never create a rising
      edge, and the rising edge is the timing mark. The flip-flop output ANDs with SDP0 before the driver. Closed
      means **driven low**, never high-Z: the item 3 rule, with a cable on it.
    - **Readback:** the flip-flop's Q goes to a Pi GPIO, so bbgld logs the gate's *actual* state each second beside
      the heartbeat it sent. A front-panel LED (DNP) follows Q. SDP0's timing needs no readback here: EXTINT already
      timestamps SDP0 every second (item 5).
    - **What bbgld must check before each toggle** (configurable in host policy). *Bob approved the defaults below
      on 2026-10-20: {LOCKED}, 3σ at 100 ns, 60 s.*
      - **Mode is in the allowed set.** Default {LOCKED}. HOLDOVER and the network-GNSS classes are opt-in, each with
        its own error bound. CALIBRATING is never allowed, because it lets the PHC drift on purpose.
      - **Accuracy:** the estimated time error, \|bias\| + k·σ from the KF, is at or below a threshold. Proposed default:
        k = 3, 100 ns. In LOCKED, TIM-TM2's measurement of SDP0 against GNSS is the direct evidence, and it must be
        present for the last N seconds.
      - *(Added 2026-10-20, the lead.)* **Freshness is read directly, never through the mode.** The executive steps
        once per empty 10 s read window, so it can still say LOCKED ~10 s after the last TM2 edge. The toggle needs
        the last accepted TM2 sample of SDP0 to be ≤ 1.5 s old, and the KF snapshot it reads to be just as fresh.
      - ~~**The second is labeled right.** A PPS on the wrong second is a perfect pulse that is wrong by 1 s.~~
        *Dropped 2026-10-20 (Bob):* a PPS consumer gets **phase only, never time**, so the gate does not wait on the
        second label. It needs the phase to be on the UTC second, which the accuracy check above already requires.
        Not knowing which second it is should be rare. The text below is kept as the record:
        ~~PHC − TAI is a whole-second check (`ts2phc-wrong-second-trap`), with UTC valid and the leap-second count
        known.~~ *Corrected 2026-10-20 (the lead):* PHC − CLOCK_REALTIME = +37 s is **circular in bring-up**, because
        chrony takes REALTIME from this same PHC. Instead, label SDP0's second from the receiver: TIM-TM2's own
        `wnR`/`towMsR` is the GNSS time of the edge it measured. bbgld already decodes it, including the 1 s late
        regime, and takes the leap count from RAWX `leapS`. Those fields are "never a steering input"; using them as a
        gate input is consistent with that.
      - **Qualification time:** the criteria hold for T seconds before the first enable (proposed default 60 s), and
        again after every closure.
      - **Close the gate first, act second.** Stop the heartbeat *before* any PHC step, any SDP0 re-arm, or any bbgld exit
        or restart. A step moves a target-time PEROUT (CLAUDE.md RULE 1), so a pulse during the step is wrong by the
        step size. Re-qualify afterward.
        *Amended 2026-10-20 (the lead):* stopping the heartbeat is not enough, because the timeout keeps the gate open
        for up to 2 s. **`do_step()` asserts KILL_N, waits for GATE_Q to read LOW (giving up after 2.5 s, and logging
        it), and only then steps.** `do_step()` is bbgld's only step path and its only SDP0 re-arm (the ESTABLISH
        hook), so that one hook covers both cases. Steps happen only above 50 ms, so the wait costs nothing.
      - **Log every transition** with its reason and the numbers that decided it, not just the verdict.
      - **A field example of the failure this gate exists for (the lead and Bob, FoB0, 2026-10-30) [M]:** the bench's
        BG7TBL-design distribution amplifier passes the GNSSDO+ PPS through while one is present (5.000 ms width, SDP2
        offset +62.0 ns). With **only the PPS input pulled** (10 MHz kept, 12:52:00–40Z), it emitted a **free-running,
        50 %-duty PPS at an arbitrary phase** (edges at +217.103 / +717.103 ms) on every output, confidently and with no
        indication. It went back to the 5 ms pass-through as soon as the input returned. MadHat's ±20 µs EXTTS gate
        rejected every edge in the window, so no observation reached the KF. **Consequences:**
        - A downstream PPS can be wrong in exactly the way Bob's rule forbids. So a BBG clock never trusts an
          *external* PPS's presence as evidence of its correctness: gate it by its phase against an independent
          estimate, as the EXTTS arm does.
        - The BBG clock's own PPS OUT must never behave like this amplifier, which is the reason for the heartbeat
          design above.
      - **A live case (the lead, MadHat, detected 2026-10-22) [M]:** since 16:57:18Z the X20P has kept tracking
        (numMeas 74–84, TM2 flags unchanged) while TM2 `accEst` jumped from 29 to ≈ 1009 ns. bbgld went to HOLDOVER on
        `accEst`, and ~11.8 h later the PHC was +4.42 ms off.
        - The gate would have closed on **three independent grounds**: mode (HOLDOVER is not in the default set),
          freshness of *accepted* TM2, and the accuracy bound.
        - **A flag-based criterion would not have closed it**, which is the `extint-squelch-is-a-comparison` lesson
          again. So the gate's evidence must be the receiver's accuracy estimate and the KF, never TM2 validity flags.
        - The opposite case is on record too: on 10-11 an `accEst` of ~1037 ns coincided with the X20P agreeing with
          the GNSSDO+ to 4 ns (Caleb). For a PPS **output** that error direction is acceptable, because the gate
          closing on a healthy receiver costs only pulses (Bob: no pulse beats a wrong one).
      - *(Added 2026-10-20, the lead.)* **Where the toggle lives:** a dedicated 1 Hz gate thread. The EXTINT path
        does not run in HOLDOVER, and the timing thread must not block on LOCK or disk. **It must never toggle because
        it is alive itself:** it toggles only on fresh evidence, so a hung reader beside a live gate thread still fails
        closed. Executive API: `may_export_pps() → (bool, reason)`, beside `may_steer()`. The qualification timer and
        the transition reasons live in the executive. On SIGTERM or exit, stop toggling and log.
      - **Status: deferred (Bob, 2026-10-20).** No software until prototype hardware exists. The contract above is
        what bbgld must implement then. It is also recorded in the `bbgld-queued-work` memory, under "When the BBG HAT
        exists".
    - **Pulse width** is SDP0's (*Bob approved 500 ms, 2026-10-20*): the i210 forces 50 % duty, so the pulse is 500 ms high, rising on the second [D, from the
      forced duty; not yet scoped on SDP0 at 1 Hz]. That suits most consumers. A narrower pulse would need a one-shot after the gate, whose RC sets the
      width but not the edge. That is left as a DNP option.
    - ~~**Fixed delay:** the gate and driver add a few ns of propagation delay [A]. Record it per board, and do not
      correct it by moving SDP0, because SDP0 also feeds EXTINT and the watermark.~~ *Superseded 2026-10-20 by item
      11 (Bob): the delay is matched to EXTINT and the watermark by construction, not just recorded.*
    - **Fitting:** the gate is fitted whenever the external connector is. An outdoor sky-view build with no external
      PPS port can leave both DNP. The internal PPS is unaffected either way.
    - **Vocabulary:** this is the **PPS-out gate** (Bob prefers "gate" to "squelch", 2026-10-20). Do not call it an
      "EXTINT squelch", which is the input-side decision
      to stop listening to a degraded receiver (`extint-squelch-is-a-comparison`). GLOSSARY entry added the same day.

11. **Matched delay on every SDP0 branch: EXTINT, PPS OUT and the watermark injection point (Bob, 2026-10-20).** Bob:
    *"Since we really are trying to build calibrated clocks, we have to think about timing difference between what hits
    EXTINT and what leaves our PPS OUT connector. If our PPS is generated on SDP0, then I think we want identical
    delays to EXTINT, the PPS OUT connector, and the watermark injection point."*
    - **Why it matters [D].** The servo puts the edge *at EXTINT* on UTC. So PPS OUT sits at UTC + (d_OUT − d_EXTINT),
      and the injected PPS sits at UTC + (d_INJ − d_EXTINT). Any difference is a calibration constant of the clock. If
      the paths are matched by construction, that constant is zero and **stays** zero across temperature, part lots and
      board revisions. A constant that is merely recorded has to be measured again every time one of those changes.
    - **The topology: every branch passes through the same elements.**
      - The path is SDP0 → one Schmitt input stage (item 6) → **one 2-input gate per branch** → **one driver per
        branch** → the same series termination → an equal electrical length to that branch's reference plane.
      - All the branch gates sit in **one multi-gate package**, and all the drivers in one package (or the same part),
        so their delays track each other with temperature and lot [D]. Per-output skew is only specified for a fan-out
        buffer; a low-skew LVCMOS clock fan-out with per-output enables is the alternative [A, unchecked].
      - **A branch that needs no gating still gets the gate**, with its enable tied or driven by item 3's enable, so
        no branch is one element shorter. Record the gate and driver parts (and lot) beside every calibration, as item 3
        already requires for δ.
    - **Gating and pulse shaping act only through a gate input that is static at the rising edge.** That rule keeps
      the leading edge on the identical path:
      - item 10's flip-flop changes Q only at the falling edge;
      - KILL_N can only pull the output low;
      - a future narrower or stretched pulse must reshape only the **tail**. For example, stretching ORs in a one-shot
        that fires *after* the edge. Every branch then uses the same gate function (all OR, or all AND-OR with unused
        inputs tied), so the gate types still match.

      A stretcher or one-shot that **re-times the leading edge** breaks the match. If one is ever fitted, its delay
      becomes a measured constant again, and that has to be stated.
    - **Reference planes and loads, because delay depends on the load as well as the line [D]:**

      | branch | reference plane | load the delay is defined into |
      |---|---|---|
      | EXTINT | the F9T EXTINT pad | CMOS input |
      | PPS OUT | the panel SMA | 50 Ω, the usual GM datasheet convention. A high-Z load crosses the threshold slightly differently; state which applies |
      | watermark | ~~the injector's PPS-network input~~ **the injection node** (*corrected 2026-10-20, Caleb*) | ~~that network. The network's own delay (series R, 4.7 nF high-pass, combiner) is part of the watermark chain, which Caleb's calibration measures as the second instrument~~ the antenna path at the tap, through the PPS network. The network's delay is a **design curve from the HAT side**, below |

      *Corrected 2026-10-20 (Caleb):* no capture can observe the network's delay. From the tap onward, the watermark
      and the broadcast signal share one path to the ADC, so that part cancels. The SDR sees the PPS at
      (network + node→ADC), and the network term is **degenerate** with node→ADC. So it has to be characterized on the
      bench at the node and supplied as a design number. Hardy's original "the calibration measures it" was wrong.
    - **The PPS network is a curve, not a constant [D, Caleb].**
      - The 4.7 nF series high-pass (injector req 4) is a 1st-order HP with fc ≈ 90–100 kHz and R ≈ 300–380 Ω total.
        Its group delay is τg(f) = τ0 / (1 + (f/fc)²), with τ0 = RC ≈ 1.6–1.8 µs:

        | f | τg [D] |
        |---|---|
        | 600 kHz | ~40 ns |
        | 1 MHz | ~15 ns |
        | 5 MHz | ~0.6 ns |
        | 10 MHz | ~0.16 ns |
        | VHF/UHF | ~0 |

      - So **on the MF/L leg it is the size of the whole 20 ns budget**. It is applied as a **per-arm-frequency
        correction** from the curve. The series R and the resistive combiner alone are ps-scale.
      - τg scales with C, and a 10 % C error is ±1.6 ns at 1 MHz. **So the 4.7 nF is C0G/NP0, ≤ 2 %**, never X7R, which
        moves 10–15 % with temperature and DC bias: ~2 ns of drift at 1 MHz that does not cancel between boards. In
        common view between two clocks of this design the curve cancels and **only the C mismatch is left**, which is
        why the tolerance matters more than the value.
      - **The ≤ 0.5 ns match below means something at high f, where τg → 0.** Below ~5 MHz the curve, not the match,
        dominates.
    - **Equal electrical length, cheaply.** PPS OUT needs a pigtail to the enclosure wall anyway, and the injector PPS
      is already a coax pigtail. So **make those two the same cable type and length**, which costs nothing. EXTINT is a
      short trace, so it needs a delay equal to the pigtail: ~0.5–1 ns for 10–20 cm [D]. That is either a serpentine of
      roughly 7–15 cm on a board that is 44 % full, or a third identical pigtail looped to the GNSS module. ~~**Open for
      Bob:** match EXTINT physically, or carry its ≤ 1 ns as a design constant.~~ **Decided 2026-10-20 (Bob):**
      **carry it as a design constant by default, and leave a $1 path to a physical match.**
      - The EXTINT branch gets the block-boundary pattern from `test-points-and-bodge-provisions.md`: driver → u.FL
        (DNP) – 0 Ω – u.FL (DNP) → EXTINT pad.
      - **Default:** the 0 Ω is fitted, and the short trace's ≤ 1 ns offset goes on the calibration sheet as a design
        constant.
      - **Option:** remove the 0 Ω and fit the two u.FL plus a 20 cm u.FL–u.FL jumper (~$1). It must be the same cable
        type and length as the PPS OUT and injector pigtails, which gives a physical match.
      - **Why the constant is acceptable:** 1 ns is ~5 % of the 20 ns RMS target, and it is known. Bob also cited EXTINT's
        8 ns quantization. ⚠ That reasoning holds for scale, not mechanism: quantization noise averages down over many
        seconds, but a fixed 1 ns offset does not, so the constant is still applied as a correction rather than
        absorbed.
      - u.FL is rated for only ~30 mating cycles [A, typical]. Fit the jumper once; don't use it as a test connector.
    - **Budget [D]:** a residual mismatch of ≤ 0.5 ns at the reference planes. That is small against the 20 ns RMS
      target and EXTINT's 8 ns quantization, and on-board matching should reach ~0.1 ns. The ≤ 0.5 ns figure is a
      proposal.
    - **Verification [D]:**
      - **Once per design:** measure all three planes against SDP0 with the 60 ps counter, at two temperatures, and with
        the injector and PPS OUT both loaded and unloaded. The differences must not move, which is RULE 2's invariance
        test. *(Caleb, 2026-10-20:)* **At the injection node, measure a group delay, not a threshold crossing**,
        because the high-pass has differentiated the edge there. Use a step response, or a VNA/tinySA S21 at a few
        MF/HF points, and check it against the τg(f) curve.
      - **Once per board:** a pairwise PPS OUT minus EXTINT check, recorded on the board's calibration sheet.
    - **Conflict with item 6's movable-PPS option.** That option derives the injector PPS from the divider bank, so
      its edge is an SDP1 edge leaving a counter. Its delay then differs from EXTINT's by the counter's clock-to-out
      plus SDP1's sub-tick offset from SDP0 (the 8 ns edge sawtooth), so it **cannot be matched**. It stays an option
      only on condition that its offset is measured and recorded with every capture. *(Caleb, 2026-10-20:)*
      **measured per capture, never carried as a constant**: SDP1's sub-tick offset from SDP0 walks with `adj`. **The default watermark PPS is the
      matched SDP0 branch.**
    - **Cabling off the HAT (Bob, 2026-10-20).** Two of the three matched destinations leave the HAT. Proposed parts:
      - **Injector PPS:** a 20 cm u.FL–u.FL jumper.
      - **PPS OUT:** a 20 cm u.FL to SMA-female bulkhead pigtail at the enclosure wall.
      - **EXTINT option:** the item 11 jumper above.
      - **COMB, and LF_COMB when fitted:** the same 20 cm u.FL–u.FL jumper.

      **All of them are the same coax type from one vendor series,** because velocity factor differs between types: a
      20 cm length is ~0.9–1.0 ns, and 1.13 mm micro-coax and RG178 differ by a few tens of ps at that length [A]. The
      SMA bulkhead adds a few tens of ps more, so it is a stated constant [A]. The jumper parts and lengths go on the
      board's calibration sheet.
    - ~~**Proposal, pending the other agents: the comb goes through the same gate package (Bob, 2026-10-20) [D].**~~
      *Revised 2026-10-20 after review: all three agents want a comb gate, but Caleb puts it in its **own package**;
      see "Comb gate, as reviewed" below. The original proposal is kept as the record:*
      - SDP1's injector branch gets a gate in the **same multi-gate package** as SDP0's branches, then the same driver
        part and the same jumper. The SDP0/SDP1 phase relationship at the injector then equals the one at the pins,
        with matched delays and temperature tracking. Item 3 already gates every PEROUT; this only adds the same-package
        and same-path requirement.
      - **What a designed comb gate buys:**
        - a **comb-off control arm that does not re-arm**. A gate hides edges without touching the PEROUT, so the
          comb epoch survives, which a re-arm destroys (RULE 2's warning);
        - a toggle that is **driven-low vs driven**, never `func=NONE`, which is the driven-vs-driven pair the record
          requires;
        - switching that can be **synchronized** to a comb edge or to the second, so a blank capture has defined
          boundaries and no runt edges.
      - **The record says the drive impedance matters, and a buffer moves the problem rather than removing it.** SDP0's
        state moved the comb by −3.5 dB through the combiner (12 dB across runs), δ is two-state and slaved to SDP0's
        level, and SDP0's output stage makes the even family. With buffers, the **buffer outputs** drive the combiner,
        so the SDP pins drop out. But the buffer's own high and low output impedances differ (injector req 5, ΔZ). So
        the gate's design should be reviewed by the agents who found those effects.
      - **Divider outputs:** LF_COMB and ADC_CLK leave counter flip-flops, so they carry clock-to-out delay. To stay on
        the matched path, each should pass through the same final gate type [D, open].
      - *Review, the lead, 2026-10-20: no objection, with five additions [D].*
        1. **Same-package coupling, a pre-registered bring-up check.**
           - A 32 kHz square switching inside the package that carries the PPS gates perturbs the PPS edge through the
             shared supply and ground.
           - The comb period divides 1 s, so the PPS edge always lands at the same comb phase. While the comb runs, the
             perturbation is therefore a **constant** delay that matching absorbs, and gating the comb off makes the
             EXTINT and PPS OUT delays **step**. bbgld would see that as a phase step.
           - The reverse coupling is already on record: SDP0's level slaves δ.
           - **Check:** EXTINT-pad and PPS OUT delay with the comb gated on vs off. The magnitude of the difference
             must be ≤ 50 ps, or it is recorded per state.
           - **Fix if it fails:** wider package spacing or separate supply pins.
        2. **Switching is never inside a capture.** That is bbgld's radio scheduler's job, not the hardware's: a comb-off
           arm is a scheduled item that switches only between captures. In hardware, the FF is clocked on the comb
           edge that is **not** the one being gated. For an AND gate that is the falling edge, so Q changes while the
           comb is low and no runt can form. Syncing to the second buys nothing for the epoch, because the PEROUT never
           stops.
        3. **`establish()` sets the comb gate ON** (RULE 2), beside the pins and the DSAs, and returns it in its dict.
           Either state is defined, but without this the next user inherits "comb off" silently.
        4. **Every capture's sidecar records** the comb gate's requested state, its Q readback, and the time of the last
           transition. RULE 1 still applies, because Q is driver-side evidence: run `combverify` on each comb-off blank,
           and treat a blank that still shows the comb as a gate fault.
        5. **Cabling:** 20 cm at a velocity factor of ≈ 0.7 is ≈ 0.95 ns, so a 1 cm cut tolerance is ≈ 48 ps, and
           ≤ 0.5 ns is easy. Bring-up delay checks that need repeated swaps get spare jumpers, or do the swapping at
           the SMA end (u.FL is rated for ~30 matings).
    - **Comb gate, as reviewed (Caleb, Survey and the lead, 2026-10-20) [D]. DECIDED by Bob, 2026-10-20: own package.**
      - **Its own package, not SDP0's (Caleb).** A shared package shares supply and ground pins, so every PPS edge
        would bounce the comb gate's threshold and output. That rebuilds "δ slaved to SDP0's level" one level down, and
        it contradicts injector req 6 (separate gates, ideally separate packages, each with its own decoupling). The
        shared package would buy little, because the comb-to-PPS offset is observed in every capture and need only be
        within ±7.8 µs.
        - **What it uses instead:** the same gate TYPE and driver PART, from the same reel and lot, placed adjacent so
          they track thermally, on the same jumper. That still matches the delays to tens of ps.
        - **Same-package matching still applies among SDP0's own branches.** The lead's ≤ 50 ps comb-on vs comb-off
          check on EXTINT and PPS OUT stays, as the residual-coupling test.
      - **Why have it (all three):** a comb-off arm that keeps the epoch, replacing both traps on the record, `func=NONE`
        (latched, −3.5 dB / 12 dB) and a re-arm (moves the epoch). It gives every "between" measurement a comb-absent
        baseline: PN511 and AM desense, and the floor under a pilot fold. Survey: with interleaved comb-off seconds,
        carrier and floor measurements need no mask, so the 78–81 % comb mask becomes a fallback, not the method.
      - **Off state:**
        - **Off is driven LOW** (Caleb). The leg is AC-coupled, so there is no DC step, and low draws no static
          current. Off then presents the same Z_OL the line sees half the time when on.
        - **Specify the impedance change between states**, because the combiner sees it (Survey).
        - **Isolation when off ≥ 50 dB at MF and HF (Survey),** with the value at UHF stated as well. The strongest
          folded comb measured is ~42 dB of contrast (BBG0, MF, FoB0), and an "off" that leaks is a weak comb that a
          blank reads as floor.
      - **Switching:**
        - **Latch the enable on the comb's falling edge** (all three). That is the clock-gate pattern, and it gives
          whole cycles with no runt pulses; the comb starts on a falling edge.
        - **Settling within one comb period (31.25 µs),** or the transient needs a mask (Survey). Caleb puts the
          high-pass turn-on transient at ~2 µs.
        - **Never inside a capture** (the lead): bbgld's radio scheduler switches it only between captures.
        - **Never at :000 or :500**, where SDP0's edges are (Survey). A gate edge there would corrupt the PPS tie the
          demo runs on.
          - *This reconciles Caleb's "just after a PPS edge":* bbgld issues the request at a **fixed offset** clear of
            both edges, recorded as a constant. A proposed value is +250 ms, not yet chosen. The FF then takes it at
            the next falling comb edge.
        - **Gate in blocks of whole seconds, never as a 1 Hz square** (Survey). A 50 % 1 Hz gate would put sidebands on
          every comb line, on top of an unexplained 1 Hz sensitivity already on record (NewHat's tie moves ~10 ns per
          Hz of d0, and SDP0's 1 Hz AM is the unproven suspect).
        - **Cadence coprime with any other A/B in a run** (odd against period 2), per the interleave rule.
      - **State and proof (RULE 1 and RULE 2):**
        - `establish()` sets the gate ON and returns it (the lead).
        - Q is read back from the hardware and written to every capture's sidecar, per second, with the requested
          state and the time of the last transition. That time is the request's **PHC time** (Caleb), so the switch instant
          is in the data, known to within one comb period, and not only in the design.
        - `combverify` proves "off" from the RF: once per design (Caleb), and on each blank as a free check (the
          lead).
        - No path may operate the gate without logging it (Survey).
      - **Driver requirements, each with its test (Caleb):**

        | requirement | bound | test |
        |---|---|---|
        | a. through-path κ, set by the buffers' ΔZ = abs(Z_OH − Z_OL) through R_tap | ≤ 3.5e-4 (req 6) | PN511 peak step ≤ 0.003 dB, PPS driven high vs low |
        | b. comb level independent of PPS state | ≤ 0.01 dB (ch19 today ~0.1; a NONE pin gave −3.5 / 12 dB) | PPS gate high vs low, comb level read on both legs |
        | c. δ_comb independent of PPS state | ≤ 20 ps (today's split is 235 vs 440–881 ps) | predecessor-state invariance; it would also catch shared-package coupling |
        | d. no even family from a driver's output stage | comb at any other driver's output pin ≤ ~1 mV | comb-pad sweep, even/odd slope +1 down to 33 dB of pad (crossover just above 13 dB today) |

        a and b protect the broadcast measurement and the comb level, so they are binding. c and d protect only the
        δ/parity characterization, not the 20 ns budget: verify them once per design, and spend no parts on them
        beyond the separate package (Bob's sizing rule).
      - **δ from the gate (Caleb):** the gate and driver's tPLH − tPHL replaces the pin's asymmetry. Its timing effect is
        ~δ/2, a few hundred ps, as a constant. **Require it to be stable with temperature, not small,** and re-measure
        δ once per design at the node.
      - **Isolation versus PPS (Survey):** the comb-on vs comb-off shift of the PPS edge is a ps-level test. That is the
        lead's ≤ 50 ps check, and it is also the only per-leg toggle we have.

## Injector board (all low-level signals)

```
                     ┌──────────────── per RF leg (×2: L = direct-sampling MF/HF, U = tuner VHF/UHF) ───────────────┐
  ANT (SMA, wall) ─► │ [antenna-side DSA PE4312 or pad, SETTABLE] ─► [leg filter: HP for L / UHF HP for U, DNP opts] │
                     │        ─► tap (R network, DNP-parallel footprints) ─► u.FL/SMA ─► SDR                           │
                     └────────────────────────────────────────▲───────────────────────────────────────────────────────┘
  coax COMB ─► series-C HP ─► PE4312 (comb DSA) ─┬────────────┘ (both legs)
                                                  └─► UHF branch: HP ~100 MHz ─► higher-level tap ─► U leg only (DNP)
  coax PPS  ─► PE4312 (PPS DSA) ──────────────────► taps (both legs)
  coax REF_25M ─► Si5351-class ─► 28.8 MHz × (1 + ~3 ppm) ─► SDR clock outputs (DNP; needs ext-clock-capable dongles)

  LF SDR (×2 axes):  loopstick (bifilar ONE rod, or single + gapped screen) ─► TIA (VCM- or split-referenced)
                     ─► anti-alias (corner ≫ 100 kHz, set by fs) ─► dual simultaneous-sampling ADC ─► SPI ─► ribbon
         coax LF_COMB + PPS ─► R into each TIA summing node (DNP)                     ▲ CNV/CS source: 0R select
         ADC clock: local XO (arm B)  ──or──  coax ADC_CLK from HAT (arm A) ──────────┘

  ribbon: +5V_RAW ─► LC filter ─► LDOs: +3V3_RF (DSAs, Si5351) · +5V_A (op amps, ADC AVDD) · +3V3_D (ADC DVDD, expander)
          I²C ─► GPIO expander (all DSA LE/CLK/DATA, filter/branch selects, ADC-clock select) · EEPROM (board ID + cal)
```

**The decisions in that diagram:**
1. **Antenna-side DSA per leg, ahead of the tap** (field req 4). FoB1's ch22 arrives 29 dB hot [M]. The setting is
   per-site and per-band, so it is settable. Putting it *ahead* of the injection point means the comb is never
   attenuated along with the signal.
   - *Added 2026-10-20 (Caleb, TimeHat) [M]:* **the L leg's pad range depends on the receiver model.** Under the same
     stimulus, NESDR2 (NESDR SMArt v5, direct sampling, Q branch) **rails at 0.5–3 MHz**, where BBG2 (Blog V3) peaked at
     ≤ 0.66. The stimulus was the noise source through 30 + 10 + 6 dB = 46 dB.
     - This is a noise-source result, not an antenna one. It is consistent with NESDR1's on-air MF saturation on a bare
       whip (GLOSSARY, *Direct sampling*) and the vendor's "up to 15 dB better HF SNR".
     - **Consequence [D]:** an NESDR on the L leg needs more antenna-side attenuation than a Blog V3. That may exceed
       one PE43711's 31.75 dB, so leave a footprint for a fixed pad (DNP) in series with the L-leg DSA, and size it once
       the on-antenna MF level per model is measured [A until then].
     - **Level, for scale (Caleb) [D, uncalibrated source, ±2 dB]:**
       - The 10-06 LFRX anchor (`2026-10-06-x310-wbx-and-lfrx-terminated-baseline.md`) puts the density at the port,
         through 46 dB, at −99.8 / −108.9 / −114.7 / −117.9 dBm/Hz at 2 / 6 / 10 / 14 MHz. That is ~−20 dB/decade, and
         below 2 MHz it is extrapolated.
       - NESDR2 Q: railed at ≥ ~−103 dBm/Hz (≤ 3 MHz), near the rails at −107 to −112 (5–7 MHz), clean at ≤ −115
         (10–14 MHz). **Clipping onset is near −110 dBm/Hz, ~−47 dBm in its ~2 MHz output band.**
       - This says only that NESDR2 clips ~~≥ ~10 dB earlier~~ **≥ 6 dB earlier than BBG2 under the same drive** (*corrected 2026-10-20, Caleb:* like-for-like
         at 5 MHz, peak 1.32 vs ≤ 0.66 = 6.0 dB, a lower bound since NESDR2 is near the rails there). Broadband noise is not
         CW, peak is a noise crest (rms is ~10–12 dB lower), and NESDR2's direct-input response is unmeasured. Size
         the pad against an on-antenna MF measurement, not against this.
2. **Leg filters.** For the L leg, a high-pass plus a pad: Caleb's 10-06 result shows a pad removes the in-band
   compression a cap cannot [M]. The U leg gets a **UHF-only comb branch** at a higher level (field req 4).
   The bbg-injector's 700 MHz low-pass is retired as a default: it clipped the top of UHF.
   ⚠ *Amended 2026-10-16 (Survey, relaying Bob's antenna change): the U leg's filter is a real requirement, not just
   an option, but **which filter depends on which arms the leg serves**.* (⚠ Narrowed the same evening: see Survey's gain sweep below.) On the new antenna Bob fitted to TimeHat's tinySA
   (not yet described), FM arrives at **−12.6 dBm/100 kHz peak at 90.9 MHz** [M, tinySA LNA off], and
   **≈ −12.7 dBm integrated over 88–108 MHz** [D, Survey], so one station dominates the band. Switched on, that level drives the tinySA's LNA **~20 dB into
   compression** [M, Survey, tinySA on that antenna only]. An RTL-SDR's R820T has its LNA at the input, so it is exposed
   in the same way. The passive parts ahead of it are not: the PE43711 handles this level with a large margin [DS], so the
   order DSA → filter → tap stands, and the filter only has to protect the dongle. The choice is per leg, by DNP:
   - **UHF-only leg** (ATSC pilot, PN511): a **UHF high-pass**, corner ~400 MHz. This rejects FM and the VHF TV channels
     together.
   - **Leg that also carries VOR (108–118 MHz) or NOAA (162.55 MHz):** an **88–108 MHz FM band-stop**. A high-pass
     cornered below VOR cannot reject FM, which is only ~2 MHz below it, so here a band-stop is the only choice.
   - **Leg carrying the FM 19 kHz pilot arm:** no FM filter. Use the antenna-side DSA, and accept that the other arms
     lose the same dB.
   **Where a site puts an amplifier ahead of the board, the filter belongs ahead of that amplifier too** [D, Survey].
   The −12.6 dBm reading was taken at output 1 of a Channel Master CM-3424 distribution amplifier (+7.5 dB per output)
   on DB8e (*which halves, DB4e0/DB4e1 combined or single, was not recorded; GLOSSARY 2026-10-14 rule, noted
   2026-10-28*). That puts FM at **~−20 dBm/100k at the booster's input**, against a vendor maximum input of 10 dBmV
   (≈ −38.75 dBm), so **the booster runs ~19 dB over its own spec**. A filter on the injector board cannot undo
   intermodulation that a booster has already made. The board's filter protects the dongle, and the site's FM notch
   protects the booster.
   ⚠ **Narrowed 2026-10-16 evening by Survey's gain sweep [M]: on this feed the board filter is PROTECTION, not a
   necessity, and the settable DSA is the lever that is needed.**
   - **Conditions:** BBG1 on CM-3424 output 1, DB8e (halves not recorded), no notch, no pad, no watermark. Tuner mode at 2.4 MS/s. Pilot SNR is
     measured over the in-channel median at 9.16 Hz RBW.
   - **Weak channel, ch33:**

     | gain (dB) | 0 | 8.7 | 19.7 | 29.7 | 37.2 | 40.2 | 44.5 | 49.6 |
     |---|---|---|---|---|---|---|---|---|
     | ADC peak | 0.02 | 0.04 | 0.15 | 0.47 | 0.69 | 0.82 | 1.0 | 0.93 |
     | pilot SNR (dB) | 32.7 | 42.0 | 46.3 | 46.6 | 45.4 | 41.7 | 37.2 | 34.0 |

     Above ~30 dB of gain the pilot level falls from −25 to −37 dBFS, and lowering the gain restores it. So the
     desensitization is **gain-dependent, inside the dongle, and not ahead of its gain stage**.
   - **Strong channels (19/22/24/35):** clean at gain ≤ 19.7 (worst peak 0.73), railing from 29.7 (up to 17 % clipped).
     Their SNR holds at 46–48 dB, a within-channel ceiling.
   - **No 6×FM product** was found at 545.4 MHz.
   - **Operating point:** gain ≤ ~20 dB, or ~10 dB of antenna-side attenuation at ~30.
   - ⚠ **What this does NOT separate:** whether FM or the strong UHF channels drive the desensitization. Both reach the
     tuner together, and a UHF high-pass would not help if the strong channels are the cause. The discriminating test:
     at gain ~30–37, insert an FM band-stop and see whether the ch33 pilot recovers. Until that is run, the antenna-side
     DSA (decision 1) is the required part, and the leg filter stays a fitted-by-DNP protection.
   - ⚠ **The desensitization is intermittent [M, Survey, 2026-10-18 01:05Z].** BBG1 was re-cabled to the same booster
     output with no filter and no pad. ch33's pilot was then +3.4 dB at gain 19.7, and its SNR at gains 40.2 and 44.5 was
     **47.4 and 46.7 dB**, against 41.7 and 37.2 the night before. The strong pilots matched the earlier sweep to within
     1.8 dB. The cause is unknown: antenna aim, booster-output loading, or time of day. **For the board this strengthens
     decision 1 [D]:** the antenna-side DSA must be **runtime-settable by bbgld**, not set once per site, and a gain
     sweep or a pilot-SNR-vs-gain check is the detector for when the desensitization returns. The FM-vs-ATSC question
     stays open until it can be caught while present.
   - **A UHF/VHF diplexer at BBG1's input removes high-gain compression [M: A-B-A closed at 11:39Z, Survey,
     2026-10-18; first written at 11:32Z as one A/B].**
     - **Setup:** CM-3424 output 1 → UVSJ UHF port → BBG1, with the VHF port unterminated.
     - **At gain ≤ 29.7:** pilots and SNR unchanged within ~1.5 dB.
     - **At 40.2 / 44.5 / 49.6:** ch33's pilot no longer falls. Without the diplexer it read −16.8/−19.6/−21.2 dBFS;
       with it, −14.2/−12.9/−12.6.
     - **The sharpest number:** the empty ch29's ADC peak at gain 44.5 fell from 0.69 to 0.19. That is ~11 dB of energy
       that was out of band and is now gone.
     - **Reading [D]:** VHF/FM was compressing the R820T at gains ≥ ~40. That is direct evidence for the UHF high-pass
       option on a UHF-only leg (a diplexer's UHF port *is* one). It says nothing yet about the intermittent 10-17 ch33
       desensitization, which was absent on both arms.
     - **A-B-A, empty ch29 ADC peak (without / with / without again):**

       | gain | without | with | without again |
       |---|---|---|---|
       | 44.5 | 0.69 | 0.19 | 0.74 |
       | 40.2 | 0.40 | 0.13 | 0.49 |

       ch33's pilot at 44.5 read −19.6 / −12.9 / −17.1 dBFS, and at 49.6 −21.2 / −12.6 / −18.9. The compression
       returns when the diplexer comes out, so it is **MEASURED**, not a drift between arms.
     - **UHF insertion loss, at gain 19.7, with vs. after, 7 min apart:** ch19 0.9, ch22 0.9, ch24 −0.4, ch35 0.2, and
       **ch33 2.1 dB**. SNR at gain ≤ 29.7 is unaffected within ~1 dB, so at BBG1's working gain the diplexer is not
       needed. **For the board's UHF high-pass [D]:** specify passband ripple and loss across 470–608 MHz, not just a
       corner. A part that costs 2 dB at one channel while it costs < 1 dB at its neighbours would have cost ch33, the
       weak channel, the most.
   The rebuild plan's ADC-peak check on the DB8e leg is the test that decides it per site. The filter must still pass
   the comb branch at UHF, so fit it **ahead of the tap**, never between the tap and the SDR.
3. *Amended 2026-10-07: the injector now uses the **PE43711** (9 kHz–6 GHz [DS]; the PE4312 is specified only from 1 MHz, and the MF leg and comb run down to ~530 kHz). It powers up at 31.75 dB in serial mode, including the antenna-side DSAs. See `hw/bbg-injector/REV2-NOTES.md`, rev 2.1. Original text:* **PE4312 on +3.3 V.** VDD is 2.3–5.5 V [DS], so the 3.0 V rail is retired (`hardware-record-review.md` defect 6).
   Its power-up state is 31.5 dB, so the board **fails safe**: the injector cannot blast a receiver before software
   configures it [DS, by the existing page].
   ⚠ **Insertion phase vs setting is unspecified, so it must be measured** (`injector-shielding-and-attenuator.md`). Any
   DSA in a timing path carries a delay table.
4. **SDR clock from the node reference, at a deliberate offset** (field req 3, lever 1). Taking the Si5351's reference
   from the **PHC's own TCXO** gives [D]:

   ```
     ε_d = ε_XO + δ_set
     f_sb = 28.8 MHz · |adj + ε_XO − ε_d| = 28.8 MHz · |adj − δ_set|
   ```

   With the PHC disciplined (adj ≈ −ε_XO), this is `28.8 MHz · |ε_XO + δ_set|`. At δ_set = 3 ppm and a ±0.5 ppm TCXO,
   f_sb sits near 86 Hz ± 15 Hz, which is the separated regime, and it **cannot wander through zero**. That holds only
   while the integer-mode chain stays integer: a fractional Si5351 chain makes deterministic PM (`comb-generator-options.md`).
   ⚠ *Amended 2026-10-12 (Hardy): the numbers above predate the stock-TCXO decision (item 2) and no longer hold.* With a
   stock ±2.5 ppm TCXO, δ_set = 3 ppm gives `abs(ε_XO + δ_set)` as low as 0.5 ppm, which is the crowded regime. The rule
   is now **δ_set positive and larger than the TCXO's tolerance + aging + ~1 ppm**. Worked cases for ±2.5 ppm:
   δ = +5 ppm gives f_sb ≈ 72–216 Hz, δ = +20 ppm gives ≈ 504–648 Hz (`i210-watermark-compromises.md` Q3). The text
   above is kept as written.
   ⚠ **[A]: which dongles accept an external 28.8 MHz** (pad, header, or a crystal swap) has not been checked. This
   option stays DNP until a PoC shows it on a real dongle.
5. **The LF SDR carries both arms** (`lf-sdr-poc-tests.md`): a 0 Ω select between a local XO and the HAT's ADC_CLK coax,
   plus DNP injection resistors for LF_COMB and PPS into each TIA summing node.
   - **ADC part: open.** It must be dual simultaneous-sampling, ≥ 16-bit, and run on 5 V AVDD. **For arm A it needs an
     independent convert-start pin, and that pin (or CS, for a CS-framed part) must be driven by the PHC edge itself,
     never a Pi SPI peripheral, or the sample instant inherits SPI and kernel jitter** (the lead, 2026-10-07). The
     ADS8353 fails arm A on both counts (no CONVST; 600 kSPS) [DS].
   - The TIAs run from 5 V with a 2.5 V VCM (or a local negative rail), fixing defect 3 of the record review.
6. **Shielding.** The old "no fast edges, no can" premise is gone: this board now carries a 28.8 MHz synthesizer and an
   ADC's digital interface. Use **per-module cans** for the synthesizer, the ADC digital section and the DC entry
   (`injector-shielding-and-attenuator.md`). Use a via fence along the RF legs, modeled as **offset** stripline on the
   asymmetric 1.6 mm 4-layer stack.
7. **Test points.** Fit a u.FL + 0 Ω + u.FL at every block boundary (`test-points-and-bodge-provisions.md`):
   - comb in → HP → DSA → split → tap;
   - each leg's antenna side and SDR side;
   - each TIA output.

   The acceptance test steps every DSA and every pad footprint, because pads are claims until stepped.

### Injector placement, the LF section, and assembly (Bob, 2026-10-12)

1. **The injector board goes off the Pi HAT stack**, roughly where the SMA attenuators sat beside the Pi in the FoB1
   NewHat clock. Reasons: signal isolation, and freedom in the enclosure build. It connects by the **one 2 × 8 ribbon**
   plus the coax list below. Bob prefers fewer connectors, but signal quality comes first.
2. **The LF ADC stays on the injector, next to the TIA; bits cross the ribbon, not microvolts** [D]. At the bench TIA's
   ~101 kΩ, WWVB at an assumed 100 µV/m arrives as ~5 µV at the TIA output, and the noise floor that sets timing is
   ~14 µV rms in 30 kHz. The total swing can reach a large fraction of a volt, but that is mostly the comb and AM. The
   information sits at microvolts, so digital pickup on a Pi HAT, or ground-return current shared on a ribbon, would
   compete with the floor and not with the peak. Gain is limited by AM headroom to roughly 20–30 dB more, which
   leaves the floor at ~0.1–0.5 mV: still small next to what a HAT can couple in band [A].
   - **Set the gain from measurement:** the floor ≥ 10 dB above the ADC's own noise, with headroom checked against the
     worst interferer measured at the site. That is the LF bench clock's first test (`lf-tia-bench-build.md`).
   - The new risk is the ADC's digital clocks near the RF legs: keep the ADC digital section in its own shield can.
3. **An AM low-pass after the injection point** replaces the diagram's "anti-alias (corner ≫ 100 kHz)". It is a
   4th-order low-pass at ~150 kHz (−44 dB at 530 kHz [D]), designed on the bench build first. It goes **after** the
   summing node so the comb measures its delay; never between the rod and the TIA.
4. **The LF section can be switched off** so its own noise and birdies can be heard by toggling it. There are two
   controls, so a birdie can be traced to the part that makes it:
   - **LF analog:** a load switch on the TIA/filter rails, from the injector's I²C expander.
   - **LF ADC:** the ADC's local XO enable pin (arm B) from the expander, with the HAT stopping the ADC's serial clock.
   - Both are on I²C, so no ribbon conductors are added.
   - **RULE 2 applies to the off state:** with the LF section off, LF_COMB is **driven low** at the HAT buffer, never
     released (`func=NONE` latches). An on/off comparison against an undefined comb is not a comparison.
   - The unpowered TIA's inputs see only millivolts from the rod, below its input-diode conduction, so switching it
     off with the rod connected is safe [D; confirm against the chosen op amp's abs-max].
5. **A DNP SMA for the LF analog output** (after the low-pass), so the board can feed the LFRX, RSPduo or an audio ADC
   while its own ADC is unproven. Bob does not wait for the board: LF bench work runs on the perfboard TIA
   (`lf-tia-bench-build.md`), **single channel**. The prototype injector carries **two** channels.
6. **Components on the top side only, on both boards** (Bob): it makes hotplate rework possible. The HAT's underside
   faces the Pi anyway. The 46 % one-board area figure in `board-outline-and-enclosure.md` still counted the injector
   circuitry, which has since left the HAT, so one-sided placement should fit; recheck it at layout. Shield cans go on
   the top side.
7. **The LF passband extends down to cover the US Navy VLF stations (Bob, 2026-11-03).** "I see no downside in
   extending our low end to cover the Navy stations. It should be easy enough to increase the value of a coupling
   capacitor to raise it back up."
   - **Targets [A, published station lists]:** NPM 21.4, NAA 24.0, NLK 24.8 and NML 25.2 kHz (NAU 40.75 is already in
     band). The LF section's lower edge therefore moves from 30 kHz to **≤ 18 kHz**.
   - **One part sets it:** a single C0G or film coupling capacitor between the TIA and the ADC/filter chain, defaulting
     to a corner of ~10 kHz. Raising the corner back above 30 kHz, if VLF noise or a site's interference makes that
     worthwhile, is one capacitor value change. Every other element (the TIA's loop-return DC block at ~7 Hz, rev 2.2)
     already sits well below this. Check that the untuned loop's own low corner, R_winding / (2π·L), is below ~15 kHz
     for the chosen rod [D, part-dependent].
   - **The LF comb stays clear [D]:** at 50 % duty its lines are the **odd** multiples of 6.4 kHz: 19.2, 32.0, 44.8 kHz…
     The nearest to the Navy group (21.4–25.2 kHz) is 19.2 kHz, ≥ 2.2 kHz away. The even line at 25.6 kHz, 400 Hz from
     NML, is suppressed by abs(tan(π·δ·f)) ≈ 1.7 × 10⁻⁵ (≈ −95 dB) at δ = 212 ps, so it is negligible.
   - **The ADC's sample rate and the AM low-pass are unchanged;** they set the top of the band, not the bottom.
   - What VLF is for here is frequency and phase (holdover, common view), not absolute time: one 24 kHz cycle is 41.7 µs,
     and the day/night terminator moves the phase by tens of µs. It is also the indoor and datacenter case's best
     candidate (Hardy's answer to Bob, 2026-11-02).

### The antenna port must not see the watermark drivers (Caleb, 2026-10-14)

**Evidence (MadHat's ad hoc chain, Survey and Caleb, 10-12 to 10-14) [M]:**
- NANO1's watermark level stepped twice with no software event, and both times the cause was mechanical: the comb by
  −6 dB on 10-12 at 21:00Z (Bob at the bench), and PPS parity by −10 dB at 300 MHz during the 10-13 morning cleaning.
- Every UHF channel's PN511 code timing carries a **1 Hz step of ~0.3–0.7 ns that follows SDP0's state**, and its sign
  drifts over hours. Caleb's best model:
  - SDP0's driver state changes the resistive combiner's **antenna-port** impedance.
  - So the echo between that port and the far end of the 75 Ω feed (~113 ns round trip, 75 Ω coax into the 50 Ω
    combiner) changes every half second.

> ⚠ **Mechanism revised 2026-10-14 (Survey's FoB1 duty fit; Caleb):** the 1 Hz step is SDP0's 50 % square at **both**
> sites, including FoB1's NESDR1, which has **no feedline**. So the feedline echo is **retracted as the main term**.
> - **Favored mechanism, H_transfer (Caleb, same day):** SDP0's state changes the combiner's port impedance, and so
>   directly modulates the antenna→receiver transfer function. Its flat part is the peak and pilot step, and its slope
>   is the code step. It drifts with the antenna's environment, and no echo is needed.
> - Evidence: at MadHat the pilot stepped equal to the correlation peak on ch19 and ch24. Survey is checking FoB1.
> - *Retracted the same day, kept:* H_comb (SDP0 modulating the comb's in-band content), which Survey's matched-adj
>   test on FoB1 ch33 contradicts.
> - **So requirement 1 is the main fix, for the DIRECT path.** Today's ~0.04 dB peak step is ΔH ≈ 5 × 10⁻³, and a
>   10× improvement needs ΔH ≤ 5 × 10⁻⁴. Rev 2's worst case, about −85 dB (~6 × 10⁻⁵), clears that by ~18 dB.
> - The −70 dB figure, scaled under the echo model, stays as a conservative bound until the bench stage-B fold
>   measures the residual.
> - The static-echo item under requirement 3 (±3 ns per channel at a mismatched site) does not depend on the 1 Hz
>   mechanism and stands.

**Requirements:**
1. **The antenna port's match must not depend on the PPS or comb driver state.**
   - *Spec [D]:* the vector change in ANT-port S11 between SDP0 high and SDP0 low, 500–600 MHz, must be
     **≤ 3 × 10⁻⁴ (−70 dB)**.
     - *Basis (Caleb, 2026-10-14):* he bounded today's bench ΔΓ from the data rather than assuming it. The step is
       0.3–0.7 ns of code and 0.02–0.04 dB of peak, at his simulated ~54 ns/dB for a single path at τ ≈ 113 ns. That
       makes the modulated echo Δb ≈ 1–5 × 10⁻³. Dividing by Γ_ant ≈ 0.25 [A] and a 0.56 round-trip amplitude loss
       (~14 m RG-6 at 550 MHz) gives **ΔΓ_bench ≈ 7 × 10⁻³ to 3.5 × 10⁻²**.
     - Scaling linearly to the acceptance test's 0.05 ns needs 10⁻³ down to 3 × 10⁻⁴, so the spec takes the
       tight end.
     - *Superseded, kept:* "≤ 1 × 10⁻³ (−60 dB)", which scaled from an assumed ΔΓ of 10⁻².
   - **How rev 2 meets it [D]:** a change at the injection side reaches the leg as `ΔΓ_leg ≈ S13² · ΔΓ_driver`, where
     S13 is the coupling from the comb or PPS input to the leg. Three things drive it down:
     - **The 1 kΩ tap** (R8/R9/R17/R18 into a 50 Ω leg) gives S13 ≈ −27 dB, so −53 dB on the round trip by itself.
     - **The comb and PPS DSAs** add 2× their setting.
     - **The HAT's source-terminated buffers** keep the driver's own ΔΓ small: a CMOS output plus 33–47 Ω differs by a
       few ohms between high and low, ΔΓ ≈ 0.05 (−26 dB) [A, part-dependent; check the chosen buffer].
   - **Worst case:** the PPS DSA at 3 dB (`injector-level-budget`) gives ≈ −53 − 6 − 26 = **−85 dB, 15 dB inside the
     spec**. Caleb checked S13 independently: 2·25/1075 = 0.0465, −26.6 dB. Even a bare SDP pin into the 1 kΩ tap, with no buffer and no DSA, comes to about −63 dB.
   - So the tap does the isolating. **A resistive combiner on a full 50 Ω port, as on the bench today, is what the board
     must not copy.**
   - A directional coupler is not needed and would not reach MF. An active buffer would add a nonlinearity and a delay
     in the watermark path.
   - **Keep −70 dB until the residual at a matched site is measured (Caleb, 2026-10-14).** If a feedline match alone
     kills MadHat's step, this margin mostly protects matched sites, where the modulated term is the short stub and
     direct path. The bench's two-stage install (`bench-watermark-buffer.md`) measures that residual first.
   - **Do not lower the tap resistors for level:** S13 enters squared, so halving R costs ~12 dB of this margin. Get
     level from the DSA.
2. **No flying leads between the PEROUT pins and the injection point.**
   - On the board: SDP pin → HAT buffer → coax → the injector's DSA → tap, with fixed traces at both ends.
   - The one cable is the HAT-to-injector coax, which must be **captive**: a locking or retained connector (u.FL with a
     retention clip at minimum, MMCX or SMA preferred), dressed and tied down in the enclosure. A half-seated u.FL is
     exactly the step these events looked like.
   - **Detection is the floor** (CLAUDE.md, change notices): bbgad@watermark's continuous proof should alarm on a comb
     or PPS level step > 1 dB per receiver. A captive cable makes a step rare; the alarm makes it loud.
3. **Match the antenna port to the feedline actually used, or state the mismatch.**
   - The board is 50 Ω throughout: SMA, DSAs and legs. **Production specifies 50 Ω feedline.**
   - Where an existing 75 Ω run must be used (FoB0's TV coax), the mismatch is Γ ≈ 0.2 (−14 dB). Record it with the
     site. A DNP footprint for a 75→50 Ω minimum-loss pad (5.7 dB) can trade sensitivity for match.
   - **⚠ The static echo is a timing error in its own right, and requirement 1 does not remove it (Caleb,
     2026-10-14) [D].**
     - The echo amplitude is b ≈ Γ_ant · Γ_port · loss ≈ 0.25 · 0.2 · 0.56 ≈ 0.03, at τ ≈ 113 ns, within ~1.2
       PN511 chips.
     - That pulls the code peak by about **±3 ns · cos φ per channel**.
     - φ is ~62 cycles at 550 MHz, so a coax delay tempco of order 10⁻⁴/°C rotates it tens of degrees over a day, and
       wind moves it too.
     - So a 75 Ω run on a 50 Ω port carries a **±3 ns, slowly wandering code bias per channel**. That is not
       negligible against the 20 ns RMS target.
     - The 1 Hz step is the same echo, modulated. Its sign drifts with φ, which explains the sign wander over hours.
   - **So production either uses a matched feedline or populates the minimum-loss pad** (≈ 5.7 dB, Γ_port → ~0). A
     site that does neither carries the echo as a **stated per-channel timing uncertainty**, not just a recorded Γ.
     Caleb is adding it to the fixed-delay inventory as an R-row (feedline echo bias).
   - A narrowband 75:50 transformer would match with less loss than the pad, but only over part of the band [A]. It is
     worth considering only for a UHF-only leg.
   - The antenna-side DSA does **not** help with this echo. It improves the match *behind* the board's input by 2A,
     but the echo lives between the 75/50 step at the connector and the antenna.

4. **No PPS DC or LF content at any receiver input (Caleb, 2026-10-14).**
   - *Evidence [M]:* FoB1's NewHat BBG0 showed the **largest** 1 Hz PN511 step seen: −3.2 ns, peak −0.055 dB (run5,
     10-12), against MadHat's largest of +1.6 ns.
   - BBG0 has no feedline: the whip goes straight onto the combiner and the dongle screws straight on. Its leg carries
     SDP0's PPS with no pad. So at FoB1 the mechanism cannot be a feedline echo.
   - Candidate: the PPS square's DC and LF content reaches the R820T input directly and shifts the LNA/tuner operating
     point every half second. That is a receiver-side change in H(f), group delay included, with no RF path involved.
     Gain coupling was ruled out at MadHat but never tested at FoB1.
   - **Requirement:** a high-pass in the PPS injection path, so only the edge harmonics actually used reach a receiver.
     The U leg's 15 pF already does this, and it fixed that leg's rail.
   - **Spec:** the PPS-induced step in LF voltage at any RX port **≤ 1 mV** [A: a starting number]. Caleb cannot yet
     bound the R820T's sensitivity. FoB1 may supply it if Survey's NewHat fold shows a step on BBG0 (unpadded PPS) and
     none on NESDR1 (behind 15 pF). A series C sized for a corner of ~100 kHz into the tap does it on every leg: 4.7 nF into
     ~350 Ω. It passes everything from MF up and leaves the comb and PPS harmonics untouched above the corner.
   - *Added 2026-10-19:* the high-pass is fitted on the HAT **regardless of what FoB1 shows**, because a series C0G
     costs nothing at HF and above. FoB1 supplies only the bound for the ≤ 1 mV figure. The test is scheduled in
     `fob1-visit-plan-2026-10.md`: visit 2 splits SDP0 to both legs, with the U branch through 4.7 nF. It also carries a
     pre-registered same-receiver prediction: if the step scales with PPS level, BBG0's −3.2 ns falls to about −1.6 ns
     at the split's −6 dB. That cannot separate DC from edge harmonics.
   - *Added 2026-10-20 (Caleb, via HAT item 11):* "untouched above the corner" is true for **level** and false for
     **timing**. The high-pass's group delay is ~15 ns at 1 MHz and ~0.6 ns at 5 MHz, so below ~5 MHz it is a
     per-arm-frequency correction from a design curve. **Spec the C as C0G/NP0, ≤ 2 %**; see item 11.
   - *Field level, FoB1 visit 1 (the lead, 2026-10-24) [M]:* the PPS edge at the L combiner output read **≈ −36 dBm**
     (unpadded tinySA, triggered zero span at 1 MHz, 850 kHz RBW). It is a lower bound, for the level budget, and is
     quoted with its RBW, because a burst level scales with it. Same visit: the garage LED lights raise the L leg's
     30 MHz floor by **~5.5–6.3 dB**. That is in-band at the antenna, so no leg filter removes it; record lights on/off
     beside L-leg HF results.
   - The bench version is in `bench-watermark-buffer.md`.
6. **The comb's level must not depend on the PPS's state (Caleb, 2026-10-14). Good practice, no longer the 1 Hz
   mechanism (H_comb retracted the same day).**
   - Separate gates for PPS and comb, ideally separate packages, each with its own VCC decoupling at the pin.
   - No shared resistive node between PPS and comb before the antenna line.
   - The one node they must share is the leg itself. A ΔZ in the PPS driver moves that node's impedance by the fraction
     `κ ≈ 25 Ω · ΔZ / (R_PPS + R_src + 25 Ω)²`. The same κ appears as the antenna-port ΔΓ, as the through-path gain
     change (8.69·κ dB) and as the comb level change [D].
   - **The binding number is the through-path one (H_transfer):** κ ≤ 3.5 × 10⁻⁴ from the bench acceptance (PN511
     peak step ≤ 0.003 dB), matching Caleb's ΔH ≤ 5 × 10⁻⁴. *Demoted to a note:* the comb-level figure of ≤ 0.01 dB
     between PPS high and low (today ~0.1 dB on ch19).
   - On the board, the PPS and comb DSAs sit between driver and tap, so their attenuation divides κ by the square of
     their loss.
5. **The PPS tap value comes from the driver's ΔZ, not from rev 1.0 (Hardy, 2026-10-14) [D].**
   - Rev 2's PPS tap is 1 kΩ, carried from rev 1.0. Against today's bench, that puts the PPS ~14 dB down on the line
     before its DSA, and the PPS is already the marginal signal (`injector-level-budget.md`).
   - Isolation goes as `25 Ω · ΔZ / (R_tap + R_src + 25 Ω)²`, so the tap can be lowered as far as the buffer's measured
     ΔZ allows, and further still behind an antenna-side match.
   - Keep 1 kΩ on the comb, which has level to spare.
   - Table and DC method: `bench-watermark-buffer.md`, *Choosing R_PPS*. It is now set by κ (requirement 6), not by
     the antenna-port echo, and the antenna-side pad no longer relaxes it.

7. **No static load step on any PEROUT driver, and no watermark driver current on the dongles' rail (Caleb,
   2026-10-14) [D; mechanism under test].**
   - *Evidence:* Survey's FoB1 pilot fold shows ΔH with sharp structure across ~1–2 MHz, which points receiver-side.
     The candidate is a conducted path: today a DC-coupled ~50 Ω load on SDP0 puts a tens-of-mA static step on the
     host's 3.3 V and ground every half second.
   - Every PPS and comb destination is **AC-coupled** with no DC path to ground. Rev 2 already blocks DC after PPS_IN
     (100 nF, REV2-NOTES item 8), and the comb's high-pass is a series C. EXTINT's load is a CMOS input, so it draws no
     static current either.
   - The HAT's PEROUT buffers run from **their own LDO**, decoupled locally. They are not on the rail that feeds the
     dongles' USB power, and the return currents keep off the dongles' ground path in layout.
   - Caleb's two-stage bench test (SDP0's lead onto a 50 Ω load, then a DC block) decides how much this matters. The
     requirement is cheap, so it stands either way.

**Acceptance test for any prototype (Caleb):** a 1 Hz-step fold on PN511 (Survey's fold-phase method), PPS toggling vs
PPS held at a **driven constant** level (never `func=NONE`). It must show **no step at the 0.05 ns level**. The bench
precursor: a VNA trace of S13 (comb and PPS inputs to each leg) confirming ≤ −27 dB before the DSA. A direct ΔS11 of
10⁻³ is near a hobby VNA's trace noise, so the fold is the real test.

### Two RTL-SDRs per clock (Bob, 2026-10-12)

Bob: two dongles per clock is "a small incremental cost over one dongle and a big benefit". Three is not ruled out, but
two is the sweet spot. The roles come from the lead's continuous-observation runs (run3–run5, 10-12):

| role | what it does | leg |
|---|---|---|
| **PRODUCTION** | continuous time-transfer observation on **one UHF channel, tuner mode**; never retunes | **U** |
| **FLEX** | watermark epochs, HF and other bands, survey. bbgld lends it out only while LOCKED and revokes it on GNSS loss | **L** (direct sampling) plus tuner bands |

Requirements that follow. The measurements are the lead's [M]; the board consequences are mine [D]:

1. **The comb must be in band at UHF on the production leg, at a level that is visible but does not mask PN511.**
   - Measured at ch33 (584 MHz) from the run5 raw (0.5 s captures, fold score on the 64 kHz line grid) [M]:
     - MadHat BBG2: +3.9 dB, against +0.7 for the rival grids. Weak, but present.
     - NewHat BBG0 (FoB1): **absent**. Earlier: 0.3–1.0 dB, flat across grids, against +25.0 dB at 30 MHz. The comb
       there was described as going through a 20 dB pad [A]: from a 10-11 change notice, never stepped, and a pad
       value is a claim until stepped.
     - In the other direction, NANO1's comb **masked** PN511 at gain 40.2 on 10-05 [M].
   - So the UHF comb level is a **per-leg, per-site pad value** chosen at commissioning, not a board constant. The
     existing UHF-only comb branch (decision 2; DNP until now) becomes **fitted on the U leg**, with its tap as
     footprints for a stepped pad.
   - Acceptance: the fold score at the production channel must sit inside a band, both above detection and below
     PN511 masking. Both edges are set from the first commissioning measurement, not guessed.
2. **The production dongle never retunes, CONDITIONAL on a proven UHF phase tie [A].**
   - Every RTL retune loses exactly 2 samples at 2.048 MS/s, **−0.98 µs** [M]: Caleb measured −981.8 ns to ~10–15 ns
     in bbgld's closure (`docs/measurements/2026-10-06-tuner-vs-direct-epoch-closure-bbg1.md`), and run5 confirms it
     at −4.0 samples per epoch of two retunes (medians −4.006 and −4.012) [M, the lead]. A receiver held on one channel
     avoids that step.
   - **The premise is untested [A]:** that the in-band UHF comb ties the stream's **time offset** to the PHC, not only
     its rate. At UHF the comb lines are M-th PM sidebands (the M·f_m displacement and the period-2 edge structure),
     and nobody has shown a UHF phase tie as clean as the HF one. The lead will test it on BBG2 once Bob raises the
     UHF drive.
   - **Fallback, if it fails:** brief HF epochs on the FLEX dongle, which makes the HF tie and transfers it to the
     production stream at the cost of a cross-dongle step. The board supports both, so the test changes software,
     not the layout.
3. **The production dongle holds ≥ 2.4 MS/s with no gaps.**
   - Bandwidth as the lever on the ~20 ns code wander is [D], pending Survey's two-dongle test. If that test says the
     wander is in the RECEIVER, more bandwidth may not fix it. The gap-free requirement stands either way.
   - At 8-bit IQ that is ~4.8 MB/s, well inside a USB 2 port.
   - The risk is contention, not capacity, so give it **its own USB path, away from the network**. NewHat's Wi-Fi shares
     bus 3 with BBG0, and NewHat had three run5 drops (1.6, 1.9 and 5.6 s) where MadHat had none [M]. The cause is
     unproven; the rule is cheap.
   - Which Pi 5 ports sit on which RP1 controller is **[A] until read from the Pi 5 documentation**, and the
     enclosure's port choice follows from it.
4. **Address dongles by serial, never by enumeration order [M].** bbgld's radio worker reopened by stored USB index and
   ran MadHat's arm on BBG2 instead of NANO1 for ~8 minutes on 10-12 (fixed on main, 9beb769).
   - **Manufacturing step:** program a **unique EEPROM serial** into every dongle (`rtl_eeprom -s`) before it ships in
     a clock. `radiolock` already refuses shared serials.
   - A fixed USB port path is the fallback identity. The enclosure should fix which dongle goes in which port.
5. **Option: one antenna to both dongles through a Wilkinson [DNP].** That makes receiver differencing possible, which
   Survey's wander test uses today. It conflicts with separate L and U legs, so it is a **DNP-selectable** split on the
   U leg (0 Ω or Wilkinson footprint), not the default.
   - Mind the band: one Wilkinson measured only **5.7 dB of isolation at 100 MHz**, against 25.6 dB at 519 MHz, so the
     two dongles load each other below ~300 MHz.
6. **Power:** decision 7's PoE+ budget already carries three dongles, so two fit with margin.
7. **Open (gated on Bob's antenna choice):** the FLEX dongle also surveys tuner bands. Whether it reaches VHF/UHF
   through the L leg's antenna, or through a switch or split from the U antenna, depends on how many antennas a clock
   has. The rev 2 injector dropped the ADG918 whip switch, so today the L leg reaches the bands its antenna covers and
   no others.

## The interface: coax list and ribbon

**Coax (u.FL ↔ u.FL pigtails, short and matched where noted):**

| net | from → to | what | notes |
|---|---|---|---|
| PPS | HAT SDP0 buffer → injector | 1 Hz PEROUT, `--align` (~~target-time~~: on stock igb FREQOUT, MEASURED 2026-12-21; the mode is the DRIVER's choice, and a FREQOUT PPS has no interrupt a dead time-sync path could take) | the same edge GNSS EXTINT sees; 20 cm u.FL–u.FL jumper, delay-matched (item 11) |
| COMB | HAT divider → injector | 32 kHz square | arm B; ÷25 of SDP1 in arm A; same 20 cm jumper (item 11, proposal) |
| LF_COMB | HAT divider → injector | 6.4 kHz square | DNP until the LF PoC decides |
| ADC_CLK | HAT SDP1 buffer → injector | 800 kHz (arm A) | DNP in arm B |
| REF_25M | HAT TCXO buffer → injector | 25 MHz | DNP until the SDR-clock option is proven |

**Ribbon** (proposed, 2 × 8, 1.27 mm, keyed):

| pin | net | pin | net |
|---|---|---|---|
| 1 | +5V_RAW | 2 | +5V_RAW |
| 3 | GND | 4 | GND |
| 5 | I2C_SDA (Pi I²C1, GPIO2) | 6 | I2C_SCL (GPIO3) |
| 7 | GND | 8 | INT_N (expander → Pi) |
| 9 | ADC_SCLK (Pi SPI, DMA) | 10 | ADC_CS / CNV-arm-B |
| 11 | ADC_SDO_A | 12 | ADC_SDO_B |
| 13 | GND | 14 | ADC_SDI |
| 15 | RESET_N (injector expander + ADC) | 16 | GND |

Why it looks like this:
- **All DSA and select control goes through an I²C GPIO expander on the injector.** The PE4312 serial interface is slow
  and static, so bit-banging it from an expander costs nothing. That turns ~8 control lines (CLK, DATA, four LEs, two
  selects) into two wires.
- **The ADC keeps a direct SPI**, because its stream needs DMA contiguity (LF-1).
- **Power crosses as +5V_RAW only,** regulated locally on the injector, so the injector's noise floor does not depend on
  the HAT's rails.

**Pi GPIO allocation (HAT side)** [D; check against `pi5-pcie-and-rp1` pin traps]:
- GPIO0/1: HAT ID EEPROM only.
- GPIO2/3: I²C1 (RTC, INA226, TMP117, the injector expander and EEPROM).
- GPIO14/15: GNSS UART.
- SPI0 (GPIO8–11): the ADC. Avoid spi2-pi5's default CS on GPIO0.
- GPIO12/13: PWM, for the heater and spare.
- Four spare GPIOs for the PEROUT buffer enables.
- Two more for the external PPS-out gate (item 10): HEARTBEAT (out, toggled by bbgld) and GATE_Q (in, readback).
  Neither needs a particular reset pull, because no static level can enable the output.
  A third, KILL_N (out, 2026-10-20), is an immediate clear, externally pulled to the clearing state.

## What the next step is

1. **Bob:** review this partition. In particular:
   - the TCXO parked off nominal;
   - PEROUT readback using SDP3, which displaces the cross-connect by default;
   - PoE+ as required;
   - 89 vs 85 mm.
2. **Hardy:**
   - read the Pi 5, TimeHAT and i210 mechanical and electrical references into doclib;
   - settle the outline;
   - then start `hw/bbg-hat/` and a new revision of `hw/bbg-injector/` in KiCad, on `hardy/*` branches.

   The existing `bbg-injector` schematic is a starting point for the DSA and tap blocks only. Its LF chain is redrawn.
3. **Open items that need a PoC, not a decision:**
   - the divider's duty (item 4 above);
   - the dongle external-clock input;
   - the LF ADC part, after the A/B result;
   - Pi 5 per-port VBUS switching;
   - the PE4312 delay-vs-setting table.
