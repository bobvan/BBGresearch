# Results matrix — what each number is, and what it is not

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Index of measured results, 2026-09-11.** Rendered version:
https://claude.ai/code/artifact/0dbddceb-ea3a-4068-8343-cf475487ef12
(the rendered page is a convenience; this file is the record).

## Two kinds of result, deliberately kept apart

The same capture yields both, and they are not interchangeable.

**Frequency (Hz, ppb).** The comb's line frequencies are defined by the PHC, so fitting
`f_true = A + B·f_baseband` recovers the receiver's own frequency scale, and the carrier is
then read against it. Unambiguous. This is what BBG needs to syntonise to a broadcast source.

**Time (ns).** Both receivers measure the *same* carrier's phase at what each believes is the
same instant. If they place that instant at T_A and T_B, then
`(φ_A − φ_B) / 2πf = T_A − T_B`. **The ns figure is an epoch disagreement, not a frequency
uncertainty** — but it is ambiguous modulo one carrier period.

## 01 — Frequency recovery

The X310's scale comes from the M600's GPS-disciplined 10 MHz, traceable without any comb;
it is the reference column. The dongle's scale comes from nothing but the injected comb.

| band / carrier | X310 + GNSS (ref) | X310 + comb/PPS | RTL-SDR + comb/PPS | RTL uncalibrated |
|---|---|---|---|---|
| **MF 720 kHz** (no external truth) | **720001.0959 Hz**, sd 10.9 mHz, n=4 | not measured | **720001.0977 Hz**, sd 5.4 mHz, n=4 — agrees with the X310 to **1.8 mHz (2.5 ppb)** | +7.08 Hz (+9.8 ppm) |
| **HF WWV 10 MHz** (truth: exactly 10 MHz, caesium) | −0.0454 Hz (−4.5 ppb), sd 78.6 mHz, n=4 | not measured | **+0.0012 Hz (+0.12 ppb)**, sd 8.4 mHz, n=8 | +36.224 Hz (+3.62 ppm) |
| **VHF ATSC pilot 192.309440559 MHz** (truth: GNSS-locked TX) | pending — needs WBX | pending — needs WBX | −0.004 … +0.159 Hz over 4 runs, scatter 0.16 Hz (0.8 ppb) | — |

The X310's WWV figure is noisier than the dongle's only because its records were 1 s against
the dongle's 8 s; it is not a capability difference.

## 02 — Epoch agreement (time transfer)

Each technique's estimate of the same GPS second, read out through the shared carrier's
phase, against X310+GNSS. One splitter, simultaneous capture, so transmitter and propagation
are common-mode and cancel. **Mean offsets are fixed calibration constants, not errors; the
scatter is the performance.** Ambiguous modulo the carrier period.

| band / carrier | period | X310 + GNSS | X310 + comb/PPS | RTL-SDR + comb/PPS |
|---|---|---|---|---|
| **MF 720 kHz** | 1388.9 ns | defines zero | **sd 2.0 ns** (offset +3729.4 ns), n=20 | **sd 11.1 ns**, n=20 |
| **HF WWV 10 MHz** | 100.0 ns | defines zero | **sd 2.9 ns** (offset +943.6 ns), n=16 | **sd 12.7 ns**; 4.6 ns after removing single 25 ns comb-cell steps (chance would give 7.2), n=16 |
| **VHF ATSC pilot** | 5.2 ns | pending | pending | pending — but the comb's 8.1 ns epoch jitter **already exceeds the 5.2 ns period**, so the comb alone cannot pick the cycle |

Both offsets are the same physical constant: 23.2 output samples of DDC group delay,
measured independently, predicts 3712 ns at 6.25 MS/s and 928 ns at 25 MS/s.

## 03 — Supporting quantities

Single-receiver diagnostics that set the numbers above; none is a cross-receiver comparison.

| quantity | what it bounds | MF / HF | VHF |
|---|---|---|---|
| comb line fit residual | quality of the recovered frequency scale | 0.2–0.8 mHz over 2.2 MHz (~1e-10) | 10–105 mHz |
| comb epoch jitter | how well the comb carries PHC time across a capture | 4.4 ns (direct sampling, no LO) | 8.1 ns (through the tuner) |
| short-term carrier phase, detrended in-capture | the observable's own noise floor — **not** an absolute timestamp | 10.4 ns @ 720 kHz | 2.39 ns @ 192.3 MHz |
| injected PPS edge (broadband feature) | the coarse channel that picks the comb cell | ±300–600 ns | — |

## 04 — The gap: unambiguous feature timestamps

Every time result above is a **carrier-phase** timestamp, ambiguous modulo one carrier
period. BBG also needs to timestamp **features** — an eLoran zero crossing, the instant WWV's
modulation changes — where the answer must be unambiguous.

That is a different measurement with a different limit: a feature's precision is set by *its
own* bandwidth and SNR, not by the carrier. The only datapoint is the injected PPS at
±300–600 ns, 30–50× worse than carrier phase on the same receiver — which is exactly why the
ambiguity ladder exists.

**To fill it:** timestamp the WWV second tick (its 5 ms 1000 Hz burst) or an eLoran pulse
against X310+GNSS over the same splitter, and report the scatter with no modulo. eLoran is
the more interesting case: its 100 kHz carrier inside the pulse makes it a two-rung problem
in miniature — envelope for the cycle, carrier phase for precision.

### 04a — ATSC PN511 partly fills it (2026-09-13)

The feature/carrier framing above is not quite the right axis: **bandwidth is.** WWV's 5 ms
tick is a ~1 kHz feature and lands in the millisecond class; ATSC's Field Sync PN511 runs at
10.76 Msym/s and lands in the nanosecond class, unambiguous over its whole 47.5 µs. See
[the measurement](measurements/2026-09-13-pn511-atsc-rung.md).

| | detection | notes |
|---|---|---|
| UHF ch22, full 12.5 MS/s | **165/165 fields > 8σ, median 22.8σ, best 33.1σ** | controls 7.0–8.2σ |
| UHF ch24 / ch20 | 28.3σ / 15.9σ | |
| VHF ch10 | **6.4σ = nothing** | no payload at this antenna despite a 22.7 dB pilot |

**It is coherent with the pilot**, so it genuinely lifts the carrier ambiguity: transmitter
clock error appears equally in both observables (ch22 1.6σ, ch24 0.5σ, on channels whose
errors differ 15-fold).

**Bandwidth — corrected 2026-09-13.** The earlier "≥4 MHz, zero below 3 MHz" used a brick-wall
mask and is **retracted**. Tapered, detection degrades gracefully and holds to **2.0 MHz**, so
a single RTL-SDR at 2.4 MS/s reaches 12.0σ on 81 of 82 fields — **this rung does belong in the
RTL-SDR column.** A second dongle adds only ~1.1× and needs no coherent stitching. See
[two-dongle sub-bands](measurements/2026-09-13-two-dongle-subbands.md).

**Arrival-time precision, full bandwidth: 6.40 ns robust (9.14 ns rms), 83 fields on ch22.**
At 41 fields/s that resolves a 5.20 ns VHF pilot cycle in ~0.15 s but needs ~2.7 s for a
1.93 ns UHF cycle. Precision *against bandwidth* is not yet measurable — the digital
narrowing uses a brick-wall mask whose ringing destabilises the peak position, though not its
height, so the bandwidth cliff above rests on detection counts (reproduced over 1 s, 2 s and
4 s captures) rather than on timing.

## 05 — How this extends to VHF

VHF adds **rows, not columns**. When the splitter moves to the WBX:

- **Table 01** gains X310+GNSS and X310+comb entries for the ATSC pilot. Truth already exists
  there, so that row becomes a second external-truth check alongside WWV.
- **Table 02** gains the full VHF triple. Expect the carrier to get better and the ambiguity
  harder — 5.2 ns period against 8.1 ns of comb epoch jitter.
- **A new column may be warranted** if the tuner path needs its DDC LO phase removed by the
  comb as the RTL does. That is a materially different technique from the DDC-at-zero case
  and should not be folded silently into the existing column.
- **Row to watch:** comb epoch jitter through the tuner is the binding constraint at VHF, not
  the observable.
