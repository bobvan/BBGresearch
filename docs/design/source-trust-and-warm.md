# Source trust: STARTING vs WARM, and every source is suspect

**Bob, 2026-10-08/09.** Status: **principles DECIDED; criteria DECIDED in outline; numbers and code OPEN.**
This supersedes the jump *override* built earlier the same evening (`deploy/2026-10-08d`). That build adopted a
consistent EXTINT jump after 30 agreeing rejects and stepped the PHC above 50 ms. Since 2026-10-09 01:04Z both hosts
disable it by policy (`jump_override_n: 0`, `step_allowed: false`).

## The principle

Our mission is GNSS failure resilience, so **no time source is special, and TM2 is not.** Every source is judged
against the clock's own model.

**A TCXO drifts gradually but never steps.** Once the clock is warm, a phase jump in any source is that source's
fault. The source is rejected until a human re-admits it; it is never adopted.

**A physical bound applies even with one source.** A source that implies our oscillator is more than **±500 ppm** off
is rejected, as NTP does (its MAXFREQ). A 100 ms TM2 stray implies ~100,000 ppm, so physics rejects it before any
statistics.

`gnss-failure-classes.md` already names the startup vulnerability. A starting clock does not know its own crystal's
offset, so it cannot defend itself. Hence two states.

## STARTING and WARM (Bob: "for now, I'll stay with starting and warm")

- **STARTING.** The clock may be stepped. `bbg-startup` steps once, cross-checked against NTS. Large phase moves may
  be adopted.
- **WARM.** Nothing a source says can move the clock's phase by a jump. A source that keeps disagreeing is a
  **falseticker**: excluded, logged, and shown on the page until a human re-admits it **by CLI**. There is no web
  authentication yet, deliberately (Bob). The clock carries on from its other sources, or in holdover.

**Later, possibly:** trust as its own dimension, separate from the executive mode, splitting **phase** reference
from **frequency** reference: FREQUENCY-LOCKED (not yet phase-locked), PHASE-LOCKED (not yet frequency-locked),
LOCKED (both). Not now.

## What makes a clock WARM: independence, not elapsed time

Time alone cannot define WARM, because sources differ (Bob). WARM is defined by **agreement across independent
kinds** (the `kind` an arm declares).

- **Phase:** the clock's phase must agree with **two different kinds**, one of which has **≥ 3 independent
  sources**. Three is the falseticker-identification threshold: two detect a disagreement, three resolve it.
- **Frequency:** the TCXO's frequency must agree with **two other independent kinds**.

**What counts as independent:**

| sources | independent? | why |
|---|---|---|
| several constellations on one GNSS receiver | **no** | one antenna, one receiver, one spoofable RF environment |
| GNSS with OSNMA (Galileo navigation-message authentication) | **perhaps** — open | it authenticates the message; it does not prove the signal arrived by the right path (meaconing) |
| several **NTS** servers | **yes** | each is authenticated, so they cannot be spoofed together by a path attacker |
| several plain **NTP** servers | **no** | one on-path attacker can spoof them all at once |
| broadcast SoOP arms (PN511, pilots) | open | independent of *local* GNSS, but their corrections come from other clocks' GNSS (network GNSS) |

## The WARM frequency limit — an example

±500 ppm is the absolute bound and never goes away. Once WARM, the TCXO's frequency is known far better than that, so
a tighter bound applies: a source is rejected if the oscillator frequency it implies differs from the KF's estimate
by more than **max(k × KF frequency sd, floor)**. Proposed: **k = 5, floor = 1 ppm**.

*Example.* After a few hours, NewHat's KF knows the TCXO to a few ppb, so the floor binds and the limit is 1 ppm.

- **A spoofer drags GNSS time by 2 µs per second.** EXTINT then implies the oscillator moved 2 ppm in one
  interval. The 1 ppm limit rejects it at once; the 500 ppm bound would have let it through, and in an hour it
  would have dragged the clock 7.2 ms.
- **A spoofer drags by 0.5 µs/s.** That passes the 1 ppm limit. It is caught instead by the frequency-agreement
  requirement: NTS and the broadcast arms do not move with it.

The floor exists because a real TCXO wanders with temperature, by tenths of a ppm over a day. Without the floor, a
tightly converged KF would reject an honest source during a temperature swing.

## Arm bias re-learning: measured first, decided later

The KF currently re-learns an arm's bias after 10 consecutive refusals that agree (selftest W). That does not move
the clock directly, but a spoofed arm re-learned this way would later steer it in holdover.

**MEASURED from the bbgld journals:** ~30 re-learns per day per host (NewHat 32 / 33 on 10-07 / 10-08; MadHat 32 /
26), i.e. ~10 a day for each PN511 arm. Recent examples re-learn at −94 to −171 µs and at +62 µs.

**Nearly all of these are a model gap, not multipath.** Each arm's bias is modeled as a constant, but each station's
clock runs at −23 to −92 ppb, which is 80–330 µs an hour. Bob wants multipath tracked as paths come and go. So the
order is:
1. Give each arm a station-rate state.
2. Re-measure how often re-learning remains.
3. Then decide whether WARM should hold re-learns for a human.

## Open numbers

| item | current proposal |
|---|---|
| agreement tolerance per kind | (to choose) |
| WARM frequency limit | `k` = 5, floor = 1 ppm |
| OSNMA's status | open |
| SoOP arms' status | open |
| what drops a clock from WARM back to STARTING | only a human, or a restart with no persisted state? |
