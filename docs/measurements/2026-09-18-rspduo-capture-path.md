# RSPduo capture path: SoapySDR is usable, and the wall-clock loss check is not

**Date:** 2026-09-18 · **Instrument:** SDRplay RSPduo, serial 1905005D32, API 3.15,
`mode=ST`, Tuner 1 50 Ω, IFGR 40 dB, RFGR 0, AGC **off**, 2 MS/s, 1.536 MHz
anti-alias filter, centre 10 MHz, on the injector RF chain (where BBG1 was).
**Host:** NewHat. **Tool:** `tools/rspcap.py`. **Confidence:** measured.

## Why this was in doubt

The RTL-SDR path abandoned SoapySDR because `readStream` lost samples on 109 ms
blocks — never clean, against 5/5 clean through librtlsdr's async callback
(`rtlsdr-lossless-capture`). Two of the three reasons were specific to the
dongle: a `uint8 → complex float32` conversion in the hot path, and the RTL USB
bulk path. The remaining reason — an extra ring buffer — applies here too, so
Soapy had to be re-proved rather than assumed, in either direction.

## Result: Soapy is clean here, over long blocks

Capturing the RSPduo's **native CS16** (no per-read conversion) and reading whole
driver chunks:

| block | reads | driver overflows | wall-clock rate error |
|---|---|---|---|
| 131 ms | 5 | 0 | +20600, −59900, +20900, +20000 ppm |
| 1 s | 31 | 0 | +15300, +14900, +14900 ppm |
| 5 s | 153 | 0 | +2320, +2070, +2130 ppm |
| 9.8 s (300 reads) | 300 | 0 | +1900 ppm |

Zero driver-reported overflows, timeouts or errors at every length, and at 6 MS/s
(600 reads, 6.5 s) as well. The driver hands over a fixed **65520 samples**
per read — *not* the 65536 it reports as MTU.

## The wall-clock check has no power on short blocks — that is the real finding

The rate error above is **not** loss. It decays as 1/span, which is the signature
of a fixed timing offset of roughly **+10 ms**, not of a fractional sample loss:
0.020 × 131 ms ≈ 2.6 ms, 0.015 × 1 s ≈ 15 ms, 0.0021 × 5 s ≈ 10.5 ms. Repeated
runs at a fixed length agree to ~0.1%, which stochastic loss would not.

So check 2 of the three-check rule — elapsed time vs sample count, the check that
needs no driver support and has caught what drivers never report — **cannot
detect anything on a 131 ms block through this driver.** `rspcap.py` therefore
reports the number but does not let it vote below a 2 s span, and prints which
checks actually had power, so a `CLEAN` verdict is never mistaken for more
evidence than it is. On a short block, `CLEAN` rests on driver flags alone.

### Two bugs of mine, corrected in place, that this exposed

1. **Short reads counted as loss.** SoapySDR's contract is "up to `numElems`"; a
   partial read is normal. Counting it condemned every capture.
2. **The last read asked only for the remainder.** Requesting the final 64
   samples still waits a whole chunk period but consumes almost none of it, so
   elapsed time and sample count described different things and the check read
   **−23%**. Fixed by always reading a whole chunk and trimming. This moved the
   131 ms figure from −234000 ppm to +20000 ppm.

Both were errors in the *detector*, not the radio, and both produced a confident
wrong verdict — the same shape as `nothing-wrong-only-the-scope`.

## The direct path exists, and it is better than wall-clock arithmetic

`libsdrplay_api.so` is itself a callback API — the exact analogue of
`rtlsdr_read_async`. Every stream callback carries
`sdrplay_api_StreamCbParamsT`, which includes:

```c
unsigned int firstSampleNum;   /* monotonic, driver-supplied sample index */
```

A gap in `firstSampleNum` **names the exact number of dropped samples**, in a
single chunk, with no statistics — strictly stronger than anything the RTL-SDR
path can do, and it closes exactly the hole documented above. SoapySDRPlay3
consumes this field internally and does not expose it.

We do not need it today: Soapy is clean at 2 and 6 MS/s over ~10 s. It is the
right answer if short blocks or higher rates ever matter, and the one hazard is
that `sdrplay_api_GetDeviceParams` returns a large nested struct — generate those
offsets with a throwaway C program using `offsetof` against the installed
headers, never by hand.

## Gain inversion: measured, not assumed

Soapy exposes both conventions on the same device — `IFGR` 20–59 dB and `RFGR`
0–9 are **gain reductions**, while `getGainRange()` reports an aggregate 0–48
where larger is more gain. `gain_direction()` measures the sign rather than
trusting the documentation:

> IFGR 20 → mean |x| 0.4116; IFGR 50 → 0.0428. **−19.65 dB for +30 dB of IFGR.**
> Larger IFGR is less signal, confirmed.

That 30 dB of reduction bought only 19.65 dB is itself a flag: at IFGR 20 the
peak was 0.862 of full scale, so that point is very likely compressed. **Do not
use IFGR 20 as the low anchor of a linearity sweep.**

## What the receiver actually hears — and one open question

A 2 s capture at 10 MHz shows the injector comb plainly: lines at −240, −304,
−368, −432, −496, −560, −624 kHz baseband, **64 kHz apart, 71 dB over the median**
— the odd-parity half of the 32 kHz comb (9.76 MHz = 305 × 32 kHz, and 305 is
odd), matching the interleaved-parity structure found on the dongles. Both
parities appear in longer captures at 32 kHz spacing.

**Open:** `mean |x|` toggles between ~0.047 and ~0.087 (**5.3 dB**) from block to
block, and sometimes steps mid-block. It is **not** a gain change: `IFGR`, `RFGR`
and the aggregate gain all read back unchanged, and the **peak magnitude is
constant at 0.63–0.67** across every block. A high block has ~3× as many bins
above a fixed threshold as a low block while the comb lines themselves keep the
same height, so it is a **noise pedestal appearing and disappearing**, not the
comb. Longer captures average over it, which is why 1 s and 5 s blocks sit
steady at 0.067 between the two states. More settle reads (4 → 32, i.e. 131 ms →
1048 ms) do not remove it.

Not yet explained, and not to be guessed at: it wants a spectrum of each state
side by side and a comb-off control, the same way the UHF pedestal was settled.
Until then, **any RSPduo level or SNR number taken from a block shorter than ~1 s
carries a 5 dB uncertainty that nothing in the capture report will warn about.**

## Conditions that go with every number above

RSPduo 1905005D32 · `mode=ST` · Tuner 1 50 Ω · 2 MS/s (and 6 MS/s where stated) ·
1.536 MHz bandwidth · centre 10 MHz · IFGR 40 dB · RFGR 0 · AGC off · CS16 native
· NewHat · SDRplay API 3.15 copied from MadHat · `tools/rspcap.py` at this commit.
