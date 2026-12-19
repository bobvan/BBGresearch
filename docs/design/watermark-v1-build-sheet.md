# Watermark V1: build sheet for the three-line London board

*Hardy, 2026-12-04, for Bob at the bench. One page to build from. The reasoning, the measurements and the history are in
`watermark-v1-passive-board.md` (revision 3 governs); this sheet only says what to build. **Values are PROVISIONAL until
today's test of the VHF values on the one-line board passes** (Caleb's registration); if it changes a value, this sheet
changes with it. *12-04, Caleb's UHF work on the one-line board: no value changes; the 1 kΩ comb tap is strong enough at
UHF (the comb's dominant line about 40 dB over the folded floor at 611 MHz through about 10 dB of dividers that a London
line will not have).* Confidence: values [D], not yet measured on this board.*

## What it is

Two 3.3 V square waves from LonSky's network card (PPS on SDP0, 32 kHz comb on SDP3) are added to three antenna lines
through high-value taps. Each antenna line passes straight through an SMA tee; the tee's branch plugs into this board.
The board never sits in the antenna path. A fourth output feeds the PPS alone, as a small current, to two turns on the
LF rod.

**TESTED 2026-12-04 20:25Z, the VHF/UHF values PASS (Caleb, on the one-line board, LonSky's card under discipline, R2
receiver, tee's antenna side on a 50 Ω load):** comb tap 1 kΩ + 15 pF and PPS tap 560 Ω + 33 pF give the comb's dominant
line 43.8 dB over the folded floor at 30.5 MHz, 38.9 at 91 MHz and 42.7 at 611 MHz, against 42.7 and 39.1 with the
100 nF blocks an hour earlier: **no loss within about 1 dB**, as a ~10 MHz corner predicts. ~~The PPS at 30.5 MHz is found
(`pps_sigma` 70; about 6 with no pulse).~~ *CORRECTED 2026-12-05 (Caleb): `pps_sigma` without an off arm is NOT evidence of the PPS.* It folds at the half-second, which holds exactly 32,000 comb edges, so the comb alone gives a large value (223 to 1092 at 91–611 MHz on J2). The PPS at 30.5 MHz IS shown, by a slot test at 03:26Z on J2 direct into the R2: the largest of the 32,000 comb-edge slots +7.2 dB over the median slot, the next +0.8 dB (`pps_slot.py`, new, not yet validated on a constructed case). **The PPS capacitor is 33 pF, not 27 pF** (no 27 in the assortment): corner about
8 MHz, group delay at 30 MHz about 1.3–1.4 ns [D]. NOT measured: the corners themselves (the R2 does not tune below
24 MHz) and the PPS tap's delay. The **MF values are untested.**
*Added 20:43Z: the COMB tap's corner is now MEASURED on the RSPduo: **9 ± 1 MHz** with one 15 pF (planned 10.3), so the
board adds at most a few pF of stray. The PPS tap's corner is still calculated only.
`docs/measurements/2026-12-04-v1-one-line-board-vhf-uhf-values-and-comb-corner.md`.*

## Schematic

```
 FROM LONSKY'S CARD (short wires to a terminal block; record their lengths)

   SDP0 (PPS) ──●──────────────────────────────────────────────  PPS BUS
                ├──────────────────────────► to the GNSS receiver's EXTINT (plain wire, from HERE, the pin side)
                └──[ R7 10 kΩ ]────────────► LF feed: twisted pair, ITS OWN CABLE ──► two turns on the rod
   SDP3 (comb) ─────────────────────────────────────────────────  COMB BUS
   GND ─────────●──────────────────────────► LF pair return, EXTINT return, and all three SMA shells

 ONE TAP PAIR PER LINE (three times: J1 MF, J2 VHF, J3 UHF)

   COMB BUS ──┤├───[ R ]───┐
              Cc    Rc     │   short trace, 5–10 mm
                           ●─────────────────────────(o)  J  edge SMA, female ── tee BRANCH
   PPS BUS ───┤├───[ R ]───┘
              Cp    Rp

 EACH ANTENNA LINE (off the board)

   antenna ───────[ tee through ]─────── receiver
                        │ branch
                        J
```

Order along each tap is **bus → capacitor → resistor → SMA**: the resistor is nearest the connector (it isolates the
line from everything behind it), the capacitor on the source side.

## Values

| line | connector | receiver in London | comb tap (Rc + Cc) | PPS tap (Rp + Cp) |
|---|---|---|---|---|
| **MF** | J1 | Blog V3, direct sampling, with a pad ahead of it | R1 **4.7 kΩ** + C1 **1.0 nF** | R2 **560 Ω** + C2 **4.7 nF** |
| **VHF** | J2 | dongle, tuner mode: FM, DAB, airband | R3 **1 kΩ** + C3 **15 pF** | R4 **560 Ω** + C4 **33 pF** |
| **UHF** | J3 | RSPduo, 50 Ω port: DVB-T | R5 **1 kΩ** + C5 **15 pF** | R6 **560 Ω** + C6 **33 pF** |
| **LF** | twisted pair | RSPduo Hi-Z, on the rod | none | R7 **10 kΩ**, no capacitor |

- **Capacitors: C0G (NP0), 5 % or better, 0805 or larger, or leaded.** Acceptable substitutes if the exact value is not
  in the drawer: 15 pF → 12 to 18 pF; 33 pF → 22 to 33 pF (Bob's assortment: 15, 22, 33, 47, 68 pF); 1.0 nF as is; 5.6 nF → 4.7 to 6.8 nF. **Write the fitted
  value of every part on the board and in the record**: the timing correction is computed from them.
- **Resistors: 1 %, 0805 or larger, or leaded.**
- **No jumpers on this board.** (The one-line test board keeps its bypass jumpers; this one does not need them.)
- **R7 is 10 kΩ, DECIDED 2026-12-05 (Bob): the value that was MEASURED**, not the 12 kΩ first calculated. On the FoB0
  rod from the lab amplifier's 3.3 V PPS it is linear by a 10 dB step by day (+9.3 dB for 10.1, 12-04) and by night
  (−8.9 / +10.1 dB, 12-05, Survey), and sits about 3.7 dB above 12-02's 50 dB-pad point.
- **LF step resistors to carry, from Bob's drawer (22, 47, 100 kΩ):** **47 kΩ ∥ 100 kΩ = 32 kΩ** is the tested 10 dB
  step down (the linearity check: the PPS edge must fall about 10 dB); 22 kΩ is −6.8 dB. Going up is UNTESTED: 4.7 kΩ
  would be +6.6 dB, to be used only after a step from it has been shown to scale; never lower.
- **Two differences in London, both to expect:** (1) the source is LonSky's SDP0, whose PPS is a **500 ms pulse**, so the
  two edges are **500 ms apart, not 5 ms** as from the lab amplifier: any scorer that looks for a pair 5.00 ms apart must
  be told. (2) The rods are different (20 mm, 5–20 cm), so the level at the same current will differ: run the 32 kΩ step
  there before trusting an edge time.
  (The step figures here are plain resistor ratios from 10 kΩ: 32 kΩ −10.1 dB, 22 kΩ −6.8 dB, 4.7 kΩ +6.6 dB; *corrected
  12-05, Caleb: 22 kΩ and 4.7 kΩ were first written −6.4 and +6.3.*)
- **Which edge is the second? (Survey, 12-05.)** With the edges exactly 500 ms apart, spacing no longer says which is the
  rising, on-time one, and the i210 cannot make an asymmetric pulse (the igb driver refuses any duty but 50 %). Working
  method: **the host clock picks the edge** (LonSky under NTS is good to far better than 250 ms). Its check: **polarity**:
  the rising and falling edges give impulses of opposite sign in the rod. So **mark the drive pair's two ends, record
  which wire is on the PPS side and the sense of the two turns, and never reverse the pair**: a reversed pair is a silent
  500 ms error. Calibrate "which sign is rising" once on site against the host clock; do not derive it (it also depends
  on the rod's own winding and the receiver's polarity). And because the two edges are of opposite sign, **a scorer that
  folds at the half-second must fold their magnitudes, or they cancel** (Caleb).

*MF capacitors, 2026-12-05 (Bob's drawer: 1, 1.5, 2.2, 3.3, 4.7, 6.8, 10 nF):* **C1 = 1.0 nF, C2 = one 4.7 nF** (not 5.6:
a single part beats 4.7 ∥ 1.0, one joint fewer and a known value). Corners [D]: comb 47 kHz (3.3 kΩ + 1.0 nF), PPS
55 kHz (560 Ω + 4.7 nF); the PPS corner only shapes the coarse-time spike (decay about 2.9 µs), so its exact value does
not matter. **The 1.0 nF is the one whose value enters the timing correction** (about 15 ns at 693 kHz, 3.5 ns at
1458 kHz): if it is C0G, ±5 % is ±0.8 ns at 693 kHz; if it is X7R (common at this size), allow ±15 %, about ±2.3 ns at
693 kHz and ±0.5 ns at 1458 kHz, and say which it is in the record. These MF values are untested.
**DECIDED 2026-12-05 (Bob): no C0G in the drawer; the assortment is generic multilayer ceramic, dielectric unmarked, and
we live with it.** So on this board: treat the nF parts (C1 1.0 nF, C2 4.7 nF) as **X7R-class: ±15 %, and not constant**
(value moves with temperature and with the voltage across it; Caleb). The MF comb's timing correction is therefore
**approximate: about 15 ± 2.3 ns at 693 kHz, 3.5 ± 0.5 ns at 1458 kHz**, small against the MF arm's own precision (tens
of ns) and the 20 ns goal. The pF parts (15 and 33 pF) are of unmarked dielectric too; at those values multilayer
ceramics are usually class 1 (C0G) [A, not verified], and Caleb's measured corner on the one-line board (9 ± 1 MHz
against 10.1 predicted) bounds them at room temperature. Their timing terms are 0.2 ns or less in the VHF and UHF bands,
so their tolerance does not matter there.

*MF comb resistor, 2026-12-05 (Bob has no 3.3 kΩ; drawer: 1, 2, 2.2, 4.7, 5.6 kΩ …):* **R1 = one 4.7 kΩ**, a single part
rather than 2.2 k + 1 k in series. [D], with R_total ≈ 4.7 kΩ + 55 Ω: comb level −13.1 dB against a 1 kΩ tap (3.3 kΩ
was −10.0 dB); corner with 1.0 nF 33 kHz (was 47); comb group delay about **11.1 ns at 693 kHz, 6.4 at 909, 4.5 at
1089, 2.5 at 1458 kHz**, and with the unmarked 1.0 nF taken as ±15 %: ±1.7 ns at 693 kHz. This supersedes the 15 ns
figures in the notes above. It errs toward headroom for a direct-sampling dongle; **if the comb proves too weak at MF,
solder a second 4.7 kΩ across R1** (2.35 kΩ: +6 dB) and record it. That alone moves the corner to 66 kHz and the comb's group delay to about 21.7 ns at 693 kHz (12.7 at 909, 4.9 at 1458); **to keep the corner and the delay where they were, also change C1 to 2.2 nF** (30 kHz; about 10 ns at 693 kHz, 5.8 at 909, 2.3 at 1458). Either is usable if the fitted values are recorded; the second keeps the correction, and its uncertainty, small. **Preferred way to do it (Bob, 12-05: bridging is far easier than desoldering): bridge a second 1.0 nF across C1 as well, making 2.0 nF.** Doubling both parts leaves the RC product, and so the corner and the correction, almost exactly where the first build had them: 33.1 kHz; 10.9 / 6.4 / 4.4 / 2.5 ns at 693 / 909 / 1089 / 1458 kHz (first build: 11.1 / 6.4 / 4.5 / 2.5). So the contingency is: **a second 4.7 kΩ across R1 and a second 1.0 nF across C1**, +5.9 dB of comb, the timing correction unchanged. Both first parts must be known good (shown passing the comb) before anything is bridged across them. Untested, like the rest of the MF line.

*The EXTINT wire stays as it is, no series resistor (Bob and Caleb, 12-05):* no net benefit was found in improving the
PPS at 75 MHz, so that work is dropped; coarse time uses the 30 MHz tune, which the wire does not affect.

## Parts

| qty | part |
|---|---|
| 3 | SMA female, board-edge, with ground legs on both faces of the board |
| 3 | SMA tee (female–male–female or as the cables need), plus one spare |
| 1 | 4.7 kΩ; 2 × 1 kΩ; 3 × 560 Ω; 1 × 10 kΩ (and spares of each) |
| 1 | 1.0 nF; 1 × 4.7 nF; 2 × 15 pF; 2 × 33 pF (C0G for the pF parts; the nF parts as available, dielectric recorded) |
| 1 | terminal block or header, 3-way, for SDP0, SDP3 and GND from the card |
| 1 | 2-way terminal for the LF twisted pair; 2-way for the EXTINT wire and its return |
| — | perfboard; twisted pair for the LF feed in its own jacket; insulated wire for the rod's two turns |

## Build rules (each one comes from something that went wrong this week)

1. **Keep the parts off the connector.** Run a short trace or wire, 5 to 10 mm, from each SMA's center pin to the point
   where its two resistors meet. Nothing is soldered directly onto the SMA's center pin except that trace.
2. **Solder every SMA's ground legs on both faces.** Tightening a cable must stress metal, not the parts' joints.
3. **Keep each tap compact and the three lines apart.** The two resistors of one line meet at one point; do not run one
   line's tap node alongside another's.
4. **One ground.** All three SMA shells, the card's GND wire, the LF pair's return and the EXTINT return join on the
   board.
5. **The LF feed goes in its own cable**, routed away from the rod's output lead to the receiver. In a shared jacket the
   PPS crossed straight into the receiver's lead (measured 12-04).
6. **The EXTINT wire leaves from the PPS input terminal**, ahead of every resistor and capacitor.
7. **Wires from the card: as short as the box allows**, and written down (length of each).
8. **Label J1 MF, J2 VHF, J3 UHF** on the board. A line on the wrong connector gets the wrong filter.
9. **Never connect a pad or a 50 Ω load directly to SDP0 or SDP3.** The taps are the pins' only loads. And **nothing
   DC-coupled on the COMB bus at all**: the LF feed and the EXTINT wire hang on the PPS bus only (good practice: rated pin current, and
   the 12-03 overload result. *Corrected 12-04: an earlier version said the pin's DC load was the suspect for the comb's
   even/odd split; Caleb's jumper test cleared it, and that split was the 8 ns tick at a frequency adjustment of exactly zero.*)
   Keep it so.

## Checks before it goes in the box

**After soldering each small capacitor, show the comb (or the PPS) through it before moving on** (Caleb, 12-04). A meter
cannot check a 15 pF part: every reading is "open". On the one-line board the first 15 pF fitted passed nothing (comb
25 dB down; lost at the capacitor on Bob's scope) and a second bridged across it restored the signal; whether the part or
its joint was open was not separated. Never leave a doubtful part in place under a good one: the fitted value is then
unknown (15 or 30 pF), and the timing correction is computed from it.

With the board unpowered and nothing plugged in, on a meter:

| measure | expect |
|---|---|
| each resistor, across its own leads | its value (the capacitor in series blocks every other path) |
| each SMA center pin to GND | open |
| each SMA center pin to the PPS bus, and to the comb bus | open (through a capacitor) |
| PPS bus to comb bus; each bus to GND | open |
| PPS bus to the far end of the LF pair's signal wire | 10 kΩ |
| SMA shell to SMA shell to GND terminal | under 1 Ω |

Then powered, with LonSky's PPS and comb established (after any clock step), each line on its tee with a 50 Ω load on
the antenna side:

| check | how | expect |
|---|---|---|
| J2 and J3, comb | tinySA through 20 dB on the tee's receiver side | comb lines present near 100 MHz; about 20 dB weaker at 1 MHz than a line without the capacitor (the high-pass). **Look for a line within about 10 kHz of n × 32 kHz, or use the 32 kHz fold, not the exact nominal position:** at VHF and UHF the strongest line is a sideband displaced by a few kHz (Caleb) |
| J2 and J3, PPS | a receiver on the line tuned to 30 MHz (the coarse-time tune); **the slot test, or an on/off toggle of SDP0, never `pps_sigma` alone** | ONE comb-edge slot per half-second standing several dB above all the others (J2, 12-05: +7.2 dB against +0.8) |
| line-to-line isolation, once | a strong signal into one line (a generator on J2's tee), read on J3's line | 55 dB or more down (about 63 dB predicted: tap → bus held by the pin's ~30 Ω → tap). London's MF line will carry AM stations of hundreds of kW |
| J1 | a dongle in direct sampling, or the tinySA | comb lines present at 1 MHz |
| LF | RSPduo Hi-Z on the rod | the PPS pair, 5 ms apart with today's lab source, at about the 12-04 level; no dip after the edge |
| after tightening any connector | re-read that line's level | unchanged, and the background not raised (an intermittent contact looks like noise, not like a dead line) |
| one cold start of LonSky with the board attached | power off, power on | the card appears; nothing on the board prevents it |

## What to record with the board

Fitted value of every part; wire lengths from the card; which receiver and antenna is on which connector; the tee and
pad on each line; the LF resistor in use; date built.

## Build record

### J2 (VHF) — built and PASSED, 2026-12-05 (Bob built; Caleb measured)

Fitted, per Bob: comb 1 kΩ + 15 pF, PPS 560 Ω + 33 pF. MEASURED on LonSky, card under discipline (about −19.2 ppm), pins
SDP0 `2 0` / SDP3 `2 1`, no clock step; chain unchanged throughout: J2 on the tee's branch, a 50 Ω load on the tee's
antenna side (Bob's statement), then a resistive two-way divider and a Wilkinson (about 10 dB) to the Airspy R2 (10 MS/s,
1.2 s) and the RSPduo. Comb = its dominant line over the folded floor on the R2; PPS = `require_signals.pps_sigma` on
3.3 s at 30.5 MHz (about 6 with no pulse; no off arm).

| reading | old one-line board, 02:43Z | J2 tacked, 02:55Z | J2 soldered permanently, 03:15Z |
|---|---|---|---|
| comb at 30.5 MHz | 42.7 dB | 46.8 dB | 46.7 dB |
| comb at 91 MHz | 36.9 dB | 40.4 dB | 40.3 dB |
| comb at 611 MHz (gains 10/10/10) | 36.8 dB | 41.7 dB | 47.1 dB |
| ~~PPS at 30.5 MHz, `pps_sigma`~~ (withdrawn as evidence of the PPS, see below) | ~~98~~ | ~~147~~ | ~~232~~ |

- Even harmonics against odd at 30.5 and 91 MHz: at the floor every time (−43 and −35 dB on J2).
- RSPduo line ladder, 0.7 to 32 MHz (about 500 odd lines), permanent against tacked: within 0.3 dB in every band except
  2 to 6 MHz, where the permanent joints read 1.0 to 1.3 dB lower. Against the old board's single-15 pF reading J2 is
  within 1.4 dB everywhere; corner near 11 MHz by that cross-board reference (rougher than the one-line board's 9 ± 1 MHz:
  J2 has no jumper to short).
- **Not explained, both in the favorable direction:** the 611 MHz line rose 5.4 dB from tacked to permanent while the
  R2's converter peak fell from 0.22 to 0.12, and ~~`pps_sigma` rose from 147 to 232~~ (that statistic follows the comb, so it restates the comb's rise). Lead dress at UHF is the candidate; not
  tested.
- **Not tested:** J2 feeding its London receiver directly (no dividers: about 10 dB hotter); J3; J1; the LF feed on this
  board.

- **The PPS on J2 (Caleb, 03:26–03:29Z, R2 directly on J2's tee, 3.3 s, slot test):** 30.5 MHz: shown (+7.2 dB, next slot
  +0.8, slot spread 0.6 dB). **91, 530 and 611 MHz: NOT resolved** (largest slot +0.7, +2.4, +2.0 dB with the second
  equal to it; bound: a PPS slot less than about 2 dB over a comb slot, in 3.3 s, on this chain). Conditions not fully
  known: the tee's antenna side changed from the 50 Ω load to the DB8e through the CM amplifier during those minutes. So
  **as built, coarse time still comes from the 30 MHz tune.** Why the PPS edge does not stand out at UHF is not known (the
  two edges adding with a varying RF phase, or less UHF content in the PPS edge); the honest test before lowering the PPS
  resistor is a toggle of SDP0 at 611 MHz.
- **J2 direct into the R2, no dividers, on the DB8e through the CM amplifier (Caleb):** ch33 field sync 1.6 ns per field
  at gains 10/10/10 and 1.2 ns at 12/12/12 (1.50 through the dividers that afternoon); comb 31 and 27 dB over the fold
  floor inside the channel; converter peak 0.65 and 0.70, the R2's front end limiting near 0.7. **So the 1 kΩ comb tap does
  not crowd out a strong station**; a weak one is untested. With the amplifier in place of the load the comb moved about
  +2 dB at 30.5 MHz, −5 at 91, −3 at 530, −2 at 611: the tap divides against whatever the line presents, and an
  amplifier's output is not 50 Ω (Bob).

- **CORRECTION 2026-12-05, the PPS at VHF (Caleb's scan, 03:36–03:43Z; R2 directly on J2's tee, the DB8e through the CM
  amplifier on the antenna side, gains 5/5/5, 3.3 s, slot test):** largest slot / second largest: 30.5 MHz +5.1 / +0.6 dB;
  40 MHz +6.4 / +1.1; 50 MHz +5.5 / +1.2; 60 MHz +6.1 / +1.3; **75 MHz +7.1 / +3.4**; 91 MHz +0.7 / +0.6 with the
  converter peak five times higher (0.173 against 0.03–0.05) and the slot spread collapsed to 0.15 dB. So **the PPS edge
  holds 5 to 7 dB over a comb edge from 30 to 75 MHz: there is no fade.** "Not resolved at 91 MHz" above was the FM
  broadcast band through an antenna burying every comb edge, **not** a lack of VHF content in the PPS edge; that negative
  needs its condition named. *My hypothesis of a capacitive load on SDP0 (a ~53 MHz low-pass) is WRONG:* nothing but
  the board is on the pin (Bob), and the scan shows no such roll-off. No resistor to add. UHF (611 MHz: +2.2 / +2.0 with
  the antenna on) is still open, pending an SDP0 toggle. **For London:** the VHF line's coarse time may not need 30 MHz
  at all, if a quiet tune near its working bands shows the PPS slot; 75 MHz does at FoB0.

### The EXTINT wire and J3 — 2026-12-05

- **SDP0 → the F9P's EXTINT (Bob, ~16:52Z):** tapped at the board's PPS input terminal, about 20 cm of wire, no series
  resistor. **Confirmed from the receiver (the lead, 16:53–16:55Z):** TIM-TM2 rising edges at +73 to +90 ns of the UTC
  second (12 samples, mean +75 ns, sd 8.7 ns), pulse 500.000 ms wide, i.e. LonSky's own SDP0 (the lab PPS on that input
  was 5.000 ms wide and read +57 ns, sd 2.4, on 12-03). **SDP0's PPS on this host is a 500 ms pulse**: anything assuming
  a short pulse must use the rising edge or be told 500 ms.
- **Its load on the PPS bus [D, not measured]:** 20 cm of single wire plus the input is some 15–25 pF, which on the pin's
  ~30 Ω is a corner near 200–350 MHz, and as an open stub it is a quarter wave near 300 MHz. So it should not touch the
  PPS at 30–100 MHz and may weaken it further at UHF, where it is not seen anyway. The check is Caleb's slot test on J2
  at 30.5 and 75 MHz against the night of 12-04/05 (+5 to +7 dB): if 75 MHz has dropped, fit about 100 Ω where the wire
  leaves the bus.
- **J3 (UHF) wired (Bob, ~16:52Z):** 1 kΩ + 15 pF comb, 560 Ω + 33 pF PPS.
- **J3 PASSED for the comb, and for the PPS at the coarse-time tune (Caleb, 16:53–17:00Z):** R2 directly on J3's tee,
  the DB8e through the CM amplifier on the antenna side (Bob), the EXTINT wire on the PPS terminal, LonSky's servo
  locked, no step, pins `2 0` / `2 1`.

  | | 30.5 MHz | 91 MHz | 611 MHz |
  |---|---|---|---|
  | comb on J3, dominant line over the folded floor | 54.9 dB (gains 5/5/5, converter peak 0.058) | 36.5 dB (5/5/5, peak 0.167, FM in band) | 49.2 dB (10/10/10, peak 0.336) |
  | J2 in the same arrangement, the night before | 54.4 dB | 34.7 dB | 46.9 dB |

  PPS by the slot test, 3.3 s, gains 5/5/5, largest / next slot: 30.5 MHz +5.6 / +0.8 dB; 40 MHz +4.4 / +1.3; 50 MHz
  +4.3 / +1.1; 60 MHz +5.5 / +1.2; 75 MHz +3.3 / +2.7, +3.4 / +2.2, +2.9 / +1.8 (three reads). Not measured on J3: its
  corner, and the PPS at UHF.
- **The EXTINT wire's effect is NOT yet known.** J3's 75 MHz PPS slot (about +3 dB) is lower than J2's single read the
  night before (+7.1 / +3.4), but that compares two lines, with the wire and J3's tap both added in between, and the J2
  read may have been a high draw. The test: wire lifted at the PPS terminal against wire on, on J3 as it stands, several
  reads each way. *My prediction above ("should not touch the PPS at 30–100 MHz") is a calculation, not a result.*

- **The EXTINT wire's effect, MEASURED (Caleb, A-B-A on J3 as it stands: R2 direct, DB8e via the CM amplifier, gains
  5/5/5, 3.3 s, slot test, largest slot over the median slot; servo locked, pins `2 0` / `2 1` throughout):**

  | 75 MHz | reads | mean |
  |---|---|---|
  | wire ON, 16:56–17:00Z | +3.3, +3.4, +2.9 dB | +3.2 dB |
  | wire LIFTED at the PPS terminal, 17:12–17:14Z | +5.3, +5.8, +6.7 dB | +5.9 dB |
  | wire BACK ON, 17:28–17:30Z | +3.5, +2.9, +3.9 dB | +3.4 dB |

  **The wire costs the PPS slot about 2.6 dB at 75 MHz**, it returns with the wire, and the arms do not overlap. At
  30.5 MHz (one read each: +5.6, +5.8, +5.1) there is no effect. Since the slot is the comb edge plus the PPS edge, that
  is roughly 4 dB off the PPS edge itself at 75 MHz [D, Caleb's random-phase model]. **My calculation above (15–25 pF,
  "should not touch the PPS at 30–100 MHz") was WRONG**: the F9P input's own capacitance, or the wire as a stub, adds; not
  separated.
- **Consequence:** coarse time at 30.5 MHz is untouched, so nothing is broken as built. A quiet-tune coarse time near VHF
  wants a **series resistor, 330–560 Ω, where the EXTINT wire leaves the PPS terminal**; its test is the same A-B at
  75 MHz (expect about +5.9 dB with the resistor in and the wire on) plus a TIM-TM2 read for the fixed shift it adds to
  EXTINT. Bob's call whether to fit it.

### J1 (MF) — built and PASSED its first test, 2026-12-05 (Bob built; Caleb measured, 21:28Z)

Fitted, per Bob: comb 4.7 kΩ + 1.0 nF, PPS 560 Ω + 4.7 nF. J1 on a tee, a 50 Ω load on the antenna side, the second
RSPduo's Tuner 2 (50 Ω port) directly on the receiver side, 8 MS/s, 1.2 s, IF gain reduction 59, LNA state 3 (converter
peak 0.10 and 0.07; at LNA state 0 the peak was 0.58 and 0.44, outside the 0.4 envelope, not used). LonSky's servo locked
on its own F9P (−3 ns, −19,205 ppb), pins `2 0` / `2 1`, established 21:20:22Z after the card's re-probe.

| band | 0.6–1.0 MHz | 1.0–1.7 MHz | 1.7–3 MHz | 3–5 MHz | 5–7.2 MHz |
|---|---|---|---|---|---|
| comb, odd lines, median over the local floor | 55.1 dB (10 lines) | 58.2 dB (22) | 56.7 dB (39) | 52.9 dB (61) | 46.0 dB (37) |

- Every one of 179 lines found, none under 15 dB. The lowest lines: 32 kHz 25 dB over the floor, 96 kHz 30, 160 kHz
  35, 224 kHz 38: weaker toward LF, but that slope includes the RSPduo's own response on this port, so it is **not** a
  corner measurement.
- **PPS, slot test at 4 MHz, 3.3 s: one slot +18.6 dB over the median slot, the next +1.3 dB.** Present, and the size
  fits the taps: a PPS edge through 615 Ω against a comb edge through 4,755 Ω is 17.8 dB [D].
- R2 on J1 with the DB8e via the CM amplifier (21:20:50Z): comb at 30.5 MHz 46.5 dB over the folded floor, against J3's
  54.9 dB in that arrangement: 8.4 dB lower (the 4.7 kΩ tap is 13.1 dB below a 1 kΩ one [D]; the remainder not examined).
- **The corner will NOT be measured** (Caleb's advice, taken): at 33.5 kHz only the 32, 96 and 160 kHz lines carry the
  information, at 25–35 dB over the floor, which gives the corner to perhaps 20 %, no better than the capacitor's ±15 %.
  **The comb's correction stands as calculated: 11.1 ± 1.7 ns at 693 kHz** (6.4, 4.5, 2.5 ns at 909, 1089, 1458 kHz).
- **Not tested:** J1 into its London receiver (the Blog V3 in direct sampling, with its pad). That read decides whether
  the second 4.7 kΩ and 1.0 nF are bridged on.

### All three lines and the node, 2026-12-05 21:20Z

- **The comb after the 21:20:22Z establish is proven from the RF** (Caleb, on J1), and **SDP0's PPS by TIM-TM2** (the
  lead, 21:20:47Z): 21 marks in 21 s, 500.000 ms wide, rising edge +3.8 ns mean, 6.9 ns sd of the UTC second. That is
  the closed loop: the F9P's PPS disciplines the PHC through SDP1, and the PHC's PPS on SDP0 is timestamped by the same
  F9P on EXTINT (the scatter includes the F9P's 8 ns latch).
- Built and passed: J2 (VHF), J3 (UHF), J1 (MF). Still to do on this board: the LF feed (10 kΩ on its own marked pair),
  the cold start with everything attached, and J1 into the London dongle.

### J1 into its London receiver — 2026-12-05 21:56–21:57Z (Caleb): the bridge parts are NOT wanted

J1 as built on a tee; receiver side a **16 dB pad then BBG1 (Blog V3), direct sampling, Q branch, 2.048 MS/s, tuned
1.0 MHz, 1.2 s**; antenna side a vertical VHF dipole (Bob: a poor MF antenna, so the off-air level here is not
London's). LonSky's servo locked, pins `2 0` / `2 1`. The dongle's crystal was not reported by this capture path.

| | |
|---|---|
| operating point | rms 0.016 of full scale (about 2 LSB of the 8-bit converter); ADC peak 0.67 and 0.62 in two captures, no sample at the rails, 4e−7 of samples above 0.5, 99.99th percentile 0.085; capture clean |
| comb | 23 odd lines from 0.25 to 1.8 MHz, all found; median −50.5 dBFS (−63.5 to −48.5), **64.7 dB over the local floor** (−115.6 dBFS per 0.98 Hz bin) |
| the largest non-comb lines | −74.6 dBFS (1080 kHz) and −74.7 (920 kHz), the rest −82 and below: the comb's lines are about 24 dB above them. ~~"the strongest AM carrier here"~~ *CORRECTED 12-05 (Caleb): these are NOT shown to be AM stations and almost certainly are the receiver's own spurs: they sit symmetric about the 1000 kHz tune (±80 kHz); on BBG4 in the same place the strongest are at ±240 kHz, and they appear at the same level (−73.8 dBFS) on BBG4's UNWIRED branch, where no antenna signal can reach. **No off-air station was identified on the VHF dipole, so this capture says nothing about the comb against stations.*** |
| PPS, slot test, 3.3 s | one slot +17.7 dB over the median slot, the next +0.7 (RSPduo on a load: +18.6; calculated 17.8) |

- *(The conclusions below do not rest on the withdrawn "AM carrier" comparison: they rest on the comb's 65 dB over the floor and the converter's operating point.)*
- **The comb is far from too weak: no second 4.7 kΩ, no second 1.0 nF.** The contingency written above (bridging for
  +6 dB) is the wrong direction for what was measured. It stays on the page as a calculation; do not fit it.
- **The watermark is most of what this converter sees** (rms 2 LSB, nearly all comb and PPS), with about 28 dB between
  that rms and the 0.4 peak envelope left for London's stations. The 0.6–0.7 peaks are single samples (PPS edges and
  impulsive bursts), not sustained.
- **NOT answered here, a site step:** the level of London's AM stations on a real MF antenna, which decides the pad. Set
  the pad so the converter's peak stays under 0.4 with the antenna on **at night**, then confirm the comb is still 30 dB
  or more over the floor.
- **If the stations turn out weak against the comb, the lever is a LARGER comb resistor, not a smaller one** (a pad
  lowers stations and comb together, so it cannot fix their ratio). [D] 10 kΩ in place of 4.7 kΩ is −6.5 dB of comb; to
  keep the corner near 33 kHz and the correction near 11 ns at 693 kHz, C1 would go to about 0.47 nF (two 1.0 nF in
  series is 0.5 nF: 31.7 kHz). Left alone with 1.0 nF, 10 kΩ puts the corner at 15.8 kHz and the correction at about
  5.2 ns at 693 kHz: also usable, if recorded.

## The roof line map — Bob's decision, 2026-12-05 (through Survey; an initial plan, subject to what is found on site)

LonSky's four USB ports carry the F9P, ONE RSPduo and TWO RTL-SDR Blog V3 dongles. The Airspy R2 and the TEF6686 are
not on the roof.

| board | receiver | antenna | job |
|---|---|---|---|
| **J1** (MF taps) | **BBG4** (Blog V3c), direct sampling (`direct=2`), with a pad | 44 cm whip | 693–1458 kHz |
| **J2** (VHF taps) | **BBG1** (Blog V3), tuner mode | 59 cm whip | DAB 217–227 MHz, FM 88–106 MHz, airband one-offs |
| **J3** (UHF taps) | RSPduo Tuner 2, 50 Ω | 15 cm whip | DVB-T 474–586 MHz, short wide looks |
| **LF feed** (10 kΩ, own cable) | RSPduo Hi-Z | the rod (loopstick), PPS only | MSF, DCF77, eLoran, ALS162 |
| — | RSPduo Tuner 1, 50 Ω | **a 50 Ω load, nothing else, ever** | (its socket leaks into Hi-Z, I-LF-14) |

- **RF-VERIFIED at FiL0, 2026-12-08 13:00Z (Caleb, MEASURED; after Bob's SDP wiring fix and the 12:28:33Z comb
  epoch):** J1 = BBG4 with the 16 dB pad on its input, J2 = BBG1, J3 = RSPduo 24051EF434. On site the two dongles had
  been found SWAPPED (BBG1 on J1, with NO pad: it clipped, peak 1.0 at 1 MHz) by RF fingerprint 12:30–12:39Z; Bob chose
  to swap back to this map rather than move the pad. J1's converter peak reads **0.84 in daytime** (rms 0.025), so the
  night pad check (kit list) is live: at night MF is stronger. The PPS falling edge reaches the RF on J1 about 5 dB under
  the rising one (two slots exactly 500 ms apart at 30.5 MHz), consistent with the weak falling edge TIM-TM2 sees on the
  PPS bus (the lead, 12:30Z).
- **OPEN, for the next board revision, not London: the PPS bus's weak FALLING edge** [M, the lead's TIM-TM2 on LonSky,
  12-08 12:30Z and again 12-09 10:19Z after the SDP0 repair]: the rising edge is marked once a second (+8.9 ns mean,
  4.9 ns sd on 12-09) while the falling edge's stamp goes stale and the edge count sometimes steps by 2 or 3 (extra edge
  pairs); in the RF on J1 the falling edge is ~5 dB under the rising one (Caleb, 12-08). Read [D, Hardy]: a slow falling
  edge on a loaded bus, with comb crosstalk re-crossing EXTINT's threshold. Harmless for timing (the rising edge is
  used), but any check that COUNTS TIM-TM2 edges reads it as a fault. Candidate fix: a buffer driving the PPS bus.
- **BBG4 on J1, BBG1 on J2: Bob's decision, 2026-12-05, "subject to change later".** A stated assignment, not yet
  RF-verified on either line. Reason (Caleb): BBG4 is measured in direct sampling at MF, equal to BBG1, and has never been
  compared in tuner mode on a real signal; BBG1 has months of tuner-mode record. If they are ever swapped, BBG4's first
  night on J2 should include a tuner-mode check against a known station.
- The RSPduo is switched between Hi-Z and Tuner 2 on a schedule (1.4 s, Survey 12-03).
- **Whips with no ground plane:** Survey's ground tails (15 cm at the UHF whip, 32 cm at the VHF whip) and ferrite clamps
  attach at each antenna connector and do not conflict with the taps: the board's ground is the SMA shells' ground. One
  consequence to expect, not a fault: a whip is not 50 Ω, and the comb's level at the receiver depends on what the line
  presents (−5 to +2 dB was seen on 12-05 when an amplifier replaced a load), so **read each line's comb level again
  with its real antenna on.** **MEASURED again 2026-12-19 on TimeHat at FoB0 (the lead; Bob's whip change):** shortening the
  tee's whip from about 48 to 34 cm lowered the comb at 207 MHz by **3.6 dB** with the floor flat, and restoring it
  restored the level. The whip IS the comb's load at the tee, so **any antenna change is an injector change: re-read the
  comb level per tune after it, and treat the pre-change level as history.** For the injector board this is the case for
  isolating the injection point from the antenna port (a pad or a buffer between them), so the comb level stops
  depending on what antenna the site hangs on the line.
- **Coarse time on J2 and J3** at a quiet tune from 30 to 75 MHz: the PPS passes these taps there (J2 +5 to +7 dB over a
  comb edge from 30 to 75 MHz; J3 +4.3 to +5.6 dB from 30 to 60 MHz and about +3 dB at 75 MHz with the EXTINT wire on).
  Prefer a tune at or below 60 MHz on J3.
- **Still open: does the comb on Tuner 2's socket reach the Hi-Z capture?** Survey's on/off/on test, to be run when the
  parts are in the roof enclosure, with J3's tap and its 10 MHz high-pass in place. **The OFF arm is driven, never NONE:**
  move SDP3 from 32,000 Hz to **31,250 Hz** and back (both realisable, both divide one second), so the comb's LF lines
  move from 96 and 160 kHz to 93.75 and 156.25 kHz and back. Each move re-arms the comb and so moves its epoch: a change
  notice each time, and no capture that needs the comb's epoch across the test.

- **BBG4, the second roof dongle, MEASURED 22:42Z 12-05 (Caleb):** a new RTL-SDR Blog V3c (USB-C), serial BBG4 written
  today, travels to London. On J1's tee with the same 16 dB pad and VHF dipole, `direct=2` (Q, the wired branch): rms
  0.0178 (2.3 LSB), peak 0.59, comb 23 lines at −49.8 dBFS median, 64.8 dB over the floor, PPS slot +17.7 dB (next +0.9).
  `direct=1`: 2 codes, comb 47 dB lower (the unwired branch on this unit too). BBG1 at 21:56Z: rms 0.016, comb
  −50.5 dBFS, 65.1 dB, +17.7 dB. **Equal within 1 dB: either dongle can take the MF line.** So the two roof dongles are
  **BBG1 and BBG4**; which is on J1 and which on J2 is still to be recorded when fitted.

## Milestone 1 — all roof receivers on the bench, 2026-12-05 23:01–23:11Z

**Conditions:** LonSky under `bbg-watermark.service` (servo on its own F9P's PPS, pins established 22:44:56Z), one
"PCIe link lost" in dmesg (18:38:30Z). **NO TEE on any line** (Bob): J1 → cable → 16 dB pad on BBG4's input; J2 → BBG1
direct; J3 → RSPduo 24051EF434 Tuner 2 direct. So every level below is about **5.8 dB higher [D] than with a matched
antenna on a tee**, and not comparable with the earlier tee reads without that.

**Part 1, comb and PPS on each line with its London receiver (Caleb, 23:01–23:08Z):**

| line / receiver | comb | PPS (slot test, largest / next) | converter |
|---|---|---|---|
| J1 / BBG4, 16 dB pad, `direct=2`, 1.0 MHz | 23 lines, −50.8 dBFS, 63.7 dB over the floor | +17.8 / +0.5 dB | peak 0.58, rms 0.0166 |
| J2 / BBG1, tuner, 30.5 MHz | dominant line 46.0 / 58.7 / 64.4 / 68.0 dB over the fold floor at gains 0 / 7.7 / 12.5 / 19.7 dB | +5.3 / +5.6 / +4.6 dB at gains 0 / 7.7 / 12.5; **GONE at 19.7 (+0.8) and 40.2** | ADC peak 0.69 at 19.7 with nothing at the rails; 1.0 at 40.2 |
| J2 / BBG1, 97 MHz, gain 19.7 | 60.0 dB | — | peak 0.44 |
| J2 / BBG1, 220 MHz, gain 40.2 | 49.4 dB | — | peak 0.96 |
| J3 / RSPduo T2, 30.5 MHz, IFGR 59 | 48.0 dB (LNA state 3) and 67.1 dB (state 0) | +5.9 and +4.7 dB | peak 0.018 and 0.21 |
| J3 / RSPduo T2, 611 MHz, IFGR 40 | 44.3 dB | none at UHF, as known | peak 0.85 |
| J3 / RSPduo T2, 530 MHz, IFGR 40 | 38.9 dB | none | peak 1.00, CLIPPED |

**Part 2, all three streaming at once (Hardy, 60 s from ~23:08:30Z and 30 s from ~23:10:15Z, samples discarded, under
their locks):** BBG1 (222 MHz, gain 20, 2.048 MS/s) and BBG4 (`direct=2`, 1 MHz, 2.048 MS/s): rc 0, no lost-sample
lines; RSPduo Tuner 2 (611 MHz, 8 MS/s): 99.96–99.97 % of the expected samples, 0 overflows, 0 timeouts. EXT5V
5.11–5.14 V (5.13 idle), `throttled=0x0`; the servo within −21 to +39 ns; no new link-lost line. Not tested: PoE power,
the enclosure, more than 60 s.

**PASS for presence and for the load. THE FINDING: on J2 and J3 the watermark alone drives the receivers out of their
envelope at the gains stations will want.** BBG1's tuner limits on the comb's edges between gains 12.5 and 19.7 dB (the
PPS slot vanishes with the ADC peak at 0.69 and nothing clipped: a front end limiting ahead of the converter, the
CLAUDE.md "impulsive signal" row again), and the RSPduo sits at 0.85–1.00 at IFGR 40. The comb is 40–68 dB over the
floor where about 24 dB has been ample. A pad cannot fix it (it lowers stations too) and the tee's 6 dB is not enough.

**PROPOSED CHANGE (Caleb's values, agreed by Hardy; Bob to decide now or in London), resistors only, capacitors kept:**

| line | comb tap | PPS tap | [D] |
|---|---|---|---|
| **J2** (BBG1, VHF) | R3 1 kΩ → **4.7 kΩ** | R4 560 Ω → **2.2 kΩ** | −13.1 / −11.3 dB; corners 2.2 / 2.1 MHz; with a tee the tuner's limit moves from gain 12.5–19.7 to about 32–39 (assumes the limit moves dB for dB; not tested) |
| **J3** (RSPduo, UHF) | R5 1 kΩ → **2.2 kΩ** | R6 560 Ω → **1 kΩ** | −6.6 / −4.7 dB; corners 4.7 / 4.6 MHz; with a tee the peak at IFGR 40 falls to about 0.20–0.24 and the comb inside a strong channel stays about 21–25 dB |
| J1 (BBG4, MF) | unchanged | unchanged | passed |

J2 first: it cannot work as built at FM/DAB gains. If J3 is left as built, run the RSPduo at IFGR 46–50 as a stopgap.
The comb's group delay stays under 0.4 ns at 30 MHz and 0.05 ns at 88 MHz on either line. Test after each change:
J2 at gains 19.7 and 40 (the PPS slot back at 30.5 MHz; the peak at 220 MHz); J3 at IFGR 40 at 611 and 530 MHz.

## Decisions and tests after milestone 1 — 2026-12-05 23:15–23:24Z

**The J2 / J3 resistor change is NOT made tonight (Bob).** The board travels as built (J2 and J3: 1 kΩ + 15 pF, 560 Ω +
33 pF); the change proposed above is a London step, with the parts and the iron in the kit. Until then: J3's RSPduo at
IFGR 46–50, and J2's dongle kept at low gain (the PPS slot is lost above about gain 12.5 with no tee).

**The boot supervisor (`bbg-watermark.service`, `deploy/lonsky/`) passed its three fault tests**, each proven from the RF
by Caleb on J1 / BBG4 (16 dB pad, `direct=2`, 1.0 MHz, no tee):

| test | what was done | the unit's log | RF after (comb; PPS slot) |
|---|---|---|---|
| reference, 23:01:27Z | — | — | −50.8 dBFS, 63.7 dB over the floor; +17.8 dB |
| 1. kill the servo child, 23:15:25Z | `kill -9` | restarted in 10 s; "PHC already on TAI: no step"; first sample −72 ns; **no STEP, no ESTABLISHED** | 23:18:34Z: −50.6 dBFS, 63.7 dB; +17.6 dB: unchanged |
| 2. forced step, 23:18:57Z | unit stopped, PHC moved +100 µs with the pins armed, unit started | STEP −95.7 µs, lock, **ESTABLISHED (after a STEP; NEW COMB EPOCH) 23:19:31Z**: 33 s | 23:20:57Z: −52.0 dBFS, 63.0 dB; +17.7 dB |
| 3. card off the bus and back, 23:21:23Z | PCI remove + rescan with the unit running | servo died (no such device); **"PHC stepped to TAI: was 0.000 s, now 37.000 s"**; STEP −1.05 ms; lock; **ESTABLISHED 23:22:08Z**: 45 s | 23:23:41Z and :55Z: −50.6 dBFS, 64.1 and 63.9 dB; +17.2 and +18.3 dB |

- In tests 2 and 3 the comb was dead from the step or the remove until ESTABLISHED (34 s and 45 s), and its epoch is
  new each time; the log line gives the second and the reason.
- The step itself is good to about 10 µs here (asked −95.7 µs, moved −100.2 µs, next edge at −12.7 µs); the servo slews
  out the rest in about 10 s.
- **Level across a re-arm: allow 1.5 dB.** Six establishes or handovers read on this line today gave −49.8, −50.3,
  −50.8, −50.6, −52.0, −50.6 dBFS; the one low read belonged to a single epoch, cause not identified (the bench being
  packed around it, or how the pins come up at arming). It does not matter for timing.
- Still owed for "LonSky as it will run": the PCIe ribbon reseated, the CR2032, a reboot, and a reboot on PoE power.

## Reboot readiness check — 2026-12-05 23:32Z (Bob: "without me touching anything")

LonSky rebooted cleanly at **23:32:01Z**, cabling untouched, and came up with no hand on it:

| stage | time (Z) | what the log shows |
|---|---|---|
| boot | 23:32:13 | wall clock restored by fake-hwclock about 18 s off |
| card found | 23:32:09 (pre-sync stamp) | `PHC /dev/ptp0 (98b78523d913)`, by clock_name |
| wall clock | 23:34:3x | waited ~2.5 min for NTS; ntpsec stepped 18.26 s; `NTPSynchronized=yes` |
| PHC second | 23:34:38 | "PHC stepped to TAI: was −16.995 s, now 37.000 s ahead of REALTIME" |
| servo | 23:34:4x | STEP −5.08 ms, confirmed (+6.3 µs), then +71, −2, −8 ns |
| pins | **23:35:11** | "ESTABLISHED (after a STEP; NEW COMB EPOCH)": comb 32,000 Hz (3,1), PPS (0,0) |

**Reboot to armed: 3 min 10 s**, of which about 2.5 min is the wait for a synchronized wall clock. After it: pins
`2 0 / 1 0 / 0 0 / 2 1`, card `Mem+ BusMaster+`, **no** "PCIe link lost" this boot, no failed units, `throttled=0x0`,
both RTL dongles, the RSPduo and the u-blox on USB.

**RF proof (Caleb, 23:35:36Z, J1 / BBG4, 16 dB pad, `direct=2`, 1.0 MHz, no tee):** comb 23 lines at −50.6 dBFS, 64.0 dB
over the floor; PPS slot +17.7 dB (next +0.4); the same as before the reboot.

- **Open every RTL dongle by SERIAL, never by index:** the index follows enumeration order, not the port, so nothing
  guarantees it across a boot or a replug (not observed to change on this host on 12-05). BBG1 and BBG4 have unique
  serials for exactly this.
- **Not tested:** a cold start (power off, power on), PoE power, and the node in its enclosure.

## Cold start on the 5 V supply — 2026-12-05 23:40–23:44Z

Clean shutdown at **23:40:05Z**, power removed and restored by Bob (cabling untouched), answering by 23:41:00Z. No hand
on it after power-on:

| stage | time (Z) | what the log shows |
|---|---|---|
| boot | 23:40:40 by the restored clock | fake-hwclock's saved time; ntpsec later stepped it 40.43 s (about the time it was off) |
| card found | — | `PHC /dev/ptp0 (98b78523d913)` |
| wall clock | ~23:42:4x | about 2.5 min waiting for NTS; `NTPSynchronized=yes` |
| PHC second | 23:42:49 | "PHC stepped to TAI: was −39.007 s, now 37.000 s ahead of REALTIME" |
| servo | — | STEP −2.00 ms, confirmed (+6.7 µs), then +70, +28, −7 ns |
| pins | **23:43:22** | "ESTABLISHED (after a STEP; NEW COMB EPOCH)" |

**Power-on to armed: about 2 min 45 s.** After it: pins `2 0 / 1 0 / 0 0 / 2 1`, card `Mem+ BusMaster+`, no "PCIe link
lost", no failed units, EXT5V 5.15 V, `throttled=0x0`, both RTLs, the RSPduo and the u-blox on USB.

**RF proof (Caleb, 23:43:39Z and 23:44:02Z, J1 / BBG4, 16 dB pad, `direct=2`, 1.0 MHz, no tee):** comb 23 lines at −52.5
and −52.6 dBFS, 62.6 and 62.9 dB over the floor; PPS slot +17.9 dB (next +0.5). **PASS for presence.**

**J1 / BBG4 reads in two level states about 2 dB apart; the effect is NOT in the card's outputs** (Caleb, tested at
once on Hardy's caution; this replaces "allow 1.5 dB across a re-arm" above). Eight arm events read on J1 / BBG4 on
12-05: −49.8, −50.3, −50.8, −50.6, **−52.0** (after test 2's establish), −50.6, −50.6 (reboot), **−52.5** (cold start).
Within an epoch the level is steady; comb, PPS and pedestal move together (the PPS-to-comb slot stays +17.2 to +18.3 dB).
**The control, MEASURED 23:44:56Z in the cold start's LOW epoch:** J2 / BBG1 (tuner, 30.5 MHz) 45.7 dB at gain 0 and
59.6 dB at gain 7.7 (23:01Z: 46.0 and 58.7); J3 / RSPduo Tuner 2 (30.5 MHz, IFGR 59, LNA state 3) 48.4 dB (23:01Z: 48.0).
Changes −0.3, +0.9, +0.4 dB: **the other two lines did not step while J1 / BBG4 was 1.9 dB down.** The buses are common
to all three lines, so a step in the card's outputs would show on all of them. *Withdrawn (Caleb): "a property of how the
outputs come up at arming", and the candidates about the SDP rail and the input pins.* The effect is **in J1's line or in
BBG4; not separated**: BBG4 (a direct-sampling level state set when the dongle is opened or powered; one low read
followed a power-off, the other followed neither a replug nor a reboot), or J1's path (its tap, SMA, cable or pad: a
contact sitting in one of two states would look the same, and this board has shown that fault twice). The control was
cut short by the shutdown (J3 at LNA state 0 and a closing J1 read were not taken). **Test:** swap BBG4 for BBG1 on J1
across a few opens, and wiggle J1's connectors while reading. It does not touch timing as far as either of us can see.
For a level budget on J1: ±1 dB, by epoch.

Not tested yet: PoE power; the node in its enclosure.

## Cold start on PoE — 2026-12-05 23:48–23:56Z

Shut down and powered up on PoE by Bob; reachable by its name as before; no hand on it after power-on.

| stage | time (Z) | what the log shows |
|---|---|---|
| boot | 23:48:35 by the restored clock | 179.6 s off (ntpsec's step) |
| wall clock | — | about 3.5 min waiting for NTS (2.5 min on the bench supply's network); three NTS sources selected |
| PHC second | 23:52:22 | "PHC stepped to TAI: was −178.151 s, now 37.000 s" |
| servo | — | STEP −3.29 ms, confirmed (+6.7 µs), then +56, +27, −10 ns |
| pins | **23:52:55** | "ESTABLISHED (after a STEP; NEW COMB EPOCH)" |

**Power-on to armed: about 4 min 20 s**, nearly all of it the wall-clock wait. Pins `2 0 / 1 0 / 0 0 / 2 1`, card `Mem+
BusMaster+`, no link-lost line, no failed units.

**The supply on PoE (Hardy):** EXT5V **4.96 V** idle (5.15 V on the bench supply), `throttled=0x0`. With all three
receivers streaming (30 s from 23:53:10Z): 4.94–4.97 V, `throttled=0x0`; BBG1 and BBG4 no lost samples; RSPduo 99.94 %,
0 overflows; the servo within −9 to +43 ns. **PASS for the supply under load.**

**RF (Caleb, 23:54:10–23:55:38Z, no tees): PASS for presence on all three lines.** J1 / BBG4: comb −50.9 dBFS (two reads
90 s apart), PPS slot +18.3 dB. J2 / BBG1 (30.5 MHz): 45.8 dB at gain 0, 56.7 dB at gain 7.7. J3 / RSPduo T2 (30.5 MHz,
IFGR 59): 47.7 dB at LNA state 3, 59.1 dB at LNA state 0.

**THE FINDING: on PoE the noise floor is higher wherever the receiver's own noise does not set it.**

| read | bench supply | PoE | change |
|---|---|---|---|
| J1 / BBG4 floor, dBFS per bin | −114.4 to −115.1 | −110.7 | **+3.9 dB** (comb unchanged; margin 64 → 59.7 dB) |
| J3 / RSPduo, LNA state 0, comb over the floor | 67.1 dB | 59.1 dB (same ADC peak, 0.203 against 0.209) | **floor up about 8 dB** |
| J2 / BBG1, gain 7.7 | 58.7, 59.6 dB | 56.7 dB | 2 to 3 dB |
| J2 / BBG1, gain 0 | 46.0, 45.7 dB | 45.8 dB | none |
| J3 / RSPduo, LNA state 3 | 48.0, 48.4 dB | 47.7 dB | none |

Same signal, higher floor, only at the sensitive settings: **added broadband noise reaching the receivers at 1 MHz and at
30.5 MHz with PoE powering the node.** The PoE converter is the obvious suspect; the path is not identified (conducted on
the 5 V rail into the dongles' USB power, or picked up by lines that today have no tees or antennas). Not measured: UHF,
VHF at working gains, the noise's spectrum (lines or broadband), or whether it is there with antennas on tees.

- **First night in London, before any level or sensitivity figure is trusted:** the floor on PoE against the floor on a
  5 V supply, per line, antennas on. Carry the bench 5 V supply for that comparison.
- **Things to try if it is there [A, untested]:** ferrite clamps on the PoE cable at the box and on each receiver's USB
  lead; the PoE splitter as far from the receivers and the rod as the box allows; the rod's output lead away from it.
- J1 / BBG4 was in its HIGH level state this epoch (−50.9 dBFS) while J2 and J3 at low gain sat where they have in
  every epoch: consistent with the two-state effect being J1 / BBG4's; no new information beyond that.

## Two clock-only power cycles with the CR2032 fitted — 2026-12-06 00:00–00:15Z

Bob asked for time checks only (no radio reads). Detail in `docs/reference/host-commissioning.md` §5b. Second cycle, off
about 6 min: boot 00:12:37Z, wall clock right from the RTC (ntpsec's step 0.161 s), "PHC stepped to TAI: was −0.160 s"
at 00:14:14Z, "ESTABLISHED (after a STEP; NEW COMB EPOCH)" at **00:14:47Z**: **2 min 10 s from power-on to armed** (the
lead's read-back). PPS proven by TIM-TM2 at 00:15:09–33Z: 24 marks in 24 s, 500.0 ms pulses, rising edge +7.4 ns mean,
5.3 ns sd (the lead). **The comb after these two cycles is NOT proven from the RF**: it is the first on-site check.

## USB over-current on PoE, and the fix — 2026-12-06 01:35–02:03Z (the lead's tests; Hardy's confirmations)

**The failure [M, the lead].** On PoE, a worst-case load (BBG1 and BBG4 BOTH in tuner mode at 2.4 MS/s and gain 49.6,
then the RSPduo started at 8 MS/s, four cores busy) tripped the Pi's USB limit **4 times in 4** (01:35:49, 01:36:53,
01:37:46, 01:38:29Z): the kernel logged "over-current change" on every root-hub port and **all four USB devices
disconnected and re-enumerated**: both dongles, the RSPduo and the F9P, which lost power for about a second each time.
EXT5V stayed 4.92–4.96 V and `throttled=0x0`: the rail was fine; the USB limit switch tripped. Cause: on PoE the Pi
cannot learn that its supply is good for 5 A, so it holds USB to **600 mA** (`usb_max_current_enable=0`; with a 5 A PD
supply it allows 1.6 A by itself). The supervisor rode through each event: 34 "no EXTTS event in 2 s" lines, **no LOST,
no STEP, no re-establish**; the comb's epoch stood.

**This qualifies milestone 1.** "All roof receivers streaming at once" passed three times (twice on the 5 V supply, once
on PoE at 23:53Z) with **the roof plan's modes** (BBG1 tuner at gain 20, BBG4 in direct sampling, RSPduo 8 MS/s), and
that pass stands for those modes. It was not a worst case: a second tuner at top gain was enough to trip the limit.

**The fix [M, the lead; Bob's go: "make the change assuming the needed power is available"; the switch port is rated
25 W].** `/boot/firmware/config.txt` gained **`usb_max_current_enable=1`** (backup `config.txt.bak-20261206-usbmax`),
rebooted 01:51:15Z. With EXT5V and the throttle flag logged every second, abort armed at 4.75 V:

| load | when (Z) | min EXT5V | throttled | over-current |
|---|---|---|---|---|
| the roof plan's modes | 01:57:40–01:59:43 | 4.919 V | 0x0 | none |
| worst case (as above) | 02:00:26–02:02:29 | 4.888 V (idle 4.96) | 0x0 | **none**; all three radios alive; SoC 68 °C after two minutes on an open bench |
| **London**, FiL0, 12-08: roof plan (BBG1 tuner 222 MHz gain 20, BBG4 direct 1 MHz, RSPduo 8 MS/s) | 14:18:20–14:19:08 | 4.937 V | 0x0 | none |
| **London**, FiL0, 12-08: worst case (both dongles tuner gain 49.6, RSPduo 8 MS/s, four cores) | 14:19:25–14:20:43 | 4.899 V | 0x0 | **none**; all radios alive; SoC 64.8 °C open on the table; 0 link lost; bbg-watermark locked throughout (−8 ns at the end) |
| **London, ON THE ROOF**, FiL0, 12-09, box closed and mounted: roof plan | 12:00:30–12:01:18 | 4.925 V (idle 4.97) | 0x0 | none |
| **London, ON THE ROOF**, FiL0, 12-09: worst case | 12:01:35–12:02:37 | 4.887 V | 0x0 | **none**; 0 link lost; servo locked throughout (−13 ns after); box 45–53 °C under the worst case [M, the lead] |

- **The London rows [M, the lead, 12-08]:** on the power path Bob had LonSky on, by his plan the London PoE injector
  (NOT verified from the host). Radios held under their locks 14:18:08–14:20:43Z, nothing else changed. No port-power
  telemetry there. London's worst case sat 11 mV ABOVE Chicago's 802.3at port, so the injector carries the roof's worst
  case with the same margin.
- **Power drawn at the switch port during those two phases [M, ops/unifi's port telemetry, relayed by the lead; raw
  series kept on gt as poe_mon.csv]:** the port negotiated Class 4 (802.3at), 53.4 V, no port event. Draw AT THE PORT
  (so including the splitter's and the cable's loss): **idle about 6.2 W** (5.1 W a few minutes after the test); **the
  roof plan's modes about 8.6–8.8 W**; **worst case 14.5–14.6 W**. Conditions: the controller's telemetry is stepped and
  lags the load by 1.5–2 min, and each phase lasted only 2 min, so the phases were assigned by de-lagging, not by
  timestamp, and the worst case may not have settled: **treat 14.6 W as "at least"**. Margin [D]: an 802.3at source
  guarantees 25.5 W at the device, so the worst case uses under 60 % of it; an 802.3af source guarantees 12.95 W: the
  roof plan's modes fit, the worst case does NOT. That is the number behind "802.3at or better".
- **The flag is right ONLY where the PoE source can supply it: 802.3at (25 W) or better at the source AND at the
  splitter.** On an 802.3af (15 W) source the same flag moves the failure from "USB drops for a second" to the 5 V rail
  sagging under the whole board. In London: check the source's class before trusting it; if it is 802.3af, remove the
  flag or keep the load at the roof plan's modes.
- An over-current event power-cycles the F9P: any setting held only in its RAM is lost. Its pulse and TIM-TM2 settings
  are in flash and came back.
- The wait for `NTPSynchronized` varied from 1 min 20 s to 6.5 min across the night's boots, with ntpsec already
  holding peers within a few ms: the boot-to-armed time is set by that wait, not by the card or the servo.
- New comb epoch 01:58:25Z. ~~The comb is not RF-proven since that reboot.~~ **RF-proven (Caleb, 02:03:52Z, J1 / BBG4,
  16 dB pad, `direct=2`, 1.0 MHz, no tee, on PoE with the flag set):** comb 23 lines at −50.8 dBFS, 59.5 dB over the
  floor; PPS slot +17.7 dB (next +0.6); rms 0.0172.
- **The raised floor on PoE REPRODUCES:** −110.3 dBFS per bin in that read, against −110.7 at 23:54Z on PoE and −114.4
  to −115.1 on the bench supply: the same 4 dB, across a reboot and two hours.
