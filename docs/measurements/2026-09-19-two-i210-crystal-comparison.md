# Two i210 crystals agree to 0.6 ppm — so the null hazard is lot-correlated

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
