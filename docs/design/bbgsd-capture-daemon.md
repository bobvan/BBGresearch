# bbgsd — the SDR daemon: one owner per radio, captures as files, decoders as subscribers

**Proposed by the lead for Bob, 2026-10-03**, from his requirements of the same day: long-running `bbgld-core` daemons
at startup on MadHat then NewHat; MadHat off the lab 1 PPS so both hosts stand on the same footing; keep the spectrum
captures the signals research depends on; let two or more decoders use one capture; and **tee** raw captures off
"production" observations for research or anything else. Name **bbgsd** (BBG SDR daemon) is proposed; Bob to confirm.
Status: design. Nothing built. Companion to `bbgld-process-architecture.md` (the core/observer split).

## 1 · The shape: three kinds of long-running process on a BBG clock, each with one job

| process | owns | writes | reads |
|---|---|---|---|
| **bbgld-core** | the **PHC** and its **pins** (establish at startup, detect loss, never re-arm mid-campaign); the **KF**; the priced observation queue | PHC frequency; the chrony SOCK feed (production); the heartbeat | observations from observers; EXTINT/TIM-TM2 from the host's own GNSS receiver |
| **bbgsd** | every **radio** on the host (holds its `radiolock` for the daemon's life, opens once, retunes); radio **state** (tune, gain, rate, branch, serial, crystal) | **captures as files** with a full operating-point sidecar; the spool and its retention | the core's queue; research schedules; a release request from an ad-hoc tool |
| **observers** (one process per decoder family) | nothing | observations to the core over its socket | captures from bbgsd's spool, by subscription |

`chronyd` is the fourth, owning CLOCK_REALTIME. `systemd` is the process manager for all of them — no hand-rolled
supervisor (the `servosup.sh` lessons): `bbgld-core.service`, `bbgsd.service`, `chrony.service`, and a **templated
`bbg-observer@<name>.service`** per decoder, so *"unload the old decoder, start the new one"* is
`systemctl restart bbg-observer@atsc-pilot` with journald holding its log and the core never noticing beyond a logged
version line and a few seconds of staleness on those arms.

## 2 · Captures are files, and that is what makes the tee free

A capture is short (0.1–8 s) and the thing that **outlives the session that took it**, so the interface between
radio and decoder is a **file in a spool**, not a stream: `<utc>_<host>_<radio>_<tune>.iq` plus a JSON sidecar
carrying the whole operating point — radio serial, branch, tuner/direct, gain, rate, crystal, tune and the DDC's
realised frequency, antenna/leg from the registry, **pin state and the PHC `adj` at capture time** (asked of the core),
host, bbgsd version, and the schedule item that requested it. Nothing a later reader needs is outside the file
(the "record the OPERATING POINT beside every result" rule; `combcurve` forgot `adj` once and it cost five exclusions).

Hot spool on tmpfs (`/dev/shm`): the last N minutes, zero-copy for every reader. **Publication is an event**, one
JSON line on a Unix-domain socket (`{"capture": path, "radio":…, "tune":…, "t":…}`), to every connected subscriber;
each subscriber decides from the metadata whether the capture is for it. **Two decoders, ten decoders, a research
notebook: they all open the same read-only file.** That is the tee, and it costs nothing. Persistence is a policy per
schedule item, not per decoder: production items keep metadata always and raw 1-in-k (the retain-a-sample rule — run10
kept 1-in-20, 24,512 captures, and the questions it raised were answerable); research runs can ask for all raw; a
decoder that needs a capture kept longer than the spool TTL asks for it by path before the TTL expires.

Volume, so the policy is sized and not hoped: 2.048 MS/s × 2 s × 2 B = 8 MB per capture; run10's plan (64 tunes per
240 s) is ~2 MB/s ≈ **180 GB/day if everything were kept** against 32–64 GB cards. Retention is load-bearing.

## 3 · Scheduling: the core prices, bbgsd places, research is a schedule like any other

Bob's two cooperating systems, finally with homes. **bbgld-core** publishes the *priced* queue it already computes
(which observation would most reduce the clock's uncertainty, at what radio cost in seconds). **bbgsd** maps items onto
idle radios under the hardware constraints only it knows: one lock per radio; the X310's two boards are **sequential**
(one `usrp` lock); HF needs a direct-sampling-capable dongle on its wired branch; the USB current budget; a retune
costs settling time. Research schedules (the `nightscan` tune plans) enter the same placer as **items with their own
priority and duty budget**, so "production" and "research" are not two systems but two sources of items, and the
surveys that scored zero in the core's pricing still run because Bob's budget says so.

Two hazards the placer must own, both measured on this project: **interleaved conditions must have coprime periods**
(a blank every 4th cycle against an A/B every cycle left one arm with no background; print the design-matrix cells and
look for a zero), and **a capture cadence must not alias the comb epoch or the servo's relaunch cadence** — bbgsd logs
every item's actual start time, which is what made the 240 s fold against the servo possible on 2026-10-03.

## 4 · Radios: daemon-held by default, released on request — the calibration workflow survives

`radiolock` stays the arbiter; bbgsd simply becomes the normal holder. Caleb's calibration work and any ad-hoc tool
asks bbgsd to **release** a radio — `bbgsdctl release rtl-BBG3 --for 30m` — bbgsd finishes or abandons the current
item, closes the device, drops the lock, and marks the radio *released* in its state; the tool takes the lock as today;
on return (or at the deadline) bbgsd reopens. This is the charter's **daemon mode vs ad-hoc mode** applied per radio
rather than per host. A radio that is released is out of the placer and its arms go stale in the core — visibly.

What bbgsd does **not** do: arm or release any SDP pin (the core owns them; the `adcsweep` lesson — a liveness test
that re-armed the comb — is exactly the class this prevents), or steer anything.

## 5 · Health, because every failure in this project has been silent

bbgsd exposes per radio: open/closed, held/released, last capture age, wedge count, reopen count, ADC peak/RMS of the
last capture, and the realised tune/rate read back from the device. A wedge is handled the way `rtldirect` learned:
cancel **off** the callback thread with a hard deadline, then close and reopen; **open-once-retune** is the normal mode
(proven 268 opens / 0 wedges, then run10's 383 cycles / 0 reopens). The core's heartbeat includes bbgsd's age; bbgsd's
includes the core's. A decoder that stops consuming shows as a subscriber with a growing backlog, which bbgsd reports.

## 6 · The watermark proof is an observer, not a special case

`require_signals`' detectors (comb grid with carriers notched and a median score; PPS parity) become a decoder that
subscribes to every capture on a watermark-carrying leg and publishes **`watermark_present` per radio** to the core as
an integrity observation. RULE 1's "prove it from the RF" then runs continuously instead of once at setup, loss is
**detected** rather than silently repaired (RULE 2's prohibition on periodic re-arming stands), and the state is on the
monitor beside the EXTINT age.

## 7 · MadHat first, and what "same footing as NewHat" means mechanically

MadHat today: `ts2phc` disciplines the PHC from the lab GNSSDO+ PPS on **SDP2** (EXTTS ch0). NewHat: `tm2servo`
disciplines from its own u-blox over **TIM-TM2** (the receiver timestamps the PHC's SDP0 pulse on EXTINT). Same footing
= **bbgld-core disciplines MadHat's PHC from MadHat's own u-blox over TIM-TM2**, exactly as NewHat, and `ts2phc`
retires there. The lab PPS on SDP2 does not go away: it becomes an **EXTTS arm** — a second GNSS realisation
(different receiver, antenna and oscillator) measured continuously against the PHC. It is not independent of a
local spoof (both are GNSS), but it is the continuous receiver-fault cross-check only MadHat can offer, and it is the
natural first non-EXTINT arm to add.

Sequence on MadHat: (1) `bbgld-core` absorbs `bbg-startup.py`'s job (verify time source → step once → establish pins →
discipline) and replaces `ts2phc`; SDP2 becomes an arm — **change notice**, the lab PPS stops being a discipline source.
(2) chrony with the PHC refclock (bring-up), later the SOCK feed. (3) `bbgsd` takes the radios. (4) first observers:
chrony peers, watermark proof, ATSC pilot. Then the same on NewHat, where `tm2servo` and `servosup.sh` retire.

## Confidence

The three-process shape, files-as-interface and systemd-as-manager are **proposals**; the retention arithmetic,
the open-once and wedge handling, the coprime-period and cadence-fold hazards, and the operating-point sidecar
contents are **measured lessons** from this project's record. `bbgsd` as a name is Bob's to confirm.
