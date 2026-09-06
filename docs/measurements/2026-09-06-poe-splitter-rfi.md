# PoE splitter RFI comparison

**2026-09-06.** Three PoE splitters compared for conducted and radiated interference in the
bands this project depends on. An external splitter feeds the clock, and a switching
converter running at 100–500 kHz puts its fundamental and harmonics directly into the LF and
MF bands used for the bootstrap rung — so which splitter is used is a design decision, not a
detail.

## Method

RTL-SDR on a VHF dipole. DC–4.7 MHz by direct sampling in three segments at 31.25 Hz
resolution, 128 averages each, plus two tuner-mode points. Every setting fixed across all
runs: same centre frequencies, same gain, same capture length, no automatic gain anywhere.
Full spectra saved so runs are differenced bin-by-bin rather than compared by eye.

Two metrics are reported because **neither alone is sufficient**: the 20th-percentile noise
floor, and discrete lines relative to the local floor. Splitter C raises no HF *floor* at all
while planting strong HF *lines* — a floor-only comparison would have missed it.

### Controls first

| Run | Purpose |
|---|---|
| baseline | nothing connected, load bank off |
| **baseline2** | **identical repeat — establishes reproducibility** |
| loadbank | bank powered, no splitter |

**Reproducibility is 0.00–0.10 dB on the floor.** That is what makes 0.2 dB differences
meaningful. It also showed that *discrete lines are not reproducible*: one line at 1735 kHz
moved **14.5 dB between two identical runs**, so single-line changes below about 15 dB carry
no information.

The bank powered but unloaded contributed +0.53 dB — *more* than any splitter under load —
so **the loaded-bank run is not a usable reference**, and all figures below are against the
quiet baseline.

## Result

Change in noise floor versus baseline, in dB. Positive is worse.

| Band | control | A | A idle | B | B idle | **C** | C idle |
|---|---|---|---|---|---|---|---|
| LF 60–100 kHz | −0.00 | +0.23 | +0.17 | +0.46 | +0.14 | **+0.87** | +0.13 |
| Switching 100–500 kHz | +0.04 | +0.20 | +0.14 | +0.58 | +0.13 | **+0.87** | +0.12 |
| MF/AM 530–1700 kHz | +0.10 | +0.28 | +0.21 | +0.51 | +0.16 | **+0.82** | +0.15 |
| HF 1.7–4.7 MHz | +0.01 | +0.18 | +0.04 | +0.10 | −0.02 | −0.05 | −0.27 |

**Unloaded, all three are indistinguishable** — +0.12 to +0.21 dB, barely above the 0.10 dB
reproducibility. The entire difference between these parts is **how much switching current
they couple to the output**:

| Load penalty (loaded − idle) | A | B | C |
|---|---|---|---|
| LF | **+0.06** | +0.32 | +0.74 |
| Switching | **+0.06** | +0.45 | +0.75 |
| MF/AM | **+0.07** | +0.35 | +0.67 |

Roughly **1 : 6 : 12**.

## Splitter C carries an identifiable converter

Under load, C produces a family of lines that fit a single fundamental of
**f₀ = 186.59 kHz** to better than 0.4 kHz in 4.7 MHz:

| n | 3 | 4 | 5 | 7 | 16 | 22 | 23 | 24 | 25 |
|---|---|---|---|---|---|---|---|---|---|
| kHz | 559.9 | 746.6 | 933.2 | 1306.5 | 2985.8 | 4104.8 | 4291.4 | 4477.9 | 4664.5 |
| dB over floor, loaded | 20.0 | 20.5 | 19.2 | 19.5 | 22.4 | 19.6 | 20.3 | 16.9 | 16.5 |
| dB over floor, idle | 1.7 | 1.1 | 1.4 | 2.8 | 5.8 | 3.7 | 5.3 | 3.5 | 3.2 |

**Harmonics 3, 4, 5 and 7 fall inside the AM broadcast band.** A discrete line sitting on a
carrier being tracked is worse than a floor rise, because averaging does not remove it.

The whole family **vanishes at idle**, confirming the mechanism is load-current coupling
rather than a free-running converter.

## Conclusion

**Splitter A**, on three independent grounds: lowest floor contribution, a load penalty
5–12× smaller, and no harmonic family at all. Since the clock draws a steady load
continuously, it operates permanently in the condition where A is best and C is worst.

Two things worth keeping in proportion. **In absolute terms all three are fairly good** —
even C adds under 1 dB of floor, comparable to a load bank sitting idle, and none of this
would ruin a measurement on its own. And **enclosure shielding will not fix C**: the emission
leaves on the DC lead as conducted current, not radiated from the case. That is the argument
for common-mode chokes and feedthrough filtering at the enclosure entry regardless of which
splitter is chosen.
