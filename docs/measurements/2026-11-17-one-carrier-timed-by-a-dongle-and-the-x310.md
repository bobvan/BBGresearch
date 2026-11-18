# One carrier timed by a dongle and by the X310, from the watermark alone: 0.12 to 0.72 ns from 68 to 26 dB

**2026-11-17 02:59–04:18Z · Caleb (captures with the lead setting the generator; Bob at the bench) · MEASURED.**
FIGURE 5 of the calibration paper. Replaces the September comparison "on WWV at 57 dB" (5.4 ns), whose carrier was the
laboratory's 10 MHz ([retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md)).

> **Added 2026-11-17:** the same comparison with a mid-priced receiver in the dongle's place is on
> [its own page](2026-11-17-one-carrier-timed-by-an-rspduo-and-the-x310.md); it also fills this page's gap between 26 and 11 dB.

## Conditions

- **Wiring (Bob, via the lead; MadHat's splitter borrowed, so MadHat had no watermark 02:45–04:31Z):** SDP0/SDP1 combiner
  → generator combiner (resistive, no pad; generator CH1 on its other port through 30 dB, and from 03:45Z through
  30 + 20 + 6 = 56 dB) → resistive two-way → 3 dB → **X310 BasicRX A**; and → 6 dB → **BBG2** (RTL-SDR Blog V3 on MadHat,
  direct sampling, Q branch). BasicRX B terminated. No antenna on this network.
- **Carrier:** generator CH1, sine, set 10,000,700.000 Hz; it read **90.9 Hz low** on the comb's scale (−9.1 ppm, its own
  oscillator) and rose 0.44 Hz during the session. Settings 200, 63, 20, 6, 2, 1 mVpp, then 6, 2, 1 mVpp behind the extra
  26 dB. The attenuator is not exact (steps of 11.2, 7.5, 9.6, 7.4, 2.4 dB on BBG2; the output stops falling near 1 mVpp),
  so **levels are quoted as measured, never as set.**
- **Watermark:** 32 kHz comb on SDP1, 1 Hz on SDP0, MadHat's PHC under bbgld (LOCKED, applied +29.74 to +29.80 ppm); pins
  `2 0` / `2 1` at the start and end of every run. Daemon mode: nothing armed or released by this session.
- **Captures:** `wmcap` (8f1e71d on the host), tune 10.3007 MHz, X310 6.25 MS/s for 0.12 s on the external reference
  starting 60 µs before second T, BBG2 2.048 MS/s for 9 s around it; 30 pairs per level, **270 of 270 clean on both**
  (X310 83/83 comb lines, BBG2 27/27). contobs stopped by its STOP file 02:57:07Z, restarted by the lead 04:31:28Z.
- **Data:** `~/bbg-archive/calibration-paper-sources/wmcap-20261117-f5/` on gt (`WIRING.md`; per block
  `carrier_two_receivers.csv`; `carrier_two_receivers_all.log`). **Tool:** `tools/wmcap_carrier.py` (feature/wmcap, b356571).

## Method

In each receiver, on its own samples and in one 0.12 s window covering the same span: the comb lines' phases give the comb
edge nearest the window's centre and the comb's common phase there; the carrier's phase is read at the same centre sample
and carried to that edge (a lever of under 8 µs). Carrier phase minus comb phase, with the edge's sign removed, is the
carrier's time against the watermark, modulo 100 ns. Edges are counted in comb cells from the watermark's second (the edge
nearest the pulse), so both receivers are brought to one edge. The RTL's sample rate error and tune error come from its
own harmonic fit; the X310's clock and timestamps are not used. The quantity reported is RTL minus X310. The exactly-10 MHz
line described at the end of this page is 609 Hz from the carrier as received and outside the bins used (8 Hz wide, Hann
window; the noise bins are 110 to 190 Hz from the carrier), so it does not enter the carrier's phase.

## Result

| setting | carrier-to-noise in 0.12 s, X310 / BBG2 (dB) | mean (ns) | sd of 30 (ns) | thermal prediction (ns) |
|---|---|---|---|---|
| 200 mVpp | 67.9 / 65.6 | +0.64 | **0.12** | 0.01 |
| 63 mVpp | 56.2 / 54.3 | +0.64 | **0.15** | 0.03 |
| 20 mVpp | 46.2 / 45.5 | +0.59 | **0.15** | 0.08 |
| 6 mVpp | 35.2 / 34.6 | +0.64 | **0.28** | 0.30 |
| 2 mVpp | 27.8 / 27.4 | +0.66 | **0.46** | 0.70 |
| 1 mVpp | 26.4 / 24.7 | +0.71 | **0.72** | 0.92 |
| 6 mVpp, 56 dB | 10.6 / 9.6 | −0.24 | **7.0** (MAD-sd 4.8) | 5.5 |
| 2 mVpp, 56 dB | 6.4 / 6.2 | not resolved | resultant 0.36 | 8.8 |
| 1 mVpp, 56 dB | 5.2 / 5.7 | not resolved | resultant 0.30 | 9.8 |

- **0.12 to 0.72 ns from 68 to 26 dB, no pair discarded, mean +0.59 to +0.71 ns over 40 minutes.** The mean is the two
  receivers' delay difference at this frequency through this network; it is not a calibration of either.
- **Below about 35 dB the scatter is the carrier's thermal phase noise** (prediction: `sqrt(1/(2·snr_rtl) + 1/(2·snr_x310))`
  radians). The carrier-to-noise figure is the carrier bin over the median of six bins 110 to 190 Hz away, good to a few
  dB, so the agreement with the prediction is to that accuracy.
- **Above about 46 dB it stops improving, at 0.12 to 0.15 ns.** That floor is this comparison's (the comb fits, the two
  windows), not the carrier's. Not investigated.
- **Near 6 dB it fails:** the readings scatter across the whole cycle, more than the thermal figure, as a wrapped phase
  does near threshold. **Not measured between 26 and 11 dB.**
- **What this comparison cannot see: anything common to both receivers.** Both read the same comb and the same carrier
  through one network, so an error in the comb's own timing, or in the network ahead of the two-way, cancels in the
  scatter as well as in the mean. It tests the receivers and the recovery, not the watermark's source.
- The limit is the carrier's strength in the window. A longer window was not tried; the X310 capture is 0.12 s.

## Three errors on the way, all found from the data

**A scatter that does not change with carrier level is the method, not the receivers.** Each of these showed that way.

1. **A float32 pulse position** added to a float64 host time made every candidate pulse's host time identical
   (1794884352.0), so the first pulse in the RTL capture was taken, some seconds from T. The generator's drift times that
   lever gave 15 to 20 ns of scatter at every level, reported to Bob as preliminary and withdrawn.
2. **The RTL's dominant pulse edge is the other edge of the 1 Hz square**, half a second from the edge the X310 stamps as
   T (the 1 s search chunks return whichever edge is stronger, the same one in 8 of 9). Block scatter was then about 1 ns
   but the block means fell 24 ns through the session. **Mean + 0.5 s × the carrier's frequency was constant to 0.8 ns
   over seven blocks**, which identified the lever exactly; about one capture in ten, where the chunk search had found the
   right edge, then sat 20 to 31 ns off after a blanket half-second shift, by the same arithmetic.
3. **One true second is (1 + ε) file seconds** on the RTL (ε = −3.2 to −3.4 ppm): 13 µs after 4 s, nearly one 15.6 µs
   comb cell, which put the reference one cell off (a constant −24 ns) until the edge position carried the factor.

Side fact: on MadHat the host-clock estimate of an RTL stream's start (`t_post` − received/rate) is late by about half a
second, ± 0.2 s. The tool's choice of second leans on that bias; a wrong second would show as an outlier, and none did.

## Also seen: an exactly-10 MHz line with no antenna

In every BBG2 capture a line sits at 10.000000 MHz on the comb's scale (within one 0.24 Hz bin), −71 dBFS, 47 dB over the
median and 23 dB below the comb lines; the X310 shows it too. The neighbouring half-grid points (9.968, 10.032, 10.064 MHz)
are 34 dB lower, so it is not the comb's own product. With the generator and the X310 both unplugged (04:21:35Z, open
ports unterminated) it was still there at −76.9 dBFS, 39 dB over the median. **So a GNSS-coherent 10 MHz reaches a dongle
on this network without an antenna, and the X310 is not its main source.** Source open (the watermark path and BBG2's own
pickup are the candidates; a capture on a 50 Ω load would separate them). It bears on the retraction linked above.
