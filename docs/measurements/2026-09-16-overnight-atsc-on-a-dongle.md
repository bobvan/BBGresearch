# Six hours of ATSC on a $25 dongle: 100% availability, and the re-observation cadence

**2026-09-16, 22:50–04:50 local.** 2160 blocks, 2 s every 10 s, **zero failed captures**, on
BBG0 watching WLS-TV ch22 through the directional antenna. The X310 was powered off for the
whole run.

## Conditions

| | |
|---|---|
| receiver | RTL-SDR **BBG0**, R820T tuner, 2.4 MS/s, gain 30 dB, tuned 0.9 MHz above the pilot |
| signal | ch22 WLS-TV, pilot 518.309441 MHz |
| antenna | directional TV antenna, aimed at Willis/Hancock |
| injection | comb at a 30 dB pad, PPS at 3 dB — **neither usable at this frequency**, see below |
| blocks | 2.0 s capture every 10.0 s, 6.00 h, 2160 blocks, **0 failed**, saturation 0.0000% throughout |

**On the gates, stated precisely** *(added 2026-09-20)*: every figure below is over **every block
observed**, with **no cut having removed any block** — the clean-capture and fit requirements
were applied and were vacuous on this run. That is a statement about this night, not about the
gates: the same clean-capture requirement removed **720 of 11,273 blocks** on another overnight
run. A gate that *happened* to remove nothing is not a gate that *could not* remove anything,
and the two are indistinguishable in the usual phrasing ("n = 2160, clean only"). Where a gate
does bite, the fraction belongs beside the result.

**Everything here contains the dongle's own TCXO and it cannot be removed** — *because this run
did not reference it, not because it could not have been.* Every stability figure below is
therefore an **upper bound** on the transmitter's own.

> **CORRECTION 2026-09-17 to the reason, not the result.** This originally said the comb is not
> visible on this receiver at UHF at any gain, citing a −0.12 to −0.18 dB discriminant. That used
> the odd-vs-even control, which is **invalid at high harmonic number** — the comb's spacing is
> 32 kHz not 64, and the even/odd ratio goes as the unbounded |tan(πne)|. Re-measured on-grid
> versus mid-grid at the same 30 dB pad, the comb stands **+15.7 dB at 521 MHz and +13.2 dB at
> 545 MHz at 22.9 dB of tuner gain**. So the calibration *was* available and this run simply did
> not use it. **The ADEV and TDEV figures are unaffected** — they are what an *uncalibrated* node
> sees, which is a real and useful quantity — but a comb-referenced repeat should now separate
> the transmitter from the receiver, which is the measurement this run could not make.

## Availability: the axis surveys leave out

| hour | blocks | fields recovered | median σ | median amplitude |
|---|---|---|---|---|
| 0 | 360 | **100.0%** | 20.1 | 21490 |
| 1 | 360 | **100.0%** | 20.1 | 19466 |
| 2 | 360 | **100.0%** | 20.1 | 19736 |
| 3 | 360 | **100.0%** | 20.2 | 18901 |
| 4 | 360 | **100.0%** | 20.5 | 19137 |
| 5 | 360 | **100.0%** | 20.1 | 16681 |

**Every field sync in six hours, recovered.** Worst single block 98.8% of its slots; no block
below 90%; roughly 179,000 field syncs in total. Best-peak σ ranged 19.1–23.7 with a median of
20.2, and the median moved from **20.10 in the first hour to 20.07 in the last** — stable to
0.03 σ across the night.

This is worth contrasting with the only other availability figure this project has measured:
**NOAA weather radio was usable in 28% of 50 ms blocks, in mean runs of 0.30 s.** ATSC's Field
Sync is continuous by construction, and the measurement says so.

It also holds through real fading: pilot amplitude spanned **7.1 dB** over the night while σ did
not move. The detection has margin.

## Stability, and the warm-up that contaminates it

The hourly breakdown exposes something that would have corrupted the headline number:

| hour | mean offset | within-hour sd |
|---|---|---|
| 0 | −1.3034 ppm | **14.49 ppb** |
| 1 | −1.2763 ppm | 2.90 ppb |
| 2 | −1.2682 ppm | 2.43 ppb |
| 3 | −1.2613 ppm | 1.94 ppb |
| 4 | −1.2557 ppm | 1.63 ppb |
| 5 | −1.2495 ppm | 1.81 ppb |

**The dongle is warming up**, and the first hour is 8× noisier than the last. Total drift across
the run is **+0.082 ppm (42.4 Hz at the pilot)**, monotonic and decelerating — a thermal
settling curve, the same shape seen on the bench's other free-running oscillators.

So the stability is reported twice, and the difference is the warm-up:

| τ (s) | ADEV, all 6 h | ADEV, hours 1–6 | TDEV, all 6 h | **TDEV, hours 1–6** |
|---|---|---|---|---|
| 10 | 2.04e−10 | **1.75e−10** | 1.2 ns | **1.0 ns** |
| 20 | 2.23e−10 | **1.64e−10** | 2.3 ns | 1.6 ns |
| 40 | 3.26e−10 | 1.92e−10 | 7.2 ns | 4.0 ns |
| 80 | 5.50e−10 | 2.65e−10 | 23.2 ns | 11.1 ns |
| 160 | 8.63e−10 | 3.90e−10 | 69.4 ns | 33.6 ns |
| 320 | 1.38e−09 | 6.26e−10 | 230.8 ns | 106.7 ns |
| 640 | 2.38e−09 | 1.02e−09 | 809 ns | 348 ns |
| 1280 | 4.01e−09 | 1.71e−09 | 2510 ns | 1234 ns |
| 2560 | 5.89e−09 | 3.34e−09 | — | — |

**ADEV has a minimum at τ ≈ 20 s (1.64e−10) and rises beyond it** — a flicker floor followed by
random-walk frequency, which is the signature of a good free-running oscillator rather than a
disciplined one. Nothing here is disciplined, so that is the expected shape and it confirms the
measurement is oscillator-limited rather than detection-limited.

**Discard the first hour of any cheap-node measurement**, or accept roughly a factor of two.

## The number a node designer wants

Interpolating the steady-state TDEV:

| hold to | re-observe every |
|---|---|
| 1 ns | ~10 s |
| **10 ns** | **~75 s** |
| 100 ns | ~310 s |

Including the warm-up hour those become ~49 s and ~198 s, which is the cost of not letting the
receiver settle.

For comparison, the UHF pilot measured on the *GPS-referenced X310* needed re-observation about
every 130 s for sub-nanosecond. The dongle needs ~10 s for 1 ns — an order of magnitude more
often, which is the price of an uncalibrated TCXO and exactly the gap a comb would close if it
reached this frequency.

## An internal consistency check worth keeping

Two independent observables are logged per block: the **pilot frequency** and the **symbol
clock**, from the fitted field period. Through the 0.082 ppm thermal drift they track each other
to within **0.016–0.019 ppm**:

| hour | pilot | field period |
|---|---|---|
| 0 | −1.3034 ppm | +1.3192 ppm |
| 5 | −1.2495 ppm | +1.2687 ppm |

Frequency and period move oppositely, as they must, and the residual is 1.5% of the drift. That
is the pilot/symbol-clock coherence measured continuously for six hours rather than in a single
capture — and because both observables drift *together*, the drift is in the receiver, not the
transmitter.

## ⚠ Estimator correction, 2026-09-20 — a constant half-bin bias, and what it does not touch

The frequency estimator used for this run (`pilot_freq`) carried a **constant +0.5 bin
systematic offset**. Verified against tones placed at exact bin centres: it returned
`bin + 0.5000 bin` at every frequency and every fractional position. The fault was in
hand-mapping a zero-padded index back to the original bin scale; it is replaced by parabolic
interpolation on the log-magnitude of the Hanning peak, measured at **≤0.018 Hz worst case over
a bin** against the old **0.572 Hz**.

**What it does not affect: every stability figure in this document.** ADEV, TDEV, the
warm-up transient, the re-observation cadence and the availability statistics are all
differential in time, and a constant offset cancels identically. Nothing above changes.

**What it shifts, negligibly:** the mean fractional offset, quoted as **−1.2691 ppm**. At 2 s
blocks the bin is 0.572 Hz, so half a bin is 0.286 Hz — **0.00055 ppm** at 518.3 MHz. The
corrected value is −1.2697 ppm and no conclusion drawn from it moves.

**Why it survived six hours undetected**, which is the transferable part: *a constant offset is
invisible to every statistic this run computed.* Stability measures differences; availability
counts detections; the coherence check compares two observables that both carried it. It is
only visible against a **known truth**, and the run had none — the comb was not used. It was
found by measuring the estimator's bias against synthesised tones, which is a check that costs
minutes and that I had demanded of a colleague's estimator without applying to my own.

## Limits

- **The arrival-jitter figures are MAD-based and are therefore blind to tails.** Quoted above
  as "143–166 ns across all 2160 blocks", which is a statement that the **cores are consistent**
  and says nothing whatever about outliers: MAD is robust by construction, and corrupting 1% of
  a block's fields to 50 µs moves it by **1.5 ns** while the rms goes to 5.5 µs. That robustness
  is deliberate — MAD entered this project's estimators precisely because the first arrival-time
  estimator was outlier-driven — but it means **no MAD figure anywhere in this record can be
  cited as evidence against a heavy tail.** Tail questions need the per-field residuals, which
  this run does not log. *Raised by the lead 2026-09-16 after I offered exactly this dataset as
  evidence of no tail; the statistic cannot answer it.*
- **Uncalibrated**, so every figure bounds the transmitter rather than measuring it.
- One channel, one antenna, one receiver, one night.
- The two-dongle differential — which would cancel the transmitter and give the true
  receiver-pair floor — is **not** in this run: two dongles capturing simultaneously through
  `librtlsdr` async hang on this host, both opening and allocating and neither returning. The
  method is in `tools/pair_long.py` and wants an attended session, probably on separate USB
  controllers.
