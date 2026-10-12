# BBG3 first light at FoB0: the V4's upconverter path receives MF/HF, the comb is on its grid at +24–32 dB, and the PPS is not resolvable by parity through the tuner

> ⚠ *FoB0 feed now UNKNOWN — amended 2026-10-08.* Bob, asked directly, can't reconstruct what fed MadHat's dongle on 10-04 (run11, NANO1) or 10-05 (run12 / BBG3 first light). His later statement (relayed by the lead) is that NANO1 on MadHat was on the **VOR dipole or a 50 Ω load** the whole time it was plugged in, and that the single TV antenna fed nothing; his 10-05 statements were "the UHF TV antenna" for BBG3 and then "moved indoors, through a window at a dense tree". These cannot all hold. **What stands is measured:** the levels, ADC peaks and detections on this page. **What is withdrawn as recorded fact:** any statement of which antenna or feed they were taken through — including the "indoors / window / tree" explanation of the ~10 dB weaker UHF, which is now one candidate among several (the dipole would also do it). Read every FoB0 antenna row here as *unknown*.


**2026-10-05 01:58–02:08Z, MadHat, FoB0.** Survey. Confidence **measured** unless marked. Bob's question: *"I'm interested in the MF and
HF performance of BBG3."* This is one cycle; run12 (02:40Z → 12:00Z, same night) extends it.

## Chain, measured at 01:55Z

| | |
|---|---|
| receiver | **BBG3** — RTL-SDR Blog **V4** (R828D; HF via the board's built-in **upconverter**, so MF/HF are *tuner-mode* tunes at `direct=0`; no direct-sampling branch) — the only RTL on MadHat's bus (`rtl_eeprom` serial read); NANO1 off the bus |
| antenna / watermark | **UHF TV antenna — indoors, shorter feed, aimed through a window at a dense tree (Bob, told ~22Z the same day; ~10 dB weaker at UHF than run11's feed)** — on the usual watermark generator, **13 dB SDP1 comb pad, 3 dB SDP0 PPS pad — Bob's statement (~01:40Z), not stepped**; pins 2 0 / 2 1 before and after, nothing armed |
| reference | **MadHat PHC HELD at +27,892 ppb, `ts2phc` STOPPED since 22:43Z 10-04** (Caleb: SDP2 EXTTS had been timestamping PEROUT edges from 16:32Z; a stray edge on the GNSSDO+ PPS line is being chased). Comb *frequency* fixed, f_m ≈ 4,514 Hz; **comb-vs-GPS timing void** |
| plan | 63 tunes mirroring NewHat's (MF 1 MHz; HF 2.5/5/7.5/10/12.5; FM; VOR/air; NOAA; 30 ATSC), 2.048 s each, gain 29.7 dB, one open, **0 errors**; tool `nightscan.py` with `--tunes` carrying explicit kinds (patch 5f2d0a8, see *Tooling*) |

## MF/HF through the upconverter (1 kHz RBW, peak over band median)

| tune | ADC peak | rms | strongest lines |
|---|---|---|---|
| MF 0–2 MHz | **0.73** | 0.57 | **AM 1380 kHz +55.7 dB**, 950 kHz +37.8 (WNTD), comb lines 352 / 416 kHz (n = 11, 13) +30 |
| HF 2.5 MHz | 0.10 | 0.036 | 3100 kHz +48.4, 2840 +31.0 (identity not checked) |
| HF 5 MHz | 0.22 | 0.034 | **comb on the 64 kHz raster +31.8 to +31.9** (4320/4384/4448/4960 kHz) |
| HF 7.5 MHz | 0.18 | 0.028 | comb raster **+30.0 to +30.2** |
| HF 10 MHz | 0.10 | 0.019 | comb raster **+27.3 to +27.7** |
| HF 12.5 MHz | 0.10 | 0.013 | comb raster **+23.7 to +24.0** |

**So the V4 receives MF and HF through its upconverter with this antenna and watermark**, and the comb is the dominant structure
on every HF tune, falling ~2.7 dB per 2.5 MHz as the comb's 1/f envelope and the tuner's response combine. MF is **hot** —
ADC peak 0.73 and rms 0.57 at 29.7 dB gain on a UHF antenna, driven by one AM carrier; the gain step-down logic has room but
MF level work on BBG3 needs the gain recorded per capture (it is). ⚠ **Two conditions on every HF number here:** (a) the
antenna is a UHF TV antenna, so off-air HF (WWV) was not expected and is not claimed — the comb is injected after it;
(b) the **harmonic-fit intercept at HF carries the upconverter LO on this board** (Caleb; GLOSSARY *Harmonic fit*) and must
not be applied as the SDR's tuning offset — slope (`r_clock`) is fine.

> ⚠ *Condition added 2026-10-06 (Caleb, BBG2/BBG3 page 8f30b1a, measured on BBG3 with a noise source):* the V4 driver switches a front-end setting by the **commanded tune at 3.55 ± 0.05 MHz** — tunes ≤ 3.1 MHz read **≈ 16 dB lower over the whole capture** (ramp 3.1–3.5), tunes ≥ 3.6 MHz full sensitivity. So the **MF 1 MHz and HF 2.5 MHz rows above were taken ~16 dB down** (16–22 dB across the AM band): AM 1380 kHz at +56 dB over median and ADC peak 0.73 were reached *despite* that, and **MF/HF 2.5 levels must not be compared with the 5–12.5 MHz rows** — that comparison crosses a 16 dB step. The 5 → 12.5 MHz comb trend is entirely above the switch and stands. Also: the V4 has an **FM-broadcast notch, ≈ −4.6 dB at 100 MHz** relative to 161 MHz, so BBG3's FM-pilot levels (88–108 MHz) carry ≈ −4.6 dB against R820T boards.

## RF proof (tuner mode, antenna on)

| | result | gate | verdict |
|---|---|---|---|
| comb on/mid, carriers notched, median, 162.475 MHz, 8.19 s | **+36.2 dB** | 8 | PRESENT |
| PPS 1 Hz parity split, same capture | **+5.5 dB** | 12 | ABSENT by this test |

The PPS null is the same one Caleb measured on NANO1 through a tuner with the antenna connected (armed vs off-arm
indistinguishable), so it is a property of the test under these conditions, not evidence about the cable: **the SDP0 leg
stays "connected per Bob, not RF-proven"**; a terminated-antenna parity check (Caleb, tomorrow) settles it.

## ATSC and VHF

`firstlight_check` reported **"0 of 0 pilots"** — not a result: `--tunes` entries were tagged `custom` and the pilot analysis
keys on `atsc:<ch>`, so no pilot metric was computed for any of the 30 ATSC captures (the trap the *Tooling* patch closes).
The ATSC verdict on BBG3 therefore comes from run12's first cycles, not from this page.

## Tooling

`nightscan.py` 5f2d0a8: a `--tunes` entry takes an explicit 5th `@kind` field, else the kind is inferred from the label, so a
custom plan gets the same per-capture analysis as the built-in one. Deployed to MadHat 02:1xZ (md5 matches the worktree);
**NewHat runs an older `nightscan` on the native plan, unaffected, versions differ** — recorded, not changed under a live run.
A `--tunes` plan built from `plan(2, hf)` with `direct→0` is also how run12 gives both hosts the **same 63 tunes in the same
order** — the mechanism for Bob's "time-synced" runs (run11's 59–120 s inter-site offsets were plan-order differences).
