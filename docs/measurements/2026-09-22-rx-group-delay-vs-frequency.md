# Receiver group delay DOES vary with frequency — but it is not the receiver

**2026-09-22 · MEASURED · X310 (BasicRX RF B port A, then WBX-120 RF A RX2), comb from
the i210 PHC via the injector, 12.5 MS/s, MadHat.**

## Answer

**Yes, rx delay varies with frequency: 30–65 ns across 8.75 MHz, repeatable to 1–3 ns.**
It is *not* the receiver's electronics and *not* an analysis artifact. It lives in the RF
path that both receivers share.

## Method

Comb-line matched filter (`tools/rxdispersion.py::delay_xcorr`): keep the comb line bins,
flatten their magnitudes, and read the correlation peak. No phase unwrapping anywhere, so
one bad line costs 1/N instead of poisoning every line above it.

Delay is measured **within one capture**, split into sub-bands. That matters more than it
sounds: an unknown capture start adds equally to every delay in that capture, so a
comparison *between* captures carries a nuisance offset spread over a whole comb period
(±7.8 µs at 64 kHz line spacing). Within a capture it cancels exactly.

Controls in `--selftest`: ten positives recover to ≤45 ns including clock-ratio and
off-grid-LO cases; pure noise gives NO FIT; a phase-scrambled comb gives coherence 0.267
against 1.000. The dispersion control injects a true **group** delay slope and recovers
50.0 → 49.9 and −200 → −200.3 ns/MHz. A comb-OFF control on the bench gives no fit.

## Result

Group delay vs RF offset from the tune frequency, referenced within each capture, mean of
3 reps (WBX-120, RX2, 20 dB gain reduction):

| tune | −4.38 | −2.63 | −0.88 | +0.87 | +2.62 | +4.38 MHz | rep sd |
|---|---|---|---|---|---|---|---|
| 30 MHz | +0.0 | +0.3 | −51.0 | −64.7 | −17.2 | −11.8 ns | ≤12.8 ns |
| 35 MHz | +0.0 | +48.9 | +57.2 | +46.3 | +9.7 | +37.6 | ≤3.1 |
| 40 MHz | +0.0 | −32.8 | −14.8 | −2.1 | −6.2 | −12.9 | ≤1.3 |
| 45 MHz | +0.0 | −4.2 | −9.2 | −31.7 | −10.3 | −9.1 | ≤1.0 |
| 50 MHz | +0.0 | +17.4 | +24.2 | +24.1 | +14.0 | −7.3 | ≤2.4 |

The shape changes completely over 5 MHz of tune — rapid structure in RF frequency.

## Why it is not the receiver, and not aliasing

The same shapes appear on **two front ends with nothing in common**, measured on
different ports after the cable was moved:

| | −0.91 | +1.49 | +2.07 | +2.65 | +3.23 | +3.80 | +4.38 | +4.96 MHz |
|---|---|---|---|---|---|---|---|---|
| 30 MHz BasicRX | +0.0 | +12.4 | +26.2 | +35.8 | +43.6 | +47.8 | +52.1 | +53.9 |
| 30 MHz WBX | +0.0 | +21.5 | +40.6 | +51.4 | +56.1 | +57.3 | +57.0 | +54.3 |
| 40 MHz BasicRX | +0.0 | +2.3 | +4.9 | +4.6 | +4.1 | +2.2 | −4.4 | −13.7 |
| 40 MHz WBX | +0.0 | −0.1 | −2.2 | −3.1 | −4.2 | −5.6 | −9.4 | −16.3 |

- **Not ADC aliasing.** BasicRX is unfiltered and 200e6/64000 = 3125 exactly, so lines
  above 100 MHz fold precisely onto the grid and add with a beating phase — a real
  concern, and the reason this check was run. The WBX is tuned and filtered, so it cannot
  fold, and it gives the same answer.
- **Not the receiver electronics.** BasicRX is LO-free and unfiltered; the WBX is a tuned
  superhet. They have essentially nothing in common and agree to a few ns at the endpoints.
- **Not the digital chain.** The DDC works in normalised frequency and would give an
  identical shape at every tune. The shapes differ qualitatively (20 MHz a bowl, 30 MHz a
  rise, 10 MHz a fall).

What remains is the path they share: **injector, resistive combiner, cable, antenna feed.**
Rapid ripple in RF frequency is the signature of a reflection — a delayed copy makes group
delay ripple with period 1/τ_round-trip.

## Open, and the caveat that bounds all of this

**A direct periodicity test was INCONCLUSIVE.** Sweeping tune frequency in 2 MHz steps,
the strongest period came out at 4.00 MHz — exactly the Nyquist limit of that step, which
is an unresolved artifact, not a detection (amplitude 22.6 ns/MHz against an rms of 46.3).
That run also used 0.25 s captures, too short once the antenna was connected. Not repeated.

**"rx" here means the whole chain from comb injection to ADC**, and this measurement does
not separate receiver from cabling. The next step that would: sweep the injector→RF-A path
on the NanoVNA and look for the same ripple, or inject through a short known reference path.

## What it means for BBG

The variation is deterministic and repeatable to 1–3 ns, so it is **calibratable** — it
does not force `rx_j` to be split per band in the network solve, which would cost rank.
Two practical rules follow:

1. Observe every signal at the **same baseband offset and sample rate**, and the
   dispersion cancels rather than needing calibration at all.
2. A 30–65 ns swing across 8.75 MHz is large against the 10 ns gen-1 target, so a signal
   observed at an arbitrary baseband offset carries an uncalibrated bias of that size.

## Incidental, and load-bearing for every comb measurement here

**The comb's line spacing is TWICE the PEROUT frequency.** The i210 forces 50% duty
(`PTP_PEROUT_DUTY_CYCLE` → `EOPNOTSUPP`) and a 50% square wave has only odd harmonics, so
a 32 kHz PEROUT puts lines 64 kHz apart. Analysing on the 32 kHz grid is not merely
wasteful — every even-harmonic window is empty, so its argmax latches onto a neighbouring
line's ±4.46 kHz PM sideband (the SYSTIM 8 ns tick quantisation), and those junk picks drag
the grid fit off the comb. At 32 kHz: grid residual **9737 Hz**, no usable line. At 64 kHz:
**72 lines, residual 0.034 Hz**, fitted 63999.9996 Hz.

That last figure is **−0.007 ppm against the PHC**, the X310 and the comb both being locked
to the same M600 — against −0.035 ppm for the free-running RSPduo.
