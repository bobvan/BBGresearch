# Injection level against performance, across receivers and both front-end kinds

**2026-09-12/13, 6.5 hours, 1479 measurements**, fifteen configurations interleaved
throughout so that no gain sees a different slice of the night than any other. The comb was
armed **once** at the start and never re-armed. Metric is the comb's epoch jitter in 5.24 ms
blocks — the quantity the ladder actually depends on.

This is RQ6 (level) and RQ7 (units) from the research agenda, and the subject of the PTTI
abstract.

## Results

| configuration | front end | best gain | median jitter | p25–p75 | comb SNR | lines / span | ADC rms |
|---|---|---|---|---|---|---|---|
| **X310 + WBX-120** | LO mixing | **18 dB** | **0.88 ns** | 0.56–2.46 | 27.8 dB | 176 / 11.2 MHz | **0.0025** |
| RTL-SDR, direct sampling | **no LO** | none available | 6.03 ns | 4.97–6.78 | 46.2 dB | 34 / 2.2 MHz | 0.0199 |
| RTL-SDR, R820T2 tuner | LO mixing | 49 dB | 2810 ns | 2095–3664 | 9.8 dB | 33 / 2.2 MHz | 0.107 |

99 measurements per cell. All three at the same comb, same injector, same splitter.

## The level answer: quieter than expected, and not critical

The WBX gain curve, median jitter: **1.22, 1.08, 1.01, 0.88, 1.00, 2.48, 1.41 ns** at 0, 6,
12, 18, 24, 28, 31.5 dB.

- **The optimum is at 18 dB — and the ADC is at 0.25 % of full scale there.** The instinct to
  fill the converter is wrong; the best operating point leaves ~52 dB of headroom.
- **The optimum is broad.** Everything from 0 to 24 dB lies within 1.4× of the best, so this
  is not a setting that needs trimming in the field.
- **Above 24 dB it degrades sharply** — 2.48 ns at 28 dB, nearly 3× worse — and comb line SNR
  falls with it (28.9 dB at 12 dB gain to 25.3 at 28). That is the compression already seen
  costing 15 dB of desense on a signal 3 MHz away.

So the level rule is: **back off until the converter is nearly empty, then stop worrying.**

## The front-end answer: the kind of front end dominates the level by three orders of magnitude

At **the same frequency, same comb, same injector**, the WBX reaches 0.88 ns while the
RTL-SDR's R820T2 manages 2810 ns — a factor of **3200**. And the dongle's tuner cannot be
rescued by level: across the full 0–49 dB sweep its **comb SNR moves only 9.3 → 9.8 dB** while
its ADC level rises **20×**. It is noise-figure-limited, not level-limited. Fringe coherence
sits at 0.43–0.52, meaning the fringe barely forms at all.

**The R820T2 is not usable for comb work at VHF at any injection level.** That is a much
sharper statement than "the dongle is worse", and it is the kind of result the abstract
should carry.

## Span beats per-line SNR — with a residual that is probably the dongle's own clock

The dongle in direct sampling has **18 dB more per-line SNR** than the WBX and still does
**6.9× worse**. Fringe precision goes as 1/(span · √N · SNR_line), which predicts only a
1.4× advantage for the WBX:

| | span × √N × SNR_line |
|---|---|
| WBX | 11.2 MHz × √176 × 24.5 = 3.65 × 10⁹ |
| RTL direct | 2.2 MHz × √34 × 204 = 2.62 × 10⁹ |

Observed 6.9× against 1.4× predicted. **The missing factor is most likely the dongle's own
free-running TCXO**, which wanders within the 5.24 ms block while the WBX's GPS-locked clock
does not. That would mean the dongle's 6 ns is not comb geometry alone — part of it is its
oscillator, and it would not improve with a wider comb. Worth testing directly by varying the
block length: a geometric limit is flat in block length, an oscillator limit is not.

## Stable across the night

WBX at its optimum, by hour: **0.87, 0.84, 0.92, 0.83, 1.00, 0.83** ns, then 2.39 ns in the
last (partial) hour as the room warmed. So **sub-nanosecond comb epoch held for six hours**,
with a hint that the early morning is worse — consistent with the thermal sensitivity of the
PHC's crystal that RQ5 is still waiting to quantify.

## For the abstract

Three statements this supports:

1. **The optimum injection level sits far below converter full scale, and the optimum is
   broad** — good news for a deployed design, which need not trim anything.
2. **Front-end architecture dominates injection level.** The same comb gives 0.88 ns through
   a proper mixer and 2810 ns through a cheap tuner at the same frequency, and no level
   setting closes that.
3. **Comb span, not comb drive, is the lever.** Widening the comb buys more than driving it
   harder — and driving it harder eventually costs, through compression.
