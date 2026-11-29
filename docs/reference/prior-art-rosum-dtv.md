# Prior art: Rosum / Rabinowitz & Spilker — DTV positioning (2001–2011)

*Checked 2026-09-13. This is the most architecturally similar prior art found so far, and
the closest to colliding with BBG's own framing — closer than anything in the
[common-view lineage](prior-art-lineage.md). Read it before claiming novelty for either
the indoor case or the monitor-network architecture.*

## What it is

| | |
|---|---|
| People | Matthew Rabinowitz, James J. Spilker Jr. (Stanford; Spilker co-designed the GPS signal) |
| Company | **Rosum Corporation**, priority date **2001-02-02** |
| Papers | *"A New Positioning System Using Television Synchronization Signals"*, IEEE Trans. Broadcasting **51**(1) 51–61, March 2005 ([IEEE Xplore](https://ieeexplore.ieee.org/document/1406152/)); *"Augmenting GPS with Television Signals for Reliable Indoor Positioning"*, NAVIGATION **51**(4), 2004 ([Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1002/j.2161-4296.2004.tb00358.x)); *"The Rosum Television Positioning Technology"*, ION ([abstract](https://www.ion.org/publications/abstract.cfm?articleID=3887)) |
| Patents | **28 US + 9 international**. Core: [US 6,861,984](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6861984), [US 6,914,560](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6914560), [US 6,806,830](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6806830), [US 9,213,083](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9213083) (hyperbolic + monitor ranging) |
| Fate | IP sold to **TruePosition, 2011** ([Business Wire](https://www.businesswire.com/news/home/20110908005529/en/TruePosition-Acquires-Intellectual-Property-Rosum)); assignee now **Qualcomm** via Skyhook. Never deployed at scale. |

## The observable: sync codes, not the pilot

Rosum correlates against the **ATSC Field Synchronization Segment** (the PN511 and PN63
sequences) and the **Segment Sync**. The patents define a usable station operationally: a
*"robust signal"* is one that *"produces repeating peaks occurring every 24.2 ms when
cross-correlated against the ATSC PN 511 sequence"* — 24.2 ms being the ATSC data-frame
period.

This is a **different fork from ours.** We track the 8-VSB **pilot carrier**; they correlate
a wideband PN sequence. Both are legitimate and the trade is the usual one — carrier phase
is far more precise but ambiguous, correlation is unambiguous but coarser.

## The architecture — this is the uncomfortable part

From [US 6,861,984](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6861984):

> *"Each monitor unit 108 measures, for each of the DTV transmitters 106 from which it
> receives DTV signals, a time offset between the local clock of that DTV transmitter and a
> reference clock. In one implementation the reference clock is derived from GPS signals."*

…and those offsets are *"transmitted periodically to the DTV location server using the
Internet, a secured modem connection or the like,"* modelled as a fixed value or a
second-order polynomial fit, then applied to the user's pseudoranges.

**That is structurally the BBG contributing-clock network, with a 2001 priority date:**
GNSS-referenced receivers watching uncooperative broadcast transmitters, publishing the
transmitters' clock offsets over the Internet, so a receiver without sky view can use the
broadcast signal anyway. Their stated motivation is also ours — *"robust indoor positioning
where GPS fails,"* on a claimed **>40 dB power advantage over GPS**, with 6 MHz of bandwidth
to suppress multipath.

**Consequence for our framing: "GNSS-referenced monitors publish broadcast transmitter
clock offsets over a network so indoor receivers can use them" is NOT novel.** It is
twenty-five-year-old patented art. Anything we write must position against it.

## What Rosum did *not* do — and these are real gaps

**1. The receiver's own hardware delay is never calibrated. It is solved away.**
The patent lumps receiver delay into the clock-offset unknown `T` and solves for
`(x, y, T)` from three or more transmitters. That is perfectly sound **for positioning** —
with redundant transmitters the receiver clock is a nuisance parameter you can eliminate.

**It is structurally impossible for timing.** If time is the product, the receiver's clock
offset *is the answer*, not a nuisance term, and any uncalibrated hardware delay lands
directly on the output. Rosum's method cannot deliver absolute time, by construction, no
matter how good the signal is.

This is the same gap the [BPS paper](../writeups/ptti-ion-venue-fit.md) named in 2025 when
it said absolute delays *"are reserved for future study."* **Across twenty-four years, from
Rosum's priority date to the BPS paper, nobody in this lineage calibrates the receiver's
absolute delay** — they either solve it out (Rosum, legitimate for position) or estimate it
geometrically (BPS). That is a clean and citable framing for the comb+PPS abstract.

**2. Position-derived time, not time as a product.** *(Amended 2026-09-13: the original
wording "position, not time" was too strong — [US 8,125,389](https://patents.google.com/patent/US8125389B1/en)
claims positioning, navigation **and timing**, and the portfolio covers fine timing
assistance for A-GPS.)* The distinction that survives is structural: their time falls out
of an over-determined solve for `(x, y, b)` across ≥3 transmitters, which is precisely why
the receiver's delay can be a nuisance parameter. A clock at a *surveyed* site seeing one
or two transmitters has no redundancy to absorb `b`. See
[why-rosum-failed-and-whether-it-transfers](../research/why-rosum-failed-and-whether-it-transfers.md).

**3. Indoor *positioning*, not indoor *timing*.** Their indoor case is well developed and
was the company's whole pitch. Ours must be the indoor *timing* case, which is a different
product with a different error budget — and which their `T`-elimination forecloses.

**4. Feature correlation, not carrier phase.** Reported position error **3.2–23.3 m**
(≈ 11–78 ns of range, before geometry and multipath are separated out). Our carrier-phase
agreement is 5.43 ns *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)* at 10 MHz on a *dongle*.

## A correction to our own framing, prompted by this

Our [RQ10 result](../measurements/2026-09-12-feature-timestamping-limits.md) concluded that
feature timestamping is "millisecond-class against nanosecond carrier phase — a factor of
~10⁶." **That is true of the features we tested and not true as a general statement.** WWV's
5 ms tick is a ~1 kHz-bandwidth feature; ATSC's PN511 runs at 10.76 Msym/s. Rosum gets
ns-class ranging out of a correlation precisely because the feature is *wideband*.

The honest axis is **bandwidth**, not feature-versus-carrier:

| structure | bandwidth | class |
|---|---|---|
| WWV tick, BCD edges | ~1 kHz | milliseconds |
| ATSC PN511 correlation | ~6 MHz | nanoseconds, **unambiguous** |
| ATSC pilot carrier phase | — | sub-ns, **ambiguous** (5.20 ns period) |

That is a better statement than the one we had, and it also explains our
[unresolved VHF result](../measurements/2026-09-12-vhf-three-way.md): carrier phase wrapped
at 192 MHz because we had no unambiguous rung beneath it. **PN511 correlation is exactly
that missing rung** — unambiguous at ns class on the *same channel* as the pilot, which is
better than the separate-band intermediate rung we searched for and failed to find.

## What to do about it

- **Do not claim the monitor-network architecture or the indoor case as novel.** Cite Rosum
  and position against it: time rather than position, calibrated receiver delay rather than
  eliminated, carrier phase rather than correlation alone.
- **Cite it in the comb+PPS abstract as the front end of the 24-year deferral** of absolute
  receiver-delay calibration. It makes that abstract's motivation much stronger.
- **In the survey talk**, name the observable fork (sync code vs pilot) as a methodological
  choice a surveyor must make, and use bandwidth as the discriminant.
- **Experimentally: implement PN511 correlation on ATSC.** It is the ambiguity rung under
  the pilot that we have been looking for in other bands, and it is on the same channel.

## Still unread

The 2005 IEEE T-BC paper and the 2004 NAVIGATION paper themselves — everything above is from
abstracts, patent text and secondary sources. Worth obtaining both before drafting anything
that cites them, particularly for how they treat multipath indoors and whether they report a
ranging precision separate from the position error.
