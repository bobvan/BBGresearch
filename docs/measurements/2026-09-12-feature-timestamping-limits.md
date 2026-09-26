# Why broadcast time-station *features* cannot be timestamped precisely

**2026-09-12, overnight.** The results matrix had one empty row: an **unambiguous feature**
timestamp — an eLoran zero crossing, a WWV modulation edge — as opposed to the carrier-phase
timestamps everything else rests on. This is the attempt to fill it, and the answer is mostly
negative in an informative way.

## WWV's own markers are too weak, by a wide margin

The carrier is strong: **56 dB** on the dongle at 10 MHz. Its modulation is not.

| feature | what it is | result |
|---|---|---|
| second tick | 5 ms of 1000 Hz, every second | **< 2 σ in one second.** Folding 20 s reaches only ~2–3 σ, and the peak lands at a random place in the second |
| 100 Hz BCD subcarrier | continuous, gated per second | ~4 σ in a 20 ms bin; **position moves between minutes** (+400, +400, +460 ms) because it is *data* |
| minute marker | 0.8 s tone | not distinguishable from the BCD structure here |

So the strongest thing in WWV's audio is the time code, and it is a once-per-second feature
of a few sigma whose edges are bounded by the 100 Hz subcarrier's own bandwidth — about
10 ms. Even with perfect SNR that caps a single edge near the millisecond.

**Against 2–12 ns from the same signal's carrier phase, that is a factor of roughly 10⁶.**
The gap is set by how the signals were designed, not by our receivers: a time station spends
its bandwidth on being decodable in a narrow channel, and sharp edges cost bandwidth.

## WWVB: strong on the dongle, invisible to the X310

WWVB at 60 kHz is 70 kW and its markers are amplitude steps once per second — on paper the
easiest feature available.

| receiver | WWVB at 60 kHz |
|---|---|
| RTL-SDR, direct sampling, 250 kS/s | **53 dB over median — the strongest line in the window**, above even the comb |
| X310 + BasicRX, 12.5 MS/s | 12.4 dB, against 9.8 dB at a 40 kHz noise reference — i.e. nothing |

BasicRX is a passive board with no gain ahead of the ADC, so it has no LF sensitivity. **That
rules out a three-way comparison at 60 kHz with this hardware** — there is no X310 reference
to compare against. Worth knowing before anyone plans LF work around the X310.

## A fold that lied

An early WWVB fold appeared to show the code beautifully — carrier at 0.99 dropping to 0.70,
recovering at 200/500/800 ms, reproduced across three captures. It was an artefact. That fold
ran at a **non-integer period from the record start**, where `idx = arange(n) % period`
followed by truncation gives uneven bin occupancy, and the uneven occupancy has structure of
its own. Re-folding the same data **referenced to the comb+PPS epoch**, at the true rate,
produced a flat profile: no code.

The lesson generalises past this measurement: a fold whose period does not divide the record
evenly can manufacture exactly the periodic structure you were hoping to find. Reference the
fold to a physically meaningful epoch and check that the structure survives.

## What the injected pulse does, by contrast

The same captures give the injected PPS at **175–577 σ** in a 1.2 MHz band at LF, against
**7 σ** in a 2.4 MHz band at 10 MHz. The bandwidths and centres differ so this is not a
controlled comparison, but the direction is not in doubt and follows from a pulse's spectral
density falling with frequency.

**This is a design input, not a curiosity.** The coarse rung of the ambiguity ladder — the
thing that picks which comb cell — works best at the *bottom* of the spectrum, which is
where the ladder already puts it. And it argues the opposite way for VHF: at 10 MHz the
pulse was already marginal at 7 σ.

## Consequence for BBG

The ladder cannot be closed with broadcast time-station modulation. Three options remain, and
only the first is ours to control:

1. **The injected pulse**, which is strong, sharp and local — what the design already assumes.
2. **A signal designed with sharp features** — eLoran's pulse envelope, or ATSC's sync. eLoran
   remains the interesting case because its 100 kHz carrier inside a fast-rising pulse is the
   two-rung problem in miniature.
3. **More coherent integration**, which buys √T and therefore cannot close a 10⁶ gap.

The matrix row stays open, but it is now open for a quantified reason rather than an
unexamined one.

---

## Headline figure, added 2026-09-25 when the distilled memory graduated here

Broadcast time-station **modulation** cannot be timestamped better than ~ms — a **10⁶ gap below carrier
phase**. Concretely: **WWV ticks come in below 2 σ**, and WWVB is inaudible to the BasicRX.

The `< 2 σ` detection strength is what turns "modulation is worse" into "modulation is not usable", and
it was absent from this page.
