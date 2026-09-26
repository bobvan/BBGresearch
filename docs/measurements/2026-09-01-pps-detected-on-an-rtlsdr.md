# A pulse-per-second edge is detectable in an RTL-SDR stream

**2026-09-01.** The coarse rung of the ladder needs the injected pulse to be visible on the
cheapest receiver in the design. It is. **60 of 60 pulses located, 581 ns RMS**, on an RTL2838
tuned to **50 MHz at 2.4 MS/s with 35 dB of gain**, fed through **30 dB of attenuation** from
an M600 1 PPS split by a resistive divider — the other leg going to the X310's PPS input.

Scripts: `~/bbg/rtl_pps_fold.py`, `rtl_pps_fine.py`, `rtl_pps_precision.py`.

> **Date discrepancy, unresolved.** The instrumentation ledger in
> [README.md](README.md) carries this result as 2026-08-30; the measurement record says
> 2026-09-01. I cannot now establish which is right. Nothing in the result depends on it, and
> neither date has been changed to match the other.

## Result

| quantity | value |
|---|---|
| pulses located | **60/60** |
| clock error (linear fit) | **−3.312 ppm** |
| clock error (independent fold search) | −3.40 ppm |
| **timing scatter** | **581 ns RMS** |
| worst single residual | 2778 ns |
| folded pulse SNR | 24.5 dB, 3.3 µs wide, flat baseline |

**Honest comparison: comparable to the literature, not better.** The published RTL-SDR figure
(IEEE 9092398) is 2100 ns *worst case*. Ours is 581 ns RMS but **2778 ns worst** — so the two
are in the same class and the RMS figure must not be quoted against their worst-case one.

## Why 581 ns is already enough

The pulse's only job in the ladder is **resolving the comb's cycle ambiguity**, and that
ambiguity is `1/f_comb`. At the 100 kHz spacing assumed when this was measured, 10 µs against
581 ns RMS is **17× margin**, and even the 2778 ns worst pulse fits. At the 32 kHz periodic
output the bench actually runs, the period is 31.25 µs and the margin is **54×** (see
[../carrier-viability-ledger.md](../carrier-viability-ledger.md)). Either way the coarse rung
is finished, and no further work on pulse precision buys anything.

This is the reason the *precision* of the pulse was never pushed further: it is not on the
critical path. What binds is the comb, not the pulse — see
[../design/comb-generator-options.md](../design/comb-generator-options.md), which uses exactly
this 581 ns figure against the 31.25 µs period to argue that a cleaner pulse generator would buy
nothing.

**The by-product may matter more than the pulse.** The sample-clock error falls out of the
same fit — to a few parts per billion over 60 s, with two independent methods agreeing to
0.09 ppm. That is the *other* thing a cheap node needs to know about itself, and it comes free
with a detection it was going to do anyway.

## Level: 30 dB of attenuation, not 60 dB

**60 dB is too much.** At full gain with 30 s folded, peak-to-median was **3.8 dB** — which is
nothing; a flat noise distribution. Dropping to **30 dB gave 22–24 dB**.

The budget against the X310's successful run accounts for the whole difference:

| term | cost |
|---|---|
| extra attenuation | −30 dB |
| bandwidth (2.4 MHz vs 12.5 MHz) | −7 dB |
| incoherent folding, 8-bit ADC | a few dB each |
| **total** | **≈ −40 dB** |

which turns the X310's +35 dB into nothing at all. So the **design number for the node spec is:
a cheap SDR needs about 30 dB more injected pulse level than an X310 for the same detection
confidence.**

**Safety at that level.** A 1 V pulse is +10 dBm peak, so 30 dB of pad gives −20 dBm peak —
comfortably below the R820T2's roughly −10 dBm compression point. Turning the pad down further
to chase SNR would not be safe.

**Gain sweep at 30 dB of attenuation:** 20 dB gain → 11.7 dB SNR; **35 dB → 21.3 dB**;
49.6 dB → 22.1 dB. **35 dB is the sweet spot** — the top of the range adds almost nothing and
risks slamming the 8-bit converter.

## Method notes

- **The RTL-SDR has no timestamps**, so a timed capture is impossible. Capture continuously and
  exploit the exact 1 Hz periodicity instead: **fold at trial periods**, and the correct one
  stacks every pulse (√N gain) *and* reveals the clock error as the period that stacks best.
  `rtl_pps_fold.py` sweeps ±120 ppm.
- **Max-decimate, never sum-decimate**, when shrinking the envelope. Summing k samples raises
  the noise by √k while a narrow pulse stays put, so summing destroys exactly the SNR you are
  trying to build. Max-decimation preserves the peak.
- **The peak lands in a different place every run, and that is correct** — each capture starts
  at an arbitrary moment relative to the pulse. The consistency to look for is in the **ppm**,
  not the phase. A run-to-run phase change here is not a fault.
- `rtl_sdr -n` is broken in librtlsdr 2.0.2 — use `| head -c <bytes>`. And `-g 0` means AGC, not
  0 dB. Both live in the `rtlsdr-on-madhat-gotchas` memory record — deliberately, because they
  are tool traps nobody would think to search `docs/` for — and that record should be read
  before any dongle capture. Capture mechanics are in
  [../reference/rtlsdr-lossless-capture.md](../reference/rtlsdr-lossless-capture.md).

## Relation to the later direct-sampling result

[2026-09-11-pps-on-rtlsdr-direct.md](2026-09-11-pps-on-rtlsdr-direct.md) detects the same
injected pulse at **91.9 σ** through the *direct-sampling* branch by folding the envelope at a
**half** second. That is a different configuration — different branch, different band, different
fold — and it is not a repeat of this measurement. It adds the finding that matters for a
combined injector: with the comb running un-notched, the pulse detection collapses from 92 σ to
about 11 σ, and notching the comb lines recovers it to 24 σ. **The comb costs the pulse a factor
of four even when handled well**, which is the level-balance decision this page's 30 dB figure
feeds into.
