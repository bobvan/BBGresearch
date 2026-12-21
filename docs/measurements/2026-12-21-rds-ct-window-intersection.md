# RDS clock time as a bias-tracked anchor: intersecting many groups narrows 88 ms only to 15–25 ms, while common view of the same groups agrees to 1 ms

**MEASURED** on the kept 26 h RDS track and the 2026-11-26 two-site run; the dedicated-receiver figures are **DERIVED** from a
synthetic model built on the measured rates and sawtooth slopes; causes are **ASSUMED** unless stated. Survey, 2026-12-21,
exploratory and not registered. Bob asked whether MadHat and NewHat could observe RDS and PSIP and report their biases and
frequency errors to bbgnd, and then asked for this test. The design that follows from it is
[`rds-common-view-anchor.md`](../design/rds-common-view-anchor.md).

## Short answer

- **A bias-and-rate model for a station leaves an 88 ms window per reading.** RDS sends clock time once a minute in an 87.6 ms
  group. With the station's offset and drift removed, each reading's lateness is spread evenly across one group.
- **Intersecting many readings narrows the window, but slowly.** On this track it reached 15–25 ms after 6–12 hours of history
  (causal, as a clock would run it), and 7.5–14 ms fitted over 19 hours at once.
- **A dedicated receiver on GPS-disciplined time would reach about 4 ms after 6 hours [D].** That is the most the ATSC 1.0
  field-sync anchor needs (about 4 ms), with no margin, and only after hours.
- **Common view does much better.** The same groups timed at FoB0 and FoB1 on 2026-11-26 differed with a robust sd of
  **1.05 ms over 16 pairs** on two NTP-set host clocks, while one of the stations' own lateness spanned 2.5 s in the same two
  hours ([RDS page](2026-11-06-fm-rds-clock-time-vs-utc.md), *Two sites at once*). The station's errors are in the emission
  and cancel; a fitted model cannot cancel them.

## Conditions

- **Data:** the one-day track of [the RDS page](2026-11-06-fm-rds-clock-time-vs-utc.md), 16:55Z 11-25 to 19:03Z 11-26 at FoB0,
  paused 12:23–14:30Z. TimeHat, rtl-BBG1 (RTL-SDR Blog V3), 2.4 MS/s, `rdsct.py`; 614 windows, nine failing the track's timing
  or clip gate (`score_track.py`'s gate, reused). First copies only, as that page selects them.
- **Time base:** TimeHat's host clock under timesyncd, offset −0.4 to +1.3 ms and jitter 1.9–2.2 ms on the RDS page's runs
  (one sidecar in this track records +6.0 ms and 4.3 ms). Every window below is widened by δ on both sides for it.
- **Stations:** the three that drift steadily, 90.1, 91.5 and 94.3 MHz (+17.4, +34.8, +23.0 ppm). The others step or hold
  with late single groups and do not fit a line at all.
- **Sampling:** each station was read for 3–4 minutes in every 10, so readings come in clusters a minute apart; 91.5 has one
  reading per window, every 8 minutes.
- **Model [A]:** the encoder sends a minute's clock time in a group that ends after its own minute tick and within one group of
  it, so a reading's lateness e satisfies e − G < β ≤ e, with G = 104 bits / 1187.5 bit/s = 87.58 ms and β the station's
  lateness, linear in time (offset plus rate). One reading is a window of width G on β; the estimator keeps the set of
  (offset, rate) consistent with every window.
- **Scripts:** `NOTES/rds-track-20261125/intersect.py`, `intersect_diag.py`, `intersect_sim.py` (private working notes, with
  their outputs beside them).

## Results

**The premise holds [M].** About each station's fitted line the residual spans 83–105 ms with sd 24.8–27.0 ms, against
87.6 ms and 25.3 ms for a uniform spread over one group.

**The residual is a sawtooth, not noise [M].** Within a capture, consecutive minutes fall by 10.4, 7.6 and 8.9 ms a minute
(91.5, 94.3, 90.1; sd 0.07, 5.5 and 0.11 ms/min), then jump up by one group, so the pattern repeats every 8–12 minutes. That
fits the RDS page's model of an encoder that sends clock time every 685 groups (59.99 s), 8.4 ms short of a minute.

**Intersection, causal (from the previous H hours only, δ = 5 ms) [M]:**

| station | 1 h | 3 h | 6 h | 12 h | new reading consistent with the prediction | wrong group picked |
|---|---|---|---|---|---|---|
| 91.5 | 36.8 ms | 35.2 ms | 25.0 ms | 19.8 ms | 144 of 144 (1 h) | 0 |
| 94.3 | 28.7 ms | 26.8 ms | 23.2 ms | 14.5 ms | 224 of 225 (1 h) | 1 |
| 90.1 | 72.2 ms | 40.5 ms | 22.2 ms | 16.1 ms | 244 of 244 (1 h) | 0 |

Median width of the window on β at the time of the next reading. The one inconsistent reading at 94.3 is a single late
group, 41 ms outside the band, which also makes the 19 h fit infeasible; with it removed the fit is 10.3 ms wide. It is the
kind of event a model must detect and a common-view difference simply cancels.

**Intersection, the whole segment at once (19 h) [M]:** 91.5 7.5 ms at δ = 2 ms and 13.5 ms at δ = 5 ms; 90.1 infeasible at
δ = 2 ms, 2.6 ms at 5 ms and 13.8 ms at 10 ms; 94.3 10.3 ms at δ = 5 ms without its late group.

**Why it stalls.** The sawtooth steps about 9 ms per minute, so the readings sample only a coarse set of phases in each
cycle; the host clock costs 2δ = 10 ms of width; and this track read each station only part of the time (91.5's 8-minute
sampling nearly matches its own 8-minute sawtooth, so its phases barely move).

**A dedicated receiver [D].** Synthetic data with each station's measured rate and sawtooth slope, a group every minute, 20
random starting phases each, the same estimator:

| time base | 1 h | 2 h | 3 h | 6 h | truth outside the window |
|---|---|---|---|---|---|
| host clock (sd 1.5 ms, δ 5 ms) | 17–19 ms | 16–18 ms | 15–16 ms | 12–13 ms | 0 of 240 |
| GPS-disciplined (sd 0.3 ms, δ 1 ms) | 9–11 ms | 6–7 ms | 5 ms | 4 ms | 0 of 240 |

## What this changes

- The answer I gave Bob before the test (that tracking removes a station's bias but not its per-reading jitter, and that
  intersection might reach a few ms within an hour) was wrong on both counts. The jitter is in the emission, so common view
  removes it too; and intersection takes hours to reach 4 ms even on good time.
- For an anchor, RDS is useful through **per-group common view**, not through a published offset and rate. The design page
  sets out the arm and its first registered test.

## Bounds

One site, one day, three stations, an NTP-set host clock. The common-view figure is 16 pairs on two stations over two hours.
The dedicated-receiver figures are a model, not a measurement. PSIP was not tested here; its tables slide against the second
in the same way (the [PSIP page](2026-11-06-atsc-psip-stt-vs-utc.md)), and it needs a receiver for the whole 6 MHz channel.
