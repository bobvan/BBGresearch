# FM band and 19 kHz pilot survey — the carrier is dead, the pilot is good, and no two stations share a clock

**2026-08-29, MadHat, RTL-SDR.** *Graduated 2026-09-25 from four memory entries
(`fm-band-survey-baseline`, `fm-pilot-phase-result`, `fm-pilot-adev-tdev`,
`multistation-pilot-no-common-reference`) into the committed record, carrying **their figures**
and not only their topics — once an index line goes there is no recall path back to the file.*

## 1 · Band survey — occupancy, and a gain sweep that proves the signals are real

87.9–107.9 MHz on the US 200 kHz raster, short vertical, fixed manual gain **49.6 dB**, **0.000%
ADC clipping**, noise floor **−96.5 dB/Hz**.

| channel | SNR | status |
|---|---|---|
| **90.9** | **32.7 dB** | strong local (5 kW, ~2 miles) — Bob predicted it before the scan |
| **90.1** | 22.5 | real second station |
| 106.7 | 9.2 | real but weak |
| 90.3, 107.5, 89.1, 88.1, 89.9 | 4–6 | marginal, unconfirmed |

**Verified rather than assumed.** A gain sweep at 25.4 / 37.2 / 49.6 dB showed 90.9 and 90.1 both
tracking input gain ~1:1 (+11.8 and +10.9 dB per ~12 dB step) with their *difference* constant at
10.3–11.0 dB across the full 24 dB range. **A third-order intermod product would have risen ~3 dB
per 1 dB and the difference would have collapsed** — so both are genuine, and relative power
measurement is stable across gain, which is the property all later carrier-phase work depends on.

Max gain was the right operating point: SNR still improved with gain (20.7 → 28.6 → 33.0 dB on
90.9) with no clipping — **quantisation-limited, not overload-limited**. Only ~3 solid stations in
a whole FM band is sparse and consistent with the short vertical (an FM quarter-wave is ~82 cm):
**sensitivity was antenna-limited, not receiver-limited.**

**Occupancy, not sensitivity, is the ceiling.** 3–5 usable stations per 1.6 MHz window rather than
the 8 hoped for; strong signals cluster at 89–91 and 99.9–101.1 MHz while 92–98 MHz is uniformly
weak — **transmitter-site geography, not receiver performance**. Threshold for "usable" should be
~6 dB, not 15, because 1 s of pilot integration carries ~54 dB of processing gain.

**Desense answered:** 90.9 does **not** desense the rest of the band. The R820T's tunable
preselector lets windows away from it run 29.7–33.8 dB gain against the 2.7 dB that 90.9 forces —
**~30 dB of recovered headroom**. Only the 90.5 window is compromised; no notch filter needed.

## 2 · ⚠ The FM carrier is not recoverable, and this is physics rather than a bug

Coherent 1 s averaging of the RF carrier gave a line/pedestal of only **3–5 dB**, apparent
"carriers" **4.5 and 13 kHz** off nominal — outside the FCC ±2 kHz limit, so they were **modulation
shoulders, not carriers** — and mean |z| ≈ **0.0005**.

With ±75 kHz deviation on programme audio **β ≈ 5–50**, so **J₀(β) oscillates about zero**, and
**integrating longer makes it worse** because the reference being averaged toward does not exist.
**Do not retry this.** (`carrier_phase.py` is retained only as the record of the negative.)

## 3 · The 19 kHz stereo pilot is an excellent observable

Continuous, unmodulated, constant amplitude, held to **±2 Hz by 47 CFR §73.322**, derived from the
station's own reference. Measured **60–61 dB** above local MPX noise, **0.10° RMS scatter per
station at 1 s**, **0.14° differential** → **~21 ns** of differential delay resolution per second
of integration. Chain: full 1 s FFT → spectral-slice channeliser → FM discriminator →
single-frequency DFT at 19 kHz.

⚠ **Not every FM station carries a pilot.** 100.1 had none (line −0.8 dB, scatter 102°), and in the
90.5 window 89.9 and 90.3 measured 1.2 and −0.1 dB, i.e. none. **Any FM-based timing scheme loses
stations for free.**

## 4 · Stability — ADEV, TDEV, and the correction-latency budget

3000 s continuous pilot phase at 1 Hz, both stations in one capture (so the receiver clock is
common and cancels), folded-T dipole, gain 2.7 dB, **zero dropped samples**.

| τ (s) | ADEV 90.1 | ADEV 90.9 | ADEV differential |
|---|---|---|---|
| 1 | 1.57e−8 | 1.68e−8 | 2.30e−8 |
| 10 | 3.68e−9 | 2.24e−9 | 4.19e−9 |
| 30 | 1.86e−9 | 1.09e−9 | **1.97e−9 (minimum)** |
| 100 | 2.95e−9 | 1.56e−9 | 3.01e−9 |

| τ (s) | TDEV 90.1 | TDEV 90.9 | TDEV differential |
|---|---|---|---|
| 1 | 9.1 ns | 9.7 ns | **13.3 ns** |
| 10 | 14.4 ns | 6.2 ns | 15.1 ns |
| 100 | 156 ns | 85.7 ns | **157 ns** |

**An Allan minimum near τ = 30 s.** Below it the slope is ~τ^−0.72 (between white PM and white FM);
above it ADEV *rises* — the signature of random-walk frequency wander in the transmitters.

**The correction-latency budget for broadcast RTK** is differential TDEV at the correction age:
~13 ns (4 m) at 1 s, ~15 ns (4.5 m) at 10 s, but **157 ns (47 m) at 100 s**. **Corrections must be
fresher than roughly 20 s for metre-class work.**

⚠ **These figures are NOT receiver-limited.** An ATSC pilot logged the same night at 530 MHz gave
TDEV **0.275 ns at τ = 1 s — 33× better**. The FM numbers are limited by measuring a **19 kHz**
pilot, where **1° = 146 ns**. The receiver TCXO is far better than the FM figures imply, and the
right way to cite them is as *the measured stability of uncooperative FM transmitters*.

## 5 · The headline: six Chicago FM transmitters, none sharing a reference

Two windows, every station in one simultaneous capture, so the receiver clock is common and
cancels **exactly** in each pairwise difference.

**90.5 window** — pilot offsets: 90.1 at **−101.43 mHz (−5.339 ppm)**, 90.9 at **−35.00 mHz
(−1.842 ppm)**, **difference +66.43 mHz = +3.497 ppm** (TCXO-free).

> ⚠ *Two source entries disagreed slightly on this one number: `fm-pilot-phase-result` gives
> **3.497 ppm** and `multistation-pilot-no-common-reference` cites it back as **3.491 ppm**. The
> 0.006 ppm gap is immaterial to every conclusion here (the nearest pair is 2.076 ppm apart and the
> spread is 7.006), but it is recorded rather than quietly resolved — picking one silently is how a
> graduation loses the fact that the record was never self-consistent. The 3.497 figure comes from
> the entry that made the measurement; 3.491 appears only in a later citation of it.*

**100.5 window**, gain 29.7 dB, 30 s — pilot quality 99.9 (61.6 dB), 100.3 (47.0), 100.7 (35.6),
101.1 (50.7); **100.1 no pilot**. Per-station rate offsets, each still containing the common
receiver clock error:

| station | ppm | scatter |
|---|---|---|
| 99.9 | +2.377 | 0.29° |
| 100.3 | −0.277 | 0.41° |
| 100.7 | −4.629 | 0.61° |
| 101.1 | −2.553 | 0.24° |

**Every pairwise difference, TCXO-free, in ppm:** 99.9/100.3 −2.655 · 99.9/100.7 −7.006 ·
99.9/101.1 −4.930 · 100.3/100.7 −4.352 · 100.3/101.1 −2.275 · 100.7/101.1 **+2.076**

**No pair is near zero.** The closest two differ by **2.076 ppm**; with the 90.1/90.9 result that is
**six transmitters, none sharing a frequency reference**, total spread **7.006 ppm**.

**Why it matters: 7 ppm accumulates 25 ms per hour.** FM pilots are useless as a *free-running*
time reference — they need continuous calibration against a known standard, at which point the
standard and not the broadcast is providing the time. **Every station is nonetheless far inside the
FCC ±2 Hz (±105 ppm) tolerance: individually compliant and mutually useless for timing, because
the spec was written for stereo decoding and not for time transfer.** That is the concrete measured
argument for why ATSC 3.0 / BPS builds UTC traceability into the waveform.

## Tools and successors

`pilot_phase.py` (N stations, `--ref`, prints a pairwise ppm matrix), `window_survey.py` (picks a
window and its best non-clipping gain), `pilot_log.py` (streaming; keeps up at 1.00× realtime with
2 stations, **not** 4), `adev.py`. Superseded/complemented by the ATSC pilot work and by
[`the carrier viability ledger`](../carrier-viability-ledger.md), which ranks these results by role.
