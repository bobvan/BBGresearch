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
| **2009** | Boehm, White, Mitchell, Powers, *"Clock Comparison Using Digital Television Signals"*, PTTI 2009 pp. 319–326 | The step from **analog to digital** television |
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
| Master and remote on a **common antenna** (residual noise floor) | **TDEV < 10 ps for τ > 100 s** |
| Master → remote, separate antennas, **210 m** baseline | ~200 ps |
| Planned | **78 km** baseline, comparing two UTC(NIST) realisations |

**Pollastri 2024** goes further on generality: any radio signal of sufficient bandwidth
*"regardless of its content and modulation"*, in a client-server SDR network, reaching **tens
of nanoseconds** — the same order as this project's first-generation target.

## What this means for the work here

**The common-view broadcast transfer idea is established, not novel**, and is being pursued
by well-resourced institutions. Anything claimed here should be positioned against these
results rather than against a blank field.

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
