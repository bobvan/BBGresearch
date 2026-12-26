# What `bbgld`'s PHC discipline must inherit from `tm2servo` and `ts2phc`

**Bob's direction, 2026-09-28:** *"We may not need this for deployment of NewHat to FoB1, but we
want to maintain a vision of a future where we aren't using ad-hoc tools like tm2servo to
discipline the PHC. Instead, we should be using bbgld to discipline the PHC, based on its KF arms
fed by NTS, GNSS, broadcast SoOP with corrections from bbgnd, and time stations. I'd rather put
effort into getting bbgld convergence right than fixing tm2servo. But of course, I want to take
all the lessons we can from tm2servo."*

So this document is a **harvest, not a repair plan.** `tm2servo` and `ts2phc` stay as they are;
what follows is what their failures oblige `bbgld` to get right. Everything cited as measured was
measured, most of it during the 2026-09-27/28 NewHat bring-up
(`docs/measurements/2026-09-28-newhat-phc-discipline-brought-up.md`).

---

## 0. The unifying lesson: the arms form a LADDER OF AMBIGUITY, and coarse must resolve before fine applies

**Every clock failure of that bring-up was fine information applied before a coarse integer had
been pinned.** Three instances in ninety minutes:

| failure | scale | what went wrong |
|---|---|---|
| PHC 13 d 4 h 7 m behind | days | seeded from a stale `CLOCK_REALTIME`; a servo handed this locks sub-second phase onto a 13-day-wrong second count |
| `tm2servo step` took PHC−REALTIME to +36.496 s | 494 ms | it nulled the *sub-second* edge phase by moving the *whole* clock, destroying the integer |
| PPS edge parked at 499.9 ms | 500 ms | exactly the wrap where a signed phase-mod-1-s is sign-undetermined |

These are not three bugs. They are one structural fact: **a fine observable is ambiguous, and an
ambiguous observable cannot establish the quantity it is ambiguous in.** Bob's arm list spans
**eleven orders of magnitude** of ambiguity cell:

| arm | fine precision | ambiguity cell | what it may resolve |
|---|---|---|---|
| **NTS** | ~1–10 ms | **none** — absolute | the integer second, and the millisecond |
| **time stations** (WWVB/DCF77/MSF) | ~1–10 ms | 1 minute frame | integer seconds within the minute |
| **GNSS** (TIM-TM2, PPS) | **14 ns** measured | **1 s** (phase mod 1 s) | sub-second only — **NOT** the integer second |
| **SoOP: comb** | ns and below | **±15.6 µs** half-cell at 32 kHz | fine phase within a known 31 µs |
| **SoOP: ATSC pilot** | ps | **5.2 ns** at 518 MHz | ultra-fine phase only |
| **bbgnd corrections** | — | — | removes transmitter clock error from the SoOP arms |

**The rule that follows: an arm may only contribute at a scale finer than the ambiguity already
resolved by a coarser arm.** The pilot arm, our best observable, is worthless until something else
has pinned time to better than 2.6 ns. The GNSS arm, at 14 ns, cannot tell you which second it is
— and that is precisely how a 13-day error survived a healthy-looking servo.

This is the **observable hierarchy** from `GLOSSARY.md` — where the mode of a carrier's failure
names its fallback — applied to *the clock* rather than to a station. Same structure, one level up.

**Requirement on the KF.** The state must keep the integer second separate from the fractional
phase, or equivalently the filter must be forbidden from updating a coarse state from a fine,
ambiguous arm. A single scalar "phase error" state that wraps is the wrong-second trap with a
covariance matrix bolted on: it will converge beautifully, report a tiny residual, and be wrong
by an integer. **Ambiguity is not uncertainty and must not be modelled as variance** — a 5.2 ns
pilot arm is not "a measurement with 5.2 ns of noise", it is an exact measurement of an unknown
integer's remainder.

---

## 1. An arm can be precise, healthy, and WRONGLY REFERENCED — epoch provenance is per-arm state

After the 13-day step, SDP0 kept pulsing and the F9T time-marked it at `accEst` **14 ns**, valid
on every sample — while the edge sat **0.5 s off the true second**. Every health indicator was
green and the arm was useless.

**Precision and correctness are orthogonal.** So each arm must carry not `(value, uncertainty)`
but `(value, uncertainty, ambiguity cell, epoch provenance, health)` — and "precise and healthy"
must never be allowed to imply "correctly referenced". The 2026-09-20 antenna pull is the same
lesson from the other side: TIM-TM2 flags stayed **bit-identical** on a dead antenna.

---

## 2. Validity predicates must be graded and physical, never a configuration enum

`tm2servo`'s squelch was `timeBase == 2 and valid` — UTC only:

- on a **ZED-X20P** (always reports UTC) it was **INERT**: it never fired, including through six
  minutes with the antenna disconnected;
- on this **ZED-F9T** (reports GNSS) it was **TOTAL**: it rejected **100 %** of samples and
  aborted the servo, while `accEst` was 14–17 ns and every sample was valid.

**One predicate, two receivers, inert on one and total on the other, and neither behaviour was
the intended one.** The lesson is not "that was the wrong enum value" — it is that **a gate keyed
on a configuration-dependent enum has no safe default**, and `bbgld` will carry many arms across
many receiver types and firmware versions.

So: every arm's health is a **graded physical quantity** with a documented scale (`accEst`-like),
never a flag; and any enum check that remains must **fail open with a warning** rather than fail
closed silently. A gate that can silence the only observer is worse than no gate — which is also
why `tm2servo`'s late-edge filter has a force-accept escape hatch after N rejects.

---

## 3. `bbgld` both STEERS the clock and EMITS from it, so a step can kill its own outputs

Measured: a PHC step **stopped SDP1's frequency-mode PEROUT dead** (comb 26.1 → 0.7 dB on
retained raw, line-bins 54 → 3) and **moved SDP0's edge to an arbitrary phase**, while
`/sys/class/ptp/ptp0/pins/*` kept printing both armed.

No servo in the PTP literature has this obligation, because no ordinary servo is also the
station's signal generator. `bbgld` owns the watermark. Therefore its step path is not
`step()` but:

1. step,
2. **re-establish every emitter** (RULE 2 — establish, don't inherit),
3. **prove from the RF** (RULE 1 — driver state is not hardware state),
4. log the exact second.

Steps 2–4 are not hygiene; omitting them produces a node that is serving correct PTP while
emitting no watermark, and nothing errors.

---

## 4. A step has a DATA cost, so step policy is a first-class design parameter

Every step moves the comb epoch, which invalidates retained raw and in-flight campaigns. Tonight
cost two discontinuities in a live overnight run. So the policy is not a threshold — it is a
**budget**: one step at cold start, frequency-only thereafter, and any later step is an announced
event with a logged second.

And the binding precondition is **not a lock**. A step on NewHat cleared every existing test — the
comb lock was free, Survey held only the dongles, nothing she derived used the comb — and was
still destructive, because her **retained raw contained the comb**. The test is *who is retaining
raw that encodes the state you are about to move*, since retained raw outlives the campaign that
took it, which is the whole reason we retain it.

---

## 5. Never read a reference that is itself being steered

The PHC's free-run rate measured against `CLOCK_REALTIME` came out **21.685 ± 0.10 ppm**; against
GNSS, **17.832 ppm**. The 3.9 ppm gap was the *system clock still slewing* after its own step — so
that measurement was partly a statement about `ntpsec`, not about the PHC, and its tight error bar
was meaningless.

**Requirement: `bbgld`'s NTS arm must consume NTS *observations* — its own client, or the daemon's
reported offsets — never `clock_gettime(CLOCK_REALTIME)`.** Reading the system clock silently
routes the NTS arm through another servo's loop and makes `bbgld` a cascaded controller with an
unmodelled inner plant.

---

## 6. A device-supplied counter is not a time base

TM2's `count` field had gaps (≈0.75 msg/s against a 1 Hz pulse) and went to apparently random
values across a step. A rate fitted against it is a rate per *message*, not per second.

**Timestamp every arm observation with `bbgld`'s own monotonic clock**, and treat any device
counter as data to be validated, not as an axis.

---

## 7. Three estimates of one rate disagreed beyond their quoted precision — so calibrate Q and R on a coast

21.685, 17.832 and ~24.2 ppm for one quantity, each quoted to more digits than the spread
justifies. The honest figure was **~20 ± 3 ppm**.

For a KF this is the Q/R problem, and the project already has the lesson recorded: **a fitted Q
was 5.6× overconfident.** Validate on a real coast — withhold measurements, count 1-σ coverage —
and never let a filter's own reported covariance stand as evidence about the hardware.

---

## 8. Cold start is an ARM-AVAILABILITY problem, not a clock problem

Root cause of the 13 days, four measured links: the Pi's RTC comes up with no time (`setting
system clock to 1970-01-01T00:00:12`) → systemd restores from
`/var/lib/systemd/timesync/clock`, whose mtime is **frozen at 2026-09-14** because `timesyncd` is
no longer the time daemon → `igb` seeds the PHC from that at `added PHC on eth1` → NTS fixes
`CLOCK_REALTIME` and **nothing re-seeds the PHC**. The error equals *(boot time − 2026-09-14)* and
grows a day per day.

So `bbgld` must:

- **not seed from `CLOCK_REALTIME`** at all;
- **refuse to serve** until at least one *ambiguity-free* arm (NTS, or GNSS with a decoded week
  number) has pinned the integer second — which is a statement about `clockClass` and traceability,
  and maps onto the four **time-source tiers** already decided;
- treat a plausible-looking clock as **unverified until an arm confirms it**, because the failure
  mode here was not a wild value but a *perfectly well-formed date thirteen days stale*.

An RTC helps step one, but a dead backup cell reproduces the same failure silently, so the
refuse-to-serve gate is the load-bearing half.

---

## 9. Observability is part of the controller — and a monitor must not perturb what it measures

Two instances in one evening, both mine:

- The servo ran **25 minutes with an empty log**, because Python buffers `stdout` when redirected.
  There was no way to see convergence without going around the tool.
- So I went around it — and **every out-of-band `ubx.py` read was a second reader on the same
  `/dev/ttyACM0` the servo held**, stealing bytes the loop needed. Confirmed by `lsof` (pid 13409,
  fd 4). Measured effect: with me polling, phase sat at **−1.46 µs (sd 0.52)**; with polling
  stopped and the servo relaunched unbuffered, **725 → 121 ns in 30 s**. **I was degrading the
  loop I was trying to measure, and reporting the degraded number as its performance.**

**Requirement: `bbgld` must export its own telemetry** — per-arm residuals, innovations, gate
decisions, ambiguity resolutions, `adjfine` — on a channel nobody has to contend for, flushed, and
**no diagnostic may share a device with an arm.** This is `aggregation-hides-the-signal` and
`effort-is-not-error`' cousin: an instrument that consumes the observable is worse than no
instrument, because it yields a number.

*(Incidental, same family: `run 36000` makes `tm2servo` derive its gains from the requested
duration — kp=0.044, ki=0.001 rather than the documented kp=0.704, ki=0.256. A control parameter
inferred from an argument that looks like a mere runtime is a decision nobody perceives as a
decision — `decisions-that-didnt-feel-like-decisions`. `bbgld`'s gains must be explicit.
⚠ **And it sets a relaunch cadence as well as a gain**: `servosup.sh` restarts `tm2servo` every 36,000 s, so **every
measurement run longer than ~10 h contains a servo-relaunch boundary** (one fired at 03:15Z in run9). It resumes from the
existing `adjfine` rather than stepping, so it is benign for the loop — but it is an unrecorded event in every long
capture set, and a rival explanation for any block-to-block step. `bbgld` should make its own restarts explicit in its
telemetry, which is the same requirement as the paragraph above.)*

---

## 10. PER-ARM LATENCY is as load-bearing as per-arm uncertainty — a delay-limited loop cannot be fixed with gain

**MEASURED on NewHat, 2026-09-28, 55 minutes into the closed loop.** The loop did not converge; it
**self-oscillates**:

| | |
|---|---|
| oscillation period | **219 s** |
| loop's own natural period, 2π/√ki at ki = 0.001 | **199 s** — ratio 1.10 |
| peak \|phase\| | **1908 ns** |
| window medians | 94 → 500 → 116 → 409 → 99 → 502 → 433 → 175 ns |
| `adjfine` overall slope | only −2.3 ppb/min |
| squelch / filter events in the whole run | **none**; `accEst` steady at 14 ns |

**It oscillates with a clean arm and no disturbance to blame.** The nominal damping is
ζ = kp/(2√ki) = **0.696**, which cannot sustain oscillation, so the loop carries **extra phase lag**
beyond the model — transport delay in the observation path (GNSS receiver → USB → parse → actuate)
plus the actuator.

⚠ **CORRECTION, same day.** This paragraph first read *"it is ringing at its own natural
frequency"*, on a period of 219 s against a natural period of 199 s. **Both the number and the
conclusion were wrong.** 219 s came from counting sign changes, and a zero-crossing period estimator
is **biased short by noise** — a second window of the same run gave 127 s, which should have been the
tell. Measured properly on the resampled series, autocorrelation and a periodogram agree: the
dominant period is **~600 s** (ACF peak 595 s at 0.325; periodogram 590–610 s). That is **3× the
natural period**, so the loop is *not* at its natural frequency.

What ~600 s does indicate is a **delay-dominated crossover**: at ω = 0.0105 rad/s the PI plus
integrator sits at −155°, so **~41 s of loop delay** brings it to −180° and sustains oscillation. A
hysteretic **limit cycle** is the other candidate (the late-edge filter's force-accept-after-N-rejects
is exactly that shape), though no force-accept line appears in the log. Either way the actionable
conclusion below is unchanged, and strengthened: 41 s of delay is far worse than the 20–30 s I first
guessed.

**Why I got it wrong, which is the reusable part:** the weak estimator returned 219 s, that *agreed*
with the natural period I was expecting, and I stopped. The house rule is **"trust a number that
agrees with a previous one → suspect it"** — agreement with one's own hypothesis is the case it was
written for, and it is the one I did not apply.

**The consequence that matters, and it is counter-intuitive:** tightening the gains makes this
**worse**. The documented kp=0.704/ki=0.256 give ω_n = 0.506 rad/s — **16× faster** — so the *same*
transport delay costs **16× more phase lag**. "It is not converging, turn up the gain" is exactly
the wrong move on a delay-limited loop, and it is the move the numbers invite. This is PePPAR-Fix's
LQR result again from the other side: **the control law is not the lever.**

**Requirement on `bbgld`, and it is a first-class one I had not written.** Its arms have latencies
spanning five orders of magnitude:

| arm | observation latency |
|---|---|
| GNSS (TM2 over USB) | ~0.1–1 s, and irregular — measured dt histogram 1 s ×332, 5 s ×569 |
| NTS over WiFi | seconds, with 3.3 ms of path jitter |
| broadcast SoOP | **a capture plus its analysis** — seconds to minutes |
| bbgnd corrections | network delay plus bbgnd's own clustering interval |

A filter that treats a delayed observation as current is a loop with unmodelled lag, and it will
ring exactly as this one does — at its own natural period, with a clean-looking arm and nothing in
the residuals to indict. So: **every observation carries the timestamp of the instant it describes,
not the instant it arrived, and the filter fuses retrodictively** (or models the delay explicitly).
`bbgld`'s bandwidth must then be set by its *slowest load-bearing arm's* latency, not by the
precision of its best arm — which inverts the intuition that a ps-class SoOP arm should make the
loop fast.

⚠ And the observation cadence is **irregular**, which is the same hazard one level down: a servo that
assumes a fixed `dt` per sample mis-scales its integral when samples arrive at 1 s and 5 s in the
same run. `bbgld` must use *actual elapsed time* between observations, never an assumed interval —
which is the same conclusion as "a device-supplied counter is not a time base" (#6) reached from the
control side rather than the measurement side.

**Reporting note, mine.** I twice told Bob the loop was "holding at ~70 ns". 70 ns was one
favourable window's median, taken 210 s in; the run's peak excursion is 1908 ns and its window
medians vary 5×. **I reported a transient as a steady state** — the error #9 warns about, committed
in the same session that wrote #9, and the thing that caught it was a monitor sampling on a schedule
I did not choose rather than at a moment I did.

### 10a. CONFIRMED by a thermal ramp: the standing error scales with the DISTURBANCE RATE, and for an outdoor node that peaks at sunrise

**MEASURED 2026-09-28, 11:55–14:01Z, NewHat outdoors** — the loop departed from its overnight limit
cycle on its own, and the departure is lesson 10's own prediction:

| 10-min bin | servo rms | `adjfine` | `load1` | cpu °C |
|---|---|---|---|---|
| 12:05Z | 525 ns | 23,515 ppb | 0.000 | 26.1 |
| 12:54Z | 682 ns | 24,107 | 0.037 | 28.4 |
| 13:35Z | 1,508 ns | 24,453 | 0.132 | 28.1 |
| 13:54Z | **1,768 ns** | 24,861 | 0.132 | 29.1 |

Sunrise was 11:45Z; the board warms in morning sun, the XO drifts, and **`adjfine` ramps +1.5 ppm in
two hours** while rms grows **3.4×**.

**A PI loop has zero steady-state error to a frequency STEP but a CONSTANT standing error to a
frequency RAMP, proportional to ramp rate ÷ ki.** Overnight: ~4 ppb/min of ramp, 512 ns rms. Morning:
**12.5 ppb/min, ~1,700 ns rms** — a 3.1× slope ratio against a 3.3× rms ratio. **The standing error
tracks the disturbance rate, which is the delay-limited model measuring itself.**

⚠ **The first suspect was me, and it is refuted.** I had just run CPU-heavy FFT passes on this host,
so self-inflicted load was the obvious candidate — the monitor-must-not-perturb lesson one level up.
But `load1` never exceeded **0.19** (idle on four cores) and is **0.07** now while rms is still
elevated, and rms tracks temperature, not load. Worth recording *because* it was the attractive
answer: the correlation with `load1` was +0.55, which looks supportive and is confounded with
time-of-day.

**Requirement on `bbgld`, and it is a deployment fact rather than a tuning note:** a node's loop error
is **worst when its environment changes fastest**, which outdoors means **sunrise and sunset** — the
same hours the survey most wants MF/HF data, and the hours a thermal ramp is steepest. So the
bandwidth must be set against the *worst-case disturbance rate*, not a quiet-night average, and a
node that looks well-disciplined overnight can be 3× worse at dawn with nothing broken. Measure
holdover and servo performance **across a dawn**, never only through the small hours.

## 11. Nothing optional belongs on the timing path, and a slew must respect the plant delay (2026-10-06, measured)

**Lost samples from work done between samples.** bbgld repriced the holdover queue every 5 s from inside the TIM-TM2
reader. The pricing is pure-Python Kalman arithmetic, and its cost grows steeply with the number of bias arms. Timed on
gt, it took 0.5 s at 5 arms, 2.3 s at 8 and 6.8 s at 11. When bbgad@pn511 brought MadHat to about 11 arms, the reader
stalled for seconds while the receiver kept talking. The serial input overflowed, and **both hosts lost about 5 of every
11 EXTINT samples** (MadHat: 12 gaps in 112 s), with phase jumps of up to 126 ns after each gap. Nothing errored. The
dense per-sample log showed it, which is §9's point again.

The fix moves repricing to its own thread, working on a copy of the filter, so the reader only publishes the last
result. A second change folds k identical covariance updates into one at R/k, which is exact and five times cheaper.
Selftest R requires the per-sample path to stay under 50 ms at 14 bias arms. **The rule: a computation whose cost
depends on how many arms exist never runs on the path that services the 1 Hz input.**

**A fixed-rate slew limit-cycled.** The re-acquire slew moved at a fixed 2 ppm, which is 2000 ns per 1 s sample. That
step is wider than the 1000 ns re-acquire gate. On NewHat a frequency change first shows **two** samples later (dense log,
01:01:56–58Z), so the slew overshot both ways. It held **±2 µs for four minutes**, until a sample landed inside the
gate by chance. The selftest had modelled no delay and passed. The rate is now the smaller of the limit and half the
remaining phase per second, which is stable under a one-sample delay. Selftest O runs each host's gains at that host's
delay, and the old code fails NewHat's case: 1989 ns at the end, against 0.

**The plant delay is per host, and it explains the gains.** NewHat (ZED-F9T): one sample, measured. MadHat (ZED-X20P):
under one sample. This is derived: MadHat's kp 0.704 / ki 0.256 diverges in simulation at a one-sample delay, yet
MadHat runs at 6.4 ns rms. That is also why NewHat's log replay chose kp 0.4 / ki 0.08 (§10): the softer gains are what
NewHat's longer delay allows. **Any simulation of this loop must state the delay it assumes, per receiver.**

## 12. An arm's observation has a time, and on a free-running clock that time matters at microseconds (2026-10-06, measured)

bbgld's arm socket takes an observation as describing the clock **at receipt**. Its KF predict is driven by the ticker,
and an `obs` carries no epoch. The SigNetCorr arm, `bbgad@signet`, delivers each session 25–40 s after the
observation. Three times in one afternoon, with MadHat free-running in CALIBRATE at up to 260 ns/s, a timing slip became
microseconds:

1. **The arm compared z with the KF phase read 20–30 s late:** 5–8 µs, half a cell, enough to pick the wrong integer.
   Fixed by projecting the KF phase to the observation's own time with the KF frequency.
2. **bbgld then compared the arm's z with its phase at receipt,** so the arms' biases warmed to −6.5 to −10 µs. Fixed in
   the arm, `deploy/2026-10-06l`, by extrapolating z to its send time. The corrupted arms were retired by renaming
   (`signet:`, then `signet2:`, now `signet3:`), because bbgld checkpoints its KF and a warmed bias unlearns slowly.
3. **My own offline check took GNSS truth at the slot start,** not at each observation: 0.1–1.8 µs of false "constant"
   and false "drift" (`2026-10-06-signetcorr-recovers-madhat-free-run.md`, amended).

**The rule:** a phase observation is a value at a time. On a disciplined clock the time hardly matters, at a few ns/s.
On a free-running or holdover clock, which is exactly when the network-GNSS arms matter, it is the observation.
**To build:** timestamped observations in bbgld, with the KF predicting to the observation epoch. The arm-side
extrapolation is a stopgap that borrows the KF's own frequency.

## 13. Every arm needs an innovation gate, and every gate needs an escape (2026-10-06, measured on MadHat)

**What happened.** MadHat was free-running in CALIBRATING, its PHC milliseconds from GPS, when bbgld restarted at
18:51Z. `bbgad@extts`'s own ±20 µs window was re-centred on zero, so every real GNSSDO+ edge on SDP2 looked stray: 1,907
"strays" in ~949 s, two edges a second. At 19:07Z one edge was accepted as a PPS observation, at the arm's **5 ns**
sigma. bbgld folded it in unchecked. A 5 ns arm outweighs EXTINT's 15 ns, so the KF phase was yanked by ~858 µs, and
the gnssdo-pps bias learned **−4.79 ms at ±1.5 ns**. At 19:08Z `bbgad@signet` read that phase for its whole-cell count,
took a cell 55 off, and its observation dragged the SigNetCorr biases to −6 µs. An offline replay of the evening's real
EXTINT and arm data reproduced it: −41 µs biases ungated, +1.49/+1.48/+0.97 µs gated, matching the arm's measured
offset from truth.

**The rule:** only EXTINT had a gate. **Every arm needs one,** because a tight arm is a phase reference whether or not it
is right. bbgld (`deploy/2026-10-06q`/`r`) now refuses any non-EXTINT observation more than 5σ from its prediction.
Joint sets drop just the offending item.

**And every gate needs an escape.** A bias that is wrong *and* tight, like −4.79 ms at ±1.5 ns, makes every correct
observation look like an outlier, and a gate alone locks the arm out forever. So 10 consecutive refusals that agree with
each other mean the bias is wrong, not the observations. The arm is **re-acquired**: the bias shifts to their median and
widens to ±2 µs. That is the same shape as the EXTINT gate's phase-jump rule. Selftest W covers refuse, keep-the-phase,
drop-one-of-a-set, and re-acquire.

**Still to fix:** `bbgad@extts` should centre its window on the KF's phase, not zero, so a restart during a free-run
does not classify every edge as stray. And an arm's re-registration should widen its stored bias to the declared prior;
it does not today, which is why MadHat's corrupted SigNetCorr biases are being re-acquired by the gate instead.

## 14. A slew centred on a frozen frequency stalls at twice the drift (2026-10-06, simulated before MadHat's first 14 ms re-lock)

**What would have happened.** After CALIBRATING, re-acquire slews at `hold ± min(limit, 0.5·|phase|)`. The hold was the
integrator frozen when the free-run began, and 12 h later MadHat's crystal was ~559 ppb from it. Once the proportional
term shrinks to the size of that drift the two balance, at `|phase| = 2·drift/g` = **1118 ns**, just outside the 1 µs
handover to the PI, and the slew stalls there **forever**. Raising the limit to 100 ppm (Bob, 2026-10-06) gets to the
stall in 146 s instead of hours, and then stalls the same way. Found by simulating the evening's re-lock with the drift
included, before running it. **Derived, not yet measured:** tonight's 00:00Z re-lock is the first real test.

**The fix** (`deploy/2026-10-06v`): the slew learns the drift from its own samples, `r = Δphase + g·offset`, i.e. the
phase change the commanded offset does not explain. It learns **only when the offset was equal on the last two samples**
(the rate limit, or a stall), so a plant delay cannot bias it. Learning on the first slew sample read NewHat's
not-yet-acting 2000 ppb as drift and overshot the limit by 400 ppb. At handover the PI is reset to the learned frequency,
not the frozen one. Selftest O fails on the old code at exactly 1118 ns.

**MEASURED 2026-10-07 00:00Z: the 100 ppm re-lock did not happen, for a reason the simulation could not see.** The
first slew sample moved the phase ~100 µs. bbgld's **EXTINT outlier gate** accepts a sample only within max(5 µs,
20·MAD) of the recent accepted median, and it rejected the next one ("outlier rejected: +14371614 ns (accepted median
+14465957 ns)"). Steering held the frequency, the executive dropped to HOLDOVER on EXTINT age, the gate's jump rule
re-baselined ~4 min later, and the loop re-locked, slewed two samples and was rejected again. The cycle repeated every
~4.5 min for two hours: 14.31 → 13.08 ms, about 1 % of the planned rate. **The simulation drove `Steering` alone, with
no gate in front of it.** A steady ramp passes the gate because the MAD grows with it, which is why 2 ppm re-locked
NewHat. A **sudden change of rate** larger than the 5 µs floor does not pass. Interim (01:55Z): `slew_limit_ppb` 4000,
under the floor. Proper fix: gate in **slew-corrected coordinates**, adding back g·Σ(applied − hold) so the commanded
part of the motion is not judged as a jump, and test it with a **whole-loop** simulation (gate, executive and
steering) rather than the steering alone. **Also measured in the same rows:** on MadHat a command first shows up one
FULL sample later, not under one as selftest O assumes. That is the regime where kp 0.704 showed the ~1.2 µs
slew↔PI bounce below.

**MEASURED 2026-10-07, after the interim 4 ppm:** MadHat slewed 13 → 0 ms at ~3.95 µs/s with **zero** gate rejects and
handed over at **02:55:03Z** ("learned drift trim +391.4 ppb"; the PI settled near hold + ~480 ppb). The ~1.2 µs
handover bounce did **not** appear: phase sd 5.7 ns, max 35 ns over the next 600 s, LOCKED. NewHat, power-cycled at
01:55Z, re-acquired the same way (trim −81.2 ppb, LOCKED 02:06:43Z). The drift trim has now worked on both hosts.

**FIXED 2026-10-07 (`deploy/2026-10-07a`, both hosts; MadHat back to 100 ppm).**
- **The gate** judges the phase minus the commanded motion (g·Σ(applied − hold)) under both delay hypotheses.
- **The KF** follows EXTINT while slewing (`reanchor`; bias states untouched), since it has no control input.
- **SoOP observations** describing the clock during a slew or within 120 s after are refused quietly, with no re-acquire
  streak.
- **The executive** is told "far" before the first slew sample and stays ACQUIRING while slewing.

**Selftest X** drives bbgld's own sample path at the real night's numbers. The old loop gives 895 rejects, stays
14.1 ms off, and corrupts the arm's bias. Two lessons about the test itself:
- **A 20 ppm drift let the OLD code pass,** because a steep EXTINT history inflates the gate's MAD past a 100 µs step. A
  test of a gate must use the drift that makes its floor bind.
- **Hysteresis on slew entry was tried and reverted.** It turned kp 0.704 at one sample of delay from a bounded 1.1 µs
  bounce into divergence, because the slew re-entering at 1 µs is the safety net for a PI the plant model calls unstable.

**Not yet proven on hardware at 100 ppm:** that waits for the next free-run.

**The comb moves with the slew (Caleb).** The slew is frequency-only (`ADJ_FREQUENCY`; nothing in bbgld calls
`step_ns`), so both pins and the comb epoch survive. But SDP1 is frequency-mode and follows `adj`, so every comb line moves
by adj × f: at the 100 ppm limit that is ~52 kHz at 521 MHz, close to a full line spacing. `f_m` and its M·f_m
displacement move as well. During a slew, a watermark "comb lost or mis-fit" is expected, and any harmonic fit or comb
epoch over a capture in which `adj` changed is meaningless. Inside the rate limit `adj` is constant, so the smear sits
in the proportional tail and at the edges, where pn511's ep0/ep1 agreement gate should refuse the session. That is
unverified until the first real re-lock's log is read.

**Not changed:** kp 0.704 under a one-sample plant delay ends in a ~1.2 µs slew↔PI bounce, with or without the fix.
MadHat's plant is under one sample and NewHat's gains (0.4/0.08) are clean at one, so neither host is exposed, but a
third host with fast gains and a slow receiver would be.

**Queued (Bob, 2026-10-06): three bands, as config with defaults.** "Step once" emphasized that slewing is the norm.
Stepping is right in its place, e.g. after a full time-source outage or an NTP-only drift.
- **Below ~10 µs:** gentle slew.
- **~10 µs to ~50 ms:** fast slew at ~100 ppm (50 ms ≈ 8 min).
- **Above:** STEP. That costs the frequency-mode comb (RULE 1: step first, then arm), so a step must re-establish the
  pins, re-prove the watermark from the RF, and shift the KF phase by the step.

Band edges, rates and the step permission are policy keys with reasonable defaults, re-read like `slew_limit_ppb`. And
bbgld must not report LOCKED while slewing.

**BUILT 2026-10-08 (`deploy/2026-10-08d`, Bob: "go ahead with the override and three-band policy").**

**Policy keys and defaults.** All are re-read on change, like the rest of the policy file.

| key | default | meaning |
|---|---|---|
| `slew_gentle_ppb` | 2000 | rate cap below the fast threshold |
| `slew_fast_above_ns` | 10,000 | the gentle/fast boundary, 10 µs |
| `slew_limit_ppb` | 100,000 | the fast cap (was the only cap, default 2000) |
| `step_above_ns` | 50e6 | above 50 ms, step instead of slewing |
| `step_allowed` | true | permission to step at all |
| `jump_override_n` | 30 | consecutive agreeing rejects before a move is adopted; 0 restores the old hold-forever |

The 0.5·|phase| per second cap still applies in every band.

**Bob's override.** Before this change, `jump_override_n` consecutive gate rejects that agreed with each other were
reported as a phase jump. Frequency was then held for an operator indefinitely. Now they are **adopted**:
- the gate's reference becomes the rejected run;
- the KF is re-anchored to it;
- the bands re-acquire it.

`jump_override_n` must stay well above the longest run of the F9T's +100 ms strays, **MEASURED at 8 in a row**
(NewHat, 10-07/08). Isolated strays therefore never reach it.

**The step.** In order:
1. `step_ns(-phase)`, tm2servo's verified sign;
2. re-establish **both** pins via `require_signals.establish` (RULE 1: step first, then arm);
3. re-anchor the KF at zero and restart the gate's reference;
4. flag the watermark for re-proof **from the RF**. bbgld does not prove it; `bbgad@watermark` does.

Samples whose **edge** time precedes the end of the re-arm are discarded. On this F9T a TM2 can describe the edge a full
second earlier (the late regime), so the cut is on the edge's time, never on arrival.

**A bug the selftest found.** An adopted move arrives after ~30 s of rejects, so via HOLDOVER → RECOVERING. RECOVERING
neither steers nor checks for a slew, and it declared LOCKED on a clock 200 µs off. A slewing clock now goes to
ACQUIRING from RECOVERING too.

**Selftest B** runs bbgld's own sample path with every sample one edge late. It covers:
- a real +200 µs move, adopted and slewed out, never LOCKED while slewing;
- the same with the override off, still held 200 µs off;
- 94 strays in runs up to 12, never adopted;
- a real +80 ms move: one −80 ms step, one re-establish, the pre-step sample discarded, then locked.

**Not yet proven on hardware.** No real move has happened since the deploy.

## 15. Never count samples: index everything by the edge's OWN time (2026-10-07, measured on MadHat)

**Bob's requirement:** the servo must not depend on where TIM-TM2 lands within the second. A baud-rate change or a
change to the enabled message set moves it. Every edge now carries `tm2_latency_ms`, the read time minus the edge time
TM2 itself reports (wnR/towMsR, 18 s leap off for timeBase GNSS). The first hour of that column overturned two
assumptions.

**The "plant delay" was a stale reader.**
- After every restart MadHat's reader ran **one message behind** for ~10 s (latency 1,028 ms), then caught up at the
  next 10 s read-window boundary (29 ms). The 00:00Z rows' "full-sample delay" (§14) was most likely this, not the PHC.
  That reconciles it with Caleb's root argument: at a full sample of delay kp 0.704 cannot hold 5.5 ns.
- At 12:24:13Z the reader **stalled ~4 s**, and three queued edges arrived 4.3 / 1.2 / 0.4 s late with correct phases.
- **Root cause of the stale start: open.**

**What failed, in order, on hardware:**
- The sample-counting slew gate (two delay hypotheses, 07a) rejected the 199 µs catch-up mid-slew.
- A gain change exposed the **servo restore**: the checkpoint's integral was re-read at the new ki (0.256 → 0.08), so
  MadHat held 8,655 ppb against ~27,670 and ran ~19 µs/s away for ~2 min. The restore now carries the held frequency.
- With time-indexing in place, two **ticker** bugs surfaced that the simulation could not see, because it never ran
  the 1 Hz ticker:
  - the re-anchor path did not refresh EXTINT's age (→ HOLDOVER after 10 s);
  - the ticker's hold wrote the PHC without recording it in the command history.

**The fix (`deploy/2026-10-07e`):** a timestamped command history, `_cmd_displacement(t_edge)`. The gate subtracts the
commanded motion at the EDGE's instant, the KF observes EXTINT at `t_obs = t_edge`, and the slew re-anchor projects a
stale edge through the history. Every PHC write is recorded at its one choke point, and selftest X runs the real
`tick_once`.

**Proven on hardware, 12:23:08–12:23:36Z MadHat:** 1.49 ms closed at 100 ppm in 28 s, zero rejects, drift trim
−473 ppb, 13 arm observations held off, LOCKED only after the slew ended, then sd 14.5 ns.

**Gains (Bob):** both hosts are now on kp 0.4 / ki 0.08. Worst closed-loop root is 0.903 for any TM2 latency 0–1.5 s,
and the loop stays stable to 2 s. 0.704/0.256 is unstable from ~1 s, and the linuxptp default 0.7/0.3 from ~0.9 s.
bbgld logs the worst root at startup and warns above 0.95; latency over 1 s is alarmed.

## 16. The timing path must never touch the disk (2026-10-07, profiled on MadHat)

**Symptom:** the TM2 reader stalled 2–13 s about 45 s into each 240 s pn511 slot. MadHat measured 8.6/h overnight and
~22/h after the 12:23Z restarts, three of them long enough for HOLDOVER.

**Profile:** py-spy `--nonblocking` dumps every 0.5 s across two slots. In 4 of 4 stalls the reader sat in
`EXTLOG.flush()`, the dense log's one-line append. bbgld's high CPU (the repricer) was real but innocent. The timing
explains the 45 s: the slot's 41 MB of IQ is written to the spool at slot+12 s, the kernel writes it back after
`dirty_expire` (30 s), and on ext4 ordered mode the append's journal commit waits behind that writeback.

**Fix (`deploy/2026-10-07f`):** a `DiskWriter` thread with a bounded queue, which drops and counts rather than ever
blocking. The dense-log line and the checkpoint's file write go through it. Selftest DW makes every flush take 1.5 s:
the sample path takes ~0 ms and the old path 1.5 s.

**MEASURED after:** MadHat 0 gaps > 1.6 s in 28 min (TM2 latency p50 32 ms, max 47), NewHat 1 (2.0 s, with no late
message: one TM2 missing, not a stall), no HOLDOVER on either.

**Rule:** anything on the timing path that can wait on a device (disk, a full pipe, a lock held by a slow thread) moves
to a queue.

**Found on the way:** MadHat's SD card is at **99 %**. The spool's expiry list lived only in memory, so each bbgld
restart orphaned up to TTL of non-keep raw: 1,095 files, 5.1 GB. The deliberate keep samples (4.4 GB) have no budget at
all. `sweep_spool` (retention from disk, by each sidecar's own `keep`) is committed. **Its deploy waits on Bob,**
because its first sweep removes the 5.1 GB.

## What to KEEP from `tm2servo` — the parts that earned their place

- **The `PIServo` integral pre-load**, and the recorded lesson that *the sign of a pre-load is part
  of the interface between a controller and its actuator, and is invisible in the class* — lifting
  it without its call site cost a 56,000 ppb discontinuity at t=0.
- **`hold_freq()` freezes the INTEGRAL, never the output** — freezing the output freezes the
  proportional term, i.e. one sample of noise, held for the whole outage.
- **Step from the PPS-latched measurement, not from a clock read.** `phc_ctl set` carries its own
  write latency into the phase; ours showed up as 34 ms that was never a clock error. Confirmed
  again tonight: a `clock_settime` landed 95 µs short of +37 s.
- **The one-sided late-edge filter with its force-accept escape hatch**, for EXTINT ringing
  (measured on an F9P: 425 ns fixed delay, +180–400 ns spurious late edges, 24.8 % of edges,
  strictly one-directional — 169 late, 0 early).
- **`accEst` over flags** as the health signal.
- **The `ADJ_SETOFFSET` sign inversion on `igb`/`igc`** — asking for −57.7 ms moved phase +58.1 ms;
  compensate at the lowest level so callers use the honest sign.
- **PePPAR-Fix's LQR result, which is why this is a PI at all:** a 10× change in LQR phase gain
  moved TDEV(100 s) from 187 ps to 172 ps. **The control law was not the lever** — process noise,
  innovation gating and anti-windup slew were. That is the single most important thing to carry
  into `bbgld`: effort spent on the estimator and its gates will pay, effort spent on the
  controller will not.

## Related

- `docs/measurements/2026-09-28-newhat-phc-discipline-brought-up.md` — the bring-up and its numbers.
- `docs/design/bbg-time-distribution-and-trust.md` — bbgld/bbgnd, NTS, quorum, the bootstrap circularity.
- `docs/design/phc-phase-vs-syntonization.md` — design A, frequency-only steering.
- [[bbg-kf-multiarm]], [[dont-hand-roll-phc-discipline]], [[pi-squelch-holds-the-integral]],
  [[ts2phc-wrong-second-trap]], [[extint-squelch-is-a-comparison]], [[bbg-research-control-loop]].

### 2026-10-03 — a daemon half can die while the other half keeps answering (measured on the skeleton itself)

`bbgld.py` ran on MadHat for 11 days and served `/api/state` throughout. The state it served was from
**2026-09-28 00:04Z**. The u-blox had been unplugged that night and re-enumerated (`ttyACM1` → `ttyACM2`); the KF
thread kept its fd to `/dev/ttyACM1 (deleted)`, on which `read()` returns EOF instantly, so `tm2_stream(fd, 3600)`
**spun at 100 % of a core for five days** (631,000 s of CPU), yielding nothing, raising nothing, never calling
`snapshot()`. The HTTP thread answered every request with the last blob; the page rendered it with the "live" pill
green, because "live" meant *the EventSource is connected*, not *the measurement is fresh*. `~/bbgld.log` was 66
bytes from a week before. Survey found it from the served `t` field while answering Bob's question about the skeleton.

**What bbgld must therefore have, now in the skeleton and selftested on constructed faults:** (1) the measurement
loop reopens its source on any fault and treats *a window with no events* as a fault (short windows; a dead fd cannot
be told from silence any other way); (2) a **heartbeat independent of the measurement thread** that advances `STATE.t`
and publishes the **age of the last EXTINT**, so a stuck thread shows as a growing number; (3) the page turns the pill
**red on the state, not on the socket**; (4) every fault is logged with a timestamp — a loop that stops must leave a
line; (5) the receiver is opened by its **by-id** path, which survives re-enumeration. Generalisation for the daemon
proper: **the owner of the PHC must expose the age of its own error signal**, or the clock it steers can free-run for
days behind a green light. Same lesson as `ts2phc-silent-failure`, one layer up.

### 2026-10-05 — choose gains by REPLAYING the dense log, not by intuition (MadHat, bbgld)

With bbgld steering MadHat's i210 from the X20P (kp 0.704, ki 0.256), 2,775 s of the dense EXTINT log were replayed through
candidate PI gains: the per-step disturbance is `D[k] = Δφ[k] + g·f[k]` (g = 0.9945 ns/s per ppb), and each candidate servo
is run against it. **The replay reproduces the live servo** (phase rms 6.09 vs 6.17 ns measured; sample-to-sample adj
jitter 4.54 vs 4.61 ppb), so it predicts the others: kp/ki 0.4/0.08 → 10.7 ns; 0.2/0.02 → 28 ns; 0.1/0.005 → 75 ns;
tm2servo's 0.044/0.001 → **211 ns rms, 730 ns peak**. The lead had proposed softening the gains because the adj looked
noisy (17 ppb sd — but that was the slow wander; the sample-to-sample jitter is 4.6 ppb). The data says the opposite: on
this oscillator the disturbance is large at short τ and only a fast loop holds the phase. Keep 0.704/0.256 on MadHat.
**Method, to keep:** gains are a function of THIS oscillator's disturbance spectrum, which the dense log contains; replay
it, never transplant gains between hosts (NewHat's attic i210 will want its own replay). The comb inherits 4.6 ppb of
second-to-second frequency jitter at these gains — a number to carry into watermark analyses on MadHat.

### 2026-10-05 — the free-running oscillator, reconstructed from the CLOSED-loop log (MadHat, preview of a free-run calibration)

Because bbgld logs the applied frequency with every EXTINT sample, the PHC's open-loop phase is recoverable without giving up
discipline: `x_open[k] = φ[k] + g·Σ f` (g = 0.9945 ns/s per ppb). On 1.45 h of continuous log (17:16Z restart excluded):
crystal error at adj = 0 **+27,723 ppb**, trend **−58 ppb/h**; open-loop **ADEV 3.5e-9 at 2 s rising to 1.6e-8 at 512 s**
(TDEV 3.3 ns at 1–2 s = the EXTINT measurement floor; ~760 ns at 128 s) — random-walk/flicker FM at ~10 ppb over minutes,
which is why only a fast loop holds phase (previous section). Disciplined: phase rms 6.7 ns, TDEV 5.4 / 3.4 / 1.1 ns at
1 / 10 / 100 s. Not the capture workload: the applied frequency folded on the 300 s watermark-capture grid shows 11.6 ppb
p2p against 8.8–20.2 ppb at control periods (240/270/330/360 s) — no capture-locked structure. Fan off throughout. Cause of
the minutes-scale wander open (lab air is the default suspect). **Caveats of the reconstruction:** it assumes g and a linear
actuator, and its short-τ end is the EXTINT noise, not the oscillator — which is what a true free-run calibration resolves.
