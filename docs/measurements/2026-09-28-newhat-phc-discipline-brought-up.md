# NewHat's PHC: stepped onto TAI and disciplined from the F9T via EXTINT

**2026-09-28, NewHat (outdoors, back-yard table at FoB0, WiFi + tailscale).** Bob's
instruction: *"set up NewHat to tune the PHC frequency that way. Step the NewHat clock to get
it close if needed."* This is the FoB1 operating mode. Confidence: **measured.**

## Result

The loop is closed and holding. ~8 minutes after close, over 60 s (n=18):

| | |
|---|---|
| TM2 phase | median **+1.79 µs**, min +1.63, max +2.12, **sd 0.16 µs** |
| trend | +2.00 µs → +1.73 µs (still converging) |
| `accEst` | **14 ns**, steady |
| `adjfine` | +24,177 ppb |
| PHC − REALTIME | +36.999256 s |
| pins | SDP0 `2 0`, SDP1 `2 1` |

Comb confirmed alive on the new epoch by Survey from retained raw: HF 10 MHz fold **26.8 dB
(BBG0) / 19.6 dB (NESDR1)**, rival grids 1.2–2.0, 54 line-bins — pre-step levels exactly.

⚠ **Not yet at the documented 5.2 ns.** `tm2servo`'s header claims 5.2 ns for kp=0.704
ki=0.256; we are at 1.8 µs, three orders up, and still falling. Treat 1.8 µs as a *pull-in*
figure, not this loop's performance, and re-measure after it has run for hours.

## ROOT CAUSE of the 13-day error: there is no usable RTC, and the restore file is frozen

This is why the PHC was 13 d 4 h 7 m behind, and **it will recur on every boot, including at
FoB1**, until fixed. The chain, all four links measured:

1. **The Pi's RTC comes up with no time.** `rpi-rtc soc@107c000000:rpi_rtc: setting system
   clock to 1970-01-01T00:00:12 UTC (12)`. The device exists (`/dev/rtc0`) but is not holding
   time across power-down — no backup cell, or a dead one. (`hwclock` is not even installed.)
2. **systemd then restores the clock from a file whose mtime is frozen.**
   `/var/lib/systemd/timesync/clock` has mtime **2026-09-14 20:44:39Z**. That is
   `systemd-timesyncd`'s clock-restore file, and timesyncd is not the time daemon on this host
   any more (ntpsec/NTS is), so **nothing updates it** — every boot lands on 2026-09-14.
3. **igb seeds the PHC from that stale clock.** The journal's own first entry is stamped
   `Sep 14 15:44:41` (= 20:44:41Z) and carries `igb 0001:01:00.0: added PHC on eth1` — the
   seeding moment. `igb_ptp_reset()` uses `ktime_get_real_ts64()`.
4. **NTS then fixes CLOCK_REALTIME and nothing re-seeds the PHC.** Arithmetic confirms it
   exactly: PHC − uptime = **2026-09-14T20:44:37Z**, within 2 s of the restore file's mtime.

**So the PHC error equals (true boot time − 2026-09-14 20:44:39Z), and it GROWS by one day per
day until that file is touched.** It was 13 days because the file is 13 days old. This answers
Bob's earlier question — *"Do we need an RTC on our Pis?"* — with a measurement rather than a
principle: **not for accuracy, but for BOOT-TIME SANITY.** The deployed failure mode is not
drift, it is a node coming up 13+ days wrong, seeding its PHC, and serving that to PTP clients.

**Two independent fixes, and they are complementary:** (a) give the Pi a working RTC cell so
step 1 produces a plausible time; (b) make *something* keep the restore file current, or have
`bbgld` refuse to serve until PHC − REALTIME is sane. (b) is the one that also covers a dead
cell, so it is the load-bearing one — an RTC alone still fails silently when its battery dies.

### Filesystem consequence

Files written before the correction carry **Sep-14 mtimes**; `run3` straddles the step, so
NewHat mtimes are **not monotonic** and nothing may sort or window by them across the boundary.

## ⚠ A PHC STEP KILLS SDP1's PEROUT AND LEAVES SDP0 PULSING — sysfs reports both armed

The 13-day step at **1790566587 (03:36:27Z)** stopped the comb dead. Survey, from retained raw,
independently and before being told to look: HF 10 MHz fold **26.1 dB → 0.7 dB** at that second
on BBG0 (25.7 dB at −132 s, 0.7 dB at +108 s; line-bins 54 → 3), 16.8/18.2 → 0.5 on NESDR1;
on-grid peak fraction across LF/MF/5 HF tunes fell to **3 % / 6 % against 6 % chance**. Meanwhile
`/sys/class/ptp/ptp0/pins/*` kept printing `2 1`.

| pin | mode | survived a 13-day step? |
|---|---|---|
| SDP0 (1 Hz PPS) | target-time | **kept pulsing** — but its edge MOVED off the second (343.6 ms → 499.9 ms), so "survived" means emitting, not correct |
| SDP1 (32 kHz comb) | frequency | **STOPPED EMITTING** |

The edge landing at 499.9 ms is neither the old alignment nor a clean re-target
((343.6 − 346) mod 1000 ≈ 997.6 ms): after a step this large the driver recomputes the PEROUT
target from a base now 13 days stale, so the resulting phase is **arbitrary**. That is the
substantive reason `--align` re-arming after a step is mandatory rather than tidy.

This is RULE 1 step 3's hazard from a **new cause** — not a link bounce and not an `igb` reset,
but a time step — and it is the sixth entry in `ts2phc-silent-failure`'s family.

## THE ORDER MATTERS, and I got it wrong first

**Correct: step the PHC onto an exact integer offset from UTC → re-arm BOTH PEROUTs with
`--align` → fine-step from TM2 → close the loop.**

What I did first, and why each part failed:

1. Coarse-set PHC to `REALTIME + 37` **including the fraction**. This moved the PHC's
   *sub-second*, so both PEROUTs lost their alignment to whole PHC seconds — and killed SDP1.
2. Ran `tm2servo step`, which correctly nulled the resulting ~494 ms edge error **by moving the
   whole PHC** — taking PHC − REALTIME to **+36.496 s** and undoing the TAI alignment.

So arming before the step, or nulling the edge phase before fixing the integer second, put the
edge and the integer in direct conflict; each fix broke the other. The cost was a second comb
discontinuity in a live run. **Seconds logged:** step 03:36:27Z, first re-arm 03:41:49Z (epoch A,
75 s, scrap), PHC phase-step to TAI + re-arm 03:43:04Z (epoch B, current).

**Gift: a comb-free ~~antenna-only~~ control set, 03:36:27Z → 03:41:49Z** — ~~armed pins~~, known-good
chain, comb provably absent, ~~nothing else changed. The cleanest such window in the record.~~

⚠ **CORRECTED 2026-12-21 (Caleb, from my own session log of that night, excerpt in the caleb worktree's
`NOTES/step-20260928-tm2/`): NOT a clean control; caveat it before any use.**
- **Pins in NONE, MEASURED.** My `establish()` call, started 03:41:22Z, released BOTH pins (sysfs `0 0` on SDP0 and
  SDP1 in its output, which arrived 03:41:35Z) and then failed to re-arm on a path error. The 03:41:49Z re-arm started
  SDP1 at 03:41:50.5Z and SDP0 at 03:41:52.0Z (their PHC start times at PHC − REALTIME = +36.496 s). So both pins sat in
  func NONE, an undefined state (RULE 2), for 15–30 s ending at 03:41:50–52Z.
- **Something else changed, MEASURED.** tm2servo stepped the whole PHC by −493.9 ms at 03:40:58Z, inside the window.
- **SDP1 may not have been silent, [A] until tested** (Hardy's candidate on the I210 datasheet's FREQOUT loop, which
  toggles the pin once per catch-up step, ~8 ns). During the comb's ~583 s catch-up, SDP1 would have been driving a
  ~60–62.5 MHz square into the injector, not nothing. Supporting it: TIM-TM2's rising-edge counter advanced 11,156–31,225
  per message after the step, against ~1–2 per message before the step and after the re-arm (u-blox documents it as a
  rising-edge counter; on this firmware it ran ~1.35 per second against a clean 1 PPS, so it is not a strict edge count). The test is Survey's
  run5 retained dongle raw: a strong line at ~3.0–4.9 MHz (the square's alias on the 28.8 MHz direct-sampling ADC) during
  03:36:27–03:41:2xZ and not after 03:42Z.
- **What survives at most:** "comb absent from its own grid, pins armed, PHC unstepped" for 03:36:27–03:40:58Z, and only
  if that test comes back clean.

## ⚠ The PHC's free-run rate is NOT pinned — three estimates disagree

| method | value | reference |
|---|---|---|
| PHC vs system clock, 200 s | 21.685 ± 0.10 ppm slow | NTS-locked CLOCK_REALTIME |
| PHC vs GNSS, TM2 phase walk, 120 s | 17.832 ppm slow | GNSS |
| servo steady-state `adjfine` | ~24.2 ppm | GNSS (same TM2) |

These differ by far more than their quoted precisions, so **quote the free-run rate as ~20 ± 3
ppm, not to three decimals.** Known contributors: the system clock was still slewing after its
own step (so estimate 1 is partly a statement about ntpsec, not the PHC); estimate 2 fitted
phase against TM2's `count` field, and **`count` is not a reliable time base** (it has gaps at
~0.75 msg/s and went to apparently random values across the step); estimate 3 had not settled.
The servo's own settled `adjfine` after hours of running is the figure to trust, and none of
these is it yet. **I published 21.685 and then 17.832 to Survey as if each were final; both are
withdrawn as point values.**

## Two tool defects found and fixed (`a7b7d2e`)

- **`tm2servo` squelch was UTC-only** (`timeBase == 2 and valid`). This F9T reports
  `timeBase = GNSS (1)`, so it rejected **100 %** of samples — `step` aborted with *"only 0
  usable samples (10 squelched)"* while `accEst` was 14–17 ns and every sample was valid. The
  file's own header records the same predicate as **INERT** on a ZED-X20P. One predicate, two
  receivers, inert on one and total on the other, and **neither is the intended behaviour** —
  the lesson is that a gate keyed on a *configuration-dependent enum* has no safe default.
  Now: base checked for traceability only, `accEst` carries the numeric gate (`ACC_MAX_NS`).
- **`establish()` released both pins before checking it could arm them**, with `sdpout`
  resolved against the **cwd**. Run from `/home/bob` it looked for `/home/bob/sdpout.py` (the
  tools are in `/home/bob/tools`), released SDP0 and SDP1, then raised — leaving both at `0 0`
  on a host whose comb was feeding a live overnight run. **The function whose entire purpose is
  to establish state left the bench strictly worse than it found it**, which is
  `correct-end-state-dangerous-interval` exactly: the end state was always right and the
  *interval* did the damage. Now resolves helpers against `__file__` and preflights both before
  touching any pin.

Both have a **firing test** run deliberately against a constructed case, per the house rule
that a safeguard which merely passes is not evidence.

## Related

- `2026-09-27-newhat-phc-is-13-days-stale-and-undisciplined.md` — the discovery.
- [[ts2phc-wrong-second-trap]], [[dont-hand-roll-phc-discipline]] (one initial step allowed when
  too far to slew — 13 days is emphatically that), [[correct-end-state-dangerous-interval]],
  [[field-phc-is-the-gpsdo]].


---

## ⚠ CORRECTION 2026-09-28 — the free-run rate is ~−24 ppm, NOT −17.832 ppm. My TM2 fit used `count` as a time base.

**Three independent methods agree, and mine was the outlier:**

| method | PHC free-run rate | |
|---|---|---|
| comb-grid slope + ch22 pilot correction, two receivers (Survey) | **−24.10 / −24.15 ppm** | agree to 0.05 ppm |
| **the servo's own `adjfine` in closed loop** | **+23.50 ppm of correction** | i.e. cancelling −23.5 ppm |
| PHC vs the NTS-locked system clock (mine) | −21.685 ppm | ~10 % low |
| **PHC vs GNSS via TM2 phase walk (mine)** | **−17.832 ppm — WITHDRAWN** | **26 % low** |

**Cause: I fitted TM2 phase against the message's `count` field and labelled ns-per-count as
ns-per-second.** `count` advances **~1.35 per second** on this receiver (increments of 1 and 2
between consecutive messages; 120 counts across 90 messages in 90 s), so the slope read low by
exactly that factor: 17.832 × 1.352 = 24.1 ppm, which is what the RF says.

**I had written the warning and then broke it in the same session.** From the message that reported
this very number: *"the `count` field went from monotonic to apparently random across the step …
whatever that column is, it is not a usable edge counter. **Do not use it as a time base in any
fit**"* — and the fit that produced −17.832 used it as the time base. Flagging a hazard does not
disarm it; the fix has to be in the code that runs.

**And the independent check was in my own first output.** The very first servo reading said
*"adjfine +24,177 ppb (17,832 ppb is the free-run error it must cancel)"*. A 6,300 ppb disagreement
between the commanded correction and my measured error was printed on screen, and I explained it away
as the servo not having settled. **In closed loop `adjfine` IS the free-run error**, so the servo was
telling me the answer continuously for two hours. *"Trust a number that agrees with a previous one →
suspect it"* has a mirror this time: a number that **disagrees** with an independent one is a finding,
not a nuisance to be explained away.

**The irony worth recording:** I withdrew the 21.685 ppm system-clock figure as contaminated by a
still-slewing reference and promoted the 17.832 ppm one because its reference was GNSS. The
contaminated one was within 10 % of the truth; the "better-referenced" one was 26 % low. **A superior
reference does not survive an inferior time base**, and I discarded the more accurate measurement in
favour of the more principled one.

### Ringing is NOT indicated — that hypothesis is refuted too

~1.35 counts per second suggested spurious EXTINT edges (the documented F9P signature: +180–400 ns
late edges, 24.8 % of edges, **strictly one-directional**). **Refuted from the servo log**, 7,945
samples: phase about its median splits **3,970 above / 3,959 below**, |p99|/|p1| = **0.85**, skew
(mean − median) = −16.6 ns. A one-sided late population would be unmistakable and is absent. So the
extra counts are **not** spurious edges; `count` is simply not a 1 Hz edge counter in this firmware —
consistent with it going non-monotonic across a time step — and its meaning remains unidentified.

**What this does NOT change:** the limit cycle (~500 ns rms, ~600 s) and the ~41 s of implied loop
delay stand — they were measured from phase and `adjfine`, neither of which used `count`. The lesson-10
latency conclusion is unaffected.

## 2026-09-30 — the i210 XO's temperature dependence: two independent estimates agree in sign and order, against a PROXY

**Survey's three points, XO = comb-grid slope + pilot-corrected ε_d** (so the PHC's own rate, the
receiver's crystal removed):

| when | SoC temperature | i210 XO |
|---|---|---|
| 2026-09-27 indoors | not logged | −27.45 ppm |
| 2026-09-28 outdoors | 30–34 °C | **−24.10 ppm** |
| 2026-09-30 indoors, run6 | 43.9–46.1 °C | **−27.67 ppm** (two receivers agreeing to 0.03 ppm: −27.68 / −27.65) |

09-28 → 09-30: **−3.57 ppm over ~+13 °C ≈ −0.27 ppm per °C of SoC temperature, warmer = slower.**

**Independent corroboration from the 2026-09-28 dawn ramp** (§10a above, servo closed, continuous over
2 h rather than three points across days): `adjfine` +23,372 → +24,861 ppb while SoC went
26.00 → 29.09 °C. `adjfine` is the *correction*, so the XO moved **−1.489 ppm over +3.09 °C =
−0.48 ppm per °C of SoC temperature**, same sign. (Uncertainty ~10 %: the loop was limit-cycling with
~150 ppb of proportional term riding on the frozen output.)

**Two estimates, −0.27 and −0.48 ppm/°C, same sign, same order — and the spread between them is the
caveat.** At *similar* SoC temperature the two datasets disagree: my ramp at SoC 29.1 °C gives
−24.86 ppm; her outdoor mean at 30–34 °C gives −24.10 — **0.8 ppm apart at the same proxy reading.**
So SoC temperature explains only part of the XO's movement.

### ⚠ SoC temperature is a PROXY, and a poor one for this purpose

The i210's XO is on the I210-T1 card, not the SoC. SoC temperature tracks **CPU load** strongly
(the dawn-ramp bins show it moving 1 °C in a minute with load) and ambient only loosely; the XO
tracks ambient plus its own board's dissipation. A slope quoted "per °C of SoC" is therefore a
correlation through ambient, **not the XO's tempco**, and it will differ between a loaded and an idle
Pi at the same ambient. That is consistent with the 0.8 ppm disagreement above.

**For the tracking Bob asked for** — temperature and stability, so `bbgld` can model the XO — the
regressor has to be measured **at the card** (a sensor on the I210-T1, or at minimum ambient beside
it), against the servo's `adjfine` when disciplined or the comb slope when not. Survey's per-cycle
SoC logging (`6b3d1f8`) and per-minute `temp.log` are the right *shape* and the wrong *location*;
the fix is one sensor. Until then, quote the relationship as *"about −0.3 to −0.5 ppm per °C of SoC
temperature, warmer = slower, proxy only"* and never as a tempco.

**A consequence for the sampling-clock beat, predicted not measured:** the beat's null sits at
`adj_null ≈ −ε_XO + ε_d`. With ε_XO at −27.7 ppm indoors and ε_d(BBG0) +0.67, the null should now be
at **≈ 28.4 ppm** against the **27.2 ppm** measured outdoors on 09-28 — the null moves with the XO,
by construction. Worth one measurement when the PHC is next servoed indoors; if it lands near 28.4
the framework is closed end to end.
