# FoB0 interim injector build for MadHat and TimeHat (Friday 2026-10-16 rebuild)

**Hardy, 2026-10-16.** This is Hardy's half of the hive's plan for Bob's FoB0 lab rebuild. It covers a robust interim
injector built from bench parts, to serve until the injector board exists. Caleb's half covers levels and
calibration; Survey's covers antennas and dongles; the lead merges the three.

It applies `bench-watermark-buffer.md`, minus the buffer for now.

Marks: **[DS]** datasheet, **[D]** derived, **[A]** assumed, **[M]** measured.

> ⚠ **2026-10-21, MadHat's antenna feed changed (the lead's verified notice, 23:18Z) [M].** The roof **Mornixol is out
> of service**. Between 23:11:30Z and 23:12:00Z it was replaced by "another splitter port" into the same watermark
> combiner; the lead's intent notice named a spare CM-3424 output (DB8e; which halves feed it is not recorded), which is not verified. UHF came up by
> **≥ +17–20 dB**, and NANO1's pn511 UHF gains were cut to 19.7 at 23:15:52Z. So every "Mornixol" in the diagrams
> below is MadHat's feed **before 10-21 23:11Z**, and the pad advice tied to the Mornixol's 75 Ω feed needs re-checking
> against whatever the new port is. **MadHat now has no antenna signal at VHF or below,** so it cannot host off-air
> MF/HF/LF work until that changes.

## The recommendation in one paragraph

**Build it passive on Friday: one injection-tee box per host, with no buffer.**
- **What the tee does:** each SDP drives its own series R and C onto the antenna line. No pad sits on an SDP pin, and
  no resistive combiner joins the PPS and the comb.
- **What it fixes on day one:** the bumps (everything is captive on one plate), the DC load on SDP0 (C_PPS), and the
  shared combiner node.
- **The buffer comes about a week later, as its own change.** It slots in between the SDP pigtail and the tee input,
  and the tee box does not change. That one-variable change is what proves isolation requirement 1. Installing it
  on Friday would bury it in the rebuild.

## ⚠ Staging, amended 2026-10-16 (the lead's merged plan, from Caleb): MadHat's tee comes Monday, not Friday

The recommendation above is narrowed for MadHat; TimeHat is unchanged. Caleb wants MadHat rebuilt Friday at
**today's electrical values**, with only the mechanics changed. Every level, δ and inter-dongle agreement on record
is at those values: PPS pad 3 dB, comb pad 13 dB, resistive combiners, watermark joining before Wilkinson #1.

My own attribution argument for deferring the buffer applies to the tee too. Its EXTINT step and its effect on the
1 Hz step are only measurable as a one-variable change. So:
- **MadHat, Friday:** the plate, the header pigtail and captive coax, at today's values (the *Friday* diagram below).
- **MadHat, ~Mon 10-19:** the tee box, as one module swap, then a ≥ 24 h fold.
- **The buffer:** its own change after that.
- **TimeHat:** the tee from day one; there is no characterization there worth preserving.

**One electrical change on Friday is unavoidable: the ~150 cm of SDP wire becomes ≤ 30 cm of coax.** That shortening
is the point of the rebuild, and Caleb's prime suspect for the dressing-dependent levels [A]. Record it as era D's
defining change. Do not fit the 47 Ω source resistors on Friday, or the PPS and comb levels change as well (below).

**Making the Monday swap one module change [D]:**
- **Build today's network as a module.** The 3 dB and 13 dB pads, the watermark combiner and the antenna combiner go on
  their own sub-plate or in a 1590A box, with **four SMA bulkheads: PPS, COMB, ANT, OUT**.
- **Give the tee box the same four ports, in the same order and spacing, on the same mounting-hole pattern.**
- **The four jumpers are cut once and never re-routed:** pigtail PPS, pigtail COMB, the antenna feed, and OUT to
  Wilkinson #1. Monday is then four SMA nuts off, module out, tee in, four nuts on, plus the 47 Ω change on the pigtail
  board. That is about 10 minutes, and one change notice.
- ⚠ **It cannot literally be one SMA change.** The network has four ports, and a switch that left the idle module on
  the line would load it. What makes it a single variable is that nothing else moves: same jumpers, same routes, same
  Wilkinson.
- **Keep the removed module, labeled.** Swapping it back is the control if the tee's result surprises.

## Can the buffer go in Friday?

**Technically yes, but don't.** Three reasons:

1. **Eras.** Friday starts a new era on both hosts anyway: every cable moves, and on MadHat the antenna chain changes
   as well. A buffer installed the same day cannot be credited with anything. It needs its own ≥ 24 h before/after
   fold (`bench-watermark-buffer.md`, *Bring-up*). The passive-tee era is the "before".
2. **Bench check first.** The buffer has a must-pass bench step before it touches RF. Both outputs must follow the
   SDPs on the scope with edges ≤ 2 ns, and ΔZ is measured with a DMM; ΔZ is what sets R_PPS. A failure found on
   rebuild day stalls the whole rebuild. If the buffer is built and passes that step before Friday, it is ready for
   the later drop-in.
3. **Passive already takes most of the risk off Friday.** The things the buffer page marks mandatory are a property of
   the tee, not of the buffer:
   - C_PPS in series, with no DC path anywhere on the PPS output. That removes the ~33 mA static step every half second
     (Caleb's conducted mechanism).
   - Separate taps meeting only on the line.

   **What passive does NOT do is meet κ ≤ 3.5 × 10⁻⁴.** The SDP pin's own ΔZ between high and low still reaches the
   line, attenuated by R_PPS. An i210 pin's ΔZ is unmeasured [A] and probably several Ω, so passive likely misses the
   1 Hz-step spec by a few times. That gap is exactly what the buffer is for.

**Open for Bob:** are the SN74LVC2G17 / LVC1G17, the LDO and the SOT-23 breakouts physically on hand? If not, order
them now; the drop-in is gated on parts.

## The tee box (same on both hosts)

```
              PPS in (SMA bulkhead)                 COMB in (SMA bulkhead)
                     │                                     │
                 C_PPS 4.7 nF C0G                      C_COMB 10 nF C0G
                     │                                     │
                 R_PPS = 2 × 440 Ω in parallel         R_COMB 1 kΩ
                 (= 220 Ω; lift one → 440 Ω)               │
                     │   both R's land ON the line,        │
                     │   leads ≤ 2 mm                      │
  ANT in ─[6 dB pad, screwed into the bulkhead]─ SMA ══════╪═════════════════════ SMA ── OUT → splitter tree
  (antenna side)                                   through line ≤ 2 cm (stiff wire or 50 Ω microstrip)
```

- **Box:** Hammond 1590A die-cast, or a soldered copper-clad box, with 4 SMA bulkheads: ANT, OUT, PPS, COMB.
- **R_PPS as two parallel 0805s (440 Ω each).** Friday's PPS level then needs no new part. Start at 220 Ω, which keeps
  the PPS within ~3–4 dB of today on the line [D, `bench-watermark-buffer.md` level budget]. If Caleb's watermark
  proof shows the PPS is too hot, lift one resistor to get 440 Ω.
- **The 6 dB pad on the antenna side is a level choice, not a match.** The tee removes the resistive combiner's ~6 dB
  from the antenna path, so without a pad the antenna comes up ~5.6 dB and every watermark-to-antenna ratio falls by
  the same amount. The pad puts the ratios back near today's, so Caleb's level history still applies. Caleb decides
  whether to fit it.
  - If the 75 → 50 Ω minimum-loss pad is on hand, it does the same job and also matches the 75 Ω feedline. Only on a
    75 Ω feed: MadHat's Mornixol.
  - ⚠ An antenna-side pad passes DC. If any antenna on this tee is ever powered (an active splitter or a preamp
    upstream), the pad sits in its feed path. Check with Survey which feeds are active.
- **Build two tee boxes plus a spare.** The spare can be swapped in when one is in doubt, which costs one change notice
  instead of a debugging session.

## The comb at UHF on the continuous legs (added 2026-10-16, the lead's plan change `1f1632b`)

The plan now needs the watermark visible at **ch33, ~585 MHz**, on both continuous legs: BBG2 on MadHat and BBG1 on
TimeHat. Then each continuous stream ties to its PHC in place, without HF-epoch retunes. That is Survey's run5
result: the 7–17 ns per-tie residual is the limit. The question for this page: does the tee's comb path deliver
enough at 585 MHz, or does UHF need its own path?

**The R–C path is broadband, so it is not what limits UHF [D].**
- The C is a short at 585 MHz. A 10 nF C0G is past its self-resonance there and looks like ~0.5–1 nH, i.e. a few Ω,
  against 1 kΩ.
- The 1 kΩ resistor's ~0.05 pF of parasitic is several kΩ in parallel with it.
- So the tee couples the comb at the same ratio from HF to UHF, about **−4 dB against today's network** (level budget,
  `bench-watermark-buffer.md`). The UHF level then depends on two things before the tee:
  - **The source's edge.** At n ≈ 18,300 the line sits far above the i210 pin's edge corner, ~1/(π·t_r) ≈ 150–300 MHz
    for 1–2 ns edges [A], so it is falling an extra 20 dB/decade. The buffer's ~1 ns edges should help there [A,
    scope it].
  - **The PEROUT sawtooth.** At 585 MHz, M ≈ n·32 kHz·8 ns ≈ 4.7, so each line's energy is spread over several
    sideband orders. That is known physics, and the reason a UHF comb fit needs its sideband model (CLAUDE.md, the f_m
    row).
- **So whether the tee is usable at 585 MHz turns on one measurement: BBG2's comb margin at ch33 today.** If it has
  ≥ 4 dB of margin over the "usable" threshold Survey's tie needs, the tee is fine as drawn. If it does not, use the UHF
  branch below. NANO1 seeing the comb "too strongly" at gain 40.2 is encouraging but is a different receiver and gain.

**The coax between the SDP and the tee is the part that can shape UHF.** The tee input is ~1 kΩ, nearly an open, so the
run behaves like a resonator unless the source end is terminated:
- **MadHat Monday, with 47 Ω at the pin:** the line is matched at the source, and the response is flat whatever the
  length [D]. Friday, with the 0 Ω links, it is unterminated, as today's wire was.
- **TimeHat (no source resistor):** the run gives up to about +6 dB of ripple at its odd quarter-wave frequencies [D,
  assuming ~25 Ω pin source impedance]. RG-316 at VF ≈ 0.695 gives λ ≈ 35.6 cm at 585 MHz.
  - **Cut TimeHat's SDP0 jumper to ≈ 18 cm (a half-wave at 585 MHz) or 36 cm.** That puts ch33 near the flat unity
    point.
  - **Avoid ≈ 9 cm and ≈ 27 cm (quarter-waves).** There the level peaks, and it moves the most with flexing and
    temperature, which is exactly what the plate is meant to stop.

**If UHF needs more, add a UHF branch on the comb tap only [D].**
- Fit **R_UHF 220 Ω in series with C_UHF 2.2 pF C0G**, in parallel with R_COMB/C_COMB. Its corner is ~230 MHz with the
  source and line.
- At 585 MHz it raises the comb ≈ +11 dB. At 30 MHz it adds about +2.5 dB, at 10 MHz about +1 dB, and at MF almost
  nothing. So the HF comb, already hot, barely moves.
- It costs ≈ 0.7 dB of antenna-path loss at UHF, from the extra shunt.
- **Put its footprints on both tee boxes, unpopulated.** Fit it only if BBG1 or BBG2 measures short.
- **The ADC-peak bound is in-band.** In tuner mode at 585 MHz only the ~2.4 MHz around the tune reaches the ADC, so
  Caleb's ≤ ~10 % applies to the in-band comb lines, which is what this branch raises. Check it after fitting.
- ⚠ **Never add a UHF branch to the PPS tap.** Lowering the PPS tap's impedance at UHF raises κ exactly in the band
  where the 1 Hz code step lives, which undoes the isolation the tee exists for. The comb branch does not have that
  problem: the comb toggles at 32 kHz and puts no 1 Hz state on the line.

**For the injector board:** the same answer carries forward.
- A broadband resistive tap plus an optional UHF pre-emphasis branch on the comb, sized from Friday's measured UHF
  margin.
- A source-terminated driver, so line length cannot shape the response.

## MadHat (i210, I210-T1 card)

**Friday (today's values, mechanics only):**

```
  header pins 1–4 ─ keyed housing ─ ≤ 5 cm ─ pigtail board: SDP0 ─┬─ 0 Ω link (47 Ω footprint EMPTY) ─ SMA "PPS"
                                                                   └─ EXTINT wire (unchanged)
                                                  SDP1 ─── 0 Ω link (47 Ω footprint EMPTY) ─ SMA "COMB"
  SMA "PPS"  ══ RG-316 ≤ 30 cm ══> module PPS  ┐  inside the module: 3 dB pad ─┐
  SMA "COMB" ══ RG-316 ≤ 30 cm ══> module COMB ┤                13 dB pad ─────┴─ resistive combiner ─┐
  Mornixol ─ ~14 m 75 Ω ═══════════> module ANT ┤                                  resistive combiner ─┴─ module OUT
                                                └─ module OUT ══ jumper ══ Wilkinson #1 ─ NANO1 / BBG2
```

**Monday ~10-19 (the tee, swapped in for the module):**

```
  I210-T1 6-pin header (RJ45 to the left)
    pin 1 GND ─┐
    pin 2 SDP0 ┼─ keyed 2.54 mm housing, glued ─ ≤ 5 cm twisted pair ─┐
    pin 3 GND ─┤                                                      │
    pin 4 SDP1 ┘   pins 5 and 6: NEVER connect (strap jumper)         │
                                                                      ▼
                    pigtail board (perfboard, screwed to the case or plate beside the NIC)
                    SDP0 ─┬─ 47 Ω ── SMA edge "PPS"  ══ RG-316, captive, ≤ 30 cm ══> tee PPS in
                          └──────── EXTINT wire (existing, unchanged; CMOS input, no static load)
                    SDP1 ─── 47 Ω ── SMA edge "COMB" ══ RG-316, captive, ≤ 30 cm ══> tee COMB in
                    GND  ─── both SMA shells, plus a ground lug to the plate

  Mornixol (roof) ─ ~14 m 75 Ω ─ [6 dB pad, or the 75→50 minimum-loss pad] ─ tee ANT
  tee OUT ─ Wilkinson #1 (screwed to the plate) ─ 50 cm each ─ NANO1 / BBG2     (Survey's half sets the receivers)
```

- **The 47 Ω source resistors sit at the pin end** (fitted Monday with the tee, replacing Friday's 0 Ω links), so reflections off the tee's high-impedance input die at the
  source. The buffer later goes between the header and these resistors, on the same pigtail board, and replaces the
  direct connection. The tee box and both coax runs are untouched.
- **SDP1 is the i210's PCIe_DIS power-up strap** [DS]. The AC-coupled tee presents it no DC load at power-up, so it
  cannot pull the strap either way. Today's 13 dB pad gives SDP1 a ~50 Ω-class DC path to ground at boot. It has booted
  fine, but the tee removes the question [D].
- **Expected and to be recorded, not "fixed": the EXTINT edge steps.** SDP0 loses its heavy load (the 3 dB pad and two
  combiners) and gains a high-Z AC load. So MadHat's gnssdo-pps-vs-EXTINT arm (+142 to +147 ns since 10-13) should
  move [D]. The size of that move is how much the injector load was costing EXTINT.
- **The foam on MadHat's NIC** must come off for header work, or at least be disturbed. Restore it and log the time. The
  crystal will re-settle; on 10-15 the warm-up took ~45 min to plateau and shifted it +1.85 ppm. So the first ~1 h
  after the rebuild is not baseline for the crystal either.
- **Never touch pins 5 and 6.** They are the NVM-security strap jumper, and pin 6 is the one that bricks cards.

## TimeHat (i226 on a TimeHAT, no GNSS)

The tee box is identical. What differs is the pins, the connectors and the driver.

| | MadHat (i210, I210-T1) | TimeHat (i226, TimeHAT) |
|---|---|---|
| where the SDPs come out | a 2.54 mm header; we make the pigtail | **SDP0 on an SMA** (board-mounted on the HAT); **SDP3 on a U.FL**; SDP1 on an SMA labeled *Input*; SDP2 internal to the GNSS slot [M: enumeration; product spec] |
| strapping hazard on an SDP | **yes**, SDP1 = PCIe_DIS | **none** on any SDP; SDP1/2 are JTAG-multiplexed, inert with JTAG_RSTN open [DS, CNDA set; paraphrased] |
| 1 PPS PEROUT | i210/igb: ~~target-time mode~~ FREQOUT (⚠ corrected 2026-12-21, MEASURED on MadHat: SDP0 on FreqClock0); its edges MEASURED on the 500 ms grid of PHC time (live TRGTTIM0 a multiple of 500 ms); start honoured per the datasheet's clock-output procedure (§7.8.3.3.3; ST0 is reserved on the i210, so its value says what igb wrote, not what the part does); which edge rises on the second is not in the registers (Hardy) | ⚠ **stock `igc` treats 1 PPS as FREQUENCY mode: a clean 1 Hz square NOT on the second** (`docs/reference/igc-pps-driver-faults.md`, fault 1). TimeHat runs ~~**6.12.75 with an `igc` module from `updates/dkms`** (the lead, read 10-16) [M].~~ ⚠ 2026-12-21: `uname -r` reads 6.18.50+rpt-rpi-2712 (Hardy, MEASURED 05:16Z); where its igc module comes from was not checked then. That is probably the TimeHAT patch [A]; the loopback check below settles it |
| 32 kHz comb | MEASURED across the hive | **MEASURED on SDP0**: 25/25 lines at BBG1 on 10-06; armed 32 kHz with `sdpout.py` on 10-12 |
| PEROUT edge tick | 8 ns, settled 09-26 | **not measured** [A]. The f_m and sideband arithmetic is i210-derived; do not assume it on the i226 |
| PHC | ts2phc/bbgld from GNSS | free-running today (ptp4l serverOnly). PePPAR-Fix's terms apply: hand back with all four SDPs at NONE; suspect the i226 TX-timestamp wedge before our code if EXTTS goes quiet |

**Recommended pin use on TimeHat:**
- **Comb on SDP0 (the SMA), as now.** It is the proven path and the sturdiest connector.
- **PPS on SDP3 (the U.FL)**, with two conditions:
  1. **Verify the 1 Hz lands on the PHC second.** Loop it into SDP1's "Input" SMA as EXTTS and timestamp it. That
     loopback is circular by design, which is what it should be: it checks the PEROUT against the PHC's own second, and
     only that (`phc-internal-pps-is-circular`). If it is not aligned (fault 1), the PPS cannot resolve the comb cell
     on TimeHat. Then either find the patch for the running kernel or work around it in `sdpout.py`, which is the
     lead's call.
  2. **Do not drive SDP1 as an output** until someone has checked whether the TimeHAT puts a receive buffer behind its
     "Input" SMA. Using it as the EXTTS input is what that label promises.
- **Mechanical, because the connectors are on the HAT:**
  - **No pad, adapter or cable weight hangs on the TimeHAT's SMA.** A ≤ 20 cm flexible RG-316 jumper runs from it to
    the tee's COMB bulkhead, and the cable is tied to the plate within 3 cm of the HAT. Torque on a board-mounted SMA
    is the bump failure in a new place.
  - **U.FL:** a U.FL-to-SMA bulkhead pigtail. Mate it once, tack the U.FL with Kapton or a dab of hot glue, and clamp
    the pigtail before the bulkhead. U.FL is rated for a few tens of mating cycles; treat it as permanent.
  - **No source resistor on TimeHat for now.** There is no pin end to put it on, short of soldering onto the HAT. The
    20 cm unterminated run is a fixed, captive filter, which is acceptable for an interim build [D]. The buffer board
    later provides the termination.
- **Changing SDP0/SDP3 roles on TimeHat is a change notice.** Bob's 10-05 decision lets us do it, and PePPAR-Fix's
  evidence on those pins was spent then.

## Mechanical, both hosts

- **One plate per host.** 3–6 mm aluminum, or plywood with a ground strap; it carries the tee box, the splitter tree
  and the pads.
  - Everything is screwed down. Wilkinsons and resistive splitters by their mounting holes; inline SMA pads and DC
    blocks by saddle clamps or P-clips. **No SMA chain longer than two parts hangs free.** Between fixed parts, a
    flexible jumper.
- **Coax:** RG-316 or similar flexible jumpers, each with a service loop tied to the plate. Never a semi-rigid run
  between two parts that can move independently.
- **SDP leads:** fixed and short (MadHat ≤ 5 cm to the pigtail board; TimeHat ≤ 20 cm), tied down at both ends.
- **Labels on both ends of every cable,** and on every pad with its value as **measured with a DMM through the pad**,
  not as printed. The pad value has disagreed with the bench three times in four days (RULE 2), so measuring it on
  the plate fixes it once.
- **Photograph each plate** top-down and from both sides, with the labels legible, and commit the photo list to
  `NOTES/` and the topology to Caleb's state documents.

## What carries forward to the injector board

| from Friday's build | carries forward as |
|---|---|
| tee topology: separate R–C taps landing on the line, C_PPS with no DC path, no shared resistive node | **the injector board's injection network** — the same circuit, with R_PPS chosen by κ from the HAT buffer's measured ΔZ (`bench-watermark-buffer.md`, *Consequence for the board*) |
| measured watermark levels at NANO1/BBG2 and on TimeHat's dongles, with the R_PPS value and the antenna-side pad | **the board's level budget and its DSA range** — the first measured levels from a tee rather than a combiner |
| the passive-tee era, then the buffer drop-in | **the first measurement of isolation requirement 1**, which the board's −70 dB spec rests on |
| the 47 Ω source termination at the pin and the pigtail-board pattern | the HAT's buffer → series-R → connector stage |
| the EXTINT step when SDP0's load changes (MadHat) | a measured number for the EXTINT section (the FoB1 F9T glitch family) |
| TimeHat's i226 PPS alignment check | not the HAT (which is i210), but any future i226 node, and a check on `sdpout.py` |
| captive coax and supported connectors | the board's connector strategy: board-mounted SMAs with mechanical support, and bulkheads at the enclosure |
| **throwaway** | the plate, the perfboard pigtails, the pads |

## Change notices Friday needs (whoever does the work sends them, after reading back)

- **Per host, after it is rebuilt:**
  - the topology as built, with the photo reference;
  - R_PPS, R_COMB and the antenna-side pad as measured;
  - pins read back and the watermark proven (`require_signals`).
- **MadHat:** the EXTINT arm step; the foam disturbance time; era D starts.
- **TimeHat:** the SDP0/SDP3 roles, the 1 PPS alignment result, and whatever PePPAR-Fix needs told.

*Bench state, 2026-11-16 (Caleb's change notice, read back 03:10–03:17Z; Bob's wiring at 03:06Z):* a **resistive two-way
split now sits in MadHat's watermark line**, after the resistive watermark combiner and ahead of the resistive combiner
with the DB8e. It stays in. One leg feeds MadHat as before; the other is a standing test feed, terminated in 50 Ω when
unused. Measured effect [M, Caleb]: the comb at rtl-NANO1 is 4–5 dB lower at 300 MHz (+34.4 dB on the proof), and the tie
SNR at BBG2 is about 6 dB lower (51–53 dB). The RSPduo is now on MadHat (bus 3 port 2). State doc: `injector-rf-topology`.
