# QUEUED, PRE-REGISTERED: does NESDR1 beat BBG0 on HF, as its vendor claims?

**Written 2026-09-27, not yet run.** Blocked on two things, both stated below. Pre-registered here
so the predictions exist before the data does.

> ⚠ *Added 2026-10-06 (Caleb's measurement, BBG2/BBG3 page a9cf939):* the Blog-V3-class direct-sampling input is a **high-pass, −3 dB near 6 MHz** — relative to 14 MHz it reads −26.5 dB at 0.5 MHz, −18.2 at 1, −12.3 at 2, −10.5 at 3, −4.1 at 5, −1.7 at 10 (measured on BBG2. ⚠ *Corrected the same day (Caleb): the MF response differs between units of one USB descriptor — BBG1 (a 2026 RTL-SDR Blog unit; BBG2 is a 2022 V3, so unit-to-unit OR a board revision between vintages, unresolved), reads only −6.0 dB at 1 MHz and −14 at 0.5 MHz where BBG2 reads −18 and −26; above 6 MHz they agree within ~1 dB. So neither curve may be carried onto BBG0 — BBG1's, its 2026 matched pair, is the better guess but still a guess; BBG0 and NESDR1 each need their own 10-minute noise-chain run.* This line first said "BBG0 is the same model and likely shares it"). So a NESDR1 advantage concentrated at MF and low HF — like the 09-27 ADC-liveness reading, 114/93 LSB on NESDR1 against 20/23 on BBG0 at MF — may be **a difference in input filters, not in sensitivity or SNR**. Before scoring the vendor claim, measure both boards' input response with the same noise source and compare at matched frequency. And any level compared ACROSS HF frequencies on one direct-sampling dongle (WWV 5 vs 10 vs 15, AM vs HF, the comb envelope) carries this curve.

## Why this test exists

`GLOSSARY.md` asserted until today that a stock NooElec *"has neither branch wired … cannot do HF
at all."* **That was false**, and false in the direction that explains a defect away as a design
limit. The vendor's product page (doclib `nesdr-smart-sdr`, cached before today and unread against
our own data until Bob asked for it) says:

> *"HF reception below 25MHz is accomplished with direct sampling"* · *"frequency range is expanded
> all the way down to 100kHz"* · *"compared with RTL-SDR v3, **HF SNR is improved by up to 15dB**"*

BBG0 **is** an RTL-SDR Blog V3. So the vendor's claim is a direct, falsifiable prediction about
these two specific units.

## PRE-REGISTERED PREDICTIONS

| | prediction | what it would mean |
|---|---|---|
| **Vendor correct** | NESDR1 ≥ BBG0 on the comb at the same HF tune, up to +15 dB better | the record's "cannot do HF" was simply wrong and nothing is broken |
| **Parity** | within ±3 dB | vendor marketing is optimistic; no fault |
| **NESDR1 ≥10 dB WORSE** | contradicts the vendor by more than the claim's own margin | that unit's HF path is degraded — worth knowing before it deploys |
| **NESDR1 stuck** (1–2 ADC codes) | see the confound below — **this does NOT by itself mean faulty** | |

## ⚠ THE CONFOUND THAT ALMOST FOOLED ME, AND THE CONTROL THAT SETTLED IT

I was ready to call NESDR1's direct path **faulty** because at 5 and 6.432 MHz it returns
`rms = peak = envelope median = 0.00555` — ±0.5 LSB on every sample, identical on `direct=1` and
`direct=2`. "No working receiver produces that."

**Then the control refuted me.** BBG0's I branch is *known unwired* (measured +1.29 dB against a
+3.00 between-bins control, `docs/design/lo-free-hf-timestamping.md`), and swept 0.5–14 MHz it reads
**1 distinct ADC code, 0.71 LSB rms, peak 0.0055 — bit-identical to NESDR1's "dead" numbers, at
every frequency.**

**So a dead constant is exactly what UNWIRED looks like.** The signature cannot separate "unwired"
from "faulty", and my fault claim was unsupported. `nh_adcsweep.py` says `INCONCLUSIVE` rather than
implying a fault when its control reads near-constant — which is the branch that actually ran.

**What still distinguishes them is the FREQUENCY DEPENDENCE, not the signature.** An unwired pin is
uniformly stuck at every tune (BBG0 I: 1 code at 0.5 *and* 14 MHz). NESDR1's I branch is **alive at
1.0 MHz** (3.23 LSB at 992 kHz; `rms` 0.024 in its own overnight records) and stuck above. A
connected-then-cut-off pattern is not an unwired pin. **That transition, if the sweep confirms it, is
the evidence — not the dead reading itself.**

## Blockers, and what each one blocks

1. **The comb is absent** — NewHat's watermark branch has lost ~10 dB at VHF/UHF and now everything
   at HF too (`2026-09-27-the-uhf-vhf-comb-null-is-newhats-chain.md`). No comb, no shared reference
   signal. **Needs the connector reseat first.**
2. **The two dongles are on DIFFERENT legs with DIFFERENT whips** (72 cm → BBG0, 14.4 cm → NESDR1).
   A raw comparison across them conflates receiver with leg, which is the same error that made this
   morning's UHF pair uninterpretable. **A receiver comparison requires a common feed.**

## Protocol, once unblocked — one cable move, sequential on ONE leg

The cheapest rigorous form. Both receivers see the *same* pad, combiner, split and comb:

1. Reseat the watermark branch; confirm the comb is back on BBG0 at 6.432 MHz (expect ≈ +9.5 dB,
   its value earlier on 2026-09-27).
2. Measure **BBG0** on that leg: `nh_grid.py --serial BBG0 --direct 2`, 2.048 MS/s, median of 5,
   driven-to-driven toggle (SDP1 32 kHz ↔ 1 Hz, **never** released to `func=NONE`).
3. **Bob moves one cable**: the same leg now feeds NESDR1.
4. Measure **NESDR1** on that same leg: `--serial NESDR1 --direct 1`.
5. Record the cable move as a condition, and re-measure BBG0 afterwards (**A–B–A**) so a drift or a
   handling change cannot masquerade as a receiver difference — this harness has already changed
   state twice under handling today.

**Gate before scoring either arm:** the operating-point check must say LIVE (≥8 distinct ADC codes).
A stuck stream scores a confident nothing, and its reproducibility is *caused* by the stuckness —
tight brackets are not evidence of a valid measurement.

## Conditions to record

Tune 6.432 MHz (= 32 kHz × 201, odd, a populated line). 2.048 MS/s. Comb pad **10 dB** — not the
13 dB the older documents say (Bob, 2026-09-27; third record-vs-bench pad disagreement in four
days). Both pins driven throughout. Whip lengths as claims. Dongle **serials**, never indices —
they have swapped twice today.
