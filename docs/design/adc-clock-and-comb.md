# The ADC clock and the calibration comb — measured, not assumed

*Settled 2026-09-08 on real hardware: an i226-LM on a Raspberry Pi 5, both periodic
outputs on a scope against a GPS-disciplined pulse-per-second reference. Everything below
was measured. Two of the numbers we had been carrying were wrong.*

## The scheme

One periodic output from the network controller's hardware clock gives **1 pulse per
second**; a second gives the **ADC conversion clock**, which is also divided down to
produce the calibration comb. One clock source, so the sample grid, the timing reference
and the comb are all rigidly related by construction.

## Result: it works, and it survives the case that mattered

| question | result |
|---|---|
| Periodic output at 500 kHz on a software-defined pin | **yes** — 2000 ns, 50% duty |
| An edge coincident with the pulse-per-second | **yes** |
| Both outputs track the clock when it is **steered** | **yes**, verified against GPS |
| Timestamping an incoming pulse-per-second on another pin | **yes** |
| Free-running crystal offset | **−64 ppb** |
| Frequency-control accuracy | **~12 ppb** |

The steering result is the one that mattered. In service the hardware clock is disciplined
continuously, so a sample clock that ignored frequency adjustments would let the ADC grid
wander against UTC even while the clock was perfectly locked — and it would look fine on a
bench test with a free-running clock. Commanding **+10,000 ppb** produced **+9948 ns/s**
measured against GPS, against +9936 predicted from the crystal's own −64 ppb offset. The
residual is 12 ppb. Watching on the scope, the pulse-per-second raced away from GPS while
**the phase between it and the 500 kHz stayed perfect** — which is exactly the required
behaviour: both outputs ride the same steered counter.

## Correction 1: the clock period must divide one second exactly

The hardware clock programs periods as an **integer number of nanoseconds**, so an edge can
coincide with the pulse-per-second only if the period divides 10⁹. This rules out a number
we had been planning around:

- **450 kHz → 2222.22… ns. Not realisable.** Rounding to 2222 ns gives 450,045.0045 Hz,
  whose phase walks against the second.
- **500 kHz → exactly 2000 ns, 500,000 cycles per second.** Correct.

The realisable options near 500 kSPS are 625, 500, 400, 390.6, 320, 312.5 and 250 kHz.
**500 kHz stands.**

## Correction 2: divide by 20, not 10

> **⚠ SUPERSEDED 2026-10-07 (Hardy; lead agreed): ÷20 is ILLEGAL.** `comb-divider-chain-and-adc-clock.md` shows the
> divider N may contain at most ONE factor of 2, or the comb's sawtooth null lands at adj = 0 (a static, unaveraged
> edge offset). ÷20 = 2²·5 breaks that; ÷10, ÷25, ÷50 are legal. The text below is kept as written.

A 50% square has odd harmonics only, spaced at twice the fundamental. Dividing the 500 kHz
clock by 10 gives a 50 kHz comb whose harmonics are 550, 650, 750, 850 kHz … — *precisely*
the 10 kHz broadcast channel raster. Every line lands on a carrier, where it is both
unusable as a reference and destructive to the measurement.

**Divide by 20 instead.** The comb becomes 25 kHz with lines every 50 kHz, all ending in 25
or 75, so every one sits **exactly 5 kHz from a channel — mid-channel**, the furthest point
from both neighbours' carriers and their sidebands.

| divider | comb | lines in the band | usable, 10 kHz raster | usable, 9 kHz raster |
|---|---|---|---|---|
| ÷10 | 50 kHz | 12 | **0** | 5 |
| **÷20** | **25 kHz** | **24** | **24** | 11 |

Twice the lines, all of them clear, same clock, same alignment. Implement the division as
÷5 then ÷4 (or ÷10 then ÷2) so the final stage is symmetric: the comb is then exactly 50%
regardless of what the periodic output's own duty cycle does.

### But make the divider switchable ÷10/÷20

Halving the comb frequency doubles the harmonic number, and amplitude goes as 1/n, so ÷20
costs a flat **6 dB per line at every frequency**:

| | ÷10 | ÷20 |
|---|---|---|
| 1 MHz | −26.0 dBc | −32.0 dBc |
| 100 MHz | −66.2 | −72.2 |
| 200 MHz | −72.6 | −78.6 |
| 600 MHz | −87.5 | −93.5 |

The value of the extra lines is wildly asymmetric. A television channel is 6 MHz wide, so
÷10 already gives sixty comb lines per channel and ÷20 gives a hundred and twenty — both
absurd overkill, and up there the 6 dB is pure loss. An AM channel is 10 kHz wide, so the
comb spacing is *larger* than the channel spacing and there is roughly one line per five to
ten channels; there, which frequencies they land on is everything.

So: **÷20 for the low bands, ÷10 for VHF/UHF, selected by a control line.** One flip-flop
tap and one GPIO — free at design time and impossible to retrofit.

### Spend the effort on the edge, not the divider

At 700 MHz a 1 ns edge costs 8.7 dB of rolloff; a 0.3 ns edge costs 0.6 dB. **That 8 dB is
worth more than the entire divider decision**, and the UHF end is marginal either way, so a
fast edge buffer after the divider earns its place before any further argument about
division ratios.

## Correction 3: the fourth software-defined pin does exist

An earlier reading of the controller's documentation concluded that only three of the four
software-defined pins were bonded out, and that the fourth existed in registers only. **That
is wrong** — the fourth pin drove a clean 500 kHz square. It does not change the choice of
controller for the production board, which rests mainly on the signed-firmware-image
problem, but it removes one of the supporting arguments.

## Phase convention

The pulse-per-second's **rising** edge coincides with a **falling** edge of the 500 kHz. The
design needs a *deterministic* relationship, not a rising-edge one: the conversion edges
then sit at the second boundary ±1000 ns, a fixed offset accounted for once in the
sample-time arithmetic. Polarity is cosmetic; stability is what matters, and stability was
confirmed under steering.

## Three operational traps, all of which cost time today

1. **Periodic-output start times are in the hardware clock's own timescale, not UTC.** The
   clock had not been disciplined and was reading a 2106 date, so a start time two seconds
   in the future by UTC was decades in the past by the clock. The outputs stayed dark and
   nothing reported an error. Read the clock first, always.
2. **The controller can wedge into returning all-ones on every register read.** After
   thirteen days of uptime, every read came back 0xFFFFFFFF — the clock reported a time of
   4294967295.4294967295 — with a kernel trace in the driver's watchdog. **Reloading the
   driver did not recover it**; the probe then failed outright. It took a PCIe **remove and
   rescan**. The failure is silent: the driver keeps running and the clock keeps answering,
   and every value is wrong. **A production unit needs a watchdog that detects the all-ones
   signature and performs that recovery**, because nothing else will notice.
3. **The `phc_ctl` utility cannot take a negative argument** — it parses it as an option,
   prints its usage, and exits without adjusting anything. Advance by the positive
   complement instead.

## Still open

- Behaviour over hours rather than minutes, including how often the wedge in trap 2 recurs.
- The production controller is a different part on a different driver, so the periodic-output
  behaviour should be re-confirmed once that board exists. A positive result here does not
  fully transfer; a negative one would have been decisive.
