# Network GNSS in London: one clock steered only by another site's broadcast observations (2026-12-10 to 12)

*The clock class in the title was called **remote GNSS** until 2026-12-26 (GLOSSARY, *Local · network*); the file
name keeps the old name so that links hold.*

**The lead (the steering loop, the sequences, this page) and Survey (the DAB observations and their pairing).
MEASURED unless marked [D] derived or [A] assumed. Preliminary: one pair of sites, one crystal, three days.**

Bob's question, 2026-12-10: *"Can we do some actual remote holdover tests where we don't discipline the clock from GNSS at
all and just measure our software clock's offset?"*, and then: *"I want TimeHat's clock steered with observations from
LonSky, but the steering should happen with a loop on TimeHat."* This is the **network GNSS** clock class (the charter's *remote GNSS* tier): a clock
without GNSS takes UTC via GPS from a clock that has it, through signals of opportunity both can hear.

## Result

**A clock steered only by paired DAB observations from a second site held 0.63 µs rms against its own GNSS (range −3.68
to +1.13 µs) for 8.25 hours. In the hour before, free-running on its last frequency, the same clock drifted 28 µs; had
it coasted through the steered night at its hand-over frequency it would have ended about 192 µs off [D].**

| run (UTC) | free run, 1 h unless noted | steered from the other site | DAB observations against truth, steered phase |
|---|---|---|---|
| night 1, 12-10/11 | 3 h: 39 µs rms, end **+75.0 µs** | 7.5 h: **9.2 µs** rms (−18.7 to +9.3 µs) | 31 corrections, sd 0.87 µs |
| run 1, 12-11 08:36 | 3.4 µs rms, end +7.1 µs | 1 h: **5.5 µs** rms (−9.4 to +2.6 µs) | 29, sd 1.78 µs |
| run 2, 12-11 11:57 | 2.4 µs rms, end +4.8 µs | 1 h: **0.85 µs** rms (−2.2 to +1.5 µs) | 23, sd 0.93 µs |
| run 3, 12-11 15:10 | 8.0 µs rms, end +17.4 µs | 1 h: **0.46 µs** rms (−0.88 to +0.69 µs) | 24, sd 89 ns |
| **overnight, 12-11/12** | 12.4 µs rms, end **−28.5 µs** | **8.25 h: 0.63 µs rms** (−3.68 to +1.13 µs) | 202 used, 2 rejected, of 204; **sd 102 ns** |

On its own GNSS, settled, the clock under test sits at about 30 ns rms (28 to 39 ns across the baselines).
The overnight steered run by hour: 355, 573, 1251, 401, 267, 900, 384, 182, 108 ns rms. The one-hour free runs ended
between 4.8 and 28.5 µs off, in both directions; 28 µs is the largest, not the typical one.

**Read the table as a development record, not five equal trials.** Each run changed something, named below. Run 1 did
*worse* than its free run; the reasons were found the same day and are part of the result.

## What was measured, and against what

- **The clock under test:** TimeHat at FiL1 (indoors): a Raspberry Pi 5 with an Intel i226; its PHC puts out the watermark
  (1 Hz PPS on SDP0, 32 kHz comb on SDP3). Normally disciplined by `tools/tm2servo.py` (kp 0.704, ki 0.256) from its own
  u-blox F9P's UBX-TIM-TM2 time mark of the SDP0 pulse.
- **Truth:** that same TIM-TM2 phase, **logged every second and never applied** during a test. So GNSS was present and
  measured throughout; "loss of GNSS" means the servo was stopped. Every figure in the result column is this phase.
  Checked (Caleb, from the archive): in all six truth files accEst 31 to 38 ns, every mark valid, no gap over 2.0 s, largest
  one-second step 29 ns; the loop only logs the time mark while steering and the pairing never reads it. **Two limits:**
  (a) truth's ZERO is the baseline's: any constant offset of that receiver, antenna and cable is common, so the result is
  "held to where its own GNSS had it", not absolute time; (b) the "30 ns rms on its own GNSS" is the servo's in-loop
  residual against the same receiver, a floor of the loop, not an accuracy. Truth and every observation hang on the SAME
  SDP0 edge, so the claim is about the clock's PPS output (Hardy). **The best independent evidence:** through the −3.7 µs
  excursion the DAB observations read truth to +2 to +147 ns while it moved 3 µs: two GNSS receivers at two sites
  agreeing on one clock.
- **The reference clock:** LonSky at FiL0 (on a roof): a Pi 5 with an Intel i210, PHC disciplined to its own F9P throughout.
- **The observations:** DAB multiplexes (blocks 11A to 12C) captured at both sites in the same UTC second, each capture
  timing the DAB frame against that host's own PHC PPS, which is in the same capture (Survey's `dab_pps`; RTL-SDR Blog V3
  at FiL0, Airspy R2 at FiL1; a 30 s sequence: PPS segment at 55.008 MHz, the DAB block, PPS segment again). The pair
  difference, less a per-block bias learned while the clock under test was on GNSS, estimates the truth quantity.
- **A phase of a test** is one of: *baseline* (own GNSS), *free run* (servo stopped, frequency frozen at the servo's mean
  output of the last 120 s or 300 s; nothing steers), *steered* (servo stopped; a loop on TimeHat sets the PHC's frequency
  from the observations). **Nothing ever stepped the PHC or touched the pins;** the watermark kept running, so a capture
  during a test measures the drifting clock.
- **Baselines end on evidence** (from run 1 on): over the last 300 s of the GNSS servo, at least 280 samples, every
  phase within 100 ns, the mean within 30 ns, the frequency output spanning no more than 10 ppb, and observations fresh.
  After a one-hour test the servo met that in 5 to 9 minutes.

## What changed between runs, and what each change was worth

| | observations | loop | what it showed |
|---|---|---|---|
| night 1 | one per 10 min, computed on the workstation; PPS edge to 4 samples | a PI (30 min proportional, 2 h integral) | the estimates tracked the free run (fit slope 0.997, residual sd 1.2 µs, 15 pairs); the loop was too slow for this crystal |
| run 1 | every 2 min, **paired on TimeHat** from LonSky's files; fixed one-hour calibration | two-state Kalman filter, slow (q 0.05 ppb/√s, τ 600 s), wide prior | worse than coasting: retuned on one calm hour, then the crystal's rate moved 46 → 30 ppb |
| run 2 | same estimator; **bias tracked while on GNSS, frozen at loss**; 12A excluded | q 0.2, τ 300 s, 3σ gate, **prior from the lock state** (100 ns, 2 ppb) | 0.85 µs with the crystal moving 33 to 47.5 ppb; replay says the observations now limit it |
| run 3 | **PPS edge timed to a fraction of a sample** | unchanged | observations 20× better; the loop's 0.46 µs is its own handling of late observations |
| overnight | error bars floored at 150 ns; bias from 8 pairs | **late observations carried forward**; a rejected reading re-opens the filter only if a *different* block agrees | 0.63 µs over 8.25 h, through two crystal events and a gap in the observations (no capture between 23:12 and 23:28Z served) |

### The observation error was our own capture method (Survey)
Until 14:04:33Z on 12-11 `dab_pps` placed each PPS edge on a 4-sample grid (about 2 µs). The receiver's sample rate, taken
from two edges 25 s apart, therefore came out in steps (the logs show only three values at FiL0 and two at FiL1), and
each step moved every block's timing together by about 0.9 µs. That produced a common offset that grew through the
morning and a slow "bias wander" first blamed on the broadcast networks: LonSky's own all-block series moved ±0.4 to
0.9 µs while its clock was locked, which six independent networks cannot do. With the edge timed to a fraction of a
sample, on five kept raw sequences the rate spread fell from 0.085 to 0.013 ppm (four of the five are archived), and
against truth the observation error fell from **1.78 µs (run 1: 30 observations in its free run, and 29 in its steered
hour) to 75 ns (run 3's free run, 25 observations) and 102 ns (overnight steered run, 204; this last and the per-block
figures below are the lead's scoring of Survey's observations against the TM2 truth, reproduced by Caleb)**. Per block overnight, mean and sd of the error: 11A +76/39, 11B −20/29, 11D +198/122, 12B +56/59,
12C −6/29 ns. So the per-capture noise is tens of ns and the residual is a per-block bias of up to ~200 ns; all four
errors over 400 ns are block 11D's, so per-block bias drift is the next limit on the observations.

### Block 12A is two-state, and is excluded
Block 12A's pair difference switches between two values many error bars apart (the size is withheld under the site rule:
it is a between-site timing difference). The likely cause [A] is one site's receiver changing which transmitter of that
single-frequency network it locks to; both sites' transmitter-identifier (TII) results are archived, and the test has
not been done. One such reading moved
the filter's state by microseconds in a dry run before the block was excluded. Excluding it leaves a 4-minute hole in
every 12 minutes; the largest crystal event of the night began in one.

### The loop: five mistakes, four found by replay on the run's own data and one by the reviewer
A replay drives the same filter code with the run's real crystal rate (from truth and the applied frequency) and its real
observation errors. It reproduced each run before any fix was credited: 5.2 µs for run 1 (5.5 measured), 541 ns for run 3
(464 measured), and the overnight at 631 ns rms and 3561 ns worst (628 and 3683 measured; Caleb). **Two cautions:** the
replay seeds the filter with the true initial rate, where the real run starts from the servo's mean with a 2 ppb prior;
and every "would have" figure below is IN-SAMPLE, tuned on the hour it is scored on.
1. **Tuned on one calm hour.** The crystal's natural rate was steady to 4 ppb in run 1's free run and then moved 16 ppb in
   the steered hour. *Never tune a loop on one hour of one crystal.* The same hour replays at 1.6 µs with the later
   settings.
2. **A prior of ignorance at hand-over.** At the moment GNSS steering stops, the clock is within ~50 ns and its rate is
   known to ~2 ppb. Telling the filter otherwise let the first observation move its state by 3.3 µs.
3. **Late observations used as current.** An observation reaches the filter about 127 s after its capture (the analysis
   time). The filter now carries it forward by the movement it expects over that interval. Run 3's hour replays at
   about 300 ns with that, against 541 ns without.
4. **A gate that could lock out, or be talked round.** A rejected observation re-opens the filter when a second one
   agrees; after 12A, the second must come from a different signal. Both directions are in the tool's self-test.
5. **The 3σ gate rejected only true readings (Caleb).** Both overnight rejections were block 12C observations with a
   +2 ns error; the second was a correct reading of the midnight excursion, refused four minutes before its −3683 ns
   worst. With the gate at 4σ or wider the night replays at 572 ns rms, worst 3167 ns (in-sample). The gate was
   tightened to defend against 12A, which was then excluded anyway.

The truth chain's scale and sign were checked, because the crystal's wander looked suspicious (the actuator itself is a
digital register, exact by construction): at each clean step of applied frequency, the clock's drift rate should change
by −1 ns/s per ppb. Overnight, 65 steps: **−1.00 ± 0.05** (Caleb's regression; runs 1 to 3: −1.02 ± 0.08, −0.94 ± 0.09,
−0.82 ± 0.18 on 13, 9 and 11 steps; the lead's first figures, −0.93 and −0.99, lacked their uncertainties).

## What limits it now [D]
- **The crystal between observations.** Overnight its natural rate (5-minute means, derived from truth and the applied
  correction) ran in a sawtooth between 19 and 38 ppb with a cycle of about 3.3 h: a climb over 2 to 2.5 h, then a fall of about
  15 ppb within 20 minutes, twice (14.8 ppb from 23:50Z, the −3.7 µs excursion, and 15.8 ppb from 03:08Z; Caleb). Over all the tests it ranged 16 to
  51 ppb. TimeHat sat on a desk beside a radiator and a window (Bob), which fits a thermostat cycle [A]; no temperature or
  fan log exists, and both should be logged next time.
- **Part of the short-term wander is the test's own cadence [M, Caleb]:** folded on the capture cycle, the rate shows a
  120 s line of 1.22 ppb peak to peak overnight (2.2 ppb in run 3; a 600 s line of 5.6 ppb on night 1's 10-minute
  cadence), i.e. the two-minute analysis on TimeHat disturbs the crystal or the time mark (Hardy's suspect: fan and CPU
  bursts). It is worth only about 15 ns of phase, so it is not what limits 0.63 µs.
- **Latency and cadence:** one observation per two minutes, two minutes old. **No floor is established:** the overnight's
  hours ran from 108 to 1251 ns rms with the crystal's state, and the setting that replays run 3's calm hour at 302 ns
  replays the overnight at 958 ns. The observations themselves (100 ns) are no longer the limit.
- So the levers are a steadier oscillator, faster analysis, or more signals per minute, in that order of likely gain.

## What this does and does not show
- **Shows:** the network-GNSS data flow end to end at two real sites: observations made at both, exchanged between the two
  Pis directly, paired and filtered on the clock under test, steering its PHC by frequency alone; and that DAB common view
  between these sites, on consumer receivers, gave about 100 ns per two-minute capture over one night, with the biases
  learned against GNSS until its loss (per-capture noise within a block 30 to 120 ns; the rest is frozen-bias error).
- **A holdover aid, not yet time transfer to a clock that never had GNSS.** Each block's bias contains the whole
  between-site path and equipment delay, and was learned from the steered clock's OWN GNSS minutes to hours before the
  loss. The indoor case, a clock with no GNSS of its own, needs that bias from somewhere else (a calibrated receiver
  delay and a known path); nothing here shows it.
- **GNSS was withheld, not lost.** The receiver kept its fix; nothing tests re-acquisition, a real outage's start, or a
  spoofed fix.
- **The biases were learned against GNSS** until the moment of loss and then frozen. They held for 9.4 h overnight (the
  largest per-block mean error 198 ns). How long they hold beyond that is not measured.
- **Unequal durations.** The free runs were 1 h (3 h on night 1) and the steered runs up to 8.25 h, so "28 µs against
  0.63 µs" compares an hour of coasting with a night of steering, in the steering's disfavour. No 8-hour free run of this
  crystal exists; night 1's reached 75 µs in 3 h. The like-for-like figure is derived, not measured: integrating the
  crystal's measured rate over the steered night against its hand-over frequency gives **+192 µs at the end** [D] (182 to 202 µs for a ±5 % uncertainty in the frequency control's scale; Caleb).
- **One signal class.** LF (eLoran, the time-signal stations), DVB-T and FM were captured in pairs but not used in the loop:
  their observables were not real-time ready. Five DAB blocks carried it.
- **Not bbgld or bbgnd.** The loop is a test script (`tools/remote_gnss/`); it has no arm biases as filter states, no
  source trust, no network solve. The lessons above are requirements for those.
- **Sample:** one pair of sites, one oscillator, one receiver pair, three days in December.

## Known defects in the data
- ⚠ **Added 2026-12-15 (Survey):** each host's frame phase was computed with the Unix second as a float64 (238 ns
  resolution) before the modulo; the median over ~200 frames dithers that rounding and does not remove it. Measured
  afterwards at FiL0 on 39 captures: exact minus float = +40 ns mean (common, removed by the pair difference and the
  per-block bias), 20 ns sd per host per capture, so about 28 ns sd per pair [D: TimeHat's half assumed alike; it cannot
  be re-measured]. It is INCLUDED in every observation error on this page, so those figures stand as measured and are
  slight upper bounds (75, 89 and 102 ns would be about 70, 84 and 98 ns without it). Fixed 2026-12-14 17:34Z. The
  recognisable form of the trap: a Unix time added to a sub-microsecond quantity before a modulo; take the modulo on
  the integer second first.
- Observations before 14:04:33Z 12-11 carry the 4-sample edge error (night 1, runs 1 and 2).
- Overnight, 21:40 to 23:12Z: each block's bias was taken over a shrinking set of baseline pairs (a 3-hour age limit
  wrongly applied to a frozen bias), adding steps of up to a few hundred ns; then the feed fell silent: the last
  observation written was the 23:12 capture (at 23:14:58Z) and the next lines came at 23:28:06Z, back-filled from the
  captures in between. Fixed at 23:28:06Z without stopping the run; the loop coasted within 0.65 µs. The night can be recomputed with correct
  frozen biases from the archive.
- Night 1's corrections were computed on the workstation, not on the clock. Block 12A was dropped throughout; 12B only
  from 22:48Z, so it is in the 15-pair free-run fit (reading about 2.4 µs high), and one 12B correction was sent by hand
  at 22:49:00Z for the rehearsal.
- After any change to the estimator, observations resume only when each block again has three baseline pairs (about
  40 minutes at the two-minute cadence). Run 1's observations are in `obs_morning_20261211.csv`, the later runs' in `obs.csv`.
- Run 1's refreshed biases were never applied (the hand-over trigger watched the wrong log file).

## Where the data is
Private archive (it holds between-site timing at full precision): `~/bbg-archive/london-remote-gnss-202612/` on the
workstation, with `SHA256SUMS`: `timehat-holdtest/` (truth, loop logs, sequence logs, phase history), `survey/` (every
DAB result at both sites, the paired raw for runs 2, 3 and the overnight, the PPS-timing test raw, scripts as run, a
README of defects), `analysis/` (replays and slides). The loop's tools as run: `tools/remote_gnss/`. **Survey's capture
and pairing code (`dab_pps`, `obs_pair2.py`) is not in this repository**; it is in the private archive's `survey/scripts/`.
