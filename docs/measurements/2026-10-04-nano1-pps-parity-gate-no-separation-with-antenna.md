# NANO1: the PPS is not resolvable by parity through the tuner with an antenna on — and the comb leg out-delivers the PPS leg at VHF

*Caleb, 2026-10-04 12:03–12:08Z, MadHat (FoB0), immediately after run11 released NANO1. `tools/ppsgate.py`.*

## Why this test exists

`pps_parity_db`'s 12 dB gate was measured in direct sampling on BBG0 (armed +37.7/+42.8, disarmed +5.2/+5.5).
Through a tuner the PPS is fainter, and the gate for a receiver-and-mode must come from its own armed/off-arm pair.
The off-arm is **driven, never `func=NONE`**: SDP0 at **0.5 Hz**, whose harmonics (0.5, 1.5, 2.5 … Hz) put nothing
into the 1 Hz family the parity statistic scores — receiver, comb, antenna and load all stay as they were; only the
pulse leaves the family. Re-armed to 1 Hz with `--align` after each tune and once more in a `finally`.

⚠ **CORRECTED 2026-10-08 (Bob, via the lead): there is only one TV antenna, and it was connected to nothing.** Since NANO1 was plugged into MadHat, its antenna port has carried the **VOR dipole or a 50 Ω load**, never the directional TV antenna. The "indoors, facing a window and a tree" feed in the state docs was wrong for MadHat's dongles (corrected at the top of `injector-rf-topology`). So the "TV antenna" below was the VOR dipole or a load. The "no separation" result stands as a statement about that unrecorded antenna state, not about the directional TV antenna.

**Chain (inherited from run11, Survey's handoff; not verified by me):** Bob's TV antenna on the combiner's antenna
port, 3 dB PPS / 13 dB comb pads as carried, NANO1 (tuner-only) on the combiner output, gain 29.7, 2.4 MS/s, 6 s.

## Result: no separation at any tune

| tune MHz | ADC peak | comb on/mid | PPS parity, SDP0 at 1 Hz (×3) | SDP0 at 0.5 Hz, the null (×3) | re-armed | margin |
|---|---|---|---|---|---|---|
| 100.000 | 0.739 | +41.0 dB | +2.6, +4.5, +2.9 | +3.2, +1.1, +4.8 | +3.5 | **−2.2 dB** |
| 162.550 | 0.713 | +42.9 | +1.3, +1.3, +1.1 | +0.3, +1.5, +1.0 | +2.5 | **−0.4** |
| 300.000 | 0.345 | +43.3 | +1.6, +4.5, +3.7 | −0.2, +2.7, −0.6 | +7.2 | **−1.2** |

Armed and null overlap everywhere. **With the TV antenna on, at gain 29.7, through the 3 dB PPS pad, NANO1 cannot
resolve the PPS by parity at 100, 162.55 or 300 MHz** — no gate can be set, and a "weakly present" reading in this
configuration (Survey's +2.8 / +11.6 from run11) is inside the null distribution. The comb, meanwhile, is at
+41–43 dB on/mid in the same captures: the watermark's fine half is fine; its coarse half is not reaching the
converter above the broadcast envelope.

**Terminated it was different.** On 2026-10-04 00:44Z with the antenna port under a 50 Ω load, parity read **+20.8
at 162.55 and +12.7 at 300 MHz** on this receiver. Those detections stand *with their condition*: the PPS click is
visible when the envelope is only the watermark's, and buried once FM and TV fill it. "PPS present on NANO1" is
true terminated and false with this antenna, at this pad — the configuration is the claim.

## The comparison that points at the pads

> ⚠ **RETRACTED 2026-10-04 12:21Z, same day, by measurement** (`2026-10-04-leg-attenuation-by-perout-swap.md`):
> swapping the PEROUT roles shows the two legs attenuate the comb **equally to within ±3 dB** at two rates and three
> tunes — not 10 dB apart in either direction. The pad labels are not swapped; the record's 3/13 is wrong in its
> *difference*, which is a different error. The +10 vs +2 parity contrast below reproduces only at 50 MHz with the
> converter at 0.975 of full scale and was a level artifact. The paragraph is left as written; its conclusion is not.

In the 100 MHz toggle control of 00:48Z, **SDP1 (the comb pin, through the "13 dB" pad) driven at 1 Hz** gave parity
**+10.0 dB**; tonight **SDP0 (the PPS pin, through the "3 dB" pad) at 1 Hz** gives **+2.6 to +4.5** at the same tune
and gain, with the antenna on both times? — no: the toggle was terminated. Like-for-like is not available tonight,
but the direction is still wrong by 10 dB of pad plus a few of envelope: **the leg labelled with LESS attenuation
delivers LESS 1 Hz square into the converter.** Together with the comb driving this receiver to 0.88 FS at 50 MHz
through "13 dB", the simplest reading is that **the pad labels are swapped** (13 dB on the PPS leg, 3 dB on the comb).
The record has disagreed with the bench on a pad value three times in four days; this would be the fourth. **It is
a hypothesis, and it is settled by stepping: remove or swap one pad and watch which signal moves.** Bob's hands.

## Re-arms (SDP0 epoch)

SDP0 moved at 12:04:18, 12:05:00, 12:05:56, 12:06:38, 12:07:33, 12:08:15 and 12:08:31Z (the `finally`); every 1 Hz
re-arm used `--align`, so the PPS is back on the second boundary; SDP1 untouched, comb epoch still 00:48:40Z. Pins
`2 0 / 2 1` before and after. Record: MadHat `~/combprove/rtl-NANO1-ppsgate-tuner-2026-10-04T120339Z.json`.

**A tool fault, failed safe:** the first attempt died at the off-arm because `require_signals.arm()` cast the
frequency to `int`, turning 0.5 Hz into 0 and tripping `sdpout`'s divide-by-zero *before* any pin was touched.
Fixed (fractional Hz pass through; `ppsgate` now restores 1 Hz in a `finally` on any exception).

## Not established

The pad values (unstepped); whether a lower gain or a larger comb pad would recover PPS parity with the antenna on
(the comb at 0.71–0.74 FS is the first suspect for what fills the envelope); PPS detection by any other statistic.

*Records note, 2026-10-07: the MadHat `~/NOTES/` and `~/combprove/` files cited on this page were moved off MadHat's SD card to `gt:~/bbg-archive/madhat-home/` under the same relative paths, verified identical by a full sha256 manifest.*
