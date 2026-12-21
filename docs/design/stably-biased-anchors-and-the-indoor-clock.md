# Stably biased anchors and the indoor clock: what they remove, and what they cannot

*The lead, 2026-12-17, at Bob's request. Design reasoning, not a result: marks are **[M]** measured (source cited),
**[D]** derived, **[A]** assumed. Terms: [`GLOSSARY.md`](../../GLOSSARY.md) *Stably biased*, *SoOP time code*,
*SigNetCorr*, *Ambiguity resolution chain*. The test proposed at the end is planned in
[`timehat-cold-start-from-bbgnd-experiment.md`](timehat-cold-start-from-bbgnd-experiment.md).*

## The question

Bob, 2026-12-17: *could stably biased time anchors remove the need to carry a running clock into a site with no GNSS
signal? Could they help both the clock that never hears GNSS and gets its time over a network, and the carry-in case?*

## Short answer [D]

**They remove the need to carry a clock in order to resolve the signal's integer. They cannot remove the one quantity each site
must calibrate for itself: the delay from the transmitter to its own antenna.** And the anchor in the right precision class
for the 20 ns target, ATSC 3.0, has been measured to step, so the bias must come from a network that keeps measuring it,
never from a value learned once.

## What an indoor clock needs

[`indoor-commissioning-alternatives.md`](indoor-commissioning-alternatives.md) splits it into two things, and today a
carried clock supplies both:

1. **The integer:** which cell (or which second) a fine measurement belongs to. A fine observable such as an ATSC 1.0
   PN511 field sync (a 24.2 ms cell) or a carrier phase is ambiguous until something coarser, and right, resolves it.
2. **The site's constant:** the delay from the transmitter to this clock's samples. It has three parts:
   - the straight-line path, computable from surveyed positions (3 m of position error is 10 ns) [D];
   - the receiver's delay after the injection point, which the watermark measures in every capture
     ([`watermark-timestamping-introduction.md`](../reference/watermark-timestamping-introduction.md));
   - the excess delay through the building (penetration and multipath), which nothing outside the site can supply.

## What a stably biased anchor supplies [D]

A stably biased anchor is a **labeled mark**: a time code stamped on a frame edge, both on one transmitter clock. Its
label is wrong by a large amount, but that amount belongs to the transmitter, so a clock that has UTC can measure it once
and publish it (a SigNetCorr), and the measurement serves every receiver. With the published bias:

- **The integer disappears at every level the anchor covers.** The label says which frame and which second; there is no
  cell to resolve, so no carried clock and no NTS anchor are needed for it.
- **Recovery is automatic.** After a power cut or a reception outage the clock reads the label again; nothing has to be
  re-commissioned.
- **The watermark's own integer is not the anchor's to remove.** The comb cell (15.625 µs) that places the samples in
  time still comes from the clock's own injected PPS, carried to the capture by an unbroken sample count, or from an
  anchor good to a few µs; the anchor removes the SIGNAL's integers, not this one (Caleb).
- **The site's constant is untouched.** The anchor transfers the transmitter's time to the antenna; the path from there
  to the samples is still this site's to know.

## The two cases

**The clock that never hears GNSS** gains the most. It needs the published bias (from the network) and its own
constant: the path from surveyed positions, the receiver from the watermark, and the building excess as its error. If the
building excess is small against 20 ns, it needs no carried clock at all. Whether it is small is not measured [A].

**The carry-in case** keeps a carried clock, but its job shrinks:

- Today it must hold a **carrier integer** through the walk inside (a few ns at VHF); only rubidium has been shown to
  ([`indoor-commissioning-alternatives.md`](indoor-commissioning-alternatives.md), Alternative A).
- With a labeled anchor it only has to measure the **building excess, once**, to the accuracy target. Losing track on the
  way in costs nothing, because the label brings the integer back.
- After that one visit the site never needs it again.

## What the evidence says [M]

| anchor | precision class | stability of the bias | source |
|---|---|---|---|
| **ATSC 3.0** time field on the frame edge (WBBM-TV, RF 12, Chicago) | ns: between steps, arrival against GPS held to about 15 ns rms over 5 h (16 epochs of 5 s) at one site; 3–10 ns per frame within a capture | **steps:** +3.55 s between 11-11 and 12-17, +38.0 ms between 16:21 and 16:41Z on 12-17. The 38.0 ms step moved the emission, with the labels on one grid; of the 3.55 s, at least the sub-frame part did (whole frames cannot be told from a relabel) | Survey, 2026-12-17; GLOSSARY *Stably biased* (corrected) |
| **DAB** FIG 0/10 on the frame (London) | sub-µs: a clock steered from another site's DAB observations held 0.63 µs rms for 8.25 h | code constant to 0.05 ms for 7 days at two sites | [`2026-12-12` London page](../measurements/2026-12-12-london-remote-gnss-steering-a-clock-from-another-sites-dab-observations.md); [`2026-12-16`](../measurements/2026-12-16-soop-time-codes-chicago-and-london.md) |
| **HD Radio** L1 frame edge (Chicago) | µs: ~~6 of 17 stations within 4 µs over 8 h~~ 6 of the 16 stations with a residual within 4.1 µs over 8 h (4 within 1.5 µs); others wandered up to about 125 µs *(corrected 2026-12-21, Survey's check: 90.1's licensed site was not matched, so it has no residual, and 107.5 is 4.1 µs)* | edges 0.07–0.73 s from the nearest GPS frame-grid point (~~all 17~~ 16 of 17; corrected 2026-12-21), and the ALFN label wrong by whole hours plus 15–19 s on most GPS-locked stations; one station's label and edge stepped together; one night at one site | GLOSSARY *Stably biased*; Survey, 2026-12-17 |

Read across the rows [D]:

- **Only ATSC 3.0 is in the precision class of the 20 ns target**, and it is "constant between steps", not constant.
  It can serve only through a SigNetCorr that GNSS clocks keep re-measuring, published with its age and a step detector
  (Caleb's rule, now in the GLOSSARY). A step as large as 38 ms is visible to the indoor clock on its own, because its
  oscillator holds far better than that over minutes; a step of a few ns is not, and only the network sees it.
- **DAB and HD Radio are a broadcast coarse link.** Even the HD Radio stations that wander by about 100 µs resolve a
  PN511 field (half-cell 12 ms) with two orders of magnitude to spare, and the steady ones with four, so they can replace
  NTS at the start of the ambiguity resolution chain; what matters is the step detector. In Chicago, with no DAB, the
  chain would be: HD Radio frame edge (labeled, bias from bbgnd) → ATSC 1.0 PN511 field (bbgnd's SigNetCorr), each
  measured against the watermark, whose own 15.625 µs cell its PPS resolves. HD Radio's label is the ALFN frame count;
  the published bias carries the label's error (whole hours plus seconds) and the edge's sub-frame offset, and the step
  detector watches both. That is broadcast-only once the biases are cached; the Internet is needed only to refresh them.
- **BPS** aims to keep the ATSC 3.0 emission on UTC and answer for it, which would move it into the first of the
  GLOSSARY's three classes. Until then, a network of GNSS clocks has to supply the bias.

## The test

The cheapest way to measure what this note leaves open (the building excess, and whether a clock that has never had GNSS
reaches the target from the network alone) is to cold-start a clock indoors from bbgnd and watch its PPS against the lab
reference. [`timehat-cold-start-from-bbgnd-experiment.md`](timehat-cold-start-from-bbgnd-experiment.md) plans it with
TimeHat.
