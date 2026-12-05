# Watermark V1: a passive injector on perfboard, for the London node

*Hardy, 2026-12-03, at Bob's request. **A plan, not a schematic.** Values are starting points with their arithmetic shown,
to be set by measurement on the bench before the trip. Tags: **[M]** measured here (page cited), **[D]** derived, **[A]**
assumed. Rev A's injector checklist (`rev-a-requirements-injector.md`) is the source of most rules below; this board is
its passive, hand-built subset.*

## REVISION 3 (2026-12-04): DECIDED: taps and SMA tees, one fixed RC per line chosen by band, no value jumpers

**Bob, 2026-12-04:** the one-line results are good; London goes with the **tap design** (not splitters or combiners) and
**SMA tees form the injection point**. Each line gets the **RC values for the band it observes**, which fits the variety of
antennas and signals; the values are chosen so that **no jumpers are needed to select R or C**. This section governs where
it differs from revisions 1 and 2 below.

### Lines for London, from Survey's frequency plan (NOTES/london-202612/frequency-plan.md, 12-02)

| line | receiver and mode | antenna (Survey §7) | band and bandwidth | comb tap | PPS tap |
|---|---|---|---|---|---|
| **MF** | RTL-SDR Blog V3, direct sampling (`direct=2`), 2.048 MS/s, **a pad ahead of it** (it saturates below ~2 MHz on a bare whip) | **UNKNOWN, Bob's call**; NOT the rod (that is on the RSPduo's Hi-Z); Survey recommends a small loop or a few metres of wire; 9 kHz raster | 693, 909, 1053, 1089, 1458 kHz (Droitwich, BBC 5 Live, talkSPORT, Lyca) | **3.3 kΩ + 1.0 nF** | **560 Ω + 5.6 nF** |
| **VHF** | RTL-SDR (tuner mode), 2.4 MS/s windows | FM half-wave dipole ~1.5 m tip to tip; DAB vertical dipole 64 cm | FM 88–108 (pilot, RDS CT), DAB blocks 11A–12C 217–227 (a 1.537 MHz block taken whole at 2.048 MS/s), VOR 108–118, airband 118–137; one-off TETRA ~392 MHz and LTE looks | **1 kΩ + 15 pF** | **560 Ω + 27 pF** |
| **UHF on the RSPduo** | RSPduo Tuner 2, 50 Ω port, single-tuner mode, 8–10 MS/s for a whole DVB-T multiplex; ONE tuner switched on a schedule between Hi-Z and Tuner 2 | UHF TV horizontal dipole 26–30 cm, broadside to Crystal Palace | **DVB-T/T2 only**, ch 22–35 (474–590 MHz). Not DAB: DAB wants a VERTICAL dipole, UHF TV a horizontal one, and one socket takes one antenna | **1 kΩ + 15 pF** | **560 Ω + 27 pF** |
| **LF** | RSPduo Hi-Z, 250 kS/s | ferrite rod, two coupling turns | MSF 60, DCF77 77.5, eLoran 100, ALS162 162 kHz | **none** (the comb's 96 and 160 kHz lines fall in these bands) | **PPS only, no DC block:** pin → **12 kΩ** → twisted pair → two turns (below; replaces 50 dB of SMA pads) |

*Line map checked by Survey, 2026-12-04, against her plan of record:* LF and VHF right; Tuner 2 is DVB-T only (DAB is
the dongle's); the MF antenna is undecided and is not the rod. **Open, and it bears on the LF band:** does a watermark on
Tuner 2's socket reach the Hi-Z capture? Tuner 1's socket was MEASURED to leak into Hi-Z (I-LF-14); Tuner 2's was not
tested (Survey's T3 mirror test fell with dual-tuner mode). If it leaks, the comb reaches the LF band through the receiver,
not through the PPS-only LF feed. Tuner 2's 15 pF high-pass already puts the comb's LF lines 40 dB down at the tap
(−40 dB at 100 kHz [D]), which bounds the worst of it; Survey offers to run the on/off/on test on MadHat once the feed is
on Tuner 2's socket.

*AMENDED 2026-12-04 (fitted and tested): **the VHF/UHF PPS capacitor is 33 pF, not 27 pF*** (Bob's assortment has 15, 22,
33, 47, 68 pF). With 560 Ω: corner about 8 MHz (was 9.6), group delay at 30 MHz about 1.3–1.4 ns (was 1.5), decay about
20 ns (was 17) [D]. The "27 pF" in the tables and notes of this section is the prediction as written; the board and
`watermark-v1-build-sheet.md` carry 33 pF.

So there are **two value sets plus the LF feed**, not one per band: everything tuned ≥ 30 MHz shares one set. Every
value below is [D] from tonight's arithmetic (R_total = R + 25 Ω node + ~30 Ω pin driver); none is measured yet.

### The values and what they cost [D]

| set | corner (comb / PPS) | comb power left at the receiver | watermark group delay, LATE (comb), at its band | comb-line loss in band | PPS decay constant |
|---|---|---|---|---|---|
| MF: 3.3 kΩ + 1.0 nF; 560 Ω + 5.6 nF | 47 / 46 kHz | −3.6 dB from the high-pass (0–14.4 MHz), plus **−10.0 dB** from 3.3 kΩ instead of 1 kΩ | about 15 ns at 693 kHz, 9 at 909, 3.5 at 1458 kHz | 0.02 dB at 693 kHz | 3.4 µs |
| VHF and UHF: 1 kΩ + 15 pF; 560 Ω + 27 pF | 10.1 / 9.6 MHz | **−26.9 dB** | 1.6 ns at 30 MHz (the coarse-time tune), 0.20 at 88, 0.14 at 108, 0.03 at 222, 0.006 at 500 MHz | 0.46 dB at 30 MHz, 0.06 at 88 MHz | 17 ns |

- **MF is the hard case.** The band sits only 20× above the comb's fundamental, so a corner high enough to remove much
  comb power would put tens of ns of dispersive delay on the watermark (1.5 nF on 1 kΩ: 33 ns at 693 kHz). So the MF line
  takes most of its headroom from a **higher tap resistance** (3.3 kΩ, −10 dB of comb level overall; AM carriers here are
  200–400 kW) and only a gentle high-pass. Its group delay is large but deterministic: record R and C, apply it.
- **VHF/UHF is the easy case:** a 10 MHz corner removes 27 dB of comb power the tuner never needed, at sub-ns cost in
  band. The PPS there is used only at the 30 MHz coarse-time tune (it is not resolvable at VHF/UHF), where its group delay
  is 1.5 ns.
- **Pin current.** DC: only the LF feed draws it (3.3 V through 12 kΩ: about 0.27 mA when high), inside the 8 mA
  rating. The blocked taps draw charging current at each edge only (peak 3.3 V / R_total for a few τ); four PPS taps edging
  together could briefly sum above 8 mA [A: an edge-rate transient into a capacitive load, which CMOS outputs are built
  for, not the sustained overload of 12-03]. If that worries us, raise the VHF lines' PPS R to 1 kΩ.
- **Stray capacitance.** At 15 and 27 pF the parts' own strays matter: a 0603/0805 resistor's ~0.1–0.3 pF and the jumper
  pads add in parallel, and above ~500 MHz the 1 kΩ is bypassed by its own capacitance anyway (the "~1 pF tap at UHF"
  note in revision 1). Use C0G, ±5 % or better.
- **Group delay is LATE, and the correction is applied per line at the tune** (see the high-pass proposal below).

### The LF feed: PPS into the rod's two turns through ONE series resistor on twisted pair, no pads, no DC block (Bob, 2026-12-04)

**Bob:** coax, SMA connectors and SMA pads just get in the way at LF; twisted pair is simpler and plenty good, so replace
the 50 dB of SMA pads with a divider that gives the same drop, allowing for the winding's impedance.

**Why the answer is a single series resistor, not a divider [D].** Two turns on a 20 mm rod are almost a short circuit.
L ≈ μ0·μ_eff·N²·A / ℓ with N = 2, A = π(10 mm)² = 3.1 cm², and a rod's effective permeability from about 10 (5 cm, ℓ/D =
2.5) to about 80 (20 cm, ℓ/D = 10) [A, typical of high-μ rods]: **about 0.3 to 1 µH**, so **0.2–0.6 Ω at 100 kHz and 2–6 Ω
at 1 MHz**, plus a fraction of an ohm and about 0.5 µH/m for the twisted pair. Into a load that small a voltage divider's
ratio means nothing: what couples into the rod is the CURRENT in the turns, and the load, not the divider, would set it. So
the right part is a **current-setting series resistor** many orders larger than the winding, which makes the current
independent of the rod, its length, the pair and frequency.

**The target current [D], CORRECTED 2026-12-04 (Bob checked the bench, still wired):** ~~the measured linear point of 12-02
was 1 kΩ in series, then a 50 dB pi pad … 20 µA from a 3.3 V source … R ≈ 160 kΩ~~. There was **no series 1 kΩ**: the
distribution amplifier's **3.3 V output went straight into the 50 dB of SMA pads**. The pi pad (7906 Ω series, 50.3 Ω
shunts) into a ~1 Ω load then delivers **≈ 205–415 µA**, the range set by the amplifier's unknown output impedance:
415 µA from a stiff source, 256 µA through ~30 Ω, 205 µA through 50 Ω (a 50 Ω output into the pad halves the drive). So
**12-02's "50 dB" was 20 to 26 dB more current than this section first assumed**, and the matching series resistor from
the i210's pin (3.3 V, ~30 Ω) is **R ≈ 8–16 kΩ**: take **12 kΩ** (E24, the middle of the range, within ±3 dB of 12-02
either way). 60 dB (also measured linear) is ×3.16: about 39 kΩ.

```
 SDP0 (PPS, 3.3 V) ──[ R_LF 12 kΩ ]──── twisted pair ─────── turn 1 ┐
      on V1, at the pin                                              │  two turns, insulated wire,
 GND ──────────────────────────────── twisted pair return ── turn 2 ┘  wound over the rod's own winding
```

- **One resistor, at the board end, no jumper.** Spares for one 10 dB step each way: **3.9 kΩ (−40 dB equivalent),
  12 kΩ (−50), 39 kΩ (−60)**. A swap is also the I-LF-13 linearity test: 12 k → 39 k must drop the PPS edge by 10 dB in the
  RSPduo's Hi-Z capture (12-02: 11–12 dB per 10 dB step at 50 and 60 dB; limited at 20–30 dB). **3.9 kΩ is UNTESTED**
  (Caleb): 12-02 measured linear at 50 and 60 dB and limited at 20 and 30 dB, and **40 dB was never measured**, so the
  "−40 dB equivalent" sits between a known-linear and a known-limited level. In London **start at 12 kΩ, step to 39 kΩ for
  the linearity test, and use 3.9 kΩ only after a 10 dB step from it has been shown to scale.** Never below 3.9 kΩ.
- **Pin current:** 0.27 mA at 12 kΩ, 0.85 mA at 3.9 kΩ, inside the 8 mA rating. No DC block: the turns pass DC (half of
  each second) and the rod needs the PPS's slow content.
- **MEASURED 2026-12-04 on MadHat's RSPduo Hi-Z, our FoB0 rod, the lab DA's 3.3 V PPS through a series resistor at the DA
  end (Hardy; Bob at the bench; three 8 s captures per state, 250 kS/s, IFGR 40; files in `/exp/hardy/lf-session-20261202/`):**
  - **Run the drive pair in its OWN cable, away from the antenna's output pair.** With the drive pair in the same jacket
    as the rod's Hi-Z pair, more than half the PPS edge reached the receiver by crosstalk, bypassing the turns: a
    10 → 32 kΩ step (−10.1 dB of current) moved the edge only ~2 dB; with the pair open at the turns the edge stayed at
    0.09–0.13 of full scale; open at both ends it vanished; and the crosstalk raised the edge-blanked floor at 90–100 kHz
    by about 5 dB. In separate cables the crosstalk is gone.
  - **Separate cables, the feed is LINEAR:** second edge (1 s fold, both edges paired 5 ms apart) 0.023–0.028 of full
    scale at 32 kΩ, 0.072–0.080 at 10 kΩ: **+9.3 dB for a +10.1 dB current step**; no post-edge dip at either.
  - **Against 12-02's pads, same metric:** 50 dB gave 0.046–0.053, 60 dB 0.012–0.017. So 32 kΩ is about −5.5 dB and
    10 kΩ about +3.7 dB from the 50 dB point, and **≈ 15–18 kΩ reproduces it**; 12 kΩ is about +2 dB, inside the ±3 dB
    claimed above. The current model holds; the earlier 10 kΩ surprise was the crosstalk.
    The comparison is sound on two counts (Caleb): the receiver settings match 12-02's (IFGR 40, RFGR 0, AGC off,
    250 kS/s); and 12-02 cannot have carried a large crosstalk path, since its pads were at the ROD end, so the pair
    carried the full 3.3 V in every state and a crosstalk path would not have scaled with the pad steps, yet 12-02 stepped
    11–12 dB per 10 dB (bounding any such path below its 60 dB reading, 0.012–0.017). The reference matched is the turns'
    coupling.
  - Same captures, lines over their ±200–600 Hz neighbours: NAA 24.0 kHz 11–12 dB, NML 25.2 kHz 6–16 dB (falling through
    the morning), WWVB 0–6 dB around sunrise (15.5 dB at 03:20Z on 12-02).
  - **The step repeated AT NIGHT (Survey, Bob's hands, 2026-12-05, on her running WWVB series; same feed, rod N–S):**
    10 kΩ → 32 kΩ at 03:51Z and back at 04:08Z. PPS edge, median one-second fold, 15–170 kHz, fixed notches at WWVB, the
    Navy lines and k × 8 kHz, per 70 s capture: 10 kΩ 0.0478–0.0572 of full scale (n = 4); 32 kΩ 0.0158–0.0195 (n = 7);
    10 kΩ again 0.0548–0.0562 (n = 3). **Down −8.9 dB, up +10.1 dB for 10.1 expected: linear at night**, within the ~1 dB
    capture-to-capture scatter. WWVB's line did not move across either swap (28.7–30.0 dB). The feed is at 10 kΩ since
    04:08Z.
  - **An estimator trap from that night (Survey):** excising "bins above 8× the local spectral median" before folding
    COMPRESSES a strong pulse train, because a 1 Hz train is a line spectrum and its own lines get excised, more the
    stronger it is (it read 12-02's 30 → 50 dB of pad as −6.6 dB; fixed notches read −20.5). Presence tests survive it;
    amplitudes do not. Use fixed notches for any level.
  - **What that does to "20 and 30 dB limited" [D, re-read of 12-02, not a new measurement]:** with fixed notches the
    30 dB point is 0.458 against 0.043 at 50 dB, the full 20 dB, and the raw peaks agree (0.43 against 0.041–0.053). The
    step that failed on 12-02 was **20 → 30 dB** (3 dB for 10). So 30 dB was at the edge of the linear range, not clearly
    inside the limited one, and the 3.9 kΩ spare (40 dB equivalent) is more likely linear than the caution above
    suggests. It stays "untested": the rule to step from it before trusting it is unchanged.
- **Edges:** the turns short the pair at the far end, so the pair's capacitance sees only microvolts and does not slow the
  edge. The resistor's own ~0.2 pF shunt passes the edge's fastest content above ~5 MHz, a small overshoot, harmless for an
  edge timed to ~300 ns.
- **Why the 12-02 pads worked and this is equivalent:** both are a high source impedance into a near short; the pad
  version made it out of its 7.9 kΩ series arm and threw away the rest of the source current in its input shunt.
- **The London rods differ from ours** (20 mm, 5/10/15/20 cm, one 0.1 mm main winding, MMCX output, "100 kHz"), so the
  coupling, and therefore the level at the receiver, will differ from 12-02 by an unknown factor even at the same current:
  hence the spares. Wind the two turns over the rod's own winding and record which rod (length), where on it, and R_LF.
  The rod's MMCX output needs an **MMCX-to-SMA** lead to the RSPduo's Hi-Z input: add one to the kit.
- No comb on this feed (its 96 and 160 kHz lines fall in the LF bands).

### Jumpers: none for values; keep one bypass jumper per C for the Friday test only

With one fixed RC per line, **no R or C selection jumpers are needed.** For the bench test below, each C keeps its bypass
jumper (C shorted = the pre-proposal, DC-coupled tap), so "C in" and "C shorted" can be compared on the same line; for
London the jumpers are removed or left open, and the label says which.

### Friday's test: the rebuilt VHF line (1 kΩ + 15 pF comb, 560 Ω + 27 pF PPS)

Predicted attenuation of the high-pass, C in against C shorted, at the line [D]:

| MHz | 0.1 | 0.5 | 1 | 2 | 5 | 10 | 30 | 100 | 220 | 500 |
|---|---|---|---|---|---|---|---|---|---|---|
| comb (15 pF), dB | −40.0 | −26.1 | −20.1 | −14.2 | −7.0 | −3.0 | −0.5 | 0.0 | 0.0 | 0.0 |
| PPS (27 pF), dB | −39.6 | −25.7 | −19.7 | −13.8 | −6.7 | −2.8 | −0.4 | 0.0 | 0.0 | 0.0 |

**MEASURED 2026-12-04 (Caleb, `docs/measurements/2026-12-04-v1-one-line-board-vhf-uhf-values-and-comb-corner.md`), beside
the predicted comb row above:** comb tap 1 kΩ + 15 pF on the one-line board, RSPduo, capacitor in against shorted, about
500 lines:

| band, MHz | 0.7–2 | 2–4 | 4–6 | 6–8 | 8–10 | 10–14 | 14–20 | 20–32 |
|---|---|---|---|---|---|---|---|---|
| measured, dB | −17.0 | −11.9 | −5.3 | −3.7 | −2.5 | −1.3 | −0.5 | −0.1 |

**Corner 9 ± 1 MHz** (8.5 fitting all lines, 9.95 below 10 MHz) against 10.1 predicted, so the strays are a few pF at
most, and the first-order prediction holds. At 30.5, 91 and 611 MHz the comb is within about 1 dB of the 100 nF arm. The
PPS tap's corner (33 pF) was not measured; ~~the PPS is found at 30.5 MHz~~ *(corrected 12-05, Caleb: that rested on `pps_sigma` with no off arm, which the comb alone satisfies; the PPS at 30.5 MHz is shown instead by the slot test of 03:26Z on J2, +7.2 dB against +0.8; at 91, 530 and 611 MHz it is not resolved; see the build sheet's record).* The test as planned below was replaced by this
RSPduo ratio (the tinySA plan was not needed).

1. **Comb transfer, tinySA at the line** (tee's receiver side, through 20 dB; the tee's other side on a 50 Ω load; the
   tinySA's input is now free): read the comb's odd lines nearest 0.5, 1, 2, 5, 10, 30 and 100 MHz, **C shorted, C in, C
   shorted again (A-B-A)**, since each jumper move is a change beside the C and tonight's fault was an intermittent contact.
   **Only the jumper moves**: pad, cables, RBW, attenuator and scans per point are fixed and recorded, so the comparison is
   a RATIO on one instrument at one setting, far better than the tinySA's absolute ±1–2 dB. PPS pin held driven throughout.
   **The deliverable is the measured CORNER** (Caleb): 15 pF cannot be checked on a meter and +0.5 pF of stray moves the
   corner from 10.06 to 9.73 MHz, so fit f_c to the C-in/C-shorted ratio over all the tunes. **Pass:** fitted f_c within
   ±20 % of 10.1 MHz, and every point within 2 dB of the first-order curve at the fitted f_c, wherever both readings clear
   the floor by 10 dB (a point under the floor is reported as a bound).
2. **PPS shape, Bob's scope at the line:** a step with C shorted, a ~17 ns-decay spike with C in, same leading edge.
3. **At the receiver, BBG1 in tuner mode** at fixed gain on its FM antenna: comb grid score and converter RMS at an FM
   window, A-B-A. **Pass:** the comb within 0.5 dB; RMS no higher with C in. Then BBG1 at 30 MHz: the PPS **found in both
   arms, and its offset to the comb unchanged within the arm-to-arm scatter.** *Not* "moved by 1.5 ns": BBG1 has no
   timestamps, so its only PPS timing is PPS against comb in the same capture, and both move LATE together at 30 MHz (comb
   1.60 ns, PPS 1.54 ns), a predicted change of −0.06 ns, far under any scatter we have (Caleb). The absolute 1.5 ns would
   need hardware timestamps (the X310) and is not worth a session.
4. The comb's arm (SDP3) and the PPS (SDP0) established after any PHC step (step first, then arm), and LonSky's servo
   running. Caleb registers it as a new arm with these criteria when Bob confirms Friday; this page is the proposal, not
   the registration.

## REVISION 2 (2026-12-03): SMA tees on the board's edge. This governs; the text after it is revision 1, kept

**Bob's design.** The antennas and the receivers already have SMA cables. So each receiver's line gets **one SMA tee**,
and **the tee's branch plugs straight into an SMA connector on the edge of the watermark board**. The board no longer
has ANT and OUT connectors of its own: only the source inputs (PPS, Comb1, optional vernier), one tap connector per
receiver line, and the twisted pair to the rod's coupling turns.

### Per line, behind its board-edge connector

```
 antenna cable ── SMA tee ── receiver cable
                     │  (the tee's branch, plugged into the board edge)
                 [SMA on the board edge]
                     │  ← the line node: the connector's center pin
          ┌──────────┼──────────┐
       [R_pps]    [R_comb1]  [R_comb2]     each R soldered with one end ON the pin (≤ 3 R bodies at the pin)
          │          │          │
      [jumper]   [jumper]   [jumper]       selects which R value is fitted, on the R's far side
          │          │          │
       [C_blk]    [C_blk]    [C_blk]       one fixed C0G per source per line, 100 nF, value written on the board
          │          │          │
       PPS bus   Comb1 bus   Comb2 bus     from the source inputs
```

**One connector and one tee per line carry all the sources.** The sources meet only at the line itself, each through its
own tap resistor of hundreds of ohms or more. That is the original tap topology, with no low-resistance node shared by
two sources [D]. One tee per line instead of one per source per line keeps the stubs and the stack of adapters short.

### The stub: on the board's edge it is a few cm and harmless below 1 GHz

The tee's branch plus a board-edge SMA plus the pad is about **2.5 to 3 cm** of open stub off the antenna line. Its first
quarter-wave notch is at about **1.7 to 2.1 GHz** [D, velocity factor 0.7 to 0.85], well above the 608 MHz top of the UHF
TV band. Below that the stub is a small shunt capacitance: at **3 pF** it costs **0.04 dB at 200 MHz, 0.3 dB at 600 MHz
and 0.7 dB at 900 MHz** [D]. So:
- **keep the tap connector at the very edge, with its pin a few mm from the resistors;**
- **at most three resistor bodies on the pin**, about 0.3 pF each [A], so the jumper selection is on their far side and
  an unselected resistor floats there;
- **measure each line's through loss and return loss once** with the NanoVNA (antenna cable to receiver cable, through
  the tee, board fitted), up to 1 GHz. That number goes in the record.

### The DC block: one per source per line, on the SOURCE side of the tap resistor (Caleb's recommendation, 2026-12-03)

Caleb recommends a block on every path, PPS and comb: a fixed C0G part, the same value everywhere, the value written on
the board and checked once on a meter. Reasons: without it, DC flows from the source through each tap into the antenna's
DC short (a dipole's balun), a steady load on an i210 pin that changes with the PPS's state (the family of the measured
SDP0-state effect on the comb); and the PPS's 1 Hz baseline step would reach DC-coupled front ends (his 09-24
DC-tune clip). On the comb a linear high-pass cannot make even harmonics, and its corner is far below the lines, so δ is
unaffected to first order. **The danger is a block of unknown value**, as the "15 something" that behaved as 15 pF showed.

**Which side of the resistor?** Ideal series elements commute, so the transfer function is the same either way. The
physical differences all favor **R at the pin, C behind it**:
- the line node then carries only the resistor's small body, the least capacitance on the antenna path;
- the resistor limits any surge arriving from the antenna (static, a nearby strike) before it reaches the capacitor and
  the source;
- with one C per line, each line's corner is set by its own C and R and does not change when another line's tap is
  changed. One shared C per source ahead of the fan-out would move every line's corner with any jumper.

**The PPS corner with 100 nF** [D]: 4.5 kHz at 330 Ω, 1.6 kHz at 1 kΩ, 480 Hz at 3.3 kΩ, 160 Hz at 10 kΩ, all under Caleb's
10 kHz limit, so the edge's decay time (35 µs to 1 ms) is always longer than the few µs it is read in. In London the PPS
gives coarse time only (within 7.8 µs). **The edge's shape still changes with the tap value**, so it is one calibrated
constant per configuration (rule 5). The LF turns get the same 100 nF part for uniformity; behind 330 kΩ its corner is
about 5 Hz.

### ⚠ The one-line build lost its signal to an intermittent contact under connector torque: the blocks or a loose tee (MEASURED 2026-12-03, Caleb and Bob; location AMENDED 12-04)

On the one-line board the 100 nF blocks passed the comb and the PPS at 23:50Z. Between 23:52 and 23:55Z, while Bob swapped
the receiver-side pad and torqued the connectors, **both signals fell about 27 dB at the X310** (BasicRX A, comb odd
lines −80.4 → −107.5 dBFS at 5.3 MHz; PPS transient 11× → 1.6× the background), with the X310's per-bin floor up about
15 dB. Bob's scope located the loss **in the blocks**, and **shorting them restored the signal exactly**. ~~So a block, or
its solder joint, beside the board-edge SMA cracked or unseated under the torque applied to that connector~~ [M, Caleb,
`docs/measurements/2026-12-04-london-i210-comb-at-rated-current-dcblock-arm-a.md`].

*Amended 2026-12-04 (Bob, through Caleb):* "I did find a loose connector when moving the SMA tee to an antenna and BBG1."
So an **intermittent contact in the path is confirmed**, but **where it was is not separated**: the scope put the loss at
the blocks and shorting them restored the signal, and the tee was found loose afterwards. A cracked or unseated block is
now **one candidate beside the loose tee**, not a finding. The London advice below stands as a precaution either way
(Caleb amended his page the same way).

*Correction to my own diagnosis that evening (Hardy):* I told Bob the 15 dB floor rise pointed to a break in the line from
the tee to the X310, not on the board, because a board fault would leave the X310 still terminated by the tee's 50 Ω
load. The scope said otherwise; my discriminator was wrong ~~in its conclusion~~ *(amended 12-04: the loose tee is in
the line I named, so that location is back in play; what was wrong is the reasoning, below)*. It assumed the fault would be an OPEN (no signal, a clean
50 Ω floor). **Caleb's reading [D], from the spread of the line's power:** the comb's power was not lost but SCATTERED.
In the bad 10 dB capture (23:59Z) the line n = 167 (5.344 MHz) had its peak 26 dB down (−106.1 against −80.0 dBFS) but
its power summed over ±16 kHz only 5 dB down (−83.3 against −78.2 dB), its peak displaced to −14.7 kHz. A cracked block
making intermittent, noisy contact while the pins drive through it modulates the signal with the contact noise, which
spreads the comb's and the PPS's energy across the band: the line weakens, the floor rises, the total stays roughly where
it was. So the floor rise is **a candidate consistent with an intermittent contact** ~~in a block~~ *(12-04: in a block or at
the loose tee: scattering fits either)*, and needs no clean break anywhere. Capture: `~/bbg-archive/calibration-paper-sources/dcblock-ab-20261203/captures-setup-20261203/p10b/`
(not committed).

**For London's build:**
- **Keep the blocks (and the tap Rs) off the connector's pad.** Put them a short trace away from the edge SMA, not
  hard against its centre pin, so flex at the connector does not reach their joints. Stub budget: a few mm of trace adds
  well under 1 pF.
- **Relieve the strain:** a board-edge SMA with solid ground lugs soldered both sides, or a bulkhead SMA on the
  enclosure with a short jumper to the board, so torque goes into metal and not into the board's joints.
- **An intermittent block is worse than an open one:** it does not look dead, it looks like noise (a weaker line and
  a higher floor), so a level check must read the line's peak AND its floor, not just whether anything arrives.
- **Treat a torqued joint as a test of every part within a few millimetres of it:** after any connector is tightened or
  swapped, re-read the line's level before trusting the next measurement.
- **Prefer parts that tolerate flex:** a C0G in 0805 or larger, or a leaded part with formed leads, over a small
  ceramic chip directly under a connector.

### PROPOSAL (not decided): make each tap a HIGH-PASS, per line, to give the converter its headroom back (2026-12-04)

**Why.** MEASURED by Caleb on LonSky's V1 line into BBG1 (direct sampling, `direct=2`, 5.3 MHz, behind 16 dB): with the
tee's antenna port open, the converter's RMS and the comb's lines move together exactly (+3.9 dB each against a 50 Ω load
on that port; steady peak 0.24). So **the watermark sets a direct-sampling receiver's converter level**, and padding the
whole line to make room costs signal at every band. Bob's question: take the useless power out of the watermark instead.
A 50 % square puts **81 % of its power in the fundamental** (8/π²), and nearly all the rest in low harmonics, so a
high-pass on the tap removes most of it while leaving the timed bands untouched. The PPS's power is almost all below a
few kHz (a 1 Hz, 50 % square); a high-pass leaves its edge.

**How.** The tap is already pin → C → R → line, so the block capacitor IS the high-pass: corner f_c = 1/(2π·R_total·C),
R_total ≈ R + 25 Ω (the line node) + ~30 Ω (the pin's driver, [D] from 12-03). [D] for the 1 kΩ comb tap, R_total ≈
1055 Ω, power summed over the odd harmonics with the first-order response:

| C | f_c | comb power left | group delay: the watermark arrives LATE by, at 1 / 2.5 / 5 / 10 / 30 MHz | phase delay (opposite sign: EARLY), same tunes | comb-line attenuation at 1 / 2.5 MHz |
|---|---|---|---|---|---|
| 100 nF (today) | 1.5 kHz | 0 dB | 0.24 / 0.04 / 0.01 / 0 / 0 ns | same | 0 / 0 dB |
| 1.5 nF | 101 kHz | **−6.9 dB** | 15.9 / 2.6 / 0.64 / 0.16 / 0.02 ns | 16.0 / 2.6 / 0.64 / 0.16 / 0.02 ns | 0.04 / 0.01 dB |
| 1 nF | 151 kHz | −8.7 dB | 23.5 / 3.8 / 0.96 / 0.24 / 0.03 ns | 23.8 / 3.8 / 0.96 / 0.24 / 0.03 ns | 0.10 / 0.02 dB |
| 470 pF | 321 kHz | −12.0 dB | 46 / 8.0 / 2.0 / 0.51 / 0.06 ns | 49 / 8.1 / 2.0 / 0.51 / 0.06 ns | 0.43 / 0.07 dB |
| 220 pF | 686 kHz | −15.3 dB | 74 / 16.2 / 4.3 / 1.1 / 0.12 ns | 96 / 17.0 / 4.3 / 1.1 / 0.12 ns | 1.67 / 0.32 dB |
| 100 pF (the lead's example) | 1.5 MHz | −18.7 dB | 73 / 28 / 8.8 / 2.35 / 0.27 ns | 157 / 35 / 9.3 / 2.4 / 0.27 ns | 5.2 / 1.4 dB |

**Group delay, not phase delay, is the correction, and its sign is LATE** (the lead's and Caleb's reviews, 12-04). For a
first-order high-pass the phase LEADS, so the phase delay is negative (−atan(f_c/f)/(2πf): EARLY), while the group delay,
−dφ/dω = **+f_c / (2π(f² + f_c²))**, is POSITIVE: the watermark's fine time arrives **LATE**. Well above f_c the two have
the same size and OPPOSITE sign. Caleb's `comb_epoch` maximizes \|Σ w_n exp(2πi f_n τ)\|, so a common phase is free and
it fits the slope: the group delay. The watermark's fine time comes from the SLOPE of the comb lines' phase against frequency, so
it sees the **group** delay; that is the one to compute and apply. Phase delay matters only to a measurement that uses a
single line's absolute phase (a carrier-cycle comparison), and the two agree only where f ≫ f_c (the 1.5 nF row agrees to
0.1 ns at 1 MHz; the 100 pF row differs by 2× at 1 MHz). *Corrected twice (2026-12-04): the first version gave phase delay under a "time offset" heading (the lead); the
merged second version (ff7b680) gave group-delay VALUES but labeled them "(early)", the phase delay's sign (Caleb). A
correction applied with the wrong sign doubles the error instead of removing it. CLAUDE.md's "inject a GROUP delay, not
a phase delay" row exists because the wrong one has already cost a 2×.* The column "line loss" was also relabeled: it is
the comb line's own attenuation through the high-pass; the antenna path does not pass through the tap.

**The constraints, named:**
1. **The corner sits below the lowest band timed ON THAT LINE, and the choice is per line.** V1 has one tap per receiver
   line, so the MF/HF line and the VHF/UHF line can carry different capacitors. London's MF dongle wants f_c ≲ 100–150 kHz
   (1–1.5 nF: −7 to −9 dB of comb power, the fundamental and third harmonic gone); a VHF/UHF-only line can take 100 pF or
   less at no timing cost (0.27 ns at 30 MHz, nothing at UHF).
2. **The offset is deterministic, and it must be applied, not ignored: the GROUP delay at the tune, as a LATE watermark** (subtract it from the watermark's arrival time, i.e. the signal's time measured against the watermark comes out early by that much until corrected). It is a delay of
   the watermark that the signal does not share, so it enters the result directly; it is also **dispersive** (it varies
   across a band: 100 pF gives 13.1 ns of group delay at 4 MHz and 6.3 ns at 6 MHz), so a fit for a single delay across a
   wide band is biased. Compute it from R and C and record both values beside every result. Uncertainty [D]: C0G ±5 %,
   R ±1 %, the driver's resistance unmeasured at rated current, so about ±6 % of the delay: ±0.5 ns at 5 MHz with 100 pF,
   ±0.04 ns with 1.5 nF.
3. **The PPS becomes a spike, not a step, and it still times.** Through 560 Ω (R_total ≈ 615 Ω) the decay constant is
   615 ns at 1 nF, 135 ns at 220 pF, 62 ns at 100 pF. Coarse time needs the edge only to half a cell (7.8 µs), so any of
   these serves. The edge detector (`wmcap_time.pulse_edge`) takes the notched envelope's PEAK, which suits an impulse
   (Caleb): the PPS template is the envelope peak. **The PPS's own group delay through its high-pass, at the receiver's
   tune, belongs beside the comb's** (e.g. about 0.6 ns at 5 MHz for 2.7 nF through 615 Ω), since coarse and fine time
   must keep a fixed, known relationship. It also removes the PPS's 1 Hz flat tops, the content behind the DC-tune clip.
4. **The LF rod keeps its own path.** Its coupling turns need the comb's fundamental and the PPS's slow content; this
   proposal is for the receiver lines only.
5. **Caleb's DC-block A-B registration was written for 100 nF.** A different capacitor is a separate arm or a revision,
   never a silent swap.
6. **Not the antenna side.** The bursty peaks with the antenna connected (to 0.41, about 2 dB more floor) are an antenna-side
   load; Bob's suspect is a 5 kW FM station on 90.1 MHz, whose alias at 28.8 MS/s lands at 3.7 MHz (90.1 − 3 × 28.8). A tap
   high-pass does nothing for that; it needs its own look.

Precedent: the 15 pF part on the tinySA path removed the comb's low-frequency power and helped the analyzer (the lead).
Status: [D] throughout; the next step is one line built with 1.5 nF (comb) and about 2.7 nF (PPS, the same corner through
615 Ω), read against 100 nF on BBG1 for converter RMS, line level at 5 MHz, and the PPS edge.

### Surge and static protection: where it lives now (the lead's follow-up)

Revision 1 had a low-capacitance TVS footprint at each ANT connector (I-LEG-10). With tees there is no ANT connector on
the board, and on a roof **the antenna cable is the surge path into the receiver as much as into the board**. So:
- **Into the board's sources, the tap resistor is the protection.** A surge on the line reaches the board through at
  least 330 Ω, then the 100 nF, before any source pin [D].
- **Into the receivers, the board adds nothing.** Their own input protection is what they have; for V1 that is
  **deliberately none of ours, with the rooftop risk stated**: a strike near the antennas would reach the receivers by
  the coax whatever this board does.
  **DECIDED (Bob, 2026-12-03): no protection of our own for V1. Everything on the roof is sacrificial in a strike; the
  indoor equipment is not.** The roof-to-indoor path is the PoE Ethernet cable, and Bob fits an **RJ-45 lightning
  arrestor, grounded at the roof**, on it. [D, a suggestion, not decided:] bond the arrestor's ground, the enclosure and
  the coax shields to one point there, so that a strike's ground rise does not drive current through the node between
  them.
- **An optional TVS footprint at each tap connector's pin** (DNP), for a part of **≤ 0.5 pF** [A, low-capacitance ESD
  diodes of that class exist]. It adds to the stub: 3.5 pF instead of 3 pF costs about 0.05 dB more at 600 MHz [D], so it
  goes in the stub budget and the NanoVNA measurement of test 1 is made with it fitted if it is fitted. A diode
  that conducts on strong in-band peaks makes intermodulation (I-LEG-10), so it is chosen for its off-state capacitance
  and leakage, not only its clamp voltage.
- **The cheaper rooftop measures,** outside this board: DC-grounded antennas (a dipole's balun already is one), the coax
  shields bonded to the enclosure where they enter, and a bought coaxial arrestor at the entry if Bob wants one.

### The source side is unchanged

The source drives its taps directly, as in revision 1. The current limit for an i210 pin (rule 1) stands. With the
block in place there is no DC current, and the peak current is ±1.6 mA per 1 kΩ tap. 1 kΩ is about today's comb level
(table below).

### Tests to run before the trip (Bob: "well before we go")

In this order, one line built first:
1. **Antenna path:** NanoVNA through-loss and return loss of one line, tee on the board, to 1 GHz. Pass: under 0.5 dB to
   600 MHz.
2. **Level and linearity at each receiver** for the 1 kΩ and 3.3 kΩ taps, comb and PPS: a 10 dB step must move the line
   or edge by 10 dB within tolerance; UHF read first (the Airspy Mini did not see the comb at 587 MHz on 12-03).
3. **Caleb's DC-block A-B-A** (registered by him): the i210 comb and PPS through one tee, with and without the 100 nF,
   on δ at HF and the PPS edge on the X310.
4. **Radiation:** source inputs unplugged at the board, the comb looked for at each receiver; the board is unshielded,
   so this is the check that tells whether a cover is needed.
   **A reference level at UHF:** on the test leg the X310 saw the interim injector's comb at 611 MHz (an empty channel)
   with a margin of +12.7 dB at 26.5 dB gain (`2026-12-03-comb-at-uhf-on-the-test-leg-mini-and-x310.md`). Read V1's UHF
   level (test 2) and its radiated level (this test) at the same tune on the same receiver and compare with that.
5. **The rod's turns** through the board's LF feed, PPS and comb, with the linearity step (I-LF-13).

## Revision 1 (2026-12-03, superseded by revision 2 above where they differ)

### What it does

Takes two or three 3.3 V square waves (PPS, Comb1 at 32 kHz, an optional vernier comb), attenuates them, and adds them to
the signal from two or three antennas, driving two or three 50 Ω outputs to receivers and one twisted pair to the LF
rod's coupling turns. SMA female everywhere except the twisted pair. Jumpers on two-row 0.1" headers set the levels in
London.

## The one topology decision: inject by TAPS, not by combiners

**Each antenna has a straight 50 Ω through path from its SMA input to its SMA output. The watermark is added to that path
through a high-value resistor (a "tap") at one point.** No resistive combiner sits in the antenna path. Reasons, each from
something measured or decided here:

- **The antenna path is barely touched.** A 1 kΩ tap across a line that sees 25 Ω (antenna and receiver in parallel)
  costs about 0.2 dB [D]. A resistive two-way costs 6 dB in each direction (I-ISO-2).
- **The tap sets a low injected level with negligible loss on the antenna path.** ⚠ It does **not** reduce what is
  radiated per unit delivered: at a shunt tap the line node feeds the antenna and the receiver in parallel, so **what
  goes out of the antenna equals what reaches the receiver**, as with a combiner. Only a directional coupler or an
  isolating stage would change that (the lead's review; an earlier draft of this line claimed 32 dB of protection).
- **Each source drives its own taps and nothing else: PPS, Comb1 and Comb2 alike.** Our comb's edge asymmetry was
  slaved to the PPS pin's state because both drove one resistive network [M, `2026-09-24-comb-asymmetry-is-slaved-to-sdp0.md`].
  Separate taps to each line mean no node shared by two sources before the line (I-ISO-3). It also meets Bob's
  requirement that **driving only one comb does no harm**: an undriven comb's taps are a few kΩ onto a line that sees
  25 Ω, which changes the other comb's level by a fraction of a dB [D].
- **The level is set by the tap resistor, and hardly at all by the source.** The tap is 20 to 1,000 times the source's
  impedance, so a 3.3 V pin, a ClockMatrix output or a generator give nearly the same level through the same tap.

## Block plan

```
 SMA  PPS   ─┬─[TERM jumper: 51 Ω to ground, ON only if the source drives 50 Ω]
             └─[C_pps]──┬─[tap header]── line A
                        ├─[tap header]── line B
                        ├─[tap header]── line C
                        └─[LF header: 33k / 100k / 330k / 1M]──┐
 SMA  COMB1 ─┬─[TERM]
             └─[C_comb]─┬─[tap header]── line A               │
                        ├─[tap header]── line B               │
                        ├─[tap header]── line C               │
                        └─[LF header]──────────────────────────┤
 SMA  COMB2 ─┬─[TERM]                                          │
             └─[C_comb]─┬─[tap header]── line A               │
                        ├─[tap header]── line B               │
                        ├─[tap header]── line C               │
                        └─[LF header]──────────────────────────┴── LF select ── twisted pair ── 2 turns on the rod
 SMA ANT A ─────────────── line A ──────────────── SMA OUT A
 SMA ANT B ─────────────── line B ──────────────── SMA OUT B
 SMA ANT C ─────────────── line C ──────────────── SMA OUT C
 each line: a DC bleed to ground behind a jumper, and a footprint for a low-capacitance TVS at the ANT SMA (I-LEG-10)
 no node is shared by two sources before a line; the LF select chooses which sources' LF taps reach the pair
```

**Splitting an antenna between two receivers is a separate, fixed module on the same board** (its own SMA in and two SMA
outs, a three-resistor 50 Ω splitter), cabled in or out by hand. **Routing is done with SMA cables, not jumpers** (see
*Limits*).

## Starting values [D]

**Comb taps (per line, one jumper selects one resistor; more than one jumper puts them in parallel):**

| tap | 32 kHz fundamental at the receiver | per line at 30 MHz (n = 939) | peak current from the source per tap (after the DC block, ±1.65 V) |
|---|---|---|---|
| 330 Ω | −6.6 dBm | about −66 dBm | ±4.9 mA |
| **1 kΩ** | **−15.8 dBm** | **about −75 dBm** | ±1.6 mA |
| 3.3 kΩ | −26.0 dBm | about −86 dBm | ±0.5 mA |
| 10 kΩ | −35.6 dBm | about −95 dBm | ±0.16 mA |

From a 3.3 V square (fundamental 2.10 V peak) into a line seeing 25 Ω; harmonic n is 20·log10(n) under the
fundamental for an ideal square. **1 kΩ is about the level the FoB0 interim injector delivers today** (my estimate of
12-02, ±6 dB), so it is the default.

**PPS taps:** the same arithmetic; offer 470 Ω, 1.5 kΩ, 4.7 kΩ and 15 kΩ. The level a dongle needs and the level that
makes a receiver limit are both receiver-specific, so this is set by a step on the bench (below).

**The LF turns:** a current source, I = 3.3 V / R into a winding of a few ohms. The two-turn coupling on MadHat was linear
at 50 dB of pad and limited at 30 dB [M, `2026-12-02-pps-into-a-rod-by-two-turns.md`], which corresponds to a series
resistance near **165 kΩ** for linear and **17 kΩ** for limiting [D, checked by the lead; ±several dB, and **the 3.3 V
of that source is [A]**: it was the distribution amplifier's PPS, whose amplitude and output impedance were not
recorded]. **Only the PPS was measured through the turns; the comb into the turns is untried.** So offer
**33 k, 100 k, 330 k and 1 M** (100, 33, 10 and 3.3 µA), and expect 330 k to be the working value. A jumper selects PPS
only, comb only, or both into the turns.

**The two combs are NOT summed.** An earlier draft joined them through 100 Ω each at one node; the lead's review
caught that this is the shared-node mechanism ruled out above, and that driving both would drop each by about 6 dB
against driving one. Each comb has its own taps. An unused comb input gets its TERM jumper on, or nothing (its taps
then load the lines by a fraction of a dB). **Header count:** three sources × three lines + three LF headers = twelve
tap headers.

**DC blocks:** C_comb 100 nF (film or C0G) gives a 1.6 kHz corner through a 1 kΩ tap, which passes a 6.25 kHz vernier
comb; C_pps 4.7 nF C0G as in rev A (about 100 kHz corner through ~330 Ω), so only the PPS edges reach the line [D].

## Rules carried from what we measured

1. **Don't overload a NIC pin.** An i210 pin is specified for about 6 mA [A, its data sheet's VOH condition], and its load
   is part of the comb's shape (rule 3 above). **The total peak current a source supplies through all its taps must stay
   under about 6 mA.** After the DC block the taps swing about ±1.65 V, so three 1 kΩ taps draw about ±5 mA: borderline,
   not over (the lead's correction; this said 10 mA). With an i210 as the source, prefer 1.5 kΩ or higher with three
   lines, and never the TERM jumper. A ClockMatrix output drove 50 Ω directly [M, about +9.6 dBm into 50 Ω derived,
   `2026-12-02-clockmatrix-output-as-a-32khz-comb-first-look.md`], so it can take the TERM jumper and any tap.
2. **Prove linearity by a step, never by a clip gate.** At each receiver, move a tap one column (about 10 dB) and require
   the line or the edge to move by that much (I-LF-13). The RSPduo limited below ADC full scale with clip_frac 0.
3. **Terminate every unused port.** An unselected input on the RSPduo passed our comb into its Hi-Z capture [M]. Unused
   OUT and ANT connectors get a 50 Ω load.
4. **Shield the board.** Open-microstrip dividers radiated the comb into receivers with the feed unplugged [M,
   I-SH-2]. Build in a die-cast box with the SMAs as bulkheads, ground the box at one point, and keep the twisted pair's
   entry away from the antenna inputs.
5. **A jumper change is a re-make.** Re-making one SMA joint moved a comb delay reading by up to 6.5 ns, and a loose
   reference connector cost whole-cycle steps of 100 to 900 ns [M]. **And the PPS tap jumper changes the PPS edge
   itself:** the DC block's corner moves with the tap (4.7 nF: about 68 kHz at 470 Ω, about 2 kHz at 15 kΩ [D]), so the
   edge's shape, and the comb-to-PPS offset read from it, change with that jumper. After any jumper or cable change,
   re-measure the comb-to-PPS offset before trusting a timing.
6. **Record every jumper position with every capture.** A tap value is a claim until stepped (RULE 2).

## Limits of a perfboard and jumpers

- **Above about 100 MHz the tap resistor stops setting the level.** One pickoff of 1 pF of stray capacitance (a header
  pin and a jumper are about that) is 318 Ω at 500 MHz and 1.6 kΩ at 100 MHz [D]. So a 10 kΩ tap is a ~1 pF capacitor
  at UHF, and the UHF comb level is set by layout, not by the jumper. Rev A handles this with a UHF-only branch through a
  set capacitor (I-WM-4). For V1, **measuring the UHF level of each tap setting is the first bench step, not a nicety**: on
  FoB0's test leg on 12-03 an Airspy Mini saw the comb at 30.5 MHz but not at 587 MHz, cause not separated
  (`2026-12-03-airspy-mini-load-baseline-and-test-leg-first-look.md`). If UHF needs more or less, add a fixed SMA pad on
  that OUT, or a set capacitor beside the tap as rev A does.
- **Jumpers in a 50 Ω antenna path would be stubs at UHF.** That is why routing is by cable and the antenna lines run
  straight, connector to connector, on short wires over a ground plane (copper-clad perfboard, or copper tape under the
  board).
- **A source cable is not terminated at the board** unless TERM is on, so a long cable rings at UHF. Keep source cables
  short (under 30 cm) and of fixed length; the ringing is then repeatable and calibrated out with the rest.

## Open questions for Bob

1. **The twisted pair** is assumed to drive the coupling turns, while the rod's own winding goes straight to the RSPduo's
   Hi-Z terminals and does not pass through this board. Correct?
2. **The sources in London:** an i210 card's pins (current-limited; rule 1), a ClockMatrix board (50 Ω-capable), or both?
   If the i210, a single 3.3 V buffer chip per input makes rule 1 go away at the cost of a power wire. Passive is fine if
   the taps stay at 1.5 kΩ or more.
3. **The vernier comb's frequency,** which sets C_comb: 100 nF covers anything from about 5 kHz up.
4. **Box size and connector count:** 3 sources + 3 ANT + 3 OUT + the splitter module's 3 is 12 SMAs, plus a gland for
   the twisted pair, and twelve tap headers inside.
