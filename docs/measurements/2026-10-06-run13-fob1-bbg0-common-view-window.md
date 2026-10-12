# run13 — FoB1 half of the bbgld commissioning window: BBG0 only, 5.6 h, ended by a tuner PLL lockout

> ⚠ *FoB0 feed now UNKNOWN — amended 2026-10-08.* Bob, asked directly, can't reconstruct what fed MadHat's dongle on 10-04 (run11, NANO1) or 10-05 (run12 / BBG3 first light). His later statement (relayed by the lead) is that NANO1 on MadHat was on the **VOR dipole or a 50 Ω load** the whole time it was plugged in, and that the single TV antenna fed nothing; his 10-05 statements were "the UHF TV antenna" for BBG3 and then "moved indoors, through a window at a dense tree". These cannot all hold. **What stands is measured:** the levels, ADC peaks and detections on this page. **What is withdrawn as recorded fact:** any statement of which antenna or feed they were taken through — including the "indoors / window / tree" explanation of the ~10 dB weaker UHF, which is now one candidate among several (the dipole would also do it). Read every FoB0 antenna row here as *unknown*.


**2026-10-06 12:00:00Z → 17:36Z (planned 00:00Z).** Survey. Confidence **measured** unless marked. Purpose: the FoB1 side of
common view with MadHat's bbgld window (12:00Z–00:00Z, MadHat's PHC free-running in CALIBRATING with EXTINT logged per second).

## Chain and conditions

| | FoB1 — NewHat |
|---|---|
| receiver | **BBG0 only** (2026 Blog V3, R820T, Q branch for MF/HF). NESDR1 was handed to NewHat's bbgld ~01:13Z for the lead's PN511 sessions and stayed there |
| antenna | 72 cm whip, L leg, 20 dB comb pad + cabled PPS, attic, as run9–12; **not re-verified** |
| reference | NewHat PHC **bbgld-disciplined** since 21:22:43Z 10-05 (kp 0.4 ki 0.08, TIM-TM2; LOCKED 11–17 ns rms per the lead); applied adj read every cycle from `/var/lib/bbgld/extint-*.csv` (`nightscan` cce0ef4: newest file, refuses a log older than 120 s) — **0 null adj in 85 cycles**. The F9T's +100 ms strays (798 between 07:01 and 10:22Z) were rejected by bbgld's outlier gate, so the run's adj is clean |
| plan | `nightscan` native plan, 63 tunes, 240 s on the UTC grid from 12:00:00Z (grid-anchored, 203786e); **full raw when grid slot mod 40 = 20** (`--raw-phase 20`; 12:00:00Z is slot 7,463,700) so NewHat's full-raw cycles fall on bbgld's slot-counted keeps; MF, HF 5, HF 10 and ATSC ch22 raw every cycle |
| FoB0 partner | **gaps, not continuous**: NANO1 left MadHat at 11:31Z (to TimeHat) and returned under bbgld at **12:50Z** (lead's notice; TV feed + comb RF-proven); FoB0 has **no data 11:31–12:50Z**. Whether bbgld's 63-tune survey item or only the `pn511` item ran on NANO1 after 12:50Z is **not yet checked** — the pairing must read MadHat's spool to know |
| FoB0 feed | the TV antenna **indoors, through a window at a dense tree, ~10 dB weaker at UHF than run11's** (Bob, 2026-10-05) |

## Accounting

**85 cycles, 5,3xx captures, 516 raws, 0 errors through cycle 83; 0 null adj; pins 2 0 / 2 1 before and after.** Archived to the
workstation, **516/516 byte-identical by sha256**, every `scan.jsonl` raw path resolving at 8,388,608 bytes; card cleared.

## How it ended: BBG0's R820T stopped locking its PLL

At **17:36Z** (cycle 84) every capture came back with **no samples** (`clean: false`, `forced_deadline: true`) — it also logged `[R82XX] PLL not locked!`, but see the 2026-10-07 addendum: the healthy unit prints that too; `nightscan` closed and reopened the dongle **24 times without
recovery** and aborted cleanly at 17:41Z on its dead-capture rule (12 consecutive captures without samples). The kernel log shows **no
USB disconnect**; the device still enumerates; SoC 45.75 °C; the last good tunes were FM/VOR at 16.6–29.7 dB. **Bob chose not to attempt a
USB reset** (BBG0 shares USB bus 3 with NewHat's Wi-Fi adapter, at a remote site). BBG0 is unusable until replugged at FoB1. Caleb has
recorded it as row 11 of `docs/reference/rtlsdr-gotchas.md`, a different signature from the row-4 streaming wedge; **BBG0 was also the
first to die on both row-4 nights, so the unit is a suspect**. *Open:* whether the PLL locks on the first open after a replug — that one fact
separates a latched tuner state from a failing unit.

## Addendum 2026-10-07 — BBG0 recovers after a power cycle; `PLL not locked` was never the signature

NewHat was cleanly shut down at 01:53:50Z and power-cycled by Bob (back 01:56:07Z; bbgld LOCKED 02:06:43Z). BBG0's first open, at 02:07:21Z under its radiolock (one 2.048 s tuner capture at 99 MHz, gain 29.7 dB), was **clean, with real signal**: FM at 98.70 MHz +28.7 dB over median, ADC peak 1.0, rms 0.66 — normal for FM on that whip at that gain (run13 stepped FM down to 16.6 dB). **So the lockout was a latched state that removing power cleared; the unit works.** It stays a suspect on its history (first to die on both row-4 nights, then this).

⚠ **Correction to the section above:** that same healthy open printed `[R82XX] PLL not locked!` **twice**, and run13's log shows the healthy BBG0 printing it **1–3 times per open all day** (385 lines over 193 opens). The message is routine at open and mode switch. **The lockout's real signature was captures returning NO SAMPLES** (`clean: false`, `forced_deadline: true`, 12 in a row), which no reopen cleared. Describing it as "`PLL not locked` on every tune" (as this page did, and as Caleb's rtlsdr-gotchas row 11 copies) names a symptom the healthy unit also shows. Corrected here, and Caleb told.

## Not yet done

Pairing with MadHat's bbgld spool (12:50–17:36Z) for the two-site comparison, and the BBG0 MF/HF day record (12:00–17:36Z covers local
noon to early afternoon). Disk: the workstation is at 12 G free after this archive.
