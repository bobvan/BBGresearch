# Injector isolation is a PER-FREQUENCY budget, and that decides the attenuator

Graduated from memory 2026-09-25. Supersedes an earlier 110 dB figure.

## The 110 dB figure was wrong, and wrong in an instructive way

It compared **total broadband power (+10 dBm)** against a **per-line target (−100 dBm)**. Those are not the
same quantity, so the requirement was inflated by the whole ratio between a comb's total power and one of
its lines.

**Evaluated per frequency, against the comb line that actually exists there:**

| frequency | isolation required |
|---|---|
| 100 MHz | **76 dB** |
| 200 MHz | **70 dB** |
| 500 MHz | **46 dB** |

All comfortable for a shield can plus a solid ground plane and a via fence. **The mistake made a routine
shielding problem look impossible.**

## Consequence: no fixed pad works on either leg

Required attenuation **swings ~30 dB from FM to UHF** — the raw line is −52 dBm at 100 MHz but −86 dBm at
500 MHz. That swing is almost exactly a digital step attenuator's range, so **the per-frequency attenuator
is necessary, not a convenience.** A fixed pad chosen for one band is wrong by up to 30 dB in another.

## Board design that follows

A **single 4-layer PCB** rather than the hand-wired box: digital layer under a two-piece can, a solid ground
barrier, the antenna stripline, and a ground layer, with a 3 mm via fence. **The single board removes the
pigtails, which were the weakest shield in the box design.**

One layout trap: the standard 1.6 mm 4-layer stackup from the intended fabricator is **asymmetric**
(≈0.2/1.065/0.2 mm), so the stripline layer is an **offset** stripline dominated by the near plane — it must
be modelled that way rather than as a centred stripline.

## Part facts that carry design consequences

- **PE4312C-Z** step attenuator (QFN-20-EP 4×4, ≈$2.39) — a pin-compatible upgrade to the **obsolete**
  PE4302. **Two of them, one per leg** — comb *and* PPS, because PPS edge energy rolls off with frequency
  the same way the comb's does.
- **VDD operating maximum is 3.3 V**, so the whole board runs at **3.0 V**. A 3.3 V regulator reaches
  ≈3.38 V over tolerance, which is **out of spec** — the nominal value is not the design value.
  ⚠ **CORRECTED 2026-10-07 (Hardy, from the cached datasheet, doclib `pe4312ds`): the PE4312's VDD is 2.3–5.5 V**;
  only its **digital inputs** are limited, to 3.6 V. The 3.0 V board rail therefore rests on a misread limit — and
  the LF parts on that rail need ≥ 4.5 V (OPA1656, ADS8353). See `hardware-record-review.md`. Text above kept as written.
- **Insertion phase is NOT specified in the datasheet**, so the delay-versus-setting table **must be
  measured** on the X310. Mandatory, not optional — an attenuator setting that changes delay silently
  changes every timing measurement made through it.
- Control pins tied high give **31.5 dB at power-up** (all-ones = maximum attenuation). **Fail-safe by
  design: the injector cannot blast the receiver before software configures it.**

## Acceptance testing on a PCB

The bench test "unplug the cable" has no equivalent on a board, so the acceptance test is
**depopulating the tap resistor** instead — which is why the tap footprints are laid out in parallel.

**Leakage testing matters more here than it looks:** in a 150–600 MHz sweep, **27 of 230 lines found were
our own rubidium reference**, not on-air signals. An injector that leaks is indistinguishable from a survey
result.
