# DAB carrier and symbol-clock trueness at FiL0, measured against the comb (2026-12-10)

**Caleb, 2026-12-10. MEASURED** (the per-block values), **DERIVED** (the uncertainty budget).
Asked for by the lead for a slide that puts London DAB beside the survey paper's Figure 5 (Chicago ATSC pilot-carrier
trueness, spread over hundreds of ppb, two GPS-steered stations near zero), on the same scale.

## Result

**Every DAB block heard at FiL0, seven of them, has its OFDM carrier within 2.0 ppb of the comb in every capture, and its symbol
clock within 8.5 ppb in every capture but one.** Over 19 captures the carrier values have a mean of +0.02 ppb and an sd of
0.98 ppb; over 18 captures the clock values have a mean of −0.95 ppb and an sd of 2.7 ppb (11C round 2 excluded, below). Against Figure 5's spread of hundreds of ppb, every London multiplex sits at zero on that scale. That is what
single-frequency networks require: their transmitters are locked to GNSS in both frequency and time.

| block | centre (MHz) | carrier trueness (ppb), rounds 1 / 2 / 3 | mean, sd | symbol-clock trueness (ppb), rounds 1 / 2 / 3 | mean, sd |
|---|---|---|---|---|---|
| 11A | 216.928 | −0.80 / −0.29 / QC fail | −0.55 (n = 2) | −2.41 / −2.83 / QC fail | −2.62 (n = 2) |
| 11B | 218.640 | +1.53 / none / +0.41 | +0.97 (n = 2) | +1.42 / none / +1.47 | +1.45 (n = 2) |
| 11C | 220.352 | −1.48 / +0.30 / +0.54 | −0.21, 1.1 | +3.58 / **−37.0** / −2.29 | see below |
| 11D | 222.064 | −1.52 / +0.54 / −0.60 | −0.53, 1.0 | −0.40 / +1.18 / +0.22 | +0.33, 0.8 |
| 12A | 223.936 | +0.98 / +2.00 / −0.60 | +0.79, 1.3 | −1.74 / +1.59 / −0.76 | −0.30, 1.7 |
| 12B | 225.648 | −1.59 / −0.37 / +0.31 | −0.55, 1.0 | −2.28 / −4.63 / −8.46 | −5.12, 3.1 |
| 12C | 227.360 | +0.66 / +0.33 / +0.06 | +0.35, 0.3 | +0.05 / +0.47 / −1.21 | −0.23, 0.9 |
| 12D | 229.072 | not detected | | | |

Round 1: 00:27:34 to 00:28:44Z (11A re-taken at 00:28:44Z at lower gain). Round 2: 00:47:35 to 00:48:23Z. Round 3:
00:52:32 to 00:53:19Z. All 2026-12-10. Trueness is (transmitter − comb) / nominal: positive means the carrier or clock runs
fast. The ± values the tool prints per capture (0.06 to 0.3 ppb on the carrier, 0.16 to 1.8 ppb on the clock) are fit
statistics only. **Use the round-to-round sd: about 1 ppb on the carrier, and 1 to 3 ppb on the clock.**

**Exceptions, kept rather than dropped:**
- **11C, round 2, clock −37.0 ppb** (fit ±0.64). Rounds 1 and 3 give +3.6 and −2.3. 11C is the weakest block (null −6.9 dB,
  rms 0.056), and its frame-timing residual is 9 to 24 ns, against 2 to 5 ns on the strong blocks. The cause is not found,
  and **the raw was deleted by my round script before I looked (my error; rounds 1 and 3 raw are kept).** 11C's clock is
  not reportable from these data; its carrier is.
- **11A, round 3: refused by the quality gates.** The ladder's order assignment failed, and the line-phase residual was 0.50
  rad against a 0.3 gate. Before the gates existed, the same capture printed carrier −48.9 and clock +148 ppb.
- **11B, round 2: no result.** The tool version then running found too few strong lines for the same-time fit, and the raw
  is gone (as for 11C).
- **12B's clock trends negative over the session** (−2.3, −4.6, −8.5), while its carrier does not. An earlier 2.0 s look at
  23:58:19Z 12-09 gave carrier +3.0 ± 0.5 and clock +10.9 ± 1.6, with a 2.0 s capture's lower weight. A changing channel
  (aircraft reflections) is a candidate; untested.
- **12D: no DAB.** Bound: J2 whip, gain 7.7, 6 s, a null-symbol test reading −0.6 dB against a −3 dB threshold.

**A second London series, earlier method, different comb:** DVB-T at FiL1 (TimeHat's i226 comb, 12-08), symbol clock
against the comb **−2.6 ± 9.7 ppb (ch 23) and −18.6 ± 18.6 ppb (ch 22)**
(`2026-12-08-fil1-dvbt-symbol-timing-and-rate-against-the-comb.md`). Those used full-capture rate estimates, which this page
shows are biased by receiver wander at about the 1 ppb level. That bias is far inside their stated uncertainty.

## Conditions

- **Site and receiver:** LonSky at FiL0, on the roof. Line J2 (the VHF watermark line) to BBG1 (RTL-SDR Blog V3, tuner
  mode). Gain 7.7 dB (11A at 2.7 dB: at 7.7 it clipped, peak 1.000, so it was re-taken). 2.4 MS/s, 6.0 s per capture,
  tuned to each block's assigned centre. Converter peaks 0.22 to 0.80 (rms 0.055 to 0.26).
- **Comb:** LonSky's i210 PHC, 32 kHz PEROUT on SDP3 (pins `SDP0 2 0 · SDP1 1 0 · SDP2 0 0 · SDP3 2 1`, read 01:03:49Z),
  one ESTABLISHED since boot (15:44:38Z 12-09, NEW COMB EPOCH), 0 PCIe link-lost. Disciplined by the bbg-watermark servo
  from the GNSS PPS. Its phase was −22 to +16 ns (6.6 ns rms, 165 samples, 00:26:37 to 00:53:57Z), and its phase change
  per 10 s had an sd of 7.1 ns, i.e. **0.7 ppb**. The applied frequency moved from −22,056 to −21,390 ppb over those 27
  minutes (the rooftop crystal's drift, tracked). The comb was proven present in every analysed capture by its own ladder
  (RULE 1, from the RF).
- **Receiver wander, measured:** BBG1's rate against the DAB clocks moved from +404 to +507 ppb within round 3 (47 s).
  This is why the method differences in time (below).
- **Lock:** rtl-BBG1 held across each round by `dab_cap.py`, which refuses to overlap Survey's runner window
  (minute%10 6:30 to 7:30).

## Method (`tools/dab_trueness.py`)

1. **The comb at VHF is a ladder.** At 225 MHz the 8 ns edge sawtooth puts the comb's power at order μ ≈ β = F × 8 ns = 1.8.
   The strongest lines are the second-order sidebands, offset by 2·f_m; the true harmonics (μ = 0) are about 18 dB down.
   Lines sit at 32 kHz·n + μ·f_m, with n odd for whole μ and n even for half μ (the period-2 edge modulation). Measured on
   12B: f_m = 10,728.0 Hz against 10,727.0 predicted from the servo's adj.
2. **Two traps in picking μ = 0, both met on real data:**
   - a **decoy** 184.6 Hz from the true harmonic, the neighbour's third sideband (3 × 10,728.2 − 32,000);
   - a **relabelling** six orders down (6 × 10,728.2 = 64,000 + 369) that keeps the parity and explains 84 % of the line
     power.

   Line power cannot separate the true labelling from these. The **amplitude pattern** can: order powers are correlated
   with sinc²(±β − μ), which scores 0.999 to 1.000 for the true labelling against 0.01 to 0.03 for the runner-up. One
   ladder fit gives the receiver's scale, its tuning at the block centre, and f_m.
3. **DAB:** narrow lines notched by Hann overlap-add, then band-limited to ±790 kHz (the adjacent blocks sit inside the
   window). The frame grid comes from the null symbol folded over all frames. The **PRS is identical every frame**, so
   PRS(i) × PRS(i−1)* cancels the data and a static channel; it gives the frame-to-frame timing (phase slope across
   carriers) and phase (the common term).
4. **Same-time differencing (the result).** A Hann block one frame long, centred on each PRS, demodulates every strong
   comb line. Each line's phase is referenced to the DAB's phase in that frame, and each frame is fitted across lines as
   phase = A + B·(F − F0) + C·μ. Carrier trueness is the slope of A; clock trueness is the slope of (comb timing − DAB
   timing). The receiver's LO and sample-clock wander is common to both signals in each frame and cancels. C absorbs
   the servo-driven f_m wander. A clock fitted from the dominant order alone (no C) agrees with the full fit within 0.11 ppb
   on every capture of rounds 1 and 3 (round 2 ran before that cross-check existed, on the same method without the two-pass
   ladder and the gates).
5. **Quality gates:** ladder residual ≤ 0.3 Hz; pattern correlation ≥ 0.9; comb-scale uncertainty ≤ 30 ppb; ladder and
   harmonics-alone values at F0 within 1 Hz; line-phase residual ≤ 0.3 rad. A capture that fails any one gives no
   trueness.

## Constructed-data check (`--selftest`, PASS)

- **Constructed signal:** DAB Mode I (identical PRS every frame, π/4-DQPSK) plus the full comb ladder (amplitudes
  |sinc(β − μ)| on odd n, half orders on even n, a weak even family, μ from −3 to 7, so both traps are present).
- **Receiver errors:** scale 80 to 1,200 ppb, tuning −183 to +260 Hz.
- **Wander:** nonlinear LO wander (1.5 Hz peak) and f_m wander (0.6 Hz peak).
- **Channel:** SNR 12 to 20 dB, one case with a 3-path channel.

| case | carrier truth / measured (ppb) | clock truth / measured (ppb) |
|---|---|---|
| locked +37, decoy present, wander | +37.00 / +37.01 ± 0.01 | +60.65 / +60.62 ± 0.54 |
| locked −210, 12 dB, 3-path | −210.00 / −210.00 ± 0.01 | −187.27 / −187.07 ± 0.81 |
| unlocked: carrier 0, clock +500, wander | +0.00 / −0.00 ± 0.01 | +514.03 / +513.51 ± 0.37 |
| comb and noise, no DAB | refused (null −0.1 dB) | |

The clock truth is the value as built: the resampler rounds the length, which moves the built clock from the nominal value.

**Under the constructed wander, the full-capture estimator** (comb lines Hann-weighted, DAB uniform-weighted) **read the
carrier 1.6 ppb wrong in both wander cases.** That is the bias the same-time method removes. Selftest failures found and
fixed before any field use:
- the comb correlating at the guard lag pulled the carrier toward the receiver's own offset (fix: notch first);
- a single-FFT notch's edge residue biased the frame timing by 4.4 ppb (fix: overlap-add).

## Uncertainty budget (DERIVED)

- **Comb against GPS over a 6 s capture: about 0.7 ppb (1σ)**, from the servo's 10 s phase changes, which include the
  TIM-TM2 quantization, so this is an upper value. Common to all blocks in one capture minute. The mean carrier over all
  19 captures is +0.02 ppb, and seven independently operated multiplexes sharing one offset with the comb is implausible.
- **Capture-to-capture repeatability:** carrier sd ~1 ppb, clock sd 1 to 3 ppb; this includes the comb term. Carrier minus
  clock also scatters by ~1 to 4 ppb, which the comb cannot cause (it enters both identically), so part of the scatter is on
  the DAB side, as received.
- **Not tested:** a second receiver, or a second site.

## Data

Raw (int16 I/Q, zstd) for rounds 1 and 3 and the 23:58Z 12-09 look at 12B, every capture's operating point
(`<block>.json`: gain, peak, rms, the servo line) and every result (`<block>.result.json`); round 2 keeps operating points and
results only. **Kept under `/home` (replicated): `~/bbg-archive/calibration-paper-sources/fil0-dab-trueness-20261210/`**, with
`SHA256SUMS` (62 files), because the set backs a slide and London captures cannot be re-taken. A working copy is in
`/exp/caleb/fil0-dab-trueness-20261210/` (bulk, unreplicated). Both were hash-verified against the source before the
RAM-disk copies on LonSky were removed.
