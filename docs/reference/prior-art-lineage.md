# Prior art: broadcast common-view time transfer

Established literature for the core idea of this project. Compiled 2026-09-06 by tracing
citations forward from the founding paper.

## The lineage the field actually acknowledges

| Year | Work | What it established |
|---|---|---|
| **1967** | Tolman, Ptáček, Souček, Stecher, *"Microsecond Clock Comparison by Means of TV Synchronizing Pulses"*, IEEE Trans. Instrum. Meas. **16**(3) 247–254. [doi:10.1109/TIM.1967.4313630](https://doi.org/10.1109/TIM.1967.4313630) | **The founding paper.** 43 citations; every modern work traces here. |
| 1990 | Burkhardt, *"Precise Frequency Calibration Using Television Video Carriers"*, PTTI 22 pp. 231–233 | [Separate note](1990-tv-carrier-frequency-transfer.md). **Cited by nobody** — see below. |
| 1998–2019 | Šojdr 1998; Guo 2009; Priyam 2019 | The same idea via **satellite** television |
| **2001–05** | Rabinowitz & Spilker / **Rosum Corp**, DTV positioning from ATSC sync codes. [Separate note](prior-art-rosum-dtv.md) | **Architecturally the closest work to BBG** — GPS-referenced monitor units publish transmitter clock offsets over the Internet for indoor use. Positioning, not timing; receiver delay *eliminated* rather than calibrated. |
| **2009** | Boehm, White, Mitchell, Powers, *"Clock Comparison Using Digital Television Signals"*, PTTI 2009 pp. 319–326 | The step from **analog to digital** television. **Numbers added 2026-09-30, via Tarasov 2023's citation of it: USNO/NRL DTV common view over an 11 km baseline, ~1 ns at 1 day of averaging.** This is the closest thing in the literature to a **genuinely independent metro-scale** two-node result, and therefore the figure a reviewer will benchmark us against — more apt than Tarasov's 210 m (cable-tied, below) or the unpublished 78 km |
| 2010 | Lombardi, *"A Common-View Disciplined Oscillator"* (NIST) | Disciplining a local oscillator from common view |
| 2022 | Lombardi, *"Multi-Source Common-View Disciplined Clock: A Fail-Safe Clock…"* (NIST) | **Multi-source** common view for resilience |
| **2023** | Tarasov, Bauer, Olsen, Grayver, Feil, Sherman, Montare, Deutch, Nelson, Lombardi, Marczewski, Howe, *"Time Transfer using High-Definition Television (HDTV) Broadcast Transmitters in Common View"* — Aerospace Corporation, NIST, DoD, CU Boulder. [tf.nist.gov/general/pdf/3210.pdf](https://tf.nist.gov/general/pdf/3210.pdf) | See below — closest parallel |
| **2024** | Pollastri, *"SDR Common View on Generic Signals for Time Transfer Applications"*, [arXiv:2406.13596](https://arxiv.org/abs/2406.13596) | **Signal-agnostic** SDR common view, tens of ns |

## The closest parallel work

**Tarasov et al. 2023** describes a system of *"a software defined radio (SDR), a TV antenna,
a digitally programmed crystal oscillator (DOCXO) in remote systems that is disciplined to
the master system reference clock, and standard servers connected to a network. Data are
transferred via a low-bandwidth backchannel."*

That is architecturally the same idea as this project: **broadcast in common view, plus a
network backchannel, disciplining a local oscillator.** Their reported figures:

| Configuration | Result |
|---|---|
| Master and remote on a **common antenna** (residual noise floor) | **TDEV < 10 ps for τ > 100 s** (the abstract's figure; the body reports **8 ps at τ = 700 s, < 20 ps at τ = 2 days**, and the summary says "~20 ps" — quote the body) |
| Master → remote, separate antennas, **210 m** baseline | ~200 ps (bounded **< 400 ps at all τ**; **~5 ns pk-pk** on raw 1 s data; frequency agreement **< 1×10⁻¹⁵**) |
| Planned | **78 km** baseline, comparing two UTC(NIST) realisations |

**Read from the full text, 2026-09-30** (doi:10.33012/2023.18688, PTTI 2023 pp. 140–149,
[tf.nist.gov/general/pdf/3210.pdf](https://tf.nist.gov/general/pdf/3210.pdf)) — four things the abstract alone
does not give, and the first two change how this work should be positioned:

1. ⚠ **THEY DISCLAIM ABSOLUTE TRACEABILITY, IN PRINT, TWICE.** The remote counter *"contains an arbitrary
   offset with respect to UTC(NIST), as the time transfer scheme only guarantees a low offset between the
   Master and Minion pulse outputs"*, and the 210 m stability *"represents the potential time accuracy limit
   for the system, obtainable **if all differential system delays can be measured and compensated**"* — which
   they price at **positions known to cm level**. Receiver delay was **not calibrated**; it is common-moded by
   identical construction and, at zero baseline, by a shared antenna feed. **This is the strongest available
   third-party statement that calibrated absolute receiver delay is an open problem**, made by the people whose
   link would benefit most from its being closed. Read it as evidence that the calibration question stands on
   its own, for anyone timestamping anything — not as a gap some transfer argument of ours would fill, since we
   have no transfer argument. We were not using it at all.
2. ⚠ **THE 210 m "BASELINE" IS CABLE-TIED.** The two sites remain joined by **335 m of coax** carrying
   UTC(NIST) 5/10 MHz plus a regenerated PPS, verified stable to **100 ps over months**. The RF path is 210 m;
   the truth link is a cable. So it is not a metro-scale demonstration with independent nodes, and metro
   scale with no cable between the nodes is **not yet demonstrated by anyone**, Boehm 2009's 11 km being the
   nearest published point. Recorded as a fact about the literature, not as a space we are claiming.
3. **Their observable is ours.** They correlate against the **512-complex-symbol field-sync header** — our
   PN511 — to recover 24.5 ms field boundaries, and forward **400 data samples per frame** over a low-rate IP
   backchannel so both ends can confirm they measured the *same* field. Hardware: **X310 + hydrogen maser
   referenced to UTC(NIST)** at the master, X310 + **FE505A DOCXO** (±26 Hz at 10 MHz, 0.175 ps/step) steered
   by a 2nd-order PLL at the remote. We had attributed PN511 correlation to Rosum only; Tarasov used it for
   **timing with a network backchannel**, which is nearer to this project than Rosum's positioning use.
4. **No published 78 km result** as of 2026-09-30 (searched twice; hits return only this paper, the NIST
   landing page, Pollastri 2024 and the NAB/NIST BPS ITM 2025 paper). A bounded negative, not an absence.

**Pollastri 2024** goes further on generality: any radio signal of sufficient bandwidth
*"regardless of its content and modulation"*, in a client-server SDR network, reaching **tens
of nanoseconds** — the same order as this project's first-generation target.

## What this means for the work here

**The common-view broadcast transfer idea is established, not novel**, and is being pursued
by well-resourced institutions. Anything claimed here should be positioned against these
results rather than against a blank field.

**Sharpened 2026-09-30, after reviewer AB pointed at Tarasov 2023 and the full text was read.**
**Two-clock broadcast time transfer is DEMONSTRATED PRIOR ART** — two receivers, two antennas, a steered
remote oscillator, 210 m, three days, TDEV ≈ 200 ps.

⚠ **AND THE INTERIM PAPERS ARE NOT TO BE POSITIONED AGAINST IT** (Bob, 2026-09-30, alongside charter v1.0's
*"Relationship between BBG and PTTI 2027 papers"*). Verbatim: *"I don't mind citing Tarasov et al., but there's
no need to position our survey work in relation to theirs. They didn't survey. And we're not claiming time
transfer (yet). … Similarly, Caleb's work is about producing calibrated time stamps for any purpose, not just
for BBG. If reviewers are benchmarking us against prior time transfer papers, then we have confused them and
it's shame on us."*

So the two interim papers are **not deltas against a transfer result**. One asks which of a metro's signals
exist and what each is fit for; the other asks whether a timestamp can be calibrated, for any purpose. Neither
claims a transfer, so neither is benchmarked against these rows — and a reviewer who reaches for that benchmark
is reporting a fault in our writing, not in their reading. An earlier version of this section answered Tarasov
row by row in a "what survives as ours" table, which is the framing Bob is ruling out: it concedes the
comparison by answering it. Removed.

What these rows **are** for is knowing the state of the art, not measuring ourselves against it — and two facts
from the full text earn their place on that basis alone. Tarasov's own disclaimer, that receiver delay was not
calibrated and that absolute accuracy would need differential delays measured and positions known to
centimetres, is the clearest statement in the literature that **calibrated timestamping is an open problem in
its own right**, made by the people whose link would benefit most from its being closed. And their 210 m
baseline being cable-tied is a fact about what has and has not been demonstrated at metro scale, which any
reader of this lineage should know.

⚠ **AND THE COMPARISON NOT TO MAKE.** Do **not** set this project's ATSC pilot **TDEV 0.023 ns @ τ = 1 s** (⚠ *corrected 2026-11-05: ch26 is TDEV 0.013 ns @1 s and ADEV 5.0e−12 @30 s, bounds vs the M600; `2026-09-02-ch26-ch27-overnight-recomputed.md`*)
against their **200 ps**: ours is one receiver against one GPS-disciplined local reference, so it bounds the
transmitter's short-term stability *and* our instrument floor jointly with the reference common-moded out,
while theirs includes differential propagation, two antennas, two front ends and a steering loop. Reading
23 ps as "10× better than NIST's link" is this project's own *scatter-in-an-output-is-not-noise-in-the-
instrument* error. The **defensible** comparison is against their **zero-baseline floor of 8–20 ps**, where
our 23 ps sits at the same order on consumer hardware — with the τ mismatch stated, not laundered: theirs is
at τ = 700 s to 2 days, ours at τ = 1 s, and their short-τ behaviour is dominated by their PLL. Making it
like-for-like needs our TDEV(τ) out to 10²–10⁵ s beside their Figure 9.

What remains distinctive is **the indoor case**. None of the above addresses delivering
calibrated time to a receiver with no sky view: the ambiguity ladder, carrying a calibrated
clock inside a building, and re-establishing the carrier integer in place. Their baselines
are short and outdoor — 210 m demonstrated, 78 km planned — where this project is
metro-scale and explicitly aimed at places the signal has to penetrate.

The other distinctive element is **calibrating consumer-grade receivers**: tying a
free-running low-cost SDR to a node timebase through an injected comb, rather than starting
from a disciplined instrument.

## On Burkhardt 1990 specifically

**No citing work was found.** Searched Semantic Scholar (which does not hold the paper at
all), Crossref (proceedings without a DOI are not indexed), and the reference lists of the
modern papers above — which cite **Tolman 1967** instead. A solo consultant publishing in a
conference proceedings without a DOI is effectively invisible to citation indexing, which
says nothing about the quality of the work.
