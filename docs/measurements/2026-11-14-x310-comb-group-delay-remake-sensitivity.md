# Comb group delay on the X310 at 30–50 MHz: re-making an SMA joint moves it by up to 6.5 ns, and a torque wrench does not help

**MEASURED** 2026-11-14 23:56Z to 2026-11-15 02:03Z, FoB0, X310 on MadHat. Written by the lead; Bob did the bench work;
the tool and the first test plan are Caleb's (`tools/rxdispersion.py`, branch `feature/rxdispersion-daemon-mode`,
versions aaec6d6 and a473fd0). Saved outputs: gt `~/bbg-archive/calibration-paper-sources/group-delay-20261114/`.
No raw capture was kept: the tool had no raw-save switch that night.

This page records what was measured and what was withdrawn. It does **not** establish a cause. The follow-up session
(plan: the calibration paper's bench plan for that weekend, Session A2; kept with the paper, not in this repository) is designed to.

> ⚠ **Added 2026-11-22 (the lead; found by Caleb at Bob's prompting): every WBX tune on this page is BELOW or AT the edge
> of the board's published range.** The UHD manual gives the WBX series as "Frequency Range: 50 MHz to 2.2 GHz"
> (<https://files.ettus.com/manual/page_dboards.html>, read 2026-11-22). Our unit's driver reports 25 to 2200 MHz and
> tuned to these frequencies without complaint or DSP offset, so nothing flagged it. The measurements stand as taken, but
> the WBX's response at 30–50 MHz here (the remake sensitivity, the 7 ns swing across 10 MHz) describes this board
> **outside its specified band** and must not be read as the response of "a tuner front end" in general. The same holds for
> the 11-16 WBX group-delay runs at 30–52 MHz (T3, T3b; data in gt `~/bbg-archive/calibration-paper-sources/group-delay-20261116/`).
> The BasicRX results are unaffected: that board has no tuner. In-band WBX fine time (150 and 500 MHz) is on the
> [2026-11-22 page](2026-11-22-watermark-against-x310-hardware-timestamps-direct-feed.md).

## Why

Caleb's session A repeated the 2026-09-22 comb group-delay measurement
([page](2026-09-22-rx-group-delay-vs-frequency.md)) for the calibration paper. Between two wirings of the same cable
the 50 MHz reading moved by 2.5 ns, more than the scatter within a run. Bob asked for the cause before rewiring, and
then asked whether an SMA torque wrench makes a measurable difference, with repeats, not a single test.

## Setup

- **Source:** MadHat's watermark feed, moved off MadHat for the session. In Bob's words: the direct output of the
  watermark resistive combiner, fed by SDP0 (PPS) through a 3 dB pad and SDP1 (32 kHz) through 12 dB (10 dB + 2 dB,
  read from the pad markings). The PPS was present with the comb. Not in the path: the antenna combiner, the antenna
  feed, the divider to the dongles. The combiners are "0.5–4 GHz Wilkinson Divider" boards (open microstrip, no
  shield), used here far below their band.
- **Cable:** 50 cm from the watermark combiner to the receiver (Bob).
- **Receiver:** X310, GNSSDO+ reference (clock and time external, ref locked). BasicRX port A with port B terminated
  (run 1); then WBX-120 RX2 with 20 dB gain reduction (everything else). UHD reported the WBX's LO at each tune with
  no DSP offset. The horizontal VHF dipole stayed on WBX TX/RX except where stated; its feedline is 7–8 m (Bob).
- **Capture:** 12.5 MS/s, 1 s, three captures per tune unless stated. bbgld was LOCKED throughout and no pin was
  touched: SDP0 `2 0`, SDP1 `2 1` at the start and end of every run. Applied adj 29,520 to 29,760 ppb over the night.
- **Statistic:** the tool's within-capture split, `d_tau`: the comb-line delay of the upper half of the capture band
  minus the lower half (lever 5.5 MHz). An unknown capture start cancels in it. All values below are `d_tau` in ns.
- **Controls:** with the comb cable off and the input terminated, both front ends gave "too few comb lines above
  threshold" and no fit (00:04Z BasicRX, 00:26Z WBX RX2).

## The sequence on WBX RX2

Median of the captures at each tune; "rej" = captures the grid fit rejected; "–" = not measured.

| UTC | what was done since the previous row | 40 MHz | 45 MHz | 50 MHz |
|---|---|---|---|---|
| 00:20 | comb cabled to RX2 (first wiring), hand-tight | −3.8 | +3.1 (2 of 3 rej) | +0.4 |
| 00:29 | comb cable removed for the control and re-attached | −4.3 | +0.5 (7 of 8 rej) | +2.9 |
| 00:39 | nothing | −3.6 | all 3 rej | +2.8 |
| 00:41 | dipole off TX/RX, TX/RX terminated | −4.6 | +3.5 (1 rej) | −4.9 |
| 00:44 | dipole back on TX/RX | −5.0 | +6.8 | −3.1 |
| 00:46 | a terminator put back on a CM-3424 output (not in this path) | −5.1 | +5.9 | −3.0 |
| 00:50 | RX2 joint unscrewed and re-made by hand | – | all 3 rej | +1.8 |
| 00:52 | RX2 re-made by hand | – | +0.8 (1 rej) | +2.7 |
| 00:54 | RX2 re-made by hand | – | +1.3 | +2.0 |
| 00:57 | RX2 torqued at 0.89 N·m (the wrench as supplied; see below) | – | +3.2 | −0.6 |
| 01:26 | hand (H1) | −2.9 | +0.3 | +2.2 |
| 01:29 | torqued at 0.56 N·m (T1) | −3.4 | −0.4 (1 rej) | +1.6 |
| 01:31 | hand (H2) | −2.9 | +0.9 | +1.6 |
| 01:32 | torqued (T2) | −4.0 | all 3 rej | +2.4 |
| 01:34 | hand (H3) | −3.7 | all 3 rej | +1.6 |
| 01:36 | torqued (T3) | −4.1 | all 3 rej | +1.8 |
| 01:38 | hand (H4) | −3.8 | all 3 rej | −4.7 |
| 01:40 | torqued (T4) | −5.2 | +4.6 | −4.6 |
| 01:43 | nothing, for 2 min (15 captures at 50 MHz) | −4.3 | +4.9 (1 of 6 rej) | −4.6 |
| 01:46 | comb cable gently re-routed, no connector touched | −4.9 | +4.8 | −4.2 |
| 01:52 | the far-end joint (at the combiner board) checked by hand; found snug | −4.6 | +4.5 | −2.6 |
| 01:56 | a 6 dB attenuator fitted at RX2, hand-tight | −4.2 | +3.4 | −2.2 |
| 01:58 | cable-to-attenuator joint re-made by hand | −3.8 | +3.6 | −3.0 |
| 02:00 | re-made by hand | −4.2 | +3.2 | −2.9 |
| 02:02 | re-made by hand | −4.2 | +3.1 | −2.3 |

The BasicRX run before these (port A, unpadded, 23:56Z) read +0.5, −0.4, +0.4, +1.5 and −3.2 ns at 30, 35, 40, 45
and 50 MHz, with the three 50 MHz captures spread from −0.2 to −5.5 ns.

## The torque wrench

- Bob's wrench is marked "SMA-8 … 1 N·m". **Measured by him:** it breaks over at 1 lb 5 oz on a 15.3 cm arm, which is
  0.89 N·m. That is the stainless-steel SMA value. His connectors are gold-plated, so brass, for which the usual
  figure is 0.56 N·m. He reset the wrench to break at 13.2 oz on the same arm (0.56 N·m) for the alternation.
- The usual guidance is about 0.56 N·m (5 in-lb) for brass SMA and about 0.9 N·m (8 in-lb) for stainless, and that a
  torque wrench improves repeatability
  ([Taoglas torque guide](https://www.taoglas.com/assets/application-notes/SMA_Connector_Torque_Guide_(APN-25-8-001).pdf),
  [NI connector care](https://www.ni.com/en/support/documentation/supplemental/15/rf-connector-care-with-ni-test-equipment.html)).
  The published size of connector phase non-repeatability is far below what is seen here: a vendor glossary quotes
  3–5° per re-mate at 18 GHz, which is under 1 ps of delay, against nanoseconds here. That figure was not checked
  against an independent source.
- PCB-mounted connectors were not torqued, and should not be.

## What the data show

1. **Hand-tight against 0.56 N·m: no difference (MEASURED, four re-makes each).** 50 MHz medians: hand +2.2, +1.6,
   +1.6, −4.7; torqued +1.6, +2.4, +1.8, −4.6. 40 MHz: hand −2.9, −2.9, −3.7, −3.8; torqued −3.4, −4.0, −4.1, −5.2.
   The two groups have the same centre and the same spread, and each contains one large jump.
2. **The unpadded reading is not repeatable across re-makes (MEASURED).** Of 13 re-makes of the RX2 joint without the
   attenuator, 5 moved the 50 MHz median by more than 2 ns (2.5, 4.8, 2.6, 2.8 and 6.5 ns) and 8 left it within about
   1 ns. The largest jump (+1.8 to −4.7 ns, 6.5 ns) happened on an ordinary hand re-make and persisted through the next,
   torqued, one. So the rewire spread first reported for this session (2.5 ns) understates it.
3. **With nothing touched, it holds (MEASURED, 2 min).** 15 captures at 50 MHz stayed between −3.6 and −5.3 ns.
   Re-routing the cable did nothing. After the far-end joint was handled, 50 MHz read −2.6 against −4.2 ns: 1.6 ns,
   one trial, not distinguishable from the re-make and capture scatter.
4. **The 45 MHz fit fails often, and not for lack of signal (MEASURED).** In every rejected capture that printed
   diagnostics, all 78 windows were over threshold at a median 56 dB, and the grid fit left 0 or 1 line, at a
   constant residual of 243.2–243.3 Hz. The BasicRX fitted 45 MHz every time. Unpadded on the WBX, 31 of 71
   captures at 45 MHz were rejected: 26 of 41 in configurations where 50 MHz read positive, 5 of 30 where it read
   negative.
5. **The readings are not flat across tunes.** In the last four rows the three tunes read −4.1, +3.3 and −2.6 ns, a
   7 ns swing across 10 MHz. "Flat to about 2 ns" is withdrawn for the WBX at 40–50 MHz (Caleb).
6. **A first-capture effect at 50 MHz (hypothesis; Caleb, from 4 points).** With the attenuator, the first 50 MHz
   capture after the retune from 40 MHz read −0.8, −0.9, −0.9 and −2.1 ns against about −3.0 for the others.
   Against it (Caleb, from the unpadded files): over 19 unpadded runs the first 50 MHz capture minus the mean of the
   rest has median −0.3 ns, range −1.3 to +0.7. Those retunes were from 45 MHz, not 40, so the hypothesis is weakened,
   not removed.

## The 6 dB attenuator: suggestive, not shown

With the attenuator at RX2, four fittings (the first plus three re-makes) agreed to 0.4, 0.5 and 0.8 ns at 40, 45 and
50 MHz, and none of the 12 captures at 45 MHz was rejected.

Fitting it did not change the readings: 01:52Z read −4.6 / +4.5 / −2.6 ns and 01:56Z, with the attenuator in,
−4.2 / +3.4 / −2.2 ns. Fitting it was itself a re-make of that joint. Any reading in which the attenuator changes what
the WBX sees has to accommodate the response staying where it was.

⚠ **This does not yet show that the attenuator cures the re-make sensitivity.** An earlier version of this result,
given to Bob and Caleb during the session, said it did. The check: without the attenuator, 8 of 13 re-makes also left
the reading within about 1 ns, including two runs of three in a row (00:50–00:54Z and 01:26–01:36Z). If a re-make moves
the reading with probability 5/13, three in a row without a move has probability (8/13)³ = 0.23. Three quiet re-makes
with the attenuator are what chance alone gives about one time in four. That figure treats re-makes as independent,
which they probably are not: the readings look like two states, and quiet runs cluster. If moves cluster, three quiet
re-makes in a row are less surprising still; the 0.23 is illustrative and the conclusion does not depend on it. The attenuator result needs 12 or more
re-makes to mean anything (15 quiet ones would have probability under 0.1 % at that rate). The absence of 45 MHz
rejects (0 of 12) is no stronger: the unpadded configurations in which 50 MHz read negative, as it did with the
attenuator, rejected only 5 of 30.

## What was withdrawn, and what is open

- **Withdrawn: a mismatch echo on the comb cable.** The lead proposed it during the session. A 50 cm cable has a round
  trip of about 5 ns, so its ripple period is about 200 MHz. It cannot change sign between tunes 5 MHz apart, and across
  a 5.5 MHz lever it moves `d_tau` by at most about 0.17 of the ripple's amplitude, so under 1 ns even with total
  reflection at both ends (DERIVED; checked by Caleb).
- **Withdrawn: the dipole on TX/RX as the cause of the first jump.** The reading did not return when the dipole did,
  and the same jump later happened with TX/RX untouched. That leaves the 00:41Z row (50 MHz moved 7.7 ns with no RX2
  re-make) without a tested explanation; TX/RX is the adjacent connector, and handling it may have disturbed the RX2
  joint.
- **Open, with the test that separates them (Session A2):**

  | reading | 6 dB → 12 dB at RX2 | dipole off, TX/RX terminated | BasicRX |
  |---|---|---|---|
  | the WBX's response below 50 MHz depends on the source impedance it sees | unchanged | no effect | – |
  | a second comb path with a long delay (the 7–8 m feedline gives a 25–37 MHz period) | grows about 2× | shrinks or vanishes | – |
  | an additive signal inside the WBX near the comb lines | grows about 2× | no effect | absent |

- **September's result.** The 30–65 ns of variation across 8.75 MHz on 2026-09-22 went through two of these combiner
  boards and unpadded joints. It is not distinguishable, on present evidence, from an effect of the kind seen here.
  Its location ("the shared path") stands; its size as a property of that path is in doubt until the padded repeat.

## Side finding: bbgld's watermark proof with the feed unplugged

While the watermark feed was off MadHat's antenna combiner (about 23:55Z to 02:07Z), bbgld's 5-minute watermark proof
on rtl-NANO1 kept running. Connected, it read comb +32 to +37 dB at 162.55 MHz and +36 to +40 dB at 300 MHz. Unplugged:
the 300 MHz check read OK every time (+12 to +27 dB, 26 runs); the 162.55 MHz check failed 12 of 26 (+3.1 to +7.8 dB)
and passed 14 (+8.7 to +16.2 dB). So the comb still reaches NANO1 without its cable, 17–25 dB down, and the proof as
built catches a disconnected feed about half the time. Bob's decision (2026-11-15): leave the proof as it is for the
present research hardware. The requirement that follows for our own boards is in the injector notes (shield the
watermark network; a disconnected injector must read no comb, to a stated bound).

## Limits

- One cable, one receiver input, 30–50 MHz, where both the combiner board and the WBX are outside their rated range.
- Three captures per tune, medians reported; `d_tau` is a half-band difference, not a group delay.
- Bob's cable and feedline lengths are estimates; the pad values are as marked (he recalls the batch checking to
  tenths of a dB).
- No raw captures exist for this session.
