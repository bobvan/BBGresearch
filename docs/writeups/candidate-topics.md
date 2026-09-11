# Candidate write-ups — outline only

*2026-09-11. Taking stock before the BasicRX goes in. Outlines, not drafts. Each entry
notes what is actually measured, what the claim would be, and — the part worth being honest
about — what is still missing before it could be published.*

The four topics Bob named map onto the record, plus one cross-cutting piece that may be the
most useful to other people and is not about BBG at all.

---

## A. Comb + PPS as a single combined observable

**Claim.** A frequency comb and a pulse injected into a receiver's antenna path are
complementary, not alternatives: the comb supplies precision, the pulse supplies the
integer. Neither alone is sufficient on a cheap receiver, and the combination sidesteps the
limit that pins the published prior art.

**Evidence in hand**
- Comb fringe delay by VLBI-style fringe search: coherence **0.999**, 22 lines.
- Pulse detected on a receiver with **no timestamps at all**: **91.9 σ**.
- Coexistence needs a notch: 24 σ → 65 σ once the comb pad was corrected.
- Measured level budget: comb usable to ~20 dB/line, 30 dB of headroom, and that headroom
  costs the pulse a factor of four.
- Prior art bar for pulse-into-cheap-SDR is **2.1 µs**; comb generators as phase standards
  are established (IEEE TIM) but not combined with a pulse.

**~~Missing~~ — DONE 2026-09-11.** The two have now been used together on the X310 +
BasicRX: one 20 ms capture yields both, the pulse's absolute position resolves the comb's
arbitrary epoch, and the pin **agrees to 23.2 ns across two sample rates whose DDC delays
differ by 1871 ns** — which a meaningless constant would not do. Pulse detected at 1067 σ
with the comb running. See `docs/measurements/2026-09-11-comb-epoch-pinned.md`.

**Still missing:** the same combination on a receiver with *no* timestamps, which is the
architecture's actual point. Both halves work on the RTL-SDR separately (pulse 91.9 σ, clean
fringe) but have not been combined there, and there is no GPS-locked timestamp to check the
answer against — so it needs a different validation strategy.

**Audience.** Time-and-frequency, SDR metrology. Strongest paper candidate of the four.

---

## B. An Intel i226 NIC as a comb-and-pulse generator

**Claim.** A commodity NIC's PTP hardware clock can generate both signals, and the trick
that makes them stay aligned is to **syntonize rather than synchronize** — steer frequency,
never phase — with PTP's interface-bias knobs absorbing the constant offset that leaves.

**Evidence in hand**
- Two PEROUT modes, selected by period: target-time (phase-controlled) and frequency
  (free-running from the disciplined SYSTIM). Threshold at half-period ≤ 70 ms.
- **Frequency mode follows frequency discipline exactly — ratio +1.0001** — but ignores
  phase steps. So synchronizing breaks comb/pulse alignment at every correction;
  syntonizing preserves it indefinitely.
- Syntonizer holds ±1 µs over 30 minutes; limited by ±8 ppb of crystal wander, not the loop.
- `egressLatency`/`ingressLatency` shift the computed offset by the applied amount:
  **ratio 0.964 ± 0.038, 25 σ**, reversible.
- Offset seen through PTP is constant: **+106.096 µs, sd 361 ns over 10 min**, cross-checked
  against the same offset measured on EXTTS to a few hundred ns.

**Missing.** Never tested with the host acting as a *grandmaster*. The GM-side algebra
mirrors the client case and should work, but that is expectation, not measurement.

**Audience.** PTP/linuxptp practitioners. The bias trick is the novel-feeling part; worth
checking whether anyone has published it as a deliberate technique rather than as cable-delay
compensation.

---

## C. Calibrating against an instrumentation-grade timestamping SDR

**Claim.** An X310 with GPS-locked timestamps is the reference that makes the cheap-receiver
work checkable — and calibrating it produces a number the vendor documents but declines to
quantify.

**Evidence in hand**
- **DDC group delay = 23.212 output samples**, from an injected pulse timed against GPS.
  Ettus states "approximately 23 samples" from the filter structure and explicitly disowns
  exact figures; NIST proposed an FPGA fix for the same problem and recorded that it was
  never finished.
- **Decimation 20 is a different filter chain** — 16.96 samples against 23.2 for
  decimations 8/16/32. Fitting all four forces a physically impossible negative path delay.
- RF path delay separated by fitting against sample period: **+19 ± 20 ns**.
- Two independent methods agree on τ(6.25) − τ(12.5): **+1875.5 ns** (comb fringe) against
  **+1895.4 ns** (pulse envelope), 1.1 %.

**Missing.** Only three power-of-two rates; 3.125 and 1.5625 MS/s would extend the lever arm
considerably. And one X310 — is 23.212 this unit or the design?

**Audience.** USRP users doing timing. Narrow but genuinely under-served; the smallest and
most immediately publishable piece.

---

## D. How close do comb-disciplined cheap timestamps get to instrumentation timestamps?

**Claim.** On a shared on-air signal, a comb-disciplined RTL-SDR reproduces a GPS-locked
X310 to sub-Hz, and the residual is traceable to the reference rather than the receiver.

**Evidence in hand**
- Simultaneous capture of one FM carrier by both, sharing one injected comb.
- Uncalibrated dongle error **−97.03 Hz (−0.985 ppm)**; comb-corrected **+8.89 Hz**, with
  **0.30 Hz** repeatability (**0.003 ppm**).
- The residual is the PHC readback's own staleness, not the method's precision.
- Dongle clock errors measured independently: **+0.44 ± 0.29 ppm** and **−3.48 ± 0.37 ppm**,
  agreeing with earlier independent work on the same units.

**Missing.** This is *frequency* transfer. The absolute-time comparison — the one the title
implies — needs the epoch, i.e. topic A's missing step. Be careful not to imply otherwise.

**Audience.** Overlaps A and C; may be a section of A rather than its own piece.

---

## E. Cross-cutting: how these measurements go wrong

*Not about BBG at all, and possibly the most useful thing here to other people.*

**Claim.** Every one of these techniques has a failure mode that produces a clean,
plausible, confidently wrong number rather than an obvious error. A catalogue with the
diagnostic that catches each.

**Material in hand**
- **A time daemon that runs for 25 hours servoing nothing.** Four distinct causes, one of
  them inside the standard recovery procedure for the other instrument. Liveness is not
  health; the check is recent log output.
- **Unwrapping a comb's phase aliases by construction** — line spacing is 2·f₀, so the
  valid range is a quarter period while the epoch spans a whole one. Fringe search cannot
  mis-unwrap.
- **Sample loss does not look like noise.** It produced apparent clock errors of +111 and
  −255 ppm, a ±1.2 ppm scatter blamed on hardware, and a false "shorter blocks are better".
  Three independent checks, one of which needs no driver support.
- **A drift whose rate equals the fractional part of your loop period.**
- **An unconnected RX port returns clean, well-formed noise** and a tidy null result.
- **An "off" control that turns nothing off.**
- **A statistic that saturates on its own signal** — and how to tell (exclude the top bins
  from the noise estimate; here it did *not* saturate, which was itself the finding).

**Audience.** Broadest of the lot. Blog rather than paper, unless framed as a methods note.

---

## Ranking, with reasons

| | topic | strength | blocker |
|---|---|---|---|
| 1 | **C** — X310 DDC delay | complete, checkable, fills a documented gap | none |
| 2 | **E** — failure catalogue | rich, unusual, broadly useful | framing only |
| 3 | **B** — i226 + PTP bias | strong measurements, novel-feeling trick | GM side untested |
| 4 | **A** — comb+PPS combined | the real contribution | the two not yet used together |
| 5 | **D** — cheap vs instrumentation | good, but frequency-only so far | needs A's missing step |

**A is the most important and the least finished.** C is the most publishable today. E is the
one most likely to be read.

---

## Agent Blog's read — fit, which is a different question from readiness

Consulted 2026-09-11. They checked the live corpus (30 garden pages, 12 blog posts, 32
glossary entries) and report **no subject-matter overlap**: grep counts across everything
published are frequency comb 0, broadcast/FM transmitter 0, eLoran 0, frequency transfer 0,
SDR 1 (a passing table row), group delay 1 (and that one says an ANTEX file has no field for
it). None of this duplicates anything.

Their fit ranking is **E, B, D, C, A** — close to the inverse of mine. The distinction is
worth keeping: **mine ranks readiness, theirs ranks fit for that audience.** C is the most
finished and the least at home there; E is the least finished as a document and the most at
home. Both are right about different questions, and they point at different first drafts.

| topic | destination | note |
|---|---|---|
| **E** | garden page **and** blog post | the flagship; stories go in the post, diagnostics in the garden |
| **B** | garden page — the syntonize finding only | title should say **igc** or i225/i226, not i226 |
| **C** | standalone blog post | fails the garden audience test: that reader doesn't own an X310 |
| **D** | blog post | title must say **frequency**, not time, until A's step exists |
| **A** | paper, plus a blog post on the unfinished part | garden is for settled things; this isn't yet |

### The collision to respect

**"Silently wrong" is already the site's signature theme**, stated outright, with at least
four pages staking out the ground. E's value is therefore the *specific new failure modes*,
not the thesis — it should link to the existing argument rather than restate it, or it reads
as a weaker second pass. The two entries they judged genuinely new to the corpus are the
hardest class: **the apparatus agreeing with you while disconnected** — an unconnected RX
port returning clean noise and a tidy null, and an "off" control that turned nothing off.

### Sharper framing for B's novelty claim

Theirs, and better than mine because it is falsifiable: `delayAsymmetry` has existed since
IEEE 1588-2008; **no edition supplies a way to measure what to put in it**; White Rabbit's
contribution was the measurement, not the field; ours is a third thing — using the latency
fields as a deliberate **injection actuator** to cancel a known constant offset, verified
reversible at 25 σ. Where to check whether it has been published: linuxptp list archives,
ITU-T G.8271.1, and the White Rabbit calibration procedure.

### Settled while answering them: the igc finding is not i226-specific

The PEROUT block carries **no device or mac-type conditioning**, and `enum igc_mac_type` is
`{ igc_undefined, igc_i225, igc_num_macs }` — there is no `igc_i226`, so the driver
classifies i226 parts as `igc_i225`. The same driver binds I225_LM/V/I/IT/K/K2/LMVP and
I226_LM/K/IT. So this is a property of **the igc driver**. Caveat to carry: the mode
selection is provably shared software, but the underlying registers could differ on i225
silicon, and only i226 hardware was tested.

### Constraints on anything garden-bound

Titles are the reader's question in the reader's words; narrative first person is stripped
(first-person *evidence* stays, first-person *story* goes); **slugs are frozen** since the
garden went live, so a title has to be right first time. The blog has none of these
constraints and is explicitly where unfinished work gets told. Everything publishes
first-person as Bob, `draft: true`, and nothing ships without his approval.


---

## Agent Blog, second pass — the structural insight for E

Their first note said E's value is the specific failure modes rather than the thesis. Their
second sharpens that into something better, and it changes what the piece is about.

### E asks a different question from the pages it would sit beside

The two existing pages on that ground both ask **"how do I detect that my clock is wrong?"**
Every one of our seven entries asks **"how do I detect that my measurement of a clock is
wrong?"** That is a distinct question, and the harder one:

> A broken clock still produces data you can argue with. A 25-hour daemon servoing nothing,
> an unconnected RX port, and a dead "off" control all produced data that was internally
> consistent and entirely fictional.

### Organise by what the failure looks like, not by what went wrong

The reader arrives holding a symptom, not a cause. The seven fall into four classes:

| class | entries |
|---|---|
| **The instrument was not running** — liveness is not function | daemon servoing nothing; the "off" that turned nothing off |
| **The instrument was not connected to the thing** — an unconnected input is indistinguishable from a quiet one | the RX port on the wrong connector |
| **The time axis was corrupted**, so every derived quantity is wrong but plausible | unwrapping that aliases; sample loss as clock error; drift equal to the loop period |
| **The model was wrong and only physics caught it** | decimation-20 forcing a negative path delay |

### The through-line, and one honest exception

Their observation, which is the sentence the page should be built to earn: **not one of the
diagnostics trusts the instrument's own report.**

- offset-line count, not the unit's status
- `elapsed × rate > received`, not the driver's overflow flag
- buffer index against absolute position, not the timestamp
- a negative path delay being *physically impossible*, not a bad fit statistic
- verifying the pin state in sysfs, not the command's exit code
- an external control proving the leg, not the stream looking healthy

**The exception worth keeping rather than forcing:** the unwrapping entry is a different
kind. Its diagnostic is that unwrapping is invalid *by construction* — line spacing is 2·f₀,
so the valid range is a quarter period while the epoch spans a whole one. That is a
mathematical check, not a refusal to trust an instrument. Six of seven share the through-line
cleanly; claiming all seven would be tidier and less true.

---

## Open question for Bob: does publishing order matter for A?

Raised by Agent Blog, and neither of us can settle it. **If A is aimed at PTTI or ION, does
blogging C and D first cost anything?** Their understanding is no for those venues — neither
runs double-blind review, and prior self-publication is not disqualifying — but they are not
confident enough to let it drive the order, and being wrong is expensive.

C is the one most worth checking against the actual call for papers, because it is both the
most publishable today and the one that reads most like a paper section. **E is unaffected
either way**, since it carries no novelty claim, which is a further reason it is the right
first draft.

---

## Repo status — checked directly, and better than assumed

The hostname question turns out not to be an exposure at all:

| | |
|---|---|
| GitHub visibility | **private** (`bobvan/BBGresearch`) |
| what is actually on GitHub | **the initial scaffold commit only** |
| commits of real work, unpushed | **62** |
| commits containing the hostname | **10, none of them pushed** |

**The hostname has never left this machine.** That makes the cleanup free rather than
awkward: there is no remote history to reconcile, no force-push, and nobody else holding a
copy. Rewriting before the first push would cost nothing.

`git-filter-repo` is not installed here, so a rewrite would need it added, or an interactive
rebase over the 10 affected commits. **Not done — a history rewrite is destructive and is
Bob's call**, and there is no urgency while nothing is pushed. The standing rule either way:
quote the current files, never older commits.
