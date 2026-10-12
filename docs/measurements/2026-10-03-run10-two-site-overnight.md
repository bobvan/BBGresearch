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

## First analysis pass, same day (13:xxZ) — what the two-site data can and cannot yield

**1 · The "coincident" raw cycles are not simultaneous.** Cycle 20, ch22: MadHat 04:52:06Z, NESDR1 04:52:25Z, BBG0
04:53:23Z — the three tune sequences drift 19–77 s apart within a cycle. Fine for integer-by-geometry (a station's
clock drifts tens of ns in a minute, against µs-to-ms cells); **not fine for same-second transmitter-wander
correlation**, which needs a schedule that puts the same tune at both sites in the same second. Design change for
run11, not a flaw in the data.

**2 · The watermark epoch is asymmetric between the sites at UHF, and the capture stream does not bridge it.** A
tuner-mode UHF capture contains no PPS, so a dongle capture's absolute epoch is host time (~ms) plus whatever the comb
supplies. `combcell_series` on MadHat/BBG1 ch22: **comb contrast 16.2 dB, 128 of 128 captures above gate** — FoB0's UHF
captures carry a fine (mod 31.25 µs) epoch. FoB1's do not (run9 §3d). And `rtldirect.capture()` resets the buffer and
discards the first moments on every capture, so a sample count cannot carry the HF comb/PPS epoch to the UHF tune
within a cycle. Consequence: **two-site differentials must be formed as double differences across channels within a
cycle** (transmitter A minus transmitter B at each site), which cancels each site's epoch error to the host clock's
short-term stability; single differences at FoB1 are ms-class.

**3 · PN511 field-sync availability, cycle 20 (`pn511_block`, the validated matched filter; gate 8σ):**

| RF | FoB0 BBG1 (VOR dipole) | FoB1 BBG0 | FoB1 NESDR1 |
|---|---|---|---|
| 7 | 9.7, 1/85 | **11.7, 84/84, 175 ns** | 7.5, 0/84 |
| 9 | 6.4, 0/85 | 18.1, 3/85 | 8.7, 1/85 |
| 11 | 7.7, 0/85 | 10.5, 46/85 (period fit failed) | 7.3, 0/84 |
| 13 | 9.2, 1/84 | 8.1, 1/84 | 7.0, 0/84 |
| 17 | 7.7, 0/85 | 10.1, 20/84, 136 ns | 9.3, 2/85 |
| 19 | 7.2, 0/85 | **16.0, 85/85, 189 ns** | **17.6, 85/85, 183 ns** |
| 22 | 8.5, 1/84 | **16.7, 84/84, 181 ns** | **17.6, 84/84, 165 ns** |

(best σ, slots over gate / slots, jitter.) **FoB1 has the rung on ch19 and ch22 with both dongles — including with the
ADC railed at 1.00; a PN code tolerates clipping — and on ch7 with BBG0. FoB0 has it nowhere.** The field-period
offsets (+0.5 to +1.8 ppm) are the dongle crystals, calibrable from each cycle's HF comb slope.

**4 · Why FoB0 has none — tested, not assumed.** Two explanations were confounded: too little in-channel payload on a
VHF dipole at UHF (the pilot survives as a CW line; a PN correlation needs the payload), or **the comb** — present at
16 dB in FoB0's captures and absent at FoB1's — acting as structured interference to the matched filter, which would
be a UHF-comb design finding. Notching the 32 kHz grid out of FoB0's ch22 captures before correlating, seven raw
cycles: best **7.7–8.5 → 8.1–10.4σ, 0–1 → 1–7 slots of 85**; the same notch on FoB1's NESDR1 ch22: **17.6 → 17.6,
84/84**. **The comb costs ~1 dB; the antenna is the cause.** The same site gave 20.2σ on 83/83 fields in September on
the TV directional. **A UHF-capable TV antenna at FoB0 restores the rung; nothing in the chain or the comb needs
changing for it.**

**5 · What tonight's two-site data therefore supports.** Pilot-level work on the 15 common channels — level,
availability, per-capture pilot frequency at both sites (transmitter trueness and the pairwise common-reference test,
now two-site) — and FM 19 kHz pilots from the raw. **Not** the ATSC integer-by-geometry test (no channel has the
field sync at both sites) and **not** the AM one (no MF at FoB0). Both are antenna questions at FoB0, not method
questions, and the method is intact: PN511 at 165–190 ns jitter on a railed $40 dongle is the rung the ladder needs.

## FM 19 kHz pilots from the raw, same day — Bob's question: is the span large enough and the drift slow enough that simultaneity does not matter?

`tools/fmpilot_raw.py` (a file-driven port of the 08-29 `pilot_phase.py` chain, which is now versioned under
`tools/fm/`), six raw cycles over 03:30–10:12Z, FM 99 and FM 105 tunes, pilot SNR against the local MPX noise:

| station | FoB1 BBG0 | FoB1 NESDR1 | FoB0 BBG1 (VOR dipole) | pilot offset from 19,000 Hz (FoB1, both dongles) |
|---|---|---|---|---|
| 98.7 | 57–70 dB | 27–33 dB | −3 to +14 dB — **no pilot** | **−4 to −17 mHz** (≈ nominal) |
| 99.5 | 53–62 | 19–23 | ~1–8 — no pilot | **−282 to −304 mHz = −15.6 ppm** |
| 104.3 | 50–62 | 39–42 | −4 to +4 — no pilot | **−158 to −167 mHz = −8.5 ppm** |
| 105.1 | 62–72 | 47–50 | −2 to +4 — no pilot | **−4 to −9 mHz** (≈ nominal) |
| 105.9 | ~0 — no pilot | ~0 | ~0 | — |

Three measured facts: **(a)** each station's pilot frequency offset is a station property, stable to **~1–2 mHz over
seven hours** after the first cycle (99.5's −297 mHz and 104.3's −160 mHz repeat on every cycle at both dongles; 98.7 and
105.1 sit within ~5 mHz of nominal, which smells like a disciplined stereo generator — all inside 47 CFR 73.322's ±2 Hz);
**(b)** the two FoB1 dongles disagree on every station by the same ~5–10 mHz, i.e. their crystals differ by ~0.3–0.5 ppm
(the receiver-cancellation note in `pilot_phase.py`, seen directly); **(c)** **FoB0's BBG1 on the VOR dipole receives no
FM pilot on any station** — 105.1 reads 72 dB at FoB1 and −1 dB at FoB0 — so **no two-site FM comparison exists in
run10 either**; the whip at the same site heard 98.7 at +20 dB in run7, so this is the antenna (and a quieter FM site),
not the method.

**The answer to the question, quantified.** The pilot's cell is 1/19 kHz = **52.6 µs**, half-cell 26.3 µs; its
one-shot resolution is 13 ns (TDEV at 1 s, 08-29), so its span is **log10(52.6 µs / 13 ns) ≈ 3.6 decades**. To carry a
pilot's phase across a non-simultaneity gap Δt you need its frequency to δf < (half-cell / cell) / Δt in cycles: for
Δt = 77 s (tonight's worst), **δf < 6.5 mHz keeps the integer** — and the per-station offsets above repeat to 1–2 mHz,
*provided the receiver's own crystal offset is removed first* (tonight's 0.3–0.5 ppm between dongles is 6–10 mHz at
19 kHz, right at the limit; the comb slope or the ATSC field period gives it to 0.1 ppm or better). The transmitter's
own wander over the gap then costs the pilot's TDEV at 77 s, **~150 ns** (157 ns at 100 s, 08-29). **So: the integer
survives a minute of non-simultaneity comfortably; the fine residual degrades from 13 ns to ~150 ns.** Simultaneity does
not matter for *resolving* the FM rung; it matters by ~10× for *exploiting* it. That is a cheaper fix than a
simultaneous schedule for the integer question, and no fix at all for the wander-correlation question, which needs the
same second at both sites by construction.

## ATSC pilot frequency at two sites — the first genuine two-site result in run10, same day

`pair_long.pilot_freq`'s method (Hanning FFT, ±20 kHz search about the predicted pilot, parabolic interpolation on
log-magnitude) on the raw of seven cycles (0, 20, …, 120) for the 15 common channels, three dongles. Each dongle's
measured pilot offset from nominal **includes its own clock error**, which is common to every channel in that dongle, so
the test is on **differences between stations** after a common term is removed — never on the absolute offsets, which
need a comb slope this run does not have at UHF at FoB1.

**(a) Two dongles at one site agree per station to ≤ 2 ppb.** BBG0 and NESDR1 at FoB1, each with its median removed,
differ on ch19/21/22/23/24/25/31/33/34/35 by **0.0, 0.2, 0.0, 0.1, −0.6, −0.2, −1.0, −1.3, −1.5, −1.7 ppb** — the
receiver-cancellation property seen directly on two different whips, with the slow monotonic trend being the two
crystals' *scale* difference (a multiplicative term the additive median cannot remove). Per-capture scatter on these
channels: 37–42 ppb (NESDR1), 131–145 (BBG0, railed).

**(b) Two sites agree on the pairwise station differences to 3–21 ppb.** FoB0's BBG1 on the VOR dipole measures only
the four strongest UHF stations reliably (ch22/24/33/35: sd 20 ppb across cycles; ch19/23 at 2,200–2,800 ppb and ch34
at 13,000 are the windowed-argmax trap on a weak pilot and are excluded). Anchoring every dongle on **ch22** rather than
on its median:

| pair | FoB0 (BBG1) | FoB1 (BBG0) | FoB1 (NESDR1) | FoB0 − FoB1 |
|---|---|---|---|---|
| ch24 − ch22 | +1,212 ppb | +1,215 | +1,215 | **−3 ppb** |
| ch33 − ch22 | +1,253 | +1,271 | +1,272 | **−18 ppb** |
| ch35 − ch22 | +921 | +942 | +946 | **−21 ppb** |

Inside the per-capture scatter. **The pairwise frequency offsets between transmitters are the same seen from two
sites ~20 km apart** — they are transmitter properties, not receiver or path artefacts — which is the two-site form of
the common-reference test the ledger has only ever had from one site. (The earlier "median-removed" reading showed a
constant ~+1,040 ppb between sites on exactly these four channels: that constant was BBG1's median being set by its
unreliable channels, not a site effect — an anchor on a *reliable* common channel is the right common-mode removal.)

**(c) Two station offsets are large and real.** All three dongles put the **RF 11 pilot at +19.7 to +20.6 ppm**
(~+4 kHz at 200 MHz) and the **RF 13 pilot at +7.7 to +8.2 ppm** from nominal, agreeing across sites to 0.9 and 0.6 ppm
— far outside the ≤ 1.3 ppm scatter of the downtown full-powers. An exciter that far off nominal is itself an
identification clue for the RF 9/11/13 candidate question in `chicago-transmitter-sites.md`, and a reason those
channels should not be assumed GNSS-disciplined.

**(d) The VHF rows where a dongle's pilot is weak (ch7, ch9, ch17 on NESDR1; ch7/9 on BBG1) are unreliable**: the
±20 kHz search picks a different line and the two FoB1 dongles then "disagree" by thousands of ppb. A pilot-SNR gate
on the estimate (the ledger's rule) belongs in the tool before any of those rows are quoted.

**What this is not:** absolute trueness against UTC (needs the comb slope per capture), and not a timing result. It is
the frequency half of the two-site programme, and it worked on the first night with the FoB0 chain that could not give
the time half.

## Crystal drift between an HF tune and a UHF tune within a cycle — the acceptance test for `bbgsd`'s continuous-stream epoch (R1), same day

`bbgsd-capture-daemon.md` §8 R1 proposes keeping the USB stream running across retunes and recording each capture's
sample index, so a tuner-mode capture with no watermark in band inherits the epoch of the last watermark-carrying
capture in the same stream, propagated at `f_s·(1+ε_scale)`. The cost is the crystal's drift over the gap. FoB0's BBG1
has the comb in band at both HF and UHF in the same cycle, so the same comb gives `ε_scale` at both (`comb_scale.py`,
the trusted slope path; pilot notched at ch22):

| cyc | HF 5 MHz `ε_scale` (ppb) | lines / resid | ch22 `ε_scale` (ppb) | lines / resid | gap | **UHF − HF (ppb)** |
|---|---|---|---|---|---|---|
| 0 | 1,038.5 | 58 / 0.006 | 1,214.5 | 58 / 0.010 | 104 s | **+175.9** (40 s after a cold open) |
| 20 | 1,236.6 | 58 / 0.006 | 1,245.1 | 57 / 0.022 | 105 s | +8.5 |
| 40 | 1,201.3 | 57 / 0.006 | 1,213.4 | 58 / 0.006 | 104 s | +12.1 |
| 60 | 1,178.5 | 56 / 0.006 | 1,200.4 | 58 / 0.008 | 108 s | +21.9 |
| 80 | 1,190.8 | 56 / 0.006 | 1,166.4 | 56 / 0.047 | 106 s | −24.4 |
| 100 | 1,238.4 | 58 / 0.006 | 1,253.3 | 58 / 0.010 | 107 s | +14.9 |
| 120 | 1,224.4 | 58 / 0.006 | 1,240.3 | 58 / 0.008 | 105 s | +15.9 |

**Warm:** the HF-to-UHF difference over a ~105 s gap is **+8 to +22 ppb in five of six warm cycles (−24 in one), median
+15 ppb, sd ~16 ppb.** Propagating an HF-derived epoch across that gap with the HF slope therefore costs **~1.6 µs
worst case — inside the 15.6 µs comb half-cell by 10×**; where the UHF comb is also in band (this chain), its own slope
makes the residual the fit's ~1 ppb. **R1's acceptance passes for a warm dongle.** The sign is consistently positive,
which may be a real small frequency dependence of the apparent scale or a UHF-fit systematic at 16 dB contrast; either
way it is a constant to calibrate, not noise. **Cold:** cycle 0, 40 s after the open, reads +176 ppb → **18 µs over
the gap, outside the half-cell.** So the stream epoch must be refreshed more often during warm-up (or warm-up excluded),
and the daemon must know when a stream opened. The crystal itself sat at +1.18–1.25 ppm all night after the first
cycle (+1.04 cold), a ~60 ppb peak-to-peak wander over eight hours.


### Addendum 2026-10-05 — a retune shifts the sample timeline by a constant ~1.0 µs (the lead, measured on MadHat/BBG3)

In one continuous `read_async` session, **every `rtlsdr_set_center_freq` call shifts the sample timeline by ~1.0 µs (~2 samples at 2.048 MS/s)**: two retunes to the SAME frequency +2,022 ns; HF 5 → 7.5 → 5 MHz +2,029 ns; HF → ch24 → HF +1,941 and +1,947 ns — deterministic to ~±5 ns, while the in-segment control closes to ±12 ns. So **sample count is conserved across a retune up to a per-retune constant**, which belongs in an arm's bias rather than its noise. It does not change the R1 verdict above (1.6 µs warm against a 15.6 µs half-cell), but a continuous-stream epoch that retunes N times must subtract N × ~1.0 µs or carry it as a learned bias. Measured by the lead (bbgresearch) on BBG3; recorded here, where R1 lives. *Confidence: measured (not by Survey).*
## Next

1. **FoB0 needs antennas before any two-site integer test can run: a UHF/VHF TV antenna (the September directional) for
   PN511 — which also restores FM, absent on the VOR dipole — and an MF-capable antenna for AM.** Both are site changes, both are change notices, neither touches the comb.
2. **run11 schedule: the same tune at both sites in the same second**, so transmitter-vs-path wander can be
   cross-correlated; and **double differences across channels within a cycle** as the differential form at FoB1.
3. **Pilot-level two-site analysis on tonight's data**: per-capture pilot frequency per channel at both sites;
   pairwise common-reference test across sites; FM 19 kHz pilots from the raw.
4. **Then** the PN511 double-difference against the geometry in `chicago-transmitter-sites.md`, which also identifies
   the RF 9/13 sources.
