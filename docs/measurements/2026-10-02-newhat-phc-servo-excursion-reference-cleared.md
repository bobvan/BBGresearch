# 2026-10-02 — NewHat PHC servo excursion: reference cleared by a passive tap, disturbance is oscillator-side

**Measured 2026-10-02 12:00–12:20Z by the lead, from Survey's notice.** *Conditions:* NewHat (FoB0 attic),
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
