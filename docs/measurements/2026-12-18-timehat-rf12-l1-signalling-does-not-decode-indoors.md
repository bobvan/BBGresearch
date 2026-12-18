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

## Addendum, 2026-12-18 20:55Z capture: after Bob moved the antenna, still 0 of 20, and about 1 dB worse at 207 MHz

Bob moved TimeHat's whip to a window ledge, still indoors, a bit over 2 m from the host and the bench items (about 3 m
before), between the 20:40Z and 20:45Z captures. The 20:55Z capture, the second after the move, was copied RAM to RAM
and run through the same harness under the same blind rules (the segment table is bbgld's fixed schedule; the raw's
byte count matched the 20:30Z capture's exactly, and 20 bootstraps at 207 MHz confirmed the segment).

| quantity | 20:30Z, before the move | 20:55Z, after |
|---|---|---|
| bootstraps found | 20 | 20 |
| bootstrap q, median | 363 | **190** |
| CFO | +744 to +749 Hz | +727 to +737 Hz |
| L1-Basic nv, median | 0.65 | **0.83** |
| L1-Basic CRC pass | 0 of 20 | **0 of 20** |
| arm's a3:rf12 mark sd (four captures around each) | 3.4 to 3.9 ns, q 356 to 557 | 4.4 to 5.4 ns, q 188 to 251 |

So the move cost about 1 dB at 207 MHz, and the gap to a decode is now about 6 dB. The same move helped FM: TimeHat's
HD station at 106.7 MHz read +7.5 and +8.8 dB on the two post-move captures against +3.2 to +4.0 dB before, with 7 frames
and a label on both (frame scatter 125 to 136 ns against 280 to 560 ns before). One room spot, two bands, opposite signs,
which is what an indoor placement does: the station levels moved, as Hardy predicted when the move was announced. The
conclusion stands: at this receiver indoors the ATSC 3.0 time field needs either an antenna with gain toward the
transmitter or the soft-combining decoder; the whip's room position is not the lever. Outputs:
`NOTES/atsc3-decode/timehat-20261218/post-move-2055/`.

## Addendum, 21:15Z: MadHat's outdoor feed decodes RF12's L1 on every frame, about 4 dB above the threshold

Bob asked whether TimeHat's Mini on an outdoor feed would get the time field. The nearest measurement without moving a
cable: MadHat's Airspy R2 (10 MS/s) on the watermarked outdoor Wilkinson feed at FoB0, whose 21:15Z coldstart capture
carries the same RF12 segment (207 MHz, 4.6 s after a 0.3 s settle). The segment was sliced from the raw by byte offset
on MadHat and decoded on gt with the same harness.

| quantity | MadHat R2, outdoor feed, 10 MS/s | TimeHat Mini, indoor whip, 6 MS/s (20:55Z) |
|---|---|---|
| bootstraps found | 19 | 20 |
| bootstrap q, median | 1,263 | 190 |
| L1-Basic nv, median | **0.32** | 0.83 |
| L1-Basic CRC | **19 of 19** | 0 of 20 |
| L1-Detail CRC | **19 of 19** | not reached |
| time-field step between frames | 246,444,444 to 246,444,445 ns | not available |

So at FoB0 an outdoor feed decodes the field on every frame, with the L1-Basic cells about 4 dB cleaner than they need
to be (the X310 outdoors read 0.20; the threshold sits between TimeHat's 0.65 and MadHat's 0.32). Which antenna feeds that
Wilkinson is Bob's to state; the DB8e is a UHF design and its 207 MHz response is unspecified, so if TimeHat's feed is
to be the DB8e through the CM-3424 distribution amplifier, this row transfers only if that is the same antenna. The field
values themselves stay in NOTES (an ATSC 3.0 arrival against the field is locating below a millisecond).
