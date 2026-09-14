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
6. **`ps` is authoritative, `pgrep` is not** — it has misled twice, including matching its own
   ssh command line.

## Priorities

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

### 7 — Servo design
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
