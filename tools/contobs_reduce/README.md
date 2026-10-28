# contobs_reduce — Survey's offline reductions of contobs runs

Analysis-only scripts behind the run5 reduction, the wander1 test and the 1 Hz code-step follow-ups
(`docs/design/continuous-observation.md`, *Result: COMMON*). They read a contobs output directory
(`meta.json`, `chunks.jsonl`, `fields.jsonl`, `fields.c64`, `pilot.c64`) and touch no hardware. Run them on gt,
**never on a lab host during a contobs run.**

Conventions: CMC = x_f − x_p (field time error minus pilot time; the dongle clock cancels); **+ns = later arrival**;
RS = 4.5e6·684/286 exactly. Helper scripts `exec` the loader from their own directory; data directories are
taken relative to the working directory. Several scripts hard-code `r5_NewHat/` and `r5_MadHat/` (run them from
the directory holding both pulls).

| script | what it does | usage |
|---|---|---|
| `cmc5.py` | the CMC loader: per-segment rate, 1-s sd, kept %, pilot phase jumps > π/2 (**not** confirmed slips), worst 50-ms RMS fade; cross-site blocks when given two runs | `cmc5.py RUN [RUN2]` |
| `seg5.py` | per-segment stats table for one run | `seg5.py RUN` |
| `wander.py` | the **pre-registered** two-dongle wander test: gate, detrend per segment, ρ5/ρ1, shifted-lag null, Bartlett N_eff + Fisher CI, verdict table, coherence at 1 Hz | `wander.py RUN_A RUN_B [T_FROM T_TO]` |
| `wander_matched.py` | wander with detrend spans 4200/300/60 s, plus sd(A−B) per averaging time | edit paths at top |
| `fold1hz.py`, `fold1hz2.py` | fold code on the UTC second vs on chunk phase; x_f / x_p / CMC decomposition of the 1 Hz step | `fold1hz.py T1 T2` (Unix s) |
| `foldamp.py` | fold correlation-peak height, s, ADC rms/peak on the UTC second | `foldamp.py T1 T2` |
| `slope.py` | code vs correlation-peak-height slope (ns/dB), in-sample | `slope.py T1 T2` |
| `oos.py` | out-of-sample test of that slope (segment mean removed, **no high-pass**) | `oos.py` |
| `ppsedge.py`, `ppsedge_fine.py` | locate SDP0 transitions in HF epoch raws (u8 IQ, 1 s envelope fold, square fit) and fold code on that phase | `ppsedge.py RUN EPOCHDIR T1 T2` |
| `edgelocal.py` | ±25 ms code scan about the SDP0 edges (run5 result: inconclusive) | hard-coded run5 window |
| `fmclear.py` | pilot clearance from the f_m sideband ladder vs `adj` (8 ns tick) | `fmclear.py` |

**Superseded and deliberately not here:** `shape.py` (its natural-profile and out-of-sample parts high-passed peak
height and returned 0 %; `oos.py` replaces it).

Known traps already fixed in these copies: the field-count wrap when eps·T exceeds half a field (incremental count,
not one `round()`); fade from 50-ms RMS, not a single-sample minimum; a script that `exec`s `wander.py` must strip
its `exec` line or it recurses.
