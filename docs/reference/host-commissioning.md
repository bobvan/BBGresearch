# Host commissioning checklist — a Pi 5 that carries SDRs, a PHC and a GNSS receiver

**Written 2026-09-27 on Bob's instruction, the morning after NewHat — commissioned weeks after MadHat
and deploying to FoB1 that day — turned out to be missing one of the six documented RTL-SDR fixes and
lost five hours of a one-night baseline to it.** The lesson is not "install the blacklist"; it is that
every fix on this bench had been applied to *a* host and recorded as if applied to *the* bench.
So this list has two columns that matter: **VERIFY**, a command that READS the state, and
**expected**, what it must print. The install column is the easy half. A host is commissioned when
every VERIFY line reads as expected *on that host*, pasted, not recalled — the same rule as a change
notice.

Scope: MadHat and NewHat today (Raspberry Pi 5, Raspberry Pi OS trixie, kernel 6.18, Intel I210-T1
in the PCIe slot, RTL-SDR dongles on USB, u-blox GNSS on USB), and the next BBG node. Items are
grouped in the order a bring-up naturally runs. "Measured 2026-09-27" is what the two hosts read
when this was written; it is a snapshot and goes stale — re-run the VERIFY column, do not trust it.

## 1 · Power — the budget every USB device shares

| item | why | install | VERIFY | expected | measured 2026-09-27 |
|---|---|---|---|---|---|
| **A genuine 5 V 5 A supply** | the Pi 5 caps USB at **600 mA across ALL FOUR ports** unless the firmware detects a 5 A PSU; then **1.6 A**. One dongle is ~280–350 mA; two dongles + a u-blox fit only under the 1.6 A budget. An over-budget trip reports **over-current on every port at once** and the last-plugged device re-enumerates in a loop (MadHat 2026-09-16: 33,413 events, 103 re-enumerations in 4 min) | the official 27 W PSU or equivalent; **do NOT force `usb_max_current_enable=1` in config.txt** on a weak supply — that trades a loud trip for a silent brownout mid-capture | `od -An -tu4 --endian=big /proc/device-tree/chosen/power/max_current /proc/device-tree/chosen/power/usb_max_current_enable` | `5000` and `1` | MadHat 5000/1, NewHat 5000/1, **TimeHat 3000/0 (2026-10-05) — and the cost was measured there: 12 i226 `Tx Unit Hang → Reset adapter` events in one morning, each within minutes of a USB plug (one 'Undervoltage detected'), against 1 in the previous 27 days. Every igc reset un-arms all PEROUTs while sysfs still prints them armed — so on an under-supplied Pi, plugging a dongle silently kills the watermark.** Caught live at 16:17:11 → 16:17:14 local (tinySA re-plug → Tx Unit Hang → reset 3 s later; SDP0's 1.25 MHz PEROUT died under a sysfs `2 0`). **Control, same day:** MadHat (5000/1) took a USB unplug and replug (BBG3 out 21:15:07Z, NANO1 in 21:15:24Z) with NO igb reset and its pins still armed by RF proof — the supply, not USB events as such, is the variable. **And after any igc reset, wait ≥ 30 s past link-up before re-arming:** a PEROUT armed 2 s after link-up (TimeHat 2026-10-06 02:45:58Z) ran a few seconds and then vanished with nothing logged — consistent with the driver's deferred PTP re-init zeroing it; re-armed two minutes later it held. **RESOLVED 2026-10-07 21:33Z: TimeHat on a 5 V 5 A supply reads 5000/1, `get_throttled` 0x0, no undervoltage, adapter reset or Tx hang after 6 min, and the i226's RX — dead for 42 days since a brownout 6 s after the 08-26 boot (PePPAR-Fix's diagnosis: the driver's RX ring never initialised) — counts from boot with 0 missed. So the dead RX was a boot-time brownout artefact, not the card. Measured by Caleb, raw to PePPAR-Fix.** ⚠ **What this does NOT settle (PePPAR-Fix):** those 6 min were at IDLE. The i226 TX-timestamp wedge (MTBF ~44 min) is reported under a specific LOAD (1 Hz adjfine concurrent with 1 Hz ptp4l sync), and an idle host cannot test it. Whether it was also power, or is a second fault, needs `igc_tx_timeout_repro.py` run past the old MTBF (their `dfc1275`). That is Bob's call. Until then, the resolved claim covers only the boot RX-ring fault and the USB-plug resets on an under-supplied Pi |
| **No under-voltage history** | a supply the firmware accepts can still sag under load | — | `vcgencmd get_throttled` | `throttled=0x0` (bit 16 set = under-voltage HAS occurred since boot) | not re-read today; MadHat read `0x50000` on its OLD supply (2026-09-16) |
| **Powered hub or split hosts** for anything that charges (NanoVNA) | it does not share with a dongle even at 1.6 A | — | `lsusb -v 2>/dev/null \| grep -i maxpower` per device | sum under budget | — |

## 2 · USB / RTL-SDR stack — `rtlsdr-gotchas.md` is the reason for every row

| item | install | VERIFY | expected | measured 2026-09-27 |
|---|---|---|---|---|
| **librtlsdr** (2.0.2, Debian) | `apt install librtlsdr2 librtlsdr-dev rtl-sdr` | `ls /usr/lib/aarch64-linux-gnu/librtlsdr.so*` | `librtlsdr.so.0` present (the soname; `.so.2` will NOT load) | both hosts: `.so.0` + `.so.2.0.1` |
| **udev rules** | ship with the package: `/lib/udev/rules.d/60-librtlsdr0.rules` (plugdev, 0660); RSPduo `66-sdrplay.rules` if the API is installed | `ls /lib/udev/rules.d /etc/udev/rules.d \| grep -i "rtl\|sdr"`; `id -nG \| grep -o plugdev` | rule present; user in `plugdev`. Rules apply on device ADD only — `udevadm trigger` or replug after install | both hosts: `60-librtlsdr0.rules`, `66-sdrplay.rules`; bob in plugdev |
| **DVB blacklist** — gotcha #4, the one NewHat lacked | `/etc/modprobe.d/blacklist-rtlsdr.conf`: `blacklist dvb_usb_rtl28xxu`, `blacklist rtl2832_sdr`, `blacklist rtl2832`, `blacklist rtl2830`; then `modprobe -r` or reboot | **after** one open/close of a dongle (any capture): `lsmod \| grep -c "rtl2832\|dvb_usb"` | `0` — a re-enumeration silently reloads them if the file is missing | MadHat 0 (installed 2026-08-29); NewHat 0 (installed 2026-09-27 11:38Z after the failure); **TimeHat 0 (installed 2026-10-05, Caleb) — ⚠ writing the file is not enough on a RUNNING host: `systemd-udevd` caches the modprobe config at its start, so a `udevadm trigger` right after writing it RELOADED all four drivers onto the dongle. `udevadm control --reload` first, then `modprobe -r`, then prove with one open/close**. ⚠ 2026-09-28 05:00Z: BBG0 wedged AGAIN with the blacklist in place after ~3,400 opens — necessary, not sufficient; see gotcha #4. Until the cause is found, keep opens per run low (retune in place) and let the run tool exit on dead captures |
| **usbfs memory** — gotcha #1 | `/etc/tmpfiles.d/rtlsdr-usbfs.conf`: `w /sys/module/usbcore/parameters/usbfs_memory_mb - - - - 1000`; `systemd-tmpfiles --create` now | `cat /sys/module/usbcore/parameters/usbfs_memory_mb` | `1000` (default 16 stalls streaming with zero samples) | MadHat 1000; NewHat 16 until 11:29Z today, now 1000 and persisted |
| **Dongle serials in EEPROM** | `rtl_eeprom -d N -s <NAME>` once per dongle (BBG0, BBG1, NESDR1 …); a vendor default `00000001` on two dongles derives ONE lock name and `radiolock` refuses it | `rtl_eeprom -d N \| grep Serial` for each N | unique, matching `tools/radios.json` | BBG0, NESDR1 on NewHat; index order NOT stable (BBG0 was index 1 there) |
| **Radio vocabulary + local map** | `tools/radios.json` (committed vocabulary, incl. `direct_branch` per BOARD) and `~/.radios.local.json` (site wiring: `by_resource` `rtl=BBG0` → `rtl-BBG0` …) | `python3 ~/tools/radiolock.py --status` | every physically present radio listed; **FREE means unheld, not present** — check `lsusb` beside it | both hosts have the local map |
| **Direct-sampling branch per board** | recorded in `radios.json` `direct_branch` with its basis | `tools/adcsweep.py` (distinct ADC codes vs tune on each branch) | Blog V3 = 2 (Q), **NESDR SMArt v5 = 2 (Q)** (the 2026-09-26 "= 1 (I)" reading RETRACTED 2026-09-27 by ADC-liveness sweep), stock R820T = neither. Prefer `tools/adcsweep.py`: no comb, no antenna, and it separates unwired-stuck from live by frequency dependence | BBG0 Q (2026-09-22); NESDR1 Q (2026-09-27, Caleb) |
| **Python stack** | `python3-numpy python3-scipy` (system packages; no venv on the hosts) | `python3 -c "import numpy,scipy;print(numpy.__version__,scipy.__version__)"` | imports | both: Python 3.13.5, numpy 2.2.4 |
| **AM-BCB high-pass in the kit** for direct-sampling HF — the V3 HF bypass has no preselector, so MF broadcast compresses the converter for every HF capture (gotcha #8) | physical, ~1.8 MHz cut-on | `clip_frac` at a 1.0 MHz tune on the antenna | ~0 | NewHat/BBG0 on a 72 cm whip at FoB0: 4.2e-3 (compressed) |

## 3 · The PHC (I210) — pins, identity, discipline

| item | why | VERIFY | expected | measured 2026-09-27 |
|---|---|---|---|---|
| **Card identity, not host identity** | the two I210-T1s swapped hosts ~2026-09-22 and no record could say so; every state doc is keyed by host | `cat /sys/class/ptp/ptp0/clock_name` — log it beside the pin state in EVERY run record | the MAC of the card you think it is | MadHat `001b21efd8bf` (the card the record called NewHat's), NewHat `001b21f04ae4` (reworked 2026-09-26, no measurement history) |
| **Pin state read, never assumed (RULE 1)** | an unarmed comb fits noise at 28–30 kHz and returns a number | `for p in /sys/class/ptp/ptp0/pins/*; do echo "$(basename $p) $(cat $p)"; done` | `SDP0 2 0` (PPS out) `SDP1 2 1` (comb out) `SDP2 1 0` (PPS in) on the ts2phc bench; **printed state lives in a driver struct — any `igb_ptp_reset` (`ip link`, MTU, `ethtool -K`) wipes TSAUXC/TSSDP while sysfs keeps printing PEROUT** | MadHat 2 0 / 2 1 / 1 0 / 0 0; NewHat 2 0 / 2 1 / 0 0 / 0 0 (armed, header reads zero — cabling open) |
| **Arm via `tools/sdpout.py`, prove from the RF** | `--align` or PEROUT never starts; realisable set `2^c·5^d, c≤8` | `tools/require_signals.py::require_comb_pps` | both references found in a live capture | see `fob1-bringup-checklist.md` §3 |
| **The SDP header physically** | pins 1/3 GND, 2 = SDP0, 4 = SDP1, 5 is NOT an SDP, 6 unsafe to drive; SDP1/SDP3 are strapping pins | `i210-t1-sdp-header.md` | — | NewHat's header reads zero on six paths (2026-09-27 03:22Z, Caleb) — open at departure |
| **Discipline** | ts2phc from a bench PPS (SDP2), or `tm2servo.py` from the GNSS EXTINT when there is no bench PPS | `systemctl is-enabled ts2phc; systemctl is-active ts2phc; journalctl -u ts2phc -n 3` — health is RECENT LOG OUTPUT, not `systemctl`; **read the journal on OFFSET** (a pulsewidth-midpoint failure reports `s2` with ±2.5/±5 ms offsets) | one or the other running; `ts2phc.conf pulsewidth` equals the MEASURED pulse width, `extts_polarity both` | MadHat enabled/active (one event 18:30–18:49Z 2026-09-26); NewHat disabled/inactive by design (FoB1 uses tm2servo) |
| **The right second** | ts2phc can lock perfectly to the WRONG second | `phc_ctl /dev/ptp0 cmp` | PHC − REALTIME ≈ **+37 s** (TAI − UTC) | not re-read today |
| **A temperature beside the PHC's crystal** — the XO is on the I210-T1 board, 5 cm from the Pi at a right angle, in free air with little thermal mass; the SoC is fan-cooled and load-heated, so SoC temperature is a poor proxy (Bob, 2026-09-30) | the I210 has **no embedded thermal sensor or diode** (I210 datasheet Table 1-2: N for I210/I211, Y only for the I350), so no driver, register or hwmon can supply a die temperature — `ls /sys/class/net/eth1/device/hwmon` is empty by design. Fit an external sensor at the card: a DS18B20 on 1-Wire (`dtoverlay=w1-gpio`, reads via `/sys/bus/w1/devices/*/temperature`, no driver work) taped to the I210 package or the crystal can, or an I²C TMP117/BME280 beside it | `cat /sys/bus/w1/devices/28-*/temperature` (or the I²C hwmon) | a value that follows ambient, not CPU load | none fitted; SoC 30–34 °C outdoors vs 44–46 °C indoors was the only proxy, and it explains the XO only to ~0.8 ppm (Caleb) |
| **NIC rate limit (Pi 5 macb) for the X310 path** | 25 MS/s kills the link; 12.5 MS/s is safe | — | — | `madhat-nic-rate-limit` |

## 4 · GNSS receiver

| item | VERIFY | expected | note |
|---|---|---|---|
| present, by id | `ls /dev/serial/by-id/` | `usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00` | index (`ttyACM0`) is not identity |
| **UBX-TIM-TM2 enabled** | `tools/ubx.py tm2` shows messages | TM2 arriving | `tm2servo.py`/`ubx.py tm2` only READ it; a receiver with TM2 off makes the servo "not converge" forever — `ubx.py tm2on` (Caleb, 2026-09-27) |
| fix quality read from `accEst`, not the flags | `ubx.py` | `tAcc` in the tens of ns | flags stay valid on a dead antenna |

## 5 · Software, tools, identity of the code

| item | install | VERIFY | expected | measured 2026-09-27 |
|---|---|---|---|---|
| **Tools deployed from `main`** | `tools/` → `~/tools` on the host | `md5sum ~/tools/<tool>.py` against the repo; `tools/codedrift.py <host>` (⚠ its `BRANCHES` tuple still lists retired branches and reports false DRIFT on identical files — md5 against `main` is the check until fixed) | identical; **commit BEFORE deploy** — run1's exact code was recoverable only by a stated one-line diff | NewHat 105 files, MadHat 115 (incl. fossils; `codrift.py` renamed today) |
| **Wall clock — actually synchronised, on THIS network** | NTP servers REACHABLE from the deployment network, not just configured; a public pool as fallback; RTC noted (the Pi 5 `rpi-rtc` reads 1970 without a battery, so systemd restores the last saved timesync stamp, which can be WEEKS stale) | `timedatectl` → `System clock synchronized: yes`; `ntpq -pn` → `reach` > 0 on at least one server; `date -u` against another host | `yes`; reach non-zero; agreement to the second | **MEASURED 2026-09-28 01:28Z: NewHat, outdoors on the WiFi subnet in its FoB1 network configuration, was 13 d 4 h 7 m 18 s BEHIND.** Booted with RTC at 1970, restored a timesync stamp from 2026-09-14, and `ntpsec -g` never stepped because its five servers are lab hosts on 10.168.60.x — unreachable from 10.168.61.x (UDP 123 timeouts) while `pool.ntp.org` answered. `ntpq -pn` showed all five `.INIT.` reach 0. Stepped by hand from the pool at 01:31Z; **ntp.conf still has no reachable server on this network — Bob's decision (pool fallback, or route/DNS to the lab servers over the VPN) before Thursday.** Two hours of run3 were stamped on the wrong clock (offset recorded in its notes); the run's UTC deadline could never have fired |
| **Time zone / logging** | tools log UTC | `date -u` | — | both: TZ America/Chicago (the shell's local time is CDT; every record is epoch/UTC) |
| **Disk for raw retention** | — | `df -h /` | enough for the run's derived floor (a 2 h dongle run at 2.048 MS/s with 1-in-10 raw ≈ 1 GB; full IQ at 20 s blocks ≈ 3 GB/h) | MadHat 5.5 G free (run1 raw 5.7 G kept), NewHat 19 G |
| **Memory is not the constraint** | — | `free -m` | a night's capture never held in RAM | NewHat 2 GB ran two dongles at 1.3 % CPU each, 1.4 GB free |
| **Locks** | `tools/radiolock.py` per host | `--status` before every run, pasted | one holder per radio; the comb lock is bench-wide | — |
| **Passwordless sudo for the bench user** | needed for USB unbind/bind recovery, module removal, tmpfiles | `sudo -n true && echo ok` | `ok` | both hosts |

## 5a · Wall clock for a node OUTSIDE timelab — NTS to public servers, before anything else (Bob, 2026-09-28)

**Rule:** any node that will run where our own NTP servers are not reachable — a FoB site, a friend's
house, anywhere on someone else's network — gets **NTS (Network Time Security, RFC 8915) to public
servers** in its `ntp.conf` at commissioning, and this is verified BEFORE the PHC is stepped, before the
first capture, before anything that stamps a record. The reason is in §5's WALL CLOCK row: a Pi 5
with no RTC battery boots at 1970, systemd restores whatever timesync stamp it last saved (NewHat's
was 13 days stale), and `ntpsec -g` steps only if a configured server answers — five lab servers
that cannot be reached over a residential WiFi subnet mean it never does, silently, and every
downstream step (the PHC's one allowed initial step is taken FROM system time; `tm2servo` then
"converges" from wherever that put it) inherits a 13-day error. NTS rather than plain NTP because a
node on an untrusted network has no other way to know the answer it got came from the server it
asked — the integrity argument is the same one the project makes for GNSS: identity of the source,
no in-flight corruption (`docs/design/gnss-failure-classes.md`).

| step | do | VERIFY | expected |
|---|---|---|---|
| 1 | `ntpsec` installed (it is on both hosts; `ntpq -c nts` answers). The CA bundle `/etc/ssl/certs/ca-certificates.crt` must be present and the clock must be within the certificate validity window for NTS-KE to succeed — a clock **years** off cannot bootstrap NTS; a clock **days** off can (certificates are valid for months) | `ntpq -c nts` prints counters; `ls /etc/ssl/certs/ca-certificates.crt` | both present |
| 2 | Add Bob's homelab NTS server set to `/etc/ntpsec/ntp.conf` as `server <host> nts iburst` lines (the set is the one his homelab servers use; it lives in that file on every commissioned node and in the FoB1 checklist). Keep the lab servers as well — they win when reachable | `grep " nts" /etc/ntpsec/ntp.conf` | ≥ 2 NTS servers |
| 3 | `systemctl restart ntpsec` (with `-g` it may step once at start) — or, if the clock is already far off and the network was down at boot, step first: query one server and `date -u -s @<epoch>`, then restart | `ntpq -pn` | at least one NTS server with `reach` > 0 and `st` < 16 within ~2 min; `ntpq -c nts` "client recvs good" incrementing |
| 4 | Confirm against a second, independent source | `date -u` vs `ubx.py pvt` (GNSS UTC) to the second; or vs another host | agree to the second |
| 5 | Persist the check: it belongs in `prerun` and in every run's meta (`nightscan.py` records `t` from this clock — a wrong clock makes the run's UTC deadline unreachable, which is how run3 would have run forever) | `timedatectl` | `System clock synchronized: yes` |

**The server set (Bob's homelab list, public Internet, as pasted 2026-09-28; his annotations kept):**

```

**Compared notes with the homelab's ntp agent (2026-09-30), who had just fixed the sibling failure on dns4/ntp6.** Three
rules from that exchange, adopted here:

1. **Pin at least one time source by IP with `iburst`, reachable from the network the box actually boots on.** A resolver
   that is booting cannot use hostnames for its own time sources (dns4 waited on BIND, which was the thing booting); NewHat's
   failure was the same shape on the reachability axis — every source a lab host unreachable from the WiFi subnet. Public NTS
   sources must be named (NTS-KE needs the certificate name), so keep the NTS set AND one IP-pinned plain source that is
   reachable from anywhere the node will boot; `ntpsec -g` (Debian default) then steps once at start — a stale clock is a
   *nothing-to-step-to* problem, not a step-policy problem.
2. **An RTC bounds the pre-sync window; it does not make the time correct.** Its job is to keep the first minutes after
   boot sane (file mtimes near-monotonic, certificates valid) until the network step lands. No RTC → the stale timesync
   stamp (13 days here); any RTC → seconds to minutes. For an **outdoor node use a DS3231** (TCXO, ±2 ppm, ±3.5 ppm over
   −40…+85 °C, `dtoverlay=i2c-rtc,ds3231`); for an indoor box the **Pi 5 onboard RTC with the ML2020 on J5** is enough
   (uncompensated — it swings with temperature). ⚠ Many DS3231 breakouts (ZS-042) trickle-charge the cell: fit a LIR2032 or
   remove the charge path; a CR2032 there is a leak/rupture hazard.
⚠ **CAVEAT ON ITEM 2 — an I2C RTC binds too late to seed a PHC (Caleb, measured 2026-09-30;
wording agreed with the ntp agent).** MEASURED on NewHat (Pi 5 + Intel i210), one boot:

```
[ 4.6118] igb 0001:01:00.0: added PHC on eth1      <- seeds SYSTIM from ktime_get_real_ts64()
[ 5.0239] rtc-ds1307 1-0068: setting system clock to 2026-09-30T19:16:56 UTC
```

igb seeds the PHC **0.41 s before** the RTC corrects the clock, so the PHC inherits pre-RTC time:
`PHC − REALTIME = −1,377,134 s`, **15.94 days stale** — the exact bug the RTC was fitted to fix.
The seed epoch computes to 2026-09-14 20:44:41 UTC against the frozen timesync stamp's 20:44:39.
The Pi 5 **onboard** RTC binds at **0.4359 s**, before igb, and does seed the PHC correctly.

**So item 2 has an axis beyond tempco: on a PHC-carrying host the onboard RTC is early enough and
an I2C RTC is not.** ⚠ **Do NOT try to win the probe-order race** (forcing the I2C RTC earlier via
initramfs or DT) — fragile, and igb is already at 4.6 s. The governing rule is **item 3, not a
better RTC choice**:

> **A DS3231 fixes the system clock and the tempco, but does NOT seed a PHC in time. Any PTP host
> must correct the PHC from a daemon regardless of which RTC it carries.**

The RTC recommendation in item 2 stands for the *system* clock; it simply does not reach the PHC.
Shipped fix: `tools/node/bbg-startup.service`, installed and enabled on NewHat 2026-09-30 — it
steps the PHC once from the corrected clock after the NTS gate passes.

**MadHat got it 2026-10-29 (Bob's go), after a cold-boot DEADLOCK.** Without it, a MadHat boot can never reach LOCKED:
the pins come up `func=NONE`, so SDP0 sends no PPS, the X20P gets no EXTINT edge and sends no TIM-TM2 (it had a fix and TM2
enabled), and bbgld re-arms the pins only after a step, which needs a TM2. **Every BBG clock needs this unit, or bbgld
must establish the pins in STARTING itself.** On MadHat it carries two drop-ins (`tools/node/bbg-startup.service.d-tools.conf`
sets `BBG_TOOLS=/home/bob/bbg/prod/tools`, because `/home/bob/tools` on both hosts holds September copies of
`sdpout.py`/`tm2servo.py`; `tools/node/bbgld.service.d-after-startup.conf` orders bbgld after it, as NewHat's unit file
already does). MadHat has no `ntsgate.py` and its upstreams are LAN NTP, not NTS, so the gate takes the `timedatectl`
fallback; the GNSS cross-check still does the real work (+0.026 s on 10-29). First run 13:20:16–42Z: PHC − REALTIME
+36.999932 s, both PEROUTs armed, TM2 fine step −52 µs → −1 µs, LOCKED 13:20:54Z, comb proven from the RF on NANO1
(+38.5 dB @162.55, +42.7 dB @300 MHz). ⚠ That first run armed BOTH pins and THEN fine-stepped, and a step can kill the
frequency-mode comb while sysfs still reads `2 1` (RULE 1); it survived, by luck. **Reordered the same day (Caleb):** coarse
step → arm SDP0 (~~target-time~~ PPS: FREQOUT on stock igb, ⚠ corrected 2026-12-21, MEASURED; it survives a step because its half-cycle is 500 ms, so it catches up in ms; the fine step needs its edges) → TM2 fine step → arm SDP1 last. Still
prove both from the RF after a boot. ⚠ `After=bbg-startup.service` only ORDERS bbgld; if bbg-startup REFUSES or fails,
bbgld still starts and sits in the same deadlock, only now with a logged reason (`~/bbg-startup.log`). The better fix is
bbgld establishing the pins in STARTING (HAT item 6, "node boot").
⚠ **NewHat runs the same script WITHOUT the `BBG_TOOLS` drop-in**, so it boots with `/home/bob/tools/sdpout.py` (a
September copy, which by diff lacks only the `phcguard` refusal) and a `tm2servo.py` that differs from prod. **Installed
on NewHat 2026-10-29 ~13:50Z (Bob's go)**, after `codedrift.py NewHat` (drift only in `~/tools` fossils; prod clean), with
the reordered `~/bbg-startup.py` (old copy kept as `.bak-<UTC>`). Not run: it takes effect at NewHat's next boot.
**Both hosts now boot the same script with the same tools.**

**Persistent journal on both hosts (Bob, 2026-10-29)**, `tools/node/journald-persistent.conf` in
`/etc/systemd/journald.conf.d/persistent.conf` (`Storage=persistent`, `SystemMaxUse=200M`, `SystemKeepFree=2G`). It sorts
after Raspberry Pi OS's `/usr/lib/systemd/journald.conf.d/40-rpi-volatile-storage.conf`, so it wins. MadHat rebooted at
~13:01Z 10-29 and nobody did it (Bob, the lead, Caleb and Survey all checked), and the volatile journal left no record. **To measure once (Hardy):** the journal's own SD write rate (`journalctl --disk-usage` and `/var/log/journal` after a
day on each host), and whether reaching the 200 MB cap makes rotation a writeback burst.

**Hardware watchdog raised to 5 min on both hosts (Bob, 2026-10-29).** Raspberry Pi OS arms the BCM2835 watchdog at 1 min
(`/usr/lib/systemd/system.conf.d/40-rpi-enable-watchdog.conf`), and PID 1 kicks it. MadHat's SD card has stalled > 120 s,
and a stall that starves the kick past 60 s reboots with no shutdown record: a candidate for MadHat's 13:01Z reboot,
unproven. `tools/node/watchdog-5min.conf` goes in `/etc/systemd/system.conf.d/50-bbg-watchdog.conf`. It was applied live
with `busctl set-property org.freedesktop.systemd1 /org/freedesktop/systemd1 org.freedesktop.systemd1.Manager
RuntimeWatchdogUSec t 300000000`, and sysfs reads timeout 300 on both hosts. The driver reports no `max_timeout`, so read
`timeout` back after any change. `tools/node/wdlog.sh` runs from bob's cron (not a systemd timer, because PID 1 is what it
watches) and writes `~/bbg-wdlog.csv` once a minute: uptime, the last-kick time and its age. Kicks come at half the
timeout, so an age up to ~150 s is normal. After an unexplained reboot, read the last rows and look for a gap ≥ 60 s.

⚠ **And the ZS-042 trickle-charge warning in item 2 does not apply to a welded-cell 3V3 module.**
NewHat's is one: powered from **3V3** (the trickle circuit undercharges rather than delivering
4.67 V), **no AT24C32 at 0x57** so it is not a ZS-042 at all, and its cell is **welded in** — there
is no CR2032 to mishandle. The warning stays as a general caution for *ZS-042 boards with a
user-fitted CR2032*. (Confirmed by the ntp agent, who wrote the original warning.)

3. **Do not let a subsystem seed off an unsynced clock.** The PHC inheriting CLOCK_REALTIME at igb reset is our instance;
   MadHat gates ts2phc on the kernel TAI being set for the same reason. A pure resolver runs no PHC and is immune.

The homelab serves no internal NTS (trusted, symmetric LAN; plain NTP mesh with the M600 GPS reached by IP as the boot
anchor) and consumes NTS only from external upstreams — so there is no internal-NTS config to copy; the mesh *client* pattern
(IP-pinned stratum-1 prefer+iburst → mesh peers → biased NTS externals → tight restrict lines) is the one to reuse.

*Attribution scope:* items 1–7 are the ntp agent's; the public NTS server list above them and its per-server annotations are
Bob's, and the agent does not vouch for that specific list.

**Second round (same day), four more from the ntp agent, adopted:**

⚠ **SCOPE CORRECTION 2026-09-30 (ntp agent, second exchange).** Items 1 and 4 were being carried
as one fix and they are two, with different scopes — worth keeping distinct so nobody adds a
needless `/etc/hosts` entry for a source that never needed a name:

| | what it is | scope |
|---|---|---|
| **the actual dns4/ntp6 fix** | **(a) `iburst` on every `server` line** — that alone cut cold start **~7 min → ~20 s** — **plus (b) the M600 pinned by IP with `prefer`** | dns4 needed **no** `/etc/hosts`, because the M600 is a plain *internal* NTP source with no name requirement |
| **item 4, the generalization** | `/etc/hosts` for a source that MUST keep its name (NTS-KE needs it for SNI and certificate matching) | derived *afterwards*; applies to named/NTS sources only |

So: **by-IP + iburst = the dns4 fix; `/etc/hosts` = its extension to named sources.**
⚠ **And `iburst` is the cheap half we had not applied.** NewHat's five lab `server` lines carry
`iburst`; its **public NTS lines did not**, which is why `bbg-startup`'s gate waited **251 s** in one
run and **>370 s** in another.

4. **`/etc/hosts` is the by-IP pin for a source that must keep its name.** NTS-KE needs the name for SNI and certificate
   matching, but "needs a name" is not "needs a resolver": put the bbgnd's (or the public NTS server's) name → IP in
   `/etc/hosts` on the node and the NTS source stays fully named, authenticated, and resolvable with zero DNS at boot. That is
   the fix for the axis that killed NewHat, applied to an authenticated source, with stock tooling.
5. **Key-pinning does not bypass certificate dates.** Stock ntpsec `nts ca <file>` and chrony still enforce notBefore/notAfter,
   so a clock years off fails NTS-KE however the key is pinned. Do not write "pinned ⇒ bootable from 1970" until a build is
   shown to skip date validation. What ships: **the RTC keeps the clock within minutes across any unpowered stretch, so it is
   always inside a months-long certificate window** — issue the bbgnd's certificate with long validity and the RTC closes the
   circularity in practice. Pinning is the cleaner endgame, not the prerequisite.
6. **Plain-IP anchors are untrusted coarse liveness, never authority.** Keep one or two for the window before NTS is
   reachable, but (a) bound their power with the RTC and a sane step limit, so a spoofed plain source cannot move the clock
   beyond what the RTC says is plausible — the RTC bounds the attack as well as the gap; (b) never `prefer` a plain source over
   authenticated NTS, so once NTS is up it dominates and the anchor is decoration.
   ⚠ **Rider (ntp agent): `ntpsec -g` and "the RTC bounds a boot-time spoof" are mutually exclusive.** `-g` permits ONE
   unlimited step at startup regardless of `tinker panic`, so a node with `-g` accepts an arbitrarily large first correction
   from whatever source it first trusts — a spoofer included; the step limit does not bind the first step. Choose per node:
   **high spoof-risk node with a reliable RTC (the outdoor node): drop `-g`, tighten `tinker panic` to a few minutes** — the
   RTC seeds a close-enough clock, legitimate sources fall inside the threshold, a wild spoofed time is rejected, and the RTC
   genuinely bounds the attack; **cost:** if the RTC battery dies and the box boots at 1970, ntpsec refuses the step and will
   not sync unattended. **Availability-first node (a lab host): keep `-g`** and accept the boot-window exposure. Item 1's
   "`-g` is the step policy" is therefore the availability-first setting, not a universal one.
⚠ **A MARGINAL GATE IS NASTIER THAN AN UNREACHABLE ONE (the ntp agent's framing, 2026-09-30,
and it is the most transferable thing to come out of this).** Caleb claimed NewHat's
`timedatectl NTPSynchronized` gate "could never pass" and retracted it: it passes at ~556 s of
ntpd uptime (maxerror 16 s → 47 ms, `ntx.tai` → 37). The truth was a **race the gate narrowly
loses** — ~560–620 s needed against a 600 s budget starting ~13 s after ntpd.

**And the marginal version is the worse bug, which is why the retraction improved the finding
rather than weakening it:**

| | how it behaves | when you find it |
|---|---|---|
| **unreachable** gate | fails loudly and identically on every boot | first cold boot, in the lab |
| **marginal** gate | passes in the lab, passes on warm restarts, fails *sometimes*, in the field | after deployment, intermittently, at the remote site |

So "it always fails" would have been *good news*. What we actually have is the class that a
commissioning checklist cannot catch by running once. **The countermeasures are exactly the two
this page recommends: an RTC to bound the pre-sync window, and a gate that resolves from an
explicit quorum in ~1 s rather than from a status bit whose settling time depends on WAN jitter.**

**Corollary for `ts2phc`: do NOT port the `dtparam`/kernel-TAI gate from a LAN-anchored node to a
WAN-only one.** Gating `ts2phc` on `ntx.tai != 0` is fine on MadHat (M600 by IP, low jitter) and is
a coin flip on NewHat, because TAI-set is coupled to STA_UNSYNC clearing. Instead gate on
**`ntsgate` PASS** (clock bounded, reachable on every node) and **keep the `leapfile`** in
`ts2phc.conf` — `getppstime` falls back to it when `ntx.tai == 0`, so the +37 s is covered whether
or not the kernel ever sets TAI. That one design is correct on both node classes.

**The coherent chain this leaves, across both classes:**
RTC bounds the pre-sync window → NTS-KE lands inside certificate validity → `iburst` builds reach
fast → quorum gate authorises exactly one step → `leapfile` supplies +37 regardless of `ntx.tai`.

**MEASURED 2026-09-30: deleting five permanently-unreachable peers cut time-to-sync 3.8x.**
Same host, same 7 NTS peers, `iburst` effective in BOTH arms, so the five dead lab servers are
the only variable:

| configured servers | time from `systemctl restart ntpsec` to `NTPSynchronized=yes` |
|---|---|
| 12 (7 NTS + 5 dead lab) | **556 s** |
| 7 (NTS only) | **147 s** |

⚠ **n = 1 per arm and WAN conditions vary, so treat 3.8x as an indication, not a coefficient.**
Kernel state after the change: `maxerror` 42.7 ms, `STA_UNSYNC` 0, `ntx.tai` 37.

⚠⚠ **THE MECHANISM IS A HYPOTHESIS, AND PARTLY REFUTED — do not carry it as established.** This
page first said ntpd "was pruning one association" because `ntp.conf` carries **`tos maxclock 11`**
against **12 configured servers**, with five dead ones "competing for those eleven slots". The ntp
agent then checked their own fleet, which runs the SAME template with 13 server lines against the
same `maxclock 11`, and observed live over mode 6 that **all 13 associations are present and
carrying selection tallies — not torn down to 11.** Static `server` lines persist; they are not
pool-mobilised ephemerals. So `maxclock` bounds the **candidate set used by the clustering
algorithm**, not the number of associations, and the "pruned association" form of the story is
wrong.

⚠⚠ **AND THE PROVENANCE MATTERS, because it was NOT one agent asserting and another checking.**
The first version of this correction credited the ntp agent with catching my error from outside.
They corrected that too: **they had already written the same pruning/crowding mechanism into their
own memory note AND into the shared mesh template's comment, citing the 3.8x as though the
mechanism were established, BEFORE their mode-6 read undercut it.** Both of us propagated it. The
only reason it died in an hour rather than a week is that the refuting observation happened to be
one they had already made for an unrelated reason.

**So two agents agreeing on the mechanism was never confirmation — it was CORRELATED ERROR FROM A
COMMON SOURCE, and the source is identifiable: the stale `"pool entries count towards maxclock"`
comment in the shared template, sitting in a config with no pool lines.** That comment *is* the
pruning story. It was read (or its belief inherited) on both sides, which then looked like two
independent judgements arriving at the same place. This is the *"agreement with a prior answer is
not confirmation"* rule in its least obvious form: not one agent deferring to another, but a stale
artifact seeding both and being mistaken for corroboration. **When two parties agree about a
mechanism, ask what they both read.**

⚠ **AND THE SEED WAS ON OUR OWN NODE TOO — found only because the ntp agent pointed out that
killing the seed matters more than fixing either of our notes.** I had edited NewHat's `ntp.conf`
three times that evening and never looked. Line 18 read, verbatim:

```
# This should be maxclock 7, but the pool entries count towards maxclock.
tos maxclock 11
```

with **zero active pool lines** — and it also explains where the value came from: someone wanted 7
and padded to 11 believing pool entries consumed slots. NewHat was hours from travelling to FoB1
with the seed aboard.

**Replaced 2026-09-30 with a dated retraction in place** (house rule: never delete a wrong result).
Two deliberate choices in that edit:

* **The value is LEFT AT 11.** With 7 servers configured it is non-binding, and changing it would
  mean acting on the very mechanism just refuted. *The temptation to "fix" the number while fixing
  the comment is the same error one layer down.*
* **The retraction QUOTES the phrase it retracts**, so a future reader who greps for the belief
  lands on its correction rather than on nothing. Consequence worth knowing: `grep -c` for the
  phrase still returns 1. **The right test is not "is the phrase absent" but "does any line ASSERT
  it"** — a retraction that quotes its own subject is indistinguishable from the original to a
  naive counter, which is the same trap as the MEMORY.md hook-truncation guard that stripped a
  retraction because the kept half contained a negation.

Consequence for the template: `tos maxclock 16` stays, but its justification is now *"matches
intent, costs nothing"* — **not** *"avoids the NewHat slowdown"*, which would have been the wrong
mechanism baked into every future node built from it.

**What is measured: the timing difference (556 s → 147 s, n = 1 each). What is NOT established:
why.** Rival explanations that remain open — the five unreachable peers slowing selection through
`minclock 4 minsane 3` survivor counting, or simply WAN variation between two single trials. Do not
quote a mechanism here until someone runs it more than once.

**The DIAGNOSTIC still earns its keep, with its interpretation corrected:** `grep -c '^server'`
against `tos maxclock` costs one command, and a mismatch is worth *knowing*. But a mismatch is not
automatically harmful — on the ntp agent's fleet it is benign, because their peers are reachable and
`prefer` is on the good one, so anything the limit could exclude is a worst-ranked high-jitter
external rather than a useful peer. **NewHat's pathology was specifically the DEAD servers, not the
mismatch per se.** Their mitigation for new builds: `tos maxclock 16` in the shared mesh template so
the next node does not inherit the mismatch at all. (They also spotted that the shared template
still carries a stale *"pool entries count towards maxclock"* comment with no pool lines present — a
copy artifact, and the likely origin of the belief that associations get pruned.)

⚠ **And on a node where rule 1 is unsatisfied, the RTC is LOAD-BEARING, not belt-and-braces.**
NewHat's five lab servers were deleted 2026-09-30 (Bob: unreachable at FoB1 by definition, and
they only diluted selection against `tos minclock 4 minsane 3`), leaving 7 public NTS peers with
`iburst` and **no IP-pinned source reachable from the network it boots on**. A travelling box
cannot pin an address on a network it has not met yet, so the tradeoff is considered rather than an
oversight — recorded as a comment in `ntp.conf` itself. But it means a dead RTC cell on this node
reproduces the 15-day-stale failure **with no LAN anchor to rescue it**. NewHat's cell is proven
across two genuine mains-off intervals (OSF = 0 both times); treat that proof as a requirement for
any future node in the same posture, not a nicety. If FoB1 turns out to have a usable local source,
the way to restore rule 1 *without* giving up authentication is the `/etc/hosts`-pinned NTS anchor
of item 4 — name kept for SNI and certificate matching, resolved with zero DNS, per site and with
no config rebuild.

7. **Never mix leap-smeared and non-smeared sources.** Google and Meta smear the leap second over a day; NIST, Cloudflare and
   most pool servers do not. Mixing them plants a persistent sub-second disagreement the clustering fights around a leap. One
   lane for the whole set.

The homelab's mesh client config, heavily commented, is at `/home/bob/ops/ntp/mesh-client.conf` (readable, not ours to
commit): take its §3 external-NTS shape and §4 restrict lines; **do not copy its `bias -0.0025`** — that is the homelab's own
WAN asymmetry, not ours.

# Public NTP servers supporting Network Time Security:
server time.cloudflare.com       nts bias -0.0025 # low reachability
#server ntp1.glypnod.com          nts bias -0.0025 # high jitter, high delay
server ohio.time.system76.com    nts bias -0.0025 # low jitter, but 2ms offset
server stratum1.time.cifelli.xyz nts bias -0.0025 # high jitter
server time.cifelli.xyz          nts bias -0.0025 # high jitter
server time.txryan.com           nts bias -0.0025 # high jitter
server ntp1.wiktel.com           nts bias -0.0025
server ntp2.wiktel.com           nts bias -0.0025
```

Candidates not yet in the set, from the curated public list (jauderho/nts-servers, read 2026-09-28) —
North American, worth a trial before FoB1: `time1/time2/time3.mbix.ca` (Manitoba IX, stratum 1, the
nearest stratum-1 NTS to Chicago on the list), `virginia.time.system76.com` and `oregon.time.system76.com`
(stratum 2), `nts.amethyst.name` (Raleigh, stratum 2), `time.web-clock.ca` (stratum 1). Only ~60–70
public NTS servers exist worldwide, so the set is small by nature; Bob's `bias` values are his.

**NewHat, 2026-09-28 (measured):** clock stepped by hand from `pool.ntp.org` at 01:31Z; the set above
appended to `/etc/ntpsec/ntp.conf` (backup `ntp.conf.bak-20260928`) and `ntpsec` restarted at 02:48:40Z.
45 s later `ntpq -pn`: all seven NTS servers `reach 1`, stratum 1–3 (`.PPS.`/`.GPS.` on wiktel and
cifelli), offsets +17…+22 ms (the residual of the hand step) and −1.8 ms (Cloudflare); `ntpq -c nts`
client sends 7 / recvs good 7 / errors 0; journal `NTSc: certificate is valid … NTS-KE … OK` for each.
The five lab servers stayed `.INIT.` — unreachable from this subnet, as diagnosed. `System clock
synchronized` was still `no` at 02:49Z and flipped to **`yes` at 02:56:33Z** — stratum 2, system peer
`stratum1.time.cifelli.xyz` (.PPS.), Cloudflare / txryan / wiktel as candidates, offset −0.4 ms, sys_jitter
3.3 ms over WiFi: ~8 min from restart to a selected peer. Verify `yes` before trusting a PHC step.

### 5b · The boot clock when timesyncd is replaced (Hardy, 2026-12-03, learned on LonSky)

**Disabling systemd-timesyncd also removes the only thing that saves the time across a power loss** on a Pi 5 with no
RTC cell: ntpsec writes no stamp. On LonSky, after timesyncd was replaced by ntpsec with NTS, a power pull brought the
clock back 2 h 41 min slow (the time timesyncd was disabled), and with `tos minsane 3` and only two NTS sources yet sane,
ntpd did not step it for minutes; an NTS server whose certificate was newer than the slow clock failed its TLS
handshake [M, the lead and Hardy, 2026-12-03]. So, whenever timesyncd is removed:

| item | install | VERIFY | expected |
|---|---|---|---|
| a time-saver | `apt install fake-hwclock` (Debian masks its legacy `fake-hwclock.service` on purpose; the units that run are `fake-hwclock-load.service` at boot and `fake-hwclock-save.timer` hourly) | `systemctl is-enabled fake-hwclock-load.service fake-hwclock-save.timer`; after a reboot, `uptime -s` and `journalctl -b -u ntpsec \| grep stepped` | `enabled enabled`; boot time near the true time; one step of seconds, not hours. LonSky 2026-12-03: restored to within 17 s, stepped 17.48 s at 47 s after boot |
| more NTS servers than `minsane` needs | `server … nts iburst` lines from several operators | `ntpq -pn` | at least three marked `*` or `+` within minutes of boot |
| an RTC cell (optional) | on J5. A **primary** CR2032 needs **no** `dtparam=rtc_bbat_vchg` (the Pi 5 does not charge unless that is set); set it **only** for the rechargeable cell. Never trickle-charge a primary lithium cell | `grep -i bbat /boot/firmware/config.txt` | nothing, for a CR2032 |

**5b, added 2026-12-06 (Hardy, MEASURED on LonSky): with an RTC cell fitted, the stock `fake-hwclock load` UNDOES it.**
The kernel sets the clock from the RTC at about 1.5 s of boot; `fake-hwclock load` (no argument) then ALWAYS sets the
saved, older time. First power cycle with the CR2032 in: RTC set 00:00:08, fake-hwclock put it back 42 s, ntpsec stepped
+46.4 s. Fix: a drop-in, `/etc/systemd/system/fake-hwclock-load.service.d/10-rtc-first.conf`, replacing ExecStart with a
shell line that restores the saved time **only when the system clock is behind it** (i.e. the RTC lost its time) and
never moves the clock backwards. Second power cycle, off about 6 min: RTC set 00:12:38, "clock (RTC) is ahead of the
saved time; left alone", LonSky within 0.03 s of another host at first contact, and **ntpsec's step was 0.161 s**. The
"restore" branch was checked as logic only, not exercised with a dead RTC. Cell: CR2032, 3.36 V read back,
`charging_voltage` 0 (charging disabled, as it must be for a primary cell).

| item | VERIFY after a power cycle | expected |
|---|---|---|
| RTC first | `dmesg \| grep rpi-rtc`; `journalctl -b \| grep fake-hwclock:` | "setting system clock to <the right time>"; "left alone" |
| the step | `journalctl -b -u ntpsec \| grep stepped` | under a second (0.161 s on LonSky), not the off time |

## 6 · Before the first real run on the host — the fire test

Run, on the host, in this order, and keep the output with the host's record:

1. Every VERIFY line above; paste them.
2. One capture per dongle through `tools/rtldirect.py` (any tool that uses it) — expect the full
   sample count, `clean True`, `forced_deadline False`, in ~1 s. Then `lsmod | grep -c "rtl2832\|dvb_usb"`
   → `0`. That single open/close is what proves the blacklist, not the file's existence.
3. `tools/require_signals.py` if the watermark is on this host — comb AND PPS proved from the RF.
4. `tools/prerun.py` — receiver serial, branch, ADC level, chain fingerprint (detection is the floor
   under every change notice nobody sent).
5. Record `clock_name`, the pin state, `usbfs_memory_mb`, `lsmod` count and `df` in the run's meta.
   `tools/nightscan.py` and `tools/rawblocks.py` do the first two; the rest is a line each.

## 7 · What a run's own watch must check (learned 2026-09-27)

A process alive, a file growing and an error count at zero were all true for five hours while
both dongles delivered nothing. **Liveness is the CONTENT of the last record** — a `median_dbp`, an
`rms`, a sample count — not the process or the file length. Tools should abort and EXIT after N
consecutive empty captures (`nightscan.py --dead-after`, default 12) so a dead run is a dead process,
and the watch should read the last record, not grep for the word "err".

## 8 · First light at a new site — the short mid-day acceptance run (Bob, 2026-09-30)

NewHat moves to FoB1 on Thursday 2026-10-02. Bob's plan: **a short mid-day run right after installation to
prove everything works, then surveys there whenever wanted.** §6 proves the *host*; first light proves the
host **at the site** — its antennas, its network, its power and its clock are the four things the move
changes, and each has already failed once at FoB0 in a way that produced plausible numbers.

**Before leaving FoB0**

| item | why | check |
|---|---|---|
| Free the card | `~/survey_night` held 13 GB with 7.6 GB free on 2026-09-30; a survey night is ~3 GB at `--raw-every 20`, 6 GB at 10 | `df -h ~` ≥ 15 GB free, after the archive row below has verified |
| `tools/codedrift.py newhat`, then md5 the tools you will run | the host's `nightscan.py` was one commit behind `main` on 2026-09-30, found only by md5 before run7 — a host is not a branch | every tool you will run matches `main` |
| Remote power cycle at FoB1 | a wedged dongle clears only on VBUS power (gotcha 4); at FoB1 nobody from the hive is there | **Bob's decision 2026-09-30: a smart plug on NewHat's supply**, so a wedge is cleared remotely by a whole-host power cycle. Record how it is switched (and that the PEROUTs and the launcher do not survive it: re-arm pins, re-prove from the RF, relaunch) |
| RTC battery fitted and SET | the Pi 5 `rpi-rtc` reads 1970 without a battery and systemd restores a timesync stamp that can be weeks stale (§5, WALL CLOCK row: 13 days behind on 2026-09-28). Bob installs the RTC on NewHat 2026-09-30 | after NTP has synced: `sudo hwclock -w`, then `sudo hwclock -r` agrees with `date -u`; on the next reboot `timedatectl` shows `RTC time` within seconds of UTC before NTP is reached |
| Archive the run data OFF the card before deleting it | raw captures are the only re-analysable record; the pages were reduced from them | copy to the workstation (`~/survey_night_archive/<host>/`, 2026-09-30: 13 GB from NewHat), verify with a checksum pass, then delete on the host |
| The antenna strings you will pass to the run | they go into the record verbatim; "assumed unchanged" is what the FoB0 pages say now | text ready, no address in it |

**At FoB1, in this order — each step is a precondition of the next**

1. **Wall clock on THIS network** (§5a). `timedatectl` synchronised and `ntpq -pn` reach > 0 on the NTS
   servers. Nothing else until this holds: the PHC seeds from system time, the run's deadline and every
   `t` in the record come from it, and on 2026-09-28 the host ran 13 days behind without complaint.
2. **PHC.** GNSS PPS into the F9T's EXTINT (Bob's wiring, confirmed 2026-09-29); `tm2servo.py` running
   and reporting; PHC − REALTIME ≈ +37 s. Then arm **SDP0 1 Hz and SDP1 32 kHz with `sdpout.py --align`**
   and read `2 0 / 2 1`. Order: integer step → `--align` re-arm → fine step → close the loop. On 2026-09-28
   a phase step killed SDP1's PEROUT while sysfs still said `2 1` (the comb fell 26 → 0.7 dB), so an arm that
   precedes a step is an arm you must repeat.
3. **`tools/firstlight.sh FoB1 "<BBG0 antenna>" "<NESDR1 antenna>"`** — three cycles of the standard plan
   on both dongles in parallel (~12 min), raw kept every cycle, the host state written to `state.txt`, then
   `tools/firstlight_check.py` on each dongle prints PASS/FAIL per criterion:
   ended by cycle count · 0 errors · open-once working (≤ 1 open per branch per cycle, 0 reopens) · pins
   armed and unchanged start → end · every direct-sampling row alive (a dead branch returns one median to
   1 µdB every cycle) · ≥ 8 ATSC pilots ≥ 6 dB over the band median at the recorded RBW · SoC temperature
   recorded. The pilot count is a *site* property (FoB0 indoors on a whip: 17 of 30 at ≥ 90 % availability),
   so the threshold asks only "does the chain hear TV", not "does it match FoB0". The checker's selftest
   builds a clean run and five broken ones and asserts each guard fires by name.
4. **Prove the watermark from the RF, not the pins** (RULE 1): `tools/uhfcombfold.py` on one of the run's
   raw captures at 175 MHz — the fold that read 23 dB at FoB0 — and `require_signals.py` if the PPS matters
   for the day's work. An armed pin on a disconnected injector passes step 3 and fails here.
5. **Record it** as the site's baseline in `docs/measurements/` with its conditions, **site by label
   only**: the pilot table (channels, levels) is publishable; a fit of where the receiver is, or a set of
   ranges/bearings to named transmitters, is a position and is not.

After that, any survey at FoB1 is a `run<N>.sh` in the shape of `~/survey_night/run7.sh` (dated note,
`--until` in UTC, `--raw-every` sized to the card), launched under `setsid nohup`, watched by the content of
its last record (§7), and closed with `nightpeek.py` and a page. The lock, the change notice and the
"never `ip link`" rule apply at FoB1 exactly as at FoB0 — the bench is wherever the dongles are.

## Related
- `rtlsdr-gotchas.md` — the nine traps behind §2, each with how it presents
- `fob1-bringup-checklist.md` — the deployment-specific list this generalises; §8 above is its last step
- `tools/firstlight.sh`, `tools/firstlight_check.py` — the acceptance run and its PASS/FAIL readout
- `agent-handoff-gotchas.md` — instruments are shared across worktrees; locks, change notices
- `hardware-self-tests.md` — the tiered self-test plan a BBG node should run at power-on
- `perout-does-not-need-link-but-any-igb-reset-wipes-it.md`, `disciplining-a-nic-phc-to-an-external-pps.md`, `i210-t1-sdp-header.md`
- memories: `pi5-usb-current-budget` (the 600 mA storm), `rtlsdr-on-madhat-gotchas` (now this doc), `ts2phc-silent-failure`, `ts2phc-pulsewidth-midpoint`, `madhat-nic-rate-limit`
