# MadHat free-running since 2026-10-10 16:44Z: the ZED-X20P's accuracy estimate jumped to ~1 µs

**2026-10-11 ~02:35Z · the lead · MEASURED · status: ENDED 03:52:57Z by a hot reset (one trial; mechanism open)**

## What happened

- **The jump:** at **16:44:39Z on 10-10** MadHat's ZED-X20P raised its TIM-TM2 `accEst` from ~50 ns to **1,032 ns**.
  It has crept ~1 ns/h since, reaching 1,037 ns at 02:30Z.
- **Every sample has since been squelched.** `tm2servo.tm2_stream` squelches samples above `ACC_MAX_NS` = 1,000 ns
  (a sanity bound). The executive went LOCKED → HOLDOVER at 16:44:39Z and has steered on nothing since. After the
  01:55Z deploy restart it sits in STARTING.
- **The PHC is free-running.** MadHat's PHC read 9.19 ms from the X20P's time at 02:33Z, moving ~240 ns/s.

## What the receiver says (read-only NAV-PVT, 02:33Z, bbgld stopped ~10 s)

`fixType=3`, `gnssFixOK=1`, **28 SV**, hAcc 0.5 m, vAcc 0.7 m, `valid=0xf7`, but **`tAcc=1029 ns`**. RXM-RAWX shows 77
measurements. TIM-TM2 flags are still `0xf5` (UTC, time valid).

So the receiver reports a good position and a microsecond time accuracy at once. The mechanism is unknown.

## Which side drifted

The PHC is the likelier one. NANO1's ε, the dongle's crystal measured **against MadHat's PHC through the comb** and
independent of TM2, moved from ~+530 to ~+200 ppb over 16:36–19:16Z. That is a PHC frequency change of ~300 ppb, the
same order as the drift TM2 implies.

## Consequences

- **SigNetCorr is protected.** bbgnd excludes MadHat as not GNSS-good (heartbeat mode HOLDOVER/STARTING).
- **The data has a use.** MadHat's pn511 rows since 16:44Z are a **free-running** record of MadHat's i210 PHC against
  NewHat. In common view that is the one window where D is a clock rather than two servos (Caleb's point on the
  deviations page).
- **What I did:** nothing to the receiver or the bound overnight. The X20P itself claims 1 µs, and trusting it would
  contradict the source-trust principle. It is Bob's call in the morning.

## Additions the same night

**The X20P's timing is still fine at ns scale (MEASURED, Caleb's check).** bbgld kept logging the squelched TM2
samples. Over 30,960 free-run seconds their second differences have median 0.0 and robust sd **10.4 ns** (101 over
200 ns). The 1 µs `tAcc` therefore looks like a receiver bookkeeping state, not a real timing error.

**MadHat's PHC drifted 267 ns/s against the X20P** over 8.8 h: the i210 XO under a held frequency. That series can be
ADEV'd directly as a free-run record, with NANO1's ε track as a second witness.

**What the free-run invalidates (Survey, Caleb).**
- **Every MadHat ε-scaled quantity**, i.e. station_rate and pilot frequency. The PHC shift moves the comb-derived ε
  by ~240 ppb.
- Cutting at 16:44Z, the FoB0/FoB1 ch24 state agreement rises from 93 % to **99.6 %** (516/518).
- **f_m does NOT change** (Caleb): it is set by the applied adj, so comb structure, masks and epochs stay valid in
  PHC time.

## X20P-independent check, 2026-10-11 ~02:45Z (MEASURED)

`bbgad@extts` now logs every raw EXTTS edge (deploy/2026-10-11b). Its gate is ±20 µs of a whole PHC second, so during
the free-run every GNSSDO+ edge had been counted as a stray and discarded.

**The first logged GNSSDO+ rising edge sits −9,388,841 ns from the PHC second** (PHC 1791686752 TAI). The X20P's TM2
phase extrapolated to the same instant at 290 ns/s is **~9,388,365 ns**. The two GNSS references therefore agree on
MadHat's PHC offset to **~0.5 µs**, including their normal cable/receiver bias, which is not known here.

So the X20P's `tAcc` of ~1 µs is **not** a µs-level timing error, and Caleb's free-run result holds against an
independent reference.

**Edge by edge (Caleb, 033e92d on `papers/calibration-writeup`, `tools/edgediff.py`):** over 02:45–03:49Z, 3,847
paired seconds, GNSSDO+ − X20P = **+56.7 ns, sd 4.2 ns per second, 0 outliers**, flat across the hour. accEst read
1037–1038 throughout. So the receiver that `ACC_MAX_NS` squelched was good to ~4 ns. That is not a case for dropping
the gate. It is a case for cross-checking accEst against a second reference wherever one exists (queued for the
source-trust work, `docs/design/source-trust-and-warm.md`).

## Hot reset, 2026-10-11 03:50Z (MEASURED; Bob approved the reset)

`x20preset.py` (scratchpad, not committed), run once by a systemd timer: stop bbgld, read NAV-PVT, send `UBX-CFG-RST` with navBbrMask
0x0000 (hot start) and resetMode 0x01 (controlled software reset), poll NAV-PVT, restart bbgld.

| time (UTC) | event |
|---|---|
| 03:50:07 | BEFORE: fixType 3, fixOK 1, 24 SV, **tAcc 1030 ns**, hAcc 0.45 m |
| 03:50:08 | CFG-RST sent |
| 03:50:18 | 10 s after: 3D fix, 21 SV, **tAcc still 1010 ns**; bbgld restarted |
| 03:50:57 | TM2 accEst **1012 → 32 ns**; bbgld STARTING → ACQUIRING; PHC offset 10,198,788 ns |
| 03:50:57–03:52:57 | slew at +100 ppm on top of the 28.3 ppm base (applied 128.1 ppm); no step |
| 03:52:57 | LOCKED, 814 ns |
| 03:53–03:59 | phase −22 to +8 ns, accEst 30–31 ns, applied ~28.28 ppm |

The GNSSDO+ EXTTS offset went back to +30 to +33 ns, inside the ±20 µs gate (`observed=1`). The comb was not
re-armed; its epoch moved with the PHC through a frequency-only slew.

**What this does and does not show.** The tAcc state cleared 49 s after a hot reset, not within the first 10 s. That
is one trial, so the reset may have caused the recovery or coincided with it. The trigger at 16:44:39Z is still
unknown. If it recurs, record NAV-PVT and NAV-TIMEGPS/UTC before resetting, so a second trial says more.

**Data consequences.** MadHat data from 10-10 16:44:39Z to 03:52:57Z is free-run, then a 100 ppm slew. During the
slew, ε-scaled quantities and f_m are invalid. Common view resumes from 03:53Z.


**Amended 2026-10-11 ~04:35Z (Caleb, measured):** the GNSSDO+ − X20P bias **stepped 20.9 ns across the reset**: +56.7 ns
before, +35.8 ns after (03:53:30–04:31Z, 2,015 pairs, sd 5.0 ns, TDEV 0.73 ns at 256 s). Since bbgld steers MadHat's PHC
to the X20P, **the reset is a ~21 ns phase event for MadHat against GPS**. Segment any MadHat series at 03:52:57Z; do not
splice across it. The cause is open: either the tAcc state carried the 21 ns, or the bias changes at every receiver
start. Caleb's record is on `papers/calibration-writeup` (8682607, 3002e25).

**Second hot reset, 2026-10-11 12:15:05Z (Caleb, MEASURED; 2a5f663 on `papers/calibration-writeup`).** This one was from
the GOOD state (tAcc 27 ns) to the good state, and bbgld re-locked without a slew. GNSSDO+ − X20P went from **+36.1 ns**
(11:15–12:15Z, sd 5.0 ns) to **+107.4 ns** (12:16–12:50Z, sd 4.9 ns): a **+71.3 ns step**.
- So the X20P's PPS bias is a **per-start quantity**: −56.7 → −35.8 → −107.4 ns in G-sum convention over two starts.
- It is not a property of the tAcc-1µs state.
- The receiver's own outputs do not show it. Only the independent GNSSDO+ did.
- Segment MadHat series at 12:15:05Z as well; the level step is ~71 ns.

**Fixed-position time mode does NOT remove the per-start step (Caleb, MEASURED 2026-10-11).**
- At 13:20Z the X20P was put in fixed mode at UFO1's surveyed position. The coordinates are not recorded here.
- The nav → fixed switch itself moved GNSSDO+ − X20P by only +3.2 ns (+107.0 → +110.2 ns).
- A hot reset IN fixed mode at 14:20:06Z then stepped it by **−33.6 ns**: +110.2 ns (13:21–14:20Z, sd 4.6) →
  +76.6 ns (14:23–15:04Z, sd 4.6). Correlation with the PHC rate is 0.15, so this is not the bbgld re-lock.
- **Series so far (GNSSDO+ − X20P):** +56.7 → +35.8 → +107.4 → +110.2 → +76.6 ns.
- **Steps:** −20.9 (nav reset), +71.3 (nav reset), +3.2 (mode switch), −33.6 (fixed reset).
- So the per-start bias does not come from the navigation solution; it is in the receiver's timing output.
- That reset also kept bbgld down 14:20:05–14:23:13Z: the reset script waited for fixType 3, and fixed mode reports 5.
  Segment MadHat at 14:20:05Z for a ~−34 ns level step.

**Fourth hot reset, in fixed mode, 2026-10-11 15:20:05Z (Caleb, MEASURED; 6526c5c on `papers/calibration-writeup`).**
- GNSSDO+ − X20P went from **+76.6 ns** (14:24–15:20Z, n 2983) to **+150.7 ns** (15:21–16:10Z, n 2596, sd 4.5 ns,
  TDEV(256 s) 0.31 ns): a **+74.1 ns step**, flat from the first 5-min block (blocks 149.7–151.3 ns).
- Correlation with the PHC rate is 0.10, so again this is not the bbgld re-lock.
- fixType 5 held through the reset (tAcc 22 ns 10 s after it). The X20P stays in fixed time mode (RAM+BBR).
- With the fixType-5 break, bbgld was down only 15:20:05–15:20:16Z and was LOCKED again at 15:20:29Z (deploy 11e).
- **Series (GNSSDO+ − X20P), five starts:** +56.7 → +35.8 → +107.4 (+110.2 after the switch to fixed) → +76.6 →
  +150.7 ns. Range 115 ns, sd ≈ 45 ns over the five starts.
- **Steps:** −20.9 (nav reset), +71.3 (nav reset), +3.2 (mode switch), −33.6 (fixed reset), +74.1 (fixed reset).
- Both fixed-mode resets stepped by tens of ns while the mode switch itself moved 3 ns, so fixed-position mode does
  not cure the per-start bias. No more X20P resets are planned.
- Segment MadHat series at 15:20:05Z for a ~+74 ns level step.
