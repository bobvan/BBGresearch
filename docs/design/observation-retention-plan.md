# Observation retention: rotate, decimate, delete — at the site, until we learn what the missing data costs

**Bob, 2026-10-05:** *"I don't mind bumping into a few missed benefits before we work out the perfect retention plan. We can
probably repeat a measurement if we discover we've lost the data. There should be a role for decimation. I'd rather not
burden host sites like FoB1 by pulling observations back here if we don't use them. Rotate, decimate, and delete until we
find what the missing observations are costing us."*

## The rule in one line
**Keep everything small forever, keep raw briefly, keep a decimated sample of raw longer, and pull back only what is asked
for — and log every deletion, so a missing observation is a known gap, not a silent one.** The deletion log is how we learn
the cost: when an analysis wants something that is gone, the log says it existed and when it went; we count those misses.

## Measured volumes (run10/run11/run12b)
2.048 MS/s × 2 s × 2 B = 8 MB per capture; run10's actual policy cost **1.05 GB/h per dongle** (0.63 of it the keep-every-
cycle tunes). A 32 GB card is ~a day of one dongle's raw. Sidecars and reduced products are kilobytes per capture.

## Tiers, per host (bbgld owns them; until then nightscan's flags approximate them)

| tier | what | where | lifetime | pulled to gt? |
|---|---|---|---|---|
| **0 hot** | full-rate raw IQ, every capture | tmpfs spool | **minutes** (until every subscriber has read it) | no |
| **1 sidecar + products** | operating-point sidecar, PSD/metrics, arm observations, servo CSV, deletion log | card | **forever** | **yes, nightly** (MB/day) |
| **2 narrowband extracts** | **decimated IQ around each carrier of interest** — pilots, FM 19 kHz pilot, PN511 at reduced rate, comb lines — at 1–20 kHz bandwidth | card | **weeks** | on request |
| **3 sampled raw** | full-rate raw, `keep_every_k` per tune (default 1-in-20; keep-tagged tunes per item) | card, rolling cap | **rolling: newest N GB, oldest deleted** (default 50 % of free card) | **on request only**, by path from the sidecar |
| **4 archive** | raw a result has cited, by explicit request | gt / Bob's destination | as long as the citing page exists | yes, deliberately |

**Decimation is tier 2, and it is the big lever.** A 2.048 MS/s capture holds one ATSC pilot in a few hundred Hz; extracting a
complex baseband at 2 kHz around it, with the extraction's own sidecar (centre, filter, decimation factor, the parent
capture's sample index), keeps that observable re-analysable at **~1/1000 of the volume**. Per-carrier extracts are what
re-analysis usually wants; full raw is what a *new* question wants, and tier 3 plus a repeat measurement covers that.

## Mechanics
- **Rolling cap, not a deadline:** delete oldest tier-3 raw when the card's free space falls below the floor; never let a run
  abort on disk (nightscan's disk-floor abort stays as the last guard).
- **Every deletion is logged** into the tier-1 deletion log: path, size, capture id, tier, reason. The sidecar of a deleted
  capture stays, so "this existed" is always answerable.
- **Pull-back is a request** (`bbgldctl fetch <capture-id>` later; `scp` of a named path now, by the requester), never a
  nightly rsync of raw. Tier 1 alone travels nightly.
- **Integrity:** anything moved off a host is sha256-verified both sides before the source copy is deleted (run7's 0-byte
  verify file sat two days; that is now a check, not a habit).

## How we will know what it costs
Each time an analysis needs data that is gone, record a line in `docs/measurements/README.md`'s retention ledger: what was
wanted, which tier would have had it, and whether a repeat measurement replaced it. After a month the ledger says whether
k, the cap, or the extract list is wrong — the plan is tuned by its misses, as Bob asked.
