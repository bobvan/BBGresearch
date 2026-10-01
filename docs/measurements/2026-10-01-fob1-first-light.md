# First light at FoB1: everything survived the move, and the UHF comb is swamped rather than lost

**2026-10-01T15:39:43Z, NewHat at FoB1, ⚠ NOT in its final position.** Bob carried the node from FoB0 this
morning and asked for a survival check and a few signals from both dongles. Two cycles of the standard 64-tune
plan on each dongle (`tools/firstlight.sh FoB1 … 2 90`), raw kept every cycle, ~3 minutes. Antennas **assumed**
unchanged across the move and **not verified by the agent**. Confidence: measured, but a 2-cycle sample at a
temporary position — availability and level figures here are first light, not a site characterisation.

## What survived

| | result |
|---|---|
| **DS3231 RTC across power-off AND transport** | ✅ the kernel set the clock from `rtc-ds1307` at **4.63 s**, to `2026-10-01T15:29:40 UTC`, **before any network**. This is what the RTC was fitted for on 09-30 and it is now proven across a genuine mains-off interval and a road trip |
| wall clock on the FoB1 network | ✅ `NTPSynchronized=yes`, **7 NTS servers reached** — the public server set works at the new site with no change |
| boot unit | ✅ `bbg-startup` enabled and active; both PEROUTs armed with `--align`; pins `2 0 / 2 1` before and after the run |
| USB stack | ✅ both dongles enumerate, **dvb modules loaded 0**, `usbfs_memory_mb` 1000 |
| capture health | ✅ 128 captures per dongle, **0 errors**, 2 opens per branch for 2 cycles (open-once working), 0 reopens |
| every direct-sampling row alive | ✅ LF/MF/HF medians vary cycle to cycle on both dongles — no dead ADC branch |
| disk | 13 GB free of 29 |
| SoC temperature | **38.1–39.7 °C**, against 43.6–48.5 at FoB0 indoors |

`firstlight_check.py` returns **FIRST LIGHT PASS on both dongles**, every criterion.

## ⚠ The one thing that is not yet right: the PHC was stepped without a GNSS cross-check

From the unit's own log, and it flagged itself correctly:

```
15:30:04Z  gate: ntsgate ok=True  clock error +100.1 ms  bounded +/-65 ms  agreeing=6
15:30:34Z  GNSS UTC: unavailable   REALTIME: 1790868634.529
15:30:34Z  DECISION: STEP -- NTS synchronized; GNSS unavailable -- SINGLE-SOURCE, flagged, no cross-check possible
15:30:35Z  PHC stepped: PHC - REALTIME = +36.999934 s (want +37)
15:30:45Z    step: only 0 usable samples (7 squelched) -- aborting
15:30:45Z  fine-step did not complete; the loop will pull in from the pulse offset instead
```

The receiver had not acquired one minute after a cold boot following transport, so **the coarse step came from NTS
alone and the GNSS-latched fine-step never ran**. It has acquired since — Bob reports the F9T's PPS LED blinking,
and the servo log independently agrees: **82,456 rows this run with phase inside ±1.3 µs and crossing zero**, which
only happens if TM2 is latching unsquelched pulses. So the PHC's **rate** is GNSS-steered now, while its **phase**
was never GNSS-latched at boot and is being pulled in by the loop, exactly as the unit said it would be.
**Consequence for any claim made from FoB1 captures today: the watermark's epoch is NTS-derived, good to tens of
ms, not ns.** Reference-free measurands (level over band median, occupancy, availability) are unaffected.
⚠ `adj` ran +24,025 → +26,219 ppb across the run — that is pull-in, **not** an oscillator measurement.

## Signals, both dongles

ATSC pilots ≥ 6 dB over the band median at 1 kHz RBW, **cycle 1 of 2 — a presence count, not an availability
figure**: **BBG0 21 of 30**, **NESDR1 22 of 30**. Strongest: NESDR1 ch22 **30 dB**, ch19 29, ch25 28, ch21 26;
BBG0 ch25 26, ch10/19/21 24, ch22 22.

**FoB1 looks a markedly better television site than FoB0.** NESDR1's ch22 pilot reads **30 dB here against
16.8 dB at FoB0 indoors** (run7, 179 cycles). Treat the direction as real and the magnitude as provisional: two
cycles, temporary position, whips unverified.

## The comb survived the move — proved from the RF, not from the pins

RULE 1: transport is a mechanical change, and this chain has flipped on mechanical events before. Per-capture fold
with the contrast decomposed (`tools/combcell_series.py`):

| tune | dongle | on-grid | floor | contrast | ≥ 8.0 dB | rivals 16 / 30 / 34 kHz |
|---|---|---|---|---|---|---|
| HF 10 MHz | BBG0 | 14.36 | 2.19 | **12.17** | **2 of 2** | 4.37 / 0.78 / 1.11 |
| HF 10 MHz | NESDR1 | 25.20 | 2.12 | **23.08** | **2 of 2** | 20.87 / 1.19 / 1.79 |
| ATSC ch22 | BBG0 | 24.55 | 23.96 | 0.59 | 0 of 2 | 0.35 / 0.39 / 0.34 |
| ATSC ch22 | NESDR1 | 28.15 | 23.68 | 4.47 | 0 of 2 | 2.48 / 0.75 / 1.07 |

**At HF the comb is present and strong on both legs**, with a structured rival spread (32 k and 16 k high, 30 k and
34 k at noise — a 32 kHz comb populates the 16 kHz grid too, so that pattern is the signature and a flat spread
would be the carrier masquerade). The injector, both pads, the splitter, both combiners and both whip connections
survived the trip.

**⚠ At UHF the contrast collapses, and the decomposition says the band did it, not the chain.** NESDR1 ch22 went
from 15.35 dB at FoB0 to 4.47 here — but its **comb line rose** 22.95 → 28.15 dB while its **floor rose 7.67 →
23.68, about 16 dB**. BBG0's floor rose 4.79 → 23.96. The comb is louder at FoB1 and the off-air band is louder
still. This is the reading rule the decomposition was built for: *a contrast falling with the floor rising is an
off-air band getting busier, not a weakening comb.* It is the same site property that gives FoB1 its better pilot
counts, seen from the other side — **a strong-signal site is a worse place to recover a weak injected reference at
the same frequency.** For FoB1 that sharpens the standing recommendation: a UHF comb reference here needs more comb
at UHF without more at MF, i.e. a high-pass in the leg, and the margin needed is larger than at FoB0.

## ⚠ Time to a steerable GNSS sample: the same on both boots, so the move did not slow it

Bob's hypothesis after the first boot was that the F9T took longer to lock because it had been moved, and that
re-locks should get quicker now the node stays put. **The data already in the servo log does not support it**, and
the measurement needed no bench time: `tm2servo` logs a row only for a sample that passes its `accEst` squelch, so
the first row of each run is the first timestamp good enough to steer from. Referred to power-on rather than to the
servo's own start — which is the step that changes the answer:

| boot | servo started | **first steerable sample** | `bbg-startup`'s one GNSS snapshot |
|---|---|---|---|
| temporary position, straight after transport | +70 s after power-on | **+118 s** | +59 s — *unavailable* |
| installed, after a ~10 min power-off | +113 s | **+114 s** | +90 s — *available, agreed to 32 ms* |

**+118 s against +114 s.** The apparent difference — 48 s of squelched samples on the first boot against 1 s on the
second — is **entirely an artefact of when the servo started looking**, which is set by how long the NTS gate took
(10 s on the first boot, 85 s on the second). One acquisition curve fits both: no UTC at 59 s, UTC readable by 90 s,
`accEst` good enough to steer by ~115 s.

⚠ **Every other run in the log shows a first steerable sample at 0–3 s, and none of those is a TTFF** — they are
supervisor relaunches on a host that stayed up with the receiver already tracking. The only two acquisition
measurements in the record are these two, and they agree.

**⚠ ANSWERED 2026-10-01 by the site, not by the data: FoB1 is an ATTIC installation**, so the sky view is
partially obstructed by the roof. That is sufficient to explain 76–118 s where clear sky would give 25–35 s cold, and
it makes the retention question secondary — a receiver under a roof is slow whether or not it remembers where it is.
It also means the sky view is **not cheaply improvable** here: it would need a cable to an outdoor antenna, where the
whole point of the attic is that no weatherproof enclosure is required. Two forward consequences: an attic is
**thermally harsh in summer**, which raises the value of the coupled temperature sensor already recorded in
`board-outline-and-enclosure.md`, and an attic is a genuinely interesting **intermediate** case for this project —
neither sky-view nor indoor, but partial — which is worth a site class of its own rather than being filed as one or
the other. The paragraph below stands as the retention analysis, now second in line behind the roof.

**What the retention question points at, and it is a hardware question.** ~115 s to a steerable sample after a *10-minute*
power-off **at an unchanged position** is what a cold or near-cold start looks like. The F9T is **USB-connected**
(`1546:01a9`, `/dev/ttyACM0`), so it loses main power whenever the host does; unless its board carries a coin cell
or supercap on **V_BCKP**, it discards almanac, ephemeris, last position and time on every power-down — and a
receiver that cannot remember where it is gains nothing from not having moved. **So the thing that would make
re-locks fast is backup power, not standing still.** Our record says nothing about whether that pin is backed up on
this board; checking it is a look at the hardware, or a query to the receiver when the port is not held by the servo.

**Cheap improvement for the next boots:** have the startup sequence *poll* GNSS with timestamps instead of taking
one snapshot at whatever moment the NTS gate happens to finish. One snapshot gave "unavailable" and "available" on
two boots whose receivers behaved identically — the snapshot timing, not the receiver, decided which word appeared
in the log. A short acquisition series per boot would answer this properly within a few power cycles.


## How FoB1 differs from FoB0 (run8, 10 cycles in the installed position)

**run8: 2026-10-01T16:19:38–16:45:16Z, installed position, 10 cycles × 64 tunes per dongle, 640 captures each,
0 errors, 10 opens per branch, 0 reopens.** adj 26,990–27,305 ppb, SoC 41.9–46.9 °C. Baseline is **run7** (FoB0
**indoors**, 179 cycles, 2026-09-30/10-01) — same host, same whips, same post-capacitor two-leg chain, so the chain
is held and the site is the variable. Both reduced in one pass with the **union satellite mask** so the same bins are
removed from both. **FoB1 IS AN ATTIC INSTALLATION** (Bob, 2026-10-01): *"it doesn't require a weatherproof enclosure because it's in
an attic. But that does compromise our sky view."* And the antennas are **confirmed**, retiring a three-day caveat:
*"the VHF whip is fully extended and the UHF whip is still about 2 cm above minimum. These are the planned values
IIRC."* A confirmation rather than a measurement — "about" and "IIRC" are his words and are kept.

⚠ **TWO CONFOUNDS, stated before the numbers.** (1) **run8 is MIDDAY and run7 was OVERNIGHT**, so for
**MF and HF** a difference cannot be split between site and hour — those rows are not a site comparison and an
overnight run at FoB1 is needed for them. (2) **10 cycles against 179**: run8's availability figures are coarse and
its medians have more scatter.

### ATSC pilots — fixed transmitters, line-of-sight, so this is the clean comparison

| dongle | site | UHF median | VHF median | pilots ≥ 6 dB | available ≥ 90 % of cycles |
|---|---|---|---|---|---|
| BBG0 | FoB0 | 16.30 dB | 1.60 dB | 15 of 30 | 15 of 30 |
| BBG0 | **FoB1** | **21.10** | **5.80** | **22 of 30** | **22 of 30** |
| NESDR1 | FoB0 | 10.30 | 8.80 | 22 of 30 | 18 of 30 |
| NESDR1 | **FoB1** | **17.30** | **10.60** | **24 of 30** | **24 of 30** |

**FoB1 is the better television site by +4.8 dB (BBG0) and +7.0 dB (NESDR1) of median UHF pilot contrast, and it
carries 22–24 of 30 channels where FoB0 carried 15–18.** VHF improves too, +4.2 and +1.8 dB. For the survey this is
the headline: the same hardware at a different address recovers a third more of the metro's pilots.

### Cellular is the largest change anywhere in the table

Band-median floors, so this is energy in band rather than a carrier level:

| tune | BBG0 FoB0 → FoB1 | NESDR1 FoB0 → FoB1 |
|---|---|---|
| 731 MHz | −39.9 → −22.0 (**+17.9 dB**) | −39.4 → −18.7 (**+20.7**) |
| 739 MHz | −34.2 → −20.5 (**+13.7**) | −33.9 → −19.3 (**+14.6**) |
| 875 MHz | −37.4 → −24.4 (**+13.0**) | −34.6 → −24.9 (+9.7) |
| 751 MHz | −32.3 → −24.2 (+8.1) | −29.7 → −22.0 (+7.7) |

**FoB1 sits much closer to a cell site than FoB0 does.** Both dongles agree on direction and roughly on magnitude,
which is what a genuine environmental difference looks like. Relevant to the survey because cellular beacons are one
of the ten classes — and to the **frequency-re-use caveat**, since a stronger cellular environment means more
transmitters beating in one channel, not a cleaner single carrier.

### The consistency check that makes the rest trustworthy

| | BBG0 | NESDR1 |
|---|---|---|
| LF 0.3 MHz floor | −52.2 → −51.7 (+0.5 dB) | −47.8 → −48.1 (−0.3) |
| MF 1 MHz floor | −52.0 → −51.7 (+0.3) | −48.6 → −49.0 (−0.4) |

**LF and MF are unchanged within half a dB across a 1,000-fold change in everything else.** Those bands are
dominated by the injected comb and the receivers' own noise rather than by off-air signal, so they *should* be
site-independent — and they are. **That is the control for this whole comparison**: the chain contributes the same at
both sites, so the differences above belong to the sites.

### Rows that are NOT a site comparison, and rows to distrust

- **HF: +8 to +9 dB at 10 MHz** on both dongles, +2 to +5 at 5–12.5 MHz. **Midday against overnight — not
  comparable.** Flagged rather than reported as a site difference.
- **Single-dongle swings**: FM 91 MHz **+19.8 dB on BBG0** and −2.2 on NESDR1; VOR/air 109 MHz **+10.7 on BBG0**,
  −0.5 on NESDR1; FM 99 MHz **−7.8 on BBG0**, +3.6 on NESDR1. **A change on one dongle and not the other is
  antenna- or multipath-specific, not a site property** — and BBG0's FM 91 floor at FoB0 was −44.8 against −25 to
  −33 for its neighbours, so the FoB0 value looks like the anomaly (a null) rather than FoB1's. Do not carry these
  forward without a second look.
- **NOAA and VOR away from 109 MHz, and the FM band on NESDR1, move by ≤ 3 dB** — effectively unchanged.

### ⚠ A refinement to the mask-width finding of §3d

Unioning **two servoed eras** produced **nine** satellite offsets — 4,568 / 4,600 / 4,600 / 9,136 / 9,200 / 9,200 /
13,704 / 13,800 / 13,801 Hz — because run7's and run8's `adj` differ slightly and each contributes its own ladder.
Several are within 50 Hz of each other, so the union **adds mask width without adding coverage**. The
amplitude-driven mask proposed in §3d fixes this too: near-duplicate windows collapse when the criterion is what is
measurably present rather than a fixed offset per era.


## Two faults in my own tooling, found by this run

1. **`firstlight.sh` reported `NO PHC SERVO PROCESS` on a host whose servo was running and converging.** `pgrep -a`
   matches the process *name*, and `tm2servo` runs as `python3 -u …/tm2servo.py`, so the name is `python3`. Fixed to
   `pgrep -af` with the reason in the script. **An acceptance script that reports a healthy precondition as absent
   is worse than one that omits the check, because the reader believes it.**
2. **My wait loop hung for 10 minutes on `pgrep -f nightscan.py` matching its own command line** — the documented
   `pgrep-pkill-self-match` trap, in memory since 2026-09-20, walked into anyway. The run had finished in 3 minutes.
   Use the bracket idiom or match on the end record, not on a pattern the waiting command contains.

## Next, at the final position

The ordered list is `docs/reference/host-commissioning.md` §8 from step 1, re-run after the node is installed:
wall clock, PHC **with GNSS present this time** so the step gets its cross-check and the fine-step completes, then
`firstlight.sh` with the real antenna description, then RULE 1 from the RF, then a site baseline whose levels can
be quoted.
