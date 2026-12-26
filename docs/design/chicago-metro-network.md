# A Chicago metro network of BBG clocks

**Status:** plan (Bob's goal, 2026-12-20; the lead's write-up). Only milestone M1 is in progress. The confidence marks
are the house ones: [M] measured, [D] derived, [A] assumed, [code] what the code does today.

## The goal

Bob, 2026-12-20: *"a geographically-distributed set of clocks around the Chicago metro, all contributing to metro
area frequency and time ensembles."* The two ensembles are the GLOSSARY's. A **frequency ensemble** combines rates and
dilutes an error. A **time-anchor ensemble** combines independent statements of which second it is, by agreement, and
counts members by provenance. bbgnd's **network ensemble** is the frequency ensemble plus an origin. Each clock forms its own
time-anchor ensemble.

## Where we are (2026-12-20)

| clock | site | GNSS | contributes | consumes |
|---|---|---|---|---|
| MadHat | FoB0 | sky view | HD Radio and RF12 labelled marks, the **only** mark producer (8 SigClocks) [M]; ATSC 1.0 field sync (PN511) | |
| NewHat | FoB1 | sky view | PN511 only; no marks [M] | |
| TimeHat | FoB0, indoors | none | nothing | SigNetCorrs and NTS; its PHC was stepped by bbgld at 2026-12-20 02:24:39Z; scored about 2026-12-21 02:25Z |
| LonSky | FiL0 | sky view | London, outside this metro | |

bbgnd's mark intake today [code, `src/bbg/bbgnd_marks.py`]:

- It estimates each SigClock's bias B and rate from **one reference producer**. A second producer is carried by an
  offset learned against the reference, and only while the reference is unusable. That is **failover, not averaging**.
- It publishes theta **reference-relative**: theta includes the path from the transmitter to the reference producer's
  site. That is right for a consumer at the reference's site, which TimeHat is. Any other consumer is off by its path
  difference.
- It forms no combination across stations. The network ensemble is design.

## What a metro network needs, in the order the pieces block each other

### 1. Geometry in the mark intake [D]

Light covers 1 km in 3.336 µs. So two sites a few kilometres apart differ by microseconds, up to tens of microseconds,
in their path to one transmitter. A reference-relative theta hands that difference to every consumer that is not at
the reference's site. It is invisible to the second, which NTS bounds to about 20 ms, and three orders of magnitude
outside the 20 ns target.

The fix:
- bbgnd reduces each producer's mark to the **transmitter**, by subtracting that producer's geometric path;
- it publishes theta in the transmitter frame;
- each consumer adds its own path.

That needs three things:

- **Producer positions:** surveyed by the producers' own GNSS, held by bbgnd, and never committed.
- **The consumer's position:** an error of 3 m costs about 10 ns.
- **Transmitter phase centres:** start from the map position in public records. The exciter-to-antenna delay is
  lumped along the line of sight, and the network can solve for it from four well-spread observers
  (`network-observability.md`, Result 2).

After geometry, each producer keeps a path term b of its own (cable, receiver, multipath). It is **static**, and it is
what the learned offset then estimates (Result 6). A consumer's own b cannot be predicted from the network, because
multipath does not interpolate (Result 5). It is the building excess that the TimeHat experiment measures.

### 2. Combining producers, and naming a bad one [D]

Once geometry is removed, every producer's B for a station estimates one transmitter-frame quantity. They can then be
averaged, weighted by their sd, instead of failing over.

⚠ **Not in the code today (Survey, 2026-12-20, from `bbgnd_marks.py`):** tracks are per producer and `publish()`
takes ONE track, so no cross-producer combination of B exists anywhere. A second producer's label-free marks build its
own track, which never holds a label and so folds on the configured grid. The learned offset to the reference carries
the integer, but on the offset path the published theta is folded mod P and flagged label-free, so that integer is
**thrown away** and a consumer gets a label check only. The combination this section describes is new design (M2): a
weighted, offset-corrected B across usable tracks, which keeps the integer while each label-free track stays continuous
(no provenance change, no step), as "one label, many marks" already does within a track. A latent bug on the same path:
it publishes the CHOSEN track's configured grid beside a theta in the reference's label frame. The two agree today,
because every configured grid equals its label lattice, but an ATSC 3.0 station configured off its lattice would
re-create the 74 ms error of 2026-12-20.

Their disagreement is the **only** detector of a producer's constant bias. A lone producer's bias is absorbed into the
station's B and leaves its residuals clean (Result 5). Two producers detect a fault; three name the producer. So
**three producers per SigClock** is the least that lets the network defend itself.

### 3. Labelling producers and label-free producers: the cost lever [D; one test pending]

A label is the station's, and it is the same at every site. Once one producer decodes it, the integer of every other
producer's mark follows, because the label periods are about four orders larger than any between-site path. The
periods are 246 ms for RF12 and 1.486 s for an HD Radio frame.

So the metro needs **one or two labelling producers per station**. Every other site can contribute label-free marks,
which carry the full rate (a frequency ensemble needs no label) and the fraction of B. This decides the hardware at
each site:

- **HD Radio labels fit an RTL-SDR**: a light track at FoB1 decoded them on one RTL at 1.49 MS/s on 2026-12-17 [M,
  Survey].
- **RF12's label needs L1-Detail**, which is carried in the first preamble symbol across the whole occupied channel
  (about 5.8 MHz). That calls for a wideband receiver, an Airspy Mini as on TimeHat.
- **RF12's MARK might come from one RTL slice** [D]. PN511 kept 12σ in one 2.4 MHz slice of its 5.8 MHz, and sub-bands
  combined non-coherently at almost no loss (`docs/measurements/2026-09-13-two-dongle-subbands.md`).
  **MEASURED 2026-12-20 (Survey, offline):** kept wideband RF12 raw (MadHat's R2 and the X310, four 5 s captures of 19 to
  20 frames each), cut to tapered 2.4 MHz slices and run through the arm's own bootstrap detector.
  - **Detection:** every bootstrap was found in every slice; detection quality was 267 at worst against a threshold of 100.
  - **Scatter:** the inner slices give 3.1 to 6.7 ns per mark, as good as the full band or better.
  - **⚠ Bias:** each slice carries a **fixed bias set by where it sits**, tens of ns, about +50 to +80 ns per MHz
    across the inner band, steeper at the upper edge. It differs between receivers at one site, its cause is not
    identified, and it was stable to ±5 ns over 5.3 h.
  - **The bias is an intercept**, the class of chain delay. It is fine as a warm-arm bias learned while GNSS is up,
    provided the slice is **part of the chain id** and a consumer never mixes slices.
  - **Not yet tested:** a real RTL's noise figure, its DC spike inside the slice, and the RF12 level at each site.
  Table and script: `NOTES/rf12-slice-20261220`.
- **Stitching several RTLs** to recover the label is possible in principle: the watermark gives each its rate, tuning
  offset and time, and the preamble's pilots would absorb a fixed phase per slice. But it would be a receiver nobody
  here has built. It also needs every slice on one antenna feed, so a site visit is needed either way. Not proposed.

The slice test passed (with its bias caveat), so most sites can be RTL-only nodes. Only the labelling sites need a
wideband receiver and more RAM (decision 3 below).

### 4. The producer kit [M unless marked]

From FoB0 and FoB1:

- **Timing core:** GNSS with sky view, a PHC (i210 or i226), and the injector.
- **The watermark must reach every receiver whose marks are published**, because the intake refuses a mark without a
  wms PASS. At FoB1 it reaches the whip legs only; the attic dipole is not watermarked (the 2026-11-14 registration).
- **Receivers:** RTLs for HD Radio and PN511. A wideband receiver at the labelling sites, for RF12.
- **RAM:**
  - a 6 MS/s capture sequence needs about 1 GB of spool;
  - a 10 MS/s sequence needs about 1.3 GB;
  - each streamed arm adds about 0.4 GB (Hardy, `rev-a-requirements-hat.md` H-SW-11);
  - NewHat has 2 GB.
- **USB:** 1.6 A on a 5 A supply. Three RTLs and the u-blox draw about 1.0 to 1.1 A [A].
- **SD:** a write budget of 0.2 MB/s (`sd-write-budget.md`).
- **The site:** a network path to the caster, power, and a host willing to keep the clock.
- **Remote limits:** a wedged dongle needs a power cycle, and a VBUS cycle drops every USB device on the host.

### 5. Validation that needs no indoor clock [D]

Every producer has GNSS, so every producer is its own truth. Withhold one producer at a time from the solve, and
predict its clock from the others' products: `bbgnd_txfilter.py`'s method for PN511. The miss is the network's
between-site error. It is measured continuously, with no blind and no TICC.

With two producers this can start as soon as geometry lands: withhold NewHat, predict it from MadHat's products, and
take NewHat's own GNSS as truth. It is the most direct demonstration that distributed sites contribute.

### 6. The network ensemble, and a second bbgnd [D]

- **The ensemble rate** combines every station's rate, weighted by stability. It rides on the GPS-locked members (RF12
  and the GPS-referenced ATSC 1.0 stations), because the free-running HD exciters are four orders less stable.
- **The ensemble origin** needs labelled marks tied by producers that hold GNSS.
- **In a metro-wide GNSS loss** the network ensemble carries UTC via GPS across the denial boundary; it does not replace GPS
  (the charter).
- **A second bbgnd** (the GLOSSARY's "at least two per metro") detects a fault in the first. It counts as a second
  time-anchor witness only if its products rest on producers the first does not use.

## Milestones

- **M1. NewHat produces HD Radio marks.** It needs a watermarked receiver, by one of two routes:
  - (a) an HD item on a whip-leg RTL, with no visit, if the whip hears enough stations;
  - (b) an Airspy Mini in NESDR2's USB place, fed by a Wilkinson after the injection point on a whip leg. That needs a
    visit, and it brings RF12 too.

  Route (a), 2026-12-20 [M]: the watermark reaches NESDR1, the whip-leg RTL bbgld already runs (comb +49.5 to +53.4
  dB, PPS parity +4.4 to +6.3 dB at 162.55 and 300 MHz). Whether the whip hears HD is unmeasured, and Survey has a short
  lease for a look. It also needs code, which every RTL-only node will need too: a u8 reader in wms (it reads only the
  Airspy's int16 single-stream layout) and RTL captures written as one retune stream by `bbgld_radio`. The HD arm's
  channelizer is rate-agnostic, and nrsc5 with its patch must be built on NewHat.

  ⚠ **MEASURED later on 2026-12-20 (Caleb, change-free; Hardy's reading):** no NewHat receiver can give a wms PASS today,
  for two different reasons.
  - **NESDR2 on the attic dipole:** no usable watermark. The comb is not proved at 30.048 MHz, at an FM tune, or at 207 MHz, and the PPS
    slot margin is 0.45 dB. The dipole does hear RF12, 30.4 dB over the floor in a 1.8 MHz slice, unclipped.
  - **NESDR1 on the whip leg:** the comb is strong (43.1 dB at 30.048 MHz, anchor fit 1.45 ns rms), but the PPS slot
    margin is 0.00 dB, so a solve has no cell. A Wilkinson off that leg would inherit the same deficit.

  Hardy's recommendation is now a **V1 one-line tap board on the dipole feed**, with J2's values (1 kΩ + 15 pF comb,
  560 Ω + 33 pF PPS): PPS +5 to +7 dB over a comb edge from 30 to 75 MHz at FoB0. It gives the antenna that hears RF12
  its own watermark at a ratio known to work. Bob builds it at home and installs it on a visit, and a RULE 1 re-proof of
  every NewHat leg follows. A free test runs first: an anchor-tune and gain sweep on NESDR1 for PPS margin, in case the
  whip leg can be rescued remotely.

  ⚠ **Later the same night (Caleb, MEASURED):**
  - **NESDR1's leg:** no tune from 30 to 140 MHz resolves its PPS, because that leg has no PPS cable.
  - **BBG0's leg (L) does carry one,** 15 dB over a comb edge. wms still REFUSES it: its margin rule takes the PPS's own
    falling edge, equal in strength, as the rival.
  - **A tap board delivers the same symmetric PPS,** so accepting one is a **wms requirement** for every tap-design node,
    ahead of the FoB1 visit. Caleb's proposal: allow either edge where the two are exactly 0.5 s apart, with a guard on
    the chosen edge's position by the PHC reads.
  - **That opens route (a′):** HD Radio on BBG0's leg with no visit, if its whip hears HD.
  - **BBG0's whip does hear HD** (Survey, MEASURED, 04:11Z): all 11 configured HD SigClocks within its six tunes decoded
    stock and labelled, with block scatter 0.04 to 0.44 µs. So route (a′) has its stations.

  Route (a′) still needs:
  - the u8 reader and the symmetric-PPS fix in wms (Caleb);
  - ~~an answer for fine time and band delay at FM on BBG0, where the comb is weak (1.2 to 2.7 dB over its local floor),
    so fine time comes from the bridge rather than the excursion's own comb;~~ **Corrected 2026-12-20 (Caleb, MEASURED on
    Survey's 04:11Z raw): the comb IS present at FM on BBG0.** The 1.2 to 2.7 dB was a per-line contrast in 4 kHz
    windows. Summed across the lines, wms's comb proof passes at all six tunes, and the spread across rival grids is
    structured, as a comb's is, not flat as a carrier's is. The comb family's coherence is 0.88 to 0.95 against 0.46 to
    0.49 for the stations'. What remains: at three tunes the coherence (0.88 to 0.89) sits just under wms's 0.9
    threshold, so today those marks would take their fine time from the bridge, with a 50 ns band-delay bound. Caleb
    proposes lowering the threshold at excursions to about 0.7, but only after the first one-stream capture shows the
    excursion's own comb and the bridge agreeing at those tunes;
  - ~~BBG0 moved from its standing contobs run to bbgld's schedule.~~ **Done 2026-12-20 04:29Z (Bob's instruction):**
    contobs ended, and BBG0 runs a report-only watermark proof on bbgld's schedule every 300 s, at the anchor and six FM
    tunes, so the L leg's watermark is recorded continuously before any HD item exists. Its PN511 job was already done
    by NESDR1's arm. The HD item comes with the code. Its excursions need **10 s or more per FM tune** (Survey): an L1
    frame is 1.486 s and nrsc5 acquires before its first frame, so the proof's 2 s per tune cannot carry a decode.

  The tap board's job narrows to RF12 on the dipole.

  The arm starts only after TimeHat is scored. Until then its marks would reach the live intake and change TimeHat's
  inputs.
- **M2. Geometry and producer combination in the intake.** Validated by withholding NewHat.
- **M3. RF12 at NewHat.** Label-free from an RTL slice if the test passes, otherwise from the Mini.
- **M4. FoB2 and FoB3.** Four well-spread producers make the phase centres solvable and give three producers per
  SigClock.
- **M5. The network ensemble, and a second bbgnd.**

## Decisions for Bob

1. **NewHat's route to HD marks:** (a) or (b) in M1.
2. **One Airspy Mini for NewHat**, after Hardy's remote audibility check of RF12 on the existing receivers.
3. **Revisit D9** (`rev-a-five-board-build-plan.md`: a 4 GB Pi 5, decided 2026-11-07 when the arms were narrowband RTL
   work). Hardy proposes 8 GB for any node that produces or consumes ATSC 3.0 or wideband HD marks, keeping 4 GB for
   RTL-only nodes. The slice test in section 3 decides how many nodes fall in each class.
4. **FoB2 and FoB3:** their hosts and their hardware. Which sites they are stays in NOTES.

## Privacy

- **Positions:** held by bbgnd only, never committed.
- **Which site hears which station:** NOTES only. No facility id goes in a commit message or a code comment.
- **Delays and between-site differences:** in this repo at 0.1 ms or coarser (`docs/reference/site-privacy-and-rounding.md`).

## Related

`network-observability.md` (the observation equation, datum and quorum), `bbgnd-as-an-analysis-center.md` (the clock
decides), `bbgnd-transmitter-filter.md` (the PN511 network filter), `timehat-cold-start-from-bbgnd-experiment.md`
(the consumer test and its geometry caveat).
