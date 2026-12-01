# Characterising an SDR for SoOP timestamping — and why a table of numbers is not the deliverable

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Proposed by Bob, 2026-09-23, after a night in which every failure traced to one
uncharacterised operating point.** Status: design, not yet executed.

## Why this exists

On 2026-09-22 an overnight campaign ran on an RSPduo sitting at **ADC peak 1.04 with 6.33%
of samples above 0.4**, against our own documented guidance of **peak < 0.4**. Consequences,
all of which looked like something else:

- comb grid score 16.47 dB instead of 38.73
- ~3% of blocks passing their gates instead of 99%
- an apparent **tune-dependent asymmetry** (+19.63 vs +11.17 dB) that four separate
  mechanisms were proposed to explain, and which **vanished to 0.75 dB** at correct gain
- a comb fit parking its intercept at exactly −0.4998 spacings — a real half-spacing
  degeneracy, but a *symptom*, not a cause

**The knowledge was not missing. The check was.** `rspduo-compression-and-bands` already
said "keep ADC peak < 0.4". Nothing asserted it, so nothing caught it.

**That is what makes the deliverable an ENVELOPE PLUS AN ASSERTION, not a table.** A
characterisation that produces numbers a human is trusted to remember reproduces exactly the
failure above. Each axis below must end in a machine-checkable precondition that `prerun`
evaluates and writes into the run's provenance.

## The axes

Bob's list, with what each actually costs us when unmeasured:

| axis | why it bites | how we measure it |
|---|---|---|
| **RFGR / IFGR and the linear envelope** | the 2026-09-22 failure in full | sweep gain, record ADC peak, %>0.4, comb grid and carrier SNR; the envelope is where BOTH comb and carrier stop improving |
| **frequency response** | changes which lines clear the fit's admission gate | comb amplitude vs line index, one capture |
| **group delay vs frequency** | direct timestamp bias; measured at 30–65 ns / 8.75 MHz on this bench | `rxdispersion.delay_split` within one capture |
| **sample rate and its short-term stability** | the scale factor on every frequency | comb slope per block; ADEV of the slope across blocks |

Axes Bob did not list, each of which has already cost us something:

| axis | why it bites |
|---|---|
| **DC offset / LO leakage position** | lands on a comb line when the tune is on-grid; drove a whole night's false hypothesis |
| **fixed internal spurs** | masquerade as carriers — the +300.664 kHz RTL spur; identical offsets on unrelated channels is the tell |
| **image rejection** | on any non-LO-free receiver the image band folds onto the signal band, and SoOP means we do not control what is in it |
| **timestamp availability and epoch behaviour** | decides which measurements are OBSERVABLE at all. The RSPduo's `Timestamps: NO` makes a between-capture delay comparison unobservable, not merely noisy |
| **does the LO share a reference with the ADC?** | if yes the LO cancels from a frequency measurement; if no it does not. The RSPduo's LO is "not a fractional error; the synthesiser simply lands elsewhere" |
| **`getFrequency()` semantics** | the RSPduo reports the REQUEST, not the achieved LO. A receiver that lies here corrupts every absolute frequency silently |
| **settling after retune / gain change** | how long until phase and delay are stable; we have been bitten by stale state more than once |
| **gain-dependent delay** | if group delay moves with gain, an AGC step is a timestamp step |
| **temperature coefficient** | the holdover term, and the one that only shows up overnight |

## Bob's filter-bank question — testable, and the comb already does it

Broadband SDRs switch bandpass filters with the LO, changing both response and group delay.
Designers avoid putting a switch mid-FM-band, **but that is an assumption about their intent,
not a measurement.**

**Method:** step the LO finely across each band edge and watch comb group delay and amplitude
for a discontinuity. A filter switch is a *step*; dispersion is a *slope*. `delay_split`
already returns both, so this reuses tonight's tooling unchanged. The output is a list of LO
frequencies to avoid straddling — which belongs in the same envelope as the gain limits.

## ⚠ The BasicRX is the simplest case but NOT the cleanest for comb work

Bob's instinct — start with the LO-free, filterless BasicRX — is right for isolating
variables, and its aliasing caveat is worse than it looks.

The X310 samples at **200 MS/s**, and `200e6 = 2^9 × 5^8`. The realisable PEROUT set is
`2^c·5^d with c ≤ 8`, so the comb's line spacing is `2^(c+1)·5^d` — **which divides 200 MHz
for every realisable comb frequency.** Aliases from above 100 MHz therefore land *exactly*
on comb lines, always, and add to them with a different phase. There is no comb frequency we
can choose that puts them between lines.

**Consequences:** the filterless path cannot be cleared of alias contamination by choice of
comb frequency; it needs either a physical low-pass ahead of it, or a different ADC rate, or
the contamination bounded by the 1/f envelope and declared. This is exactly the ambiguity
that stopped the 2026-09-22 dispersion result short of a clean attribution.

## Sequencing, and the circularity it avoids

1. **Comb generation + injection network on the NanoVNA** — response and group delay of the
   path, measured with **no SDR in the loop**. This is what breaks the circularity: tonight
   proved that measuring the path *through* a receiver requires the receiver to be in its
   linear region, which is what we are trying to establish.
2. **Per-SDR linear envelope** against the injected comb alone (no antenna), so the input is
   known and bounded.
3. **Per-SDR response, group delay, spurs, DC, image, settling** inside that envelope.
4. **Only then** the antenna, which is the uncontrolled input — and re-check the envelope,
   because the antenna's broadcast load is what pushed the RSPduo into compression.
5. **Re-run 2 and 4 on every change of antenna or injection path.** Bob's point, and the
   2026-09-22 evidence is that a splitter removal was enough to invalidate it.

TinySA as a reference: useful as a cross-check on level and on gross frequency response,
**not** as a calibration standard. Anything it certifies should be recorded with its own
uncertainty rather than treated as truth.

## Whose work this is

**Caleb's remit** — receiver delay, clock error, gain and linearity, and the instrument
artefacts are exactly the SDR-calibration charter. The Cloud-IQ is untouched and three more
receivers arrive this week.

**The lead's caution:** this is a serial, bench-exclusive programme across 4+ receivers, and
abstracts are due ~2026-10-02. A full programme does not fit before then. The split that
does:

- **Before the deadline:** the linear envelope and the timestamp/reference facts for the
  receivers whose numbers actually appear in the abstracts. That is the minimum that
  prevents publishing a number taken outside an envelope — which is what nearly happened.
- **After:** the full matrix, including the new receivers, at leisure and without a deadline
  shaping which results are convenient.

## How exposed are we? 10 of 91

Audited 2026-09-23, after the overdrive night. Of **91 documents in `docs/measurements/`,
10 record an ADC level or clipping condition** in any form:

```
2026-09-05-rtlsdr-v3            2026-09-16-pn511-on-a-dongle
2026-09-12-vhf-epoch-and-beacon 2026-09-16-comb-reaches-uhf
2026-09-13-injection-level-sweep 2026-09-18-rspduo-compression-pad13
2026-09-15-directional-antenna  2026-09-22-rspduo-compression-was-the-cause
2026-09-16-highpass-filter      2026-09-16-overnight-atsc-on-a-dongle
```

**This is not a claim that the other 81 are wrong.** Many do not need it — VNA work,
literature review, analyses of retained data, measurements where level cannot matter. The
claim is narrower and worse: **for most of our record we cannot tell.** A run taken outside
the linear envelope produces plausible numbers, a clean capture report, and passing gates —
that is exactly what 2026-09-22 looked like for six hours — so the absence of the condition
is not neutral. It means the question cannot be asked afterwards.

Two datapoints from one night bound what that costs:

- The overnight RSPduo campaign at IFGR 58 **can** be cleared: the 1-in-100 retained raw
  carries each capture's peak (median 0.2661, 0 of 18 over the 0.4 guidance), so +53.35 ppb
  is known to have been taken inside the envelope.
- The IFGR-40 run that preceded it **cannot**, and neither can the ~2300 dongle WWV blocks
  behind the +280 ppb the PTTI abstract contrasts. Those are simply unrecoverable.

**This is the quantitative case for the charter's framing.** A characterisation that ends in
a table leaves 81 documents in the same state; one that ends in a `prerun` assertion writing
the operating point into every provenance record does not. The cheapest immediate mitigation
is not re-measurement — it is `--keep-raw` plus per-block level recording on everything from
here, so that future questions nobody has thought of yet remain askable.

---

# This is lab procedure, arrived at the hard way (Bob, 2026-09-23)

> *"For every data collection run, you log the serial number of the instrument used, the
> calibration date, the instrument settings relevant to the measurement, and of course, the
> thing being measured. One tricky thing here is that 'instrument' can be seen as describing
> the SDRs, but it should also be seen as the comb generation and injection chain. They're
> separable, but their effects combine so we must document both."*

**We did not lack the knowledge in a single case.** The `ADC peak < 0.4` guidance existed;
the Q-branch A/B existed, measured on the very dongle involved; the ~1.6 s integration limit
existed. What was missing every time was **the record that this run used them.**

## THE INSTRUMENT IS TWO INSTRUMENTS

Bob's sharpest point. The SDR and the comb generation + injection chain are **separable** —
a NanoVNA characterises one without the other — but **their effects combine in every number
we produce**, and on 2026-09-22 both were mis-set at once: wrong ADC branch on the receiver,
wrong gain into compression. A provenance record naming only the SDR catches neither.

So every record carries **two instrument blocks**, each with identity, calibration validity,
and settings.

## The gap we have no concept of at all: CALIBRATION DATE

Ours would read "IFGR envelope measured 2026-09-23", "comb toggle-proved 14:32",
"injection chain VNA'd 2026-09-23" — and, critically, **whether that characterisation is
still valid for this run**. Removing a splitter invalidates the chain's; changing the
antenna invalidates the envelope's.

**`prerun` cannot assert this today because nothing records when a characterisation was last
true.** That is the missing primitive, not a missing check.

## Proposed provenance record

```
run:
  what, when, who, git sha of every tool used
instrument_receiver:
  serial                     <- NOT the index; index is not stable across re-plug
  model, mode                <- e.g. "RTL-SDR Blog, direct sampling"
  input_branch               <- direct=2 (Q). ONLY Q is wired on our units
  gain_settings              <- or "none: no tuner gain exists in this mode"
  rate_requested / rate_achieved
  antenna_port
  envelope_characterised_on  <- calibration date
  envelope_still_valid       <- false if antenna or chain changed since
instrument_injection_chain:
  topology                   <- combiner/divider arrangement, by part
  pad_values                 <- PPS pad, comb pad
  comb_source, comb_hz, LINE SPACING (= 2x PEROUT: 50% duty, odd harmonics only)
  chain_characterised_on     <- VNA date
  chain_still_valid
measured_operating_point:    <- FROM THIS RUN, not from the characterisation
  adc_peak, clip_frac
  comb_toggle: off1/on/off2, delta, bracket_drift
  carrier_snr
  fit discriminant, residual, lines_used
subject:
  what is actually being measured
```

## Expanded `prerun`, and what each check exists to stop

| check | the failure it stops |
|---|---|
| receiver **serial**, not index | index 0 became a different dongle when one returned |
| **input branch** is the wired one | `direct=1` gave three confident negatives and sent Bob to the bench at midnight |
| **ADC peak < 0.4, clip_frac = 0** | six hours of an overdriven RSPduo producing plausible numbers |
| gain settings, **or a statement that none exist** | in direct sampling there is no tuner gain, so the only lever is the pad — an absent setting changes what remediation is even possible |
| **rate achieved vs requested** | the X310 divides 200 MHz by an integer; a requested rate you did not get looks exactly like a clock error |
| **comb toggle proof** with delta AND bracket drift | a single-shot toggle grazed its gate and refused a working bench |
| comb **LINE SPACING = 2x PEROUT** | analysing a 32 kHz PEROUT on a 32 kHz grid fits sidebands and midpoints |
| **integration length inside the coherent window** | 4.0 s wandered several dB between runs and read as the bench changing |
| **calibration validity** of both instruments | the one nothing can assert yet |
| **chain fingerprint** vs last characterisation | a removed splitter silently invalidated the dispersion baseline |
| retain **1-in-N raw** | answered three questions in one night that the summaries could not |

**Every one of these was learned from a specific failure in this project.** None is
hypothetical, and the list is a debt register as much as a checklist.

## First subject characterised under the programme: NooElec R820T ("00000001"), 2026-09-23

Step one on an unknown board — branch A/B before anything else — and it answered the
question before any frequency-dependent number was computed.

| mode | comb grid | WWV 10 MHz | ADC peak | rms | crystal |
|---|---|---|---|---|---|
| `direct=2` (Q) | 2.57 dB | 9.2 dB | 0.0055 | 0.00000 | 28.8 / 28.8 MHz |
| `direct=1` (I) | 2.65 dB | 10.4 dB | 0.0055 | 0.00000 | 28.8 / 28.8 MHz |
| tuner, 90.9 MHz FM | — | — | 1.414 (**98.9% clipping**) | 0.1517 | 19 kHz pilot **48.5 dB** |

**Both direct-sampling branches read the unconnected-pin signature** (peak 0.0055,
rms 0.00000 — identical to BBG0's dead I branch), **while tuner mode hears FM strongly
through the same feed.** So the feed is connected and the board has **no direct-sampling
path**: a stock NooElec ships with the RTL2832's ADC inputs unconnected. **This dongle
cannot do HF at all** without a hardware modification — the R820T's floor is ~24 MHz and
there is no bypass. Named configuration: NooElec R820T, serial 00000001, unmodified, usual
single feed, 2026-09-23.

Two process notes from the same ten minutes:

- **`radiolock` refused the device** — `RadioUnknown: 'rtl-00000001'`. The registry is
  vocabulary, and this device has no word. It must be added to `tools/radios.json` *and*
  the host's `LOCAL_MAP` before anyone can hold its lock; that is a shared-file change and
  carries a notice. The A/B captures above ran **unlocked** because the refusal was in a
  filtered line — a miss by the lead, on an idle bench, recorded here rather than tidied.
- **Crystal read on the first artefact** (Caleb's addition): 28.8 MHz on both RTL2832 and
  tuner, so the 22-bit DDC grid would be the same 6.866 Hz as the Blog units — moot here,
  since the DDC path is not reachable on this board.

**Consequence for the validation run:** it needs a direct-sampling-capable second unit —
BBG1 or BBG2 — not this one. The NooElec remains usable for VHF/UHF work in tuner mode,
with gain reduced: at full gain on the directional it clips 98.9% of samples.
