# Bench watermark buffer and injection tee for MadHat (Bob, 2026-10-14)

**Hardy, 2026-10-14.** Bob asked whether the injector board's isolation could be prototyped at FoB0 from off-the-shelf
parts. This is that recipe, with its level budget. It replaces MadHat's ad hoc watermark chain (pads straight off the
SDP pins into resistive combiners) with what the injector board does: a buffered, source-terminated driver feeding a
high-value resistive tap.

> **Status: BUILDABLE. The mechanism test is optional and parked (Bob, 2026-10-14).** Bob is not chasing the sub-ns
> mechanism yet; he will run Caleb's 50 Ω / DC-block test later only if a design choice needs it.
> - Requirements 1 (isolation), 4 (C_PPS, no DC path) and 7 (its own LDO) cover every candidate mechanism, so the
>   recipe does not depend on which one is right.
> - The fold acceptance stays for whenever it is built.
> - **The one choice the mechanism would inform is R_PPS.** It is sized by κ for the through-path mechanism. If the
>   cause is conducted, a lower R_PPS (more PPS level) would be safe. Build at the κ value first; if NANO1's PPS
>   parity is marginal, the post-build fold says whether R_PPS can come down.
>
> *Earlier status, kept:* **HOLD again, 2026-10-14 evening (Caleb): the mechanism is open.** Survey's FoB1 raw-pilot fold fails
> H_transfer as stated on ch33. The pilot steps +0.10 dB with SDP0, while the band-average peak is ±0.015 dB and flips
> on its own. So ΔH has sharp structure across ~1–2 MHz, which resistive parts and a whip cannot make and a receiver's
> filters can.
> - Caleb now leans **receiver-side, CONDUCTED**: SDP0 drives a DC-coupled ~50 Ω load today, so every half second there
>   is a static step of tens of mA on the host's 3.3 V and ground, shared by every dongle.
> - His two-stage test is proposed to the lead for Bob: SDP0's injector lead onto a 50 Ω load, then a DC block added.
> - **The recipe below is right under either outcome** (requirements 1–3 in *Parts*). Build it after that test, so that
>   test is not confounded.
>
> *Earlier status, kept:* **HOLD LIFTED 2026-10-14, premise rewritten.** Survey's FoB1 duty fit: the 1 Hz step's time shape **is
> SDP0's 50 % square** (edges at 0.0 and 0.5 s, flat halves, folded on the UTC second) at **both** sites. At FoB1 it shows
> on NESDR1, which has no feedline, at the same size as FoB0 (0.2–0.8 ns) and with the same hour-scale sign drift.
> - So the cause is SDP0's state, and a buffer is still the right target.
> - **The feedline-echo mechanism is RETRACTED as the main term** (Caleb).
> - *Superseded hold, kept:* "HOLD before building, pending Survey's FoB1 duty fit … a feature at the top of the second
>   (the GNSS PPS, EXTINT, host activity) is something a buffer would not touch."

Antenna names (Bob, 2026-10-14): **Mornixol** is the antenna earlier records call "the TV antenna", on MadHat's feed.

Marks: **[DS]** datasheet, **[D]** derived, **[A]** assumed, **[M]** measured.

## Why

On MadHat, every UHF channel's PN511 code timing carries a **1 Hz step of 0.3–0.7 ns that follows SDP0's state** [M],
and FoB1's NESDR1 shows the same, with no feedline at all (Survey, 2026-10-14).

**The favored mechanism, H_transfer (Caleb, 2026-10-14, second revision of the day) [D, evidence on file]:**
- SDP0's state changes the combiner's port impedance, and so directly changes the **antenna→receiver transfer
  function** across each channel.
- That has a flat part, the peak and pilot step, and a slope, the group delay or code step.
- It drifts and flips sign as the antenna impedance seen at the combiner changes with the environment. No feedline and
  no echo are needed.
- **Evidence:** at MadHat the ATSC pilot amplitude stepped by the same amount as the correlation peak on ch19 and ch24.
  A modulated H predicts that; an added comb does not. Survey is checking the same at FoB1; the premise holds pending
  that check.
- **Its size today:** the ~0.04 dB peak step is ΔH ≈ 5 × 10⁻³. A 10× improvement needs ΔH ≤ 5 × 10⁻⁴.

*Retracted earlier the same day, kept:*
- **H_comb**, "SDP0's state modulates the comb's in-band content through the shared resistive combiner … the sign
  drift comes from the comb's UHF line layout walking with adj". Survey's matched-adj test on FoB1 ch33 contradicts
  it, and the layout arithmetic is too weak: M ≈ 4–5 moves the lines only ~1.3 kHz per day.
- **The feedline echo**, which the FoB1 no-feedline result retired as the main term.

**What the recipe fixes:** H_transfer is exactly the through-path term of κ below (8.69·κ dB). So the design is
unchanged by this revision: each signal gets its own gate and its own tap, and the shared line node's fractional change
κ is held ≤ 3.5 × 10⁻⁴. That matches Caleb's ΔH ≤ 5 × 10⁻⁴ with a little margin.

Separately, the watermark level stepped twice from bumps (10-12 and 10-13); the captive coax addresses that
(requirement 2).

## What changes in MadHat's chain

```
 today [A: the 09-26 topology; Bob to confirm]:
   SDP0 ─ 3 dB pad ─┐
                    ├─ resistive combiner ─┐
   SDP1 ─ 13 dB pad ┘                      ├─ resistive combiner ─ Wilkinson #1 ─ NANO1 / BBG2
   Mornixol (roof) ─ 14 m 75 Ω ────────────┘

 bench recipe:
   SDP0 ┐  ≤ 5 cm   ┌ U1 (both gates paralleled) ─ 47 Ω ─ SMA ═══ RG-316 (captive) ═══╗
   SDP1 ┘ (header)  └ U2 (separate package)     ─ 47 Ω ─ SMA ═══ RG-316 (captive) ═══╬═╗
                                                                                     ║ ║   injection tee box
   Mornixol (roof) ─ 14 m 75 Ω ─ [75→50 min-loss pad: stage A] ─ SMA ┬───────────────╫─╫──┬── SMA ── Wilkinson #1
                                                                     │          4.7 nF    │
                                                                     │          R_PPS     │  (both R's land ON the line)
                                                                     └──────── 10 nF ─────┘
                                                                                1 kΩ
```

Removed: the two SDP pads, both resistive combiners. Kept: Wilkinson #1, NANO1, BBG2, and the existing SDP0 → EXTINT
wire.

## Parts

| ref | part | notes |
|---|---|---|
| U1 (PPS) | **SN74LVC2G17** (dual non-inverting Schmitt buffer), SOT-23-6 on a breakout, **both gates paralleled**: inputs tied, outputs tied | VCC 3.3 V. Paralleling roughly halves ΔZ, which sets how low R_PPS can go (below). ~1 ns edges [DS, typical; verify on the scope]. Schmitt input, as on the HAT |
| U2 (comb) | **SN74LVC1G17**, SOT-23-5 on a breakout, a **separate package** | Caleb (2026-10-14): the comb's level must not depend on the PPS's state, so no shared gate package and no shared VCC pin |
| — | **100 nF at each package's VCC pin, plus 10 µF bulk** | ground to the I210-T1 header GND (pins 1/3). With C_PPS in series, the PPS draws no static current in either state, so the rail sees only edge transients |
| LDO | **its own 3.3 V LDO for U1/U2**, e.g. AP2112K-3.3 or MCP1700-3302 (SOT-23, on the same breakout), fed from the Pi's 5 V (header pin 2/4), 1 µF in and 10 µF out [DS: check the chosen part's stability capacitor] | Caleb, 2026-10-14: the buffer moves the PPS load step from the SDP pin to U1's VCC. Keep it off the Pi's 3.3 V rail, which the dongles' host shares. *Superseded:* "3.3 V from the Pi header (pin 1 or 17)" |
| R_s ×2 | 47 Ω, 0805 or 1/8 W | source termination, ≈ 50 Ω with the gate's R_on |
| J ×2 | SMA edge-launch on the buffer board | |
| W ×2 | RG-316 SMA–SMA, as short as the dressing allows | **captive:** tie both ends down; no flying leads (requirement 2) |
| tee box | Hammond 1590A die-cast (or a soldered copper-clad box), 4 × SMA bulkhead | ANT in, OUT, PPS in, COMB in |
| through line | ≤ 2 cm of stiff wire or 50 Ω microstrip, ANT pin to OUT pin | |
| R_PPS | **chosen from the table below** after measuring U1's ΔZ; 0805/0603 SMD | soldered **directly at the through line**, leads ≤ 2 mm. Coax between the R and the line would be an open stub on the antenna path. **No other shared resistive node between PPS and comb:** they meet only on the line |
| C_PPS | **4.7 nF C0G** in series, coax side of R_PPS. **Not optional. No shunt R or any other DC path to ground anywhere on the PPS output, before or after it** (Caleb) | high-pass at ~100–150 kHz with R_PPS 220–330 Ω plus ~79 Ω of source and line; fine for every PPS consumer on MadHat, whose lowest tune is BBG2 at 30 MHz. No PPS DC or LF content reaches a receiver input (requirement 4). **Its likely main job:** with no DC load, the PPS draws no static current step every half second. Without C_PPS the host would see the same ~33 mA step from U1 that it sees from SDP0 today |
| R_COMB, C_COMB | **1 kΩ**, **10 nF C0G** | ~15 kHz high-pass. 1 kΩ, because the comb is already hotter than it needs to be (see the budget) |
| P (stage A, optional) | **75 → 50 Ω minimum-loss pad**, e.g. Mini-Circuits UNMP-5075+ (BNC) [A: confirm the part and its band] plus F/BNC/SMA adapters | 5.7 dB. ⚠ Confirm it covers 470–700 MHz with flat group delay (Caleb): ripple across a 6 MHz channel would bias PN511 by itself. **No longer the test of the 1 Hz mechanism**, and expected near-null on it. Two reasons to fit it anyway: it removes the static echo bias (±3 ns per channel, Caleb), and it brings the antenna level back down by the 6 dB the combiner used to take, which keeps the watermark-to-antenna ratios (budget below) |

## Choosing R_PPS: measure U1 first

**One number governs every coupling through the shared line node [D]:**

```
  κ ≈ 25 Ω · ΔZ / (R_PPS + 79 Ω)²
```

- ΔZ is the change in the PPS driver's output impedance between high and low.
- 79 Ω is the 47 Ω source resistor, plus R_on, plus the 25 Ω the line presents.

A change ΔZ in the PPS branch moves the line node's impedance by the fraction κ, and that one fraction shows up three
ways:
- the antenna-port match: ΔΓ ≈ κ;
- the through-path gain to the receivers: 8.69·κ dB;
- the comb's injected level: the same 8.69·κ dB.

**Which limit binds:**
- **The acceptance test binds:** a residual PN511 peak step ≤ 0.003 dB needs **κ ≤ 3.5 × 10⁻⁴**. The through-path
  term reaches the PN511 peak directly, whatever the comb is doing.
- Comb level independent of the PPS state is kept as **good practice**, hence separate packages. Its 0.01 dB figure is
  a note, not a spec, since H_comb is retracted. It would need only κ ≤ 1.15 × 10⁻³ anyway.
- The min-loss pad does **not** relax κ. Only the antenna-port term passes through it; the through-path and comb terms
  do not. *Superseded, kept:* "The min-loss pad attenuates the reflection path twice (−11.4 dB), so at the tee the
  requirement is ≤ 1.1 × 10⁻³", which held only under the retracted echo mechanism.

**Measure ΔZ at DC** (5 minutes, a DMM; with U1's two gates paralleled):
- Output HIGH with 100 Ω to ground: `R_on,high = 100 Ω · (V_open / V_loaded − 1)`.
- Output LOW with 100 Ω to 3.3 V: likewise from the voltage drop.
- `ΔZ = abs(R_on,high − R_on,low)`.

At UHF, package inductance and output capacitance can add to the DC difference [A]. The fold test is the real check.

| ΔZ (measured) | R_PPS minimum (κ ≤ 3.5 × 10⁻⁴) | E12, rounded up |
|---|---|---|
| 1 Ω | 188 Ω | 220 Ω |
| 2 Ω | 299 Ω | 330 Ω |
| 3 Ω | 384 Ω | 390 Ω |
| 5 Ω | 519 Ω | 560 Ω |
| 10 Ω | 766 Ω | 820 Ω |

*Superseded, kept:* the earlier table's "with the min-loss pad" column (70–394 Ω), which assumed the pad relaxed the
limit.

## Level budget [D]

Watermark voltage on the antenna line at the injection node, against today's estimate. Today's estimate assumes:
- each SDP is 3.3 V behind ~25 Ω (2.2 V into 50 Ω, `injector-level-budget.md`);
- two resistive combiners at 6 dB each;
- **0.39 V PPS, 0.12 V comb.**

This assumes the 09-26 topology. The 10-12 and 10-13 bumps changed the real levels, so treat "today" as an order of
magnitude and the before/after watermark proofs as the truth.

| R_PPS | line V (3.3 V drive) | PPS vs today, on the line | PPS-to-antenna vs today, **with** the min-loss pad | **without** it |
|---|---|---|---|---|
| 220 Ω | 0.28 V | −3.0 dB | −2.9 dB | −8.6 dB |
| 330 Ω | 0.20 V | −5.7 dB | −5.6 dB | −11.3 dB |
| 390 Ω | 0.18 V | −6.9 dB | −6.8 dB | −12.5 dB |
| 560 Ω | 0.13 V | −9.6 dB | −9.5 dB | −15.2 dB |
| 820 Ω | 0.09 V | −12.5 dB | −12.4 dB | −18.1 dB |

- **Antenna signal:** about **+5.6 dB** against today without the pad, because the combiner's 6 dB goes and ~0.4 dB of
  tap loading comes in. With the min-loss pad it nets about −0.1 dB. Any 6 dB antenna-side pad does the same for
  level; the min-loss pad also does the match.
- **The PPS is the binding trade.**
  - At ΔZ ≈ 1 Ω (two paralleled LVC gates, if they are that well matched [A]) the PPS lands ~3 dB under today's.
  - At ΔZ = 3 Ω it lands ~7 dB under, which may lose NANO1's PPS parity (+1 to +7 dB since the 10-13 bump; it was
    +13 to +18 before it).
  - That is why U1 is two gates in parallel, and why stage A's pad is worth fitting even though it no longer tests the
    1 Hz mechanism.
  - If ΔZ still comes out above ~2 Ω, parallel a second LVC2G17 onto the PPS output.
- **Comb at 1 kΩ: −4 dB on the line,** a further −5.6 dB against the antenna without the pad. Both are welcome: the comb
  masked PN511 at UHF on NANO1 (10-05) and still runs 40+ dB over the floor at 162–300 MHz. A weaker comb also shrinks
  whatever part of the step its in-band content carries.
- **The edge rate matters as much as the swing at UHF.** If the LVC edge is slower than the i210's, the PPS and comb
  lines at 500–600 MHz fall further than this table says. Scope both edges, U1's output against the bare SDP pin,
  before declaring a level.

## Bring-up, each step with a check that can fail

**Two install stages, not one (Caleb's review, 2026-10-14; stage A demoted the same day).**
- *Revised after Survey's FoB1 duty fit:* **stage B is the primary test.** Stage A (the pad) is optional and expected
  near-null on the 1 Hz step. A null result there is still worth having, because it independently confirms the echo
  retraction. Keep the order A then B if A is fitted at all, so the two are not confounded.
- *Original reasoning, kept:*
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
| **A (optional). Install the min-loss pad only** (combiners, pads and SDP wiring untouched), then a change notice; ≥ 24 h fold | **expected near-null** on the 1 Hz step; a null confirms the echo retraction. If (a) and (b) *do* fall, the echo term is larger than the FoB1 result implies, and the retraction needs revisiting | — (step 0 is the comparison) |
| 2. U1 and U2 on the bench, no RF | both outputs follow SDP0/SDP1 on the scope; edges ≤ 2 ns, compared against the bare SDP pin; ΔZ measured. **Comb independence (Caleb):** with the tee on a 50 Ω load and the comb running, hold SDP0 at each *driven* level in turn; the comb line amplitude on the tinySA must not change, spec ≤ 0.01 dB [A] | hold an input at a driven level: the output must stop toggling. ⚠ The tinySA's repeatability is likely ~0.05–0.1 dB [A], so this bounds the comb term coarsely; the fold is the real measure |
| 3. Tee box on a VNA, if one is available | through-line return loss ≥ 20 dB to 1 GHz with both taps terminated; S13 (PPS in → OUT) ≈ 20·log10(2·25/(R_PPS+75)) above the high-pass | remove R_PPS: S13 must fall into the noise |
| **B. Install U1 and the tee** (combiners and SDP pads out), then a change notice | the watermark proven at NANO1 **and** BBG2 (`require_signals`), levels within the budget ±3 dB | SDP0 held at a driven constant: the PPS parity must collapse |
| 4. Acceptance, ≥ 24 h fold after B | **tests requirement 1, on top of A:** (a) and (b) on NANO1 ch19, after B against after A; the code step quoted as a bound with its se. The watermark is still proven at NANO1 | the same fold with SDP0 driven-constant sets the floor |

*Written before the FoB1 duty fit, which now makes a stage-A success unlikely; kept because it still applies if A surprises:* **What a stage-A success means for the board (Caleb) [D]:** if the pad alone kills the step, requirement 1's margin is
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
- **Bob's new DB8e (UHF 8-bay; name the half in use, DB4e0 or DB4e1) and active splitter** (arrived 10-13 and 10-14, not yet deployed) change the same chain. Keep their
  install out of both ≥ 24 h windows, or the before/after cannot be split between them.

## What it does not test

- The injector's DSAs, so the 2A isolation term on the board is untested here.
- The HAT's real buffer part, whose ΔZ will differ. Measure it the same way.
- MF and HF behavior: MadHat's legs are tuner-only at UHF/VHF, apart from BBG2's HF direct sampling.

**Consequence for the board [D]:** rev 2's PPS tap is carried at 1 kΩ from rev 1.0. That would put the board's PPS
~14 dB under today's bench at the line, before its DSA. Choose the board's R_PPS by the same rule, from the HAT buffer's
measured ΔZ and whether the board has an antenna-side match. Recorded in `hat-and-injector-architecture.md`.
