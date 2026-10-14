# Bench watermark buffer and injection tee for MadHat (Bob, 2026-10-14)

**Hardy, 2026-10-14.** Bob asked whether the injector board's isolation could be prototyped at FoB0 from off-the-shelf
parts. This is that recipe, with its level budget. It replaces MadHat's ad hoc watermark chain (pads straight off the
SDP pins into resistive combiners) with what the injector board does: a buffered, source-terminated driver feeding a
high-value resistive tap.

> **Status: HOLD before building, pending Survey's FoB1 duty fit (Caleb, 2026-10-14).** Survey also sees 1 Hz
> steps on FoB1's NESDR1, which has no PPS cabled to its leg (the PPS reaches it only through the splitter). She is
> checking the step's time shape. A 50 % square that follows SDP0 is what this recipe fixes. A feature at the top of
> the second (the GNSS PPS, EXTINT, host activity) is something a buffer would not touch.

Marks: **[DS]** datasheet, **[D]** derived, **[A]** assumed, **[M]** measured.

## Why, in one paragraph

On MadHat, every UHF channel's PN511 code timing carries a **1 Hz step of 0.3–0.7 ns that follows SDP0's state** [M].
- Caleb's model: SDP0's driver state changes the resistive combiner's antenna-port match. That modulates the echo
  between the bench and the roof antenna on the ~14 m, 75 Ω feedline (~113 ns round trip).
- Separately, the watermark level stepped twice from bumps (10-12 and 10-13).
- The board requirements this produced are in `hat-and-injector-architecture.md`, *The antenna port must not see the
  watermark drivers*. This page tests requirements 1–4 on the bench before the board exists.

## What changes in MadHat's chain

```
 today [A: the 09-26 topology; Bob to confirm]:
   SDP0 ─ 3 dB pad ─┐
                    ├─ resistive combiner ─┐
   SDP1 ─ 13 dB pad ┘                      ├─ resistive combiner ─ Wilkinson #1 ─ NANO1 / BBG2
   roof TV ant ── 14 m 75 Ω ───────────────┘

 bench recipe:
   SDP0 ┐  ≤ 5 cm   ┌ U1A ─ 47 Ω ─ SMA ═══ RG-316 (captive) ═══╗
   SDP1 ┘ (header)  └ U1B ─ 47 Ω ─ SMA ═══ RG-316 (captive) ═══╬═╗
                                                               ║ ║        injection tee box
   roof TV ant ── 14 m 75 Ω ── 75→50 min-loss pad ── SMA ──┬───╫─╫──┬── SMA ── Wilkinson #1 ── NANO1 / BBG2
                                                           │  4.7 nF│
                                                           │  R_PPS │      (both R's land ON the through line)
                                                           └ 10 nF ─┘
                                                              1 kΩ
```

Removed: the two SDP pads, both resistive combiners. Kept: Wilkinson #1, NANO1, BBG2, and the existing SDP0 → EXTINT
wire.

## Parts

| ref | part | notes |
|---|---|---|
| U1 | **SN74LVC2G17** (dual non-inverting Schmitt buffer), SOT-23-6 on a SOT-23-6-to-DIP breakout | VCC 3.3 V. 24 mA outputs, ~1 ns edges [DS, typical; verify on the scope]. Schmitt input, as on the HAT. Same 3.3 V swing as the SDP pins, so the UHF harmonic content should be no lower than today's, unless the i210's own edge is faster [A]. |
| — | 100 nF + 10 µF at U1 VCC | 3.3 V from the Pi header (pin 1 or 17); ground to the I210-T1 header GND (pins 1/3) |
| R_s ×2 | 47 Ω, 0805 or 1/8 W | source termination, ≈ 50 Ω with U1's R_on |
| J ×2 | SMA edge-launch on the buffer board | |
| W ×2 | RG-316 SMA–SMA, as short as the dressing allows | **captive:** tie both ends down; no flying leads (requirement 2) |
| tee box | Hammond 1590A die-cast (or a soldered copper-clad box), 4 × SMA bulkhead | ANT in, OUT, PPS in, COMB in |
| through line | ≤ 2 cm of stiff wire or 50 Ω microstrip, ANT pin to OUT pin | |
| R_PPS | **chosen from the table below** after measuring U1's ΔZ; 0805/0603 SMD | soldered **directly at the through line**, leads ≤ 2 mm. Coax between the R and the line would be an open stub on the antenna path. |
| C_PPS | **4.7 nF C0G** in series, coax side of R_PPS | high-pass at ~130–180 kHz with R_PPS 150–220 Ω plus ~79 Ω of source and line (Caleb's arithmetic); fine for every PPS consumer on MadHat, whose lowest tune is BBG2 at 30 MHz. No PPS DC or LF content reaches a receiver input (requirement 4) |
| R_COMB, C_COMB | **1 kΩ**, **10 nF C0G** | ~15 kHz high-pass. 1 kΩ, because the comb is already hotter than it needs to be (see the budget) |
| P | **75 → 50 Ω minimum-loss pad**, e.g. Mini-Circuits UNMP-5075+ (BNC) [A: confirm the part and its band] plus F/BNC/SMA adapters | 5.7 dB. ⚠ Confirm it covers 470–700 MHz with flat group delay (Caleb): ripple across a 6 MHz channel would bias PN511 by itself. Matches the 75 Ω feedline to the 50 Ω chain, which removes the static echo bias (±3 ns per channel, Caleb) and attenuates any remaining modulated reflection twice over |

## Choosing R_PPS: measure U1 first

The isolation from requirement 1 is `ΔΓ ≈ 25 Ω · ΔZ / (R_tap + R_src + 25 Ω)²`:
- ΔZ is the change in U1's output impedance between high and low;
- R_src ≈ 54 Ω (47 Ω plus R_on).
The spec is ≤ 3 × 10⁻⁴ at the feedline. The min-loss pad attenuates the reflection path twice (−11.4 dB), so at the tee
the requirement is **≤ 1.1 × 10⁻³** [D].

**Measure ΔZ at DC** (5 minutes, a DMM):
- Output HIGH with 100 Ω to ground: `R_on,high = 100 Ω · (V_open / V_loaded − 1)`.
- Output LOW with 100 Ω to 3.3 V: likewise from the voltage drop.
- `ΔZ = abs(R_on,high − R_on,low)`.

At UHF, package inductance and output capacitance can add to the DC difference [A]. The fold test is the real check.

| ΔZ (measured) | R_PPS minimum, with the min-loss pad | without it |
|---|---|---|
| 1 Ω | 70 Ω | 210 Ω |
| 2 Ω | 132 Ω | 329 Ω |
| 3 Ω | 180 Ω | 421 Ω |
| 5 Ω | 255 Ω | 566 Ω |
| 10 Ω | 394 Ω | 834 Ω |

Round **up** to the next E12 value. The pad is what lets R_PPS stay low enough to keep the PPS level.

## Level budget [D]

Watermark voltage on the antenna line at the injection node, against today's estimate. Today's estimate assumes:
- each SDP is 3.3 V behind ~25 Ω (2.2 V into 50 Ω, `injector-level-budget.md`);
- two resistive combiners at 6 dB each;
- **0.39 V PPS, 0.12 V comb.**

This assumes the 09-26 topology. The 10-12 and 10-13 bumps changed the real levels, so treat "today" as an order of
magnitude and the before/after watermark proofs as the truth.

| R_tap | line V (3.3 V drive) | PPS vs today | comb vs today (if used for the comb) |
|---|---|---|---|
| 150 Ω | 0.36 V | −0.7 dB | +9.3 dB |
| 220 Ω | 0.28 V | −3.0 dB | +7.0 dB |
| 270 Ω | 0.24 V | −4.3 dB | +5.7 dB |
| 330 Ω | 0.20 V | −5.7 dB | +4.3 dB |
| 390 Ω | 0.18 V | −6.9 dB | +3.1 dB |
| **1 kΩ** | 0.076 V | −14.1 dB | **−4.1 dB** |

- **Antenna signal: net about −0.1 dB against today.** The resistive combiner's 6 dB loss goes, and the min-loss pad's
  5.7 dB and ~0.4 dB of tap loading come in. So the watermark-to-antenna ratios move by the same amounts as the
  columns above.
- **PPS:** with a measured ΔZ of 2–3 Ω, R_PPS = 150–220 Ω, and the PPS lands within **~1–3 dB of today**.
  - That answers Caleb's worry: a 1 kΩ tap alone would cost ~14 dB and lose the PPS parity at NANO1 (+1 to +7 dB
    since the 10-13 bump).
  - The min-loss pad is what makes a lower tap value safe.
  - If ΔZ comes out at 10 Ω, the PPS lands ~7 dB down. Then parallel the second gate of a second U1 onto the PPS
    output, which roughly halves ΔZ.
- **Comb at 1 kΩ: −4 dB.** That is welcome. The comb masked PN511 at UHF on NANO1 (10-05) and still runs 40+ dB over
  the floor at 162–300 MHz.
- **The edge rate matters as much as the swing at UHF.** If U1's edge is slower than the i210's, the PPS and comb
  lines at 500–600 MHz fall further than this table says. Scope both edges, U1's output against the bare SDP pin,
  before declaring a level.

## Bring-up, each step with a check that can fail

**Two install stages, not one (Caleb's review, 2026-10-14).**
- On his model, the min-loss pad alone takes Γ_bench to ~0 and attenuates the bounce by 11.4 dB, so it should remove
  most of MadHat's 1 Hz step by itself.
- Installed together with the buffer and tee, a drop could not be credited to requirement 1, which is the board
  requirement that most needs proving.
- So the pad goes in first, as **stage A**, and the buffer and tee as **stage B**. Each gets its own change notice and
  its own era.

**What a fold can resolve sets the acceptance (Caleb, from Survey's numbers; Survey to confirm the se values):**
- **Code step:** NANO1 ch19's pooled CODE step has an se of ±0.30 ns over 2 h and ±0.05 ns over 21 h. A ≥ 10× drop from
  ~0.5 ns needs ~0.05 ns, so about a day per stage at 1σ and several days at 2σ.
  - The step also changes sign over hours on its own. A short baseline can catch it near zero and make any "after" look
    like no improvement.
  - A 30-minute baseline resolves nothing; the first version of this page asked for one.
- **Acceptance therefore rides on the PEAK step, on NANO1 ch19 only** (ch24 clips), computed per era and never pooled
  across eras (revised 2026-10-14 with Survey's numbers). Two statistics, and **both must fall**:
  - **(a) the inverse-variance mean peak step over ≥ 24 h.** Era C: −0.0310 ± 0.0011 dB, so a residual ≤ 0.003 dB is
    resolvable at ~3σ.
  - **(b) the noise-corrected hour-to-hour sd.** Era C: 0.014 dB.
  - Both are needed because the step changes sign within a day, so (a) alone could average to zero falsely.
  - About 3 days for both stages.
  - *Superseded, kept:* "the rms of hourly values over ≥ 24 h". The hourly se is 0.0053 dB against a 0.031 dB step, so
    the rms floors near 0.005 dB and caps the demonstrable ratio at ~5×.
- **The code step is reported as a bound with its se**, not as a ratio.
- **The baseline already exists:** Survey's era C (the 10-13 bump to now) is days long. Step 0 is that archive plus a
  fresh ≥ 24 h just before stage A.

| step | must show | constructed failure first |
|---|---|---|
| 0. Baseline: era C archive plus a fresh ≥ 24 h | NANO1 watermark proof (comb dB, PPS parity at 162.55 and 300 MHz); the PN511 1 Hz-step fold (Survey's method), peak and code, per hour and per era; MadHat's gnssdo-pps-vs-EXTINT arm | — |
| 1. Pad on a VNA, if one is available | return loss ≥ 20 dB from both sides across 470–700 MHz; **group-delay ripple ≪ 1 ns across any 6 MHz channel** (a pad with ns-scale ripple would bias PN511 by itself) | reverse it, 50 Ω side toward the feedline: the 75 Ω-side return loss must degrade |
| **A. Install the min-loss pad only** (combiners, pads and SDP wiring untouched), then a change notice; ≥ 24 h fold | **tests the echo model:** both (a) and (b) fall on NANO1 ch19, and the step's slow sign drift stops (a matched feedline leaves no static echo for it to rotate) | — (step 0 is the comparison) |
| 2. U1 on the bench, no RF | both outputs follow SDP0/SDP1 on the scope; edges ≤ 2 ns, compared against the bare SDP pin; ΔZ measured | hold an input at a driven level: the output must stop toggling |
| 3. Tee box on a VNA, if one is available | through-line return loss ≥ 20 dB to 1 GHz with both taps terminated; S13 (PPS in → OUT) ≈ 20·log10(2·25/(R_PPS+75)) above the high-pass | remove R_PPS: S13 must fall into the noise |
| **B. Install U1 and the tee** (combiners and SDP pads out), then a change notice | the watermark proven at NANO1 **and** BBG2 (`require_signals`), levels within the budget ±3 dB | SDP0 held at a driven constant: the PPS parity must collapse |
| 4. Acceptance, ≥ 24 h fold after B | **tests requirement 1, on top of A:** (a) and (b) on NANO1 ch19, after B against after A; the code step quoted as a bound with its se. The watermark is still proven at NANO1 | the same fold with SDP0 driven-constant sets the floor |

**What a stage-A success means for the board (Caleb) [D]:** if the pad alone kills the step, requirement 1's margin is
mostly protecting a *matched* site. There the modulated term is the short stub and direct path, not the feedline echo.
The fold after stage B, on a matched feedline, is the first measurement of that residual. **The board keeps the
−70 dB spec until it is measured.**

## Side effects that need a change notice

- **The EXTINT edge on MadHat will move at stage B.** Today SDP0 drives the 3 dB pad and combiner, a heavy load, as
  well as the EXTINT wire. U1's input is ~5 pF. Removing the load sharpens and raises the edge at EXTINT, so the
  gnssdo-pps-vs-EXTINT arm (+142 to +147 ns since 10-13) should step [D].
  - That step is a measurement in its own right: how much the injector load was costing EXTINT, the FoB1 F9T glitch
    family (`hat-and-injector-architecture.md`, EXTINT section).
  - Record it; do not "fix" it.
- **The feedline's match changes at stage A** (the min-loss pad). This ends the current MadHat PN511 echo
  characterization by design. Each stage starts an era.
- **Bob's new TV antenna and active splitter** (arrived 10-13, not yet deployed) change the same chain. Keep their
  install out of both ≥ 24 h windows, or the before/after cannot be split between them.

## What it does not test

- The injector's DSAs, so the 2A isolation term on the board is untested here.
- The HAT's real buffer part, whose ΔZ will differ. Measure it the same way.
- MF and HF behavior: MadHat's legs are tuner-only at UHF/VHF, apart from BBG2's HF direct sampling.

**Consequence for the board [D]:** rev 2's PPS tap is carried at 1 kΩ from rev 1.0. That would put the board's PPS
~14 dB under today's bench at the line, before its DSA. Choose the board's R_PPS by the same rule, from the HAT buffer's
measured ΔZ and whether the board has an antenna-side match. Recorded in `hat-and-injector-architecture.md`.
