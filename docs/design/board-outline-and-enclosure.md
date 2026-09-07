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

## Open

- Vent position, and therefore all parts placement, waits on the Pi mechanical drawing.
- The cooler's true height, and which edge it exhausts toward — that decides the coolest
  corner and hence where the oscillator goes.
- **Venting versus ingress.** Vents must face downward or run as a labyrinth, need insect
  mesh, and admit humid air that condenses on a cold clear night onto a GNSS front end and
  an oscillator. Since wall area alone already delivers +10 K, a membrane vent for pressure
  equalisation plus an internal stirring fan may be the better trade than bulk airflow.
- UV and temperature rating of any candidate ABS enclosure, which vendors often omit.
