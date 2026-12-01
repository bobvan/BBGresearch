# RTL-SDR gotchas — the traps that present as a hang or a plausible number, not an error

**Graduated from memory (`rtlsdr-on-madhat-gotchas`, written 2026-08-29) on 2026-09-27, the day the
one item that had never been applied to a second host wedged both dongles for five hours.** Every
entry here shares one property: the failure mode is *silence or a believable value*, never an
exception. That is why they need a list rather than better error handling, and why the list has
to travel with the host, not the person — see `host-commissioning.md` for the install checklist
and the per-host verification commands.

Conditions: RTL2832U dongles (RTL-SDR Blog V3 "BBG0/BBG1/BBG2", NooElec NESDR SMArt v5 "NESDR1"),
Raspberry Pi 5 hosts on Raspberry Pi OS / Debian trixie, kernel 6.18, librtlsdr 2.0.2, Python 3.13.
"MEASURED" marks something seen on this bench; the rest is documented behaviour of the software.

| # | trap | how it presents | cause | fix (and where it persists) |
|---|---|---|---|---|
| 1 | **USB streaming stalls at "Allocating N zero-copy buffers"** | zero samples ever arrive; looks like a hang | default `usbfs_memory_mb=16`; `usbcore` is built-in on this kernel so `modprobe.d` does nothing | raise to **1000** via `/etc/tmpfiles.d/rtlsdr-usbfs.conf` (`w /sys/module/usbcore/parameters/usbfs_memory_mb - - - - 1000`); verify with `cat /sys/module/usbcore/parameters/usbfs_memory_mb`. MEASURED 2026-08-29 MadHat |
| 2 | **`rtl_sdr -g 0` means AUTOMATIC gain, not 0 dB** | a clean-looking scan whose relative levels are meaningless; ~21 % ADC clipping on a strong local signal | the usage string says "default: 0 for auto"; 0 enables tuner AGC *and* the RTL2832's digital AGC | never put 0.0 in a gain list; command AGC off explicitly (`rtlsdr_set_agc_mode(dev, 0)` — write-only, no getter, so RECORD that it was commanded, not that it was confirmed). MEASURED 2026-08-29 |
| 3 | **`rtl_sdr -n <count>` is non-functional** in librtlsdr 2.0.2 | streams forever | documented option, not implemented | bound the capture yourself: async callback with a hard deadline (`tools/rtldirect.py`), never `-n` |
| 4 | **The DVB-T kernel drivers claim the dongle** (`dvb_usb_rtl28xxu`, `rtl2832`, `rtl2832_sdr`) | works for hours, then **both dongles go silent — enumerate, answer control requests, deliver zero bulk transfers, no exception**; a stock `rtl_sdr` also reads 0 bytes; recovery needs a POWER CYCLE (replug), not a USB re-enumeration, module removal, or xHCI reset — all three were tried and failed | librtlsdr detaches the kernel driver on every open and it re-attaches and re-probes on every close; after ~2,000–2,500 open/close cycles the streaming path is left wedged. **MEASURED 2026-09-27 NewHat**: BBG0 died at 06:10Z after 2,021 opens, NESDR1 at 06:51Z after 2,557; `dmesg` shows the driver re-registering `swradio0` on each cycle; the memory said "blacklisted" and it was — on MadHat only | `/etc/modprobe.d/blacklist-rtlsdr.conf` (`blacklist dvb_usb_rtl28xxu`, `rtl2832_sdr`, `rtl2832`, `rtl2830`), then `modprobe -r` them or reboot; verify `lsmod \| grep -c "rtl2832\|dvb_usb"` reads **0 after an open/close** — without the blacklist a re-enumeration silently reloads them. ⚠ **Amended 2026-09-28 05:05Z: NECESSARY, NOT SUFFICIENT.** BBG0 wedged again after ~3,400 open/close cycles WITH the blacklist installed (lsmod 0, usbfs 1000, 30 °C, throttled 0x0), same signature; USB unbind/bind with no driver to re-attach still did not recover it — only a power cycle does. Residual suspects: the per-tune open/close cycling itself (claim/release + 16 zero-copy buffer mmaps per open), or the unit (BBG0 died first both nights). **Design fix regardless of cause: open once per run and retune in place** (`rtlsdr_set_center_freq` on the open handle; `tools/rtldirect.py` lacks it today). A run tool must ABORT AND EXIT on N sample-less captures so the wedge is a dead process, not a full log (`nightscan.py --dead-after`). The udev rule `60-librtlsdr0.rules` (plugdev, 0660) applies only on device *add*: after installing on an already-plugged dongle, `udevadm trigger` or replug |
| 5 | **`rtl_sdr -D` takes NO argument** in 2.0.2 | `-D 2` makes `2` the output FILENAME; stdout yields zero bytes and the reader blocks | CLI parsing | set direct sampling through the bindings: `rtlsdr_set_direct_sampling(dev, branch)` BEFORE `set_center_freq`. And the **branch is per BOARD**: Blog V3 = Q (`2`), **NESDR SMArt v5 = Q (`2`) too** — *corrected 2026-09-27 evening by Caleb's ADC-liveness sweep (`tools/adcsweep.py`, no comb, no antenna: `direct=2` live at every tune 0.5–14 MHz, `direct=1` one ADC code from 2 MHz up, identical to BBG0's known-unwired I branch); the week's "NESDR1 = I, the opposite" reading and every NESDR1 direct=1 measurement are RETRACTED* — stock NooElec R820T = neither; the wrong branch reads an unconnected pin 39 dB down and fakes "this receiver cannot do HF" (CLAUDE.md, `tools/radios.json direct_branch`) |
| 6 | **The soname is `librtlsdr.so.0`**, not `.so.2` | `ctypes.CDLL("librtlsdr.so.2")` fails to load although `librtlsdr.so.2.0.1` is on disk | packaging | load `librtlsdr.so.0` |
| 7 | **A capture cancelled from inside the libusb callback runs away** | 113× the requested samples, then a wedged dongle | cancel must come from another thread | `tools/rtldirect.py` cancels off-thread with a hard deadline; recovery recipe and the three checks that separate "wedged" from "someone unplugged it" in `rtldirect-capture-runaway-and-usb-recovery.md` |
| 8 | **In direct sampling the ADC sees 0–14.4 MHz with no preselector; the tune is a DDC applied AFTER the converter** | strong MF broadcast clips the converter; every HF capture on that dongle is through a compressed front end while its own `clip_frac` reads ~0 (the delivered slice is clean, the converter is not) | Blog V3 HF bypass has no filter | MEASURED 2026-09-27 FoB0, BBG0 on a 72 cm whip: `clip_frac 4.2e-3` at the 1.0 MHz tune. Treat HF levels as bounds unless an AM-BCB high-pass (~1.8 MHz) is in line; the compression is measurable as `median_dbp(antenna) − median_dbp(50 Ω load)` at the same tunes with the same analysis code (Caleb) |
| 9 | **Two capture processes on one dongle** | `usb_claim_interface error -6`, both wedged | no lock in librtlsdr | one holder per radio via `tools/radiolock.py`, devices named by SERIAL (`rtl_eeprom -s`), never USB index — index order changes on replug (MEASURED: BBG0 went bus 1 dev 3 → dev 4 on 2026-09-27) |
| 10 | **A dead constant looks like a quiet band** | direct-sampling rms = peak = envelope median ≈ 0.7 LSB, ONE distinct ADC code; reads as "antenna-limited" or "nothing on the air" | an UNWIRED ADC branch — the signature alone separates nothing | only the FREQUENCY DEPENDENCE does: unwired is uniformly stuck across 0.5–14 MHz, a live branch changes code count with tune (`tools/adcsweep.py`, Caleb 2026-09-27). MEASURED: run1/run2 NESDR1 MF/HF rows were this and were read as antenna-limited for a day |
| 11 | **A wedge after hours of tuner-mode cycling: captures return ZERO SAMPLES and reopening does not recover it** (re-keyed 2026-10-07; first written as "the R820T's PLL stops locking", see the correction) | `clean=false`, `forced_deadline=true` on every capture, 12 in a row, no reopen recovering it; the device still enumerates; no USB disconnect in the kernel log | unknown. **BBG0 (2026 Blog V3, R820T), NewHat/FoB1, 2026-10-06 17:36Z** after 5.6 h of continuous tuner-mode cycling (Survey's run13, 193 opens that day). **This is row 4's signature** (enumerates, answers control, delivers no samples, needs a power cycle) **at far fewer opens** than row 4's ~2,000–3,400, so open count alone does not predict it. BBG0 is the unit that wedged first on both row-4 nights too, so the UNIT stays a suspect. ⚠ **CORRECTION 2026-10-07 (Survey):** this row first named "`[R82XX] PLL not locked!` on every tune" as the signature. **That is ROUTINE on a healthy unit:** BBG0 printed it 1–3 times per open all day (385 lines over 193 opens), and again twice on the healthy first open after the power cycle. **It is not a discriminator; do not gate on it.** | **a real power cycle clears it, CONFIRMED:** NewHat cleanly shut down 01:53:50Z and power-cycled; BBG0's first open at 02:07:21Z (99 MHz, gain 29.7, 2.048 s) was clean with real signal (FM 98.70 MHz +28.7 dB over median, ADC peak 1.0). So it was a latched state, not a dead unit. **Detect it** by consecutive zero-sample captures that survive a reopen, then exit (same rule as `--dead-after`); never keep capturing |
| 12 | **A wedge that STREAMS CLEAN: full sample counts, `clean=true`, and a 2-code ADC (127..128) at every gain** (Survey, 2026-10-16) | every capture passes every loss and clean gate and yields a NUMBER. A sweep of 7 tunes × 8 gains (0–49.6 dB) returned bit-identical results: ADC peak 0.0039, RMS −45.12 dBFS, and the same "line" on every pilot. Read as data, it is a flat, gain-independent receiver; read as a level, a dead band. This is the silent direction, unlike row 11, whose zero-sample captures every gate already catches | unknown. **BBG1 (Blog V3, R820T), TimeHat, 2026-10-16 ~23:47Z**, right after Bob moved it onto a TV distribution amplifier's output (Channel Master CM-3424). Kernel log: two USB replugs at 23:43Z and 23:46Z. Trigger candidates: those replugs, or hot-plugging onto the powered amplifier. **Not** the bias tee: forced off in the same open (rc 0), still 2 codes. **Not** DC from the amplifier: Bob metered none. Same dead-constant signature as row 10 (an unwired branch), so **the signature alone separates nothing** | **discriminate by distinct ADC codes WITH GAIN DEPENDENCE in tuner mode:** a live R820T bare (no antenna) at gain 40.2 shows ≥10 codes (MEASURED: 10 at 531 MHz, rms 0.0117) and more with gain; a wedged one shows 2 at gains 0, 40.2 and 49.6 alike. ⚠ **Do not use direct sampling as the check:** a HEALTHY bare direct-sampling input also reads ~2 codes (no gain stage), so "dead in direct mode too" is non-diagnostic (Survey retracted exactly that inference the same evening). **Recovery CONFIRMED:** a USB power cycle (Bob unplugged and replugged, 23:55Z) cleared it on the first open; reopening did not. **Detect it** in capture tools: a tuner-mode distinct-code count (or ADC rms) below a floor at a gain where noise must exceed it, then ABORT and exit, as `--dead-after` does for row 11. Never keep capturing |

## Recovering a wedged dongle remotely — what works, what doesn't, and the one trap on NewHat

*Added 2026-10-07 (Survey, at Bob's request, after BBG0's third silent-stream wedge).*

**The signature** (row 4, and BBG0's 2026-10-06 lockout): captures return **zero samples** (`rep.clean = false`,
`forced_deadline = true`) and keep doing so through close/reopen. The device still enumerates and there is no USB
disconnect in the kernel log. ⚠ `[R82XX] PLL not locked!` is **not** the signature: the healthy BBG0 printed it 1–3 times
on every open all day on 2026-10-06 (385 lines over 193 opens), and again on its clean first open after the power cycle.

**Recovery ladder, cheapest first, with what is already known:**

| step | how | status on this signature |
|---|---|---|
| close and reopen | `nightscan` does it automatically | **fails** — 24 reopens on 2026-10-06 |
| USB device reset / re-enumeration | `usbreset <bus>/<dev>` (installed on NewHat), or unbind/bind | **fails** — tried on the row-4 wedges 2026-09-27/28 along with module removal and an xHCI reset |
| cut VBUS to **all** USB ports (there is no per-port switch on a Pi 5) | write `1` to the `disable` file of **every** port on all four root hubs (`/sys/bus/usb/devices/<N>-0:1.0/usb<N>-port<M>/disable`), hold ~20 s, write `0` back. Run it **detached** (`setsid nohup`) so the re-enable never depends on the ssh session | **works, MEASURED 2026-11-19 (the lead):** NESDR2's zero-sample wedge on NewHat cleared with no reboot; bbgld re-LOCKED in 62 s. One port alone does **not** drop the 5 V (USB power meter, TimeHat). Every USB device loses power together, so stop bbgld and contobs first, and check that no network interface is on USB (`readlink -f /sys/class/net/*/device`). Record the i210's pins before and after and prove the comb from the RF: that it survives is expected and not yet shown. **Try this before a host power cycle (Bob, 2026-12-01)** |
| power-cycle the host | clean `shutdown -h now`, then a remote power switch | **works** — BBG0 recovered on its first open, 2026-10-07 02:07Z (clean FM capture, +28.7 dB). Costs the PHC epoch and every other process on the host |

**⚠ NewHat's only network link is USB Wi-Fi on the dongles' root hub.** `wlan0` is the `rtw88_8821cu` adapter on bus 3
port 1, beside BBG0 on bus 3 port 2 (NESDR1 and the u-blox are on bus 1; both Ethernets are down; checked 2026-10-07). If
VBUS turns out to be ganged, cutting power to BBG0's port takes the network with it and strands the host at a remote site.

**What would actually fix it:**
- **A powered USB hub with genuine per-port power switching** (a model on `uhubctl`'s supported list) between the Pi and the
  dongles. Software can then power-cycle one dongle, and bbgld can do it automatically on N zero-sample captures. Worth
  carrying into the node design: this wedge has now hit BBG0 three times.
- **Taking the host's network off USB** (the Pi 5's built-in Wi-Fi, or Ethernet), so no USB action can strand a remote host.

## Writing raw IQ to a Pi's SD card can drop samples silently, or stall the host — capture to RAM (2026-11-06, two hosts in one day)

**MEASURED, Survey (TimeHat) and the lead (NewHat), 2026-11-06.** Raw RTL IQ at 2.4 MS/s is 4.8 MB/s. Written to the SD
card from the libusb callback thread, the write blocks often enough that the callbacks fall behind the USB stream. librtlsdr's
16 × 256 KiB buffers hold only ~1.7 s at that rate, so once the backlog passes that, **samples are dropped with no error, no
short buffer and no `forced` deadline**. The file is the right size and decodes; only its timing is wrong.

- **TimeHat, RDS survey:** 7 of 10 185 s windows had callback host times up to 2.5 s behind the sample count, so the fitted
  rate was off by 0.7–6.9 % against a clean window's ≤ 2.3 ppm. Re-captured to `/dev/shm`, every window was clean, at
  1.1–1.6 ppm with 0.03 ms spread. `docs/measurements/2026-11-06-fm-rds-clock-time-vs-utc.md`.
- **NewHat, bbgld pn511 at a 30 s cadence (the lead, 2026-11-06), a host STALL, not shown to drop samples:** the NESDR1 worker
  wrote 1.47 MB/s to a 2020-vintage 32 GB card, and writes queued ~12 s each. bbgld's own logging stalled 44–139 s and
  contobs's guard stopped. **Whether those captures lost samples was not checked.** Fixed by a 240 s cadence: 0.06 MB/s,
  0.6 s per write. Since 2026-11-07 01:53Z NewHat also runs the bbgld RAM spool (deploy/2026-11-07a), with transient raw in
  /dev/shm: SD writes 65 kB/s in total, the radio worker 0.6 kB/s.

**Detect it from the capture's own record, not from its verdict.** Record (cumulative sample count, host time) for every
callback. Then check that the fitted rate is within a few ppm of nominal, and that the median-minus-minimum latency is under
~50 ms. A capture that fails either check has lost samples, whatever its `clean` flag says.

**Fix:** capture to RAM (`/dev/shm`), pull, verify by sha256, delete, then take the next window. Or keep the rate the card
can sustain, measured on that card.

## The one that cost the most, and why a list is not enough

Item 4 was documented, fixed and persisted on MadHat on 2026-08-29, and the memory that carried it
said "all fixes are applied and persist across reboots" — true of one host. NewHat was commissioned
later, got the udev rules and librtlsdr, and never got the blacklist; nothing checked, because
the state doc was keyed by host and read as if it were keyed by bench. **A gotcha list says what
to install; only a per-host verification that READS the state (`lsmod`, `cat`, `ls /etc/modprobe.d`)
says whether it was.** That is what `host-commissioning.md` adds, and its verification column is
the deliverable — the install column is the easy half.

The second lesson from the same night: the run that died wrote 6,000 failure records that a
line count read as data, and the watch on it grepped for errors and pin changes. **Liveness is a
property of the last record's CONTENT, not of the process or the file length.** `nightscan.py`
now aborts and exits after 12 consecutive sample-less captures, so a dead run is a dead process.

## Related
- `host-commissioning.md` — the install + verify checklist that carries these to a new host
- `rtldirect-capture-runaway-and-usb-recovery.md` — the runaway, the recovery, and "wedged vs unplugged"
- `rtlsdr-lossless-capture.md` — why librtlsdr via ctypes and not SoapySDR
- `simultaneous-capture-on-a-pi.md` — two receivers on one Pi 5
- CLAUDE.md rows: "open an RTL-SDR for HF" (per-board branch), "use a radio" (locks by serial)
