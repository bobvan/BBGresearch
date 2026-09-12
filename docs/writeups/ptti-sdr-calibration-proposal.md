# A PTTI proposal on comb+PPS calibration of SDRs — reassessed

*2026-09-12. Supersedes the per-topic verdicts in `ptti-ion-venue-fit.md`, which remain
correct on venue fit; what has changed is our own readiness, and the framing.*

## The reframing is right, and it is the important move

The proposal to pitch **SDR timestamp calibration** rather than BBG is correct, for a reason
worth stating plainly: **BBG's novel claims have no data behind them yet.** There is no
metro-area network, no NTRIP sharing of observations, no indoor multipath stability
measurement, and no prototype clock. A BBG paper today would be a vision statement with
borrowed instrumentation results.

The calibration work is the opposite: it is almost entirely results, it stands without BBG,
and it serves everyone who timestamps a signal with an SDR — which at this venue is a
growing fraction of the room.

## Yesterday's three prerequisites are now met

`ptti-ion-venue-fit.md` named exactly what topic A lacked. All three have since been done:

| prerequisite | status |
|---|---|
| "Finish the epoch step — the pulse must actually pin the comb's epoch" | **done.** Pinned on BasicRX (23.2 ns across rates), then on a dongle with no timestamps, then end-to-end at 2–12 ns |
| "Apply it to a real broadcast signal" | **done.** AM 720 kHz, WWV 10/5/2.5 MHz, ATSC pilot at 192 MHz |
| "Run long enough to plot TDEV" | **partly.** 7 hours, 49 blocks, ~1215 simultaneous captures across three frequencies — a real campaign, but not their 22 days |

And three things that assessment did not anticipate:

- **Two external-truth closures** on signals this lab does not control: WWV to **+0.12 ppb**
  and a GNSS-locked ATSC pilot to **+0.0002 Hz at 192 MHz**.
- **The DDC LO phase term** — arbitrary on every capture for a tuned receiver, and removable
  by the comb's common-mode phase. This is what took the cross-receiver comparison from
  347 ns to 11 ns and is the single most useful thing we found.
- **A map of where the method stops working**, measured from 2.5 MHz to 192 MHz.

## Prior art: the technique is not ours to claim

Checked today rather than assumed. Comb injection for receiver delay calibration is
**established**:

- **Comb-generator group-delay measurement of frequency-converting devices** (IEEE) — a comb
  into a receiver to measure RF-to-IF group delay, explicitly convenient for tracking group
  delay against LO tuning without access to the LO.
- **US 8837653, "High frequency signal receiver with self-calibrated group delay
  compensation"** — injects a multi-tone calibration signal *at the antenna interface* and
  compensates using FFT phase values. That is our injection point and our estimator.
- **Frequency Phase Transfer** (arXiv 2511.22161) — injects phase-coherent combs into
  receivers to track delay in the receiver signal path.
- **VLBI phase-cal** — the same idea, decades old, and already in our notes.
- **SDR-based absolute calibration of GNSS receivers** exists in the literature.
- Geodetic receiver absolute calibration reaches **1.1 ns per frequency, 1.6 ns two-receiver**.

Two consequences, both important:

1. **We cannot pitch "inject a comb to calibrate a receiver" as novel.** A reviewer who knows
   this literature would reject that framing immediately, and rightly.
2. **Our numbers are competitive, not record-setting.** 2.0–2.9 ns (X310) and 5.7 ns (dongle)
   sit near the 1.1–1.6 ns of dedicated geodetic calibration. The story is not precision. It
   is *what* is being calibrated and *how cheaply*.

## What is defensibly ours

1. **Comb and pulse as one observable.** The comb gives fine phase and the frequency scale;
   the pulse resolves the comb's ambiguity. The prior comb work does delay and coherence
   *tracking* — it does not produce an absolute epoch. Adding the pulse is what turns a
   relative delay into a timestamp.
2. **The DDC LO phase is arbitrary per capture, and the comb's common-mode phase removes
   it.** The fringe *delay* is a phase slope and is blind to a phase common to all lines,
   which is exactly what an LO error is. This is specific to software receivers that
   re-initialise their digital LO, it is distinct from group-delay equalisation, and we have
   not found it stated anywhere.
3. **The two-parameter model, and a cautionary result with teeth.** The LO is not where you
   asked (−8.7 Hz on the dongle), and — the useful part — **an error in the assumed comb
   frequency is absorbed invisibly into the fitted scale**. Our 64 kHz comb was silently
   +64 ppm and produced WWV at exactly −640 Hz with a 0.3 mHz fit residual: a perfect fit and
   a precise wrong answer that nothing internal to the measurement could detect. That is a
   genuinely useful warning for anyone doing this.
4. **Direct sampling versus LO mixing, measured side by side** — comb epoch 4.4 ns against
   8.1 ns, on the same signal and the same clock.
5. **The limit map.** Carrier-phase timestamping works while the carrier period exceeds the
   epoch uncertainty and fails when it does not: resolved at 10 MHz (100 ns period, 5.69 ns
   agreement), wrapped at 192 MHz (5.20 ns period, 1.25 ns against 1.50 ns by chance).

## Proposed shape

**Title** — *In-Situ Absolute Timestamp Calibration of Commodity Software-Defined Radios
Using an Injected Comb and Pulse*

**Thesis** — the map from an SDR's sample index to absolute time has fixed terms (DDC group
delay, RF path) and variable terms (LO phase, epoch, sample-rate scale), none of them
vendor-calibrated. Injecting a comb and a pulse from a disciplined clock measures all of them
in situ, on the deployed receiver, through its own antenna path.

The opening should quote the BPS paper's own deferral — *"all delays in the transmission
chain will require absolute measurement, calculation, or calibration… These issues are
reserved for future study"* — and then answer it.

1. Problem and gap; decomposition into fixed and variable terms.
2. Method: comb for fine phase and scale, pulse for the ambiguity, the two-parameter model.
3. Validation on an instrumentation SDR against a GPSDO: 2.0–2.9 ns, with the 23.2-sample
   DDC group delay confirmed at four sample rates.
4. Transfer to commodity receivers; direct sampling versus tuned; the LO-phase term.
5. External truth: WWV and a GNSS-locked ATSC pilot.
6. Limits, including the negative results.

## What is still missing

- **More receivers.** "A variety of SDRs" currently means two dongles, a BasicRX and a WBX.
  Bob has one or two more; adding them is cheap and directly strengthens the claim.
- **A longer campaign.** Days rather than hours, to plot TDEV against the curves this venue
  expects.
- **A second reference.** The SXT-D would show the result is not M600-limited. Our data
  already bounds the M600 (2.7–2.9 ns within 9-minute blocks), but a reviewer will ask.
- **An externally verified absolute delay.** This is the real gap. Our DDC figure is
  *internally* consistent across four rates, but nothing ties it to an external standard —
  and for a calibration paper that is the obvious question. A calibrated cable or a
  time-interval counter measurement would close it.

## Verdict

**Yes, propose it** — and propose it as a calibration-and-characterisation paper, not as a
new technique. The venue has the session, its own recent papers name the gap, and we now have
the results the earlier assessment said we lacked. The two things to fix before submitting
are the receiver count and the externally verified delay; both are small and neither needs
BBG to exist.
