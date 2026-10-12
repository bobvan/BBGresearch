# run14 — FoB1 overnight on BBG0, alongside the hive night of 2026-10-09: clean, 150 cycles

**2026-10-09 02:00:00Z → 12:00Z.** Survey. Confidence **measured** unless marked. Record only; analysis not yet done.

| | |
|---|---|
| receiver | BBG0 at FoB1 (NewHat), recovered by the 10-07 power cycle after its 10-06 zero-sample lockout — a suspect unit |
| antenna | 72 cm whip, L leg, 20 dB comb pad + cabled PPS, attic, as run9–13; **not re-verified** |
| reference | NewHat PHC bbgld-disciplined (auto-step disabled by policy from 01:04Z); applied adj read from bbgld's extint CSV every cycle |
| plan | `nightscan` native 63-tune plan, 240 s on the UTC grid; **full raw when slot % 40 == 0** (grid t ≡ 0 mod 9600 s), the same 4-min cycle as bbgld's NANO1 `commissioning-survey` 1-in-20 keeps at FoB0 (480 s period, +120 s offset, keeps at t ≡ 120 mod 9600 — confirmed from bbgld's code by the lead); MF, HF 5, HF 10, ATSC ch22 raw every cycle |
| FoB0 partner | NANO1 on MadHat under bbgld: pn511 every 240 s and the 63-tune survey every 480 s, **TV antenna outdoors via the window feedthrough** |

**Accounting:** 150 cycles, 9,450 captures, **0 errors, 0 empty captures, 0 aborts, 0 null adj**, pins 2 0 / 2 1 throughout; ended on the
deadline. Archived to the workstation, **836/836 raws byte-identical by sha256**, every `scan.jsonl` raw path resolving at 8,388,608 bytes;
card cleared. BBG0 did not relapse.

**Exclusion windows that touch it** (from `NOTES/survey-agenda.md`): none at FoB1 inside 02:00–12:00Z on 10-09 known at the time of writing.
FoB0's partner data from 16:44Z on 10-10 onward is void (MadHat free-run) but is outside this run.

**Not yet done:** the pairing with MadHat's survey keeps, and the two-site comparison across all classes it was set up for.
