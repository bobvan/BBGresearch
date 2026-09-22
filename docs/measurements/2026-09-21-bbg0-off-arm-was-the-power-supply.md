# A 26 σ "PPS" with the generator off was the power supply — and the real PPS was there all along

**Date:** 2026-09-21, ~18:00–18:30 CDT · RTL-SDR BBG0, direct sampling, 2.4 MS/s,
fc 925 kHz (half-raster), 8 s per arm · **Confidence:** measured, bracketed toggle with
recovery.

## The symptom

A pre-run check reported **26.00 σ on BBG0 with the PPS generator DISARMED**, against a
detector null whose measured maximum is 7.87. Worse, arming the PPS made the score **fall**
to 13.06 — a delta of **−12.94**, which reads as nonsense if the PPS is simply absent.

## Two signal families, opposite parity structure, one capture

The discriminator is the **spectrum of the envelope**, not the height of a folded profile.

| | 1 Hz family | 60 Hz family |
|---|---|---|
| structure | **odd harmonics ~7 dB above even** | **even harmonics ~14 dB above odd** |
| example | 1:33 3:26 5:20 7:24 vs 2:22 4:19 6:16 | 120:30 240:27 360:32 480:30 vs 60:16 180:17 300:14 |
| coherent to | ≥12 Hz | **960 Hz** |
| source | **ours — SDP0** | **not ours — full-wave rectified supply ripple** |

**Odd-only harmonics are the signature of a ~50% duty square wave.** The i210 cannot set
PEROUT duty (`EOPNOTSUPP`), so SDP0 runs at the default 50% — hence odd-dominant.
**Even-dominant harmonics are the signature of full-wave rectification.** The two families
have *opposite* parity structure, which is what makes them separable in one capture.

## The toggle, with recovery

| state | odd | even | **split** |
|---|---|---|---|
| ARMED | 18.1 dB | 11.1 dB | **+7.1** |
| **DISARMED** | 14.3 | 15.3 | **−1.0** |
| RE-ARMED | 17.7 | 10.3 | **+7.4** |

**The odd/even split collapses to zero on disarm and returns on re-arm.** The 60 Hz family
was present and essentially unchanged in all three states.

### Use the SPLIT, not the odd mean

The odd-harmonic mean moved only **3.8 dB** — arguable. The **split moved 8.1 dB**, because
it is *differential*: anything that lifts the whole envelope floor raises odd and even
together and cancels out. Odd-only harmonics are a property of the *waveform*, so their
excess over the evens is a signature a floor change cannot fake. Credit: the lead, for
extracting the better statistic from the same capture.

## Why a 1 s fold cannot survive this

**Every harmonic of 60 Hz is an exact multiple of 1 Hz.** So in a 1-second fold the
*entire* mains family — 60 through 960 Hz, 37.5 dB of coherent energy — sums as
constructively as a pulse train would. A half-second fold does not help: 60 Hz is exactly
30 cycles there too.

**Amplitude in a folded profile cannot separate mains from a PPS.** `prof.max()` discards
the only thing that can. A PPS is one microsecond-wide impulse per fold; mains is sixty
sinusoidal peaks.

## ⚠ "The number moved the wrong way" was evidence of MISATTRIBUTION, not absence

The −12.94 delta has a straightforward explanation once the PPS is known to be arriving:
**its broadband energy lifts the noise floor, which lowers the measured σ of the mains
family the detector had actually locked onto.** (`comb-desense-and-compression`.)

**A detector measuring the wrong thing gets quieter when you add a real signal.** The
anomaly was treated as evidence the PPS was absent; it was evidence the detector was
locked onto something else. That inference is the transferable part of this result.

## What this corrects, and what remains open

The earlier diagnosis — *"the injector's RF output is not reaching either dongle"* — is too
broad. Scoped to what was measured:

- **PPS reaches BBG0 at 925 kHz** — toggled, recovered, measured.
- **BBG1 showed nothing at 10 MHz.** Different dongle *and* different frequency, so this is
  not a clean comparison and does not establish that BBG1's leg is dead.
- **Comb absent on both at 10 MHz.** Also a different frequency. The comb envelope is 1/f
  and there is a pad in the path, so "absent at 10 MHz" and "present at MF" are not in
  conflict.

**So the fault is a leg or a pad, not the whole chain** — a much smaller thing to hunt.

**The open test, and it is cheap:** capture on BBG0 at MF with **SDP1** armed vs disarmed
and run the rival-grid comb check. If the comb is present at MF but absent at 10 MHz, the
fault is frequency-dependent (pad/filter). If absent at both while the PPS is present, it is
the comb leg specifically. Either answer halves the search. It cannot be run while an
AM campaign is live, because arming the comb puts lines every 32 kHz across the AM band.

## Method errors worth keeping

- **First pass scored mains as `max(60,120,180)` and returned "inconclusive"** while the
  family's energy sat in the **6th and 8th** harmonics. An aggregation chosen before
  looking at the data, hiding exactly what it was built to find
  (`aggregation-hides-the-signal`).
- **A 50 Hz "control" is not a control**: 50×k and 60×k coincide at 300, 600 and 900 Hz. A
  clean control needs a base sharing no harmonics with 60 — 37 Hz will do.
