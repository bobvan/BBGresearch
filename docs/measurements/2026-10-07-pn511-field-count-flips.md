# The ~6 µs PN511 "modes" were field-count flips, not multipath

**2026-10-07, FoB0 (MadHat, NANO1) and FoB1 (NewHat, NESDR1).** Lead, with Survey's fold profiles.
Confidence: **measured** (the jump statistics, the profiles); the mechanism is **derived** from the code and the jump size,
and the fix is being **measured** in the overnight run starting 01:34Z on 2026-10-08.

## What it looked like

The signet arm's learned *b* for ch19 and ch24 moved by ~6 µs between days, and the MadHat − NewHat same-slot PN511
difference showed clusters ~5.9 µs apart. Two readings were offered and **withdrawn** on the 2026-10-06 signetcorr page:
a "12-sample receiver re-open" and "multipath mode flips". Bob then proposed tracking up to three recurring bias values
per signal. Measuring the modality first is what found the cause.

## Measurement

Epoch-gated rows only (`pn511-obs-v3.csv`, from 10-06 12:52Z), both clocks locked. Excluded: MadHat 10-06 12:00Z → 10-07
03:00Z (free-run and stuttered re-lock) and 10-07 12:15–12:27Z (runaway), and NewHat 10-07 01:50–02:10Z (power cycle).
For consecutive 240 s sessions at **one site**, the jump in *y* after removing the station's advance (rate × Δt, rates
from bbgnd: ch19 −93.13, ch24 −78.93, ch33 −22.85 ppb):

| | steady (\|jump\| < 0.8 µs) | at ±5.93 ± 0.8 µs | any other size |
|---|---|---|---|
| MadHat ch19 | 193 | **130** | 2 |
| MadHat ch24 | 274 | 18 | 2 |
| MadHat ch33 | 203 | **130** | 2 |
| NewHat ch19 | 501 | 44 | 9 |
| NewHat ch24 | 528 | 11 | 15 |
| NewHat ch33 | 492 | 54 | 7 |

The jumps are almost all **exactly ±5.93 µs**, and they come in out-and-back pairs. Survey's folded delay profiles (18
NANO1 and 9 BBG0 captures, 10-06 afternoon) show **no second peak within 18 dB** of the main one at either site: there is
no second path for a flip.

## Mechanism

*y* = (arrival − *N*·T_field) mod 15.625 µs, with the global field number *N* = round((t_host − T_EPOCH)/T_field)
taken **independently each session** from host time. **T_field mod 15.625 µs = 9.698 µs, which wraps to −5.927 µs**,
so mis-counting one field moves *y* by exactly that. When a station's field arrivals sit near the rounding boundary on
the host's grid, millisecond host-time jitter numbers the same physical field *N* or *N* + 1. Whether a channel is near
the boundary depends on its station's field phase, which drifts at the station's rate. That is why the effect is per
channel, per site (each host's clock offset moves the boundary), and comes and goes over days.

The per-site "three clusters" seen first (ch19 ±6.5, ch24 ±3.5, ch33 ±5.5 µs about a rolling median) were a **second,
separate artefact**: each is the station's advance over one slot, rate × 240 s mod 15.625 µs (6.7 / 3.3 / 5.5 µs),
aliasing whenever sessions are unevenly spaced. Neither artefact is a property of the sky.

## Fix (`deploy/2026-10-07i`, both hosts, 01:34Z on 10-08)

`field_number()` in `bbgad_pn511.py` carries *N* forward from the previous session by elapsed time at the station's own
field period (smoothed station rate, for long gaps). It falls back to host-time rounding only when the two disagree by
more than a field (a host-time jump), and logs that. The step between sessions is close to a whole number of fields, so
host jitter cannot flip it. The numbering then differs between sites by a constant, which each site's bias absorbs. A
one-time 5.93 µs step per channel is possible at deploy.

**Selftest:** with arrivals placed on the rounding boundary and ±3 ms host jitter, host-time rounding mis-counts 47
times in 200 sessions and the continuous count never does.

## What it changes

- Any PN511 *y* series before 01:34Z on 10-08 carries ±5.93 µs ambiguity wherever a station sat near the boundary.
  Learned biases (signet *b*, bbgnd's per-site *b*, the KF's pn511 arms) absorbed it as noise or as apparent modes.
- The **−668 ns** free-run recovery offset (2026-10-06 signetcorr page) used *b* learned on this data. Whether this
  explains it is **open**; it needs re-running on post-fix data.
- **Suspected, pending the overnight data (Caleb):** the 10-06 FoB0 **ch24 "off-air echo ~6 µs late in ~1/5 of
  sessions"** (`06ff527`, read as a ~1.8 km reflection) has exactly this signature: one mode per capture, never both,
  ~5.9–6 µs, FoB0 only, intermittent. If it does not survive the 07i fix it is a field-count flip, and the echo reading,
  its 1.8 km arithmetic and the multipath reading of FoB0's 300–500 ns hour-to-hour order flips need re-examining.
  **SETTLED 2026-10-09: it did not survive.** Overnight with callback-timed sample 0 and a real antenna, MadHat ch24 was 217/217 detected, 0 flips in 216 pairs, jump robust sd 75 ns. The echo reading is RETRACTED on the bbgnd page (Caleb). The multipath reading of the hour-to-hour order flips is withdrawn with it, pending a re-run of those medians on post-fix data.
  The session-consistency check in `bbgad_signet` (drop a SigClock > 2 µs from the session median, written for that
  "echo") was in fact catching flips.
- **A slot bank of recurring biases is not needed for this.** It may still be worth having if real multipath appears,
  e.g. FoB0's antenna, which looks through a window at a tree.

## Pitfall for the next person

**A quantity counted from a coarse clock and then taken modulo a fine one has a jump of a FIXED, PREDICTABLE size.**
When a discrete jump shows up, compute (coarse period mod fine period) before reaching for physics. Here that one
division (24,197.2 µs mod 15.625 µs) named the cause, after two physical explanations had been proposed and withdrawn.

*Correction, 2026-10-08 (Bob): the "FoB0 antenna looks through a window at a tree" premise above came from a stale state record. MadHat's NANO1 has been on the **VOR dipole** (or a 50 Ω load) since it was plugged into MadHat; the directional TV antenna fed nothing. The blocked-direct-path caution therefore has no known instance at FoB0.*

**Deploy note, 2026-10-08 02:01Z:** the 07i rate-smoothing line raised `KeyError` on every session that carried a station rate, so NewHat's arm produced no observations 01:34–02:01Z; fixed in `deploy/2026-10-08a`. MadHat, whose weaker fields rarely yield a rate, was unaffected. The selftest had never driven that branch. The overnight evaluation starts 01:34Z at MadHat and 02:04Z at NewHat.

## ⚠ Overnight result, 2026-10-08 (MEASURED): the continuity fix did NOT stop the flips

Consecutive-session jumps since the fix (MadHat from 01:34Z, NewHat from 02:04Z), same method as above:

| | steady | ±5.93 µs | other |
|---|---|---|---|
| MadHat ch19 | 55 | 6 | 0 |
| MadHat ch24 | 40 | 12 | **26** |
| MadHat ch33 | 146 | **39** | 11 |
| NewHat ch19 | 132 | 2 | 15 |
| NewHat ch24 | 95 | **45** | 0 |
| NewHat ch33 | 155 | **27** | 7 |

The ±5.93 µs jumps persist on both hosts, and NewHat ch24, which barely flipped before, now flips in a third of pairs.
`field_number()` also RESET four times: host time and continuity disagreed by **1.2–1.4 fields** (for example
continuity 9,399,752 against host time 9,399,750.63, MadHat ch33 at 02:44Z). The station rates it carries are sane.

**What this means.** The jump SIZE still says "one field mis-counted", but the mechanism above (ms-level host jitter near
a rounding boundary) is **refuted as the whole story**. Continuity is computed from the same session start time, and the
resets show that time can be **~30 ms off**. If the capture's start time is uncertain by tens of ms, which plausibly
comes from USB start latency (an assumption, not measured), then NO host-time field count can be exact, continuity
included. The design answer is the one the timing watermark was built for: **use the injected PPS** to timestamp each
session to microseconds, so the field number is exact. That is proposed, not built. The "multipath" and "12-sample"
readings stay withdrawn. This section supersedes "Fix" above.

**Two inputs from Caleb before building the PPS answer (2026-10-08, derived, not measured):**
1. *A concrete mechanism for a session start tens of ms off.* librtlsdr's async buffering at bbgld's R1 settings is
   4 × 64 KiB = 4 × 32,768 complex samples, **64 ms in flight** at 2.048 MS/s. If the session's host time is taken at
   activation or at the first callback, the first sample's true time depends on how many buffers the USB stack had
   filled and how late the callback was scheduled. The 29–34 ms disagreements are about half that depth. **The cheap
   check:** log (callback wall time − samples delivered / fs) per callback for one session, and see whether it scatters
   by tens of ms across sessions.
2. *PPS timestamping needs the PPS at THAT receiver's converter.* NANO1 on MadHat sees it (parity +12–15 dB). On NewHat
   the PPS is cabled to the L leg (BBG0), while NESDR1, which runs pn511, is on the U leg and would see only what
   couples through the shared split. That's a per-receiver claim (GLOSSARY *per-receiver vs per-leg*). **Prove it with
   one parity check on NESDR1 at the pn511 tune and gain** before relying on it. Read as a negative, it could also be a
   cancellation by the combiner's phase.

**MEASURED by Caleb (2026-10-08, `tools/sessionlag.py`, BBG1 on idle TimeHat, same R820T family, 30 sessions a run;
bbgld and NESDR1 untouched):** `bbgld_radio._session` sets `t_start = time.time()` at line 270, BEFORE
`set_center_freq`, `set_gain`, `reset_buffer` and `read_async`, and that value becomes every sidecar's
`t_session_start`. Reproducing that order:

| preamble | sample 0 lands after t_start by |
|---|---|
| tune only | ~~47.8 ms~~ **31.8 ms** *(corrected 2026-10-08, Caleb: his tool used the loose 'delivered-before' bound, one 16 ms buffer late)* (sd 0.6), ≈ 1.3 fields |
| tune + a gain write (always an I²C write, whatever the value) | ~~88.0 ms~~ **72.0 ms** *(same correction)* (sd 1.4), ≈ 3.0 fields |

**A constant offset cannot flip N; a varying one can.** On an idle host it is steady, so the flips need the preamble to
VARY across sessions on the production hosts. Two candidates: (a) host load or USB contention (NewHat's Wi-Fi shares the
dongles' root hub); (b) sessions whose preamble differs, e.g. no gain write (−40 ms ≈ 1.65 fields, about the size of
the 1.2–1.4-field resets) or a direct/tuner switch.

**Fix needing no PPS (Caleb, proposed):** time sample 0 from the callbacks, as min over callbacks of
(t_cb − samples delivered before / fs). That removes the preamble and leaves only USB delivery latency, which is
ms-scale. It may be enough for N at ±12 ms; the PPS stays the exact answer. Touches bbgld, so it needs Bob's go.

**Deployed 2026-10-08 (`deploy/2026-10-08b`; bbgld + bbgad@pn511 restarted 17:12–17:14Z on both hosts):** every
session now records `t_sample0`, and the PN511 arm anchors field numbers, `station_phase` and `t_obs` on it. First
sessions (MEASURED): MadHat sample 0 landed **77.2 ms** after `t_session_start` (tune + gain, consistent with Caleb's
corrected 72.0 ms on BBG1) and 0.7 ms after `read_async`; NewHat's first session after the restart landed **805.5 ms** after it, because
the device open falls inside that preamble. That is the variation that used to flip N, and it no longer can. **The test
of the fix is the flip count from 17:14Z on**, by the same method as above.

## First result after the callback-timed fix (MEASURED 2026-10-08 18:47Z, ~90 min, 24 sessions per host since 17:14Z)

| | steady | ±5.93 µs | other |
|---|---|---|---|
| NewHat ch19 / ch24 / ch33 | 21 / 21 / 21 | **0 / 0 / 0** | 0 / 0 / 0 |
| MadHat ch19 / ch33 | 17 / 21 | **0 / 0** | 0 / 0 |
| MadHat ch24 | 2 | 2 | 3 |

**Preamble lag** (`t_sample0 − t_session_start`) measured on every session:
- MadHat: median 76.7 ms, ranging **69.1–84.3 ms**. A ~15 ms variation, enough to flip host-time field counts and now
  harmless.
- NewHat: 69.0–69.6 ms, plus the 805.5 ms first session after the restart.
- `read_async` → sample 0: median 0.4 ms, worst 7.7 ms.
- No field-count resets and no faults.

**Reading:** on every channel with a solid detection, the flips are gone, including NewHat ch24 (45/140 overnight) and
MadHat ch33 (39/196). **MadHat ch24 is the exception and too thin to call:** 7 usable pairs, on a channel detected in
only ~44 % of sessions since the 10-07 bench session. Whether its remaining 2 jumps of ±5.93 µs are the FoB0 ch24
"echo" (Caleb's 06ff527 question) or weak-detection noise needs more sessions, ideally with ch24 at FoB0 restored.
