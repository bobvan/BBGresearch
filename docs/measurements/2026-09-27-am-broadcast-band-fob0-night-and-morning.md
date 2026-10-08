# WGN 720 against WBBM 780 and WSCR 670 before the WGN tower moves — a night and a morning of the AM broadcast band at FoB0, on the X310 LFRX via a VOR dipole

**2026-09-27, FoB0.** *Lead. Requested by Bob for a broadcast engineer, who asked how WBBM and WSCR compare with
WGN — whose original 750-ft half-wave tower is scheduled for relocation and downgrade — and how the Blaw-Knox
clear-channel stations WLW 700 and WSM 650 arrive at night.* Confidence: **measured** unless marked. Raw IQ retained
1-in-30 (36 blocks) beside the CSV on the measurement host (`~/am_log_2026-09-26/`). *Moved 2026-10-07 (MadHat's card was full): now `gt:~/bbg-archive/madhat-home/am_log_2026-09-26/`, verified identical by a full sha256 manifest.*

**This is a single-antenna, single-site, one-night measurement of RATIOS.** The antenna is a VOR dipole — electrically
tiny at MF — so absolute levels are low and mean little; every station was received on the same antenna in the same
second, so the *differences* between stations are fair. No range, bearing or path to any transmitter appears here or is
derivable from it; the site is FoB0 by label.

## Conditions

| | |
|---|---|
| receiver | Ettus X310, **LFRX** daughterboard (ch1), antenna mode `AB`, gain 6.0 dB (the board's maximum) |
| reference | GNSSDO+ 10 MHz + PPS, **`ref_locked` true in all 1080 rows** — frequencies are GNSS-referenced |
| antenna | VOR dipole (resonant near 112 MHz; a short dipole at MF — response rises ≈ with frequency, so 780 is *favoured* over 670 by ~0.6 dB, i.e. against WGN's margin) |
| chain | antenna → LFRX direct. **No comb, no PPS, no SDP touched.** |
| tune / rate | 2.000 MHz centre, 4 MS/s → 530–1700 kHz in one window, DC spike above the band |
| block | 1.000 s every 60 s; FFT 2²¹, Hann → **RBW 1.91 Hz** (quote it beside every figure below — peak-over-median scales with RBW) |
| estimator | for every 10 kHz slot 540–1700 kHz: carrier = max within ±100 Hz of nominal; floor = median of ±5 kHz excluding ±300 Hz; **SNR = carrier − floor** in dB; carrier offset = Hann-interpolated peak minus nominal |
| headroom | ADC peak 0.0042–0.0064 in every valid row; clip fraction 0 |
| span | 03:42–21:41Z (22:42 CDT 09-26 → 16:41 CDT 09-27), 1080 blocks, 0 capture errors |
| **valid window** | **03:42–16:28Z (738 rows)** — see *The 16:29Z event* below |
| sunrise at FoB0 | ~11:44Z |

A note on the gate: the carrier statistic is a windowed **maximum** over ~105 bins, so pure noise reads ~+8 dB against
the median ("windowed argmax" row). A 12 dB threshold therefore admits noise; **≥ 20 dB is the honest "present"**, and
the 15 dB gate used for the two skywave stations is ~7 dB above the noise maximum.

## Result 1 — WGN against WBBM and WSCR, by hour (dB over local floor, RBW 1.91 Hz, medians of 60 one-minute blocks)

| UTC | CDT | WGN 720 | WBBM 780 | WSCR 670 | WGN − WBBM | WGN − WSCR | WMVP 1000 | WYLL 1160 | WSM 650 | WLW 700 | slots ≥ 20 dB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 03Z | 22 | 53.2 | 45.6 | 43.0 | +7.6 | +10.2 | 44.5 | 43.9 | 18.5 | 11.1 | 24 |
| 04Z | 23 | 53.4 | 46.4 | 43.7 | +7.0 | +9.7 | 44.4 | 44.0 | 17.5 | 10.2 | 26 |
| 05Z | 00 | 53.4 | 46.9 | 44.5 | +6.5 | +8.9 | 43.8 | 43.1 | 19.9 | 9.4 | 26 |
| 06Z | 01 | 54.8 | 48.8 | 46.6 | +6.0 | +8.2 | 44.7 | 44.6 | 20.1 | 14.1 | 35 |
| 07Z | 02 | 50.7 | 47.7 | 45.0 | +3.0 | +5.7 | 44.5 | 44.2 | 19.3 | 9.9 | 27 |
| 08Z | 03 | 52.6 | 46.8 | 44.1 | +5.8 | +8.5 | 46.3 | 45.6 | 17.9 | 8.6 | 27 |
| 09Z | 04 | 50.3 | 46.3 | 42.7 | +4.0 | +7.6 | 47.4 | 44.8 | 11.3 | 8.9 | 25 |
| 10Z | 05 | 52.0 | 45.7 | 42.2 | +6.3 | +9.8 | 48.5 | 45.6 | 10.3 | 8.9 | 22 |
| 11Z | 06 | 50.6 | 45.7 | 41.8 | +4.9 | +8.8 | 46.1 | 46.2 | 8.9 | 8.8 | 20 |
| 12Z | 07 | 52.8 | 47.2 | 45.2 | +5.6 | +7.6 | 45.8 | 47.6 | 8.2 | 8.8 | 19 |
| 13Z | 08 | 53.0 | 48.0 | 46.4 | +5.0 | +6.6 | 46.5 | 47.8 | 8.3 | 8.6 | 18 |
| 14Z | 09 | 52.2 | 47.5 | 46.0 | +4.7 | +6.2 | 45.9 | 47.7 | 8.6 | 8.8 | 18 |
| 15Z | 10 | 53.0 | 48.9 | 48.2 | +4.1 | +4.8 | 46.0 | 47.7 | 8.4 | 8.2 | 20 |

(Hourly WGN − WBBM / WGN − WSCR above are differences of hourly medians; the aggregates below are medians of the
per-minute differences, which is the fairer statistic.)

| window | n | WGN | WBBM | WSCR | **WGN − WBBM** | **WGN − WSCR** | min-to-min sd: WGN / WBBM / WSCR | slots ≥ 20 dB |
|---|---|---|---|---|---|---|---|---|
| **night** 03:42–10:59Z (22:42–05:59 CDT) | 438 | 52.3 | 46.7 | 44.1 | **+5.6 dB** | **+8.3 dB** | 2.5 / 1.4 / 1.9 | 26 |
| dawn 11Z (06 CDT; sunrise 11:44Z) | 60 | 50.6 | 45.7 | 41.8 | +5.2 | +8.9 | 2.4 / 0.7 / 0.7 | 20 |
| **day** 12:00–15:59Z (07–10 CDT) | 240 | 52.8 | 48.0 | 46.2 | **+4.7 dB** | **+6.6 dB** | 2.4 / 1.5 / 1.8 | 19 |

**WGN is the strongest of the three at FoB0 by a clear margin at every hour, night and day.** Its margin is largest at
night (+5.6 over WBBM, +8.3 over WSCR) and shrinks by day (+4.7, +6.6): WBBM and WSCR each gain about a decibel or two
relative to WGN in daylight, WSCR more than WBBM. WGN's own level barely moves between night and day (52.3 → 52.8 dB);
the other two rise. Minute-to-minute scatter is 1.4–2.5 dB for all three, night and day alike — groundwave-steady.
Interpretation of *why* the margins differ is left to the engineer, who knows the three sites' geometry; nothing here
depends on it.

## Result 2 — the Blaw-Knox clear-channels at night (skywave)

| station | ≥ 15 dB (7 dB above the noise maximum) | window | peak | night median | min-to-min sd (night) |
|---|---|---|---|---|---|
| **WSM 650** (Nashville) | **281 of 438 night minutes (64 %)** | 03:42–10:45Z (22:42–05:45 CDT) | **27.1 dB** | 17.2 dB (hourly medians 17.5–20.1 through 08Z, then 11.3 → 8.9 by 11Z) | 5.0 dB |
| **WLW 700** (Cincinnati) | **42 of 438 (10 %)** | 03:59–07:34Z (22:59–02:34 CDT) | **26.0 dB** | 9.5 dB (hourly medians 8.6–14.1; best 06Z) | 3.3 dB |

WSM was present most of the night and faded out an hour before local sunrise; WLW arrived in patches for a few minutes at
a time, best around 01 CDT, and was at the floor after 02:34 CDT. Both show skywave-class fading (sd 3–5 dB against
1.4–2.5 for the groundwave stations). Whether the Blaw-Knox towers' suppression of high-angle radiation shows up in these
numbers is a question about two different paths and two different transmitters, which this single site cannot separate —
recorded as what was received, not explained.

## Result 3 — carrier frequency offsets (GNSS-referenced, relative)

Medians over the valid window, Hz from nominal. ⚠ **Relative, not absolute:** the LFRX carries its own additive
tune-truncation term (measured +3.55 Hz at 10 MHz on this board, not yet pinned at MF), common to every station.

| WSM 650 | WSCR 670 | WLW 700 | WGN 720 | WBBM 780 | WMVP 1000 | WYLL 1160 |
|---|---|---|---|---|---|---|
| **+9.51** | +0.52 | −0.22 | +1.10 | +0.31 | −0.07 | +0.59 |

Six of the seven sit within ±1.1 Hz of each other; **WSM's carrier sits ~9–10 Hz high relative to the rest** — a station
property, not a receiver one (same capture, same reference), and the kind of thing a broadcast engineer may find more
interesting than the levels.

## The 16:29Z event — an unannounced change to the receive chain, detected by the run's own data

Between 16:28:57Z and 16:29:57Z (11:29 CDT), in one step: WGN 54.7 → 9.1 dB, WBBM 49.3 → 10.6, WSCR 47.5 → 6.4, ADC peak
0.0058 → 0.0005, band occupancy 20 → 1 station. Only WMVP 1000 remained above 20 dB (~26 dB, from 46). `ref_locked` stayed
true, the capture stayed clean, the process never errored. Groundwave from 50 kW stations does not vanish at 11 AM; **the
antenna path to the LFRX changed** — disconnected or moved — and no change notice was sent. Every row from 16:29:57Z to
the end (342 rows) is excluded above. Cause: **unknown, flagged to Bob** (the "wiring history is the suspect" pattern —
an unplug, not a new connection). It is also a clean instance of the safety net working: a long run with its conditions
logged detects the change nobody announced, which is why the log carries `ref_locked` and ADC peak beside every row.

## Pitfalls for the next person

- **State the RBW with every peak-over-median figure.** These are at 1.91 Hz; a 1 kHz Welch estimate of the same
  carrier reads ~20 dB lower and is not a change.
- **A windowed maximum is an extreme-value statistic.** Noise alone reads ~+8 dB here; 12 dB is not "present". The
  run's first summary said "66 of 117 slots carry a carrier ≥ 12 dB" — about 20 do at ≥ 20 dB.
- **Ratios, not absolutes, on an antenna this far off-resonance** — and say which way the antenna's own slope leans.
- **Carrier offsets from a comb-less capture are relative** until the receiver's additive tune term is pinned at that band.

## Summary for a broadcast engineer (plain language)

Over one night and the following morning at a fixed site in the Chicago metro, on one small antenna, with a
GNSS-referenced SDR: **WGN 720 was the strongest of the three by about 5–6 dB over WBBM 780 and 7–8 dB over WSCR 670 at
night, and by about 5 and 7 dB in daylight** — steady hour to hour to within a decibel or two. WGN's level itself barely
changed between night and day; WBBM and WSCR came up a little in daylight. **WSM 650 was in for most of the night** (about
two-thirds of the minutes at a solid level, peaking ~27 dB above the floor, gone about an hour before local sunrise);
**WLW 700 was in only in patches** — about one minute in ten, mostly between 23:00 and 02:30 CDT, peaking about the same.
Both showed the fading you'd expect of skywave. One incidental: **WSM's carrier sits about 9–10 Hz high** relative to the
Chicago stations, all measured against the same GNSS reference in the same second. The run is a before-baseline for the
WGN tower; repeating it after the relocation, on the same antenna and receiver, is the comparison that would show what
the half-wave tower was doing.
