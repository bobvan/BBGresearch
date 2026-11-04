# How often is NOAA's carrier clean, and is it predictable?

**2026-09-12, 12:02–12:17 UTC.** Three continuous 5-minute records, 18000 blocks of 50 ms per
channel, WBX at 18 dB (below the compression knee), comb off, 250 kS/s — the seven NOAA
channels span 150 kHz, so the full rate costs gigabytes and buys nothing.

Narrowband FM keeps a recoverable residual carrier where broadcast FM cannot, because
β ≈ 1–2 holds J0(β) positive against broadcast FM's β ≈ 5–50 where it oscillates through
zero. But NOAA transmits continuous synthesised **voice**, so the carrier is only clean
during pauses. This measures how often, for how long, and whether it can be anticipated.

## Selecting blocks

Each 50 ms block is scored by **coherent fraction** — the share of its energy in the carrier
line. An unmodulated carrier approaches 1; during speech it falls toward J0(β)² ≈ 0.14.

## 162.425 MHz (the strong channel)

| threshold | yield | frequency sd | mean clean run | mean gap | longest run |
|---|---|---|---|---|---|
| 0.20 | 44.7 % | 36.46 Hz | 0.27 s | 0.33 s | 1.65 s |
| 0.40 | 32.7 % | 9.78 Hz | 0.28 s | 0.58 s | 1.50 s |
| 0.60 | 28.3 % | **5.89 Hz** | 0.30 s | 0.76 s | 1.50 s |
| 0.75 | 24.6 % | 4.27 Hz | 0.34 s | 1.04 s | 1.45 s |
| 0.90 | 15.1 % | **2.64 Hz** | 0.28 s | 1.57 s | 1.40 s |

Unselected, the same blocks scatter by ~130 Hz. So selection buys a factor of **22× at 28 %
yield, or 49× at 15 %**, and the 15 minutes of data reproduce the 20-second sample almost
exactly — the duty cycle is a property of the station, not of when we happened to look.

## The useful correction: clean stretches are short

The 20-second sample suggested runs of 1.2–1.45 s. Over 15 minutes that turns out to be the
**tail, not the typical case**:

- **mean clean run ≈ 0.3 s** at every threshold
- **longest in 15 minutes: 1.65 s**
- mean gap grows from 0.33 s to 1.57 s as the threshold tightens

The mean run length is almost independent of threshold while the gaps stretch — consistent
with pauses of a characteristic length set by speech rhythm, which selection finds more or
fewer of but cannot lengthen.

**0.3 s is the integration budget**, not 1.4 s. That matters: coherent integration is capped
near a third of a second, so a measurement needing longer must stitch across gaps and carry
the phase, which is a different and harder problem.

## The pauses are not predictable ⚠ *(within 5-minute records only; see the 2026-11-04 correction below)*

The interesting question was whether pauses track the broadcast loop, since a *scheduled*
quarter of the time is worth far more than a random one. Autocorrelating the clean/dirty
sequence within each unbroken 5-minute record:

| record | strongest repeat | correlation |
|---|---|---|
| 0 | 39.8 s | +0.109 |
| 1 | 9.6 s | +0.120 |
| 2 | 2.4 s | +0.107 |

Three different periods and correlations near 0.11 — **no useful periodicity.** The station's
loop repeats, but the *pauses within the speech* do not land on a fixed cadence.

> ⚠ **CORRECTED 2026-11-04 (Bob): this negative was never bounded, and the mechanism needs restating.**
> - **Mechanism.** The carrier returns in the **pauses of the speech**: between words, between sentences, and between the
>   components of the station's broadcast cycle. It does not return between syllables, because syllables within a word are
>   voiced and continuous. The table above fits that reading.
>   - **Mean clean run 0.27–0.34 s:** the length of pauses between words.
>   - **Longest runs 1.40–1.65 s:** consistent with pauses between sentences or between cycle components.
>   - **The "gap" column is the SPEECH between clean runs.** Its growth with threshold (0.33 → 1.57 s) means only the cleanest
>     pauses qualify as the bar rises.
>   - A pause can't be assigned to word, sentence or segment without the demodulated audio. That is not done here.
> - **Bound on "no useful periodicity".** The autocorrelation looked only within 5-minute records, at lags well under 5 min. A
>   broadcast cycle lasts minutes: KWO39's is station ID, the hourly temperature roundup, an occasional short-term forecast, the
>   metro forecast, open-lakes and nearshore marine forecasts, marine observations and water temperatures (NWS Chicago,
>   weather.gov/lot/KWO39; doclib `NWS-Chicago/KWO39`). These records cannot test cycle-level predictability, so the negative
>   holds only for **within-speech cadence at lags < 5 min**.
> - **The cycle is not periodic in the strict sense.** Its content updates on different schedules through the day and with the
>   weather.
> - A ≥ 60 min continuous record with audio is planned, on 162.425 (KZZ-81, a single transmitter).

**So a receiver must detect opportunistically, not schedule.** That is a real constraint but
not an expensive one: the coherent fraction is computed from the same block being measured,
so acceptance costs nothing extra and needs no prediction.

## 162.550 MHz: the weaker channel needs its own threshold

| threshold | yield | frequency sd | mean clean run | longest |
|---|---|---|---|---|
| 0.20 | 7.2 % | 3.96 Hz | 0.16 s | 0.65 s |
| 0.40 and above | 0 % | — | — | — |

Nothing survives above 0.4 — **not because this station talks more, but because noise caps
how high its coherent fraction can ever reach.** At threshold 0.20 it still delivers 3.96 Hz,
comparable to the strong channel at 0.75.

**A fixed global threshold would discard this station entirely.** The threshold has to be set
per channel relative to its own SNR ceiling. (An earlier version of this classifier divided
by total power including noise and did exactly that — reporting zero clean blocks on five of
seven channels and calling the band unusable.)

## What this means

NOAA is usable, with the constraint stated precisely rather than as a verdict:

- **15–45 % duty**, depending on how much frequency accuracy is wanted
- **~0.3 s of coherent integration at a time**, 1.65 s at best
- **unpredictable**, so detect per block rather than schedule
- **per-channel thresholds**, scaled to each station's SNR ceiling
- and the geometric bonus the FM band lacks: four transmitters, HDOP 1.07

The cost of the availability engineering is one number per block, computed from data already
in hand.
