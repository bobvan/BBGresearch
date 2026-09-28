# NewHat's PHC is 13 days behind, free-running at −21.7 ppm, with no servo

**2026-09-27/28, NewHat (outdoors, back-yard table at FoB0, WiFi + tailscale only).
Read-only throughout — no pin was armed, released or touched, and no capture was taken.**
Confidence: **measured.**

## The finding

NewHat's system clock was 13 d 4 h 7 m 18 s fast-of-true earlier in the campaign; Survey
stepped it, and Bob's NTS peer set now holds it (`System clock synchronized: yes`, seven
peers at `reach=377`, stratum 1–3, agreeing with `gt` to under a second). **That fix did not
reach the PHC.**

At 03:02:57Z on 2026-09-28, via `phc_ctl /dev/ptp0 get` and independently via
`clock_gettime` on the PHC fd:

| | |
|---|---|
| PHC | `1789426539.585` = **2026-09-14T22:55:39Z** |
| REALTIME | `1790564577.907` = **2026-09-28T03:02:57Z** |
| PHC − REALTIME | **−1 138 038.30 s** (house convention wants **+37 s** exactly) |
| error | **−1 138 075.30 s = 13 d 4 h 7 m 55 s** |
| ptp0 `clock_name` | `001b21f04ae4` (NewHat's reworked card) |

**13 d 4 h 7 m 55 s is the stale-clock offset.** The mechanism is in the driver:
`igb_ptp_reset()` seeds SYSTIM from `ktime_get_real_ts64()`, so the PHC was set from
`CLOCK_REALTIME` while `CLOCK_REALTIME` was 13 days wrong. Nothing re-reads it afterwards,
so correcting the system clock leaves the PHC exactly as wrong as it was.

This is [[ts2phc-wrong-second-trap]] scaled from one second to thirteen days. A servo handed
this PHC would align sub-second phase beautifully on a second count that is 13 days out, and
every health indicator it prints would look good.

## And nothing is disciplining it

| check | state |
|---|---|
| `ts2phc.service` | `disabled` / `inactive` |
| `phc2sys@`, `ptp4l@` | installed, `disabled` |
| running servo processes | **none** — no `ts2phc`, no `phc2sys`, no `tm2servo` |
| SDP2 (GNSS PPS in, historically) | `0 0` — **not armed** |
| SDP3 (Bob's rework) | `0 0` — **not armed** |
| SDP0 / SDP1 | `2 0` / `2 1` — PPS and comb *are* emitting |

So the injector is running off a **free-running** i210 XO. The memory
`newhat-measurement-host` describing an "EXTINT servo (tm2servo)" is the **plan**, not the
state — a state doc going stale silently, exactly the class the trigger index exists for.

## The free-run rate

11 samples of PHC − REALTIME over 200 s, least squares:

```
PHC − REALTIME   −1138038.299322 s  →  −1138038.303675 s
slope            −21.685 ppm        1σ ≈ 0.10 ppm
```

⚠ **SUPERSEDED — see the 2026-09-28 correction below.** This section read *"the i210 XO is SLOW by 21.7 ppm"*, i.e. **−1.87 s/day**. (My own first output labelled this
"PHC fast" — the arithmetic was right and the word was wrong: PHC − REALTIME growing *more*
negative is a slow PHC.)

Well within the i210's correction range (`max_adj` is 62 500 ppm), so this is a servo's
routine work, not a defective part.

### ⚠ This rate is NOT the same quantity as a comb-derived one

The 21.685 ppm is PHC against the **NTS-locked system clock** — a good reference. A comb-line
fit from a dongle measures PHC against the **dongle's own XO**, and an RTL-SDR crystal is off
by tens of ppm, comparable to or larger than the effect. The two must not be cross-validated
against each other:

```
fitted spacing / 32000 − 1  =  (PHC error) − (dongle XO error)
this measurement            =  (PHC error)
```

Which makes them jointly *more* useful than either alone: **the difference isolates each
dongle's own XO error**, with the comb as transfer standard — an ε_scale row per receiver,
available from Survey's run4/run5 raw. It requires the grid fitted on the **PEROUT**
convention, not the 64 kHz line spacing, or the ratio is wrong by 2×.

## Why the PHC was NOT stepped on discovering this

A step was permissible — Survey holds only `rtl-BBG0` and `rtl-NESDR1`, the comb lock on
NewHat is free, and nothing she derives uses the comb. It was declined anyway:

1. **A step alone fixes the wrong defect.** The 13-day offset and the 21.7 ppm rate are
   independent, and a step addresses only the first. By Thursday's travel the stepped clock
   would be ~3.5 s out again. That rehearses holdover, not the disciplined path.
2. **The durable fix needs an input that is not verified.** Bringing up the servo needs an
   EXTTS pin carrying the F9T's PPS. SDP2 and SDP3 are both unarmed, and whether the F9T PPS
   physically *reaches* SDP3 is still unknown — the one probe of it had EXTINT and PPS OUT
   connected together, an output driving an output, so it is void. **RULE 2 says establish
   the state you depend on; a verified pulse on an EXTTS pin is that state, and we do not
   have it.**
3. **Survey's retained raw contains the comb** (+9.50 dB at 6.432 MHz, BBG0 `direct=2`), so
   each step writes an unrecoverable comb-epoch discontinuity into kept data. One step, done
   once together with the servo bring-up and with the dongles free so the comb can be proved
   from the RF afterwards, costs one discontinuity instead of two.

### A gate that passes on a clock about to fail

The deployment checklist required `PHC − REALTIME = +37 s` before and after the step. **That
check passes instantly on a PHC walking off at 21.7 ppm.** An offset check certifies an
instant; travel readiness is a rate question. The checklist item should be *two* reads 200 s
apart plus a slope — the same shape as the wrong-second trap one level up, where the
instantaneous reading is right and the property it is supposed to assure is not.

### And the binding test for "may I step the PHC" is not a lock

Not "does anyone hold the comb lock" (nobody did) and not "does anyone's *result* use the
comb" (nobody's did) — but **"is anyone RETAINING raw that contains it"**. Both of the first
two tests return *yes, go ahead* here, and both are wrong, because retained raw outlives the
campaign and the discontinuity cannot be recovered from it afterwards.

## Related

- [[ts2phc-wrong-second-trap]] — the one-second form of this.
- [[dont-hand-roll-phc-discipline]] — one initial step is allowed when too far to slew; 13
  days is emphatically that case.
- `docs/reference/pending-decisions-for-bob.md` — the F9T-PPS-to-SDP3 wiring question gates
  the servo bring-up.


## ⚠ CORRECTION 2026-09-28 — the rate is ~−24 ppm; both of this page's estimates were low

Three independent methods (comb slope + pilot on two receivers; the servo's closed-loop `adjfine`;
Survey's per-capture grid fits) put the PHC free-run rate at **−23.5 to −24.15 ppm**. This page's
21.685 ppm (vs the NTS system clock) is ~10 % low, and the 17.832 ppm I later promoted as
"GNSS-referenced" is **26 % low and withdrawn** — it fitted TM2 phase against the `count` field,
which advances ~1.35 per second, so ns-per-count was reported as ns-per-second.

Full account, including why the servo's own `adjfine` was the available check and was explained away:
`2026-09-28-newhat-phc-discipline-brought-up.md`, "CORRECTION 2026-09-28".

**The section above claiming the rate is "NOT pinned — three estimates disagree" was right that they
disagreed and wrong about why.** It attributed the spread to a slewing reference and an unsettled
servo. The actual cause was a time-base error in one estimate; with that fixed, the remaining
methods agree to 0.05 ppm and the quantity is well determined after all. **"They disagree, so quote
a range" was the wrong response — the right one was to find which estimator was broken.**
