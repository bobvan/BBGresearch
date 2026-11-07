# FoB0 bench test: EXTINT margin, and the fix to take to FoB1

*Caleb, 2026-11-06, at Bob's request. A plan, not a result. Marks: [M] measured, [DS] datasheet, [D] derived, [A] assumed.*

## Why

NewHat's EXTINT works only while the PHC is ≥ ~10 ms late (the lead, 11-06). The EVK-F9T's TIM-TM2 reports the LAST rising
edge of each second, and its own TP1 pulse reaches EXTINT 10 ms after the GNSS second. So whenever our SDP0 edge is earlier
than TP1's, TP1 masks it.

Pulling TP1 alone has already failed, twice: once in RAM on 10-21, and once at the EVK header on visit 1 (10-24). Both times
TM2 stopped entirely (`fob1-visit-plan-2026-10.md`, visit-1 table, row 4). The leading explanation is that our edge is BELOW
the F9T's threshold, and that TP1's coupling in the twisted harness is what has been carrying it over.

The numbers behind that:
- The ZED-F9T needs EXTINT HIGH ≥ 0.8 × VCC = **2.64 V** at VCC = 3.3 V [DS].
- The i210 guarantees SDP HIGH ≥ VCC3P3 − 0.2 V at −100 µA, but only **≥ 2.4 V at −6 to −8 mA** [DS, 333016 rev 3.7,
  Table 11-4].
- **Bob's DMM on NewHat's SDP0 (header pin 2), 2026-09-26: 0 to 2.1 V** while it drove its ~50 Ω combiner load [M]
  (`2026-09-26-newhat-sdp-header-reads-zero-in-both-directions.md`). That is 0.54 V under the threshold.
- At FoB1, SDP0 still drives EXTINT **in parallel** with the unpadded, DC-coupled L-leg combiner
  (`fob1-rf-chain-configuration.md`).

**The candidate fix** is the one FoB0's interim injector already uses on MadHat (`fob0-interim-injector-build.md`): a
**4.7 nF C0G in series** on the PPS tap, with no DC path anywhere on the PPS output. That removes the ~33 mA static load, so
SDP0's HIGH should return to near its light-load value. MadHat's EXTINT has run cleanly on that topology for weeks. But its
receiver is an X20P, not an F9T, so it doesn't prove the F9T case.

**This test decides what Bob takes to FoB1:** TP1 unplugged plus the 4.7 nF in the combiner branch, or that plus a buffer.

## What is needed

| item | where | note |
|---|---|---|
| DMM with min/max hold | Bob's | a 1 Hz 50 % square holds each level for 500 ms, so min/max reads HIGH and LOW directly |
| oscilloscope | FoB0 (named in the interim-injector page) | edges, and TP1 crosstalk on the EXTINT line |
| DDS generator (JDS8060) | FoB0 | the EXTINT source for the threshold sweep. Its HIGH level is set by amplitude and offset; verify every level with the DMM at the EVK pin, not from the dial |
| **an EVK-F9T** | ⚠ **the only one at FoB0 is in PePPAR's rig** (timelab `gear.md`) | borrowing it stops that rig. **Bob's call**, coordinated with the PePPAR agent. The FoB1 unit can't be tested here |
| a host reading TIM-TM2 from the EVK over USB | any | `tm2` count per second is the observable |
| a ~20 cm wire pair twisted like FoB1's harness | — | to reproduce the TP1 coupling (pins 7 and 8) |

## Steps

**1. The level the fixed topology delivers (MadHat, read-only, ~10 min).**
- DMM min/max, and the scope, on MadHat's SDP0 at the EXTINT end of its node. That's the 47 Ω source resistor and the C_PPS
  tee, i.e. the fix as built.
- Record HIGH, LOW, the rise time, and MadHat's mode (LOCKED).
- A DMM's 10 MΩ input doesn't load the node, so MadHat's EXTINT is unaffected. Do not add any load here: it would perturb
  MadHat's own EXTINT.
- **Prediction [D]:** HIGH ≈ 3.0–3.2 V (light load), against NewHat's 2.1 V.
- ⚠ It's one card. The i210's VOH spread between parts is unmeasured, so the step-4 margin carries that spread as an
  assumption [A].

**2. The F9T's real threshold (EVK-F9T, ~30 min).**
- Read the EVK's module VCC at its header with the DMM, so 0.8 × VCC is the actual number, not the nominal 2.64.
- DDS → EVK pin 7 (EXTINT): 1 Hz, 50 % duty, LOW 0 V. Step HIGH **down** from 3.3 V to 1.8 V in 0.1 V steps, 60 s per
  step, verifying each step with DMM min/max at pin 7. Count TM2 messages per step.
- Then step back **up**, for hysteresis.
- **V_th** = the lowest HIGH at which TM2 arrives on ≥ 59 of 60 seconds.
- With **TP1 disabled** (CFG-TP-TP1_ENA = 0 in RAM) and no wire on pin 8.

**3. TP1's coupling (same setup, ~20 min).**
- Re-enable TP1, run the twisted pair from pins 7/8 as at FoB1, and repeat the step-2 sweep.
- The scope on pin 7 shows the coupled spike at TP1's edges: its height, and where it falls against our edge.
- **What this tests:** if V_th with the harness is clearly lower than without, the "TP1 was carrying our edge over" reading
  is MEASURED, not inferred.
- It also shows TP1's own +10 ms edge appearing in TM2, the masking mechanism, directly.

**4. The fix, soaked (~1 h).**
- DDS HIGH set to **step 1's measured level**, the fixed topology's real output. TP1 disabled and its wire removed.
- **Pass:** TM2 on ≥ 99.9 % of seconds over 1 h. That's rev A's H-PPS-13 criterion.
- **Then the margin run, 10 min:** HIGH at (step-1 level − 0.3 V). Rev A asks for ≥ 0.8·VCC + 0.3 V (H-PPS-14), so passing
  here shows the margin, not just survival.

## Decision

| result | take to FoB1 |
|---|---|
| step 1 ≥ V_th + 0.3 V, and step 4 passes | **TP1 unplugged at EVK pin 8 + a 4.7 nF C0G in series in SDP0's L-combiner branch.** At FoB1, re-prove the watermark PPS from the RF, since the 4.7 nF turns it into ~edge spikes (RULE 1), and check TM2 continuity for an hour on site |
| step 1 < V_th + 0.3 V | the 4.7 nF isn't enough on its own. Add a **buffer** for EXTINT (a 74LVC1G17-class Schmitt, from the F9T's own 3.3 V rail; rev A's H-PPS-6). Build and soak it at FoB0 first, as in step 4 |
| step 3 shows no coupling effect | TP1 wasn't carrying our edge. The visit-1 TM2 stop is unexplained, so don't pull TP1 at FoB1 until it is |

## What this does not test

- The FoB1 EVK itself, and its harness as built.
- The i210 VOH spread between parts (step 1 is one card).
- Temperature: FoB1's EVK is outdoors-adjacent. The ~80 s delay before TM2 stopped on visit 1 is still unexplained, and
  thermal drift of a marginal level is one candidate. A FoB1 soak after the fix covers it in place.

Results go on a measurement page with every level as read through the DMM, the generator settings, the EVK's VCC, and which
EVK was used.
