# RF12's ATSC 3.0 L1 signalling does not decode at TimeHat's indoor level: 0 of 20 frames pass L1-Basic CRC

**Survey, 2026-12-18 20:30Z capture, decoded 20:50Z on TimeHat.** Status: **measured**, one capture, one receiver, one site.
The go/no-go for using the ATSC 3.0 emission-time field as the consumer's label (the lead's proposal of 12-18 evening;
`docs/reference/broadcast-time-codes-as-anchors.md`, `2026-12-17-rf12-emission-time-field-lateness-and-a-38ms-grid-step.md`).

## Conditions

| item | value |
|---|---|
| site, host, receiver | FiL-style consumer node at FoB0: **TimeHat**, Airspy Mini (serial 2E9C7DD7), indoor antenna, gnss none |
| capture | bbgld `coldstart` item of 20:30Z, the X-rf12 segment: 207.000 MHz, 6 MS/s (the scheduled Mini rate; the stripped sidecar carried none), gains LNA 14 / mixer 8 / VGA 5, 4.9 s after a 0.5 s settle |
| blind rules | the raw was copied RAM to RAM with every PHC, host and PPS field removed; the decoder read the cs16 range and the segment table only; the time field's VALUE could be read and was placed against nothing; the raw stayed on TimeHat |
| decoder | the 11-11 chain unchanged (`NOTES/atsc3-decode`: bootstrap symbol-0 correlation, resample to 6.144 and 6.912 MS/s, CFO from the guard interval, preamble OFDM, L1-Basic 16K LDPC 3/15 with BCH and CRC-32, then L1-Detail), run by `rf12_l1_yield.py` (NOTES, sha256 ef0f7d98…) |
| control | the same harness on the 11-11 X310 outdoor capture at 12.5 MS/s the same evening: **20 of 20** frames pass both CRCs, the field steps 246,444,444 to 246,444,445 ns between frames |

## Result

| quantity | TimeHat, Mini indoors, 6 MS/s | X310 outdoors, 12.5 MS/s (control) |
|---|---|---|
| bootstraps found in the segment | 20 | 20 |
| bootstrap correlation q, median | **363** | 1,754 |
| CFO | +744 to +749 Hz | −1.0 to +1.5 Hz |
| L1-Basic cell noise variance nv, median | **0.65** | 0.20 |
| L1-Basic CRC-32 pass | **0 of 20** | 20 of 20 |
| L1-Detail CRC-32 pass | not reached | 20 of 20 |
| cost per frame on the host | L1-Basic 0.24 s (Pi 5); resample 5.2 s and bootstrap search 4.2 s for the 4.9 s segment | L1-Basic 0.05 s, L1-Detail 0.03 s (gt) |

The bootstrap is found on every frame, as the arm's marks already showed (TimeHat's a3:rf12 marks run at 3.4 to 3.9 ns sd
every cycle), but the preamble payload does not decode: the demodulated L1-Basic cells carry a noise variance of 0.65
against 0.20 at the X310, about **5 dB** less signal-to-noise, and L1-Basic at rate 3/15 is the most robust thing in the
frame. L1-Detail (rate 6/15 here) is weaker and was never reached. So at this receiver, antenna and level the time field
is **not available** as a label; the bootstrap mark is.

## What this does and does not say

- It is one capture at one gain setting on one indoor antenna. A better antenna or a few dB more signal at TimeHat
  would be expected to cross the threshold (the gap is about 5 dB, the control is the same transmitter); not measured.
- The decoder's robustness is bounded by the control only at the X310's SNR; a decoder failure specific to the +746 Hz
  CFO (3.5 subcarriers at 211 Hz spacing) is not excluded, though the CFO is estimated and removed before the FFT and the
  guard-interval estimate was stable to 2 Hz across the 20 frames.
- One avenue needs no more signal: **soft-combining L1 across the 20 frames of a capture** (+13 dB in principle).
  L1-Basic repeats frame to frame; L1-Detail's only changing bits are the time field, whose increment per frame is known
  exactly (one frame period), so by linearity of the code each frame's LLRs can be aligned to the first frame's codeword
  before summing. Not built; about a day with a selftest, and worth it only if a few dB of antenna is not the cheaper fix.
- The Pi cost is not the obstacle: 0.24 s per L1-Basic attempt, and the arm would decode one or two frames per segment.

## Record

TimeHat: `/dev/shm/keep-rf12-20261218T2030/` (RAM; gone at reboot). Kept: `NOTES/atsc3-decode/timehat-20261218/`
(`yield.jsonl`, `yield.err`, `segments.json`, the harness). No arrival or delay was computed; nothing here locates a site.
