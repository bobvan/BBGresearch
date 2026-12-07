# London, first LF look indoors: Allouis and MSF present; a 4 kHz ladder across 68–120 kHz accurate to a few ppm

*Hardy and Survey, 2026-12-07. LonSky indoors in London, before the roof. Confidence: [M] measured, [D] derived, [A]
assumed. No position, bearing or address is given or needed here.*

## Conditions

| | |
|---|---|
| host | LonSky, up 47 min at 12:42Z; card on the bus, no "PCIe link lost"; PoE, EXT5V 4.96 V, `throttled=0x0` |
| receiver | SDRplay RSPduo 24051EF434, single tuner, **Tuner 1 Hi-Z**, centre 75 kHz, IFGR 40, RFGR 0, locked by device name (there is no `~/.radios.local.json` on LonSky, so a lock by `resource=` fails) |
| antenna | whatever Bob had on the Hi-Z port (a London ferrite rod: which one, its axis and its lead were NOT recorded) |
| watermark | **OFF**: the F9P's PPS was not arriving ("no EXTTS event in 2 s"), so the supervisor had not established the pins (SDP0 `0 0`, SDP3 `0 0`). No comb and no PPS anywhere in these captures |
| other receivers | none on USB |

## Captures

| who | start (Z) | rate | length | converter | raw |
|---|---|---|---|---|---|
| Hardy | 12:43:28 | 250 kS/s | 8 s | peak 0.121, rms 0.0275, clean | LonSky `/tmp/hardy-lf/london_first.c64` (tmpfs) |
| Survey | 12:45:03 | 250 kS/s | 70 s | peak 0.208, clean | gt `/exp/survey/london/lon_a1` |
| Hardy | 12:53:42 | 500 kS/s | 8 s | peak 0.367, clean | LonSky `/tmp/hardy-lf/london_500k.c64` (tmpfs) |

## 1. What is on air [M]

- **Allouis (ALS162), 162 kHz: present.** +14.3 dB over its ±200–600 Hz neighbours at 3.8 Hz bins (Hardy, 8 s); +40.0 dB
  on Survey's statistic at 0.014 Hz bins (which reads +9 to +10 dB on noise).
- **MSF, 60 kHz: carrier present, weak against the floor.** +1.6 dB at 3.8 Hz bins; +18.4 dB on Survey's statistic (about
  8 dB clear); 60,000.25 Hz at 0.125 Hz resolution. Its 100 ms keying was not visible in a 1 s fold.
- **DCF77, 77.5 kHz: not detected** (+1.0 dB; +10.4 on Survey's statistic, i.e. noise). GQD 19.6 kHz: not seen.
- **The floor falls steeply with frequency:** 13.8 dB at 30–50 kHz, 12.4 at 65–75, 11.1 at 85–115, 6.9 at 120–150 and
  0.8 at 170–190 kHz (one scale, 8 s capture). So MSF and DCF77 sit under local low-frequency noise where Allouis does not.

## 2. A ladder on a 4 kHz grid, accurate to a few ppm [M]

Lines at **odd multiples of 4 kHz: 76, 84, 92, 100, 108 (and 116) kHz**, 23 to 40 dB over the quiet part of the band,
with the even multiples (88, 96, 104, 112, 120 kHz) on the same grid 12 to 20 dB weaker, and 68 and 80 kHz present.
**One line sits at 100.000 kHz, the centre of the eLoran band.**

- **Not a sampling artifact:** at 500 kS/s the lines are at the same absolute frequencies (76,000.12, 84,000.25,
  92,000.25, 100,000.12, 108,000.12 Hz).
- **Not the Pi's fan:** `/sys/kernel/debug/pwm` shows the cooling fan's PWM requested at a 41,566 ns period (24.06 kHz)
  and its actual configuration disabled.
- **Its frequency is within a few ppm of k × 4,000.000 Hz, absolutely.** In the same captures MSF reads 60,000.25–60,000.29
  Hz and Allouis 162,000.49–162,000.50 Hz, which fixes the receiver's own offset. Against that, the lines sit at −1.3 to
  0.0 ppm (Hardy, 0.125 Hz bins) and −1.2 to −3.3 ppm (Survey, 0.014 Hz bins, a two-point reference that cannot separate a
  scale from a constant well; she does not read the slow trend as the source's own offset). Even and odd multiples sit on
  one trend, so they are one source.
- **So it is not LonSky's free-running PHC (about −19 ppm), and not a USB clock unless that happens to be within a few
  ppm** (MadHat's USB ladder sat at −53.6 ppm).
- Other strong lines, NOT on the grid and moving between captures: 44,317 Hz, 128,091–128,097 Hz, 160,014–160,018 Hz:
  ordinary switching supplies.

**Withdrawn (Survey):** "the RSPduo's USB ladder, weak but there at 96 and 104 kHz". Those two lines are this source's
even harmonics. **The RSPduo's k × 8 kHz USB ladder is NOT identified in these captures** (it would need a line off this
grid by LonSky's USB scale; none is seen at 72 kHz, the nearest being 2.4 Hz off).

**Candidate source, UNTESTED [A]: DSL on the building's telephone wiring.** ADSL and VDSL2 use 4,000 symbols per second
locked to the network's clock, and occupy this band. That would fit the 4 kHz grid and the ppm accuracy. Tests that need
no hardware change: does the ladder fall as the rod is moved away from the router and telephone wiring, and does
rotating the rod null it at a different angle from MSF's?

## 3. What this means for the plan

- **Judge eLoran, MSF and DCF77 from the roof, not from indoors**: both the sloped floor and the 4 kHz ladder look local.
- If the ladder is still there on the roof, it needs notches at k × 4 kHz in the LF processing, beside the k × 8 kHz
  ones planned for the USB ladder; the 100.000 kHz line is inside an eLoran pulse's spectrum.
- The watermark was off, so nothing here tests the PPS feed on the London rod: Survey's steps 1 and 2 still stand.
