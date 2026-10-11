# F9T TIM-TM2: an occasional edge that reads +100 ms, only while TM2 is arriving ~1 s late

> ⚠ **AMENDED 2026-10-08 19:20Z, same day (lead).** The section *"The sign: TOW ~900 ms short"* below is
> **WITHDRAWN**. It compared stray latency against a **pooled** normal median, and TM2 latency on NewHat is
> **bimodal**: ~40 ms or ~1,040 ms per message, switching 544 times in the 10-07T16:36Z log. Compared against
> **their own neighbours**, the strays sit in the **late** regime and are **+100 ms (or 0 ms) relative to them**,
> not −900 ms. PePPAR's within-file +885 to +916 ms used the same pooled comparison, so it agreed with my error
> rather than confirming it. See *Amendment* at the end. The file name keeps the withdrawn reading, which is
> the record of it.

**2026-10-08 · lead (BBGresearch), with PePPAR-Fix (peppar-fix-30) · status: OPEN, the mechanism is unknown**

## The symptom (MEASURED)

NewHat's ZED-F9T timestamps the i210 SDP0 1 Hz PEROUT on EXTINT, and bbgld reads UBX-TIM-TM2. On some days a
sample reads phase = the normal phase **+ exactly 100.000000 ms**, to the nanosecond:

| UTC window | strays |
|---|---|
| 2026-10-06 07:01–15:42Z | 2,113 |
| 2026-10-07 | 0 (the day after a power cycle) |
| 2026-10-07 16:36Z → 2026-10-08 17:14Z log, clustered 09:26–15:16Z on 10-08 | 1,436 |
| 2026-10-08 17:14Z restart → 18:58Z | 0 of 6,277 |

Each stray **replaces** that second's normal sample. No normal sample falls within ±0.6 s of it, and edges/s stays ~1.0.
bbgld's EXTINT gate rejects every stray, so steering never used one.

## What the receiver says about the strays (MEASURED, 1,436 strays, NewHat log 2026-10-07T16:36Z)

`tm2servo.tm2_stream` decodes the raw payload. It drops `count == 0`, drops any message without `newRisingEdge`
(0x80), and its `ok` requires the time-valid bit (0x40), a GPS or UTC timeBase (1 or 2), and a sane accEst. **Every
stray had ok = 1**, and their accEst median was 13 ns against 14 ns for normal samples. So the receiver marks the stray
as a new, valid, traceable edge, and nothing in the fields we read sets it apart.

## The sign: TOW ~900 ms short, not +100 ms (MEASURED, both projects)

bbgld logs `tm2_latency_ms` = the host read time minus the edge instant computed from the message's own wnR/towMsR.

- On NewHat the median is **941 ms** for strays and **47 ms** for normal samples. Strays still arrive on the normal
  1 s cadence.
- So the stray's TOW places the edge at *(previous second + 100 ms)*. The PHC emits no edge there, so the TOW is
  **~900 ms too small**, and reads as +100 ms modulo 1 s.
- PePPAR-Fix ran the same comparison within each of their capture files: stray minus normal = **+916, +896 and
  +885 ms**, against our +894. That is on their own F9T hosts, with their reader.
- Their stray rate is **18 in 860,202 samples**. In one more capture every *normal* sample sits ~1 s late; it may be
  the same fault running continuously, and has not been examined.

**Consequence.** A 100 ms measurement grid (`CFG-RATE-MEAS = 100`) does not explain a 900 ms error directly; 900 ms is
nine steps of it. If 100 ms enters at all, it is as the residue of a −1 s error. The receiver's configured rates are
read below.

## Discriminating fields, logged from 2026-10-08 (deploy/2026-10-08c)

bbgld's dense EXTINT CSV now also carries `tm2_flags` (the raw byte), `tm2_count`, `tm2_wn` and `tm2_tow_ms`. These
are logged only; they are never a steering input. The next stray will show:

- **`count`:** if it steps by one across a stray, the receiver saw an ordinary edge and mislabeled its time. If it
  skips or repeats, the receiver thinks it emitted an extra edge, or re-reported one.
- **`mode` / `run` (bits 0 and 1):** whether the receiver briefly left its normal mode.
- **`towMsR` against its neighbors:** the exact size of the short.

A side note from PePPAR: their reader logged `flags = 0` on every one of 758,017 samples. pyubx2 exposes the
bitfield only as named attributes, so `getattr(msg, "flags", 0)` always returned the default (fixed at their
`e2c1e45`). Our reader never had that bug, because it unpacks the raw bytes.

## Amendment, 2026-10-08 19:20Z: the strays live in the LATE regime (MEASURED)

**Per-session TM2 latency on NewHat, median (p5–p95), from the dense EXTINT logs:**

| log | samples | median latency | p5–p95 |
|---|---|---|---|
| 10-07T12:15 | 519 | 36.9 ms | 34.7–46.1 ms |
| 10-07T12:24 | 6,471 | 1,037.5 ms | 36.1–1,047.0 ms |
| 10-07T14:12 | 6,061 | 42.9 ms | 38.3–1,043.9 ms |
| 10-07T15:54 | 2,471 | 1,039.1 ms | 1,035.3–1,048.4 ms |
| 10-07T16:36 | 86,892 | 47.2 ms | 31.2–1,045.5 ms |
| 10-08T17:14 | 6,776 | 1,037.0 ms | 38.3–1,046.7 ms |
| 10-08T19:07 (deploy c) | first 16 | 1,036.8 ms | — |

So each TIM-TM2 arrives either ~40 ms or ~1.04 s after its edge. This is the F9T "one-sample delay" already recorded
for NewHat, and it is **intermittent**: in the 10-07T16:36 log, 48,366 samples were on-time, 38,526 late, with 544
transitions between the two. The phase itself is right in both regimes. Only the delivery differs. bbgld's
0.4/0.08 gains are designed stable to 1.5 s latency for exactly this reason.

**Servo consequence (Caleb, DERIVED from the `pi_max_root` model).** In the PI loop's delay terms, the delay fraction
jumps between ≈ 0 and ≈ 0.96 of a sample hundreds of times a day.

| gains | worst root, on-time | worst root, late | verdict |
|---|---|---|---|
| former 0.704/0.256 | 0.54 | **1.04** | **unstable** for as long as each late stretch lasts |
| deployed 0.4/0.08 (both hosts since 10-07) | 0.75 | 0.78 | stable in both regimes |

So a gain set tuned for the on-time regime would fail silently for minutes at a time on this receiver. **Gains for an
F9T-fed bbgld must be stable at a full sample of delay**, not only at the latency seen at commissioning.

**Strays classified by the latency of their immediate neighbours** (1,436 strays, same log):

- **1,422 have late neighbours on both sides.** 8 come at an on→late transition and 6 at a late→on transition.
- **Stray latency minus the preceding sample's latency:** −100 ms (989 strays, counting the −90 and −110 bins) or
  0 ms (325 strays).
- In the −100 ms group, the stray's TOW is **100 ms later** than a late-regime message's TOW should be, read on
  cadence.
- In the 0 ms group, both TOW and read time moved together.

So the stray is a **late-regime phenomenon**: the late regime carries 44 % of samples and 99 % of strays. The −900 ms
was the late regime's ~1 s, minus 100 ms, measured against an on-time pooled median.

**What this changes:** the question is now *why the F9T sometimes delivers TM2 a second late, and why, when it does,
an edge is occasionally stamped 100 ms late*. The `count` column (deploy/2026-10-08c) is directly useful here. If
count continuity breaks at a regime switch, the receiver dropped or duplicated an edge as it switched. A count that
lags read time by one in the late regime would mean the receiver is reporting the previous edge.

**Receiver configuration (MEASURED 19:07Z, read-only UBX-CFG-VALGET of the RAM layer, bbgld stopped):**
`CFG-RATE-MEAS = 1000 ms`, `CFG-RATE-NAV = 1`, `CFG-RATE-TIMEREF = 0` (UTC). MON-VER reports ZED-F9T, `FWVER=TIM
2.20`, `PROTVER=29.20`. **A 100 ms measurement rate is therefore excluded** as the cause on this receiver.

## Reproduced on PePPAR-Fix's F9T (2026-10-08, peppar-fix-30, their data)

This is independent data: a different host (PiFace), receiver and reader, analyzed with the neighbour method above.

**Latency is bimodal there too.** Four captures:

| capture | on-time, < 500 ms | late, ≥ 500 ms |
|---|---|---|
| 1 | 4,056 samples, median 84 ms | 3,159 samples, median 1,086 ms |
| 2 | 5,764 samples, median 83 ms | 5,032 samples, median 1,080 ms |
| 3 | 7,029 samples, median 74 ms | 3,764 samples, median 1,097 ms |
| 4 | 5,034 samples, median 83 ms | 5,104 samples, median 1,078 ms |

So the two regimes are a **receiver-family property**, not a NewHat fault.

**Their 18 strays all sit in the late regime.** All 18 have late neighbours on both sides, with stray minus preceding
sample between −110 and −90 ms. Their earlier +885 to +916 ms was the same pooled-median artifact, and they have
withdrawn it (their `docs/tm2-latency-bimodality.md`, `5261c29`).

**Lesson, now made twice in one day by two agents:** *a pooled statistic of a bimodal population describes neither
mode.* Compare each event to its immediate neighbours, never to a summary. The raw phase, +100 ms, was right
throughout; both reinterpretations were wrong.

## `count` and the edge flags (2026-10-08 evening)

**MEASURED on NewHat, 11,598 TM2s from 19:07Z:**
- `count` steps by +1 or +2 per one-second edge, ~55/45, in both latency regimes.
- −→+ phase transitions are mostly +2 (1,275 vs 342); +→− transitions are mostly +1 (1,364 vs 259).
- `flags = 0xcd` on every sample. That is newRisingEdge **and newFallingEdge** both set, timeBase 1 (GPS), time valid.

**PePPAR-Fix (peppar-fix-30), on 770,282 deltas from PiFace's F9T:**
- `count` steps +1 in 99.2 % of cases, with no correlation to the phase sign.
- On↔late switching happens ~2.2/h, against our ~24/h.

Their EXTINT source is a **narrow** pulse (a TADD-2 Mini PPS). Ours is the i210 SDP0 PEROUT, which the driver forces to
**50 % duty**: the falling edge sits exactly mid-second.

**Their reading (INFERRED, not checked against the u-blox interface description, which neither project has cached):**
`count` counts both edges, and a message reports +2 when both are new since the last message. With a 50 % pulse,
whether both are new depends on where the message lands relative to the mid-second falling edge, which would also
produce the phase-sign correlation. So `count` is not a continuity check for our input.

**Open:** whether the 50 % duty also drives our ~11× higher regime-switching rate. The i210 cannot narrow its PEROUT
duty, so testing that needs a different EXTINT source on the same receiver.

## The strays recur with the new columns logging (MEASURED, NewHat, 2026-10-09)

**When:** 10:11:53–14:06:42Z, 1,169 strays, out of 51,828 samples since 00:00Z. By hour: 10Z 369, 11Z 173, 12Z 83,
13Z 487, 14Z 57. That is the same morning-to-afternoon UTC window as 10-06 (07–15Z) and 10-08 (09–15Z).

**Neighbours:** 1,163 have late-regime samples on both sides; 5 are at on→late and 1 at late→on.

**TOW:** `towMsR mod 1000 = 100` on **all 1,169**. Example: neighbours 468,728,999 / **468,730,100** / 468,731,000 ms,
with steps of +1101 and +900. The stray's millisecond-of-week is exactly 100 ms late, and the next sample returns to
normal.

**`count`:** it keeps advancing through a stray, so no edge is missing or repeated. But it advances **more than usual
into a stray**.

| `count` step into | +1 | +2 | +3 |
|---|---|---|---|
| a stray | 3 | 900 | 266 |
| a normal sample | 31,287 | 19,005 | 344 |

On this 50 %-duty input, `count` apparently counts both edges (see above). So "one more than usual" is consistent
with the receiver having seen one extra edge transition before emitting the stray. It does not prove it.

**`flags`:** 0xcd on every sample, strays included. Nothing in the message marks a stray.

## Hypothesis: the F9T's own 100 ms timepulse (PePPAR-Fix, 2026-10-09). Prediction registered before the test.

The ZED-F9T's TP1 pulse is **100 ms wide by factory default**. Neither lab writes `CFG-TP-*`. PePPAR met the same
100 ms on a different pin: their MadHat bring-up #10 saw the i226 timestamp both edges of the F9T PPS, in two clusters
100 ms apart.

**Proposed mechanism.** TP1's falling edge, 100 ms into the second, couples into EXTINT. The receiver counts that edge
(`count` steps +1 more than usual into a stray), timestamps it correctly, and its message replaces the real edge's.

**Wiring as checked from software, NewHat 2026-10-09:**
- i210 SDP2 (where TP1 would feed EXTTS) is unarmed, `0 0`;
- `bbgad@extts` and `ts2phc` are inactive.

So nothing consumes TP1 electrically. Whether a TP1 wire still runs beside the EXTINT wire is for Bob.

**Test.** A RAM-only VALSET of `CFG-TP-LEN_LOCK_TP1` from 100 ms to 10 ms; it reverts on power cycle. It needs bbgld
stopped for a few seconds, because bbgld owns the serial port.

**Prediction:**
- the strays move to **+10 ms**: the timepulse is the cause;
- they stay at **+100 ms**: the timepulse is exonerated.

**Not covered by the hypothesis:** the daily 07–15Z clustering, and the absence of strays on 10-07.

**Status:** awaiting Bob.

## Stray rate by UTC hour, by day, and by uptime (MEASURED, NewHat dense EXTINT logs, 10-05 21Z → 10-09 14Z)

PePPAR's three candidate drivers each predict a different pattern:
- **UTC-fixed** points at thermal or environmental causes;
- **drifting −4 min/day** (sidereal) points at satellite geometry;
- **tracking hours since boot** points at accumulating receiver state.

Strays per UTC hour; every other hour on every day was 0:

| UTC hour | 10-06 | 10-07 | 10-08 | 10-09 |
|---|---|---|---|---|
| 07 | 182 | 0 | 0 | 0 |
| 08 | 0 | 0 | 0 | 0 |
| 09 | 468 | 0 | 354 | 0 |
| 10 | 148 | 0 | 342 | 369 |
| 11 | 114 | 0 | 0 | 173 |
| 12 | 589 | 0 | 369 | 83 |
| 13 | 49 | 0 | 145 | 487 |
| 14 | 237 | 0 | 116 | 57 |
| 15 | 326 | 0 | 110 | (no data yet) |

**What the hourly table shows:**
- **A gate, not a rate.** No stray has ever been seen outside 07–15Z (02:00–10:00 CDT), on any day.
- **Inside the window, the late regime is required.** An hour with no late-regime samples has no strays: 10-08 11Z
  and 10-09 09Z were 0 % late and had 0 strays. Where the regime is late, 10–13 % of late samples are strays (10-08
  12Z 369 of ~3,490 late; 10-09 13Z 487 of 3,600).
- **The late regime itself is not the gate.** It occupies every hour of the day (10-08 03Z was 100 % late, 0 strays).

**Uptime.** NewHat booted 2026-10-07 01:55:36Z (`uptime -s`). Each day's window then sat at a different time since
boot:

| day | hours since boot during 07–15Z | strays |
|---|---|---|
| 10-07 | 5–13 h | none |
| 10-08 | 29–37 h | yes |
| 10-09 | 53–61 h | yes |

That fits PePPAR's accumulating-state category. With one boot, it is equally consistent with "10-07 just didn't".

**Not separable yet.** Three days cannot resolve a −4 min/day sidereal drift of the peak. That needs about a week,
read on the rate, not the window edges.

**The TP1 pulse-width test is not confounded by any of this.** It asks *where* the stray lands (+10 vs +100 ms), not
how many there are, so any day with strays answers it.

**Regime switches per hour do not explain the gate (MEASURED, same logs, 10-07 12Z → 10-09 14Z).**
- Switches come in **bursts**: hours with 29–101 switches alternate with hours of 0–3.
- The mean is about the same inside and outside the gate: **27.5/h inside 07–15Z (21 h) against 23.1/h outside
  (30 h)**.
- Strays do not follow switching. 10-09 13Z had **0 switches and 487 strays** (100 % late). Strays also sit inside
  late stretches, not at their edges (1,163 of 1,169 had late samples on both sides).

So transitions are exonerated. The picture is a **binary UTC gate** multiplying a **roughly constant conditional
probability**: 10–13 % of late-regime samples. The gate has no mechanism yet.

**Next discriminator (PePPAR):** reset mid-gate, while strays are occurring.
- If strays **stop at once** and stay away ~a day, the cause is accumulating state.
- If they **continue through the reset**, the cause is a time-of-day gate.

The reset must be an **F9T power cycle** for the receiver-state branch, not only a host reboot. On 10-07 Bob power-cycled
NewHat, and the receiver is USB-powered.

**Is the gate a scheduled job on the host? (PePPAR's hypothesis; checked 2026-10-09 ~14:40Z on NewHat. Answer: no.)**

- **No cron entries.** Neither user nor root has any, and `/etc/cron.d` holds only `e2scrub_all` and `ntpsec`.
- **No timer spans 07–15Z.** The timers are all short daily jobs: apt-daily-upgrade fired once at 11:55Z,
  man-db at ~16Z.
- **No power trouble:** `vcgencmd get_throttled` is `0x0` and `usb_max_current_enable` is 1, so TimeHat's brownout
  signature is absent.
- **Overnight SDR runs on NewHat's other dongle (BBG0) do not line up with the strays.** Survey's run13 ended 10-06
  ~12Z. No run at all on 10-07 or 10-08, yet 10-08 had strays 09–15Z. run14 ran 10-09 02:00–12:00Z, and strays
  continued after it ended (12Z 83, 13Z 487, 14Z 57).
- bbgld's pn511 runs 24 h a day, uniformly, so it cannot open an 8-hour gate.

A host schedule is therefore not the gate on this evidence.

**Registered prediction: a temperature threshold (PePPAR, 2026-10-09; WEAK, written down before any test).**

KDPA METAR, outdoor temperature inside 07–15Z each day (PePPAR's continuous log):

| day | min | mean | strays? |
|---|---|---|---|
| 10-06 | 8.3 °C | 10.3 °C | yes |
| 10-07 | 11.1 °C | 13.6 °C | **none** |
| 10-08 | 8.9 °C | 12.1 °C | yes |
| 10-09 | 9.4 °C | 11.9 °C | yes |

Every stray day reaches ≤ 9.4 °C, and the one stray-free day never goes below 11.1 °C. That is four days, three
against one: a 1-in-4 chance coincidence with a mechanism attached, **not a finding**.

PePPAR also withdrew one of their own arguments. "A hard-edged gate with no envelope must be a schedule" was wrong: a
smooth driver crossing a threshold gives exactly that shape.

**Predictions that would discriminate:**
- A night that stays above ~11 °C gives **no strays at any hour**.
- A cold snap **widens the gate**.
- A cold evening outside 07–15Z gives **strays outside the gate**. That has never been seen, so one occurrence would be
  strong evidence; a cold evening with none would kill the hypothesis.

**The physical route is unknown.** Outdoor temperature reaches the receiver through the antenna/LNA, through a room or
attic that tracks outdoors, or through supply margin.

**Update, same day (PePPAR, from the hourly KDPA table).**

**The instantaneous-threshold form is DEAD.**
- 10-09 13Z produced 487 strays at 13.3 °C, while 10-07 12Z produced none at 11.1 °C.
- Strays also occurred at 13.9 to 16.7 °C (10-06 15Z, 10-08 14–15Z, 10-09 12–14Z).

**Only a latching form survives:** "once the day has been below ~10 °C, strays occur for the rest of the window".
- It needs a mechanism with memory, such as condensation or thermal mass.
- It is still 1 in 4.

**Perfect confound in these four days.** The daily temperature minimum falls inside 07–15Z every day. Outside the
gate the temperature never went below 10.6 °C. So "cold" and "in the gate" cannot be separated from this data.

**The only discriminating case is a cold hour outside the gate:** an evening cold front taking the temperature below
~10 °C at around 20–23Z.

**The covariate is on TimeHat:** `~/met/kdpa.csv` (report_ts, temp_C, dewp_C), fetched every 5 min since
2026-05-04. Dewpoint is logged too, in case the route is moisture on an outdoor connector rather than temperature.

**TP1 pulse-width test: WRITTEN 2026-10-09 15:06Z (Bob: "go ahead with the timepulse write").**

- **Method:** bbgld was stopped 15:06:18–15:06:25Z. `f9ttp.py` (scratchpad) used UBX-CFG-VALGET and then a RAM-layer
  VALSET, and got ACK-ACK for 0x06 0x8A.
- **Before the write:** PERIOD_TP1 = PERIOD_LOCK_TP1 = 1,000,000 µs; **LEN_TP1 = 0** (no pulse while unlocked);
  **LEN_LOCK_TP1 = 100,000 µs** (the factory 100 ms, confirmed); PULSE_LENGTH_DEF = 1 (length); TP1_ENA = 1.
- **After the write:** LEN_TP1 = LEN_LOCK_TP1 = **10,000 µs**.
- **Persistence:** RAM layer only. The setting reverts on a receiver reset or power cycle, so a reset test must come
  after this read-out, or re-apply the write.

**What is verified:** the receiver's configuration only. TP1's electrical pulse is not measured: nothing on NewHat
timestamps it, since SDP2 is unarmed.

**Read-out:** the next in-gate strays, from 07Z on 10-10.
- strays at **+10 ms**: the timepulse is the cause;
- strays at **+100 ms**: the timepulse is exonerated.

**Physical setting (Bob):** NewHat, its F9T and the antenna all sit on one 8½″ × 11″ board in a garage attic at
FoB1 (photo `docs/images/2026-10-02-newhat-fob1-clock.jpeg`). An attic tracks outdoor temperature closely, which
gives the latching-temperature hypothesis a route through the whole assembly, not only the antenna.

**Registered before the read-out (PePPAR's additions):**

**There is a third outcome: NO strays at all is VOID, not a confirmation.** The latching-thermal hypothesis predicts
exactly that on a morning that stays above ~10 °C. So 10-10's read-out is taken **together with the in-gate KDPA
minimum** (from TimeHat `~/met/kdpa.csv`).

| in-gate strays | in-gate minimum ≤ ~10 °C | in-gate minimum > ~10 °C |
|---|---|---|
| none | void for the timepulse; counts against the thermal hypothesis | void for the timepulse; a thermal prediction met |
| at +10 ms | timepulse confirmed | timepulse confirmed, thermal weakened |
| at +100 ms | timepulse exonerated | timepulse exonerated, thermal weakened |

**The write changed two variables.** LEN_TP1, the pulse while unlocked, went from 0 (no pulse) to 10 ms. A receiver
that keeps its lock never exercises it. If the F9T drops lock in the window, though, a pulse now exists where there was
none, so read any surprise from such a period with that in mind.

**For the later reset test:** the flavor of reset is a variable.
- What a reset clears (ephemeris, and whether the RAM-layer config survives) is checked by VALGET after the reset,
  **not assumed**.
- A reacquisition transient follows any reset. The stray count starts only once the fix, and the
  on-time/late mix, look normal again. Register that exclusion before the read-out.

**Reset-test design (agreed with PePPAR, 2026-10-09).**

`UBX-CFG-RST` has two separate settings:
- `navBbrMask` chooses which *navigation* data to clear: ephemeris, almanac, health, Klobuchar, position, clock drift
  (`clkd`), oscillator (`osc`), UTC, RTC, AssistNow;
- `resetMode` chooses the kind of reset.

**Configuration is not in `navBbrMask`.** A reset reloads the RAM layer from BBR, then flash, then defaults, so a
RAM-only VALSET is lost whatever is cleared.

**Plan, after the TP1 read-out:**
1. Hot start (`navBbrMask = 0`), mid-gate, while strays are occurring.
2. Then VALGET the RAM layer and the BBR layer. The difference between them shows what the reset reinitialized.
3. If the strays continue, bisect the receiver's state by clearing `clkd`, then `osc`, one at a time. The stray is a
   timing mis-attribution, so the clock-drift and oscillator estimates are the first suspects.

**Exclusion:** each step's reacquisition transient is excluded until the fix, and the on-time/late mix, look normal.

**Scheduled for 2026-10-10 (Bob: "ok with the F9T reset test"), registered before it runs.**

**Raw frames.** Since 03:03Z both hosts log every raw TIM-TM2 frame (`tm2raw-*.log`, deploy/2026-10-10a), for the
byte-for-byte decode comparison with PePPAR-Fix. First frames already differ by configuration: NewHat flags `0xcd`
(timeBase GPS) against MadHat `0xf5` (timeBase UTC, utc bit set).

**07–11Z read-out of the TP1 10 ms test.** It uses the 2×3 table above, together with the in-gate KDPA minimum.

**11:00Z, a one-shot hot reset on NewHat.** systemd timer `f9treset-test`, script `~/f9treset.py`.
- **Guard:** it acts **only if ≥ 20 strays occurred in the preceding 30 min**. Otherwise it logs and touches nothing.
  Both branches have been exercised: the guard fired at 03:04Z (0 strays), and with the guard forced off a dry run
  reached the reset branch.
- **If it acts:**
  1. stop bbgld;
  2. VALGET the TP keys in RAM and BBR;
  3. send `UBX-CFG-RST` with navBbrMask 0x0000 (hot) and resetMode 0x01 (controlled software reset);
  4. wait for the port, VALGET RAM and BBR again;
  5. start bbgld.
- **Expected:** the RAM TP length reverts to 100 ms, and BBR is unchanged.

**Predictions:**
- **Strays stop, and stay away beyond the reacquisition transient:** the cause is receiver state that a hot reset
  clears.
- **Strays continue:** receiver state of that kind is exonerated. Post-reset strays land at +100 ms, the TP having
  reverted, so the offset also re-tests the timepulse within the same morning.

The first ~10 min after the reset are excluded, until EXTINT is LOCKED and the on-time/late mix looks normal again.

## MadHat's F9T as a comparison (MEASURED 2026-10-10 ~03:15Z, dense logs since 10-05 15:50Z)

**Strays:** **zero +100 ms strays** in 384,645 samples. This covers the full 07–15Z windows of 10-08 and 10-09 and
07–12Z on 10-06. It excludes MadHat's CALIBRATING free-run (10-06 12Z → 10-07 03Z, phase legitimately ms off), the
10-07 12Z restore runaway, and one −165 ms sample at a 10-05 21Z startup.

**TM2 latency:** on-time 225,889, **late 229**. MadHat is **almost never in the late regime**. Its zero strays are
therefore *consistent with* "the late regime is required" and add nothing beyond it.

⚠ An earlier message of mine to PePPAR said MadHat was ~50 % late ("76,592 / 74,859"). Those numbers were **not
measured**: the message was sent before the query returned. Retracted to PePPAR the same minute.

**Flags:** constant on each host since logging began.

| host | flags | samples | timeBase | utc bit | late regime | strays |
|---|---|---|---|---|---|---|
| NewHat | 0xcd | 114,571 / 114,571 | GPS | 0 (UTC parameters not available) | ~50 % of the time | yes |
| MadHat | 0xf5 | 102,449 / 102,449 | UTC | 1 | almost never | none |

The two receivers differ in configuration, receiver state, siting, antenna and host. Which of these sets the late
regime is open.

**Candidate next config test (PePPAR), only after the 10-10 TP1 and reset read-outs:** set NewHat's TIM-TM2 time
grid to UTC.

Note that `utc = 1` cannot be written. It requires decoded leap-second parameters. If `utc = 0` is the causal half, the
remedy is receiver state, not configuration.

## Is the late regime output congestion? Measured: NO, at least not by volume (2026-10-10 03:08Z)

**PePPAR's hypothesis.** The late regime is the TM2 message slipping a whole epoch in a congested output link. More
satellites means more bytes, so the gate would be diurnal.

**Test.** bbgld was stopped for ~15 s on each host. Read-only `f9tsniff.py` (scratchpad) tallied 12 s of the
receiver's output. **Both F9Ts are on USB (CDC-ACM)**, so no UART baud rate is involved.

| | NewHat (late ~50 %, strays) | MadHat (late 0.1 %, no strays) |
|---|---|---|
| total output | **2,143 B/s** | **5,601 B/s** |
| RXM-RAWX | 805 B/s | 2,285 B/s |
| UBX 01-43 (NAV-SIG) | 737 B/s | 1,636 B/s |
| RXM-SFRBX | 4.7/s, 243 B/s | 22.9/s, 1,342 B/s |
| NMEA GNZDA | 1/s | none |
| same on both | TIM-TM2, TIM-TP, NAV-PVT, NAV-TIMEUTC (01-22), NAV-SAT and NAV-TIMEGPS at 0.2/s, 29-07 | |

**Congestion by output volume is refuted.** The host that is almost never late emits **2.6× more** than the one that
is late half the time.

**What the table does confirm is the attic's restricted sky.** NewHat's RAWX is about a third the size of MadHat's,
so it tracks roughly a third as many signals. It also decodes far fewer navigation subframes (4.7/s against 22.9/s).
That fits `utc = 0` never being reached, as PePPAR suggested.

The `CFG-MSGOUT` wildcard readback returned only three keys and is incomplete; it is not relied on.

**Open:** what else differs between the hosts. Antenna and sky view, host USB path, and the TM2 time grid are all
still candidates.

## Reader chunking? NO: the late delivery is inside the receiver (code inspection, 2026-10-10)

**PePPAR's hypothesis.** A fixed-size read would make latency ≈ read size / byte rate. At 2,048 B that is 0.96 s on
NewHat and 0.37 s on MadHat, which would explain the inversion (lower byte rate, later TM2).

**bbgld's reader rules it out.** `tm2servo.open_raw` sets VMIN = 0 and VTIME = 0. `tm2_stream` waits on `select()`,
reads whatever is waiting (up to 4,096 B), and stamps `t_read` at that read. Nothing waits for a byte count. Both hosts
run the same build (deploy/2026-10-10a).

**The switches show a real delivery delay, not a relabeled TOW.**
- At on→late switches the reads show a **2 s gap** with **consecutive** TOW, i.e. one second with no message, then
  every message a second later.
- At late→on switches, a 1 s read gap comes with a **TOW step of 2 s**: one edge's message is never delivered.

**Candidate (DERIVED, untested): an epoch-boundary race.**
- NewHat's EXTINT edge is SDP0's PPS, phase-locked by bbgld to GPS within tens of ns. It therefore lands essentially
  **on** the receiver's own 1 Hz measurement epoch.
- Whether the timemark is processed before or after that epoch's output is assembled would decide this second or the
  next. That would give a ~50/50 split, bursts, and the observed correlation between the `count` step and the phase
  sign.
- **It does not yet explain why MadHat, equally locked, is almost never late.**

**One candidate difference: firmware.** NewHat's F9T reports TIM 2.20 (MON-VER, measured 10-08). MadHat's is
recorded in timelab `topology.md` (antenna-assignments table) as ZED-F9T-20B TIM 2.25, which has not been read from the receiver.

## ⚠ CORRECTION 2026-10-10 (Bob): MadHat's receiver is a u-blox ZED-X20P, NOT an F9T

MadHat used to have an F9T but now uses a **ZED-X20P**. So every "MadHat's F9T" in this page, and in my messages to
PePPAR-Fix, is wrong: the NewHat-versus-MadHat contrast is **between two receiver models**.

| finding | status |
|---|---|
| ZED-X20P almost never late, 229 of 226,118 | stands, as a fact about the X20P |
| ZED-X20P flags `0xf5` (UTC, utc = 1) | stands, as a fact about the X20P |
| ZED-X20P emits 2.6× the bytes | stands, as a fact about the X20P |
| X20P has zero strays | stands, as a fact about the X20P |
| MadHat "TIM 2.25", taken from timelab `topology.md` | **void**: that table is stale and describes a receiver no longer there |

So none of these can isolate a configuration bit within the F9T. The useful same-model comparison is **PePPAR's PiFace
F9T (TIM 2.25)** against NewHat's (TIM 2.20). Both are late ~half the time and both have strays, which is why
firmware was already ruled out.

**Separately, the phase test (MEASURED, NewHat, last 6 logs).** The late fraction is flat at 46–51 % across EXTINT
phase bins from −60 to +30 ns. The regime is therefore not set by where the edge sits relative to the GPS second at
nanosecond scale. To test the slow-walk model against the receiver's **own** epoch, bbgld now also logs RXM-RAWX
`rcvTow` (the receiver-local measurement time) beside the TM2 frames, from deploy/2026-10-10b.

**Two more candidates, 2026-10-10 ~03:30Z.**

**The receiver-epoch walk: so far no walk.** NewHat's RXM-RAWX `rcvTow` fraction is **0.002000 on 503 of 503 epochs**
since 03:16Z (MEASURED). It is a fixed, ms-quantized offset. If it never moves while the regime switches ~24/h, a
stationary boundary cannot set a time-varying regime, and the model retires. The overnight log decides. The value
itself differs from the ~N.997 that PePPAR documents as the F9T norm, and the X20P reads 0.993.

**Both edges confused: dead for NewHat, by magnitude.** TIM-TM2 carries rising and falling fields. Taking a falling
edge would offset a sample by one EXTINT pulse width. NewHat's EXTINT is the i210 SDP0 PEROUT, which is forced to 50 %
duty, so the pulse is 500 ms. That predicts +500 ms strays, not +100 ms. bbgld reads only the rising-edge fields.

**What remains:** the F9T's own TP1 (100 ms factory, now 10 ms) is the only 100 ms quantity in NewHat's system. This
morning's TP1 read-out tests it directly.

**Pooling is not yet justified.** PePPAR's 18 strays come from a TADD-2 divider EXTINT on a different host. Their pulse
width is unmeasured, so pooling them with NewHat's thousands needs an argument we do not yet have.

**Added to the 10-10 read-out (PePPAR): the TM2 `ch` field.** `ch` is the EXTINT input the edge was measured on: 0 or
1. It is the first payload byte of every raw frame in `tm2raw-*.log`, logged since 03:03Z.
- **So far:** all 1,749 frames are **ch = 0**, all outside the gate, with no strays (MEASURED).
- **A stray with ch = 1** would mean a second signal reaching a second input, not a mistimed edge.
- **If strays stay on ch = 0** and move to +10 ms with TP1, then TP1 is coupling onto the real EXTINT input.

**Refinement, registered before the read-out (PePPAR, `d851a5c` on their side).**

**`ch = 0` does NOT exonerate TP1.** Crosstalk onto EXTINT0 reads as ch = 0 exactly like a genuine edge. Only
ch = 1 is conclusive (a second input).

**The specific hypothesis is "TP1's FALLING edge is captured".**
- TP1's rising edge coincides with the real PPS, so it would be invisible.
- Its falling edge is at +100 ms, now +10 ms.
- Capacitive coupling differentiates a fast fall into a transient whose recovery is a rising edge. Coupling near the
  input threshold would fire on only some seconds, and would move with temperature or supply. That gives a
  physical route to the 07–15Z gate.

**The width is the independent variable.** If the strays stay at exactly +100 ms after the change to 10 ms, TP1 is
not the source.

**`count` on NewHat must be read RELATIVE to its baseline.** The 50 % duty EXTINT already makes normal steps +1/+2.
An extra capture shows as "one more than the normal step". That is what 10-09 already showed: +2/+3 into strays
against +1/+2 normally. A mistiming shows as the normal step distribution.

**Supply was checked 10-09:** `vcgencmd get_throttled = 0x0`.

**Two checks on `count`, both MEASURED (NewHat, 2026-10-10 ~03:40Z).**

**`count` per unit time, not per message** (PePPAR's suggestion; deltas unwrapped mod 65,536, since `count` is U2):

| log | span | seconds delivered | `count` per second | late |
|---|---|---|---|---|
| 10-09 15:06Z → 10-10 03:16Z | 43,007 s by TOW | **99.49 %** | **1.441** | 50.3 % |
| 10-10 03:16Z → | 1,214 s | 100 % | **1.432** | 0 % |

**Message loss is refuted as the late regime.** Only 0.5 % of seconds are missing, against 50 % late. The late regime
is real delayed delivery, as the switch structure showed.

**`count` advances ~1.44 per second on a 1 Hz input,** in both regimes. That fits neither "rising edges only" (1.0)
nor "both edges" (2.0). Read as an edge rate, the EXTINT input sees **~0.44 extra counted transitions per second**:
roughly one extra on 44 % of seconds, whatever the regime.

Whether that is real extra edges (coupling near the input threshold, as PePPAR proposes) or a counter property is
open. It is suggestive that it is far more frequent than the strays, so not every extra transition produces one.

**Per-second pairing and the phase histogram (MEASURED, NewHat 10-09 15:06Z → 10-10 03:16Z, PePPAR's design).**

**The extra counts are independent of the late regime.**

| messages that were | `count` +1 | `count` +2 | P(+2) |
|---|---|---|---|
| late | 12,016 | 9,523 | 44.2 % |
| on time | 11,780 | 9,248 | 44.0 % |

The 44 %-vs-50 % resemblance of the aggregate rates was coincidence, which is exactly the trap PePPAR flagged.

**No scattered residuals.** All 42,788 reported phases lie within ±1 µs: none between 1 µs and 1 ms, and none beyond
(this window had no strays). So the extra counted transitions never surface as reported edges at random phases. They
are either phase-concentrated at the real edge or not EXTINT edges at all.

**PePPAR's decisive test** is SDP0 PEROUT at 2 Hz: the count rate goes to ~2.9/s if `count` tracks edges, and stays
~1.44/s if not. But SDP0 is also the watermark PPS and bbgld's 1 Hz EXTINT, so the test is not a simple software
change. It is Bob's call.

**Ringing (PePPAR's precedent), tested at ns resolution: NOT seen (MEASURED, same window).**

**The precedent.** On PiFace an overdriven EXTINT rang and produced a second edge **+180–400 ns** late on 24.8 % of
edges. TM2 reported the later edge, and it walked their clock (29 µs; 308 µs as sole observer).

**NewHat's reported residuals in 50 ns bins:**

| bin | samples |
|---|---|
| −100 to −50 ns | 63 |
| −50 to 0 ns | 20,569 |
| 0 to +50 ns | 22,114 |
| +50 to +100 ns | 42 |
| +100 ns to +1 µs | **0** |

**Unimodal, with no second mode.** So the ~0.44/s extra counts are **not** reported late edges, and bbgld's EXTINT
servo has no ringing exposure in this window.

**By PePPAR's own pre-registered branch,** this points to `count` incrementing on something that is not a reported
edge. That argues for the 2 Hz test (Bob's call).

**The extras and the +100 ms strays stay separately docketed.** This window had no strays, so it says nothing about
them.

## ⚠ The "extra counts" are a GLITCH at the EXTINT rising edge, and it biases the phase bbgld steers on (MEASURED 2026-10-10 ~04Z)

PePPAR pointed at the falling-edge fields, which neither codebase had ever decoded. Decoding `towMsF`/`towSubMsF`
from NewHat's raw frames (2,342 frames since 03:03Z) gives this:

| `count` step | falling minus reported rising edge | frames |
|---|---|---|
| +1 | **−500.000 ms** (the normal 50 %-duty falling edge, half a second earlier) | 1,336 |
| +2 | **−8 ns** (min −8, max −7) | **1,012** |

**What happens on ~44 % of seconds.** The EXTINT line rises, falls, and rises again within about one 8 ns timestamp
tick of the real transition. The counter sees two rising edges, so `count` steps +2. TIM-TM2 reports the **last**
rise. The ~1.44 counts/s is therefore not a counter mystery: it is the glitch rate. All `flags` read 0xcd
(newFallingEdge is set every time), which is why the flag could not discriminate this; the timestamps could.

**The glitch moves the reported edge** (dense log, 10-09 15:06Z → 10-10 03:16Z, consecutive seconds):

| seconds with | samples | mean EXTINT phase | sd |
|---|---|---|---|
| `count` +1 (clean) | 23,796 | **−7.05 ns** | 13.41 ns |
| `count` +2 (glitched) | 18,771 | **+9.22 ns** | 14.16 ns |

The difference is **16.3 ns**. The same split shows in the sample-to-sample change: −7.5 ns into a clean second,
+9.5 ns into a glitched one.

**Consequences:**
- **A bias.** bbgld steers the 56/44 mixture to ~0, so on clean seconds the PHC sits **~7 ns early** against GPS.
- **Extra spread.** The two populations 16 ns apart inflate the EXTINT scatter, much of the ~12 ns sd previously
  read as receiver noise.

Against a 20 ns RMS target, that matters.

**Not the strays, and not ringing in PePPAR's sense.** That was a second edge +180–400 ns late; this is a sub-tick
dip. Cause unknown: the EXTINT drive from SDP0 (shared with the injector/combiner), the line, or the input. It is
identifiable per sample (`count` step, or F−R ≈ −8 ns), so a correction or rejection is straightforward once the
mechanism is understood.

**Hardware relevance (Hardy).** The HAT design buffers SDP0 into EXTINT, and this is the failure that buffer has to
prevent.

**MadHat's ZED-X20P does not show the glitch (MEASURED, raw frames since 03:03Z).** `count` steps +1 with the falling
edge at −500 ms on **2,393 of 2,395** frames. The two exceptions are one +15 step and one +2 at −316 ms, neither of
them the −8 ns signature. So the glitch is specific to NewHat's EXTINT path or receiver; the two differ in both
wiring and receiver model.

**Two follow-up checks on the glitch, from Caleb's list (MEASURED, NewHat).**

**1. The glitch rate is steady across the TP1 change (null, as predicted).** P(+2) per dense log:

| log | P(+2) |
|---|---|
| 10-08 19:07Z | 0.447 |
| 10-08 22:38Z | 0.383 |
| 10-09 15:06Z, after TP1 → 10 ms | 0.441 |
| 10-10 03:16Z | 0.435 |

TP1 is the F9T's own output, so this fits the glitch being on the SDP0 → EXTINT path.

**2. Glitch probability by the previous sample's phase mod 8 ns** ranges from 0.35 to 0.54 across the eight bins.
That is weak and noisy, because the phase itself scatters ~12 ns. Inconclusive.

**Caleb's mechanism (DERIVED):** a reflection from a mismatched stub. SDP0 is teed to the high-Z EXTINT input and the
~50 Ω injector leg, and a dip ~16 ns after the first crossing implies ~1.6 m of stub at VF 0.66. Checkable with a tape
measure at FoB1.

**Hardy has turned the measurement into a HAT requirement** (merged `3f45f60`, `hat-and-injector-architecture.md`
item 6):
- a separate Schmitt-cleaned, series-terminated driver for EXTINT;
- a test point at the EXTINT pin;
- acceptance: `count` +1 on ≥ 99.9 % of seconds, with no −8 ns population, injector connected or not.

**Bench test that would split the cause:** disconnect the injector leg from SDP0, leaving EXTINT as it is, and watch
the glitch rate. It needs Bob's hands and a change notice.

**A wiring difference consistent with the reflection reading (Caleb, from the recorded topologies).**
- **MadHat:** the SDP0 → injector leg goes through a **3 dB pad** (10-05 topology). A pad presents a near-50 Ω load,
  and any reflection pays 6 dB on the round trip.
- **NewHat at FoB1:** the PPS is cabled **unpadded** into the L-leg resistive combiner.

That would leave one EXTINT edge clean and the other ledged. It is a cross-receiver comparison (X20P against F9T), so
it is consistent, not proof.

**Cheapest interim fix at FoB1:** a 3–6 dB pad, or ~47 Ω in series, in NewHat's PPS injector leg. That also lowers
the injected PPS level, so it is an RF-chain change and needs a change notice.

**The split test gains a third arm:** injector leg padded, beside connected and unplugged.

**What the servo sees.** The mixture mean of the reported EXTINT phase over the 12 h window is **+0.125 ns**: bbgld
holds what it sees at ~0. Clean seconds report the true edge, so the PHC's true offset is the clean-second mean,
**−7 ns**.

⚠ "−p·Δ predicts −7.17 ns, measured −7.05 ns" is an **algebraic identity** on these samples (the mixture mean is
p·m₂ + (1−p)·m₁). It restates the servo point and is **not** an independent test of the mechanism. The mechanism
rests on the per-sample evidence: F−R = −8 ns on every +2 frame, the 16.3 ns split keyed to it, and the TP1 null.

The dip width is unresolved below the F9T's 8 ns timestamp tick; only a scope can measure it.

## 10-10 read-out (MEASURED)

**No strays on 2026-10-10, 00–24Z.** The scheduled 11:00Z reset correctly stood down: the guard saw 0 strays in the
prior 30 min, and it logged "NOT ACTING" and touched nothing.

**The late regime was present inside the gate:** 08Z 100 %, 11Z 99 %, 14Z 99 % late. So the day is a valid test of
the gate, not a day the precondition was missing.

**In-gate KDPA minimum: 14.4 °C** (16.7 → 14.4 → 16.1 across 07–14Z).

**Against the registered table:**
- **TP1 test: VOID.** No strays means no offset to read.
- **Latching-temperature hypothesis: a prediction MET.** It was a warm morning with the late regime present, and no
  strays.

| day | in-gate KDPA minimum | strays |
|---|---|---|
| 10-06 | 8.3 °C | yes |
| 10-07 | 11.1 °C | **none** |
| 10-08 | 8.9 °C | yes |
| 10-09 | 9.4 °C | yes |
| 10-10 | 14.4 °C | **none** |

The chance that the two stray-free days are the two warmest of five is **1 in 10**: stronger, still not a finding. The
TP1 change (10 ms, RAM) remains in place for the next cold morning.

**Glitch correction deployed 2026-10-11 01:55Z** (deploy/2026-10-10c, both hosts; Bob: "correct the glitched seconds
in the meantime"). bbgld moves a second whose falling edge sits 0 to −24 ns from the reported rise back by the learned
population delay (starting at 16.3 ns). **The first live glitched sample, reported +15 ns with F−R −8 ns, was used as
−1 ns.** As the servo now centers the true edge, NewHat's PHC should move ~7 ns later over minutes.

**SatPulse 0.2 (`jclark/satpulse`) has no equivalent detection.**
- Its tracking mode always accepts samples within `MADThreshold` = 50 ns of the second, so a 16 ns shift passes.
- Its dual-edge filter (100 ns `AlignTolerance`, 200 ns `PulseWidthTolerance`) separates leading from trailing NIC
  EXTTS edges.
- It times the receiver's PPS on the NIC rather than reading TIM-TM2, so the falling-edge discriminator is not
  available to it.

**The 2×2 so far (PePPAR's framing, corrected).**

| | TP1 = 100 ms | TP1 = 10 ms |
|---|---|---|
| cold (in-gate minimum ≤ 9.4 °C) | strays (10-06, 10-08, 10-09) | **pending** |
| warm (≥ 11.1 °C) | none (10-07, also the day after a boot) | none (10-10) |

**What the warm row shows:** cold is **necessary**. It cannot void TP1, because "cold AND TP1's falling edge" fits
every filled cell. Only the cold/10 ms cell separates them:
- strays at **+10 ms** — TP1 is the source;
- strays at **+100 ms** — TP1 is exonerated;
- **no** strays — TP1 was necessary.

The cold days cluster within 1.1 °C, and the gap to the first warm day is 1.7 °C. That fits a threshold somewhere in
(9.4, 11.1) °C, and it is the forecast to score each morning.

**Checking the correction from outside the loop.** EXTINT cannot see the ~7 ns PHC step its own correction caused,
because the servo drives what it sees to zero. pn511 common view can: both sites time the same ch19/24/33 stations,
so the step should appear in the cross-site station-phase difference at 01:55Z 10-11. The noise is marginal, ~100 ns
per session averaged over hours.

**Registered additions (PePPAR, before any cold/10 ms morning).**

**A fourth outcome for the cold/10 ms cell:** strays at a magnitude that is **neither +10 nor +100 ms**. The magnitude
would then track something other than TP1's width or its old value. It is written down now so it cannot be
reinterpreted afterwards.

**The common-view check is under-powered.** At ~100 ns per session and ~45 samples an hour, the step estimate's σ is:

| hours per side | σ | step SNR |
|---|---|---|
| 4 | 10.5 ns | 0.7 |
| 36 | 3.5 ns | 2 |
| 78 | 2.4 ns | 3 |

Windows that long span the diurnal thermal term, so block differencing would alias drift into the step. **Method if
it is attempted:**
1. Fit drift (linear or diurnal) plus a step at the known t₀ as parameters, and report the drift–step covariance.
2. Run the same fit at placebo t₀ where nothing happened. That gives a measured false-positive rate.

A cheaper outside-loop confirmation may come from PePPAR's bench (a 60 ps TICC), if PiFace shows the same sub-tick
population. That is Bob's hardware and schedule.

**The glitch-delta alarm (to add)** should log and continue, never revert to uncorrected. Reverting reinstates the
full p·Δ bias.
