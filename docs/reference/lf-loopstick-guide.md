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
| Quantity | Two matched, mounted orthogonally (four only for a gradiometer — see below) |
| E-field rejection | Balanced winding into a differential front end, or a **gapped** electrostatic screen |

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

## Rejecting the E-field, and the differential-pair trick

A ferrite rod is sold as an H-field antenna, and its wanted response is magnetic. But the
winding also has stray capacitance to everything around it, so it responds to the **electric**
field as well — the "antenna effect." At LF that matters more than it sounds, because
**E-field coupling is the dominant path for local man-made noise**: switching supplies, LED
drivers, powerline networking, and — in an integrated instrument — the noise generated inside
its own enclosure, a few centimetres away and squarely in the near field where the E-field
term is large.

The two responses have different symmetry, which is what makes them separable:

| | H-field (wanted) | E-field (antenna effect) |
|---|---|---|
| Appears as | **Differential** — an EMF driven around the loop | **Common mode** — the whole winding rising and falling against ground through its strays |
| Reverses if the winding sense is reversed | Yes | No |

So anything that responds only to the differential component keeps the signal and discards
the interference. There are two practical ways to build that.

**1. A bifilar pair on ONE rod, into a differential front end.** Wind two wires together as
a pair, take the **junction between them as the reference** and the two outer ends to the two
inputs. The magnetic EMFs add across the outer pair; the capacitively coupled voltage appears
equally on both and is rejected as common mode.

The physical symmetry is the whole point, and it is why the pair belongs on **one rod rather
than spread across two**. Two windings interleaved on the same rod share a position, a
temperature and a stray-capacitance environment; two rods 45 mm apart do not. Since the
achieved rejection is limited by how well the two halves' strays match — not by the
amplifier — putting the pair where the symmetry is best is what makes the number good.
Expect **30–40 dB** in practice, against the 60–80 dB an op-amp datasheet quotes for CMRR at
100 kHz.

**2. An electrostatic screen.** A conductive sleeve around the winding, grounded at one
point, shunts the E-field before it reaches the coil. **It must be gapped along its length.**
An unbroken conductive tube around a ferrite rod is a shorted turn: it will kill the
inductance and add loss, and it will do so quietly enough that the fault looks like a bad rod.

The two approaches are not exclusive; a screened balanced pair is better than either.

**This has to be reconciled with the transimpedance front end** this guide insists on
elsewhere, since a transimpedance amplifier is a single-ended virtual ground and "differential
input" sounds like the opposite. It is not: build it as **two transimpedance amplifiers, one
per outer end, sharing a reference**, and subtract afterwards. Both winding ends still sit at
a virtual ground, so the self-resonance stays damped and the response stays flat in loop
*current* — the whole reason for the topology — while the common-mode capacitive current
enters both amplifiers equally and cancels in the subtraction. Nothing about the untuned
argument is given up.

### Winding a bifilar pair on a rod, and why all four leads come out at the centre

A bifilar pair wound in one operation naturally gives **four leads, two at each end** — which
is what you get on a toroid and what anyone who has wound one expects. A commercial LF
antenna instead brings **all four out at the middle of the coil**. That is not a different
winding; it is the same winding with the two outer leads **returned along the rod**, under or
beside the coil, to emerge at the centre.

**The return costs nothing electrically.** A conductor running *parallel to the rod axis*
encloses no axial flux, and axial flux is the entire signal. The return lead therefore adds
no pickup of its own. Mechanically it runs in the clearance between the coil former and the
rod, or in a groove moulded into the former.

**It is worth the trouble because lead dress is part of the balance.** The rejection above is
limited by how well the two halves' stray capacitances match. Two leads of unequal length,
dressed differently, inject exactly the imbalance the trim exists to remove — and they do it
in a way that drifts with handling and temperature. Four short, identical leads leaving from
one point make the imbalance small enough that a trim has the range to finish the job. In a
four-rod frame with the board in the middle there is a second, duller reason: the centre of
each rod is the closest point to the PCB, so centre exit gives the shortest and most
repeatable lead dress on all four rods at once.

**Do not get the same result by folding the winding back over itself.** Winding out from the
centre to one end and then back over the top does put both ends at the centre — and puts turn
1 physically adjacent to turn 2N, with the full winding voltage between them. That is the
multilayer bank winding this guide rejects, and it wrecks the self-resonance that is the
headline spec. Return the leads as *leads*, not as turns.

### What the pairing does and does not buy here

A second rod on the same axis, series-aiding, doubles the induced voltage — **+6 dB of
signal, +3 dB of signal-to-noise** — *but only if the receiver is limited by its own preamp
noise.* At LF that is usually not the case, and this guide already relies on the opposite: once
there are enough turns for atmospheric noise to dominate, more capture area buys no
signal-to-noise at all.

Which regime applies is decided by rod length, and this is worth working through because it
explains a design seen in the wild:

| | Miniature receiver, 8 × 50 mm rod | This guide's target, 10 × 150 mm rod |
|---|---|---|
| Length / diameter | 6.25 | 15 |
| μ_eff (shape-limited) | **≈ 18** | **≈ 60** |
| Induced EMF at 100 µV/m, 200 turns | ≈ 38 nV | ≈ 130 nV |
| Preamp noise, 30 kHz band, 1–2 nV/√Hz | 173–346 nV | 173–346 nV |
| Limited by | **its own preamp** | atmospheric noise |
| Gains SNR from a second rod | **Yes, +3 dB** | **No** |

A commercial eLoran receiver built around a 55 mm antenna has capped its own rod length, so
its μ_eff is shape-limited to roughly 18 no matter how good the ferrite is, and it lands
below the preamp noise floor even before processing gain. Pairing rods is how it buys back
the aperture it gave up to the form factor. **That constraint is not shared by an instrument
with room for a 150–200 mm rod**, where one long rod beats several short ones by about 14 dB
on μ_eff alone, at a quarter of the amplifier count.

**So copy the balance, not the aperture.** The E-field rejection is worth having in any
enclosure that contains its own switching supplies. The extra 6 dB is a miniaturisation fix
for a problem a full-size rod does not have.

### Two separated rods on one axis are a gradiometer

Aperture is the obvious reason for a second rod on an axis, and for a full-size rod it is
worth nothing (above). The **separation** buys something a single longer rod cannot, and it
is the better argument.

A near-field magnetic source falls as 1/d³, so across a baseline *b* the fractional field
difference is roughly 3b/d. A distant transmitter has no gradient at all. For a 45 mm
baseline:

| source | fractional difference | relative to the pair's sum |
|---|---|---|
| a switching supply 0.3 m away, inside the same enclosure | 0.45 | **−6.9 dB** |
| an interferer at 1 m | 0.135 | −17.4 dB |
| an interferer at 10 m | 0.0135 | −37.4 dB |
| a transmitter at 220 km | 6.1 × 10⁻⁷ | −124 dB |

So the **sum** of the pair is the signal at 2×, and the **difference** is local noise with the
wanted signal 124 dB down — a near-pure noise reference. Scale the difference and subtract it
from the sum and local interference cancels without touching the signal.

**The null depth is set entirely by how well the two channels match**, which is why a design
that does this carries per-unit trims:

| rod-to-rod match | null depth | |
|---|---|---|
| 15% | 16.5 dB | untrimmed worst case: μ_eff and turns tolerance |
| 5% | 26.0 dB | untrimmed, matched-batch rods |
| **1%** | **40.0 dB** | trimmed at final test |
| 0.3% | 50.5 dB | trimmed, and stable over temperature |

**An untrimmed pair is not a gradiometer.** It gains aperture and rejects nothing much. The
trims are not polish; they are the feature.

### Choosing a configuration — what each one actually buys

Aperture is the axis on which this decision is usually argued, and for a full-size rod it is
the one that matters least: a second rod is always +6 dB of signal *voltage*, but that only
becomes signal-to-noise if the receiver is limited by its own preamplifier. A 150 mm rod is
limited by atmospheric noise instead, and local man-made noise arrives through the same
aperture as the signal, so it scales too.

| | 2 rods, single winding | 2 rods + gapped screen | 4 rods, single winding | 4 rods bifilar + trims |
|---|---|---|---|---|
| receiver channels | 2 | 2 | 4, or 2 with a fixed hardware sum | 2 with hardware combining |
| transimpedance amps | 2 | 2 | 4 | 8 |
| aperture, as SNR | baseline | baseline | **+0 dB** | **+0 dB** |
| E-field rejection | none | **30–40 dB** | none | **30–40 dB** |
| steerable azimuth null | yes | yes | yes | yes |
| near-field gradiometer null | no | no | 16–26 dB | **40 dB** |
| per-unit calibration | none | none | none | 8 trims + a fixture |

Three things fall out of that table:

1. **Aperture is not a reason to fit four rods** unless the rods are small enough to be
   preamp-limited. That is a miniaturisation problem, not a general one.
2. **E-field rejection does not require the bifilar winding.** A gapped electrostatic screen
   over a single winding delivers the same 30–40 dB for the price of a mechanical part rather
   than twice the amplifier count. The screen is not free — it adds capacitance to ground,
   which at 7 mH and 100 kHz shunts something like 8% of the signal current — but a
   transimpedance front end holds the winding at a virtual ground, so that capacitance
   loads the input rather than resonating with it.
3. **The gradiometer is the only thing that genuinely needs four rods**, and it needs the
   trims too, or it delivers 16–26 dB instead of 40.

**For a first version, two rods with a gapped screen is the defensible choice.** It keeps the
steerable azimuth null, buys the E-field rejection that matters against nearby switching
supplies, and costs two amplifiers and no calibration step. What it gives up is the ability to
reject a near-field interferer that happens to share a bearing with a wanted transmitter —
the one case the azimuth null cannot handle, because nulling that direction nulls the signal
with it. Attack that at the source instead: shield the switching supply, filter the DC entry,
and place the noisy assembly where its bearing is least costly. Those are cheaper than a
second pair of rods and they help every band, not just this one.

### The channel-count cost

Pairing in **hardware** — two rods series-aiding into one differential front end — keeps one
receiver channel per axis, so a two-axis installation still needs only two channels. That is
what fits a dual simultaneous-sampling converter.

Pairing in **software** — digitising all four rods separately and combining numerically —
would extend the existing null-steering scheme from `A·cos θ + B·sin θ` to a four-element
combination, and would additionally make the *difference* between paired rods available as a
near-field noise reference. It costs **four channels rather than two**, which is a second
converter. Worth knowing the option exists; not worth the part unless a measurement shows the
hardware pair leaves rejection on the table.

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
anything. That nulling works on the *magnetic* response and against a noise source in a
particular direction; it is not a substitute for the E-field rejection above, which works
against near-field capacitive coupling from any direction. Both are wanted.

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
