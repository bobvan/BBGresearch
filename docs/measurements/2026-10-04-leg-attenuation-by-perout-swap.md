# The two watermark legs attenuate EQUALLY (±3 dB): the "13 dB comb / 3 dB PPS" record is wrong in its difference, and the pad-swap hypothesis is retracted

*Caleb, 2026-10-04 12:15–12:21Z, MadHat (FoB0), NANO1. Bob's diagnostic: swap the PEROUT roles rather than touch a
pad. `tools/legswap.py`.*

## Method

Config **A** (normal): SDP1 = comb, SDP0 = 1 Hz. Config **B** (swapped): SDP0 = comb, SDP1 = 1 Hz. Same receiver
(NANO1, tuner, gain 29.7), same tunes (50 / 162.55 / 300 MHz), same capture (2.4 MS/s, 6 s, 2 reps, median), two
comb rates (32 and 16 kHz) so a pad's flatness is tested too. Delivered comb level = absolute on-grid median-fold
power at the driven rate, notched. The difference B − A at a tune is the difference in leg attenuation (pad +
cable + combiner port), independent of the receiver. All arms driven, never `func=NONE`; both pins restored to
the normal roles with `--align` in a `finally`. Chain: Bob's TV antenna on the combiner port (per Survey), pads
*as labelled* 3 dB on the SDP0 leg / 13 dB on the SDP1 leg, unstepped.

## Result

| rate | tune MHz | comb via SDP1 leg ("13 dB") | comb via SDP0 leg ("3 dB") | **B − A** | ADC peak A / B |
|---|---|---|---|---|---|
| 32 kHz | 50.000 | −72.16 dB | −70.45 dB | **+1.71** | 0.873 / 0.975 |
| 32 kHz | 162.550 | −64.14 | −63.39 | **+0.76** | 0.752 / 0.730 |
| 32 kHz | 300.000 | −68.18 | −72.59 | **−4.41** | 0.351 / 0.485 |
| 16 kHz | 50.000 | −74.98 | −77.38 | **−2.40** | 0.870 / 0.955 |
| 16 kHz | 162.550 | −69.39 | −70.33 | **−0.94** | 0.723 / 0.706 |
| 16 kHz | 300.000 | −73.99 | −77.22 | **−3.23** | 0.342 / 0.484 |

**Mean B − A = −1.4 dB, spread ±3 dB, no dependence on rate.** If the labels were right the SDP0 leg would deliver
~+10 dB; if swapped, ~−10. **Neither.** The two legs attenuate the comb equally to within the scatter, with the SDP0
leg perhaps 3–4 dB weaker at 300 MHz (a cable-length or combiner-port difference, if real). So:

- **The pad-swap hypothesis of this morning's PPS page is RETRACTED.** The legs are not 10 dB apart in either
  direction.
- **The record's "3 dB PPS / 13 dB comb" is wrong in its *difference*.** Either both legs carry the same pad, or the
  13 dB sits somewhere common to both (after the combiner, or on the SDP card), or one of the values is not on the
  bench at all. Which, is a question for Bob's eyes, not for another capture.
- **The parity contrast that started this (+10 via SDP1 vs +2 via SDP0 at 1 Hz) reproduces only at 50 MHz, where the
  converter sits at 0.87–0.975 of full scale** (parity +11.0 in config B at 50 MHz; +1.6 / +4.5 at 162.55 / 300). A
  converter at the rail manufactures envelope structure; that was a level artifact, not a pad.

## What this does and does not establish

- **Established:** leg-to-leg attenuation difference ≤ ~3 dB at 50–300 MHz, flat across 16/32 kHz, on this chain
  as wired on 2026-10-04 with the TV antenna on. The watermark's two components reach the receiver at comparable
  level per unit of drive — so the comb being hot at VHF (0.87 FS) is not the PPS leg being padded harder; it is
  the comb's own 1/f envelope at a pad that is the same for both.
- **Not established:** the absolute pad values; which physical pads are in which leg; why the record says 3/13.
- **Epochs:** ten re-arms on MadHat 12:15–12:21Z (both pins); restored SDP1 32 kHz / SDP0 1 Hz, both `--align`;
  pins `2 0 / 2 1`; nothing was live. Record: `~/combprove/rtl-NANO1-legswap-2026-10-04T121521Z.json`.

## Method note

The role swap is the right instrument for this question: it compares the legs with the *same* generator and the
*same* receiver and cancels both, where a pad step compares two states of one leg and needs the pad to be where you
think it is. It cost nothing on the bench and settled in six minutes what a pad-step would have left half-open.
Credit: Bob.

*Records note, 2026-10-07: the MadHat `~/NOTES/` and `~/combprove/` files cited on this page were moved off MadHat's SD card to `gt:~/bbg-archive/madhat-home/` under the same relative paths, verified identical by a full sha256 manifest.*
