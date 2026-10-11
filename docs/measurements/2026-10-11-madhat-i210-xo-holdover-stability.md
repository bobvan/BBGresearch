# MadHat's i210 PHC oscillator in holdover: frequency, drift and ADEV over 8.8 h (2026-10-11)

**Caleb.** *Confidence: measured, against the ZED-X20P's TM2 time (see the last section for what that assumes).*
**Window:** 2026-10-10 16:46:40Z → 2026-10-11 01:35Z (30,960 edges, 787 missing), when bbgld squelched every EXTINT sample
because the X20P's accEst stood at ~1,031 ns (> ACC_MAX_NS 1,000) and MadHat held its last applied frequency
(`2026-10-11-madhat-x20p-tacc-1us-free-run.md`, the lead). bbgld still logged the squelched samples, so
`/var/lib/bbgld/extint-20261010T031626Z.csv` column `phase_ns` is PHC − X20P time, every second, with adj held.
**Tool:** `tools/xoadev.py` (gap-aware overlapping ADEV on the phase series).

## A trap this series had to avoid: index by EDGE time, not arrival

The X20P was in its late regime 64 % of the time (TM2 latency ~1,020 ms instead of ~30 ms), so a message often describes the
previous second's edge. Indexed by arrival time, 101 second-differences exceeded 200 ns: each late/early switch put one sample
on the wrong second, which at 267 ns/s of drift is a 267 ns error. **Indexed by the edge's own GPS time (`tm2_wn`,
`tm2_tow_ms`) there are none**: second-difference robust sd 10.4 ns, 0 over 200 ns. The same trap applies to any rate or
stability computed from a TM2 series that crosses regime switches.

## Results

| | value |
|---|---|
| mean frequency offset (PHC vs GPS, adj held) | **+290 ppb** |
| frequency drift over the window | **+33.8 ppb/h** |
| ADEV 1 s | 5.7e−9 (EXTINT measurement noise, ~4 ns per sample) |
| ADEV 4 s (minimum) | **2.9e−9** |
| ADEV 10 / 30 / 100 s | 4.6e−9 / 7.1e−9 / 8.3e−9 |
| ADEV 300 / 1,000 s | 9.8e−9 / 1.5e−8 |
| ADEV 3,000 / 10,000 s | 3.7e−8 / 7.2e−8 (drift-dominated) |

Above ~1,000 s the curve is the linear frequency drift: 33.8 ppb/h is 9.4e−12/s, which alone predicts ADEV ≈ D·τ/√2 = 6.6e−9 at
1,000 s and 6.6e−8 at 10,000 s, as measured. Between 10 s and 300 s the ~7–10 ppb wander is the XO's own (an uncompensated
crystal under room thermal change; NANO1's comb-measured ε against the same PHC moved 530 → 200 ppb over the first 2.7 h, the
same PHC drift seen independently).

## What it means for holdover (derived)

At the gen-1 target of 20 ns RMS, this oscillator alone holds time for **about a minute**: the drift term ½·D·t² reaches 20 ns at
t ≈ 65 s, and the 100 s wander (8 ppb) contributes ~0.8 µs over 100 s. So a BBG clock on this class of oscillator depends on
re-observation (a broadcast or network time arm) on a cadence of tens of seconds to stay inside 20 ns without GNSS. That supports
the charter's framing of TCXO-class as adequate only *because* broadcast observations arrive often, and it is the number a holdover
budget should use for an i210 XO. A TCXO would cut the 10–300 s wander by roughly an order of magnitude.

## What this assumes

The reference is the X20P's own time while it reported tAcc ≈ 1 µs. The lead found its 3D fix healthy (28 SV, hAcc 0.5 m) and
the second differences show no µs-scale disturbance, so the tAcc state looks like bookkeeping. But **it has not been checked
against an independent reference**. MadHat's `gnssdo-pps` arm (GNSSDO+ PPS on SDP2) measured the same PHC throughout. It is not
logged as a CSV; its observations are in bbgld's journal and KF. The PHC drift against the GNSSDO+ over the same window is the
cross-check that would make this X20P-independent.

**Update (lead, 10-11): the cross-check is NOT recoverable for this window.** bbgad@extts logs only its start banner, never per-observation offsets. Its ±20 µs gate is centred on the KF phase, so at 267 ns/s every GNSSDO+ edge fell outside it within ~75 s and was dropped unrecorded: a CLAUDE.md "a gate is DATA" violation, in exactly the window where the data would have settled whether the X20P's tAcc 1 µs was real. Queued: bbgad@extts to log every raw EXTTS offset, gated or not. A live one-point check (PHC − GNSSDO+ against the X20P's ~9 ms) waits for Bob. bbgld's own KF and slew history already index EXTINT by edge time (since deploy 10-07), so the arrival-index trap above affects offline TM2 analyses, not steering.
