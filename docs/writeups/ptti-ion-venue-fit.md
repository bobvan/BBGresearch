# Would this work fit at PTTI / ION, or be out of place?

*2026-09-11. Checked against the actual recent proceedings rather than assumed.*

**Short answer: squarely in scope — the venue already runs a session for exactly this
subject, and the closest published paper explicitly defers to future study the gap this
work fills. What is out of place is not the topic but the current scale: we have a method,
not yet a campaign.**

## The venue already has this subject

- PTTI runs a session titled **"Alternatives, Backups, Complements to GNSS."**
- **Tarasov et al., PTTI 2023** (NIST / Aerospace), *"Time Transfer using High-Definition
  Television (HDTV) Broadcast Transmitters in Common View"* — an SDR, a TV antenna and a
  disciplined oscillator, reporting picosecond precision over short baselines from 6 MHz
  8-VSB. This is the same family of technique as ours.
- **Mondal (NAB), Sherman (NIST), Howe (CU Boulder), ION ITM 2025** — *"Time Transfer
  Performance of the Broadcast Positioning System™"*, marked **PEER REVIEWED**,
  doi:10.33012/2025.19964.
- Also in this line: *SDR Common View on Generic Signals for Time Transfer Applications*
  (arXiv 2406.13596, 2024).

So broadcast-signal timing, signals of opportunity, and SDR-based time transfer are
established subjects here, not novelties that would need justifying.

## The gap is named explicitly in the closest paper

From the BPS paper's own description of its method — the receivers were programmed with
*estimated* delays:

> "All BPS receivers were programmed with fixed signal delay estimates close to values given
> by the geometrical range and estimated index of refraction. **In full operation, all delays
> in the transmission chain will require absolute measurement, calculation, or calibration.**
> Receivers (especially mobile types) must accurately figure the signal delay given their
> estimated position... **These issues are reserved for future study** and are not critical
> for time transfer between fixed stations where a one-time calibration (e.g., using GNSS) is
> tolerable."

That is precisely what comb-plus-pulse injection is for: measuring a receiver's absolute
delay *in situ*, on the receiver that is actually deployed, without a GNSS one-time
calibration and without the receiver being a black box. Their paper treats the receiver
(an Avateq 1050) as exactly that black box — which is reasonable for their purpose and is
the thing our method removes.

**A paper that opens by quoting that sentence and then answers it is well-aimed.**

## What their papers look like, and how ours compare

| | BPS paper (ION ITM 2025) | what we have |
|---|---|---|
| length | ~9 pages, peer reviewed | — |
| structure | biographies, abstract, intro, deployment, test, TDEV analysis, summary, disclaimer, references | matches our docs' shape |
| campaign | **22 days**, 3 sites, baselines to 106 km | bench, hours |
| instruments | commercial receivers, time-interval counters (BNC-1105, Pendulum CNT-91) | X310, RTL-SDRs, i226 PHC |
| statistics | TDEV curves, double-difference, outlier filtering | TDEV/ADEV, ON/OFF controls, differencing |
| candour | states what is deferred, carries a NIST disclaimer | our docs carry retractions and caveats |

The idiom matches. We already report TDEV, use differencing to remove common-mode terms,
and state what is unresolved — that is the house style.

## The honest problem: scale, not fit

Their result is a 22-day, three-site campaign with a 106 km baseline, plotted as TDEV and
double-differences, concluding that BPS stability is comparable to GNSS. Ours is bench
instrumentation measured over hours.

**What we would need to be a credible submission:**

1. **Finish the epoch step.** The pulse's position must actually pin the comb's epoch. Until
   then topic A has a method and no demonstrated absolute result.
2. **Apply it to a real broadcast signal.** The natural demonstration is calibrating a
   receiver's absolute delay and then using it on an ATSC pilot — closing the loop the BPS
   paper leaves open.
3. **Run long enough to plot TDEV against their curves.** Days, not hours. This is the venue's
   currency and we have the instrumentation for it.

## Per-topic verdict

| topic | fit at PTTI/ION |
|---|---|
| **A** — comb+PPS combined observable | **the submission.** Answers a gap the venue's own papers name. Needs the epoch step and a broadcast demonstration. |
| **C** — X310 DDC group delay | **not a standalone paper** — too instrument-specific. An excellent methods section inside A, and a strong blog post on its own. |
| **D** — cheap vs instrumentation | **a results section of A**, not separate. Currently frequency-only, which A's missing step fixes. |
| **B** — i226 + PTP bias trick | **possible short paper**, but a better fit at a PTP/synchronisation venue (WSTS, ITSF) than at PTTI. |
| **E** — failure catalogue | **not a PTTI paper.** No venue in this family publishes "how I fooled myself" as a topic, however useful it is. Blog and garden, as agreed. |

## Two practical notes

- **Prior self-publication.** ION proceedings are not double-blind and prior disclosure is
  normal in this community — the BPS work appeared at NAB BEITC conferences before and
  alongside the ION paper, by the same authors. That is evidence rather than proof, and the
  call for papers is still the thing to check, but the pattern does not suggest blogging C
  first would cost anything.
- **Co-authorship is the norm here.** Every relevant paper is NAB+NIST, or NIST+Aerospace,
  or NIST+university. A single-author bench-instrumentation paper would be unusual in this
  company; a collaboration with someone holding a reference timescale would not.
