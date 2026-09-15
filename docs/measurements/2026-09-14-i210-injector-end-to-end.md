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
| X310 @ 80 MHz | **comb** | odd-vs-even discriminant | **+7.08 dB** (odd +7.35, even +0.27) |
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

## What this does not show

Nothing here measures *timing*. These are detection and level results only: they establish
that both signals traverse the injector to both receivers on the reworked card. The comb
epoch, the comb-to-pulse offset, and absolute path delay are all untouched, and the X310
figures are single short captures, not a characterisation.
