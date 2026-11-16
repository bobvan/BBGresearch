# One comb into the X310 and the RSPduo: sample rate and tune error per receiver, the X310 locked and free-running

**MEASURED** 2026-11-16 03:57–04:32Z, FoB0, MadHat. Caleb ran it (the lead handed over usrp, rspduo and comb for it and
reviewed the tool); Bob wired it and was asleep during the run. Tool `tools/wmcap.py` at 747ae03 (branch `feature/wmcap`;
wmcap.py sha256 594cd34b…), analysis `tools/wmcap_reduce.py` at c0c9649. This is session C of
`docs/papers/calibration/bench-plan-x310-weekend.md`, run without a dongle (MadHat's USB ports were full).

## Why

To show the watermark's two receiver measurements, sample rate error and tune error, on receivers other than the consumer
dongles: a laboratory SDR with and without its external reference, and a mid-grade SDR on its own crystal.

## Setup

- **Source:** MadHat's watermark (SDP0 PPS through 3 dB, SDP1 32 kHz comb through 12 dB, a resistive combiner; pad values
  as marked, Bob's statement) → resistive two-way split W (fitted 03:06Z, stays in) → its test leg → a resistive two-way →
  **X310 BasicRX port A** and **RSPduo Tuner 1 (50 Ω)**. No antenna. Cable lengths not recorded.
- **X310:** BasicRX, antenna A, 6.25 MS/s, 120 ms per capture, started by a hardware-timed command 60 µs before a whole
  second; time set from the GNSSDO+ PPS and checked to be the current second. Clock source external (GNSSDO+ 10 MHz) or
  internal, one block each way: external, internal, external.
- **RSPduo** (serial 1905005D32): single-tuner mode, 2 MS/s, bandwidth 1.536 MHz, IFGR 53 (main run) or 59 (supplementary),
  RFGR 0, AGC off, 9 s per capture by wall clock around the same second. Treated as having no external reference.
- **Tunes:** each receiver at a WWV frequency + 300 kHz: 2.8, 5.3, 10.3, 15.3 MHz. Ten repetitions per tune per block.
- **Reference state:** bbgld LOCKED throughout, steering the PHC from the X20P; applied adj 29,059 to 29,189 ppb. Pins
  SDP0 `2 0`, SDP1 `2 1` at the start and end of every run; the tool cannot arm a pin. So the comb is on the X20P's
  time and the X310's external reference is the GNSSDO+: two GNSS receivers.
- **Estimator:** per capture, the comb's lines at the absolute odd harmonics of 32 kHz, Hann window with its three-point
  interpolation, a weighted robust straight-line fit of apparent frequency against harmonic number. Sample rate error
  ε = 32000/slope − 1 (positive = the receiver's clock runs fast). Tune error = −intercept (frequency set minus frequency
  requested, in the receiver's own clock units). Selftest recovers ε to 0.003 ppm and tune to 0.04 Hz on synthetic combs
  beside a strong carrier, and returns no fit on noise.
- **Raw:** every capture kept, with a sidecar: gt `~/bbg-archive/calibration-paper-sources/wmcap-20261116-sessionC/`
  (4.1 GB, 120 repetitions), `…-sessionC-rsp-lowtunes/` (20 repetitions), `…-sessionC-dccheck/`, `…-dccheck12/`,
  `…-firstlight/` (five single test captures). Each has SHA256SUMS; the reduction is `harmonic_fit.csv` beside the raw.

## Results

| receiver, clock | captures | sample rate error ε | tune error |
|---|---|---|---|
| X310, external reference (two blocks) | 80 | **+0.9 ppb** mean, sd 2.3 ppb per 120 ms capture (range −3 to +15) | −0.005 Hz mean, sd 0.019 Hz |
| X310, internal oscillator | 40 | **−1291 ppb** mean (−1295 at the start of the block to −1288 at its end), sd 3.5 ppb | −0.001 Hz mean, sd 0.022 Hz |
| RSPduo, its own crystal | 75 | **−127 ppb** mean, drifting from −155 to −121 ppb over 20 min | **−0.489 Hz**, sd 0.0015 Hz, the same at all four tunes |

Per tune (median over ten captures), main run:

| receiver, block | 2.5 MHz | 5 MHz | 10 MHz | 15 MHz |
|---|---|---|---|---|
| X310 external, block 0: ε ppb / tune Hz | +1.2 / −0.007 | +1.3 / −0.013 | +1.3 / +0.013 | +0.9 / −0.010 |
| X310 internal, block 1 | −1294.7 / −0.007 | −1292.2 / −0.016 | −1289.7 / +0.016 | −1287.8 / +0.010 |
| X310 external, block 2 | +0.6 / −0.007 | +0.9 / −0.012 | +1.1 / +0.011 | +1.0 / −0.008 |
| RSPduo, block 0 | −148.0 / −0.488 | −131.0 / −0.488 | −124.2 / −0.490 | −121.5 / −0.491 |
| RSPduo, block 1 | −120.9 / −0.488 | −122.0 / −0.488 | −120.8 / −0.489 | −121.0 / −0.488 (5 captures) |

What they say:
1. **With its external reference, the X310's sample rate error is zero to a part per billion**, and the comb says so:
   +0.9 ppb with 2.3 ppb of scatter in a 120 ms capture. That is two GNSS-disciplined clocks (the PHC on the X20P, the X310
   on the GNSSDO+) agreeing in frequency, plus the PHC servo's short-term wander; it is not a statement about either alone.
2. **Free-running, the same receiver is 1.29 ppm slow, and the comb measures it to a few ppb per capture.** The value
   drifts by 7 ppb over the eight-minute block (warming). September's figure for this oscillator was +1.35 ppm on absolute
   frequencies, which is the same error seen from the other side.
3. **The X310's tune error is zero in both states** (|mean| under 0.01 Hz): its digital tuning lands where its driver says
   (LO 0, DSP at the tune), in its own clock's units.
4. **The RSPduo's crystal is 0.12 to 0.16 ppm slow and warms for about ten minutes after it starts streaming.**
5. **The RSPduo has a tune error too: −0.489 Hz, constant to 0.002 Hz across 2.8 to 15.3 MHz and across both gain
   settings.** It is small and it does not depend on the tune over this range, unlike the RTL2832's rounding (0 to
   6.87 Hz, different at each tune). Where it comes from in the RSPduo is not known to us.

## Checks

- **The X310's timestamps:** all 120 captures (and the 28 others) started on the commanded sample: t0 = T − 1 s +
  0.99994 s exactly, 750,000 of 750,000 samples, none lost by the receiver's own timestamps.
- **Clipping, checked at zero frequency** (the lead's request; CLAUDE.md's rule): the X310 tuned to 0 Hz with the same
  wiring reads a peak of 0.66 of full scale, in one spike 63.8 µs after the capture start, and 0.15 of full scale
  everywhere else; clip fraction 0. The spike is the PPS edge (60 µs of lead plus the receive delay, which the 10-30 model
  puts at 3.7 µs at this rate). At 12.5 MS/s the spike's peak is 0.65 to 0.66, so it does not grow with bandwidth and the
  converter is not clipping on it. So the comb sits at 0.15 of full scale and the pulse at 0.66.
- **The RSPduo's level:** its ADC peak was 0.61 at the 2.8 MHz tune and 0.52 at 5.3 MHz with IFGR 53, over its 0.4
  operating envelope; with IFGR 59 (the maximum) 0.55 to 0.57 and 0.27. Its tune error is identical in both (−0.488 Hz) and
  its ε differs only by its warm-up drift, so the two results above do not depend on it. Whether that peak is the pulse,
  as on the X310, was not checked.
- **In the X310's internal block the pulse is NOT in the captures** after the first 46 s: the free-running clock is slow,
  so a start commanded "60 µs before the second" in device time slips later than the true second. The ADC peak drops
  from 0.46 to 0.10 there for that reason. Device time in that block is not GPS time, and the sidecars say so.

## What went wrong, and what it cost

- **The RSPduo's stream stopped at repetition 75 of 120** (15 MHz, internal block, the sixth capture): 196,560 samples,
  then a timeout, and nothing on any later capture. The tool records a failed capture and does not retry, so the last
  45 repetitions have the X310 only. The RSPduo's results above use its 75 clean captures. Cause unknown; a new open
  afterwards worked at once.
- **Its first open after being plugged in streamed nothing** (firmware load, the device re-enumerates). The tool now
  proves the stream at open and re-opens once (747ae03).
- **bbgld's log flush stalled for about 70 s** during that first open; every second was present afterwards and the phase
  stayed within ±8 ns. It did not recur in the later runs.
- **The main run's console log was deleted from MadHat's tmpfs by mistake before it was copied** (Caleb). Nothing in it
  is missing from the sidecars and run.json.
- **SDP2 stray edges:** bbgld's GNSSDO+ PPS monitor reported strays about every six minutes all evening, before and
  during these runs. Of the three X310 opens in the main run, one fell in a minute with strays and two did not, so
  tonight does not show that opening the X310 disturbs that PPS line; the earlier impression (24 strays after three opens
  in one minute at 04:01Z) stands as one instance.
- **MadHat's own comb level changed twice tonight** with the test leg's load (`injector-rf-topology`); it does not enter
  these results, which are frequencies.

## Limits

- One evening, one wiring, HF only (2.8 to 15.3 MHz), no antenna and no carrier: nothing here is a time-of-arrival result.
- The comb's reference and the X310's reference are different GNSS receivers; ε for the locked X310 includes both and
  the PHC servo.
- The RSPduo was warming up; its ε is a 20-minute record of one unit.
- FIGURE 4 (watermark against hardware timestamps on these same X310 samples) needs the timing analysis, which is not
  written yet; the raw for it is here.
