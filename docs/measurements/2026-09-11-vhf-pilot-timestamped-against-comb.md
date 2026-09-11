# A VHF ATSC pilot timestamped against the comb — and where the limit moves

**2026-09-11, RTL-SDR "BBG2", 8VSB pilot on RF channel 10 (192.309440559 MHz), tuner path.**
The AM measurement of the same day established the method; this repeats it on a VHF
observable, which cannot use direct sampling and must therefore go through the R820T2.

## The comb reaches VHF

Before anything else: does the injected comb exist up there? On/off at eleven centre
frequencies, 22 lines in every 2.4 MHz window:

| centre | 5–28 MHz (direct) | 88 | 98 | 108 | 174 | 186 | 192 | 198 | 210 MHz |
|---|---|---|---|---|---|---|---|---|---|
| comb on−off | +38…+44 dB | +10.3 | +24.3 | +25.2 | +31.5 | +30.0 | +26.3 | +20.7 | +13.3 dB |

The comb is present and keyed at every VHF frequency tried, out to 210 MHz. This
**qualifies** the earlier "carries LF+AM rungs but not FM or above" result: that was about
carrying a rung *across two receivers*, a strictly harder test than presence on one, which
is what timestamping against a local PHC requires.

## Result, beside the AM case

| | AM 720 kHz (direct) | VHF 192.3 MHz (tuner) |
|---|---|---|
| broadcast timestamp | 10.4 ns rms, best 7.9 | **2.39 ns rms, best 1.82** |
| comb epoch jitter | 4.4 ns rms | 8.1 ns rms |
| residual rate error | 2.4 ppb | 22.3 ppb |
| comb line fit residual | 0.2–0.8 mHz | 10–105 mHz |
| carrier vs nominal | +1.098 Hz | **−0.004 Hz (−0.02 ppb)** |
| two-rate agreement | +0.0078 ± 0.0059 Hz (1.3 σ) | −0.36 ± 0.34 Hz (1.1 σ) |

**The pilot lands on its nominal frequency.** Across four runs it measured +0.026, +0.115,
+0.159 and −0.004 Hz — scatter about 0.16 Hz (0.8 ppb), consistent with zero offset. That is
a genuine end-to-end check, because this transmitter is GNSS-locked and its true frequency is
therefore known *a priori*: PHC → comb → dongle → pilot closes on an independently known
value. Nothing else in this programme has had an external truth to close against.

## The limit changes bands

At AM the comb epoch (4.4 ns) is better than the observable (10.4 ns), so the **broadcast
signal** is the limit. At VHF that inverts: the observable reaches 2.39 ns while the comb's
epoch jitter is 8.1 ns, so the **comb** is the limit. Going up in frequency bought a 4.4×
better observable and cost 1.8× in epoch transfer, and the binding constraint changed hands.

The consequence for the ambiguity ladder is quantitative and sharp:

| rung | ambiguity | comb epoch jitter | margin |
|---|---|---|---|
| AM 720 kHz | 1389 ns | 4.4 ns | **316×** |
| VHF 192.3 MHz | **5.2 ns** | 8.1 ns | **0.6× — will not resolve** |

**The comb can resolve an AM carrier's cycle directly and cannot resolve a VHF one at all.**
An 8.1 ns epoch against a 5.2 ns period picks the wrong cycle as often as the right one. This
is a direct, measured confirmation that the intermediate rungs in the ladder design are not
optional bookkeeping — the jump from comb to VHF has to be made in stages.

## A hypothesis, tested and refuted

The comb fringe is a delay — a phase *slope* across frequency — and is therefore blind to any
phase common to all lines. A tuner LO error is exactly such a common phase, and it lands in
full on the pilot. That suggested the LO phase should be recoverable from the **argument** of
the fringe phasor at its peak, and subtracting it should sharpen the pilot.

It does not. Correlation between the pilot's phase residual and the comb's common-mode phase
is **r = +0.15**, with per-capture values scattering randomly from −0.59 to +0.52, and applying
the correction makes the residual **0.77× worse** — the signature of injecting noise rather
than removing a shared term. Either the common-mode phase is dominated by its own measurement
noise, or tuner LO phase noise is not what limits the pilot here. Recorded as a negative
result; the reasoning about slope-versus-offset still stands and may matter with a quieter
estimate of the common phase.

## A metric that was wrong, and its correction

Earlier runs reported "comb tracks PHC time to N ns" from the raw scatter of the fringe epoch
about a constant-rate prediction. That figure is dominated by the **linear** part — a leftover
error in the fitted sample rate — which says nothing about epoch quality. Worse, a linear
detrend removes it from the pilot as well, which is why an early test of the comb correction
returned results that were bit-identical with and without it.

Split properly, the honest numbers are **epoch jitter 4.4 ns with a 2.4 ppb rate residual**
(direct sampling) and **8.1 ns with 22.3 ppb** (tuner). The AM writeup's "5.9 ns" was this
same conflated quantity and should be read as the 4.4 ns figure above.

## Status

A VHF broadcast carrier is now timestamped against a GNSS-disciplined PHC on a $30 receiver at
**2.39 ns**, and the measurement closes against an independently known transmitter frequency to
0.8 ppb. The next lever is no longer the observable — it is the comb's epoch transfer through
the tuner, currently 8.1 ns and not good enough to resolve a VHF cycle.
