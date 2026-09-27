# The overnight run lost both dongles after two hours: NewHat was missing three host config files the lab had had for sixteen days

**2026-09-27.** An 8-hour indoor baseline on NewHat — BBG0 and NESDR1 on their own whips, the night
before both fly to FoB1 — produced data for the first two hours and then nothing for seven and a
half, while dutifully writing a failure record for every attempt. **Confidence: measured**, except
where marked.

## 1 · What happened

| | first capture | **last good capture** | attempts after | dead for |
|---|---|---|---|---|
| BBG0 | 04:01:45Z | **06:10:06Z**, cycle 32, `HF 12.5 MHz` | 3222, all `rep.forced_deadline` | 7.46 h |
| NESDR1 | 04:01:47Z | **06:51:05Z**, cycle 42, `ATSC ch22` | 2866, same | 7.43 h |

Yield: BBG0 **2021 of 5244** (38.5%), NESDR1 **2557 of 5424** (47.1%). Run stopped 11:29:25Z.

**The yield is flat across every band, and that is the diagnostic.** BBG0: `atsc` 38.6%, `fm`
38.0%, `air` 38.6%, `cell` 38.6%, `hf` 39.3%, `mf` 39.3%, `noaa` 38.6%. A band or a tune cannot do
that. A **clock** can: everything before a moment worked and everything after failed. Confirmed by
the streak — all 3222 BBG0 failures are one contiguous block (longest streak = total failures
minus one isolated early code error).

**Nothing errored.** Every failed capture returned no samples, hit the hard deadline, and wrote an
honest record. A line count of the output file read as 5244 captures.

## 2 · Root cause: the DVB kernel driver, and no blacklist

`dmesg` shows `dvb_usb_rtl28xxu` repeatedly claiming the device — *"found a 'Realtek RTL2832U
reference design' in warm state"*, registering `swradio0`, then *"successfully deinitialized and
disconnected"* — cycling from 06:23:04Z to **06:30:26Z, after which the ring buffer is silent for
five hours**. `lsmod` on NewHat showed `dvb_usb_rtl28xxu`, `dvb_usb_v2`, `rtl2832`, `rtl2832_sdr`
and `dvb_core` all loaded.

**The modules reload themselves.** Survey removed all four by hand at 11:31Z, confirmed `lsmod`
clean, and they **auto-reloaded on the next USB re-enumeration**. So unloading is not a fix and
never was; only the blacklist holds.

## 3 · ⚠ The real finding: THREE host files missing, and the fix was sixteen days old

Measured MadHat (where this has never happened) against NewHat, 11:3xZ:

| file | MadHat | NewHat | md5 |
|---|---|---|---|
| `/etc/modprobe.d/blacklist-rtlsdr.conf` | **yes**, dated **2026-08-29 18:21** | **MISSING** | `e95c9a13735e8616f7df59eee4429a7b` |
| `/etc/tmpfiles.d/rtlsdr-usbfs.conf` | **yes**, dated **2026-08-29 18:36** | **MISSING** | `c975b87bf09d62bfd55f7ef80261d91c` |
| `/etc/udev/rules.d/99-timelab.rules` | **yes** | **MISSING** | `3f45526e35c834b83668a23d5f3e8e51` |

Everything else matched: `librtlsdr0 2.0.2-2+b1`, both sonames, kernel `6.18.39+rpt-rpi-2712`,
every other `modprobe.d` and `udev` entry.

**So this is not configuration drift. The fix existed on 2026-08-29 and NewHat became the bench on
2026-09-14** — sixteen days later — **and ran for a week without it.** The failure mode is not "we
had not solved this yet"; it is **a solved problem that was never propagated to a second host.**
`docs/reference/rtldirect-capture-runaway-and-usb-recovery.md` had a whole section on this symptom
family and **no mention of the DVB claim at all**, so the record could not have prompted the check
either (amended in the same commit as this page).

### The trap in the obvious fix

`usbfs_memory_mb` read **1000** at 11:29Z — but only because Survey had just set it at runtime. The
persistent form is the `tmpfiles.d` file, which was absent, so **it reverts to the 16 MB default at
reboot.** Installing the blacklist and rebooting — the natural single step, and the one a person
reaches for — would have fixed the driver claim while **removing a mitigation that was active**,
shipping a node whose RTL-SDR streaming stalls at *"Allocating zero-copy buffers"*.

**Correct end state, dangerous interval — with the interval created by the fix.** Both files had to
go in before any reboot.

## 4 · What recovered it, and what did not

Tried and **failed**, all by Survey between 11:29Z and 11:32Z: USB unbind/bind on both devices
(re-enumerated, still zero callbacks); `modprobe -r` of all four modules (they auto-reloaded);
`xhci-hcd` unbind/bind (no such device under that driver name); the **stock `rtl_sdr` CLI**, which
also returned 0 bytes — so the fault was never the capture tool.

**Worked:** a **physical replug** of both dongles (~11:35Z, Bob) plus the blacklist. BBG0 had
stopped answering `rtl_eeprom` entirely; NESDR1 still answered and still delivered nothing.

**⚠ Re-enumeration is the cure for a wedge and the TRIGGER for a DVB claim.** That is why the
unbind/bind cycle failed: each re-enumeration handed the device straight back to the kernel driver.
The existing recovery doc's discriminators pointed at "wedge" (both devices present in `lsusb`),
whose prescribed cure actively makes this cause worse.

After the fix: run2 launched 11:38:20Z, **37/37 and 38/38 captures carrying measurements**, modules
staying unloaded across a fresh open/close.

## 5 · What was lost, and what survives

Lost: the ~11:44Z day/night terminator is not in run1, so the planned continuous track of HF floors
across the MF skywave fade has no fade. That was one of **two independent routes** to the
front-end compression figure, so the terminated baseline (`tools/term_baseline.sh`) is now
load-bearing rather than confirmatory.

Recovered by luck: run2 started **six minutes before** the crossing. The fade arm survives as a
**two-epoch comparison** — run1 deep night (04:01–06:10/06:51Z) against run2 from 11:38Z — with a
**4.8–5.6 h hole**, and it must declare what else changed across the hole: the replug moved BBG0
from bus 1 dev 3 to dev 4 and NESDR1 from dev 7 to dev 10, `usbfs_memory_mb` went 16 → 1000, and
four kernel modules came out and were blacklisted. Weaker than a continuous track; not nothing.

Survives intact: 2.1 h of BBG0 and 2.8 h of NESDR1, pre-dawn, honestly labelled. **Nothing needs
retracting** — the failures wrote records, which is the only reason any of this was diagnosable.

## 6 · The monitoring lesson: the watch watched the wrong thing

A 15-minute watch was running. It checked the **SDP pin state** — because that is what the previous
night's finding had been about (`igb_ptp_reset` zeroing `TSAUXC`/`TSSDP` while `sysfs` keeps
printing PEROUT) — and it grepped for `err`. It never read the last record for a `median_dbp`. The
failures carried no `err` key and left the pins untouched, so the watch reported healthy for five
hours.

**Caleb's share, stated plainly:** I specified the pin guard and said nothing about data liveness.
So the monitor watched the hazard we had just been burned by instead of the one most likely to
fire. **"Ask which branch has never run", applied to monitoring rather than to code** — and the
answer was "the one that checks whether any data is arriving". A poll reading the last record's
`median_dbp` would have caught this at 06:25Z with six hours of darkness left.

Fixed in the tool rather than the watch: `nightscan.py` now **aborts and exits** after 12
consecutive sample-less captures, because *a dead process is the one thing every watch sees*,
whereas a live process writing failure records looks like a working run to anything counting lines.

## 7 · Two analysis errors of mine, corrected in the hour

- **"A single simultaneous death."** False — the two dongles died **41 minutes apart** (06:10:06Z
  and 06:51:05Z).
- **A coincidence test that could not fail.** I binned both runs at 120 s, counted bins containing
  a failure on each, and reported 140 observed against 99 expected → *"SHARED cause (host/USB
  contention)"*. **The test was vacuous:** once both devices are permanently dead, every bin
  coincides, so it measured the overlap of two long dead periods rather than correlated events.
  **A correlation test on states that are ABSORBING cannot distinguish the hypotheses** — it must
  use onset times. The shared cause is real, but `dmesg` and the missing file establish it; that
  test established nothing. Same family as *a quantity optimised by the signal vanishing is not a
  quality metric*.

## 8 · Provenance of run1's analysis code — closed, and it should not have been open

run1 ran a **host-only** `nightscan.py`, md5 `1c6255eaee2bea4174d9e4f2fe6bcb08`, never committed,
**overwritten at 11:38Z** by the deploy that fixed the tool.

It is fully recoverable, and by a stated diff rather than by luck: it is commit `9807a74`'s
`tools/nightscan.py` with exactly one clause reverted — the retry line without its trailing
`or _try == 4` and that clause's comment. **Verified three independent ways:** the md5 read from
the live host at ~04:5xZ before the overwrite; Survey's reconstruction; and an independent
reconstruction here, which reproduced `1c6255eaee2bea4174d9e4f2fe6bcb08` byte for byte (and two
near-miss variants that did not, so the match is not loose). `analyse()` itself — the function
defining `median_dbp` — is byte-identical to `9807a74`'s, sha `6b2b4e87c9330a4b`, 2017 bytes.

**An earlier draft of this said "recoverable only by coincidence". That was wrong** and Survey
corrected it: the diff is deterministic and verified, so this is provenance, not luck. What remains
true is the ordering: **commit before deploy.** Had the host copy differed anywhere inside
`analyse()`, run1's 4578 good captures would have no retrievable definition of their own statistic
— the host-only-tool hazard landing on *data* instead of on a tool.

## 9 · Open question, with the method rather than a guess

**Were NewHat's 2026-09-14 → 09-21 bench measurements degraded the same way?** It ran the bench for
a week with all three files absent and a dongle (BBG2) attached. This page does not answer it.

The check is cheap and specific: for each NewHat-era run, compare **attempted** captures against
those carrying a measurement, and look for the signature above — a flat yield across bands with a
contiguous failure block. Runs that recorded only summaries cannot be checked at all, which is the
retained-raw argument again. Candidates are the NewHat-dated pages in `docs/measurements/`.

## Conditions

NewHat, Raspberry Pi 5, kernel `6.18.39+rpt-rpi-2712`, `librtlsdr0 2.0.2-2+b1`. BBG0 (Blog V3,
`direct=2`) on a 72 cm telescoping whip, NESDR1 (NooElec SMArt v5, `direct=1`) on 14.4 cm — both
antenna strings recorded verbatim as claims, unverified by any agent. 2.048 MS/s, 1,048,576 samples
per capture, Welch 2048-pt Hann = 1000 Hz bins, DC ±3 bins and 10% band edges masked. **No
watermark in the RF** (six SDP paths read zero the previous evening), so no comb, no PPS and no
frequency reference: every frequency is the dongle TCXO plus the 22-bit DDC grid. PHC
`001b21f04ae4`, free-running, `ts2phc` disabled. Pins `SDP0=[2 0] SDP1=[2 1]` at start and end —
unchanged, so nothing called `igb_reset`.
