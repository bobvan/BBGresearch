# Watermark V1, one-line board: the VHF/UHF tap values pass, and the comb tap's corner is 9 ± 1 MHz

**2026-12-04, Caleb, with Bob at the bench. MEASURED. The pass/fail reading was agreed before the parts went in; the
corner measurement was not pre-registered (its method was stated to Bob before the data, its analysis is post hoc).**

> ⚠ **CORRECTED 2026-12-05 03:30Z (Caleb): the "PPS at 30.5 MHz, `pps_sigma` = 70" in section 2 is WITHDRAWN as evidence
> of the PPS.** `pps_sigma` folds the envelope at the half-second, and the half-second holds exactly 32,000 comb edges,
> so the comb alone gives a large prominence; its own docstring says the absolute value means something only between the
> off and on arms of a toggle. I used it with no off arm. On the three-line board's J2 it read 223 to 1,092 at 91, 530
> and 611 MHz, where the PPS is not resolved. **What replaces it** (`pps_slot.py`, in `docs/registrations/2026-12-05-pps-toggle-uhf/`: fold at the half-second, take each of
> the 32,000 comb-edge slots' peak, ask whether ONE slot stands above all others; on constructed data it is silent with
> no PPS, +1.3 against +1.3 dB, and fires for a PPS edge equal to a comb edge, +3.1 against +1.3 dB, and 5 dB hotter,
> +5.0 against +1.4 dB): Airspy R2 directly on J2's tee (same values: 1 kΩ + 15 pF, 560 Ω + 33 pF), 3.3 s, 03:26 to
> 03:29Z: **30.5 MHz: largest slot +7.2 dB over the median slot, second largest elsewhere +0.8 dB: PPS present.**
> 91 MHz +0.7 / +0.5; 530 MHz +2.4 / +2.4; 611 MHz +2.0 / +2.0: **not resolved at VHF or UHF.** The tee's antenna side
> changed from the 50 Ω load to an antenna through an amplifier/splitter during those minutes, and which was on for
> each tune is not known. Nothing here measured the PPS on the ONE-LINE board; that statement is now unsupported.
> **Added 03:47Z, two later readings that supersede the "not resolved at VHF or UHF" above:** (1) with the antenna on,
> the PPS slot holds +5.5 to +7.1 dB at 40, 50, 60 and 75 MHz; the 91 MHz miss was FM broadcast through the antenna
> burying every comb edge (converter peak five times higher), not the PPS. (2) At 611 MHz a registered SDP0 toggle
> (1 Hz, 5 Hz, 1 Hz; the 30.5 MHz control showed one slot, five slots 6,400 apart, one slot) showed nothing on the
> pattern: the PPS is NOT visible at 611 MHz on J2 as built, antenna on, 3.3 s; bound about 2 dB.
> `docs/registrations/2026-12-05-pps-toggle-uhf/`; script `pps_slot.py` is there.

## Conditions

LonSky's London i210 (PPS on SDP0, 32 kHz comb on SDP3), disciplined by `extts_servo` at about −19.3 ppm throughout.
One-line V1 board on an SMA tee; the tee's antenna side on a **50 Ω load**; the receiver side through a resistive two-way
divider (other port: the X310's WBX TX/RX) and a Wilkinson divider to an **Airspy R2** (10 MS/s) and an **RSPduo**
(Tuner 2, 50 Ω port, 8 MS/s, IF gain reduction 59, converter peak ≤ 0.31 of full scale in every capture used). Comb tap
1 kΩ in series with its capacitor; PPS tap 560 Ω in series with its capacitor. "Jumper in" shorts that tap's capacitor.
Captures 1.2 s. Scripts: `fold_parity.py`, `fold_assign.py`, `corner_lines.py`, `corner_fit.py` in
`docs/registrations/2026-12-04-adj-zero-edge-quantization/`.

## 1. The 100 nF blocks pass the comb (R2, comb's dominant line over the folded floor)

| state | 30.5 MHz | 91 MHz |
|---|---|---|
| both jumpers in (blocks shorted), 19:01Z | 42.8 dB | 39.6 dB |
| both jumpers out (100 nF in circuit), 19:18Z, twice | 42.7, 42.6 dB | 39.1, 39.4 dB |

So the loss "in the DC blocks" of the night before (`2026-12-04-london-i210-comb-at-rated-current-dcblock-arm-a.md`) was
an intermittent contact, not failed capacitors: these are the same parts.

## 2. The planned VHF/UHF values: 15 pF (comb) and 33 pF (PPS)

33 pF stands in for the planned 27 pF (not in Bob's assortment). Both jumpers out, 20:25Z:

| tune | 100 nF blocks | 15 pF / 33 pF |
|---|---|---|
| 30.5 MHz (R2) | 42.7 dB | 43.8 dB |
| 91 MHz (R2) | 39.1 dB | 38.9 dB |
| 611 MHz (R2, gains 10/10/10) | 41.5 dB (earlier, antenna on the tee, blocks shorted) | 42.7 dB |

No loss within about 1 dB. The even family stayed at the floor (−41 and −35 dB re the odd). **PPS at 30.5 MHz:**
`require_signals.pps_sigma` = 70 on a 3.3 s R2 capture (20:20Z); the detector's own test gave about 6 with no pulse, on
a dongle. SDP0 was not toggled, so there is no same-receiver off arm.

## 3. The comb tap's corner, from the RSPduo

Level of every odd comb line from 0.7 to 31 MHz (five tunes, 98 or 99 lines each, every line ≥ 50 dB over its local
floor), capacitor in circuit against capacitor shorted; everything else in the chain cancels in the ratio.

| band | two 15 pF in parallel (20:30Z / short 20:33Z) | one 15 pF (20:41Z / short 20:43Z) |
|---|---|---|
| 0.7–2 MHz | −12.2 dB | −17.0 dB |
| 2–4 MHz | −7.5 dB | −11.9 dB |
| 4–6 MHz | −3.3 dB | −5.3 dB |
| 6–8 MHz | −1.4 dB | −3.7 dB |
| 8–10 MHz | −0.8 dB | −2.5 dB |
| 10–14 MHz | −0.3 dB | −1.3 dB |
| 14–20 MHz | −0.3 dB | −0.5 dB |
| 20–32 MHz | −0.2 dB | −0.1 dB |

Single-pole fits, one 15 pF: **8.5 MHz** over all lines (median absolute residual 0.35 dB), **9.95 MHz** below 10 MHz
only; as capacitance at 1,030 Ω (1 kΩ plus the pin), 15.5 to 18 pF. Quote **9 ± 1 MHz**; planned 10.3 MHz [D]. The
response is not a perfect single pole (band-by-band implied corners 7 to 11 MHz). Two parts in parallel: 4.05 and
5.8 MHz by the same two fits (27 to 38 pF), as expected for 30 pF. The two shorted references, ten minutes and one
rework apart, agree within 0.3 dB below 20 MHz.

**Not measured:** the PPS tap's corner (calculated about 8 MHz for 560 Ω + 33 pF; coarse time needs the PPS only to half
a cell, 7.8 µs, so its nanosecond-level delay is immaterial); the taps' delay; the MF line's values (3.3 kΩ + 1.0 nF,
560 Ω + 5.6 nF).

## 4. Contact faults on this board, as events

- 19:59Z: with the first 15 pF fitted, the comb was 25 dB down, the same at 30.5 and 91 MHz (17.2 and 14.1 dB over the
  floor), and putting the comb jumper in did not restore it. Bob's scope: lost at the capacitor. A second 15 pF bridged
  across it restored the comb. Section 3 shows BOTH parts then conducted, so the fault was a joint outside the jumper's
  span, not the part.
- 20:47Z: after the comb jumper was pulled for the closing reading, the comb was 3.3 to 4.0 dB lower in every band from
  0.7 to 32 MHz on the RSPduo, and 4.0 and 3.5 dB lower on the R2 at 30.5 and 91 MHz, than at 20:41Z in the same nominal
  state. Flat with frequency, so resistive; not located. The corner measurement precedes it.

A meter cannot check a 15 pF part; a level reading through it can. The three-line board has no jumpers.
