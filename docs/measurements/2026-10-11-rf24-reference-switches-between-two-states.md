# RF 24 (WFLD/WPWR, Willis) switches its reference between two states ~96 ppb apart — carrier and symbol clock together, seen at both sites

> **AMENDED 2026-10-11 ~17:30Z: the step between the states is 89.1 ppb, not ~95 — and the carrier and symbol-clock steps now AGREE to
> ~0.1 ppb.** The +50 Hz / +95 ppb pilot figure (results 3 and the *Tightened* note) compared per-state medians of each session's
> eps-corrected pilot. But bbgld's per-session ε (raw ep0 fit in `pn511-pilot-v1.csv`) wanders **±15 ppb hour to hour, identically on
> ch19, ch24 and ch33 at a site**, and the two states occupy different hours, so the wander biased the step. **Redone as a session-paired
> differential against a single-state channel at the same site** (ε cancels exactly; ch24 − ch19 and ch24 − ch33, SNR ≥ 15 dB, transition hours
> excluded): NewHat ch24 − ch19 **+252.51** fast (robust sd 0.19 ppb, n = 374, 10-08 15Z → 10-09 16Z) vs **+163.56** slow (sd 0.35, n = 90,
> 10-09 18Z → 24Z), **step +88.95 ppb**; ch24 − ch33 +30.08 vs −59.01, **step +89.09 ppb**. MadHat (fast 10-08 17Z → 10-09 16Z; slow
> 10-11 03:53–11:39Z from `pn511-pilot-v2.csv`): **+89.12** vs ch19, **+89.11** vs ch33. So the carrier step is **+89.1 ± ~0.2 ppb**
> (**+47.2 Hz** at the 530.31 MHz pilot; the bound is the ch19/ch33 reference disagreement), at both sites. The lead's field-sync
> phase-slope step is **+89.1 to +89.2 ns/s** hour-adjacent on 10-09 (`2026-10-11-pn511-station-rates-and-unwrap-alias.md`, 1c0a3dc).
> **Carrier and symbol clock therefore step by the same amount to ~0.1 ppb**, which is much stronger evidence that they share one
> reference than result 3 gave. The ~94 ppb from `station_rate_ppb` cluster medians is the outlier; it is ε-scaled per session and
> plausibly carries the same hourly ε wander *(inferred, not tested)*. The two-state finding, the 99.6 % same-state agreement and the
> consequences below are unaffected; read "~96 ppb" in the title and "~50 Hz" below as **89.1 ppb / 47.2 Hz**.
> *Side finding, same differential:* **ch33's pilot stepped ~−21.7 ppb around 10-08 13–14Z at BOTH sites** (ch19 − ch33 −244.3 → −222.6
> ppb at NewHat, −243.5 → −222.1 at MadHat, flat on either side). **ch33's field clock stepped with it:** the lead's hourly phase-slope rate
> reads +1.1 ns/s 10-08 04–13Z and +22.7 from 14Z at both sites (y sign), i.e. **−21.6 ppb** in carrier sign at the same hour (a670f3c on main).
> So ch33's carrier and symbol clock also share a reference that stepped, a separate event from ch24's 10-08 08–09Z switch.

**2026-10-11, from bbgld's pn511 logs 2026-10-08 21:00Z → 2026-10-11 ~02:20Z.** Survey (measuring agent). Confidence **measured** unless marked.
Prompted by the lead's finding (`2026-10-11-fob0-fob1-common-view-deviations.md`) that FoB0 and FoB1 time "different ch24 clocks"
(drift +13.2 vs −9.8 ns/s) while ch19 and ch33 are common; Bob asked whether licensing reconciles it.

## Conditions

FoB1: NewHat, NESDR1 under bbgld (14.4 cm whip, attic). FoB0: MadHat, NANO1 under bbgld, **TV antenna outdoors via the window feedthrough**
(Bob, since 2026-10-08 ~20:47Z; start of this window chosen after NANO1's 20:00Z wiring fix and the 17:14Z field-count fix). Logs:
`pn511-obs-v3.csv` (per-session in-capture field rate `station_rate_ppb`, epoch-gated) and `pn511-pilot-v1.csv` (pilot frequency at
31.25 Hz RBW, corrected here by each session's own `eps_ppb`). RF 24 is WFLD (32) + WPWR (50), channel-shared, Willis mast B — the only
RF 24 facility in the Chicago market in the records checked (RabbitEars repack LSS 97, Wikipedia WPWR-TV); the nearest other RF 24 LPTV
is WDMW-LD Milwaukee (outside the metro). ⚠ RabbitEars' WFLD/WPWR station pages, as read, describe their shared ATSC 3.0 RF 12 facility and gave no
RF 24 site detail; whether WFLD runs an auxiliary RF 24 transmitter is **not** confirmed from a primary FCC record.

## Results

> ⚠ *Tightened the same day:* MadHat's PHC was **free-running from 16:44Z 10-10** (its X20P reported 1 µs tAcc; the lead, `2026-10-11-madhat-x20p-tacc-1us-free-run.md`), ~240 ppb off in frequency, which shifts MadHat's comb-derived ε and therefore its station rates and pilot corrections. **With both sites cut at 16:44Z 10-10:** the sites are in the same ch24 mode in **516 of 518 slots (99.6 %, vs 52 % if independent)** — every one of the 40 disagreements below came from MadHat's free-run; cluster medians NewHat −79.6 / +14.4 ppb, MadHat −83.9 / +10.7 ppb; pilot step **+50.4 Hz (+95 ppb) NewHat, +49.2 Hz (+93 ppb) MadHat**. These are the figures to quote. The uncut numbers below are kept for the record.

> *Added 2026-10-11 (later):* the post-reset window **10-11 03:53–11:39Z** has **no ch24 switch at either site** — 116 sessions each, all in the slow state (NewHat median −67.1, MadHat −81.4 ppb), pilot single-mode at both. The ~14 ppb NewHat-minus-MadHat gap there is **not ch24's**: the lead finds it on every channel (ch19 +14.5, ch24 +13.5, ch33 +15.9 ppb post-reset; +4.5/+6.3/+5.8 ppb from 10-08 20:48Z to 10-10 16:15Z), i.e. a **site term from each host's sample-rate (ε) fit**, now with Caleb. So the ~4 ppb cross-site difference between cluster medians above is that site term too. Every result on this page is a **within-site** comparison (bimodality, step size, same-state agreement by slot) and is unaffected; do not compare absolute station rates **across** sites without allowing +5 to +15 ppb.

1. **ch24's field rate is BIMODAL at both sites; ch19 and ch33 are not.** Per-session rate clusters at **~−90 ppb** and **~+10 ppb** at
   both NewHat and MadHat; ch19 (−92.7 / −92.3) and ch33 (−20.9 / −23.0 ppb) are single peaks. The lead's "−61 vs −7 ppb" medians were
   the same two modes in different proportions, not two stations.
2. **The mode is the TRANSMITTER's, not the receivers'.** In 569 slots with a ch24 rate at both sites, the sites are in the same mode in
   **93 %** (independent receivers would agree 51 %). Modes last hours: NewHat median run 44 sessions (~3 h), longest 352 (~23 h).
3. **The carrier moves with it.** The pilot frequency shifts **+50.9 Hz (+96 ppb) at NewHat and +49.8 Hz (+94 ppb) at MadHat** between
   slow-mode and fast-mode sessions (medians; per-mode MAD ~10 Hz). That equals the ~100 ppb field-rate step. **Carrier and symbol clock
   share one reference, and that reference switches between two states** — e.g. a main/backup exciter or a GPS-locked vs free-running
   10 MHz. *(The mechanism is inferred; the two-state behaviour and its common-mode-ness are measured.)*
4. No second carrier is visible near the ch24 pilot: in a FoB1 BBG0 capture (run14) every probe within ±40 kHz read 8.5–12 dB over its
   local floor, which is the extreme value of a 300 Hz noise window, not a line. The `near_bb_hz` line ~19 kHz below the pilot in the
   bbgld log matches the comb's third PM sideband (−19.3 kHz at f_m ≈ 4.6 kHz) and is not evidence of a second transmitter.

## Consequences

- **ch24 is common between the sites** — it is one transmitter. The common-view failure comes from mixing the two reference states;
  segmented by state, or with the state as a known step, it can return to the common view.
- **For a SigClock, a station's reference can CHANGE STATE silently.** The pilot shows it as a ~50 Hz carrier step, so a pilot-frequency
  monitor is a cheap state detector for the field-sync arm. bbgnd should treat a step in either observable as a state change, not noise.
- **One transmitter's carrier and timing DO share a clock here** — the first direct evidence for the SigClock question (`GLOSSARY`), on
  this one station.
