# Three timing methods on one broadcast carrier — the HF/MF arm, closed

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**2026-09-11. X310 + BasicRX and RTL-SDR "BBG2" on a common splitter, simultaneous capture,
720 kHz carrier.** Supersedes the earlier write-up of this experiment, where the
cross-receiver arm stood at ~350 ns and the cause was unknown.

| comparison | mean | scatter (n=20) |
|---|---|---|
| X310 comb+PPS vs X310 GPS (identical samples) | +3729.4 ns | **2.0 ns** |
| **RTL-SDR comb+PPS vs X310 GPS** | −151.8 ns | **11.1 ns** |
| RTL-SDR comb+PPS vs X310 comb+PPS | +285.4 ns | **10.9 ns** |

**A $30 RTL-SDR with no timestamps, no discipline and a −3.5 ppm crystal agrees with a
GPS-disciplined instrumentation SDR, on the same broadcast carrier, to 11 ns rms.** That is
at the gen-1 10 ns target, on the cheapest receiver in the programme.

The X310 offset is not a free parameter: 23.2 output samples of DDC group delay, measured
in an unrelated experiment, predicts 3712 ns at 6.25 MS/s against 3729 measured.

## The cause of the 350 ns, and the fix

**A tuned receiver's DDC mixes to baseband, and that LO's phase is arbitrary on every
capture.** The RTL2832U re-initialises it each time the device is opened, so the baseband
carrier phase carries a random per-capture offset — uniformly distributed over a carrier
period, which is exactly what was measured. The X310's BasicRX has its DDC at zero, so its
phase *is* RF phase and it never showed the effect.

The comb removes it, because every comb line goes through the same LO and so carries the same
offset. The fringe **delay** cannot see it — a delay is a phase *slope* across frequency, and
a phase common to all lines does not change a slope. The **argument of the fringe phasor at
its peak** is precisely that common phase. Subtracting it took the scatter from 347 ns to
154 ns.

The remaining 154 ns was a second-order version of the same thing: the LO phase *advances*
between references. The comb phase was measured at the analysis sub-block start and the
carrier at the epoch; at a 1.2 MHz LO, the ±80 ns spread in the pulse-to-comb offset alone
swings that by 0.1 cycle ≈ 133 ns. Referencing **both to the same sample index**, and then
advancing to the epoch at the carrier's own RF frequency, makes the LO cancel exactly:
154 ns → **11 ns**.

This also corrects an earlier negative result. At VHF the same common-mode phase correction
was tried and reported as refuted (r = +0.15, and 0.77× *worse*). That test asked whether it
reduced scatter **within** one capture — where the LO phase is a constant and contributes
nothing, so subtracting a noisy estimate of it can only hurt. Its real role is **across**
captures and between receivers. The reasoning was right; the test was aimed at the wrong
quantity.

## What was ruled out first, and how

Each of these was tested and eliminated before the real cause was found. Recorded so the next
person does not re-walk them:

- **Edge SNR** — raised from 4 σ to 96–130 σ; scatter unchanged.
- **Fold-period quantisation** — a ±2 ppm search in 41 steps quantises the period to
  0.24 samples per second, smearing a 9-edge stack by ~900 ns. Replaced by the comb-derived
  rate (good to ~1e-9); the code had also been overwriting the good rate with the bad one.
  Real bug, better edges, scatter unchanged.
- **Epoch arithmetic** — self-test: shifting the analysis sub-block by BLK/4 moves the epoch
  by **0.2–3.0 ns**. Sound.
- **Comb-cell hopping** — one 10 µs cell is 7.200 carrier cycles, exactly 1/5 of a period, so
  cell errors would land on a 5-point 277.8 ns lattice. Folding the residuals mod 277.8 gave
  sd 64 ns against 80 ns expected from *pure chance* (uniform over the lattice) — about 1 σ,
  no evidence. Correctly rejected rather than quoted.
- **Hidden sample loss** — the stock `clean` test passes anything under 5000 ppm, which would
  let ~45000 lost samples through a 9 s capture, and a loss between the pulse and the carrier
  window shifts the phase while every within-window check still looks perfect. Tested with
  comb continuity across 12 sub-blocks spanning the capture: **worst step 4–12 ns**. No loss.

## Simultaneity costs both receivers

- The X310 must give up rate: 12.5 MS/s over 220 ms overflows whenever the RTL streams, and
  25 MS/s overflows even alone. The comparison runs at 6.25 MS/s.
- The RTL loses epoch SNR: 74–127 σ standalone (6 s) → 23–57 σ concurrent (4 s), recovered to
  96–130 σ by a 9 s capture.

## WWV, and why 5 MHz is unusable here

Checked on Bob's suggestion. On/off with the comb keyed (48 dB control):

| | comb ON | comb OFF | drop | verdict |
|---|---|---|---|---|
| 5 MHz | 30.6 dB | 17.7 dB | **+12.9 dB** | the injector's own leaked even harmonic |
| 10 MHz | 48.9 dB | 50.9 dB | −2.0 dB | **genuine WWV, ~51 dB** |

Every WWV carrier is an exact multiple of 50 kHz, so with a 50 kHz PEROUT each lands on an
**even** harmonic of the comb — suppressed only as far as the duty cycle is truly 50 %. At
5 MHz that leakage wins; at 10 MHz WWV is strong enough to win by 2 dB. Its +35.8 Hz apparent
offset is just the dongle's −3.6 ppm scale.

**Trap:** tuning the receiver *onto* the carrier puts it at DC, on top of the dongle's own DC
offset spike, which reads as a huge clean peak at exactly the nominal frequency. The first
pass reported 5 MHz at 51 dB "+0.00 Hz from nominal" for precisely that reason. Keep the
carrier off DC.

WWV 10 MHz is worth doing because its frequency is known *a priori* — it would close the
chain against external truth, as the ATSC pilot did at VHF. It needs the X310's DDC moved off
zero (BasicRX at 12.5 MS/s centred at 10 MHz), which is a rework of the X310 path in this
script, so it is the natural next step rather than part of this result.
