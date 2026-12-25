# TimeHat's two Minis on one splitter: when the census Mini streams, the cold-start Mini's gain changes by about 2 dB (−2 at 105.5 MHz, +1.4 at 30 MHz) and its comb timing at 105.5 moves 1.0 ns

**Caleb, 2026-12-22.** Confidence marks: [M] measured, [D] derived, [A] assumed.

## The question

TimeHat was rebuilt on 2026-12-22, about 03:53Z, as a mobile configuration. A 46 cm whip on a window ledge now feeds two
Airspy Minis through a resistive splitter, with one watermark:

- **2E9C7DD7**, the cold-start receiver;
- **2E794CD7**, the new census receiver.

A resistive splitter does not isolate its outputs. So what one receiver's input is doing (unopened, opened but idle, or
streaming) can change what the other receives: the I-ISO-6 class.

The precedent is the X310 comparison: through a shared resistive splitter, the comb's timestamp stepped 8 to 16 ns between
blocks. With 6 dB ahead of the split and the second receiver idle, it stepped about 1 ns.

The question here: **does the census Mini's state move the cold-start Mini's comb timing or level?**

## Conditions

- **Host:** TimeHat, from the rebuild to the end of the overnight cold-start series, 2026-12-22 04:48–13:58Z.
  - i226 PHC.
  - Pins `2 0 / 1 0 / 0 0 / 2 1`, released and re-established twice per cycle over six cycles: by the series at the
    start of each cycle, and by bbgld at each cycle's remote step (`watermark_reprove`; six `released` and six
    `established` events in the remote-events logs, and six `RE-ESTABLISHED` lines in bbgld's journal) [M]. So the comb
    epoch moved twice per cycle. That does not touch the within-capture step test below, and `comb_minus_bridge` is
    measured within a capture, so the epoch does not enter it.
  - Both Minis on stock firmware (`v1.0.0-rc10`) at 6 MS/s.
- **Cold-start Mini** (2E9C7DD7):
  - one capture every 5 minutes, about 40 s long;
  - segments: Q 30.048 MHz, X 105.5 MHz (13 s), Q, X 207 MHz, Q;
  - gains fixed per segment, the same in all 107 new-chain captures [M]: Q, X 105.5 MHz, Q2 and Q3 at LNA 11, mixer 8,
    VGA 5; X 207 MHz at LNA 14, mixer 8, VGA 5. The 207 MHz control compares 207 against itself, so its different LNA
    gain does not enter.
- **Census Mini** (2E794CD7), in three states:
  - unopened until 05:07:16Z;
  - opened but idle from 05:07:16Z to 05:16:28Z, and again after each cycle restart until the cold start's first decision;
  - its census items from 05:16:28Z: FM at :26 and :56; VHF at :05 and :35; UHF-a at :10 and :40; UHF-b at :15 and :45.
- **Antenna path:** the whip → watermark tap → splitter → both Minis is the natural reading of Bob's description.
  - ~~Bob did not say it, so **the tap's position relative to the splitter is not recorded** (the lead is asking him).~~
  - The level test below favors that reading [D].
  - ⚠ **RECORDED 2026-12-25 (Bob, through the lead):** the tap is AHEAD of the splitter, as the level test inferred. On
    TimeHat and LonSky, RC networks from the SDPs to the tap point create the watermark and inject it in one step; on
    TimeHat a resistive splitter then feeds the two Minis. The board is unchanged from London and FoB0. Component values are
    unread until the board is back at FoB0.
- **Data:** the lead's copy on gt, `/exp/lead/timehat-mobile-20261222/`:
  - every sidecar and `wms.json` for both Minis;
  - the `bbgad@hdradio` journal.
- **Captures used:** 105 cold-start captures on the new chain with a watermark-solution record. 103 pass, and only passing
  captures enter the timing figures. The level figures use all of them.
- **Raw IQ:** none was kept. Everything here comes from the records.

## Method

1. **Census windows.** Each census capture's streaming window is taken from its sidecar's per-transfer PHC times. These are
   matched to cold-start captures in the same PHC regime, since each cycle displaces the PHC.
2. **Overlap per X segment.** For each cold-start X segment, the fraction of its span during which the census Mini was
   streaming.
3. **Level.** The X segment's rms from the cold-start sidecar. The HD Radio arm's per-capture figures from its journal:
   - comb lines over their local floor;
   - each station's level over its floor.

   Journal entries were matched to captures by processing time. The match error was under 12 s, against captures 300 s
   apart, and no capture matched twice.
4. **Timing within a capture.** The watermark solution records `comb_minus_bridge` for each 20 ms block of an X segment.
   This is the comb's own fine time minus the bridge from the Q segments, and the bridge is a smooth interpolation, so it
   cannot make a step.
   - A line plus a step is fitted to the blocks within ±1.5 s of the instant the census Mini stops streaming.
   - The control fits the same model at the same instants in captures with no census overlap.
5. **Comb family.** Every capture picked the same comb family at 105.5 MHz, +4.37 kHz, so no family change enters.

## Results

### 1. Which segments overlap the census

- **105.5 MHz:** every TV census item starts with a cold-start capture and stops inside its 105.5 MHz segment, 15.01 s (VHF)
  or 16.45 s (UHF) into the capture. That covers 70–80 % of the segment [M]. 46 passing captures overlap; 57 do not.
- **207 MHz:** **no census stream overlaps any 207 MHz segment, so 207 MHz is untestable from this night.** It serves instead
  as the same-capture control.
- **FM census items** never overlap a cold-start capture.

### 2. Level [M]

The 105.5 MHz figures are X-segment medians, with 70–80 % of the segment overlapped by the census.

| | census overlapping | no overlap |
|---|---|---|
| 105.5 MHz segment rms | −49.66 dBFS (n 46) | −48.18 dBFS (n 57) |
| 207 MHz segment rms, same captures, census stopped | −47.41 dBFS | −47.40 dBFS |
| comb lines over their local floor at 105.5 | +5.50 dB | +5.90 dB |
| comb band-wide at 105.5 | +7.35 dB | +7.60 dB |
| 106.7 MHz over its floor | +4.10 dB (n 45) | +4.20 dB (n 56) |
| 107.5 MHz over its floor | +1.85 dB (n 46) | +1.90 dB (n 56) |
| 105.1 MHz over its floor | +1.10 dB (n 18) | +1.10 dB (n 42) |

**What the table shows:**

- **The census streaming causes the drop.** The 105.5 MHz segment reads 1.5 dB lower when the census overlaps it. The same
  captures read identically at 207 MHz once the census has stopped, so the capture slot is not the cause.
- **About 2 dB while streaming [D].** Corrected for the 75 % overlap, the drop is about 2 dB.
- **Opening without streaming changes nothing [M].** The two unopened captures read −48.66 and −48.71 dBFS. The first
  opened-idle captures read −48.6 to −48.7 dBFS. So it is the census tuner running, not its USB open [A].
- **Everything falls together.** The segment rms is essentially the floor: the comb and the stations add little to it, and
  the quiet 30 MHz tune reads nearly the same. The floor drops 1.5 dB.
  - The stations' levels over that floor stay the same to 0.1 dB, so the stations drop with it.
  - The comb's level over the floor falls by a further 0.25–0.4 dB.
  - So floor, stations and comb drop by the same amount to within about 0.3 dB [D].
  - That is what a change in the transfer shared by every path after the tap would do. If the comb entered at a separate
    tap after an antenna-only splitter, the comb would not drop with the stations, and its level over the floor would rise
    by about 1.5 dB instead [D].
  - The floor dropping with the signals also says it is set ahead of the change (antenna or environment noise), not by the
    Minis' own noise [D].

**The change depends on frequency, so it is not a simple loss [M].** The cold-start Mini's 30.048 MHz Q segments, from
the same captures:

| | census overlapping (n 47) | no overlap (n 58) |
|---|---|---|
| Q (0–5 s, census streaming throughout): rms | −47.01 dBFS | −48.44 dBFS |
| Q: comb contrast at the 64 kHz line spacing | 31.17 dB | 31.25 dB |
| Q2 and Q3 (census stopped): rms | −48.29 and −48.36 dBFS | −48.59 and −48.66 dBFS |
| Q2 and Q3: comb contrast | 30.73 and 30.86 dB | 31.40 and 31.35 dB |
| Q2 and Q3: PPS score | 14.08 and 14.01 dB | 14.82 and 14.87 dB |

- **At 30 MHz the level RISES by 1.4 dB while the census streams.** The comb's contrast over the floor holds to 0.1 dB.
  So the comb and the floor rise together: a gain change of the opposite sign to 105.5 MHz, not noise added by the census
  Mini.
- A load change at the splitter, seen through a reactive whip, would change the gain by an amount and sign that depend on
  frequency [A].
- **After the census stops** (Q2, Q3), the overlapped captures still read 0.3 dB higher, with the comb contrast 0.5–0.7 dB
  and the PPS score 0.7–0.9 dB lower. The 207 MHz segment between them reads the same in both groups. Whether the census
  Mini sits in a third state just after an item ends is not established. It is small, and recorded here without an
  interpretation.

### 3. Comb timing within a capture [M]

A step fitted at the instant the census Mini stops, ±1.5 s:

| | step in `comb_minus_bridge` |
|---|---|
| census stops, both instants (n 46) | −1.11 ± 0.21 ns |
| at 15.01 s (n 16) | −0.93 ± 0.30 ns |
| at 16.45 s (n 30) | −1.21 ± 0.27 ns |
| control: no census, same instants (n 114) | −0.04 ± 0.17 ns |
| control at 15.01 s (n 57) | +0.31 ± 0.25 ns |
| control at 16.45 s (n 57) | −0.38 ± 0.23 ns |

**Uncertainties.** These are the sd of the per-capture steps over √n, from the scatter between captures, not from each
fit's own error. The scatter between captures (1.4 and 1.9 ns) exceeds the median per-fit error (0.4 ns).

**While the census Mini streams, the cold-start Mini's comb at 105.5 MHz reads 1.0 ± 0.3 ns later** than with it stopped.
The effect has the same sign at both instants: −1.24 ± 0.39 and −0.83 ± 0.35 ns against the control.

The medians between captures agree, without resolving the effect:

| | `comb_minus_bridge` at 105.5 MHz | at 207 MHz |
|---|---|---|
| census-overlapped captures | 21.0 ns, IQR 13.6–28.9 | −0.8 ns, IQR −6.4–5.6 |
| other captures | 19.3 ns, IQR 10.6–26.0 | −2.6 ns, IQR −5.2–3.5 |

That is 1.7 ± 2.2 ns at 105.5 MHz. At 207 MHz, the census has stopped in both groups.

## What it means

- **It shows in the band delay, and probably not in a mark [D].** If the tap is ahead of the splitter, which the level test
  favors (and Bob confirmed 2026-12-25), the station and the comb share every path after the tap. A shift driven by the load at one frequency is then
  common to both, and it cancels in a mark timed against the comb at that tune.
  - It does appear in `comb_minus_bridge` (the band delay, X relative to Q), at about 1 ns.
  - A band-delay calibration on this chain should carry the census state beside it, or be taken with the census idle.
- **Levels on this chain depend on the census state, by about ±2 dB, with a sign that depends on frequency.** At 105.5 MHz
  the floor falls with the signals, so the stations' SNR there holds to 0.1 dB and the comb's falls by 0.3 dB.
- **It is a recordable term, not a blocker.** It is 1 ns against the 20 ns gen-1 target, so it is bounded here, not chased.

## Bounds, and what this night cannot test

- **207 MHz:** no census stream overlapped a 207 MHz segment.
- **The reverse direction**, the cold-start Mini's effect on the census Mini: every TV census item ran entirely inside a
  cold-start stream, and every FM item entirely outside one. If the effect is reciprocal [A], the census's TV levels carry
  the other Mini's load and its FM levels do not. One census item scheduled off the cold-start grid would test it.
- ~~**The tap's position** is inferred from levels, not recorded.~~ Recorded 2026-12-25: ahead of the splitter, as inferred (see *Conditions*).
- **Census frequency:** the census Mini was tuned to TV channels during every overlap. Whether an overlap with it tuned to
  FM, near the cold-start's tune, differs is untested.
- **Scope:** one night, one whip on a window ledge, one pair of Minis, one splitter.

## Scripts

These were run from the session scratchpad and are not kept in the repo:

- `split.py` gives the overlap and the per-segment rows;
- `within.py` gives the census-stop instants and block series;
- `hdlvl.py` matches the HD Radio journal to captures.

The method above is enough to redo the analysis from the lead's copy.
