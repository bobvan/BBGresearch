# TimeHat's comb at 207 MHz, level and delay, by what was on the antenna port of an unpadded tap injector: six states in one night

*⚠ Title corrected 2026-12-25: it said "of a version-1.0 resistive injector". TimeHat was on the tap board that night
(Bob, 2026-12-25, to Hardy); see* Which injector this is about.

*Caleb, 2026-12-19. Confidence: [M] measured, [D] derived, [A] assumed. One receiver (the Airspy Mini on TimeHat at FoB0,
6 MS/s, gains 11-8-5 throughout), the watermark-solution records of 2026-12-18 20:45Z to 12-19 02:40Z. Asked for by Hardy
for the injector requirement I-ISO-6 (the comb's level and delay must not depend on what is on the ANT port). Every delay
here is a DIFFERENCE between two tunes of one receiver, in nanoseconds; no position, no absolute time.*

## Which injector this is about (Bob, 2026-12-19 03:0xZ; corrected 2026-12-25)

⚠ **CORRECTED 2026-12-25 (Bob, to Hardy): the TAP board was on TimeHat on 12-19.** It was the V1 one-line board, unchanged
since London and FoB0, with no antenna-side pad. The comb tap is 1 kΩ + 15 pF by the 12-04 record; Bob cannot read the values
on the board until it is back at FoB0. So every figure below was taken through an **unpadded tap**, not a resistive injector.
The struck text is the 12-19 reading, kept because the requirement I-ISO-6 first rested on it.

~~Every figure below was taken through the **version-1.0 watermark injector path: 50 Ω resistive combiners and splitters**,
the design on TimeHat's tee and on MadHat's chain today. It is NOT the design of future builds.~~ **LonSky's injector is
tap-based**, it has worked well there, and Bob plans to continue the tap design in future clock builds; ~~a tap is expected to
couple the antenna back toward the comb and PPS sources much more weakly than a resistive combiner does, so the level and
delay dependence measured here should be far smaller on it. That expectation is untested [A]:~~ the per-board I-ISO-6 test
(a load, an open, a short and the site antenna, within 0.5 dB and 1 ns) is the measurement~~, and this page is the v1.0
baseline it is compared against~~. Name the injector in any claim drawn from this page.

*Why the struck expectation was wrong, for either injector [D, lumped model; Caleb, checked by the lead, 2026-12-25]:* a tap
does couple the antenna back toward the sources weakly, but that is the REVERSE direction (the drivers kept off the antenna,
I-ISO-1). This page measures the FORWARD direction, and there a tap is worse than a resistive star. A series 1 kΩ tap injects
nearly a current I, so the comb at the receiver is I × (Z_rx ∥ Z_ant), set directly by the antenna's impedance at the tap.
Relative to an open ANT port, with a 50 Ω receiver:
- a matched antenna gives −6 dB;
- a reactive ±j50 Ω gives −3 dB;
- a short at ANT takes the comb to −∞, against about −6 dB for a short on a star of three 16.7 Ω resistors.

The remedy is forward isolation: a fixed pad, or an isolating amplifier, between ANT and the tap. I-ISO-6, as amended
2026-12-25, sizes that pad at ≥ 15.4 dB for its TEST.

## What was measured, and what it is not

Each cold-start capture visits 30.048 MHz (Q anchors, comb and PPS proven), 105.5 MHz and 207 MHz (X excursions). For the
207 MHz excursion the record carries:

- the **comb family's power** over the band median at 207 MHz (a level, dB);
- **comb minus bridge**: the comb's own fine time at 207 MHz minus the time the Hermite bridge between the two bracketing
  30.048 MHz anchors predicts for the same sample (ns). ⚠ This is the comb's delay at 207 MHz **relative to its delay at
  30.048 MHz** through the same injector, tee and receiver. A load change that moved both tunes alike would not show; what
  shows is the differential, which is also what matters to a mark timed at 207 against anchors at 30. Its scatter over a 6 s
  excursion on one capture is about 5 ns (the Mini's rate transient entering the bridge), so single captures do not resolve
  shifts under 10 ns;
- the in-X fit rms (how well the comb edges fit inside the excursion) and the 40 kHz raster's score at the anchor tune
  (the whip's pickup; `2026-12-19-a-40khz-raster-at-fob0-and-the-proofs-rival-rule.md`).

The states are keyed by the records themselves (the 207 family level steps at each change), with Bob's reported times beside
them. Only PASS captures whose 207 fine time came from the comb at X enter the statistics.

## Results [M]

| state on the ANT port (tee's antenna side) | captures (records) | 207 family, dB | comb − bridge at 207, ns: mean ± sd (range) | in-X rms, ns | 40k raster score at 30 MHz, dB |
|---|---|---|---|---|---|
| indoor whip, 48 cm, after Bob's 20:41Z move | 20:45Z to 00:55Z, 42 of 50 | 33.1 | **−10.0 ± 4.8** (−23.8 to +1.3) | 1.8 | 24.5 |
| indoor whip cut to 34 cm (Bob 01:02Z; records 01:00 to 01:25Z) | 6 of 6 | 29.9 | **−10.1 ± 4.3** (−16.5 to −4.8) | 2.5 | 24.6 |
| indoor whip back at 48 cm (records 01:30, 01:35Z) | 2 of 2 | 34.0 | −14.5 (−18.6, −10.3) | 1.8 | 23.5 |
| roof VHF horizontal dipole alone (Bob 01:37Z; 01:40 to 01:50Z) | 3 of 3 | 21.3 | **−19.6 ± 1.0** (−20.7 to −18.7) | 6.6 | 2.6 (gone) |
| 01:55Z capture, straddles the next change | 1 | 24.7 | −46.2 (excluded: mixed) | 6.9 | 2.4 |
| whip + dipole through a Wilkinson (Bob 01:55:47Z; 02:00 to 02:25Z) | 4 of 6 | 22.7 | **−56.7 ± 7.9** (−63.7 to −47.9) | 5.9 | 24.9 (back) |
| roof dipole alone again (Bob 02:28Z; 02:30 to 02:40Z) | 3 of 3 | 21.6 | **−25.3 ± 4.4** (−29.2 to −20.5) | 6.1 | 2.3 (gone) |
| both dipole-alone eras together | 6 | 21.5 | **−22.5 ± 4.3** | 6.4 | 2.5 |

Before 20:41Z (the whip in its earlier position, 16:35 to 20:35Z) the family read 25.9 dB and comb minus bridge −10.8 ± 6.2
over 15 PASS captures: the 20:41Z move raised the comb at 207 by 7 dB and left its delay where it was.

## Reading it [D]

- **Level.** The antenna is the comb's load at the tee. Across the night the comb family at 207 MHz spanned **25.9 to 34.0 dB
  with a whip and 21.3 dB with the resonant dipole**: 12.7 dB of comb level from the ANT port alone, against I-ISO-6's 0.5 dB.
  Survey's split of the raw gives the dipole's absolute effect as −9.4 dB with the median up 2.1.
- **Delay.** Cutting the whip from 48 to 34 cm changed the level 4 dB and the differential delay not at all (−10.1 against
  −10.0, scatter 4 to 5 ns). The dipole alone moved it **about 12 ns** (−22.5 ± 4.3 over six captures in two eras, −19.6 ± 1.0
  and −25.3 ± 4.4, against the whip era's −10.0 ± 4.8 over 42: standard errors 1.8 and 0.7 ns, so 12 ± 2 ns). The
  whip-plus-dipole Wilkinson moved it **about 47 ns** (−56.7 ± 7.9), with the level only 1.4 dB above dipole-alone and the
  in-X fit still good (rms 6 ns): the comb's EDGE at 207 arrived 47 ns differently relative to its edge at 30 MHz, which a
  ~~resistive~~ split feeding two mismatched antennas does by echo (the split here is the Wilkinson; corrected 2026-12-25.
  The hive has measured ±15 ns of ripple through resistive splits before: `sma-joints-pad-not-torque`). So the requirement's
  1 ns is exceeded by one to two orders of magnitude by ordinary antenna changes on ~~the v1.0 resistive injector~~ this
  unpadded tap (corrected 2026-12-25), and a band-delay calibration keyed on gains alone (the Mini's −3.9 ns at 207) is
  not a calibration of the comb's delay unless the antenna state is a key too. Until the injector isolates the ANT port in
  the forward direction (a tap alone does not; see *Which injector this is about*), record the antenna with every capture
  and re-key.
- **The in-X fit rms tripled on the dipole** (1.8 to 6 to 7 ns) while the family fell 12 dB: the fine time at 207 is noisier
  on the resonant load, still far inside the 50 ns gate, and the marks kept coming from the comb at X.
- **What does not change.** The anchors at 30.048 MHz proved the comb at 29.1 to 30.3 dB in every state, and the marks at 207
  kept coming from the comb at X; the solver's verdicts did not depend on the antenna. The 40 kHz raster followed the whip
  exactly (24 to 25 dB with it, 2.4 to 2.7 without), the cleanest statement that it is whip pickup.

## Against the current-injection model [D] (added 2026-12-25)

- **It fits in direction and size, and it is not a fit.** The model has one free complex unknown per state, Γ_ant at the
  tap, and no antenna's impedance was measured that night. So the levels cannot test 25 Ω × (1 + Γ_ant) quantitatively:
  some passive antenna reaches any level at or below the open-ANT level.
- **The model's distinctive prediction: the level term does not depend on the feed's length, and the delay term grows with it.**
  - For one echo the delay excursion is at most about g·T_rt/(1 − g), where g is the reflection's magnitude at the tap and
    T_rt the round trip to the mismatch.
  - **The whip:** on the tee directly [A], so T_rt is a few ns. Its states moved the family 3 to 8 dB and the delay not at
    all: −10.8 ns before 20:41Z, −10.0 after, −10.1 cut to 34 cm (and −14.5 in the two captures back at 48 cm).
  - **The roof dipole:** at the end of a feed whose length is not in the record. It moved the absolute line −9.4 dB
    (Survey's split) and the delay 12 ± 2 ns.
  - **Whip plus dipole through the Wilkinson:** 47 ns.
  - **What the delays need:** for a round trip of 100 to 200 ns (about 10 to 20 m of coax at v = 0.66), 12 ns needs g of at
    least about 0.06 to 0.11 and 47 ns about 0.19 to 0.32. Both are plausible for a tap with no pad, behind the feed's own
    loss. The measured shift is a differential at one frequency (207 against 30.048 MHz), so these are lower bounds, not values.
- **⚠ The level column is a contrast.** "207 family, dB" is line over the band median, so it also moves with the noise the
  antenna brings: the dipole raised the median 2.1 dB. Only Survey's split (line −9.4 dB, dipole against whip) is an absolute
  move of the line.
- **What would test it,** all at the ANT SMA on the tap board, reading the line's ABSOLUTE level:
  - a 50 Ω load reads 6 dB below an open;
  - a short nulls the comb, down to the board's own parasitics;
  - no passive load raises the line above its open-ANT level;
  - with the antenna fixed, the delay shift grows with the feed's length while the level shift does not.

  That is I-ISO-6's TEST plus an S11 of each antenna at the ANT port.

## Files

Records: TimeHat's SD spool, read-only copies under `/exp/caleb/timehat-records/` on gt. The per-era tabulation is the
script in this page's commit message; the state times are Bob's as relayed by the lead, the era boundaries the records'.
