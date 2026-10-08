# F9T TIM-TM2: an occasional edge whose TOW is ~900 ms short (reads +100 ms)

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
