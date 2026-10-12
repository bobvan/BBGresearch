# FoB0 TV antenna, indoor → outdoor: UHF stations +8 to +14 dB, an indoor interference floor removed, and the window feedthrough costs ~1.2 dB

**2026-10-08, 19:10–20:44Z, FoB0.** Survey (measuring agent). Confidence **measured** unless marked. Bob's request: a baseline
before moving the TV antenna outside, an after reading, then the loss of the window feedthrough path.

## Configuration (named in every claim below)

| | |
|---|---|
| antenna | the FoB0 **TV antenna** (the single one in the lab), **same orientation** in all three sets (Bob) |
| feedline | **40 ft of 75 Ω feedline that came with the antenna**, straight into the tinySA's 50 Ω input in sets 1–2; set 3 adds the **~6 ft through-the-windowsill feedthrough line**. Feedline ids: *pending Bob's `timelab/rf-inventory.yaml`* |
| instrument | **tinySA Ultra** (HW V0.4.5.1) on TimeHat, held under its radiolock; **attenuate 0, LNA on, RBW 100 kHz** for channel power, RBW 3 kHz for pilot scans; settings read back and the run REFUSED on mismatch (set 1 *requested* attenuate 10 from a faulty linearity rule and the instrument read back 0 — it ran at 0, which is what sets 2–3 then enforced; recorded in the set-1 JSON) |
| measurand | per channel, **mean power over the inner 5 MHz** of the 6 MHz channel (8-VSB is noise-like, so this is the robust level), dBm per 100 kHz; pilot = peak in ±50 kHz at RBW 3 kHz; FM = band-mean power 88–108 MHz. 20 sweeps per set (~10 min), median and sd per channel |
| mismatch | 75 Ω into 50 Ω is a 1.5:1 mismatch, ≈ 0.18 dB loss plus possible ripple — **identical in all three sets, so it cancels in every difference here** (Caleb). Absolute levels carry the tinySA's ±1 dB shape to 450 MHz and ±3 dB to 1 GHz |

| set | where | started |
|---|---|---|
| 1 `before` | antenna indoors (its position before the move) | 19:10:45Z |
| 2 `after-outdoor` | antenna outdoors, feedline straight to the tinySA | 19:32:26Z |
| 3 `outdoor-feedthru` | antenna outdoors, through the window feedthrough | 20:29:08Z |

## 1. Indoor → outdoor (set 2 − set 1)

**UHF stations rose 8–14 dB** (sweep noise 0.7–3.2 dB): ch19 +10.4, ch20 +11.5, ch21 +13.6, ch22 +11.4, ch23 +13.6, ch25 +7.8,
ch27 +14.1, ch31 +14.5, ch32 +10.0, ch34 +7.8, ch35 +14.2; **ch26 emerged from the floor (+18.9)**. Pilot peaks rose more where measured
(ch19 +18.8, ch22 +21.0, ch35 +15.3, ch34 +10.8, ch25 +10.3). **FM band mean +16.7 dB.**

**Two exceptions, both Willis mast B:** **ch24 +1.0 dB** (pilot +9.8) and **ch33 +4.9 dB** (pilot −1.7), while ch23 and ch25 on the same mast
gained 8–14 dB — so direction alone does not explain it. A frequency-selective null (multipath) at the new spot is the obvious candidate,
*unproven*. ch24 and ch33 are two of the three channels the PN511 arm uses, so this matters to the timing work.

**The indoor "levels" on EMPTY channels were interference, not reception.** UHF ch14–16 and VHF ch8, 9, 11, 13 read −86 to −106 dBm/100 kHz
indoors with sweep sd as low as 0.4 dB, and **fell 9–14 dB to the floor outdoors**. The real VHF stations (ch7, 10, 12) moved only −2.9 to +2.5 dB,
as a UHF antenna should. So indoors the antenna sat in a broadband household interference floor; outdoors the stations rose AND the floor
under them fell — **the signal-to-noise gain is larger than the level gain**.

## 2. The window feedthrough (set 3 − set 2)

**Loss ≈ 1.3 dB at UHF: median 1.27 dB, mean 1.08 dB, per-channel range 0.0–1.9 dB, standard error 0.13 dB** over the 15 UHF stations
(ch18–27, 31–35). Each channel alone is within ~1–2 sweep-sd, but all 15 move the same way. VHF stations −0.5 to −2.0 dB. FM band mean +1.2 dB
(within its own scatter).

⚠ **Bracketing:** sets 2 and 3 are 57 min apart and nothing was re-measured in between, so any drift in propagation or the tinySA over that
hour sits inside the 1.3 dB. An immediate repeat of set 2 (feedthrough removed) would bracket it; *not done*.

## Cross-check on NANO1 — WITHDRAWN (no direct state existed)

⚠ *Corrected 2026-10-08, Bob:* **NANO1 never had the TV antenna without the window feedthrough; only the tinySA had it direct.** The paragraph below compared a "direct" NANO1 window (20:00–20:24Z) against NANO1 through the feedthrough (from 20:48Z), but that "direct" state was *inferred* from timing and levels (by the lead, and repeated here), never stated by Bob — and it did not exist. What NANO1 was on during 20:00–20:24Z is **not known**. So there is no NANO1 cross-check of the feedthrough loss at all; **set 3's 1.27 dB is the only measurement.** Original paragraph kept below.

Bob moved the one TV-antenna cable between the tinySA and MadHat's NANO1 between sets (no splitter; nothing shared during sets 1–3). So bbgld's pn511 sessions give NANO1 direct (20:00–20:24Z, 7 sessions) against NANO1 through the feedthrough (20:48–21:00Z, 4 sessions), same receiver, gain 40.2 dB. Pilot SNR medians, direct → via feedthrough: **ch19 39.8 → 40.1, ch24 43.5 → 45.2, ch33 32.8 → 35.0 dB** — session scatter 1–5 dB, the wrong sign for a loss, and the PN511 control (floor) elevated similarly in both states (15–19 vs 12–19). **No loss is resolvable on NANO1:** read it as consistent with set 3's 1.27 dB and unable to test it. ⚠ ch19's ADC peak reached 0.75–0.88 at that gain, near clipping, where a converter compresses and level differences shrink — one more reason it cannot resolve ~1 dB.

## Data and tools

Raw: `~/survey_night_archive/timehat_tv_antenna/` on the workstation (three JSONs, every sweep). Tools: `tools/tv_antenna_baseline.py`
(the measurement; restores the tinySA to Caleb's display state at exit), `tools/tv_antenna_compare.py` (set-vs-set table).
