# A 3.7-hour baseline with the procedure corrected: what the floor actually is

**2026-09-14, 03:23–07:05 UTC.** The first long run taken after
[the calibration-shift investigation](2026-09-14-what-moves-the-calibration.md), instrumented
against every failure mode that investigation turned up. Its purpose is not a new technique but
a **floor**: with nothing moving the instrument, how stable is the measurement, and what limits
it?

**Conditions.** USRP X310 + WBX-120, GPSDO-locked, 18 dB, 192.6 MHz, 12.5 MS/s, 120 ms captures,
4 s cadence, VHF dipole. i226 PHC disciplined by `ts2phc`; injected PPS on SDP0 (target-time,
`--align`), comb on SDP1 at 32 kHz (`per_ns` 31250, `1e9 mod per_ns = 0`, ambiguity 15.625 µs).
**3321 measurements in 22 blocks of 10 minutes.** Comb armed **once** at the start and never
re-armed; `set_time_next_pps` **re-latched at every block**; servo health recorded as offset and
frequency *magnitude*. Radio held under `radiolock.py` throughout.

> ## ⚠ MEASURED ON A BENCH THAT IS NO LONGER THE BENCH
>
> Everything here was measured on an **Intel i226** (`igc`). The live measurement chain moved to a
> reworked **Intel I210-T1** (`igb`) on 2026-09-14, on a different host. What carries
> over is not uniform, and one result **inverts**:
>
> | result | transfers? | why |
> |---|---|---|
> | the divisor rule, `1e9 % per_ns == 0` | **yes** | integer-ns PEROUT periods are a PTP-API property |
> | ζ = 0.639, N ≈ 0.9 (no noise averaging) | **yes** — verified | linuxptp 4.2 defaults; the new host sets no PI constants either |
> | the closed-loop standing-bias mechanism | **yes** | general to any servo on a quantized measurement |
> | the stale `set_time_next_pps` latch | **yes** | a property of the capture script, not the NIC |
> | the 8 ns tick | **probably** | i210/i225/i226 share a timing core — but unverified on the i210 |
> | the 2.78 / 3.36 ns floor | **no** | capture-path noise is physical: different silicon, board, routing |
> | −0.085 ns/°C thermal coefficient | **no** | physical |
> | **"`--align` is a no-op"** | **NO — IT INVERTS** | on the i210 an **unaligned PEROUT never starts at all**: 32 kHz unaligned gives nothing, ever |
>
> **The borrowing rule** (PePPAR-Fix, via Survey): **quantization is architectural; path noise is
> physical.** Share a timing core and the tick transfers; capture-path figures do not.
>
> `phcout.py` on the new host has already been reworked — alignment is the default there and an
> unaligned start is refused — so the tool is safe. This banner exists because **the prose was
> not**, and someone reading the `--align` result without the part name could have stripped it.

## Results

| quantity | mean | sd | MAD-sd | peak-to-peak |
|---|---|---|---|---|
| `epoch` (comb − X310 second) | **1844.56 ns** | **2.78 ns** | 2.84 ns | 20.09 ns |
| `pps_gps` (pulse − X310 second) | 1845.88 ns | 4.15 ns | 2.29 ns | 52.97 ns |
| `comb_pps` (comb − pulse) | −1.32 ns | 4.31 ns | 3.29 ns | 52.47 ns |

Pulse σ median **26.4**, minimum 13.1, two of 3321 below 15. Comb coherence median 0.9885.
`ts2phc` at exit: `s2`, offset sd 2.77 ns, |offset| max 7 ns, frequency 11162 ± 6.8 ppb;
PHC − REALTIME −37.00018 s.

## 1. Zero cell slips in 3321 measurements — the pulse-σ mechanism confirmed

| run | pulse σ (median) | slips | rate |
|---|---|---|---|
| 2026-09-13 AtomiChron | 16.8 | 16 of 751 | **2.1%** |
| **this run** | **26.4** | **0 of 3321** | **< 0.03%** |

The existing finding — that cell selection fails when the pulse is weak, at 20.6% in the lowest
pulse-σ decile against 0.3% elsewhere — predicts exactly this. At a median σ of 26.4 the slip
rate falls below what 3321 samples can resolve. Even the 0.3% "otherwise" rate would have given
about ten slips here; zero is fewer, consistent with the whole distribution sitting higher.

**This is the independent confirmation that finding needed**, on a sample four times larger.
*Confidence: measured.*

## 2. The block-to-block term is gone

| | block-mean sd |
|---|---|
| observed, 22 blocks | **0.180 ns** |
| predicted by chance (within-block sd / √151) | 0.227 ns |

**Block means scatter no more than the within-block noise averaging down**, so there is no
block-to-block systematic at all. Spread across all 22 blocks is 0.75 ns.

For contrast, `2026-09-12-overnight-three-way-multifrequency.md` reports **25 ns** of block-mean
scatter on the X310 arm. That run re-armed the comb every block and latched time once.

**Be careful how much this is allowed to prove.** It is a different night, and the 25 ns was
attributed to a mechanism since refuted. What this run establishes is the positive statement —
that with the comb armed once, time re-latched per block, and the divisor assertion holding,
the block-to-block term is consistent with zero — not the counterfactual that any single one of
those three is what fixed it. *Confidence: measured for the claim as stated; the attribution is
not tested here.*

## 3. TDEV is flat at 2.8 ns over more than two decades

| τ (s) | 4.0 | 8.0 | 16 | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|---|---|---|
| **TDEV (ns)** | 2.82 | 2.77 | 2.83 | 2.80 | 2.74 | 2.80 | 2.78 | 2.77 | 2.82 |

Flat TDEV across a factor of 256 in τ is the signature of **flicker phase modulation** — white
PM would fall as τ^−½ and white FM would rise as τ^+½. Named from the TDEV slope rather than
from lag-1 autocorrelation, per the standing rule that has already sent one diagnosis the wrong
way.

**The practical consequence is the important one: averaging does not help.** The 2.8 ns floor
is the same at 4 s and at 17 minutes. Any scheme that hopes to beat it by integrating longer
will not.

Here there is no propagation path at all, because both signals are injected, so this floor is
internal to the instrument.

> ### A flat TDEV is not by itself evidence of a floor — this project has been here before
>
> The 51 ns comb-equalisation "floor" was flat over 15–60 s and was **largely environmental**.
> [An active test](2026-09-09-pickup-vs-oscillator.md) drove the host processor in a five-minute
> square wave and the scatter stepped **2.9× within one sample of the load edge** — far too fast
> to be thermal. With the splitter moved and the processor idle, TDEV **fell 57 → 28.6 ns
> instead of sitting flat.** *A floor that becomes a slope was interference.*
>
> **A stationary interferer produces a flat TDEV.** During this run the host streamed
> continuously at 12.5 MS/s with a constant 4 s analysis cadence — i.e. **load was stationary by
> construction**, which is exactly the condition under which pickup masquerades as a floor.
> **The active test has not been run on this 2.8 ns figure.** Until it has, "internal to the
> instrument" means *not propagation*; it does not yet mean *fundamental*.
>
> This also offers a tidier explanation of the `ts2phc` coincidence than either causal story:
> the servo's offset sd is **2.77 ns** against an epoch sd of **2.78 ns**, and the i226's PHC
> sits on the host's own NIC. If host switching noise limits both the EXTTS timestamping and our
> epoch, the two numbers would be equal **without either driving the other** — which is what a
> shared cause looks like.
>
> **The experiment is cheap and needs no new hardware:** repeat this baseline with a deliberate
> load square wave on the host, per the 2026-09-09 method. If the 2.8 ns moves with load it is
> pickup; if it does not, the servo becomes the leading suspect and priority 7 is the way in.
> Interleave the load phases rather than sweeping them.
>
> **RUN 2026-09-14, and the floor survived it** — load raised CPU temperature 9.9 °C and the
> scatter by +0.152 ± 0.201 ns (0.76 σ), against the 2.9× that pickup would give, with no step
> at the edges. Not host switching noise. See
> [the load test](2026-09-14-load-test-the-floor-survives.md).

The figure also **reproduces**: the AtomiChron run gave epoch sd 2.74 ns over 225 minutes,
against 2.78 ns here over 221. Two runs, different days, same floor.

## 4. Pulse-location noise is common-mode and cancels in `epoch`

The most useful structural finding, and it was invisible while only `epoch` was logged.

```
sd pps_gps   4.15 ns
sd comb_pps  4.31 ns
sd epoch     2.78 ns          ...even though epoch = pps_gps + comb_pps
corr(pps_gps, comb_pps) = −0.784
```

A sum is tighter than either term because the two are strongly anticorrelated. The reason is
structural: both are measured *against the pulse's located position*, so an error in locating
the pulse pushes `pps_gps` up and `comb_pps` down by the same amount. `epoch` is comb against
the GPS second and does not contain the pulse position at all, so that error cancels exactly.

Two consequences:

- **`epoch` is the better observable** and its 2.78 ns is not limited by pulse location. The
  ~4 ns in the other two is mostly pulse-location noise, not clock or comb noise.
- **`comb_pps` as a monitor is less sensitive than its raw scatter suggests** — its 4.31 ns is
  dominated by pulse location rather than by anything moving the comb grid. It still resolves a
  grid movement at the few-nanosecond level, which is far below the failures it exists to catch
  (a cell slip is 15625 ns), but it should not be quoted as a 4 ns measurement of grid stability.

## What this does not establish

- **No external standard.** Everything here is our own injector measured against our own
  reference. The absolute delay is untouched and still needs the TICC differential-cable test.
- **One receiver, one site, one night**, on the wrong antenna for the UHF work — though nothing
  here depends on the antenna, since both signals are injected.
- **The 2.8 ns floor is not attributed, and is not yet shown to be a floor at all.** See the
  box above: a stationary interferer produces a flat TDEV, host load was stationary throughout,
  and the active test that settled this once already has not been run here. Two candidate
  causes remain open — host pickup and the servo — and they are separable by one cheap
  experiment each.
