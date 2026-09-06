# LF loopstick shopping guide

> **Band naming.** This work sits in **LF (30–300 kHz)** — WWVB and MSF at 60 kHz, DCF77 at
> 77.5, eLoran at 100. It is *not* VLF (3–30 kHz), and the AM broadcast band (530–1700 kHz)
> is **MF (300 kHz–3 MHz)**. Earlier drafts of this project said "VLF" loosely; the bands
> above are the correct names.


Buying or winding a ferrite rod antenna for **60–100 kHz** — WWVB, MSF, DCF77 and eLoran —
for an **untuned, transimpedance** front end.

## The short version

| Parameter | Target |
|---|---|
| Rod | MnZn ferrite, 100–200 mm × 10 mm, length/diameter ≥ 10 |
| Inductance | **5–10 mH** — *not* 60 mH |
| Turns | 200–350 on a 100 mm rod |
| Winding | Litz, pie or basket wound in 3–5 sections |
| Accept if | **Self-resonance ≥ 300 kHz**, measured on arrival |
| Quantity | Two matched, mounted orthogonally |

## Why self-resonance is the spec, not sensitivity

The band is narrower than it first appears. WWVB and MSF at 60 kHz, DCF77 at 77.5, eLoran
at 100 — a **1.67:1 span**, which an untuned loop covers without any tuning at all. So
there is nothing to shop for on bandwidth, and sensitivity turns out not to be the
constraint either.

What binds is the winding's parallel resonance with its own self-capacitance. Above it the
coil stops behaving like an inductor, the flat current response through a transimpedance
amplifier collapses, and — the part that matters for timing — group delay goes wild right
where the phase measurement lives.

**Maximum inductance for a self-resonance of 300 kHz:**

| Winding self-capacitance | 10 pF | 15 pF | 20 pF | 50 pF |
|---|---|---|---|---|
| Largest usable L | 28.1 mH | 18.8 mH | 14.1 mH | 5.6 mH |

This **inverts the usual instinct**. A resonant design wants maximum turns, and 60 mH is a
sensible number for one. Untuned, 60 mH would need under 4 pF of winding capacitance to
keep self-resonance at 300 kHz, which is not achievable at that turns count.

The reason you can afford far fewer turns is that at low frequency you are almost always
**externally noise limited** — atmospheric noise arrives with the signal and swamps the
preamplifier. Once there are enough turns for atmospheric noise to dominate, additional
turns buy no signal-to-noise at all and cost self-resonance.

## How many turns

For a 100 × 10 mm rod with a 50 mm winding length:

| μ_eff | 5 mH | 7 mH | 10 mH |
|---|---|---|---|
| 40 | 252 t | 298 t | 356 t |
| 60 | 205 t | 243 t | 291 t |
| 100 | 159 t | 188 t | 225 t |
| 150 | 130 t | 154 t | 184 t |

**Do not shop on the material's headline permeability.** A rod's effective permeability is
set by *demagnetisation* — its length-to-diameter ratio — not by the ferrite's μ_i. A
length/diameter of 10 gives μ_eff of only about 40–70 even with μ_i = 2000 material. That
is the real argument for a longer rod: length buys both μ_eff and capture area.

## The winding pattern is the whole game

Self-capacitance is set by how much voltage sits between physically **adjacent** turns.

- **Multilayer bank winding — avoid.** The outer layer returns alongside the inner one, so
  turn 1 and turn 300 end up side by side with the full winding voltage across a few mils
  of insulation.
- **Sectioned pie or basket winding — do this.** Each of *n* sections holds only 1/n of the
  total voltage, and adjacent turns differ by one turn rather than three hundred.
  Self-capacitance falls roughly as 1/n².

Litz wire helps copper loss, and therefore the coil's own noise contribution, but does
nothing for self-capacitance. Sectioning does.

## Acceptance test

Do this on arrival, before designing anything around the part. It is the number the vendor
did not give you.

**With a vector network analyser:**

1. Connect the winding across port 1, sweep **10 kHz – 2 MHz**.
2. Read S11 as impedance. The **first parallel resonance** is a sharp impedance maximum
   with reactance crossing from inductive to capacitive.
3. That frequency is the self-resonance. **Want ≥ 300 kHz.**
4. Below resonance, read L directly and confirm it is in the 5–10 mH range.

**Without one:** drive the coil from a signal generator through a 10 kΩ series resistor and
watch the voltage across the coil with an oscilloscope. The peak is the self-resonance.
Crude, but it answers the only question you have.

**Measure it mounted.** Nearby metal, the enclosure, and the second rod all shift both L
and self-resonance. A number taken with the coil in free air is not the number it will
operate at.

## What to buy, and what to walk past

**Reasonable starting points**

- **Bare MnZn rods** — 3C90, Fair-Rite 77, TDK/EPCOS N87 class. Sold by length; buy the
  longest that can be mounted. Bare rod plus your own winding is the recommended path.
- **Loopstick blanks** for LF receivers, sold unwound.

**Traps**

- **NiZn ferrite.** An HF/VHF material — wrong for 60–100 kHz. Check the grade.
- **Consumer time-signal receiver antennas.** Cheap and plentiful, but they arrive *tuned*:
  a fixed capacitor across the winding puts resonance at 60 kHz. Strip it. The rods are
  also usually only about 60 mm, which costs both μ_eff and area.
- **AM broadcast loopsticks.** Wrong band. A typical 640 µH AM winding self-resonates near
  1.4 MHz and has roughly a tenth the turns wanted here.
- **Anything specified only by inductance.** Two coils of the same L can differ by 5× in
  self-capacitance, and inductance alone says almost nothing about whether a part will work.

## Buy three rods, not two

Two matched LF rods mounted orthogonally let the receive null be steered in software as
`A·cos θ + B·sin θ`, so local switching noise can be nulled without physically rotating
anything.

The **third rod is a separate AM antenna**, and a cheap 640 µH AM loopstick is right for
it. It has to be separate for three reasons:

1. **Material.** High-μ MnZn optimised for 60–100 kHz is lossy at 1 MHz; AM-grade material
   has lower μ at low frequency. One rod cannot be right for both.
2. **Coupling.** Windings on a shared rod are transformer-coupled, so a calibration comb on
   one chain injects straight into the other — bad when both are doing precision timing.
3. **It would break the nulling.** An AM winding sharing a rod inherits whatever
   orientation the LF null demands, losing independent control of the AM pattern in the
   band whose whole job is surviving a noisy environment.

Do not be tempted by a two-winding AM rod as a two-band solution. That second small winding
is a **link to the mixer** — a low-impedance output tap, typically around 20 µH against a
640 µH main winding. Both are AM-range. It is one band with an output tap, not two bands.

## One design note that outlives the shopping

Take the signal from the winding into a **transimpedance amplifier**, not a high-impedance
buffer, and do not resonate the coil. The virtual ground damps the self-resonance for free,
and loop *current* is flat with frequency where loop voltage is not.

The reason to care is timing rather than amplitude:

| Q | Group delay at 60 kHz | Timing error per 100 ppm drift |
|---|---|---|
| 1 (untuned) | 5.3 µs | 0.5 ns |
| 10 | 53 µs | 5.3 ns |
| 200 (resonated) | 1.06 ms | **106 ns** |

Group delay through a second-order bandpass is 2Q/ω₀, so a fractional resonance shift ε
produces 2Qε radians of phase. A Q of 200 turns ordinary thermal drift in the tuning
components into roughly 106 ns — the entire budget of a rung whose job is a 100 ns
bootstrap. **Untuned is not a compromise here; it is the requirement.**
