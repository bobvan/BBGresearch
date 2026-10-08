# LF SDR proof-of-concept tests — proposal

**Hardy, 2026-10-07.** Assignment 4 of `docs/charter/agents/hardy.md`. **A proposal only: nothing here has been run, and
every test that touches hardware needs the lead's scheduling, `radiolock`, and change notices.**

The **LF SDR** is the board-level LF front end on the injector board (Bob, 2026-10-07): an untuned transimpedance
amplifier (TIA) on a ferrite loopstick, feeding a dual simultaneous-sampling ADC **clocked from the PHC**. Today that is
`comb-divider-chain-and-adc-clock.md`'s plan: SDP at 800 kHz, the same edge divided by 25 to make the 32 kHz comb. It is
not a separate receiver product.

These tests de-risk that design **with breakouts, eval boards and hand-built front ends, before the injector board is
laid out**. That is the same move the bench-prototype clocks made before any PCB. They copy the method that made the
clock PoCs trustworthy:
- an external truth instrument;
- a 50 Ω load or dummy loop first;
- known sources second, off-air last;
- pre-registered predictions;
- RULE 2's predecessor-state invariance;
- the operating point recorded beside every capture.

Confidence marks: **[M]** measured (in the record), **[D]** derived, **[A]** assumed.

> ⚠ *2026-10-08 (Bob): buy, don't build.* The LF SDR is to be a **bought** receiver fed by our loopstick TIA plus the
> injected 6.4 kHz comb and PPS, so LF-1 to LF-3 (a self-built ADC's contiguity and clocking) no longer apply as written.
> LF-4 and LF-5 carry over. See `lf-receiver-buy-not-build.md`.

## The central question — clock the ADC from the PHC, or free-run it and inject a comb? (Bob, 2026-10-07)

Bob's starting assumption was that the LF SDR **needs no comb**: the ADC is clocked from the PHC and has a fixed
conversion latency, so sample index maps to UTC by construction. He asked for arguments either way, and suggested the
alternative: **a 6.4 kHz comb, with the ADC clock free-running.** This page now treats that choice as **the thing the LF
PoC settles**, with two arms.

| | **Arm A — PHC-clocked, no comb** | **Arm B — free-running ADC clock + 6.4 kHz comb + PPS** |
|---|---|---|
| what fixes sample→UTC | the clock itself: the sample grid IS the PHC | the watermark, recovered from the samples, as the RTL-SDRs already do |
| ADC conversion latency | fixed and small for a SAR (sample at the convert edge) [A, class] | same, but no longer load-bearing: the comb measures it |
| **analog front-end delay** (loop, TIA, anti-alias filter) | **uncalibrated in situ** — must be stable by design; LF-4.3 bounds its tempco once, on the bench | **calibrated continuously**, drift included, because the comb passes through the same front end |
| sample-clock edges | carry the 8 ns PEROUT sawtooth; regime-dependent 3 / 4 ns latency and a ≈2.8 ns pk-pk phase-dependent term at adj = 0 (LF-3) | a clean crystal or TCXO; no sawtooth |
| sample-rate choices | locked to `2^c·5^d, c ≤ 8`, and to a divider legal for the comb | free — choose one whose harmonics avoid the AM raster (800 / 1600 kHz land on it) |
| PHC faults | a PHC step or igb reset **stops the ADC clock** (loud, but the LF arm goes dark with the PHC) | the LF capture survives; the comb shows the PHC fault the way it does on the dongles |
| ADC part | needs an **independent convert-start pin** (CNV/CONVST); ⚠ the ADS8353 has none (CS starts the frame) and tops out at **600 kSPS**, so it cannot be PHC-clocked at 800 kHz [DS] | any dual simultaneous-sampling converter, including CS-framed SARs and, plausibly, a 384 kHz audio-class ΔΣ (fixed digital-filter delay, measured by the comb) [A] |
| what it costs | nothing extra in the LF path | a comb + PPS injection network into the TIA summing node; comb lines occupy the band (6.4 kHz odd lines nearest the targets: 57.6 / 70.4 kHz around WWVB's 60 and DCF77's 77.5 (83.2 above), 96 / 108.8 around 100 kHz — **≥ 2.4 kHz clear of each** [D]); ~21 lines in 30–300 kHz for the harmonic fit; PPS needed to resolve the 156.25 µs comb ambiguity |
| self-check | **none in service** — a front-end change is invisible; *a safeguard that cannot fire* | continuous: the comb is the check |

**Hardy's recommendation [D]: arm B is the default, and arm A has to earn its way in.** Three reasons:
1. B is the architecture the bench already validates. The free-running dongles plus the watermark is the project's
   core method (charter: *"receivers with no timebase can timestamp signals they did not generate"*).
2. B calibrates the delay that actually drifts. That is the analog front end, which the ADC's fixed latency says
   nothing about.
3. A's in-service blindness is the failure shape this project has paid for most often: an instrument that keeps
   returning plausible numbers after its premise has changed.

What would make A win: LF-4.3 shows the front-end delay moves ≪ 1 ns over the enclosure's temperature range, **and**
the LF rung's role stays a ~100 ns bootstrap, where neither A's sawtooth terms nor an uncalibrated front end matter.

**Board consequence, cheap either way:** the injector board carries **both** options, a CNV source select (PHC SDP or
local oscillator, 0 Ω) and a DNP comb/PPS injection resistor into each TIA summing node. Then the PoC result changes a
BOM, not a layout.

**How the tests below change:**
- LF-1 runs in **both** arms: contiguity is needed either way.
- LF-2 and LF-3 apply to **arm A only**.
- LF-4.2 (inject the watermark) **is** arm B.
- LF-5 runs both arms side by side on one rod and one truth instrument. **That is the deciding comparison.**
- Q1's "800 kS/s" applies to arm A. Arm B's rate is free.

## What the design must prove, mapped to tests

| # | design question | test |
|---|---|---|
| Q1 | Can a Pi 5 capture two channels at 800 kS/s **contiguously** for ≥ 4 s, every time? (the open item in `comb-divider-chain-and-adc-clock.md` §4) | LF-1 |
| Q2 | Is the ADC's sample grid really the PHC's — does it follow steering, and survive what kills PEROUTs? | LF-2 |
| Q3 | What does the 8 ns PEROUT tick do to an ADC **clocked** by it, not just to a comb? | LF-3 |
| Q4 | Is the untuned TIA's delay small and stable enough (≲ 1 ns per 10 °C) for a timing rung? | LF-4 |
| Q5 | How does the watermark reach the LF chain so it can be calibrated, and is a 32 kHz comb dense enough in-band? | LF-4 |
| Q6 | Off air, does it hold a carrier phase against truth? | LF-5 |
| Q7 | Does the 800 kHz ADC clock leak into the SoOP receivers? | LF-6 |

## LF-0 — prerequisites, two of them Bob's

1. **The truth instrument. ⚠ The X310 LFRX is not installed.** Bob swapped it for a BasicRX on 2026-10-07 at ~22:15Z.
   Caleb probed slot B at 22:20Z and found `Basic RX (0x6301)` (`2026-10-07-x310-basicrx-characterization.md`).
   - The BasicRX passes **1–250 MHz** (that page, from Ettus's description). It has been measured here only from
     **1.25 MHz up** [M], and it is transformer-coupled, so **at 60–100 kHz it is out of its specified band** [A].
   - Two ways forward:
     - **(a) Bob reinstalls the LFRX** for the LF campaign. It is DC–30 MHz, characterized here, and absolute-level
       anchored to ±0.4 dB at 10 MHz (`2026-10-07-absolute-level-anchor-fluke-generator-lfrx.md`). **This is the
       recommendation**, and a requirement Bob would have to act on.
     - **(b)** Caleb runs a 15-minute check of the BasicRX at 60 / 100 kHz. The JDS8000 sine goes through pads into
       input A, and the conversion is compared against the BasicRX's 1.25 MHz figure. Only a measured conversion within
       a few dB, with a flat phase, would let the BasicRX serve.
   - The X310 is GNSSDO+-referenced and PPS-timestamped, which is what makes it truth. A TICC remains the truth for
     *edge* timing (LF-2).
2. **The PHC host must be in ad-hoc mode** (charter `rules.md`). LF-2 and LF-3 steer `adj` deliberately, which bbgld
   must not be doing at the same time.
   - The production NIC is the **i210**. So prefer an i210 host that the lead can take out of daemon mode for the
     campaign.
   - On the lab host TimeHat's i226 (it carries a Time Appliances TimeHAT), the 8 ns tick behavior is **[A]** until shown equal.
3. **Parts to buy, Bob's call:**
   - an ADS8353-class dual simultaneous-sampling SAR eval board or breakout. The real part wants AVDD 4.5–5.5 V and
     DVDD 1.65–5.5 V; see `hardware-record-review.md` for why the existing schematic's symbol is wrong.
   - two low-noise op amps (OPA1656-class) on a proto board, with **split or VCM-referenced supplies** (the existing
     schematic's ground-referenced single supply clips a bipolar loop current).
   - **three** ferrite rods per `lf-loopstick-guide.md` ("buy three rods, not two").
   - a ~7 mH inductor with a series resistor as a **dummy loop**, so the front end can be baselined without the antenna.

## LF-1 — contiguous capture (Q1). Needs no RF and no truth instrument

- **Setup.** ADC breakout on the Pi 5. CNV comes from an SDP PEROUT at 800 kHz: per_ns 1250, which is realizable, since
  2^c·5^d with c ≤ 8. Read over SPI with DMA. Channel B receives SDP0's 1 PPS through a pad.
- **Self-test, no instrument needed.** Every PPS edge must land at the **same sample index mod 800,000**, record after
  record. A lost or duplicated sample moves that index by an integer and cannot hide. This is the LF version of "a
  capture must prove its own contiguity".
- **Pre-registered pass.** 100 consecutive 4 s records with zero index slips while the host runs its normal load (the
  dongle captures, bbgad-class work, disk writes). A slip rate, not a mean throughput, is the result.
- **Fallback recorded beforehand.** If 800 kS/s cannot pass, the fallback is 400 kS/s with a 16 kHz comb, which changes
  the bench-validated comb frequency. So this test gates the whole frequency plan and runs **first**.

## LF-2 — the sample grid is the PHC's (Q2)

- **Steering.** Step `adj` by ±10 ppm while capturing SDP1's comb, padded, on channel A. Because the comb and CNV ride
  the same counter, **the comb lines must stay bin-exact** (zero apparent frequency change) while the PHC's offset
  against the GNSSDO+ PPS on SDP2 EXTTS moves at 10 µs/s. This repeats the 2026-09-08 scope result
  (`adc-clock-and-comb.md`) with the ADC in the loop.
- **Kill cases, all with a prediction.**
  - A PHC **step** stops a frequency-mode PEROUT dead [M] (`bbgld-phc-discipline-lessons.md`). For the LF SDR that means
    **the ADC clock stops**. Predicted: LF-1's index check or a DMA timeout fires — loud.
  - An **igb reset** zeroes TSAUXC [M]. Predicted: the same, loud.
  - **Pass condition:** for each kill case, the capture code reports the failure. It must never return a short or
    stale record as if it were good. Construct each case deliberately ("make the safeguard fire once").
- **Edge truth.** Use the TICC on the CNV pin against the GNSSDO+ PPS. Record per-edge error and compare with the model
  `e_k = (−k·h) mod 8(1+adj)`.

## LF-3 — what the 8 ns tick does to a PHC-clocked ADC (Q3)

This is the question the existing pages did not ask. `comb-divider-chain-and-adc-clock.md` showed a divider passes the
PEROUT sawtooth through to the **comb**. **The ADC is clocked by the same sawtooth**, so every LF sample is taken up to
8 ns late, by a deterministic pattern.

**Derived by simulation** (scratch, ideal 8 ns tick; a 1 s capture; phase of a pure tone recovered by DFT against the
nominal grid):

| ADC clock | adj | 60 kHz tone | 100 kHz tone |
|---|---|---|---|
| 800 kHz (per_ns 1250, **not** tick-clean) | 0 | +3.00 ns constant | +3.00 ns mean, **2.8 ns pk-pk depending on the carrier's phase** |
| 800 kHz | 1 ppm, 27.7 ppm | +4.00 ns constant | +4.00 ns constant |
| 625 kHz (per_ns 1600, tick-clean) | 0 | 0.00 | 0.00 |
| 625 kHz | 1 ppm, 27.7 ppm | +4.00 ns constant | +4.00 ns constant |

**Reading [D]:**
1. **Away from adj = 0, the sawtooth averages to a constant ~half-tick latency (4 ns)** that is common to every channel
   and to the comb. A constant is absorbed by calibration. Harmless.
2. **At adj = 0, the 800 kHz grid freezes into a period-4 pattern** (1250 mod 8 = 2, so the edge errors run 0, 6, 4, 2 ns).
   - Its images at ±fs/4 put **100 kHz = fs/8 back onto itself**, giving an error that depends on the carrier's phase
     relative to the pattern.
     *Amended 2026-10-07 (the lead's independent simulation, 72 carrier phases): the excursion is **2.82 ns pk-pk**.
     My 8-phase table under-sampled it at ~2.0 ns. Carry 2.8, [D] until LF-3 measures it.*
   - **eLoran's carrier is UTC-locked, so that phase is FIXED**, and the error becomes a **constant, unobservable bias of
     up to ±1.4 ns**. That is the f_sb lesson again: *the tempting design (zero offset) is the one whose error cannot be
     seen.*
   - 800 kHz = 2⁵·5⁵ fails the comb page's own null-safe criterion (a ≥ 7) when the criterion is applied to the **ADC
     clock** rather than the comb.
3. **Why this matters now: the HAT review recommends a TCXO**, and a TCXO near nominal parks `adj` near 0. The i210
   bare crystal's ~+28 ppm correction is what protects the bench today.
   - The magnitude (≲ 1.4 ns) is small against the LF rung's ~100 ns bootstrap role. So this is **a design note, not a
     blocker**.
   - The lever is the same as for the SDR clock: **park the PHC oscillator a known few ppm off nominal**, or choose a
     null-safe ADC rate.
4. **A second effect: the CONSTANT latency itself depends on the regime** (the lead, 2026-10-07; visible in the table
   above but not stated). It is **3.00 ns at adj = 0** (the mean of the frozen 0/2/4/6 pattern) and **4.00 ns away from it**
   (a uniform walk, 0.002 ns pk-pk). So **a latency calibration taken in one regime is wrong by 1 ns in the other.**
   Parking the oscillator a known few ppm off nominal removes the phase-dependent bias **and** pins the latency to one
   regime, which strengthens the lever in item 3.
5. **The simulation idealizes the tick and the PHC's time frame** (it takes the tick as 8(1+adj) ns of PHC time). The
   test is what settles it.

**The test.** Sweep `adj` across −2…+2 ppm in 0.1 ppm steps with a GNSS-locked 100 kHz tone and a 60 kHz tone injected
(the JDS8000 is not reference-locked, so use the LFRX's view of the same tone as the phase reference). Predicted: the
recovered phase is flat at a constant offset except within the slow-beat band around adj = 0, where a carrier-phase-
dependent excursion of ≈ 2.8 ns pk-pk appears at 100 kHz and none at 60 kHz, **and the constant latency steps from ~4 to
~3 ns** (checked on the 60 kHz tone, which has no phase-dependent part). **A null result at 100 kHz falsifies the
derivation**, and is worth writing up either way.

## LF-4 — the untuned TIA and its calibration path (Q4, Q5)

1. **Terminator-first.** Use the dummy loop (7 mH plus R), then an open input. Record floor vs frequency, 10–300 kHz,
   at each gain.
2. **Known source: put the watermark INTO the LF chain.**
   - Inject through a resistor into the TIA's summing node, so a known current enters where the loop current does. Today's
     schematic has **no comb or PPS path into the LF chain at all** (`hardware-record-review.md`, stale item 5).
   - ⚠ **A 32 kHz comb is sparse here** [D]: its populated odd lines in 30–150 kHz are **only 32 and 96 kHz** (spacing
     64 kHz). That is too few to map a group delay across WWVB/DCF77/eLoran.
   - **Candidate:** a second divider tap from the same 800 kHz edge, **÷125 → 6.4 kHz** (populated lines every 12.8 kHz).
     It is legal on both of the divider page's rules (N = 5³ has no factor of 2; 6.4 kHz = 2⁸·5², so a = 8 ≥ 7 is
     null-safe).
   - Test both against the LFRX.
3. **Group delay, and its temperature coefficient.** Measure delay vs frequency 40–120 kHz through the TIA, then warm
   the front end by 10–20 °C (heat gun or a box; log the temperature at the op amps). Target [D], from the loopstick
   guide's Q = 1 row: **< 1 ns of delay change per 10 °C**. A resonated design would show ~100× more.
4. **Clip check tuned to DC**, separately (CLAUDE.md). A strong MF/AM station through an untuned loopstick is a
   low-frequency overload hazard for a 16-bit converter too.

## LF-5 — off air (Q6). Chicago has one target

- **There is no eLoran in the US**: the Chicago-area receivers read no Loran [M], consistent with the 2010 shutdown
  (`2026-09-03-international-lf-and-dvbt-reconnaissance.md`).
- **DCF77 and MSF from Chicago are unmeasured** [A]; they are likely too weak at these ranges.
- **WWVB at 60 kHz is the target.** It is **BPSK-modulated, which suppresses the CW carrier**, so its carrier phase needs
  the known BPSK sequence stripped first [M, that page]. Survey's NESDR1 "+10.2 dB WWVB" reading on a whip
  (`2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`) was never confirmed as a detection, and whips are ~10⁻⁴ λ
  here.
- **Method: one rod, split two ways.** Feed one rod's TIA output to both the LF SDR ADC and the LFRX, so the receiver
  difference is isolated from propagation. Run 24 h to cover the day/night terminator transitions, where WWVB's skywave
  moves.
- **Pre-registered pass:** the receiver-difference phase holds **within 5 ns rms over 24 h** [D target, against the
  20 ns budget].
- **Separately record the absolute WWVB phase** for Survey's ledger. That is a survey result, not a receiver test.

## LF-6 — coexistence (Q7)

The 800 kHz ADC clock and its harmonics fall at **800 and 1600 kHz, on the 10 kHz AM raster** [D]. 800 kHz is also the
comb's own n = 25 odd line, so a leak there merely adds to an existing line. **1600 kHz is an EVEN comb harmonic** (n = 50),
which is what the δ/even-odd work measures. A leak there contaminates that measurement.

**Test:** capture the SoOP dongle's MF path with the ADC clock on, then off (toggling driven→driven, never via NONE).
Require the 800/1600 kHz change to be below the dongle's floor. This sets the shielding requirement between the LF
section and the RF lines on the injector board.

## Order, and what each test unblocks

LF-1 gates the frequency plan → LF-2 proves the architecture → LF-3 sets the oscillator-parking rule → LF-4 sets the
TIA and injection design → LF-5 is the end-to-end proof → LF-6 sets the layout keep-out. LF-1, LF-2 and LF-4.1 need no
truth instrument and can start as soon as parts arrive. LF-3, LF-4.2–3 and LF-5 need the LFRX back, or the BasicRX
cleared by LF-0(b).

## For Bob

- Reinstall the LFRX for the LF campaign, or approve the BasicRX check.
- Approve the parts list in LF-0.3.
- Choose the ad-hoc PHC host. i210 is preferred, because the tick result must transfer to production.
