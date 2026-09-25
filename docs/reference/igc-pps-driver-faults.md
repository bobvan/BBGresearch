# Three PPS faults in the stock `igc` driver — the BBG design depends on all three fixes

**Sourced from the TimeHAT patched-`igc` documentation, 2026-09-06.** Graduated from memory 2026-09-25.

## 1. PEROUT 1 PPS is NOT second-aligned on the stock driver — the dangerous one

Requesting 1 PPS makes the kernel compute `period/2 = 500000000 ns`, and the stock driver treats that as a
**frequency-mode** case, producing a **free-running 1 Hz square wave that is not aligned to the PTP clock's
top of second.** The patch removes 500000000 from the frequency-mode condition, forcing **Target Time
mode**, which re-arms in the interrupt handler and lands on the second boundary.

> **Why this is the dangerous one:** on a stock driver that PPS is **plausible-looking and wrong** — a
> clean 1 Hz square in the wrong place. Nothing errors and a scope shows a healthy pulse.

SDP0/PEROUT0 is the 1 PPS feeding the GNSS receiver's EXTINT, the injector, and the cross-connect U.FL, so
all three inherit the fault. **SDP1/PEROUT1 at 500 kHz is genuinely frequency mode and is unaffected.**

## 2. EXTTS cannot do single-edge natively

The hardware timestamps on **both** edges, and the stock driver demands `PTP_STRICT_FLAGS` with both
enabled — so **rising-edge-only is impossible.** GNSS PPS is rising-edge. The patch forces rising-edge mode
and filters in the interrupt handler by reading the actual pin state after each event.

## 3. A GPIO read after an edge needs a delay, and may be inverted

The internal GPIO read has propagation delay, so the pin state read immediately after an edge interrupt can
be **wrong**. The patch adds `edge_check_delay_us` (default **20 µs**) and `edge_check_invert` (default 0),
because **some i226 chips report the opposite GPIO level.** Both are runtime-tunable via sysfs.

> **Bring-up implication: `edge_check_invert` must be determined PER CHIP. Do not assume.**

## Kernel availability gap

TimeHAT ships patches for 6.6.x, 6.12.x and 6.12.62. The work host runs **6.18.39**, and the out-of-tree
build breaks on the 6.12 → 6.18 API churn. **So the patch is not currently available on the kernel in
use** — which means fault 1 is live on this bench unless the PPS alignment is verified independently.
