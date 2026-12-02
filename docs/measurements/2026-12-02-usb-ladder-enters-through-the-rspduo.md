# The 8 kHz USB ladder at LF enters through the RSPduo, not the rod; no cable removes it

**2026-12-02 00:35–04:04Z · Hardy (captures and analysis), Bob (every hardware change) · MEASURED on MadHat.**
A pre-London check of the RSPduo as an LF receiver. The companion page is
[2026-12-02-pps-into-a-rod-by-two-turns.md](2026-12-02-pps-into-a-rod-by-two-turns.md).

## Conditions

| | |
|---|---|
| receiver | SDRplay RSPduo on MadHat (Pi 5), single-tuner mode, **"Tuner 1 Hi-Z"** (read back each open), center 75.000 kHz (one capture at 100 kHz), 250 kS/s, bandwidth 200 kHz, IFGR 40, RFGR 0, AGC off |
| captures | 8.0 s each, all reported clean (0 overflows, 0 timeouts); device opened and closed per capture under the `rspduo` lock; antenna restored to "Tuner 1 50 ohm" after each set |
| what was on P and N | varied, stated per row: rod A (the ES100 kit rod, tuned near 60 kHz, ~2 m twisted pair, GND empty); open terminals; 1 kΩ across them |
| "Tuner 1 50 ohm" SMA | carried MadHat's watermark feed (comb + PPS, the test leg's two-way) until Bob unplugged it before 01:26:57Z; on a 50 Ω load from about 01:34Z |
| host state | bbgld running with its two dongle workers; **contobs on rtl-BBG2 not running all session** (stopped 14:25Z 12-01 by its disk guard), so BBG2 was not streaming continuously |
| tool | `tools/lfrod.py`; raw and the analysis scripts kept by the author |

**The statistic, and what it reads on nothing.** A "line" below is the **largest single bin within ±1 Hz of k × 8,000 Hz
× (1 − 47 ppm)**, the ladder's position as this receiver reads it, over the **median of ±150 Hz** excluding ±12 Hz, in
0.125 Hz bins. A maximum over 17 noise bins is itself **about 5 to 11 dB** over the median (see the 104 kHz column and the
nulls), so **nothing under ~12 dB is a detection**, and these are not powers. ⚠ I mis-used this kind of statistic once
in this session; see *Retracted*.

## 1. The ladder does not need the rod

| on P and N | Tuner 1 SMA | USB cable | 32 k | 80 k | 88 k | 96 k | 104 k | floor 90–100 k |
|---|---|---|---|---|---|---|---|---|
| rod A (00:36Z, center 100 kHz) | feed on | 1 | 31.4 | 22.2 | 23.2 | 20.0 | 8.6 | −24.6 |
| open (01:16Z, two captures) | feed on | 1 | 33.1 / 30.2 | 21.8 / 20.7 | 25.8 / 25.6 | 23.3 / 22.9 | 17.4 / 15.8 | −31.9 / −32.2 |
| 1 kΩ (01:21Z, two) | feed on | 1 | 38.6 / 37.0 | 24.1 / 24.3 | 25.0 / 24.6 | 18.8 / 18.1 | 6.9 / 11.2 | −28.6 / −28.9 |
| 1 kΩ (01:26:57Z, one) | **unplugged** | 1 | 34.8 | 26.3 | 27.9 | 23.3 | 7.0 | −29.0 |

dB as defined above; the floor is the median of 30 Hz Welch cells in dB on the capture's own scale.

- **With the rod removed, WWVB and the rod's tuning hump vanish** (60 kHz band power over three controls: +16.8 dB with
  the rod, +0.4 to +0.8 dB open; the 58–62 kHz floor falls 20 dB), which shows the rod really was the antenna.
- **The ladder stays**, with open terminals, with 1 kΩ across them, and with the only other RF cable unplugged. What
  remains connected is the USB cable. **So it enters through the RSPduo's USB side or inside the unit.** Its absolute
  level at 88 kHz is about 6 dB lower without the rod than with it (line plus floor), so the rod adds a part; most of
  it does not come through the rod.
- This agrees with the earlier result that a neighboring dongle's continuous stream is not the source (I-LF-11).

## 2. Eight USB cables: a negative for the purpose

1 kΩ across P and N unless marked; feed unplugged; three captures each unless noted (range given).

| cable (Bob's description) | 48 k | 80 k | 88 k | 96 k | floor 90–100 k |
|---|---|---|---|---|---|
| 1, the original (one capture, 01:26:57Z) | 27.2 | 26.3 | 27.9 | 23.3 | −29.0 |
| 2, a ferrite at each end (two, 01:40Z) | 16.7–20.0 | 16.7–18.7 | 17.3–21.1 | 14.6–16.7 | −28.5 / −27.3 |
| 3, 1 m, no ferrite (01:50Z) | 21.2–22.9 | 15.6–17.0 | 5.3–10.1 | 16.8–17.8 | −25.8 to −26.2 |
| 4, 1.5 m, no ferrite (01:54Z) | 23.7–24.2 | 16.4–18.8 | 8.3–11.4 | 15.7–19.5 | −26.7 |
| **1 again** (01:56Z) | 25.7–27.2 | 22.6–23.5 | 12.2–17.1 | 20.4–20.7 | −27.0 |
| 5, 2 m, one ferrite (first two of three, 01:59Z) | 24.2–25.5 | 16.8–18.9 | 11.4–12.2 | 20.0–21.0 | −27.3 |
| 6, 20 cm, right-angle (four, 02:13Z) | 24.1–25.5 | 20.9–22.2 | 24.9–25.6 | 17.4–19.0 | −28.4 to −28.6 |
| *terminals open:* 1 (01:16Z, two) | 22.6–23.5 | 20.7–21.8 | 25.6–25.8 | 22.9–23.3 | −32 |
| *terminals open:* 7, short, shielded (03:57Z) | 22.8–23.2 | 22.0–22.4 | 26.4–27.1 | 23.8–24.7 | −31.8 |
| *terminals open:* 8 (not described) (03:59Z) | 20.5–22.2 | 19.2–20.1 | 19.7–21.0 | 19.5–20.2 | −32.0 |

- **For the purpose, this is a negative: on no cable did the lines at 80 and 96 kHz fall below about 15 dB over the
  floor**, and those are inside the eLoran band.
- **The cable does matter a little.** Cable 1 put back reads 4 to 6 dB above cables 2 to 5 at 80 kHz and 3 to 4 dB at
  96 kHz; the first reading of "7 to 10 dB" rested on one baseline capture and was too large.
- **Ferrites, shielding and shortness did not predict the result.** Clip-on ferrites are not expected to act at 8 to
  100 kHz [A].
- **The 88 kHz line swings between noise and 27 dB and does not follow one variable.** It was strong on cable 1 early,
  on both short cables (6 and 7), weak on the 1 to 2 m cables and in between on cable 1 put back. Length and the state
  of each re-enumeration are both candidates; this session cannot separate them.
- The third capture on cable 5 (02:00:00Z) is excluded: its floor rose 8 dB and its line pattern changed. I guessed
  bbgld's capture on rtl-NANO1; a capture at 04:00:00Z showed no such rise, so **the cause is unknown**.

## 3. Two USB isolators: no result on isolation

Both isolators Bob had (unmarked for speed) passed **full-speed USB only**: the kernel logged "new full-speed USB
device … not running at top speed" and `lsusb -t` showed the RSPduo at 12M. Through the first, the SDRplay API refused
to stream (`Init() failed: sdrplay_api_Fail`), with no samples; the second, a hub-type unit, also re-enumerated the
device about fifty times in three minutes, and no capture was attempted. **Whether galvanic isolation removes the
ladder is untested.** It needs a high-speed (480 Mb/s) isolator.

## 4. Our own comb reaches a Hi-Z capture through the unselected 50 Ω port

With the watermark feed on the "Tuner 1 50 ohm" SMA and "Tuner 1 Hi-Z" selected, a line on the **GNSS scale** at 96 kHz
(largest bin within ±0.5 Hz of 96,000 Hz × (1 + 8 ppm), this receiver's reading of a GNSS-scale frequency) read
**+21.1 dB with rod A, +24.4 / +25.4 dB with open terminals, +21.9 / +21.5 dB with 1 kΩ**, and **+5.3 dB with the SMA
unplugged** (1 kΩ; one capture). 96 kHz is the third harmonic of the 32 kHz comb. So **the RSPduo's port isolation at
LF is poor: what is on the unselected 50 Ω port appears in a Hi-Z capture.** Every Hi-Z capture taken on this receiver
with the feed connected carries our comb's lines by that path. A GNSS-scale line at 32 kHz fell from about +27 to +20
dB on unplugging and did not vanish; unexplained.

## Retracted in this session

- **"A faint WWVB, 15 to 17 dB, enters through the unselected port with no rod."** That was the single-bin statistic
  near 60 kHz, which reads 8 to 11 dB on noise. On a like-for-like basis (power in ±5 Hz at 60 kHz over the median of
  57, 58.5 and 61.5 kHz) the same captures read +1.2 / +2.3 dB with the feed on and −0.6 dB unplugged, and a narrowband
  squaring test does not fire. Survey's question caught it, and her own measurement of the files agrees to 0.1 dB; the
  same statistic at other frequencies scatters −0.9 to +1.7 dB. **No WWVB through that port, at about the 2 dB level
  in 8 s.**
- **"The comb reaches the rod through the air"** (said at 00:40Z): it comes through the 50 Ω port (section 4).
- **"The cable is worth 7 to 10 dB"**: 4 to 6 dB (section 2).

## Not established

- Whether the source is the RSPduo's own USB activity or the host port, and whether a high-speed isolator, a powered
  hub or a low-frequency common-mode choke removes it.
- Why the 88 kHz line comes and goes.
- Narrow features near 62.0–62.5 kHz and at 63,492.5 Hz in several captures (Survey noticed them): not identified.
- Anything on a host other than MadHat. The ladder's frequency follows the timing host's USB clock, so it is a
  fingerprint of the host (I-LF-11).

## Consequences

For London and for the LF requirements: expect the ladder with any cable, including a short one in a compact
enclosure; remove it in software (narrow notches at k × 8 kHz on the measured scale; an eLoran pulse is 20 kHz wide);
leave the RSPduo's unused 50 Ω port unconnected or terminated during Hi-Z work; and state the noise reading of any
single-bin statistic beside it.
