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
