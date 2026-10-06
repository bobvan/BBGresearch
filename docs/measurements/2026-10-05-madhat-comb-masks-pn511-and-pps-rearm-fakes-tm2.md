# MadHat, 2026-10-05: the injected comb masks PN511 at UHF, and re-arming the PPS fakes a TIM-TM2 sample

> **AMENDED AGAIN 2026-10-05 ~22:10Z: the feed change is identified (Bob, relayed by Survey).** After run11 ended (12:00Z
> 10-04) and before BBG3's first light (01:58Z 10-05), the FoB0 TV antenna on MadHat's feed was moved **INDOORS, with a
> shorter feedline, aimed at a window with dense trees outside**. BBG3's run12 null and today's NANO1 null were both taken
> on that feed. The ~10 dB loss is consistent with the move. Its split between window and foliage is unmeasured (assumed:
> foliage costs several dB at UHF; a low-E pane could cost 20–30 dB). So **"BBG3 is weak at UHF" is not supported**: BBG3
> was never measured on run11's feed.
>
> **AMENDED 2026-10-05 22:00Z, the same day (Survey's check against run11).** The headline is narrower than the title.
> **run11 had the comb ON too** (NANO1, "the TV antenna", same recorded pads) and gave **14–17σ at 100 % of fields** on
> ch19/23/24/25/33/34/35, **ch33 included**. So the comb alone cannot explain today's null. Today's ATSC level with the
> comb at 1 Hz is ADC peak **0.29 at 40.2 dB** gain. run11 read **0.13–0.29 at 29.7 dB with the comb on**. That puts
> today's feed **roughly 10 dB weaker against an unchanged comb** (derived, ±3 dB: peak, mixed signals, cross-gain).
> The supportable claim names its configuration: *on MadHat's current UHF feed, at gain 40.2, the comb removes the field
> sync on ch24.* **The feed is the suspect.** Bob moved BBG3 and then NANO1 onto "the UHF TV antenna", and nobody recorded
> whether that is run11's feed. The A/B itself stands.

**Confidence:** measured (both A/B results). The NewHat attribution in §3 is a **candidate**, not established.

## Conditions

- **Host:** MadHat (FoB0), i210 PHC disciplined by bbgld from its own X20P (kp 0.704 / ki 0.256), code `deploy/2026-10-05n`
  (dev checkout).
- **Receiver:** NANO1, a NooElec NESDR Nano 3 (R820T2, 0.5 ppm TCXO), in tuner mode. Bob swapped it in for BBG3 at
  21:15:07Z. Same port, same TV-antenna feed through the injector.
- **Watermark:** SDP1 32 kHz comb and SDP0 1 Hz PPS. Proven from the RF on NANO1 by bbgad@watermark at 21:25Z: comb
  +46.4 dB at 162.55 MHz and +45.2 dB at 300 MHz. PPS parity +18.7 / +16.3 dB, which resolves on NANO1 and never did on
  BBG3. SDP2 = EXTTS ch0, the GNSSDO+ PPS for bbgad@extts.
- **Capture:** 2.048 MS/s, 4,096,000 samples (2 s) per segment. ATSC tunes come from `nightscan.plan`, with the LO
  0.5 MHz above the pilot, so the window runs −0.52 to +1.52 MHz pilot-relative. Gain 40.2 dB on ATSC.
- **Detector:** Survey's `pn511_core.reference/correlate/score` and the arm's own `process()`. Field sync counts above
  8σ (detection significance).

## 1 · NANO1 in an R1 session: the epoch works, PN511 does not (21:27Z)

Each session ran epoch, then the ATSC channel, then epoch again, as one `read_async` session. The epoch tune was
30.048 MHz (an odd harmonic, n = 939, in tuner mode). It sits below the 62.5 MHz sawtooth crossover, because NANO1 has
no HF path.

| | ch19 | ch24 | ch33 | ch34 |
|---|---|---|---|---|
| epoch lines (each end) | 25 / 25 | 25 / 25 | 25 / 25 | 25 / 25 |
| epoch closure over 2 retunes | −2083 ns | −1967 ns | −1964 ns | −1997 ns |
| pilot SNR | 40.3 dB | 48.9 dB | 44.7 dB | 33.5 dB |
| field sync > 8σ | 0 / 82 | 0 / 82 | 0 / 83 | 0 / 82 |
| best | 7.7σ | 7.4σ | 7.4σ | 6.6σ |

- **The closure repeats to about ±60 ns,** against ±5 ns on BBG3's HF direct-sampling epoch. The epoch segments ran
  at **ADC peak 0.91** at gain 29.7 dB, which is too hot. Retake at lower gain before reading the spread as the
  tuner's.
- **A measured pilot changes nothing.** The pilots sat +103 to +251 Hz off nominal, and scoring against the measured
  pilot gives the same σ to 0.1. Survey's scorer and the arm agree, so the arm's processing is not the cause.
- **Notching the lines helps only slightly.** Zeroing bins more than 20 dB over a median-filtered floor lifts ch24 to
  9.7σ with 6 fields, and the others to 8.3–9.0σ with 1 field. The UHF comb is a sideband forest at this n (dominant
  order M ≈ 4), not a set of lines, so a line notch cannot remove it.

Against run11 (NANO1, this antenna, 14–17σ on these four channels, no UHF comb in the path then) this is a loss of
roughly 7–10σ.

## 2 · Driven-to-driven comb A/B (21:31Z): the comb accounts for part of the loss on ch24

The sequence was B-A-B. SDP1 ran at 32 kHz, then 1 Hz (driven, never NONE), then 32 kHz again. SDP0 PPS stayed at
1 Hz throughout. `establish()` set both pins each time and left SDP2's EXTTS alone. NANO1 and MadHat's `comb` lock were
held.

| arm | ch24 | ch33 | ADC peak (ch24 / ch33) |
|---|---|---|---|
| B1, comb 32 kHz | 9.2σ, **2 / 82** | 7.9σ, 0 / 83 | 0.51 / 0.36 |
| A, comb 1 Hz | 10.8σ, **17 / 82** | 6.6σ, 0 / 83 | 0.29 / 0.25 |
| B2, comb 32 kHz | 8.4σ, **2 / 83** | 7.3σ, 0 / 83 | 0.50 / 0.35 |

- **On ch24 the comb is what removes the field sync.** Fields go 2, then 17, then 2. The comb also takes **~40 % of
  the ADC peak** at this gain.
- **ch33 stays undetected with the comb off,** and ch24 with the comb off is still under run11's 14–17σ. So a second
  cause remains. Candidates are the antenna or feed since run11, the 0.5 MHz LO placement, and gain.
- **Design consequence (derived).** At UHF the watermark consumes the same ADC headroom and correlation floor the SoOP
  observable needs. An injector level set to prove the comb is not automatically a level that leaves PN511 usable.
  This is the "within vs between" level rule in CLAUDE.md, met by a SoOP rather than an AM carrier. bbgad@pn511 is
  **not deployed** on MadHat until this is resolved.
- **The comb epoch on MadHat moved three times** (21:31:04, 21:31:19 and 21:31:34Z). It ended at 32 kHz / 1 Hz, proven
  from the RF at 21:35Z: comb +47.1 / +45.1 dB, PPS parity +19.1 / +15.9 dB.

## 3 · Re-arming SDP0 fakes a TIM-TM2 sample, and bbgld's new gate caught it

On MadHat the u-blox EXTINT timestamps the PHC's own SDP0 PPS. In bbgld's dense log:

| time (Z) | EXTINT phase | what |
|---|---|---|
| 21:31:03 | 0 ns | normal |
| **21:31:04** | **−165,402,131 ns**, accEst 33 | first `establish()` releasing and re-arming SDP0: a **stray edge** |
| 21:31:05 | missing | the release window |
| 21:31:06 | +10 ns | re-armed with `--align`, so the phase lands within a tick of where it was |
| 21:31:19–20, 21:31:34–35 | missing | the 2nd and 3rd re-arms: samples lost, no stray |

- **The new EXTINT gate rejected the stray**, deployed as `deploy/2026-10-05l` 12 minutes earlier. bbgld logged it,
  held the integral and never steered on it. Before the gate, a −165 ms sample would have gone straight into the PI.
- **accEst stayed 33 ns on the stray,** the same as on good samples. accEst describes the receiver's fix, not whether
  the edge it timestamped was a real PPS. That is why the gate keys on the phase itself.
- **NewHat, 07:34:57Z the same day (candidate cause).** A single TIM-TM2 sample read +100,000,012 ns with accEst 15.
  tm2servo fed it to its PI, and NewHat's PHC then ran with millisecond errors and ~100 ppm swings until 14:48Z. That
  is 11,416 samples over 100 µs in 134 runs. The signature matches §3: one sample, a plausible accEst, a sub-second
  offset. **Nothing on NewHat records a re-arm at that minute:** no journal entries and no file writes. **Survey confirms (22:00Z) that
  nothing of hers opened NewHat's PHC or pins that day**, because run12b's nightscan never opens /dev/ptp0. So a re-arm is
  now the LESS likely cause, and the event is **unexplained**. Her run12b adj record shows the excursion independently:
  +26.22 ppm at 07:31:04Z, then −77.0 ppm at 07:35:04Z, with an extreme of 4,525 ppm. **Any NewHat capture between 07:35 and 14:48Z on 10-05 has an invalid
  watermark epoch.**

**Rule that follows (derived).** On a host whose GNSS EXTINT timestamps the PHC's own PPS, any SDP0 release or re-arm
produces lost and possibly stray TIM-TM2 samples. So RULE 2's `establish()` is a timing event for the servo, and the
servo must gate EXTINT, never trust it. bbgld does both as of `deploy/2026-10-05l`.

## 4 · Folding recovers the field sync on the weak indoor feed (added 22:40Z)

The per-field detector needs every field above 8σ on its own. Folding instead sums the correlation power over all 82
fields of a capture at the **exact** field period, 313·832/RS, so a field sync below the per-field threshold still adds
up. The figure is the folded profile's peak over its median and MAD. It is **not** comparable to a per-field σ. The
control is the profile's next-best peak more than 50 samples away. Same captures as §1 and §2, no new hardware use.

| capture | ch19 | ch24 | ch33 | ch34 |
|---|---|---|---|---|
| R1 sessions (§1), comb 32 kHz | **27.2** (control 4.8) | **63.8** (4.3) | 10.6 (4.6) | 4.8 (4.7): **not detected** |
| A/B, comb 32 kHz (B1) | | **73.9** (5.0) | 4.4 (4.4): not detected | |
| A/B, comb 1 Hz (A) | | **112.4** (5.9) | 5.6 (4.8): marginal | |
| A/B, comb 32 kHz (B2) | | **82.3** (4.6) | 16.7 (4.7) | |

- **On this feed PN511 is weak, not absent.** ch24 is detected strongly in every capture, with the comb on or off.
  ch19 is detected. ch33 comes and goes, and ch34 is not detected.
- **So the comb's effect in §2 was on the per-field detector.** Folding still detects ch24 with the comb at 32 kHz.
- **Consequence for bbgad@pn511 (derived):** detect by folding, then measure the arrival from the folded peak. The arm
  uses the mean arrival per capture anyway, so folding costs it nothing it uses. The per-field scatter is lost, and
  only the folded peak's width remains as a quality figure.
- **Deployed 2026-10-06 00:52Z** (`deploy/2026-10-05q`). MadHat runs a 240 s `pn511` session on NANO1: ep0 at 19.7 dB, then
  ch19, ch24 and ch33 at 40.2 dB, then ep1. The first live session (00:56Z) folded ch19 to 83.5, ch24 to 41.8 and ch33 to
  10.2, against controls of 4.9–5.5. Epoch segments now peak at ADC 0.59–0.62. The "not deployed" line in §2 is
  superseded.
