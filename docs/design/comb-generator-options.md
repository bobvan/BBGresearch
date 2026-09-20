# Generating the comb: free PHC, cheap clockgen, or a disciplined synthesizer

**2026-09-20.** Bob asked what a clock generator would buy over the free i210 PEROUT comb, and
specifically about the Si5351 and about the Renesas ClockMatrix part Timebeat uses. Confidence:
the i210 numbers are **measured**; the Si5351 divider chains are **derived** (arithmetic, below);
the ClockMatrix capabilities are **assumed** pending confirmation from PePPAR-Fix.

## First, the right way to state the problem

The i210 comb's defect is *not* that its edges are noisy. It is that they are wrong
**deterministically**. SYSTIM advances in 8 ns ticks, a 31250 ns period is 3906.25 ticks, and the
edge walks a one-tick sawtooth — so every comb harmonic carries discrete phase-modulation
sidebands at ±4395 Hz, 2.31 ns rms
(`docs/measurements/2026-09-18-comb-phase-modulation-4.4kHz.md`).

> **2.31 ns rms of *random* jitter would be harmless. 2.31 ns rms of *sawtooth* is not.**
> Random jitter raises a noise pedestal around each line; a deterministic sawtooth puts a
> **discrete competitor** beside it. The measured sideband/carrier ratio climbs 0.23 → 2.79 from
> 30 to 90 MHz, so above ~62 MHz the sideband is the stronger line and the fitter locks onto it.

That is why this matters more than its size suggests, and it is the criterion any replacement
should be judged on: **does it convert deterministic phase modulation into random jitter?** A
generator only 25× quieter still wins outright if its residual is stochastic.

## What a generator does NOT buy: frequency freedom

Two rules bound the comb frequency, and only one is the i210's fault.

| rule | origin | relaxed by a clockgen? |
|---|---|---|
| half-period an integer ns | i210 PEROUT programming model | **yes** |
| period divides one second | *our* epoch requirement — it is what pins `comb−pps` at zero and makes a fringe intercept a path delay | **no** |

Keeping the epoch property, the realisable set goes from `2^c·5^d, c ≤ 8` to `c ≤ 9`. Between
5 and 300 kHz that is **two new frequencies: 12.8 kHz and 64 kHz** — and 12.8 kHz was measured to
fail outright (`2026-09-18-comb-density-12k8-vs-32k.md`: clock sd 1791 ppm vs 0.0015; sidebands
wrap at narrow spacing — *go higher, never denser*).

So the frequency-choice gain is **64 kHz, one frequency**. It is the best one:

| | AM lost | NOAA lost | FM lost | WWV lost | worst ATSC pilot |
|---|---|---|---|---|---|
| 32 kHz (today) | 7 | 162.400 | 0 | 20 MHz | 5441 Hz |
| **64 kHz** | **4** | **none** | 0 | **none** | 5441 Hz |

Strictly better, and unreachable today only because 15625 ns is odd. But that is a handful of
carriers, not a reason to respin a board.

## Si5351 — the phase-lock objection is right, and it is not the whole story

**It cannot phase-lock to a 1 PPS.** There is no PPS input and no phase detector; Si5351C takes a
*reference clock* on CLKIN (10–100 MHz), not a pulse. Bob's reading is correct on that point.

**But it does not need to, for frequency.** Fed the lab 10 MHz — which the PPS is already coherent
with — the comb is frequency-exact by construction, with no steering loop and no quantisation,
*provided the whole chain is integer*. Fractional-N is the thing to avoid: a fractional divider
shifts edges between integer ratios and manufactures exactly the deterministic PM we are trying to
escape. Searching integer-only chains (PLL feedback 15–90, VCO 600–900 MHz, even-integer
MultiSynth, R a power of two):

| reference | 32 kHz | 64 kHz | 160 kHz |
|---|---|---|---|
| 25 MHz XTAL (Si5351A/B) | ✗ fractional required | ✗ | ✓ VCO 800, MS 1250, R 4 |
| 27 MHz XTAL | ✗ | ✗ | ✓ VCO 864, MS 1350, R 4 |
| **lab 10 MHz via CLKIN (Si5351C)** | **✓ VCO 640 (×64), MS 1250, R 16** | **✓ VCO 640, MS 1250, R 8** | ✓ |

**The crystal variants cannot make our comb frequencies cleanly; driven from the lab 10 MHz, the
Si5351C can.** That single fact is what makes a $1 part worth an experiment.

**What it still costs.** Phase is arbitrary at power-up and after any PLL soft reset, so the comb
epoch becomes an *unknown constant per boot* instead of structurally zero. That is survivable —
the co-injected PPS exists precisely to resolve comb ambiguity, and 31.25 µs against a 581 ns PPS
is 54σ — but it degrades the self-classifying `comb−pps` diagnostic from an absolute test to a
test against a per-boot calibrated value. *Partial mitigation:* generate the PPS from the same
Si5351, and comb-vs-pulse is deterministic again even if the pair floats against the PHC. (The
`CLKx_PHOFF` register gives ~Tvco/4 ≈ 0.39 ns phase steps at a 640 MHz VCO — **check AN619 for the
integer-mode restriction before relying on it**.)

Two caveats to size: 10 MHz sits at the bottom of the CLKIN range and a ×64 multiplication adds
36 dB to the reference's in-band phase noise; and comb phase noise is multiplied again by the
harmonic number at RF (n ≈ 16000 at 518 MHz), which is plausibly what sets the measured ~0.9 s
comb coherence limit.

## ClockMatrix (the Timebeat part) — solves it properly, at the wrong tier for a leaf node

A ClockMatrix DPLL can take a 1 PPS as an input reference and emit phase-aligned outputs at
arbitrary frequencies, in hardware, with no software loop — which is exactly the requirement.
Exact part, PPS-input capability, and output phase-step resolution are **assumed**; asked of
PePPAR-Fix, who have the programming guide in doclib.

**⚠ The question that decides the "just use Timebeat hardware" idea:** on an OCP-Time-Card-style
board, are the programmable periodic outputs generated by the **synthesizer** or by the card's
**FPGA signal generators**? An FPGA generator clocked at e.g. 200 MHz reintroduces a 5 ns tick —
the same disease, 1.6× finer. If the comb comes off the synthesizer it is clean; if it comes off
the FPGA it buys us almost nothing. This must be answered before any hardware is borrowed.

## Recommendation — tier it the way the receivers are already tiered

Bob's own framing for the X310 applies unchanged: *a calibration instrument is too expensive to
site with every BBG clock*. The same is true of a ClockMatrix board.

1. **Leaf nodes keep the free PHC comb.** Its artefact is fully deterministic and has a
   closed-form model with no free parameters — `f_m = f_comb · frac(per_ns / (8(1+adj)))`,
   predicted from ts2phc's own reported correction to **0.06 Hz**. A defect this well characterised
   is a candidate for *correction in software*, not replacement in silicon.
2. **One clean-comb reference instrument** (ClockMatrix-class, or borrowed Timebeat/OCP hardware)
   to measure the leaf comb's artefact against known truth and validate that correction.
3. **Do the $10 experiment first.** An Si5351C breakout on the lab 10 MHz, integer chain, 32 kHz,
   injected alongside the existing PHC comb and A/B'd in the same capture. It answers the design
   question before any board spin: *how much of our VHF/UHF absolute-frequency error is the 8 ns
   tick, and how much is something else?*

**A falsifiable prediction to hang on that experiment:** if the Si5351 comb's coherence extends
past the measured ~0.9 s limit, that limit is the PHC's own noise and a better generator buys
integration time as well as accuracy. If it does not move, the limit is the path, and the only
thing a generator buys is the sideband problem — worth knowing either way.

## The decision criterion, if only one thing is remembered

**Do BBG nodes need absolute comb-referenced frequency above 62 MHz, or only differential?**
Differential results are unaffected — both arms share the comb and the fitter, so the PM cancels,
and that is on the record. If nodes only ever work differentially, the free PHC comb is adequate
and a generator earns its cost on 64 kHz's four AM carriers alone. If the ladder must *carry
absolute calibration up* to VHF/UHF at a node, the 8 ns tick is what stands in the way.
