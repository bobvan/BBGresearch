# The RDS bit clock against the 19 kHz pilot: half the stations hold one pilot phase at the bit boundary for a day

*Survey, 2026-12-21, on Bob's go to test the RDS-to-pilot relationship overnight. Registered before any pilot-against-bit
measurement: [`docs/registrations/2026-12-21-rds-pilot-lock/`](../registrations/2026-12-21-rds-pilot-lock/REGISTRATION.md)
(two amendments, both before tonight's first capture; the second records what I saw of the track before changing the
estimator). **[M]** measured, **[D]** derived, **[A]** assumed. DRAFT: tonight's two-site data (P3–P5) still to come.*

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

*To come.*

## Bounds

One receiver for data set 1, at one site, over a day. Eight stations, those the four windows held at ≥ 100 groups a capture.
The rate resolution is about 0.001 ppm per 130 s capture. The matched filter's bias for the real pulse shape is constant per
station, so it moves Psi's value, not its constancy.
