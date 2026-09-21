# Hardware self-tests and calibrations

**Started 2026-09-17.** An inventory of the checks this project has built, what each one
*proves*, and what it costs to run. Two uses: a bring-up sequence for new hardware, and a
candidate power-on self-test for a deployed clock.

**Organised by what a test needs, because that is what decides whether it can be a POST.** A
check needing a human, an external reference, or minutes of dwell is a calibration; a check
needing only the board itself is a candidate POST.

> **The rule this list exists to enforce:** *a check that cannot fail is not a check.* Several
> entries below were added only after the thing they watch had already failed silently — and in
> three cases the "control" in place at the time had no sensitivity to the failure it was
> supposed to catch. Each entry therefore states **what it would have caught**, not just what it
> measures.

## Tier 0 — pure software. Milliseconds, no hardware, cannot disturb anything.

| check | proves | code | would have caught |
|---|---|---|---|
| **Period divides one second** — `1e9 % per_ns == 0` | the comb cannot walk against the PPS | `tools/sdpout.py` `refuse_if_walking()` | a 450 kHz comb walking 10 ns/s through its ambiguity every 111 s |
| **Duty supported by this driver** | `igb` returns `EOPNOTSUPP`; refusing before the mux | `tools/sdpout.py` `refuse_if_duty_unsupported()` | an ioctl that fails *after* muxing the pin, leaving a changed mux |
| **Start time is not in the past** | an unaligned PEROUT never starts, or starts days late | `tools/sdpout.py` `refuse_if_start_in_past()` | the whole i210 alignment episode — a pin muxed, programmed, and silent |
| **PN511 literal is the spec's** — length 511, Galois LFSR agreement, all 510 autocorrelation sidelobes exactly −1 | the reference sequence is not mistyped | `pn511.py` `pn511()` | **two transcription errors**: 512 bits once, a flipped bit the second time |

All four are **pure**: no ioctl, no mux change, nothing armed. That property is itself a
requirement — an earlier version armed the output and *then* refused, so a refusal left a
walking comb running.

## Tier 1 — local hardware, no RF. Seconds. Safe on a live system.

| check | proves | code | would have caught |
|---|---|---|---|
| **PHC capability readback** | the part is what you think, and pins exist | `tools/sdpout.py caps` | nothing yet — but it is how the i210/i226 `adj_phase` and duty differences were found |
| **Pin function map** | which SDP is muxed to what, right now | `/sys/class/ptp/ptpN/pins/*` | a channel re-muxed to a new pin while the **old pin kept driving** (`TSSDP` is cumulative) |
| **Reference source readback, asserted** | the receiver is on the clock you asked for | `combx310.py`, `ppsx310.py` | an X310 on its **internal TCXO at +1.35 ppm** while `ref_locked` read true throughout |
| **PHC − REALTIME = +37 s** | locked to the *right* second | — *(inline; wants a tool)* | `ts2phc` locking perfectly to the wrong second |
| **PHC frequency sanity** — drift against the system clock | the oscillator is within steering range | — *(inline; wants a tool)* | a crystal error large enough to exhaust `max_adj` |
| **Radio lock status** | exactly one holder per radio | `tools/radiolock.py --status` | a lock taken under the **wrong device name** after a dongle re-enumerated |

## Tier 2 — the injector loop. Tens of seconds. Self-contained on a BBG node.

**This tier is the interesting one for POST**, because a BBG node carries its own injector: it
can transmit into its own receiver with no external anything.

| check | proves | code | would have caught |
|---|---|---|---|
| **Comb detection, on-grid vs mid-grid** | the comb reaches the receiver | Caleb's; replaces the odd/even control | — *and the control it replaces gave a **false null at 545 MHz**, because at n = 17031 a 13.7 ppm duty error puts the even "control" positions level with the signal positions* |
| **PPS detection by folding, armed vs disarmed** | the pulse reaches the receiver | `ppssee.py` | a pulse present on the pin and absent at the receiver |
| **Comb↔pulse phase agreement** | the instrument's *zero* has not moved | `tools/combcheck.py` | an epoch moved 8596.96 ns while pulse σ stayed 17, coherence 0.99 and `ts2phc` at `s2` ±5 ns — **every other light green** |
| **EXTTS input, with a positive control** | a pin is wired and can receive | `tools/sdpin.py` | four consecutive nulls that were not evidence, because the detector had never detected anything |
| **Capture losslessness** — short buffers, wall-clock vs sample count, signal continuity | the samples are all there | `rtldirect.py` | dropped samples the driver never reports |

## ⚠ A check we LOST, and the fix — front-end compression

**Added 2026-09-18.** Retiring the odd/even comb control removed our only compression detector,
and nothing replaced it.

The old signature worked because **compression generates even harmonics**: at 190 MHz, raising
gain drove the odd lines +26.42 → +20.79 dB while the even positions went +14.73 → **+23.44**,
with the ADC peak at 0.78 of full scale. Odd down, even up, unmistakable.

Two things then happened. The absolute even/odd ratio became **confounded**, because the source
itself emits even harmonics at `|tan(πne)|` from a ~13.7 ppm duty error. And the replacement
control — **on-grid versus mid-grid — is blind to compression by construction**, because
compression products are harmonics of the comb and therefore land *on* the grid, never at the
midpoints.

> **The fix: use the old signature differentially in gain, not absolutely.** A duty error does
> not change with receiver gain; compression does.
>
> | even/odd as gain rises | means |
> |---|---|
> | **flat** | the even content is the source's duty error — the front end is linear |
> | **rises** | compression, and the rate of rise is the margin |
>
> Still a within-capture control, immune to the duty confound, and it costs one extra column on
> a gain sweep that is usually being run anyway.

**This is the instrument needed before changing the injector pad**, and it belongs in Tier 2.
Until it is written, any statement that the front end is linear at a new drive level rests on
arithmetic rather than measurement — and this project has been wrong about level arguments
before.

## Tier 3 — calibrations. Minutes to overnight, external reference or human.

Not POST candidates. Listed so bring-up knows what still has to be done by hand.

| calibration | what it produces | status |
|---|---|---|
| DDC group delay, two-rate separation | 23.2–23.4 output samples | done, three independent determinations |
| RX timestamp bias vs rate | +1767.2 ± 1.3 ns at 12.5 MS/s | done |
| Injector path delay | +19 ± 20 ns; comb−pulse −1.9 ± 4.7 ns | done |
| `ts2phc` servo health | recent log output — **not** `systemctl` status | ongoing, five silent-kill modes documented |
| Receiver gain vs frequency, **antenna port terminated** | collapses a 24 dB-wide bound on comb reach | **not yet run** — one 50 Ω terminator |
| Pulse-error tail CDF | the three points that decide comb frequency | **not yet run** — needs a `refbase` overnight |
| Comb edge rate and duty at the pad | separates slow edges from weak drive | **not yet run** — needs a scope and a test point |

## What a power-on self-test could plausibly be

Tier 0 and Tier 1 are unconditionally POST-able: milliseconds to seconds, no RF, no reference.

Tier 2 is POST-able **on a BBG node specifically**, because the injector is on the board. A
sequence of *arm comb → detect → arm pulse → detect → check comb↔pulse agreement* exercises the
PHC, both PEROUT channels, the injector chain, the RF path and the receiver — end to end, with
no external signal — in well under a minute.

**What it would NOT prove** is anything about the antenna, the sky, or absolute time. A node
that passes every check above can still be reporting the wrong second, which is why the
`PHC − REALTIME = +37 s` check belongs in Tier 1 and not in a footnote.

## Gaps worth closing

- **Three Tier-1 checks have no tool** — the +37 s check, the frequency sanity check, and the
  pin-map readback are all currently inline shell. They are the cheapest to write and the most
  likely to be skipped for that reason.
- **No test emits a version stamp.** PePPAR-Fix's practice is to stamp the git SHA onto every
  *output artifact* rather than onto the host, on the grounds that the artifact is what someone
  stares at six weeks later. Nothing here does that yet.
- **No single runner.** Every check above is invoked by hand. A `selftest.py` that runs Tier 0
  and Tier 1 and prints a pass/fail table is a small job and would be the natural home for the
  three missing checks.
