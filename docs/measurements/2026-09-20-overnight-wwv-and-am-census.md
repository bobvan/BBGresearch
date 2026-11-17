# Overnight 2026-09-19/20: the WWV arm returned nothing, and the AM census measured the comb for the third time

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** This page reports no usable WWV record, so no truth claim rests on it. Any 10 MHz carrier in its captures is unverified as WWV; presumed the laboratory carrier. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Run:** `run-tonight.sh`, 21:12–05:12 CDT. Phase 1 desense (reported separately in
`2026-09-19-desense-7db-verdict.md`), then dongle WWV + X310 AM census concurrently
on one splitter. 150 / 11,273 / 560 records. **Confidence:** measured.

## WWV: 0 of 11,273 records usable

| freq | n | carrier SNR (median) | outcome |
|---|---|---|---|
| 2.496 MHz | 3758 | 12.4 dB | under the 25 dB carrier gate — genuinely not received |
| 4.992 MHz | 3758 | 16.0 dB | under the 25 dB carrier gate — genuinely not received |
| **9.984 MHz** | 3757 | **53.0 dB** | **carrier excellent; killed by the COMB gate** |

10 MHz came in strongly all night. Those blocks died on `MAX_FIT_RESID_HZ = 0.002`.

**The gate is wildly out of calibration for this configuration:**

| run | instrument | block | median fit residual | passed |
|---|---|---|---|---|
| 2026-09-19 | X310, GNSS-disciplined | 1.2 s | **0.00062 Hz** | 1052/2755 = 38% |
| **2026-09-20** | **dongle, free-running** | **0.109 s** | **0.137 Hz** | **0/11273 = 0%** |

**222× worse**, and the single best block of 3,515 was 0.0267 Hz — still 13× outside
the gate. Nothing could have passed. Block length accounts for ~11× of that (0.109 s
against 1.2 s, and 9.2 Hz bins against 0.95 Hz); the rest is the instrument. The
0.002 Hz constant was earned on a GNSS-disciplined X310 at 1.2 s and was applied
unchanged to a free-running dongle at 0.109 s.

The short block is not a free choice: `rtldirect` runs away above 2^19 samples
— cancelling from the libusb callback thread wedges the dongle, so the fix is to cancel
off-thread behind a hard deadline — which caps a 2.4 MS/s capture near 0.218 s. So the
gate must scale, or the configuration must change — raising the cap is not available.

### The worse problem: the gate DISCARDS the measurement

`one()` returns early on a failed gate, so `ppm`, `r_clock`, `err_corrected_ppb` and
`err_uncorrected_ppb` are **never computed**. The failing records carry only
`fit_resid_hz`, `discriminant_db` and `carrier_snr_db`. **The night cannot be
rescued by re-analysis at a looser threshold, because the numbers were never
calculated.** 3,515 blocks of a 53 dB carrier with a healthy 23.6 dB comb
discriminant produced no clock ratio at all.

This contradicts the project's own standing rule that a wrong result is amended, not
deleted. **A gate should record its verdict alongside the measurement, not in place
of it.** Fixing that is worth more than fixing the constant, because it makes every
future mis-set threshold recoverable instead of fatal.

## AM census: mechanically perfect, and almost entirely an artefact

The instrument behaved: **560/560 blocks ok**, comb fit residual median
**0.00023 Hz** (the very gate that killed WWV — the X310 clears it by 9×),
discriminant **33.4 dB**, X310 clock **+0.0069 ± 0.0052 ppm**. 118 channels
searched, 38 with ≥100 clean detections.

**But the measured offset is a pure function of the channel's position in the comb
grid.** `f mod 32000` takes only five values across all 38 channels, and each value
produces one family of offsets regardless of which station it is:

| `f mod comb` (Hz) | offsets reported | sd (Hz) |
|---|---|---|
| 2000 / 30000 | ±345, ±1015, +298, +934 | 45–640 |
| 6000 / 26000 | ±392, ±584 | 38–294 |
| 16000 (grid midpoint) | **±739.9x** | 70–77 |

`±739.97 Hz` appears on **880, 1200, 1360, 1520 and 1680 kHz — identical to 0.01 Hz**,
with identical standard deviations. Five independent transmitters do not share an
offset to that precision. These are the comb, not the stations.

**Only two channels produced credible measurements**, and they are the two whose
carriers are strong enough to dominate their search window:

| kHz | n | median offset | sd | FCC ±20 Hz |
|---|---|---|---|---|
| **720** | 560 | **+1.12 Hz** | **0.02** | yes |
| **890** | 532 | **+0.03 Hz** | **0.04** | yes |

Note 720 kHz sits at `mod = 16000`, the same grid midpoint as the ±739.97 group, and
still reads +1.12 Hz with sd 0.02. Grid position is not what corrupts a channel —
**absence of a real carrier is.** Where a carrier exists the search finds it; where
none exists the search finds the comb, and *which* piece of comb it finds is set by
the grid offset.

### This is the third iteration of the same trap

The census has now measured the comb three times: first all 118 channels were comb
lines; then all survivors were PM sidebands at +4416 Hz; now the survivors are
grid-position artefacts at 345–1016 Hz. `on_comb()` excludes ±150 Hz around lines and
PM sidebands to ±4·f_m — but these artefacts sit **345 to 1016 Hz out**, outside the
exclusion and inside the ±1500 Hz search window.

**The exclusion cannot be widened to 1016 Hz** — that would blank most of a 10 kHz
raster. The recurrence says the design needs a different discriminator, not a wider
mask. The strongest candidate is already visible in this data: **stability across
blocks**. Real carriers gave sd 0.02–0.04 Hz; every artefact gave sd ≥ 38 Hz, a
separation of three orders of magnitude with no overlap. A per-channel stability
requirement would have rejected all 36 artefacts and kept both real carriers,
using only data the run already produces.

## What did work

**The null detector, on its first live night: 11,273 + 560 records, 100% `OK`**, no
`UNKNOWN`, via the non-root log fallback inside the capture process. `adj` held
28.64–28.67 ppm and f_m ≈ 4418 Hz, 35.3 ppm clear of the nearest null, all night. The
comb's phase modulation is therefore **excluded as a cause** of either failure above —
which is exactly the question the detector was built to answer, and it answered it
on the first night it ran.
