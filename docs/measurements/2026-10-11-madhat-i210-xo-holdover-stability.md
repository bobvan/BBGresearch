# MadHat's i210 PHC oscillator in holdover: frequency, drift and ADEV over 8.8 h (2026-10-11)

**Caleb.** *Confidence: measured, against the ZED-X20P's TM2 time (see the last section for what that assumes).*
**Window:** 2026-10-10 16:46:40Z → 2026-10-11 01:35Z (30,960 edges, 787 missing), when bbgld squelched every EXTINT sample
because the X20P's accEst stood at ~1,031 ns (> ACC_MAX_NS 1,000) and MadHat held its last applied frequency
(`2026-10-11-madhat-x20p-tacc-1us-free-run.md`, the lead). bbgld still logged the squelched samples, so
`/var/lib/bbgld/extint-20261010T031626Z.csv` column `phase_ns` is PHC − X20P time, every second, with adj held. ⚠ **MOVED 2026-12-19 (the lead):** `extint-20261010T031626Z.csv` left MadHat's SD card in a disk cleanup and is on gt at `/exp/lead/bbgld-archive/madhat-20261219/extint-20261010T031626Z.csv`, sha256-verified against the host copy before that was removed (`loose.host.sha256` and `archive.log` beside it).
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

**Update (Caleb, 10-11 ~12:50Z): a second hot reset, from the GOOD state, stepped the X20P's edge by +71.3 ns. The bias is set per start.**
Bob approved a second reset to test whether the step belongs to the tAcc-1µs state or to every start.
- **Reset:** 12:15:05Z, hot, controlled.
- **Before:** tAcc 27 ns, NAV-TIMEGPS tAcc 7 ns, NAV-TIMEUTC valid with utcStandard USNO.
- **After:** a 3D fix within 10 s, tAcc 30 ns. The NAV-CLOCK bias re-initialized from −272 µs to +374 µs, which is the receiver clock, not the PPS.
- **bbgld:** restarted 12:15:16Z and LOCKED at 12:15:29Z. Its PI loop pulled in the offset, from +146 ns at the first EXTINT, with applied adj up to ~+70 ppb for ~20 s.

| window | GNSSDO+ − X20P | sd | TDEV(256 s) |
|---|---|---|---|
| 11:15–12:15:00Z (3,280 s) | +36.1 ns | 5.0 ns | 0.60 ns |
| 12:16–12:50Z (1,851 s) | **+107.4 ns**; 5-min blocks 109.7, 106.5, 106.4, 107.7, 107.2, 107.1, 106.9 | 4.9 ns | 0.74 ns |

The step is **+71.3 ns**. In G-sum's convention the series across the two resets is −56.7 → −35.8 → −107.4 ns.
- The receiver was in the good state before and after this reset, so the 03:50Z step was not a property of the tAcc-1µs
  state. **The X20P's PPS bias against the GNSSDO+ is re-drawn at each start**: 21 ns once and 71 ns the next time.
- Nothing the receiver reports flags it. tAcc, NAV-TIMEGPS tAcc (7–10 ns) and accEst (30–32 ns) all read small on both sides.
- *Measured:* the X20P was in **navigation mode** (NAV-PVT fixType 3, hAcc 0.45 m before and 1.26 m after the reset), not in
  fixed-position time mode. NewHat's F9T is the same (fixType 3, hAcc 2.0 m, vAcc 2.8 m, read passively 10-11).
- *Derived:* a 2–3 m position error is only ~10 ns of time, so navigation alone explains the 21 ns step more easily than the
  71 ns one. The test is to repeat the resets in fixed-position mode at UFO1's surveyed position (the X20P is on the UFO1
  splitter, Bob). That follows on this page.
- **Consequence for the gen-1 budget:** one restart of a nav-mode GNSS receiver moved a BBG clock by 3.5 times the 20 ns
  target, invisibly to every self-reported accuracy figure. A clock needs either a receiver configuration that makes the edge
  repeatable, or a second reference (here the GNSSDO+; in the field, the broadcast arms) to see the step.

**Update (Caleb, 10-11 ~16:15Z): fixed-position time mode does NOT remove the per-start step. Two fixed-mode hot resets stepped the edge −33.6 and +74.1 ns.**
At 13:20Z the X20P was put in fixed time mode at UFO1's surveyed ARP (CFG-TMODE MODE=2, ECEF, ACC 10 mm, RAM+BBR; the
coordinates stay out of the repo). Readback matched, and NAV-PVT went to fixType 5 within seconds. Two hot, controlled
resets followed (CFG-RST navBbrMask 0x0000, resetMode 0x01), each with bbgld stopped around it. Same method as above:
`tools/edgediff.py`, PHC cancelled, post windows starting 60 s after the reset.

| event | GNSSDO+ − X20P before | after | step | after: sd / TDEV(256 s) / corr with PHC rate |
|---|---|---|---|---|
| 13:20Z switch nav → fixed (no restart) | +107.0 ns | +110.2 ns | **+3.2 ns** | — |
| 14:20:05Z hot reset #3, fixed | +110.2 ns | **+76.6 ns** (14:21–15:05Z, n 2,218; 5-min blocks 79.2, 76.0, 76.6, 76.4, 75.9, 76.4, 76.8, 76.2) | **−33.6 ns** | 4.6 ns / 0.54 ns / 0.15 |
| 15:20:05Z hot reset #4, fixed | +76.6 ns (14:24–15:20Z, n 2,983) | **+150.7 ns** (15:21–16:10Z, n 2,596; 5-min blocks 149.7–151.3) | **+74.1 ns** | 4.5 ns / 0.31 ns / 0.10 |

- *Measured:* fixType 5 held through both resets (reset #4: fixType 5, tAcc 22 ns 10 s after the reset). bbgld was down
  15:20:05–15:20:16Z for reset #4; reset #3 kept it down until 14:23:13Z because the script's break waited for fixType 3
  (fixed before reset #4).
- *Measured:* the two post-reset offsets are flat from their first 5-min block; corr with the PHC rate ≤ 0.15, so neither is
  a servo pull-in.
- In G-sum's convention the X20P's per-start series is now **−56.7 → −35.8 → −107.4 (−110.2 fixed) → −76.6 → −150.7 ns**:
  five starts, a 115 ns range, steps of 20.9, 71.3, 33.6 and 74.1 ns, and sd ≈ 45 ns over the five values. The position
  solution is not the cause: switching to the surveyed position moved the edge 3.2 ns, and resets with the position held
  moved it as much as resets in navigation mode did.
- Nothing the receiver reports flags it. tAcc read 22 ns on both sides of reset #4, NAV-TIMEGPS tAcc 2 ns before it.
- *Assumed, untested:* the mechanism is inside the receiver's start-up, e.g. how it aligns its timepulse to its clock at
  init. The NAV-CLOCK bias re-initializes at every reset (−294 µs before reset #4), but that is the receiver clock and the PPS
  is corrected for it, so it is a candidate, not an explanation.
- **Consequence:** an X20P (ZED-X20P, firmware as on MadHat 10-11, hot reset) cannot serve as a repeatable absolute reference
  across starts at the 20 ns gen-1 target, in either mode. Every X20P start is a phase event of order ±75 ns for anything
  steered to it, and G-sum must be quoted per start. Whether a timing receiver (the F9T) does the same is the open test.
- The X20P has been left in fixed mode (RAM+BBR; MODE=0 undoes it).

**Update (Caleb, 10-11 ~16:40Z): the F9T reset test cannot be measured at FoB1, so it moves to FoB0.**
Bob approved the same reset test on NewHat's F9T. Before running it I checked what could resolve a 20–70 ns step there, where
there is no GNSSDO+:
- *Measured:* **common-view D** (NewHat − MadHat pn511, step + line fit over ±1 h, 120 s guard), tested against MadHat's four
  known X20P steps. Step uncertainty is ±37 ns on ch19 and ±54–92 ns on ch33, from a per-session residual of 50 ns (ch19) and
  70–120 ns (ch33). It read the known +71.3 ns step at 12:15Z as +5.8 ± 36 ns.
- *Measured:* **XO bridge** (fit the free-running PHC's phase before the gap and predict after it), simulated on this page's
  8.8 h series. The error is 110 ns rms at a 3 s gap, 180 ns at 10 s and 410 ns at 30 s. Reset #4's 29 s bbgld outage drifted
  ~240 ns, consistent with that.
- **Decision (Bob, via the lead):** put an F9T on the UFO1 splitter at FoB0 and measure it edge by edge against the GNSSDO+, like
  the X20P. Bob will connect it. Nothing was done on NewHat.
