# Two-site field sync on host-time epochs: the integer chains, the fine term is floored at ~0.2–0.6 ms by the host clock and USB start, and the station symbol clocks are measured from two sites

**2026-10-04, run11 data** (`2026-10-04-run11-two-site-overnight-tv-antenna-at-fob0.md`). Survey. Confidence **measured** unless
marked. Tools: `tools/pn511_arrivals.py` (per-field PN511 arrival index and σ per capture, the walk from `pn511_core.score`
with the positions kept and a 3-point parabolic refinement) and `tools/pn511_chain_fit.py` (chains captures into one absolute
field count and fits a night-long line per station per dongle). 577 captures: every ch22 capture of the night on all three
dongles (155/155/152 usable) plus the seven both-sites channels at the coincident cycles 0/40/80/120 (NANO1 also at every
20th cycle).

## What an epoch is here

Each capture's only time reference is `t_host = time.time()` taken *before* the capture starts (`nightscan.py:304`), so an
arrival is `t_host + idx/rate` and carries (a) the host's `CLOCK_REALTIME` error and (b) the USB stream-start latency of that
capture. **NewHat's wall clock is disciplined by `systemd-timesyncd` (SNTP)** — read 2026-10-04 12:46Z: no chrony, no
`phc2sys`, `NTPSynchronized=yes`. **MadHat's wall-clock discipline was not read** (Caleb's host since 12:09Z). Neither host's
PHC enters any arrival here. So this page measures what *host time* can do for a two-site field-sync differential — the
question the run11 data can answer — and not what the watermark can do.

## 1. The field integer chains across captures on host time — with a stated failure rate

For each (dongle, channel) the captures 240 s apart were chained into one absolute field count by predicting the next
capture's phase from the running fit (a 2 s capture pins the field rate to ~1e-7, so the 240 s extrapolation error is ~24 µs
against a 12.1 ms half-cell). Per-capture residual against the night-long line, ch22 (WLS), 136 cycles where all three
dongles are within 3 ms:

| dongle (site, host) | residual MAD | 5th–95th percentile | captures with abs(res) > 3 ms |
|---|---|---|---|
| NANO1 (FoB0, MadHat) | **0.236 ms** | −0.40 … +0.40 ms | **0 of 152** |
| BBG0 (FoB1, NewHat) | 0.644 ms | −1.55 … +0.82 ms | 2 of 155 (+11.4, −13.1) |
| NESDR1 (FoB1, NewHat) | 0.508 ms | −3.40 … +0.93 ms | **15 of 155** (3.1–11.4 ms) |

All 17 outlier captures are `clean=true`, `short_buffers=0`, `forced_deadline=false` — they are **epoch events, not corrupt
captures**: the fields inside each are self-consistent (100 % over 8σ, 353 ns scatter) and the whole capture is displaced.
Cycle 0 is an outlier on both NewHat dongles (+11.4 / +5.3 ms: first capture after the open). Origin of the rest not isolated.

**Decomposition** (same 136 cycles): BBG0 − NESDR1, same host 3 s apart, MAD **0.233 ms** → per-dongle USB-start jitter
≈ **0.16 ms**; their mean, the NewHat host-common part, MAD **0.602 ms**, correlation 0.48, wandering −0.34 → +0.63 → +0.66
→ −0.28 → −0.71 ms across the night's 2 h bins — the SNTP discipline. NANO1 against that mean (cross-site): MAD 0.486 ms.

**So:** on host time the PN511 field integer (half-cell 12.1 ms) resolves on every capture on MadHat and on ~90 % of NESDR1
captures on NewHat, where the 3–11 ms outliers sit within 1 ms of the cell edge. **Host time is adequate for the field
integer on a quiet host and marginal on a timesyncd host carrying two dongles** — and that is the whole of what it buys.

## 2. The fine term is floored at the host clock, 10⁵ above the geometry

A cross-channel double difference needs each site's epoch to cancel between two captures taken ~60 s apart on different
tunes. With per-capture residuals of 0.24–0.64 ms MAD, the same-mast pair ch24/ch25 (WFLD and WTTW, both Willis mast B, geometric double
difference identically 0) and the mast-A/mast-B pairs (~0.17 µs) are both **unresolved at a bound of ~0.5 ms** — the
inter-site capture offsets of 59–120 s and the station clocks' ~1e-7 single-capture rate uncertainty contribute ≤ 12 µs,
so the floor is the host epoch, not the stations. **Nothing geometric is testable from run11 on host time.** The prerequisite
is bbgld's continuous-stream epoch (R1 accepted 2026-10-03: ~1.6 µs over 105 s warm), which replaces `time.time()` with a
sample index on one open stream; after that the comb cell (15.6 µs half-cell) and the PPS take over. The 10⁵ gap between
this floor and the 1.9 ns UHF carrier cell is the quantitative statement of why that stream exists.

## 3. Station symbol clocks from two sites — a survey observable that host time does not spoil

The fitted field period in host time, as ppm from the nominal 24.1972 ms (ATSC symbol rate 4.5 MHz·684/286):

| RF | station / mast | FoB0 NANO1 (8 caps) | FoB1 BBG0 (4 caps) | FoB1 NESDR1 (4 caps) |
|---|---|---|---|---|
| 19 | WGN-TV, Willis | +0.130 | +0.124 | (+1.43, 3 ms outliers) |
| **22** | **WLS, Willis A** | **+1.159** (152) | **+1.168** (155) | **+1.179** (155) |
| 23 | WCIU-TV, Willis B | +0.006 | −0.024 | (+1.11) |
| 24 | WFLD (+WPWR), Willis B | +0.036 | +0.111 | +0.040 |
| 25 | WTTW, Willis B | +0.445 | +0.473 | (+2.77, 1.4 µs scatter) |
| 33 | WMAQ-TV (+WSNS), Willis B (licensed main) | +0.032 | +0.050 | (+2.64) |
| 34 | WCPX-TV, Willis A | +0.007 | +0.037 | +0.033 |
| 35 | WGBO-DT, Hancock west | +0.108 | +0.136 | +0.099 |

**ch22's field PERIOD is +1.16–1.18 ppm long on all three dongles at both sites — its symbol clock runs ~1.17 ppm SLOW; ch25 ~0.45 ppm slow; the rest within 0.14 ppm** (⚠ *sign corrected 2026-10-06:* this sentence first said "+1.16–1.18 ppm **fast**". The table's numbers are period offsets, `(T/T_nominal − 1)`, so positive means a LONGER period and a SLOWER clock. Caught when the lead's GPS-referenced rates from warm bbgld sessions (`2026-10-06-fob0-fob1-pn511-common-view-overnight.md`, addendum 98f0c29) came out ch19 −95.1 ± 4.1, ch24 −78.8 ± 4.1, ch33 −22.4 ± 5.0 ppb, i.e. slow. They agree with this table's host-time values in sign and to within the host-time fits' 20–70 ppb: ch19 −124/−130 here, ch24 −36…−111, ch33 −32/−50 ppb.)
— per-station offsets that agree site-to-site to the level the 4–8-point fits allow (ms jitter over 8 h ≈ 20–70 ppb), and
**no two stations share one value: the common-reference finding of the pilot survey holds for the symbol clocks too.**
NESDR1's four-capture fits with an outlier in them are bracketed, not results. Station/mast column from
`docs/reference/chicago-transmitter-sites.md` (checked 2026-10-04; an earlier draft of this table had 23/25 and 33/34 mis-assigned).

**Host clock rates agree to 9 ppb.** On ch22 the station is common, so FoB0-period / FoB1-period − 1 = **−9.0 ppb over 152
common captures and 10 h** is the rate difference of the two hosts' `CLOCK_REALTIME`s — a free cross-site clock check.

## Carried in / not done

- MadHat's wall-clock discipline unread; its 0.24 ms is "MadHat as configured on 2026-10-04", not a Pi-class figure.
- Outlier origin on NewHat not isolated (USB topology, two dongles on one controller, timesyncd steps — untested).
- No geometric prediction compared: none is resolvable at this floor, and site positions do not enter the repo.
- Same analysis on bbgld-stream data is the next step, not a re-run of this one.

## Addendum 2026-10-06 — absolute station rates are NOT recoverable to < 65 ppb from archived nightscan data

The lead's two-site pairing (`2026-10-06-fob0-fob1-pn511-common-view-overnight.md`) found each station advancing a constant amount per 240 s slot, folded into the 15.625 µs cell (ch19 6565.5, ch24 3318.5, ch33 ~5483 ns/slot), so the true rate is ambiguous by k × 65.1 ppb. Asked for per-station absolute rates to pick k, I tried (`tools/station_rate.py`): within-capture PN511 field period in dongle samples, converted to true seconds by the dongle scale from the same cycle's HF 5/10 MHz comb (direct=2, PHC-referenced), on FoB1's BBG0 and NESDR1 in run11, run12 and run12b (12 captures per channel, NewHat PHC valid). **Result: station rates −35 to −586 ppb, sd 160–185 ppb per channel — unusable.** Cause: `nightscan` reopens the dongle every cycle, so every capture is a few seconds to minutes after an open, where the R1 page measured the crystal moving 40–100 ppb/min; the HF comb and the ATSC tunes are 16–100 s apart, so the transferred scale is wrong by tens to hundreds of ppb. Within one cycle the dongle scale cancels between channels: **ch19 − ch24 = −4.2 ± 3.8 ppb** (12 cycles), but that still carries an unmodelled drift over the 16 s between the two tunes (10–25 ppb at the measured cold rates), so it does not decide k either. The scan.jsonl pilot fields are 1 kHz-bin peaks (2 ppm at UHF), and a tuner-mode pilot frequency carries the R820T PLL's deterministic, unmodelled LO quantization (tens of Hz, i.e. tens of ppb at UHF). **The right data is a warm continuous session** (bbgld's R1 sessions): field period within each PN511 segment (~25 ppb per 2 s capture, measured here as the cross-channel scatter) scaled by the session's own epoch-fit scale, averaged over many slots, gives a few ppb — well inside the 32.5 ppb half-spacing. *Confidence: measured (the failure and its size); the remedy is derived.*

## Addendum 2026-10-07 — folded delay profiles: no near echo, a fixed sidelobe structure, and a precursor

Asked by the lead whether a ±10–12-sample "echo" makes PN511's strongest peak flip modes (`tools/pn511_echo_profile.py`: |correlation| averaged over every field of a 2 s capture, step searched ±4 ppm, ±80 samples). **27 captures, 10-06 12:03–17:22Z**: FoB0 NANO1 (18, the lead's spool copy; ⚠ *corrected 2026-10-08:* first written "on the indoor feed" — Bob says NANO1 on MadHat was on the **VOR dipole or a 50 Ω load**, feed otherwise unrecorded) and FoB1 BBG0 (9, run13). **No secondary within 18 dB of the main peak anywhere, and nothing at ±10–12 samples** except two −22 dB single occurrences at FoB1. **A fixed structure at +34 and +70 samples (−18 to −22 dB)** appears on ch19, ch24 and ch33 at both sites — stations on three different structures — so it is the correlator's own sidelobe pattern (the field-sync segment beyond PN511, *assumed*), not propagation. **A precursor at −53 samples, −22 to −25 dB, on ch33 at FoB1**: an "earliest significant peak" rule with a low threshold would lock onto it. Consequence for the fold: gate any earliest-peak rule relative to the strongest (within 6–10 dB and ≥ 10σ) and exclude the known sidelobe offsets. *Confidence: measured on 10-06 afternoon data; the lead's mode flip was seen in other windows (10-06 06:00–11:28Z, 10-07 03:30–09:00Z) that this does not sample.*
