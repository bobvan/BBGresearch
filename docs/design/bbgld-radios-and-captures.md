# bbgld's radios and captures: one owner per radio, captures as files, decoders as subscribers

> **Renamed 2026-10-04 (Bob).** This page was written as the design of a separate SDR daemon, *bbgsd*. Bob merged it into
> **`bbgld`** on the principle that the dividing line is *who holds state*: the PHC, the KF, the radios' operating points,
> the spool and the schedule are all low-churn and belong to ONE daemon; the decoders hold nothing, churn daily, and are
> **`bbgad@<arm>`** (arm daemons). Below, read "bbgsd" as *bbgld's radio side*. The one structural change the merge made:
> bbgld runs **one worker SUBPROCESS per radio** (keyed by the registry's `resource=` string, so a USB dongle, the X310 over
> Ethernet or a Cloud-IQ over UDP are all the same thing to the naming). Workers are not daemons — no unit, no name, no
> glossary entry — they are how bbgld survives its hardware: a wedge, a 100 % spin, a USB drop or an undervoltage event
> kills or hangs a worker; bbgld logs it, marks the radio faulted on the UI, restarts it with backoff, and the PHC loop
> never sees it. Radios are thereby isolated from each other too, and every open is counted (an open is a 1-in-4,288
> wedge roll). The merged design, the UI panels and the executive are in `bbgld-process-architecture.md` §5–§8.

**Proposed by the lead for Bob, 2026-10-03**, from his requirements of the same day: long-running `bbgld-core` daemons
at startup on MadHat then NewHat; MadHat off the lab 1 PPS so both hosts stand on the same footing; keep the spectrum
captures the signals research depends on; let two or more decoders use one capture; and **tee** raw captures off
"production" observations for research or anything else. (The name *bbgsd* was proposed here and retired by the merge above.)
Status: design. Nothing built. Companion to `bbgld-process-architecture.md` (the core/observer split).

## 1 · The shape: three kinds of long-running process on a BBG clock, each with one job

| process | owns | writes | reads |
|---|---|---|---|
| **bbgld** (PHC side) | the **PHC** and its **pins** (establish at startup, detect loss, never re-arm mid-campaign); the **KF**; the priced observation queue | PHC frequency; the chrony SOCK feed (production); the heartbeat | observations from observers; EXTINT/TIM-TM2 from the host's own GNSS receiver |
| **bbgld** (radio side; one worker subprocess per radio) | every **radio** on the host (holds its `radiolock` for the daemon's life, opens once, retunes); radio **state** (tune, gain, rate, branch, serial, crystal) | **captures as files** with a full operating-point sidecar; the spool and its retention | the core's queue; research schedules; a release request from an ad-hoc tool |
| **bbgad@<arm>** (one process per decoder family) | nothing | observations to the core over its socket | captures from bbgsd's spool, by subscription |

`chronyd` is the fourth, owning CLOCK_REALTIME. `systemd` is the process manager for all of them — no hand-rolled
supervisor (the `servosup.sh` lessons): `bbgld.service`, `chrony.service`, and a **templated
`bbgad@<arm>.service`** per decoder, so *"unload the old decoder, start the new one"* is
`systemctl restart bbgad@atsc1-pilot` with journald holding its log and the core never noticing beyond a logged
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

## 8 · Survey's review, 2026-10-03 — five requirements from this week's measurements, one upgrade, one bench question

**R1 — A CONTINUOUS STREAM, CAPTURES CUT FROM IT, AND THE ABSOLUTE SAMPLE INDEX IN THE SIDECAR (proposed; the largest
lever the first draft missed).** Today `rtldirect.capture()` resets the buffer per capture, so a sample count cannot
carry an epoch from one tune to the next — which is why FoB1's UHF captures have only a host-time epoch (no comb in
band, run9 §3d) while FoB0's carry the comb's. If bbgsd keeps the USB stream **running across retunes** (librtlsdr
retunes under `read_async`; the PLL-settle samples are garbage but the *count* is continuous) and the sidecar carries
each capture's **absolute first-sample index since stream open**, then a tuner-mode capture with no watermark in band
**inherits the epoch of the last watermark-carrying capture in the same stream**, propagated by sample count at
`f_s·(1+ε_scale)`. Budget from GLOSSARY numbers: ε_scale from one HF harmonic-fit slope is ~1 ppb → 60 ns per minute
of propagation; even an uncorrected 0.1 ppm crystal is 6 µs/min, inside the 15.6 µs comb half-cell. That dissolves
"the watermark must be present in every band we timestamp" into "**present somewhere in the cycle**" — the UHF-comb
and antenna-leg-pad problem, for timing purposes. Requirements: a per-open `stream_epoch` record, a monotonic sample
index per capture, and the **retune glitch window recorded so it is excluded, not averaged**.

**R1 MEASURED (Survey, 2026-10-03, run10 raw, FoB0 BBG1 — comb in band at both HF 5 MHz and ch22 in the same cycle, so
`comb_scale.py` gives ε_scale at both from the SAME comb, pilot notched; 7 raw cycles, 104–108 s between the two
tunes, 56–58 lines per fit, residuals 0.006–0.05 Hz):**

| cycle | ε_HF5 (ppb) | ε_ch22 (ppb) | UHF − HF |
|---|---|---|---|
| 0 (40 s after a cold open) | 1038.5 | 1214.5 | **+175.9** |
| 20 | 1236.6 | 1245.1 | +8.5 |
| 40 | 1201.3 | 1213.4 | +12.1 |
| 60 | 1178.5 | 1200.4 | +21.9 |
| 80 | 1190.8 | 1166.4 | −24.4 |
| 100 | 1238.4 | 1253.3 | +14.9 |
| 120 | 1224.4 | 1240.3 | +15.9 |

**Warm: median +15 ppb, sd ~16 ppb over ~105 s → propagating an HF-derived epoch to the UHF tune with the HF slope costs
~1.6 µs worst case, inside the 15.6 µs half-cell by 10×. R1 PASSES for a warm dongle.** Where the UHF comb is also in
band its own slope makes the residual the fit's ~1 ppb. The sign is consistently positive — a small real frequency
dependence of the apparent scale, or a systematic of the UHF fit at 16 dB contrast; **a constant to calibrate, not
noise.** **Cold: +176 ppb at 40 s after the open → 18 µs over the gap, OUTSIDE the half-cell.** So a per-open
`stream_epoch` record is **not optional**, and during warm-up the daemon must refresh the epoch more often or exclude
the window. **Warm-up duration is the next number:** run10 bounds it only at "< 80 min" (one cold open per dongle); a
dedicated open with HF comb captures every 30 s for the first 10 minutes answers it on any idle dongle. Budget context:
the crystal sat at +1.18–1.25 ppm all night after cycle 0 (+1.04 cold), ~60 ppb peak-to-peak over 8 h — an uncorrected
crystal is 1.2 ppm = **72 µs/min**, so the correction IS the comb slope, every cycle, never a constant. Record: run10
page's last section on `docs/run6`.

**WARM-UP MEASURED (Survey, 2026-10-04 00:12–00:23Z, NewHat BBG0, powered-idle 12 h then one open; 8 s HF captures
back-to-back, `comb_scale` slope on each, 55 captures / 599 s, 49–55 lines, residuals ≤ 0.005 Hz; only `rtl-BBG0`
locked, no pin touched, servo untouched):** ε_scale **−212 → −76 ppb over ten minutes, +136 ppb, NOT settled**.
Exponential fit τ ≈ 540 s toward −28 ppb (residual sd 10 ppb), but the run is barely longer than τ — read τ as
"5–10 min". Local drift ~40 ppb/min in the first minute, ~20 at 1–3 min, ~10 at 5 min, with **±20 ppb excursions
between captures 11 s apart** superimposed throughout (above the 2–3 ppb fit precision; the attic's air — consistent
with the i210's kicks, not shown to be the same cause). BBG1 at FoB0 on run10's cycle 0, freshly plugged that evening,
did ~100 ppb/min: **"cold" has degrees; the budget takes the larger.** Over a 105 s HF→UHF gap: 100 ppb/min → 17 µs
(outside the half-cell; that is run10 cycle 0), 40 → 7 µs, ~7 min in → 1.8 µs, warm → 1.6 µs.

**Rules for bbgsd, from the measurement:** (1) refresh the stream epoch **at least every 60 s for the first ~15 min after
a stream opens** (100 ppb/min × 60 s = 6 µs, inside with margin), then per cycle; the per-open `stream_epoch` record is
mandatory because the daemon must know when it opened. (2) **Better: measure ε_scale on every watermark-carrying capture
— it is free, the comb is in them — and propagate with the MEASURED rate.** (3) At FoB1 the ±20 ppb excursions floor an
uncorrected 105 s carry at ~2 µs regardless of warm-up. **Limits, stated:** one dongle, one environment, one open, ten
minutes; τ and asymptote extrapolated; excursions not separated from the air. A 30-min repeat on both FoB1 dongles plus
one lab dongle would settle both. Record: `2026-10-04-dongle-crystal-warmup-under-streaming.md`, tool
`tools/warmup_eps.py` (docs/run6).

**R2 — Schedule items need an ABSOLUTE UTC START GRID, not only a cadence.** Measured on run10: "the same cycle" put
ch22 at 04:52:06Z (MadHat), 04:52:25Z (NESDR1) and 04:53:23Z (BBG0) — **77 s apart within one host**, because per-tune
durations vary (gain attempts) and sequences drift. Logging actual start times is necessary (it made the 240 s fold
possible) and not sufficient: transmitter-vs-path wander correlation needs the same tune in the **same second** at
both sites. An item must be able to say *"start at :00 of each 4-minute boundary"* and the placer must honour it across
hosts; within-host alignment of two dongles comes free with the same rule.

**R3 — Retention is per item AND per tune, and keep-every-cycle is the cost driver.** 180 GB/day is right for
"everything"; the **measured** cost of run10's actual policy (raw 1-in-20 plus five keep-tagged tunes every cycle, 2 s
captures) was **1.05 GB/h per dongle, 0.63 of it the five keep tunes**, not the 1-in-20. NewHat would have filled
before 12:00Z at 13 GB free; run7 was verified off the card at 05:37Z to make room. So `keep_every_k` **per tune
within an item**, not a boolean; the policy page carries measured GB/h per setting; and the **spool → card → off-host
path with checksums on both sides before deletion is bbgsd's job**, not a hand rsync — run7's verification file sat at
0 bytes for two days until redone. That failure mode belongs to the daemon.

**R4 — Gain policy and the two ADC statistics.** bbgsd owns gain, so it owns the hazard run9 §3d measured: nightscan's
AGC floor stopped at 15.7 dB by policy where the R820T goes to 0.0, and FoB1's strongest UHF captures were taken
**railed** (`adc_peak` 1.00) — levels compressed, though a PN code did not care. Requirements: the gain floor is a
per-item policy that **reaches 0.0 dB**; every sidecar carries **`adc_peak` AND `adc_rms`** (peak answers "did it
clip", rms answers "what is the level" — the record holds a false 2.86 dB compression from using peak for a level);
and the **DC-tuned clip check is its own schedule item**, because a clip gate at the measurement tune is blind to a
low-frequency overload.

**R5 — The watermark observer must know where the watermark is SUPPOSED to be.** `watermark_present` per radio stands,
with two constraints from the detectors it reuses: `pps_parity_db` needs **≥ 5 s** of samples (`PPS_SPLIT_MIN_SECS`; a
0.5 s proof capture failed), so the proof item is ≥ 5 s; and "absent" must split into **"not injected in this band on
this leg"** (FoB1 UHF, legitimately, by the level budget) and **"lost"** — which needs the chain record (leg, pad,
expected level per band) as the observer's expectation. Without it FoB1's UHF reads as a loss every capture and the one
real loss (an igb reset, a step) is noise among false ones. Same family as *a dead constant is exactly what an unwired
pin looks like*.

**Upgrade (under-promised in §5):** Caleb closed the open-once experiment at **5,721:1** for a per-open hazard of
~1/4,288 per open. A daemon that opens **once per boot** therefore has a wedge expectation near zero — a stronger
statement for this design than "383 cycles / 0 reopens".

**Sidecar additions:** the realised DDC frequency derived from the **read** crystal (`rtlsdr_get_xtal_freq`; a 28.0 MHz
board's grid differs by 3.8 Hz — GLOSSARY *DDC*), and the **schedule item id**, so a capture traces to the policy that
took it.

**Bench question for Bob (not software):** §7's "discipline MadHat from its own u-blox over TIM-TM2 exactly as NewHat"
needs the u-blox's **EXTINT wired to the PHC's SDP0 pulse** on MadHat. Evidence that it is: the lead's `bbgld.py` EXTINT
arm on MadHat received TIM-TM2 rising edges with a phase of ~64 ns against the ts2phc-disciplined PHC until 09-28
(the served state), which it could not have done with EXTINT unwired. Evidence is not a photo of the cable; Bob
confirms at the bench before step (1) of §7.

## 9 · Caleb's review, 2026-10-03 — the request interface is the primary path; release is the exception

**The release flow fits how calibration works today and is the wrong primary path, by this page's own logic.** Once
every capture is a file with a full operating-point sidecar, most calibration work — terminated baselines, liveness
sweeps, comb proofs, the matched-filter group-delay measurement, the harmonic fit — is **captures plus analysis**, i.e.
a *consumer* of files, not a holder of the device. What it needs that a passive subscriber cannot get is control of the
**operating point**: gain, rate, branch, direct-vs-tuner, a tune list. So bbgsd serves a **capture REQUEST**: *"N seconds
at tune/rate/gain/branch, lock held by you, file + sidecar back"*, on its one open handle. `birdies` and `adcsweep`
become bbgsd clients; the device is opened **once per boot**, which is what the wedge experiment asks for (a release is
an open, 1-in-4,288 per open); and **release is reserved for what genuinely needs the raw device** — EEPROM writes
(`rtl_eeprom -s`), driver-level experiments, tools not yet ported. §4 stands, demoted from the normal road to the
exception.

Four requirements, each from something that bit this week:

1. **A release is LOUD.** An explicit `{"released": "rtl-X", "until": T, "by": …}` event in the stream, and the matching
   `reopened` — never silence. Silence is the `ts2phc-silent-failure` family.
2. **The sidecar cannot know what is on the connector, so it must name the record that does.** `birdies` now records
   `--input` because the 09-26 NESDR1 baseline was of an unwired pin, and tonight's load was "assumed" once and "stated"
   once. bbgsd stamps every capture with the **id of the current bench-state record** (per-leg antenna / load / pad,
   from the change-notice protocol), so *name the configuration inside the claim* becomes mechanical, not remembered.
3. **Beside `adj` at capture time, carry the receiver's latest harmonic-fit slope (`ε_d`)** — it is what the `f_sb`
   prediction and the comb mask need, and it ages.
4. **A comb-observer input, measured tonight on both new dongles: 28.8 MHz = 900 × 32 kHz, so every crystal harmonic
   sits EXACTLY on the comb grid.** 518.400 MHz is n = 16,200, at +47 to +56 dB over the floor on NANO1, 90 kHz from
   the ch22 pilot. At UHF that *is* a comb line to the harmonic fit unless **n ≡ 0 (mod 900) is excluded by
   construction**. (`2026-10-04-nano1-nesdr-nano3-terminated-baseline-and-two-dongle-control.md`.)

**"bbgsd never arms a pin": agreed without reservation**; `establish()` belongs to bbgld-core alone.

**On the MadHat intent (§7), a consequence in the good direction:** CLAUDE.md's standing sentence that comb-versus-GPS
comparisons are *common-mode and say nothing about the GNSSDO+'s absolute quality* becomes **false** once MadHat is
disciplined from its own u-blox with the GNSSDO+ PPS as a measured EXTTS arm — comb-vs-GNSSDO becomes a comparison of
**two independent GNSS realisations**, which is the second reference the claim register's traceability review said we
lacked. That sentence changes when the move lands, with the verified notice, not before.

## 10 · Implemented 2026-10-04 (first version) — and what is not yet

**In `tools/bbgld.py`, `tools/bbgld_radio.py`, `tools/bbgldctl.py`, selftests A–M green, smoke-run with fake radios:**
one worker subprocess per radio (`bbgld_radio.py`, JSON lines over its pipe; takes the `radiolock` for its life;
rtldirect open-once-retune, one handle at a time, reopen on a dead capture, gain step-down on clip with a floor that
reaches 0.0 dB; lossless uint8 IQ + a sidecar with the full operating point incl. `adc_peak` AND `adc_rms`, pins, the
PHC adj and the bench-state id handed down by bbgld, `stream_open_t`, opens/reopens); a watchdog that restarts a dead
worker with backoff and retries an absent radio every 60 s; **schedule items** (JSON, re-read on change) with priority,
class, period on a **UTC grid** (R2), `keep_every_k` per item (R3), duty budget per hour, explicit tunes or nightscan's
`--tunes` spec or **`nightscan_plan` imported through `nightscan.plan()` itself** so Survey's plans port unchanged;
a **per-board capability rule** (explicit `direct` must be the wired branch; HF on an unwired board only if the registry
says `hf_tuner`, which is now set for BBG3 — the V4-architecture clone — and not for the Nano 3); the **request
interface** (`bbgldctl request <radio> --tunes …`: a one-shot item at top priority, results back to the requester);
**release/reopen** (`bbgldctl release <radio> --for S --who X`: worker closed, lock dropped, loud event; placer skips the
radio; reopen at the deadline or on demand); retention (non-keep raw expires after a TTL, sidecars always stay);
**time accounting** by class per radio over the last hour; capture-ready events to subscribers; panels for radios,
schedule and accounting on the page. bbgld manages only the radios named with `--radios`; with none it is observe-only
and ad-hoc tools hold the locks exactly as before — which is how tonight's run11 and tomorrow's daemon coexist.

**Not yet:** R1's continuous stream with an absolute sample index (`rtldirect` resets the buffer per capture; the
sidecar says so and records `stream_open_t`); the checksummed spool→card→off-host path (R3's second half); the DC-tuned
clip check as its own item (R4); the watermark observer's per-leg expectation (R5); the X310/Cloud-IQ worker kinds
(the worker is RTL-only); systemd units. Observed in the smoke run and worth watching on hardware: under an unrealistic
~12 fake captures/s the EXTINT thread once stalled > 10 s and the executive went HOLDOVER → RECOVER → STEADY as designed.

## 11 · R1 implemented narrowly, and two measurements from it (lead, 2026-10-05, BBG3 on MadHat)

`capture_seq` runs ONE `read_async` session across retunes (small buffers bound in-flight samples to 64 ms; settle
counted in samples from the retune call; cancel off-callback with a deadline) and gives every segment its index since
session start; schedule items with `seq: true` run a whole cycle as one session. Measured with the HF comb (carrier-
dominant at 5 MHz) at both ends of HF → X → HF sessions, 4 s segments, 2.048 MS/s:

| session | round-trip epoch closure | in-segment control (no retune) |
|---|---|---|
| retune to the SAME 5 MHz and back | −2,022 ns | −12 ns |
| HF 5 → 7.5 → 5 MHz | −2,029 ns | −4 ns |
| HF 5 → ATSC ch24 → 5 MHz (×2) | −1,941 / −1,947 ns | +7 / 0 ns |

**Every `rtlsdr_set_center_freq` inside a session shifts the sample timeline by ~1.0 µs (~2 samples), deterministic to
~±5 ns** — even a retune to the same frequency; UHF round trips differ from HF ones by ~80 ns. The dongle's scale error
varied +48…+179 ppb across these sessions (warm-up after fresh opens) without moving the closure. Samples are not lost
(a lost buffer would be 16 ms); the likely cause is the RTL2832 resampler/decimator re-initialising on reprogramming. For
a timing arm the shift is a constant per retune pattern and goes into the bias; a closure that drifts from its learned
constant is a health failure (bbgad@pn511 checks it each session).

**Conventions, pinned two ways:** real-data closure leaves a mirror pair; a synthetic comb with a known delay breaks the
tie — the odd-harmonic phase estimator returns τ = +delay (mod T/2 = 15.625 µs), and the dongle's true sample rate is
`fs·(1 − ε)` with ε = harmonic-fit slope − 1 (a fast sample clock makes RF lines appear LOW; the GLOSSARY ε_scale row
warns about exactly this sign).

**First use, and an open question:** `src/bbg/bbgad_pn511.py` builds the ATSC field-sync arm on these sessions (epoch from
the HF comb, field arrivals in the ATSC segment against an EXACT global field grid T = 313·832/RS, cross-session unwrap of
the station-train phase mod 15.625 µs). On BBG3 with the TV antenna it detected **no field sync** on ch19/24/33/34 (best
6.0–8.1σ at UHF gain 43.9; 8-VSB plateau only +0.4…+2.5 dB above the out-of-channel floor, pilot visible at +25 dB) —
against 14–17σ on NANO1 with the same antenna in run11. Whether BBG3 is weak at UHF or the chain is at fault is asked of
Survey's run12b data; the arm is NOT deployed until a receiver on MadHat detects field sync.

## 12 · Step 1: bbgld owns every radio and may take any of them back (Bob, 2026-10-12)

**Decision (Bob).** Step 0's loosely coordinated scheduling (radiolock, release-on-request) suited confirming the
foundational requirements. In Step 1 the clocks run time transfer continuously, so on a **production BBG clock bbgld owns
every radio and has preemptive authority**: when it lends a radio for low-priority work and then needs it, because GNSS is
lost, it takes it back at once. Non-preemptible tools may still run on hosts that are not production clocks, never on one
that is.

**Mechanism (implemented on `feature/bbgld-preemption`; selftest N fires every branch).**
- **Low-priority work is allowed only in `lease_modes`** (policy, default `LOCKED`, `CALIBRATING`). Low priority means
  schedule items of `preempt_classes` (default `survey`, `research`, `calibration`) and every lease.
- **On leaving those modes, running low-priority items are stopped.** A per-tune item stops after the capture in flight; a
  session (`seq`) or a capture over 2 s is cut by restarting the worker. A preempted cycle does not count as done, and the
  placer does not re-place such items until the mode allows them again. Arm items are untouched.
- **A release is a lease.** `bbgldctl lease <radio> --for S --who X -- <command>` releases the radio, runs the command in
  its own process group, registers its pid, and reopens the radio when it exits. bbgld **revokes** a lease at its deadline
  or the moment the mode leaves `lease_modes`. It sends SIGTERM to the lessee's group and to whichever pid holds the
  radiolock, sends SIGKILL after `revoke_grace_s` (default 3 s), and reopens the worker once the lock is free.
  `bbgldctl revoke <radio>` does the same by hand.
- **A non-preemptible lease is refused while policy `production` is true** (the default). A host that is not a BBG clock
  sets it false.
- **All of it is LOUD:** `revoked` and `preempted` events, with the pids and the reason.
- **Measured in the selftest (fake workers, real flock, real signals):**
  - a lessee that obeys SIGTERM is gone and the radio reopened 0.10 s after LOCKED→HOLDOVER;
  - one that ignores SIGTERM is SIGKILLed and the radio reopened at 1.11 s with a 1 s grace;
  - a running survey item is stopped 0.02 s after the transition, while an arm item keeps being placed.
- **Two bugs the selftest found on its first run:**
  - an exited-but-unreaped lessee (a zombie) still answers `kill(pid, 0)`, so it read as alive and drew a needless SIGKILL;
  - a closed worker's late `ready` line, arriving after a release, flipped the lent radio back to `ready`. In production
    the placer would then have reopened a radio a lessee held.

**Caleb's review, same day, fixed before merge:**
- **A lease has an id.** `release` returns `lease_id`. `lessee` and `reopen` must carry it, and are refused on a mismatch,
  so a late reopen from an earlier lessee cannot land on a later lease.
- **A returned lease goes through the revoke path.** It reopens only when nothing in the lessee's group is alive and the
  flock is free. A reopen during a revoke is a no-op. Before this, a group leader exiting while its reader still held the
  flock would have reopened the worker into a RadioBusy fault loop, and never SIGKILLed a child that ignores SIGTERM.
- **A lease on a production clock needs a pid,** `--pid` or `bbgldctl lease`; a wrapper lease must register within
  `lessee_register_s` (10 s) or is revoked. The radiolock record can name a `--hold-for` wrapper rather than the process
  holding the USB device, so the record alone is not enough.
- **Holders are found by their open fds,** every pid with the lock file open while the flock is held, never by the record:
  the record can name a dead, recycled or unrelated pid, and a forked child inherits the flock.
- **Selftest N** adds four constructed cases: a record naming a bystander (it is untouched and the real holder is killed);
  a leader that exits while its child holds the lock and ignores SIGTERM (the returned lease waits, the child is SIGKILLed,
  the radio reopens at 1.09 s); stale-id refusal; and an unregistered wrapper revoked.
- **Selftest M2** runs `bbgldctl lease` end to end over the socket: revoked on LOCKED→HOLDOVER, the wrapper exits 143, its
  late reopen is a no-op, and the radio is back in 0.06 s. **M2 found that `bbgldctl lease` could never have parsed its own
  `--for`** (an argparse REMAINDER swallowed it), so the command never worked until this fix.
- **Still to prove on real dongles before Step 1 relies on it (Caleb):** a worker terminated mid-seq-session, and a lessee
  SIGKILLed mid-stream, each followed by a reopen of the same dongle that returns real samples, n ≥ 5 each, on MadHat
  BBG2. The wedge history (`rtldirect-capture-runaway`, the zero-sample wedge) is why. Revoke latency figures here run from
  the mode transition; the full path from GNSS loss adds `holdover_after_s` and one tick, measured on an observe-only window.

**What a lessee must accept:** it can be killed at any moment and must leave usable output when it is. contobs does: its
outputs are line-flushed, and its reader subprocess is in the same group.

**Not yet:** the time from losing GNSS to the executive entering HOLDOVER (`holdover_after_s`) adds to the revoke time, and
only an outage window (`bbgldctl gnss observe-only`, as `ttcampaign` uses) measures the whole path on a live clock.
Continuous observation as bbgld's own production radio, rather than a lease, is the larger change and is Bob's decision
(`continuous-observation.md`, *Architecture*).

### 12a · Caleb's bench test, 2026-10-12 15:40–15:45Z (MadHat rtl-BBG2, deployed cec5e87) — and the fix it forced

**Measured (Caleb, log MadHat `~/preempttest/log-20261012T154038Z.txt`), n = 5 per path, all 15 recovered with real
samples, no wedge, no bbgld capture overlapping a lease:** a lessee that obeys SIGTERM exits rc 143 in 0.06–0.3 s; one that
ignores it is SIGKILLed after the 3 s grace, rc 137 in 3.4–5.6 s; a cut request is told PREEMPTED (rc 4) in 0.05–3.6 s.

**Two defects, both in `preempt_run`, both fixed on `bugfix/preempt-long-capture`:**
1. **A long capture was not cut.** The in-flight duration was sized from the ITEM's default `nsamp` (1 Mi, 0.5 s), but a
   request's tune carries its own (8 Mi, 4.1 s), so the cut took the finish-in-flight branch: the worker was never
   restarted and a full 8 Mi file landed ~4 s after the preempt. Now sized from the tune in flight. (Caleb's other
   hypothesis, that `terminate()` cannot interrupt a worker blocked in the librtlsdr read, is **untested on hardware**:
   the fake worker is plain Python. The bench re-test decides it.)
2. **A preempted one-shot re-ran.** `_abandon` deferred it 5 s and left it queued, so each cut request captured again
   after the next lease, with its requester already told "no further captures". A preempted ctl REQUEST is now RETIRED; a worker
   fault still retries, and a `once` item declared in a host schedule file is DEFERRED, since nobody was told (Caleb's
   review; selftest M3b).

Also: a cut worker's late `capture` line is dropped rather than credited to the next run, and `bbgldctl request` prints
only its own item's captures (it had printed broadcast captures of other items: two of Caleb's RECOVER lines named
foreign files). Caleb's review also moved `schedule.reload()` inside the manager lock and locked `snapshot_schedule`
(a reader thread retiring a one-shot could race a reload: dict-changed-size, or a resurrected item), and drops EVERY line
from a non-current worker. Selftest **M3** (a 4 s tune cut: worker restarted, no capture, no file, item retired) and **M4** (request
output filtered) each FAIL with their half of the fix reverted.
