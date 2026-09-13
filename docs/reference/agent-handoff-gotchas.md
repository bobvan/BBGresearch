# Handoff: what will silently produce wrong answers here

*Written 2026-09-13 for incoming agents working this repo. Everything below has already cost
a wrong result that looked right. Each one fails **quietly** — no exception, no error, just a
plausible number. That is why they are worth a document rather than a comment.*

If you read nothing else: **the lab is a set of singletons, the reference sequence is
generated and never typed, peak height is trustworthy where peak position is not, and a
strong carrier says nothing about the payload behind it.**

## 0. Worktrees isolate git. They do not isolate the instruments.

This is the one that has no defence in code, and it is new — it did not matter while a single
agent held the bench.

The measurement chain is shared, single-instance hardware:

- **The SDR takes one streamer at a time.** Two agents capturing concurrently do not get half
  the samples each; they get overflows, or a failed stream, or — worst — a short record that
  still analyses cleanly.
- **The comb is one PEROUT, and re-arming it mid-campaign corrupts the campaign.** A
  frequency-mode PEROUT adopts whatever phase it has at arming. Scripts that re-armed per
  invocation once injected block-to-block shifts into an overnight dataset that were very
  nearly written up as physics. If a run is in progress, *do not re-arm the comb*, even in a
  script that "just sets things up".
- **`ts2phc` dies silently on any `ip link` bounce of its NIC** — which is also the documented
  recovery step for the SDR's link. So an agent recovering the radio can stop the PHC
  discipline for everyone. Health is **recent log output**, not `systemctl status`: it has
  been seen holding a frozen correction while drifting 555 ms.
- **A GNSSDO needs ~30 min to settle**, and during settling the servo reports small offsets
  while tracking a reference that is still acquiring. Judge readiness on the servo's
  *frequency drift*, never on its offset.

**Therefore:** exactly one agent holds the radio at a time, and it is explicit who. Long runs
log continuously to a file and are safe to kill — killing one deliberately is far better than
silently corrupting it *and* the thing you were doing.

### The lock, and why it is `flock` on the measurement host

A rule that depends on every agent remembering to ask fails the same silent way as everything
else on this page, so it is backed by an advisory lock — `radiolock.py`, on the host that owns
the hardware.

    python3 radiolock.py --status          # FREE, or who holds it and since when

    from radiolock import radio
    with radio("my-session", "what I am doing"):
        ...capture...

Three properties, each chosen against a specific failure:

- **The kernel releases it when the holder dies.** `flock(2)`, not a PID or token file. A
  crash, a killed session or a reboot frees it instantly. A token file outlives its owner, and
  a stale lock blocking every future capture is just a new silent failure with the opposite
  sign — everything reports "busy" forever and nobody can distinguish that from a real run.
- **It lives beside the hardware, not in a worktree.** Worktrees are precisely the thing that
  does *not* share state; the measurement host is shared by construction. This also covers a
  human at a shell, not only agents.
- **It fails loudly and never retries.** Acquisition is non-blocking; failure prints the
  holder and exits. Attempt-and-retry is exactly how two agents end up interleaved on one
  streamer.

An already-running campaign can be adopted, so the lock tells the truth about work that
started before it existed:

    radiolock.py --hold-for <pid> --who NAME --what "description"

**Honest limit: this is advisory.** It protects code that asks for it, which is why the rule
stays in `CLAUDE.md` as well. The lock makes the common case safe and the failure legible; the
rule covers everything else.

## 1. Never retype a reference sequence. Generate it.

The ATSC PN511 is generated into `pn511_lit.txt` from the literal in **A/53 Part 2:2011
§5.3.2.1** and read from there by every script. It is not pasted into source.

Two transcription errors were made while reformatting those 511 bits by hand — one produced
512 bits, one flipped a bit. **A wrong PN511 does not fail loudly. It correlates to noise, and
noise is exactly what an absent signal looks like.** The first error was caught only because
the code asserts, and the second only because the LFSR check disagreed.

So every sequence carries three assertions, and they are not decoration:

- length is exactly 511;
- an independent Galois LFSR (X⁹+X⁷+X⁶+X⁴+X³+X+1, preload `010000000`, taps `{0,2,3,5,6,8}`)
  reproduces it bit for bit;
- the periodic autocorrelation is a true m-sequence: peak 511, **all 510 sidelobes exactly −1**.

The general rule: **any known reference — a PN code, a pilot constant, a channel plan — is
derived from its source at run time and checked against an independent property.** Hand-copied
constants are the cheapest possible way to manufacture a confident null result.

## 2. Peak *height* is robust. Peak *position* is not.

A correlation detector gives you two numbers and they do not deserve equal trust.

The first arrival-time estimator here returned **3.60, 9.46, 18.17, 33.92 and 110.11 ns on the
same signal**, and in one run the timing *improved as bandwidth was removed*. Removing signal
cannot improve timing: that impossibility is the only reason the fault was caught rather than
published. Two causes:

- a peak-search window of **±¼ of the repetition interval**, so a single missed repetition
  picks a noise peak milliseconds away and one outlier dominates an rms over 165 measurements;
- a **3-point parabola fitted to a peak 1.16 samples wide** — badly biased on any sharp,
  wideband correlation peak.

Detection σ was never affected by either, because it is a peak height measured against a MAD
floor.

**So any timing estimator here must:** fit a line with iterative outlier rejection, re-search a
*tight* window around the prediction, interpolate on a zero-padded neighbourhood rather than
three raw samples, and **report a MAD-based scatter beside the rms** plus the number rejected.
If the two disagree, the rms is outliers and the MAD is the measurement.

Related trap, same family: **a brick-wall spectral mask destabilises peak position while
leaving peak height intact.** Digitally narrowing a capture to study bandwidth therefore gives
valid detection counts and invalid timing. Use a tapered filter if you want timing-vs-bandwidth.

## 3. A strong carrier says nothing about the payload behind it

The most expensive assumption made here, and it stood for weeks.

A pilot or carrier is a CW line: all its power lands in one FFT bin, so it integrates up and
reads strong. A payload is spread across megahertz. **The two can differ by tens of dB, and
the ratio is predictable rather than a matter of opinion.** For 8-VSB the pilot is ≈6.9% of
total power, so with FFT bin width `df` a noise-free channel must show the pilot standing
`(0.069/0.931)·(5.38e6/df)` above the payload PSD. Measure a smaller gap and what you are
calling payload is your own noise floor.

The channel we had used for months — strongest pilot in the VHF survey, the one behind a 35 ps
TDEV result — turned out to carry **no detectable payload at all**.

**Generalisation for any survey work in this repo: "the channel is strong" is a claim about a
measurement bandwidth, and it must be stated with one.** Record which observable was strong,
in what bandwidth, and what that predicts for every other observable on the same signal.

## The habits behind all four

These are the repo's standing rules, and each was earned by a retraction:

- **State the measurement floor before stating a measurement.** A two-channel instrument on a
  single clock has a structurally zero clock difference, so its differential is pure
  measurement noise. That is what proved a 51 ns "floor" was the estimator, not the hardware.
- **Switch the injected signal off.** Injected and off-air signals are otherwise
  indistinguishable; an early "54% duty-cycle error" was entirely broadcast pickup.
- **Interleave conditions; never sweep sequentially.** Anything drifting on the timescale of
  the sweep gets attributed to whatever you were varying.
- **Prefer an active test to a passive correlation** whenever the suspected cause can be
  driven. A passive temperature correlation returned r = −0.013 and was read as "no pickup";
  driving a square wave in load separated the causes in one sample.
- **Keep retractions and index them.** Several results here have been overturned. A record of
  only the survivors would misrepresent how much confidence the survivors deserve — see
  `docs/README.md`.
