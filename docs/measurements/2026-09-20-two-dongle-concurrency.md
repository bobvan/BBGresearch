# Two dongles CAN capture concurrently — in direct sampling, not through the tuner

**Date:** 2026-09-20 · **Host:** MadHat (Pi 5 class, aarch64), fresh boot · BBG0 + BBG1
(RTL2838, serials read back as `BBG0`/`BBG1`) on the fixed `rtldirect` · 2.4 MS/s,
2^18 samples · **Confidence:** measured.

## Why this was retested

`combrun.py` carried *"TWO DONGLES, ONE SCHEDULE, NEVER CONCURRENT. Two simultaneous
librtlsdr async reads hang on this host."* That was written against the **old**
`rtldirect`, which called `rtlsdr_cancel_async()` from inside the libusb callback
thread — with two devices, a plausible cross-context deadlock. Worth retesting against
the fixed version before accepting the constraint.

## Result

| configuration | outcome |
|---|---|
| sequential, tuner mode | **clean 2/2**, 393 216 samples each (control — the rig works) |
| concurrent, tuner mode | **both return 0 samples**, `r82xx_write: i2c wr failed=-1` |
| concurrent, **direct sampling** | **clean 15/15 on both**, 393 216 each |

**Start skew between the two concurrent captures: median 0.10 ms, max 0.17 ms.**

**The old note is now wrong in two ways.** They no longer *hang* — they fail fast and
release, which is the cancel-off-thread fix. And the block is **tuner-specific**, not
universal.

## Why direct sampling escapes it

The failure is `r82xx` **I2C** traffic — communication with the R820T tuner. Direct
sampling bypasses the tuner entirely ([[rtlsdr-direct-sampling-works]]), so there is no
tuner I2C to clash. Staggering the *opens* by 0.5 s or 2.0 s does **not** help in tuner
mode, so the clash is in capture, not in initialisation.

## What this enables

**Parallel two-dongle observation is available for HF/direct-sampling work**, which is
exactly where it is wanted: two receivers with **no reference ports**, on one splitter,
seeing the identical antenna + comb + PPS. Any disagreement is receiver-side because
propagation cancels exactly.

That matters for the argument, not just for throughput. Every validation so far has used
either WWV as external truth (which tests frequency, not epoch) or the **X310 as
reference — and the X310 *has* reference ports**. Two dongles agreeing with each other
removes the objection that reference-class hardware was needed to validate the claim.
The number to beat is the **51 ns** floor in [[comb-equalisation-measured]].

**Not available for UHF/ATSC work**, which needs the tuner. Those runs stay sequential.

## Traps that still apply
* **+300.664 kHz spur** ([[rtlsdr-two-receiver-traps]]): if the two dongles return
  *bit-identical* readings that is not agreement, it is both sitting on the same fixed
  spur. Guard for it in analysis.
* **USB current** ([[pi5-usb-current-budget]]): 600 mA across all ports together. Two
  dongles sit close to it, and an over-current storm hits every port without naming the
  culprit.
