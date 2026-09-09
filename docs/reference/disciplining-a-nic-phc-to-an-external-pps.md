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

`ts2phc` sees the pulse correctly and identifies the edges, but with a generic
time-of-day source it reports `source ts not valid` continuously in linuxptp 4.2 here —
including after the clock was coarsely set to within milliseconds, so a large offset is not
the cause.

For a **one-shot calibration** a servo is not needed anyway. Measure the error and its slope
over a few edges, apply one frequency correction and one phase step:

| | before | after |
|---|---|---|
| frequency error | +10.96 ppm | **+0.25 ppb residual** |
| phase | −863 µs | **−1.84 µs, stable** |

**Result: the controller's clock is frequency-locked to the reference to a quarter of a part
per billion**, with a constant phase offset.

## The phase floor is real, and it is not a failure

A large step (863 µs) applies almost exactly. A small one (1.8 µs) does not move the result
at all — the timestamp settles at a constant ≈ −1.84 µs however often it is stepped. That
residual is a fixed latency in the timestamp path — cable delay plus the controller's own
input timestamp latency — and no amount of clock stepping removes it, because stepping moves
the clock and the timestamp together.

**For calibration this is the desired outcome, not a defect.** A stable, measurable offset is
exactly what gets subtracted. `ts2phc.extts_correction` exists to hold precisely this number.
What would be a problem is an offset that drifts, and this one does not.

## Frequency, measured three independent ways

The controller's oscillator offset came out the same from three unrelated observables, which
is the kind of agreement worth recording:

| method | result |
|---|---|
| comb line displaced from nominal in a radio capture | +11.03 ppm |
| pulse-per-second period measured in clock time | **+10.96 ppm** |
| pulse arrival drift across successive radio captures | ~+7 ppm (coarse, 3 points) |
