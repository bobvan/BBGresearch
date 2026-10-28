# Time-transfer campaign: first windows, and NewHat's load-sensitive crystal

**2026-10-11 · the lead · MEASURED · campaign running from 18:39Z (tools/ttcampaign.py on gt; method below)**

## What runs

Bob asked for continuous time-transfer tests that answer one question: how long would a local GNSS outage have to be for
a BBG clock to beat a TCXO, OCXO, double-oven OCXO or rubidium in holdover?

- **The cycle**, at interval i: both clocks on GNSS → MadHat in GNSS observe-only → both → NewHat in observe-only.
- **Intervals:** 5 / 10 / 20 / 30 / 60 min to start, chosen by Bob to prove the timing and the analysis first.
- **Observe-only** (bbgld deploy/2026-10-11h):
  - executive HOLDOVER;
  - EXTINT measured but not applied;
  - GNSS-auth arms refused (MadHat's GNSSDO+ PPS);
  - a mandatory expiry.
- **The truth log:** every edge goes to `gnss-shadow-YYYYMMDD.csv`, with the KF's predicted phase beside it.
- **The analysis** (`tools/ttanalyze.py`): BBG error = KF phase − GNSS phase, and XO error = the GNSS phase's departure
  from the window start.

## First windows (MEASURED; one each, so read them as the pipeline working, not as results)

| window | hold | BBG error rms at 30 s / 2 min / 5 min | free-running XO at 5 min |
|---|---|---|---|
| MadHat 18:29:36Z, 5 min (11h) | frozen PI integral, +14.2 ppb from need | 68 / 1,266 / **314** ns | 2,928 ns |
| NewHat 18:54:33Z, 5 min (11i) | 300 s average applied | 986 / 11,495 / 25,226 ns | 25,901 ns |

- **MadHat:** a broadcast session pulled the estimate back between 2 and 5 min: 1,266 → 314 ns.
- **NewHat:** every broadcast observation was refused, so the BBG error simply followed the XO.
- **Recovery after each window:** RECOVERING → slew of 2–6 s → LOCKED.
- **The control path:** the stop-time restore was verified live, both hosts restored at 18:39:29Z.

### The hold frequency (fixed in 11i, MEASURED)

- The first window held the frozen PI integral, 28,345.6 ppb. The frequency the window actually needed, from the truth
  phase slope, was 28,331.5: **+14.2 ppb** off.
- The mean applied frequency over the 300 s before the hold was −3.7 ppb off; over 120 s, +0.6 ppb.
- The KF has no control input, so a hold step is invisible to it until a broadcast session arrives.
- 11i holds at the 300 s average applied frequency in every HOLDOVER, not only in the test. Selftest HA (simulated at the
  live gains): integral 1.2 ppb rms against average 0.02.

## NewHat's crystal follows the session cycle (MEASURED)

Method: today's LOCKED stretches from the dense EXTINT log. The applied frequency (which tracks the crystal while locked)
has its 240 s running mean removed and is folded on t mod 240 s.

| | NewHat, 4.3 h LOCKED | MadHat, 3.0 h LOCKED |
|---|---|---|
| 240 s periodic component, peak to peak | **27.2 ppb** (SEM ~4.7) | 4.9 ppb (SEM ~2.3) |
| moves of >30 ppb within 60 s | **86** | 0 |
| largest 60 s move | **112 ppb** | 51 ppb |

- **The cycle:** NewHat's crystal frequency follows the 240 s capture/processing cycle. During the observe-only window it
  rose ~100 ppb within 100 s of the hold (truth phase rate 30 → 140 → ~90 ns/s).
- **The mechanism is open (inferred):** heat or supply load from the SDR capture and the CPU-heavy pn511 fold reaching the
  NIC crystal. NewHat sits on the outdoor table, MadHat in the lab, so the enclosure differs as well as the load.
- **What it costs:** broadcast time transfer resolves phase only mod the 15.6 µs cell, so between 240 s sessions the
  clock must stay within ±7.8 µs, i.e. hold frequency to better than **~32 ppb**. NewHat's crystal exceeded that within
  two minutes.
  - At +110 s the five broadcast arms agreed the clock had moved ~+7.0 to +7.4 µs, except ch33, which landed a cell away
    (−7.8 µs).
  - The KF, whose clock model (Q_FREQ 3 ppb²/s, from an indoor i210) allowed ~1.3 µs, refused them all.
- **For the product:** the timing oscillator must be isolated from the SDR and CPU load, or be a better class. For the
  charter's TCXO the bound to check is ~32 ppb per session interval under load. That's a requirement for Hardy's board.
- **Open in the filter:** in HOLDOVER, broadcast arms that agree on a move should be able to correct the clock rather
  than be gated, within the cell. Not built: it has to be wrap-aware, and on NewHat as it stands the move already
  exceeded half a cell.
