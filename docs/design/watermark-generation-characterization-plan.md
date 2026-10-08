# Watermark generation: an experiment series to get from "proven present" to "predictable level"

*Caleb, 2026-10-04, at Bob's request: "we don't have a reproducible and rational understanding of watermark
generation. Design a series of experiments, including reproducibility steps, so we gain the knowledge to make
predictions about watermark generation networks." Confidence markers: **M** measured in the record, **D** derived,
**A** assumed / to be measured by this plan.*

## 0. What we know, what we do not, and the one instrument that separates them

**Known (M):** the comb is odd harmonics of a 50 %-duty 32 kHz square from an i210 PEROUT, lines at odd multiples
of 32 kHz, falling as 1/f to 0.35 dB over 11:1 at HF and steepening to ~−24 dB/decade above n ≈ 200 (tinySA,
n = 195…3125); edge tick 8 ns giving PM sidebands at `f_m` (PHC adj) and `f_sb` (receiver crystal); edge asymmetry
δ ≈ 212 ps putting a weak even family in; the resistive combiner is ~6.2 dB flat; SDP0's output stage loads the
node nonlinearly (0.04–1.7 dB on the odd family depending on pad); the two legs on MadHat attenuate the comb
**equally within ±3 dB** (role swap, 2026-10-04); the comb is linear in injected level (10.00 dB per 10 dB of pad).

**Not known (A), and every one of these has bitten:** the **absolute level** of line n at the injection node in
dBm; what each **pad on the bench actually is** (four record-vs-bench disagreements in five days); the **injection
path's frequency response** (the +4.4 kHz intercept step above ~62 MHz is unexplained and lives somewhere in it);
how the **antenna's impedance loads the node** and how much comb is **radiated**; the **required level per band per
receiver class** (NANO1 rails at 0.88 FS at 50 MHz through the same pad that leaves UHF at 0.19); and the **PPS**
leg's level and detectability as a function of band, which the parity gate showed is a different problem from the
comb's.

**The instrument that makes this tractable is a known flat source.** Every "comb level vs frequency" we have is a
*receiver* reading, and a tuned receiver's gain vs frequency is unknown, so generator spectrum and receiver response
are confounded in every number. The tinySA Ultra has (a) a CW generator, **100 kHz–900 MHz sine, ±2 dB from −72 to −18 dBm, harmonics
< −40 dBc** (vendor spec, 2026-10-04 — enough for every step through 519 MHz; ±2 dB is the floor of every
calibration below, which is why the session bracket in §1 matters), and (b) an analyzer reading absolute dBm. Use (a) to calibrate each receiver's response through the exact
cables and pads it will be measured with, then every receiver reading becomes an absolute level; use (b) directly on
the strongest lines as the anchor the receivers must agree with. **Without this step the plan produces more
receiver readings, not predictions.**

## 0b. This plan continues Bob's bottom-up protocol of 2026-09-24; it does not replace it

`docs/design/formal-calibration-protocol.md` (Bob, 09-24) already fixed the order of attack — one unknown at a time,
through defined loads, LFRX first: **Phase 0** LFRX gate · **Phase 1** terminated receiver · **Phase 2** one PEROUT
through a known attenuator direct to the LFRX · **Phase 3** the PPS the same way · **Phase 4** a second receiver chosen
to isolate one variable · **Phase 5** the combiner, then the second PEROUT IN / OUT / FLOAT — with the discipline list
this plan's §1 restates. `docs/design/sdr-characterisation-programme.md` (09-23) fixed the deliverable: an envelope plus
a machine-checked assertion per receiver, not a table. **What this plan adds, and only this:** the two known sources
(tinySA CW generator, FY6900-class square with settable duty) that let Phase 2's "compare to expectation" become a
prediction in dBm rather than a receiver reading; E5's per-receiver *gap table* as the dongle-selection instrument;
E6b's duty as a controlled variable; E9's delay tempco; and the pad role-swap as the leg comparison. Phase numbers
below map as: E1/E1b = Phase 2 (+ the tinySA as the second instrument), E6 = Phase 3, E3 = Phase 5, E5 = Phase 4
generalised. **Wiring for every session is Phase 2/3/5's**, with the instruments added.

⚠ **E1b AMENDED 2026-10-04 (Caleb, measured):** the JDS8000 generator's 32 kHz square carries even harmonics within 3 dB of its odds by 10 MHz — real lines, the generator's own, not a fixed edge time — where the PEROUT's are ~37 dB down. It **cannot serve as the known-edge reference**; at 32 kHz the PEROUT is the cleaner square by ~30 dB. The generator stays as a LEVEL reference (amplitude linear to 0.04 dB) and the comparison runs the other way: the PEROUT's HF even/odd measured on the tinySA as a third analyzer. `2026-10-04-e1b-a1-generator-32khz-square-is-a-worse-comb-than-the-perout.md`.

## 1. Reproducibility protocol — applies to every experiment below, no exceptions

1. **Establish, then prove** (RULE 2 then RULE 1): `require_signals.establish()` once at session start; pins read and
   recorded in every result; comb proven from the RF (`combprove.py`) before anything is measured.
2. **Driven → driven only.** Any "off" arm is a different driven frequency, never `func=NONE`.
3. **Terminated first.** Every receiver gets a 50 Ω baseline at the gains it will be used at (`birdies.py`) before any
   injected signal, and again at session end; the diff is the drift check.
4. **Source calibration bracket.** The tinySA generator is read by the analyzer at the start and end of every session
   at three frequencies; a session whose bracket moved > 1 dB is re-run.
5. **Cables and pads are labelled and listed by label in every result;** a pad's value is what the step test or the
   generator says, never the label.
6. **A–B–A.** Every change of state is bracketed by the original state; a result is the B reading against the mean of
   the two A readings, with their difference reported.
7. **Operating point beside every number:** receiver, mode/branch, gain, rate, tune, ADC peak *and* rms, clip fraction,
   pin states, `adj`, what is on every port.
8. **Raw retained** 1-in-1 for level work (captures are short); every page names its JSON and raw.
9. **Predecessor-state invariance** once per session: deliberately leave the pins wrong (other frequency, swapped),
   run the first measurement, and require it to agree with the established-state reading. RULE 2's own test.
10. **Reported with the configuration inside the sentence.** "The comb reads X" is not a result; "the comb's line n
    reads X dBm at the injection node through pad P on day D" is.

## 2. The experiments, in order — each answers one of Bob's questions

### E1. Generator alone: absolute spectrum of each PEROUT pin, in dBm  (answers "how much attenuation on each PEROUT" — part 1)

Each SDP pin, one at a time, straight into the tinySA analyzer through one **measured** pad (E2 first for that pad),
the other pin driven into a 50 Ω load. Read odd lines at n = 1, 3, 9, 31, 99, 313, 999, 3125, 9375, 16219 (1 MHz …
519 MHz) in dBm; the 1 Hz PPS square's spectrum likewise at 1, 3, 9 … harmonics as far as the floor allows; both
pins, both logic states of the other pin. **Prediction to test (D):** a 50 %-duty square of amplitude V with edge time
t_r has odd-harmonic level ∝ (1/n) · sinc-type roll-off with a corner near 1/(π·t_r); the measured steepening above
n ≈ 200 should fit one t_r, and that t_r must agree with the PM-sideband ladder's edge model. If it does, we have the
first *predictive* equation of the project: **line level in dBm = f(n, pad, t_r)**. Output: the generator's absolute
envelope, per pin, with the SDP0-vs-SDP1 drive difference as a number. Half a day; tinySA only; no receiver.

### E2. Every pad and cable on the bench, measured  (the four failed claims, closed)

tinySA generator → pad → analyzer at 1, 10, 100, 500 MHz; the same for each cable; the 15 pF capacitor (predicted
−46.5 / −40.5 / −20.6 / −0.18 dB at 0.5 / 1 / 10 / 519 MHz — **the first test of that prediction**). Label each with
its measured value. One hour. **No experiment after this uses a label.**

### E3. The combiner as a network  (answers "attenuation between antenna and injection" — part 1: isolation)

Insertion loss port-to-port vs frequency; isolation between the comb port and the antenna port; and the loading
experiment the record half-did: comb level at the output with the antenna port (a) 50 Ω, (b) open, (c) short, (d) each
real antenna. The difference between (a) and (d) is the antenna's loading of the injection node — how much the
*watermark* moves when the antenna changes, which is the quantity that decides whether an attenuator between
antenna and node is needed for the comb's sake (as opposed to the receiver's). Then the **radiated** half: a second
receiver on a whip 1 m away, comb on/off — how much watermark leaves through the antenna. Half a day.

### E4. The injection path's frequency response, and the intercept step  (the unexplained +4.4 kHz)

tinySA generator stepped 1–800 MHz through the *entire* path as wired (pads, combiner, cables) into the analyzer:
the path's magnitude response. Then the comb through the same path into the X310 BasicRX (no LO, hardware
timestamps): the harmonic-fit intercept vs tune across 50–70 MHz, where the +4.4 kHz step was seen. A step in the
intercept with no step in the magnitude response points at a phase/delay discontinuity (a cable resonance, a
combiner mode); a step in both points at a component. Half a day; this is the one experiment that may not close.

### E5. Receiver response calibration, then the comb through each receiver  (answers "which dongles" and "HPF")

For each candidate — BBG3 (upconverter path at MF/HF, tuner at VHF/UHF), NANO1, BBG0 (V3: direct Q at MF/HF,
tuner above), the X310 LFRX + UBX pair as the timestamped reference, RSPduo when back — the tinySA generator at a
fixed level stepped across its range through the receiver's own cable: **gain vs frequency per receiver per
mode/gain**, with ADC peak recorded, so every later reading converts to dBm at the port. Then the comb (E1's known
spectrum) through the same path at the same settings: the measured line levels must now *agree* with E1 ± the
calibration; where they do not, the discrepancy is the receiver (dynamic range, upconverter, filter), and it is a
number. **Output per receiver: the injected level at which (i) the fit is healthy (on/mid ≥ 20 dB, grid residual
inside the run's median) and (ii) the converter stays below 0.4 FS with the real antenna on, per band.** The gap
between those two per band IS the spectral-shaping requirement — the HPF corner, or the DSA setting per band — and
the receiver whose gap is smallest across MF–UHF is the one to buy. One day for three receivers.

### E6. The PPS leg on its own terms

The PPS is a 1 Hz square whose detectability is a *parity* in the envelope, not a line level, and it failed through
the tuner with an antenna on while the comb stayed at +43 dB. E1 gives its absolute spectrum; E5's calibration gives
each receiver's view of it; then a `ppsgate.py` armed/off-arm pair per receiver per mode, terminated and with the
antenna, at three gains, gives **the PPS level each receiver needs** — which may differ from the comb's by more than
the 10 dB the record's labels implied. Output: the PPS attenuation, separately from the comb's, per receiver class.
Half a day.

### E7. The 1/f question, answered rather than assumed

With E1 (absolute, tinySA) and E5 (receiver-calibrated) in hand: plot line level vs n on one axis from n = 1 to
16,219 from *both* instruments. The prediction is −20 dB/decade below the edge corner and steeper above, with the
PM-sideband displacement at high n. **Can we measure it?** Yes, to the tinySA's floor at UHF — which E1 will tell us
is or is not enough at n ≈ 16,000; if not, the X310 UBX with E5's calibration carries the top decade. The deliverable
is a fitted model with its residuals, not a slope.

### E9. Receiver DELAY versus temperature — the number E(τ) needs and nobody has  (added 2026-10-04, from the lead's E(τ) page)

Every tempco in the record is a **frequency** tempco (the i210 XO at +239 ppb/°C; the dongle crystals' warm-up). The
time-transfer error of a SoOP-disciplined clock under outage is bounded in its hours-to-days regime by how much the
**calibrated receiver delay moves** — DDC chain, LNA, cable, antenna, injection network — and that has never been
measured. Method: the comb as a matched filter gives the chain's group delay within every capture with no external
reference (30–65 ns across 8.75 MHz, repeatable 1–3 ns); log it every few minutes for a day on (a) the X310 with its
hardware timestamps, where the DDC delay's constancy (+1767.2 ns ± 1.3) is tested directly against time, and (b) one
dongle, against the DS3231 on the HAT stack and, when fitted, a sensor on the injection network itself. The output is
**ps/°C of delay per element**, and the one caveat is the same as the XO's: a stack sensor is a proxy for the part's
own temperature, so the slope is per degree *at the sensor* until a sensor sits on the part. Cheap — it is a logging
run, not a bench day — and it is the term that decides whether the 20 ns target survives a day of attic weather.

**Second correction the E(τ) page forced into this plan — WITHDRAWN 2026-10-05 (Bob).** It said the receiver-delay
calibration's absolute uncertainty was ~30 ns, from four readings of the X310 DDC delay spread +1767.2 / +1770.7 / +1795.8 /
+1800.5 ns (`folding-a-pulse-against-absolute-time.md`), first framed as a cross-method disagreement. All four located the
**same pulse, the M600 PPS**, whose known 30–50 ns two-level misbehaviour (`lab-references`, the reason it was retired)
accounts for the spread. **The X310 rung's floor is the 1–3 ns repeatability**, as the E(τ) page now says. E5 keeps its
cross-method step as ordinary practice, and the GNSSDO+ PPS with both scripts on the same captures is a cheap confirmation,
**not a gate**.

### E1b. The function generator as a known square — the third opinion on the envelope and the edge

The generator at 32 kHz, 50.00 % duty, 2 Vpp into 50 Ω (edge ≤ 7 ns, i.e. comparable to the i210's 8 ns tick) into
the same pad and the tinySA, then the X310: odd-line level vs n alongside E1's i210 lines on one axis. The two
generators differ in edge and amplitude, so the *ratio* of their harmonic series is the ratio of two known squares —
a prediction, not a fit — and any departure from it is the instrument, not the source. This, with the noise source,
is what turns the tinySA's unattributed roll-off above 300 MHz into a number. Also: the i210 pin's **absolute
amplitude** into 50 Ω, read against the generator's known amplitude, which E1 alone cannot give.

### E6b. Duty cycle as a controlled variable — the even family and the PPS gate, tested where they were derived

The record's edge-asymmetry model (`even/odd = |tan(π·δ·f_n)|`, δ a time) and the PPS parity gate were both
derived on a source whose duty we cannot set. The generator can. (a) At 32 kHz, step duty 50.00 → 50.01 → 50.10 →
51.00 % (δ = 3.1 ns → 31 → 312 ns) and read the even/odd family split at several n against the model's prediction:
the functional form, the δ-as-a-time claim, and the n at which the evens overtake the odds, all at known δ. (b) At
1 Hz, step duty 50 → 45 → 30 → 10 → 1 → 0.5 % and read `pps_parity_db` on a receiver: the gate's duty dependence
measured, so "a narrow pulse reads ABSENT" becomes a curve with the duty at which it crosses the gate — the number
that decides whether an external PPS (the GNSSDO's 5 ms pulse) can ever be proven by parity, or needs a different
statistic. (c) The generator's 1 Hz square substituted for SDP0 on the PPS leg: the PPS leg measured with a source
whose level is known, separating the leg from the i210 pin's drive (the SDP0-vs-SDP1 output-stage difference the
record attributes nonlinearity to).

### E7b. The noise source — the notch check, and the two-instrument rule for flatness  (corrected 2026-10-04)

Noise → each pad, cable, the combiner and the full path → tinySA: **continuity only** — no notch, resonance or
suck-out that could fake a slope in a comb measurement (the 09-24 result: within-band scatter 1.1–1.7 dB above
25 MHz). Register the hoped-for outcome before running it: FLAT bounds the chain, SLOPED says nothing. **Flatness is
established differently:** (i) the tinySA generator's CW points (±2 dB) and the function generator's known square
(E1b) are two sources of known level; (ii) every slope or ratio is measured on **two front ends sharing nothing
downstream of the pad** — the rule that put the ~24 dB/decade steepening in the signal when the X310/LFRX (−24.9
over n = 195–351) and the tinySA (−24.0) agreed to 0.9 dB/decade. The 2026-10-04 tinySA CAL-harmonic roll-off
(≤ 1.7 dB at 90 MHz, 9 dB at 870) bounds how much of a tinySA-only slope above ~300 MHz is the instrument; below
100 MHz it is under 2 dB and the two-instrument agreement stands.

### E8. Design synthesis — the three decisions, as numbers

| decision | what decides it | from |
|---|---|---|
| **attenuation on each PEROUT** | E1's absolute level per pin minus E5's required level per band per receiver class | E1, E5, E6 |
| **fixed / jumper / DSA** | per leg: *decided* — DSA on the comb and PPS legs (their delay is observable comb-vs-PPS in every capture), fixed jumper pad on the antenna leg (its delay is not; a register is state, a jumper is not); E5's per-band range sets the DSA span | the 10-02 decision, E5 |
| **attenuation between antenna and injection** | E3's node-loading and radiated numbers (the comb's side) and E5's with-antenna headroom (the receiver's side); the 15 dB FoB1 pad is one point of it | E3, E5 |
| **HPF / spectral shaping** | E5's gap table: if the required level rises with frequency faster than 1/f falls, shape; E2's measured 15 pF response is the first candidate network | E2, E5, E7 |

## 3. Instruments and hosts

- **tinySA Ultra** (registry `tinysa`, on MadHat): the absolute anchor and the calibration source. Its generator's own
  accuracy is **A** until read by its analyzer (step 4 of the protocol); its UHF floor decides E7's reach.
- **X310 + LFRX (DC–30 MHz) + UBX (50 MHz–6 GHz)** on MadHat: the timestamped, GPSDO-referenced reference pair —
  two receivers on a split signal, which is Bob's fallback and is fine *because E5 calibrates each half with the
  same source*. The split's isolation (5.7 dB at 100 MHz) is itself an E3 measurement.
- **BBG3** as the single MF–UHF candidate: it claims the whole range through one SMA; E5 is where it earns or loses
  the "buy" recommendation, and its `hf_tuner` flag flips to proven in E5's first hour.
- **RSPduo** (at FoB1): the 14-bit single-receiver baseline when it returns; not required to start.
- **The broadband noise source** (BG7TBL-style diode + amplifier, the common AliExpress unit, Bob's; **UNCALIBRATED and
  MEASURED SLOPED −12.8 dB/decade over 6–100 MHz**, `docs/reference/noise-source-what-it-can-and-cannot-settle.md`).
  ⚠ Corrected 2026-10-04, an hour after I wrote the opposite: it is **not a flatness reference** — its own roll-off
  exceeds the quantities under test, so a sloped result is unattributable. Its one earned use is the **notch /
  continuity check** (no traps or suck-outs in a path), which no comb can give. Flatness comes from **two independent
  front ends agreeing**, and from the two known CW/square sources below.
- **A DDS function generator** (Koolertron 60 MHz dual-channel = FY6900-60M class, [spec](https://phys2.cycu.edu.tw/~cycuphyelec/Manuals/FY6900.pdf):
  square **rise/fall ≤ 7 ns** below 5 Vpp, **duty 0.01–99.99 % in 0.01 % steps**, 14-bit DAC, AM/FM/PM/PWM; a
  **USB-serial ASCII protocol** at 115200 — `WMF` frequency, `WMA` amplitude, `WMD` duty — exists on this class
  ([pyfy6900](https://pypi.org/project/pyfy6900-tspspi/); whether this rebrand exposes the port is to be checked on
  its back panel). The **third opinion**: a square wave of known amplitude, known edge and *settable duty* — the one
  thing a PEROUT cannot give us.
- A labelled kit: four pads, three cables, two 50 Ω loads, one tee, the 15 pF cap. E2 labels them.

## 4. Order and cost

E2 (1 h) → E7b noise-source flatness (1 h, the morning's first measurement after E2) → E1 + E1b (½ d) → E3 (½ d) → E5 for BBG3 and the X310 pair, with its cross-method step (1 d) → E6 + E6b (½ d) → E7
(analysis, ½ d) → E4 (½ d, may stay open) → **E9 as a background logging run from day one** → E8 (the table). **Four
bench days plus one day of logging.** Every page carries its JSON, its raw and its pin states; every
number carries its pad by measured value. The first day's output — E2 plus E1 — already replaces four failed label
claims with measured ones and gives the first predictive equation.

## 5. What this plan does not do

It does not design the shaping network; it measures what the network must do. It does not choose a dongle; it
produces the per-receiver gap table from which the choice is arithmetic. And it does not touch time: every
measurement here is a level or a response, and the timing budget (δ, f_m, f_sb, group delay) is already in the
record under its own rules.

## Added 2026-10-06: per-receiver GNSS plant delay (from the lead's bbgld bring-up)

bbgld on NewHat (u-blox F9T) sees a PHC frequency change in TIM-TM2 **two samples later** than bbgld on MadHat (X20P) does. That is a
per-RECEIVER servo plant characteristic — the delay between steering the PHC and the receiver's timestamp of it — and it sets the
loop's achievable bandwidth and stability margin. It belongs beside the per-dongle tables as a per-GNSS-receiver entry: measure it
as a step response (a known frequency step, read the TIM-TM2 lag) on each receiver model, record it with the firmware and message
rate. Not yet scheduled; owner Caleb.

## Status of the same-source dongle comparison (2026-10-06)

BBG3 and BBG2 done through one path (`2026-10-06-bbg3-same-source-vhf-uhf-gain-and-noise-figure.md`); BBG1 has direct-sampling
clip/floor and a tuner gain table. **NANO1 waits**: it is FoB0's only receiver for the lead's FoB0/FoB1 PN511 overnight; free
after the lead pairs the morning sessions, Bob's call.
