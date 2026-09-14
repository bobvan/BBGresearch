# State of play, 2026-09-13 — read this before starting work

*Written at the point where this project goes from one agent to three. It is the prioritised
picture: what is settled, what was retracted, what to do next and in what order. Superseded by
later entries in `docs/measurements/`; when they conflict, the measurement wins.*

**First reads, in order:** [the silent-failure gotchas](../reference/agent-handoff-gotchas.md)
— every item has already cost a wrong result; then
[the comb explainer](../reference/frequency-comb-to-time-comb.md) for what the technique
actually is; then [the retraction index](../README.md).

## The bench right now

- **One** X310 + WBX, one RTL-SDR (`BBG2`), one i226 PHC generating comb + PPS, **AtomiChron**
  GNSSDO as reference. A second X310, Pi, NIC and antenna arrive over the coming week.
- Antenna is a **VHF dipole** — the wrong antenna for the UHF work that now matters most. A
  directional UHF antenna is on the way; see *Priority 2*.
- `tools/radiolock.py` enforces one holder per radio. **94 scripts open the USRP and all 94
  now acquire first** — check `python3 tools/radiolock.py --status` before assuming anything.
- Radio is currently **free**.

## Settled (do not re-litigate)

- **PN511 works as the ambiguity rung.** ATSC Field Sync correlates at 28–31σ on UHF ch22/24,
  and it is **coherent with the pilot** (1.6σ and 0.5σ on two channels whose clock errors
  differ 15-fold) — so resolving it does tell you which pilot cycle you are on.
- **A strong pilot says nothing about the payload.** ch10 has a 22.7 dB pilot and *no*
  detectable 8-VSB payload. Predict the payload from the pilot's 6.9% power fraction before
  believing a channel is usable.
- **The ~45 ns two-level epoch effect was the M600's PPS**, not the i226. Gone on the
  AtomiChron over 225 min; the M600 reproduced it in 19 min with the matched script.
- **Comb fringe slips are caused by a weak pulse, not the comb.** 20.6% slip rate in the
  lowest pulse-sigma decile vs 0.3% elsewhere. Gate on pulse sigma ≥ ~15.
- **Rosum (priority 2001) already covers** the GNSS-referenced monitor network publishing
  transmitter clock offsets over the Internet, *and* the indoor case. Our novelty is **indoor
  timing with an absolutely calibrated receiver at a surveyed site** — not "broadcast indoors".

## Retracted (the record keeps these deliberately)

- **The PN511 bandwidth cliff.** "Zero detections below 3 MHz, so an RTL-SDR cannot carry this
  rung" used a **brick-wall mask** and was wrong by 2× in bandwidth. Tapered, detection is
  graceful and survives to 2.0 MHz; one dongle reaches 12.0σ.
- **"Rosum was position, not time."** Too strong — they claim PNT including timing. The
  distinction that survives is structural (over-determined solve vs surveyed single site).
- **Two "slowly varying bias" numbers in the differential**, both arithmetic artifacts. See
  below.

## Standing rules earned the hard way

1. **A brick-wall spectral mask is a bug here, not a simplification.** It overturned two
   results in one day — destabilising peak *position* once, suppressing peak *height* and
   manufacturing a cliff the other. Always taper (Tukey, ~0.25 MHz edges).
2. **Peak height is trustworthy; peak position is not.** Any timing estimator needs a rejecting
   line fit, a tight re-search, zero-padded interpolation, and a MAD scatter reported beside
   the RMS.
3. **Never do nanosecond arithmetic on an absolute Unix epoch** — float64 quantises at 238 ns.
4. **Use the TDEV slope, not lag-1 autocorrelation, to name a noise type.** Lag-1 said "white"
   where TDEV said flicker, and sent a day's diagnosis the wrong way.
5. **Generate reference sequences at run time; never retype them.** A wrong PN511 correlates to
   noise and is indistinguishable from an absent signal.
6. **Wait on an ARTEFACT, never on a process match.** `pgrep -f <script>` matches its own
   command line, and over ssh the remote shell's argv contains the pattern, so the match
   succeeds whether or not the job runs. **Three strikes in one day**, in both directions: a
   loop that spun 10 hours after its job finished, and a waiter that reported a run had started
   when it had not — which would have silently cost a 3.6 h overnight baseline had `ps` not
   been checked for an unrelated reason. `tools/waitfor.py` has **no process mode**; use it, or
   check `ps`. A rule this reliably forgotten needs to be made impossible rather than
   remembered.

## What the night of 2026-09-13 changed

*Caleb's overnight campaign. Recorded here because it changes what is settled, not what is
prioritised — and because the distinction is easy to lose.*

**Settled, and measured rather than inferred.** The comb's period must be an exact
integer-nanosecond divisor of one second. Demonstrated on a matched pair chosen so nothing but
the divisor could differ — 25000 vs 25005 Hz, 224 lines each, ambiguity and coherence equal to
0.2%:

| comb | per_ns | 1e9 mod | predicted | measured |
|---|---|---|---|---|
| 25000 Hz | 40000 | 0 | 0 ns/s | **−0.004 ± 0.004 ns/s** |
| 25005 Hz | 39992 | 40 | −40 ns/s | **−40.036 ± 0.046 ns/s** |

0.8σ from prediction, sign included — the 40 ns remainder puts the edge 40 ns *early* each
second. **One startup assertion, `1e9 % per_ns == 0`, retires five separate concerns**: phase
residue, re-arming, `--align`, the 450 kHz rejection, and requested-versus-realisable frequency.

**The 8.6 µs answer changed twice before settling.** It was never the AtomiChron and never the
comb's arming phase — it was a **stale `set_time_next_pps` latch**, called once at startup while
the reference was physically changed underneath it. The epoch stepped **105 seconds before** the
PHC was disturbed at all, which excludes both the servo and the comb on timing alone. Both wrong
versions are kept in the record, including one written as a `RESOLVED` banner over an already
refuted conclusion — a half-correction committed in the document about silent failures.

**Three documented claims fell.** The comb does *not* ignore phase steps (both PEROUTs are
SYSTIM-referenced and move together, so design A loses a cost it was charged); `--align` is a
no-op for any period dividing one second; and the unexplained 8.6 µs was never the AtomiChron —
it was a stale `set_time_next_pps` latch, called once at startup and never refreshed while the
reference was physically changed underneath it.

**Two new silent-failure modes**, bringing the catalogue to six: `ts2phc` reporting `s2`
throughout a ±100 ms excursion (state is not magnitude), and the stale latch above, which
silently invalidates every absolute number after any mid-run reference disturbance.

### What it did NOT buy — and this matters for the abstract

**Nothing in the night measured the receiver's contribution.** Every null says the *injector*
is innocent, and the single positive result is about a *latch*. The absolute-delay question the
comb+PPS abstract actually rests on — an externally verified figure, which still means the TICC
— is exactly where it was.

What the night bought is that **the instrument no longer moves under us**, which is a
precondition for that work rather than the work itself. Priority 4 below is unchanged in rank
and more load-bearing than before, because there is now less excuse for the gap.

## Priorities

### 0 — ANSWERED 2026-09-14: the floor is not pickup

Pre-registered three-way load test, 907 measurements over 12 interleaved phases, zero failed
captures. Load off: epoch sd **3.208 ± 0.292 ns**. Load on: **3.360 ± 0.397 ns**. Difference
**+0.152 ± 0.201 = 0.76σ**, and **no step at the phase edges** — the fast discriminator. The
load was real (+9.9 °C on all six cycles), and pickup at the 2026-09-09 magnitude would have put
the loaded scatter at 9.30 ns. 95% upper bound on any load-induced increase is +17%, against
+190% for the precedent.

*Worth keeping: the **mean** moved −0.85 ns under 10 °C (≈ −0.085 ns/°C) while the scatter did
not. Same structure as the 2026-09-09 case with the roles swapped — there load added noise
without biasing, here it biases without adding noise. Immaterial at 3 ns, real below 1 ns.*

So the servo was promoted to leading suspect — **but priority 7 is now gated, see below.**

### 0b — Turn the `comb−pps` log into an actual check *(cheap, protects everything else)*

`comb−pps` is **structurally pinned at zero** whenever `1e9 % per_ns == 0`, which makes every
departure self-classifying: an **integer multiple** of the 15625 ns ambiguity is a cell slip, a
**fraction** means something moved the grid, a **steady slope** means the divisor was violated.
Spec: [the comb–pulse offset monitor](../design/comb-pulse-offset-monitor.md).

**What exists:** the startup assertion is live (`phcout.py` refuses to arm on a divisor
violation), and 7 scripts log `comb_pps` separately.

**What does not:** **95 of 102 scripts that open the USRP do not log it**, and nothing alarms on
it anywhere — the classification table is applied by a human who happens to look.

**Scope deliberately:** do *not* retrofit 95 scripts. Cover the ones that produce numbers we
would quote; for the rest a missing column is honest about what was not checked. Thresholds from
measurement: healthy is |comb−pps| ≲ 15 ns (3σ of a 4.3 ns scatter that is mostly pulse-location
noise, not grid movement); a slip is 15625 ns, or **3625×** that scatter, so the two cannot be
confused. The slope check is a backstop for arming paths that bypass `phcout`.

### 1 — RTL-SDR noise figure at UHF *(no new hardware; highest information per hour)*
This decides the cheap-node question and nothing else does. Bandwidth is *not* the constraint —
one dongle covers enough. The open question is whether the R820T2 can see the ATSC payload at
all at UHF, given it is noise-figure-limited at VHF. **One dongle on ch22, apply the deficit
metric, report how far under the noise the payload sits.**

### 2 — The directional-antenna before/after *(needs Bob's hardware)*
Already a prediction, not an upgrade: timing is multipath-limited at ~19 ns within a capture
and ~250 ns capture-to-capture, with **flat TDEV, so averaging does not help.** A directional
UHF antenna should collapse the differential residual by roughly its front-to-back ratio while
leaving the SNR-limited within-capture scatter alone. **If it does not move, 250 ns is the
transmitters** and broadcast-differential timing has a hard correction-latency budget that
belongs in the BBG design. Willis and Hancock are ~2–3° apart in azimuth from the suburbs, so
one directional antenna covers both sites.

### 3 — Notch the pilot and re-compare the sub-bands *(cheap, half an hour)*
The upper 2.4 MHz beat the lower by 21.1σ to 12.0σ. The lower half contains the pilot, whose CW
line inflates the MAD the σ is normalised against, so some of that gap may be a normalisation
artifact. If it survives a notch, tuning deliberately *off* the pilot is free performance.

### 4 — External absolute-delay verification via TICC *(needs hardware)*
The one thing a calibration reviewer will ask for, and the gap the whole PTTI abstract claims
to fill. Our figure is self-consistent across four rates and two receivers but tied to no
external standard.

### 5 — The single-transmitter surveyed-site case *(never measured)*
Structurally the distinctive BBG case — one transmitter, known position, no redundancy to
absorb receiver delay. Everything measured so far uses strong signals and latterly two
transmitters, so the case that makes BBG different from Rosum is the one case with no data.

### 6 — Honest comparison against the real competitors
A resilience story that has not been compared against **a rubidium in the rack**, PTP over
fibre from a site with sky view, and White Rabbit is not yet an argument. This is analysis, not
measurement.

### 7 — Servo design *(GATED: establish loop reproducibility first)*

The load test promotes the servo to leading suspect, but **lag-1 autocorrelation spans 0.012 to
0.572 across four windows**, including one with no load cycling at all — so the loop is not the
same between runs. **Tuning against a characterisation is meaningless if the loop is not the
same next week.** Establish reproducibility before tuning anything.

Two things already known without tuning: **ζ = 0.639** from linuxptp's documented defaults
(nobody chose it — it is what you get by not setting anything), and the loop provides **no noise
averaging** (Σh² = 1.11, N ≈ 0.9 — it slightly amplifies). The lever for averaging is **loop
speed at constant damping**: 10× slower gives N ≈ 17.
Limits everything beyond a few ms, and is on stock linuxptp defaults with no tuning. Visibly
under-damped. Control theory, not radio.

## Suggested split

- **Caleb (SDR calibration / PTTI abstract):** priorities 1, 3, 4, 7. Start with
  [the comb explainer](../reference/frequency-comb-to-time-comb.md) — it is the abstract's
  argument in miniature, including where it is weakest.
- **Survey (broadcast survey talk):** the sharpest contribution is
  **carrier-strength-is-not-payload-strength** — 47 FM channels above threshold with none
  usable, and a 22.7 dB pilot with no payload behind it. The talk is *methods and pitfalls*,
  not a survey; our data are worked examples, not the claim. Read `docs/README.md`'s retraction
  index first: several headline results here were overturned and the survivors only mean
  something against that record.
- **BBGresearch (the lead):** prior art, prioritisation, the BBG architecture questions, and
  holding the radio. (`main` is the git branch this worktree tracks, not the agent's name.)
