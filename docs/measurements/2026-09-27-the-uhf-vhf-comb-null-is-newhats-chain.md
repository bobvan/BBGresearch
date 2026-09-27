# The comb is missing on NewHat above ~24 MHz — and it is the chain, not rolloff, not the tuner, not the dongles

**2026-09-27, NewHat, FoB0.** Bob's test, and it refuted my hypothesis. **Confidence: measured**,
except the closing mechanism, marked assumed.

## The result

Comb 32 kHz toggled against **SDP1 driven at 1 Hz** — never released, so every comparison is against
a defined condition. 2.048 MS/s, median of 3–5 per arm, gain stated, liveness gated on distinct ADC
codes. Comb pad **10 dB** (not the 13 dB the record said; see `newhat-measurement-host`).

| tune | receive path | n = f/32 kHz | BBG0 delta | NESDR1 delta |
|---|---|---|---|---|
| 992 kHz | direct sampling | 31 | **+5.96 / +6.13** | path stuck, untestable |
| 6.432 MHz | direct sampling | 201 | **+8.63** | path stuck, untestable |
| 88.032 MHz | tuner | 2,751 | +0.49 / +0.58 | −1.47 / −1.05 |
| 90.080 MHz | tuner | 2,815 | +0.69 / −0.13 | +0.23 / −0.86 |
| 519.209 MHz | tuner | 16,225 | +0.94 / +0.13 | −2.10 / −1.70 |

Six tuner-path nulls, two dongles, three frequencies spanning 88–519 MHz. Every capture alive
(114–187 distinct ADC codes, 18–69 LSB rms, clip ≤ 1.5e-6) and every antenna proven in the same
capture by a **+42 dB ATSC pilot** at UHF.

## ⚠ A PRE-REGISTERED PREDICTION OF MINE, AND IT FAILED

I proposed the UHF null was **1/n harmonic rolloff** of the 32 kHz square wave, and registered the
test before running it: 519 MHz → n ≈ 16,225 against 88 MHz → n = 2,751 is a ratio of 5.90, i.e.
**+15.4 dB more comb per line at FM**, so *"delta +8 to +16 dB if rolloff explains it; under +3 dB
refutes it."*

**Measured +0.49 dB. Refuted.** And the detections themselves say so independently: the comb is
comfortably present at n = 31 *and* n = 201, a factor of 6.5 — 16 dB of 1/n — so 1/n was never the
binding constraint in the range where it works.

Credit where it belongs: Bob chose FM because it is an order of magnitude below UHF, which is
exactly the lever that separates a rolloff from a threshold. My own next step had been a pad change,
which would have confounded level with cause.

## The confound this creates, and the record that breaks it

On an RTL-SDR, direct sampling works below ~14 MHz and the tuner above ~24 MHz. **There is no
frequency at which both paths work**, so "it is the tuner path" and "it is frequency above ~24 MHz"
cannot be separated on this receiver. Every detection here is direct sampling and every null is
through the tuner — a perfect confound by construction.

**The record separates them.** On 2026-09-26, on MadHat, *these same two dongles, through the tuner,
at 521 MHz* ([full record](2026-09-26-watermark-on-two-dongles-and-uhf.md)):

| unit | OFF / OFF | ON | delta | bracket drift |
|---|---|---|---|---|
| BBG0 | +1.85 / +1.97 | +21.01 | **+19.04 dB** | 0.13 |
| NESDR1 | +1.88 / +2.15 | +21.28 | **+19.13 dB** | 0.27 |

So the comb reaches UHF through a tuner on this exact hardware, measured 24 hours earlier. **The
null is not the physics, not the receive path, and not the dongles.**

## Where the deficit is, and how much of it is unexplained

| | 2026-09-26 MadHat | 2026-09-27 NewHat |
|---|---|---|
| watermark stages | one resistive split | **combiner + 2-way split + per-leg whip combiner** |
| comb pad | 13 dB | **10 dB** |
| antenna | directional TV | 72 cm / 14.4 cm whips |
| UHF comb delta | **+19.04 dB** | **+0.94 dB** |

Budget: two extra resistive stages cost ~12 dB, 3 dB less pad returns 3, so **+19.04 − 9 ≈ +10 dB
expected**. Measured +0.94. **About 10 dB is unaccounted for.**

**And it is frequency-dependent, because the identical chain delivers +8.63 dB at 6.432 MHz.**

**It localises to the watermark branch specifically.** The ATSC pilot reads **+42.52 dB** today
against **+46.25 dB** yesterday — only 3.7 dB down, fully explained by a whip versus a directional
antenna. The antenna branch traverses the *same* per-leg combiner and is healthy. So the antenna side
of that combiner is fine and the watermark side is ~10 dB short at UHF while fine at HF.

**Mechanism: assumed, not measured.** A marginal connector or reflection in the watermark branch
behaves exactly this way — near-transparent at 6 MHz, badly lossy at 519 MHz. Plain cable loss does
not fit (RG-174 needs ~11 m to lose 10 dB at 500 MHz). Not established; the two cheap tests below
separate it from a level problem.

## Two next tests, pre-registered

1. **Reseat the watermark branch's connectors** — the two stages NewHat adds over yesterday's chain.
   Free, and if it recovers the 10 dB the pad question disappears and the pad stays available as MF
   headroom.
2. **Step the pad** (10 dB → 0) and re-measure 88.032 MHz. **If level-limited: delta +0.5 → ≈ +10.5
   dB, i.e. ≥ +8 dB. If it stays under +3 dB it is not a level problem and no pad will fix it.**
   ⚠ And demand the level move ~10 dB for 10 dB of pad — a pad value in this record has disagreed
   with the bench three times in four days.

## What this means for NESDR1, which ships today

NESDR1's direct-sampling path is **stuck** above ~1 MHz (every sample at ±0.5 LSB, identical on both
branches), so MF/HF is unavailable to it. Its only working path is the tuner, and the comb is absent
there. **As fitted there is no band in which NESDR1's watermark can be verified** — not a broken leg,
but a configuration with no overlap between where the receiver works and where the comb is strong
enough. BBG0 is unaffected and carries the watermark at MF and HF.

## Conditions

NewHat, PHC `001b21f04ae4`, `ts2phc` disabled, `eth1` DOWN. BBG0 (Blog V3) 72 cm whip; NESDR1
(NooElec SMArt v5) 14.4 cm whip — both antenna strings are **claims**, unverified by any agent. Comb
pad 10 dB, PPS pad 3 dB, resistive throughout. SDP0 driven at 1 Hz throughout every test; SDP1
toggled 32 kHz ↔ 1 Hz, **never released to `func=NONE`** (releasing it is what produced this
morning's retracted false negatives). Tunes are odd multiples of 32 kHz so they land on populated
lines. `tools/` from `main`; scripts `nh_fm.py`, `nh_uhf.py`, `nh_grid.py` under `/home/bob`.
