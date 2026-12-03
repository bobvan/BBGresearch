# An alternative watermark generator: the Renesas 8A34002 ClockMatrix on Timebeat clocks

**Bob, 2026-10-05:** *"We have Timebeat clocks with the Renesas clockgen; they have a PPS output and a second frequency
output commonly used for 10 MHz that could be our comb. Far more programmable than the Intel PHC. I want to understand the
potential benefits — and whether the injector board should work with the i210 Pi HAT or a Timebeat clock."*
Status: exploration. Facts from PePPAR-Fix (consulted 2026-10-05) are marked as theirs; nothing here is measured by us.

## What PePPAR-Fix established (their records)
- The part is the **Renesas 8A34002 ClockMatrix**, on both the Open Time Card (OTC) and the OTC Mini PT; the 8A34xxx family
  shares one register set. Programmed over **I2C from the host** (the access details are board-specific and
  kept private); the register map is Renesas's public programming guide
  for the 8A3xxxx family.
- **Coherence — the deciding property — is YES on the OTC:** the PHC and the ClockMatrix are on one timebase there (how is board wiring, kept private), so the PHC
  that serves time and any comb synthesised by the ClockMatrix share **one timebase by construction**. ⚠ Documented for the
  OTC only; the Mini's wiring differs and is **not** known to do the same — verify per board (Bob holds the private wiring
  notes).
- They use it as a **servo** (DCO frequency writes, hitless, 0.11 fppb resolution, ±244 ppm), never as a frequency
  generator: **no output spectra, no spur or phase-noise measurement exists**, and whether an output-divider change is hitless
  is unknown. A 1 PPS reference forces DPLL bandwidth ≤ 20 mHz (alignment is a one-shot phase snap, not tracking). The chip
  can come up unconfigured (all registers 0xFF) after a physical move.

## Why it could matter (derived, against the i210 limits we measured)
| i210 PEROUT limit | measured cost | ClockMatrix, if its output stage behaves |
|---|---|---|
| edges on an 8 ns tick → sawtooth PM, f_m, M·f_m | −14 kHz comb displacement at 519 MHz; harmonic-fit intercept unusable above VHF | **if** the output is an integer divider off a ~13 GHz VCO, the tick is ~75 ps — the PM order at 519 MHz is M ≈ f_RF·tick ≈ 0.04 instead of ~4, so the sidebands become negligible; **if** a true phase interpolator, none at all |
| realisable set 2^c·5^d; period must divide 1 s | 64/12.8 kHz impossible | near-arbitrary frequency |
| 28.8 MHz = 900 × 32 kHz | dongle crystal harmonics exactly on the comb grid | choose a spacing incommensurate with 28.8 MHz |
| one fixed comb | spurs and comb lines indistinguishable | move the comb and watch which lines move; spacing per observation; two combs as a vernier (speculative) |
| forced 50 % duty, SDP0-slaved δ | the δ saga | specified outputs |

**PePPAR-Fix's sharpening, adopted as the first datasheet question:** is the output edge placed by a **counter in a clocked
domain** or by a **phase interpolator**? A counter gives a finer tick and the same sawtooth disease (`f_m = f_out ·
frac(period/tick)`), worst in the middle regime where it sweeps once across a run and masquerades as drift. The ~75 ps
figure above is the counter case and is still ~100× better than 8 ns; the interpolator case is better still. Fractional-
divider spurs are the other unknown.

## Injector board: generator-agnostic (lead's recommendation)
Design the injector around **SMA inputs for "PPS" and "comb"** with a defined input standard (3.3 V LVCMOS covers the i210
SDP; an LVDS/HCSL receiver or AC coupling as a footprint option for a ClockMatrix output), not a hard-wired pin header.
The same board then takes the i210 Pi HAT, a Timebeat output, or the function generator as a lab reference, permits A/B of
generators without rework, and fits the two PPS IN/OUT comparison pairs. Cost: connectors and an input buffer.

## First experiment, when a Timebeat box is on the bench
Same dongle, same tune, same injector: i210 comb vs ClockMatrix comb. Read line purity (sidebands), the harmonic-fit
intercept at UHF, and the envelope. One capture pair decides whether to design around it.

## Amendment 2026-10-05 — a REGIME change, not a 100× improvement (PePPAR-Fix's framing, our measured model)

PePPAR-Fix pointed out that the i210's failure was never "sidebands present" but **the dominant line not being the
carrier** — the fitter locking onto the wrong order — and that a ~100× finer tick moves that failure out of the band
rather than scaling it. Their numbers used sinusoidal PM (Bessel J₁/J₀). Our edge-truncation PM is a **sawtooth**, whose
order weights are `sinc²(f_RF·tick − M)` — **measured**: it predicts the HF satellites at −21.8 dBc at 9.4 MHz, where
−22 dBc was observed (2026-09-28 sawtooth page). Recomputed with that model (order spacing in cycles, `f_RF·tick`):

| tick | 9.4 MHz | 90 MHz | 519 MHz | dominant order at 519 MHz |
|---|---|---|---|---|
| i210, 8 ns | next order −21.8 dB | **order 1 dominant, next −8.2 dB** | order 4 dominant, next −14.9 dB | **M = 4** — the carrier is gone |
| ClockMatrix, 76.9 ps (if counter off a ~13 GHz VCO) | −62.8 dB | −43.1 dB | **−27.6 dB** | **M = 0** — the carrier dominates |

**Crossover (first order equals the carrier, f_RF·tick = 0.5): 62.5 MHz for the i210, ~6.5 GHz for a 76.9 ps tick.** The
i210 is past it over most of our band, where the dominant order hops with frequency and `adj` — the mechanism behind the
UHF intercept failure. A 76.9 ps counter keeps the carrier dominant to ~6.5 GHz, with a bounded, predictable, subtractable
first-order sideband (−28 dB at UHF) — a qualitatively different thing to design against. The conclusion is PePPAR-Fix's;
the numbers are the measured sawtooth model's (their Bessel figures overstate the sideband — 0.126 amplitude at 519 MHz vs
0.042 here — but agree on the regime). **Load-bearing assumption, theirs to flag and ours to confirm from the datasheet:**
the ~13 GHz VCO and that the output divider runs off it directly; the crossover scales as 1/tick. Interpolator vs counter
remains the first question — the regime argument says how much a counter would cost, not whether to ask.

## Hardware concerns: architecture, BOM, board space, and a PoC sequence (Hardy, 2026-10-07)

Bob, 2026-10-07: *"Our premise in the early hardware design was that the PHC would produce the PPS and comb. But that was
before we understood how the PHC phase modulates our 32 kHz comb."* He asked for this page to be updated with hardware
concerns: rough BOM cost difference and board space. He also proposed using a Timebeat board to generate PPS and the
32 kHz comb first, then the LF comb.

Marks: **[M]** measured here, **[DS]** datasheet or vendor page, **[W]** a web source (listed at the end), **[D]**
derived, **[A]** assumed.

### The architectural question underneath: steer the counter, or steer the oscillator?

**The sawtooth does not come from `adj`.** It comes from **a period that is not a whole number of ticks**: 31,250 ns is
3,906.25 ticks of 8 ns. So it survives even at adj = 0: f_m = 8,000 Hz was measured at adj = 0 on NewHat (GLOSSARY,
f_m) [M]. **Within any practical steering range, steering cannot remove it.** *Amended 2026-10-07 (the lead): there is
exactly one exception, and it is a trap.* The period becomes a whole number of ticks at **adj = +64 ppm**
(31,250 / 8 / (1 + 64 ppm) = 3,906.0). That point is reachable (max_adj is 62,500 ppm; memory
`perout-tick-quantization-design`), but it **is** the `combnull` null and the duty-error discontinuity, recorded as a
**hazard** (GLOSSARY *Comb*: "one hazard, two detectors"). **Do not reach for it as the cheap fix**, for example a TCXO
64 ppm slow so the servo parks there. Only a generator whose edges sit on a much finer grid can, or one whose
period is a whole number of that grid's ticks. That gives three architectures:

| | **A0 — today** | **A1 — integer synthesizer (Si5351C class) beside the i210** | **A2 — ClockMatrix as the node's disciplined oscillator (the OTC architecture)** |
|---|---|---|---|
| what is steered | the PHC **counter** (`adj`, digital) | the PHC counter, as A0 | the **oscillator**: the DCO is steered, and the NIC's 25 MHz is one of its outputs |
| comb / PPS from | i210 PEROUT, 8 ns tick → sawtooth PM | integer MultiSynth division of the VCO. 32 kHz = 640 MHz / (1250·16) is a whole number of VCO periods, so **no sawtooth** [D, `comb-generator-options.md`] | ClockMatrix output dividers. ~77 ps counter tick if counter-based; none if interpolated (the first datasheet question, still open) |
| ⚠ **on the disciplined timebase?** | **yes**, comb and PPS follow `adj` [M] | **NO in the field.** The Si5351 runs off the raw TCXO, not the steered PHC, so its comb is off by ε_XO and its phase walks against the PPS at ~ε_XO (0.5 ppm ⇒ 500 ns/s). The `comb-generator-options.md` experiment was framed on the **lab 10 MHz**, which is GNSS-disciplined; **a field node has no disciplined analog reference unless something like A2 makes one** [D] | **yes**, by construction **on the OTC** (PePPAR-Fix), not verified on the Mini |
| PPS ↔ comb relation | fixed (one counter) | arbitrary per boot; re-aligned by PPS (`comb-generator-options.md`) | from one output bank; phase snap once |
| LF ADC clock | PHC-clocked inherits the sawtooth (`lf-sdr-poc-tests.md` LF-3) | off the PHC timebase, the same timebase problem | a third output, clean, at a freely chosen rate [D] |

**A1½, a SOFTWARE-STEERED Si5351** (the lead, 2026-10-07; untested here, [A]). The Si5351's PLL ratio can be written
finely enough (sub-ppb) for bbgld to slew it after the PHC's applied `adj`, with the ÷N→SDP3 readback
(`hat-and-injector-architecture.md`) closing the phase loop. That is a ts2phc-like loop for the synthesizer, and it
would make A1 frequency-disciplined and phase-monitored without a ClockMatrix. **Risks:**
- update glitches on each ratio write;
- a second servo to tune and to watch;
- and the one this project has already measured the shape of: **a fractional-N ratio manufactures deterministic PM**
  (`comb-generator-options.md`). The steered synthesizer must be run at fractional ratios, which brings back the
  sawtooth's class of artefact at the synthesizer's own tick. **Measure its line purity before relying on it.**

**A1 fails in the field, and this page should say so.** A synthesizer off an undisciplined reference trades the
sawtooth for a timebase error, unless the node runs **design B** (syntonize only; correct the comb against the PPS in
software; `phc-phase-vs-syntonization.md`). That is a legitimate path, but it is a different architecture, not a
drop-in. **A2 is the only option that gives a clean comb ON the disciplined timebase.**

### Rough BOM and board-space deltas against A0, per HAT

| | parts that change | BOM delta / unit | area delta |
|---|---|---|---|
| **A0** (baseline in `hat-and-injector-architecture.md`) | 2–3 × 74LVC1G08 buffers, synchronous divider (2–3 × '161-class counters or a small CPLD) | ~$2–5 [A] | ~60–120 mm² [A] |
| **A1** | + Si5351C (QFN-20, 4 × 4 mm [A]) + a reference buffer | + ~$2–4 [A] | + ~40–60 mm² [A] |
| **A2** | + **8A34002** (**72-VFQFN, 10 × 10 mm, 0.5 mm pitch** [W]), ~20–30 decoupling parts with ferrite-isolated supplies [A], a DCO reference TCXO (the A0 TCXO moves here rather than being added), probably a small config EEPROM or boot-time I²C load by bbgld [A]; **minus** the counter bank (the outputs replace it) | **+ ~$30–55** [A]. A sibling, the 8A34044C, lists at ~$27 [W]; no 8A34002 distributor price found | **+ ~250–400 mm²** [A] for the QFN, the decoupling field and a keep-out |

**What the area costs, against the existing budget** [D]:
- `board-outline-and-enclosure.md` puts one digital board at **2,180 mm² = 46 %** of 85 × 56 mm, where ≤ 48 % is "tight
  but feasible".
- **A2 adds ~5–8 points**, which is 51–54 % at 85 mm, or **48–52 % at 89 mm** (Bob's TimeHAT-form length).
- **So A2 is feasible only at the longer outline, and then only just.** Settle the 85 vs 89 mm question before
  committing.

**Other costs that are not dollars:**
- **Supply.** Renesas sold its timing business to **SiTime; the deal closed 2026-07-01** [W]. ClockMatrix parts continue
  under SiTime. Longevity is probably fine, but "probably" is [A], and it is worth a check before a 10-unit build.
- **Openness (charter: all work open source): PASSES on the chip** (the lead, 2026-10-07, from PePPAR-Fix's records;
  confirmed by caching). The **8A3xxxx Family Programming Guide is public**: v48 is now in doclib as
  `8a3xxxx-family-programming-guide-v48` [DS], and PePPAR-Fix cite v49. Runtime changes need neither Timing Commander nor
  EEPROM reprogramming. Only Timebeat's **board-specific wiring** is private (kept in timelab), and it would not apply to
  our own A2 board.
  - **What the guide shows about the output path [DS]:** each output runs DPLL → a **Fractional Output Divider (FOD,
    "frequency determined by M / N")** → integer output divider(s) → output.
  - So the counter-vs-interpolator question becomes a question about the **FOD's edge placement**. The programming guide
    does not answer it; the datasheet is the next read. An integer output divider downstream of a FOD running at an
    integer ratio would be tick-clean.
- **Configuration risk.** The chip can come up **unconfigured (all registers 0xFF) after a physical move** (PePPAR-Fix).
  A node whose comb and NIC clock both come from it must establish the configuration at every boot, which is RULE 2 at
  the hardware level. While unconfigured, the NIC's 25 MHz is suspect too: a failure mode A0 does not have.
- **Engineering.** One 72-pin mixed-signal part with a loop filter and a supply-isolation scheme, against a few logic
  gates. The prototype run is 10 units, so per-unit dollars matter less than layout effort and bring-up risk.

**Reading [D]:** A2 costs about one Pi 5 accessory per unit and the last few percent of board area. It buys the only
clean comb on the disciplined timebase, plus free choice of frequency for the RF comb, the LF comb and the LF ADC clock.
**This is a decision to make on measurement, not on cost.** That is exactly what Bob's proposed sequence does.

### PoC sequence on a Timebeat board (Bob's proposal, made concrete)

Run it on hardware Bob already has. It needs no board spin. Every step holds `radiolock` on the receiver used, and
sends change notices for anything that alters the RF chain (`CLAUDE.md`).

0. **Choose the unit: the OTC, `otcBob1`** (the lead, 2026-10-07, from PePPAR-Fix's records).
   **`ptBoat` is an OTC Mini PT with DIFFERENT DPLL/CLK wiring. Do not cross-apply results between the two.** Both are
   **PePPAR-Fix hosts**, so any PoC on them is **coordinated through PePPAR-Fix**, not only through Bob, and it is subject
   to their hosts' own state rules. Read its output standard (LVCMOS / LVDS / HCSL) and give the injector input the
   matching option (the generator-agnostic recommendation above). Confirm the register documentation is public (above).
1. **PPS + 32 kHz comb, A/B against the i210.** Configure the second output to 32 kHz (the part spans ~0.5 Hz to 1 GHz
   [W]). Use the same dongle, tune and injector as this page's first experiment. Pre-registered predictions from the
   amendment's sawtooth table:
   - at **519 MHz**: i210 dominant order M = 4, carrier gone; ClockMatrix carrier dominant, first order ≈ −27.6 dB if
     counter-based (76.9 ps), none if interpolated;
   - at **90 MHz**: i210 order 1 dominant, next −8.2 dB; ClockMatrix −43 dB.

   Also read: the harmonic-fit intercept at UHF (unusable on the i210); the even/odd split, giving the ClockMatrix
   output's own δ (record its output standard and drive beside δ, as for the i210 buffer); and the envelope.
   **One capture pair decides whether the HAT is designed around A2.**
2. **Coherence over hours.** On the OTC, run the comb-to-PPS offset (`comb-pulse-offset-monitor.md`) and comb-vs-PHC over
   a multi-hour run with GNSS discipline active. If it holds, the "on the disciplined timebase" row above becomes [M].
3. **Hitless retune.** Change an output divider while capturing. Whether that is hitless is unknown (PePPAR-Fix). It
   decides whether the comb frequency can be moved in service, for example to dodge a carrier.
4. **LF comb, then LF ADC clock.** Add a third output at **6.4 kHz** into the LF PoC's injection path (`lf-sdr-poc-tests.md`
   LF-4.2). Then, optionally, drive the LF ADC's convert pin from a fourth output at a freely chosen rate, giving an
   **arm A without the sawtooth**. With A2, the LF clocking choice in `lf-sdr-poc-tests.md` gains a third arm:
   *PHC-timebase-clocked and tick-clean*. Our epoch rule (the period divides 1 s) still binds the combs. The i210's
   `2^c·5^d, c ≤ 8` set no longer does [D].
5. **Fallback readback.** Whatever generates the comb, the i210 can still **timestamp** the ClockMatrix PPS on an EXTTS
   pin. That gives a hardware readback of the generator with no divider at all [D].

**What happens to the HAT in each outcome:**
- **If step 1 is decisive for A2:** the HAT becomes OTC-like. The ClockMatrix is the disciplined oscillator, feeding the
  i210's 25 MHz plus the PPS, comb, LF comb and ADC-clock outputs. The i210 PEROUTs become a DNP fallback.
- **If not:** A0 as drawn in `hat-and-injector-architecture.md`, with the injector already generator-agnostic. Either way
  the injector board does not change, and that is the reason to keep it generator-agnostic.

**Sources for the [W] marks** (web, 2026-10-07):
- package and frequency range: [lisleapex 8A34002 series](https://www.lisleapex.com/series-8a34002) and the Renesas
  [NLG72 package page](https://www.renesas.com/en/package/nlg72);
- sibling price: [Future Electronics 8A34043/44 listing](https://futureelectronics.com/p/semiconductors--logic--translators/8a34043e-000nbg8-renesas-2187652);
- public TDC manual: [Renesas ClockMatrix TDC manual](https://www.renesas.com/us/en/document/gde/clockmatrix-tdc-manual);
- SiTime acquisition: [SiTime press release](https://www.sitime.com/de-de/company/newsroom/press-release/sitime-acquire-renesas-timing-business)
  and [SiTime 8-K](https://www.sec.gov/Archives/edgar/data/0001451809/000145180926000045/ex992-renesastimingbusines.htm);
- Timebeat TimeCard Mini price, £295 carrier: [Hackster](https://hackster.io/news/timebeat-s-timecard-mini-turns-a-raspberry-pi-cm4-into-a-pci-express-high-precision-time-source-18b89b1732bc.amp).

Prices are single-quantity list figures, and they move.

### The output path, from the 8A34002 datasheet (Hardy, 2026-10-07)

Source: doclib `8a34002-datasheet` (Renesas, 2023-08-13), sections *System APLL*, *Steerable Fractional Output Divider*,
*Integer Output Divider* and *Output Duty Cycle Adjustment*. This answers most of the "counter or interpolator" question
without needing the answer to it.

**Facts [DS]:**
- A **System APLL** runs at **13.4–13.9 GHz** from a 25–54 MHz fundamental-mode crystal (or an LVCMOS/LVPECL source into
  XTAL), present at all times.
- Each **FOD** divides the APLL by `INT + FRAC/2⁴³` to **500 MHz–1 GHz**. FOD *steering* (the DCO) changes that ratio.
  Fractions near 0, ½ or 1 cause integer-boundary spurs. The datasheet's 1 ps "fine phase adjustment" works by changing the
  FOD frequency for a while. **It is not an edge interpolator.**
- Each output then has a **32-bit integer divider** (down to < 0.5 Hz), a **programmable duty** (default 50/50, or N FOD
  cycles high) and coarse phase. There are **4 FODs**, driving 4 dual output stages: 8 differential or 16 LVCMOS outputs,
  with LVCMOS up to 250 MHz.

**What follows [D]:**
1. **Unsteered, the comb can be tick-clean by construction.**
   - Example: an APLL at 13.6 GHz (25 MHz × 544) and a FOD at 640 MHz is a ratio of 21.25 (FRAC = ¼).
   - Then **32 kHz = ÷20,000, a period of exactly 425,000 APLL cycles**. Every comb edge sits at the same phase of the
     FOD's fractional pattern, and **no sawtooth exists**.
   - From the **same FOD**: **1 PPS = ÷640,000,000** (fits 32 bits), the **6.4 kHz LF comb = ÷100,000**, and an LF ADC
     clock at, for example, 640 kHz = ÷1,000.
   - So PPS, RF comb, LF comb and ADC clock are **integer divisions of one FOD**. Their mutual phases are fixed by
     construction, and one phase snap aligns them all to the second.
   - The NIC's 25 MHz needs a second FOD (e.g. 600 MHz ÷24).
2. **Steered, the worst case is bounded by one APLL period, ≈ 72–75 ps.**
   - DCO steering moves FRAC, so the output period is no longer a whole number of APLL cycles. Edges that land on the
     APLL grid then walk a sawtooth whose tick is one APLL period.
   - That is the page's **76.9 ps counter case** (sawtooth table above): carrier dominant to ~6.5 GHz, first order
     ≈ −27.6 dB at 519 MHz.
   - If the FOD's edges are noise-shaped or finer than the APLL grid, it is better than that. Either way, **the bound no
     longer depends on the answer**.
   - ⚠ **The regime where steering is slow, and the sawtooth sweeps once across a run, is the one to watch**
     (PePPAR-Fix's warning). Measure it in PoC step 2.
3. **Duty is specified and settable,** so δ becomes a property of the output buffer we choose, not an SDP0-slaved
   two-state quantity. The δ method still applies, for example to verify the buffer.
4. **BOM correction:** the APLL needs its own 25–54 MHz crystal or XO in addition to the DCO reference, unless one TCXO
   serves as both. **Feeding the APLL from a TCXO** (the datasheet's LVCMOS-to-XTAL interface) makes the node's short-term
   stability that TCXO's: the A0 TCXO moves here, as the table above assumed.

**PoC step 1 now has a sharper pre-registration:** run the ClockMatrix comb **unsteered** (DCO frozen, FRAC chosen as
above), then **steered** at a slow rate. Predicted: unsteered shows no sawtooth sidebands at any tune; steered shows a
first-order sideband no stronger than ≈ −27.6 dB at 519 MHz, at an offset that moves with the applied steering.

### Taking a ClockMatrix output to the injector's inputs: the electrical interface (Hardy, 2026-12-02)

*Asked by the lead, for Bob's question of 12-02: can a Timebeat board give a usable 32 kHz comb and PPS for the London
rooftop node? This section covers the electrical interface only. Caleb designs the measurement. **Written before the
board's own output properties are known** (its connector, signal standard and level into 50 Ω have been asked of
PePPAR-Fix); it is conditional on those three, and uses only the chip's public data sheet and our own injector. Board
wiring stays out of this repository (CLAUDE.md, publishing table). Tags: **[DS]** the 8A34002 data sheet (doclib
`8a34002-datasheet`), **[M]** measured here, **[D]** derived, **[A]** assumed.*

**What our injector expects today.** A **3.3 V LVCMOS** square from the i210's pins: the comb through **13 dB** of pad and
the PPS through **3 dB** (the interim injector's values), into a resistive network; on rev A, a 50 Ω line with a series
resistor at the source, a shunt at each step attenuator's output and 0 to 31.75 dB of attenuation per path
(`rev-a-interface-v1.md`). Every path already has a series capacitor: the comb's high-pass and the PPS's ~100 kHz
high-pass, so **only edges are used, and the PPS's width does not matter to the injector**.

**What the chip can put out [DS].** Each output is either a pair of **LVCMOS** copies, at 1.2 to 3.3 V on that output's
own supply pin, or one **differential** pair with a selectable swing of **410, 600, 750 or 900 mV** and a selectable
common-mode level of 0.9 to 2.3 V. Duty is programmable (50 % by default). Which of these a given board uses is the
board's property, not the chip's.

| the board's output | level against a 3.3 V edge [D] | comb path (13 dB today) | PPS path (3 dB today) | DC block |
|---|---|---|---|---|
| **LVCMOS, 3.3 V** | 0 dB | unchanged | unchanged | the paths' own capacitors serve; check the pad or DSA sees 0 VDC |
| LVCMOS, 2.5 V | −2.4 dB | pad 13 → ~10.5 dB | pad 3 → ~0.5 dB | same |
| LVCMOS, 1.8 V | −5.3 dB | pad 13 → ~7.5 dB | **2.3 dB short with no pad at all** | same |
| differential, one leg used, 900 mV | about −11 dB | pad 13 → ~2 dB | **8 dB short** | **needed**: the leg sits at 0.9–2.3 V |
| differential, one leg used, 410 mV | about −18 dB | **5 dB short with no pad** | **15 dB short** | needed |

- **A 3.3 V or 2.5 V LVCMOS output needs only a pad change.** That is the case to hope for.
- **A 1.8 V or a differential output needs a level restorer for the PPS, and for the comb if the swing is low.** The
  simple one is a **differential-to-3.3 V-CMOS line receiver** (or a fast comparator), which also keeps both legs
  terminated as their standard wants. It puts an active part, its delay and its own edge asymmetry into the path, so its
  δ has to be measured as the i210 buffer's was. A wideband 1:1 transformer (balun) on the pair recovers 6 dB with no
  active part, and may be enough for the comb.
- **On the unused leg:** terminate it as the used one is terminated. An unbalanced load on a differential driver
  changes its edge shape.
- **Source impedance.** The LVCMOS driver's impedance is programmable and in the tens of ohms [DS, its Table 34; value
  not copied here]. A series resistor at the board end bringing the total to ~50 Ω keeps the cable matched, as on rev A.
- **Edges.** A CMOS or differential clock output from this chip is at least as fast as the i210's pin [A], so the comb's
  reach to UHF is not at risk; whether it is *too* strong at VHF/UHF for the present pads is a level measurement at
  first light.
- **Duty and line spacing.** At 50 % duty the comb has odd harmonics only, as the i210's has, so the 64 kHz line
  spacing and every tool built on it carry over for an A/B. A different duty would add even lines: keep 50 % for the
  comparison.

**The injector's generator-agnostic input, for London, would need:** (1) the pad values above, or a step attenuator
with range to spare; (2) a footprint for a line receiver ahead of the PPS path, bypassable by 0 Ω; (3) a DC block on
each input that does not rely on the path's own high-pass; (4) 50 Ω termination options for both legs of a pair. Rev A's
checklist has (1) and (3) for LVCMOS; (2) and (4) are new and would be DNP footprints.

**One output for both the injector's PPS and the two-turn rod coupling? Yes, for the trip [D].** The rod's winding wants
the PPS 50 to 60 dB down ([measured](../measurements/2026-12-02-pps-into-a-rod-by-two-turns.md), I-LF-12). A **resistor of
1 kΩ or more at the tap, at the source end**, takes about 0.2 dB from the main line and presents the rod's cable as a
high impedance, so the cable is not a stub on the PPS line; the rest of the 50 to 60 dB is a pad at the rod end. The
two paths then differ by their cable lengths (about 5 ns per meter [A]), which is recorded, not assumed equal. ~~⚠ An
unterminated wire hung directly on a PPS output is the suspect for a +300 ns shift seen on a neighboring output of a
distribution amplifier (the lead, 2026-11-28, under test), so the resistor goes at the tap, never at the far end.~~ *(Withdrawn 2026-12-02: the steps once blamed on the distribution amplifier were whole 10 MHz cycle slips of the
X310's reference loop from a loose reference connector, not a stub effect; the lead. The resistor at the tap stays, on
general grounds [D]: it keeps the main line matched and the rod's cable from loading it.)* On
the rev A boards the rod coupling gets its own buffered branch.

**The table's row, named from measurement (2026-12-03).** What was measured: **the 10 MHz output on each of two boards
is single-ended and reads alike to 0.4 dB at 10 MHz and its odd harmonics to 150 MHz; other outputs were not measured**
([first-look page](../measurements/2026-12-02-clockmatrix-output-as-a-32khz-comb-first-look.md)). **Its level into 50 Ω
is about +9.6 dBm [D]**, from two inputs on that page: −41.0 dBm at the analyzer (−40.9 dBm on the second board),
through one 30 dB pad and a series capacitor that *behaves as* 15 pF, which is 20.6 dB at 10 MHz against 100 Ω (the
lead's arithmetic). **That figure is only as good as the capacitor's value, which was inferred from the shape of the
harmonics and not read off the part.** A 3.3 V square from a matched 50 Ω source gives +10.4 dBm at its fundamental
[D], so this points to the **first row, within about 1 dB: the i210's pads are the starting point** (comb 13 dB, PPS
3 dB), then equalized by measurement as Caleb's registration says. A DC block is needed. A receiver needs its own pad
on this source: an Airspy R2 railed on it through 30 dB **without the capacitor, at its highest gains (10/10/10)** [M,
the same page]. Which outputs reach which connectors is not established, so the London outcomes above still turn on
that.

~~**What this section cannot say until the board's properties arrive:** which row of the table applies; the connector
and so the cable; and whether a second output is free for a 6.4 kHz LF comb, which the eLoran band would use
(`lf-receiver-buy-not-build.md`).~~

#### What PePPAR-Fix could say of the board, and the bench step it leaves (2026-12-02)

*Relayed by the lead as properties; nothing here is board wiring.*

- **The unit is the OTC, `otcBob1`,** and Bob is present for any change: a bad output configuration can take that host
  off the network.
- **Two external PPS connectors.** Whether they are two independently configurable outputs or one signal fanned out is
  **unknown** until a read-only look, on Bob's go. No other connector can be given a signal by configuration.
- ~~**So the count of independent periodic outputs is one or two, not three.**~~ ~~*Corrected the same day (PePPAR-Fix, through the lead):* **at most two, possibly none**, from their records; it cannot be given as a number until their read-only look, which will also read each usable output's configured signal standard and nominal level.~~ *Corrected again, later the same day, after PePPAR-Fix's read-only look (their earlier answer rested on reads that returned nothing real):* **the output channels are independent, each with its own divider, duty and phase, and three or more can run at once**, all integer divisions of the one source that also makes the PPS. So a comb, a PPS and an LF comb are available together **in the chip's configuration. How many of them reach a connector is not yet known**: that is Bob's eyes on the box. The signal standard of the reachable outputs is their next read. A 6.4 kHz LF comb beside a 32 kHz comb and
  a PPS is **not available from this board as it stands**.
- **Signal standard and level into 50 Ω: not recorded.** They are a bench measurement, below.
- **Frequency:** exactly 32,000 Hz and 1 Hz from one stage by integer division, edges on a grid, 50 % duty achievable in
  principle. The configuration may not persist across a power cycle, so the test is one session.

~~**Consequence for London [D].** The watermark needs a comb **and** a PPS at once.
- **If no output is usable:** the board cannot supply the watermark at all, and the question is closed for this board.
- **If the two connectors are independent:** one carries 32 kHz and the other the PPS, the injector's two inputs are
  fed as today, and the rod's two turns take the PPS through the tap resistor described above. Usable, with no LF comb.
- **If they are one signal:** the board gives a comb or a PPS, not both. It is then **not usable for the London node as
  it stands**. The ways round it are all hardware: a divider of our own that makes the PPS from the comb (÷32,000,
  needing a reset to pick the right edge of the second), or a tap inside the board, which is the board owner's to
  offer. Taking the PPS from another clock while the comb comes from this one is not a way round it, since the two
  must share one timebase.~~

**Consequence for London, restated 2026-12-02 after the read-only look [D].** The watermark needs a comb and a PPS at
once, and the chip can make both and more. What decides it is now **how many outputs reach a connector**:
- **at least two:** usable, comb on one and PPS on the other, the rod's two turns fed from the PPS through the tap
  resistor;
- **a third:** an LF comb as well, which puts **two lines inside the 90–110 kHz eLoran band and one just below it**, where the RF comb puts one (corrected 2026-12-02: this said "three lines across"). **The gain is not the count:** lines 12.5 or 12.8 kHz apart give a group-delay estimate across the band, which one line cannot (the lead);
- **only one:** as the struck text above says for "one signal": not usable as it stands without hardware of our own.

⚠ **CORRECTED 2026-12-03: the prediction in the next paragraph FAILED when measured.** At exactly 32,000 Hz, with the
duty set to the count nearest half, a ClockMatrix output on a Timebeat board showed **no even family**: the edge
displacement is **under 0.15 ns as a bound on one board and under about 0.3 ns on the second**, where this paragraph predicted 0.5 to 1 ns
([2026-12-02-clockmatrix-output-as-a-32khz-comb-first-look.md](../measurements/2026-12-02-clockmatrix-output-as-a-32khz-comb-first-look.md),
Caleb; the detector was then made to fire on a deliberately offset duty). Why an odd division comes out symmetric is
not known. It is a bound, **not shown better than the i210's 212 ps**: a receiver read about 185 ps on one board's
10 MHz output. So **32,000 Hz is usable as far as duty goes**, the alternative frequencies below are not needed for
that reason, and the 79 files with a literal 32 kHz are not forced to change by it. The general statement (an integer
divider's duty is exact only for an even divisor) was sound arithmetic applied to a part that does something finer;
the lesson is that I derived a board's behavior from its data sheet's block diagram.

**The comb's frequency becomes a choice, and 50 % duty depends on it [D].** An output's duty is exactly 50 % only when
its integer divisor is even; with an odd divisor the high and low times differ by one period of the stage being
divided. The edge asymmetry δ, as this project defines it (one edge's displacement from the half-period point), is HALF that
difference: for a stage at 500 MHz to 1 GHz [DS], **0.5 to 1 ns, up to five times the i210's measured 212 ps**. The even-to-odd line ratio is abs(tan(π·δ·f)): at δ = 1 ns the even lines are 10 dB below the
odd at 100 MHz, 3 dB **above** them at 300 MHz and 24 dB above at 519 MHz, against −9 dB at 519 MHz for the i210. So a
comb whose divisor is odd is a different comb at UHF. Whether 32,000 Hz is such a case on a given source is that
source's arithmetic; **31,250 Hz, 40,000 Hz and 25,000 Hz are frequencies we could choose instead** (and **6,250 Hz in place of 6,400 Hz** for an LF comb: 160 µs, odd harmonics at 81.25, 93.75 and 106.25 kHz), and each still
divides one second exactly (32, 25 and 40 µs), as the comb-epoch rule needs. For the injector nothing changes with the
frequency. For the software a great deal does: 79 files under `tools/` and `src/bbg/` contain a literal 32 kHz or
64 kHz, and 38 take the comb frequency as a parameter (a count by pattern on 2026-12-02, not an audit). **A comb at any
frequency but 32 kHz makes the frequency a parameter everywhere, with the line spacing and the harmonic indexing
derived from it.**

**The bench step that comes before any A/B: read the output's standard, swing and edge.** Bob's hands, a scope; I name
the table row from the readings.
1. **Unloaded first:** the output into the scope at 1 MΩ, DC-coupled, a short cable. Read the high and low levels, the
   DC average, the period, the duty, and the 10–90 % rise and fall times (the cable will ring; read the levels on the
   flat parts). A swing near 3.3, 2.5 or 1.8 V from 0 V means LVCMOS at that supply. A swing of a few hundred mV riding
   on 0.9 to 2.3 V means one leg of a differential pair.
2. **Then loaded, through a pad:** the output into a 10 dB (or larger) 50 Ω pad, then the scope at 50 Ω. The pad keeps
   a CMOS driver from being asked for tens of mA into a bare 50 Ω DC load [A: the driver's rated load was not read].
   The loaded swing against the unloaded one gives the source impedance, R_s = R_load × (V_open / V_loaded − 1), with
   R_load the pad's 50 Ω input.
3. **Both connectors, both readings**, and whether the two move together when one is reconfigured, which is the
   independence question answered from outside.
4. If the spectrum analyzer is used instead: a DC block and at least 30 dB of pad ahead of it, since the output carries
   DC and a 3.3 V edge.

Record the scope's bandwidth beside the rise time: a slow scope reports its own rise time.

⚠ **Size nothing from the data sheet's unloaded figures (PePPAR-Fix's warning, 2026-12-02).** The 1.2 to 3.3 V LVCMOS
levels are logic levels into a light load, not a 50 Ω source. Into 50 Ω, expect about half the unloaded swing if the
board has a series resistor sized for a line, and a hard-loaded, degraded edge if it has none. So the table above gives
each standard's level **relative to the i210's pin in the same circumstances**, which the i210's own unmeasured output
impedance already blurs by several dB; the pad for arm B is set from the loaded reading in step 2, never from the
table. The connector type is not in anyone's records either: it is read off the box.
