# Two-site NOAA and ATIS reception, FoB0 × FoB1: no airport voice carrier heard at both sites, and the NOAA test was starved

**MEASURED** 2026-11-12, 00:30–12:30Z, at FoB0 and FoB1. Author: Survey. This is the reception tier only: no timing claim is
made, because neither receiver carries the timing watermark. Registration c46608a2 (2026-11-11T00:11:39Z) and AMENDMENT-1
(both made before any two-site data), AMENDMENT-2 (VOID) and AMENDMENT-3, plus scripts with hashes and result files, are in
`NOTES/cv-noaa-atis-20261111/`.

**Scope (Bob, 2026-11-09):** this result is for the BBG record, not the survey paper. The paper makes no claim about
common-view transfer.

## Why

Common view needs one transmitter received at both sites at the same time. This run tests which NOAA Weather Radio and
airport ATIS carriers meet that condition between FoB0 and FoB1, the step before any timing comparison. The vertical
dipole had just made ATIS visible at FoB0 for the first time ([2026-11-10](2026-11-10-vertical-vhf-dipole-noaa-airband-vor-atsc3.md)).

## Setup

| | FoB0 | FoB1 |
|---|---|---|
| receiver | BBG1 (RTL-SDR Blog V3), TimeHat | NESDR2 (NooElec NESDR SMArt v5), NewHat |
| antenna | vertical 1.14 m dipole | vertical 1.14 m wire dipole of the same build, in an attic |
| network | wired | wired (switched from Wi-Fi 2026-11-11) |
| gain, rate | 29.7 dB; NOAA 240 kS/s at 162.475 MHz; airband: the frozen v5a tunes, 60 s cycle | same |

At both sites, raw IQ went to RAM (`/dev/shm`) to keep within the SD write budget. gt reduced it as it arrived, using the
frozen tools unchanged: `noaapauses.py` (490331ca) for NOAA and `airbandcarriers5.py` (12b7c2cf, v5a) for airband. Each
reduction was checked before registration to be identical to the frozen tool on the 11-11 FoB0 data. One raw capture in 25
(airband) and the first NOAA piece per site are kept as samples.

**Recorded conditions:**
- NOAA ran 00:30–02:00Z: 12 five-minute pieces per site, out of 18 planned. The rule that a piece waits until the previous
  one has been pulled stretched the cadence to about 7.3 min. This is a recorded deviation.
- Airband ran 02:00–12:30Z: 630 cycles per site (FoB0 2520 captures, FoB1 2519).
- FoB1's garage LED lights, which raise the floor there, were off from 22:08Z 11-11, before the run started.
- BBG1 recorded no USB drops overnight.

## Airport voice (ATIS): none received at both sites

The registered criterion was **received at both = the frozen v5a verdict OBSERVED at each site**. The ch22 control was alive
in all 630 cycles at both sites, at a median of 61.7 dB, so both nights are valid.

| ATIS frequency | FoB0 | FoB1 | at both |
|---|---|---|---|
| ARR 125.850 MHz | OBSERVED, 31.3 dB, p 1.8e-5 | not observed | no |
| MDW 132.750 MHz | OBSERVED, 33.5 dB, p 4.0e-10 | not observed, p 0.76 | no |
| DPA 132.075 MHz | not observed, 30.1 dB | OBSERVED, 29.4 dB, p < 1e-300 | no |
| ORD 135.400 MHz | not observed, 22.0 dB | OBSERVED, 34.8 dB, p 2.5e-29 | no |
| LOT, GYY, UGN | not observed | not observed | no |

**None of the seven ATIS targets was received at both sites.** ARR and MDW at FoB0 replicate 11-11. FoB1 received a
different pair, DPA and ORD. Two of FoB1's non-observed targets (GYY and UGN) had
tiny detection p-values but failed v5a's cluster-dominance and member-sd gates. The verdict is v5a's, as registered.

**Reading:** airport voice is low-power and line-of-sight, so which stations a site can receive is a property of the site,
just as television reception was in paper §9.2. That rules out ATIS common view between these two sites. It does not rule it
out between sites inside one airport's coverage.

## NOAA Weather Radio: the registered test could not be satisfied

Clean fractions (50 ms blocks with coherent carrier fraction ≥ 0.60):

| station | FoB0 | FoB1 |
|---|---|---|
| KZZ81 162.425 MHz | 24.5 % | **0.35 %** |
| KWO39 162.550 MHz | 16.7 % | 23.7 % |

### How the scoring rule changed, in order

1. **Original rule (c46608a2):** match blocks by host time to ±50 ms. Pass condition C1: per common station, clean blocks
   co-occur at ≥ 3 × the independence product.
2. **AMENDMENT-2 (registered 2026-11-12T02:11:09Z):** replaced host-time matching with a cross-validated lag. Each piece
   start was read before `rtl_sdr` opened the radio, so it is uncertain by up to a few hundred ms. Under AMENDMENT-2, the
   lag is fitted on one station and C1 tested on the other, in both directions. It was registered after capture but before
   any block array was read.
3. **AMENDMENT-2 is VOID (design error).** Its lag search ran ±2 s around each piece's start, but paired pieces started
   1.6 to 35.4 s apart, so the true alignment always lay outside the search. Its numbers (1.14×, 1.01×) are kept in
   `RESULT-noaa-cv-VOID-design-error.json`.
4. **AMENDMENT-3 (registered 02:11:44Z)** centres the same search on each pair's host-time start difference.

⚠ **AMENDMENT-3 is not a blind registration.** It was written about 22 s after AMENDMENT-2's void numbers had been computed,
so it is a correction made after seeing data. Its verdict below is a NOT CONFIRMED, so the exposure runs against the
hypothesis, not for it. Two time stamps in the NOTES files disagree with the files' own registration and modification times
and are superseded by them: the "~02:30Z" in AMENDMENT-3's header, and the "scored ~02:40Z" in RESULT-noaa-cv.md. Scoring
was 02:11–02:12Z.

### Registered verdict (AMENDMENT-3)

| lag fitted on | C1 tested on | co-occurrence vs independence | +10 s null | C1 |
|---|---|---|---|---|
| KZZ81 | KWO39 | 1.65× | 0.89× | NOT CONFIRMED |
| KWO39 | KZZ81 | 1.69× | 0.64× | NOT CONFIRMED |

**Why it failed:** KZZ81 is almost never clean at FoB1 (0.35 %).
- As the station the lag is fitted on, it cannot align anything. Its fitted lags sit at the ±40-block search edge in 4 of 12
  pairs, and within 5 blocks of it in 2 more.
- As the tested station, it has too few clean blocks at FoB1 to test: f_B = 0.35 %.

Cross-validation needs two stations clean at both sites, and this night had one.

### Descriptive (not a registered verdict)

On KWO39 alone, the original host-time rule gives **3.49× independence** over 9,226 jointly clean blocks, which would pass the
original 3× bar. A single global residual lag of +1 to +3 blocks (50–150 ms) raises this to 3.86–3.99×. The nulls read 0.74×
at +2 s and 0.92× at +10 s. Fitted on KWO39 itself, the per-pair residual lag is +1 to +2 blocks in 11 of 12 pairs.

This is what one transmitter heard at two sites predicts: the speech gaps co-occur at about 4× chance within 50–100 ms of
host-time alignment. It is reported because it bears on the question. It is not a confirmation: it uses one station to both
align and test, which is the circularity AMENDMENT-2 was designed to avoid.

## What this changes

- **ATIS common view between FoB0 and FoB1: not available.** The sites hear disjoint pairs. A future ATIS common-view test
  needs a site pair that shares one airport's coverage.
- **NOAA common view, reception tier:** KWO39 is clean at both sites, and its gaps co-occur well above chance
  (descriptive). KZZ81 is not usable at FoB1 on this antenna.
- **A NOAA two-site design that cannot be starved like this** needs either:
  - a second NOAA station clean at both sites, or
  - an alignment that does not come from the data, such as sample-accurate time from the watermark. That is tier B, which
    needs watermarked receivers at both sites.
- **Design lesson:** a lag search must be centred where the alignment is predicted to be, and its window checked against
  the actual start-time spread before scoring. AMENDMENT-2 assumed starts within ~7 s; they were up to 35 s apart.
