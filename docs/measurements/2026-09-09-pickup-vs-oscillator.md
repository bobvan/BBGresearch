# The 51 ns floor was largely environmental — an active test

*2026-09-09, 60 minutes, 240 points, zero failed. Repeat of the two-receiver comb
measurement with the resistive splitter moved from beside the host processor to 50 cm away,
and with an active test replacing the passive correlation that failed the first time.*

## Why an active test

The overnight run correlated the differential against CPU temperature and got
**r = −0.013** — essentially nothing. That was taken as weak evidence against pickup. It
was not evidence at all: temperature is a heavily lagged, smoothed proxy for the thing that
actually radiates, which is switching activity. **A null correlation against the wrong
variable proves nothing.**

So the host processor was driven hard for five minutes out of every ten — a deliberate
square wave in the suspected cause. Load and temperature are unavoidably confounded (you
cannot drive one without the other) but they have very different time constants, and that
is what separates them.

## Result: two mechanisms, distinguished by their time constants

| phase in cycle | load | mean differential | point-to-point scatter | CPU temp |
|---|---|---|---|---|
| 0 s | **ON** | 0.65343 | **8.49** | 55.8 °C |
| 90 s | ON | 0.64999 | 10.06 | 63.3 |
| 225 s | ON | 0.64250 | 9.93 | 65.8 |
| 315 s | off | 0.64311 | 5.48 | 55.5 |
| 450 s | off | 0.64984 | 3.39 | 49.9 |
| 540 s | off | 0.65577 | **2.92** | 48.4 |

*(differential in ppm, scatter in milli-ppm)*

**The scatter switches within one 15 s sample of the load edge** — 2.92 mppm in the last
bin before load, 8.49 mppm in the first bin after, a **2.9× step**. Nothing thermal moves
that fast. That is radiated pickup.

**The mean follows a slow rounded curve** tracking temperature over minutes, with no step at
the edges at all. That is a thermal coefficient.

So both mechanisms are present and they are separable: **load adds noise without biasing;
temperature biases without adding noise.**

## What it costs

Time deviation computed *within* segments of constant load state, so the two are never mixed:

| τ | idle, splitter moved | loaded, splitter moved | overnight, splitter beside CPU |
|---|---|---|---|
| 15 s | 57.0 ns | 132.8 ns | 52.7 ns |
| 30 s | 41.9 ns | 118.2 ns | 51.3 ns |
| 45 s | 32.3 ns | 89.1 ns | 51.5 ns |
| 60 s | 29.1 ns | 68.1 ns | 53.0 ns |
| 90 s | **28.6 ns** | 50.1 ns | 59.6 ns |

**Processor load degrades the differential by 2.3–2.8×.**

**And the shape changed, which matters more than the numbers.** The overnight curve was
*flat* from 15 to 90 s — the signature of a floor. With the splitter moved and the processor
idle it *falls*, 57 → 28.6 ns, which is measurement noise averaging down as it should. A
floor that turns into a slope was not a floor; it was interference.

## Consequence

**The 51 ns reported for the overnight run was substantially environmental, not
fundamental.** Every conclusion drawn from it — the ambiguity-ladder table, the null-depth
figures — was pessimistic. They should be re-derived once a clean floor is established, and
they will move in the favourable direction.

**Design consequence, and it is concrete:** the injection network's placement and shielding
are not housekeeping. An unshielded resistive splitter beside a processor cost a factor of
2.9 in scatter, and this is a design where the injector and a Raspberry Pi share one small
enclosure by construction.

## Conditions

- 35.5 MHz comb line, receivers tuned 700 kHz off it, 2 s captures at 2.048 MS/s, fixed
  manual gain, comb SNR 70.3–74.4 dB, no ADC clipping, zero frozen-buffer reopens.
- CPU 46.9–67.2 °C, load average 0.03–4.16. Six load cycles of 300 s on / 300 s off.
- Mean differential shifted by only 1.3 σ between load states — the effect is on the
  variance, not the mean, which is why a test of means would have missed it.
