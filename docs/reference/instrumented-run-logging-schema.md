# What an instrumented run must log

*2026-09-14. Derived from the failure modes this project has actually hit, not from what was
convenient to record. Every field below exists because its absence once produced a wrong number
that looked right.*

The organising principle: **our indicators watch the signal, and almost every expensive failure
here has been the procedure instead.** Pulse σ, coherence and fringe jitter all stayed healthy
through a 100 ms servo excursion and four hours of a stale time latch. A logging
schema that only records signal quality cannot catch any of those.

## The rule that generates the schema

> **Log the quantity that would have to change for each known failure mode to be invisible.**

**Eight failure modes are on record.** Four were already known; #5 and #6 were found on
2026-09-14 ([what moves the calibration](../measurements/2026-09-14-what-moves-the-calibration.md)),
and #0 and #7 were added by applying the rule above to failures outside that set — which is the
point of having a generative rule rather than a checklist.

| # | failure | what it looks like | field that catches it |
|---|---|---|---|
| 0 | **concurrent radio access** | a second capture opened underneath a run gives overflows, a short record, or a clean-looking record that is simply wrong | `lock_holder`, `lock_pid` |
| 1 | `ts2phc` dies silently (EXTTS pin stolen) | servo `active`, logs nothing, correction frozen | `servo_n` — count of offset lines in the last 60 s; **0 is the alarm** |
| 2 | any `ip link` bounce kills `ts2phc` | same as #1, and it is the documented X310 recovery step | `servo_n`, plus a NIC-event marker |
| 3 | GNSSDO still acquiring | small offsets while tracking a reference that is not ready | `servo_freq_sd`, `servo_freq_drift` — judge on **frequency**, never offset |
| 4 | comb re-armed mid-campaign | *believed* to cause block-to-block shifts — **the mechanism is refuted**; re-arming does not move the phase while the divisor holds. Log it anyway: it is free, and it is the field that would expose the real cause if shifts recur | `comb_armed_at`, and `comb_pps` |
| 5 | **`ts2phc` reports `s2` through a ±100 ms slew** | state token says locked while the clock moves 100 ms | `servo_off_absmax`, `servo_freq_absmax` — **magnitude, never the state token** |
| 6 | **stale `set_time_next_pps` latch** | every absolute number after a reference change is referred to a timebase that no longer exists | `latch_age_s`, and re-latch on a timer |
| 7 | **the reference was changed and nothing recorded it** | `latch_age_s` catches the *consequence*; nothing says a swap happened | `reference_id` |

## Minimum schema

Per measurement:

| field | why |
|---|---|
| `t` | wall clock, for correlating against external events |
| `pps_gps` | injected pulse − receiver's latched second. **Never log only the sum.** |
| `comb_pps` | comb fringe − pulse, wrapped to ±A/2. Structurally 0; see below |
| `epoch` | the sum, for continuity with the existing record |
| `psig` | pulse detection σ — **gate cell selection at ≥ 15** |
| `coh` | comb fringe coherence |
| `latch_age_s` | seconds since `set_time_next_pps`. Failure #6 |
| `block` | so the run can be analysed per block, never pooled |

Per block:

| field | why |
|---|---|
| `servo_n`, `servo_off_sd`, `servo_off_absmax` | failures #1, #2, #5 |
| `servo_freq_mean`, `servo_freq_sd` | failure #3 |
| `latch_t` | failure #6 |
| `comb_armed_at`, `comb_hz`, `per_ns`, `slip_ns_per_s` | failure #4, and the assertion below |
| `phc_realtime_ns` | must stay ≈ −37 s, or `ts2phc` locked to the wrong second |
| `lock_holder`, `lock_pid` | failure #0 — read from `tools/radiolock.py` at block start. Nothing else in this schema would show a concurrent capture *afterwards* |
| `reference_id` | failure #7 — the only field here recording an **operator action** rather than a machine state, which is probably why it was missed: everything else is readable from the system. Hand-set is fine; `"m600"` / `"atomichron"` would have made the 8.6 µs a five-second diagnosis instead of a day |

## `comb_pps` deserves its own note

It is the cheapest diagnostic here and was absent from every run before 2026-09-14. Both
signals are already in every capture, so it costs nothing, and it is **structurally pinned at
zero** whenever `1e9 % per_ns == 0`. That makes every departure diagnostic rather than noisy:

| observed | meaning | fix |
|---|---|---|
| 0 ± ~10 ns | healthy (1 σ ≈ 3 ns measured) | — |
| **integer multiple** of the ambiguity | cell slip — the pulse picked the wrong cell | more pulse drive; gate on `psig` |
| **fraction** of the ambiguity | something moved the comb grid | check the divisor assertion; nothing else we tried can do this |
| **a steady slope** | the comb period does not divide one second | the assertion below would have refused the arming |

Because `epoch` is the sum of `pps_gps` and `comb_pps`, logging only `epoch` makes a reference
event and a cell slip indistinguishable — which is exactly what delayed the 8.6 µs diagnosis by
a day.

## The startup assertions

Cheaper than any monitor, and each retires a whole class:

```python
assert per_ns % 2 == 0            # half-period must be programmable; catches 64 kHz (+64 ppm)
assert 1e9 % per_ns == 0          # see below -- this one is load-bearing, not hygiene
assert abs(phc_realtime_ns + 37e9) < 1e6      # else ts2phc locked to the wrong second
assert servo_n > 0                # else ts2phc is alive but servoing nothing
comb_lines = [k * (1e9/per_ns) for k in ...]  # realisable frequency, NEVER the requested one
```

### Why the divisor assertion is a precondition, not hygiene

It looks like it only prevents a slow walk. It does more than that, and the consequence is
severe enough to state separately.

`1e9 % per_ns == 0` puts a comb edge on **every** whole PHC second. A 50% square carries only
odd harmonics, so the coherent line sum peaks at the rising edge — which means **the comb
grid's zero *is* the second, and the comb's epoch offset is structurally zero.** That is what
makes a comb fringe intercept a *path delay* rather than an uninterpretable constant.
Measured: comb fringe minus pulse edge is **−1.86 ± 4.73 ns** and **−1.19 ± 3.90 ns** over two
independent blocks, and the pulse is second-aligned by construction.

So if a future comb frequency violates the divisor, the failure is **not** merely that the comb
walks. **Every intercept quoted from that run silently stops being a path delay** — the number
still computes, still looks like nanoseconds, and no longer means what its column heading says.
That is the difference between an assertion that protects a measurement's precision and one
that protects its *meaning*.

> **Scope, because this document is meant to be reused.** The divisor result is measured on the
> **comb** — a short-period, frequency-mode PEROUT. It is **not** a statement about the 1 Hz
> pulse, which was never tested and which uses a different PEROUT path (target-time, where the
> start time *is* the phase). A 1 Hz output has been observed 395 ms off the second until
> re-armed with an aligned start, despite `1e9 mod 1e9 = 0`. **Do not conclude from any of this
> that `--align` can be dropped from the pulse arming.**

The last item is not an assertion but belongs here: `phcout` programs an integer-nanosecond period,
so asking for 450 kHz gets 450045.0 Hz. Placing lines at the requested frequency correlates
against lines that are not there, and the failure signature is *low coherence* — which reads as
a weak signal rather than a modelling error, so the natural response (more gain, more drive)
never works.

## Analysis-side rules that belong beside the schema

Recorded here because a correct log analysed wrongly is no better than a wrong log:

- **Taper, never brick-wall.** A rectangular spectral mask overturned two results in one day —
  destabilising peak position once, suppressing peak height and manufacturing a bandwidth cliff
  the other.
- **Peak height is trustworthy; peak position is not.** Any timing estimator needs a rejecting
  line fit, a tight re-search, zero-padded interpolation, and a MAD scatter beside the RMS.
- **Never do nanosecond arithmetic on an absolute Unix epoch** — float64 quantises at 238 ns.
- **TDEV slope, not lag-1 autocorrelation**, to name a noise type.
- **Analyse per block, then across blocks.** Pooling a night has already produced a
  misleadingly large scatter. It was attributed to re-arming between blocks; that mechanism is
  refuted, and the surviving evidence — block means moving in **whole comb cells** — points at
  cell selection, i.e. pulse σ, instead.
- **`ps` is authoritative, `pgrep` is not** — it matches its own command line, and did so again
  on 2026-09-14 while checking whether a run had started.
- **Agreement between two wrong models is not evidence for either.** Two mechanisms proposed for
  the same even/odd ratio were reconciled to 0.05 dB and it read as confirmation; both were then
  refuted by a single bound (duty asymmetry gives |cos πd| ≤ 1, edge asymmetry
  |A₊−A₋|/(A₊+A₋) ≤ 1, and the measurement exceeded both). This belongs beside *a control that
  cannot fail is not a control*: one names a test incapable of failing, the other an agreement
  incapable of failing.
- **Verify a run started by its ARTEFACT, never by a process match.** `pgrep -f <script>` run
  over ssh matches the ssh command line carrying that string and reports a run that does not
  exist. Wait on the output file appearing, not on a process being found. This is itself a
  procedure failure with a healthy-looking indicator — the class this whole document is about —
  and it caught two agents on the same day.

## Validating a check — the standard, not a suggestion

A check is code that decides whether to trust a measurement, so it needs the same evidence any
other instrument does. The standard this project now uses:

> **Validate a check against data whose answer you already know, and include at least one known
> failure.**

`tools/combcheck.py` was validated against five recorded datasets — two known-good runs, two
known-bad ones, and a run whose failure had been **built deliberately two days earlier for an
unrelated purpose** and which the check named unprompted.

**That is what found the errors.** Two thresholds in the check's own specification were wrong,
in a spec its author had reviewed:

- a per-sample limit set at a defensible 3.5 σ fired on **38 of 3321** samples in a run with
  **zero** failures — a 1.14% false-alarm rate on a monitor whose entire value is failing loud;
- the predictive arm was specified on a statistic that only moves once the failure is already
  imminent.

Neither was visible by inspection. Both were obvious in one run against known answers.

**The known-failure case is the load-bearing half.** A check validated only against good data
proves it does not cry wolf; it proves nothing about whether it fires when it should. If no real
failure is on record, build one on purpose — the deliberately-walking comb run cost five minutes
and is the strongest single row in the validation table.

## Thresholds are bench-specific — re-baseline them after any hardware change

`tools/combcheck.py` carries numbers calibrated on the **i226** chain: `m` scatter 4.31 ns, level
stability sd 0.29 ns across block medians, a 1.1% outlier rate at pulse σ median 26.4. The live
bench moved to a reworked **I210-T1** on 2026-09-14, and **capture-path noise is physical** — it
does not transfer across silicon, board and routing, even where the timing architecture is
shared.

So the check's *logic* transfers and its *numbers* do not. **Re-baseline on a known-good run
before trusting a verdict on new hardware**, the same way the originals were set. Until then the
level assertion is still meaningful in a relative sense (it watches for a shift within one run)
but the outlier-rate arm has no calibrated reference.

**The general form, worth more than the instance:** a check whose thresholds came from data
carries an implicit claim about the bench that produced them. Record which bench, and treat a
hardware change as invalidating the numbers rather than merely as context.

## What this schema still does not cover

It instruments the **injector and the clock**. It says nothing about the **receiver's own
absolute delay**, which is the quantity the calibration argument actually rests on and which
remains tied to no external standard. No amount of logging closes that; it needs the TICC
differential-cable measurement. A run that passes every check above is a run whose instrument
did not move — a precondition for the measurement, not the measurement.
