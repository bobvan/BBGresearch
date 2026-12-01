# Two dongles CAN capture concurrently — in direct sampling, not through the tuner

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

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
| concurrent, tuner mode | **fails at OPEN**, `r82xx_write: i2c wr failed=-1` (a USB control-transfer failure reported in I2C language) |
| concurrent, **direct sampling** | **clean 15/15 on both**, 393 216 each |

**Start skew between the two concurrent captures: median 0.10 ms, max 0.17 ms.**

**The old note is now wrong in two ways.** They no longer *hang* — they fail fast and
release, which is the cancel-off-thread fix. And the block is **tuner-specific**, not
universal.

## Where it fails — CORRECTED, and the mechanism is NOT established

**First attribution was wrong and is withdrawn.** I wrote that the clash was in *capture*
and was an I2C conflict. Bob pushed back that two USB dongles cannot conflict over I2C,
and he is right: each R820T sits on its own I2C bus **inside its own can**. There is no
shared bus. librtlsdr merely reports USB **control-transfer** failures in I2C language.

Re-tested with stderr markers bracketing each phase:

* **The errors occur during OPEN**, not capture, even with the opens staggered 2.0 s.
* **Not power.** `dmesg` over-current events are all at 16:23:25–27 (Bob's cabling);
  **zero** during the tests. The brownout hypothesis is unsupported.
* **Not bandwidth.** Direct sampling moves the same 4.8 MB/s per dongle and works.
* **Nothing is damaged** — afterwards both dongles capture clean in both modes one at a
  time.

**So: opening a second dongle's TUNER while another is open fails; the mechanism is not
established.** A plausible candidate is that R820T init is a long timing-sensitive I2C
sequence and the other device's USB traffic perturbs its scheduling — but that is a
hypothesis, not a finding, and it is recorded as one.

## What this enables

**Parallel two-dongle observation is available for HF/direct-sampling work**, which is
exactly where it is wanted: two receivers with **no reference ports**, on one splitter,
seeing the identical antenna + comb + PPS. Any disagreement is receiver-side because
propagation cancels exactly.

That matters for the argument, not just for throughput. Every validation so far has used
either WWV as external truth (which tests frequency, not epoch) or the **X310 as
reference — and the X310 *has* reference ports**. Two dongles agreeing with each other
removes the objection that reference-class hardware was needed to validate the claim.
The number to beat is the **51 ns** floor in [the comb-equalisation overnight run](2026-09-09-comb-equalisation-overnight.md).

**Not available for UHF/ATSC work**, which needs the tuner. Those runs stay sequential.

## Traps that still apply
* **+300.664 kHz spur**: if the two dongles return
  *bit-identical* readings that is not agreement, it is both sitting on the same fixed
  spur. Guard for it in analysis.
* **USB current**: 600 mA across all ports together. Two
  dongles sit close to it, and an over-current storm hits every port without naming the
  culprit. *(Update 2026-09-26: this 600 mA figure was the OLD supply. MadHat now runs a
  5 V 5 A supply, which raises the Pi 5's total USB budget to 1.6 A —
  `usb_max_current_enable=1`, verified `get_throttled=0x0`, EXT5V 5.10 V, 0 undervoltage.
  Two dongles are comfortable at 1.6 A; the over-current-storm caution still holds, just
  with more headroom. See `pi5-usb-current-budget` memory.)*
