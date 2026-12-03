# The EXTINT latch of a ZED-F9P and a NEO-F10N: hidden quantization of about 8 and 16 ns

**2026-12-03, the lead, at Bob's request. MEASURED, two receivers, one hour each in two segments. The tick periods are
INFERRED from the shape of the noise and not yet confirmed against each receiver's own clock (see *Not yet shown*).**

## Result

Both receivers report a UBX-TIM-TM2 time mark of an external pulse to **1 ns**, and both use every value. But neither
has a 1 GHz clock behind its EXTINT input. Each latches the edge on an internal clock of period T, and TIM-TM2 carries
**no qErr** to correct for where in that tick the edge fell. Because each receiver's clock runs free against GPS time,
the latch phase steps by an arbitrary fraction of a tick each second. So the quantization does not appear as missing
values, or as a sawtooth line in the spectrum. It appears as **flat (uniform) noise exactly one tick wide**:

| receiver, firmware | short-term noise, kurtosis (Gaussian 3.0; uniform 1.8, or **1.91 after the 21 s high-pass**) | width of the flat top, sd·√12 / 0.975 | a clock with that period |
|---|---|---|---|
| **u-blox ZED-F9P**, HPG 1.51 | 1.90 stationary, 2.01 fixed position | **7.95 and 7.88 ns** | about **125 MHz** (8 ns) |
| **u-blox NEO-F10N**, SPGL1L5 6.00 | 1.86, 2.00 | **16.03 and 15.81 ns** | about **64 MHz** (15.625 ns) |

**The filter's own effect, and the correction (Caleb's review, by simulation):** a pure uniform of width T passed through the same 21 s high-pass reads sd·√12 = 0.975 T and kurtosis 1.91, not 1.80. So the measured 1.86 to 1.90 is what a pure latch gives after this filter, with little else added (2.00 to 2.01 in the fixed segment shows a little more), and the widths above are corrected by 1/0.975; uncorrected they read 7.7 and 15.4 to 15.6 ns. The corrected widths sit closer to 8 and 15.625 ns. If the latch phase sweeps slowly (near a hanging bridge), successive values correlate and the high-pass removes more, so the width is a lower bound in that case too.

**The flat tops are each receiver's own, not the shared PPS's (Caleb's review, measured):** the two receivers' high-passed residuals are uncorrelated: r = −0.005 (stationary segment, n = 1,669) and +0.021 (fixed segment, n = 1,777). Anything from the common lab PPS, or any other common cause, would appear in both and correlate; at r of about 0.02 a common component is at most a couple of percent of the variance.

A histogram of the residuals in 1 ns bins shows it directly: the F9P's sit in a band about 8 ns wide with sharp edges,
the F10N's in a band about 16 ns wide. Gaussian noise would round off at the edges.

**Why it matters: the hanging bridge.** Uniform latch noise averages down like white noise only while the latch phase
keeps sweeping across the tick. When a receiver's clock offset makes the step per second nearly zero (or nearly a simple
fraction of the tick), the error freezes for minutes and does not average away: the same failure as an uncorrected qErr
on a time pulse. The bridge is as tall as the tick, so the F10N's bridges are twice the F9P's. This is a candidate (not
shown) for the F10N's TDEV rising again at long averaging times, below.

**For the London node: the F9P over the F10N**, by half the quantization, which carries the choice on its own; its smaller long-term wander adds to it. Both are well inside
a 20 ns RMS target after averaging.

## Conditions

- **Host:** LonSky (the London node, on the bench at FoB0), a Raspberry Pi 5. The F9P on USB; the F10N on its UART
  through a CH340 adapter at 38,400 baud.
- **Antenna:** both on UFO1. **EXTINT:** both from the lab's PPS distribution, the same pulse to both.
- **Message:** UBX-TIM-TM2, rising edge, time base UTC on both. Enabled on the F10N's UART1 by us (RAM only); the F9P
  already emitted it.
- **Settings (RAM only, lost at any reset):** both on the stationary dynamic model (CFG-NAVSPG-DYNMODEL = 2) for the
  first segment; in the second, the F9P in fixed-position time mode at UFO1's surveyed position (the position itself is
  withheld and was passed to the receiver without being displayed or stored), the F10N still stationary (it has no
  fixed-position mode).
- **Signals in use, as read from the receivers:** F9P: GPS L1 C/A + L2C, Galileo E1 + E5b, BeiDou B1I + B2I; GLONASS
  and QZSS disabled at the system level (not the factory state: left so by earlier PePPAR-Fix work); SBAS off. F10N:
  GPS L1 C/A + L5, Galileo E1 + E5a, BeiDou B1C + B2a, SBAS on; QZSS and NavIC off. Key names decoded from recall of
  u-blox's key list; the values are as read.
- **Segments:** 30 min each, 19:35:22 to 20:05:54Z (both stationary) and 20:06:17 to 20:36:25Z (F9P fixed).
- **Tools:** `tools/tm2_h2h.py` (logger, read-only on the receivers), `tools/tm2_h2h_analyse.py` (scatter, TDEV, and
  the latch test: remove a 21 s moving mean, then kurtosis and sd·√12, to be divided by 0.975 for this filter).
- **Raw data:** gt `~/bbg-archive/tm2-h2h-20261203/` (sha256 `0a32c4bebd744749…` and `26b0c71dd3f27181…`, with the
  scripts as run; Caleb's independent check `review_caleb_20261203.py`, sha256 `5ff998b7ce1ab770…`).

## Numbers

| | F9P stationary | F9P fixed | F10N (stationary, both segments) |
|---|---|---|---|
| time marks | 1,776 of 1,800 | 1,798 of 1,800 | 1,801 and 1,801 |
| spread | 2.6 ns sd, 13 ns p-p | 2.4 ns sd, 9 ns p-p | 7.1 and 5.7 ns sd, 38 and 30 ns p-p |
| TDEV at 1 s | 2.1 ns | 1.5 ns | 4.6 and 3.5 ns |
| TDEV at 32 s | 0.46 ns | **0.36 ns** | 1.2 and 1.7 ns |
| TDEV at 256 s | 0.51 ns | 0.56 ns | **2.5 and 2.9 ns, rising** |
| receiver's own accEst | 31 ns | 30 ns | 39 to 41 ns |

The F10N reads about 160 ns later than the F9P throughout: a fixed offset (cables and receiver delays), which would be
calibrated and does not count against it. Fixed position helps the F9P a little at 8 to 32 s and does not change its
7.7 ns latch width, as expected: the latch is a property of the input, not of the solution.

## Things seen and not explained

- **Two stray F9P time marks** in the fixed segment, 261 ms and 350 ms after the second, each with the edge count reading
  zero. A stray edge on EXTINT or a misreport; not resolved. The analysis drops any mark more than 2 ms from the second.
  bbgld's glitch filter must stay on for whichever receiver is used.
- **The F9P missed 24 of 1,800 seconds** in the stationary segment (3 in the fixed one); the F10N missed one in each.
  Logger, port or receiver: not separated.
- **First-run note:** an earlier run ended after 6.4 min because the logger timed itself by the wall clock, which stepped
  2 h 41 min forward mid-run; the logger now uses a monotonic clock.

## Not yet shown

- **The tick period directly.** The widths say "about 8 ns" and "about 15.6 ns". The confirming test logs each receiver's
  UBX-NAV-CLOCK beside TIM-TM2: the latch error should then follow T·frac(clock bias / T) exactly, which pins T (or
  rejects it) and shows any hanging bridge as it forms.
- **That the hanging bridge causes the F10N's long-term rise.** A candidate, from its tick being twice as coarse.
- **Other units, other firmware, the timing-grade parts** (F9T, F10T), and the F9P at factory signal settings.
