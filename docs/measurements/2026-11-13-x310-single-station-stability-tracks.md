# Single-station stability on one instrument: two television pilots and three AM carriers tracked on the X310 against the GNSS (GPS)-disciplined reference

**MEASURED** 2026-11-13, 21:55–23:26Z, FoB0. Author: Survey; the lead ran every capture. Scored by the rule fixed and hashed
before any 30-minute track was opened (`tools/x310track_score.py`, with AMENDMENT-1; no post-hoc option was used for any
number on this page). The plan is available from the author. Freeze record:
`docs/registrations/2026-11-13-x310-single-station-tracks/`. Data: `/exp/survey/x310track/`. The VOR-candidate tracks of the same day are on
[their own page](2026-11-13-x310-vor-candidates-and-11455-stability.md).

## Why

The paper's stability figure mixed instruments: FM and AM as differences of two stations on a dongle, television pilots as
single stations on the X310. These tracks put one station per class on one receiver and one reference.

## Setup

| | AM carriers | VHF pilot, ch 10 | UHF pilot, ch 26 |
|---|---|---|---|
| X310 board, port | BasicRX, read as the input pair "AB"; the whip is on input B, input A open (see Bounds) | WBX-120, TX/RX | WBX-120, RX2 |
| antenna | 20 cm vertical whip on a feedline | horizontal 1.14 m VHF dipole through a Nooelec Flamingo+ FM stop filter | DB8e UHF array via CM-3424 out 1 |
| gain | none (no gain element) | 25 dB, proved from the data (6.14 dB step) | 15 dB, proved (6.48 dB step) |
| tune | 0.995 MHz, three carriers in one capture | 192.609441 MHz | 542.609441 MHz |
| time (UTC) | 21:55:31–22:25:39, daylight; sunset was about 22:30 | 22:25:42–22:55:53 | 22:55:54–23:26:05 |

Common to all: clock and time external (GNSSDO+ / SXT-D), read back; device time set from the PPS; 1 MS/s; each carrier mixed
to DC and reduced to 4 kS/s; 1800 s; 1800/1800 blocks, no overflow, no lost sample; reference locked at both ends (and the
synthesizer, where the board has one). ADC peak 0.007–0.047 of full scale.

## Results

All five carriers are VALID by the frozen rule. TDEV and overlapping ADEV from phase at 10 Hz; every point has more than
11,000 terms.

| carrier | level (1 Hz) | offset | TDEV 0.1 s | 1 s | 10 s | 30 s | 100 s | 300 s | ADEV 1 s / 30 s / 300 s |
|---|---|---|---|---|---|---|---|---|---|
| UHF ATSC 1.0 pilot, ch 26 | 56.9 dB | +6.949 Hz (+12.8 ppb) | 0.0012 ns | 0.0076 ns | 0.0152 ns | 0.0805 ns | 0.540 ns | 2.01 ns | 2.0e-11 / 5.0e-12 / 1.5e-11 |
| VHF ATSC 1.0 pilot, ch 10 | 55.8 dB | -0.428 Hz (-2.2 ppb) | 0.0037 ns | 0.0354 ns | 0.253 ns | 1.39 ns | 9.92 ns | 7.49 ns | 7.5e-11 / 8.4e-11 / 8.0e-11 |
| AM carrier, 720 kHz | 49.0 dB | +0.755 Hz (+1049.2 ppb) | 1.34 ns | 1.29 ns | 7.84 ns | 23.39 ns | 30.87 ns | 55.91 ns | 4.9e-09 / 1.7e-09 / 4.1e-10 |
| AM carrier, 780 kHz | 45.6 dB | +0.077 Hz (+98.2 ppb) | 1.71 ns | 1.33 ns | 22.60 ns | 75.53 ns | 356 ns | 2576 ns | 4.2e-09 / 5.3e-09 / 1.6e-08 |
| AM carrier, 670 kHz | 39.9 dB | +0.650 Hz (+969.7 ppb) | 4.06 ns | 2.04 ns | 8.29 ns | 28.16 ns | 167 ns | 1045 ns | 8.4e-09 / 1.9e-09 / 6.5e-09 |

- **The UHF pilot replicates.** ADEV 5.0×10⁻¹² at 30 s matches the 2026-09-02 recomputed value for the same station on a
  different day and reference (the M600 then, the GNSSDO+ now). TDEV at 1 s is 0.0076 ns against 0.013 ns then.
- **The VHF pilot replicates** its 2026-08-31 value at 1 s (0.035 ns against 0.039 ns).
- **No curve averages down.** From 0.1 s onward every TDEV rises with averaging time: each track measures the transmitter's own
  oscillator, not noise.
- **The AM carriers** sit at 1.3–2.0 ns at 1 s, single-station, by day; the 2026-09-05 pair figure was 2.0 ns. Beyond a few
  seconds the three stations differ by more than a decade (56 ns to 2.6 µs at 300 s).

## Two-hour pilot tracks and night-time AM tracks (2026-11-15)

**MEASURED**, same instrument, reference, tool (`53dbe817`) and wiring as above; scorer `3248f7ae` (the frozen rule with its
three dated amendments; the third extends the averaging times to 1,000 and 3,000 s). All five tracks are VALID with no gaps.
Start times are UTC; the AM tracks are 30 minutes each, in darkness.

| carrier | start | level (1 Hz) | offset | TDEV 0.1 s | 1 s | 10 s | 30 s | 100 s | 300 s | 1,000 s | ADEV 30 s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UHF ATSC 1.0 pilot, ch 26, 2 h | 11-15 02:42Z | 57.1 dB | +12.8 ppb | 0.0010 ns | 0.0024 ns | 0.0135 ns | 0.0684 ns | 0.464 ns | 2.55 ns | 3.33 ns | 4.3e-12 |
| VHF ATSC 1.0 pilot, ch 10, 2 h | 11-15 07:46Z | 55.7 dB | -2.2 ppb | 0.0028 ns | 0.0341 ns | 0.246 ns | 1.17 ns | 6.2 ns | 3.95 ns | 1.76 ns | 7.3e-11 |
| AM carrier, 720 kHz, night | 11-15 02:12Z | 49.5 dB | +1056.4 ppb | 1.54 ns | 1.44 ns | 6.92 ns | 20.4 ns | 41 ns | 76.1 ns | — | 1.5e-09 |
| AM carrier, 780 kHz, night | 11-15 06:45Z | 45.2 dB | +43.3 ppb | 2.09 ns | 1.25 ns | 19.8 ns | 65.8 ns | 220 ns | 587 ns | — | 4.5e-09 |
| AM carrier, 670 kHz, night | 11-15 07:15Z | 43.9 dB | +1014.1 ppb | 2.75 ns | 1.75 ns | 7.93 ns | 24.6 ns | 72 ns | 133 ns | — | 1.8e-09 |

- **Both pilots repeat their 30-minute values** at short averaging times (ch 26: ADEV 4.3×10⁻¹² at 30 s against 5.0×10⁻¹²;
  ch 10: 0.034 ns at 1 s against 0.035 ns) and their offsets to 0.1 ppb.
  The exception is ch 26 at 1 s, 0.0024 ns against 0.0076 ns on 11-13; which of the station and the instrument changed is
  not known.
- **The VHF pilot turns over.** Its TDEV peaks near 100 s (6.2 ns) and falls to 1.8 ns at 1,000 s, which is what an
  oscillator steered to an external reference shows: free at short times, held at long ones. The UHF pilot is still rising
  at 1,000 s (3.3 ns). The two cross near 500 s.
- **3,000 s is not reached.** Two hours give too few terms there; no value is reported.
- **The AM carriers are not worse at night** on these three stations: 1.3–1.8 ns at 1 s, and 76, 587 and 133 ns at 300 s
  against 56, 2,576 and 1,045 ns by day. One night, 30 minutes each: that bounds nothing about skywave on other nights.
  ⚠ Added 2026-11-17: on this indoor whip, day against night also compares the room (see Bounds, *local steps*), so the
  comparison does not measure skywave.
- **An earlier two-hour ch 10 track (04:42Z)** has one gap, caused by an archive job on the host. Scored with the gap skipped
  (amendment 2, post hoc) it agrees with the rerun above; the rerun is the one reported.

## Bounds

- **Local steps: the AM tracks contain sudden steps of 30–70 ns that are ours, not the stations'** (found 2026-11-17, while
  searching these tracks for a 100 ns step of the X310's clock that Caleb had seen once; none was found, see below).
  - **Measured.** In the 11-13 daytime capture, which holds three stations at once, all three carriers step inside one
    0.2 s bin at 22:18:54Z (720 kHz −33 ns, 780 kHz −32 ns, 670 kHz −67 ns) and step back about 10 s later (+34, about +27,
    +45 ns). A third common step is at 22:16:07Z (+30, +78, +36 ns). The 780 kHz level fell about 1 dB for those 10 s. Three
    stations cannot step together, so the cause is on our side.
  - **Derived, not shown.** The steps are equal neither in time nor in phase across the three carriers, and a level moved,
    so the RF path changed and not the sampling clock: a 20 cm whip indoors, on a two-input mode with one input open,
    couples through the room and the building wiring, and something switching or someone moving would do this.
  - **The single-carrier night tracks** each show one persistent step of similar size: 720 kHz −68 ns at 02:35:08Z 11-15
    and 670 kHz −67 ns at 07:20:49Z 11-15, each with about +1 dB of level. With one carrier per capture these cannot be
    separated from the station.
  - **Consequence.** Beyond a few seconds the AM figures are upper bounds on the stations. The pilots are not affected.
  - **No 100 ns clock step in any track examined.** Statistic: mean phase of the next 1 s minus the last 1 s; a step of the
    expected size injected into each track was recovered at full size. Largest found against what a 100 ns step would show:
    ch 26 0.22 against 1.45 rad; ch 10 0.71 against 1.45 rad (the weakest bound); AM by day 0.16 / 0.27 / 0.27 against
    0.45 / 0.49 / 0.42 rad (720 / 780 / 670 kHz); AM by night 0.32 / 0.14 / 0.31 rad. Not examined: the second daytime AM
    capture (the scorer refuses its unwrap) and the gapped ch 10 run.
- **The AM tracks read one antenna through a two-input mode** (recorded 2026-11-14, from the tracks' own sidecars and Bob's
  statement of the wiring). The tool selected the BasicRX's "AB" pair, which treats input A and input B as the two halves
  of a complex signal. The whip is on input B and input A was open. A carrier arriving on one input only still appears at
  its own frequency with a steady phase, so the stability figures stand. Its level and carrier-to-noise are a few dB lower
  than a single-input capture would give, and noise from the open input is included. The mirror of each station falls at
  the negative of its own frequency, far outside the capture, so no other station's image lies on a tracked carrier.

- **The offsets are not validated.** They are read against the frequency the X310 reports it tuned to; that report was checked
  to about 0.03 Hz at UHF on 2026-10-29 and not at these tunes. Channel 10 reads −2.2 ppb here against +0.19 ppb in August, a
  0.46 Hz difference that may be the instrument. A constant tuning error does not move a stability figure.
- **The instrument's own floor is not measured.** No clean source was tracked, so the pilots' curves are upper bounds on the
  stations. The 1 ps at 0.1 s on channel 26 is the lowest thing this chain has shown.
- **One station per class, 30 minutes, one evening.** The pilot tracks ran across and after sunset.
- **The VHF dipole's port carries our own comb** (see the VOR page). Channel 10's pilot is about 17 kHz from the nearest comb
  line, which the 4 kS/s reduction attenuates but does not remove; at 56 dB over the floor the pilot dominates.

## What follows

- The two-hour pilot tracks and night-time AM tracks are in the 2026-11-15 section above.
- The survey paper's stability figure is drawn from these tracks.
