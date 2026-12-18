# The 85 × 56 board outline, and why the enclosure is the heatsink

*Decided 2026-09-07. Supersedes the two-board "hat stack" split.*

## The 65 mm HAT limit is a clearance rule, not a size limit

Every board-area figure in this project had been computed against 65 × 56 mm, the standard
HAT outline. That limit exists for one reason: to clear the Raspberry Pi's Ethernet and USB
connector stack, which occupies the last 20 mm of the board's length.

An 18 mm standoff already clears that stack. With one, the usable outline becomes
**85 × 56 mm — the Pi 5's own footprint** — and the area budget changes materially:

| option | content | of 65 × 56 (3640 mm²) | of 85 × 56 (4760 mm²) |
|---|---|---|---|
| **one digital board** | 2180 mm² | 60% | **46%** |
| two boards: NIC | 1370 mm² | 38% | 29% |
| two boards: BBG | 810 mm² | 22% | 17% |

Comfortable for four layers carrying an RF section is 30–40%; tight but feasible runs to
about 48%. At 65 mm a single board was 60% and the split was forced. At 85 mm it is 46%
and **the reason to split has gone.**

### What the single board wins

1. **It deletes the stacking-header problem.** Two boards would have needed a stacking
   header with roughly 22 mm of unsupported pin tail carrying a PCIe differential pair.
   There was no clean answer to that; the question now does not arise.
2. **The extra 20 mm buys zoning, not just area.** Three regions along the length — NIC at
   one end, DC entry and switching regulator at the other, comb and PPS generation in the
   shielded middle. At 65 mm those were elbowing each other, and the shielding approach
   this project settled on is per-module and per-frequency, which needs the separation.
3. **The magjack (13.5 mm, the tallest part) and the status display both end up on the top
   surface** with nothing above them.
4. Staged bring-up survives: depopulate the BBG section, bring up the NIC, then populate.

### Two costs, both acceptable, neither to be discovered late

- **The 20 mm strip is a cantilever.** All four HAT mounting holes fall inside the first
  65 mm, so nothing supports the extension. An RJ45 is plugged and unplugged by hand, so a
  magjack out there is levering an unsupported board: add a fifth support post, or specify
  2.0 mm stock rather than 1.6 mm.
- **It is no longer a spec-compliant HAT outline** and will not fit an off-the-shelf HAT
  case. Irrelevant given a custom enclosure, but it makes the enclosure mandatory.

## Cooling: in a sealed box the fan removes no heat

The standard Pi 5 active cooler is treated as mandatory and fits under the 18 mm standoffs,
leaving roughly **7–8 mm of plenum** above its top-facing intake — about 23–27% of the fan
diameter, which is degraded rather than choked. A vent cut-out in the board over the intake
removes the concern. That cut-out is a **hard keep-out in the middle of the board and must
be placed before any other part**; its exact position comes from the Pi mechanical drawing.

The more consequential point: intake-on-top, exhaust-out-the-edges is a **closed loop inside
a sealed enclosure**. The fan moves heat off the SoC into the internal air and removes no
heat from the box. The entire ~15 W budget leaves through the walls, so **the enclosure is
the heatsink and must be sized as one.**

| enclosure | wall area | sealed, still air | vented, 5 CFM |
|---|---|---|---|
| small die-cast, 150 × 100 × 50 | 550 cm² | +39 K | — |
| medium die-cast, 200 × 120 × 60 | 864 cm² | +25 K | — |
| **ABS, 330 × 234 × 142 (11 L)** | **3147 cm²** | **+10 K** | **+5.5 K** |

*Assumptions: 15 W dissipated; natural convection h ≈ 7 W/m²K; 3 mm ABS wall adds only
0.06 K/W conduction against ~0.6 K/W convection, so material conductivity is not the
binding term. Vented figures are chimney arithmetic, ρcₚ ΔT V̇.*

**A large plastic box solves the thermal problem by brute force before any vent is cut.**
Venting takes 11 L from +10 K to +5.5 K, and returns fall off past about 5 CFM
(2 CFM → +13.6 K, 10 CFM → +2.7 K).

### ABS is also the right RF choice

The GNSS antenna sits inside the enclosure, so the enclosure must be RF-transparent —
which rules out die-cast regardless of thermal performance. ABS provides no shielding, but
that costs nothing: this design does its isolation in module-level shield cans, because the
measured isolation requirement is per-frequency rather than a single global figure.

### Stirring helps the oscillator; fan-speed modulation does not

A well-mixed enclosure is isothermal, and **gradients** are what an oscillator responds to.
A static temperature offset is absorbed by the disciplining loop; a moving gradient across
the crystal is not. The residual risk is that **fan speed tracks compute load**, which would
place a systematic in the measured phase correlated with the instrument's own activity —
the same class of confound already documented in the meteorological correlation work.
Consider pinning the fan to a fixed duty cycle.

**Amended 2026-10-15: MEASURED, and now a requirement — run the fan at a FIXED duty, never the stock
bang-bang curve** (the lead, 10-15, from the outage campaign's temperature loggers). The Pi 5's stock fan
control switches between 0 and ~2300–2700 rpm every 2–3 min near 47 °C CPU, and the NIC crystal follows it:
in LOCKED operation, applied frequency against fan state (fan leading by ~30 s) gave r −0.74 and a
fan-on minus fan-off step of **−142 ppb on NewHat**, and r −0.50 and **−25 ppb on MadHat** (~1 h each,
21–23 cycles; correlation ~0 beyond 120 s). NewHat's DS3231 board temperature swung 32.75–33.25 °C with it.
**Sign, named (the lead, 10-15): fan ON makes the crystal run FASTER.** The −142/−25 ppb figures are the servo's
*applied* frequency, which falls when the crystal runs fast. In holdover, measured as the PHC's own rate
(+ = fast), MadHat's step at each fan-OFF edge is −28.8 ppb (median of 21 edges, rate 60 s after minus 20 s before):
the crystal slows when the fan stops. At fan-ON edges the same statistic gives only +3.0 ppb.
**Resolved the same day (lead, lag sweep on the same data):** the +3.0 sampled the on-response too early. It
reaches **+21 ppb at 90–120 s**; the off-response peaks at **−29 ppb by 60 s** and is cut short by the 60 s
off-period (2 untruncated edges read −40.7). Both return to ~0 at +180 s, one fan cycle (median 126 s on, 60 s
off). So the two directions are comparable in size and differ in speed (warms fast when the fan stops, cools
slowly when it starts): convection and thermal mass, not fan inrush current. The fan's supply path is not a
separate hazard. Before/after statistic for any baffle or fan change: the on-edge step at +120 s, ≥ 20 edges.
**Amended again 2026-10-15 (Caleb, replicated by the lead): the fan accounts for NewHat's EXCESS wander, not a
third of it.** Fan state fitted as an FIR at lags 0–360 s explains R² 0.80–0.90, and out of sample takes the sd
from ~66 to ~26 ppb. The ~25 ppb left is the clean-block level (crystal wander plus servo noise, not fan-driven).
Cumulative pull −282 ppb at 60 s, roughly 2× the single-lag step; the long-lag sum is poorly constrained. NewHat's
30–40 ns locked degradation is fan forcing, so the fixed-duty requirement above is the dominant oscillator-side
fix on the evidence, not one of several.

**Foam on MadHat's NIC removed the fan coupling (the lead, 2026-10-15) [M].** Bob covered almost the whole i210 card
in 3/8" low-density foam at 18:35–18:42Z (it both blocks the fan's lab air and insulates the crystal; heat leaves
through the RJ45 and the PCIe slot). After a ~35 min warm-up (crystal settled +1.85 ppm slower, excluded):

| measure | before | after |
|---|---|---|
| per-edge step, on (+120 s) / off (+60 s) | +13 / −21 ppb (n 43/42) | −1 / +5 ppb (n 22/22); −4 / −0 in holdover |
| FIR cumulative tap at 300 s | +92 ppb | −5 ppb |
| minute-band XO sd, LOCKED | 15.6 ppb | 4.0 ppb (9.6 in holdover) |
| fan edges per hour | ~30 | ~30 (duty 0.69 → 0.83) |

The edge rate did not change, so the drop is coupling, not fewer edges. Caveats: foam does both jobs, so this does
not separate airflow from insulation (the HAT rule asks for both); a lab ceiling fan ran 20:00–22:00Z over the
after-period, though the LOCKED sd read 4.0 ppb straight across 20:00Z. **For the HAT [D]:** at 4 ppb of minute-band
wander, Caleb's 35–43 ns/ppb puts the crystal's holdover term at ~150 ns, below today's 0.4–0.6 µs arm floor. So
even a plain NIC crystal, shielded from the airflow, sits below the knee. Shielding the TCXO is worth as much as
its grade.
In a 15 min holdover window NewHat's held PHC oscillated about ±120 ppb (r −0.80) and the broadcast-only
estimate was 8.5 µs off at 5 min. That alone breaks the HAT's ≤ 32 ppb per 240 s bound by ~4× *(stale yardstick, restated 2026-10-16 in HAT item 2:
inside the 30 s survival bound, ~400× over the 3e-10 accuracy bound; the requirements below stand)*. So the
speculation above was right in kind and the confound is the fan's ON/OFF, not only its speed. Requirements:
- **fixed fan duty** (or fan off, if the thermal budget allows; a sealed box gains nothing from bulk flow);
- **TCXO out of the fan's direct airflow**, ideally under a small cover or in a still-air pocket;
- **log fan state beside the frequency** (bbgld), so any residual coupling is visible rather than inferred.
- **set the fan duty at boot (`config.txt`, e.g. `dtparam=fan_temp0=…`), never by a runtime sysfs write**, and log
  a readback (pwm, cooling state, trip points). A runtime write reverts silently on reboot: NewHat's fixed-duty test
  (2026-10-15, `trip_point_1_temp` 50000 → 30000 at runtime) is detectable only because its templog records `trip1`.
  Any pwm step, including the upper trip points in afternoon sun, is a fan edge and must be logged as one.

Placement rules that follow: put the oscillator on the **top** side, so its heat rises away
instead of preheating the fan intake; keep it away from the exhaust edges and from the
switching regulator.

### Oscillator heat is a variant problem, not the baseline

The generation-1 baseline oscillator is a TCXO at roughly 20 mW — 0.1% of the box budget,
thermally invisible. An OCXO (about 1.5 W steady, 4 W during warm-up, 10–27% of the budget)
is needed only on units destined for a flown indoor calibration. Carry the footprint and the
thermal provisions; most units never populate it.

## Requirements from the field, for the next prototype (Bob, 2026-09-30)

**A place for an LF loopstick and a DEDICATED LF SDR (Bob, 2026-10-01).** His words: *"We won't have LF loopsticks
on the current 'bench prototype' clocks that're just made from off-the-shelf parts. When we lay out our own PCB,
we'll have a place for a loopstick and a dedicated LF SDR."* Two requirements fall out, and one open item closes:

- **Mechanical**: a mounting provision for a ferrite loopstick, which is a long cylinder and will not fit the way
  the whips do — see `lf-loopstick-guide.md` for the winding that survived (bifilar on ONE rod, centre leads
  returned along the axis so they enclose no flux) and `vlf-loopstick-design.md` for the resonant design that is
  dead.
- **Electrical**: a **third receiver**, dedicated to LF, rather than borrowing one of the two SoOP dongles. The
  reason is in this project's own measurements: on a shared dongle, LF competes with the comb for the same 8-bit
  converter, and the U leg's 52 % rail at MF is what that looks like. A dedicated LF input can carry its own
  filtering and its own pad without negotiating with the UHF path.
- **CLOSES, until that board exists**: **WWVB is out of scope on the bench prototypes.** The whips are ~10⁻⁴ of a
  wavelength at 60 kHz, and no amount of floor improvement reaches a signal the antenna cannot capture — measured
  at FoB0 and FoB1 alike. So "WWVB by submission time" should not be planned against a bench-prototype node, and
  the PTTI paper-notes reminder to that effect needs amending rather than waiting.

Written after two nights in which the PHC's crystal moved ~3.5 ppm between the yard and the house and the
only temperature beside the data was the Pi's SoC — a fan-cooled, load-heated chip 5 cm from a crystal in
free air with almost no thermal mass, which explained the XO's movement only to ~0.8 ppm (Caleb's dawn
ramp vs the survey's three-point comparison). The I210 itself has **no thermal sensor or diode** (datasheet
Table 1-2; only the I350 has one), so on the current card there is nothing to read.

1. **A temperature sensor thermally coupled to the PHC oscillator** — on the same copper as the crystal
   (or the TCXO/OCXO can, when that variant is fitted), not the SoC and not the board's far corner. It is
   the regressor `bbgld` needs for an XO model, and it decides whether a frequency step is temperature or a
   fault. Cheap parts suffice (DS18B20 on 1-Wire, or an I²C TMP117); resolution 0.1 °C, sysfs-readable, no
   driver work. Until the board exists, the same sensor taped to the I210-T1's crystal is the interim
   (`docs/reference/host-commissioning.md`, PHC section).

   *Role clarified 2026-10-05 (Bob):* while GNSS is applied the servo's `adj` is a better thermometer of the crystal
   than any sensor; this sensor earns its place in **holdover**, where `adj` measures nothing and a temperature is what
   predicts the frequency (at the measured 239 ppb/°C), and in separating thermal from non-thermal kicks.

   ⚠ *Resolution corrected 2026-10-15 (Hardy, from Bob's question): "0.1 °C" above is too coarse.* The sensor is
   calibrated in place against `adj` while GNSS is applied, so its **accuracy does not matter; its resolution, noise
   and short-term stability do**, and so do its lag and gradient to the quartz. Size it from the frequency it must
   predict, ~0.3–1 ppb (the σ_y ≤ 3e-10 target):
   - **bare crystal (today's NIC, 239 ppb/°C [M]):** 1–4 m°C. A DS18B20's 62.5 m°C step is a 15 ppb step; even a
     TMP117's 7.8 m°C LSB is ~2 ppb. Sub-mK needs a thermistor or RTD on a 24-bit ratiometric ADC.
   - **TCXO (the HAT):** the residual slope is tens of ppb/°C [A], so 10–50 m°C suffices and a **TMP117 (±0.1 °C,
     7.8 m°C LSB, ~$3–4 [A, price from memory]) has margin**. The limits are then the sensor-to-quartz lag and the
     TCXO's thermal hysteresis and compensation ripple, not the sensor. The TCXO's f(T) is not monotonic, so learn
     it as a curve, and fit a lag (or a dT/dt term).
   - **Thermal bond on the HAT:** the TMP117 on the same isolated copper island as the TCXO's ground pad, top side
     (one-sided assembly), the island cut from the board pour so both see the same temperature, and the TMP117
     placed upwind of nothing (inside the still-air cover over the TCXO).
2. **An adjacent resistive PWM heater, thermally coupled to the same oscillator** (Bob's idea). Not an oven —
   a small heater the daemon can use to *steer the crystal's frequency* by a few ppm when ambient parks the
   PHC's correction on or near a null it should avoid, or holds it off a null it wants:
   - the **comb null** at `adj = +64.0 ppm` (`combnull`; `N/(1+adj)` integer), where the PEROUT's edge
     placement is degenerate and the duty-error signature is discontinuous — a hazard to stay away from;
   - the **receiver-side beat null** at `adj ≈ −ε_XO + ε_d` (Caleb, 2026-09-30: 27.2 ppm outdoors, predicted
     ~28.4 indoors as the XO moved), where the ~800 Hz −10 dBc sideband on every comb line *vanishes* — a
     place one might want to sit. ⚠ **AMENDED 2026-10-02 (Caleb): NOT a place to sit — see item 3.** The
     sideband does not vanish there, it stops *averaging*: near the null its beat period exceeds the capture
     and the PM becomes a quasi-static, slowly wandering phase on every line. And a correctly disciplined
     node sits beside this null by default, because `adj + ε_XO ≈ 0` leaves `f_beat = 28.8 MHz · ε_d`, set by
     the SDR's crystal alone. The lever for this one is on the **SDR** side, not the PHC's.
   **Tempco now measured (the lead, 2026-10-02): +239 ppb/°C at the HAT-stack DS3231, r = 0.967 over 14.7 h** —
   so a heater holding the XO 10 °C above ambient has ~2.4 ppm of authority, which sizes it; and the comb null at
   +64 ppm is 92 ppm from the i210's operating point, i.e. ~380 °C away, so the heater's job on this NIC is
   steering within a window, not escaping a null.
   With the crystal's tempco known from (1), the heater's duty cycle becomes a slow, bounded frequency
   actuator that keeps `adj` in a chosen window without touching the servo's phase loop. Needs only a GPIO
   PWM, a resistor and a thermal path; the enclosure analysis above already says the box is isothermal
   enough that a few tens of mW at the crystal will not be seen elsewhere. Log heater duty beside
   temperature and `adj` so the three can be separated afterwards.

Both belong on the digital board next to the PHC oscillator footprint (`bbg-two-board-split`), on the top
side with the oscillator per the placement rule above, and both are DNP-able.

3. **The SDR sampling clock must be parked a few ppm AWAY from the node reference — never on it, never near
   it, and never left to wander through it** (Caleb, 2026-10-02, from Bob's question *"are there sampling
   clock frequencies that interact hazardously with the comb, and should we heat the SDRs to push their
   TCXOs away?"*). The mechanism is the two-clock beat (claim register row J, **measured**):

   ```
     f_beat = 28.8 MHz · | adj + ε_XO − ε_d |        (29.0 Hz per ppm of difference)
   ```

   (GLOSSARY, 2026-10-02: this quantity is now the symbol **f_sb**, the sampling-clock beat sideband; `f_beat` is
   kept here as written that morning. f_m, the PHC-only sawtooth rate, is the other sideband and is receiver-independent.)

   where `adj + ε_XO` is the PHC's net rate error and `ε_d` the SDR crystal's. The comb's edge-quantization
   structure beats against the SDR's sampler and lands as a sideband on **every** comb line, −6 to −10 dBc
   at `adj = 0`. It is irreducible by disciplining the PHC: discipline sets `adj + ε_XO → 0`, which parks the
   beat at `28.8 MHz · ε_d` — **10.2 Hz on BBG0 (ε_d +0.355 ppm), 21.8 Hz on NESDR1 (+0.757 ppm)**.

   **Which sampling-clock offsets are hazardous — three regimes, from the measured law:**

   | regime | condition on `Δ = adj + ε_XO − ε_d` | what the sideband does | verdict |
   |---|---|---|---|
   | **separated** | `\|Δ\| ≳ 1 ppm` (`f_beat` ≳ 30 Hz, ≳ 50 bins at 0.625 Hz) | a resolvable sideband; averages to `φ/(2πN)` in timing (register M: 0.003 ns at 780 Hz) | **safe**, mask it |
   | **crowded** | 0.02 – 1 ppm (0.6 – 30 Hz) | inside the line-finder window at −6 to −39 dBc; biases a windowed argmax, still averages in timing | avoid for spectral work |
   | **slow-beat** | `\|Δ\| ≲ 0.02 ppm` (`f_beat` ≲ 1/T_capture ≈ 0.6 Hz at 1.6 s) | **does not average**: the PM becomes a quasi-static phase on each line that wanders as `ε_d` wanders | **hazard** |

   The slow-beat number, **derived** from the measured PM amplitude: at the `adj = 0` level (0.45 rad) an
   unaveraged beat is `0.45/(2π f)` of apparent delay — **7.2 ns at a 10 MHz line, 72 ns at 1 MHz**; at the
   level measured near the null (−39.2 dBc at +26.6 ppm, ~28 dB below, so ~0.018 rad, mechanism of the
   suppression not established) it is **0.3 ns at 10 MHz and 2.9 ns at 1 MHz** — against a 20 ns budget, not
   negligible at LF/MF, and *wandering*, not constant. **A disciplined node with sub-ppm TCXO dongles lives in
   the crowded regime and visits the slow-beat one**: BBG0's crystal read **+0.355 ppm indoors and −0.110 ppm
   outdoors** (register row L), so it crossed `Δ = 0` on an ordinary change of site.
   **And at every cold start** (Survey, `2026-10-04-dongle-crystal-warmup-under-streaming.md`): BBG0's crystal moves
   **+136 ppb in the first ten minutes after a cold open** and is not settled at ten (τ 5–10 min), BBG1 ~100 ppb/min
   when freshly plugged — so a sub-ppm dongle **sweeps ε_d through the slow-beat regime at every boot**, not only
   between sites. Any design that parks the SDR clock by trim must do so after warm-up, or heat to a fixed point
   first; any analysis of the first ten minutes after an open must treat f_sb as moving.

   **What a heater on the SDR can and cannot do.** A TCXO is temperature-*compensated*: its whole excursion
   over −30 to +85 °C is of order ±0.5–1 ppm (**assumed**, datasheet class; the per-unit curve has not been
   measured here), so a heater has fractions of a ppm of authority — enough to reach the separated regime
   only if the unit's curve cooperates, and in a direction that differs unit to unit. It is a **stabilizer**
   more than a lever: holding the TCXO at a fixed warm point stops `ε_d` from wandering through zero
   during a run, which is the failure that actually occurred. **Measure the curve before relying on it**, the
   same way item (1) demands the PHC XO's tempco.

   **The levers, ranked:**

   1. **Generate the SDR's 28.8 MHz from the node reference at a DELIBERATE offset** — `28.8 MHz · (1 + 3
      ppm)` from the clock generator `node-hardware-design` already assigns to this job (Si5351A is "the right
      part for generating the dongles' 28.8 MHz"). Then `Δ` is a known constant, `f_beat` sits at a fixed
      **86 Hz** (~140 bins), the mask is exact, and nothing thermal enters. This is the design answer.
   2. **A VCTCXO with its control pin driven**: ±5–10 ppm of electrical pull, set once by `bbgld` from the
      measured `ε_d`, no heat.
   3. **A heater on the SDR TCXO** (Bob's proposal): a stabilizer; small authority; per-unit curve required.
   4. **Always, independent of hardware: mask `±28.8 MHz · ε_d` around every comb line with `ε_d` measured
      per capture** (from the comb slope or the pilot method) and **record `ε_d` beside every result** — the
      register's existing remedy, and the only one that works on the bench prototypes as built.

   ⚠ **The tempting design is the worst one.** Deriving the SDR clock *exactly* from the node reference
   (`Δ = 0` by construction — the common-clock array of `node-hardware-design`, and the X310 locked to the
   lab 10 MHz) parks the beat at **0 Hz**: a fixed per-line phase pattern that is absorbed into the
   calibration constant and is therefore **unobservable** — a safeguard that cannot fire. The X310's
   2.6–3.3 ns agreement says the constant form is benign for timing, but nothing can then show it is
   constant. Prefer a known non-zero offset to a zero one.

   **And the PHC-side nulls are a separate hazard with a separate lever.** The comb null at `adj = +64 ppm`
   (item 2) moves with the NIC crystal's lot: the i210s measured −27.4 to −28.4 ppm (null 92 ppm away, safe);
   the one i226 measured sits at **+11.8 ppm, 40 ppm from the i210s and on the other side of zero**
   (`2026-09-19-two-i210-crystal-comparison.md`), so an i226 node runs at `adj ≈ −12 ppm`, 76 ppm from the
   +64 null — safe for 32 kHz, but `comb-frequency-choice.md` criterion 4 ("crystals sit 28.6–28.8 ppm") is
   an i210 fact and must be re-evaluated per NIC lot before any other comb frequency is considered.

   Placement: the SDR clock source goes on the RF/injector board beside the SDR footprints, with its own
   temperature sensor if a heater is fitted; the offset value is a `bbgld` configuration item, logged beside
   `adj` and `ε_d` so the three can be separated afterwards.

4. **Per-leg attenuation on the ANTENNA side of each combiner, settable** (Caleb, 2026-10-02, from Survey's run9
   measurement at FoB1). A strong site puts a TV channel 29 dB hotter into the UHF whip than the lab did; the 8-bit
   converter rails on the signal alone and the UHF comb goes under the in-channel floor, and gain cannot separate them.
   The fix is a pad between the whip and the combiner — on the FoB1 bench prototype a barrel, 15 dB to start — which is
   a **per-site, per-band** value. On the board: a pad footprint (or a digital step attenuator the daemon sets from the
   measured in-channel floor) on each antenna leg *ahead of* the injection point, so the comb is never attenuated with
   the signal; and provision for a **UHF-only injector branch** (a high-passed comb path at a higher level than the MF
   budget permits) for the case where padding the signal costs VHF. Full arithmetic: `fob1-rf-chain-configuration.md`,
   run9 section; `injector-level-budget.md`, third element.
   **DECIDED (Bob, 2026-10-02, same day): the antenna leg gets a FIXED pad, never a DSA.** DSAs stay on the comb and
   PPS legs. Two reasons, both in `antenna-leg-attenuation-fixed-pad-not-dsa.md`: the antenna→injection path is
   **upstream of the injection point and outside the calibrated path**, so a setting-dependent delay there is
   unobservable, where a DSA on one watermark leg is observable comb-vs-PPS (differentially only — never step both
   together, or characterise each once); and
   the front-end IMD that deafens a receiver to LPTVs near the full-power towers is present at *every* tune, so the
   attenuation that cures it never needs to change between tunes — attenuation ahead of the nonlinearity improves
   LPTV-over-IMD 2 dB per dB. The footprint is a 0/10/20 dB jumper-selectable pad, sized from first light's AGC
   back-off and stepped after install; the UHF-only comb branch provision stands and does not replace the pad.

5. **Keep the receive antennas OFF the board stack** (Hardy, 2026-12-18, from Caleb's measurement). **MEASURED** at FoB0
   on TimeHat (a Pi 5 with a TimeHAT i226 and the V1 one-line board, open on the bench, no enclosure), an Airspy Mini at
   LNA/mixer/VGA 11/8/5 and a 48 cm whip (Caleb, 2026-12-18; each figure from 1 s of a 5 s capture, comb on; the floor
   is the 10th percentile of 10 kHz blocks' median 1 Hz density, which ignores the comb's lines):
   - **50 Ω load on the tee at the HAT** (00:27Z): the floor reads the receiver's own, so with the Mini also at the stack
     nothing enters by conduction or coupling into the receiver; what follows enters by the antenna.
   - **Whip on the tee at the HAT** (00:33Z; also 00:15Z): the floor **7.7 to 9.4 dB above the load's** (8.6 / 7.7 /
     7.7 dB at 105.5 / 207 / 211 MHz at 00:33Z; 9.4 dB at FM at 00:15Z).
   - **Whip about 3 m away on coax** (Bob's move 00:39Z, read 00:40Z, nothing else moved): **at 207/211 MHz the floor
     fell to the load's level** (−114.7 / −119.9 against the load's −115.2 / −118.9 dBFS/Hz, from −107.5 / −111.2 at
     the HAT).
   - **FM is a placement effect, not a falling floor:** there the floor ROSE 3 dB (−113.0 against −116.1 dBFS/Hz at the
     HAT), still about 12 dB above the load's (−124.7), and FM's SNR rose about 7 dB only because the stations arrived
     about 10 dB stronger at the new spot.

   One move changed two things, the distance from the stack AND the whip's place in the room, so **"the stack's own
   broadband noise set the VHF floor at the whip base" is the leading explanation [D], not yet a measurement.**
   Requirements [D]:
   - **Measure the floor against the load at about 0.3 m and 1 m as well, all three distances along ONE line from the
     Pi.** A floor that falls monotonically with distance turns the explanation into [M], and the same series sizes the
     separation that is enough, which is not known (somewhere between 0 and 3 m). Do it before the enclosure layout is
     fixed.
   - **No whip on the enclosure beside the electronics,** unless that series shows the separation is small: antennas on
     a feedline, or mounted with real separation.
   - **The Pi 5 itself is unshielded.** The ABS enclosure's case rests on module-level shield cans (section *ABS is also
     the right RF choice*), and the Pi is not canned. Either the antennas stay away from it, or something screens it.
   - **LonSky may already show this** [A]: its whips are on its unshielded box beside the Pi. If anyone revisits its
     floors, read them against a 50 Ω load first.

## The oscillator thermal island (Bob, 2026-10-15)

**The idea (Bob).** While GNSS is applied, the servo's `adj` measures the oscillator's frequency to ppb or better.
So it calibrates a temperature sensor in place: learn frequency against sensor temperature while locked, then use the
sensor to predict the frequency in holdover. The model is only as good as the sensor's agreement with the quartz, so
**the first priority is tight thermal coupling between the sensor and the oscillator**. The coupling of that pair
to the rest of the board comes second, and is a choice with good and bad sides. No bench test is planned for this
(Bob); it is a layout decision, verified on the first assembled HAT.

Marks: **[D]** derived, **[A]** assumed (part data from memory, check before fab), **[M]** measured.

### 1 · Sensor and oscillator: one thermal node

- **Accuracy does not matter; resolution, noise, short-term stability and lag do** [D]. `adj` calibrates the
  sensor's offset and gain in place. Resolution follows from the frequency to be predicted (≈ 0.3–1 ppb, the
  σ_y ≤ 3e-10 target), with the sizing in field requirement 1 above. For a TCXO it is 10–50 m°C, and a **TMP117
  (±0.1 °C, 7.8 m°C LSB, ~$3–4) has margin**; for a bare crystal it is 1–4 m°C.
- **Bridge them with a copper slab** (Bob). A 3225-class TCXO is ~0.8–1.0 mm tall and the
  TMP117's WSON-6 2×2 mm is ~0.8 mm [A], so a pair within ~0.2 mm is realistic. A small copper slab rests across
  both tops and joins them thermally.
  - **Amended 2026-10-16 (Bob): the heights need not match exactly.** The gap pad below takes up the difference, so
    matched heights are a convenience, not a requirement. Choose a pad thick enough that the mismatch sits inside
    its compression range. The thinner side gets slightly lower thermal resistance, but both parts still sit on the
    same slab, so that is a small difference in lag, which the heater-step test measures.
  - **Use a soft thermal gap pad, not paste alone, between the slab and the parts** [D]. A pad absorbs the height
    mismatch, and it **puts no clamping force on the oscillator**. Quartz is stress-sensitive: a slab pressed onto
    the package can shift its frequency, and the force relaxing over time would look like aging. The slab must be
    held by its own mounts, never by pressure on the TCXO.
  - The TCXO's metal lid is normally at ground, so a grounded slab is harmless; check the part's lid connection.
- **The slab's thermal mass is welcome** [D]. It slows the rate of change at the quartz, and the sensor sees
  the same slowed temperature. Mass only hurts if it sits between the sensor and the quartz, which the slab does
  not.
- **Put the DNP heater on the same node** [D]. With the heater under or beside the slab, heater, sensor and
  oscillator form one node. The heater is then a clean actuator for the item-2 constructed-failure test, and for
  steering if it is ever fitted.
- **A shield can can be the slab** [A, a part choice]. A two-piece SMD shield can (frame plus lid), with its frame
  soldered to the island's perimeter and a gap pad between the lid and the parts, gives mounting, mass, the
  still-air cover of section 3 and EMI screening in one cheap part. It is top-side only, so one-sided assembly
  holds.

### 2 · The node and the rest of the board: decide it, don't inherit it

Copper and FR4 couple the node to the board, with two effects that pull opposite ways:

| effect | good | bad |
|---|---|---|
| more thermal mass | slower temperature ramps at the quartz | — |
| conduction from the board | — | **gradients** from the i210 (~1 W), the DC/DC and the Pi's SoC flow through the node, and a gradient between sensor and quartz is the one error `adj` calibration cannot remove |

**So isolate the node, and let the slab supply the mass** [D]. Then mass comes from copper that is part of the
node, not from a board full of moving heat sources.
- **Isolated ground pour (Bob):** the TCXO, TMP117 and heater sit on their own top-layer copper island. It joins
  the main ground through **one narrow neck**, which carries the TCXO's supply, its output and their return together.
  The return current must flow directly under the clock trace, so the neck carries both; never cut the ground under
  the clock.
- **Gaps cut in the FR4 (Bob):** routed slots around the island, leaving only the neck. A slot cuts all layers, so
  it also breaks conduction through the inner planes, which a top-layer gap alone would not. Inner-layer planes must
  be voided under the island or they bypass the slots.
- **Placement:** the TCXO feeds the i210's XTAL_IN, which wants a short trace, while the i210 is a heat source.
  Put the island near the i210 but on the side away from its hottest area and away from the DC/DC and SoC
  (mechanical list in the HAT page). A neck of a centimeter or two is fine for a 25 MHz CMOS or clipped-sine
  output [A].
- **A second TMP117, DNP, on the main board just outside the slots** [D]. It costs one footprint. Fitted, it
  measures the gradient across the isolation, gives the model a second regressor (board temperature, for heat
  arriving through the neck), and shows whether the slots work.

### 3 · Air: a still-air cover over the node

- **Cover the island** [M, by the 2026-10-15 foam test]. Foam over MadHat's NIC cut its minute-band crystal wander
  from 15.6 to 4.0 ppb at an unchanged fan-edge rate (table above). The cover is either the shield can of section 1,
  or a small cap over the slab.
- **Airflow and conduction are separate paths.** The cover deals with air; the slots deal with the board. The
  foam test did both at once, so it cannot say which mattered. The HAT does both, so it does not need to know.
- The fixed fan duty (above) stays: a cover reduces the coupling, and a constant fan removes the forcing.

### 4 · How it is verified (first assembled HAT, no separate bench test)

- **Lag between sensor and quartz:** drive the DNP heater with a step and compare the sensor's response with the
  frequency's (`adj`, locked). Equal time constants mean one node. A frequency lagging the sensor means the bond is
  weak, and the model needs a lag term.
- **Gradient through the neck:** with the second TMP117 fitted, apply a load step on the Pi (the lead's 10-15 load
  steps are the template). Compare the island sensor with the board sensor, and fit `adj` on each.
- **The model itself:** fit frequency against island temperature while locked (a curve, not a line: a TCXO's
  compensation residual is not monotonic), then predict through an observe-only window. Score the prediction
  against EXTINT.

## Open

- Vent position, and therefore all parts placement, waits on the Pi mechanical drawing.
- The cooler's true height, and which edge it exhausts toward — that decides the coolest
  corner and hence where the oscillator goes.
- **Venting versus ingress.** Vents must face downward or run as a labyrinth, need insect
  mesh, and admit humid air that condenses on a cold clear night onto a GNSS front end and
  an oscillator. Since wall area alone already delivers +10 K, a membrane vent for pressure
  equalisation plus an internal stirring fan may be the better trade than bulk airflow.
- UV and temperature rating of any candidate ABS enclosure, which vendors often omit.
