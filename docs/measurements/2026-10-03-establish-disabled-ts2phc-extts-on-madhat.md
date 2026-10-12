# `establish()` disabled `ts2phc`'s GNSS input on MadHat — the release helper borrows EXTTS channel 0

**2026-10-03 03:01:57Z, MadHat (FoB0), Survey.** Confidence: **measured** throughout unless marked. Kept as an
incident record because the failure was silent in the direction that produces numbers, and because the rule it
violates was written by the people who wrote the tool.

> **Two pages, one event (added 2026-10-03 09:1xZ).** The lead's
> `2026-10-03-madhat-ts2phc-silenced-by-sdprelease-channel-0.md` carries the **mechanism and the fix** (`fe10bae`:
> `sdprelease` reads the pin table and borrows only a FREE channel, refuses to steal; `establish()` aborts on a
> refusal; `df1467b`: the selftest states what it cannot see). This page is the **operational record** — what was
> run, what was read back, who authorized the remedy, how the RF was re-proven, and what else the same hour found.
> Read theirs for *why*, this for *what happened*.

## What happened

Preparing the two-site overnight (run10), I ran RULE 2's `require_signals.establish('/dev/ptp0', 32000.0, 1.0)` on
MadHat under the `comb` and `rtl-BBG1` radiolocks, with default pins and nothing else passed, to set SDP0 (1 Hz) and
SDP1 (32 kHz). The lead had read `establish()`'s loop — `for pin in sorted({comb_pin[0], pps_pin[0]})` — and said it
touches pins 0 and 1 only. Readback immediately after:

```
BEFORE  SDP0 2 0   SDP1 2 1   SDP2 1 0   SDP3 0 0
AFTER   SDP0 2 0   SDP1 2 1   SDP2 0 0   SDP3 0 0        <- SDP2 (ts2phc's EXTTS input) demoted to NONE
```

`ts2phc` printed two more `s2` lines in the seconds around the call, then **nothing: 0 new journal lines in 12 s
at 03:03:13Z** (healthy rate 1–2/s), and 0 in 60 s by the lead's independent count at 03:05Z. No error words. The
PHC free-ran on its last adj (+27.989 ppm) from ~03:02Z; PHC−REALTIME read +36.999424 s, so it had not stepped.
**ts2phc-silent-failure, sixth form:** alive, eventless, printing nothing.

## Mechanism (from the code, then confirmed by the fix working)

`establish()` calls `sdprelease.py --pin N` for N in {0, 1} before arming. `sdprelease`'s own docstring explains its
trick: `igb_pin_perout()` sets `TS_SDP_EN[pin]` and never clears it, and the only driver path that clears it is
`igb_pin_extts()` — so to *genuinely* release an output pin it **muxes the pin to EXTTS on `--extts-chan`
(default 0), enables EXTTS on that channel, disables it, then drops the pin to NONE.** Two consequences on a host
whose servo uses EXTTS channel 0:

1. **Table.** The PTP core's `pin_set` demotes any other pin already holding the same (func, chan) to NONE — SDP2
   was (EXTTS, 0), so SDP2 → `0 0`. Visible in sysfs.
2. **Hardware.** The DISABLE is a `PTP_EXTTS_REQUEST` with the enable flag cleared on channel 0 — the request
   `ts2phc` held. The driver clears the channel's enable in TSAUXC. **Invisible in sysfs**; visible only as a
   servo that stops printing.

So "pins 0 and 1 only" was true of what `establish()` *names* and false of what its helper *touches*. NewHat never
showed it: `tm2servo` reads the F9T's TIM-TM2 over serial, not an i210 EXTTS. **The defect is latent on every host
whose servo is `ts2phc` on an i210 EXTTS channel 0 — which is the default `ts2phc` configuration.**

## Remedy and restoration

The lead specified the remedy and was **denied the remote write in their session**; by the permission-laundering
rule they could not hand it to me, and I did not act on their word. Bob authorized it directly. Under the `comb`
lock at 03:14:36Z:

```
echo "1 0" > /sys/class/ptp/ptp0/pins/SDP2     -> table 2 0 / 2 1 / 1 0 / 0 0
systemctl restart ts2phc                       -> rc 0; 39 journal lines in the next 15 s; offsets -2/+1/+2 ns s2
PHC-REALTIME +36.999332 s (was +36.999424)     -> 92 ns of pull-in, NOT a step; no step/jump/clockcheck words
```

A restart could have stepped the PHC (linuxptp's 20 µs first-step default; `ts2phc.conf` sets none), and a step
kills the frequency-mode SDP1 comb while sysfs keeps printing `2 1`. So the comb and PPS were **re-proven from the
RF** before anything launched (`rfproof_raw.py`, `require_signals`' own detectors, detect-only): on BBG1's 8.192 s
HF 5 MHz raw, comb on-grid−mid-grid **+33.5 dB** (gate 8), PPS odd-over-even parity **+31.5 dB** (gate 12); on the
first-light 0.5 s raws, comb +68.9 / +66.0 / +53.9 / +38.8 dB at MF / 2.5 / 5 / 10 MHz. MadHat was GNSS-disciplined
again from 03:14:51Z after **~12.5 min free-running**; no capture was live during it.

## The fix, and what its selftest must prove

The lead fixed the tool on main the same night (`fe10bae` + follow-up): `sdprelease` chooses a **free** EXTTS
channel from the pin table and refuses if none; `establish()` passes it through; a selftest fires on exactly
tonight's pin table. ⚠ **A selftest that checks only the table would pass a fix that still disables the channel** —
the damage was two-fold and the hardware half is invisible to sysfs. The hardware half is proved only on a bench
with `ts2phc` live on the *other* channel, by counting its journal lines over 15 s across a release. **The hosts'
copies still carry the ch0 default**; nobody runs `establish()` on MadHat until the fixed copy is deployed.

## The fix, PROVEN on live hardware — 2026-10-03 12:03:13Z

After run10 ended and with every radio FREE, under the `comb` and `rtl-BBG1` locks, with the fixed copies on the
host (`sdprelease` `3a0dae03b512`, `require_signals` `e618cd909435`): **`ts2phc` journal lines in 15 s BEFORE
`establish()`: 32. AFTER: 32.** Pins `2 0 2 1 1 0 0 0` before and after — SDP2 untouched. The helper's own log:
*"pin table: SDP0=PEROUT ch0 SDP1=PEROUT ch1 SDP2=EXTTS ch0 SDP3=NONE; EXTTS ch1 is free (busy: ch0=SDP2); pin N:
mux → EXTTS chan 1; v2 flags 0xb and 0x3 rejected (EOPNOTSUPP); EXTTS enabled (v1, flags 0x1) → TS_SDPn_EN cleared;
EXTTS disabled; pin N → none."* The old defect gave **zero** lines in the AFTER window. So the half the selftest
cannot see is now measured: the borrowed channel is the free one, and the channel the servo holds is never
disabled. One driver detail recorded for whoever next touches this: the i210 rejects the v2 EXTTS request flags and
the helper's v1 fallback (flags 0x1) is the path that clears the bit. MadHat's comb epoch moved with this re-arm;
nothing was live. `establish()` is safe on a `ts2phc` host again — on measurement, not on the selftest.

## Two more things the same hour found, same family

- **`codedrift` has a blind spot.** It reported MadHat's `rtldirect.py` as "matches a hive branch" — it matched an
  *old* one. The first first-light attempt failed with 12 `TypeError: Rtl.__init__() got an unexpected keyword`
  errors; an md5 against the worktree found the stale copy in seconds. "Matches some branch" is not "current".
- **My RF-proof script omitted a required argument** (`--antenna`), so its first capture produced no record and
  the PPS proof read "no row with raw". The tool was right to refuse; the record exists because it did.

## What it changes

- MadHat's run10 data: unaffected (launched 03:30Z, after restoration and proof).
- Every earlier use of `establish()` on a host running `ts2phc` from EXTTS ch0 — if any — would have done this
  silently. **Audit:** `establish()` was written 2026-09-27 and has run on NewHat (safe: TIM-TM2 servo); whether it
  has ever run on MadHat before tonight is unrecorded.
- RULE 2 gained a clause tonight: **"set everything the result depends on" includes not UNSETTING what someone else
  depends on.** `establish()` was built to stop a run inheriting bad state; it inherited another process's good
  state and destroyed it, through a helper three calls down.

## Addendum, same night — a second self-inflicted loss, and how it was recovered

While recording MadHat's re-wire in the shared memory `injector-rf-topology.md`, a lazy regex of mine replaced the
**entire 8,055-character `description:` line** with a 650-character one. The body was untouched. Three agents
searched every transcript on the box independently: **no complete copy existed as text** — the description had been
built by successive edits and each transcript held only its own segment. **The lead recovered it byte-exact from a
Proxmox ZFS replication snapshot visible inside the container** — `/home/.zfs/snapshot/__replicate_2000-0_…__/`,
taken 03:08:02Z, 23 minutes before the loss (13,808 B, matching the pre-edit size) — and rewrote the file: the
short description stays as the index line, the recovered body is verbatim, and the previous description is quoted
in full in a dated recovery section. Two corrections to what I had recorded while the loss looked permanent: the
description's true ending was *"…PPS is taken on the pin+wiring."*, and the file had not been modified since
2026-09-27 22:36, so the sentence I inferred was "inserted by 10-02" was inserted that same evening.

Lessons, both kept as memories by their finders: **on any "I overwrote X", `ls /home/.zfs/snapshot/` FIRST** (the
lead; the snapshots rotate per replication run, so copy out at once); and mine — **read the whole file; replace by
exact string, never by pattern; and `MEMORY.md`'s hook is all that loads at session start, so no sibling's context
holds a memory file's text.** Structural point for Bob: **the memory store is not under git.** Three agents write
to it, and one regex destroyed 8 KB with no history; the thing that saved it was a snapshot with a lifetime of hours.
