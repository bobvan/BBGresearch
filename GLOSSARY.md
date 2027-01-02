# GLOSSARY — BBGresearch (shared across the hive)

**Required reading at the start of every session, and the place a new term goes the moment
it is defined.** What makes a hive a hive is a shared vocabulary as much as a shared repo:
a term decided in one session is a change to what every other session writes, so define it
here and send a change notice (see CLAUDE.md). One line per term; put the reasoning in
`docs/design/` and link it. ⚠ **A bare word can carry two CORRECT readings in two remits** — "terminator" was a
50 Ω load to calibration and the day/night grey line to the survey, both coherent, no grammatical tell, and it produced
a wrong instruction before either agent suspected the other reading existed (2026-09-27). When that happens, **retire the
bare word and define both senses**; the detector was a collision in flight, so do not wait for an audit to find the next one.

## Symbols

Four columns on purpose: a meanings-only table would have passed the δ-vs-ε_duty defect that cost
90 dB (2026-09-26). **When you introduce a symbol, add it here with its UNITS and whether it is
reportable or derived, and send a change notice** — the same rule as terms. And **check the row renders**: escape pipes inside code spans (`\|…\|`) so a formula-bearing cell doesn't split into extra columns — a symbols table is the one table where a malformed row is invisible to the author (who knows what it means) and misleading to the reader, so *does it render as four cells* belongs beside *name the units*. ⚠ **Absolute-value bars are pipes too:** `|x|`, `|adj|`, `|tan(…)|` in a table cell — in prose or in a code span — split the cell exactly like a separator. Escape them (`\|x\|`) or write `abs(x)` / "the magnitude of x". Caught live 2026-09-26: `|adj|` in a CLAUDE.md recognition row turned 3 cells into 5, and a later edit that anchored on "the next pipe" spliced text into the wrong place because of it. The check is *show me the cells*, never *count the pipes* — **and the thing showing the cells must parse `\|` as the renderer does** (split on `(?<!\\)\|`): a checker that splits on every pipe fires on exactly the rows that obeyed this rule and invites deleting the escape, which is the one edit that would break them (Caleb, 2026-09-27).

| symbol | meaning | units | reportable / derived |
|---|---|---|---|
| **f_comb** | the **PEROUT frequency** (32 kHz on this bench) — **not** the line spacing, which is 2× it | **frequency**, Hz | the grid everything is indexed on. Say which you mean: the two differ by 2× and only one makes `n`'s parity meaningful. |
| **δ** | comb-edge asymmetry (SDP0-slaved, two-state) | absolute **time**, ps | **REPORTABLE** — the canonical form (212 ± 20 ps). In the PTTI abstract lineage. **Never quote it bare:** it needs its **SDP0 state** (LOW 212 ps; HIGH falls 881→440 ps), its **band** (measured 1.3–11.2 MHz; a real excess below ~3 MHz), and — if quoted at an RF tune — that tune's **uniqueness ceiling** δ < 0.5/f_RF (417 ps at 1.2 GHz). An **ungated** measurement returns a *mixture* of the two states, not a δ. |
| **ε_duty** | the dimensionless duty error, argument of `\|tan(π·n·ε_duty)\|` | dimensionless (ppm) | **DERIVED**, never a result: `ε_duty = δ·f_comb`, so a ppm figure is meaningless without its comb frequency (7.8× spread for one δ across 12.8–100 kHz). |
| **Δf_LO** | a receiver's additive LO/tune offset at a tune — the gap between the frequency it was *commanded* to tune and the one it realized, so a true-frequency signal appears displaced by Δf_LO. ⚠ **2026-09-26: the comb-fit INTERCEPT is NOT a reliable estimate of this.** Retracted 2026-09-18 on a BasicRX (no LO exists, yet the intercept steps +4.4 kHz above ~62 MHz, receiver-independent to 21 Hz) and re-found 2026-09-26 (BBG0 at 519 MHz: comb grid displaced −13,950 Hz while the pilot sat within 37 Hz of truth). The intercept is a **comb/injector-path** quantity until its mechanism is settled; Δf_LO proper needs a known-frequency carrier | **frequency**, Hz | ⚠ **DERIVED from the comb-line fit, NOT its raw intercept** — slope and intercept couple through the tune, `Δf_LO = f_RF·(1−r) + intercept·r`, and the `f_RF·(1−r)` term *exceeds Δf_LO itself at UHF* (it equals the intercept only at r = 1). It is also the fit's **noisiest** output: the intercept extrapolates back to n = 0 across ~9,500 harmonics, so ~0.4 Hz per capture vs ~1 ppb on the slope. Per-tune per-receiver; additive, so it cancels in a differential at **one tune on one receiver** but NOT between tunes or receivers — mistaking it for common made a two-tune ε_scale estimate degenerate with drift. |
| **ε_scale** | a receiver's frequency-scale (clock-like) error — read from the comb-line fit's **SLOPE**; what `r_clock` estimates | fractional, ppm/ppb | `ε_scale = f_comb/slope − 1` — ⚠ **mind the sign**, the reciprocal `slope/f_comb − 1` flips it. Well-determined (~1 ppb from a good fit, unlike the intercept). Bound reportable (**≤0.070 ppm**, a *cross-receiver* check derived **FROM** that agreement, so it **caps** the leak, not confirms it); a point value needs a drift-cancelled measurement (comb-slope preferred, A–B–A second). **What leaks:** a scale error *multiplies* frequency, so a differential between channels `sep` apart keeps a residual **sep × ε_scale** — unlike additive Δf_LO. |
| **r_clock** | comb-slope clock-error estimator (slope, not intercept) | fractional, ppb | **REPORTABLE** — the trusted clock-error estimator (read the comb slope, never the uncorrected carrier). |
| **n** | absolute harmonic number, `n = f_RF / f_comb`, **f_comb being the PEROUT frequency** | dimensionless (integer) | index — the true axis for parity/even-odd, never offset `k` from a fitted grid origin. **Parity is only defined on the PEROUT grid:** populated lines are **odd** n, the empty windows whose power is the duty signature are **even** n. Both families are spaced 64 kHz and differ only by a **32 kHz origin offset**, so indexing on the 64 kHz *line spacing* gives half-integer n and destroys parity — and a bare `64k·m` grid lands on the **empty** family. |
| **f_m** | PEROUT **edge-sawtooth rate** — the frequency at which the truncated edge walks through one tick, so the comb's PM sideband spacing. MEASURED **8000.0 ± 2 Hz** on NewHat 2026-09-28 (BBG0 and NESDR1, HF/VHF, line-relative), giving **adj = 0 ± 0.02 ppm** | **frequency**, Hz | **DERIVED, and NEVER a hardware constant** — `f_m` is a function of the servo's APPLIED `adj`, so record `adj` and its sign convention beside every `f_m` (4.46 kHz on 2026-09-18, 2.26 kHz on 2026-09-26, 8.000 kHz at adj=0). ⚠⚠ **TWO CONVENTIONS THAT AGREE AT 8 ns AND DIVERGE 9× AT 16 ns — STATE WHICH.** Full-period: `f_m = 32 kHz·frac(31250 ns/tick/(1+adj))`. Edge/toggle: `f_m = 64 kHz·frac(15625 ns/tick/(1+adj))`. At the settled **8 ns** tick both give **8000 Hz**, so the current result is convention-independent; at 16 ns they give **4 kHz vs 36 kHz**. Since the value is the FRACTIONAL part of a ratio, it is the least robust functional of the tick there is — a 1 % tick error moves `f_m` by 1.25 kHz. Credit: the lead caught the convention split, 2026-09-28. |
| **f_sb** | the **sampling-clock beat sideband** — the offset at which the ~800 Hz sideband pair sits on every direct-sampling comb line of an RTL-SDR, a BEAT between the PHC's PEROUT edge grid and the RECEIVER's 28.8 MHz sampling clock: `f_sb = 28.8 MHz · abs(adj + ε_XO − ε_d)` (ε_XO the PHC XO's scale error, ε_d the dongle crystal's). The same quantity is written `f_beat` in `2026-09-28-the-800hz-comb-sideband.md`; **say f_sb** (Bob, 2026-10-02). ⚠ **NOT the same sideband as `f_m`:** f_m is the PEROUT edge-sawtooth PM, PHC-only, receiver-independent, 8000 Hz at adj = 0; f_sb is receiver-dependent (its crystal enters), ~800 Hz on BBG0, and REFLECTS off zero at `adj_null = −(ε_XO − ε_d)` (≈ +27.5 ppm on BBG0) rather than wrapping. A sampling artefact: the emitted comb is clean, but it corrupts any timestamp recovered through that receiver, and disciplining the PHC cannot remove it (the null is where the PHC matches the DONGLE, not GNSS) | **frequency**, Hz | **DERIVED law, REPORTABLE value per receiver per adj** — slope 28.8 Hz/ppm of adj (measured 29.0–29.3), so a bare value is meaningless without the receiver named and `adj` beside it. Depth −9 to −11 dBc on BBG0; resolved out by every window length this project uses, so no phase cost at HF, a level term only. ⚠ **Masked by accident of RBW, not by design** (Survey, 2026-10-02, from `nightreduce.py`): at 1 kHz Welch cells the pair sits inside the line's own cell; at 250 Hz cells it is three cells off the line and leaks into the floor median — narrowing the RBW on direct-sampling data needs an explicit ±f_sb mask. **Design consequence of the reflection** (Caleb): three regimes in abs(adj + ε_XO − ε_d) — separated above ~1 ppm, crowded 0.02–1 ppm, slow-beat below ~0.02 ppm where f_sb < 1/T_capture and the PM stops averaging — hence the rule *park the SDR clock a few ppm from the reference*, `docs/design/board-outline-and-enclosure.md` field requirement 3. Mechanism and reflection test: `2026-09-28-the-800hz-comb-sideband.md`; wander (796.6–804.1 Hz over 2.1 h, corr with crystal scale −0.99): `2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md` T6. |

⚠ Bare **ε** is retired: it drifted across a retracted `|tan(π·n·ε)|` duty fraction, a frequency-scale
term, and a clock-scale term — always qualify (`ε_duty`, `ε_scale`) or use `r_clock`.

⚠ **`n` and `ε_duty` must be on the SAME `f_comb`, and a mixed pairing lands on the other SDP0
state.** The physical observable is `|tan(π·δ·f_RF)|`, and `n·ε_duty = δ·f_RF` — so a *consistent*
convention change is **self-cancelling** (PEROUT or line-spacing, both recover δ = 212 ps). The
danger is **mixing** them:

| pairing | recovered δ |
|---|---|
| consistent, either grid | **212.0 ps** ✓ |
| `n` on the 64 kHz grid, `ε_duty = δ·32 kHz` | **424.0 ps** — ×2 |
| `n` on the 32 kHz grid, `ε_duty = δ·64 kHz` | 106.0 ps — ×½ |

**424 ps against the measured HIGH state of 437 ps is a ratio of 2.06.** So the ×2 slip does not
return a wrong-*looking* number — **it returns the other SDP0 state**, and would read as a physical
finding about state-dependence while corroborating the very structure it was corrupting. The ×½
direction (106 ps) sits near no state and would be caught; only one of the two mixing directions is
camouflaged, which is the one to guard.

Parity is a *separate* hazard from this one and is genuinely convention-dependent: window selection
must be done on the PEROUT grid (see the `n` row). Credit for the state-collision observation:
Survey — who also checked her own published `n` values against both conventions and confirmed them
on the PEROUT grid, with only one of her three tunes (30.016 MHz: 938 even on PEROUT, 469 odd on the
spacing grid) discordant. **That distribution is the worst case** — one discordant point among three
reads as an outlier to discard rather than as a systematic.

**Survey symbols** (added 2026-09-26). The survey's equivalent of the δ/ε_duty defect is **σ**, which
carries *three* quantities in three different units across the ledger and the measurement pages:

| symbol | meaning | units | reportable / derived |
|---|---|---|---|
| **σ** *(detection)* | detection significance of a correlation peak or pilot line — peak height over a MAD floor | **dimensionless** (a ratio) | **REPORTABLE** — e.g. PN511 ch22 at 20.2σ on 83/83 fields. ⚠ Always written with a numeral attached (`20.2σ`); never bare. |
| **σ_y(τ)** | Allan deviation (ADEV) — fractional-frequency stability | **dimensionless** (fractional frequency) | **REPORTABLE** — e.g. 5.0e−12 @ τ = 30 s (ch26, a bound) (⚠ corrected 2026-11-05: was 9.3e−12; `2026-09-02-ch26-ch27-overnight-recomputed.md`). Prefer spelling "ADEV". |
| **σ_x(τ)** | time deviation (TDEV) — time stability | **time**, ns or ps | **REPORTABLE** — e.g. 0.013 ns @ τ = 1 s (ch26) (⚠ corrected 2026-11-05: was 0.023 ns; `2026-09-02-ch26-ch27-overnight-recomputed.md`). Prefer spelling "TDEV". |
| **sd** | ordinary scatter of a measured series | **whatever the series is** — Hz, ppb, dB | reportable *with its unit named*; it is not any of the three σ above. |
| **half-cell** | half the ambiguity cell of an observable — the largest error it can absorb before the integer changes | **time**, ns or µs | **REPORTABLE in time.** The **distance** form is DERIVED via `d = c·half-cell` (26.3 µs → 7889 m). ⚠ The outdoor→indoor role compares a half-cell against a *displacement*, so time and metres appear in one sentence; convert explicitly, `d/c`. |
| **discriminant** | on-grid median **minus** mid-grid median | **dB** | **REPORTABLE** — but it is a **CONTRAST between two medians, not the SNR of a line**, and it is capped by the comb's own pedestal. A "+25.7 dB discriminant" and "a line 25.7 dB over the floor" are different quantities in the same unit. |
| **peak-over-median** | a line's peak bin minus the band's median, the survey's usual level figure | **dB** | reportable **only with its RESOLUTION BANDWIDTH**, because a CW line's peak scales with RBW while the noise median does not. ⚠ Measured 2026-09-27, same pilot, same receiver, ~1 h apart: ch22 read **+44.6 dB** at ~9.2 Hz bins and **+20.6 dB** at 1 kHz Welch bins. The 24 dB gap is ~19–20 dB of RBW ratio and says nothing about the signal — but read as a level it is a 24 dB collapse overnight. Quote the bin width beside the number, and never diff two peak-over-median figures taken at different RBW. |
| **s** | channel-grid spacing (25 kHz aviation/weather, 10 kHz AM, 200 kHz FM) | **frequency**, Hz | reportable. ⚠ Not seconds — it appears beside `f_comb` in the coincidence rule, where every other quantity is also a frequency. |

⚠ **Bare σ is the survey's retired symbol**, for the same reason as bare ε: three meanings, three
units, and a *reader* cannot tell 20.2σ (dimensionless detection) from σ_y (fractional frequency)
from σ_x (seconds) without the surrounding sentence. **Write `20.2σ`, `ADEV`, `TDEV`, or `sd in <unit>`.**

## The technique

- **Timing watermark** — the composite of everything injected into the antenna-to-SDR
  path so a signal's arrival can be timestamped later: comb + PPS + any filtering or
  dynamic attenuation the injector applies. *"We inject a timing watermark and recover it
  to timestamp when a signal arrived."* Decided 2026-09-24; "fingerprint" rejected because
  a fingerprint is intrinsic and ours is added, and "RF fingerprinting" already means
  transmitter identification by impairment. `docs/design/timing-watermark-term.md`.
- **Watermark timestamping** — the technique (Bob, 2026-11-17): timestamping a received signal against a **timing
  watermark** injected into the antenna path and recovered from the same samples as the signal. The time reference
  travels IN the signal, so the receiver needs no reference input, no sample counter and no FPGA, and whatever delay the
  receiver adds after the injection point is common to the signal and the watermark. Use this term in both papers. The
  calibration paper's title says "comb-and-PPS injection" (corrected 2026-12-29, Caleb: the title has said PPS since 11-30): say once that this is watermark timestamping, then use the
  one term. ⚠ **"Comb-timestamping" is RETIRED** (12 uses in the paper drafts on 2026-11-17); it predates the watermark
  decision and names one component. ⚠ **Say "MEASURED by watermark timestamping" (or "measured against the watermark"),
  never "corrected by the watermark"** (Bob, 2026-11-19): the watermark is the measurement's REFERENCE, the scale and the
  time mark the signal is read against. *Corrections* are a different thing: they are applied for the quirks of the
  particular SDR and its configuration (its sample-rate error, its tuning offset, a direct-sampling truncation), and they
  happen to be DETERMINED from the watermark in the same capture. So: "measured by watermark timestamping, with the
  receiver's sample-rate and tuning errors determined from the watermark in the same capture".
- **wms (watermark solution)** — the software half of watermark timestamping, `src/bbg/wms.py` (Caleb, 2026-12-17; Bob asked
  for the term 12-18): from one capture and its sidecar it proves the comb at each **watermark anchor tune** (the **Q** segments), takes the
  receiver's rate from the harmonic-fit slope, fine time from the comb edges, the cell from the PPS edge and the second from
  the PHC reads logged with the capture, carries time across each excursion (the **X** segments, the station's tune) with a
  bridge between the two Q segments that it checks against the comb at the excursion tune, and runs four tests (transport counts,
  count against PHC, PPS against comb, closure between Q segments), refusing the capture if any fails. It measures and LOCATES the
  Airspy's lost retune blocks from the PPS-against-comb test (12-18). Its record gives the arms `t_of` (PHC time of any recorded
  sample), `band_delay` and `retune_correction`; "wms PASS" is the verdict an arm's mark inherits. Say "the watermark solution"
  in prose; "wms" is the module and the record. ⚠ **CHANGED 2026-12-18 evening (Bob's go 16:52Z): fine time INSIDE an excursion
  comes from that excursion's OWN comb edges** (gated: coherence, the comb proven at the excursion tune, agreement with the bridge
  to a quarter cell, fit rms under 50 ns); the bridge carries only the CELL INTEGER, and the closure test runs on every gap with
  both end rates. Until then `t_of` counted straight from the nearest Q segment at its harmonic-fit rate, which on a 13 s excursion
  read up to 0.6 µs off with a 0.7 µs jump at the midpoint (MEASURED, TimeHat Mini, 16:20Z). Each excursion's record names its
  **fine-time source**: `comb_at_X`, `bridge` (no usable comb at that tune, with why), `count` (no Q segment on one side); a sample
  inside a Q segment is `anchor` (the code's value, kept: read it as *watermark anchor tune*). `2026-12-18-x-fine-time-from-the-excursions-own-comb.md`.
- ⚠ **Anchor: TWO MEANINGS, never write it bare** (Hardy found it 2026-12-21, when Survey read his "put anchor tunes in the leg
  filter's stopband" as nonsense; wording Caleb's and Survey's, the lead's decision). **(a) Watermark anchor tune** (calibration,
  wms): a capture segment at a tune where the watermark solution proves the comb and fixes the receiver's rate, fine time and
  cell; short form **Q tune** or **Q segment**, against an excursion (**X**). The wms record's fine-time source `anchor` is this
  sense, and the code is not renamed. **(b) Time anchor** (survey, the clock): a source of WHICH second against UTC (GNSS,
  NTS, a labelled SoOP mark with its published station bias where it has one), classed *kept true*, *stably biased* or *bias wanders*; the
  **UTC anchor** is the first link of an ambiguity resolution chain, and the **time-anchor ensemble** combines them. (b) keeps
  the word, being the larger and outward-facing family; (a) always carries "watermark" or uses Q. The two collide exactly
  where the injector meets the survey: a watermark anchor tune is preferably placed OFF the broadcast bands and the injector's leg passbands
  (I-ISO-6; CLAUDE.md's quiet-tune rule), while a SoOP time anchor sits in a broadcast band by definition, so each reading of a filter or band statement is coherent in its own remit and absurd in the other, with no
  grammatical tell (the *terminator* pattern, The bench). Pages written before this entry are not rewritten: read "anchor"
  in wms and calibration pages as (a), in survey and cold-start pages as (b).
- **Hardware timestamping** — OUR sense, always defined at first use: the SDR itself labels its samples, from a counter
  running on an external frequency reference and PPS, typically in an FPGA (the X310 here). The time reference enters
  through the receiver's CLOCK, not through its antenna port. ⚠ **The PTTI audience already owns this phrase for PTP:** a
  network card stamping packets at the wire, and our own watermark is generated by exactly such a card's hardware clock.
  So in anything outward-facing, define our use, acknowledge the PTP use, and draw the parallel (Bob): timestamping a
  signal of opportunity where it arrives at an antenna is the radio counterpart of timestamping a PTP packet where it
  arrives at a network card; both move the timestamp as close as possible to the point of arrival. ⚠ **Do not write that
  watermark timestamping "works as well as" hardware timestamping.** MEASURED: the two agree to about 2 ns WITHIN A BLOCK of
  captures on the X310 (2.1 ns, 70 captures in 7 blocks, about two minutes each, 2026-11-16), and that was through a shared
  resistive splitter with no attenuator;
  BETWEEN blocks the agreement depends on the network that carries the watermark: steps of 8 to 16 ns in the COMB's
  timestamp in that session (the pulse's block means ranged about 3 ns), about 1 ns with 6 dB ahead of the splitter and
  the second receiver idle. State both, each with its condition. ⚠ CORRECTED 2026-11-20
  (Caleb): this entry said "through an echo-free network" for the within-block figure, which was the lead's error and
  was repeated to Bob and into the survey paper's draft. NO session in that comparison was echo-free: the between-block
  agreement is what depends on the network. The echo-free measurement is a different one (the X310 fed directly: its
  delay flat to 2.2 ns across 30 to 52 MHz), which is delay across a band, not agreement with hardware timestamps.
  The 2 ns also bounds how well we know the hardware-timestamped receiver's own delay.
- **Comb** — the fine-phase/frequency component of the watermark: an RF harmonic comb of
  CW lines at exact integer multiples of a PEROUT frequency in the PHC's disciplined
  timebase, usable through UHF. **Line spacing depends on where you look.** The i210 forces
  ~50% duty; for duty `0.5 + e` the even/odd amplitude ratio at harmonic `n` is
  **`|tan(π·n·e)|`** — unbounded, and set by `n·e`, not by `e` alone. Our duty error is
  ~15 ppm, so: at **HF** (n ≈ 300 at 10 MHz) the evens are ~37 dB down and *undetectable* —
  a 32 kHz grid search finds nothing at the even positions and latches onto PM sidebands,
  so **fit at 2× PEROUT** (measured 2026-09-22: 72 lines at 64 kHz, 0.034 Hz residual; the
  32 kHz fit failed at 9737 Hz). At **VHF/UHF** (n ≈ 3500–17,000) the evens are within
  ~16 to ~1 dB of the odds — **fit at PEROUT** (measured 2026-09-16: 32.000 kHz spacing by
  cepstrum at 521/545 MHz, no 64 kHz term, odd−even +1.1 dB). An earlier version of this
  entry stated 2× unconditionally; Survey caught it within hours of the glossary becoming
  required reading. `even-harmonic-method-prohibited`.
  **The duty error `e` is a function of the PHC's `adj`** (d(duty)/d(adj) = 0.5002), but both
  PEROUT edges truncate onto the same SYSTIM ticks and their errors cancel (mean −0.001 ppm,
  per-period sd ~50–65 ppm — 47.8 normalised by the actual next-rise interval, 65.2 by
  nominal T; same conclusion), so a steady ~15 ppm is a real i210 edge asymmetry, not
  quantisation — record it *with the `adj` it was measured at*. Its only discontinuity in
  range is at **adj = +64.0 ppm, which IS the `combnull` null**: one hazard, two detectors
  (Caleb, 2026-09-24). A zero-mean per-period jitter puts a PEDESTAL (mid-grid) and no line; a fixed
  asymmetry puts a LINE (on-grid) — so `on_and_mid` separates them, and the even/odd ratio
  is flat in integration time for a fixed asymmetry but falls ~3 dB per doubling for jitter.
  ⚠ **NARROWED 2026-12-04 (Caleb, MEASURED on LonSky's card): "their errors cancel" holds at a GENERIC `adj` and FAILS at
  `adj` = 0 exactly.** The half-period is 1953.125 ticks, so at zero adjustment the two edges take different sets of
  four sub-tick phases and truncation leaves the falling edge 1.000 ns early: even/odd −20.4 dB at 30.5 MHz and −10.6 dB
  at 91 MHz (−20.3 and −10.6 predicted), back to the floor under discipline. A free-running PHC at zero adjustment is
  therefore NOT a fair sample of the comb; other rational points are untested.
  `docs/measurements/2026-12-04-london-i210-comb-at-rated-current-dcblock-arm-a.md`.
- **Comb edge** — the comb's feature in TIME (Caleb + Bob, 2026-11-21): one sharp transition in each half-period of our
  32 kHz square wave, so two edges per 31.25 µs period, 15.625 µs apart (an ideal comb has one per period). ⚠ Never "the
  comb's pulse": in both papers **"pulse" means only the PPS**; write "PPS" or "PPS edge" wherever the bare word could be
  read as the comb. A comb LINE is the same comb seen in frequency.
- **Fine time** — where the comb edge falls among the receiver's samples, to a small fraction of a sample. ⚠ NOT "which
  sample" (that would be good only to the sample spacing, 0.49 µs at 2 MS/s): the receiver's filters pass each comb edge
  as a smooth curve several samples wide, and fitting that known shape through the folded samples (equivalently, the
  phase across the comb's lines) places it between samples. One number per capture, from every period at once. Alone it
  is ambiguous by any whole number of edge spacings: 15.625 µs for our square wave, which is the CELL used throughout
  ("modulo 15.625 µs").
- **Coarse time** — which comb edge is the whole second: given by the PPS edge, which need only be found to better than
  half an edge spacing (half a cell, 7.8 µs). Fine and coarse together give the time of ONE sample, the comb edge at the
  whole second; every other sample's time follows by counting samples at the rate the comb's line spacing gives, and
  the host clock says WHICH second. The method needs the PPS edge and the comb edges to keep a FIXED, known relationship
  (one clock makes both), not to coincide. ⚠ The PPS is injected on the same feed as the comb at both sites, but at a VHF
  or UHF tune its edge is NOT RESOLVABLE as a time mark (`watermark-expect.json`: "pps": "unresolvable" at 162.55 and
  300 MHz), so there coarse time is taken at HF epochs by retuning (contobs: 30.048 MHz, every 300 s). Say "not
  resolvable at that tune", never "not injected".
- **PPS** — the one-pulse-per-second component of the watermark, from the same clock as the
  comb; resolves the ambiguity cell the comb alone leaves open.
- **Injector** — the hardware that applies the watermark to the antenna path.
- **Watermark chain** — comb generation + injection network + pads + combiners: the second
  *instrument* in every provenance record. (The first is the receiver. They are separable
  but their effects combine; log both.)
- **Harmonic fit** — the straight-line fit of apparent comb-line frequency against harmonic number `n`, and
  the term for it (Bob + Caleb, 2026-10-02): say **harmonic-fit slope** and **harmonic-fit intercept**, so that
  "line" stops meaning both a CW comb line and the regression line. *Slope* = the SDR's sampling-clock ratio,
  applied as the scale correction, immune to any displacement common to all lines (a displacement is an
  intercept and cannot move a gradient). *Intercept* = the constant displacement common to all lines — **the
  SDR's tuning offset only below the frequency where the generator's PM sidebands dominate the fundamental**
  (HF here: verified against the predicted DDC truncation to 2.8 mHz and 0.1 Hz on two units); above that
  (VHF marginal, UHF no) it collects the sideband displacement (`M·f_m`, −14.4 kHz at 519 MHz, 97 % ours),
  which moves with the reference's `adj`, and **must not be applied from the fit** — applying it raised a
  519 MHz pilot's 6.2 h scatter from 15.5 to 52.8 Hz (`2026-09-17-comb-frequency-not-disciplined.md`).
  **Both are still required to correct an external carrier** (+280 ppb was a scale-only correction leaving
  the intercept in): take the scale from the fit, and the offset from *prediction* where it is determinate
  (direct-sampling truncation) or from *cancellation* by measuring the carrier as an offset from the comb
  lines in the same capture. ⚠ **CORRECTED 2026-11-25:** cancellation removes the receiver's tuning term only, not a displacement that
  exists only in the injected comb: above HF the received lines are sidebands displaced by `M·f_m`, and a carrier
  differenced against them keeps `−M·f_m` unless the order M is identified and removed (not implemented for a carrier
  in any tool here; every UHF frequency result used the slope alone). Valid as stated only where the lines are the
  comb's true harmonics (HF here). In our fit `f_n` is each line's reconstructed RF frequency (tune plus baseband
  frequency) against the absolute harmonic number, so the intercept is the tune error only in that representation. Supersedes "comb slope / comb intercept" and "comb-line fit" below.
  ⚠ **NARROWED 2026-10-04 (Caleb, from the lead's placer work): the HF exception applies to DIRECT-SAMPLING boards
  only.** On a board that reaches HF through an upconverter in tuner mode (`hf_tuner` in `radios.json`: BBG3, the
  V4 architecture), the realised HF tune includes the **upconverter's LO**, so the harmonic-fit intercept there
  carries a third origin beside the DDC truncation and the comb path — "absorbs any constant offset, whatever its
  origin", with a new origin — and **must not be applied as the SDR's own offset at HF on those boards**. The
  intercept is the SDR's tuning offset only where it is *determinate*, and on an upconverter path it is not until
  that LO is characterised.
- **Comb slope / comb intercept** — RETIRED 2026-10-02 in favor of **harmonic-fit slope / intercept** (entry
  above), which also carries the sideband-threshold rule this entry lacked. The two parameters of the comb-line fit.
  *Slope* = the receiver's sampling-clock ratio. *Intercept* = where the DDC/LO actually landed.
  **Both are required to correct an external carrier**; a scale-only correction leaves the
  intercept in the result (this was the +280 ppb of 2026-09-21/22).
- **On-line / off-line tune** — a tune whose band centre sits exactly on a comb line
  (0.000 of a spacing) versus one that does not. Never tune to 0.500 of a spacing: the fit
  locks onto the midpoints (half-spacing degeneracy).
- **Change notice** — a `SendMessage` to every live peer plus an update to the affected
  state document, for any change to shared lab state that outlives a lock. Measured at
  send time, never carried forward. CLAUDE.md, "Change notices".

## The bench

⚠ **"THE BENCH" IS RETIRED AS A UNIT OF CONTENTION (Bob, 2026-09-27).** It was unambiguous while
FoB0 had one measurement host. It no longer is: **MadHat and NewHat both live at FoB0, with more
hosts expected**, and on 2026-09-27 NewHat moved to a table in the back yard while MadHat stayed in
the lab. So *"take the bench"*, *"the bench is free"*, *"hand the bench over"* now each name an
unknown set of hardware.

**Say what you are contending for, and name it:** a **radio** (by serial — `rtl-BBG0`, `usrp`), a
**host** (`MadHat`, `NewHat`), an **antenna** (which whip, which feed, which length), or a
**reference** (which host's comb, which PHC). Contention is over those individually; there is no
object that is "the bench".

**And this has a mechanical consequence that was silently wrong, not merely vague:** `radiolock` is
an **flock on one host's own filesystem**, so `device="comb"` is **HOST-wide, not bench-wide** —
`comb` on NewHat and `comb` on MadHat are *different locks over different hardware*, and holding one
says nothing about the other. CLAUDE.md's `use a radio` row said *"the hive shares one bench"* and
*"`device="comb"` is bench-wide"*; both were true of a one-host lab and are corrected as of
2026-09-27. Two agents can now hold "the comb" simultaneously and both be right.

**The section heading below is legacy.** Read it as *"the measurement hardware"*, and read any
older document's "the bench" as *"whichever host that document was written about"* — which for
anything before 2026-09-22 is NewHat, and between 09-22 and 09-27 is MadHat.


- **GNSSDO+ = SXT-D — ONE DEVICE, TWO PRODUCT NAMES, both correct** (Bob, 2026-10-01). **SparkFun
  Electronics launched it as the GNSSDO+**; SparkFun later split off a PNT-focused company,
  **SparkPNT**, which **rechristened the same product SXT-D**. So a document saying *GNSSDO+* and one
  saying *SXT-D* name the same box — do not "correct" either, and do not read the pair as two
  instruments. Our record uses **GNSSDO+** (27 occurrences) because that is the name it carried when it
  arrived; **SXT-D** is the name a reader looking it up today will find, so prefer **SXT-D** in anything
  outward-facing and gloss it on first use.
  ⚠ **This collision had already planted a control that controls nothing.** Two M600-era documents list
  *"a second, independent reference — the SXT-D"* as still-missing future work
  (`docs/measurements/2026-09-12-vhf-three-way.md`, `docs/writeups/ptti-sdr-calibration-proposal.md`).
  The GNSSDO+ then **replaced** the M600 as the measurement reference ([[lab-references]]) — so the
  device named as the independence check **is the reference now in the chain**, and running that swap
  would have changed nothing while reading as a passed control. The gap it names is still real; it is
  just misnamed. Both documents amended 2026-10-01. Same family as the **terminator** collision below,
  with one difference that makes it worse: there, two meanings for one word; here, **two names for one
  thing**, which no amount of qualifying the word can fix — only knowing the identity does.

- **The X310's reference, as the papers describe it** (Bob, 2026-11-23): a paper that describes the X310 in its setup
  also describes its reference clock. Name the device **SparkPNT SXT-D** (our internal "GNSSDO+"; entry above), and
  describe its correction service in Fugro's own words: **"Fugro AtomiChron real-time PPP corrections for timing
  applications"** (a quotation supplied by Fugro; capital C in AtomiChron), or close to it. ⚠ Spell it **AtomiChron**,
  never "Atomichron" or "AtomiCron". Say what the reference supplies to the X310 (10 MHz and PPS) and no more than was
  measured: nothing in our record tests the service's own accuracy claim.

- **Mornixol · DB8e · DB4e0 / DB4e1 — the TV antennas, by NAME** (Bob, 2026-10-14). **Mornixol** is the directional TV
  antenna every record before 2026-10-14 calls "the TV antenna" / "directional TV antenna" ([Mornixol Outdoor TV
  Antenna](https://www.amazon.com/dp/B0FQ5CD9NT)): in use from 2026-09-15, outdoors since 2026-10-08 19:32Z, on MadHat's feed.
  **DB8e** is the Antennas Direct 8-bay UHF array that arrived 2026-10-14 (vendor: **UHF only, 470–608 MHz**, 17.4 dBi peak,
  16.3° horizontal beamwidth). It is **two 4-bay halves, DB4e0 and DB4e1**, each rotatable on its own and usable singly or
  through a combiner. ⚠ **Name the half in every claim** ("DB4e0 alone", "DB8e combined") — the two configurations differ in
  gain, beamwidth and pointing, and with two halves aimable at different transmitters, "the DB8e" no longer names one pattern.
  Don't write bare "the TV antenna" in anything new: there are now two. Inventory: timelab `rf-inventory.yaml`, `gear.md`.

- **P-LOOP** — the HF antenna, by NAME (Bob, 2026-11-19): a Chameleon CHA P-LOOP 2.0, an electrically small TUNED loop,
  used INDOORS (a second bedroom at FoB0). It is high-Q and must be peaked for the frequency in use: Bob matched it on 10
  and 15 MHz; it will not resonate below about 5.2 MHz, so it does not cover WWV at 2.5 or 5 MHz. **Record with every
  capture which frequency it was tuned for**: off its tuned frequency it is a poor antenna, so "on the P-LOOP" without
  the tuning is not a condition. First used on the test leg 2026-11-19 13:17Z (tee side port, in the generator's place).
- **"a $30 dongle" — the phrase is a term of art, the number is STALE** (Bob, 2026-10-01). About twenty
  places in the record — several of them page titles — say *$25* or *$30 dongle*, meaning "a receiver
  cheap enough that the result is a cheap-node result". **MEASURED prices actually paid: BBG0 and BBG1
  (RTL-SDR Blog V3) $38 each, NESDR1 (NooElec NESDR SMArt v5) $45, all from Amazon.** Prices vary, so
  **use $40 in outward-facing writing** (Bob's instruction). The old titles are not being rewritten — the
  argument they make survives a 50 % price error — but **do not carry $25 or $30 into anything new**.
  **In the papers, qualify the word at least on first use: "USB dongle"** (Bob, 2026-11-21): "dongle" is well understood
  and stays, but bare it reads as informal in a technical paper. Say what it is once (a consumer RTL-SDR receiver, a
  USB dongle), then "dongle" is fine.

- **PPS-out gate** (Bob, 2026-10-19): the hardware that keeps any PPS **leaving the enclosure** off by default. It
  passes our pulse only while bbgld keeps toggling a heartbeat, which bbgld does only after a configurable
  confidence and accuracy test passes. *Closed* means driven low (Bob prefers "gate" to "squelch"). Internal PPS (watermark, EXTINT) is not gated by
  it. ⚠ **Not "EXTINT squelch"**, which is the input-side decision to stop listening to a degraded GNSS receiver. Say
  "PPS-out gate" or "EXTINT squelch", never bare "squelch". `docs/design/hat-and-injector-architecture.md`, HAT item 10.
- **PHC** — PTP Hardware Clock; here the Intel i210's, disciplined by `ts2phc` from the
  GNSS PPS, and the source of both watermark components via its SDPs.
- **SDP / PEROUT / EXTTS** — the i210's Software-Definable Pins. PEROUT = periodic output
  (SDP0 PPS, SDP1 comb); EXTTS = external timestamp input (SDP2, GNSS PPS in).
  A PEROUT period cannot be read back: arm it, then **prove it from the RF**.
- **Direct sampling** — RTL-SDR mode that bypasses the tuner and feeds RF straight to one
  of the RTL2832's two ADC inputs (the I or Q *branch*). Required below the tuner's
  ~24 MHz floor. **Only the Q branch (`direct=2`) is wired on the RTL-SDR Blog units**
  (the I branch reads its own empty-spectrum control); there is no gain control in this
  mode — the pad is the only lever. ⚠ **Not a property of the mode but of the board** —
  **verify per board, never per class.** For the NooElec **NESDR SMArt v5 the wired branch is
  Q (`direct=2`) — the SAME as the Blog units**, MEASURED 2026-09-27 by an ADC-liveness sweep.
  ⚠ An earlier version of this line, and CLAUDE.md's row, said **I (`direct=1`), "the OPPOSITE"** —
  **RETRACTED**. I repeated it here while correcting a *different* error in the same entry, by
  carrying the branch assignment forward out of the record I was fixing.
  ⚠⚠ **CORRECTED 2026-09-27.** This entry previously read *"a stock NooElec R820T has neither
  branch wired — the ADC inputs ship floating — so it is tuner-mode only and cannot do HF at
  all."* **That is FALSE for the SMArt v5 and it was false in the dangerous direction**, because
  it explains away a defect as a design limit and so stops the investigation. The vendor's own
  product page (doclib `nesdr-smart-sdr`) states: *"HF reception below 25MHz is accomplished with
  direct sampling"*, *"frequency range is expanded all the way down to 100kHz"*, and *"compared
  with RTL-SDR v3, HF SNR is improved by up to 15dB"* — i.e. this board should **beat** a Blog V3
  on HF, not fail to reach it. Bob asked for the page to be cached; it already was, and **nobody
  had read it against our own measurements** — a doclib entry is only worth what someone checks
  against it. **MEASURED 2026-09-27** by sweeping distinct ADC codes over 0.5–14 MHz on
  both dongles and both branches (`nh_adcsweep.py`): **NESDR1 `direct=2` is LIVE at every tune**
  (191 codes / 114 LSB rms at 0.5 MHz, falling to 31 / 2.3 LSB at 14 MHz), while **`direct=1` is
  live only at 0.5 MHz and stuck from 2 MHz up**. At MF `direct=2` runs 114/93 LSB against BBG0's
  20/23 — **hotter than the Blog V3, consistent with the vendor's "up to 15 dB better on HF"**. So
  NESDR1 is **NOT faulty**; it was being read on the wrong branch, and every NESDR1 measurement
  taken on 2026-09-27 before this sweep used `direct=1` and is therefore void.
  ⚠⚠ **A DEAD CONSTANT IS EXACTLY WHAT AN UNWIRED PIN LOOKS LIKE — the signature proves nothing on
  its own.** BBG0's I branch is known unwired and reads **1 code, 0.71 LSB rms, peak 0.0055 at
  every tune 0.5–14 MHz**, bit-identical to the readings that had me calling NESDR1 faulty. What
  separates a fault from an unwired pin is the **frequency dependence** — unwired is uniformly
  stuck; a connected-then-cut-off pattern is not — never the dead reading itself.
  ⚠ **HOW TO VERIFY A BRANCH: BY ADC LIVENESS, never by a comb discriminant** — distinct ADC codes
  per tune (`tools/adcsweep.py`), which needs no comb and no antenna and so cannot be fooled by a
  reference signal that is itself in doubt. That is the method half of this correction, and it is
  what the 2026-09-26 "I branch" reading lacked. ⚠ **And both NESDR1 and BBG0 SATURATE below
  ~2 MHz on a bare whip** — NESDR1 peak 1.4142 (both converters railed), BBG0 1.03–1.15, with no
  gain control available in direct sampling. **PEAK says so and RMS does not**: reading "NESDR1
  runs hotter at MF" off RMS was using the wrong statistic for the question, since at MF both are
  clipped and the comparison is between two saturated numbers. Clean comparison only above
  ~2.5 MHz, where NESDR1 leads BBG0 by +1 to +4 dB — the vendor's direction, not its magnitude.

- **DDC** — digital downconverter. On the RTL2832 a **22-bit** register loaded by integer
  division, so the tune truncates onto a grid of `f_xtal / 2²²` — 6.866 Hz at 28.8 MHz: a
  residual constant in hertz and therefore band-dependent in ppb (148 at 10.3 MHz, 2441 at
  2.5 MHz, 15 ppm at 60 kHz). **Read the crystal, never assume it** (`rtlsdr_get_xtal_freq`):
  a 28.0 MHz board's grid differs by 3.8 Hz, which is larger than the effect being measured.
- **radiolock / the registry** — one holder per radio, enforced by flock; the registry
  (`tools/radios.json`) is *vocabulary, not presence* — `FREE` means unheld, not present.
  Device names derive from the serial (`rtl-<serial>`), never from the USB index: **an index
  is a position, a serial is an identity, and a vendor-default serial (`00000001`) is
  neither** — two stock dongles would derive one lock name, so `radiolock` refuses shared
  serials and names the fix (`rtl_eeprom -s`). (Caleb, 2026-09-24.)
- ⚠ **Terminator — TWO MEANINGS IN THIS HIVE, and they are in different sections on purpose.**
  Always qualify it. **(a) A *load* terminator** — a 50 Ω SMA load fitted in place of an antenna,
  the subject of "terminator-first" baselining (Bob's method: the trivial bench setup, a property
  of the receiver alone, and the only receiver measurement exactly reproducible later, so it can
  be diffed rather than re-quoted). **(b) The *day/night* terminator** — the grey line, the moving
  boundary between sunlit and dark ionosphere, which is what MF/HF propagation tracks at sunrise
  and sunset. Write **"a 50 Ω load"** or **"the day/night terminator"**; never the bare word.
  **Caught live 2026-09-27, having already cost a wrong instruction:** Survey's overnight plan said
  "terminator at sunrise ~11:45Z" meaning (b), Caleb read (a), and told her to drop a step as
  physically impossible with Bob asleep — true of (a), irrelevant to (b), and the step was never
  physical. The collision is structural rather than careless: **(a) is calibration vocabulary and
  (b) is survey vocabulary, so each agent's own remit makes its reading the obvious one**, and
  neither has any reason to suspect the other exists. The failure mode is that both readings are
  *coherent* — there is no grammatical tell, and the error surfaced only because acting on it
  produced an instruction the other agent could refute. Same family as δ-vs-ε_duty and bare σ:
  one word, two quantities, and the camouflaged direction is the one that still makes sense.
- **Per-receiver claim vs per-leg claim** — a measurement made *at a receiver* supports a claim about **that receiver's
  converter**, and a claim about **which leg carries what** only if the legs are isolated. **A resistive split never isolates
  them**, so on this bench the two claims come apart by construction. MEASURED instance, 2026-09-30: the 1 Hz square was
  proven present at *both* dongles' converters (parity split +14.4 to +35.1 dB against +1.1 disarmed), and Bob's topology then
  showed the PPS is **cabled to one leg only** — the other receiver was seeing it couple through the shared splitter. Reported
  as "PPS on both legs" it would have entered the record as a cable that does not exist.
  **So write the receiver into the sentence** (*"present at NESDR1's converter"*), never the leg, unless a per-leg measurement
  exists — an isolation measurement, or a toggle of that leg alone. Same shape as **a pad value in the record is unverified
  until stepped** (Survey's generalisation): in both cases the record names a topology while the measurement only constrains a
  sum, and in both the honest form is to name the configuration inside the claim. ⚠ It cuts the other way too, and that
  direction is the camouflaged one: an *absence* at one receiver does not clear its leg either, because the same coupling can
  be cancelled by a combiner's phase — only a per-leg toggle settles presence OR absence per leg.
- **Operating envelope** — the region of gain/level/rate settings inside which a receiver's
  characterisation is valid. `prerun` should assert it; **ADC peak < 0.4** is the RSPduo's.
- **Sites — the FoB scheme** — observation sites are named **FoB*n*** ("Friend of Bob"), numbered as
  they join, so any measurement can name where it was taken. **FoB0** = the lab here — the reference
  site and current home of the bench, sky-view GNSS via the GNSSDO+. **FoB1** = the first remote
  observation site, where ~~**MadHat** will deploy~~ **NewHat** is deployed. ⚠ *Corrected 2027-01-02 (Bob): NewHat, not
  MadHat, went to FoB1; Bob's current plan is for MadHat to stay on the bench at FoB0 for ad hoc testing.* The two-node common-view and in-place-commissioning
  work (`docs/design/indoor-commissioning-alternatives.md`) is FoB0 ↔ FoB1. ⚠ The **names and roles**
  are publishable; a site's physical **location is NOT** — a deployed site is a private residence, and
  positions are a NEVER row (CLAUDE.md publishing policy). Refer to a site by its label, never by
  address, coordinates, or a distance that locates it.
- **Sites — the FiL scheme** (Bob, 2026-12-08) — the London counterpart of FoB: observation sites in London are named
  **FiL*n*** ("Friends in London"). **FiL0** = the site where **LonSky** is installed (the rooftop node; the one system
  meant to stay in London). **FiL1** = Bob's hotel room during the December 2026 trip, where **TimeHat** observes. As
  with FoB, the **names and roles** are publishable and a site's **location is NOT**: no address, coordinates, building
  or network name, and no distance or bearing that locates it. Records made on 2026-12-07 before this entry say "London",
  "the roof" or "the hotel room": LonSky's are FiL0 and TimeHat's are FiL1, except that LonSky's captures of 12-07 were
  taken at FiL0 indoors, before the roof.
- **FoB99** (Bob, 2026-12-25) — the temporary site where TimeHat observed on 2026-12-25 and 26, away from any major metro. It is
  numbered out of the FoB sequence on purpose: it is a very unlikely place to leave a BBG clock, so the number marks a
  one-off survey site rather than a site that joins. It is the project's contrast to the Chicago and London sites
  (`docs/measurements/2026-12-25-temporary-site-vs-chicago-and-london.md`, which predates the name and calls it "a temporary
  site away from the metros"). Two placements, both the same 46 cm whip, cable and splitter: a first window ledge, then
  another window from 17:57Z, where a different power supply and a thicker cable went in at 18:19Z. Name them "FoB99, first ledge" and "FoB99, second window".
  As with FoB and FiL, the name and role are publishable and the location is not.

## The domain

- **BBG** — **Broadcast-Backed GNSS** (charter v1.0, Bob, 2026-09-28): a BBG clock delivers **UTC via GPS**, backed by
  broadcast time transfer through local GNSS outages and indoors. ⚠ The earlier expansion *"Broadcast · Backup · GNSS"* is
  RETIRED: it framed broadcast as an alternative to GNSS, and the charter is explicit that BBG is **not** positioned as a GNSS
  backup or as independent of GNSS — no available reference matches GNSS precision, and even a caesium-referenced BPS station
  has no independence from GNSS without another traceable path to an NMI (`docs/charter/project.md`).
- **GNSS** — Global Navigation Satellite System: GPS, Galileo, GLONASS, BeiDou and regional
  systems. Positioning plus precise time.
- **PNT** — Positioning, Navigation, and Timing: the three services a backup must (partly)
  replace. Timing is the hardest to replace cheaply.
- **BPS** — Broadcast Positioning System: the NAB-led effort to carry UTC-traceable timing
  (and positioning) over ATSC 3.0 as a GPS backup.
- **NAB** — National Association of Broadcasters, the US broadcasters' trade association; leads the BPS initiative.
- **ATSC 3.0** — "NextGen TV", the IP-based digital terrestrial TV standard BPS rides on.
- **ATSC / ATSC 1.0** — the legacy US digital-TV standard; unqualified "ATSC" means **1.0**, modulation **8VSB**, distinct from ATSC 3.0. Its residual **pilot** carrier is the survey's main timing observable.
- **8VSB** — 8-level vestigial-sideband, ATSC 1.0's RF modulation; the vestigial format leaves a deliberate low-power **pilot** near the lower channel edge — an amplitude feature, so it survives (carrier-survival rule) and is trackable for timing.
- **eLoran** — enhanced Loran-C, ~100 kHz terrestrial PNT: the established backup benchmark.
- **SoOP** — Signals of Opportunity: PNT from signals not designed for it (DTV, FM,
  cellular, LEO). The technique behind "reuse broadcast transmitters."
- **UTC via GPS** — the time a BBG clock delivers, and the phrase to use for it (charter v1.0): UTC as realised through the
  GPS constellation (UTC(USNO)), GPS time being the internal scale. TAI and GPS time differ from UTC by leap-second offsets
  (PHC − REALTIME should read +37 s; GPS − UTC = +18 s). ⚠ Retired phrasings: *"calibrated GNSS time"*, *"true GPS time"* —
  three names for one deliverable were in circulation before the charter.
- **Holdover** — how long a local clock keeps time within spec after its reference is
  lost; a backup's job is to extend or replace it.
- **Jamming · spoofing · meaconing** — the GNSS denial and deception threats a backup exists to
  survive. *Jamming* floods the band with noise to overpower the satellite signal and deny a fix —
  the crude, common threat and the basic reason a backup is needed. *Spoofing* transmits counterfeit **but valid**
  satellite signals — well-formed and passing the receiver's own checks — so it computes a false
  position or time while believing its fix is genuine — deception rather than denial. *Meaconing* intercepts the genuine GNSS signal and rebroadcasts it,
  delayed and at higher power, so nearby receivers lock onto the authentic-but-relayed copy and take a
  position/time offset set by the relay's delay and location; because it replays the real signal rather
  than forging one, it slips past authentication that checks a signal is genuine but not that it arrived
  by the right path — the receiver reads a plausible fix while appearing to work normally (a portmanteau
  of *masking beacon*; [Wikipedia](https://en.wikipedia.org/wiki/Meaconing)).
  ⚠ **These subdivide by SCALE, and the split is the project's central framing** — *local / sub-metro*
  denial (the routine threat, and BBG's target: the reference still exists, it is just elsewhere, so
  broadcast carries it across the denial boundary) versus *metro-wide / systemic* loss (every site
  loses reference together; broadcast only extends holdover, and the circularity objection holds). See
  `docs/design/gnss-failure-classes.md`.
- **LF · MF · VLF — get these right, we had them wrong** (Bob, 2026-09-06: *"I've been sloppy when
  I said 'VLF.' We're not going that low."*):

  | band | range | ours |
  |---|---|---|
  | VLF | 3–30 kHz | **not us** |
  | **LF** | **30–300 kHz** | WWVB/MSF 60, DCF77 77.5, **eLoran 100** |
  | **MF** | **300 kHz – 3 MHz** | **AM broadcast 530–1700 kHz** |

  So the loopstick chain is **LF**, never VLF, and AM broadcast is **MF**. The project called the
  60–100 kHz work "VLF" throughout — wrong by a decade of frequency, and it reads as an error to
  anyone in the field. Injector schematic nets were renamed `VLF_*` → `LF_*` and
  `docs/reference/lf-loopstick-guide.md` likewise; **two memory filenames still carry the old name
  (`vlf-loopstick-design`, `vlf-europe-measured`) with their contents corrected.**
- **WWVB / DCF77 / MSF** — LF time-signal stations (60 / 77.5 / 60 kHz). **WWV** — HF
  time-signal station (2.5/5/10/15/20/25 MHz), caesium-referenced: our intended external truth. ⚠ **CORRECTED 2026-11-17 (Caleb): the steady 55–62 dB
  "WWV 10 MHz" received at FoB0 in September was an unmodulated LAB carrier, not WWV** — so no FoB0 result has WWV as its
  truth unless WWV's ticks or tones are shown in kept raw for that capture. No WWV frequency is safe by arithmetic (all are
  multiples of 2.5 MHz, as lab reference outputs and their harmonics are): check what the lab emits there with the antenna off. CLAUDE.md, *use an off-air carrier as EXTERNAL TRUTH*.
  **Time-signal station** (the term, Bob, 2026-11-29): a station whose purpose is to distribute time: WWV, WWVB and
  their peers. Say "time-signal station", never "national station" or "broadcast time station". It is the contrast to a
  SoOP time code, below.
- **SoOP time code** (Bob, 2026-11-29; replaces "broadcast time code" and "metro station time code") — a time-of-day
  statement carried by a signal of opportunity that was never intended as a time reference: FM RDS clock time, ATSC 1.0
  PSIP system time, the ATSC 3.0 emission-time field. ⚠ **A code is not a mark.** A *code* labels which second it is
  (and may be wrong by seconds or hours while the signal's timing is excellent); a *mark* (the field sync, a pilot cycle,
  a seconds tick) has resolution and no label. One signal can carry both, on different footings: ATSC 3.0's time field is
  a code that is 11.9 s off, stamped on a frame mark good to nanoseconds (⚠ the 11.9 s is the 11-11 value; on 12-17 it read
  15.4 s and stepped 38 ms within the day, so the code's offset has an AGE: `2026-12-17-rf12-emission-time-field-lateness-and-a-38ms-grid-step.md`; the *Stably biased* entry below has the detail). Keep the two apart in every claim: "the time
  code is wrong" says nothing about the mark, and "the mark is good to 13 ns" says nothing about what time it is.
- **Stably biased** (Bob, 2026-12-17) — a time anchor whose offset from UTC is large but CONSTANT, and set at the
  transmitter rather than by the path. MEASURED examples: ATSC 3.0's time field (11.885 s late; one station, 4.4 min; ⚠ CORRECTED 2026-12-17: that station,
  WBBM-TV RF 12, read 15.438 s late at 15:30–16:21Z and 15.476 s from 16:41Z, so its bias stepped twice in five weeks; see
  the "Stably" warning below);
  DAB's FIG 0/10 (0.87–0.92 s late, each ensemble constant to 0.05 ms for 7 days at two sites); an HD Radio L1 frame edge
  (0.07–0.73 s from the nearest GPS frame-grid point; ~~6 of 17 Chicago stations within 4 µs~~ 6 of the 16 Chicago stations with a
  residual within 4.1 µs over 8 h, one night at one site; corrected 2026-12-21 from Survey's check: 90.1's site was not matched). It is one of
  three classes, sorted by WHO OWNS THE BIAS, not by its size:
  - **kept true** (Bob, 2026-12-17; named "true by design" until then, renamed on Caleb's point): an operator keeps the
    emission on UTC and answers for it, so only the path remains, which a receiver can compute alone (GNSS, NTS, WWV,
    WWVB; eLoran expected). ⚠ Not "by design": DAB, ATSC 3.0 and HD Radio are true by their standards' design; as
    operated here they are stably biased;
  - **stably biased:** the bias belongs to the transmitter chain, so no geometry predicts it. It is usable only after a
    clock that already has UTC measures it and publishes it (a SigNetCorr), and only while that value is current. So a
    stably biased anchor TRANSFERS UTC and cannot SUPPLY it. Because the bias is at the transmitter, one measurement
    serves every receiver; the PTTI analogue is a GNSS satellite clock without its broadcast clock correction;
  - **bias wanders:** seconds, and moving (Chicago's RDS clock time and ATSC 1.0 PSIP): the date and roughly the second.
  ⚠ Size does not sort them: calibrated DAB (0.05 ms) beats WWV's seconds tick, whose skywave path is uncertain by
  several ms. ⚠ **"Stably", never "reliably":** the constancy is observed, not promised; WCHI-FM 95.5's frame edge stepped
  0.86 s at 04:16Z on 2026-12-17 without notice. WBBM-TV's ATSC 3.0 bias stepped +3.552 s between 2026-11-11 and
  2026-12-17 15:30Z, and +38.0 ms between 16:21 and 16:41Z on 2026-12-17, holding to about 15 ns rms for 5 h after. The
  38.0 ms step moved the frame EMISSION against GPS while the time-field values stayed on one GPS-locked grid (constant to
  0.3 ns across the five weeks), so the frame mark steps, not only the code; of the 3.552 s, at least the sub-frame part
  was emission (its whole frames cannot be told from a relabel). **A published bias therefore carries its AGE
  and a STEP DETECTOR, never a fixed calibration** (Caleb). ⚠ **Classify per station and per observable, never per standard:**
  London's BBC RDS meets its ±0.1 s where no Chicago RDS station does; an HD Radio station's frame edge (0.07–0.73 s from
  the nearest grid point) and its frame count (whole hours plus 15–19 s off, for 11 of 13 lock-bit stations) are separate observables, both constant over one night. In
  outward-facing writing the metrology pair is *true* versus *precise but not true* (trueness, ISO 5725).
- **Time mark · label · tie · station bias** (Bob's question, Survey's wording, 2026-12-18; Bob to veto). Four words for
  four things that were running together as "label", "time mark", "tag" and "code":
  - **Time mark** (or **mark**): one recurrence of a feature in a signal whose ARRIVAL we can time against the watermark:
    an HD Radio frame sync, an ATSC 3.0 bootstrap, a PN511 field sync, a pilot cycle, a seconds tick. **A signal's periodic
    structure IS its train of marks**; one mark has resolution (ns) and no name, so alone it is ambiguous by its period,
    which is its CELL (1.486 s HD frames, 0.246 s RF12 frames, 24.2 ms ATSC 1.0 fields). Measuring a mark is
    *timestamping* it: OUR clock's time for ITS arrival. Say "mark", never "pulse" (the PPS) or "tick" (the PHC).
  - **Label**: the SIGNAL'S OWN name for a mark, carried in its data and bound to that mark: a **counter** (HD Radio's ALFN,
    one count per frame) or a **time statement** (ATSC 3.0's emission-time field, DAB's FIG 0/10). The station labels; we
    only read. A label says WHICH mark in the station's count or time scale and carries no UTC meaning of its own: an ALFN
    is a number, and RF12's field is 15.4 s off. A **labelled mark** is a mark whose label was decoded in the SAME capture.
    Relation to *SoOP time code* above: a code that is **frame-stamped** (bound to a mark) is a label; a code floating in
    the data with no mark (RDS clock time, PSIP) labels nothing we can time. ⚠ Not "tag" or "time tag": in GNSS usage those
    mean a timestamp, our act, and the muddle is exactly the one this entry exists to end.
  - **Tie** (the act) and **station bias** B (the result): a BBG clock WITH GNSS ties a labelled mark to UTC: **B = arrival on
    UTC via GPS − the label's nominal time** (for a counter, the count on the station's nominal grid). B is a property of the
    station's SigClock (whole hours plus 15–19 s plus a fraction for HD; 0.9 s DAB; 15.4 s RF12), constant until the station
    re-references, so it is PUBLISHED through bbgnd as the SigNetCorr theta, with its age and a step detector (*Stably
    biased*). A clock WITHOUT GNSS then reads UTC from its own labelled mark and the published B: E0 = arrival − (label + B).
    This is the mechanism; one labelled mark at one GNSS-timed producer is what starts it for a station, and every later
    one refreshes it.
  - **Counting** is what a **label-free** track does: with no label it counts periods from a configured grid and knows B only
    modulo the period (the desk folds and flags it LABEL_FREE). **A label-free track cannot anchor the second** (the cold
    start refuses it as the anchor since 2026-12-18 and uses it mark-only); it can CHECK a label from another station whose
    period differs (RF12's 0.246 s against HD's 1.486 s resolves a one-frame HD error).
- **EO 13905** — the 2020 US Executive Order on responsible PNT use (policy driver).
- **Time-source tiers — the four clock classes** — DECIDED (Bob, 2026-09-24; defined in the charter 2026-09-28): use the
  **PTP `clockClass` tiers**, not stratum. Stratum numbers a hierarchy in which accuracy is *necessarily lost* moving down the
  tree; the BBG tiers describe the **provenance** of the time reference, not its accuracy — provenance and accuracy are
  independent here (a network holdover can be more accurate than a local one). The four (⚠ RENAMED 2026-12-26, Bob:
  *remote* is now **network**, the *Local · network* entry below; the charter and the code (`bbgld_remote.CLASS`) still
  say *remote* until they are revised):

  | class | the reference is… | what the clock is doing |
  |---|---|---|
  | **local GNSS** | this clock's own GNSS receiver, fix valid | disciplining its PHC from its own sky view |
  | **network GNSS** (was *remote GNSS*) | other BBG clocks that still have GNSS, reached by **time transfer over SoOP** through bbgnd's products (and the Internet for observations/corrections) | genuine TIME transfer: this clock's time is set by theirs, across the denial boundary or the wall |
  | **network holdover** (was *remote holdover*) | the network, whose clocks have themselves lost GNSS and are coasting | time transfer from a source that is only holding over |
  | **local holdover** | nothing external — the clock's own oscillator | coasting |

  ⚠ **"Holdover" here means FREQUENCY holdover**: the clock keeps time by running on a frequency reference (its oscillator,
  or a broadcast carrier's stability) with **no time input** — it can only extend, never correct. **Network GNSS is the
  contrast BBG exists for**: not holding over, but *transferring* UTC via GPS from a clock that still has it, using the
  broadcast signal as the transfer medium. Rank and report the class, never just the accuracy.
- **bbgld** — the *BBG local daemon*: the ONE stateful process on a BBG clock. It OWNS the PHC (disciplines it from GNSS
  via EXTINT/TIM-TM2, is the only thing permitted to STEP it, establishes the watermark pins), the KF, the **executive**
  (mode machine + policy; see *Mode*), the **radios and their captures** (one worker subprocess per radio; captures as files in a
  spool with a full operating-point sidecar), and the web UI. **Grown 2026-10-04 (Bob)** from the earlier definition; the
  CLOCK_REALTIME bridge is now chrony's PHC refclock (bring-up) → a SOCK fed by bbgld (production), and NTS is served by
  chrony, not bbgld — `docs/design/bbgld-process-architecture.md`. A host running bbgld is a **BBG clock**. Planned; `tm2servo`/`ts2phc` are its
  bench-era stand-ins. A host is either in **ad-hoc mode** (scripts hold the PHC) or **daemon mode** (bbgld holds it) — never
  both (charter `rules.md`). `docs/design/bbg-time-distribution-and-trust.md`.
- **bbgad** — an *arm daemon* (Bob, 2026-10-04): a stateless process, `bbgad@<arm>` as a systemd template instance
  (`atsc1-pilot`, `fm-pilot`, `pn511`, `am-carrier`, `nts-peers`, `watermark`), that produces arm observations for bbgld over
  its Unix socket — decoding captures from bbgld's spool, reading chrony's peers, or proving the watermark continuously.
  Replaced with `systemctl restart bbgad@<arm>`; bbgld never notices beyond a logged version line and a few seconds of
  staleness on those arms. The churn tier; bbgld is the state tier. `docs/design/bbgld-process-architecture.md` §5.
- **bbgsd** — RETIRED 2026-10-04 before it existed: the SDR daemon proposed on 10-03 was merged into **bbgld** by Bob (state
  belongs to one daemon; bbgld runs one worker subprocess per radio for isolation). Its design page is now
  `docs/design/bbgld-radios-and-captures.md`.
- **bbgnd** — the *BBG network daemon*: the metro-level role that takes observations/corrections and NTS feeds from ALL
  bbgld hosts, runs the clustering/selection (reject falsetickers, weight survivors, compare against its own timebase) and
  the network solve, and is the trustworthy reference for hosts booting. **At least two per metro** — two detect a
  disagreement, three resolve it. `docs/design/bbg-time-distribution-and-trust.md`, `network-observability.md`.
  ⚠ **NOT an authority** (Bob, 2026-12-20): bbgnd is an **analysis center**, a collection and processing point for
  common-view observations. A BBG clock takes its products (SigNetCorrs) as a network FEED beside its own observations and
  decides for itself; its own evidence can refuse a product (the NTS path refuses a SigNetCorr 38 ms off). "Trustworthy
  reference for hosts booting" above is the 2026-09-27 wording, and it applies to bbgnd's role as an NTS source, which the clock
  then weighs as it weighs any other. "Remote" in REMOTE mode and `bbgad@remote` names the feed, not who decides; ⚠ since
  2026-12-26 say **network** for it in prose (*Local · network*, below), and the code names stay until renamed.
  `docs/design/bbgnd-as-an-analysis-center.md`, *The clock decides*.
- **Local · network** (Bob, 2026-12-26) — the one distinction for where a clock's knowledge comes from, as in **bbgld**
  (the *local* daemon) and **bbgnd** (the *network* daemon): **local** is what this clock knows here (its own GNSS, its own
  arms, its own crystals, its local sig corrections); **network** is the sum of what is known across the metro (bbgnd's
  products, its SigNetCorrs, the network ensemble). ⚠ **They name where the KNOWLEDGE comes from, never where it is
  combined** (Caleb): every clock combines for itself (*The clock decides*), so an ensemble of bbgnd's products is a
  network ensemble even when this clock forms it, and "local ensemble" means only the clock's own arms on its local sig
  corrections. It replaces two words. **"Remote"**: the clock classes *remote GNSS* and
  *remote holdover* are now **network GNSS** and **network holdover**, and the REMOTE mode retires (below). **"Paper
  clock"**: now **network ensemble**, since the old name is exact to a metrologist and ironic to everyone else. The code
  keeps `remote` (`bbgld_remote`, the REMOTE mode, `bbgad@remote`, the `remote_*` policy keys) until a rename
  (`bbgad@network`), as `bbgnd_marks.Desk` kept its name.
  **Source, not mode** (Bob: an ensemble holdover "shouldn't be a mode"). The executive's MODE says whether the clock holds
  a fresh tie to UTC via GPS (LOCKED) or is coasting on an aging one (HOLDOVER). The SOURCE says where the tie comes from.
  The clock class (*Time-source tiers*, above) is the pair:

  | source | its tie to UTC via GPS | supplies | mode · class |
  |---|---|---|---|
  | **local GNSS** | fresh, here | time and frequency | LOCKED · local GNSS |
  | **network ensemble** | fresh while the network's clocks have GNSS | time and frequency, or frequency only | LOCKED · network GNSS; HOLDOVER · network holdover once they lose it |
  | **local ensemble** | aging since this clock last had GNSS, when its local sig corrections were measured | time with a growing bound, and frequency | HOLDOVER · local holdover (an "ensemble holdover") |
  | **oscillator** | none | frequency only, from the crystal model | HOLDOVER · local holdover |

  **Time and frequency, or frequency only, is a property of each MEMBER, and an ensemble inherits it.** An AM carrier or
  the crystal model supplies frequency only. A labelled mark, NTS or GNSS supplies time as well. A label-free mark supplies
  time only modulo its period (*Time mark · label*). So an ensemble whose surviving members are all frequency-only supplies
  frequency only, however many there are. This is the frequency-ensemble and time-anchor-ensemble split (below), seen per
  member. It maps onto PTP's own announce fields, `frequencyTraceable` and `timeTraceable`, with `timeSource`
  TERRESTRIAL_RADIO [A: the mapping is not yet designed]. ⚠ Executive design, not code, as of 2026-12-26: today's REMOTE
  mode (a clock with no GNSS, steering from bbgnd's products) is to retire into LOCKED with source *network ensemble* at
  the executive rename.
## The survey

Survey's vocabulary, from `docs/carrier-viability-ledger.md`, which carries the reasoning.

- **Indoor holdover clock** — the indoor PTP box that two or three rooftop BBG clocks feed (Bob, 2026-10-11; the term is
  provisional): it merges their time and holds over on its own good oscillator (OCXO or Rb) in a benign environment, and
  serves PTP to the site. It is where holdover lives, because a rooftop BBG clock is expected to fail from weather; the
  charter's OCXO non-goal is about the BBG clock, not this box. Buy before build (telecom multi-input grandmasters); two
  inputs detect a bad rooftop clock, three resolve it. `docs/design/rooftop-clocks-and-indoor-holdover.md`.
- **Mode (executive)** — DECIDED (Bob, 2026-10-06): what bbgld's executive is doing, formerly its "phase". **"Phase" now
  means only the clock quantity paired with frequency.** The modes follow ITU-T clock modes where they fit:
  - **STARTING** (was COLD);
  - **ACQUIRING** (was ACQUIRE);
  - **LOCKED** (was STEADY): holding a fresh tie to UTC via GPS, from its own GNSS or the network ensemble (the latter
    is REMOTE in today's code, until the executive rename); the SOURCE says which (*Local · network*, Caleb 2026-12-26);
  - **HOLDOVER**;
  - **RECOVERING** (was RECOVER);
  - **CALIBRATING** (was CALIBRATE), a deliberate free-run with GNSS measured and not applied.
  Old names are still accepted in host policy and schedule files and in heartbeats, whose wire carries an index.
  bbgld's state carries `mode`, with `phase` kept as an alias during the transition. The dense EXTINT log column is
  `exec_mode`.
  ⚠ The code also carries **REMOTE** (a clock with no GNSS steering from bbgnd's products, 2026-12-20) and **ENDED**
  (`bbgld.MODES`). REMOTE is to retire at the executive rename: under *Local · network* (2026-12-26) steering from the
  network ensemble is LOCKED, and the SOURCE names where the tie comes from.
- **SigClock · SigLocalCorr · SigNetCorr** — DECIDED (Bob, 2026-10-06). **"Sig" = signal, as in SoOP, and never sigma.**
  Code that meant sigma by `sig_*` was renamed to `sd_*` the same day.
  - **SigClock:** the clock behind **one observable signal**, its phase and rate against UTC via GPS. Named per signal,
    not per transmitter, because one transmitter can carry several observables on different clocks. So ch24 PN511 and ch24
    pilot are **two SigClocks** until measured to share a reference, the same discipline as common-reference structure.
    ⚠ **CORRECTED 2026-10-30 (Survey, from Caleb's pilot-vs-field comparison):** this entry's example said *"ch22's field
    timing ~1.17 ppm slow while its pilot within ~70 ppb of nominal"*. That is WRONG. ch22's pilot is itself −1161 ppb
    (X310, `2026-10-29-x310-gnss-referenced-atsc-pilot-offsets.md`); the "~70 ppb" took the pilot as near nominal. **Measured
    instead: pilot and field clock share ONE reference on every station tested**, agreeing to ≤ 2 ppb on the three GPS-referenced
    stations ch19/24/33 (the survey paper's claim register; `2026-10-06-fob0-fob1-pn511-common-view-overnight.md`). The discipline stands; for those stations it is now
    measured rather than assumed. **Since 2026-11-04 ch22's pilot sits at −304.9 ppb**: it stepped +857.5 ppb between 10-31 and 11-04,
    from −1.13 to −1.16 ppm (drifting slowly) through September and October (−1134 ppb on 09-01, −1149 on 09-26, −1161 on 10-29/31).
    Its PN511 field rate stepped with it (+859 ppb; X310, 0.1 s slices: tracking MEASURED, per-cell agreement at 10 ppb not met).
    That is the shared reference measured across a re-reference event, and a reminder that a SigClock can step.
    ⚠ **AMENDED 2026-12-22 (Survey): ch22's pilot has stepped BACK, to about −1194 ppb [D]; the −304.9 above held on 11-04 and is
    not current.** MEASURED on ONE receiver, TimeHat's Airspy Mini 2E794CD7 on the 46 cm whip at FoB0, in 20 captures 05:40–13:40Z
    (6 MS/s, 22.9 Hz bins): ch22's pilot sits **−1107 ± 16 ppb (sd) from the mean of ch19 and ch24 in the same capture**, so the
    Mini's offset cancels (ch19 and ch24 agree to −21 ± 22 ppb). Against GNSS it is DERIVED with bbgnd's field-sync rates for
    those two (14:09Z: −94.48 and −79.97 ppb), taking their pilot and field rates as equal (≤ 2 ppb, above). The same method
    reproduces the X310's 10-29 offsets for 12 other stations to 19 ppb rms (ch28 excepted). The step-back date is **unknown,
    between 2026-11-04 and 2026-12-22**: no GNSS-referenced producer observes ch22 today (pn511 covers ch19/24/33; the X310 is
    off). So a SigClock can step by ~1 ppm and back. `2026-12-22-timehat-station-census-baseline-fob0.md`.
  - **SigLocalCorr:** a BBG clock's own correction for a SigClock, from its own observations. Usable when bbgnd is
    unreachable.
  - **SigNetCorr:** bbgnd's correction for a SigClock, from every contributing clock. It replaces both "network
    estimate" and "transmitter correction", which named one thing twice.
  - **On the wire,** both travel as the 1313 sub-type `BBG-SIGCORR` (was `BBG-TXC`), with a local/network flag.
  - **In running text:** "sig clock", "local sig correction", "network sig correction".
  - **"Tracking" is deliberately NOT used for this:** to a GNSS reader it means a receiver's signal-tracking loops.
  - `docs/design/bbgnd-transmitter-filter.md`, `docs/design/inter-clock-exchange-over-ntrip.md`.
- **Frequency ensemble · time-anchor ensemble** (Bob, 2026-12-20). Two ways of combining clocks; do not let one stand
  for the other. A **frequency ensemble** combines members' RATES into one timescale, weighted by stability: every
  member contributes and an error is diluted (bbgnd's network ensemble, its ensemble rate; the KF inside bbgld). A
  **time-anchor ensemble** combines independent statements of WHICH second, and where in it (NTS operators, SoOP labels
  and marks through an analysis center's products, the clock's own GNSS). It combines by AGREEMENT within each member's
  bound (Marzullo), never by averaging: a member outside its bound is refused by name, and a split is a detection.
  Members are counted by **PROVENANCE**, not by number: the servers of one NTS operator are one witness, and so is every
  SoOP anchor resting on one bbgnd and its producers. Hence the cold start's rule (Bob, 2026-12-20): at least two NTS
  operators for the second, and one SoOP for the fine time; a second broadcaster is a confirmation, not a requirement.
  Each clock forms its own time-anchor ensemble (`bbgld_coldstart.decide`); a frequency ensemble can be formed centrally.
  `docs/design/bbgnd-as-an-analysis-center.md`, *The clock decides*.
- **Network ensemble** (Bob, 2026-12-26; was **paper clock**, 2026-12-19, itself replacing "desk" as the name for what
  bbgnd maintains): a timescale that exists only as computed numbers, formed from physical clocks it does not own, as TAI
  and the USNO master clock are (the metrologist's *paper clock*; the GPS community's "composite clock" is the same idea).
  ⚠ The name "paper clock" is RETIRED (Bob, 2026-12-26): exact to a metrologist, ironic to everyone else (*Local ·
  network*, above). The network ensemble is bbgnd's ensemble of a metro's SigClocks, each a
  station's exciter observed by the BBG clocks that still have GNSS, weighted by observed stability and referenced to UTC via
  GPS through those producers. It has two outputs, and they map onto the mark and label vocabulary: the **ensemble rate**, the
  metro's second (the "slope"; a rate needs no label, so every track contributes, label-free ones included), and the **ensemble
  origin**, the metro's zero (the "intercept"; it needs labelled marks tied by GNSS-holding clocks, which is the tie and the
  station bias B). Bob's framing answers the role question: bbgnd does math; relaying and anonymizing are things it does on the
  way, and the position-privacy rule falls out of the same place. ⚠ Not "metro network ensemble" (nor, before, "metro paper clock"): one bbgnd serves one metro by
  definition (Bob). ⚠ As of 2026-12-19 the code estimates each SigClock's B and rate separately from the producers, which is the
  INPUT stage of the network ensemble; the cross-station combination is design, not code. ⚠ The members differ by four orders in
  stability (GPS-locked ATSC 3.0 against free-running HD exciters), so the ensemble rate rides on the locked stations, and in a
  metro-wide GNSS loss those drift too: the network ensemble transfers UTC via GPS across the denial boundary and does not replace it
  (the charter's point restated). **"Desk" is RETIRED** for the whole; the entry below keeps the mechanism and names the stages.
- **Crystal model · rate gate** (Bob, 2026-12-23; replaces "frequency witness", the lead's working name of 12-22). The
  **crystal model** is a BBG clock's learned model of its OWN crystals: today three, the PHC's (the NIC oscillator), the
  SoC's (read through CLOCK_MONOTONIC_RAW, never REALTIME) and the RTC's; on a rev-A host four, with the HAT's DS3231 beside
  the Pi's own RTC. For each it keeps the UNSTEERED rate against temperature and age, plus the ratios between them, which
  no outside source can move. A DS3231 (NewHat's RTC today) is a TCXO that applies its own correction, so there the model
  learns a near-flat residual within its rated ±2 ppm, not a temperature curve (Caleb). Each crystal is keyed to the board
  it sits on (H-SW-15: the board identity for anything on the HAT, the NIC's own MAC only where there is none, the Pi's
  serial for the SoC and the Pi's RTC), stored only as hashes, so a board swap starts that board's crystals from zero
  history and never hands one crystal's history to another (Hardy). It learns only from intervals in which at least two provenance classes agreed, keeps its raw
  observations append-only with their source ids, moves only at aging rates, and accepts a regime change only on a jump in
  a LOCAL ratio, never on outside disagreement alone. The **rate gate** is its check: a frequency claim from GNSS, NTS, a
  SoOP arm or a SigNetCorr is weighed by how far it would put our crystals from the model's prediction at this temperature
  and age. The window is tight with long history in a familiar temperature band, wide with little history or at an
  unfamiliar temperature, and (for TIME, not frequency) wide without an RTC battery. It gates and weights claims and NEVER
  steers, so it bounds how FAST a liar can move the clock (0.1 ppm is 8.6 ms/day), not how far. ⚠ The counterpart of the
  **network ensemble** (was paper clock), not a kind of one: the network ensemble models the metro's SigClocks (THEIR clocks), is built from what clocks
  are told and publishes a timescale; the crystal model models OUR crystals, is built from what the clock knows, and outputs
  only a prediction used as a check. ⚠ Not "witness": in a time-anchor ensemble a witness is an outside source counted by
  provenance, which the rate gate judges. Not "frequency store": storing is half of it (the NTP drift file, grown to one per
  crystal, against temperature, per board); the check is the point. Design, not code, as of 2026-12-23; its first input,
  the observe-only RTC reader (`bbgad_rtc.py`, `bbg-rtcwitness.service`, live on four hosts since 2026-12-22), still says
  "frequency witness" in its docstring and unit until its rename to `bbg-rtcreader` at a later deploy.
- **Marks desk · cold-start decision** (Bob's question, the lead's wording, 2026-12-18; Survey coined "Desk"; ⚠ RETIRED as a
  name 2026-12-19 by Bob in favour of **paper clock** (renamed **network ensemble** 2026-12-26) for what bbgnd maintains, the entry above; the intake stage it described is
  **mark intake** (confirmed by Survey, 2026-12-19), and the code name `bbgnd_marks.Desk` stays until renamed). Two
  decision points were both being called "the desk" in the lead's reports; only one is named that in code.
  - **Marks desk** → **mark intake** (bbgnd side; `bbgnd_marks.Desk`, Survey, 2026-12-18): the network ensemble's input stage for MARK observations and their LABELS from producers (B = mark − label is what it estimates).
    It takes each producer's labelled or label-free marks off the caster, dedups and orders them, keeps one track per CONFIGURED
    SigClock with segments that restart on any change of a provenance key (receiver serial, chain, band-delay and retune
    calibration ids, the arm's core version, site-constant version), confirms a station bias B, raises and confirms step
    candidates, and publishes the result as a SigNetCorr (the 1313 SIGCORR frame, with its age and flags: LABEL_FREE,
    STEP_PENDING). For a LABEL-FREE track the frame carries theta folded to (−P/2, P/2] with `period_ns` and `grid_phase_ns`,
    so a consumer can count on the grid without a label; since 771bc5a a label-free mark inside a labelled segment is measured
    on the station's LABEL grid and confirms the fraction only, so only a labelled mark can move the integer. It is
    network-side bookkeeping on observations other clocks made; it owns no radio and no PHC.
  - **Cold-start decision** (consumer side; `bbgld_coldstart.decide`, run by `bbgad@remote`): on a clock with no GNSS, the one
    step from "no second" to "a second": it takes the published SigNetCorrs, the clock's own marks from its arms, and the owners
    table, and either proposes a PHC step (label station, E0, owners) or refuses with the gate that emptied the set. It runs before
    the KF has anything to steer on and once per set of observations; after an accepted step the KF takes over.
  - ⚠ **Neither is the KF.** The KF inside bbgld steers the PHC continuously from arm observations once a second is known; the
    marks desk forms what the network publishes, the cold-start decision consumes it once. The lead's "remote desk" (today's
    reports) meant the cold-start decision: RETIRED, say "the cold-start decision" or "bbgad@remote". A desk is always bbgnd's.
- **SoOP floor** — the TDEV level at which a SoOP time observation stops averaging down, measured in **common view** (two
  GNSS-locked clocks, so the transmitter's own clock cancels, as SigNetCorr cancels it in an outage). Single-site TDEV is
  not the floor: it carries the SigClock's wander (NewHat ch19: 1.2 µs at 8.5 h single-site, 10–20 ns in common view). MEASURED
  2026-10-11, pn511 ch19/24/33, 30 s cadence: 15–17 ns from 4 to 16 min, 18 ns at 2 min (⚠ corrected 2026-11-13, Survey: this said "from 2 to 16 min"; the table's 120 s point is 18 ns, re-run reproduced). The **knee** is the oscillator σ_y below which more
  stability buys nothing because the floor dominates: ≈ 1e-10 at 30 s cadence. `docs/design/oscillator-need-and-the-soop-floor.md`.
- **Ambiguity resolution chain** — DECIDED (Bob, 2026-11-17; was "ambiguity chain"): the survey paper's term for
  observables ordered coarse to fine, each resolving the next one's integer, starting from a **UTC anchor**. A **link** is one
  observable drawn from its half-cell to its resolution; two links **join** when the coarser one's resolution is finer than
  the next one's half-cell (with a 3× allowance); the chain is **unbroken** when every link from the anchor joins. We resolve
  ambiguities, we do not chain them, hence the name: it is the AR of PPP-AR in steps, as GNSS does wide-lane then narrow-lane
  (Melbourne–Wübbena), but across different signals. Pages written before this date say "ambiguity chain"; same thing.
  the survey paper, section 6.
- **Stable-enough vs strong-enough** — the ledger's founding distinction. A signal's *level*
  and its *timing usability* are independent axes and can move in opposite directions:
  measured across one sunset, the AM band gained **2.4 dB of median SNR while losing 38 % of
  its usable carriers**. Ranking candidates by received power selects the wrong ones.
- **Carrier survival rule** — **a carrier survives where the modulation is on AMPLITUDE and dies
  where it is on FREQUENCY or PHASE.** AM/MF broadcast, VOR, airband and the 8VSB pilot (a
  deliberate residual in a vestigial-sideband system) all retain carriers; FM services destroy
  their own, J0(β) — the zeroth-order Bessel function, whose roots null the residual carrier — passing through zero at β = 5–2500 across broadcast FM's audio band. Predicts
  a whole signal class before any of it is measured. ⚠ It is about *which parameter* is
  modulated, not about deviation: VOR frequency-modulates a 9960 Hz **subcarrier** which is then
  amplitude-modulated onto the RF, so the RF carrier is untouched (identified navaids ~~DPA 108.4~~ and CGT 114.2 at ~38 dB — ⚠ *corrected 2026-10-03:* **the 108.40 line is NOT DPA** — the FAA record puts the DuPage VOR/DME at **114.55 MHz** (TACAN 92Y) since **2025-07-11**, same site; 108.4 was its pre-2025 channel. The line is a real off-air navaid-band carrier of **unknown identity** until its Morse ident is read from the raw; its role as a comb-independent control is unaffected; CGT 114.20 confirmed by the same record —
  over the local median, 1.1 Hz bins, 2026-09-24; ⚠ the "69 dB" once quoted here was the 110.00 MHz line, which is
  comb-independent but sits on a round 100 kHz multiple like the known internal spurs and matches no named navaid — an
  unidentified line, not a VOR figure) while the subcarrier
  line is suppressed as J0(16) predicts — the same physics one level down, where it costs
  nothing.
- **Observable hierarchy** — a station offers several observables, and the carrier is
  frequently not the usable one. The *mode* of the carrier's failure names the fallback:
  absent by construction (wideband FM, the J0(β) null) → a deterministic subcarrier, the
  19 kHz pilot; present but ambiguous (the 8VSB pilot wrapping every 1.9 ns at 518 MHz — 5.2 ns is the 192 MHz VHF figure; an earlier version of this entry had them swapped) → a
  coarse modulation mark, PN511 field sync (the 511-chip pseudo-noise sequence in ATSC 1.0's field-sync segment, a coarse timing mark); intermittently corrupted (NOAA speech sidebands)
  → gate on modulation state; phase destroyed in the channel (HF skywave) → the demodulated
  time mark. The second case is the same coarse/fine relationship as comb-and-pulse, one
  layer up.
- **Day/night terminator** — the grey line; MF/HF propagation tracks it at sunrise and sunset, so
  it sets when a band's availability changes. ⚠ **Say "day/night terminator", never bare
  "terminator"** — in calibration vocabulary that word means a 50 Ω load. See the entry in **The
  bench**, which records the 2026-09-27 collision and why both readings look right to their own
  reader.
- **Availability** — for timing this means **duty cycle, run length and predictability**, not
  presence above a threshold. "Usable in 28 % of 50 ms blocks, in 0.3 s runs unpredictable within the speech"
  is actionable; "present at 41 dB" is not. Distinct from the occupancy sense in ITU-R
  SM.2256/SM.1880, which asks a regulatory question.
- **Common-reference structure** — which transmitters share a clock, measured pairwise rather
  than inferred from co-siting or common ownership. Every pair tested here came back
  independent (six FM transmitters spanning 7 ppm; two television pilots; five AM carriers).
  The defensible form is **"no two transmitters strong enough to measure here share a
  reference"** — the population is conditioned on detectability, which preferentially
  discards the low-power co-sited stations where sharing is most likely.
- **HDOP** — *horizontal dilution of precision*: the dimensionless factor by which the geometry of the transmitters (or
  satellites) a receiver uses multiplies its ranging error into horizontal position error — `horizontal error ≈ HDOP ×
  ranging error`. It is set purely by the *angular spread* of the sources as seen from the receiver: sources spread around
  the horizon give HDOP near 1; sources clustered in one direction give a large HDOP, and sources in exactly one direction
  give a **singular** geometry — no horizontal fix at all, however strong the signals. That is why the positioning corollary
  runs opposite to signal strength: Chicago's full-power stations are co-sited on two downtown towers 2–3° apart from the
  suburbs (HDOP → ∞)~~, and the scattered low-power stations supply all the geometric value~~. ⚠ *Corrected 2026-12-26: most
  "scattered" low-power stations are scattered only by city of licence and transmit from the same downtown buildings; from
  FCC transmitter sites Chicago's TV is effectively singular, and the spread is in its suburban FM main sites and NOAA
  weather radio (`docs/measurements/2026-08-31-chicago-tv-survey-stability-geometry.md`, §5).* **A timing term it is not** —
  time transfer from one transmitter has no geometry; keep it in the positioning budget only. (VDOP, PDOP, TDOP are the
  vertical, position and time counterparts; only HDOP matters for a terrestrial network, whose sources are all near the
  horizon.)
- **TDOP** — *time dilution of precision*: the geometry factor on the **clock-bias** estimate when a receiver solves
  position and time *jointly* from ranges — `clock-bias error ≈ TDOP × ranging error` (GDOP² = PDOP² + TDOP²). Two things it
  says for BBG. (1) **A fixed BBG clock at a known position has no TDOP:** it does not solve for position, so the time from
  each transmitter is a direct observation and geometry drops out — time transfer from ONE transmitter works, which
  positioning from one never does. This is the mechanical reason the timing and positioning budgets are separate. (2) When
  position is *unknown* (a receiver being commissioned, a carried clock after a move), the co-sited geometry hurts time too:
  with every source in one direction, range along that line and clock bias are degenerate, so TDOP is singular along with
  HDOP — the joint solve cannot tell "I moved toward the towers" from "my clock is early". That is the outdoor-to-indoor
  role's requirement in DOP language: the position must be supplied (known to ~3 m) or resolved by transmitters with angular
  separation before the clock estimate means anything.
- **Co-sited** — transmitters on the same tower or close enough in azimuth that one
  directional antenna covers both. Chicago's full-power TV is essentially all on two downtown
  towers ~2.5 km apart, 2–3° apart from the suburbs. Consequences run opposite for the two
  services: co-sited strong stations carry the **timing** value and give a **singular**
  positioning geometry~~, while the scattered low-power stations supply all the HDOP value~~ —
  the inverse of what SNR suggests. ⚠ *Corrected 2026-12-26: Chicago's low-power TV is mostly co-sited too (on the Hancock
  Center, Trump Tower and the Aon Center, beside the full-power stations on Willis and Hancock); its licence cities are what
  is scattered. **Check co-siting against the FCC's transmitter coordinates, never a city of licence.** The geometry is in
  the suburban FM main sites and NOAA (the 2026-08-31 page, §5).*
- **Correction-latency budget** — how stale a transmitter-clock correction may be before it
  exceeds the error budget; half a carrier cycle sets it. **~66 s for AM, 3.2 s for FM.** It
  sizes the link, not the receiver.
- **Pitfall (vs retraction)** — same event, two objects. A *retraction* is about our record
  ("we said X, X was wrong") and lets a reader audit our reliability; a *pitfall* is about the
  domain ("method M fails under condition C") and saves a stranger three days. The repo keeps
  retractions; a paper carries the same material as pitfalls. Bob's framing, 2026-09-19.

