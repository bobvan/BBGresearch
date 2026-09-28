# PTTI 2027 abstract — review copy (draft 4 of 2026-09-24, clean)

*For review by friends of Bob. Body ≈ 673 words. Everything below the rule is the abstract as it stands; two optional additions and three notes for reviewers follow it. Draft history and every number's conditions are in the project record.*

---

## Comb-and-pulse injection for absolute timestamping of over-the-air signals with software-defined radios

**Positioning and timing from broadcast signals of opportunity require the time of arrival of
a signal the receiver did not generate, on a receiver with no disciplined timebase of its
own. Our objective was to make that measurement possible on unmodified
software-defined radios, and to establish its accuracy and its limits across receivers of
widely differing grade.** We inject a GNSS-disciplined reference into the radio's antenna
path: an RF harmonic comb — CW lines at exact integer multiples of 32 kHz in that
timebase, usable through UHF — with a one-pulse-per-second marker from the same clock. The comb supplies fine phase and frequency; the pulse resolves the ambiguity cell the
comb alone leaves open.

**Three steps carry the method.** First, the references go into the **antenna
path**, so they traverse the same chain as an arriving signal and **coexist with it in the
same capture** — the reverse of the established arrangement, where the references are the
signal of interest and the radio is the instrument. Second, comb-line frequency is fitted
against harmonic number **as a straight line and the slope alone is used**: the slope gives
the sampling-clock ratio, the intercept absorbs any fixed offset in the path. Correcting a
carrier from absolute line positions instead was worse than not correcting at all — 131 Hz of residual scatter against 22 Hz uncorrected over 6.2 h. Third, **the
generator need not be ideal — and the network combining the references is part of the
generator.** Edge-placement quantisation phase-modulates every harmonic, placing
**deterministic spurs** beside each line which, above a threshold frequency, displace the
strongest line and masquerade as receiver clock error; and combining the references at a
resistive node puts one driver's output stage in the other's signal path, where it is
nonlinear, so its logic state modulates the comb's harmonic structure. We show how to detect
both, that a slope fit is immune where absolute line positions are not, and that the first is
corrected in analysis while the second is removed by architecture.

**Results.** GNSS hardware timestamps against comb-and-pulse timestamps **on identical
samples** from one instrument-grade receiver agree to **2.6–3.3 ns**. A consumer receiver and
an instrument-grade receiver on **one splitter, capturing simultaneously**, agree to
**5.7 ns** on a strong carrier, degrading to 61 and 109 ns as carrier signal-to-noise falls.
Over 8 h on a digital television pilot at 518.3 MHz, corrected frequency reaches an
overlapping Allan deviation of **1.7×10⁻⁹ against 9.2×10⁻⁹** at τ = 7.7×10³ s, crossing below
uncorrected at τ ≈ 2×10³ s: correction *adds* noise at short τ and
removes drift at long τ, so this is a long-τ instrument.

**The same comb measures what limits the method.** As a matched filter within one capture it
resolves group delay across the received band with no external reference, finding **30–65 ns
of variation across 8.75 MHz, repeatable to 1–3 ns**. Two receivers with nothing in common —
one LO-free and unfiltered, one a tuned superheterodyne — return the same variation, placing
it in the RF path, not the radio. It is therefore deterministic and calibratable, cancelling
when signals are compared at equal offsets from the tuned frequency; at an arbitrary offset a
signal carries a bias of that size.

**We conclude that injected comb-and-pulse calibration recovers the absolute arrival time of
an over-the-air signal on receivers that cannot timestamp at all, to a few nanoseconds where
the carrier is strong, and that its accuracy is bounded not by the receiver's grade but by
group delay ahead of it and by carrier signal-to-noise.** The significance is
that this removes the instrument as the obstacle to timing from broadcast signals of
opportunity: VLBI's calibration comb, fibre metrology's coarse/fine ladder and GNSS
metrology's injection-plus-pulse, assembled into a chain that works on receivers providing
no timebase — so the remaining limits belong to the signals and the propagation path, the
quantities such a system should be studying. The receivers used range from a consumer USB
dongle to a USRP X310.


---

## Two optional additions, not yet applied — Bob to accept or strike

**A. Restore the external-truth result (≈ 45 words).** The only claim resting on a reference this laboratory does not own; currently absent.

> Against external truth owing nothing to this laboratory, a comb-calibrated consumer receiver measures the caesium-referenced WWV 10 MHz carrier to **+15 ppb** — four independent arms on two receivers at two tune frequencies agreeing to 2 ppb — against **+3.9 ppm** uncorrected, an improvement of **260×**. An earlier measurement reached +0.12 ppb but its conditions were not recorded and it is not claimed here.

**B. The 22-bit tune-truncation step (≈ 90 words).** A class of error in every direct-sampling SDR measurement of absolute frequency, which the technique exposes and removes.

> Because the comb spans the band, fitting line frequency against harmonic number recovers the receiver's frequency axis as a line, not a scale: the slope is the sampling-clock ratio and the intercept is the offset between the frequency the receiver was asked to tune and the one it used. On a direct-sampling consumer dongle that intercept is a determinate property of the part — the RTL2832 programs its downconverter into a 22-bit register by integer division, so the achieved tune is truncated onto a grid of f_xtal / 2²² (6.87 Hz at 28.8 MHz). We predict it from the requested frequency and the crystal alone and confirm it against the fitted intercept to 2.8 mHz and 0.1 Hz on two units. Left uncorrected it appears as ~150 ppb of apparent clock error at 10.3 MHz, growing as 1/f to 15 ppm at 60 kHz — largest where time signals live.

## Notes for reviewers

1. **Positioning is deliberate:** engineering assembly (VLBI comb, fibre coarse/fine ladder, GNSS injection-plus-pulse), not invention; prior art is cited, not claimed. Cost class is never the lede.
2. **One systematic sits inside the 2.6–3.3 ns headline and is bounded, not measured:** a duty-cycle asymmetry that differs between the pulse driver's two logic states shifts the comb's epoch as a common group delay, bounded ≤ 89 ps (≈ 3 %). The measurement that closes it is cheap and planned.
3. **No number from the injector work of 2026-09-24 onward is quoted** — the edge asymmetry (212 ± 20 ps) needs three stated conditions to be honest and the abstract has no room for them. The call's word limit is not yet known; if it is 300, the ADEV and group-delay paragraphs go first.
