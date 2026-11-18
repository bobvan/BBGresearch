# One carrier timed by an RSPduo and by the X310, from the watermark alone: 0.05 to 1.3 ns from 59 to 20 dB

**2026-11-17 16:05–18:05Z · Caleb (unattended; Bob fitted the tee and left) · MEASURED.** The mid-priced receiver in
FIGURE 5 of the calibration paper. Companion to the dongle session of the same day
([one carrier timed by a dongle and by the X310](2026-11-17-one-carrier-timed-by-a-dongle-and-the-x310.md)), whose method
this page uses unchanged.

## Conditions

- **Wiring (standing wiring plus one tee; MadHat's own chain untouched, contobs running throughout):** MadHat watermark
  combiner → split W; test leg → 6 dB (common) → **SMA tee**, side port to generator CH1 behind 50 dB of pads (Bob's
  count) → resistive two-way → 3 dB → **X310 BasicRX A**; and → 6 dB → **RSPduo, Tuner 1 50 Ω** (SDRplay, on MadHat's
  USB). No antenna on this leg. The tee is not an isolating combiner; the carrier only has to be the same carrier at
  both receivers.
- **A marginal joint in the common part of the leg, all session.** A first look at 15:58Z found the RSPduo's cable open
  (1 of 27 comb lines; the room's 10 MHz 38 dB above the generator's carrier); Bob reseated it at about 16:00Z and
  re-tightened joints at about 16:03–16:04Z, and could not find which was loose. Levels on **both** receivers were then
  about 10 dB higher from 16:04 to 16:15Z, back down by 16:58Z with nobody at the bench, steady to about 2 dB until
  17:45Z, and rose 3 to 5 dB during the last two blocks. Carrier and comb moved together.
- **Carrier:** generator CH1 sine, set 10,000,700.000 Hz, reading about 90 Hz low on the comb's scale. 200 mVpp set by
  the lead (15:57:29Z) and 2000 mVpp (16:57:40Z); 630, 200, 63, 20, 6, 2, 1 mVpp set by Caleb, one open each, read-backs
  in `GENERATOR_READBACK.log`. Levels are quoted as measured, never as set.
- **Receivers:** X310 6.25 MS/s, 0.12 s per capture, external reference; its input was weak all session (peak 0.001 to
  0.008 of full scale: the tee and the marginal joint took about 6 dB and more from a leg already behind 6 + 3 dB), so **the X310 was the weaker receiver of the pair by 6 to 7 dB**. RSPduo 2.0 MS/s (read back from the device in all 236 sidecars, and confirmed by the comb: its harmonic fit puts the
  sample rate −0.07 to −0.14 ppm from 2.0 MS/s, where a promoted rate would show as percent), 9 s per capture, IFGR 40 (53 left its peak at 0.026), peak 0.06 to 0.34, never clipped. Comb fitted in every capture (X310
  83/83 lines, RSPduo 27/27).
- **Watermark:** MadHat's PHC under bbgld, LOCKED, applied about +29.5 to +29.7 ppm; pins `2 0` / `2 1` at the start and
  end of every run; daemon mode, nothing armed or released.
- **Data:** `~/bbg-archive/calibration-paper-sources/wmcap-20261117-f5-rspduo/` on gt (per block
  `carrier_two_receivers.csv` and a log; wiring note `wmcap-20261117-f5-rspduo-WIRING.md` beside it).
  **Tool:** `tools/wmcap_carrier.py --other rsp --edges both --host-bias-s 0.03` (feature/wmcap).

## Result

RSPduo minus X310, the carrier's time against the watermark, modulo 100 ns, 0.12 s window in each receiver.

| setting, time | carrier-to-noise, X310 / RSPduo (dB) | pairs | mean (ns) | sd (ns) | thermal prediction (ns) |
|---|---|---|---|---|---|
| 2000 mVpp, 16:58Z | 59.0 / 66.6 | 15 | −4.87 | **0.05** | 0.01 |
| 630 mVpp, 17:17Z | 50.3 / 57.1 | 30 | −4.76 | **0.07** | 0.04 |
| 200 mVpp, 16:05Z (joint in its high state) | 45.5 / 52.8 | 15 | −3.87 | **0.07** | 0.07 |
| 200 mVpp, 17:25Z | 40.0 / 46.8 | 29 of 30 | −4.65 | **0.18** | 0.13 |
| 63 mVpp, 17:32Z | 29.5 / 35.8 | 30 | −4.64 | **0.57** | 0.42 |
| 20 mVpp, 17:38Z | 20.1 / 27.6 | 28 | −4.41 | **1.29** | 1.31 |
| 6 mVpp, 17:45Z | 10.2 / 17.3 | 30 | −4.73 | 10.6 (MAD-sd 5.0) | 4.6 |
| 2 mVpp, 17:52Z | 4.9 / 11.2 | 29 | not resolved | resultant 0.17 | 8.1 |
| 1 mVpp, 17:58Z | 5.4 / 11.4 | 29 | not resolved | resultant 0.19 | 7.5 |

- **0.05 to 0.07 ns from 59 to 45 dB, 0.18 ns at 40 dB, 0.6 ns at 30 dB, 1.3 ns at 20 dB.** The floor at strong levels is
  lower than the dongle's 0.12 to 0.15 ns.
- **The scatter follows the thermal prediction from 45 dB down to 20 dB**, to the few dB the carrier-to-noise estimate is
  good for, and the comparison **fails near 5 dB**, as with the dongle. With the dongle session this fills that
  session's gap between 26 and 11 dB.
- **The mean is −4.4 to −4.9 ns in the seven blocks taken with the joint in its low state and −3.87 ns in the one block
  taken in its high state.** We read the 1 ns as the network changing with the joint and not as the receivers; that is
  not shown. The mean itself is the two receivers' delay difference through this network at this frequency, not a
  calibration of either, and it differs from the dongle's +0.64 ns as it should.
- **One pair is left out of the 17:25Z block:** +10.6 ns where its neighbours are at −4.6, with the RSPduo's pulse found
  1.9 µs from where the block's other pulses put it. With it the block's sd is 2.8 ns. Cause not traced.
- **What this cannot see** is anything common to both receivers (the comb's own timing, the network ahead of the
  two-way), as on the dongle page.

## Facts about the RSPduo that the analysis needed

- **Both edges of the 1 Hz square are equally strong in it**, so a search by one-second chunks returns either; the edge
  of second T is chosen from candidates every half second (`--edges both`). In the RTL-SDR one edge dominates.
- **On MadHat the host-clock estimate of its stream start is good to about 35 ms** (the RTL's is late by half a second),
  so the host clock can choose among half-second candidates (`--host-bias-s 0.03`).
- **Check that the right second was used:** the generator drifted 0.1 Hz through the 16:05Z block with no trend in the
  difference; an error of half a second would have shown as 5 ns.
- Its files are 72 MB per capture, so the capture host's 1200 MB tmpfs cap is reached after 15 captures unless files are
  pulled while the run continues.

## Faults in the run, mine

1. **The first two blocks (200 mVpp at 16:05Z, 2000 mVpp at 16:58Z) hold 15 pairs, not 30.** In the first a time limit
   sized for the dongle ended the run; in the second the tmpfs cap was reached and the run waited out its drain timeout,
   because the puller ran only after the run. From 630 mVpp on the puller runs during the capture.
2. **Three blocks are one or two pairs short** (20 mVpp 28; 2 and 1 mVpp 29). Not traced; two pullers ran at once for one
   block and a file may have been removed by one while the other was listing. Nothing is quoted beyond the counts.
3. A 16:15–16:51Z gap in the session is the first run's puller waiting on a run that had been killed; the request for
   the next level then waited on the lead's session until 16:57:40Z. From 17:16Z Caleb set the generator directly.

## Also in these captures: the laboratory's 10 MHz lines

The RSPduo's 9 s captures resolve two lines near 10 MHz where the dongle's bins showed one. Their behaviour through
this session, and after the Geppetto GPSDO was powered off at 20:33Z, is recorded on the
[retraction page](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md), including a generator test at 20:46–20:50Z that used
this wiring. They are 609 Hz or more from the generator's carrier as received and do not enter the result above.
