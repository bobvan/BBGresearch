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

## ADDENDUM, 2026-09-27 ~21:20Z — after reassembly for transport, the comb is absent at HF TOO

Bob powered NewHat down, reassembled it for transport to FoB1, and brought it back up. All
peripherals present (BBG0, NESDR1 by serial, ZED-F9T, same i210 `001b21f04ae4`), the morning's host
fix survived its first reboot (`usbfs_memory_mb` 1000 via `tmpfiles.d`, DVB modules absent), pins
re-established to `SDP0=[2 0] SDP1=[2 1]`.

**But the comb no longer reaches BBG0 at 6.432 MHz either.** Six measurements, `direct=2`, 2.048 MS/s,
median of 5, identical to the +9.50 dB result earlier the same day:

| predecessor state the run inherited | `establish()` called | comb |
|---|---|---|
| clean | yes | +2.74 dB |
| SDP0 released, SDP1 armed | **no** | +2.88 dB |
| SDP0 released, SDP1 armed | yes | +2.98 dB |
| comb armed at 8 kHz | yes | +3.30 dB |
| comb on SDP0 instead of SDP1 | yes | +2.60 dB |
| all pins NONE | yes | +2.98 dB |

**Spread 0.70 dB across every arm.** This morning, same everything, the established state read
**+9.50 dB**. So ~7 dB went away across a power-down and reassembly, and the only band that still
worked is now dead too.

**This is corroboration for the connector hypothesis, not a new mystery.** §"Where the deficit is"
proposed a marginal connection in the **watermark branch** — near-transparent at 6 MHz, badly lossy
at 519 MHz — as the cause of the ~10 dB VHF/UHF shortfall. A marginal connection is exactly what
handling converts into an open one. Predicted by that hypothesis, though not proof of it.

**Bench action, before it travels:** the SDP1 → 10 dB pad → combiner → split → whip-combiner path.
The pins are armed and confirmed, so this is downstream of the header again.

## ⚠ AND THE TEST THAT PRODUCED THAT TABLE REFUSED TO CERTIFY ITSELF — which is the point

Those six arms are a **predecessor-state invariance** test, the falsification test written into
RULE 2: vary what the previous user left, and require the result not to move. It reported:

```
INVARIANCE  (established arms agree within 3 dB): PASS
FIRED       (violation arm differs by >= 2 dB):   FAIL -- test is VACUOUS
```

**The invariance passed and the test declared itself worthless anyway.** Every arm agreed because
the comb is absent, so the measurement is blind to predecessor state and agreement is guaranteed for
a reason that has nothing to do with the rule.

The arm that saved it was included deliberately: one run **violates** RULE 2 (hostile predecessor, no
`establish()`) and **must** come out different. It came out −0.10 dB away. Without it the run would
have reported *"INVARIANCE PASS — RULE 2 verified"* from a dead bench, which is the same defect shape
as every error retracted today: a reporting path that cannot tell whether the measuring path saw
anything.

**The generalisation, and it is stronger than "add a control":** an invariance or
agreement-shaped test is satisfied by a measurement that is blind to the thing it varies, so it is
**exactly the class of test that cannot fail for the wrong reason unless you build in an arm that
must fail.** A contradiction is self-announcing; an agreement is not
(`degeneracies-that-present-as-agreement`). RULE 2's own validation is agreement-shaped, so it needs
its violation arm permanently, not as a one-off check.

**Status of RULE 2's validation: NOT YET DEMONSTRATED.** It is landed in CLAUDE.md on Bob's
instruction and its mechanism has a green selftest, but the predecessor-invariance test has not been
run on a bench where the comb is present. It must be re-run once the watermark branch is fixed;
until then nothing here shows the rule doing its job in the RF.

## ADDENDUM 2, 2026-09-28 ~03:40Z — the connector hypothesis now has a transition in BOTH directions

The first addendum recorded the comb going absent at HF after Bob's reassembly. Bob then
**torqued every SMA connector** with a torque wrench as travel prep. Survey's overnight
captures, scored independently of anything here (fraction of recorded top-10 peaks within
±2 kHz of an **odd** multiple of 32 kHz; chance = 6.25 %), put the comb back:

| when | evidence | comb at HF |
|---|---|---|
| 2026-09-27 04:01:29Z (run0) | 70–100 % on-grid, 17–50 dB over median | **present** |
| 2026-09-27 06:15:48–11:29:25Z (run1) | same | **present** |
| 2026-09-27 12:04:04–12:05:37Z (run2) | same | **present** |
| — *Bob reassembles NewHat for transport* — | | |
| 2026-09-27 ~21:20Z | six driven→driven arms, +2.60 to +3.30 dB, spread 0.70 | **ABSENT** |
| — *Bob torques every SMA connector* — | | |
| …–2026-09-28 01:31:37Z (run3) | on-grid | **present** |
| 2026-09-28 02:41:28Z on (run4/run5) | 92–100 % on-grid at 2.5–10 MHz | **present** |

**The two records do not overlap and therefore do not conflict.** There is no survey capture
between 12:05:37Z and ~01:31Z; a search for files written in 20:30–22:30Z returns only this
agent's own scripts. The absence is real, it is bracketed by presence on both sides, and the
only known interventions in the two gaps are a reassembly and a torque.

**So the reseat IS credited.** An earlier message from this agent said it was not — that was
correct about the morning's twelve-cell sweep (killed by the released-to-`func=NONE` artefact)
and wrongly extended to this addendum, which is driven→driven and survives. A hypothesis that
predicted *"handling converts a marginal connection into an open one"* now also has the repair
direction, which is much stronger than the one-way improvement it was nearly reduced to.

### ⚠ Therefore the six tuner-path nulls measure a chain state that NO LONGER EXISTS

The nulls at 88.032 / 90.080 / 519.209 MHz stand as measurements — driven→driven, tuner path,
untouched by the branch error. But they were taken in the **pre-torque** chain, the same state
that was about to read +2.74 dB at HF. The torque demonstrably changed that chain. So:

**Status of the VHF/UHF null: measured 2026-09-27 pre-torque; the chain has since changed;
re-measurement required. Neither confirmed nor withdrawn.**

This also retires the "~10 dB frequency-dependent loss in the watermark branch" as a *current*
open problem — it may simply have been the marginal connector at its frequency-dependent worst,
in which case the deficit, the pad question and the frequency dependence all close together.

**Re-measure FIRST when the dongles free**, before the pad step: a pad step in a chain that has
just been repaired confounds the repair with the level, which is the same mistake the original
plan made and that Bob's choice of FM avoided.

### Filesystem note: the stale clock left Sep-14 mtimes

`run3`'s earliest file is stamped **2026-09-14 21:23:24Z**, written while the system clock was
13 d 4 h 7 m 55 s behind. Adding that offset gives 2026-09-28 01:31:19Z, matching run3's last
mtime to 18 s — so **run3 straddles the clock step and its mtimes are not monotonic.** Anything
that sorts or windows NewHat files by mtime across that boundary will mis-order them. See
`2026-09-27-newhat-phc-is-13-days-stale-and-undisciplined.md`.
