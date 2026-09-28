# Handoff: what will silently produce wrong answers here

*Written 2026-09-13 for incoming agents working this repo. Everything below has already cost
a wrong result that looked right. Each one fails **quietly** — no exception, no error, just a
plausible number. That is why they are worth a document rather than a comment.*

If you read nothing else: **the lab is a set of singletons, the reference sequence is
generated and never typed, peak height is trustworthy where peak position is not, and a
strong carrier says nothing about the payload behind it.**

## Index by the claim you are about to make

*Added 2026-09-14, for a specific reason. Three times in two days the applicable rule was
already written here and was not reached for. Caleb diagnosed why: **every rule below is
indexed by the situation that taught it** ("when you sweep a condition…", "when you use
`pgrep`…"), and a rule indexed by its setup only fires when the setup looks familiar. A clean
overnight baseline does not resemble a noisy afternoon with a splitter on the bench. **A rule
indexed by the question you are asking gets reached for.** So: find your claim, not your
apparatus.*

| If you are about to say… | Ask first |
|---|---|
| "this is a **floor** — it doesn't average down" | Was the suspected cause *driven*? A flat TDEV is equally the signature of a stationary interferer (§6). Stationary load makes pickup look like a floor. |
| "**it reproduced**, so it's real" | Reproducibility separates a real effect from *noise*, never from a *constant artifact* (§6). |
| "**A is better than B**" | Is that quantity an output *error* or an input *effort*? Effort gets larger as things improve (§4). |
| "this channel is **strong** / usable" | Strong in what bandwidth? A carrier says nothing about the payload behind it (§3). |
| "the **test confirms** my hypothesis" | Does its *shape* agree, or only its headline? Whole-cell quantisation once "confirmed" a mechanism that predicts a uniform spread. |
| "these two runs are **comparable**" | Interleaved or sequential? Anything re-armed, re-latched, or reconfigured between them? |
| "the **run started** / finished" | Wait on an artefact, never a process match — `pgrep -f` matches its own command line. |
| "this **timing number** is real" | Peak *position* is not peak *height*; brick-wall masks destabilise position; never do ns arithmetic on an absolute Unix epoch. |
| "the reference **sequence** is right" | Generated from the spec at run time, or typed? A wrong PN correlates to noise and looks like an absent signal (§1). |
| "**nothing else** is using the hardware" | Check the lock. Worktrees isolate git, not instruments (§0). |
| "every **indicator is green**" | Do any of them watch the *procedure*? Ours watch the signal, and the procedure is what has failed (§5, and the whole page). |
| "this quantity is **quantized at Q**" | Did you exclude zero? **Zero is a multiple of everything**, so any distribution peaked at zero shows spurious divisibility by every candidate Q. Test the non-zero values, and check that ±Q *exceeds* ±(Q−1) — a real grid elevates its own multiples, an artifact does not. |
| "this is **irreversible** / the window is closing" | **Which event actually causes the harm?** Not necessarily the one that feels like the point of no return. We spent hours arguing for a history rewrite on the premise that pushing was irreversible — the repo is *private*, so the costly flip is private→public, and the push exposed nothing. The asymmetry was real and attached to the wrong event. |
| "**that rule doesn't apply here** — this is a different situation" | Is the **invariant** the same? A rule filed under the conditions that taught it will not fire under conditions that look different. This has now failed twice in the same shape: *interleave every condition* was written down for days and still was not applied to a reference swap, because a hardware swap does not look like a swept condition. **File a rule by the invariant it protects, not by the apparatus that produced it** — which is what this whole index is for. |
| "the control says **it did not move**" | What movement could it have RESOLVED? A control whose noise floor sits above the effect it controls for can only ever return "absent" — *a control that cannot fail is not a control.* An "even harmonics absent" result here could not have seen even harmonics 19 dB below its own odd lines, and they were there. State the detection floor beside every null. |
| "a figure from **another project/part** applies here" | Is the quantity **architectural** or **physical**? A tick size follows from a clock rate and transfers across a part family; capture-path noise is silicon, board and routing, and does not. Ask which kind you are borrowing before borrowing it. |
| "the **floor will average down**" | Only if the errors are independent. A quantizer whose grid is *coherent* with the signal gives a standing bias no averaging removes — and white PM must show TDEV falling as τ^−½, so a flat TDEV falsifies the averaging model outright. |

## 0. Worktrees isolate git. They do not isolate the instruments.

This is the one that has no defence in code, and it is new — it did not matter while a single
agent held the bench.

The measurement chain is shared, single-instance hardware:

- **The SDR takes one streamer at a time.** Two agents capturing concurrently do not get half
  the samples each; they get overflows, or a failed stream, or — worst — a short record that
  still analyses cleanly.
- **The comb is one PEROUT — but re-arming it is NOT the hazard we thought.** *Corrected
  2026-09-14.* Arming a frequency-mode PEROUT whose period divides one second is
  **deterministic**: 15 interleaved armings span 6.8 ns out of 15625, and a KS test rejects
  uniformity at p = 1.8×10⁻⁵. The block-to-block shifts once nearly written up as physics were
  **cell-selection slips driven by weak pulse detection**, not arming phase — they moved in
  *whole cells*, which an arbitrary phase cannot do. The rule that replaces it is a startup
  assertion, `1e9 % per_ns == 0`. **The 1 Hz pulse on pin 0 is a different case and still wants
  `--align`** — see [folding a pulse](folding-a-pulse-against-absolute-time.md).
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

### The lock, and why it is `flock` on the measurement host — one holder **per radio**

A rule that depends on every agent remembering to ask fails the same silent way as everything
else on this page, so it is backed by an advisory lock — `radiolock.py`, on the host that owns
the hardware.

    python3 radiolock.py --status          # every radio on the bench, FREE or who holds it

    from radiolock import radio
    with radio("my-session", "what I am doing", resource="addr=..."):
        ...capture...

`flock` is per-file, so N radios are N lock files and N independent holders — the mechanism
scaled to a multi-radio bench without changing. Three properties, each chosen against a
specific failure:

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

Three further decisions, each trading convenience for a loud failure:

- **Naming a radio is always required** — not "required once there is more than one". A rule
  that only bites later is one nobody has practised when it starts to matter, and the failure
  it prevents (taking the wrong radio's lock) is silent. Unconditional means a four-radio
  bench needs no behaviour change and nothing remembered.
- **The vocabulary is committed; the wiring is not.** `tools/radios.json` names devices and is
  shared by every worktree. Addresses, serials and absolute paths are site configuration and
  live in a local map on the measurement host — this repo goes public.
- **Prefer `resource=` to `device=`.** A script that *declares* `"usrp"` and then opens a
  different USRP is unprotected, silently. Resolving the lock from the same string the script
  hands the driver removes the gap between what it claims and what it touches. Every capture
  script here now uses one constant for both.

**Honest limit: this is advisory.** It protects code that asks for it, which is why the rule
stays in `CLAUDE.md` as well.

**And the call sites are the real work, not the lock.** Auditing this bench found **94 scripts
that open the USRP** — the seven recently-written ones were locked and the other 87 were not.
A new agent running any legacy script would have bypassed the lock entirely and silently. All
94 now acquire before opening. The lesson generalises: *adding an enforcement mechanism is the
small half; finding every path that predates it is the large half.*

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

## 4. A quantity that gets *larger* when things get *better* is not an error metric

Two references were compared on the scatter of their `ts2phc` **frequency correction**, and
the one with the larger scatter was reported as worse. That is the wrong axis entirely: the
frequency correction is the servo's **control signal**, not its residual. A loop working
harder and succeeding produces *more* correction activity and *less* offset.

**The tell is the pairing:** larger frequency sd *alongside* smaller offset sd. No error
metric behaves that way.

A colleague on a neighbouring project keeps the same rule one level out — *a disciplined
clock's correction series is servo tracking error, not oscillator noise; never A/B it against
a free-running one* — with its own diagnostic signatures (offsets near 1e-15, bounded phase,
ADEV falling as 1/τ: the fingerprints of a control loop rather than a physical oscillator).
Both are the same mistake, and both are caught by asking **which direction does this number
move when the system improves?**

Generalised: before comparing two systems on any quantity, check that it is an *output error*
and not an *input effort*. Effort metrics — correction magnitude, retry counts, iterations to
converge, gain applied — all get worse-looking as the thing they serve gets better.

## 5. Build the reference at the frequency you can HAVE, not the one you asked for

`phcout` programs a PEROUT period as an **integer number of nanoseconds**, so most requested
frequencies are not the frequency you get. Asking for 450 kHz yields `per_ns = 2222`, which is
**450045.0 Hz** — 45 Hz out at the fundamental and 540 Hz out by the twelfth harmonic. An
analysis that places its comb lines at the *requested* frequency is then correlating against
lines that are not there: coherence collapsed to 0.68 at 450 kHz against 0.97 at 32 kHz, which
reads exactly like a weak signal rather than a modelling error.

Always derive the line frequencies from `1e9 / per_ns`, never from the requested value.

This is the same family as an earlier one: a **64 kHz comb is silently +64 ppm**, because its
half-period of 7812.5 ns is not expressible in integer nanoseconds. Both failures hide inside a
fitted scale factor and look like poor SNR.

**A corollary, and the rule that makes the whole class go away:** require
`1e9 % per_ns == 0` as a *startup assertion*. It guarantees the requested frequency is
realisable exactly, that a comb edge lands on every whole second, and therefore that comb−PPS
is structurally pinned. See [the PHC design note](../design/phc-phase-vs-syntonization.md).

## 6. A flat TDEV is the signature of a floor **and** of a stationary interferer

They are indistinguishable from the curve alone, and this project has already mistaken one for
the other once. `2026-09-09-pickup-vs-oscillator.md` records a TDEV **flat from 15 to 90 s** and
calls that "the signature of a floor" — then moves the splitter away from the processor, idles
the host, and watches it **fall 57 → 28.6 ns**, which is measurement noise averaging down as it
should. Driving the suspected cause settled it in one test: a five-minute square wave in host
load stepped the scatter **2.9× within a single 15 s sample** of the load edge, far too fast to
be thermal.

**So a "floor" measured under stationary load is not yet a floor.** Continuous streaming at a
constant cadence makes load stationary *by construction*, which is exactly the condition under
which pickup imitates a floor.

### And reproducibility does not rescue it

This is the part that is easy to get wrong, because reproducing a number feels like the strong
form of evidence:

> **Reproducibility distinguishes a real effect from noise. It does not distinguish a real
> effect from a constant artifact.**

A persistent interferer reproduces across days exactly as a physical floor does. The same 2.8 ns
appearing on two different days is consistent with both, and discriminates neither.

**The test is always the same one:** drive the suspected cause and see whether the number moves.
That rule was already written down here — *prefer an active test over a passive correlation
whenever the suspected cause can be driven* — which makes this the third occasion in two days
where the applicable rule existed and was not reached for. The pattern is worth more than the
instance: **a rule is reached for when the situation resembles the one that taught it**, and a
clean overnight baseline does not resemble a noisy afternoon with a splitter on the bench.

## The habits behind all seven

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

## Chain the check and the commit with `&&` in the SAME command, or the check is decoration (2026-09-28)

Three times in one night (Survey) plus twice for the lead: a script asserts an anchor or renders a table on one line, the
`git commit` sits on the next line or after a `;`, and the failing assert never gates the commit — the edit silently did not
happen while the commit (of whatever else was staged) went through and the agent reported "landed". The lead's variant: a
Python heredoc whose `assert old in s` failed, followed by `git add … && git commit` on a separate line, so the commit carried
the other files and the checklist pointer it was named for was absent (`7157605` had to redo `b02d381`'s pointer). Rule: **one
command, `check && edit && commit`**, so a failing check stops everything after it; and after any "landed", `git show --stat`
the commit and confirm the file you meant to change is in it. Same family as *safeguards that never fire*: a check whose failure
cannot stop the action it guards is not a check.
