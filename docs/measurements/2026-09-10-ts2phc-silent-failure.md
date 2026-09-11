# A time daemon that ran for 25 hours without servoing anything

**2026-09-10, MadHat.** Found while starting unrelated work. It is recorded because the
failure mode is silent by construction, it invalidates a conclusion drawn the previous day,
and the accident produced a holdover measurement worth keeping.

## What happened

`ts2phc` was `active (running)` with a live PID and a 25.5 hour uptime. It had **logged
nothing for 25.5 hours** — its last output came 43 seconds after it started. The PTP pin it
uses for the external PPS read `func=0` (none): no EXTTS events were reaching it, so the
servo never ran and the frequency correction stayed frozen at the value it happened to hold
at second 43.

**The cause was mine.** During the session I ran an EXTTS diagnostic on that same pin, and
the helper I used resets the pin to `PF_NONE` when it exits. That silently removed
`ts2phc`'s event source. `ts2phc` does not treat "no events" as an error — it simply waits.

`systemctl is-active` said `active`. Nothing in the unit state, the process table, or the
exit code was wrong. **The only symptom was an absence.**

## What it cost

| | |
|---|---|
| free-running interval | ~91 865 s (25.5 h) |
| PHC phase error accumulated | **+555.26 ms** |
| implied average rate error | **+6.04 ppm** |
| frozen correction | −11 113.464355 ppb, byte-identical 25 h apart |
| correction after re-lock | −10 975 to −10 990 ppb |

## This resolves an open question, and not in the method's favour

The three-way on-air comparison recorded an unexplained systematic: the comb implied a
**+0.134 ppm** clock error for the X310, whose clock is GPS-locked and whose true error is
therefore zero. That was attributed to the PHC frequency readback being imprecise.

It was not imprecision. The frozen correction (−11 113 ppb) differs from the correction
`ts2phc` converges to when actually servoing (−10 975 to −10 990 ppb) by **135 ppb =
0.135 ppm** — the same number. **The readback was stale, not noisy.**

The distinction matters: a noisy readback averages away, a stale one does not. The
conclusion that the comb method's accuracy is "capped at ~0.13 ppm by the readback" should
be read as "capped by trusting a readback that was not being updated". With a live servo
that particular error should not be present at all, and the earlier figure needs re-taking.

## The holdover number, and what it says about temperature

A 25.5 hour free-run with a frozen correction drifted **6.04 ppm on average**, while the
correct correction before and after differed by only 0.135 ppm. A frozen-but-correct
correction should have drifted ~0.135 ppm, i.e. about 12 ms, not 555 ms — roughly 45×
less than observed.

So the crystal itself moved several ppm during the period and came back. The obvious
suspect is temperature, and the obvious heat source is the measurement activity itself:
those 25 hours included sustained high-rate SDR capture over the same NIC whose crystal
disciplines the PHC.

**This is a direct, if accidental, demonstration of Bob's point** — that a stable frequency
reading means a stable *temperature*, not a stable clock, and that what matters is tracking
the compensation as it changes. It is also a second instance of a lesson already on record
from the ATSC work: log temperature, or instrument and subject cannot be separated. The
syntonizer written next logs CPU temperature with every sample for exactly this reason.

**Stated as a hypothesis, not a result:** no temperature was logged during the outage, so
the thermal attribution is inference from the arithmetic, not measurement.

## Practice changes

1. **A tool that borrows a shared resource must give it back.** `phcout.py` has been fixed:
   `read_extts` now records the pin's previous function on entry and restores it on exit
   instead of zeroing it, and warns if the pin was already configured for EXTTS on the same
   channel — the signature of another daemon owning it.
2. **Liveness is not health.** For `ts2phc`, health is *recent log output*, not
   `is-active`. The concrete check, which takes a second and would have caught this
   immediately:

   ```
   journalctl -u ts2phc --since -60s | grep -c offset     # 0 means SILENT FAILURE
   ```

   A healthy servo prints one line per PPS (120 in 60 s here, since verbose logging goes to
   both syslog and stdout). Zero, with the unit still `active`, is the failure this document
   describes.
3. **Check the servo before trusting anything derived from the clock.** Several hours of
   comb measurements were taken against a clock nobody was steering.

## Postscript: the same mistake, made again the same night

While tidying up after the overnight run, a leftover monitor process was killed. Its
`finally` block set the EXTTS pin back to `PF_NONE` — and `ts2phc`, which had been restarted
and was healthy, immediately went quiet again: offset lines fell from 2 per second to 0.53
per second, and `SDP2` read `func=0`.

The fix had been applied to `phcout.py` but **not** to `syntonize.py`, which carried the
same cleanup line. Both now record the pin's previous function on entry and restore it on
exit, and warn if the pin was already configured for EXTTS on the same channel.

It is worth recording rather than quietly fixing, for two reasons. The check written up
above caught it within seconds, which is the point of having it. And a lesson documented in
one file does not fix the same bug in another — the tidy-up that triggers cleanup handlers
is exactly when shared resources get stolen, and every tool touching a shared pin needed the
same treatment, not just the one that caused the original incident.

## A fourth mechanism, and this one is in my own recovery procedure

**2026-09-11.** ts2phc went silent again, and the kernel log named the cause:

```
[Fri Sep 11 07:29:31] igc 0001:01:00.0 eth1: NIC Link is Up 1000 Mbps Full Duplex
```

The last servo line was at **07:29:20** — the moment the link went *down*.

**Bouncing the NIC that hosts the PHC resets the igc hardware and clears its EXTTS
configuration.** `ts2phc` keeps running on a file descriptor that remains perfectly valid
and simply never receives another event. Same silent signature as before.

This one is worse than the others because **the bounce is part of the standard recovery for
the X310**, whose control channel wedges regularly and is cleared by exactly
`ip link set eth1 down/up`. The fix for one instrument silently disables the reference for
the other.

It cost a 25-minute measurement. The RF path-delay sweep ran immediately afterwards against
a free-running PHC: the PPS drifted ~11 µs/s, averaged to nothing, and returned positions
scattered from −10 µs to +77 µs at 4–11 σ, where the same measurement minutes earlier had
given 270 σ. Nothing in the run indicated a problem — the captures were clean, the
statistics were computed correctly, and the answer was meaningless.

### What was ruled out on the way

Worth recording, because each looked plausible:

- **`phcout.py` arming/disarming the PPS** — tested directly: `off`, `perout --align`, and
  five rapid off/arm cycles all left ts2phc at a full 20 offset lines per 10 s.
- **Interrupt starvation from X310 streaming** — the X310 shares this NIC, so heavy RX
  might have starved the timestamp interrupts. Tested: 60 s of sustained 25 MS/s,
  1500 Msamples, and ts2phc came through untouched at 1 ns offset.

### Practice

**After any `ip link` operation on the interface hosting the PHC, restart `ts2phc`.**

And the general form, now demonstrated four separate ways: *this daemon fails silently by
construction.* It has no way to distinguish "no events yet" from "no events ever again", so
every measurement that depends on the PHC should check its health, not assume it. The
path-delay script now refuses to start, and stops between sample rates, if ts2phc has not
logged a servo line recently.
