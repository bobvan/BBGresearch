# Choosing the fixed pads ahead of the digital step attenuators

*2026-09-11. The injector board carries a PE4312 DSA (0–31.5 dB in 0.5 dB steps) on each of
the comb and PPS paths. A DSA only shifts a window; the fixed series pad in front of it
decides where that window sits. This is what the measurements say the window should cover.*

## What the comb actually needs

Measured by taking a real capture and adding white noise to simulate a weaker injected
comb — the reported SNR is line-to-noise-floor from the degraded data itself, so the axis is
honest even though the degradation is synthetic. BBG2, direct sampling at 10 MHz, 50 kHz
comb, 22 lines:

| median line SNR | fringe coherence | delay shift from baseline |
|---|---|---|
| 58.1 dB (as installed, 20 dB pad) | 0.9929 | — |
| 34.8 dB | 0.9921 | +1.5 ns |
| 27.8 dB | 0.9854 | +3.0 ns |
| 21.7 dB | 0.9688 | +17.0 ns |
| 16.6 dB | 0.9401 | +30.0 ns |
| below ~16 dB | lines lost | — |

So the comb is **usable down to roughly 20 dB per line**, and for delay error under about
5 ns it wants **≳28 dB**. As installed it runs at 58 dB. **There is 30 dB of headroom.**

That matters because the comb is not merely over-provisioned, it is actively harmful in that
excess: with the comb running, PPS detection falls from 92 σ to 24 σ, and on an 8-bit
receiver the comb also eats dynamic range that the wanted broadcast signal needs.

## The frequency dependence sets the DSA range, not the pad

Both injected signals fall off as **1/f** at a fixed RF — a square wave's harmonic amplitude
at frequency *f* goes as `f0/f`, and a step edge's spectral envelope goes as `1/f`. Two
consequences, and the second is the useful one:

- **From 10 MHz to 250 MHz is about 28 dB** of variation. The DSA's 31.5 dB range covers
  that almost exactly, which is a comfortable fit rather than a coincidence to rely on.
- **The comb-to-PPS ratio is frequency-independent**, because both scale the same way. So
  the balance chosen between them is a single number that holds across every band we care
  about. It is set by the fixed pads, and the DSAs then track frequency together.

Measured support for the 1/f figure: comb median 42 dB at 50 MHz against 31 dB at 180 MHz on
the same dongle — 11 dB over a 3.6× frequency ratio, against 11.1 dB predicted.

## Recommendation

**Choose the fixed pads for the weakest case — the highest frequency — and let the DSAs
absorb the HF excess.** Sizing them for HF would leave nothing in reserve at UHF, where the
comb is ~28 dB down and the headroom is genuinely needed.

Today's 20 dB on the comb already satisfies that: at 250 MHz it would sit near 30 dB SNR,
still clear of the ~20 dB floor. The change worth making is **relative**, shifting level from
the comb to the pulse:

| path | fixed pad today | suggested | reasoning |
|---|---|---|---|
| comb | 20 dB | **30 dB** | 30 dB of headroom measured; still ~48 dB at HF, ~20 dB at UHF |
| PPS | 10 dB | **3 dB** | the pulse is the marginal signal in every measurement so far |

That is a **~17 dB swing in the pulse's favour**, which is close to the ~12 dB needed to
bring PPS-with-comb back toward the 92 σ seen with the comb off, and it costs the comb
nothing it cannot spare. With those pads the DSAs still reach ~30 dB below each, which
covers the band-to-band variation and leaves room to deliberately starve either signal when
characterising the other.

## Caveats worth respecting

- **One frequency, one dongle.** The degradation curve is from BBG2 at 10 MHz. The 1/f
  scaling is sound in theory and matched at 50 vs 180 MHz, but the curve itself has not been
  repeated at VHF or on the X310.
- **The PPS headroom is not measured the same way.** The comb's curve above came from
  synthetic degradation; the pulse's margin is inferred from detection σ (92 with the comb
  off, 24 with it on). Doing the same noise-injection sweep on the pulse would firm up the
  3 dB suggestion, and is cheap.
- **Do not take the PPS pad to 0 dB.** The edge is a fast transient at 2.2 V into 50 Ω, and
  the value of the remaining few dB is protecting the front end, not the measurement.

---

## Measured after the change (comb 20→30 dB, PPS 10→3 dB)

Predictions were made before the pads were swapped. Four of five held; the fifth did not, and
it is the interesting one.

| quantity | before | predicted | **measured** | |
|---|---|---|---|---|
| comb median line SNR | 58.1 dB | ~48 dB | **50.0 dB** | ✓ |
| comb fringe coherence | 0.9929 | ~0.99, unchanged | **0.9999** | ✓ better |
| PPS alone | 91.9 / 86.8 σ | ~200 σ | **61.0 / 83.8 / 81.0 σ** | ✗ |
| PPS + comb, notched | 24.3 / 21.7 σ | much improved | **65.3 / 51.1 σ** | ✓ 2.5× |
| PPS + comb, un-notched | 11.3 / 8.1 σ, wrong period | detectable | **16.4 / 11.0 σ at −3.6/−3.0 ppm** | ✓ |

**The rebalance achieved what it was for.** PPS-with-comb went up 2.5×, and the un-notched
case now finds the pulse at the *correct* period (−3.6 and −3.0 ppm, matching BBG2's
−3.48 ppm clock error) where before it returned a meaningless +0.60 ppm. The comb is still
excellent at 50 dB with 22 lines.

**An unexpected bonus: the comb's coherence improved**, 0.9929 → 0.9999. Reducing a signal
does not normally improve the measurement made on it, so the most likely reading is that at
58 dB the comb was mildly compressing the dongle's front end. If so, the old level was
costing accuracy as well as costing the pulse.

### The prediction that failed, and what it rules out

The PPS gained 7 dB of drive and **no detection significance at all**. Two explanations were
tested and eliminated:

- **Not ADC clipping.** Peak |x| is 0.248 against full scale 1.0, with **zero** samples at
  the rail and none within 8 codes of it. The pulse *is* larger than before — peak 0.248
  with the pulse on against 0.089 with it off — so the extra drive did reach the ADC.
- **Not a saturating statistic.** Recomputing σ with the noise estimated from bins
  *excluding* the top 2% — so the pulse cannot inflate its own noise floor — gives **83.4**
  against 81.0 for all bins. The metric is honest.

So the pulse's amplitude grew and its detectability did not, and there is no confirmed
explanation. The likeliest candidate is that the limit is set by something scaling with the
pulse itself — ringing or reflection in the RF path spreading its energy across fold bins —
rather than by the additive noise floor. It is also possible the change is simply hidden in
run-to-run scatter: 92/87 before against 61/84/81 after is a 14 % decrease against a spread
of similar size, which on three samples is not significant either way.

**Consequence for the board:** the useful lever is the *comb* pad, not the PPS pad. Going
below ~3 dB on the pulse is unlikely to buy anything, and the front-end protection argument
for keeping a few dB stands. If more pulse margin is needed, the thing to investigate is
what limits it — not more drive.

## A third element, 2026-10-02: attenuation on the ANTENNA leg, per site and per band

The two pads above set the comb and the PPS against the **MF** rail. A strong site exposes a different budget: at FoB1
the ch22 8VSB payload is **29 dB stronger** at the UHF whip's port than at FoB0, the 8-bit converter rails on the TV
alone at the lowest gain tried, and the UHF comb line that stood 15.7 dB over the in-channel floor at FoB0 sits ~14 dB
under it. Gain scales comb and TV together and cannot help. The lever is a pad **between the antenna and the combiner**,
which lowers the signal and leaves the comb untouched — the BETWEEN-ratio rule applied to the signal's leg. Recommendation
and arithmetic (15 dB first, stepped, VHF checked; a UHF-only injector branch as the second option) are in
`fob1-rf-chain-configuration.md`, run9 section. The antenna-leg pad is a per-site, per-band quantity, which is the case
for making it a settable element of the watermark chain rather than a fixed part.

## Tuner-only receivers, 2026-10-04: the comb's spectral shaping is not optional

Two measurements a few hours apart on NANO1 (NESDR Nano 3, tuner-only) on MadHat with the 13 dB comb pad set for
BBG1's direct-sampling MF rail. **Terminated** (Caleb, 00:44Z): the comb alone drives the converter to **0.88 of full
scale at 50 MHz and 0.80 at 100 MHz** at gain 29.7, against 0.19 at 519 MHz. **With Bob's TV antenna on** (Survey,
run11 first light, 01:40Z): in every FM and VOR/air tune the four strongest lines are the comb itself on its 64 kHz
raster at **+22 to +29 dB over the floor**, ADC peak 0.5–0.65; UHF is fine (ADC 0.04–0.4, 25 of 30 ATSC pilots ≥ 6 dB).
The tuner path at VHF is far hotter than the direct path at MF, and the two pads above cannot serve both. **A
tuner-only node needs the comb shaped — less at VHF, more at UHF — before any antenna goes near it**; a flat pad
trades the MF rail for a VHF one. This is the antenna-leg pad decision seen from the comb's side (credit: Survey).


## 2026-10-05 — the comb level that PROVES the watermark is not the one that leaves the SoOP usable (the lead, MadHat/NANO1)

At UHF on MadHat the injected comb took ~40 % of NANO1's ADC peak at gain 40.2 and **masked ATSC PN511**: ch24 field sync went
2 → 17 → 2 fields across a comb-on / comb-off / comb-on A/B (`docs/measurements/2026-10-05-madhat-comb-masks-pn511-and-pps-rearm-fakes-tm2.md`).
This is the within-vs-between question (CLAUDE.md, *set the comb/source LEVEL*) at the system level: a level chosen to make the
comb unmistakable eats the converter's headroom and the SoOP's SNR. The budget needs an explicit **ceiling** per band — comb
total ≤ a stated fraction of ADC peak at the operating gain — not just a detection floor. Caleb's BBG1 figures for a direct-sampling
Blog V3 (0 dBFS ≙ −27.2 dBm, clip −27.9 dBm, floor −144.7 dBm/Hz) are the converter side of that budget at HF; the tuner side needs
the same per-gain numbers (BBG1's measured gain table, `tools/gain-table.json`).
