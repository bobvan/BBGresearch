# Pi 5 per-port VBUS test: does rev A need a switched USB hub?

*Hardy, 2026-11-11, at the lead's request. A procedure, not a result: **nothing here has run.** It touches USB power on a
live host, so it runs only with Bob's go, in a window the lead sets, under the radio locks. Tags: **[M]** measured,
**[D]** derived, **[A]** assumed.*

## The question, and why it decides a part

The zero-sample RTL-SDR wedge survives close/reopen, a USB device reset, unbind/bind, module removal and an xHCI reset. Only
removing power has cleared it (a host power cycle, BBG0 2026-10-07) [M] (`docs/reference/rtlsdr-gotchas.md`). It has hit
BBG0 three times and NANO1 three times. So a clock needs **a way to cut VBUS to one dongle without touching the others or the
host**. HAT requirement **H-PWR-8** holds a switched-hub footprint as DNP "unless Pi 5 per-port switching is proven" [A].

The Pi 5's root hubs *advertise* per-port power switching (`wHubCharacteristics 0x0009`) [M], but Raspberry Pi boards have
usually switched USB VBUS for all ports together, whatever the descriptor says [A]. The descriptor is a claim about the
hub. This test reads the hardware.

**Why it is safe on NewHat now and was not before:** NewHat's network was USB Wi-Fi on the dongles' root hub until
2026-11-11. It is now wired `eth0`, which is the Pi 5's built-in Ethernet on RP1, not USB [M, the lead]. **Precondition P1
re-checks that rather than trusting this paragraph.**

## Decision rule

The test has two observables. **(S) siblings:** when port P is turned off, do devices on the other ports stay enumerated
with no disconnect? **(V) VBUS:** does the device on port P actually lose power, rather than only being logically
disconnected?

| S (siblings undisturbed) | V (target really unpowered) | verdict | H-PWR-8 on rev A |
|---|---|---|---|
| no: other ports dropped | (any) | **ganged** | **FITTED**: a switched hub |
| yes | **no**: the device kept power (logical disable only) | **no real switching** | **FITTED** |
| yes, but only ports on the *other* RP1 controller survive | yes | **switched per controller** | fitted, **unless** the HAT's port allocation puts at most one dongle on each controller and nothing else that matters shares it. Bob's call at the time |
| yes | yes | **per-port** | **stays DNP**. bbgld may power-cycle a wedged dongle through sysfs |

**A "yes" on V needs positive evidence of power loss.** A device that disappears from `lsusb` and comes back proves only
that the port was logically disabled. That alone cannot pass the test, because a logical disconnect is exactly what has
already failed to clear the wedge.

## The VBUS witness (V)

A device enumerating again looks the same after a logical disconnect as after a power cut, so V needs a device whose
**internal state survives a logical disconnect and not a power loss**. Three, best first:

1. **The EVK-F9T, if it is powered from USB only** (check P5). A receiver that kept power resumes TIM-TM2 with a valid fix
   as soon as it re-enumerates. One that lost power reboots: a startup banner (`$GxTXT` / `UBX-INF`, `UBX-MON-VER`
   unsolicited at boot, if enabled), `UBX-NAV-STATUS.msss` restarting from ~0, and a fix gap of seconds to tens of seconds
   with accEst large. Any one of these is decisive. **Cost:** bbgld loses its GNSS for that gap and goes to HOLDOVER. That is
   why this step runs last, and only if the dongle step passed S.
2. **Eyes on a dongle's LED, or an inline USB power meter** on the target port, read by a person at FoB1. Decisive and
   free of GNSS cost, but it needs someone on site.
3. **Not a witness: re-enumeration timing, a new device number, or a "port off" status from `uhubctl`.** Each is what a
   logical disable also produces, and each reads the software's view, never VBUS. Record them, but do not decide on them.

## Preconditions (all must hold; measure each one at the start, never carry it from this page)

| # | check | how | abort if |
|---|---|---|---|
| P1 | the host's network is not on USB | `for n in /sys/class/net/*; do echo $n $(readlink -f $n/device); done` | any up interface resolves under a `usb` path |
| P2 | the USB topology, mapped from serial to bus/port | `lsusb -t`; for each device, `cat /sys/bus/usb/devices/*/serial` with the path; record which RP1 controller each sits on | a target's port cannot be identified uniquely |
| P3 | every radio on the host is locked by the tester | `tools/radiolock.py --status`; take NESDR2 and BBG0, and **lease NESDR1 from bbgld with `bbgldctl lease rtl-NESDR1`** (the lead): bbgld closes its NESDR1 worker and hands the radio over until the lease ends, so nothing in bbgld has to survive the device vanishing. bbgld loses only its pn511 and watermark-proof captures for the window. Leases are granted only in LOCKED and are **revoked on any mode change** | any radio is held by someone else |
| P4 | no capture campaign is running | Survey's runs and contobs stopped or finished | anything still writing captures |
| P5 | the EVK-F9T's power source | ask Bob, or read it off the board: USB only, or a DC jack | if it has external power, witness 1 is void: use witness 2 or stop after S |
| P6 | bbgld is LOCKED, and its mode is recorded | bbgld state, `exec_mode` | not LOCKED (do not stack a test on a degraded clock) |
| P7 | a recovery path exists | wired SSH confirmed; a remote reboot is acceptable to the lead as the last resort (it moves the comb epoch, so it needs a change notice) | no recovery path |
| P8 | the kernel log is being captured | `journalctl -k -f -o short-precise > <scratch>/vbus-dmesg.log &` started before step 1 | |

Pins: USB power does not touch the i210's SDPs, which are on PCIe. Read `cat /sys/class/ptp/ptp0/pins/*` anyway, before and
after, and record both: we depend on that state, so RULE 2 says record it.

## Procedure

Use the sysfs port control. The kernel documents `usbN-portM/disable` as controlling the port's state **including VBUS, on
hubs that support power switching** (ABI `sysfs-bus-usb`). It needs no new package. `uhubctl` is an optional cross-check;
installing it is a host change and needs a notice. **Kill or stop nothing with `pkill -f` in the same line as a relaunch**
(CLAUDE.md).

**Step 0. Negative control for S (5 min, no toggling).** With everything enumerated, watch the kernel log and
`lsusb` for 5 minutes. Expect zero disconnects. This bounds the "spontaneous drop" rate, which matters on this hardware:
BBG1 on TimeHat has dropped twice under nearby handling (H-MECH-5). Record the count.

**Step 1. S on a dongle port.** Target: the dongle with the least load on the result (decide at P2; prefer one alone on its
controller's USB2 bus, so the per-controller row is distinguishable). Then:
- `echo 1 | sudo tee /sys/bus/usb/devices/<roothub>/<roothub>-port<M>/disable`, hold 10 s, then `echo 0 | sudo tee …`.
- **The positive control:** the target must disappear from `lsusb` within the hold. If it does not, the command did
  nothing; stop and record that. It is not a pass.
- **S:** the other devices (both other dongles, the EVK-F9T, any hub) show **no** disconnect in the kernel log, and
  bbgld's TM2 stream shows no gap. Record each one by name.
- The target re-enumerates after `0`. Open it once and take one short capture (no comb proof needed, only a nonzero sample
  count) to show it came back working.
- Repeat 3 times, so a single coincidence cannot decide it. Compare against step 0's drop rate.
- **If S fails, stop: the verdict is ganged.** If it passes, continue.

**Step 2. Repeat step 1 on a port on the other RP1 controller**, so the per-controller row is tested, not assumed.

**Step 3. V.** Only if steps 1–2 passed S, and with the lead's go for a HOLDOVER window. Choose by P5:
- **Witness 1:** target the EVK-F9T's port with the same disable/hold/enable sequence, holding **≥ 10 s**. Read the
  receiver-restart evidence (banner, `msss`, fix gap) from bbgld's logs or the receiver stream. bbgld goes to HOLDOVER and
  must re-acquire on its own, which also tests that path. Expect it, and announce it.
  ⚠ **That HOLDOVER revokes the NESDR1 lease** (P3), so bbgld takes NESDR1 back mid-step. That is harmless as long as step 3
  does not toggle NESDR1's port. Finish every dongle-port toggle (steps 1–2) before step 3, and treat NESDR1 as bbgld's
  again from step 3 on.
- **Witness 2:** a person watches the target dongle's LED (or an inline meter) through one disable/enable cycle of
  step 1.

## Postconditions (all must hold before the window closes)

- Every device from P2 is enumerated on the port it started on, by serial.
- Each radio opens and returns a nonzero capture; its lock is released.
- bbgld is LOCKED again, with no unexplained mode change beyond the announced HOLDOVER.
- The pins read the same as before (`2 0` / `2 1` on NewHat).
- Every `disable` file reads `0`.
- The kernel log for the window is saved beside the result, with step 0's control count.

## Abort and recovery

- A port that will not re-enable: `echo 0` again, then unbind/bind the hub, then a remote reboot. A reboot moves the comb
  epoch; send a change notice, measured after the fact.
- Any precondition fails mid-run (bbgld leaves LOCKED unexpectedly, a sibling drops in step 0): stop, restore every
  `disable` to `0`, and record where it stopped. **A partial run is not a verdict.**

## What to record, and where

A `docs/measurements/` page with: host, kernel, firmware (`vcgencmd version`, EEPROM version), the topology table from P2,
the step-0 drop count, each toggle with its timestamps and the sibling log lines, the witness and its reading, the pins
before and after, and the verdict row from the table above. Then:
- H-PWR-8 updated in `rev-a-requirements-hat.md` to fitted or DNP, citing that page.
- `docs/reference/rtlsdr-gotchas.md`'s "cut VBUS to that one port" row updated from *untested*.
- A change notice for anything that changed on the host.

**Scope of the result:** it will be a statement about **this Pi 5, this firmware, these ports**. Write it that way. A board
revision or a firmware change can alter USB power control.
