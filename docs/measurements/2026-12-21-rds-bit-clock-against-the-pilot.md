# The RDS bit clock against the 19 kHz pilot: half the stations hold one pilot phase at the bit boundary for a day; exploratory at a second site

*Survey, 2026-12-21, on Bob's go to test the RDS-to-pilot relationship overnight. Registered before any pilot-against-bit
measurement: [`docs/registrations/2026-12-21-rds-pilot-lock/`](../registrations/2026-12-21-rds-pilot-lock/REGISTRATION.md)
(four amendments: two before tonight's first capture, the second recording what I saw of the track before changing the
estimator; two during the run, before any scoring, recording what I had seen). **[M]** measured, **[D]** derived,
**[A]** assumed.*

## Short answer

- **[M] On the kept 26 h track, 4 of 8 stations are LOCKED** as registered. Their bit clock is pilot/16 to within 0.001 ppm,
  and the pilot's phase at their bit boundaries (Psi) holds to 0.0005–0.003 cycles rms across nine captures spread over
  26 h, worst capture 47–255 ns. For those stations one FM signal carries the whole chain: a labelled clock-time group, its
  bits (842 µs), the pilot cycle (52.6 µs) and the pilot's phase.
- **[M] The other four:**
  - **Not frequency-locked:** three stations have bit clocks off pilot/16, by about +40 ppm (101.9), +0.13 ppm (101.1) and
    +1.3 ppm (91.5), each steady across the day. Two of them are UNDETERMINED by the registered thresholds (see P1).
    ⚠ CORRECTED 2026-12-21 05:50Z: this said +0.086 ppm for 101.9. That was an alias of the whole-capture fit; the 5 s
    windows give about +40 ppm. See *Correction* under P1.
  - **Locked in frequency, not in phase:** one station (94.3) holds pilot/16 exactly and keeps its 57 kHz subcarrier on 3× the
    pilot, but its bit boundary moves between captures by whole sixths of a pilot cycle: half a 57 kHz cycle, 8.8 µs.
- **[M] Tonight, two sites, 2026-12-21 05:07–11:30Z, under bbgld in daemon mode:**
  - **FoB1: 2 of 4 stations LOCKED (P1 PASS).** 94.7 holds its Psi to 0.010 cycles over 72 segments. Its Psi
    matches the track's to 0.006 cycles, from another receiver at another site 26 days later. That comparison is not in
    the registration (P3 compares the two sites tonight only).
  - **FoB0: P1 FAILS, 0 of 1.** The one station BBG2's feed decodes there is 94.3, the resynchronizing one.
  - **P3–P5, the two-site predictions, are unmet by yield.** No station reached the registered 30 groups per segment at
    both sites, because the FoB0 feed decodes RDS from only one station.
  - **Exploratory:** with 10 groups admitted at FoB0, 93.9 and 94.7 are LOCKED at both sites and agree on Psi to 0.014
    cycles. The pilot-cycle integer N is one value all night on all three common stations. The pilot-only common view on
    101.9 scatters 70 ns per half-second block and 37 ns between capture means, over 72 captures.
- **[D] Lock is not needed for two-site common view.** Both sites see the same bits and the same pilot from one emission, so
  the bit-timing difference identifies the pilot cycle whether or not the encoder is locked. Lock matters for using a
  station's bits to label a pilot cycle WITHOUT a second receiver of that emission.

## Conditions

- TimeHat (FoB0), rtl-BBG1, 2.4 MS/s u8, 130 s captures, 2026-11-25/26, four 2.4 MHz windows (91.0, 95.0, 101.0 and
  105.0 MHz), nine captures each, read in place from `/exp/survey/rds_track`.
- Sample-count time only. The test is inside each capture, so neither the host clock nor a watermark enters.
- Code: `bbgad_rds.py` at the registration's commits (`pilot_chain`, `bit_boundary_mf`, `chain_summary`). Driver:
  `track_lock.py` in this registration's directory.

## Method

Each station is channelized, FM-demodulated and RDS-decoded by the arm's chain. In 0.5 s blocks:

- the pilot's phase psi_p (cosine convention);
- the bit clock's phase psi_b, from a data-aided matched filter whose offset is refined between grid steps;
- **Psi = frac(psi_p − 16 psi_b)**, the pilot's phase at a bit boundary. At a bit rate of exactly pilot/16 the time terms
  cancel, so Psi is constant if and only if the bit clock is locked to the pilot.

Per capture: the bit clock's rate against pilot/16, from Psi's slope across blocks. Known-truth selftest: a synthetic locked
station gives Psi within 0.0001 cycles of its constructed value, sd 0.0026 cycles per block, rate −0.0004 ppm, and the pilot's
phase within 12 ns of the synthetic truth.

**Two defects found by that selftest, both fixed before any data were scored:**

- **The decision-free estimator is too weak.** The first, decision-free estimator (the r² line at the bit rate) has strength
  0.04–0.05 on real stations against 0.17 on the synthetic, so its Psi spread 0.36–0.45 cycles per block (amendment 2).
- **The arm's marks were late.** Every clock-time mark the arm made was 20 µs late (half a sample on the matched filter's
  cumulative-sum axis). Fixed in `bbgad_rds` cv2. It was common to every receiver, so the common-view design is unaffected.

## Results: data set 1, the kept track (P1, P2)

| station | class (registered) | bit clock vs pilot/16 (ppm, median of 9) | Psi (cycles) | Psi spread across captures (cycles) | Psi sd within a capture | 57 kHz vs 3× pilot across captures (rad) |
|---|---|---|---|---|---|---|
| 90.9 (5CC9) | LOCKED | −0.0003 | 0.931 | 0.0005 | 0.002 | 0.002 |
| 104.3 (8475) | LOCKED | +0.0002 | 0.461 | 0.0005 | 0.009 | 0.005 |
| 94.7 (997D) | LOCKED | −0.0005 | 0.829 | 0.0021 | 0.029 | 0.003 |
| 90.1 (747A) | LOCKED | −0.0002 | 0.289 | 0.0030 | 0.025 | 0.051 |
| 94.3 (56E8) | UNDETERMINED | +0.0000 | steps | 0.255 | 0.020 | 0.003 |
| 101.9 (8823) | UNDETERMINED | ~~+0.086~~ about +40 (corrected) | drifts | 0.229 | 0.425 | 0.55 |
| 91.5 (57CD) | UNDETERMINED | +1.277 | drifts | 0.268 | 0.384 | 0.72 |
| 101.1 (A7C7) | UNLOCKED | +0.133 | drifts | 0.386 | 0.119 | 0.94 |

**P1: PASS** (4 of 8 LOCKED; the prediction was at least half).

The registered rate bound (±2 ppm) was far looser than the measurement, which resolves about 0.001 ppm on a 130 s capture.
So 101.9 and 91.5 fall into UNDETERMINED only because nine random phases happened to spread less than the 0.3-cycle bound.
- **What their rates say:** +0.086 and +1.28 ppm, steady across the day, mean their bit clocks are not frequency-locked to
  the pilot.
- **What 101.1 shows:** its rate of +0.133 ppm is just as steady, and its 57 kHz subcarrier wanders against 3× the pilot
  too. That suggests an RDS encoder running on its own good oscillator.

**Correction (2026-12-21 05:50Z): 101.9's rate is about +40 ppm, not +0.086.**
- **Why the fit was wrong.** decode_rds lays ONE bit grid at pilot/16 over the whole capture. The data-aided timing refines
  each block only within a quarter bit of that grid. A bit clock 40 ppm fast slips 6 bits against the grid over a 130 s
  capture, so most blocks fall outside that reach. The whole-capture fit then returned an alias near zero, steady because
  the slip repeats the same way in every capture.
- **The tells were in the record.** 101.9 decoded only 190–294 groups per capture, against about 1480 for a clean station.
  Its Psi sd within a capture was 0.42.
- **Corrected value [M].** Fitted in 5 s windows, where the slip is under a quarter bit, the rate is +28.5 to +30.1 ppm at
  the median and +40.7 to +41.8 at the 90th percentile in each of the five captures checked. The lower windows are the
  misaligned ones.
- **Agreement [M].** Tonight's 5 s segments give +38 to +43 ppm at both sites.
- **The other rates stand.** Checked the same way, 101.1 and 91.5 give 5 s-window medians of −0.1 to +0.25 and +0.9 to
  +1.9 ppm, consistent with their whole-capture +0.133 and +1.28. Their slip over 130 s is a small fraction of a bit.
- **The LOCKED stations are unaffected:** their grid is right by construction, and 90.9's 5 s windows read −0.01 to
  +0.01 ppm.
- **No classification changes.** 101.9 stays UNDETERMINED under the registered rule, since its Psi_night of 0.23 is under
  the 0.3 bound for UNLOCKED.
- **Consequence for the arm.** A station whose RDS clock is not tied to its pilot loses most of its groups to the fixed
  grid. On the track, 101.9's 190–294 groups per capture came from the stretches where the grid happened to align. The
  bit grid needs a data-estimated rate, or a grid re-phased per stretch (queued).

**P2: PASS for all four LOCKED stations.** No capture's Psi is more than 0.005 cycles from the station's mean: 47, 51, 182
and 255 ns for 90.9, 104.3, 94.7 and 90.1.

**94.3:**
- **Locked in frequency:** rate 0.0000 ppm, subcarrier at 3× the pilot to 0.003 rad across the day.
- **Not in phase:** relative to the first capture, its Psi sits at −2.08, −1.10, −2.10, −0.02, +2.86, −2.00, −0.08 and +1.96
  sixths of a cycle. All nine are within 0.15 of a whole sixth, seven of them at whole thirds (even sixths).
- **Reading:** the bit clock stays phase-locked to the subcarrier, and from time to time it resynchronizes onto a different
  half-cycle of it.
- **[A] Mechanism not established.** The record also shows its clock-time code was reset between the two dates
  ([`2026-12-21-rds-ct-window-intersection.md`](2026-12-21-rds-ct-window-intersection.md)).

Psi does not cluster near multiples of 1/3 cycle for the locked stations (0.04–0.16 from one). Its value includes the
encoder's and the receiver's filtering of the 57 kHz band against the pilot, so a constant offset is expected.

## Results: data set 2, tonight's two sites (P1–P5)

### Conditions

- **Hosts and receivers:** MadHat (FoB0), rtl-BBG2 on its shared Wilkinson feed. NewHat (FoB1), rtl-BBG0.
- **Mode:** both in daemon mode. bbgld item `rds-pilot` (the lead): one u8 stream at 2.4 MS/s every 310 s, with segments
  Q 30.048 MHz 2 s / X 5 s / Q 2 s / X 5 s / Q 2 s.
- **Window:** 2026-12-21 05:06:56Z to 11:27:36Z, the last capture analysed (the lead removes the item at 11:59:30Z). Raws were pulled from each host's RAM spool to `/exp/survey/rds_pilot_20261221`
  and verified by sha256 before analysis.
- **Time:** every PHC time is wms's (`2026-12-20-rate-fold`), solved on gt per capture.
- **Plan changes, all before any scoring (amendments 3 and 4):**
  - the first X window, 90.8 MHz, became 94.4 MHz at 05:16Z (first capture 05:20:45Z). MadHat's comb at 90.8 rode the bridge (coherence 0.46)
    and failed one capture's closure, and no station decoded at both sites;
  - MadHat's 101.4 X ran at 22.9 dB from 05:16Z (linear: stations and floor moved together);
  - MadHat's 94.4 X ran at 22.9 dB for two captures and compressed [D]: in the lead's levels the floor rose 7.8 dB for
    10.4 dB of gain while the stations did not follow (Caleb's reading). Those two are excluded from every comparison
    that depends on level or coherence.

### The watermark control

- **NewHat BBG0: wms PASS on 74 of 74 captures.**
  - The comb was at the X in every 94.4 segment (coherence 0.989 median).
  - At 101.4 the comb was at the X in 67 segments and on the bridge in 7 (coherence 0.89–0.93).
- **MadHat BBG2: PASS on 72 of 74, with two refusals.**
  - **051025:** test 4's closure, −162 ns against 50 ns, with the 90.8 X on the bridge.
  - **061225:** the Q segments' comb proof.
- **The 061225 refusal is a margin, not a fault [M].**
  - The RF comb in 061225 matches its neighbor 061735 to 0.5 dB [M]: odd lines +53 dB and evens +40.5 dB over the band
    median, with no line at the half-order positions.
  - The proof requires the 64 kHz grid to beat the 16 kHz rival by more than 3 dB. Over the passing captures MadHat
    cleared that by a median +3.8 dB, 10th percentile +2.9 and minimum +0.03 (219 Q proofs in 73 captures); 061225's three
    fell 0.8–1.5 dB short. NewHat cleared it by a median +24.8 and minimum +21.9 (222 proofs).
  - Two things make it marginal:
    - MadHat's strong even harmonics at 30 MHz cap the 64 kHz score near 11.7 dB. They are −12.5 dB against the odds, where
      NewHat's are −33 dB (one capture, 05:51:45Z; Caleb). That would be δ ≈ 2.5 ns [D], comb or path not yet separated.
      ⚠ ADDED 2026-12-21 (Survey [M]; reading Caleb's [D]): **part of it is the LOAD on the comb drivers, and it depends on
      another receiver's state.** On the afternoon of 12-21 (after the VHF/UHF diplexer went on MadHat's antenna port at
      14:15:40–14:20:15Z), BBG2's comb at 30.048 MHz, at gain 19.7 and in absolute dBFS at 31.25 Hz bins, read:
      - with the Airspy R2 idle (23 Q segments): odds −51.4 to −51.7 dBFS, evens −62.8 to −64.9 (about −11 to −13 dB, as tonight);
      - with the R2 streaming (4 Q segments; the R2 is one Wilkinson from the injection, two from BBG2): odds −44.4 to −44.9, evens −65.7 to −67.8 (about −21 to −23 dB).
      Odd and even lines 32 kHz apart moving in opposite directions rule out a linear change downstream of the injection
      [D, Caleb]. The cheapest fit is the R2's front-end impedance changing the load at the SDP0 stage, which makes the even
      family [A]. The R2's bias-T stays off [M, code, Caleb]. So part of MadHat's −12.5 dB is "path" in the load sense, not
      yet separated from the PEROUT edge. The R2 was idle from about 05:10Z, when its cold start froze, which is where tonight's
      analysed window starts, so tonight's figures are the R2-idle state. Timing bound [D, Caleb]: δ ≈ 2.5 → 0.8 ns between the two states moves odd-harmonic fine
      time by about 0.85 ns at most. Segment table: `NOTES/madhat-diplexer-20261221/` (private).
    - What Caleb ruled out [M]:
      - only about 1 dB of the split follows SDP0's state;
      - the evens stand 11 dB above their neighbors on the PEROUT sideband lattice and sit within ±3.4 Hz of the exact
        even positions, so they are neither the sideband ladder nor the tuner's image.
      - Truncation at that adj predicts −35 dB, and an image would sit ~4 kHz off [D].
    - For about 26 minutes, 06:07–06:33Z, the 16 kHz rival rose from its night median of 4.65 dB, with the line levels
      inside the other captures' range, to about 1 dB (Caleb; origin open). It peaked at 9.6–10.1 dB in 061225 and decayed through 7.1–7.7 dB by 063305.
      061225 fell short. The five captures around it cleared by only 0.03–1.06 dB [M, registered solves].
      The R2 was idle through the episode (cold start frozen; Caleb, 2026-12-21), so the R2-state dependence added above does not explain it.
  - Caleb's wms fix (merged to main on 2026-12-21, not yet deployed on the hosts) judges only rival grids that could light the
    64 kHz grid's lines while leaving its midpoints dark (64k/g odd: 12.8 kHz), or multiples of 64 kHz. A 16 kHz grid
    lights the midpoints too, so it cannot pass for the comb, and it is recorded but not judged. Under it 061225's three
    Q proofs pass with the 64 kHz score 10.6–10.8 dB over the 12.8 kHz rival (Caleb, proof only). Tonight's analysis stays on the registered wms, so 061225 counts as a refusal.
- **Positive control (Survey's wms solve of the first 94.4 capture, 05:20:45Z, at the lead's request, with the lead's
  level check):** comb at the X on both radios in both X windows.

### Station yield, and why the two-site predictions have no data

Groups decoded per 5 s X segment (median; the share of segments with ≥ 30), with the same stations decoded at both sites
whatever their level (amendment 4):

| station (PI) | MadHat (FoB0) | NewHat (FoB1) | track class |
|---|---|---|---|
| 93.9 (1297) | 1 (1/72) | 53 (72/72) | not on the track |
| 94.3 (56E8) | 35 (41/72) | 0 (0/72) | resynchronizes by sixths |
| 94.7 (997D) | 0 (0/72) | 53 (72/72) | LOCKED |
| 101.1 (A7C7) | 0 (0/74) | 53 (74/74) | UNLOCKED |
| 101.9 (8823) | 15 (0/74) | 28 (10/74) | ~+40 ppm |

- **FoB1** decodes four stations cleanly.
- **FoB0 on BBG2's feed decodes one** (94.3). 93.9, 94.7 and 101.1 sit 7–11 dB over the median there and RDS fails.
  101.9, at +19 dB, decodes about 15 groups per segment, half the registered threshold.
  - Receiver gain does not help: at 101.4 a 10.4 dB gain step moved the stations and the floor together, so the floor
    arrives with the signal.
  - At FoB0 the feed is the limit. BBG2 sits behind two Wilkinson splits on the watermarked feed it shares with NANO1 and
    the Airspy R2 (FoB0's RF topology as of 2026-12-18). ~~I have not checked which antenna is on it or what it delivers at
    FM.~~
    - ⚠ **ADDED 2026-12-21 (Bob):** MadHat has one antenna port, every feed on it is watermarked, and that night it was
      driven from the DB8e through the CM-3424.
    - The DB8e is a UHF array, 470–608 MHz by its vendor (GLOSSARY), so FM reached BBG2 well outside its design band. That
      accounts for the stations sitting 7–11 dB over the floor [D].
  - The test is an FM-capable antenna on that port (Bob offers the vertical VHF dipole).

### P1, P2 per site

- **FoB1 (NewHat), P1: PASS, 2 of 4 LOCKED.**
  - **94.7 is LOCKED** (Psi_night 0.0098 cycles over 72 segments, rate −0.04 ppm) and passes P2 (max deviation 0.026).
    Its Psi, 0.8342, matches the track's 0.8287, from a different receiver at the other site 26 days earlier, to 0.006
    cycles (0.29 µs). **Not registered:** P3 compares the two sites tonight only, so this comparison is exploratory.
  - **93.9 is LOCKED** (Psi_night 0.0162, rate +0.003 ppm). It FAILS P2 as registered: one segment, 054125, sits 0.111
    cycles from the mean. That segment's own Psi sd is 0.132, ten times the station's usual 0.013, and it decoded 44
    groups against 53. It is an outlier segment rather than a held step: the next segment is back on the mean. As scored,
    though, it is a STEP.
  - **101.1 is UNLOCKED** (Psi_night 0.49, rate +0.04 ppm; its 57 kHz is not on 3× the pilot, 1.35 rad across
    segments), as on the track.
  - **101.9 is UNDETERMINED** (10 qualifying segments, Psi_night 0.27, rate +42.5 ppm). Its bits are not on pilot/16.
- **FoB0 (MadHat), P1: FAIL, 0 of 1.**
  - The one station is 94.3, UNDETERMINED (Psi_night 0.21). Its Psi moves by about whole sixths of a cycle between
    segments, noisier than on the track, so it is the track's resynchronizing station again.
  - The prediction fails because of which single station this feed decodes, not because of a lock measurement.

### P3–P5: unmet by yield

No station met the registered definition (≥ 30 groups in ≥ 3 X segments) at BOTH sites. **P3, P4 and P5 have no data
and are not scored.** That outcome is recorded as it fell: the definition was fixed before the run, and the window change
was made to find common stations, not to change what counts as one.

### Exploratory, not registered

Labelled exploratory, agreed with the lead before scoring. None of it is scored against the registration.

- **With ≥ 10 groups admitted at the weaker site** (amendment 4's exploratory threshold):
  - **93.9 and 94.7 are LOCKED at both sites.** Their Psi agrees between sites to −0.007 and −0.014 cycles (0.39 and
    0.75 µs), inside P3's 0.05.
  - **The pilot-cycle integer N** from the two sites' bit timing **is one value throughout**, on all three common stations:
    101.9 (483 PHC blocks, unlocked, +40 ppm), 93.9 (100) and 94.7 (39).
  - **The chain closes across two sites even for a station whose bits are not locked to its pilot:** both sites see one
    emission, so the bit-timing difference identifies the pilot cycle regardless.
- **Pilot common view, pilot only.** These are the residuals of the two sites' pilot-phase difference at the same PHC
  half-second, about each station's median. The median itself is delay-class and in NOTES only.
  - **101.9** (+19 / +29 dB): robust sd 70 ns per half-second block (489 blocks in 72 captures); the capture means scatter 37 ns.
  - **93.9** (+11 / +20 dB): 158 ns per block (474 blocks); capture means 67 ns.
  - **94.7**, weak at FoB0 (+7 dB): 380 ns per block; capture means 178 ns.
  - If the per-block scatter on 101.9 were independent, a capture's seven blocks would average it to 26 ns. The capture
    means scatter 37 ns, so about 26 ns rms wanders between captures [D].
  - **Bounds:** no position, delay or between-site difference is stated. These are scatters.
- **A station whose bits ARE locked to its pilot** (94.7, 93.9) has a site- and receiver-independent Psi. A network could
  publish it once per station. A single indoor receiver could then go from a clock-time group to the bit, the pilot cycle
  and the pilot phase without a second receiver of the same emission. It would still need the station's pilot offset
  against UTC from the network (SigNetCorr), which tonight's data do not test.

## Bounds

Data set 2: two receivers on two feeds of unequal quality, over 6.3 h of one night, 74 captures a site; only 94.7 and
93.9 are LOCKED at a registered yield, and only at FoB1. Data set 1: one receiver at one site, over a day. Eight stations, those the four windows held at ≥ 100 groups a capture.
The rate resolution is about 0.001 ppm per 130 s capture. The matched filter's bias for the real pulse shape is constant per
station, so it moves Psi's value, not its constancy.
