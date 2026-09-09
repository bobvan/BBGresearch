# Disciplining a network-controller PHC to an external pulse-per-second

Notes from doing this on an Intel i226 with the stock in-tree driver, where several of the
obvious routes fail quietly.

## The driver cannot select an edge

The external-timestamp request has flags for rising, falling or both. On this controller
with the stock driver:

| flags | modern ioctl (`REQUEST2`) | legacy ioctl (`REQUEST`) |
|---|---|---|
| enable only | `EINVAL` | accepted |
| enable + rising | **`EOPNOTSUPP`** | accepted |
| enable + falling | **`EOPNOTSUPP`** | accepted |
| **enable + both** | **accepted** | accepted |
| enable + rising + strict | `EOPNOTSUPP` | accepted |

**The hardware timestamps both edges and the driver will not filter.** The modern ioctl says
so honestly. **The legacy ioctl accepts single-edge flags and then ignores them**, which is
the more dangerous outcome: the caller believes it asked for rising edges and silently
receives both.

So every request must ask for *both* edges and separate them afterwards. Here the reference
pulse is 200 ms wide, so events arrive in pairs 200 ms apart and the rising edge is the one
near the whole second.

`ts2phc` already handles this — `ts2phc.extts_polarity both` together with
`ts2phc.pulsewidth` exists precisely for controllers that cannot select an edge.

## Two utilities that fail silently on negative arguments

`phc_ctl` parses a leading minus as an option. `phc_ctl <dev> adj -0.05` and
`phc_ctl <dev> freq -10963` both print the usage text and **exit without adjusting
anything** — and if the output is piped through `tail -1`, even the usage text is invisible.
Either advance by the positive complement, or call `clock_adjtime` directly.

## Check the path before concluding a tool is absent

`ts2phc` lives in `/usr/sbin`, which is not on the path for a non-login shell. A bare
`command -v ts2phc` therefore reports nothing on a system where linuxptp is fully installed.
Confirm with `dpkg -L` before writing a replacement.

## What actually worked

`ts2phc` is the right tool and it does work here. Two things had to be fixed first, and
neither was obvious from the symptom.

**The tool looked absent when it was not.** `ts2phc` lives in `/usr/sbin`, off the path for
a non-login shell, so `command -v ts2phc` finds nothing on a host where linuxptp is fully
installed. Confirm with `dpkg -L` before concluding anything.

**`source ts not valid` was a leap-second problem, and it said so.** The generic
pulse-source's `getppstime()` reads the kernel's TAI offset via `adjtimex`; if that is zero
it falls back to a leap-second table, and on failure returns −1, which surfaces as
"source ts not valid". On this host the kernel TAI offset is **0** — nothing had set it,
which is normally the time daemon's job — so it fell back to linuxptp's *built-in* table,
which has expired. Adding one line fixes it:

```
leapfile /usr/share/zoneinfo/leap-seconds.list
```

**The diagnostic was in the output from the first attempt.** Every event logged
`UTC time is past leap second table expiry date`, which is the error naming its own cause.
It was filtered out as boilerplate for several rounds of debugging. *Read the warnings you
are about to suppress.*

With that, ts2phc locks immediately: servo state `s2`, offset within **±17 ns**, frequency
converging to **+11090 ppb**.

**The underlying kernel TAI offset of 0 is the real defect**; the leapfile is a workaround
resting on a table that expires. Setting the kernel offset properly is the time daemon's
responsibility and belongs in that configuration, not in the ts2phc config.

## RETRACTED: the residual phase offset was not path latency

An earlier version of this note reported a stable **−1.84 µs** residual as "fixed latency in
the timestamp path — cable delay plus the controller's input timestamp latency". **That was
wrong.** It was an artefact of hand-rolled clock stepping, and the sign should have given it
away: a physical latency produces a *positive* offset, and stepping the clock should still
move the measured error. Ours was negative and would not move.

Measuring `clock_adjtime(ADJ_SETOFFSET)` against step size on this controller shows why:

| requested | observed | applied |
|---|---|---|
| 100 ns | **−1724 ns** | **−1724%** |
| 1 µs | **−862 ns** | **−86%** |
| 10 µs | +8158 ns | 82% |
| 100 µs | +98183 ns | 98% |
| 1 ms | +998176 ns | 99.8% |
| 10 ms | +9998203 ns | 100% |

**Small steps come back sign-inverted.** Large ones apply correctly. Any servo built on this
primitive would chase its own tail near lock, which is precisely where it matters.

**The lesson is not about this controller.** Stepping and slewing a hardware clock correctly
is a solved problem that took real effort to get right elsewhere in this fleet, and it should
not be re-solved here. Use `ts2phc` for pulse-to-clock, `phc2sys` for clock-to-system, and
the time daemon for coarse time. Bespoke code is fine for *observing* a clock — reading
timestamp events, driving periodic outputs for a test — and not for *disciplining* one.

## Frequency, measured three independent ways

The controller's oscillator offset came out the same from three unrelated observables, which
is the kind of agreement worth recording:

| method | result |
|---|---|
| comb line displaced from nominal in a radio capture | +11.03 ppm |
| pulse-per-second period measured in clock time | **+10.96 ppm** |
| pulse arrival drift across successive radio captures | ~+7 ppm (coarse, 3 points) |
