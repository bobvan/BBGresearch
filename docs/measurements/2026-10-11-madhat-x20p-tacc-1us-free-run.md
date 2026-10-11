# MadHat free-running since 2026-10-10 16:44Z: the ZED-X20P's accuracy estimate jumped to ~1 µs

**2026-10-11 ~02:35Z · the lead · MEASURED · status: OPEN**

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
