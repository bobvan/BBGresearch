# Does a PEROUT need Ethernet link? No — but any `igb_reset()` silently wipes it while sysfs lies

**2026-09-27.** Asked by Bob after NewHat's SDP header read zero on every path with `eth1` at
NO-CARRIER: *"Can you tell from research if link is required for the PHC to create PEROUT
signals?"* Answer: **no, and on these two hosts nothing about link-down can disturb it.** The
search turned up a different hazard that is live on both hosts and defeats RULE 1's pin check.

## Short answer

| question | verdict | basis |
|---|---|---|
| Does SYSTIM run with the PHY down? | **yes** | **measured** |
| Is the SDP clock-out generator link-clocked or link-gated? | **no mechanism exists** | **derived** — datasheet + driver source |
| Does the driver's link-down path reset the timesync block? | **no** | **derived** — `igb_watchdog_task` |
| Could link-down reach a reset by *any* route? | **yes, one — and it is disarmed here** | **derived + measured** |
| So was `eth1` NO-CARRIER the reason NewHat's comb was absent? | **strongly disfavoured** | see the honest limit below |

## 1 · The counter runs. Measured, not argued.

`/dev/ptp0` on NewHat with `eth1` at `carrier=0` for its whole 53-minute uptime:

```
PHC advanced      4.999990225 s
REALTIME advanced 5.000128746 s     ratio 0.999972296  (-27.704 ppm)
```

Free-running (`ts2phc` disabled) but **advancing**, so no target-time comparison is starved.
MadHat, same card family with link up, read +0.238 ppm and `PHC − REALTIME = +37.000 s`.

This matters because the one plausible mechanism for link-dependence was a link-derived clock —
and some older Intel parts really do work that way (the 82576/82580 lineage needs its SYSTIM
increment set per link speed). **The i210 does not**, and its own register text says so:

> `TIMINCA` — *"0b = Each 8 nS cycle add to SYSTIM a value of 8 nS + Incvalue × 2⁻³² nS."*

A fixed 8 ns internal cycle. **Incidental corroboration of our own tick finding from the
datasheet**, which the whole 2026-09-26 chase never quoted: 8 ns is in the register definition.

## 2 · Nothing in the output path is link-coupled

§7.8.3.3.3, *Synchronized Output Clock on SDP Pins*, is the mode our comb uses. The entire
mechanism is:

> *"The clock out initially drives a logic zero level on the selected SDP. When SYSTIM reaches
> TRGTTIM, hardware begins an endless loop of the following two steps: 1. Increment the used
> TRGTTIML/Hx by FREQOUT. 2. When SYSTIM is equal or larger than the TRGTTIM, the SDP reverts
> its output level."*

SYSTIM, TRGTTIM, FREQOUT, `TSSDP.TS_SDPx_EN/SEL`, `CTRL.SDPx_IODIR`. No link term. And the only
enabling condition the datasheet states anywhere:

> §7.8.3 — *"All time sync hardware is initialized as defined in the registers section upon MAC
> reset. The time sync logic is enabled if the TSAUXC.Disable systime flag is cleared."*

**A negative with its bound:** grepping the full datasheet text (1.85 MB, rev 3.7) for any
sentence containing both `SDP` and a link word returns **zero hits**. The one nearby statement,
*"The 1588 logic is functional at all link speeds"*, sits in §7.8.3.1 about **packet** timestamp
latency — which obviously needs a link — and it cuts the right way: Intel documents link-speed
dependence where it exists (a per-speed Tx latency table) and documents nothing of the kind for
the SDPs.

## 3 · The driver's link-down path does not reset anything

`igb_watchdog_task`, link-down branch, in full behaviour: `link_speed = 0`, thermal-sensor check,
the "Link is Down" log line, `netif_carrier_off`, `igb_ping_all_vfs`, re-arm `phy_info_timer`,
and then `pm_schedule_suspend(netdev->dev.parent, MSEC_PER_SEC * 5)`. No reset.

The one `igb_reset(adapter)` inside that function is in the **link-UP** branch and guarded:

```c
if (link) {
        /* Perform a reset if the media type changed. */
        if (hw->dev_spec._82575.media_changed) {
```

Media-change is copper↔fibre auto-sense (`IGB_FLAG_MAS_ENABLE`), which cannot apply to a
copper-only I210-T1.

## 4 · The one route from link-down to a reset — real, and disarmed on both hosts

`pm_schedule_suspend(..., 5 s)` is not decoration. If PCI runtime PM were enabled, the i210 would
runtime-suspend five seconds after link loss, and the resume path is
`__igb_resume` → `igb_reset` → `igb_ptp_reset` → the register wipe in §5. That would have made
"link down kills the comb" **true**, by a route that has nothing to do with clocking.

**Measured: it cannot fire here.** Both hosts, the i210 at `0001:01:00.0`:

| | NewHat | MadHat |
|---|---|---|
| `power/control` | **on** | **on** |
| `power/runtime_status` | active | active |
| `power/runtime_suspended_time` | **0 ms** | **0 ms** |
| `power/runtime_active_time` | 3,204,605 ms (≈53 min, its whole uptime) | 453,133,277 ms (≈5.25 days) |
| `carrier` | **0** | 1 |

`control = on` disables runtime PM, so `pm_schedule_suspend` is a no-op. NewHat has been
link-down for its entire life and has spent **zero milliseconds** suspended.

⚠ **This is a policy, not a property.** `control` is writable, some distributions and power
tools set PCI devices to `auto`, and `powertop --auto-tune` does exactly that. On a host where it
is `auto`, an unplugged `eth1` **would** silently un-arm the comb about five seconds later. Worth
asserting in `prerun` rather than assuming, because the value is one `echo` away from changing and
nothing would report it.

## 5 · ⚠ THE ACTUAL FIND: `igb_ptp_reset()` wipes the pins, and `sysfs` keeps claiming they are armed

This is independent of link and live on both hosts today.

```c
case e1000_i210:
case e1000_i211:
        wr32(E1000_TSAUXC, 0x0);
        wr32(E1000_TSSDP, 0x0);
```

`TSAUXC` holds `EN_CLK0/1` and `EN_TT0/1`; `TSSDP` holds every `TS_SDPx_EN` and `TS_SDPx_SEL`.
Zeroing both **destroys every PEROUT and EXTTS assignment in hardware.**

And the pin state we read back is *software*. `ptp_set_pinfunc()` (drivers/ptp/ptp_chardev.c)
edits `info->pin_config[]` — a driver struct — and touches hardware only through `info->verify()`,
which for igb is a pure legality check. `ptp_sysfs.c` reads the same array back. So:

> **After any `igb_reset()`, `cat /sys/class/ptp/ptp0/pins/SDP1` still prints `2 1` while `TSSDP`
> is zero and the pin is emitting nothing.**

**This is a failure mode RULE 1's step 3 cannot see, and it is the register-level reason step 3
can never substitute for step 2.** Logging the pin state is necessary and is not evidence: the pin
dump and the hardware are different objects, and they disagree silently in exactly the direction
that produces a plausible number — an unarmed comb fits noise and returns a spacing.

**Every ordinary action that silently un-arms the comb** (each of these calls `igb_reset`, and
`igb_reset` calls `igb_ptp_reset` whenever `IGB_PTP_ENABLED`):

| call site | what a human was doing |
|---|---|
| `__igb_open` | **`ip link set eth1 up`, ifup, `dhclient`, NetworkManager** |
| `igb_down` | ifdown — and note `igb_down` calls `igb_reset` on the way out |
| `igb_change_mtu` | setting an MTU |
| `igb_set_features` / `igb_reinit_locked` | **`ethtool -K`** (offload flags), some `ethtool -G/-L` |
| `igb_reset_task` | a Tx timeout, i.e. by itself |
| `__igb_resume` | suspend/resume, or runtime resume per §4 |
| `igb_io_slot_reset` | PCIe error recovery |
| `igb_sriov_reinit`, `igb_probe` | SR-IOV changes, driver load |

**This sharpens `ts2phc-silent-failure`'s "ANY `ip link` bounce" from a rule into a mechanism**,
and widens it: the bounce does not merely kill `ts2phc`, it zeroes `TSAUXC`/`TSSDP` so the comb
and the PPS stop too — and the pin dump goes on reporting them as armed. `ethtool -K` is on the
list and nobody would think of it as touching the comb.

## 6 · The honest limit, and what it means for NewHat

**What is proved:** the counter runs with no link; no datasheet sentence or driver line couples
SDP output to link; the link-down path does not reset; and the single route that could have
(runtime PM) has never fired on either host.

**What is not proved:** that the output *pad* drives with the PHY down. No direct observation
exists — the only proof is RF or an EXTTS capture, and we have neither on a link-down card. So
call it **strongly disfavoured, not experimentally excluded**, and do not write it up as settled.

**Consequence for the FoB1 morning:** the separate patch-cable test can be dropped, because
**the SDP0→SDP3 header jumper subsumes it — provided it is run with `eth1` still unplugged.**
One test, three answers:

- events → the stock output pin emits, the reworked input pin receives, **and PEROUT works with
  no link** (the direct observation §6 says we lack). Every zero on NewHat is then cabling.
- no events → the part, the rework or the driver; link is still not implicated, because §1–§4
  leave it no mechanism.

Running the jumper *first* and *link-down* is therefore strictly better than plugging in a switch
first: linking `eth1` would discard the only chance to observe the link-down case directly, and
it calls `__igb_open` → `igb_reset` → `igb_ptp_reset`, which per §5 **wipes the PEROUT you were
about to test**. Anything that brings the link up must re-arm the pins afterwards.

## Sources

- Intel Ethernet Controller I210 datasheet, 333016 rev 3.7 (doclib `333016-20-20I210-Datasheet-v-3-7`):
  §1.4.9, §3.5, §7.8.2.3, §7.8.3, §7.8.3.1, §7.8.3.3, §7.8.3.3.3, `TIMINCA` (§8), `CTRL.SDP0_DATA` (§8).
- Linux `drivers/net/ethernet/intel/igb/igb_ptp.c` — `igb_ptp_reset`, `igb_pin_perout`, `igb_pin_extts`.
- Linux `drivers/net/ethernet/intel/igb/igb_main.c` — `igb_watchdog_task`, and the nine `igb_reset` call sites.
- Linux `drivers/ptp/ptp_chardev.c` `ptp_set_pinfunc`, `drivers/ptp/ptp_sysfs.c`.
- Measured on NewHat and MadHat, 2026-09-27: PHC rate vs CLOCK_REALTIME, and PCI `power/*`.
