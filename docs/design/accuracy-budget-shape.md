# Gen-1 accuracy budget — the SHAPE, parked (2026-09-28)

**Status: parked by Bob's direction** ("a rabbit hole we can't go down today — note its shape and plan to move on"). The
charter sets **20 ns RMS to UTC via GPS** for prototype clocks; 25 ns is under consideration. This page records why 20 is
defensible and what would have to be measured to make the budget explicit. Nothing here is a result.

## Why not 10 ns (Bob's rationale)
PTP struggles below 10 ns; the i210/i226 EXTINT timestamps are quantised to 8 ns; and without a friend at a national lab
the only transfer standard available is GNSS itself — so the absolute calibration of the reference is bounded by a
GNSS receiver + antenna whose delays are vendor-stated, not NMI-measured. A 10 ns claim invites the skeptical question
"against what?"; 20 ns does not.

## The terms (shape only, RSS if independent)

| term | regime | rough size | what pins it |
|---|---|---|---|
| GNSS transfer standard: receiver + antenna + cable delay, uncalibrated by an NMI | all | 5–10 ns absolute | datasheet delays; a common-view comparison with a second unit bounds the *difference*, not the absolute |

*(2026-10-06: the per-site fixed-delay terms behind this row and the other absolute-calibration terms, each marked known/unknown with how to measure it: [`fixed-delay-inventory.md`](fixed-delay-inventory.md).)*

| EXTINT / TIM-TM2 quantisation | all | 8 ns tick → 2.3 ns rms per sample, averages down | measured (`extts-quantization-floor`, downgraded as *our* floor) |
| PHC servo residual | all | ~5 ns (tm2servo 5.2 ns when running; ts2phc similar) | measured on the bench |
| PTP wire transfer to a client | all | ≤10 ns (the reason the old target was 10) | Bob's judgement; not yet measured end-to-end here |
| SoOP timestamp: comb epoch | network-GNSS / holdover | 2.6–3.3 ns against GNSS hardware timestamps on one receiver | measured; a ≤ 89 ps systematic inside it |
| SoOP timestamp: RX group delay across the band | network-GNSS | 30–65 ns UNcalibrated, 1–3 ns repeatable → calibratable | measured (`2026-09-22-rx-group-delay-vs-frequency.md`) |
| SoOP transfer: transmitter clock + path between two sites | network-GNSS | unmeasured — needs FoB0 ↔ FoB1 common view | the two-site campaign |
| local holdover: TCXO drift × re-observation interval | holdover | 10 ppb × 1 s = 10 ns; 100 ppb × 1 s = 100 ns | oscillator class × cadence (`bbg-accuracy-goals`) |

RSS of the "all regimes" rows alone is ~12–15 ns; add a calibrated SoOP timestamp and a plausible transfer term and 20 ns
is where an honest outdoor-with-GNSS or network-GNSS number lands; 25 ns leaves margin for the transfer term nobody has
measured. **What would make it explicit:** (1) an end-to-end PTP measurement client-vs-grandmaster on our hardware; (2) the
FoB0 ↔ FoB1 common-view residual; (3) a second GNSS receiver of a different make for a receiver-delay difference bound.
