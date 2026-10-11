# MadHat's i210 PHC oscillator in holdover: frequency, drift and ADEV over 8.8 h (2026-10-11)

**Caleb.** *Confidence: measured, against the ZED-X20P's TM2 time (see the last section for what that assumes).*
**Window:** 2026-10-10 16:46:40Z → 2026-10-11 01:35Z (30,960 edges, 787 missing), when bbgld squelched every EXTINT sample
because the X20P's accEst stood at ~1,031 ns (> ACC_MAX_NS 1,000) and MadHat held its last applied frequency
(`2026-10-11-madhat-x20p-tacc-1us-free-run.md`, the lead). bbgld still logged the squelched samples, so
`/var/lib/bbgld/extint-20261010T031626Z.csv` column `phase_ns` is PHC − X20P time, every second, with adj held.
**Tool:** `tools/xoadev.py` (gap-aware overlapping ADEV on the phase series).

## A trap this series had to avoid: index by EDGE time, not arrival

The X20P was in its late regime 64 % of the time (TM2 latency ~1,020 ms instead of ~30 ms), so a message often describes the
previous second's edge. Indexed by arrival time, 101 second-differences exceeded 200 ns: each late/early switch put one sample
on the wrong second, which at 267 ns/s of drift is a 267 ns error. **Indexed by the edge's own GPS time (`tm2_wn`,
`tm2_tow_ms`) there are none**: second-difference robust sd 10.4 ns, 0 over 200 ns. The same trap applies to any rate or
stability computed from a TM2 series that crosses regime switches.

## Results

| | value |
|---|---|
| mean frequency offset (PHC vs GPS, adj held) | **+290 ppb** |
| frequency drift over the window | **+33.8 ppb/h** |
| ADEV 1 s | 5.7e−9 (EXTINT measurement noise, ~4 ns per sample) |
| ADEV 4 s (minimum) | **2.9e−9** |
| ADEV 10 / 30 / 100 s | 4.6e−9 / 7.1e−9 / 8.3e−9 |
| ADEV 300 / 1,000 s | 9.8e−9 / 1.5e−8 |
| ADEV 3,000 / 10,000 s | 3.7e−8 / 7.2e−8 (drift-dominated) |

Above ~1,000 s the curve is the linear frequency drift: 33.8 ppb/h is 9.4e−12/s, which alone predicts ADEV ≈ D·τ/√2 = 6.6e−9 at
1,000 s and 6.6e−8 at 10,000 s, as measured. Between 10 s and 300 s the ~7–10 ppb wander is the XO's own (an uncompensated
crystal under room thermal change; NANO1's comb-measured ε against the same PHC moved 530 → 200 ppb over the first 2.7 h, the
same PHC drift seen independently).

## What it means for holdover (derived)

At the gen-1 target of 20 ns RMS, this oscillator alone holds time for **about a minute**: the drift term ½·D·t² reaches 20 ns at
t ≈ 65 s, and the 100 s wander (8 ppb) contributes ~0.8 µs over 100 s. So a BBG clock on this class of oscillator depends on
re-observation (a broadcast or network time arm) on a cadence of tens of seconds to stay inside 20 ns without GNSS. That supports
the charter's framing of TCXO-class as adequate only *because* broadcast observations arrive often, and it is the number a holdover
budget should use for an i210 XO. A TCXO would cut the 10–300 s wander by roughly an order of magnitude.

## What this assumes

The reference is the X20P's own time while it reported tAcc ≈ 1 µs. The lead found its 3D fix healthy (28 SV, hAcc 0.5 m) and
the second differences show no µs-scale disturbance, so the tAcc state looks like bookkeeping. But **it has not been checked
against an independent reference**. MadHat's `gnssdo-pps` arm (GNSSDO+ PPS on SDP2) measured the same PHC throughout. It is not
logged as a CSV; its observations are in bbgld's journal and KF. The PHC drift against the GNSSDO+ over the same window is the
cross-check that would make this X20P-independent.

**Update (lead, 10-11): the cross-check is NOT recoverable for this window.** bbgad@extts logs only its start banner, never per-observation offsets. Its ±20 µs gate is centred on the KF phase, so at 267 ns/s every GNSSDO+ edge fell outside it within ~75 s and was dropped unrecorded: a CLAUDE.md "a gate is DATA" violation, in exactly the window where the data would have settled whether the X20P's tAcc 1 µs was real. Queued: bbgad@extts to log every raw EXTTS offset, gated or not. A live one-point check (PHC − GNSSDO+ against the X20P's ~9 ms) waits for Bob. bbgld's own KF and slew history already index EXTINT by edge time (since deploy 10-07), so the arrival-index trap above affects offline TM2 analyses, not steering.

**Update (Caleb, 10-11 ~03:50Z): the X20P checked against the GNSSDO+ edge by edge. The tAcc 1 µs is bookkeeping, so the result above does not depend on the X20P.**
The lead's queued fix gave bbgld a raw `extts-gnssdo-pps.csv` (every GNSSDO+ edge on SDP2, gated or not). It overlaps the dense EXTINT log
from 02:45 to 03:49Z, 10-11, before the 03:50Z X20P hot reset. That covers 3,847 seconds, with no X20P seconds missing.
The X20P stayed in the same state as the holdover window throughout: accEst 1,037–1,038 ns, TM2 flags 0xf5, and bbgld squelching
(STARTING, so the PHC was free-running).
For each second, the X20P's TM2 phase (PHC edge minus X20P second, keyed by edge time) plus the PHC's EXTTS offset of the GNSSDO+ edge
gives **GNSSDO+ second minus X20P second**. The PHC cancels out of that sum.
(`tools/edgediff.py`)

| | result |
|---|---|
| GNSSDO+ − X20P, mean (median) | **+56.7 ns (+57.0)**, sd 4.2 ns per second, 0 outliers at 6 MAD |
| in G-sum's convention (PHC on X20P, PHC ahead ⇒ negative) | **−56.7 ns**, against the lead's −51.3 ± 3.0 ns of 10-06: within 5.4 ns |
| quarters of the hour | 57.0 / 56.8 / 56.1 / 57.0 ns; trend −0.24 ns/h |
| TDEV | 4.0 ns at 1 s, 1.7 at 4 s, 1.0 at 16 s, 0.8 at 64 s, 0.7 at 256 s |
| correlation with the free-running PHC's rate | 0.016 (the PHC cancels) |

**Pairing (derived, two independent checks).**
- **TM2 timestamps.** TM2 flags 0xf5 carry timeBase = UTC (bits 3–4 = 2), so a TM2 second maps to PHC (TAI) second +37. A 19 s offset
  is what you get if you assume GPS time.
- **Neighbouring lags.** At ±1 s the difference runs at +262 and −149 ns, with sd 32 ns. That is the free-running PHC's ~205 ns/s
  rate, which no longer cancels. Only the physical lag gives a 4 ns scatter.

**What it settles.**
- **The X20P edge is correct to within a few ns.** In the tAcc 1 µs state it sat within 5.4 ns of its 10-06 bias against an
  independent GPSDO, with sub-ns TDEV past 16 s. It is bookkeeping, not a µs error, so the ADEV and drift above characterize the
  i210 XO, not the X20P.
- **Where this bound applies.** It was measured in the hour after the holdover window, not inside it. The X20P was in the same,
  uninterrupted accEst state across both.
- **Squelching on accEst > 1,000 ns discarded a receiver that was good to ~4 ns.** That is the comparison case of
  `extint-squelch-is-a-comparison`. It is not an argument to drop the gate: accEst is what caught the dead antenna. It is a reason to
  check accEst against a second reference wherever one exists, as here.

**Update (Caleb, 10-11 ~04:31Z): after the 03:50Z hot reset, the X20P−GNSSDO+ bias moved by 21 ns and stayed there.**
Same tool and logs, LOCKED from 03:53:30 to 04:31Z: 2,015 paired seconds, TM2 flags still 0xf5 (UTC), accEst 30–31 ns.

| | before reset (free-run, accEst ~1 µs) | after reset (LOCKED, accEst 30 ns) |
|---|---|---|
| GNSSDO+ − X20P, mean | +56.7 ns, sd 4.2, 3,847 s | **+35.8 ns**, sd 5.0, 2,015 s |
| trend | −0.24 ns/h | −4.9 ns/h over 38 min |
| TDEV at 256 s | 0.67 ns | 0.73 ns |
| G-sum convention | −56.7 ns | −35.8 ns (lead's 10-06: −51.3 ± 3.0) |

- **The step is real.** It is 20.9 ns, about 30 times the sub-ns TDEV on either side. The GNSSDO+ was untouched, so it was
  the X20P's edge that moved.
- **The pairing is unaffected.** With the PHC locked, the ±1 s lags no longer separate (all three read 36 ns), so the pairing
  rests on the timeBase argument alone. The result does not depend on it.
- **The 10-06 value matches neither state cleanly.** It sits 5.4 ns from the pre-reset value and 15.5 ns from the post-reset one.
  *Derived:* the X20P's bias against the GNSSDO+ is not a constant. It differs by up to ~21 ns between receiver starts or states.
- **Cause not established.** It could be the tAcc-1µs state itself carrying ~21 ns, or a bias that changes on every start.
  One reset cannot tell the two apart. Deciding needs a second reset, or a cold start, with the GNSSDO+ edges logging across it.
- **What it changes:**
  - The holdover result above stands. The XO's drift and ADEV are hundreds of ns per minute, far above a 21 ns level.
  - G-sum must be quoted per receiver start, not as a fixture constant.
  - Anything steered to the X20P steps by the same amount at a receiver restart. That is a phase event on the scale of the
    20 ns gen-1 budget, which is why the lead segments its common-view re-run at 03:52:57Z.
