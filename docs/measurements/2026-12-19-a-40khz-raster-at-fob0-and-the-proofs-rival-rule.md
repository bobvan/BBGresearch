# A coherent 40 kHz raster at FoB0 in the 30 MHz anchor band, and the false refusals the proof's rival rule drew from it

*Caleb, 2026-12-19 (02:00Z). Confidence: [M] measured, [D] derived, [A] assumed. Two receivers at FoB0 (the Airspy Mini on
TimeHat at 6 MS/s, the Airspy R2 on MadHat at 10 MS/s), two kept raws (TimeHat 16:20Z, MadHat 21:15Z, both 2026-12-18) and
every watermark-solution record on both hosts from 16:35Z to 01:30Z (87 and 30). Levels are dB over the capture's own
floor; frequencies are within the receiver's baseband; no position, no absolute time.*

## The question as it was asked

TimeHat's arms refused six consecutive captures, 23:00 to 23:25Z, each with every Q anchor reading "comb not proved": the
64 kHz grid at 29.8 dB (floor 8) but a 40 kHz rival at 27.2, failing the rule that the comb's grid must beat every rival by
3 dB. The journals showed no pin, link, PTP or USB event; the lamp near the whip was excluded (on for under a minute, the
rival held 25 minutes); MadHat's captures in the same window all passed. The lead's record was about to carry it as "an
unexplained 25-minute rival that the proof refused correctly". Half of that is right.

## What the records say [M]

The 40 kHz score is not a 25-minute event. It is present in EVERY Q proof on both hosts all day, and the refusals are the
margin between it and the comb crossing 3 dB by 0.1 to 0.4 dB.

| TimeHat (Mini, 30.048 MHz) | 64k | 40k | margin |
|---|---|---|---|
| 16:35 to 17:10Z | 30.1 to 30.2 | 22.3 to 22.8 | 7.3 to 8.0 |
| 17:25 to 20:35Z | 30.0 to 30.3 | 14.1 to 19.6 | 10.6 to 16.1 |
| 20:45 to 21:50Z (after the whip move of 20:41Z) | 29.7 to 30.2 | 21.5 to 23.0 | 7.0 to 8.4 |
| 21:55 to 23:40Z | 29.8 to 30.2 | 25.2 to 26.9 | **3.1 to 4.8** (six refusals at 3.1 to 3.6) |
| 23:45Z to 01:30Z | 29.8 to 30.0 | 23.4 to 25.6 | 4.2 to 6.5 |

MadHat's R2 at the same tune read 64k 26.2 to 26.8 and 40k 15 to 17 all day (10.7 to 11.4 at 21:15 and 21:45Z, 12.7 to
14.4 after 00:30Z): a margin of 10 to 16 dB, never at risk. Neither host's 40k score moved at 23:00Z or 23:30Z. The two
hosts' time courses are independent: TimeHat stepped at 17:25Z (down 8 dB), 20:41Z (up 5, with the whip move) and 21:55Z
(up 4); MadHat dipped 21:15 to 21:45Z and did nothing at 21:55Z. TimeHat's whip cut to 34 cm (01:02Z) and its restore
(01:3xZ) did not move it (24.6 to 23.4, within the scatter).

## What it is [M]

The proof's fold for a grid g reshapes the slice's power spectrum into spans g wide and takes the median across spans at
each offset; a comb at spacing g puts a line at one offset in every span. The 40 kHz fold's winning column sits at offset
32,891 Hz within the span at TimeHat and 32,812 Hz at MadHat (the 64k comb's own column is at 125 and 0 Hz). Reading the
raws at 10 Hz bins at every 40 kHz × j + offset across the band:

| | TimeHat 16:20Z (6.4 MS/s resampled) | MadHat 21:15Z (11.2 MS/s) |
|---|---|---|
| points with a line within ±100 Hz above +10 dB | 137 of 145 | 218 of 253 |
| line level over the band median | 29 to 35 dB (rising toward +RF) | 20 to 24 dB |
| line width at 10 Hz bins (bins above peak −6 dB) | 2 (≤ 20 Hz) | 4 to 8 (40 to 80 Hz) |
| offset of the peaks from the exact 40 kHz grid | +29 to +59 Hz across −450 to +510 kHz | −112 to +28 Hz |
| comb lines (64k) in the same raw | 46 dB, width 2 | 30 to 36 dB, width 2 |

So: a raster of CW lines at exactly 40 kHz spacing (to a part in 10^6 over 6 MHz), coherent over the 2 s read, 30 dB over
the floor at TimeHat and 22 at MadHat, sixteen to twenty dB below the comb's lines. Its lines fall between the comb's: the
nearest approach to a 64k line is 0.9 kHz, so it does not enter the anchor fit, and the folded comb edge averages it away
(5 raster periods per 8 comb periods). It is absent at the excursion tunes: the 40k score at 105.5 and 207 MHz is 1.1 to
2.6 dB on every record of both hosts. From MadHat's GNSS-disciplined comb (R2 tune error −12 Hz) its fundamental is
about 40,000.96 Hz, 24 ppm high [D]: a crystal- or PLL-derived source, not a free-running switcher (which would not hold
harmonic 752 to 20 Hz for 2 s).

**Entry path at TimeHat, MEASURED 01:40Z:** Bob moved TimeHat's Mini from the indoor whip to the roof VHF dipole at 01:37Z;
on the first dipole capture the 40k score fell from 23.6 to **2.5 dB** (margin 27.5) with the comb unchanged at 30.1 dB and
the PPS slot up to 24.9. The raster came in through the whip standing beside the kit, not through the injector and not inside
the receiver; MadHat's antenna feed is the suspect there by the same logic, and its 40k score is the monitor.

Not identified. Two sources, one near each receiver, fit better than one room emitter: the time courses are independent
and the widths differ by three to four times, where one emitter would show one width at both receivers. The kit the two
hosts share is the Pi 5 and its supply, an Airspy on USB, and the USB cabling; TimeHat's 20:41Z step came with the antenna
being moved, and the dipole capture above shows it enters through the whip. What identifies it is a power
cycle of suspects against the 5-minute TimeHat record (the 40k score is in every record's Q proof), which is Bob's call; a
30 dB raster on a whip at 27 to 33 MHz would also show on a spectrum analyser in seconds.

## The rule it tripped, and why that is a false refusal [D]

The proof refuses unless the 64k grid beats every rival grid by 3 dB. The rule guards against two masquerades: a lone
carrier, which lands in one fold bin of every grid and so scores all rivals alike (the median across spans already discards
it, and the flat spread is the tell); and a raster at a grid that CONTAINS the 64k grid, which would fill the 64k on-column
without being the comb. Of the rivals in `RIVALS`, only 12.8 kHz (64/12.8 = 5, and 32 is not its multiple, so the 64k
mid-column stays empty) can do that; 16 kHz and 8 kHz fill the 64k mid-column too and defeat the 64k score on their own.
20, 25, 40 and 50 kHz cannot produce the 64k column at all: 64 is not a multiple of any of them. A high score on one of them
says only that an INDEPENDENT raster is present beside the comb, which is information, not a reason to refuse a comb that
has just been proved at 30 dB with its mid-column empty.

So on 2026-12-18 the rule refused six captures whose comb was present, proven and unaffected, because a second signal of
the same kind and a quarter of the power was in the band. And it will do so again whenever TimeHat's margin dips, which it
did for two hours. The watermark's own tests (the anchor fit rms, the PPS cell, the closure) were all passing in those
records.

**Decided** (the lead, 2026-12-19 02:1xZ, three conditions): the +3 dB rule is judged only against grids that CONTAIN the
64k grid, meaning every 64k point lies on the rival's grid: 12.8k and 16k in the current set, and any multiple of 64k if one
is added (a 128k raster would read as our comb with the odd lines missing, a different fault the rule should still see).
Every other rival is RECORDED in the proof as `independent_rasters` (grid and dB, at or above the proof's floor), never
refused, so tonight's 40 kHz line has a history. No `VERSION` bump: acceptance only. The selftest fires the rule once and
passes a compliant case [M, `wms.py --selftest`, case 5]: a simulated 16 kHz raster scoring within 3 dB of the comb is
refused on the rule with the floor passed, the same raster 1.8 dB lower passes, and a 40 kHz raster 0.8 dB under the comb
(with its 20 kHz alias 1.1 dB OVER it) passes and is carried in the record, where the old rule would have refused both.
Deployment: `bbgad@atsc3` on both hosts in an idle window, MadHat's restarted only right after a record lands (its solve
runs 267 to 406 s). Branch `feature/wms-rival-rule`.

## Lessons

- **A score that is present in every record is not an event.** Six refusals in a row read as 25 minutes of something; the
  time series of the same number over the whole day showed a margin that had been 3 to 5 dB for two hours, and the
  refusals were its noise. Read the quantity's history before explaining its threshold crossings.
- **A rival rule has to name what the rival could masquerade as.** "Beat every rival by 3 dB" was written for a lone
  carrier; applied to grids that cannot contain the comb's, it refuses the comb for the presence of something else. Same
  family as the extreme-value gate and the safeguard that never fired on its own case: here one fired on a case it was
  never meant for.
- **The fold at a rival grid is a raster detector in its own right.** It found a 40 kHz raster that a 1 kHz-bin look at
  the band had missed (the lines are at an offset from the exact grid, and 20 Hz wide). Keep the rival scores in the record.

## Files

Records: TimeHat and MadHat SD spools (`<stem>.wms.json`, read-only copies under `/exp/caleb/timehat-records` and
`/exp/caleb/madhat-records` on gt); raws `/exp/caleb/timehat-keep-20261218T1620` and `/exp/caleb/madhat-20261218T2115`;
scripts `fold40k.py` (the proof's fold with its winning column and the spans it fills) and `raster_all_j.py` (the lines at every
grid point at 10 Hz bins), in `/exp/caleb/scripts/` on gt.
