# RULE 1 before NewHat travels: comb AND PPS proven from the RF on both legs, detect-only — and the DC-tuned clip check finds NESDR1's Q branch railed 52 % by its own 3 dB comb pad

**2026-09-30 22:0xZ, FoB0 (NewHat indoors).** *Lead, at Caleb's request — capture is the lead's to
initiate. Confidence: **measured**. Raw retained: `~/rule1proof_raw/` on NewHat (98 MB, 6 s, BBG0
6.432 MHz, with `meta.json`); reductions in `~/rule1proof.json` and `~/dcclip.json`.*

## Why this run exists, and why it is DETECT-ONLY

`bbg-startup` armed both PEROUTs at cold boot #3 with `--align`, and its own log says *"RULE 1:
prove from the RF separately"* — because pin state is **driver** state and a dump prints `2 1` over
a dead pin. A node must not be declared travel-ready on a readback.

**This tool never arms, releases or writes a pin.** It reads `/sys/class/ptp/ptp0/pins/*` before and
after and reports whether they changed (they did not, on all three runs). That is deliberate: hours
earlier the same evening a proof attempt called `require_signals.establish()`, which releases and
re-arms, and moved both PEROUT epochs by an unknown amount (Caleb, declared). **A proof is a reading
tool.** Both statistics were therefore chosen to be decisive from an **absolute** reading, so no
toggle was needed and no epoch moved:

| statistic | why an absolute reading decides it | gate |
|---|---|---|
| `comb_grid_db` — on-grid vs mid-grid, carriers notched, **median** over fold rows | its own synthetic controls: noise +3.58, ONE 60 dB carrier and NO comb +4.41, 8 carriers no comb +2.28, real comb +23.86 | `COMB_MIN_DB` 8.0 |
| `pps_parity_db` — odd-vs-even split of the 1 Hz family (Caleb) | a **waveform** signature of the 50 % square SDP0 is stuck emitting (the i210 returns EOPNOTSUPP for `PTP_PEROUT_DUTY_CYCLE`); nothing that merely lifts the envelope floor can fake it, and it puts mains at harmonic 60, outside the window. Toggled reference at 10 MHz: **armed +47.2, disarmed +1.1** | square if > 3.0 |

6 s per capture: `PPS_SPLIT_MIN_SECS` is 5.0 and **3 s gives no discrimination at all** (armed +5.9
vs disarmed +5.6). All four shared tools on the host (`require_signals`, `rtldirect`, `radiolock`,
`radios.json`) were md5-matched against `main` before running — the three-versions-no-arbiter hazard.

## Conditions

| | |
|---|---|
| host | NewHat indoors at FoB0, cold boot #3 completed unattended (unit started at boot, gate passed 62 s, PHC stepped to +36.999934 s, handed to the servo); DS3231 now the system clock |
| pins | SDP0 `2 0` (1 Hz), SDP1 `2 1` (32 kHz) throughout; SDP2/3 `0 0`. **Epoch:** armed by `bbg-startup` at boot, re-armed ~21:49Z by `establish()` — so the epoch is the 21:49Z one, and any epoch recorded earlier is stale |
| chain | **Bob's words, 2026-09-30:** *"SDP1 now goes into a resistive splitter. One leg of that goes into a 20 dB pad, then into a resistive combiner with the VHF whip into BBG0. The other leg goes into a 3 dB pad, then into a resistive combiner with the UHF whip into NESDR1."* → **BBG0 = L leg, 20 dB comb pad, 72 cm VHF whip; NESDR1 = U leg, 3 dB comb pad, 14.4 cm UHF whip** |
| ⚠ the PPS path | **UNRECORDED in this rebuild.** Bob's description mentions only SDP1, and the rebuild's own measurement page has zero hits for `SDP0`/`PPS` (Caleb checked before answering). The old 09-26 chain fed SDP0 through a 3 dB pad into the combiner; that chain was dismantled |
| receivers | both `direct=2` (the wired Q branch on both boards), 2.048 MS/s (rate/32 kHz = 64, an exact fold), no gain control in direct sampling |
| locks | lead held `comb` + `rtl-BBG0` + `rtl-NESDR1` for all three runs; all released, all FREE afterwards, both dongles verified to reopen cleanly for run7 |

## Result 1 — the watermark is in the RF on BOTH legs: 8 of 8 verdicts PRESENT

| receiver | tune | `comb_grid_db` | verdict | `pps_parity_db` | shape | `pps_sigma` *(sanity only)* | ADC peak | clip at tune |
|---|---|---|---|---|---|---|---|---|
| BBG0 (L, 20 dB) | 10.000 MHz | **+23.21 dB** | PRESENT | **+29.59 dB** | 50 % square | 6.2 | 0.213 | 0 |
| BBG0 (L, 20 dB) | 6.432 MHz | **+32.63 dB** | PRESENT | **+35.06 dB** | 50 % square | 14.3 | 0.280 | 0 |
| NESDR1 (U, 3 dB) | 10.000 MHz | **+29.92 dB** | PRESENT | **+21.78 dB** | 50 % square | 5.3 | 0.250 | 0 |
| NESDR1 (U, 3 dB) | 6.432 MHz | **+37.02 dB** | PRESENT | **+14.40 dB** | 50 % square | 5.8 | 0.264 | 0 |

**The comb half of RULE 1 is closed for both legs at HF.** Every score is 15–33 dB above the 8.0 dB
gate and 19–33 dB above the +4.41 dB ceiling that one 60 dB carrier with no comb produces through
this estimator, so these are detections, not presence-only illusions.

**Caleb's pre-registered ordering prediction passed.** From the pad values alone he predicted
NESDR1's comb score would be the higher of the two at HF: measured **+6.7 dB at 10 MHz and +4.4 dB at
6.432 MHz**, NESDR1 higher on both tunes. ⚠ **The magnitude is not a pad check and must not be read
as one:** `comb_grid_db` is a *contrast* between two medians within one capture, capped by the comb's
own pedestal (GLOSSARY, `discriminant`), not a level — so a 17 dB pad difference appearing as 4–7 dB
of contrast difference is expected, and says nothing about whether the pads are the values claimed.
**A pad value in the record is still unverified by default; stepping it is the only check.**

## Result 2 — the unrecorded PPS path, answered in the one direction that is interpretable

The PPS is **present on both receivers**, at +14.4 to +35.1 dB of parity split against a disarmed
reference of +1.1 dB. This matters because of an asymmetry worth naming: Caleb's point that *a
PPS-ABSENT verdict would have been uninterpretable* (it could be topology) is right — but a
PPS-PRESENT verdict at 13–34 dB above the disarmed reading, on a statistic that responds to the
**shape** of a 50 % square and places mains outside its window, **is** interpretable. **SDP0 is
emitting and its square reaches both receivers' converters.** That is exactly what RULE 1 asks:
the reference is in the signal the receiver digitises.

⚠ **It does NOT establish the cable topology, and must not be quoted as doing so.** Radiated and
conducted leakage from the injector is a *measured* path on this bench (`2026-09-17-injector-radiated-leakage.md`),
and the two legs are joined through a resistive splitter, so a pulse on one leg couples to the other.
Present-on-both is consistent with SDP0 cabled to one combiner, to both, or to neither with coupling
doing the work. **The wiring question stays open and is Bob's to answer;** the measurement only
forecloses "SDP0 is dead or disconnected from everything".

### ✅ ANSWERED 2026-09-30 22:2xZ — Bob's topology, via Caleb and Survey (`run7/AMENDMENT-1.txt`)

**BBG0's L leg carries the comb PLUS a CABLED, UNPADDED PPS. NESDR1's U leg is comb-only by design.** So NESDR1's
+21.78 / +14.40 dB parity split **is coupling through the shared resistive splitter** — the possibility hedged above, now
confirmed as the stated topology rather than left as one of three.

Two consequences, and one note on why the hedge was load-bearing:

- **The hedge was the difference between a record that is right and one that asserts a cable that does not exist.** Reported
  without it, "PPS present on both legs" would have entered the record as a PPS feed on the U leg; the measurement never
  supported that, only "the square reaches both converters". Presence-on-a-receiver and presence-on-a-leg are different
  claims whenever the legs are joined — and a resistive splitter always joins them.
- **LEVEL BUDGET: the PPS is now UNPADDED where the old chain had 3 dB** (Survey). Every pre-rebuild PPS level figure
  therefore **understates this chain by ~3 dB on the L leg**, and `injector-level-budget`'s PPS numbers need that correction
  applied or re-measurement before they are quoted against this build.
- **Measured, and worth recording because it is the opposite of what the standing warning predicts:** the unpadded PPS did
  **not** overload BBG0 — tuned to DC it reads rms 0.082 with **0.000 %** of samples above even 0.90, while NESDR1's padded
  comb leg rails at 52 %. The standing caution is that a 3V3 square through only 6 dB puts +4…+11 dBm at a dongle, so an
  unpadded 1 Hz square not overloading anything wants an explanation; the plausible one is that the input network rejects
  a 1 Hz square's flat portions and passes only its edges, leaving little power. **That mechanism is NOT established here**
  (`dongle-input-impedance` is the place to settle it) — the measurement is the datum, the reason is a hypothesis.

## Result 3 — ⚠ the DC-tuned clip check: NESDR1's Q branch is RAILED 52 % OF THE TIME by its own 3 dB comb pad

Tuned to **DC**, `direct=2`, 1 s and re-confirmed at 0.5 s in a second process:

| receiver | ADC peak \|x\| | rms | samples \|I\| > 0.98 | samples \|Q\| > 0.98 | \|Q\| > 0.90 |
|---|---|---|---|---|---|
| BBG0 (L, 20 dB pad) | 1.208 / 1.217 | 0.082 | 0.000 % | **0.000 %** | 0.000 % |
| NESDR1 (U, 3 dB pad) | 1.012 / 1.003 | **0.780** | 0.000 % | **52.07 % / 52.23 %** | 54.34 % |

**The same NESDR1 captures that report ADC peak 0.25 and clip 0.000 % at 6.432 and 10 MHz are taken
through a converter whose Q branch is at full scale more than half the time.** This is the standing
rule demonstrated on our own hardware, on the chain we are about to ship: *a clip gate at the
measurement tune is blind to a low-frequency overload* — the square wave's clipping flat top is
low-frequency content, out of band at any offset tune, and the clip is upstream of the DDC, which
then reports honestly on an already-destroyed signal. It was previously measured on the LFRX
(3.03 % at DC vs 0.0000 % at 6.25 MHz); it is now measured on an RTL-SDR at **52 %**.

BBG0's envelope peak of 1.21 with **zero** samples above 0.90 is not a clip: `|x|` is the I/Q vector
sum, so it exceeds 1.0 with both components near 0.85. Its rms of 0.082 against NESDR1's 0.780 is
the 17 dB pad difference doing its job.

**What this invalidates, and what survives.** Presence survives: hard limiting preserves the
frequency structure of a strong signal — the lesson from NESDR1's one-bit floating-input leak, where
frequencies were usable and amplitudes were not — so Result 1's *verdicts* stand on both receivers.
**Every NESDR1 amplitude, ratio, level and sideband figure taken in direct sampling on the U leg does
not**, including this page's own `comb_grid_db` and `pps_parity_db` numbers for NESDR1, which are
reported as detections and not as levels. Hard limiting also generates intermodulation, so any
*structure* found in NESDR1's direct-sampling spectra needs a clipping-free repeat before it means
anything.

**Deployment consequence, before NewHat travels:** the U leg's 3 dB comb pad overloads NESDR1's
direct-sampling input. The fix is physical — more attenuation on the U leg's comb, or an HF/AM-BCB
high-pass in that leg — and it is cheap now and impossible at FoB1. If the U leg is intended for
UHF only (it carries the 14.4 cm whip), the alternative is to **stop capturing LF/MF/HF on NESDR1**
and record that as the design, because Survey's run6/run7 plan captures direct-sampling rows on both
dongles and those rows are currently railed.

## Result 4 — `pps_sigma` now has a recorded failure in BOTH directions, on real data

On the four captures above `pps_sigma` read **5.3, 5.8, 6.2 and 14.3** — *every one below its own
`PPS_MIN_SIGMA` bar of 15.0* — while the parity split proved the pulse present at +14.4 to +35.1 dB
on the same samples. Had tonight's travel-readiness gate been `pps_sigma`, **it would have declared
the PPS absent on a node where it is unambiguously present**, and the node would have been held or
re-wired for nothing.

The statistic already had a recorded **false positive** (an OFF arm reading 26.0 σ with the generator
disarmed, which is why Caleb replaced it). It now has a recorded **false negative** at the same bar.
A statistic that fails in both directions at its own threshold is not a gate at any threshold —
`pps_parity_db` is the gate, and `pps_sigma` is kept only because the 91.9 σ detection and the
60-of-60-pulses result were measured with it and a record is not invalidated by a better statistic.

## What is NOT proven by this run

- **The comb at VHF/UHF.** These were direct-sampling HF tunes. The U leg carries the UHF whip and
  its comb at 519 MHz is untested tonight (Caleb's item, ~15 min with the bench up).
- ~~The PPS cable path (Result 2)~~ — **answered, see Result 2's amendment:** cabled and unpadded to BBG0, absent by design
  on NESDR1's leg.
- **The pad values as levels** (Result 1) — stepping only.
- **Anything about NESDR1's direct-sampling levels** (Result 3).
