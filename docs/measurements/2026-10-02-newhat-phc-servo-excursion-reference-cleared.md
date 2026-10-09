# 2026-10-02 — NewHat PHC servo excursion: reference cleared by a passive tap, disturbance is oscillator-side

**Measured 2026-10-02 12:00–12:20Z by the lead, from Survey's notice.** *Conditions:* NewHat (FoB0 attic) *[correction 2026-10-08: FoB1 -- NewHat had been at FoB1, an attic, since first light 2026-10-01 15:39Z (`2026-10-01-fob1-first-light.md`); caught by Hardy]*,
i210 PHC disciplined by `tm2servo.py run 36000` under `servosup.sh` (kp 0.044, ki 0.001, dt 1 s, frequency-only),
error signal = ZED-F9T TIM-TM2 timestamps of the PHC's own SDP0 1 Hz PEROUT on EXTINT; current instance launched
**2026-10-02T03:15:28Z**. SDP0/SDP1 driver state `2 0 / 2 1` throughout. **Report-only: no hardware state was
touched.** The one host change is a read-only temperature logger (below).

## What Survey saw, and what the log actually says

Survey reported err within ±100 ns all night then −190…−313 ns "in roughly the last 25 minutes before 12:00Z".
Three properties of `tm2servo-conv.log` change that reading, and both of us missed the first two:

1. **Column 1 is elapsed seconds `t` since the instance launched**, not a row number (header `t  phase ns  freq ppb
   notes`). t = 31526 is 12:00:54Z.
2. **The stdout log prints every sample with |err| < 100 ns but only 1 in 5 otherwise**
   (`if len(hist) % 5 == 1 or abs(ph) < 100`). Any row-count statistic undercounts excursions ~5×, and a dense tail
   of small-error lines looks like recovery. *Time-weighted* (each printed line held to the next), t 30000–31526 is
   **60 % beyond ±150 ns and 13 % beyond ±500** (row count said 28 %). I told Bob it had "recovered" from the last
   60 lines; it had not.
3. **Rejected samples are four-token lines** (`SQUELCHED`, `late-edge reject`) and a 3-column parse drops them. In this
   instance there are **zero** of either — so accEst ≤ 1000 ns (the squelch bound) for every sample, which is a
   sanity bound and not a fix-quality statement.

## The excursion is 3.5 h old, ongoing, and ringing at the loop's natural period

Per-600 s worst |err| across the instance: 300–700 ns settling for the first ~90 min, then **116–290 ns from
04:45Z to 08:32Z** (the quiet night), then from **t ≈ 19200 (08:35Z, 03:35 local — pre-dawn, not sunrise)**: 456,
310, 405, 279, 295, 325, 335, 301, 505, 689, **1145 (t 25288 = 10:16:56Z)**, 847, 831, 658, 965, 639, 689, 959,
656, 711, 449, 687 … and the hourly worst for 11:35–12:35Z is **1229 ns** — still worsening at the time of writing.
The 10:17Z event is not a glitch: a smooth swing +231 → −1145 → +402 → −211 → +130 → −538 ns over t 25088–25625.

Periodogram, 1 s resampled: quiet regime rms **82 ns**, dominant period **227–262 s**; degraded regime rms
**281 ns**, dominant period **540–720 s**. The loop's own natural period is 199 s (ω_n = √(ki·g) with g ≈ 1 ns/s per
ppb; ζ = kp/(2√ki) = 0.70), so the quiet-night spectrum is the servo ringing on small kicks and the degraded one is
a **9–12 minute disturbance** the loop cannot suppress — a PI with ω_n at 200 s has gain ≈ 1 at 600 s, so this
passes straight through. `adj` trend: quiet +6 ppb/h (sd 23 ppb about trend); degraded **−206 ppb/h** (sd 61 ppb).

## Reference cleared — by a passive `strace` tap, not by opening the port

The discriminator is accEst (CLAUDE.md). `tm2servo` **parses it and writes it to CSV only when `LOG` is set, and
`servosup.sh` never sets `LOG`** — so it has been computed and dropped on every sample since 09-28 (the
"computed then DROPPED" family). Opening the F9T's serial port from a second process would steal bytes from the
live servo's UBX stream, so that was ruled out and Survey was told not to.

Instead: `sudo timeout 60 strace -p <tm2servo pid> -e trace=read -s 8192 -xx` — ptrace sees every byte the
receiver sends without consuming any, hardware untouched, servo log verified advancing across the tap
(t 32126 → 32189). Parsed from the tap (60 s, 127 kB, 60 of each message):

| | value during the tap |
|---|---|
| TIM-TM2 accEst | **15 ns on all 60 frames**; flags 0xCD = timeBase GNSS, timeValid 1 |
| NAV-PVT | **3D fix, 21–22 SVs, tAcc 27 ns, pDOP 1.03–1.11** |
| NAV-CLOCK | tAcc 7 ns, fAcc ~346 ps/s |
| EXTINT sub-ms phase (towSubMsR) | 999,496–999,531 ns → PHC PPS ≈ −500 ns from the GNSS second, 35 ns p-p over 8 s |
| servo log, same window | n = 31, mean −157 ns, range −543 … +40, adj 26398–26411 |

A receiver holding 15 ns accEst on 21 satellites at pDOP 1.1 while the servo error swings ±500 ns is a **good
reference measuring a bad clock.** The stale-fixed-position hypothesis (survey-in from the back yard, receiver now
in the attic) is excluded by the same numbers — a wrong fixed position shows up in tAcc/accEst and it is not there.
Also enabled on this port and now known: NAV-SAT (0x01 0x35), NAV-SIG (0x43), RXM-RAWX/SFRBX, MON-RF (0x0A).

## Host cleared

No second `ptp0` steerer (ntpd steers the system clock, no refclock on the port); no USB, igb, thermal or
undervoltage events in the kernel log since 03:15Z; `get_throttled` 0x0; pins `2 0 / 2 1`. The only journal
entry at the onset is a no-op `apt-daily` at 08:34:18Z (deactivated the same second). Survey's run9: fixed
64-tune plan every 240 s since 17:28Z, cycle 226 at 08:34:11Z identical to the 225 before it, dongles idle 75 % of
the time including at the onset — not the cause and no symptom.

## Not new: the attic era has looked like this all week

Hourly worst |err| per instance (first 20 min skipped), attic era:

| instance (UTC) | adj trend | hourly max \|err\|, ns |
|---|---|---|
| 09-30 22:52 | −13 ppb/h | 815 782 779 697 578 465 366 428 511 496 |
| 10-01 08:52 | −52 | 467 551 532 **1054** 378 187 |
| 10-01 17:15 | −106 | **1204** 856 886 654 570 348 267 126 289 356 |
| 10-02 03:15 | −55 | 696 356 186 211 289 456 **1145** 965 **1229** |

Range 126–1229 ns, typical ~500, no repeating onset hour — so **not a thermostat program or any daily schedule**.
This morning is the upper end of the standing condition. (The 09-28/29 back-yard bring-up instances read
2–18 µs and are a different configuration; not comparable.)

## What it is, as far as the evidence goes, and what is open

**Oscillator-side (or EXTINT-path) disturbance with a 9–12 min period, ±60 ppb in the servo's output, on top of a
−200 ppb/h frequency ramp, through a servo whose bandwidth is an order of magnitude too low to suppress it.**
Thermal is the natural candidate (bare i210 on a HAT stack in an unconditioned attic; a −200 ppb/h ramp at the
~10 ppb/°C quoted in `2026-09-19-two-i210-crystal-comparison.md` would need −20 °C/h, which is implausible — so
either that tempco figure does not apply at this operating point, as the 09-28 bring-up page already warned, or the
disturbance is not bulk temperature). **Open.** To settle it a read-only logger of the **DS3231's thermometer** (on
the HAT stack, the nearest sensor to the XO), CPU and RP1 temperatures every 10 s was started at **12:15Z**
(`~/thermlog.sh` → `~/thermlog.csv` on NewHat, `flock`-guarded); correlate against `adj` after a few hours.

**Consequences.** (1) run9 captures after ~08:35Z carry a watermark epoch up to ~1.2 µs off GNSS; survey
measurands unaffected (Survey will record it). (2) Against the gen-1 **20 ns RMS** target this servo/host
combination is not close — a bbgld design input, already anticipated by `servosup.sh`'s header (gains must be
explicit, "run it longer is measurably worse at tracking a dawn") and `bbgld-phc-discipline-lessons.md` 10a.
(3) **Standing fix, not applied today:** export `LOG=~/tm2servo-<date>.csv` in `servosup.sh` so accEst, flags and
timeBase are persisted per sample; costs one supervisor restart (~5 s of undisciplined PHC, PEROUTs untouched),
and belongs in a quiet window with a change notice.

## Method notes worth keeping

- **A passive `strace` on the process that owns a serial port is a non-invasive read of everything the device
  sends.** It is the only safe way to see accEst/NAV-PVT while a servo holds the port. Verify the tracee's log
  advances across the tap; use `timeout`.
- **Two parse traps in one log:** elapsed-seconds-not-row-number, and conditional print density. Any statistic
  on a selectively printed log must be time-weighted, and "the tail looks fine" is the dense branch talking.
- **`pgrep -f <name>` over `ssh host '… <name> …'` matches the remote shell carrying your own command text**, so
  an "already running" guard reads true on first start and the thing never starts. Use `flock` in the script.
- **The F9T's time mode is settable state nobody recorded** (Survey's bounded negative: zero hits in docs/,
  tools/, memory, NewHat's tools, run9 meta). It did not matter today because the tap excluded it; RULE 2 says
  it should have been in the record regardless.

## ⚠ AMENDED 2026-10-03 02:55–03:00Z (lead) — thermal is MEASURED, and the accEst log now exists

**1. The slow ramp is the crystal following the attic, measured.** The DS3231 logger started at 12:15Z gave 14.7 h of
overlap with the servo (60 s grid, 880 points). **corr(adj, T_DS3231) = +0.967, slope +238.9 ppb/°C**, best at zero lag
(0.962 at 5 min, 0.921 at 30 min). DS3231 swung **27.50–35.25 °C**; adj swung **26,212–27,899 ppb** — 1,690 ppb for
7.75 °C, the same number. corr(adj, CPU temp) = +0.920. Hourly, UTC (err rms time-weighted):

| hour | DS3231 °C | adj ppb | err rms ns | hour | DS3231 °C | adj ppb | err rms ns |
|---|---|---|---|---|---|---|---|
| 02 12Z | 28.95 | 26252 | 325 | 02 20Z | 34.92 | 27879 | 293 |
| 02 13Z | 28.35 | 26212 | 331 | 02 21Z | 34.81 | 27899 | 176 |
| 02 14Z | 28.62 | 26303 | 242 | 02 22Z | 33.90 | 27759 | 222 |
| 02 15Z | 28.92 | 26411 | 450 | 02 23Z | 33.64 | 27512 | 139 |
| 02 16Z | 29.95 | 26785 | 204 | 03 00Z | 31.33 | 27101 | 101 |
| 02 17Z | 30.39 | 27169 | 176 | 03 01Z | 30.30 | 26800 | 242 |
| 02 18Z | 33.16 | 27378 | 394 | 03 02Z | 29.60 | 26565 | 309 |
| 02 19Z | 34.28 | 27676 | 329 | | | | |

This is **24× the ~10 ppb/°C** that `2026-09-19-two-i210-crystal-comparison.md` quotes from
`i226-phc-freq-control-verified` and uses to dismiss thermal ("needs ~2000 °C"); the 09-28 bring-up page had already
flagged that figure as a correlation through ambient. 239 ppb/°C is the ordinary slope of an AT-cut crystal 5–10 °C off
turnover, so the recorded figure is the one to re-examine. **Caveat, stated:** the DS3231 sits on the HAT stack, not on
the NIC, so this is d(adj)/dT at the stack sensor and scales by the (unmeasured) ratio of the XO's own temperature swing
to the sensor's. **What it does not explain:** in the 5–20 min band, adj rms 15.2 ppb against T rms 0.157 °C, corr only
**+0.40** — at 239 ppb/°C the temperature would predict ~37 ppb, so the fast kicks are partly thermal at most; still open.
Note the err-rms column does not track temperature level (worst at 15Z and 18Z, best at 00Z): the fast disturbance and
the slow ramp are different things.

**2. The accEst log exists from 02:57:07Z.** `servosup.sh` now launches `sudo env LOG=/home/bob/tm2servo-<launchUTC>.csv
python3 … tm2servo.py …`, so every instance writes the per-sample CSV tm2servo already knew how to write:
`t_s,phase_ns,freq_ppb,flags,timeBase,valid,accEst_ns`, dense, no 1-in-5. First file `tm2servo-20261003T025707Z.csv`,
accEst 12 ns, flags 0xCD. The repo copy `tools/node/servosup.sh` carries the same edit (host and repo were diffed; the
only hunk is this one). **Cost, measured:** the old tm2servo died within a second of its supervisor (not by my kill —
the PID was gone before the kill arrived; cause not chased), so the PHC ran on frequency hold from the last steered
sample at **02:56:20Z to 02:57:07Z, ~47 s**; the new instance opened at −332 ns and read −91 ns at t = 100 s. Pins
`2 0 / 2 1` before and after, PEROUTs untouched, **epoch unmoved**, PHC − REALTIME +37.001 s. No capture was live.

**3. `tools/node/thermlog.sh` added** — the read-only DS3231/CPU/RP1 logger, `flock`-guarded (its first launch failed
because `pgrep -f thermlog.sh` matched the ssh shell carrying the script text: the self-match row, via ssh).

## ⚠ AMENDED 2026-10-03 09:10Z (lead) — first night with the dense CSV: the reference is cleared through 69 excursions, run10 is not the cause, severity grew

**From `tm2servo-20261003T025707Z.csv` (02:57–09:05Z, 21,898 accepted samples, 0 squelched, timeBase GNSS and valid
on every row).** Phase rms **409 ns**; beyond ±150 ns **68 %** of the time, beyond ±500 ns **20 %**; peak **±1.4 µs**
(−1405 at 08:08Z, +1274 at 08:50Z). **accEst 11–16 ns throughout — median 15 inside the excursions and 15 outside;
corr(|phase|, accEst) = +0.16.** 69 excursions beyond 500 ns were catalogued individually: every one carries accEst
13–16. So the single 60 s `strace` tap of 10-02 is now a six-hour, 69-event result — **a good reference measuring a bad
clock**, and the F9T can be struck from the suspect list for good.

**run10 excluded as the cause, by fold.** The excursions appear ~every 2.6 min (median interval 158 s, IQR 107–295)
alternating in sign, and run10 launched at 03:30:00Z on a **240 s** cycle with longer dongle duty than run9 — a natural
suspect (USB current → supply → XO). Folding phase and 30-min-detrended adj onto 240 s from the launch epoch gives
peak-to-peak **103 ns / 180 ppb**, against off-period control folds (223/233/251/263 s) of 64–100 ns / 171–196 ppb —
ratios **1.2× and 1.0×**, i.e. no cycle-locked structure at all. The capture cadence is not in the servo.

**Severity grew and the period lengthened.** Dominant adj periods tonight **850–1,600 s** (14–27 min) against 540–720 s
on 10-02 and the loop's own 199 s on the quiet night. DS3231 fell 32.5 → 27.5 °C over the night; corr(adj, T_DS3231)
only **+0.62** at **+105 ppb/°C** — half yesterday's 14.7 h slope and much weaker than its +0.967 — so the HAT-stack
thermometer explains the slow trend and **not** the fast structure.

**Standing hypothesis, named as such:** forced-air heating cycling in a cooling attic blows warm air across the bare
i210 in ~15–25 min cycles; the NIC's crystal (small thermal mass, in the airflow) swings ±0.3–0.5 °C (±80–120 ppb at
239 ppb/°C) while the DS3231 under the self-heated Pi barely sees it. **Test, not analysis:** a thermometer **on the
NIC** (or the i210's own die temperature if exposed), logged beside the CSV; and the enclosure/heater route the design
notes already carry. Alternatives not excluded: a supply-rail effect uncorrelated with the dongles; something periodic
in the house we have not thought of.

**Consequence for run10:** the watermark epoch at NewHat wanders ±1.4 µs on a ~2–5 min timescale all night — larger
than the MF half-cell (~0.5 µs). Survivable **only because the per-second CSV exists**: subtract `phase_ns` at each
capture's second (sign as tm2servo prints it). That is the first measured payoff of closing the computed-then-dropped
hole, one night after it was closed.
