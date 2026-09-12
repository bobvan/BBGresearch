# Should the PHC be phase-locked to GPS, or only syntonized?

**Decision record, 2026-09-12.** This choice has been made implicitly twice, in opposite
directions — the lab runs one design while the other is the one we proved — and it was never
written down. It needs to be, because it decides where absolute time lives.

## The setup, stated correctly

There is **one** GNSS reference. The M600's 1 PPS goes to the X310's time input *and* to
SDP2 on the i226, where `ts2phc` uses it to discipline the PHC. (Earlier notes in this repo
claimed the PHC ran on an independent M8T. That was wrong; there is no M8T. Anything that
compared "comb versus GPS" was therefore measuring the **PHC's servo**, not two clocks.)

From the PHC, two PEROUTs feed the injector:

| pin | signal | PEROUT mode | behaviour under correction |
|---|---|---|---|
| SDP0 | 1 PPS | **target-time** | follows the PHC's time, **including phase steps** |
| SDP1 | comb | **frequency** | follows the PHC's **frequency only**; ignores phase steps |

## The dichotomy, sharpened

The intuitive framing — "ts2phc keeps PPS on GPS but leaves the comb merely syntonized" — is
not quite the mechanism. Under **frequency-only** steering both outputs integrate the *same*
rate, so their mutual phase offset is rigid in either design. They can only diverge when a
**phase step** is applied, because that is the one correction the two modes treat differently.

So the real choice is not "aligned or not". It is **what the PHC's phase is locked to**:

| | **A — phase-locked (ts2phc today)** | **B — syntonize only, bias PTP** |
|---|---|---|
| PHC phase | driven to GPS phase | free; drifts by the integral of frequency error |
| injected PPS marks | **true GPS seconds** | PHC seconds, offset from GPS by a measured amount |
| comb ↔ PPS | rigid while no step occurs | rigid always, by construction |
| PTP clients | correct with no trick | need `egressLatency`/`ingressLatency` bias, updated as the offset drifts |
| absolute time for a receiver | free | must carry the measured PHC−GPS offset in software |
| robustness | a phase step breaks comb↔PPS alignment | immune: the servo can never step what it does not touch |

Design B is not hypothetical — it is proven here: frequency-only steering held +106.096 µs
against a grandmaster to 361 ns sd, and the interface-bias trick cancelled it to 0.964 ns at
25 σ.

## What the measurements say

- **ts2phc never steps.** 28800 samples over 4 h, every one `s2`. It holds PHC−GPS phase to
  **4.14 ns sd** (min −47, max +53) using frequency alone. So design A is *currently*
  preserving comb↔PPS alignment, and design B's headline advantage is not being exercised.
- **But the steering is loose.** The applied correction swings **52.6 ppb sd** and 320 ppb
  over 4 h, with single steps up to 53 ppb, and the offset autocorrelation at lag 1 is
  **+0.572** — a visibly under-damped loop on stock linuxptp defaults with no servo tuning in
  the config. That wander is what degrades the comb's epoch from **0.8 ns in a 5 ms window to
  9 ns over 1.5 s**.
- **The comb↔PPS offset held** to within our ability to measure it (±250 ns, which is the
  pulse-edge location noise, not movement) over 20 minutes with the comb armed once.

## The point that dissolves most of the argument

**The comb-to-PPS offset is an observable, not an assumption.** Both signals arrive in the
same capture, and every measurement we make already recovers their relationship rather than
trusting it. The pulse only has to land within ±7.8 µs — half the comb's ambiguity — for the
right comb cell to be chosen, and it is inside that by four orders of magnitude.

So a phase step would not corrupt a measurement. It would change an offset we re-measure
anyway. That removes the main stated risk of design A.

## Decision

**Use design A — phase-locked via frequency-only steering — as the default**, because:

1. The injected PPS marks true GPS seconds, so a receiver's absolute time needs no extra
   bookkeeping and no shared state with the injector host.
2. PTP clients are correct without the bias trick, which has its own update-rate limits.
3. Alignment survives, and a step is survivable anyway because the offset is measured.

**Retain design B for the case A cannot cover:** a deployed clock whose GNSS drops out and
recovers, where the servo may want to step by a large amount. There, isolating the injector
from phase corrections is worth the bias machinery — and we have already shown it works.

### Consequences to implement

- **Forbid silent stepping.** Set `step_threshold` explicitly in `ts2phc.conf` so a step
  cannot happen unnoticed, and log it if one does.
- **Tune the servo.** Lag-1 autocorrelation of +0.572 on stock defaults says the loop is
  sluggish for this TCXO. Tightening it attacks the 52.6 ppb wander directly, which is the
  thing limiting the comb's epoch over long spans.
- **Stop re-arming the comb.** Our test scripts call `phcout perout` at every invocation,
  which re-randomises the comb's phase and injected block-to-block level shifts into the
  overnight data. Arm once; never re-arm inside a measurement campaign.
- **Measure in matched short windows.** Independent of the design choice: taking the comb and
  the signal over the same short window makes the servo's wander common-mode, which is worth
  an order of magnitude on its own.
