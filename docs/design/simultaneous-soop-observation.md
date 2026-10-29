# Simultaneous SoOP observation: what time-multiplexing costs, and what a wider receiver would buy

**Status:** PROPOSAL, 2026-10-29 (the lead, from Bob's question the same day). Nothing here is measured yet. Marks:
**[M]** measured, **[D]** derived, **[A]** assumed or from a vendor/community source, to be verified. Co-owners proposed:
**Survey** (the SoOP ensemble and what it observes) and **Caleb** (the X310 and receiver calibration). Hardy for the Pluto
hardware path (his notes of 10-29 are folded into §5). Target: a future paper on the BBG architecture, not the Dec 1 PTTI papers.

## 1. The question

An RTL-SDR passes ~2 MHz, so a BBG clock today observes its SoOP ensemble **one channel at a time**. contobs rotates one
dongle through an HF comb epoch and three ATSC 1.0 channels (ch19, 24 and 33), and each SigClock is revisited about
every 30 s. **How would the clock's error change if it could observe 2, 3 or more 6 MHz channels at once, continuously?**

## 2. Why it might matter a lot [D]

`docs/design/oscillator-need-and-the-soop-floor.md` models a clock in a GNSS outage as a trade between the SoOP noise
averaged over τ and the oscillator's walk over the same τ:

```
E(σ_y) ≈ min over τ ≥ T0 of  sqrt( TDEV_cv(τ)² + (σ_y·τ)² )
```

On today's NIC crystals (σ_y ≈ 1e-8) the clock is **oscillator-limited**, E ≈ σ_y·T0, which comes to **240–330 ns at
T0 = 30 s**. The common-view SoOP floor itself is **15–17 ns TDEV** [M]. T0 is the revisit interval, and **multiplexing
is what sets it.** Continuous observation drives T0 from ~30 s down to the observable's own interval (a PN511 field every
24.2 ms; a pilot carrier tracked continuously). That moves the clock from oscillator-limited to floor-limited **on the
same crystal**.

The claim worth testing is **"bandwidth substitutes for oscillator stability."** It bears directly on the charter's
TCXO-adequate / OCXO-non-goal position.

Three effects are folded together, and the experiment has to separate them:

1. **Duty cycle and T0:** continuous versus a 30 s revisit.
2. **Simultaneity:** with all channels captured at the same instant, the receiver's clock error is common-mode, so
   SigClock − SigClock differences are measured directly. That is Survey's common-reference question, answered at
   every instant instead of across sessions.
3. **The session's shared error:** today one session's three channels share its HF comb epoch-fit error (~150 ns
   `shared_sd`, measured). A receiver with PPS-referenced timestamps needs no per-session epoch fit.

And one question the data answers whichever way it falls: **is the 15–17 ns floor a property of the signals, or of our
multiplexed receiver?** If continuous simultaneous observation lowers it, part of the floor was ours.

## 3. The experiment that isolates multiplexing: one recording, two schedules

Record continuously on the X310, then **subsample that same recording on contobs's actual schedule** (its dwell lengths,
its order, its retune gaps) to reproduce what a time-multiplexed receiver would have seen. Same antenna, same hour, same
receiver: **the only difference between the two results is the multiplexing.** That is the comparison effect 1 needs,
and it costs no second capture.

- **Rapid retuning (Bob, 2026-10-29: "could an FPGA plus rapid re-tuning give most of a wider SDR's effect?"):** subsample
  the SAME record a third way, on a fast round-robin schedule (e.g. ~30 ms per channel, so each PN511 field is caught,
  and a cycle of ~0.1 s for three channels). This is the IDEAL fast retuner, with no settling transient and no LO phase
  jump, so it bounds from ABOVE what a real one could do. [D] what to expect:
  - It recovers the **T0 effect.** Revisit drops from ~30 s to ~0.1 s, so on today's crystals σ_y·T0 falls to ~1 ns and
    the clock becomes floor-limited.
  - It recovers **near-simultaneity.** The receiver clock drifts ~0.1 ps across a 10 ms gap at 1e-8, so it is
    common-mode in practice.
  - What it does NOT recover is duty cycle. Each channel is observed 1/N of the time, so the white-noise part of TDEV is
    √N worse than truly simultaneous observation. The floor, a systematic, is unaffected.
  - **The open costs are hardware, and §5's desk study takes them:**
    - settling time per retune;
    - LO phase continuity on return to a channel. PN511 timing is a group-delay observable and doesn't need it; pilot
      carrier PHASE does, unless each dwell is referenced to the comb lines in the same capture;
    - per-tune group-delay repeatability, since the AD936x re-runs calibrations on a normal retune;
    - whether fast-lock synthesizer profiles avoid that.
  - The HF epoch is out of a Pluto's reach either way.
  - **One field per dwell is enough, and the cycle floor is retune SETTLING, not field length (Survey, 2026-10-29).**
    - *Detection [M]:* per-field PN511 significance on ch33 (cv1, every 50th field) has a median of 15.5σ on NewHat BBG0
      (p5 11.9σ, 0.1 % of fields < 8σ) and 20.0σ on MadHat BBG2 (p5 16.3σ, none < 8σ).
    - *Timing:* absolute PN511 arrival is multipath-limited, not SNR-limited. Its TDEV is flat at 127–172 ns from 46 s to
      25 min (X310, 09-13) [M], so more fields per dwell buy nothing there. In common view, cv1's 3.3 ns TDEV(1 s) at 41
      fields/s implies ~35–40 ns of white noise per field [D, white phase assumed]. One field per 0.1 s cycle then
      costs ~2× in short-τ white TDEV, the √N above.
    - *Shortest cycle:* the PN511 is ONE 832-symbol segment (~77 µs), and once acquired its timing is predictable to
      ≪ 1 ms. A dwell SYNCHRONIZED to the predicted field-sync instant needs only settling + ~0.1 ms. An unsynchronized
      dwell must be ≥ 24.2 ms (one field period).
    - **So the one hardware number this arm needs is retune settling.** On an R820T: retune between two pilots and time
      until the pilot phase is stable. It is **unmeasured** on our dongles. What bbgld does today is a fixed ALLOWANCE,
      not a measurement: `bbgld_radio._session` skips `settle_s` (default **0.3 s**, from the capture request) PLUS an
      in-flight bound of `bufs·buflen/2` = 131,072 samples (64 ms at 2.048 MS/s), counted in samples from the retune
      call (read from the code 2026-10-29; an earlier "0.1–0.5 s" here was from memory and is withdrawn, Survey).
  - ⚠ **How tight the ideal-retuner bound is depends on the rung.** Subsampling the X310 record has zero settling and a
    phase-continuous LO across dwells. So it is a fair upper bound on the **PN511 rung**, and a much looser one on the
    **pilot rung**: a real retuner loses the pilot's phase at every hop, unless its synthesizer is phase-coherent or
    the pilot is re-acquired each dwell, e.g. against the comb lines (Survey).
- **Receiver class (optional third arm):** a dongle running contobs alongside, on a splitter from the same antenna.
  Comparing it with the subsampled X310 record isolates the receiver (dongle + comb vs the X310's disciplined clock).
- **Metrics:**
  - per-SigClock TDEV(τ);
  - the N-channel ensemble TDEV(τ);
  - SigClock − SigClock difference TDEV, for simultaneity;
  - the holdover error E from §2, computed from each schedule's own data, not from the model.
- **Common view** needs a second continuous receiver at another site. Until there is one, compare against NewHat's
  dongle in common view (multiplexed); that is the honest limit of a one-X310 experiment.
- **Pre-register** the subsampling schedule and the metrics before reading the continuous record, as Survey does for
  her airband runs.
- ⚠ **The WBX has no preselection, so adjacent-channel intermod is a confound (Survey).** On 10-17 her TSID captures
  failed to decode RF20, RF25 and RF34 wherever a neighbour was ≥ 14 dB stronger, and FoB0's strong run has ~15 dB steps
  (ch19 −26.0 vs ch20 −41 dBFS at g19.7 on BBG1). Pick channels within ~10 dB of their neighbours, or budget for the
  intermod and measure it, since it moves exactly the per-channel phase this experiment compares.

## 4. What the X310 can do [M from the record, A where marked]

- Two WBX-120 daughterboards (Radio#0 and #1) on one clock, 25–2200 MHz. One UHD session can stream both; two
  *processes* on the two boards collide (Caleb, 2026-09-24).
- **MadHat's on-board Ethernet (`macb`) is safe to 12.5 MS/s; 25 MS/s kills the link** (`madhat-nic-rate-limit`). So on
  MadHat: 2 × 6.25 MS/s, **one 6 MHz channel per board: two non-contiguous channels**, e.g. ch19 and ch24.
- **Three or more channels need a 10 GbE host.** The HG image puts SFP1 at 10 GbE, and each board could then pass a span
  holding several adjacent channels [A: WBX-120 analog bandwidth and the stock FPGA's DDC count to be checked]. A Pi 5
  cannot do this; which host could is Bob's call.
- **Prerequisites before any capture:**
  - The X310 is back on the link (it is currently off it).
  - Clock and time source are the GNSSDO+, **and `set_time_next_pps` is called**. On 09-24 `t0_secs` was device uptime,
    not GPS (CLAUDE.md row).
  - The `usrp` radiolock is held.
- **Data volume:** 2 × 6.25 MS/s sc16 ≈ 50 MB/s, which can't be stored (Bob's rule: stream, keep only what we process).
  Process as we go, keeping only two things:
  - the pilot, narrowband (kHz);
  - short windows around each PN511 field sync (511 symbols every 24.2 ms, ~1 % of samples).

## 5. The deployable path: Pluto-class receivers (Bob's follow-up)

An X310 per site is out of reach for a self-funded network. An ADALM-Pluto or a clone is not. What it offers, from vendor
and community sources [A, to verify on hardware]:

| | ADALM-Pluto (stock) | relevance |
|---|---|---|
| RF chip | AD9363 | |
| tuning range | **325 MHz – 3.8 GHz** rated; the widely used AD9364-mode firmware setting reaches **~70 MHz – 6 GHz with no performance guarantee** | **UHF ATSC (ch14–36): yes, in spec.** VHF-high ATSC (174–216 MHz) and FM (88–108): only in the unguaranteed extended range. VHF-low (54–88 MHz): no |
| RF bandwidth | **20 MHz** (56 MHz reported with the same modification) | three adjacent 6 MHz channels in one window, ~9 at 56 MHz; both RX inputs share ONE LO, so one window per unit |
| host link | **USB 2.0, ~4–5 MS/s sustained** | **the binding limit**: less than one 6 MHz channel continuous at 16 bits |
| FPGA / CPU | **Zynq-7010** (FPGA + dual Cortex-A9 running Linux) | the stock HDL already instantiates an `rx_fir_decimator` in the RX path (`hdl/projects/pluto/system_bd.tcl`). Custom HDL is feasible; the 7010 is small, so budget DSP slices before promising a correlator |
| reference | 40 MHz crystal, ~25 ppm, no TCXO in the stock unit | our watermark (comb + PPS) does not need a reference input: the harmonic-fit slope measures the receiver's clock, as it does on the dongles. A clone with a 10 MHz/PPS input would be a bonus, not a requirement |
| clones | e.g. "Pluto+": Zynq-7010, gigabit Ethernet (~10 MS/s reported), 2T2R, microSD boot; some clone listings claim a 10 MHz/PPS input | Ethernet doubles the link but still doesn't carry 18 MHz of raw IQ |
| **HF** | nothing below ~70 MHz even modded | ⚠ **a Pluto cannot do the HF half of today's timing path** (Hardy). contobs's PPS ties run on direct-sampling HF epochs (BBG0 at 30.048 MHz), so a Pluto node still needs a dongle for the HF epoch, or a **UHF PPS tie, which is unproven**: UHF comb visibility at FoB1 is still open |
| **adaptive calibrations** | RF-DC, BB-DC and quadrature tracking, and AGC, all on by default | ⚠ each moves phase and amplitude on its own schedule, which is a **phase-step source** for a timing receiver, and AGC is our known `-g 0` trap. **Freeze them** (manual gain, tracking off after one initial cal) and record their state in the sidecar. A retune re-runs the VCO and RF-DC cals and changes group delay per tune, so never retune the production channel set (Hardy) |
| **power** | ~0.5–0.7 A at 5 V on USB [A] | tight on the Pi 5's 1.6 A budget beside two dongles, and over it with three. An **Ethernet clone** avoids both the USB budget and the shared-RP1 stalls in HAT item 6, so it's the preferred form (Hardy) |

**We already own one, and part of the table above is MEASURED, not assumed** (Caleb, 2026-10-29, from
`docs/measurements/2026-10-06-pluto-clone-terminated-baseline.md`). The unit is `pluto-03df67c2`, a "Rev.B (Z7010-AD9363A)"
clone, firmware v0.39-dirty, with the range extended to 70 MHz–6 GHz. It was **measured 10-06 on TimeHat, and is NOT
currently connected** (Survey, 2026-10-29: `lsusb` shows no 0456:* device and there is no USB network interface). The
registry's `pluto-03df67c2 FREE` is vocabulary, not presence. Using it means Bob plugging it in, which is a change
notice, and through a **powered hub**: the registry records that it tripped TimeHat's 3 A supply.
- **NF ≈ 9.5 dB, flat 161–521 MHz** [M], level with the R820T dongles at UHF, with 12-bit samples. Conversion is flat and
  steps cleanly with the gain setting, unlike the RTL gain labels. Gain must be set to MANUAL: it boots in slow_attack AGC.
- **The crystal is ≈ +17 ppm slow** [M], so the stock XO is about the "~25 ppm" class. `xo_correction` trims it to ≲ 0.5 ppm, but the
  XO has no TCXO and drifts with temperature, so the watermark's harmonic-fit slope must be refit continuously. On the Pluto the
  AD9363's RF PLL and BBPLL both derive from this one XO, so, as on an RTL dongle, LO and sample clock share one scale [A, from
  the AD9363 clocking architecture; check against a comb fit on this unit].
- **Calibration consequences** for the watermark on this receiver:
  1. **Zero-IF:** a DC term +9…+17 dB over the floor at every tune [M], so keep comb lines and pilots off DC. The RTL dongles
     don't have this.
  2. **The sampling-clock beat f_sb lands in its SEPARATED regime**, because abs(ε_d) ≈ 17 ppm (before trimming) is far above the
     ~1 ppm crowding limit. After trimming to ≲ 0.5 ppm it moves INTO the crowded regime, so for watermark work **leave
     xo_correction untrimmed and let the harmonic-fit slope carry the scale** (board field requirement 3: park the SDR clock a
     few ppm from the reference).
  3. **The fractional-N tune intercept** (the RTL R820T's −9.06 Hz kind) will exist here too. It is predictable only from the
     AD9363's PLL arithmetic, so it should be measured from the HF-equivalent intercept or a known carrier before any absolute
     carrier claim.
  4. **A bad tune at exactly 161.000 MHz** [M] (synthesizer misbehaviour below the rated 325 MHz). Check every sub-325 MHz tune
     before trusting it.
- **Not yet measured on this unit:** a comb-and-pulse TIMESTAMP (only levels and NF so far), the sustained USB rate under a real
  capture loop, and its delay through the AD9363's decimation chain, the Pluto's analog of the X310's +1767 ns DDC term.

**So the Pluto's limit is the link, not the RF, and its FPGA is exactly the fix.** On-board processing reduces three
adjacent channels to their pilots plus gated PN511 windows, which is well under 1 MS/s equivalent. Two levels:

1. **ARM-side gating, the likely answer (Hardy):** gating needs no correlation. The A9 only **copies** two things out of
   the internal AXI-DMA stream, which is not USB-limited:
   - the predicted field-sync windows, from a coarse schedule the Pi hands down. One segment in 313 is field sync, so
     ~0.3 % of samples before margin;
   - a decimated pilot.

   The Pi still runs the FFT correlation on the gated windows. The A9's job is memcpy at a small duty, not FFTs. It
   isn't fast enough to correlate in real time itself (roughly an order of magnitude slower than a Pi 5 core [A]), and
   doesn't need to be.
2. **FPGA channelizer + gate, the fallback:** per-channel DDC and decimation, plus a field-sync window gate. The gate's timing comes
   from a coarse lock the host hands down. This is a real HDL project, which makes it a Hardy-plus-Bob decision.

**One XO drives both the AD9363's LO and its sample clock**, as on the dongles. So its ε_scale and its Δf_LO come from one
source: the harmonic fit separates them, but they aren't independent errors to budget separately (Hardy).

**The contiguity census (Survey, 2026-10-29, desk-only from data on record) [M].** A 20 MHz window holds 3 whole 6 MHz
channels, or 4 pilots (each pilot sits +0.31 MHz into its channel, so 4 pilots span 18 MHz). A 56 MHz window holds 9
whole channels, or 10 pilots.

- **FoB0** (BBG1 on the DB8e, the 10-22 14:33Z split census, 9.16 Hz RBW):
  - *PN511-likely* (pilot ≥ 42 dB over local at g19.7) in channels **17–27** (11 contiguous, 66 MHz) and **31–35**.
  - *Pilot-usable* (≥ 20 dB at both gains) in **16–36**, all 21 contiguous.
  - **A 20 MHz window holds 3 PN511-likely channels** (e.g. 19–21, which keeps ch19, or 22–24, which keeps ch24) and
    4 pilots. **A 56 MHz window holds 9** (17–25, 18–26 or 19–27) and 10 pilots.
- **FoB1** (run9, pre-visit, whips; run10's usable-at-both-sites rule):
  - The common-view set is 17, 19, 21–25, 31, 33–35 (plus VHF 7, 9, 11, 13).
  - **A 20 MHz window holds 3 common-view channels** (21–23, 22–24, 23–25); **a 56 MHz window holds 7** (17–26).
  - ⚠ FoB1's U leg now sits behind 12 dB and ch24 pn511 is lost there. Which FoB1 channels are PN511-capable, beyond
    19/24/33, was never measured.
- **So:** at both sites a 20 MHz window holds **3 usable adjacent channels**. Today's 19/24/33 don't fit one window, so a
  20 MHz design picks a new set, e.g. 21–23 or 22–24 (losing ch19), or 19–21 (ch20 is weaker at FoB1).
- **Choose ensemble members as SigClocks, not channels (Survey):** ch24's two-state reference switch and ch22's separate
  field-timing clock make each of those two SigClocks. Avoid them as "independent" members, or count them as two.

**The cheapest simultaneity of all:** two dongles per node (~$80) give two channels at once, each at 2 MHz, which
contobs already shows is enough for PN511 at reduced SNR. That's two-at-once, not N-at-once, but it costs nothing new to
try. Hardy's `hardy/two-dongles` branch is relevant.

## 6. Proposed order

1. ~~**Survey:** a contiguity census from the ledger.~~ DONE 2026-10-29 (§5): 3 usable adjacent channels per 20 MHz
   window at both sites, 7–9 per 56 MHz. Survey co-owns the page and reviews §6 after her airband night.
2. **Caleb:** X310 prerequisites: back on the link, GNSSDO+ clock and time, `set_time_next_pps`, and a 10-minute
   two-board test at 2 × 6.25 MS/s on MadHat, logging overflow and loss.
   *Co-owned (Caleb, 2026-10-29), with three additions:*
   - **The DDC group delay at 6.25 MS/s** must be MEASURED in the same session. The paper's +1767.2 ns is for 12.5 MS/s, and
     the delay is rate-dependent. This also serves the calibration paper's GNSSDO+ re-measurement, so one X310 window can do
     both rates.
   - **The inter-board delay:** two WBX boards on one clock still differ in RF path and in DDC. A common-view comparison
     between the two channels needs that difference measured, i.e. the watermark into BOTH boards (RX2 is unfed today), or a
     splitter feeding both.
   - **One UHD session, two streamers on one clock,** with the per-board timestamps checked to start on the same PPS-set time.
3. **The lead + Survey:** the pre-registered continuous / subsampled experiment (§3) on two channels, a few hours.
3b. ~~**Hardy, low priority (Bob, 2026-10-29):** a DESK STUDY of FPGA offload, written up as a design page.~~
   **DONE 2026-10-29:** `docs/design/fpga-offload-desk-study.md` (Hardy). Its headlines:
   - A 3-channel DDC plus the field-sync gate probably fits the Zynq-7010: ~30 of 80 DSP and ≲ 10 k of 17.6 k LUTs [D].
     Step 0 is building the stock design and reading the utilization report.
   - **The PPS input matters more than Ethernet:** sample timestamps leave the watermark measuring only the analog path.
   - **NEW: scheduled field-sync hopping.** Visit each station at its own predicted field sync rather than dwelling
     round-robin. Each station's sync segment sits at its own instant in the 24.2 ms field, so every station is caught
     in every field. That recovers PN511 near-simultaneity with **no √N penalty and no channelizer**. Collisions are
     ~1 % per station pair. It does not serve the pilot: the AD936x LO phase is random after every LO change.
   - AD9363 fast-lock settles in ~15–25 µs [datasheet]. R820T settling is still unmeasured; Hardy's recommendation 1
     is to measure it with the comb, mid-stream, in sample-index terms.
   Its scope was:
   - the Zynq-7010 resource budget for a 3-channel channelizer plus the PN511 window gate;
   - existing building blocks (ADI's Pluto HDL, community Pluto firmware, RFNoC on the X310);
   - an effort estimate and Vivado's free-tier coverage;
   - Ethernet clones with a 10 MHz/PPS input;
   - **rapid retuning**: AD9363 fast-lock profiles, the retune time, LO phase on return, per-tune group-delay
     repeatability, and the X310's timed tunes.
4. **Decision gate:** if subsampling costs ≥ 2× in E or in ensemble TDEV, scope a Pluto-class node (Hardy), starting
   with ARM-side gating on one unit. If not, the multiplexed design stands and the result is publishable as a negative
   with its bound.

## Sources

- ADALM-Pluto: AD9363 range, 20 MHz bandwidth, Zynq-7010, ~25 ppm, the extended-range modification.
  - [RigPix](https://rigpix.com/rfboards/adalm_pluto.htm)
  - [ADI AD9363](https://www.analog.com/en/products/ad9363.html)
- The ~4–5 MS/s continuous USB 2.0 limit: [GNU Radio wiki, PlutoSDR Sink](https://wiki.gnuradio.org/index.php/PlutoSDR_Sink).
- The RX FIR decimator in the stock HDL:
  [`projects/pluto/system_bd.tcl`](https://github.com/analogdevicesinc/hdl/blob/main/projects/pluto/system_bd.tcl) and
  [the Pluto HDL project](https://analogdevicesinc.github.io/hdl/projects/pluto/index.html).
- Pluto-architecture boards with gigabit Ethernet (~10 MS/s) and 10 MHz/PPS claims, all seller and forum sources,
  unverified:
  - [hamradio.my](https://hamradio.my/?p=11900)
  - [sdr-radio.com LibreSDR](https://sdr-radio.com/libresdr)
  - [RadioReference forum](https://forums.radioreference.com/threads/substituting-a-microphase-antsdr-e200-for-an-analog-devices-pluto.492331/latest)
