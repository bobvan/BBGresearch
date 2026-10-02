# Prior art: comb + PPS injection to calibrate an SDR

**2026-09-18. Question asked, for a PTTI abstract making a novelty claim: is "comb plus PPS to
calibrate a software-defined radio" new?**

> ## The headline, stated plainly because an abstract depends on it
>
> **No. The combination of a fine periodic reference and a coarse 1 PPS, measured with a
> commodity SDR to obtain absolute time, is published — Andrich et al., IEEE Trans. Instrum.
> Meas., 2018.** They say outright that *"absolute time synchronization requires both signal
> types"*, and they demonstrate it on a USRP N210 at **0.36 ps (sine) and 16.6 ps (pulse)**.
>
> **A claim that the combination itself is novel will not survive a referee who knows that
> paper.** What survives is narrower, and the narrower claim is defensible — see
> "What is actually left" below.

Supersedes the weaker conclusion in [prior-art-sdr-timestamp-calibration](prior-art-sdr-timestamp-calibration.md)
and in the `comb-timestamping-prior-art` memory, both of which said "the halves exist separately,
the combination looks like the gap" on the strength of two searches. **The combination does not
look like a gap once you search for it in instrumentation literature rather than radio astronomy.**

## The closest prior art, in order of closeness

### 1. Andrich, Ihlow, Bauer, Beuster, Del Galdo (2018) — the one that matters

*"High-Precision Measurement of Sine and Pulse Reference Signals using Software-Defined Radio"*,
IEEE Trans. Instrum. Meas.; arXiv:1803.01438.

- **Commodity SDR** (USRP N210) used as the measurement instrument, explicitly replacing a Time
  Interval Counter and a Dual Mixer Time Difference setup.
- **10 MHz sine + 1 PPS**, and the reasoning is ours: a periodic signal gives fine resolution but
  *"cannot provide an absolute time base"*; the pulse supplies it; *"absolute time
  synchronization requires both signal types."*
- **0.36 ps** and **16.6 ps** standard deviation respectively; outperforms a high-grade DSO.

**Three distinctions, and they are what the claim must rest on:**

| | Andrich 2018 | BBG |
|---|---|---|
| which is the DUT | the **reference signals** are measured; the SDR is the instrument | the **SDR** is characterised; the references are the ruler |
| where it enters | fed **directly into the SDR input** as the signal of interest | injected into the **antenna path**, so it traverses the same chain as the signal being measured |
| fine rung | a **single 10 MHz tone** | a **comb**, so group delay comes from phase slope across lines, not phase at one frequency |
| coexistence | a dedicated measurement | shares the capture with the over-the-air signal being timestamped |

The direction is reversed. They measure a reference *with* an SDR; we calibrate an SDR *with* a
reference so it can timestamp something else.

### 2. BIPM's absolute GNSS receiver calibration — injection + PPS, traceable to UTC

Operational practice, not a paper: a **GNSS hardware simulator** feeds RF plus a PPS to the
receiver under test, a TIC measures receiver-PPS against simulator-PPS, and the result is an
absolute delay traceable to UTC. **So "inject a signal alongside a PPS to obtain an absolute,
UTC-traceable receiver delay" is established at national-metrology-lab level.**

Distinction: the injected signal is a **replica GNSS constellation from a simulator costing more
than the receiver**, and it calibrates *GNSS receivers specifically*. It is not a comb, it is not
cheap, and it does not generalise to an arbitrary SDR receiving an arbitrary signal.

### 3. Dong, Wang, Gao, Wang (2016) — the coarse/fine ladder, in fibre

*"Accurate and fast fiber transfer delay measurement based on phase discrimination and frequency
measurement"*, arXiv:1604.00628.

The paper states the ladder explicitly as the **previously established** method it improves on:
a phase measurement locked to the transfer delay leaves an integer ambiguity `N`, and *"a coarse
FTD measurement using conventional pulse method is employed to resolve this ambiguity."* 1 ps
accuracy.

**So the coarse-pulse-resolves-fine-phase ladder is not ours either.** It is standard in fibre
delay metrology, and was standard before 2016. Ours is the same idea applied to a receive chain.

### 4. VLBI phase calibration — the comb, without an absolute epoch

*"Fast Multi-tone Phase Calibration Signal Extraction"*, arXiv:2501.05993 (Jan 2025), plus the
decades of operational pcal already recorded in `comb-timestamping-prior-art`.

The 2025 paper is useful because it states the limitation precisely: *"Phase calibration can
detect relative phase changes over time, but there is a 2π phase wrapping ambiguity. It can be
somewhat eased using absolute cable delay measurement, tracking closure phase across baseband
channels, and by using multi- instead of single-tone calibration signal injection."*

**VLBI resolves the ambiguity with cable-delay measurement systems and closure phase — not with a
pulse — and pcal yields *instrumental* delay, not absolute time.** The station's epoch comes from
its maser, separately. That distinction is real and worth stating.

### 4b. How VLBI actually resolves its ambiguity — and why it does not transfer

Worth setting out, because it is the sharpest available statement of what our pulse is *for*.
**VLBI has two separate ambiguity problems and resolves each without a pulse — but both methods
work by already knowing the answer approximately.**

**Problem one: the pcal comb's own ambiguity.** Tones are spaced **1 MHz** (pulses every 1 µs),
so the group delay from the phase slope across tones is ambiguous modulo **1 µs**. Instrumental
delay — cable plus electronics — is comfortably less than that. **So the integer is zero by
construction: they do not resolve the ambiguity, they choose a spacing that makes it larger than
the quantity being measured.** The single-tone 2π wrap is separately avoided by using the *slope*
across many tones rather than the phase of one. A Cable Delay Measurement System independently
tracks the maser-to-receiver cable, which is the part that drifts.

**Problem two: the observation's own group delay.** Bandwidth synthesis across widely spaced
channels gives a fine group delay but introduces *"an unknown number of integer ambiguities…
proportional to the channel spacing"* — about **50 ns** for a typical X-band distribution. That
one is genuinely resolved, and the resolver is the **a priori model**: station coordinates, Earth
orientation and source position predict the delay to better than half an ambiguity, so the
integer is read off. (Automated L1-norm estimation handles the residual cases.)

> **Both methods require prior knowledge of the answer.** VLBI knows where its telescopes are and
> where the source is. **A BBG receiver at an unsurveyed indoor location knows neither** — that is
> precisely the unknown it exists to solve — and "which UTC second" has no bound at all, so the
> make-the-ambiguity-larger trick cannot reach it either.

**So the injected pulse plays the role that VLBI's a priori geometric model plays.** It is an
independent coarse measurement substituting for prior knowledge that does not exist in our case.
That is a cleaner statement of the contribution than "comb plus pulse", and it explains *why*
the combination is needed here and not there.

### 5. Trimble, US 5,949,372 (filed 1997) — injection at the antenna port, no comb, no epoch

*"Signal injection for calibration of pseudo-range errors in satellite positioning system
receivers"*. A **replica satellite signal** is combined in a **directional coupler after the
antenna and before the LNA**, to measure and remove receiver group delay.

**So antenna-path injection for receive-chain group delay is patented prior art from 1997.** No
comb, no pulse, no epoch mechanism — but any claim phrased as "we inject a calibration signal at
the antenna port to characterise the receive chain" lands squarely on it.

### 6. RTL-SDR + GPS PPS (IEEE 9092398) — the cheap-receiver bar

PPS injected at the **IF stage** of an RTL-SDR, detected by correlation: **worst case 2.1 µs** at
2.4 MS/s. Already in our record. This is the number that makes the case for a comb, and it stays
useful.

## The venue search (step 1): the gap is named by the authoritative source

Searched PTTI, ION, EFTF/IFCS and *Metrologia*. Nothing closer than Andrich turned up — **but the
most useful finding of the whole review is here**, in the paper closest to our venue and topic.

**Mondal (NAB), Sherman (NIST), Howe (NIST/CU Boulder), *"Time Transfer Performance of the
Broadcast Positioning System (BPS)"*, ION ITM 2025, peer reviewed.** On the KWGN Denver
transmitter and NIST Boulder/Fort Collins receivers:

> *"All BPS receivers were programmed with **fixed signal delay estimates** close to values given
> by the geometrical range and estimated index of refraction. **In full operation, all delays in
> the transmission chain will require absolute measurement, calculation, or calibration.**
> Receivers (especially mobile types) must accurately figure the signal delay given their
> estimated position… **These issues are reserved for future study** and are not critical for time
> transfer between fixed stations where a one-time calibration (e.g., using GNSS) is tolerable."*

Three things follow, and they are worth more to the abstract than the novelty claim we lost:

1. **Receiver-chain absolute calibration is explicitly open**, stated as future work by NAB and
   NIST in the venue's own literature. We are not claiming a gap; we are answering one they named.
2. **Their stated fallback does not cover our case.** A one-time GNSS calibration requires GNSS
   *at the receiver*. A BBG clock indoors or under denial has none — which is the entire premise
   of the project. **The workaround fails exactly where BBG applies.**
3. **They used fixed estimates, not measurement.** Delays were computed from geometric range and
   an assumed refractive index. That is the quantity our injection measures directly.

Also noted from its references and worth following: **Tarasov et al. (2023)** on 6 MHz spread
spectrum with commercial SDR hardware, cited there as prior signals-of-opportunity work.

### Other venue hits, none closer

- **Sensors 20(21):6063 (2020)**, absolute calibration of GNSS receiver delay via clock-steering
  characterisation — a "universal method for all receiver types", but GNSS receivers, using a
  simulator.
- **US 7,388,541**, self-calibrating position location using periodic codes in broadcast digital
  transmissions (Rosum family); **US 9,213,083**, hyperbolic DTV positioning with monitor-receiver
  ranging; **US 9,681,408**, clock drift from signals of opportunity. The DTV-positioning patent
  family already recognises that *"equipment delay time from antennas to receivers must be
  measured and subtracted"* — so the *problem* is well known in the broadcast-positioning
  literature even though the *injection method* is not applied there.
- **arXiv:2605.26545**, receiver-centric TDOA on DAB signals under synchronisation impairments.

## What is actually left

Stripping out everything above, the defensible claim is narrow and specific:

> **A comb and a pulse injected into the *antenna path* of a *commodity* SDR, coexisting in the
> same capture with an over-the-air signal, to calibrate the receive chain so that the *external*
> signal's time of arrival is recovered absolutely.**

Each qualifier is load-bearing:

- **antenna path, not the input** — the calibration traverses the chain the signal traverses;
  Andrich's references do not.
- **commodity** — BIPM does this with a simulator; VLBI with purpose-built receivers and a maser.
- **coexisting with the signal** — the calibration is not a separate measurement, it is present in
  every capture of the thing being measured.
  ⚠ **AMENDED 2026-10-02 (Caleb): this qualifier does NOT distinguish us from VLBI.** The VGOS phase-cal
  tones are injected through a directional coupler ahead of the cryogenic LNA and *"detected together with the
  desired signal from the quasar"* (CDMS paper, PMC8952211) — coexistence in the same recording is decades-old
  VLBI practice. It still distinguishes us from Andrich and from BIPM, whose references are dedicated
  measurements; it does not carry weight against VLBI. The qualifier that does is below (§8).
- **an external over-the-air signal** — the object is a broadcast transmitter's timing, not the
  reference's.

**And the honest framing of the contribution is engineering, not invention:** assembling
established components — VLBI's comb, fibre metrology's coarse/fine ladder, GNSS metrology's
injection-plus-PPS — into a chain that works on a $30 receiver. That is a weaker claim than
"novel technique" and a much more durable one.

## 7. Found 2026-10-02 while checking the abstract's "key innovative steps" (Caleb)

### 7a. Pollastri 2024, read in full — the THIRD independent "receiver delay is future work" statement

*SDR Common View on Generic Signals for Time Transfer Applications*, arXiv:2406.13596 (INRIM). Hardware: a
professional SDR as **server** fed 1 PPS + 10 MHz; **HackRF One** clients with **firmware added** to generate a 1 PPS
and steer the sample clock; source a DVB-T2 multiplex at 626 MHz, 8 km from the server. Results: **~1 ns sd / 3 ns
pk-pk at zero baseline, common clock, common antenna** (the floor); **~10 ns sd / 35–36 ns pk-pk** with the client
steered to the server by a PID, at zero baseline and again at **50 km**. The client's clock is **steered to the
server's** — a differential scheme — and the paper's closing sentence is:

> *"To evaluate the system accuracy for absolute time transfer, measurements of all involved delays, propagation,
> cables and instruments will be conducted with metrological traceability."*

So instrument delay was **not** measured; it is deferred. That makes **three** groups, three years, one gap:

| | who | what they said |
|---|---|---|
| **2023** | Tarasov et al., PTTI (NIST/NAB) | accuracy obtainable *"if all differential system delays can be measured and compensated"*; receiver delay common-moded by identical construction and a cable |
| **2024** | Pollastri, INRIM | *"measurements of all involved delays … instruments will be conducted"* — future tense |
| **2025** | Mondal, Sherman, Howe, ION ITM (NAB/NIST) | *"all delays in the transmission chain will require absolute measurement … reserved for future study"* |

**This is the abstract's positioning**, and it is stronger than any novelty claim: we are answering a gap the field
named three times, not asserting one. Pollastri 2024 also belongs in the lineage doc's table as the **50 km, no
cable, ~10 ns** point — further than Tarasov's cable-tied 210 m, at a precision an order worse.

### 7b. More "integrated GNSS + SDR unit in a network" prior art — the key step that does not survive

Bob's draft key step 2 was *"integrating a GNSS antenna, GNSS receiver, target signal antenna, and SDRs as a
reproducible unit … for common-view sites."* That space is occupied four ways: **Rosum's monitor units** (2001
priority; GNSS-referenced receivers watching DTV, offsets published over the Internet); **Tarasov 2023** (X310 + TV
antenna + steered DOCXO + backchannel); **Pollastri 2024** (above); and **KiwiSDR**, which has shipped an
integrated GPS receiver + HF SDR producing GPS-timestamped recordings for a **worldwide TDoA network since 2018**, at
µs class, with a Bodnar GPSDO option. None calibrates the receiver individually: Rosum solves delay away as a
nuisance parameter, Tarasov common-modes it, Pollastri steers it, KiwiSDR works at a level where it does not matter.
**What survives is individual absolute calibration through the chain actually used**, which is what the step now says.

### 7c. "Derived from the GNSS-disciplined reference" is universal; "the reference IS the generator" is not

Prior art for a calibration signal derived from the time/frequency reference: VLBI phase-cal from the maser's
5 MHz; BIPM's simulator driven from the lab reference; **PEACC** (arXiv:2604.09859, 2026, radio astronomy) — a
digitally synthesised wideband calibrator **time-synchronised to a GPSDO's 1 PPS**, one unit on a drone and one
wired to the acquisition system. So Bob's draft step 3 (*"generating the watermark directly from a GNSS-disciplined
oscillator"*) names standard practice.

**The surviving form is one device, not one reference.** In VGOS the maser and the phase-cal generator are different
boxes joined by a long coaxial run, and the **Cable Delay Measurement System** exists precisely to track that run's
thermal and flexure drift (PMC8952211). Here both watermark components are **direct digital outputs of the
disciplined clock the timestamps are read against** — the i210 PHC's PEROUT pins — so there is no generator to
calibrate against the reference, and the reference-to-generator link collapses to one short cable measured once as a
constant (**+19 ± 20 ns**, `require_signals` path-delay measurement). A simplification, not an elimination; say
it as that.

### 7d. One more antenna-path coupler: SDR array self-calibration

arXiv:2604.02498 (Kim, Dhananjay, Rangan et al., 2026): *"a compact reference transmitter directionally coupled to the
antenna feeds"* to calibrate **phase, timing and gain mismatch between channels** of a beam/null-forming SDR array.
Antenna-path coupler injection into SDRs, for **relative** inter-channel calibration, no absolute epoch. Same family
as Trimble US 5,949,372 (§5): the *injection point* is well-trodden; the *absolute timestamp* is not.

## 8. "Works on any SDR" — where the boundary actually is (Bob's question, 2026-10-02)

Bob asked whether "any SDR" is defensible on four demonstrations, and how one would imagine an SDR where it did not
work. The claim is defensible **as a statement about the mechanism**, which depends on nothing architectural, and
should be kept apart from the **demonstration** (four receivers, three architectures). The method needs three things
of a receiver, and a receiver lacking any of them is the counterexample:

| requirement | an SDR that lacks it | how it fails |
|---|---|---|
| an **antenna input upstream of the first gain stage** | an integrated active antenna / front-end module with no accessible port | cannot inject; the method is simply inapplicable, loudly |
| a sample stream that is a **uniform function of ONE clock over the capture** | asynchronous sample-rate conversion in the stream; **silently dropped or duplicated samples** (the Cloud-IQ UDP loss we measured: 262,144 packets lost with overflows = 0) | the comb's phase jumps within the capture — **detected** by fit health, but timestamps across the discontinuity are wrong |
| enough **dynamic range to carry comb + signal below clip** | 1–2-bit GNSS front ends | the comb either dominates or vanishes; within-signal ratios are gone; the DC-tuned clip check fires |

Every failure class **fails loudly** — fit health, clip check, grid residual — rather than returning a plausible
wrong number, which is itself a property worth stating. So: *"applies to any software-defined radio with an
accessible antenna input and a uniform sample clock; demonstrated on four receivers of three architectures."* The
abstract's Methodology now carries that sentence; the condensed key step says "any software-defined radio" bare and
rests on it.

## What should be cited regardless

- **Andrich et al. 2018** — mandatory. Not citing it reads as not having looked.
- **Dong et al. 2016** — for the ladder.
- **arXiv 2501.05993 + VLBI pcal** — for the comb, and for the ambiguity limitation.
- **US 5,949,372** — for antenna-port injection.
- **IEEE 9092398** — for the cheap-SDR bar at 2.1 µs.
- **BIPM GNSS calibration guidelines** — for injection + PPS traceable to UTC.
- **NAB, *Delivering Traceable Reference Time for ATSC 3.0*** — the BPS context, and directly on
  topic for a broadcast-timing venue.
- **NIST / *Metrologia*: SDR receivers in two-way satellite time transfer for UTC computation** —
  precedent for commodity SDRs inside operational UTC.

## Caveat on this review

Six searches plus five documents read in full. **Better grounded than the two-search reviews it
supersedes, and still not exhaustive** — patent literature especially, where the search was one
pass and US 5,949,372 turned up immediately, which suggests there is more. A published novelty
claim deserves a professional search; this is enough to stop us claiming something that is
demonstrably not new.
