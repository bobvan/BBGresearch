# run10 — the first two-site overnight: FoB0 (MadHat/BBG1) and FoB1 (NewHat/BBG0 + NESDR1) from one UTC boundary

**2026-10-03 03:30:00Z → 12:00Z, both hosts.** Survey (measuring agent). Confidence **measured** unless marked. This
page records the run, the chain at each site, the **detection overlap** that defines the common-view set, and the
caveats the analysis inherits. **The phase-level differential analysis — integers from geometry, inter-receiver delay
per band, transmitter-vs-path wander — is the next block and is NOT in this page.**

## Why

Bob, 2026-10-02: *"If we look across different SoOP classes, know transmitter locations, and know BBG clock positions
from the NAV messages, could we constrain our integers?"* Two GNSS-disciplined sites with known positions and known
transmitter positions let geometry resolve the integer of every two-site differential observable whose half-cell
exceeds the geometry+calibration uncertainty (~tens of ns): PN511 and segment sync, FM pilot, VOR, NOAA, AM carriers
— everything but VHF/UHF carrier phase. The residual is then the inter-receiver delay difference per band, and
simultaneity separates transmitter-clock wander (common to both sites) from path/receiver (not).

## The two chains

| | **FoB0 — MadHat** | **FoB1 — NewHat** |
|---|---|---|
| receiver | **BBG1** (RTL-SDR Blog V3, Q branch) | **BBG0** (L leg) + **NESDR1** (U leg), as run9 |
| antenna | **VOR dipole** (horizontal VHF), lab | 72 cm whip (BBG0), 14.4 cm whip (NESDR1), attic; assumed unchanged since run9, not verified |
| watermark | **3 dB PPS pad, 13 dB comb pad** (Bob's values, **not stepped**) | 20 dB comb pad + cabled PPS (BBG0); 15 pF, no PPS (NESDR1) |
| reference | i210 PHC, **`ts2phc`** from the GNSSDO+ (= SXT-D) PPS on SDP2; applied adj ≈ +27.9 ppm, logged per cycle via a follower (adj = −freq) | i210 PHC, **`tm2servo`** from the F9T TIM-TM2; **dense per-sample CSV with accEst** from 02:57Z (the lead set `LOG`) |
| RF proof before launch | comb **+33.5 dB** (8 s HF 5 MHz raw), **PPS parity +31.5 dB**; first-light raws +69/+66/+54/+39 dB at MF/2.5/5/10 | cleared by the lead's verified notice; pins `2 0 / 2 1` unmoved |
| plan | same 64 tunes, period 240 s, **2.048 s captures** (`--nsamp 4194304`), raw every 20th cycle + the five keep-tunes every cycle | same |
| launch | 03:30:00Z, from a script sleeping to the boundary | 03:30:00Z |

Both hosts stopped on the 12:00Z deadline with pins left armed. ⚠ **BBG1's direct-sampling MF rails** (adc_peak 1.00 at
0–2 MHz, 0.89 at 2.5 MHz) at the 13 dB comb pad on this dongle: MadHat's MF rows are compressed.

## Accounting (from `scan.jsonl`, not a log grep)

| | BBG0 (FoB1) | NESDR1 (FoB1) | BBG1 (FoB0) |
|---|---|---|---|
| cycles / captures | 127 / 8,128 | 128 / 8,192 | 128 / 8,192 |
| opens / **reopens** / errors | 127 / **0** / 0 | 128 / **0** / 0 | 128 / **0** / 0 |
| span | 03:30:01–11:59:06Z | 03:30:04–12:02:14Z | 03:30:01–12:01:57Z |
| raw files | 1,048 | 1,053 | 1,053 |

A fourth clean night for open-once, on two hosts and three dongles — operations, not evidence (Caleb's bound).
Archive: `gt:~/survey_night_archive/{newhat,madhat}/run10`, **2,361 + 1,184 files sha256-identical both sides**
(`verify_newhat_run10.txt`, `verify_madhat_run10.txt`), card copies deleted; NewHat 20 G free, MadHat 11 G.

## The detection overlap — what the common-view set IS

`tools/nightreduce.py` over the archived copies, one satellite mask for all columns (table in the scratch output;
this page carries the overlap). Usable = availability ≥ 0.9 and pilot ≥ 8 dB over median at 1 kHz RBW, 30 channels:

| | FoB0 BBG1 (dipole) | FoB1 BBG0 | FoB1 NESDR1 |
|---|---|---|---|
| ATSC channels usable | 16 of 30 | 21 of 30 | 23 of 30 |

**Usable at BOTH sites: 15 channels — RF 7, 9, 11, 13, 17, 19, 21, 22, 23, 24, 25, 31, 33, 34, 35.** Their transmitters,
with FCC coordinates and the two-candidate cases on RF 9 and 13, are in `docs/reference/chicago-transmitter-sites.md`.
Two things about the set matter for the analysis:

- **Thirteen of the fifteen sit on two downtown structures** (two Willis masts ~50 m apart, two Hancock masts), so
  their geometry is nearly singular for *position* and — for a *known*-position pair of clocks — nearly identical for
  *time*: they will return almost the same differential, which is a consistency test, not fifteen independent ones.
- **WYIN (RF 17, Lake Dalecarlia IN) is the one common full-power off the towers**, and RF 9/13 may be Rockford or
  Urbana/Portage: those supply the geometric diversity, and **the differential delay itself will identify which
  candidate is received** — opposite signs for a Rockford and an Urbana source.

**MF is not a two-site observable in run10.** FoB0's BBG1 on the VOR dipole saw no AM carrier among its top lines
(0.204 MHz only) where FoB1 saw 0.780 MHz at +23.4 dB. The geometry-resolved **AM integer test — the one with the most
convenient half-cell (0.3–1 µs) — needs an MF-capable antenna at FoB0** before it can be run. **FM** overlap cannot
be read from this reduction either: FM nulls its own carrier, the 1 kHz-RBW "top lines" in FM channels are sidebands,
and the usable observable is the **19 kHz stereo pilot in the raw**. HF: 3.125/3.130 MHz appears at both sites.

## A result on the way: at FoB0, the horizontal dipole beats the whip for TV and loses on FM

Same site, same gain (29.7 dB), different receiver and antenna (run7 BBG0 on the 72 cm whip vs run10 BBG1 on the
VOR dipole), so dongle and antenna are confounded — but the direction is unambiguous:

| | run7, whip | run10, dipole |
|---|---|---|
| ATSC ch7 / ch9 / ch11 / ch13 pilot (dB over median) | 9.1 / 0.7 / 4.9 / 1.6 | **20.6 / 11.1 / 20.7 / 8.4** |
| FM-band floors (dB(P)) | −25 to −33 | **−35 to −40** (8–13 dB lower) |
| NOAA 162.475 top line | 162.426 +17.1 | 163.280 +8.8 |

US TV is horizontally polarized; a horizontal dipole gains **7–16 dB of VHF pilot** over the vertical whip at the
cost of the FM band. The dipole chain is healthy; the weak FM "top lines" at FoB0 are the antenna, not a fault.

## Reference caveats the analysis inherits

- **FoB1 (NewHat): watermark epoch wanders ±1.4 µs on a 2–5 min timescale all night** (the lead's page,
  `2026-10-02-newhat-phc-servo-excursion-reference-cleared.md`): phase rms 409 ns, beyond ±500 ns 20 % of the time,
  accEst 13–16 ns inside every excursion — a good reference measuring a bad oscillator; run10's cadence folded onto the
  CSV shows no cycle-locked structure, so the run is not the cause. **For any FoB1 timing use, subtract `phase_ns` at
  each capture's second from the CSV first.** Larger than an AM half-cell; smaller than every µs-to-ms cell.
- **FoB0 (MadHat): GNSS-disciplined throughout the run.** It had free-run 03:02–03:14Z *before* launch when
  `establish()` disabled `ts2phc`'s EXTTS (`2026-10-03-establish-disabled-ts2phc-extts-on-madhat.md`); restored and
  re-proven before 03:30Z. **The comb epoch was re-armed at 12:03Z, after the run**, for the live proof of the fix.

## Sizing lesson, measured

**2 s captures with raw-every-20 plus five keep-every-cycle tunes cost 1.05 G/h per dongle.** NewHat would have filled
before 12:00Z (13 G free at launch against ~18 G needed); run7's 7.8 G was verified off the card at 05:37Z (4,281 files,
sha256-identical — its earlier verification file had been 0 bytes) and the run ended with 3.4 G to spare. A
`--keep-every N` for the keep-tagged tunes is the knob the tool lacks.

## Tooling faults found by this run, all recorded elsewhere

`establish()` disabling a `ts2phc` host's EXTTS (fixed, deployed, proven live); `codedrift` passing a stale
`rtldirect.py` as "matches a hive branch"; `nightscan.py` absent from MadHat; an RF-proof capture that produced no record
because `--antenna` is required; a health check killed at its own time limit; my `lsusb` grep that counted one dongle
where two were present; and a regex that destroyed a shared memory's 8 KB description (recovered from a ZFS snapshot).

## Next

1. **Two-site PN511 / segment-sync differential on the 15 common channels** from the coincident raw cycles, with the
   FoB1 epoch corrected per second — the integer-by-geometry test, and the identification of the RF 9/13 sources.
2. **Transmitter-vs-path wander**: cross-correlate the two sites' pilot frequency residuals per channel.
3. **FM 19 kHz pilots from the raw**, two-site.
4. **An MF-capable antenna at FoB0**, so the AM integer test — the convenient one — can run.
