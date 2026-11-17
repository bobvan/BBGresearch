# WWV as external truth, and how to choose a comb frequency that does not collide

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** **The external-truth claim is withdrawn: unverified as WWV; presumed the laboratory carrier** (BBG2, 2026-09-11 after dark, no ticks demonstrated). The comb-frequency collision arithmetic does not depend on what the carrier was and stands. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**2026-09-11, after dark. RTL-SDR "BBG2", direct sampling, WWV 10 MHz.** Every result so far
has been internal: the injector measuring itself, or two of our own receivers compared against
each other. WWV's carrier is cesium-referenced at NIST, so its true frequency is known *a
priori* and owes nothing to this lab.

## The result

| | value |
|---|---|
| **comb-calibrated** | **10 000 000.0012 Hz = +0.0012 Hz (+0.12 ppb)**, sd 8.4 mHz (n=8) |
| uncorrected | +36.224 Hz (+3.62 ppm), sd 62 mHz |
| improvement | **30 000×** |

A $30 dongle whose crystal is 3.6 ppm off and whose DDC mixed nowhere near where it was
asked to, corrected by nothing but an injected comb, measures a carrier generated 1500 km
away against a caesium standard to **0.12 ppb**. The 8.4 mHz scatter is consistent with
ionospheric Doppler on a night-time skywave path, i.e. the receiver is no longer the limit.

## Choosing a comb frequency: an exact rule, and a hardware trap

The question this answers: reference and broadcast signals sit on round frequencies, so how
do we stop the comb landing on them?

**A collision happens exactly when the target is an integer multiple of the comb frequency.**
Even harmonics leak (the duty cycle is not perfectly 50 %), so the effective line spacing is
`f`, not `2f` — every multiple matters, not just the odd ones.

The achievable comb frequencies are far more constrained than they look:

1. The PEROUT **half-period** must be an integer number of nanoseconds.
2. One second must contain a whole number of comb cycles, or the comb's phase walks against
   the PPS and the epoch stops sitting at a fixed offset from the second.

Together: `f = 10⁹/(2H)` with `H` integer, so **every achievable `f` is 2^a·5^b with a ≤ 8**.
A target at `F` is safe only if `F/f` is never an integer. WWV is 10⁷ = 2⁷·5⁷, so safety
requires the comb's 2-exponent to exceed 7 — and since it cannot exceed 8, it must be
**exactly 8**. That leaves 32 kHz (H = 15625 ns), 160 kHz, 800 kHz.

**32 kHz is the recommended standard.** It is realised exactly (measured −0.01 ppm against
GPS) and clears every target we use:

| target | clearance from the nearest 32 kHz harmonic |
|---|---|
| WWV/WWVH 5, 10, 15, 20 MHz | 16.0 kHz |
| AM 720 kHz | 16.0 kHz |
| ATSC ch10 pilot 192.309 MHz | 10.6 kHz |
| WWVB 60 kHz | 4.0 kHz |
| FM 90.9 MHz | 12.0 kHz |

It is also better on its own terms than the 50 kHz we had been using: 64 kHz line spacing
gives *more* lines in a window (34 vs 21 here) and a *larger* 15.625 µs ambiguity for the
pulse to resolve, instead of 10 µs.

### The trap: a wrong comb frequency is invisible in the fit

The first attempt used **64 kHz**, which the collision analysis alone says is fine
(10⁷/64000 = 156.25). It gave WWV as **9 999 360.00 Hz — exactly −640 Hz** — while the comb
line fit residual stayed at **0.3 mHz** and the run-to-run scatter was 9 mHz. A perfect fit
and a precise, badly wrong answer.

The cause: 64 kHz needs a half-period of **7812.5 ns**, which the part cannot express. It
programmed 7812, giving **64004.096 Hz, +64.00 ppm** — and +64 ppm of 10 MHz is 640 Hz.
Measured against the GPS-locked X310:

| requested | half-period | realised | error |
|---|---|---|---|
| 50 kHz | 10000 ns | 50000.0002 Hz | +0.00 ppm |
| 62.5 kHz | 8000 ns | 62500.0040 Hz | +0.06 ppm |
| **64 kHz** | **7812.5 ns** | **64004.0962 Hz** | **+64.00 ppm** |
| 32 kHz | 15625 ns | 31999.9997 Hz | −0.01 ppm |

**An error in the assumed comb frequency is linear in harmonic number, and so is the
baseband position of every line — so it is absorbed completely into the fitted frequency
scale.** The residual cannot see it. Nothing internal to the measurement can: it took an
external reference to expose it, which is precisely the argument for having one.

`phcout` prints the *requested* period and even certifies "integer cycles per second"; it
does not know what the hardware programmed. **Verify a new comb frequency against GPS before
trusting an absolute measurement made with it.**

## Not done: the three-way timing comparison at 10 MHz

Attempted and abandoned for now, for two concrete reasons:

- **The X310 cannot reach 10 MHz cheaply.** With its DDC at zero (so its phase *is* RF phase
  and its GPS arm stays pure) it needs 25 MS/s, which runs alone but overflows whenever the
  RTL streams alongside. A 20 ms record survives, but then the X310's own comb-vs-GPS epoch
  degrades from 2.0 ns to ~680 ns.
- **The injected pulse is much weaker at HF.** A pulse's spectral density falls with
  frequency, and the RTL's stacked edge dropped from 96–130 σ at 1.2 MHz to **7 σ** at
  10 MHz. The pulse is what resolves the comb's ambiguity, so this matters.

Neither is fundamental. The fix for the first is to move the X310's DDC off zero and remove
its LO phase with the comb, exactly as is now done for the RTL. The second argues for more
pulse drive, or for doing absolute-time work on the lower rungs where the pulse is strong —
which is what the ladder already assumes.

**The frequency result above needs none of that** — it is a one-receiver measurement against
an outside standard, and it stands on its own.
