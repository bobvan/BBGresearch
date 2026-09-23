# What moves the calibration: three hypotheses refuted, one cause found

**2026-09-13/14, overnight.** Bob asked why calibration numbers had moved three orders of
magnitude, from nanoseconds to microseconds, and suspected the way we control the relative
phase of the injected PPS and the comb through the PHC. The suspicion was well aimed — that
*is* where the answer lives — but the mechanism turned out to be the opposite of what any of
us predicted, and the specific 8.6 µs on the record has a different cause again.

Four experiments, all pre-registered with predictions written before data. **Three of the four
returned nulls, and the nulls are the useful part**: each kills a plausible mechanism that
would otherwise have been "fixed" at the cost of changing nothing.

**Instrument and conditions, common to everything below.** USRP X310 with WBX-120, GPSDO-locked,
18 dB gain, 192.6 MHz, 12.5 MS/s, 120 ms captures, VHF dipole (the UHF antenna had not arrived).
i226 PHC disciplined by `ts2phc` from the bench GNSSDO on SDP2; injected PPS on SDP0
(target-time PEROUT, `--align`), comb on SDP1 (frequency-mode PEROUT) at 32 kHz unless stated.
Comb ambiguity **A = 1/(2·32 kHz) = 15.625 µs**. Radio held under `tools/radiolock.py`
throughout, handed over explicitly by the lead agent.

> ## ⚠ MEASURED ON A BENCH THAT IS NO LONGER THE BENCH
>
> Everything here was measured on an **Intel i226** (`igc`). The live measurement chain moved to a
> reworked **Intel I210-T1** (`igb`) on 2026-09-14, on a different host. What carries
> over is not uniform, and one result **inverts**:
>
> | result | transfers? | why |
> |---|---|---|
> | the divisor rule, `1e9 % per_ns == 0` | **yes** | integer-ns PEROUT periods are a PTP-API property |
> | ζ = 0.639, N ≈ 0.9 (no noise averaging) | **yes** — verified | linuxptp 4.2 defaults; the new host sets no PI constants either |
> | the closed-loop standing-bias mechanism | **yes** | general to any servo on a quantized measurement |
> | the stale `set_time_next_pps` latch | **yes** | a property of the capture script, not the NIC |
> | the 8 ns tick | **probably** | i210/i225/i226 share a timing core — but unverified on the i210 |
> | the 2.78 / 3.36 ns floor | **no** | capture-path noise is physical: different silicon, board, routing |
> | −0.085 ns/°C thermal coefficient | **no** | physical |
> | **"`--align` is a no-op"** | **NO — IT INVERTS** | on the i210 an **unaligned PEROUT never starts at all**: 32 kHz unaligned gives nothing, ever |
>
> **The borrowing rule** (PePPAR-Fix, via Survey): **quantization is architectural; path noise is
> physical.** Share a timing core and the tick transfers; capture-path figures do not.
>
> `phcout.py` on the new host has already been reworked — alignment is the default there and an
> unaligned start is refused — so the tool is safe. This banner exists because **the prose was
> not**, and someone reading the `--align` result without the part name could have stripped it.

## The one-line summary

**One startup assertion retires five separate concerns:**

```python
assert 1e9 % per_ns == 0   # else the comb walks against the pulse at (1e9 % per_ns) ns/s
```

That single check disposes of the phase-residue worry, the re-arm worry, the `--align`
question, `adc-clock-and-comb.md`'s rejection of 450 kHz, and the requested-versus-realisable
frequency trap. It is worth more than any individual number below.

**And it is load-bearing rather than hygiene.** Because it puts a comb edge on every whole PHC
second, the comb's epoch offset is structurally zero — which is what makes a comb fringe
intercept a *path delay* rather than an uninterpretable constant. Violate it and every intercept
quoted from that run silently stops meaning what its column heading says. See
[the logging schema](../reference/instrumented-run-logging-schema.md).

**And the 8.6 µs on the record was none of those.** It was a `set_time_next_pps` latch taken
once at the start of a run that then outlived the reference it was latched to.

## The three observables, and why there are three

Every previous run recorded a single number, `epoch`, and that is why the record could not
distinguish these cases. `epoch` is a sum, and the two terms move for completely different
reasons:

| observable | definition | moves when |
|---|---|---|
| `pps_gps` | injected pulse − X310's latched second | the PHC's phase moves, **or the X310's timebase does** |
| `comb_pps` | comb fringe − injected pulse, wrapped to ±A/2 | the comb grid moves against the pulse |
| `epoch` | comb fringe − X310's second = `pps_gps` + `comb_pps` | either of the above |

`comb_pps` is free of the receiver's delay and of the GPS reference, because both signals
traverse the same chain in the same capture. Splitting the number in two is most of what made
tonight's answers separable, and it costs nothing — both signals are already in every capture.

## Null 1 — `--align` does nothing, and re-arming does not randomise the comb

**Hypothesis (mine).** `refbase.py` re-arms the comb on every invocation without `--align`:

```python
phc(["perout","--pin","1","--chan","1","--freq",str(int(COMB))])   # comb, NO --align
phc(["perout","--pin","0","--chan","0","--freq","1","--align"])    # PPS, aligned
```

A frequency-mode PEROUT was documented to "adopt whatever phase it has at arming", so each
arming should draw a fresh phase uniformly over A, and 8596.96 ns is 0.550 of A — an ordinary
draw. **Pre-registered prediction: `comb_pps` jumps on every unaligned arming, uniform over
15.625 µs; stable under `--align`.**

**Result: both arms are flat.** 15 armings each, interleaved so drift could not be mistaken for
the condition.

| condition | armings | `comb_pps` sd | range | KS vs uniform |
|---|---|---|---|---|
| re-armed, no `--align` | 15 | 2.5 ns | **6.8 ns** of 15625 | p = 1.8e−5, **rejected** |
| re-armed, with `--align` | 15 | 3.4 ns | **13.5 ns** of 15625 | p = 5.8e−8, **rejected** |

**`--align` is a no-op *on the comb***, and the arithmetic says why. `--align` sets the PEROUT
start to (PHC second + 2, nsec **0**); no `--align` sets it to (second **0**, nsec **0**). Both
are whole-second boundaries, and 32 kHz has a 31250 ns period with 10⁹/31250 = 32000 exactly.
The phase is identical either way. The same divisor holds for the other comb frequencies in this
repo — 50 kHz and 500 kHz.

> **Scope this claim carefully — it is measured for the comb and NOT for the pulse.** Everything
> above is pin 1, 32 kHz, frequency-mode. The **1 PPS on pin 0 was never tested**, and there is
> a documented counter-example: `folding-a-pulse-against-absolute-time.md` records a 1 Hz PEROUT
> sitting **395 ms off the second** until it was re-armed with an aligned start. 1 Hz has
> `per_ns` = 10⁹ and `10⁹ mod 10⁹ = 0`, so the divisor rule alone predicts it should have been
> locked, and it was not.
>
> The likely reason is that these are **different PEROUT modes**: the i226 driver uses the
> frequency/divider path only for short periods and target-time for long ones, and in
> target-time mode the start time *is* the phase, so `--align` is load-bearing. That is a
> hypothesis, not a measurement — testing it means re-arming the PPS, which would have disturbed
> the baseline that was running.
>
> **Practical consequence: do not strip `--align` from the PPS arming on the strength of this
> result.** Every capture script passes it on pin 0, and nothing here shows that is unnecessary.

*Confidence: measured.* The fix this hypothesis implied — adding one word to `refbase.py` — would
have changed nothing, and would have been recorded as a fix.

## Null 2 — the comb does **not** ignore phase steps

**Hypothesis (the design note).** `docs/design/phc-phase-vs-syntonization.md` states that SDP0
(target-time) follows phase steps while SDP1 (frequency mode) ignores them, "so they diverge
only when a phase step is applied". `ts2phc` has never stepped — every log entry in the archive
is `s2` — so **this claim had never been exercised.** If true, the ±100 ms excursion at the
reference swap would have left the comb holding a residue.

**Method.** `ts2phc` **stopped** so the servo could not absorb the step, then `phc_ctl adj`. The
step was chosen non-integer in comb periods so a residue could not hide at zero.

**Result.** Requested +7000 ns; **applied −5265 ns** — the i226 sign-inversion trap, measured
rather than assumed, and a reminder that the requested step is not the applied one.

| | before | after | change |
|---|---|---|---|
| `pps_gps` | 1680.3 | **−3650.1** | **−5330 ns** (matches the applied step) |
| `comb_pps` | 16.2 | 23.1 | **0 ns** (inside the ±10 ns scatter) |

**Both outputs moved together.** The comb followed the phase step. Reproduced with the servo
*running* at a 5 µs step, where `pps_gps` moved +963 ns at +4 s and recovered in ~12 s while
`comb_pps` never moved at all.

*Confidence: measured.* **The design note is wrong on this point** and is corrected below. The
correction is in the reassuring direction: the comb and pulse are more rigidly locked than we
documented, not less.

> **Open thread, deliberately not swept up.** Requested +7000 ns, applied **−5265 ns**. The sign
> inversion is documented for the i226; a **25% magnitude discrepancy is not**, and it is
> unexplained. Nothing above depends on it — the applied value was measured from
> `phc_ctl cmp` before and after and used throughout rather than the requested one — but a
> `phc_ctl adj` that delivers three-quarters of what it is asked for deserves its own look.

## Why they are locked — arithmetic, not luck

`phcout.py` programs the PEROUT period as an **integer number of nanoseconds**, so the comb's
phase walks against the second by

```
slip_per_second = (1e9 mod per_ns)   nanoseconds
```

and a comb edge coincides with **every** whole PHC second exactly when that is zero. For 32 kHz,
`per_ns` = 31250 and 10⁹ mod 31250 = 0. **The comb–pulse offset is re-established every single
second, whatever happened to the clock in between.** That one fact explains all three nulls at
once: the re-arm null, the `--align` null, and the step null.

It also predicts its own failure, which the matched pair below measures directly.

## Measured: the comb frequency is the whole design rule

`docs/design/adc-clock-and-comb.md` rejected 450 kHz on paper because 10⁹/450000 = 2222.22… is
not an integer. Rather than test that frequency — which varies line density, ambiguity *and*
coherence at the same time as the divisor, leaving four candidate explanations for any result —
the test uses a **matched pair 5 Hz apart**, where only the divisor property differs.
Alternating 5-minute blocks, comb re-armed at each block:

| block | comb requested | `per_ns` | `1e9 mod per_ns` | n | **predicted** | **measured slope** | agreement |
|---|---|---|---|---|---|---|---|
| 0 | 25000 Hz | 40000 | **0** | 75 | **−0.0 ns/s** | **−0.004 ± 0.004 ns/s** | 1.0 σ |
| 1 | 25005 Hz | 39992 | **40** | 75 | **−40.0 ns/s** | **−40.011 ± 0.005 ns/s** | 1.9 σ |
| 2 | 25000 Hz | 40000 | **0** | 75 | **−0.0 ns/s** | **−0.000 ± 0.005 ns/s** | 0.0 σ |
| 3 | 25005 Hz | 39992 | **40** | 75 | **−40.0 ns/s** | **−40.007 ± 0.005 ns/s** | 1.4 σ |

Four interleaved 5-minute blocks, comb re-armed at each; 224 comb lines and coherence 0.982 on
every block, ambiguity 20000.0 vs 19996.0 ns. **Both arms reproduce**, which matters here — a
result that does not reproduce was never a result.

**The sign is predicted, not merely the magnitude.** 39992 × 25005 = 999,999,960, so the nearest
comb edge sits 40 ns *before* the second mark and `comb_pps` must fall at −40 ns/s. Every block
lands within 2 σ of a value derived from the arithmetic rather than fitted to the data — 0.02%
in magnitude on the walking arm, and flat to 4 ps/s on the locked one.

Line count, ambiguity and coherence are equal to within 0.2% across the pair, so nothing but the
divisor can account for the difference. This converts `adc-clock-and-comb.md`'s derived
rejection of 450 kHz into a measured rule.

*Confidence: measured.*

### A harness bug worth recording, because it is the repo's own documented trap

The first attempt used 450 kHz and produced coherence **0.68** against 0.97 at 32 kHz. The cause
was not the comb — it was my analysis placing the comb lines at the **requested** frequency
rather than the **realisable** one. `phcout` programs an integer ns period, so asking for
450 kHz yields `per_ns` = 2222 = **450045.0 Hz**: 45 Hz out at the fundamental and 540 Hz out by
the twelfth harmonic, so the correlator was looking for lines that were not there.

This is the same family as the 64 kHz comb being silently +64 ppm
(`2026-09-11-wwv-external-truth-and-comb-choice.md`). **The dangerous part is the failure
signature**: low coherence reads as a weak signal, not as a modelling error, which is exactly
how one would misdiagnose it — and the fix for a weak signal (more drive, more gain) would never
have worked. Always derive comb line frequencies from `1e9/per_ns`, never from what was asked
for.

## The actual cause of the 8.6 µs — a stale time latch (silent failure #6)

The record's unexplained step (`2026-09-13-atomichron-reference-swap.md`: 1847.77 → 10444.73 ns
across the GNSSDO swap, against an expectation of <5 ns) is **not** a comb effect, and the
per-second timeline proves it.

| time UTC | epoch | `ts2phc` |
|---|---|---|
| 13:16:20 | 1894.6 | normal, ±10 ns |
| 13:16:37 | 1958.6 | normal |
| **13:16:56** | **10489.2** | **normal, ±10 ns** |
| 13:17 – 13:18:40 | ~10490 | normal |
| **13:18:41** | — | **−87.7 ms → +99.8 ms, freq railed at ±62,499,999 ppb** |
| 13:19:07 | ~10440 | relocked, +54 ns |

**The epoch stepped 105 seconds before the PHC was disturbed at all.** Any comb-residue account
requires the PHC's phase to move first; it had not moved. And Null 2 shows the comb cannot hold
a residue against the pulse in any case.

That leaves `pps_gps` — the X310's latched second against the PHC's pulse. **`refbase.py` calls
`set_time_next_pps` once, at startup**, at 13:10:19 UTC — seven minutes *before* the changeover.
For the remaining four hours the X310's notion of the second was frozen to a timebase that had
been physically disturbed and never re-established, while the PHC went on being disciplined
normally. Every absolute number in that run is referred to a stale latch.

**What this does not say.** It is *not* evidence that the two GNSSDOs' PPS outputs differ by
8.5 µs. The AtomiChron's cable-delay setting is exonerated; the earlier suggestion to check it
first should not be acted on.

*Confidence: derived* — the timeline and Null 2 exclude every other mechanism we can construct,
but the changeover itself was not instrumented and cannot be replayed without Bob at the bench.

## Cell slips: confirmed, and distinguishable from everything above

Of 34 jumps in the 4-hour AtomiChron run, **33 are exact integer multiples of A and all of them
revert**; only the 13:16:56 step is fractional and permanent.

| time UTC | delta | in ambiguities | pulse σ | reverts |
|---|---|---|---|---|
| 13:16:56 | +8530.6 | **+0.546** | 15.2 | **no** |
| 13:31:37 / :55 | ±78123 | ±5.000 | 11.3 → 17.6 | yes |
| 14:06:43 / :01 | ±15620 | ±1.000 | 11.4 → 29.5 | yes |
| 15:07:37 / :55 | ±109377 | ±7.000 | 11.7 → 13.1 | yes |

This independently confirms the pulse-σ slip mechanism already on record, and gives the clean
discriminator: **an integer multiple of A is a cell slip and wants more pulse drive; a fraction
of A is something moving the grid and wants a different fix entirely.** The two are
indistinguishable in `epoch` alone, which is why they were confounded.

## New silent failure: `ts2phc` reports `s2` while slewing 100 milliseconds

Worth its own entry, because it defeated the obvious check. Across the swap window I first
confirmed "43,378 entries, every one `s2`, zero `s0`, zero `s1`" and concluded the PHC had never
moved. **That check was worthless**: the state is `s2` throughout while the offset runs from
−87,662,704 ns to +99,765,231 ns and the frequency correction rails at ±62,499,999 ppb.

> **Servo state is not servo health. Judge on offset and frequency magnitude, never on the state
> token.** This joins the four silent-failure modes already documented, and it is worse than
> those, because the indicator was not merely absent — it was actively reassuring.

The excursion is also a free measurement of the recovery: railed frequency, ~26 s from onset to
±100 ns, all of it frequency-only.

## Answers to the two questions as asked

**1. What makes the calibration move?** Not re-arming the comb, not `--align`, and not a PHC
phase step — those three are measured nulls. What moved the number on the record was a
**reference changeover under a stale `set_time_next_pps` latch**. The general failure is a
receiver whose absolute time was latched once and never re-established after the thing it was
latched to changed.

> **Not a tested null: closing and reopening the receiver.** That arm was planned and not run
> (see *What was not done*). What can be said is weaker and incidental: five separate process
> invocations across the night each opened the X310 fresh and re-latched, and `pps_gps` returned
> to 1840 ± 1 ns every time. That is consistent with the receiver carrying no epoch state, but
> it is an observation across uncontrolled conditions, not a measurement of one.

**2. Should the PPS and the comb be phase-locked, and how do we measure and report it?**
They already are, structurally and more robustly than we had documented — provided the comb
period divides one second exactly. They do **not** drift apart, under frequency steering or
under phase steps. So the question is not how to lock them but how to **assert the condition
that keeps them locked**:

- **Startup assertion, not a monitor:** refuse to arm a comb for which `1e9 % per_ns != 0`, and
  print the resulting slip rate. This is the one choice that silently gives up the lock.
- **Report `comb_pps` in every capture** — it is free, and it is structurally pinned at 0, so
  any departure is diagnostic: an integer multiple of A is a cell slip; a fraction of A means
  something moved the grid, which nothing we tried tonight can do.
- **Re-latch the receiver's absolute time** whenever the reference could have changed, and log
  the latch time beside every measurement. A run that spans a hardware change is not one run.

## Consequences to implement

1. **`docs/design/phc-phase-vs-syntonization.md` is wrong** about frequency mode ignoring phase
   steps — amend in place with a dated correction (the claim is kept, per the standing rule).
2. **`phcout.py` should refuse or loudly warn** when `1e9 % per_ns != 0`. It currently prints
   "NOT INTEGER, phase will walk" as informational text that nothing reads.
3. **`refbase.py` should re-latch** `set_time_next_pps` per measurement block, not once per run,
   and record the latch time. The `--align` flag on line 68 can stay or go; it does nothing.
4. **Log `pps_gps` and `comb_pps` separately, never just `epoch`.** The entire difficulty of
   this investigation was that the record held only the sum.
5. **Gate on pulse σ ≥ 15** for cell selection, as already recommended.

Patches for 1–4 are **prepared but deliberately not installed** — they change shared
instrumentation that other agents depend on, and they were written while nobody was at the
bench. They are reviewable diffs against the current files, for Bob's usual flow (back up →
`diff -u` → `bash -n` → install):

| file | change |
|---|---|
| `phcout.py` | refuse to arm when `1e9 % per_ns != 0`, naming the walk rate and the wrap period; `--allow-walk` to override. Checked **before** the pin is claimed, so a refusal cannot leave a pin configured as PEROUT with no period. |
| `refbase.py` | re-latch `set_time_next_pps` every 600 s instead of once; log `pps_gps`, `comb_pps` and the latch age alongside `epoch`. |

`longrun.py` is the corrected reference implementation of the whole measurement loop and needs
no patch — it carries the startup assertion, arms the comb once, re-latches per block, and
records servo health as magnitude rather than state.

## What was not done, and why

- **No reboot.** The hypothesis under test predicted its outcome (a reboot re-arms everything),
  and the measurement host carries a recorded kernel/DKMS hazard that could have cost the i226 — hence
  `ts2phc`, hence the comb — with no one at the bench. Deliberately skipped.
- **No USB/driver-reload arm.** The step and arming nulls made the receiver-side arms
  uninformative: nothing that leaves the PHC and the comb untouched can move `comb_pps`, and
  `pps_gps` is measured against a latch the script controls.
- **One receiver, one site, VHF dipole.** The UHF antenna had not arrived. Nothing here depends
  on antenna performance — both signals are injected — but the absolute numbers are not
  transferable.
