# The i210 injector, end to end on both receivers

**2026-09-14.** First confirmation that the comb and pulse from a **reworked I210-T1** reach
both receivers. This is the measurement the stock card could not support at all: it exposes
two SDPs, and this needs three — PPS out, comb out, and the GNSS PPS in for `ts2phc`.

## Conditions

| | |
|---|---|
| source | Intel **i210** (`igb`), SDP0 = 1 PPS, SDP1 = 32 kHz comb, SDP2 = GNSS PPS in |
| discipline | `ts2phc` 4.2, `-s generic`, both-edge EXTTS, holding **±1 to ±20 ns** at `s2` |
| PHC | GNSS-locked; frequency correction **−29,170 ppb** |
| injector | 3 dB pad on the PPS path, 30 dB on the comb path |
| X310 | serial F4BF0A, **WBX-120** RF A, RX2, 12.5 MS/s |
| dongle | RTL-SDR, **direct sampling** (no tuner), 2.4 MS/s |

Every number is a **difference between armed and disarmed**. An injected line and an off-air
carrier are indistinguishable in a single capture.

## Results

| receiver | signal | metric | result |
|---|---|---|---|
| X310 @ 40 MHz | **PPS** | fold σ | **41.7 σ**, 20 µs peak width |
| X310 @ 80 MHz | **comb** | odd-vs-even discriminant | **+7.08 dB** (odd +7.35, even +0.27 — see the 2026-09-15 correction: the even figure is a sensitivity floor, not an absence) |
| dongle | **comb** | lines detected | **14 of 14**, median **+25.4 dB** |
| dongle | **PPS** | fold σ, ON − OFF | **+99.7 σ** (106.1 armed, 6.5 disarmed) |

## Two traps, one of them new

**Gain, not frequency, was the lever on the X310 comb.** At the hardcoded 18 dB the comb was
undetectable at 60, 100 and 200 MHz. At 31.5 dB it appeared at 80 MHz immediately. The comb
path carries 30 dB of pad against the PPS path's 3 dB, so the two are not comparable and the
PPS arriving says nothing about whether the comb will.

**`combx310.py` was sampling the frequencies a square wave cannot produce.** Its own comment
said "square wave -> odd harmonics only" and the next line generated multiples of `2*COMB`:

```python
spacing = 2*COMB                      # square wave -> odd harmonics only
lines = np.arange(np.ceil((LO-0.4*RATE)/spacing)*spacing, LO+0.4*RATE, spacing)
```

Odd harmonics of 32 kHz are 32, 96, 160 kHz — spaced 64 kHz apart but **offset from DC by
32 kHz**. Multiples of 64 kHz are the *even* harmonics, which a 50% square suppresses. The
detector was looking exactly at the nulls.

> **It had never returned a positive detection, and nobody noticed.** It was written the same
> day, during the i210 debugging, and every run it had ever made said "no comb" — which was
> also the expected answer while the pins were misconfigured. A detector that has only ever
> said no is indistinguishable from a broken one. This is the **third** instance in two days,
> after the EXTTS listener and the PEROUT nulls.
>
> The fix keeps the even positions as a **built-in control**: odd lines should lift and even
> lines should not. At 80 MHz they read +7.35 dB and +0.27 dB, which is the signature a 50%
> square is *required* to produce — so the detection is self-validating rather than resting on
> an ON/OFF difference that a gain change could fake.

The older `combsee.py` had it right — `np.arange(COMB, 0.45*RATE, 2*COMB)` — so the knowledge
existed in the project and was lost when the newer script was written.

## ⚠ CORRECTED 2026-09-15 — the even-harmonic "control" had no sensitivity

Survey measured the same comb the next day with a within-capture metric and found **even
harmonics present on BOTH receivers, 19–20 dB below the odd ones**. That appears to contradict
the table above, which reports even lines at **+0.27 dB** and calls them absent.

**It does not contradict it. The two agree quantitatively, and the error is mine.**

Work out what a 19.4 dB-down even harmonic should produce in an ON−OFF measurement whose odd
lines only reached +7.35 dB:

| step | value |
|---|---|
| odd ON−OFF = +7.35 dB → line/noise | 10^0.735 − 1 = **4.43** |
| even line at −19.4 dB relative | 4.43 × 10^(−1.94) = **0.0509** |
| predicted even ON−OFF | 10·log₁₀(1.0509) = **+0.22 dB** |
| **measured even ON−OFF** | **+0.27 dB** |

Agreement to 0.05 dB. **The even harmonics were in this data the whole time**, at exactly the
predicted level, and were reported as absent.

### The reasoning error, which is the point worth keeping

The original text called the even positions a **"built-in control"** and said a detection was
"self-validating rather than resting on an ON/OFF difference that a gain change could fake."
That claim is only true if the control has the **sensitivity** to see the thing it is
controlling for. With the odd lines a mere 7 dB above the floor, anything 19 dB below them sat
13 dB *under* the noise and could not have appeared whatever the truth was.

So the control could only ever return "absent". **A control that cannot fail is not a control**
— it is the same defect as the never-validated detectors this document criticises, committed in
the act of criticising them, in the sentence claiming the fix.

**What survives:** the comb detection itself. Odd lines rose 7.35 dB on arming and that is real.
**What does not:** the claim that the even positions validated anything, and the claim that the
even harmonics were absent.

**The rule this earns:** a control needs a stated detection floor. "Even lines did not move"
means nothing until you can say what movement you could have resolved.

### Why the even harmonics exist

Open, with a leading candidate. A 50% square produces none, so either the duty is not 50% or
the path is asymmetric. Duty is the *less* likely of the two: `igb` writes FREQOUT as an exact
half-period, and `PTP_PEROUT_DUTY_CYCLE` is rejected on this part so nothing can perturb it —
yet the ratio implies **~3.4% duty error** (`even/odd = |cos(πd)| ≈ π·δ`), which is far more
than a register-exact half-period should give.

The **injector path** is the better suspect. It is high-passed, so what reaches the receiver is
an impulse at each *edge*; any difference between the rising and falling edge — rate, amplitude,
or the driver's asymmetric source impedance — puts energy on the even harmonics directly,
without the duty cycle being wrong at all. A few percent of edge asymmetry is unremarkable.

Distinguishing them is a scope measurement at the injector, not a spectrum one: **compare the
rise and fall edges of the 32 kHz square at the pad.** Recorded as an open loose end rather than
resolved.

## Comb reach: ~25 dB of excess roll-off by 545 MHz (2026-09-15)

Survey reported the comb undetectable at 545 MHz and flagged it as provisional, since the RF
distribution may have been rewired. A candidate explanation — a directional UHF antenna raising
the noise floor and so depressing an ON−OFF ratio — is **refuted by the absolute levels**:

| FC | OFF floor | comb ON−OFF | odd-vs-even discriminant |
|---|---|---|---|
| 80 MHz | **+13.3 dB** | +5.73 dB | +5.55 dB |
| 545 MHz | **−11.1 dB** | +0.19 dB | −0.07 dB |

The 545 MHz floor is **24 dB LOWER**. The detector is therefore *more* sensitive there, and the
null is not a floor artifact. (The floor is set by antenna and front-end noise; the comb arrives
through the injector. The two are independent, which is what lets this comparison work.)

Inverting for comb power, in the same arbitrary FFT scale at matched gain and rate:

| | |
|---|---|
| 80 MHz: +5.73 dB over floor | line/noise = 10^0.573 − 1 = **2.74** → line ≈ **+17.7 dB** |
| 545 MHz: < +0.19 dB over floor | line/noise < 0.045 → line **< −24.6 dB** |
| **implied roll-off** | **> 42 dB** |
| 1/f envelope of an ideal square over 80 → 545 MHz | 20·log₁₀(545/80) = **16.7 dB** |
| **excess** | **≈ 25 dB** |

So there is a real low-pass between the PEROUT pin and the receiver, beyond the harmonic
envelope. **Cause unresolved**, three candidates and we cannot separate them from here:

1. **The rewired RF distribution** — a splitter was reportedly replaced with an SMA tee, and
   nobody analysing the data knows the current path. Bob is the only one who does.
2. **The i210's SDP edge rate.** The datasheet rates the SDPs at **6 mA** IOL/IOH. A slower edge
   rolls the harmonic envelope off directly, and this is a 2013 1 GbE part.
3. Cabling or connector loss at UHF that was not in the earlier path.

**Candidate 2 matters to the hardware design and is the one to settle first**, because the comb
on the i226 bench was previously measured reaching **1.2 GHz** at 19–61 dB above floor. If the
i210's edges are the limit rather than the wiring, a comb intended to reach ATSC UHF channels
needs a buffer or a faster driver on the board, not just a different pad.

The separation is straightforward once the wiring is known: measure the comb on a path whose
distribution is documented, or put a scope on the pad and measure the edge rate directly —
the same measurement the even-harmonic question needs.

## What this does not show

Nothing here measures *timing*. These are detection and level results only: they establish
that both signals traverse the injector to both receivers on the reworked card. The comb
epoch, the comb-to-pulse offset, and absolute path delay are all untouched, and the X310
figures are single short captures, not a characterisation.
