# Rosum failed commercially. Does that failure transfer to BBG?

*2026-09-13. The [prior-art note](../reference/prior-art-rosum-dtv.md) established that Rosum
built something architecturally very close to BBG, with a 2001 priority date. The question
that leaves is more consequential than any measurement on our bench: **a technically strong,
well-funded, well-connected effort built this and it did not survive.** If we do not know why,
we cannot know whether we are walking into the same wall.*

## First, a correction to our own prior-art note

The earlier note said Rosum was "position, not time." **That is too strong and should be
read as amended.** [US 8,125,389](https://patents.google.com/patent/US8125389B1/en) —
*"Doppler-aided positioning, navigation, and **timing** using broadcast television signals"*,
priority 2008-10-20 — claims timing as a distinct output, and their portfolio also covers
*"fine timing assistance for A-GPS."* They were in the timing business on paper.

The real distinction is structural, and it survives the correction intact:

| | Rosum | BBG |
|---|---|---|
| what is solved | position **and** clock offset jointly, `(x, y, b)` | time only; position is surveyed and known |
| receiver delay | **an unknown**, eliminated by redundancy | **must be calibrated absolutely** |
| transmitters needed | ≥3, over-determined | as few as **one** |
| indoor claim | indoor *positioning* | indoor *timing* |

Rosum's time is **position-derived**: it falls out of an over-determined multi-transmitter
solve, which is exactly why the receiver's own delay can be a nuisance parameter. A BBG clock
sits at a *surveyed* location and may see only one or two transmitters — there is no
redundancy to absorb `b`, so every nanosecond of uncalibrated receiver delay lands directly on
the output.

**So the gap is sharper than "they did position, we do time":** their method structurally
requires geometry it can solve, and ours structurally requires a calibration it must measure.
That is why comb+PPS is the enabling piece rather than a refinement.

## Why it failed — the evidence, and what it supports

No post-mortem exists publicly, so this is inference. Stating the evidence separately from the
conclusion:

**What is documented.** Founded 2000, Sunnyvale. Frost & Sullivan Technology of the Year,
Red Herring 100. 28 US patents. Described as *"one of only two such technologies shown to work
reliably indoors."* A 2009 partnership with **Siano**, a mobile-DTV chipset vendor, pitched as
*"the ideal platform for effective deployment of Rosum TV-location technology."* IP
[sold to TruePosition in 2011](https://www.businesswire.com/news/home/20110908005529/en/TruePosition-Acquires-Intellectual-Property-Rosum),
a cellular-E911 location company under Liberty Media; TruePosition sued three vendors for
antitrust the same year. The portfolio now sits with **Qualcomm, via Skyhook**.

**What that supports.** Two things, with different confidence:

1. **Their distribution depended on a standard that failed.** Rosum needed a TV demodulator in
   the handset. That meant **mobile DTV (ATSC-M/H)**, which never achieved handset penetration.
   A technology whose route to market is "a second radio in every phone" dies when that radio
   does not ship — regardless of how well it works. *(High confidence: the Siano partnership
   makes the dependency explicit.)*
2. **They lost the market they were in, to a cheaper approximation.** Indoor *positioning* was
   won by A-GPS plus WiFi and cell-ID databases — good enough, needing no new hardware. That
   Rosum's IP came to rest at **Skyhook**, the WiFi-positioning company, is close to poetic.
   *(Moderate confidence: the acquisition path is suggestive, not proof.)*

## Does either failure mode transfer to BBG?

**Failure 1 — distribution — does not transfer.** A BBG clock is **its own box**. It does not
need to be designed into anyone else's product, does not need a chipset vendor, does not need
a standard to be adopted, and does not need broadcasters to change anything. That is the
single most important structural difference between BBG and Rosum, and it was not a choice we
made cleverly — it falls out of targeting infrastructure rather than handsets.

**Failure 2 — the cheaper approximation — is the live risk, and the question is what plays the
role WiFi played.** For timing the candidates are: a good holdover oscillator (a rubidium in
the rack), PTP/NTP over fibre from a site that still has sky view, or White Rabbit. **Each of
these is a real competitor and some are cheaper.** Our honest answer has to be that BBG is for
the case where all of those fail or are unavailable — no fibre to a good reference, and
holdover long enough to matter. That case is real but it must be stated, not assumed.

## What is different now

The market Rosum was in barely overlaps the one BBG addresses, and the one BBG addresses did
not exist at this scale in 2011:

- **GPS anti-jam is a ~$4.2 B market in 2024**, growing ~6–7%/yr
  ([Straits](https://straitsresearch.com/report/gps-anti-jam-market)).
- **Telecom timing needs <1 µs**, and is cited as driving adoption in over 40% of new base
  stations.
- Roughly **€2 trillion of critical infrastructure depends on GPS daily** — finance, power,
  telecom, broadcast, cloud.
- Deliberate jamming and spoofing are now routine rather than theoretical.

**Rosum was selling convenience into a consumer market. BBG would be selling resilience into
an infrastructure market under active attack.** Those fail for different reasons, and the
2011 outcome is weak evidence about the 2026 one.

## What this changes about our priorities

1. **Absolute receiver-delay calibration is not a detail, it is the thesis.** It is the one
   thing that makes single-transmitter, surveyed-location timing possible at all, and it is
   what 24 years of this lineage deferred. The comb+PPS abstract should be framed that way.
2. **Stop claiming indoor operation as the novelty.** Claim *indoor timing with a calibrated
   receiver at a surveyed site*, which is genuinely unclaimed.
3. **Name the competitors honestly** — rubidium holdover, PTP-over-fibre, White Rabbit — and
   state the conditions under which BBG wins. A resilience story that has not been compared
   against a rubidium in the rack is not yet an argument.
4. **The single-transmitter case deserves a measurement of its own.** Everything on our bench
   so far uses strong signals and, latterly, two transmitters. The structurally distinctive
   BBG case is *one* transmitter into a surveyed indoor site, and we have not measured it.
