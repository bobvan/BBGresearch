# Two i210 crystals agree to 0.6 ppm; a different-lot i226 sits 40 ppm away

**Date:** 2026-09-19 · **Instruments:** the two i210 cards in the project — NewHat
(live, ts2phc locked to GNSS) and clkPoC3 (ts2phc ran 13:02–14:13 today, then
stopped; the correction it left is still applied) · **Method:** read the applied
PHC frequency correction with `clock_adjtime(modes=0)`, a pure read ·
**Confidence:** measured.

## Result

| card | applied `adj` | distance to the +64 ppm null | f_m if driving a 32 kHz comb |
|---|---|---|---|
| NewHat | **+28.44 … +28.58 ppm** | 35.4–35.6 ppm | 4427–4445 Hz |
| clkPoC3 | **+27.835 ppm** | 36.17 ppm | 4521 Hz |
| **spread** | **0.61–0.75 ppm** | | |

`adj` equals the crystal's own error with the sign reversed: a correction of
+28 ppm means the crystal runs ~28 ppm **slow**. Both parts are slow, by nearly
the same amount, and both sit on the **same side** of the null.

NewHat's own reading moved by 0.14 ppm between two reads minutes apart. That is
the ts2phc servo hunting, and at 125 Hz/ppm it predicts ±18 Hz of f_m wander —
which matches the 4393–4397 Hz spread measured directly off the sidebands on
2026-09-18. Two independent routes to the same jitter.

## The finding that matters: these are not independent draws

Intel's recommended crystal (Table 11-15) is ±30 ppm initial tolerance. Two
*independent* draws from that range landing within 0.61 ppm has probability
~2%. With a sample of two this is suggestive rather than proven, but the natural
explanation is that both cards carry crystals from the same lot or reel.

**If crystal error is lot-correlated, the null hazard is not independent across
units.** The comfortable version of the risk — "a null is only ~8 ppm wide out of
256, so a few percent of units might be affected" — assumes each unit draws its
own error. It does not hold for a fleet built from one reel: if the reel's centre
happens to sit near a null, **every unit is affected at once**, and the failure is
the silent one (a frozen edge-placement offset, up to 8 ns, unknown per boot, that
passes every gate we own — see `2026-09-18-comb-phase-modulation-4.4kHz.md`).

This is an argument that could not be made from one card, and it strengthens two
decisions already on the table: keep the null detector always-on
(`tools/combnull.py`), and prefer a TCXO, whose ±2 ppm keeps `adj` ~59 ppm clear
of the null regardless of what any reel does.

## Two traps found while measuring

**1. ts2phc's logged `freq` has the OPPOSITE SIGN to `clock_adjtime`.** The journal
on NewHat reads `freq -28319` (ppb) while the kernel reports **+28.44 ppm**. Taking
the sign from the log predicts f_m = 11540 Hz; the kernel's sign predicts 4445 Hz
against **4395 Hz measured**. The log is the convenient source and it is the wrong
one. `combnull.py` reads the kernel, and its `--selftest` exists to catch exactly
this inversion.

**2. A hardcoded syscall number is not portable.** `clock_adjtime` is 305 on
x86_64 and 266 on aarch64; both benches here are aarch64, and the x86_64 number
returned **ENOSYS** — which reads as "your kernel lacks this feature" rather than
"you dialled the wrong number". Now calling glibc's `clock_adjtime` wrapper.

## What is NOT established

clkPoC3's `adj` is 5 hours stale. TIMINCA persists until the driver reloads, so
the value is real and GNSS-derived (ts2phc had ~71 minutes to settle), but the
crystal may have moved since. An independent check — free-running PHC rate against
`CLOCK_REALTIME` — gave **+0.979 ± 0.023 ppm**, consistent with *either* ~1 ppm of
crystal drift since 14:13 *or* clkPoC3's `systemd-timesyncd` being ~1 ppm off in
frequency. Those cannot be separated with timesyncd as the reference, and the
formal ±0.023 ppm error bar is statistical only — it does not include the
reference's own wander, which dominates. To settle it, re-enable ts2phc on
clkPoC3 and re-read once it locks.

Two samples also cannot establish a lot distribution. The correlation claim is
"consistent with, and most simply explained by, a shared reel" — not a measured
manufacturing spread.


## ADDENDUM 2026-09-19 — a third part, from a different lot and era

Bob asked how the i226 in MadHat compares. It is a genuinely discriminating test,
because there was an alternative explanation for the 0.6 ppm agreement that I had
not stated: **if the driver's nominal TIMINCA increment were slightly wrong, every
i210 would report the same non-zero `adj` with a perfect crystal** — a systematic,
not a shared reel. The i226 is different silicon on a different driver (`igc`), so
it separates the two.

| part | host | crystal error | how obtained |
|---|---|---|---|
| i210 | NewHat | **−28.44 ppm** (slow) | `adj` while GNSS-locked |
| i210 | clkPoC3 | **−27.84 ppm** (slow) | `adj`, GNSS-derived, 5 h stale |
| **i226** | MadHat | **+11.79 ppm (FAST)** | free-running PHC drift vs ntpd-disciplined REALTIME |

**The systematic hypothesis is dead.** A wrong nominal increment would push all
parts the same way; the i226 sits 40.2 ppm from the i210 pair and on the *opposite
side of zero*. The two i210s clustering inside 0.61 ppm while a different-lot part
lands 40 ppm away is what lot-correlated crystal error looks like.

**What the i226 actually is (Bob, after this was first written):** an ordinary
off-the-shelf Intel i226 NIC card on a PCIe baseboard — *not* the TimeHAT. I had
hedged that the oscillator might be a modified one, because MadHat's history
includes a failed TCXO→OCXO conversion. That conversion was on the **TimeHAT**,
which Bob removed from MadHat entirely rather than repair; the TimeHAT still
carries its **stock TCXO** and lives elsewhere. So the hedge is withdrawn in the
favourable direction: a commodity NIC is a *cleaner* independent draw than the
TimeHAT would have been — different vendor, lot and era from both i210 cards.

Caveat that does remain: a free-running measurement gives crystal error **plus**
any error in that driver's nominal increment, and one part cannot separate them.
The sign-and-magnitude difference is decisive regardless. The ±0.009 ppm on the fit
is statistical only; `ntpd` had settled over 5 days, so its own frequency error is
probably <0.5 ppm, but that is an assumption, not a measurement.

### The TimeHAT already uses a TCXO — corroboration, and a testable prediction

Worth recording for the hardware decision: the OCP TAP TimeHAT ships a **stock
TCXO** for its i226. That is independent corroboration of the TCXO recommendation
arrived at here from the null analysis — a board designed for timing by people who
were not thinking about our comb reached the same part choice.

It also offers a clean test of a prediction that is currently **derived, never
observed**: that a TCXO parks `adj` near 0, which is exactly the midpoint-collision
case (`per_ns` is an integer, so `adj = 0` forces frac to an exact eighth and puts a
harmonic k ≤ 4 on the comb-grid midpoint). Reading `adj` on a disciplined TimeHAT
would show directly whether a TCXO lands in that regime. It needs the TimeHAT
powered somewhere with a PPS, which it currently is not.

Were the i226 disciplined and driving a 32 kHz comb, `adj = −11.79 ppm` would put
it **75.8 ppm from the nearest null, f_m = 9474 Hz** — healthier than either i210,
and on the far side of zero from them. Three parts, three different distances to
the null, none of them chosen.

### A live silent failure found on the way

`ts2phc.service` on MadHat has been **active and running since 2026-09-14** — five
days — with the applied correction at **exactly +0.0000000 ppm** and the PPS assert
counters reading `#0`, i.e. zero events ever received. The crystal is 11.8 ppm off,
so a working servo would have parked near −11.8 ppm within seconds. The unit is
green, the process is alive, and it has never disciplined anything. This is the
failure mode in `ts2phc-silent-failure`, seen in the wild; the bench moved to NewHat
and the service was left running. Benign here only because nothing depends on
MadHat's PHC.

### An attempted measurement that FAILED, and why it is recorded

I tried to measure the i226's SYSTIM increment directly by testing whether PHC
reads are congruent modulo a candidate tick. **The i210 control falsified the
method**: a part known to have an 8 ns tick showed no congruence at 8 ns. PHC
software reads include the sub-nanosecond `SYSTIMR` residue, so they do not
quantise at the tick — the 8 ns granularity governs *edge latching* (EXTTS/PEROUT),
not register reads. The control is the only reason this is not being reported as a
result.

**So the i226's tick period remains OPEN, and it matters**: the null positions are
`(per_ns mod tick)/per_ns`, so an i226 with a 5 ns tick would have *different nulls
at different places* from everything computed in `perout-tick-quantization-design`.
Any BBG design built on an i226 rather than an i210 must re-derive them. Settling it
needs EXTTS timestamp quantisation — which needs a PPS into an SDP, and MadHat's is
not connected.


## ADDENDUM 2 — the TimeHAT's TCXO, measured (not from logs)

Bob asked whether the TimeHAT's frequency offset could be recovered from `ts2phc`
history. **It cannot — there is none** — but the number is obtainable by direct
measurement, which is better.

**Log archaeology came up empty.** The board lives on its own host (the i226 PHC
there reports `clock_name = 54494d45006b`, which is ASCII **"TIME"** in the MAC —
a nice confirmation of identity). That host has **zero** `ts2phc` freq lines and no
`ts2phc` running. MadHat has zero, and its journal only reaches 2026-09-09, after
the TimeHAT left. clkPoC3 has 269,353 freq lines but they are all April 2026 and
overwhelmingly railed at −100,000,000 ppb (a servo that never locked); the few sane
values (~−7.1 ppm) cannot be attributed to a specific board without more work.

**Measured instead.** The TimeHAT's PHC is free-running (`adj` exactly +0.000000),
so its raw oscillator is directly observable:

> **PHC vs CLOCK_REALTIME = +0.6064 ± 0.0096 ppm** (fit over 41 samples / 300 s)

The ± is statistical only. `CLOCK_REALTIME` there is disciplined by
`systemd-timesyncd`, whose own frequency error is plausibly a few tenths of a ppm,
so the honest claim is **"the TCXO is within about 1 ppm of nominal"**, not 0.61 ppm.
That is enough to settle the design question.

### Four oscillators, and the TCXO prediction is confirmed

| oscillator | part | error | vs nominal |
|---|---|---|---|
| crystal | i210, NewHat | −28.44 ppm | |
| crystal | i210, clkPoC3 | −27.84 ppm | same lot as above |
| crystal | commodity i226 NIC | +11.79 ppm | different lot/era |
| **TCXO** | **TimeHAT i226** | **+0.6 ± ~0.5 ppm** | **20–50× closer than any crystal** |

This confirms, on hardware, a claim that was previously **derived and never
observed**: a TCXO parks `adj` within ~1 ppm of zero — which is squarely the
midpoint-collision regime, since `per_ns` is an integer and `adj = 0` forces frac
to an exact eighth with a harmonic k ≤ 4 on the comb-grid midpoint.

**Consequence for the design:** if we adopt a TCXO, the deliberate ~16 ppm offset
is not optional garnish — it is the part doing the work. The TCXO removes the
crystal scatter that currently dithers us off the eighths *by luck*, and puts
nothing in its place.

### A trap that nearly produced a spectacular false result

The TimeHAT's host shows **963,837 PPS asserts**, so I tried using the pulse count
as a frequency reference. It returned **+0.0084 ppm** — OCXO-class, and wrong.

**The tell was arithmetic, not physics:** the two terms (REALTIME vs PPS = −0.5980,
PHC vs REALTIME = +0.6064) were near-exact negatives, cancelling to 1.4% of either.
That is what a circular reference looks like.

**Cause:** the pin map reads `SDP0 = 2 0`, `SDP3 = 2 1` (both **PEROUT**), with
`SDP1`/`SDP2` unassigned — **no EXTTS pin is configured at all**. Those "PPS
asserts" are therefore the PHC's *own* second boundaries, delivered by the driver's
internal PPS (`pps_available = 1`) and timestamped in system time. The measurement
compared the clock against itself.

**Rule: a `/sys/class/pps/ppsN` device whose `name` is `ptpN` may be the PHC's own
internal PPS rather than an external pulse. Check the pin map for a function-1
(EXTTS) assignment before treating it as a reference.**

Incidentally this also confirms `max_adjustment = 62499999` on the i226, matching
the i210 and the corrected 62,500 ppm reading.

### What would give a real number

`SDP1` and `SDP2` are unassigned on the TimeHAT. An external PPS into one of them
configured as EXTTS, plus `ts2phc`, would pin the TCXO to ppb and remove the
timesyncd reference entirely. That is a cabling job, not an analysis one.


## ⛔ OPEN ANOMALY 2026-09-20: the SAME CARD reads 21.4 ppm differently on two hosts

The i210 that read **+28.44 ppm on NewHat** was physically moved to MadHat (Bob
confirms it is the same card) and now reads **+7.21 ppm**. A crystal cannot move
21.4 ppm — `i226-phc-freq-control-verified` puts it at ~10 ppb/°C, so that would need
thousands of degrees.

**Every explanation offered has been excluded:**

| hypothesis | killed by |
|---|---|
| thermal | 10 ppb/°C ⇒ needs ~2000 °C |
| | ⚠ **AMENDED 2026-10-02 (the lead, measured):** the i210 XO tempco as the servo sees it is **+239 ppb/°C** (`adj` vs the DS3231 on NewHat's HAT stack, r = +0.967, 880 points over 14.7 h, lag 0; adj swung 1,690 ppb for 7.75 °C). The ~10 ppb/°C from `i226-phc-freq-control-verified` was a correlation through ambient, not a tempco, as the 09-28 bring-up page warned. **At 239 ppb/°C, 21.4 ppm needs ~90 °C, not 2000** — thermal is still excluded as the cause of the lot difference, so this page's conclusion stands, but by a margin of 90 °C rather than 2000. Caveat (the lead's): the sensor is on the HAT stack, not the NIC, so this is d(adj)/dT at the stack and scales by the XO's own temperature ratio to it. Register row L's "~−0.3 to −0.5 ppm per °C of SoC temperature, proxy only" is the same effect through a different proxy; magnitudes agree to within the proxies' uncertainty, sign conventions differ (adj vs ε_XO). |
| different driver/nominal SYSTIM increment | **both hosts run kernel 6.18.39+rpt-rpi-2712 with in-tree `igb`** (the lead) |
| NewHat's reference was ~21 ppm fast | **the WWV data, below** |
| MadHat's reference is bad | PHC keeps true time to **−0.015 ± 0.002 ppm** vs ntpd |
| I read one from ts2phc's log, not the kernel | both are `clock_adjtime` reads; `a583264` records both sources at the same instant |

### The WWV result independently verifies NewHat's PHC

A check I already had and had not extracted. `wwvrun` declares `--comb 32000` and
derives the dongle's clock ratio from the comb **line spacing**. If NewHat's PHC ran
fast by ε, its PEROUT comb was 32000(1+ε), and ε goes straight into the fitted scale —
the same "absorbed into the fitted scale" failure documented for 64 kHz. The corrected
WWV error would then *be* ε.

> measured corrected error, 2026-09-20 morning: **−14.9 ± 18.9 ppb**
> a 21.4 ppm comb error would have read **~21 400 ppb**

**So NewHat's PHC was within ~0.02 ppm of true rate.** Both hosts were keeping true
time, with `adj` values 21.4 ppm apart on one card and one driver.

### Consequence for the lot-correlation result above

**The 0.61 ppm agreement between NewHat and clkPoC3 must now be treated as provisional.**
If `adj` is not portable across hosts for a reason we cannot name, then comparing two
cards *on two different hosts* may not be comparing two crystals. The i226's +11.79 ppm
still refutes the driver-systematic hypothesis, because that was measured free-running
against ntpd rather than through a servo — but the tightness of the i210 pair is no
longer established.

### Both remaining discriminators came back negative (the lead, same day)
* **Same card, proven without Bob's word.** NewHat's PHC `clock_name` read
  `001b21efd8bf` *before* the move; MadHat reads `001b21efd8bf` now. Also in
  `newhat-measurement-host` from 2026-09-15 — three records, one predating the move.
* **Same link speed.** Both 1000 Mb/s full (NewHat necessarily so: it carried the X310
  at 25 MS/s = 100 MB/s, impossible below 1 GbE).

### And the nominal-increment hypothesis is dead BY DATASHEET, not by driver equality

i210 datasheet **§7.8.3.2**:

> *"the SYSTIM timer value … is updated periodically **each 8 nS clock cycle** …
> INC_TIME = 8 nsec ± TIMINCA.Incvalue × 2⁻³² nsec"*

**The 8 ns is the hardware clock cycle, not a programmable base.** TIMINCA supplies only
a fractional correction around it — which is exactly why `max_adj` is
(2³¹−1)×2⁻³²/8 = 6.25%. **There is no nominal to differ**, so no register comparison can
resolve this and none is needed. (An `ethtool -d` dump would not have helped regardless:
`igb_get_regs()` omits the PTP block entirely — checked, 592 lines, no TIMINCA or
SYSTIM.)

With the nominal fixed in hardware, `adj = −(crystal error)` exactly on both hosts, and
one card must give one answer. It gave two.

### The one hypothesis nobody had named: the move physically shifted the crystal

The card was handled and moved between machines. Mechanical stress on the PCB, a
disturbed load capacitor, a marginal joint, contamination near the crystal — all shift a
crystal, and 21.4 ppm is at the high end but not out of range for physical damage.

**It is the only surviving candidate that requires nothing impossible.** And note what
it implies: *neither measurement is wrong.* Every check we ran tested the measurement
chain while assuming the premise that the crystal is stable.

### The decisive test is one number, and needs no registers

**Put the card back on NewHat and read `adj`:**

| reading | conclusion |
|---|---|
| ~+7.2 ppm | the change **travelled with the card** → physical, the crystal really shifted |
| ~+28.6 ppm | the change **stayed with the host** → genuinely host-dependent, and unexplained |

Read `adj` **before and after** any move, on the same host, so a third possibility —
that handling itself shifts it — is also visible.

### A MEASURED bound on the spontaneous-drift alternative

The null detector stamps `adj` on every captured record, so an undisturbed-bench
baseline already exists — **15 408 records over 11.2 h** across the WWV overnight, the
AM census and the WWV morning run:

| run | n | span | median adj | sd | peak-to-peak |
|---|---|---|---|---|---|
| WWV overnight | 11 273 | 7.0 h | +28.5560 | 0.0518 | 0.252 ppm |
| AM census (same night) | 560 | 7.0 h | +28.5540 | 0.0517 | 0.242 ppm |
| WWV morning | 3 575 | 3.0 h | +28.4910 | 0.0428 | 0.250 ppm |
| **all** | **15 408** | **11.2 h** | | | **0.319 ppm** |

**Largest step between consecutive records (<60 s apart): 0.038 ppm.**

So on an undisturbed bench this crystal holds to **0.32 ppm peak-to-peak over 11 hours
— 1.5% of the 21.4 ppm shift** — and never steps by more than 0.04 ppm. **Spontaneous
drift at this scale is excluded by measurement, not by assertion**, which leaves the
shift correlated with the one thing that did happen: the move.

It also confirms the thermal coefficient in-house rather than from a datasheet. The
median moved 0.065 ppm between the overnight and morning runs — ~6 °C at the ~10 ppb/°C
of `i226-phc-freq-control-verified`, an unremarkable indoor swing. The same coefficient
puts 21.4 ppm at roughly 2000 °C.

> ⚠ **AMENDED 2026-10-02:** at the measured **239 ppb/°C** (see the table amendment above), 0.065 ppm is
> **~0.27 °C**, not 6 — still unremarkable — and 21.4 ppm is **~90 °C**, not 2000. Both sentences above are
> left as written; the inference ("thermal is excluded") survives, the coefficient does not.

### Design consequence, and the part that is ours

The lead's point: a crystal that can shift 21.4 ppm from handling is a **mechanical
robustness requirement**, separate from the stability spec in `bbg-accuracy-goals`. At
startup it is harmless (well inside the 6.25% range); **during operation a 21.4 ppm step
is 21.4 µs/s of phase rate**, giving ~60 µs of excursion against a ~2.8 s loop — roughly
3.8 orders outside the 10 ns gen-1 budget, then a slew back.

**The refinement that is ours: this failure is invisible without external truth.** A PHC
frequency step moves the PEROUT comb with it, and a comb error is *absorbed into the
fitted scale* — every carrier measured against it shifts by the same amount and the fit
residual stays clean. The system cannot self-diagnose it. **Only an externally-referenced
observable catches it** — which is what WWV is for, and another reason to keep it in the
rotation even when it is not the measurement.

**Recorded as unexplained rather than resolved to the least-dead hypothesis.**
