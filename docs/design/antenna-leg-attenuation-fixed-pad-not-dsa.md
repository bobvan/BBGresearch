# Attenuation on the antenna leg: a FIXED pad per site, never a DSA — and why 8 bits is not what deafens us near the towers

**Decided by Bob, 2026-10-02**, while designing the prototype BBG clock hardware: *digital step attenuators
(DSAs) go on the comb and PPS legs; the antenna→injection path gets a fixed pad chosen per site, not a DSA.*
This page records the reasoning and the two questions that produced it. Confidence is marked per claim:
**measured** (run9, `2026-10-02-run9-fob1-first-overnight.md` §3d), **derived**, or **assumed**. It closes the
open alternative in `board-outline-and-enclosure.md` field requirement 4 ("a pad footprint *or* a digital step
attenuator the daemon sets") in favour of the pad, and it is the design-side counterpart of
`injector-level-budget.md`'s third element.

## 1 · The question that started it

FoB1's UHF is ~29 dB hotter than FoB0's on the UHF whip (measured: ch22 in-channel power at the antenna port,
run9 vs run7). The injected comb, *assumed* fixed at the port (⚠ 2026-10-05: unmeasured at FoB1 — run9 §3d; a watermark-leg shield resonance was briefly named as a rival and WITHDRAWN the same day, a test-source artefact), went from 15.7 dB over the 8VSB floor to ~14 dB under it, and
`nightscan` backed the tuner gain off 14 dB with the ADC still at the rail. Bob: *if sites like FoB1 exist, do we
lose anything significant by a fixed pad between antenna and injection, versus boosting the UHF comb into the
range of the hot TV?*

### Answer: essentially nothing — the attenuation was already happening, after the comb

**Measured.** The AGC was applying 14 dB of attenuation anyway, *inside the tuner, after the injection point*,
where it scales comb and TV together and the comb dies. A 15 dB pad between antenna and combiner applies the same
attenuation *before* the injection point, where it hits only the TV; the gain returns to its FoB0 value, the ADC
loading is what it was at FoB0, and the comb is back at its FoB0 contrast. **The choice is not "pad vs. no pad"
but "attenuate before the comb or after it."** A hot site was never going to see those 14 dB.

**What the pad does cost (derived):**

- *Channels whose median is the receiver's own noise.* For a strong channel "pilot over median" is set by the
  station's own 8VSB payload and a pad leaves the ratio unchanged; for a weak channel the median is receiver noise,
  so the pad lowers the pilot and not the floor. At FoB1 that is ch9/13/26/28 at 10–11 dB over an 8 dB gate on a
  shared whip — the thing to check after the pad is stepped, and why the first value is 15 dB not 20 (Caleb).
- *The positioning corollary, not the timing one.* A hot site is hot because of co-sited full-power towers; the pad
  costs the weak stations ~~the scattered LPTVs that carry the HDOP value~~ (*corrected 2026-12-26, Survey: most
  LPTV transmit from the downtown buildings and carry little HDOP; Chicago's spread is in the suburban FM main
  sites, the `2026-08-31` page §5*). Timing does not care — the co-sited strong stations carry
  the timing value (GLOSSARY, *Co-sited*). §3 below shows the pad in fact *helps* the LPTVs near the towers.
- *Noise figure, slightly, maybe (assumed).* Pad + tuner at high gain against no pad + tuner at low gain is close to
  a wash because the R820T's NF worsens as its LNA backs off. A 50 Ω load at two gains would settle it.

**Why boosting the UHF comb is the worse lever:**

1. **Clipping (measured).** The converter is railing *on the TV*; adding comb power adds to a full converter. The TV
   must come down regardless; a boost is optional afterwards. *Pad buys headroom, branch buys contrast* (Caleb).
2. **The comb's 1/n rolloff is the real problem (measured on the other side).** BBG0's 20 dB pad on the *comb*, put
   there to keep MF clean, killed its UHF comb even at quiet FoB0 (3.9 dB, under gate). Flat gain on the comb leg
   raises MF and UHF alike and re-creates MF overload. What is wanted is **spectral shaping** of the comb — attenuate
   its MF more than its UHF — which is passive, lives on the comb leg, and is Caleb's comb-equalisation remit.
3. **Mask footprint (measured 2026-10-01).** A stronger comb has stronger satellites; the satellite mask once grew to
   78–81 % of the usable band before it was caught. Contrast bought with comb power is paid for in surveyable
   spectrum.
4. **An active device in the antenna path (derived).** A UHF-only injector branch with an amplifier puts its noise and
   IMD into the combiner. Passive shaping does not.

## 2 · Why a DSA on the antenna leg is wrong for a reason beyond convenience

⚠ **CORRECTED 2026-10-02, same day, by Caleb and the lead — the conclusion stands, the mechanism as first written
had its sides mislabelled and one claim overstated.** First version: *"the antenna→injection path is the path whose
delay we calibrate … a DSA on the comb/PPS legs has a delay observable in every capture."*

**Which side is calibrated — flipped (Caleb).** The watermark enters at the injection point, so everything
**downstream** of it is common to watermark and signal and is what the calibration covers; everything **upstream** —
the antenna, and this pad — is **outside the calibrated path** and carries an uncalibrated bias (the submitted
abstract says so: *"the antenna itself lies outside the calibrated path"*). So the correct premise is: **the
antenna→injection path is the one whose delay we CANNOT observe, which is exactly why nothing in it may vary with a
setting.** A fixed pad there adds a constant of order 100 ps (a barrel's electrical length), absorbed into the
per-site antenna term; a DSA there would add a setting-dependent delay that **no capture can see**, and every
capture would have to carry the setting beside it — the "state the result depends on" trap (CLAUDE.md RULE 2)
reproduced in copper.

**What the comb-vs-PPS observable can and cannot see — narrowed (lead).** A DSA on the comb or PPS leg has a delay
that is observable **differentially only**: comb against PPS sees a delay change on *one* leg. A setting-dependent
delay that moves on **both legs together** — same DSA part, same step, same drift — shifts the whole watermark epoch
relative to the antenna signal and is **invisible in the capture, because the watermark IS the reference as seen in
the RF.** So "any DSA delay on the watermark legs is observable" is false in the common-mode case, and the design
needs one of: **(a)** an operational rule that the two DSAs are never stepped together, or **(b)** each DSA's
delay-vs-setting characterised and recorded once — the same pad-step test handed to Caleb for the antenna leg covers
it. Stated that way the argument survives and has a mechanism.

**The design rule, correctly labelled:** fixed attenuation where the delay is **unobservable** (upstream of the
injection point); DSAs only where a setting change is either observable (one watermark leg at a time) or
characterised once (both).

## 3 · Bob's second question: does 8-bit dynamic range deafen us to the LPTVs near Willis and Hancock, and would a DSA on the antenna path let us hear both?

**Not the bits — the front end. And a DSA buys nothing a fixed pad does not, because the problem is present at
every tune.** Derived throughout; the two numbers that would make it measured are named at the end.

**The 8-bit ADC is not shared between the monster and the LPTV.** A dongle capture is ~2 MHz wide and the plan tunes
one channel at a time; a full-power station and an LPTV are on different channels, in different captures, each
with its own tuner gain (`nightscan` already sets gain per tune). ADC dynamic range matters *within* a capture —
comb line against 8VSB payload (the run9 finding, §1), pilot against payload (11.3 dB, easy) — not between captures.
So "8 bits" is a red herring for the LPTV question.

**What does deafen us near the towers is intermodulation in the tuner's front end, which is present at every
tune.** Order-of-magnitude, assumed inputs: 1 MW ERP at 3 km, free-space loss at 550 MHz ≈ 97 dB, gives roughly
**−7 dBm per full-power station** at a whip. Several of those into an R820T (IIP3 of order 0 to +5 dBm, assumed)
put third-order products at about **3·(−7) − 2·IIP3 ≈ −30 dBm** — on *other channels*, including the LPTVs', and
above a plausible LPTV level (15 kW ERP at 20 km ≈ −41 dBm). The LPTV is not under the noise; it is under the
monsters' IMD. That loading is there whether we are tuned to ch22 or to the LPTV's channel — **so the attenuation
that cures it must be in place at every tune**, which is exactly what a fixed pad is.

**And attenuation ahead of the nonlinearity helps the weak signal *more* than it hurts it.** 10 dB of pad drops the
LPTV by 10 dB and drops third-order IMD by 30 dB: **+20 dB of LPTV-over-IMD per 10 dB of pad** until the LPTV
reaches the receiver's noise floor. This is the classic result that attenuation *improves* an IMD-limited dynamic
range, and it inverts the intuition in Bob's question: near the towers the fixed pad is what lets us hear the LPTVs
at all. The only thing a DSA would add is 0 dB at a *quiet* site — and a quiet site is a different site, which is
exactly what "fixed pad chosen per site" already handles.

**The one measurement that settles whether a given site is IMD-limited, and it is cheap (Caleb's rule: sweep the
source, not the receiver gain):** tune to an LPTV channel near the towers and **step the antenna-leg pad**. If the
LPTV's pilot-over-median *improves* as the pad increases, the site is IMD-limited and the pad is helping; if it
degrades 1 dB per dB, the LPTV is noise-limited and the pad is costing. Record the R820T's IIP3 at the gains in
use beside it (Caleb's gain/linearity remit) and the two "assumed" numbers above become measured.

## 4 · Sizing the pad — a commissioning output, not a guess

**The AGC back-off on the hottest channel of interest at first light *is* the pad the site needs**, rounded to a
stock value: FoB1 UHF, 14 dB → 15 dB. A 0/10/20 dB jumper-selectable attenuator footprint on each antenna leg
(the HAT already carries DNP provisions) lets an installer set it without a soldering iron. Then **step it** — the
in-channel floor must drop by the pad's value before the record calls it a pad (a pad in this record has disagreed
with the bench three times). After it is in: check the shared whip's weak channels against the gate (FoB1: NESDR1
ch7–13); if they fall under, the pad is too large for a shared whip and the fix is a separate antenna or the
UHF-only comb branch — which does not replace the pad.

## 5 · The design rule, in one table

| leg | attenuation | why |
|---|---|---|
| antenna → combiner | **fixed pad, per site, per band**; 0/10/20 dB jumper footprint; sized from first light's AGC back-off; stepped after install | **upstream of the injection point, outside the calibrated path** — a setting-dependent delay here is unobservable (Caleb's correction, §2); and the IMD it cures is present at every tune, so it never needs to change between tunes |
| comb → combiner | **DSA** (PE4312, as designed) plus **spectral shaping** so MF is padded more than UHF | the watermark's delay is observable in every capture **differentially** (comb vs PPS, one leg at a time); a common-mode step on both legs is NOT, so never step both together or characterise each once (lead's caveat, §2); the 1/n rolloff, not the level, is what loses UHF |
| PPS → combiner | **DSA** (as designed) | same differential-observability argument, same common-mode caveat |
| tuner gain | per tune, floor at 0 dB for UHF at hot sites (`nightscan` change pending, with a change notice) | makes levels honest; cannot recover the comb, since it scales comb and TV alike |

**What we give up:** weak-signal reach at hot sites that was already gone to the AGC, and 0 dB at quiet sites,
which the per-site choice handles. **What we keep:** an antenna path whose uncalibrated bias is at least a *constant*, the comb at every tune, and —
near the towers — the LPTVs.

## 6 · Re-examined the same day: is an INSTALL-TIME DSA actually inferior to a jumper pad? (Bob's question)

Bob: *"I can live with a jumper-selectable antenna pad at install time. It's likely the cheapest solution, but also
the least convenient. If adding a DSA is cheap, I'll want to understand why an install-time DSA is inferior."*

**Honest answer: at the gen-1 target it is not inferior on any RF ground, and §2's delay argument was over-weighted.**
A DSA set once at install and never touched has a constant delay for that install, exactly like a pad. The
setting-dependent delay of a PE4312-class part is tens of picoseconds between states at UHF (relative insertion
phase of a few degrees at 500 MHz ≈ 30 ps; **assumed from datasheet class, not measured**) against a **20 ns RMS**
charter target — three orders of magnitude of margin. It would matter for a gen-2 sub-ns clock, and even there it is
a one-time lookup table per part, not a calibration catastrophe. §2's observability point survives only as a
gen-2 note. Linearity is not an issue either: a CMOS DSA's IIP3 (~+55 dBm class) is far above the −7 dBm monsters.

**What actually separates them — the setting is STATE, and the jumper is not:**

| | jumper pad | install-time DSA |
|---|---|---|
| what the attenuation *is* | a physical object; cannot change without a site visit | a **register**, re-established at every boot by the daemon; changeable by a bug, a config reload, a default |
| failure mode | none after it is stepped | **silent and in the direction that produces numbers**: a wrong default (0 dB → ADC rails; 31.5 dB → deaf) looks like a site, not a fault — the RULE 2 class exactly (PEROUTs do not survive a reboot either) |
| insertion loss at "0 dB" | 0 | ~1.5–2 dB, a direct NF cost at *quiet* sites unless bypassed (more parts) |
| control | none | lines, supply, firmware, a config item logged beside every capture |
| step | 10 dB | 0.5 dB |
| re-pad when the RF environment changes (a new transmitter) | site visit | **remote** — Bob's "least convenient" point, and it is real |
| the commissioning test (§3: step the pad, IMD-limited vs noise-limited) | by hand, once | **software, repeatable, periodic** — a health check, not a one-off |
| per-tune attenuation | impossible | possible — and **if a site is noise-limited rather than IMD-limited for its LPTVs, per-tune attenuation is what recovers them** (§3 assumed IMD-limited; nobody has run the test) |

**And the "silent" failure is weaker than it looks, because a wrong DSA state is observable after all** — not in
the delay, in the *level*: the comb is injected after the pad and the TV before it, so **comb-over-TV contrast at a
known strong channel moves 1 dB per dB of antenna attenuation**, and so does the tuner gain the AGC chooses. A
daemon that records both has a check that can fire. Detectable is not detected — it needs the check written and
fired once on a constructed case (CLAUDE.md, *add a safeguard*) — but it is not the unobservable case §2 feared.

**So the design question is state discipline versus convenience, not RF.** The jumper is adequate and
un-mis-settable; the DSA is strictly more capable and is one more piece of settable state the daemon must establish
at boot, record per capture, and verify from the comb contrast. Whether the capability is worth the discipline turns
on one unrun measurement: **if the pad-step test at a hot site shows the LPTVs are IMD-limited, a fixed quantity per
site is all anyone needs and the jumper wins on simplicity; if it shows them noise-limited, per-tune attenuation is
the only way to ~~the positioning corollary's LPTVs~~ the LPTVs near the towers, and only a DSA can do it.** *(Corrected
2026-12-26, Hardy, from Survey's HDOP correction: most LPTV transmit from the downtown buildings and carry little
positioning geometry, so the case for reaching them rests on TIMING: each is one more SigClock, some of them
GPS-disciplined (RF9 and RF10 measured within 0.1 ppb of GPS, so disciplined [D]; RF7 sits 634 ppb off and runs free; the 2026-08-31 page), not on positioning; whether any shares a
reference with the full-power stations is untested (GLOSSARY, *Common-reference structure*). The question and the decision are unchanged.)* That test is on Caleb's list behind
the FoB1 pad install. **Decision as of today stands — jumper pad — with the DSA explicitly not excluded on RF
grounds**, and a DSA footprint with a hardware bypass would keep both options open at the cost of the control lines.
