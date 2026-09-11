# Capturing from an RTL-SDR without losing samples

*2026-09-11. Written after sample loss had repeatedly corrupted measurements, and after
Bob's observation that countless ham applications stream these dongles for hours without
loss, so the problem is ours rather than the hardware's. He was right.*

## The finding

| path | 109 ms contiguous block |
|---|---|
| SoapySDR `readStream` | **failed every attempt** |
| direct `librtlsdr` async via ctypes | **5/5 clean** |

The same length that SoapySDR could never deliver comes back clean every time over the
direct path — in direct-sampling mode as well. A later 32-capture run over two sample rates
produced **32 clean captures out of 32**.

## Why SoapySDR was the wrong layer here

It is not that SoapySDR is bad; it is solving a different problem. For our use it adds two
costs and no benefit:

1. **An extra ring buffer.** `readStream` copies out of a buffer that a worker thread fills.
   If the Python consumer falls behind, that buffer wraps and samples are lost. The dongle
   was never the bottleneck — the copy chain was.
2. **Format conversion on every read.** Requesting `CF32` makes it convert `uint8` to
   complex float32 in the hot path: 8 bytes out for every 2 bytes in, four times the memory
   traffic, before we have looked at a single sample.

`librtlsdr`'s `rtlsdr_read_async` hands the raw USB buffer straight to a callback running on
libusb's own thread. No intermediate ring buffer, no conversion — which is exactly why
`rtl_fm`, `rtl_tcp` and gqrx run for hours. It is about 120 lines of `ctypes` to bind.

Two practical notes: Debian's soname is `librtlsdr.so.0` even though the file is
`librtlsdr.so.2.0.1`, so try several names; and **set direct sampling *before* tuning**,
because the mode changes what `set_center_freq` programs.

The `rtl_sdr` CLI is also a good path — it uses the same async interface and gave 24/24
clean captures — but it returns **zero bytes** in direct sampling on this host, which is
what sent three dongles' worth of testing down a blind alley.

## Loss detection is permanent, and no single check suffices

Bob's standing requirement: never stop checking, because a future CPU load will eventually
starve the thread and we want to know when it does. Three independent checks, because each
misses something the others catch:

**1. Buffer integrity.** `librtlsdr` delivers a constant buffer length; a short or irregular
one means a transfer was truncated. Cheap, but it only catches losses the driver notices.

**2. Wall-clock versus sample count.** The important one, because it needs no driver support
at all:

> If samples are dropped you still *receive* the number you asked for — they simply span a
> longer real interval. So `elapsed × rate > received` reveals loss that the driver never
> reported.

**3. Signal-level continuity.** The physics-level check, and the one that catches exactly the
corruption that matters: split a block in half and compare the comb phase of each half. A
dropped sample is a phase step. This costs nothing extra when the comb is already being
measured.

### A trap inside the check itself

The overflow flag on the **first** read after activation is a stale-buffer artefact — it
always reports at sample 0. Rejecting any block that carries an overflow flag therefore
discards *every* capture, which looked for a while like total failure. Only an overflow
*after* data has started flowing indicates real loss.

## Why this matters beyond tidiness

Sample loss does not look like noise, which is what makes it dangerous. A drop corrupts the
time axis, so every frequency derived from the block is wrong — and the result is a clean,
plausible, confidently-wrong number. It has cost us three separate measurements:

- Apparent clock errors of **+111 and −255 ppm** that were purely dropped samples.
- A clock-error scatter of **±1.2 ppm** attributed to the dongle when it was the capture.
- The impression that **shorter blocks gave better answers**, which inverted the real
  physics (precision scales as 1/T) and was in fact drops at longer lengths.

## Recommendation

Use the direct `librtlsdr` async path (`rtldirect.py`), keep all three checks on every
capture, and treat any capture that fails one as discarded rather than degraded. Where
long contiguous blocks are needed — precision frequency work especially — this is the
difference between 109 ms being impossible and being routine.

GNU Radio would also work, since `gr-osmosdr` drives the same async interface and adds a
scheduler with proper buffering. It is the right answer for continuous processing; for
"capture N samples and analyse them" it is a heavier dependency than a ctypes binding.
