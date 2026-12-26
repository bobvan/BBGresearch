# bbgnd's transmitter filter: per-transmitter clock states from every site's observations

*Design, 2026-10-06 (Bob: "go ahead with the design page, run bbgnd on gt"). Nothing here is built yet. Inputs are
measured. The model and its expected gains are derived, and the validation in §5 is what decides them.*

> **Vocabulary (Bob, 2026-10-06):** what this page calls a transmitter's clock is a **SigClock**, the clock behind one
> observable signal (ch19 PN511 here). What the filter publishes is a **SigNetCorr**. A clock's own estimate is a
> **SigLocalCorr**. The payload is `BBG-SIGCORR`, formerly `BBG-TXC`. GLOSSARY *SigClock*.

## 1 · Why bbgnd needs a filter

Last night's FoB0 ↔ FoB1 run (`docs/measurements/2026-10-06-fob0-fob1-pn511-common-view-overnight.md`) gives the
facts this design rests on:

- **Each station's field clock runs at a steady rate.** Measured: ch19 −92.46, ch24 −78.93, ch33 −22.85 ppb against GPS.
  A single site follows the station to 80–190 ns once that rate is modelled.
- **The same-slot difference between sites cancels the station.** It scatters 132–190 ns per 4-minute slot, and
  31–77 ns as an hourly average.
- **A ~150 ns error is shared by all channels in one session at one site.** It comes from the 30 MHz epoch or retune
  path, not from the stations.
- **Some sessions fail outright:** the epoch fit (now gated) and occasional large outliers.

A filter at bbgnd turns these per-site, per-session numbers into a **smoothed, predicted state per transmitter**.
Published as a correction, it is better than any single slot, stays valid between slots, and survives a missed session.

## 2 · Observation model

For site *s*, transmitter *j*, session *k* (one 240 s UTC slot), with `y` as logged by `bbgad@pn511` (ns, mod
H = 15,625 ns):

```
y[s,j,k] = θ[j](t_k) + d[s,j]/c + b[s,j] + c[s](t_k) + e[s,k] + n[s,j,k]      (mod H)
```

| term | what it is | treatment |
|---|---|---|
| `θ[j]` | transmitter *j*'s field-clock phase against UTC via GPS | **state**, with rate `ρ[j]` and slow drift |
| `d[s,j]/c` | propagation, site to transmitter | **known**: bbgnd holds site positions (never committed) and public transmitter coordinates |
| `b[s,j]` | everything else that is constant: receiver and channel delay, retune constants, multipath | **state**, near-constant (tiny random walk) |
| `c[s]` | site clock against UTC via GPS | **known** while the site has GNSS: bbgld's own phase and its sd, ~7–15 ns. Unknown for a site in outage. That is the quantity the corrections deliver, and bbgnd never needs it |
| `e[s,k]` | the per-session shared term (~150 ns, measured) | **not carried**: enters as correlated measurement noise. All of a site's channels in one session share it, so `R = diag(σ_n²) + σ_e²·11ᵀ` |
| `n[s,j,k]` | per-observation noise: fold timing plus multipath variation | the arm's σ, floored |

- **One degeneracy, resolved by convention.** `θ[j]` and `b[s,j]` are separable only up to a constant per transmitter.
  Fix `b[ref,j] = 0` at a reference site. The published `θ` then carries the reference site's **receiver delay** but not
  its geometry, because `d/c` is subtracted. It stays position-free, as `inter-clock-exchange-over-ntrip.md` §9
  requires. Absolute transmitter phase needs one site with calibrated delay, which is Caleb's remit.
- **The cell ambiguity** is handled by prediction. Each new `y` is unwrapped to the cell nearest the filter's
  prediction. With the rate known to ~4 ppb, a 240 s prediction is good to ~1 ns against a 7.8 µs half-cell.
  - A **new** transmitter needs its rate first. Add a **rate observation** per segment: the within-segment field period,
    scaled by the session's own sample-rate fit, as measured this morning at ~11 ppb per session. That resolves the
    aliasing automatically.
  - This means `bbgad@pn511` should **log the field period** per segment, a small change.

## 3 · States and noise

- **Per transmitter:** `[θ, ρ]`, plus drift if the overnight quadratic term proves real. Process noise starts from the
  overnight residuals and is **validated on a real coast** (§5), never fitted and trusted. A Q fitted elsewhere in this
  project was 5.6× overconfident.
- **Per site and channel:** `b`, with a small random walk for slow thermal and multipath change.
- **Per site:** the shared-session σ_e. Start at 150 ns and estimate it from the multi-channel residuals.
- **Size today:** 3 transmitters × 2 + 2 sites × 3 channels = 12 states, small enough for a plain numpy filter on gt.
  At six sites and ~20 transmitters it is ~160 states, still trivial for numpy. Unlike bbgld's pure-Python filter, it
  runs nowhere near a timing path.

## 4 · Outputs

- **Per transmitter,** each slot and on demand: `θ(t)`, `ρ` and their σ, as the future `BBG-SIGCORR` payload, flagged as a SigNetCorr. A receiving
  clock applies it with its **own** `d/c` and its own calibrated `b`: `c[s] = y − θ − d/c − b`.
- **Each clock's `b`** comes from times it had GNSS, either kept locally or sent privately by bbgnd. It is never
  published.
- **Per site health:** innovation statistics, outlier counts, and which sites currently agree.

## 5 · Validation: the tests that decide whether the filter adds value

| test | how | beats what |
|---|---|---|
| **withhold and predict** | treat FoB0 as in outage for a stretch: estimate `c[FoB0]` from FoB0's `y` and the filter's `θ` built from FoB1 alone, and compare with FoB0's own GNSS (~7 ns truth) | raw same-slot common view (132/190 ns) and hourly averages (31–77 ns) |
| **coverage** | fraction of withheld errors inside the claimed 1σ | must be ~68 %. This is what validates Q |
| **coast** | also withhold FoB1's updates for τ minutes, so `θ` is predicted on its rate alone, the network-holdover class | gives the measured **E(τ)** curve the project is after |
| **shared-term model** | multi-channel estimate with and without the σ_e term | tells whether modelling `e` buys anything over one channel |

With two sites bbgnd **can** smooth, predict and resolve rates. It **cannot** tell which site is wrong, locate a
transmitter, or calibrate `b` without both sites on GNSS. With four to six sites the same code gains averaging (roughly
√N on the per-site terms), outvoting, and relative receiver delays, because `b[s,·]` shares a per-site component across
transmitters.

## 6 · Where it runs and how data gets there

- **On gt**, beside the caster, as `src/bbg/bbgnd_txfilter.py`, with a synthetic two-site selftest of known truth.
- **Offline first:** ~~it reads each host's `/var/lib/bbgld/pn511-obs-v2.csv`, pulled by ssh.~~ **Since 2026-10-06
  (`deploy/2026-10-06f`)** each clock pushes its rows as 1313/OBS to a bbgnd-only `<clock>-OBS` mount
  (exchange design §10). That is retention tier 1, kilobytes per day.
- **Live later:** it would take uploads through the caster, but **only once upload mounts are readable by bbgnd alone**.
  That access control is not built.
- **Site positions** live in an untracked file on gt and are never committed. **Transmitter coordinates** are public
  licence data and may be committed.

## 7 · Data in hand and gaps

- **2026-10-06 01:24–11:31Z:** 147 paired slots on both sites.
- **11:31–12:50Z:** FoB0 has no data while NANO1 was on TimeHat.
- **From 12:50Z:** both sites again, with the epoch gate. The new log carries both epoch fits.

## 8 · Open questions

- Do receiver delays differ by channel within one site? That decides whether `b[s,j]` splits into a per-site and a
  per-channel part. Caleb's TimeHat test bears on it.
- Which reference site? FoB0 has the lab references, so it is the natural choice.
- The pilot carrier, much finer but ambiguous every ~1.9 ns at UHF, slots in later as an arm on the same transmitter
  state. PN511 resolves the coarse cell.
