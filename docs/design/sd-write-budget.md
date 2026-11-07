# SD-card write bandwidth is a budget, shared by everything a Pi host writes

**Decision (Bob, 2026-11-06):** until a host has better storage, design **backward from a budget of SD-card write
bandwidth** that every writer on the host shares: explicit writes (capture spools, logs, contobs) and implicit ones
(journald, filesystem journal, swap). USB SSDs are not ruled out for the long term, but they cost a USB port and add
hardware, so the default is to live within the card.

Author: the lead, 2026-11-07, from measurements on NewHat and MadHat on 2026-11-06. Tags: **[M]** measured, **[D]** derived,
**[A]** assumed.

## Why: a Pi 5 is badly unbalanced between compute and write bandwidth

| resource | rate | ratio to the card's sustainable write |
|---|---|---|
| SD card, sustained write we can live with | **~0.2 MB/s** (see the table below) [M] | 1 |
| SD card, write rate at which it still keeps pace, with multi-second queueing | ~1.5–2 MB/s [M] | ~10 |
| one RTL-SDR's raw IQ stream (2.048 MS/s × 2 bytes) | 4.1 MB/s [D] | ~20 |
| Pi 5 LPDDR4X memory bandwidth | several GB/s [A, vendor class] | ~10⁴ |

Bob's intuition holds, and the imbalance is large: **one dongle's raw stream is about 20× what the card can absorb without
hurting the host**. The CPU can demodulate and decode in real time. The card cannot store even one receiver's raw output.
So anything that writes raw IQ to the card at its capture rate will eventually stall the host.

## Measured: write rate against latency, same card model on both hosts

Both hosts run a **SanDisk SB32G (32 GB, manfid 0x03), dated 03/2020** [M]. "Mean wait" is the kernel's time-in-queue per
write request (`/proc/diskstats`, ms writing ÷ writes completed). It is the latency every writer on the host sees.

| host, configuration | SD write rate | mean wait per write | effect on the host |
|---|---|---|---|
| NewHat, pn511 every 30 s, 2026-11-06 | 1.9 MB/s | **~12 s** | bbgld disk_wait 44–139 s (>114,000 warnings); kernel `mmc_rescan` hung >120 s; contobs guard stopped; 14 LOCKED→HOLDOVER drops overnight (compounded by the exchange-daemon leak) |
| MadHat, pn511 every 30 s, 2026-11-07 01:0xZ | 1.4 MB/s | 8.5 s | bbgld disk_wait to 115 s; 10 kernel hung-task reports; contobs guard stops in October |
| MadHat, same, an earlier 60 s window | 0.9 MB/s | 2.8 s | |
| NewHat, pn511 every 240 s, over one full 240 s cycle | 0.42 MB/s | 2.5 s | no holdover drops; contobs running |
| NewHat, same, a 60 s window with no capture landing | 0.06 MB/s | 0.6 s | |

**The writers, measured per process over 120–240 s [M]:**

| writer | NewHat (240 s cadence) | MadHat (30 s cadence) |
|---|---|---|
| radio worker (`bbgld_radio`, the capture spool) | **367 kB/s** | **1336 kB/s** |
| journald | 20 kB/s | 16 kB/s |
| contobs | 12 kB/s | 11 kB/s |
| bbgld (dense logs, state) | 9 kB/s | 11 kB/s |
| everything else | < 5 kB/s | < 25 kB/s |

**The spool is 90–95 % of all writes.** The cause is structural: bbgld writes **every** capture to the spool on the SD
card, decodes it, and deletes it after its TTL unless it is kept (1 in `keep_every_k`). So write bandwidth equals capture
bandwidth, although almost nothing is kept. Sizes [M]: a pn511 tune is 8.19 MB (4,096,000 samples × 2 bytes), so a 5-tune
session is 41 MB; a watermark tune is 24.6 MB, two per proof.

| schedule item | capture bytes per period | rate |
|---|---|---|
| pn511 every 30 s | 41 MB / 30 s | 1.37 MB/s |
| pn511 every 240 s | 41 MB / 240 s | 0.17 MB/s |
| watermark-proof every 300 s | 49 MB / 300 s | 0.16 MB/s |

So at 240 s **the watermark proof writes as much as pn511**, and between them they still put about 0.35 MB/s on the card,
with second-scale waits. 240 s is a relief, not a fix.

## Does more RAM fix it? No for writes; yes if the design stops writing transients

**Bob's intuition is right for any data that is written to the card: RAM only defers the write.** Both hosts run the
Debian defaults: `vm.dirty_ratio` 20 %, `dirty_background_ratio` 10 %, `dirty_expire_centisecs` 3000 [M]. So dirty pages
older than 30 s are flushed whatever the RAM size, and every byte written still crosses the card. The evidence is MadHat:
8 GB of RAM and almost no dirty data held (Dirty 60 MB, Writeback 24 MB), yet at 1.4 MB/s the same card shows 8.5 s waits and
115 s disk_wait. A larger page cache absorbs one burst; it cannot raise the card's sustained rate. Swap is zram on both
hosts [M], so swap is not an SD writer today. It would become one if anyone moved it to the card.

**Where 8 GB genuinely beats 2 GB is a design that keeps transients in RAM.** If the spool lived in RAM (tmpfs), with only
kept captures copied to the card, the card would see only the kept fraction, about 1/31 of pn511 and 1/48 of the watermark
at today's settings: ~0.01 MB/s. The RAM needed is the spool's working set, capture rate × TTL [D]:

| schedule | capture rate | working set at the 600 s TTL | fits 2 GB (NewHat, ~1.3 GB free) | fits 8 GB (MadHat) |
|---|---|---|---|---|
| pn511 240 s + watermark 300 s | 0.33 MB/s | ~200 MB | **yes** | yes |
| pn511 30 s + watermark 300 s | 1.53 MB/s | ~0.9 GB | **no** (marginal at best, with bbgld and arms ~0.6 GB) | **yes** |
| the same with a 120 s TTL (decode finishes well inside it) | 1.53 MB/s | ~180 MB | yes | yes |

So the evidence that would talk Bob out of his intuition exists, but only for a changed write path. With today's
write-everything spool, 8 GB just postpones the stall, as MadHat shows. With a RAM spool, 8 GB allows the 30 s cadence
and 2 GB does not, unless the TTL is cut to what decoding actually needs.

## Spend CPU to save writes (Bob, 2026-11-07)

**The cores are idle, and the load average is disk wait.** Measured over one minute on each host, 2026-11-07 [M]:

| | MadHat, pn511 30 s | NewHat, pn511 240 s |
|---|---|---|
| CPU busy, per core | 8–16 % | 1–7 % |
| iowait, per core | 40–63 % | 6–17 % |
| tasks in uninterruptible disk wait, mean (max) | 7.3 (14) | 1.7 (8) |
| load average | 9–10 | ~2 |

The blocked tasks are our Python processes, the ext4 journal thread (`jbd2`) and block-layer workers. So the load average
counts **processes waiting on the card**, not work for the CPU, and on both hosts three of four cores are free. That is
the imbalance in its operational form, and it sets the design direction:

1. **Spend CPU to reduce writes, everywhere.** Any write stream that can be shrunk by computing first should be.
2. **Application-level reduction always beats stream compression.** Piping a writer through `zstd` is the obvious first
   step and costs little, but noise-like raw IQ barely compresses, while demodulating it does: a PN511 session is 41 MB
   of IQ and a few hundred bytes of observation. **Favour real-time analysis and demodulation of raw IQ, so that a given
   observation produces the fewest bytes written.** Keep raw only as a deliberate, budgeted sample (CLAUDE.md: *retain a
   SAMPLE of the raw*).
3. **Stream raw IQ between cores through shared memory**, never through files on the card. A producer/consumer pipeline
   of real-time stages (capture, channelize, demodulate, estimate) runs entirely in RAM and on the idle cores, and only
   its results reach storage. This is the streaming model GNU Radio uses (its blocks pass sample buffers between threads
   through shared memory), and it is the architecture this imbalance favours. Bob raised GNU Radio's streaming model
   earlier for this reason.
4. **Review every write stream** on a host for a CPU-for-bytes trade: the spool (here the big one), the dense EXTINT and
   latency logs, journald, contobs's per-segment files. Rates in the writer table above; the spool is 90–95 % today.

## The budget, and the rules that follow

**Budget: 0.2 MB/s sustained per host, averaged over any 10 minutes, all writers together** [D, set from the table: the
card's queueing stays sub-second there]. Bursts are fine if they drain within the same window. At 40–50 MB per capture
set, the card absorbs one set in roughly 30 s, which is why a capture landing every 30 s never drains.

1. **Before adding a writer on a Pi host, put its rate in this budget.** Capture items: bytes per period ÷ period. Logs:
   measure them. A writer that needs more than the remainder needs a different design or different storage.
2. **Never write transient raw IQ to the card at capture rate.** Capture to RAM, decode there, and copy only what is kept.
   Survey found the same failure as **silent sample loss** on TimeHat on 2026-11-06 (raw 4.8 MB/s to the card dropped
   samples in 7 of 10 windows; `/dev/shm` fixed all of them), recorded in `docs/reference/rtlsdr-gotchas.md`.
3. **Size RAM spools to their working set** (rate × TTL), and set the TTL from decode time, not convenience.
4. **Keep the card well below full.** Write latency also degrades with fill (MadHat 74 % vs NewHat 51 % in October, same
   card, ~7× the worst wait) [A, consistent with that pair].
5. **Watch it:** bbgld's `disk_wait` latency warnings and the kernel's hung-task reports are the alarms; `/proc/diskstats`
   mean wait is the gauge.

## What changed on 2026-11-06/07, and what is next

- NewHat: pn511 30 → 240 s (keep_every_k 248 → 31), 2026-11-06 23:04Z, with a reboot. MadHat: the same at its contobs
  segment boundary, ~02:50Z 2026-11-07. Common view stays on the 240 s grid.
- **Decided (Bob, 2026-11-07): rev A Pis get 4 GB, and bbgld gets a RAM spool** that writes only kept captures to the card
  (the lead building it). A USB SSD for the spool is not the default. The HAT design records the same requirement (`hat-and-injector-architecture.md` H-SW-6,
  Hardy, main 97d0981). With a RAM spool and a 120 s TTL, both hosts could go back to a 30 s cadence inside the budget.
- Both cards are the same 2020 part, and SD exposes no wear counter, so "worn" is unproven without a card swap.
