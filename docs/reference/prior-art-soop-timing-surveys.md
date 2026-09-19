# Prior art: surveying signals of opportunity for timing

**2026-09-19.** Companion to [the common-view lineage](prior-art-lineage.md), which covers time
transfer *methods*. This covers the separate question: **has anyone surveyed what signals are out
there and how good each is for time?**

**The genre exists. A cross-band comparison at carrier-phase precision does not.**

## The closest work

### Winter, Morrison & Sokolova (NTNU / SINTEF), Sensors 24(1):213, Dec 2023

*"Analysis of 5G and LTE Signals for Opportunistic Navigation and Time Holdover."* This is the
same *kind* of study we are doing, executed well, on one signal family:

- over-the-air phase stability measured against a local atomic clock and differentially;
- **modified Allan deviation** against averaging time, so noise type is separated by timescale;
- finding that instability is *"highly variable and dependent on the implementation choices of
  the operator"*, best near **τ ≈ 0.01 s**;
- and a result worth copying the honesty of: the pair with the **worse peak-to-peak** variation
  was **more stable at most timescales** than the visually steadier pair.

**Scope: cellular only.** No broadcast, no LF, no cross-family comparison.

### "Analysis and Evaluation of Broadcast Timing and Monitoring Performance", *Electronics* 15(7):1374

Comparative across broadcast families, and the numbers locate it precisely:

| source | accuracy quoted |
|---|---|
| LF timecode (BPC) | ~**1 ms**, wide coverage |
| FM broadcast time (FMBT) | **sub-ms**, mean deviation < 500 µs over long-term monitoring |
| eLoran | **sub-ms**, high-power dedicated transmitters |
| HDTV (NIST) | **< 10 ps** at τ > 100 s — *co-located nodes*, i.e. a residual noise floor |

> **These are timecode results, not carrier-phase results.** Sub-millisecond is what you get
> decoding a time *message*. Our survey measures **carrier and pilot phase** — ATSC pilots at
> **TDEV 0.275 ns @ 1 s**, FM differential at 13 ns @ 1 s, AM ADEV 3×10⁻⁹–2×10⁻⁸. **Six orders of
> magnitude apart, and a different observable.** The one carrier-phase figure in that table
> (NIST's 10 ps) is a co-located noise floor rather than an operational link.

### Pollastri 2024, *SDR Common View on Generic Signals* (arXiv:2406.13596)

Deliberately **signal-agnostic** — any signal of sufficient bandwidth *"regardless of its content
and modulation"*, reaching tens of ns. **It is the opposite of a survey**: it avoids needing to
know which signals are good. Useful to cite precisely for that contrast.

### Already in our record

Tolman 1967, Boehm 2009, Lombardi 2010/2022, Tarasov 2023, Rosum — all in
[prior-art-lineage](prior-art-lineage.md). All are **methods on a chosen signal**, not surveys of
the choice.

## What is left for us

Not "nobody has surveyed signals of opportunity." The defensible statement is narrower:

> **A cross-band comparative survey of one metro's signals — VHF/UHF television, FM, AM, LF time
> stations, weather radio, aeronautical beacons, cellular — measured with one methodology at
> carrier-phase precision, and reporting which sources share references and which do not.**

Three elements carry it, and each is something the literature above does not do:

1. **Cross-band with one method.** Winter does cellular; *Electronics* compares families at
   timecode accuracy from published specifications rather than one measurement campaign.
2. **Carrier phase, not timecode.** Different observable, ~10⁶ better, and it is the observable
   that makes an ambiguity ladder possible at all.
3. **Reference independence measured, not assumed.** Our repeated finding that co-sited or
   same-operator transmitters do **not** share a reference (six Chicago FM stations, 7 ppm
   spread; ch9/ch10 2.9 ppb apart but independent) is the kind of negative result a methods paper
   has no reason to produce, and it changes what a network can assume.

**And one honest caution:** much of our survey's value is in the *retractions* — the bandwidth
cliff, the AM SNR limit, the pager line, the Hanoi LF result. A survey paper that reports only
the survivors would misrepresent the reliability of the survivors, and a survey paper that
reports the retractions is unusual enough that it needs framing rather than apology.
