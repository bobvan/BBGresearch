# Voice-audio common view, step (a): a zero-baseline precision test on NOAA Weather Radio

**Survey, 2026-11-04. Status: PLAN, for review. Its analysis rule is to be written, selftested and frozen before any capture.**

## The idea (Bob, 2026-11-04)

A voice station's modulation is an unambiguous time mark: speech is aperiodic, so its pattern has no ambiguity. We don't need a
pattern that is constant for each station, and shouldn't hunt for one, because the content changes. What we need is that **two
observers see the same modulation**, so its time of arrival can be **correlated across them**. This is common view in the
modulation domain, the idea behind NBS's TV line-10 method (Tolman 1967, in `docs/reference/prior-art-lineage.md`) and the
survey's own PN511 common view.

**Why it matters for the survey: it could fill the missing rung of the ambiguity ladder.** A millisecond-class mark (NTP, WWV)
misses the FM stereo pilot's 26.3 µs half-cell by about 38× (`docs/design/role-signal-matrix.md`). An unambiguous audio arrival
time good to a few µs would bridge that gap.

**Why NBFM before AM.** Above the FM threshold (CNR ≈ 10 dB), demodulated NBFM audio is cleaner than AM audio at the same carrier
level. The airport ATIS carriers measured here sit near 0 dB CNR in a 3 kHz voice band, where AM audio is unusable. NOAA
162.425 MHz reads cleanly at FoB0 on the 1.14 m dipole (the clips of 2026-11-04).

## What step (a) measures, and why it comes first

**The receiver-limited precision of audio arrival-time correlation.** Two receivers listen to the same antenna at the same
instant, so propagation, geometry and the transmitter all cancel. What remains is what the receivers and the demodulation add.

Step (a) needs no second site, no geometry, and no dependence on NewHat's clock state. It uses the same hardware as the v5
two-receiver airband plan, so one setup serves both.

**What it does not measure.** It does not measure absolute arrival time, multipath (which differs between sites), or the
two-site precision. Those belong to step (c).

⚠ **It is optimistic by construction about noise.** Any noise that enters before the split, such as the antenna's external
noise or the band's man-made noise, is common to both receivers and cancels in the correlation. Two sites see independent
noise, so (a) measures the receiver-internal floor only. The two-site precision will be worse wherever the external noise
dominates the receivers' own.

## Configuration

```
1.14 m dipole ─► 2-way splitter, VHF-rated, isolation measured at 162.5 MHz (NanoVNA; ≥ 20 dB wanted)
                  ├─► X310 WBX A RX2 (MadHat): GNSS 10 MHz + PPS; time SET from the PPS (set_time_next_pps, read back)
                  └─► BBG1 (TimeHat): rtl_sdr, 240 kS/s at 162.475 MHz, fixed gain
```

**Why isolation, and why no pads by default (Bob asked, 2026-11-04).**
- Each receiver sends something back out of its own antenna port. That includes the tuner's LO leakage and reflections from an
  input that is not 50 Ω, plus, when it compresses, its own distortion products.
- With poor isolation, those reach the other receiver, which makes the two receivers' errors correlated. A zero-baseline test
  cancels whatever is common, so correlated receiver errors would make (a) read better than the receivers really are. A
  resistive split measured only 5.7 dB at 100 MHz (10-22).
- A pad on each leg buys isolation (it counts twice between receivers), **but it costs signal, and this test is signal-limited.**
  Its precision scales with SNR, and noise added after the split is what matters.
- So: **no pads if the splitter measures ≥ 20 dB at 162.5 MHz.** Pads only as a fallback for a poor splitter, at the smallest
  value that restores the isolation.

- **The X310 leg** is GNSS-timestamped, but only if the script sets the device time from the PPS. A
  `set_clock_source("external")` alone leaves `t0` as device uptime (CLAUDE.md, *use rep['t0_secs'] … as GPS*).
  - It records the seven NOAA channels by mixing each to DC and decimating to 16 kS/s complex in `/dev/shm`: about 0.4 MB/s for
    three channels. Nothing raw goes on MadHat's card.
- **The BBG1 leg** has no timestamps. Its start offset against the X310 is unknown but constant within one continuous capture,
  and its crystal offset (≈ −1 ppm) makes the arrival-time difference drift at about 1 µs/s.
  - Both are removed by fitting a line to the arrival-time differences, so (a) measures **scatter about that line**.
  - The fitted slope can be checked against the two receivers' carrier-frequency ratio from clean blocks, an independent
    estimate of the same clock-rate difference.
- **Fallback if the X310 can't be rewired:** two dongles on the splitter (BBG1 plus BBG3 or NESDR2).
  - Both are untimestamped, so the precision method is the same.
  - All three are R82xx-family tuners, so receiver effects common to the family would cancel and the result would be
    optimistic. The X310 is the better witness.
- **Change notices:** the X310's RX2 currently carries the DB8e, which the lead uses for pilot epochs, so those pause for the run.
  The PPS copy on WBX TX/RX (Caleb's) is untouched.

## Capture

- **Both receivers continuous and simultaneous for ≥ 30 min**, on the same UTC start minute.
- **Operating point recorded on both:** ADC peak, rms, gain read back from the data.
- **Retention:** BBG1's raw stays on TimeHat (~0.9 GB per 30 min). The X310's decimated channels go to `/dev/shm` and are pulled
  to gt afterwards.

## Analysis (to be frozen before the capture)

1. **Per receiver, per channel, matched to the NWR signal:**
   - **The signal:** ±5 kHz deviation, with 6 dB/octave pre-emphasis across an audio band of 100/200 Hz–5 kHz. This is sourced
     from transmitter vendors stating NOAA compliance (CEC, Nautel NG300), not from an NWS directive.
   - **The chain:** channel filter ±7.5 kHz; FM discriminator; **750 µs de-emphasis**; audio band 200 Hz–4 kHz, at 16 kS/s.
   - **Why the de-emphasis matters:** without it, the 2026-11-04 clips had the excess hiss Bob heard.
2. **Windows of 10 s, hop 10 s.** The arrival-time difference Δ_k is the cross-correlation peak of the two receivers'
   instantaneous-frequency waveforms, with parabolic sub-sample interpolation.
   - **Quality gate:** normalised correlation peak ≥ 0.5. Failing windows are counted and dropped.
3. **Fit Δ_k = a + b·t.** Compare b with the clean-block carrier-frequency ratio between receivers, which estimates the same
   clock-rate difference independently.
4. **Precision:** the sd of the residuals, per 10 s window, in ns; and the TDEV of the residual series against τ.
5. **Registered predictions, to be fixed at freeze:**
   - **[D] the bound:** the Cramér–Rao bound for a 3 kHz audio band, 10 s windows and 20 dB audio SNR is tens of ns. That is a
     floor, not a forecast.
   - **Pass:** residual sd ≤ 5 µs on 162.425 MHz, with ≥ 80 % of windows through the gate. That would resolve the FM pilot's
     26.3 µs half-cell with 5× margin.
   - **Stretch:** ≤ 1 µs.
   - Any other channel that passes the gate is reported too.

**By-product:** a 20 s MP3 per channel per receiver at the start, middle and end, for listening (Bob).

## After (a)

- **(b) FoB1's channel quality.** A 5-minute NOAA capture at FoB1 (NewHat's VHF antenna; a bbgld lease, coordinated with the
  lead), with clips. FoB1-site details stay in NOTES.
- **(c) The two-site run.** The X310 at FoB0 against NewHat's watermark-timestamped dongle, once NewHat is LOCKED. Any geometry it
  involves stays in NOTES, never in docs.

## Open, before the freeze

- The splitter's isolation at 162.5 MHz.
- The X310 capture script, including setting time from the PPS, reading it back, and decimating to `/dev/shm`.
- The UTC-minute start handshake between the two hosts.
- The quality-gate value, set from a one-minute rehearsal on recorded data.
