# A second submission: surveying broadcast signals for opportunistic *timing*

*2026-09-13. Assessment of whether our band-survey work supports a talk, and what prior
work should shape it.*

## The gap is real, and it is narrower than "signals of opportunity"

Two mature literatures sit either side of this and neither answers it.

**Spectrum occupancy surveying** is thoroughly standardised. [Report ITU-R
SM.2256](https://www.itu.int/pub/R-REP-SM.2256) covers measurement and evaluation of
occupancy in detail, [SM.2454](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-SM.2454-2019-PDF-E.pdf)
covers monitoring techniques, and [SM.1880](https://www.itu.int/dms_pubrec/itu-r/rec/sm/R-REC-SM.1880-2-201709-I!!PDF-E.pdf)
standardises the measurement itself, down to a data-exchange format. But the question that
literature answers is **"is there power in this channel, above a threshold, what fraction of
the time?"** Occupancy is a regulatory and sharing question.

**Signals-of-opportunity navigation** is an active field — the [AM-band SoOP
thesis](https://apps.dtic.mil/sti/tr/pdf/ADA456511.pdf), [Positioning Based on Signals of
Opportunity](https://www.researchgate.net/publication/260525507_Positioning_Based_on_Signals_of_Opportunity),
and the closest methodological template we found, [Analysis of 5G and LTE Signals for
Opportunistic Navigation and Time Holdover](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10781334/),
which measures over-the-air phase stability against atomic clocks. But that field mostly asks
**"can I extract a time of arrival and solve for position?"**

**Neither asks the question we had to answer to do any of this work:** *which signals present
a carrier whose phase can actually be tracked, how often, and referenced to what?* A signal
can be strong, fully occupied, and useless — broadcast FM is the case in point, 47 channels
above threshold and not one of them usable.

## What we would actually be contributing

Not "here is the Chicago timing environment." **A method for deciding, plus a catalogue of the
ways it goes wrong.** Five pieces, each of which we have measured:

1. **The right discriminant is carrier stability, not level.** The operational test is cheap:
   measure a candidate's frequency in successive short windows. A usable carrier holds to
   millihertz; an unusable one wanders by kilohertz. Two receivers on one splitter disagreed
   about an FM carrier's position by 0.5–2.5 kHz *in the same 100 ms window*.

2. **A predictive rule, not just a description.** Whether an FM-family signal retains a usable
   carrier follows from J0(β): broadcast FM runs β ≈ 5–50 where J0 oscillates through zero and
   there is no carrier to find, while narrowband FM (NOAA weather radio) runs β ≈ 1–2 where J0
   stays positive. That predicts the answer for a class of signals before measuring one.

3. **Availability as a first-class result.** Surveys report presence; timing needs duty cycle,
   run length and *predictability*. For NOAA: **28 % of 50 ms blocks usable, mean clean run
   0.30 s, longest 1.65 s in fifteen minutes, and no useful periodicity** (autocorrelation
   +0.11 at three different lags). "Usable a quarter of the time in third-of-a-second
   stretches, unpredictably" is a far more actionable statement than "present at 41 dB."

4. **Self-interference discipline.** Any survey run with an injected reference must prove each
   line is off-air. The comb collides with channel grids by an exact rule — coincidences
   repeat every `f/gcd(f, s)` channels, which for a 32 kHz comb against the 25 kHz aviation
   grid is every 800 kHz — and an on/off test is the only way to be sure. Six "stable
   carriers" in our airband survey were our own comb.

5. **A catalogue of false positives.** This may be the most transferable part, because each
   one produced a confident wrong answer here first:
   - tuning *onto* a carrier puts it on the receiver's DC spike, which reads as a clean line
     at exactly nominal;
   - a fold at a non-integer period manufactures periodic structure from uneven bin occupancy,
     convincingly enough to be written up before an epoch-referenced fold came back flat;
   - a search window wide enough to reach the first voice sidebands turns a clean carrier into
     a wandering one;
   - normalising by total power conflates "modulated" with "weak", and discarded five of seven
     NOAA channels;
   - the weaker transmitter can give the *cleaner* carrier, because a distant station's
     sidebands fall below the noise while a strong local one's do not.

## What is honestly weak

Bob names the main one and it is the right one. Three limitations to state in the abstract
rather than let a reviewer find:

- **One site, one metro, one antenna** — and for much of the LF/MF/HF work, the *wrong*
  antenna: a VHF dipole, which is why 2.5 and 5 MHz came in at 19 and 26 dB against 10 MHz's
  57. Those numbers characterise our antenna as much as the band.
- **No calibrated field strength.** We report dB over a spectral median, not dBµV/m. ITU-R
  methodology would want a calibrated antenna factor, and a survey paper claiming to
  characterise a band needs one.
- **Hours, not months.** Occupancy campaigns in that literature run for weeks. Our longest
  single-signal run is 15 minutes and the longest campaign 7 hours.

The first two are fixable cheaply; the third is just time.

## Recommendation

**Submit it, but as a methods-and-pitfalls talk, not a survey.** The honest title is closer to
*"What makes a broadcast signal usable for time transfer, and how surveying for it differs
from surveying for occupancy"* than to *"A survey of the Chicago timing environment."* Our
data then appears as worked examples rather than as the claim, which is both more defensible
and more useful to anyone repeating it elsewhere.

It pairs naturally with the comb+PPS abstract without overlapping: that one is **how to
calibrate the receiver**, this one is **what to point it at**. Together they are the two
halves of making an opportunistic timing measurement you can believe.

**To upgrade it to a genuine survey later** needs a calibrated antenna and field-strength
units, and multiple sites — which is exactly what a BBG metro network would provide. So the
survey paper is naturally the *later* one, and this talk is the piece available now.

## Worth checking before drafting

- **Rabinowitz & Spilker / Rosum** on DTV positioning — the foundational ATSC-for-positioning
  work, which should be cited and which we have not read.
- Whether Kassas's group (opportunistic navigation with cellular and LEO) has published
  **selection criteria** for candidate signals, which would be the closest prior art to
  contribution 1 above.
- The ITU-R data-exchange format (SM.1809): if a timing-suitability survey should report in a
  standard schema, borrowing theirs and extending it with stability and availability fields
  would be a concrete, citable contribution in itself.
