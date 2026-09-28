# Proposed abstract addition C — the sampling-clock beat (Caleb, 2026-09-28)

**For Bob's editorial decision. Not applied. The review copy in circulation is untouched.**

Draft 4's body is ~680 words against ION's 2,500-word ceiling, so this is a content judgement
rather than a budget one. Plain-text ready: no equations, symbols, images, or non-ASCII.

## Why it belongs

The ION form asks for *results* and *significance*. This is a **previously unreported artefact that
is intrinsic to comb-based SDR calibration rather than to any one receiver** — it follows from the
method's defining feature, that the reference is generated on one clock and digitised on another.
It is predictable in closed form from two numbers calibration already measures, and it has a
mitigation. It also sharpens the paper's honesty: the technique has a floor nobody has named.

⚠ **It is not a defect of the reference.** A beat with the receiver's own sampling clock cannot
exist on the emitted signal. The comb is clean; the artefact is in the measurement. Any wording
must not imply the injected reference is degraded.

Every number below has its home in `docs/measurements/2026-09-28-the-800hz-comb-sideband.md`
(mechanism section), per the claim register gate.

## Option C1 — full (about 190 words)

A second artefact is intrinsic to the method rather than to any particular receiver. The injected
comb is generated on the reference clock but digitised on the receiver's own sampling clock, and the
edge-quantisation structure of the generated comb beats against that sampling clock. The beat appears
as a sideband on every comb line, offset from the line by the receiver's sampling-clock frequency
multiplied by the fractional difference between the two clock rates. For a receiver clock near 28.8
MHz running 0.4 parts per million away from the reference, that places a sideband about 12 Hz from
every line; with the reference clock left uncorrected the offset reaches several hundred hertz. We
measured it at 6 to 10 dB below the comb line, which makes it the largest structure on the line,
about 12 dB stronger than the edge-quantisation sidebands themselves. Because the offset scales with
the receiver's clock frequency, it is predictable from two quantities that calibration already
measures, and it is removed either by trimming the receiver clock or by masking a known offset in
analysis. Disciplining the reference clock more accurately does not remove it, because the beat nulls
where the reference rate matches the receiver, not where it matches GNSS.

## Option C2 — short (about 95 words)

One artefact is intrinsic to the method rather than to any particular receiver. Because the comb is
generated on the reference clock and digitised on the receiver's own sampling clock, the comb's
edge-quantisation structure beats against that sampling clock and appears as a sideband on every comb
line, offset by the receiver's clock frequency times the fractional difference between the two rates.
We measured it 6 to 10 dB below the line, the largest structure present. It is predictable from
quantities calibration already measures and is removed by trimming the receiver clock or masking a
known offset, but not by disciplining the reference more accurately.

## Evidence behind each claim

| claim in the text | source |
|---|---|
| offset = receiver clock frequency times fractional rate difference | measured slope 29.0 Hz per ppm against 28.8 MHz predicting 28.8 |
| "about 12 Hz" for 0.4 ppm | pre-registered two-dongle test: predicted 11.6 Hz, measured 12.96 Hz |
| "several hundred hertz" uncorrected | 793.8 Hz at zero correction, three runs 778 to 794 Hz |
| "6 to 10 dB below the line" | -6.4 dBc (NESDR1) and -10.2 dBc (BBG0) at zero correction |
| "12 dB stronger than the edge sidebands" | -10 dBc against f_m at -22 dBc, same captures |
| "nulls where the reference matches the receiver" | zero at adj 27.2 ppm from two independent slopes, agreeing to 0.10 ppm |
