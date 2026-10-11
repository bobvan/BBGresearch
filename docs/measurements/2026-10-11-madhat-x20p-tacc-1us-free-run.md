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
