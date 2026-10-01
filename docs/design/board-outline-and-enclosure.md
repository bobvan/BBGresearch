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

2. **An adjacent resistive PWM heater, thermally coupled to the same oscillator** (Bob's idea). Not an oven —
   a small heater the daemon can use to *steer the crystal's frequency* by a few ppm when ambient parks the
   PHC's correction on or near a null it should avoid, or holds it off a null it wants:
   - the **comb null** at `adj = +64.0 ppm` (`combnull`; `N/(1+adj)` integer), where the PEROUT's edge
     placement is degenerate and the duty-error signature is discontinuous — a hazard to stay away from;
   - the **receiver-side beat null** at `adj ≈ −ε_XO + ε_d` (Caleb, 2026-09-30: 27.2 ppm outdoors, predicted
     ~28.4 indoors as the XO moved), where the ~800 Hz −10 dBc sideband on every comb line *vanishes* — a
     place one might want to sit.
   With the crystal's tempco known from (1), the heater's duty cycle becomes a slow, bounded frequency
   actuator that keeps `adj` in a chosen window without touching the servo's phase loop. Needs only a GPIO
   PWM, a resistor and a thermal path; the enclosure analysis above already says the box is isothermal
   enough that a few tens of mW at the crystal will not be seen elsewhere. Log heater duty beside
   temperature and `adj` so the three can be separated afterwards.

Both belong on the digital board next to the PHC oscillator footprint (`bbg-two-board-split`), on the top
side with the oscillator per the placement rule above, and both are DNP-able.

## Open

- Vent position, and therefore all parts placement, waits on the Pi mechanical drawing.
- The cooler's true height, and which edge it exhausts toward — that decides the coolest
  corner and hence where the oscillator goes.
- **Venting versus ingress.** Vents must face downward or run as a labyrinth, need insect
  mesh, and admit humid air that condenses on a cold clear night onto a GNSS front end and
  an oscillator. Since wall area alone already delivers +10 K, a membrane vent for pressure
  equalisation plus an internal stirring fan may be the better trade than bulk airflow.
- UV and temperature rating of any candidate ABS enclosure, which vendors often omit.
