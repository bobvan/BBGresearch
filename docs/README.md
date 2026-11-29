# docs/ — the research record

This directory is the **durable, public-facing record** of what this project has
measured, derived, and decided. It is committed to the repository and is written to be
read by someone who was not present when the work happened.

## docs/ versus NOTES/

`NOTES/` is deliberately kept **out of the repository** (via `.git/info/exclude`). The two
serve different purposes, and the boundary between them is the same boundary that matters
for this repo going public:

| | `docs/` | `NOTES/` |
|---|---|---|
| **In git** | yes | no |
| **Audience** | a stranger reading it on GitHub | this project, this month |
| **Contains** | findings, methods, numbers, rationale | agendas, raw captures, leads, working state |
| **Test** | *"would this still make sense, and still be safe, published tomorrow?"* | everything else |

Concretely, a document belongs in `NOTES/` — not here — if it needs any of the following
to make sense:

- a **hostname, IP address, or filesystem path** from the working environment
- a **private URL** (rendered pages, dashboards, internal tickets)
- details of **specific third parties**, sites, or facilities
- an unchecked hunch, a to-do list, or a live scratch agenda

Raw capture files (`.csv`, `.log`, tarballs) stay in `NOTES/` too. What comes here is the
**result** — the number, how it was obtained, and what it means — not the bytes it came
from.

> **Why the boundary is strict.** This repository is intended to become public, and
> flipping a repository from private to public exposes its **entire history**. Anything
> committed once is exposed forever, even if a later commit removes it. So the question is
> never "is this file public yet" but "am I willing for this to be public permanently".

## Layout

```
docs/
  measurements/   what was measured, how, and what came out — including what failed
  design/         decisions and the reasoning behind them
  reference/      durable how-to and specification guidance
  papers/         a paper's skeleton and its claim register — never the numbers themselves
```

Two top-level syntheses index across all of the above rather than adding to it:
[`results-matrix.md`](results-matrix.md) — what each instrument number is and is not — and
[`carrier-viability-ledger.md`](carrier-viability-ledger.md) — what limits each surveyed
carrier, and what would move it.

## Conventions

**One result per document, dated in the filename.** `YYYY-MM-DD-short-slug.md`. A
measurement is a point in time; naming it that way stops later work silently overwriting
the record of earlier work.

**State the method well enough to be doubted.** Instrument, antenna, gain, sample rate,
duration, and the analysis applied. A number without its conditions is not a result. This
project has already produced several numbers that were invalidated purely by conditions —
an unnoticed 51.8% ADC clipping, a DC spike read as a carrier — and in each case the
conditions were what exposed the error.

**Record what did not work, and never delete a wrong result.** When a finding is
overturned, amend the original document in place with a dated correction and leave the
original claim visible. A record that contains only the successes misrepresents how much
confidence the successes deserve. Retractions are indexed alongside confirmations in
[`measurements/README.md`](measurements/README.md).

**Mark confidence.** Distinguish *measured* (observed, with conditions), *derived*
(computed from measured values or datasheets), and *assumed* (plausible, unverified).
Never let an assumption graduate to a fact without a note saying when and how.

**Cite primary sources.** Standards, datasheets, agency reports and peer-reviewed papers,
with URLs. Large reference PDFs are cached outside the repo, not committed.

## Relationship to the agent memory store

Durable knowledge from this project splits two ways. Distilled, agent-facing facts live in
a separate memory store; **human-facing prose lives here.** The two should agree. Where
this directory and a memory disagree, whichever cites a measurement with its conditions
wins.

## `docs/research/`

Added 2026-09-09. Standing research questions, kept separate from results and decisions: a
question, what is established, what is open, and the order to attack it. Where
`measurements/` records what was found and `design/` records what was decided,
| `registrations/` | registrations, amendments, deviations and scorers of the registered measurements, byte for byte as fixed before their data existed; never edited |
`research/` records what is still being asked. See [research/README.md](research/README.md).
