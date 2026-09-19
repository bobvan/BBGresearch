# PTTI abstract — draft 2 (2026-09-18)

**Positioning** (`ptti-paper-positioning`): lead with the technique; novelty is the
*combination* of comb and pulse; accuracy across a range of SDR grade is a result and
belongs in the body with numbers; consumer-grade hardware working is a flat closing note,
never the lede. The audience is not value-shopping.

**The comb is described as idealised** (Bob, 2026-09-18): lines at exact integer multiples
of the comb frequency, no generator artefacts. Our generator's sidebands are **one sentence
of aside** — that we used an imperfect generator, characterised its artefacts and worked
around them — with the detail reserved for the full paper. The technique is not the
generator we happened to build it with.

---

## Calibrated comb-and-pulse injection for phase timestamping and frequency recovery in software-defined radios

We describe a receiver-calibration technique in which a GNSS-disciplined reference is
injected directly into a software-defined radio's antenna path, and report its accuracy
across receivers of differing grade. The injected signal combines two components: an RF
harmonic comb — a dense set of CW lines at exact integer multiples of 32 kHz in the
disciplined timebase, usable through UHF — and a one-pulse-per-second marker derived from
the same clock. The comb supplies fine phase and frequency; the pulse resolves the
ambiguity cell the comb alone leaves open. Prior work has used combs and pulses separately
for receiver calibration; combining them is, to our knowledge, new, and is what makes
unambiguous absolute timestamping possible on a receiver that provides no disciplined
timebase of its own.

Because injected reference and received signal traverse the same tuner, mixer and sampler,
measuring the comb in a given capture determines the receiver's instantaneous
frequency-scale error, which is then divided out of any signal in that same capture.
Fitting measured comb-line frequency against harmonic number as a straight line separates
two effects that any single-line measurement conflates: the slope yields the sampling-clock
ratio, while the intercept absorbs any fixed frequency offset in the path. **The distinction
is not cosmetic — correcting a carrier from absolute line positions rather than from the
slope was worse than not correcting it at all, 131 Hz of residual scatter against 22 Hz
uncorrected over 6.2 h.** Our own comb generator proved imperfect, placing deterministic
sidebands on every harmonic; the slope was immune to them where absolute positions were not.
We characterise those sidebands, and the conditions under which they may be neglected, in
the full paper.

Accuracy was established across instrument grades under conditions that isolate the method.
Comparing GNSS hardware timestamps against comb-and-pulse timestamps **on identical samples**
from one instrument-grade receiver gives agreement of **2.6–3.3 ns**; a consumer receiver and
an instrument-grade receiver on **one splitter, capturing simultaneously**, agree to
**5.7 ns** on a strong carrier, degrading to 61 and 109 ns as carrier signal-to-noise falls —
the method requires a strong carrier and is not a low-frequency technique. Against external
truth owing nothing to this laboratory, a comb-calibrated consumer receiver measures the
caesium-referenced WWV 10 MHz carrier to **+0.12 ppb**, against +3.6 ppm uncorrected.

Over an 8 h observation of a terrestrial digital television pilot carrier at 518.3 MHz, the
corrected frequency shows an overlapping Allan deviation crossing below the uncorrected
value at τ ≈ 2×10³ s and reaching 1.7×10⁻⁹ against 9.2×10⁻⁹ at τ = 7.7×10³ s. **The
crossover is set by the ratio of the comb measurement's own noise (2.9×10⁻⁸ per block) to
the receiver oscillator's short-term stability (2.5×10⁻⁹): correction necessarily *adds*
noise until the oscillator has drifted further than the comb can resolve, so the method is a
long-τ instrument and short-τ comparisons misrepresent it.** Injection level is a two-sided
constraint — the comb carries a broadband pedestal 19–25 dB below its own lines, which at
full drive cost the weaker of two channels its data-field recovery entirely, while 30 dB of
attenuation rendered the comb unusable; an intermediate 13 dB satisfied both.

The receivers used range from a consumer USB dongle to a USRP X310.

---

## Notes on this draft

**Changes from draft 1, all Survey's review:**

- **The optical-comb negation is gone.** The appositive that follows ("a dense set of CW
  lines at exact integer multiples of 32 kHz") already disambiguates completely, and opening
  on what the contribution is *not* spends the reader's first attention badly.
- **Bob's items 3 and 4 were collapsed into one sentence and are now split.** The
  range-across-grades is a *result* and sits in the body with numbers; the consumer-grade
  remark is one flat specific line at the end. Draft 1 had the only appearance of the range
  claim inside an apologetic "we note in closing that…", which simultaneously buried the
  result and inflated the aside.
- **The range claim is now cited rather than gestured at.** Survey pointed out I already had
  the measurements — `three-way-timing-comparison`, `overnight-multifrequency-run`,
  `wwv-external-truth` — and had lost track of them.
- **PN511 is dropped entirely.** Availability is Survey's result and belongs in their
  abstract; I have no comb-referenced arrival time of my own, so claiming it here would put
  the same number in two papers and invite a reviewer to ask which owns it.

**Retracted from draft 2, 2026-09-18:** the "fixed local-oscillator offset ≈ −14.8 kHz that
the driver does not report", and the 28 ppm that went with it. That figure was **our own
comb's artefact**, not a receiver property — see
`2026-09-18-comb-phase-modulation-4.4kHz.md`. The *measured* consequence it illustrated
survives untouched (131 Hz against 22 Hz), because that comparison is between two ways of
fitting and does not depend on what caused the contamination. Only the attribution changed,
and the passage is now stronger for it: the artefact is evidence that the slope is robust.

**Checked against the artefact, 2026-09-18** — the displacement is `k·f_m` with
`k = round(f/125 MHz)`, so it is identically absent below 62.5 MHz and cancels wherever the
slope alone is used:
- **WWV 10 MHz, +0.12 ppb** — k = 0. Unaffected.
- **8 h ADEV at 518.3 MHz** — the correction divides by the slope-derived ratio, and all
  comb lines are displaced together so the spacing is untouched. Unaffected.
- **2.6–3.3 ns and 5.7 ns cross-receiver agreements** — same comb through one splitter,
  common-mode. Unaffected.

**Standing rule:** the idealised-comb framing is safe for describing the technique. It is
**not** a licence to quote any number taken above 62.5 MHz that used absolute line positions
rather than the slope. None currently does.

**What this abstract still cannot claim:**

- **The two-receiver calibration floor.** The cross-transmitter differential came out
  *better* than the two-receiver one (2.449×10⁻⁹ against 5.994×10⁻⁹), which is backwards;
  the cross-transmitter figure sits below either arm, and independent arms cannot do that.
  Survey's leading hypothesis is that ch22 and ch19 are **co-sited** Chicago full-power
  transmitters, so their propagation path is largely common-mode and cancels in a
  cross-transmitter differential while being absent from a two-receiver one. That fits the
  asymmetry where the other candidates do not, and it is testable with a non-co-sited pair.
- **The 8 h ADEV curve is single-grade.** It is consumer hardware; the cross-grade agreement
  is established separately. The abstract says so rather than implying one curve covers both.
