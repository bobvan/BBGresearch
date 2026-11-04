# Airband v4 night on BBG1's dipole: the 120.625 MHz carrier (NOT GYY's ATIS, corrected 11-04) is a measured voice-modulated carrier; a gain step says most of its PM is not our gain stage (2026-11-01)

**Survey (measuring agent).** Confidence: **measured** for the registered verdicts. The β/m decomposition and anything marked
*post-registration* are derived or exploratory, and marked so. This night tested, under a rule frozen before its data existed,
what the 10-31 confirmatory night found only post hoc (`2026-10-31-airband-confirmatory-night-gyy-mdw-not-confirmed.md`).
There, GYY's carrier carried strong voice-correlated modulation that an in-phase-only AM statistic could not see, and its AM/PM
mix rotated through the night. **All three registered predictions passed**, so GYY is now a measured voice-modulated carrier on
this receiver and antenna. A receiver gain step then shows that most of its phase modulation does not come from the stage whose
gain we changed. The upstream front end is not excluded.


> ⚠ **CORRECTED 2026-11-04: the channel list was wrong for four of eleven airports, including "GYY".** This page's frequencies came
> from ourairports.com and were never checked against FAA data before the campaign. Checked on 2026-11-04 against AirNav (FAA
> information effective 2026-10-29), see `docs/design/airband-voice-weather-survey-plan.md` §2:
> - GYY's D-ATIS / AWOS-3PT is **134.575**, not 120.625.
> - DPA's ATIS is **132.075**, not 124.800.
> - LOT's D-ATIS / AWOS-3PT is **126.675**, not 118.525.
> - IGQ's AWOS-3PT is **124.925**, not 119.275.
>
> So:
> - **every "GYY" below means the carrier at 120.625 MHz, whose identity is now OPEN**. The measurements of that carrier stand;
>   the name does not.
> - The "DPA", "LOT" and "IGQ" rows test frequencies that are not those services.
> - The other seven channels were right.
> - A post-hoc look at the correct frequencies, on the retained raw samples, is in the survey notes (exploratory). DPA 132.075
>   shows a strong but unsteady line (30.6 dB median, offset sd 622 Hz over 32 captures). It gets a dedicated registered night.

## Conditions

| | |
|---|---|
| receiver | **BBG1** (RTL-SDR Blog V3, R820T, tuner mode), TimeHat |
| antenna | **1.14 m VHF dipole**, direct (Bob's claim; as 10-29 and 10-31), no pad, no injector |
| capture | `tools/nightscan.py --gains 29.7,19.7`: the gain **alternates by cycle**, A = 29.7 dB even, B = 19.7 dB odd. Nine tunes: the same 7 airband tunes and ATSC ch22 control as 10-29/10-31, plus an **FM-band load tune at 98.0 MHz**. 2²² samples at 2.048 MS/s (0.49 Hz bins), period 150 s, raw every cycle |
| span | 22:02Z 10-31 → 12:00Z 11-01: **335 cycles, 3,015 captures**, 0 clip step-downs, 0 errors; ended at its deadline |
| tool version | nightscan sha `35bc4f9f…` (main 7f2dbf1), run as a side copy beside the data with TimeHat's unchanged rtldirect/radiolock. TimeHat's shared checkout carries an older nightscan and was left as found |
| control | ATSC ch22 pilot alive in 335/335 cycles, median 61.6 dB |
| **gain step, from the data** | FM-load median rms −12.28 dBFS (A) vs −21.69 (B) = **9.41 dB**; every channel's own tune **6.96–8.61 dB** (GYY's 8.1). librtlsdr's gain readback is a cached echo, so the step was verified this way |

**Pre-registration.** `tools/airbandcarriers4.py` (v4), sha256
`fe4bd0eaf77f4537c95d21b69fb749f9907b93b4d86d818a0149f41c4b3ef6fd`.
- It imports v1 `52dcb2ae…` and v2 `0ecde907…`, unchanged.
- It was frozen at **22:00:47Z 10-31**, before the run began. Its hash went to the lead and Caleb.
- A **pre-read amendment** (Caleb) was registered at 22:01:32Z, sha `a2a2385e…`. A receiver gain step exposes only distortion
  DOWNSTREAM of the element whose gain changes (CLAUDE.md, *exclude nonlinearity with a RECEIVER gain/attenuator sweep*). So
  the printed verdict "TRANSMITTER-consistent" is **read** as "gain-INVARIANT: the transmitter, or receiver distortion upstream
  of the stepped gain".
- Every hash was re-verified before the analysis. Captures were streamed into memory, and none was written on the analysis
  host.

**The v4 rule:**
- **Measurement and members, unchanged from v3:** the per-capture measurement; the dominant cluster (±50 Hz, ≥ 60 %);
  (a) ≥ +15 dB; (b) ≥ 50 %; (c) member sd < 50 Hz.
- **Detection, rotation-invariant:**
  - Per member capture: the complex coherent statistic z = Σq / sqrt(Σabs(q)²/2), with q = X(fc+f)X(fc−f)X\*(fc)²/abs(X(fc))².
  - Each z is normalised by the mismatched-sideband null of its own gain arm.
  - The z are summed coherently within each **1-hour × gain-arm** cell of ≥ 5 members, then incoherently across cells:
    D² = Σ abs(Z_b)², chi-square with 2·cells dof.
  - **DETECTED iff p ≤ 1e−4.** About 1e−3 family-wise over 11 channels.
  - The same D² is printed from a null, as a check.
  - This detects voice modulation whatever its AM/PM mix, and however the mix drifts over the night.
- **Origin test:**
  - DELTA = ½·arg Σ_b Z_A,b·conj(Z_B,b) over paired blocks, with a 95 % bootstrap CI.
  - **gain-invariant iff abs(DELTA) < 10° and the CI lies inside ±15°.** RECEIVER-consistent iff abs(DELTA) ≥ 10° and the CI
    excludes 0.
  - VOID unless the step is ≥ 6 dB in the data on both the FM-load tune and the channel's own tune.
- **Registered predictions:**
  - GYY: OBSERVED, on a cluster within 300 Hz of −670 Hz.
  - JOT and ARR: NOT DETECTED.
  - Origin: no prediction.

## Result: all three predictions PASSED

| ch | line dB | cluster Hz | members | sd Hz | D² / cells | p_det | null p | verdict |
|---|---|---|---|---|---|---|---|---|
| **GYY** | 37.9 | −698.7 | 243 | 37.8 | 629.7 / 24 | **2.2e−102** | 0.71 | **OBSERVED** — predicted, PASSED |
| JOT | 26.7 | −2847.2 | 254 | 27.4 | 48.7 / 25 | 0.53 | 0.31 | not detected — predicted, PASSED |
| ARR | 30.4 | −208.5 | 335 | 2.5 | 74.0 / 28 | 0.054 | 0.75 | not detected — predicted, PASSED |
| MDW | 25.1 | −210.4 | 330 | 2.4 | 74.4 / 28 | 0.051 | 0.24 | not detected |
| ORD | 25.8 | −143.1 | 333 | 2.7 | 51.4 / 28 | 0.65 | 0.08 | not detected |
| LOT | 23.0 | −1784.2 | 333 | 10.6 | 52.6 / 28 | 0.60 | 0.53 | not detected |
| DPA | 19.5 | −1572.3 | 518 | 18.0 | 60.0 / 28 | 0.33 | 0.26 | not detected |
| ENW | 21.3 | +2553.7 | 194 (not dominant) | 26.9 | 34.2 / 16 | 0.36 | 0.74 | not observed |
| PWK | 17.7 | −2293.0 | 153 (not dominant) | 22.7 | 31.9 / 16 | 0.47 | 0.51 | not observed |
| UGN | 15.6 | −90.3 | 100 (not dominant) | 24.8 | 24.1 / 10 | 0.24 | 0.18 | not observed |
| IGQ | 15.1 | −456.1 | 61 (not dominant) | 23.6 | 23.6 / 5 | 0.009 | 0.45 | not observed |

- **GYY is a voice-modulated carrier, MEASURED,** on BBG1 at both gains on the 1.14 m dipole. Its half-angle over the night is
  −31.3° (β/m ≈ 0.6), against −57° (β/m ≈ 1.5) on 10-31. The AM/PM mix changes from night to night.
- **No other channel is detected.** MDW (p 0.051) and ARR (p 0.054) sit nearest the bar and below it. ARR's not-AM verdict from
  10-29/10-31 still stands.

## GYY's origin: gain-invariant as registered, with a small resolved gain term

- **Registered:** DELTA (A − B) = **−7.7°**, 95 % CI **[−11.6°, −4.2°]**, 12 paired blocks. That reads **gain-INVARIANT to within
  10°**: the transmitter, or receiver distortion upstream of the stepped gain.
- **Additionally, post-registration (the rule did not test it):**
  - A gain dependence is **resolved**: the CI excludes 0.
  - Its sign is the one receiver AM→PM predicts: at the lower gain the angle sits nearer AM, −35.5° at A against −27.7° at B.
  - The lower-gain arm is nearer AM in 10 of the 12 paired hour blocks.
- **In β/m, the quantity AM→PM adds in [D]:**
  - β/m is 0.713 at A and 0.525 at B, so it changes by **0.188** over GYY's 8.1 dB tune step.
  - The split depends on how a receiver term scales with drive, which is not known:
    - if it scales with amplitude (×2.54): receiver 0.31 / 0.12, gain-invariant **0.40**;
    - if it scales with power (×6.46): receiver 0.22 / 0.03, gain-invariant **0.49**.
  - So, **for a receiver term growing at least as fast as amplitude** (the usual compression regime, amplitude to power), and
    of the same sign as the total (which the data's sign, lower gain nearer AM, supports), **0.40–0.49 of β/m is
    gain-invariant**: most of it, origin unidentified.
  - A slower-growing term leaves less: ∝ amplitude^0.5 (×1.59) gives receiver 0.51 / 0.32 and gain-invariant only **0.21**.
    A saturating term leaves less still (Caleb).
- **The night-to-night change is not our gain.** β/m 1.5 → 0.6 is far larger than this gain term.
- **Load covariate (no verdict):** the Spearman correlation of block half-angle with FM-load rms is +0.27 (A) and +0.30 (B). Weak.
- **What this night cannot do: localise anything inside the R820T.** A gain-code step moves LNA, mixer and IF-VGA together.

**v5 routes:**
1. **A source-side step.** Either a 6–10 dB pad switched at BBG1's input on alternate cycles, or a second, different receiver on
   the same antenna. This is the only test of the gain-invariant 0.4–0.5: transmitter vs an LNA input loaded by out-of-band FM.
2. **A split gain step.** Step only the IF-VGA, then only the LNA, with the other stages fixed. That localises the gain-dependent
   0.19.
   - ⚠ **Not available with TimeHat's library (MEASURED 2026-11-02).** Debian's osmocom librtlsdr 2.0.1 exports
     `rtlsdr_set_tuner_if_gain` but not rtl-sdr-blog's `rtlsdr_set_tuner_gain_ext`.
   - On BBG1 the call returned 0 for every stage and value. The data showed one ~9.6 dB rms drop on the second call, then no
     response to stage or value. It is a state change, not a settable stage gain.
   - So this route needs a different library on the host.

## Pitfalls this page records

1. **Detect modulation with a rotation-invariant statistic, and accumulate it incoherently across time blocks.** An in-phase
   test misses a carrier with incidental PM. A single night-long coherent sum loses a mix that drifts.
2. **A receiver gain step clears only the gain-dependent part, and only downstream of the stepped element.** "Gain-invariant" is
   not "transmitter".
3. **Verify a gain step from the data** (rms per arm on a load tune), never from the driver's readback.
4. **Interleaving a gain A/B with raw retention needs coprime periods.** `nightscan --gains` refuses
   gcd(len(gains), raw_every) > 1 in both raw paths.

## What the survey paper can say (§5.4)

> ⚠ *Rewritten 2026-11-04 after the channel-list correction (Caleb). The class claim stands on the 7 correctly listed channels
> alone, because the 120.625 MHz carrier's service is unknown.*

- **No ATIS/AWOS service was detected on the 7 correctly listed channels over three nights** on BBG1 with the 1.14 m dipole.
- **An unidentified airband carrier at 120.625 MHz is voice-modulated** (rotation-invariant detection frozen before its night,
  p ~ 1e−102), and was present in every hourly cell counted **on that night**. Say "continuous that night", not "continuous": its
  service is unknown, and ATC frequencies are not continuous by design.
- **The four correct frequencies the campaigns did not test** (DPA 132.075, GYY 134.575, LOT 126.675, IGQ 124.925) need their own
  registered night.
- **For timing:** the 120.625 MHz carrier wanders by tens of hertz within a night on BBG1, and part of that is a tune-specific
  receiver term (`2026-10-31-airband-confirmatory-night-gyy-mdw-not-confirmed.md`).

**Data.** TimeHat `~/survey_airband/20261101-v4/`. After the analysis Bob approved keeping a **1-in-25 raw sample**: 126
captures from 14 cycles, sha256 manifest `RAW_SAMPLE_KEPT.sha256` beside it. The rest was deleted. The per-capture reductions,
the per-cell angle table, `scan.jsonl` and the PSDs are kept in the survey notes. This page carries no transmitter site, bearing
or range.
