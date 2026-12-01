# A PTTI proposal on comb+PPS calibration of SDRs — reassessed

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

*2026-09-12. Supersedes the per-topic verdicts in `ptti-ion-venue-fit.md`, which remain
correct on venue fit; what has changed is our own readiness, and the framing.*

## The reframing is right, and it is the important move

The proposal to pitch **SDR timestamp calibration** rather than BBG is correct, for a reason
worth stating plainly: **BBG's novel claims have no data behind them yet.** There is no
metro-area network, no NTRIP sharing of observations, no indoor multipath stability
measurement, and no prototype clock. A BBG paper today would be a vision statement with
borrowed instrumentation results.

The calibration work is the opposite: it is almost entirely results, it stands without BBG,
and it serves everyone who timestamps a signal with an SDR — which at this venue is a
growing fraction of the room.

## Yesterday's three prerequisites are now met

`ptti-ion-venue-fit.md` named exactly what topic A lacked. All three have since been done:

| prerequisite | status |
|---|---|
| "Finish the epoch step — the pulse must actually pin the comb's epoch" | **done.** Pinned on BasicRX (23.2 ns across rates), then on a dongle with no timestamps, then end-to-end at 2–12 ns |
| "Apply it to a real broadcast signal" | **done.** AM 720 kHz, WWV 10/5/2.5 MHz, ATSC pilot at 192 MHz |
| "Run long enough to plot TDEV" | **partly.** 7 hours, 49 blocks, ~1215 simultaneous captures across three frequencies — a real campaign, but not their 22 days |

And three things that assessment did not anticipate:

- **Two external-truth closures** on signals this lab does not control: WWV to **+0.12 ppb**
  and a GNSS-locked ATSC pilot to **+0.0002 Hz at 192 MHz**.
- **The DDC LO phase term** — arbitrary on every capture for a tuned receiver, and removable
  by the comb's common-mode phase. This is what took the cross-receiver comparison from
  347 ns to 11 ns and is the single most useful thing we found.
- **A map of where the method stops working**, measured from 2.5 MHz to 192 MHz.

## Prior art: the technique is not ours to claim

Checked today rather than assumed. Comb injection for receiver delay calibration is
**established**:

- **Comb-generator group-delay measurement of frequency-converting devices** (IEEE) — a comb
  into a receiver to measure RF-to-IF group delay, explicitly convenient for tracking group
  delay against LO tuning without access to the LO.
- **US 8837653, "High frequency signal receiver with self-calibrated group delay
  compensation"** — injects a multi-tone calibration signal *at the antenna interface* and
  compensates using FFT phase values. That is our injection point and our estimator.
- **Frequency Phase Transfer** (arXiv 2511.22161) — injects phase-coherent combs into
  receivers to track delay in the receiver signal path.
- **VLBI phase-cal** — the same idea, decades old, and already in our notes.
- **SDR-based absolute calibration of GNSS receivers** exists in the literature.
- Geodetic receiver absolute calibration reaches **1.1 ns per frequency, 1.6 ns two-receiver**.

Two consequences, both important:

1. **We cannot pitch "inject a comb to calibrate a receiver" as novel.** A reviewer who knows
   this literature would reject that framing immediately, and rightly.
2. **Our numbers are competitive, not record-setting.** 2.0–2.9 ns (X310) and 5.7 ns (dongle)
   sit near the 1.1–1.6 ns of dedicated geodetic calibration. The story is not precision. It
   is *what* is being calibrated and *how cheaply*.

## What is defensibly ours

1. **Comb and pulse as one observable.** The comb gives fine phase and the frequency scale;
   the pulse resolves the comb's ambiguity. The prior comb work does delay and coherence
   *tracking* — it does not produce an absolute epoch. Adding the pulse is what turns a
   relative delay into a timestamp.
2. **The DDC LO phase is arbitrary per capture, and the comb's common-mode phase removes
   it.** The fringe *delay* is a phase slope and is blind to a phase common to all lines,
   which is exactly what an LO error is. This is specific to software receivers that
   re-initialise their digital LO, it is distinct from group-delay equalisation, and we have
   not found it stated anywhere.
3. **The two-parameter model, and a cautionary result with teeth.** The LO is not where you
   asked (−8.7 Hz on the dongle), and — the useful part — **an error in the assumed comb
   frequency is absorbed invisibly into the fitted scale**. Our 64 kHz comb was silently
   +64 ppm and produced WWV at exactly −640 Hz with a 0.3 mHz fit residual: a perfect fit and
   a precise wrong answer that nothing internal to the measurement could detect. That is a
   genuinely useful warning for anyone doing this.
4. **Direct sampling versus LO mixing, measured side by side** — comb epoch 4.4 ns against
   8.1 ns, on the same signal and the same clock.
5. **The limit map.** Carrier-phase timestamping works while the carrier period exceeds the
   epoch uncertainty and fails when it does not: resolved at 10 MHz (100 ns period, 5.43 ns
   agreement *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)*), wrapped at 192 MHz (5.20 ns period, 1.25 ns against 1.50 ns by chance).

## Proposed shape

**Title** — *In-Situ Absolute Timestamp Calibration of Commodity Software-Defined Radios
Using an Injected Comb and Pulse*

**Thesis** — the map from an SDR's sample index to absolute time has fixed terms (DDC group
delay, RF path) and variable terms (LO phase, epoch, sample-rate scale), none of them
vendor-calibrated. Injecting a comb and a pulse from a disciplined clock measures all of them
in situ, on the deployed receiver, through its own antenna path.

The opening should quote the BPS paper's own deferral — *"all delays in the transmission
chain will require absolute measurement, calculation, or calibration… These issues are
reserved for future study"* — and then answer it.

1. Problem and gap; decomposition into fixed and variable terms.
2. Method: comb for fine phase and scale, pulse for the ambiguity, the two-parameter model.
3. Validation on an instrumentation SDR against a GPSDO: 2.0–2.9 ns, with the 23.2-sample
   DDC group delay confirmed at four sample rates.
4. Transfer to commodity receivers; direct sampling versus tuned; the LO-phase term.
5. External truth: WWV and a GNSS-locked ATSC pilot.
6. Limits, including the negative results.

## What is still missing

- **More receivers.** "A variety of SDRs" currently means two dongles, a BasicRX and a WBX.
  Bob has one or two more; adding them is cheap and directly strengthens the claim.
- **A longer campaign.** Days rather than hours, to plot TDEV against the curves this venue
  expects.
- **A second reference — and it is still missing.** ~~The SXT-D would show the result is not
  M600-limited.~~ Our data already bounds the M600 (2.7–2.9 ns within 9-minute blocks), but a
  reviewer will ask. ⚠ **Retired 2026-10-01 on TWO counts:** (1) **SXT-D is SparkPNT's name for
  the GNSSDO+**, which IS our reference (SparkFun launched it as the GNSSDO+; GLOSSARY, *The
  bench*), so the swap would compare the reference **with itself** and pass; and (2) **"not
  M600-limited" ceased to be the question on 2026-09-13**, when the GNSSDO+ replaced the M600
  ([[lab-references]]). A check that cannot fail, answering a retired question. **The live
  question is "not GNSSDO+/SXT-D-limited", and nothing we own answers it.** The free-running Rb
  bounds *stability* and carries no UTC, so it cannot test trueness. Closing it needs a GNSS
  reference we do not own, or a traceable path to an NMI — **the same hole as the claim
  register's "every absolute figure here is referenced to GNSS, and the chain carries no
  calibration against a primary standard": the missing second reference and the missing NMI
  calibration are one gap seen from two sides.** (Caleb, 2026-10-01.)
- **An externally verified absolute delay.** This is the real gap. Our DDC figure is
  *internally* consistent across four rates, but nothing ties it to an external standard —
  and for a calibration paper that is the obvious question. A calibrated cable or a
  time-interval counter measurement would close it.

## Verdict

**Yes, propose it** — and propose it as a calibration-and-characterisation paper, not as a
new technique. The venue has the session, its own recent papers name the gap, and we now have
the results the earlier assessment said we lacked. The two things to fix before submitting
are the receiver count and the externally verified delay; both are small and neither needs
BBG to exist.

---

# Closing the external-verification gap with a TICC

*Added 2026-09-12.* The list above named four things missing from a credible submission, and
said the fourth — **an externally verified absolute delay** — was the real one. We have
several TAPR TICC time-interval counters with 60 ps single-shot resolution. They do not close
the gap by themselves, but they close it in the way that matters most to a reviewer.

## What the gap actually is

Our DDC group delay (23.2 output samples) and RF path delay are measured by comparing a
receiver's own timestamps against **our own injected signals**, interpreted through **our own
model**. The two-rate separation is genuinely powerful — it isolates the rate-dependent term
from the rate-independent one, and the rate-dependent part has now been confirmed at four
sample rates. But every one of those cross-checks shares the same injector and the same
model, so **a common-mode error is invisible to all of them**. And the rate-*independent*
intercept, which is the absolute path delay, is precisely the quantity none of them tests.

We already have one instance of exactly this failure mode on record: a comb frequency that
was silently +64 ppm produced a fit residual of 0.3 mHz and a WWV reading wrong by exactly
−640 Hz. Nothing internal could see it; an external reference exposed it in one measurement.

## What a TICC can and cannot do here

**It can** measure the interval between two electrical edges to 60 ps single-shot, averaging
down over many pulses.

**It cannot** measure the SDR's internal delay directly, because the "stop" event is a number
in a data stream, not a voltage transition. That is the whole difficulty of absolute receiver
calibration, and it is why the GNSS community leans on *relative* calibration with travelling
receivers.

## Three uses, in order of value

### 1. Differential cable test — the one to build the paper on

Measure a set of cable delays with the TICC, then insert each between the injector and the
receiver and confirm **the method reports the same delta**. A 10 ns line known to 60 ps, and
our method reporting 10.0 ± *x* ns, tests scale, linearity and repeatability against an
external standard.

Its virtue is that it **sidesteps the reference-plane problem entirely**. We never have to
define where "the signal arrived" — only that a known *change* produces the right *change*.
That is the claim a calibration reviewer will accept, and it needs no agreement about what an
SDR's timestamp means.

### 2. Anchoring the injector chain

Measure PHC PEROUT edge → injector RF output, and the cable from there to the receiver's
connector. Everything except the receiver's internal delay is then externally measured, so
what our method reports can be **attributed to the receiver** rather than to the chain that
feeds it. This turns "the system delay is X" into "the *receiver's* delay is X", which is the
number anyone else would want to reuse.

### 3. Testing the reference and the unexplained 49 ns

Measuring the PEROUT pin against the M600 PPS directly gives the ts2phc servo's phase error
at 60 ps — independent of the i226's own EXTTS timestamps, whose granularity is the leading
suspect for the **unexplained ~49 ns two-level effect** seen all through the overnight runs.
That effect currently sits in our results as an honest unknown; a TICC could settle it in an
afternoon, and settling it would remove the most obvious question a reader could raise.

## The caveat to state in the paper, not hide

A TICC measures a **voltage threshold crossing**; a receiver reports a **bandlimited
waveform's estimated arrival**. These coincide only for a symmetric pulse through a symmetric
filter, and our injector's pulse passes a high-pass on the way out. So the absolute tie will
always carry a definitional term that is not measurement error.

This is not a weakness to apologise for — it is the reason the differential test is primary.
A paper that states the distinction clearly and then measures the differential is doing
better than one that quotes an absolute number and leaves the definition implicit.

## Practical notes

- The injector output is padded (comb 30 dB, PPS 3 dB). The pulse at the RF connector may be
  below a TICC's threshold; measure **before** the pad, or interpose a comparator, and
  account for the pad's own delay separately.
- 60 ps single-shot, averaged over even a hundred pulses, is far below our 2 ns figure — the
  counter will not be the limit.
- Cable sets should span a useful range (1, 3, 10, 30 ns) so linearity is tested, not just a
  single point.

## What this changes in the proposal

The paper's claim moves from *"internally consistent across four sample rates"* to
*"the reported delay tracks an externally measured change to within x ps, and the receiver's
own contribution is separated from the chain feeding it."* That is the difference between a
characterisation and a calibration, and it is the difference this venue will care about.
