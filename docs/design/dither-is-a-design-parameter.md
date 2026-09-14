# The quantization floor is a loop property, not a topology property

*2026-09-14. Written while the bench is down for rewiring, which is the right time for it. The
overnight work found an un-averageable ~3 ns floor and attributed it to a **coherent quantizer**:
`ts2phc` disciplines the PHC from the very PPS it is timestamping, so the arrival is held at a
near-fixed sub-tick position, nothing walks the grid, and the quantization becomes a standing
bias instead of noise. The natural next thought is that field BBG escapes this because the PHC
becomes its own GPSDO against an independent TCXO. **It does not escape automatically, and the
reason matters more than the conclusion.***

## Why "independent oscillators" is not the mechanism

The field loop is not open. Our own servo drives the PHC's pulse so that it lands at a target
time *as measured by the GNSS module*. **A closed loop that succeeds is precisely a loop that
drives the arrival to a fixed position against its own quantizer** — that is what "locked"
means. Independence of the two oscillators does not survive the loop that couples them.

So the quantity that decides dither is not topology. It is:

> **Does the residual wander at the quantizer exceed one tick?**

- **Residual ≫ tick** → the arrival sweeps the grid, successive errors decorrelate, the
  quantization is noise, and it averages as 1/√N.
- **Residual ≪ tick** → the arrival sits in one bin, the error is the *same* error every time,
  and it is a standing bias up to ±½ tick that no averaging removes.

That is exactly what the bench shows: `ts2phc` holds offset to ~3 ns sd against an 8 ns tick —
comfortably sub-tick — and the measured TDEV is **flat** where white PM would fall as τ^−½.

**A tighter loop makes this worse, not better.** That is the counter-intuitive part and the
reason it belongs in the design rather than the lab notes: the usual instinct on seeing a floor
is to tighten the servo, and here tightening drives the residual further below the tick and
locks the bias in harder.

## What this means for the field design

**The good news is that it is ours to fix, and cheaply.** On the bench the servo is stock
`linuxptp` and we cannot inject dither without patching it. In the field **the servo is our own
code**, so deliberately dithering the sampled phase — jittering the target by a tick or two, or
randomising the sampling instant — is a few lines rather than an architecture change.

So the surviving form of "priority 7" is neither loop-bandwidth tuning nor hoping topology
provides dither. It is: **treat dither as a designed input to the loop, and size it against the
quantizer.**

## The number that decides it, and we do not have it

| quantity | bench | field |
|---|---|---|
| quantizer | i226 EXTTS, ~8 ns *(being measured)* | GNSS module EXTINT timestamp — **granularity unknown to us** |
| per-sample correction | — | **none available**: `UBX-TIM-TM2` carries **no `qErr`**, verified against UBX-13003221 R28 |
| servo | stock `ts2phc` | **ours** |
| dither | none, and not injectable | **injectable** |

Two things follow. First, the field quantizer could be **coarser** than the bench's, not finer —
and with no `qErr` it can only be filtered, never subtracted per sample. Second, that makes the
module's timestamp granularity a **gating measurement for the design**, not a detail: it sets
the standing bias if the loop is tight, and the required dither amplitude if it is not.

### Measured 2026-09-14: the field quantizer is 2.6× coarser

From u-blox's own timing app note (`Timing-AppNote-GPS-G6-X-11007`, now in doclib): the time
pulse is derived from a **48 MHz** internal clock.

| | clock | tick | RMS (q/√12) | standing bias (±q/2) | of a 10 ns budget |
|---|---|---|---|---|---|
| bench, i226 | 125 MHz | 8.00 ns | 2.31 ns | ±4.00 ns | 40% |
| **field, u-blox** | **48 MHz** | **20.83 ns** | **6.01 ns** | **±10.42 ns** | **104%** |

**A standing bias that consumes the entire gen-1 budget on its own.** *(Both rows are derived
from clock rates, not yet measured. The bench figure is pending the raw-timestamp GCD test; the
48 MHz figure is u-blox 6 era and the module actually flown must be measured.)*

### Why this is a product problem and not a calibration one

A standing bias is constant while the loop holds one bin, which makes it *look* like something a
one-time calibration removes — and this project has a whole technique for measuring constant
receiver delays.

**It is not, because the constant is re-drawn on every lock.** A reboot, a GNSS outage, or any
reacquisition lets the loop settle in a *different* bin, so the bias is a fresh draw
`~ U(−10.42, +10.42) ns`, sd 6.01 ns, each time. **A calibration cannot remove a constant that
changes every time the unit restarts** — and a deployed clock restarts.

That is the argument that turns dither from an optimisation into a requirement: it is the only
one of the three options that works. Calibration cannot track a per-lock reroll; averaging cannot
touch a standing bias; dither converts the per-lock constant into zero-mean noise that does
average.

**So this is a product-spec question, not an instrument curiosity.**

## The test, and the honest status

The discriminator is the same either way: the **identical-adjacent fraction** of the timestamp
series. Near 0% means healthy dither and the quantization averages; a high fraction means a dead
zone and a standing bias. It is cheap and it works on the bench's EXTTS series and the field's
EXTINT series alike.

**Status: predicted, not measured.** Nobody has run the field loop. What is measured is the
bench's flat TDEV, which establishes the mechanism but not its magnitude elsewhere.

**The number does not transfer; the mechanism does.** "Our 8 ns floor is a statement about the
bench" is right about the figure and wrong about the lesson — any closed loop tight enough to
hold its residual below its own tick will manufacture the same standing bias, whatever the
hardware. That belongs in the field design as a requirement, not left behind as a bench artifact.
