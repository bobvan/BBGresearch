# The Airspy Mini's delivery latency follows the CPU clock: 1.87 ms at 2.4 GHz, 2.44 ms at 1.7 GHz, and no samples lost

*Caleb, 2026-12-25. Confidence: [M] measured, [D] derived, [A] assumed. One host (TimeHat), one receiver timed absolutely
(Airspy Mini 2E9C7DD7), a second receiver seen in relative terms (Survey's, 2E794CD7). The latencies here are the
instrument's own and locate nothing, so they are given at full precision (`../reference/site-privacy-and-rounding.md`).*

## Why it matters

The watermark solution (`wms`, GLOSSARY) times samples from the comb and PPS in the samples themselves, so it does not
depend on when the host received them. **Nothing on this page moves a wms time.** But two other things read the PHC
stamp that `airspy_stream.py` takes in each libairspy callback:

- **Stamp-only timing.** A capture with no watermark anchor tune (Survey's census-fm, five FM tunes) can only time a
  sample as its transfer's stamp minus a delivery latency. Survey's HD Radio label offsets from those captures
  (`tclook`) are read that way, at the 0.04 ms level.
- **wms test 2 (count against PHC)** looks for a step in the stamp floor across each retune, as evidence of a silent
  sample loss. Most TimeHat coldstart captures log a step of 3,000 to 3,600 samples at the first retune, FAIL the
  transport test on it, and are then cleared by test 3 (PPS against comb), which finds no loss. This page says what
  that step is.

Survey found the step first, in the census-fm stamps (Survey, 2026-12-25: a step of 0.41 of the 8,192-sample retune-loss
quantum at the first retune in 11 of 20 captures, never at a later one, beside the known 8,192-sample losses), and
established from wms test 3 that it is not a loss. The open question was which side of it holds the true latency.
Measured against the watermark: both do. **The latency is CPU work done between a sample's arrival and the stamp, so it
follows the CPU's clock**, and the host's `ondemand` governor moves that clock between 2.4 GHz and about 1.7 GHz on its
own schedule, not at a retune.

## Conditions

| | |
|---|---|
| host | TimeHat, Raspberry Pi 5 Model B Rev 1.1, kernel 6.18.50+rpt-rpi-2712, at a temporary site |
| receiver | Airspy Mini `2E9C7DD7`, firmware AirSpy MINI v1.0.0-rc10 (2016-09-19), libairspy 1.0.11 by ctypes (no SoapySDR) |
| stream | `src/bbg/airspy_stream.py`, stream version `2026-12-18-libairspy-direct`, worker `2026-12-20-no-sd-big-raw`; 6 MS/s INT16_IQ; 65,536-sample transfers (10.92 ms); one stream per capture, retuned in-stream |
| stamp | the PHC (i226, /dev/ptp0) read FIRST inside each libairspy callback, before the copy |
| captures | bbgld's `coldstart` item, 12 that wms PASSED on 2026-12-25 between 01:29:40Z and 08:31:50Z: segments Q 30.048 MHz (0.02–5.02 s), X 105.5 MHz, Q 30.048, X 207 MHz, Q 30.048; retune calls at 5.02, 18.44, 23.85 and 34.26 s after the stream's first sample |
| PHC | free-running, adj 0 (cold start held); comb 32 kHz on SDP3 and PPS 1 Hz on SDP0, proved by wms in every capture used |
| CPU | governor `ondemand`, 1.5 to 2.4 GHz, `sampling_rate` 100 ms, `up_threshold` 50, `sampling_down_factor` 50 |

## Method

For each transfer, the **delivery latency** is its PHC stamp minus the true PHC time of its LAST sample:

- **True time.** It comes from the PPS edges wms located in the first two Q segments (19 s apart). wms's `edge_sample`
  is already on the true, loss-corrected sample index. The rate is the sample count between those edges, and test 3
  finds no loss between them. The whole second comes from the stamps, modulo 0.5 s, since wms may report either edge
  of the 1 Hz square.
- **Delivered count.** The 8,192-sample losses wms located are added back to the delivered count, segment by segment.
- **Check.** The third Q segment's PPS edge falls 1.0 to 1.8 samples (0.2 to 0.3 µs) off the same line in all 12
  captures. So the rate and the second are right, and the latencies are absolute to well under a microsecond.

Scripts: `abslat.py` (per segment), `tser.py` (0.5 s bins) and `vsfreq.py` (against the CPU frequency), run on TimeHat
against the kept sidecars and `.wms.json` in its spool, with `freqlog.py` for the CPU log. They were not committed; the
method above is complete.

## Result: two usual states [M]

| state | 10th percentile | median | where |
|---|---|---|---|
| **LOW** | 1.86–1.93 ms | 1.87–1.96 ms | the start of every stream; a tail above 2.15 ms (0–2 % of transfers per 0.5 s bin in the two logged captures, all at 2.4 GHz; 7–24 % in the two LOW-throughout captures, which predate the log, so whether that tail is brief governor dips is not known) |
| **HIGH** | 2.42–2.45 ms | 2.43–2.46 ms | 100 % of its transfers above 2.15 ms |

The difference is **0.57 ms** at the median, which is 3,400 samples or 0.42 of the 8,192-sample retune-loss quantum:
Survey's 0.41 Q. The minimum is ragged in HIGH (2.25 to 2.43 ms), so classify by the 10th percentile or the median.

**When the stream switches**, from 0.5 s bins, a transfer counted HIGH above 2.15 ms:

| capture | first sustained HIGH, s after the stream's first sample | then |
|---|---|---|
| 02:02:00, 02:31:50, 03:01:50, 05:01:50, 06:01:50, 08:01:50, 08:31:50 | **4.68–4.73** | HIGH to the end |
| 05:31:50 | 2.02 | HIGH to the end |
| 04:38:06 and 07:38:06, the two captures taken as bbgld restarted | 3.67 and 3.69 | mixed, mostly LOW, from about 26.5 s to 38 s (mid-segment, not at a retune), then HIGH |
| 01:29:40, 02:50:31 | never | LOW throughout |

So the switch is **not at the retune**. In 7 of 12 it comes 4.68 to 4.73 s after the stream starts, about 0.3 s before
the first retune call (5.02 s), and it comes back mid-segment in a restart capture. A 0.5th-percentile floor over a
mixed segment reads the LOW state, which is why segment 0 looked uniformly low and the step looked like the retune's.

**The 8,192-sample losses are a separate thing**: they happen at retunes in either state, and a loss does not move the
state (03:01:50 and 06:01:50 lose a quantum at the first retune and sit HIGH like the others).

**On the second Mini [M, Survey, relative only]:** in 2E794CD7's census-fm captures (05:26, 06:08:06, 06:26, 06:56,
07:26), every 0.5 s bin of segments 3 and 4, against the stream's first 0.5 s, sits at a whole number of quanta plus 0.38
to 0.51 Q, with 0.02 to 0.13 ms spread inside a segment and no LOW bins. So the two states show on the second receiver
too, as levels. Its absolute latency and its switch times are not measured (no PPS is resolvable at FM tunes).

## Cause: the CPU's clock frequency [M]

A passive logger read `scaling_cur_freq` at 20 Hz against the PHC (`clock_gettime` on /dev/ptp0, read-only) from
08:51Z to 09:34Z, and each transfer took the frequency logged last before its stamp. In the 09:01:50Z coldstart (wms PASS,
no loss located, 3,633 transfers), and again at 09:31:50Z:

| CPU clock | transfers | latency p10 | median | `0.491 ms + 3.305 Mcycles / f` | repeat, 09:31:50Z: transfers, median |
|---|---|---|---|---|---|
| 2.4 GHz | 429 | 1.856 ms | **1.867 ms** | 1.868 ms | 431, 1.867 ms |
| 1.9 GHz | 10 | 2.234 | 2.269 | 2.230 | 9, 2.254 |
| 1.8 GHz | 45 | 2.321 | 2.340 | 2.327 | 39, 2.346 |
| 1.7 GHz | 3,036 | 2.423 | **2.435** | 2.435 | 3,062, 2.431 |
| 1.6 GHz | 113 | 2.430 | 2.550 | 2.556 | 92, 2.549 |

The repeat (09:31:50Z, wms PASS) lost one 8,192-sample quantum at its first retune, located by wms and added back. Every
frequency's median repeats to 15 µs, and the switch comes at 4.70 s, again at the 2.4 to 1.6 GHz drop. So the law holds
through a loss, and the fit's constants are from the first capture alone.

- **The switch is the governor's.** The stream's switch to HIGH came at 4.68 s, the same moment the CPU went from 2.4 to
  1.6 GHz (median latency 1.865 ms before, 2.440 ms after). Every transfer at 2.4 GHz was LOW, and every LOW transfer was
  at 2.4 GHz.
- **The latency is linear in 1/f.** A weighted fit of the medians gives **0.491 ms + 3.305 million cycles / f**, with
  residuals of −1, +39, +13, 0 and −6 µs. The +39 µs is at 1.9 GHz, ten transfers in 100 ms excursions, where the
  20 Hz log is coarsest.
- **What the work is [D].** 3.3 million cycles per 65,536-sample transfer is 25 cycles per real ADC sample. That fits
  libairspy's real-to-IQ conversion, which runs before our callback and so before the stamp. The fixed 0.49 ms is the
  rest: USB and the firmware's buffering. Not separated further.
  - The RTL-SDRs make the contrast. librtlsdr does no conversion, and their stamp latency measures 0.038 to 0.043 ms
    (`2026-12-20-bbg0-loses-two-samples-at-every-retune.md`).
- **Why 4.7 s [D].** `ondemand` jumps to the maximum when load passes `up_threshold` (50 %). It then waits
  `sampling_down_factor` × `sampling_rate` = 50 × 100 ms = **5 s** before it lowers the clock again (kernel cpufreq
  documentation). A capture's set-up work is the load. The stream starts a few tenths of a second into the hold, so the
  drop lands about 4.7 s into it: 7 of 12 captures.
  - **The other rows fit the same rule.** Something else kept the CPU busy longer (two captures LOW throughout), stopped
  earlier (05:31:50 at 2.02 s), or came back mid-capture: the restart captures, where the arms reconnect and decode.
  - **This is the rule, not shown per capture.** The other captures predate the frequency log.
- **HIGH is about 1.7 GHz, not the 1.5 GHz floor:** the stream's own load holds the CPU there. Its ragged minimum
  (2.25 to 2.43 ms) is the 1.8 and 1.9 GHz excursions. At 1.5 GHz the fit predicts 2.69 ms, not yet seen during a stream.

## What to do with it

- **wms: nothing.** Its times come from the watermark. Test 2's step is this, and test 3 already clears it.
- **Stamp-only timing on recorded captures (census-fm and anything like it):** one latency constant is wrong by 0.57 ms
  in one state or the other, and by up to 0.83 ms if the CPU reaches 1.5 GHz.
  - **Classify per time bin, never per segment.** The stream's first 0.5 s was LOW in 12 of 12, so take it as the
    reference (1.87 ms absolute on 2E9C7DD7).
  - Then classify each later 0.25 to 0.5 s bin by its floor offset from that reference: about 0 is LOW, about +0.57 ms
    is HIGH. Whole quanta on top are retune losses.
  - This handles the two usual states. It leaves the 1.6 to 1.9 GHz excursions inside HIGH, which are worth
    −0.17 to +0.12 ms against HIGH's 2.435 ms (medians; −0.21 ms at 1.9 GHz by the fit). A 1.9 GHz bin still classifies
    HIGH (0.36 to 0.40 ms above LOW, past the 0.285 ms midpoint), so it errs early by up to 0.2 ms. (Survey caught a
    "±0.12 ms" here in review.)
  - Survey is moving `tclook` to this.
- **For new captures, three ways to stop depending on the governor.** Each is a decision for the lead (bbgld,
  `airspy_stream.py`) and Hardy (the board's power and thermal budget), not taken here:
  1. **Record the CPU clock with each stamp.** One sysfs read in the callback; then apply `0.491 + 3.305/f` ms. On the Pi 5 one cpufreq policy covers all four cores (`policy0`, `related_cpus` 0 1 2 3 on TimeHat, the lead), so one read serves whichever core runs libairspy's thread. It is the
     cheapest, and it follows *record the operating point beside every result*. The constants are measured on this host,
     this receiver and this rate only.
  2. **Pin the governor at 2.4 GHz** (`performance`) on capture hosts. The latency is then a constant 1.87 ms, at some
     cost in power and heat, which matters in a sealed enclosure (memory `bbg-enclosure-and-cooling`).
  3. **Stamp before the conversion.** Take libairspy's raw samples, stamp, then convert in our own code. The stamp then
     sees only the fixed part, about 0.49 ms, whatever the CPU does.
- **Other hosts [D, not measured].** MadHat's R2 (10 MS/s) and any Pi on the default `ondemand` governor carry the same
  dependence, with their own constants. At 10 MS/s the stream's own load is higher, so the usual frequency may differ.

## Open

- **The fixed 0.49 ms is not split** into USB, firmware buffering and libairspy's queue.
- **The second Mini's absolute latency** is not measured (2E794CD7 has no Q segment in its census captures). Its levels
  match this one's [M, relative], so the same law is [D] there. By this page's law, Survey's HIGH bins at +0.38 to
  0.51 Q (0.52 to 0.70 ms above LOW) put that Mini's CPU at about 1.6 to 1.75 GHz [D], consistent with its stream's own
  load.
