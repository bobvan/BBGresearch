# Relative received level, AM 670 and 780 kHz — for an outside enquiry

**Prepared 2026-09-23** in response to a report that the 670 and 780 kHz transmitter sites
have recently moved. **These are RELATIVE levels on one night from one site. They are not
field strength, and they do not constitute a before/after.** Read the limits before the table.

## Conditions

| | |
|---|---|
| when | **2026-09-21 22:58 → 2026-09-22 01:13 UTC**, 810 blocks of 2.0 s, spanning local sunset |
| where | one fixed site, **Wheaton, IL** (≈ 41.866 N, 88.107 W) |
| receiver | RTL-SDR, **direct sampling**, 2.4 MS/s, centre 1115 kHz — the whole MF band in one window, so every channel is measured **simultaneously through one signal path** |
| antenna | **a directional TV antenna aimed at Willis/Hancock** — roughly **λ/300 at 1 MHz**, and pointed at the TV towers, not at any AM site |
| statistic | carrier peak over the **local spectral median**, in dB. Not dBµV/m |
| injected comb | disarmed in **808 of 810** blocks; both frequencies are off the comb grid (670/32 = 20.9375, 780/32 = 24.3750) |

## Result

| | median SNR | sd | rank |
|---|---|---|---|
| **670 kHz** | **42.57 dB** | 1.76 | **5th of 118 channels** |
| **780 kHz** | **43.80 dB** | 1.40 | **4th of 118 channels** |

Ten strongest, same run, for context:

| | | | | |
|---|---|---|---|---|
| 720 — 49.75 | 1160 — 46.75 | 1000 — 43.84 | **780 — 43.80** | **670 — 42.57** |
| 1680 — 40.75 | 890 — 40.53 | 1340 — 39.66 | 820 — 38.86 | 1200 — 37.05 |

**Both are groundwave-dominated here, and that is the one inference worth passing on.** Across
the sunset transition the band's *median* SNR rose **+2.4 dB** as skywave arrived, while these
two barely moved — 670 went 42.48 → 42.36 dB and 780 went 44.34 → 43.21 dB, first quarter of
the run against the last. Weak channels changed by tens of dB in the same window. Stations whose
level is set by groundwave at this distance are exactly the ones that *should* sit flat.

Their scatter is also among the tightest in the band (sd 1.40 and 1.76 dB over 2.25 h).

## What this cannot tell you

1. **It is not calibrated.** dB over a local spectral median, not field strength. There is no
   calibrated antenna factor, so no number here converts to dBµV/m.
2. **The antenna is wrong for the band and its pattern is unknown.** It is a TV antenna at
   ~λ/300, aimed at the TV towers; the vendor publishes no gain or front-to-back and we have not
   measured it. Comparisons *between channels in this table* are meaningful because they share
   one path in one capture. **Anything involving direction is not** — and a transmitter site
   move changes bearing, so with an uncharacterised directional pattern a level change here
   could be geometry rather than power.
3. **There is no usable before/after.** An earlier reading exists — 780 kHz at 8.2 dB SNR on
   2026-09-05 — but it was taken on a **VHF dipole** at a different sample rate and gain, and
   the antenna was changed on 2026-09-15. The ~35 dB difference is configuration, not the
   transmitter, and the two epochs must not be subtracted.
4. **One site, one receiver, one night.**

## The check that makes the numbers usable anyway

The ADC sat at full scale in **707 of 810 blocks**, which would normally void a level report.
It does not here, and this was verified rather than assumed: binning by ADC peak across a **28×
range** gives

| adc_peak | n | 670 kHz | 780 kHz | 720 kHz |
|---|---|---|---|---|
| 0.000–0.500 | 1 | 40.31 | 46.07 | 46.75 |
| 0.500–0.900 | 24 | 42.29 | 43.52 | 49.51 |
| 0.900–0.999 | 78 | 42.89 | 43.73 | 50.09 |
| ≥ 0.999 | 707 | 42.57 | 43.83 | 49.73 |

Flat to ~1 dB across the whole range (the 0.000–0.500 row is a single block). A
peak-over-local-floor statistic is insensitive to the rail because clipping lifts carrier and
floor together. *Confidence: measured.*

## What would actually answer the question

**The move date.** If the sites moved *after* 2026-09-21, this run is a clean "before" and a
repeat in the identical configuration — same antenna, same aim, same centre, same rate, same
statistic — would give a genuine before/after on the same night-time path. If they moved before
it, this is an "after" with no counterpart and the comparison cannot be made from our data.
