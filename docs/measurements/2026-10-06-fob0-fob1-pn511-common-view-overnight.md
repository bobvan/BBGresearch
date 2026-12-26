# FoB0 ↔ FoB1 overnight: FoB1's PN511 observations transfer time to FoB0's weak indoor feed

**Confidence:** measured, offline, in **shadow mode**. Both clocks stayed GNSS-disciplined all night, and nothing was
steered on these observations. Covers 147 paired 4-minute slots, 2026-10-06 01:24–11:08Z.

## Question (Bob, 2026-10-05)

Can corrections from FoB1 be applied at FoB0, using FoB0's current **weak UHF signal**? FoB0's TV antenna is indoors,
behind a window and trees, and about 10 dB down on run11. That makes it a stand-in for an indoor BBG clock.

## Conditions

| | FoB0 (MadHat) | FoB1 (NewHat) |
|---|---|---|
| receiver | NANO1 (NESDR Nano 3), tuner mode | NESDR1 (SMArt v5), tuner mode |
| antenna | TV antenna, **indoors** through a window | 14.4 cm UHF whip |
| clock | bbgld, own ZED-X20P, ~7 ns rms | bbgld, own ZED-F9T, 14.5 ns rms (good samples) |
| ATSC gain | 40.2 dB | ch19 8.7, ch24/ch33 15.7 dB |

- **Session:** every 240 s on the UTC grid. One continuous capture runs an epoch tune at 30.048 MHz (tuner mode,
  19.7 dB), then ch19, ch24 and ch33 (2 s each, 2.048 MS/s), then the epoch tune again. Code is `deploy/2026-10-06c`.
- **Detection:** all fields of a capture are folded at the exact field period (`bbgad@pn511`). The arm's per-session
  log, `pn511-obs.csv`, is the data, and each site's `y` is the station field-train phase mod 15.625 µs against that
  site's comb epoch.
- **Detection rate:** 147/147 on every channel at both sites, ch33 at FoB0 included.

## Result 1: a single site's PN511 phase is not usable across sessions

> **CORRECTED 2026-10-06 ~12:00Z, the same morning.** The conclusion below is WRONG. The series is not random. Each station
> advances by a **constant amount per 240 s slot**, folded into the cell, and both sites find the same advance
> independently:
>
> | station | advance per slot, mod 15.625 µs | coherence FoB0 / FoB1 | residual robust sd, FoB0 / FoB1, after a quadratic (rate drift) |
> |---|---|---|---|
> | ch19 | 6565.5 ns (both) | 0.97 / 0.99 | 169 / 126 ns (before: 592 / 381) |
> | ch24 | 3318.5 ns (both) | 0.67 / 1.00 | 345 / 79 ns |
> | ch33 | 5483 ns (both) | 1.00 / 1.00 | 188 / 157 ns |
>
> So the stations run at **steady rate offsets**: at least ~3e-8, ambiguous by whole cells per slot, which is aliasing at a
> 240 s cadence. A model holding a **per-station rate**, with slow drift, follows a single site's phase across sessions to
> ~80–190 ns. The arm's nearest-branch unwrap was the error, not the observable. The per-site arms are not lost: they
> need a rate state. Any whole number of 240 s slots predicts correctly from the folded advance alone. Other gaps need
> the true rate, which the station's pilot frequency should supply. The text below is kept as written.


Between consecutive slots, each site's `y` moves by **5–10 µs robust sd**, against a 15.625 µs cell. On ch19 and ch33,
146 of 146 steps exceeded 3 µs at both sites. So the arm's cross-session unwrap, which assumed a station rate offset
below about 3e-8, **does not hold for these stations.** Their field clocks are not on our exact field grid at that
level. ATSC's symbol-rate tolerance is ±30 Hz on 10.76 MHz, or ±2.8 ppm. The per-site `pn511:chN` arms in each
bbgld's filter are therefore feeding it a series that wraps at random. **Withdraw them as per-site arms** before
anything leans on them. They carry no weight in steering today.

## Result 2: the same-slot difference FoB0 − FoB1 is stable, so common view works

Whatever the station's clock does in a slot is common to both sites and cancels.

| channel | FoB0 − FoB1, robust sd per slot | 16 min average, sd | 60 min average, sd | trend |
|---|---|---|---|---|
| ch19 | **132 ns** | 150 ns | **31 ns** | +3 ns/h |
| ch33 | **190 ns** | 109 ns | **77 ns** | +15 ns/h |
| ch24 | 411 ns | 574 ns | 47 ns | −2 ns/h |

- **This is the corrections test passing.** FoB1's per-slot station phase, applied to FoB0's, recovers FoB0's clock
  against FoB1's. Both are GNSS-disciplined, so the truth is constant, and it holds to about 130–190 ns per 4-minute
  slot. That is the PN511 class this project expected (~150–250 ns), now on an indoor-grade feed.
- **FoB0's weak signal is not the limit.** On ch19 the slots where FoB0 folded weaker than its median scatter 130 ns,
  against 118 ns for the stronger half. On ch24 and ch33 the weak half is no worse.
- **Plain sd is inflated by occasional large outliers** (ch24 up to 5.2 µs, ch19 up to 1.3 µs), so the per-slot figures
  above are robust (MAD) values. The averages are plain sd over 36 and 9 values, so they are rough.

## Result 3: a component shared across channels limits the per-slot figure

The ch19 and ch33 residuals correlate at **+0.64**, so the per-slot median of ch19 and ch33 (160 ns) is no better than
ch19 alone. A component common to all channels in one session at one site is not a station or multipath effect. It
points at each session's **timing reference**: the 30.048 MHz tuner-mode epoch fit, and the shift each retune adds.

- **The epoch closure** (ep1 against ep0 across 4 retunes) spreads about **140 ns robust sd at each site**. BBG3's HF
  direct-sampling epoch held to ±5 ns.
- **The closure explains little of the shared residual:** correlation +0.15, and subtracting a fraction of it improves
  the per-slot sd only from 181 to 156 ns. So the shared ~150 ns comes from the epoch or retune path but is not what
  the closure measures.
- **Next discriminator:** an epoch with known ±5 ns behavior. NANO1 has no HF path, and a bbgld session runs in one
  mode, so this needs either per-segment direct-sampling switching inside a session on NESDR1, BBG0 or BBG3, or the
  X310 at FoB0.

## What this changes

- ~~**The design's split is confirmed by measurement.** A single site cannot use PN511 as a holdover arm.~~ **Corrected
  above:** a single site can follow the station with a rate model, at ~80–190 ns. A correction from a GNSS-good site
  removes the station clock entirely, and is the stronger form (the network-GNSS clock class).
- **The 50 ns closure gate** in `bbgad@pn511` is set for HF direct sampling. For a 30 MHz tuner-mode epoch, 140 ns is
  the measured spread. Gate at a multiple of the run's own spread, never a constant.
- **NewHat's +100 ms TIM-TM2 samples recurred,** 798 of them from 07:01:43 to 10:22:25Z, the same time of night as
  2026-10-05's 07:34:57Z event. bbgld's gate rejected every one, and the good samples held 14.5 ns rms with a 75 ns
  maximum. Candidate mechanism, not established: the receiver's own TIMEPULSE has a 100 ms pulse by u-blox default,
  and its edge may couple into EXTINT. The +100,000,011–019 ns values fit that.

## Addendum (2026-10-06 ~12:00Z): the stations' true rates, which settle the cell ambiguity

Method (Survey's suggestion): in each R1 session, fit the **field period within each PN511 segment** from per-field
arrivals (~80 fields, FoB1's NESDR1, where each field clears 8σ alone). Scale it by the session's own
sample-rate error ε from the ep0/ep1 comb fits, which bracket the segment. This uses the assumption that the field rate
*is* the symbol clock (313 × 832 symbols per field, by construction). It does **not** assume the pilot or carrier shares that
reference. Rates are against the GNSS-disciplined PHC, so against UTC via GPS.

Data: 11 complete raw sessions in NewHat's spool, 10:2x–11:36Z. **Two had a failed epoch fit:** ep0 and ep1 disagreed
by ~2 ppm, against ≤30 ppb normally. **Two more were the first sessions after a restart**, with ε still moving. The 7
consistent sessions give:

| station | measured rate | candidate from the per-slot advance | miss | next candidate |
|---|---|---|---|---|
| ch19 | −95.1 ± 4.1 ppb | **−92.46 ppb** | 2.6 ppb | 15 se away |
| ch24 | −78.8 ± 4.1 ppb | **−78.93 ppb** | 0.2 ppb | 16 se away |
| ch33 | −22.4 ± 5.0 ppb | **−22.85 ppb** | 0.4 ppb | 13 se away |

- **The ambiguity is resolved for all three stations.** Each field clock runs **tens of ppb slow against GPS**, and
  none is GPS-locked at this level. A per-station rate prior of this quality lets any single site, and bbgnd's filter,
  unwrap the series across any gap, not only whole 240 s slots.
- **Per-session scatter is ~11 ppb.** That is the field-period fit plus the ε fit over one session, and averaging 7
  sessions gives ~4 ppb.
- **The epoch fit sometimes fails grossly** (2 of 11 here). `bbgad@pn511` should gate on ep0/ep1 ε agreement. It is a
  candidate source of the large outliers in the common-view series, untested.

## Addendum (2026-10-06 ~13:20Z): part of the shared per-session term is noise in the session's sample-rate fit

Caleb (`2026-10-06-tuner-vs-direct-epoch-closure-bbg1.md`) measured the tuner-mode epoch closure on BBG1, in the same
session pattern at **fixed gain**: **20 ns robust sd**. So the R820T tuner path does not by itself produce ~140 ns. On the
overnight data:

- **The closure tracks the session's ε fit:** corr +0.83 at FoB0 and +0.66 at FoB1, at +5.2 and +3.6 ns/ppb. Removing
  that trend leaves 85 and 94 ns. The slope is far below the ~21 ns/ppb that a sign slip would give over a ~10 s
  session, which Caleb flagged as the trap. It points instead at **noise in the single 2 s ε fit**.
- **That fit is used to place every ATSC segment.** The arm scales by ep0's ε alone, so an ε error δ misplaces a
  segment Δt after ep0 by δ·Δt. At 30 ppb and 2.5–7.5 s that is 75–225 ns, common to all channels in the session.
- **A smoothed ε helps, partly.** Using a running median of ε over ±7 sessions instead of each session's own fit takes
  FoB0 − FoB1 from 132 / 411 / 190 to **107 / 289 / 184 ns** (ch19 / ch24 / ch33). That is a real part of the shared
  term, not all of it. Caleb's next candidate is the **in-session gain step** (19.7 dB at the epochs, 40.2 / 15.7 / 8.7 dB
  on the ATSC tunes), which his fixed-gain run did not exercise.
- **Design consequence (derived):** placement should use the best available ε. That is at least the ep0/ep1 mean, which
  the v2/v3 logs now carry, and better a slow model of each dongle's ε across sessions, which bbgnd's filter or bbgld can
  hold.
- **Update ~13:40Z.** Caleb **ruled out the gain step.** His 15 sessions with gain stepped 29.7 → 40.2 → 29.7 inside each
  session gave a closure of 21.3 ns robust sd, the same as fixed gain. He also measured a single 2 s ε fit at ~5 ppb,
  which is ~50 ns over a ~10 s placement.
- **Our ε is a line-frequency fit over the first 2²¹ samples, ~1 s of each 2 s epoch.** Two levers follow: fit the whole
  segment or a longer one (noise falls as T^−3/2), or use the epoch **phases**, which the closure already compares.
- **Closure interpolation, tested offline:** subtract each segment's share of the session closure, the fraction of the way
  from ep0 to ep1 times (closure − median). FoB0 − FoB1 becomes **120 / 270 / 158 ns** per slot and 28 / 54 / 31 ns
  hourly, against 132 / 411 / 190 and 31 / 47 / 77 uncorrected (ch19 / ch24 / ch33). That is similar to the smoothed-ε
  gain. It belongs in bbgnd's prototype, where both can be tried together and judged by withhold-and-predict.
