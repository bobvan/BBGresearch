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

**Gift: a comb-free antenna-only control set, 03:36:27Z → 03:41:49Z** — armed pins, known-good
chain, comb provably absent, nothing else changed. The cleanest such window in the record.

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
