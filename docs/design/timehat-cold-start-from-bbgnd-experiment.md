# Experiment plan: TimeHat cold-started by bbgnd, its PPS watched on a TICC

*The lead, 2026-12-17, from Bob's outline the same day. **A plan, not a registration**: each run gets its own registered
predictions before it starts. Marks: **[M]** measured (source cited), **[D]** derived, **[A]** assumed. Background:
[`stably-biased-anchors-and-the-indoor-clock.md`](stably-biased-anchors-and-the-indoor-clock.md).*

## What Bob asked

*Put TimeHat on the bench with just an indoor whip antenna and a connection to bbgnd, fed by MadHat and NewHat (NTS
optional). Boot it cold and ask bbgnd to set the clock. Watch its PPS OUT on a TICC that also gets the lab PPS, which is
a common reference because the lab PPS also goes into MadHat. Log TimeHat's confidence about UTC, and find the point at
which it would have started emitting a PPS if the squelch worked. Give it a dongle and let it pull time in through a
stably biased narrowband anchor; use the X310 for ATSC 3.0 only if needed.*

## What it tests that nothing has yet

London's remote-GNSS run steered TimeHat from another site's DAB observations, but **its per-signal biases were learned
from TimeHat's own GNSS before the loss**, so it was a holdover aid, "not yet time transfer to a clock that never had
GNSS" ([`2026-12-12` London page](../measurements/2026-12-12-london-remote-gnss-steering-a-clock-from-another-sites-dab-observations.md),
*What this does and does not show*). This experiment removes that: TimeHat starts with no time, no learned bias and no
GNSS, and everything it knows about UTC comes from bbgnd plus its own surveyed position and watermark. It measures:

1. **Accuracy against truth** once settled, and the **building excess** that no network can supply (TimeHat's indoor
   whip against the GNSS clocks' outdoor antennas).
2. **Time to usable time** from a cold boot.
3. **Whether its confidence is honest:** the PPS-out gate (GLOSSARY *PPS-out gate*) may open only when the clock's own
   uncertainty says so, and truth must then stay inside that uncertainty. This is the squelch tested before it is built.

## Setup

| part | what | notes |
|---|---|---|
| clock under test | TimeHat (Pi 5, Intel i226), at FoB0, indoors | its card dropped off PCIe three times in London: see *Before a multi-hour run* |
| antenna | an indoor whip, one RTL-SDR dongle in tuner mode | the dongle retunes between the signals below |
| watermark | TimeHat's own PHC: PPS on SDP0, 32 kHz comb on SDP3, through the one-line V1 injector that went to FiL1 with it (comb 1 kΩ + 15 pF, PPS 560 Ω + 33 pF), its branch into an SMA tee on the whip line, never straight into the dongle | inspect its joints first (LonSky's broke twice in transport). Established at the start of each run (RULE 2) and proved from the RF on THIS dongle at FoB0 (RULE 1): comb at the PN511 tunes, PPS at a quiet tune from 30 to 75 MHz, converter peak under 0.4. The i226's PEROUT edges sit on a 3.2 or 6.4 ns grid, not the i210's 8 ns, so f_m and anything derived from the 8 ns tick must be re-derived (CLAUDE.md, comb-analysis row) |
| GNSS | **none used.** Either unplug the F9P's antenna, or keep the F9P logging UBX-TIM-TM2 as a second truth that no software applies | Bob's choice. Logging-only is how London ran. Its time mark carries a hidden latch quantization of about 8 ns with no qErr (`2026-12-03-f9p-and-f10n-extint-latch-quantization.md`): a cross-check at 100 ns, not at 20 |
| network | bbgnd's /SIGNET mount (SigNetCorr for ATSC 1.0 PN511 ch19, ch24, ch33, today from MadHat and NewHat); NTS optional | caster credentials stay off the repository |
| PPS OUT | a **buffered copy of SDP0**: a small CMOS fan-out (for example a dual 74LVC buffer on 3.3 V) fed from SDP0's SMA, one output to the injector and the other through about 50 Ω series into the TICC | not a second pin: the i226 has two periodic outputs and the watermark uses both, and assigning one to another pin moves it rather than copying it (Hardy). The buffer keeps the TICC cable off the injector and protects the pin (a bare pin into 50 Ω runs tens of mA). It changes the watermark's source, so RULE 1 is re-proved after fitting it |
| truth | a TICC: channel A the lab PPS (GNSSDO+, the same distribution that MadHat's SDP2 witnesses), channel B TimeHat's PPS OUT | record both cable delays; the TICC's zero is the lab PPS, good to a few ns of UTC via GPS [A]. TimeHat's edge sits on the i226's 3.2 or 6.4 ns grid, so the series carries an edge-quantization sawtooth of up to one tick [D]: name it beside any few-ns result |

**Phase 0, before any cold start:** run TimeHat on its own F9P (`tm2servo`) for an hour and read the TICC. That
calibrates the truth path's constant (cables, buffer, pin, PHC-to-PPS) against GNSS on this bench, so later TICC readings
are errors against UTC via GPS rather than against an unknown offset. **The F9P needs a sky-view antenna for this** (a
split from a roof antenna); an indoor GNSS solution would calibrate against its own multipath bias (Hardy).

**Before a multi-hour run (Hardy):**

- reseat the PCIe ribbon at both ends, latches fully closed, no kink, the HAT on its standoffs, and no hands near it
  during a run;
- read `config.txt` for a forced Gen3 link and the link's ASPM state (`lspci` LnkCtl); returning to Gen2 or disabling L1
  for the run are host changes on a box shared with PePPAR-Fix, so they need Bob's go and a word to PePPAR-Fix;
- run on the 5 V 5 A supply and log `get_throttled`;
- **a `link lost` ENDS that run.** Recovery restarts the PHC from system time, which is a new cold start; never splice
  across it. The TICC is itself a detector: the PPS stops.

## The signal chain from a cold start

A cold start is: PHC set from the host clock at zero adjustment, pins established, no stored offset or bias except
TimeHat's surveyed antenna position and the transmitters' positions. Every second of time it has after that comes from
the chain below.

| link | gives | arm A (NTS allowed) | arm B (Bob's hope: broadcast only) |
|---|---|---|---|
| which second and which 12 ms | the coarse anchor | NTS, ms [M: bbgad@ntp runs on both hosts] | an **HD Radio** frame edge, labeled, its bias published by bbgnd |
| which comb edge is the second | the watermark's coarse time | TimeHat's PPS at a quiet tune from 30 MHz up | same |
| the PN511 field, to tens of ns | fine time | bbgnd's SigNetCorr plus TimeHat's own PN511 observations (`bbgad@pn511`, `bbgad@signet`) | same |

- **Arm A uses parts that exist.** bbgnd publishes the three PN511 SigClocks now, and the signet arm is live, though
  observe-only.
- **Arm B needs new work, moderate in size (Survey):** (a) commit her HD Radio timing tool with selftests, and the
  nrsc5 timing patch as a patch file (both unversioned today); (b) `bbgad@hdradio`: per station about 10 s at 1.488 MS/s
  in tuner mode, raw in `/dev/shm`, writing only the station, the ALFN label and the edge against the watermark, which
  fits the SD write budget; (c) bbgnd: a SigNetCorr per HD Radio station (label integer plus sub-frame offset, minus the
  path), with its age and a step detector on both parts. The coarse role needs only the ms class, which HD Radio gives
  with orders to spare even on a dongle. Start with GPS-locked stations that held to a few µs over a night and are
  decoded by both GNSS clocks; leave out any station that has stepped. In Chicago HD Radio is the narrowband labeled
  anchor; DAB is not on air here, and ATSC 3.0 needs the X310's 6 MHz.
- **Step 0 for arm B:** a 10-minute HD Radio look on TimeHat's own whip and dongle, before anyone builds it. Whether an
  indoor whip decodes HD Radio there at all is the open risk (Survey offers to run it once TimeHat is set up).
- **The integer must come from the chain, never from the filter.** The signet arm today unwraps its phase to the cell
  nearest the KF's own prediction, which is circular at a cold start (CLAUDE.md, *let a WRAPPED arm vote against… the
  estimator that supplies its integer*). In this experiment the KF has no prediction worth trusting until the chain has
  supplied one.

## What is logged

- Every second: the TICC difference (truth), and TimeHat's estimate of its own offset and its 1-sigma uncertainty.
- Every observation: arm, accepted or refused, residual.
- Health: pins, PCIe link, PHC adjustment, dongle state, bbgnd freshness.

From these, offline, for gate thresholds of 1 µs, 100 ns and 20 ns:

- **time to open:** first second at which the claimed uncertainty is under the threshold;
- **honesty after open:** the fraction of seconds with truth outside 2 sigma (should be about 5 %), and the largest miss;
- **false opens:** any second the gate would be open while truth is outside the threshold.

## What to expect [D]

- bbgnd's SigNetCorr phase sd read 107 to 127 ns per SigClock at 22Z on 12-17 [M, bbgnd state]. A first run therefore
  lands in the 100 ns class unless several channels and longer averaging bring it down.
- The common-view floor for PN511 is 15 to 17 ns from 4 to 16 min [M, GLOSSARY *SoOP floor*]. Reaching 20 ns needs that
  floor plus a small building excess.
- Position contributes about 10 ns per 3 m of error; the watermark's receiver delay about 2 ns.

## Two caveats on the geometry

- **TimeHat shares FoB0 with MadHat**, so with MadHat in the SigNetCorr most propagation error is common and the result
  is flattering. A second, dev bbgnd (`bbgnd_dev.py`) fed by **NewHat only** gives a true between-site baseline (FoB1 to
  FoB0) with the live bbgnd untouched. Run both; the difference is the baseline's cost.
- **The building excess does not cancel in either**, because TimeHat's whip is indoors and the GNSS clocks' antennas are
  not. That is the quantity the design note needs.

## Open questions before it starts

1. **TimeHat's availability.** It is shared with PePPAR-Fix and a hand-back was pending; confirm with them before taking
   it.
2. **Software on TimeHat:** bbgld (the production path, which needs an i226 pin layout and a start with no local GNSS)
   or the London loop (`tools/remote_gnss/`) extended with SigNetCorr and an uncertainty estimate. Hardy and Caleb to
   say which is closer.
3. **Which TICC,** and where its two cables run; and a PPS buffer (a spare 1-in-N PPS distribution amplifier would do,
   but not the lab GNSSDO+ amplifier, which carries the wrong source). The TICC's input impedance is not recorded [A];
   if it is 50 Ω terminated, the buffer is mandatory.
4. **The F9P:** unplugged, or logging as a second truth.
5. **Arm B:** a go for the HD Radio arm on a GNSS clock and in bbgnd.
