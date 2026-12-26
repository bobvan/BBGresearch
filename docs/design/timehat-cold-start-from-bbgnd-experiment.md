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

London's network-GNSS run steered TimeHat from another site's DAB observations, but **its per-signal biases were learned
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
| PPS OUT | a **buffered copy of SDP0**: a small CMOS fan-out (for example a dual 74LVC buffer on 3.3 V) fed from SDP0's output, one output to the injector and the other through about 50 Ω series into the TICC | not a second pin: the i226 has two periodic outputs and the watermark uses both, and assigning one to another pin moves it rather than copying it (Hardy). The buffer keeps the TICC cable off the injector and protects the pin (a bare pin into 50 Ω runs tens of mA). It changes SDP0's load (a load change on SDP0 moved the comb 3.5 dB through a resistive combiner on 09-27), so RULE 1 is re-proved after fitting it |
| truth | a TICC: channel A the lab PPS (GNSSDO+, the same distribution that MadHat's SDP2 witnesses), channel B TimeHat's PPS OUT | record both cable delays; the TICC's zero is the lab PPS, good to a few ns of UTC via GPS [A]. Match the two edges at the TICC (amplitude, rise time, threshold) and record both rise times. TimeHat's edge truncates onto the i226's 3.2 or 6.4 ns grid with a phase that depends on `adj`, and it can PARK at one value for long periods (at `adj` = 0 it never moves) [D, Caleb]: budget it as a bias of up to one grid step, which Phase 0 absorbs only if the phase is the same then and later, not as noise that averages |

**Phase 0, before any cold start: calibrate against the LAB PPS, not the F9P** (Caleb). Run `ts2phc` on TimeHat from
the lab PPS into a free EXTTS pin (SDP1 or SDP2) for an hour and read the TICC. That gives the pin, buffer and cable
constant directly, against the same edge the TICC uses as its zero, so later readings are errors against the lab PPS
rather than against an unknown offset. Before the lab PPS goes into either pin (Hardy):

- **find which pin is free on the BOARD, not just in sysfs.** In London SDP1 was marked input-only on TimeHat
  (`/etc/bbg/sdp-no-output`), which suggests the board routes something else to it (perhaps the GNSS slot's PPS). Two
  drivers on one pin is the failure LonSky had. Find what else is on SDP1 and SDP2 and use the one with nothing on it;
- **check the level.** An i226 SDP is a 3.3 V pin, and the lab PPS amplifier's output level is not in our record. Measure
  it at the end of the cable, or read the amplifier's spec, before connecting, and fit about 1 kΩ in series at TimeHat's
  end in any case: it limits current if the level is high and damps ringing on an unterminated line (ringing on a slow
  PPS edge gave LonSky extra edge pairs);
- **validate one event per second on the rising edge.** TimeHat's `igc` carries PePPAR-Fix's edge-check parameters, and
  one EXTTS event per pulse was measured there, while the usual i210 `ts2phc` setup (both polarities plus a pulse width)
  assumes two. Confirm exactly one event per second, on the rising edge, against the lab PPS before it serves as truth.

**Phase 0b**, only if the F9P stays as a second truth: an hour on the F9P
(`tm2servo`), which measures the F9P's own antenna, cable and receiver bias against the lab PPS. It needs a sky-view
antenna (a split from a roof antenna); an indoor GNSS solution would calibrate against its own multipath bias (Hardy).

**Two references, reported apart (Caleb).** The network's UTC comes from MadHat's and NewHat's own GNSS, not from the lab
PPS. Log MadHat's lab-PPS witness (its SDP2) through every run, and report TimeHat against the lab PPS and the network
against the lab PPS separately. NewHat at FoB1 has no lab witness, so a result from the NewHat-only bbgnd carries NewHat's
receiver and antenna bias unmeasured: it is "against NewHat's UTC" unless that bias is bounded or calibrated.

**Before a multi-hour run (Hardy):**

- reseat the PCIe ribbon at both ends, latches fully closed, no kink, the HAT on its standoffs, and no hands near it
  during a run;
- read `config.txt` for a forced Gen3 link and the link's ASPM state (`lspci` LnkCtl); returning to Gen2 or disabling L1
  for the run are host changes on a box shared with PePPAR-Fix, so they need Bob's go and a word to PePPAR-Fix;
- run on the 5 V 5 A supply and log `get_throttled`;
- **a `link lost` ENDS that run.** Recovery restarts the PHC from system time at zero adjustment with the pins dead,
  which is an unplanned cold start; never splice across it. The TICC is itself a detector: the PPS stops.
- raw IQ goes to a RAM spool, never the SD card (Survey saw silent sample loss on TimeHat writing raw to the card); and no
  remote USB power cycle to un-wedge the dongle unless TimeHat's network is wired.

**The i226 watermark at a cold start (Caleb).** Nothing yet validates it at 20 to 100 ns: London steered this i226 to
0.63 µs, not to ns. So:

- **order:** step the PHC (host time plus the 37 s TAI offset) FIRST, then establish and prove the pins. A step killed the
  frequency-mode comb on the i210 (09-28) and is untested on the i226. After arming, only slews; any later step is a
  re-arm, a re-proof and a logged event;
- **`adj` = 0 is suspect:** on the i210 a free-running PHC at exactly zero adjustment showed a fake 1.0 ns edge
  displacement, and the i226's half-period is also a fractional number of grid steps. Trust no comb fine time until
  `adj` has left 0, and record `adj` with every capture;
- **free grid resolution:** a cold start sweeps `adj` from 0 to the crystal's correction by itself, which is the one
  thing that separates the 3.2 from the 6.4 ns grid. Log `adj` and the comb's sideband offsets during acquisition;
- **the dongle's crystal:** record its offset and keep the PHC a few ppm away from it, or the sampling-clock beat
  (GLOSSARY *f_sb*) slows and fine time degrades;
- **anything that assumes the 8 ns tick** (sideband-order identification, the f_m prediction, M·f_m) is re-derived before
  any ns claim at UHF.

## The signal chain from a cold start

A cold start is: PHC set from the host clock at zero adjustment, pins established, no stored offset or bias except
TimeHat's surveyed antenna position and the transmitters' positions. Every second of time it has after that comes from
the chain below.

| link | gives | arm A (NTS allowed) | arm B (Bob's hope: broadcast only) |
|---|---|---|---|
| which second, and which PN511 field (half-cell 12.1 ms) | the coarse anchor | NTS: it must be good to about 4 ms (the 3× allowance); measure it, do not assume it | an **HD Radio** frame edge, labeled, its bias published by bbgnd |
| which comb edge is the second (the comb cell, half-cell 7.8 µs) | the watermark's coarse time | TimeHat's PPS at a quiet tune, carried to the UHF capture by an **unbroken sample count** | same |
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
- **There are TWO integers, and the chain must supply both, never the filter (Caleb).** The signet arm today unwraps
  its phase to the comb cell nearest the KF's own prediction, which is circular at a cold start (CLAUDE.md, *let a WRAPPED
  arm vote against… the estimator that supplies its integer*).
  - The **PN511 field** (24.2 ms) comes from NTS or HD Radio, easily.
  - The **comb cell** (15.625 µs) NTS can never supply. TimeHat's PPS at a quiet tune resolves it for a UHF capture only
    if the HF epoch and the UHF capture share one unbroken sample count (a dongle has no timestamps; host time is good
    to ms). `tools/contobs.py` already retunes inside one continuous stream, and a retune shifts the sample count by about
    2 µs, which it closes with the PN511 field train across the epoch. Make "no drop between the HF epoch and the UHF
    capture" a logged check. Without it, the comb cell needs a µs anchor good to about 2.6 µs, which HD Radio's steadiest
    stations meet only marginally.

## What is logged

- Every second: the TICC difference (truth), and TimeHat's estimate of its own offset and its 1-sigma uncertainty.
- Every observation: arm, accepted or refused, residual.
- Health: pins, PCIe link, PHC adjustment, dongle state, bbgnd freshness.
- **Which multipath component is locked (Caleb).** `contobs` acquires on the EARLIEST candidate path (an assumption it
  records) and then tracks the one nearest its prediction; at FoB1 ch33 already showed two paths 1.03 µs apart within
  1 dB. Indoors on a whip the multipath will be worse, so which path is locked is part of the building excess this run
  measures, and it can flip at any relock after an epoch. Log the per-field candidate count, relative level and
  alternative, and every `epoch_shift`, beside the TICC, and score the building excess per locked path, or a path flip
  reads as a step in the excess.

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
  FoB0) with the live bbgnd untouched. Run both; the difference is the baseline's cost, with NewHat's own GNSS bias in
  it unless bounded (above).
- **The building excess does not cancel in either**, because TimeHat's whip is indoors and the GNSS clocks' antennas are
  not. That is the quantity the design note needs.

## Open questions before it starts

1. **TimeHat's availability.** It is shared with PePPAR-Fix and a hand-back was pending; confirm with them before taking
   it.
2. **Software on TimeHat (Caleb's recommendation):** the London loop (`tools/remote_gnss/`), extended with SigNetCorr
   input, the two integers above and an uncertainty, for **Phase 1** (accuracy, building excess, time to usable time, the
   uncertainty scored offline): it has already steered this i226 for 8.25 h. **bbgld** for **Phase 2**, once it has an
   i226 pin layout, a start with no local GNSS and a fixed signet unwrap: it is the product, and the gate-honesty test is
   ultimately its test.
3. **Which TICC,** and where its two cables run; and a PPS buffer (a spare 1-in-N PPS distribution amplifier would do,
   but not the lab GNSSDO+ amplifier, which carries the wrong source). The TICC's input impedance is not recorded [A];
   if it is 50 Ω terminated, the buffer is mandatory.
4. **The F9P:** unplugged, or logging as a second truth (then Phase 0b, with a sky-view antenna).
5. **Arm B:** a go for the HD Radio arm on a GNSS clock and in bbgnd.

## Addendum, 2026-12-18: three traps from the first day the arms ran (Survey)

Arm B is built (`src/bbg/bbgad_hdradio.py`, `src/bbg/bbgad_atsc3.py`, `bbgad_remote.py`; the HD Radio timing tool and
the nrsc5 patch are committed, `tools/hdfold/`, `tools/nrsc5/`). The first day it ran on TimeHat and MadHat produced
three failures that an arm design should expect, each measured and each fixed on `main` the same day.

| trap | what happened | mechanism | fix |
|---|---|---|---|
| **one capture, several events** | each arm solved the same 790 MB capture five times, and the later attempts found the raw expired (the spool TTL is 280 s; one attempt took 4.5 min) | bbgld emits one capture event per SEGMENT of a sequence, all naming the same iq file; the pn511 path wants it that way | the arms keep the last 64 iq paths processed and skip a repeat (12-18, main `0d8aabb`) |
| **whole-segment arrays** | MadHat (8 GB) was OOM-killed and watchdog-reset two minutes after both arms started on the first 10 MS/s capture; TimeHat's kernel killed the HD arm at 2.8 GB on a 6 MS/s one | MEASURED on gt, fresh process per path, synthetic segments at the Airspy R2's sizes: the HD channelizer of one 13 s block at 10 MS/s peaked at **6.69 GB** (the whole X segment as complex64 at 28 B/sample, then a complex128 mixing exponential of the whole block); the ATSC 3.0 analysis of a 5 s segment at 2.64 GB | stream the first stage from the memory map in chunks (4 M samples; 1 s): **1.01 GB** and **0.77 GB**, outputs identical to the whole-segment code (asserted in both selftests); and a memory gate before the solve and each station: free memory minus the arm's declared need must leave a 1.5 GB floor or the capture is refused and the gate's numbers recorded (main `7198818`) |
| **a dead segment hangs the search** | the memory gate's own test hung for 600 s on its default-floor case | the bootstrap finder's threshold is a multiple of the median correlation; on an all-zero segment (a stalled receiver, a test file) the median is zero, so EVERY sample passes and the pairwise-spacing loop runs over millions of candidates. A stalled Airspy would have looked like a slow arm at 100 % CPU for hours | no marks when the floor is zero, and candidates capped at the 20,000 strongest (same commit) |

Two lessons that outlive the fixes. **A test of a reconnect or event loop must have the failure's shape:** the arms' first
spin (29,755 reconnects in six minutes when bbgld refused their hello) did not reproduce in a harness that closed the
socket before reading the hello, because the arm's send then failed into the branch that already slept; it reproduced
when the harness consumed the hello first. **And a gate's test finds other bugs:** the dead-segment hang surfaced only
because the memory gate was tested on a capture of zeros, the input nobody writes a decoder for.

### Addendum, 2026-12-18 evening: the HD label that never came, and where it was lost (Survey)

On the arms' first day no HD Radio mark carried its label. MadHat's records explained themselves (zero PIDS blocks
decoded on every station, a level question for the bench). TimeHat's did not: its one station at 106.7 MHz decoded PIDS
with lock 1.0 in eight of nine marks, three to eight complete frames per capture, and never an ALFN. The label needs
the sixteen two-bit PIDS fields of a frame, each behind its own CRC, and I had read the failure as probability: all
sixteen good in one frame is p^16 in the per-block success rate, 18 % at p = 0.9 and 3 % at 0.8, where the 12-17 survey
rows that labelled every time had p = 1.0. That reading was right and it was not the cause.

The cause was in the parser. nrsc5 prints one `HDT PIDS` line per decoded block; the arm kept only the FIRST line per
block counter for the whole capture (a comment claimed one per capture, which the patch never did) and attached it to
every frame. So one failed CRC in the first frame denied the ALFN to every later frame, however clean, and a capture's
label probability was p^16 of its FIRST frame only, with the later frames unable to help. Nothing was wrong with any
number the arm printed: lock_frac, n_pids_ok and the frame count were all correct, and the records that would have shown
sixteen good blocks in a later frame were written only for labelled marks, so the defect hid behind its own gap
(`computed, then dropped`: the local record now goes out for every mark, label or not, since 7ac670e).

Fix, in 343d253 (main 58c2c64): every PIDS line is kept and the j-th with counter bc maps to the j-th block with that
bc, as both are printed; and the ALFN is assembled ACROSS the capture's frames. The counter increments by one per frame,
so field k of frame m is ((A + m) >> 2k) & 3: A is solved from the low field up, each field from any frame that decoded
it, with the carry the solved lower fields determine; every decoded field of every frame is then checked against A and
one disagreement refuses the set. The label needs one good block per field in any frame instead of sixteen in one,
(1 − (1 − p)^F)^16: 99.5 % at p = 0.8 over five frames. Tested on synthetic PIDS (39 of 40 five-frame sets labelled at
p = 0.8; a corrupted field refused once) and MEASURED on the 12-16 X310 capture at 105.5 MHz, 10 MS/s: the arm from
main labels 7 of 9 stations and the fixed arm 9 of 9, every other figure identical, the two rescued being 102.7 and
106.7 MHz, the second of them TimeHat's station. A label-free HD mark now goes on the wire as well, flagged, and
bbgnd keeps it as a phase-only track (B mod one frame, 1.486 s) that cannot anchor the second until a label promotes it.

The lesson is the one CLAUDE.md already carries, in a form it did not: **a value kept once and reused is a default
wearing a measurement's clothes.** The first PIDS per counter looked like data, was data, and was applied to fifteen
frames it was never measured on. And the probabilistic reading was dangerous precisely because it was true: it
accounted for the symptom, so the parser was never suspected until the assembly code made me read it.
