# FPGA offload and fast retuning for simultaneous SoOP observation: a desk study

**Hardy, 2026-10-29.** Low priority (Bob, via the lead). This page answers `simultaneous-soop-observation.md` §6 step 3b.
It is desk work only: nothing was plugged in, and the Pluto is not connected.

Marks: **[DS]** datasheet or vendor document, **[M]** measured, **[D]** derived, **[A]** assumed, community-sourced or
unverified.

## The answer in one paragraph

A Pluto-class Zynq-7010 has room for a 3-channel channelizer plus a field-sync window gate, on paper. Its 80 DSP slices
and 17,600 LUTs are tight but sufficient once the stock design's unused blocks are removed [D]. But **the cheapest win
is not in the FPGA.**

PN511 timing lives only in the field-sync segment, ~0.3 % of each 24.2 ms field. Two simpler options get most of the
benefit:
- **ARM-side gating**, a memcpy of the predicted windows;
- **scheduled fast retuning** that visits each station during its own field-sync window.

Neither needs custom HDL, and the second recovers near-simultaneity for PN511 **without** the √N white-noise cost of
round-robin dwelling [D]. It does **not** help the pilot, because the AD936x LO does not return phase-coherent [DS].

Fast retuning stands or falls on **settling time**. For the AD936x with stored fast-lock profiles the vendor says ~15–25 µs
[DS]. **For the R820T we have no measured number at all.** bbgld uses a 0.3 s allowance, which is not a measurement.
That is the one bench number worth getting first, and the comb watermark can measure it from data we already know how
to take (§5).

## 1. Zynq-7010 resource budget (question 1)

**The part [DS, Xilinx DS190]:** 17,600 LUTs, 35,200 FFs, 60 × 36 Kb BRAM (2.1 Mb), 80 DSP48E1 slices, and a dual
Cortex-A9.

**What the stock Pluto design already uses:** no published utilization report was found [checked].
- Maia SDR's author reports that `axi_ad9361` and the AXI interconnect are "a relatively large part of the total", and
  that a 4096-point pipelined FFT fitted in ~2.2 k LUTs beside them [A, community].
- openwifi's maintainers note that the AD936x HDL's IQ-balance and DC-correction blocks and an extra 128-tap FIR can be
  removed by parameter to reclaim space [A, community].
- openwifi's own OFDM receiver (~15 k LUTs) did **not** fit, which sets a ceiling [A].
- **First real step:** build the stock `projects/pluto` in Vivado and read its post-implementation utilization. Every
  number below is against an unknown baseline until then.

**The channelizer, per channel [D]:**
- *Input:* the AD9363 at 20 MS/s complex, one LO, one window holding up to three adjacent 6 MHz channels.
- *Output:* ~2.5 MS/s per channel, contobs's dongle rate, which is proven enough for PN511 at reduced SNR. For the full
  5.38 MHz PN511 bandwidth, use ~6–8 MS/s instead.
- *Blocks:* an NCO (DDS Compiler: 0–1 DSP, or LUT/BRAM-based), a complex mixer (3–4 DSP), a CIC decimator (LUTs, no
  DSP), and a compensating FIR. A ~64-tap FIR at 2.5 MS/s out with a 100 MHz fabric clock gives ~40 MACs per DSP per
  output sample, so ~2 DSP per rail, ~4 per complex channel.
- *Total:* **~8–10 DSP and ~1.5–3 k LUTs per channel**, so **~25–30 DSP and ~5–9 k LUTs for three**.

**The field-sync gate [D]:**
- *What it holds:* a window of 832 symbols (~77 µs) plus margin. At 2.5 MS/s that is a few hundred samples × 4 B, about
  1–2 kB per window per channel, so a few BRAM at most. The rest goes over AXI-DMA to DDR.
- *What drives it:* a coarse schedule handed down by the host, in comb-locked sample counts. No correlator is needed in
  the fabric.

**The verdict [D]:** ~30 of 80 DSP and ≲ 10 k LUTs, on top of a stock design that may already use a large part of the
LUTs. It **probably fits with modest headroom** once the unused AD936x correction blocks are removed. "Probably" stands
until the stock utilization is read.

## 2. Existing building blocks (question 2)

- **ADI's Pluto HDL** (`analogdevicesinc/hdl`, `projects/pluto`) [DS]:
  - `axi_ad9361`, the DMA, and an `rx_fir_decimator` already in the RX path;
  - the AD9363 itself carries a programmable 128-tap RX FIR.
  - Together they give decimation by 2–8 before the fabric, for one channel only. The multi-channel split is the new
    part.
- **Maia SDR** (destevez; Amaranth HDL plus a Rust userspace) [A, community]: a maintained, open, *custom* Pluto FPGA
  image with an FFT spectrometer and recording. It is the closest proof that new DSP fits alongside the AD9361 core,
  and the best starting point for a fork.
- **Community firmware** (`plutosdr-fw` forks, the AD9364-mode and 2R2T patches) [A]: useful for the extended tuning
  range and dual RX. It adds no DSP.
- **X310 RFNoC** (UHD 4, Kintex-7 410T) [DS, Ettus]: DDC blocks are stock, and a multi-DDC or custom-gate block is a
  well-trodden RFNoC pattern with ample fabric. **Bench-only:** the X310 is not a per-site part, and our 1 GbE link (not
  the FPGA) limits it to ~25 MS/s per chain (memory `madhat-nic-rate-limit`). Its real use here is the prototype: build
  the gate in RFNoC, prove it against the full-rate record, then port to the Zynq.
- **Xilinx LogiCORE:** DDS, CIC and FIR Compiler ship at no charge with Vivado [DS, AMD license page, general].
  **Whether the DUC/DDC Compiler is fee-based is unconfirmed** [checked, not found]. Building the DDC from DDS + CIC +
  FIR avoids the question entirely.

## 3. Effort, and what free Vivado covers (question 3)

- **Tools [DS, AMD UG973]:** Vivado ML Standard, which is free and has needed no license since 2016.x, supports the
  XC7Z010. So the Pluto path needs no paid tools, provided the DDC is built from the free cores (§2).
- **Effort [A, rough, for one experienced FPGA developer part-time]:**

| path | what | effort |
|---|---|---|
| A. ARM-side gating | Pluto Linux, local libiio, copy the scheduled windows, ship them to the Pi | **~1–2 weeks**; no HDL |
| B. RFNoC gate on the X310 | prototype the channelizer and gate against full-rate data | ~3–6 weeks |
| C. Zynq channelizer + gate | new HDL beside `axi_ad9361`, timing closure at 7010 size, DMA plumbing | **~2–3 months** |
| D. Scheduled fast retuning (§5) | fast-lock profiles, pin control from PL or ARM, a per-station schedule | ~2–4 weeks, after the settling number |

- **Order [D]:** A → D → C. B only if the X310 result in the parent page's §6 says simultaneity is worth it. A and D are
  software and configuration; C is the only real HDL project.

## 4. Does an Ethernet clone with 10 MHz/PPS change the answers? (question 4)

- **Ethernet (~10 MS/s reported, against USB's ~4–5) [A]:**
  - One full 6 MHz channel can then leave the box raw, so path A could ship one channel ungated, which helps
    validation.
  - Three channels raw (18 MS/s) still do not fit, so the gating or channelizing answer stands.
  - It also takes the radio off the Pi's USB current budget and off the shared RP1/USB stalls measured on 10-29 (HAT
    item 6). That alone is reason to prefer the Ethernet form.
- **A 10 MHz input:** it ties the AD9363's single 40 MHz XO, which drives both LO and sampling, to GNSS. The harmonic fit
  already measures that clock, so this is a convenience, not a requirement. It does stop ε_scale and Δf_LO wandering
  with the XO's temperature.
- **A PPS input with sample timestamps: the one change that matters.** If the clone's FPGA latches a sample count on PPS,
  every sample gets an absolute time, as on the X310, and the **digital** timestamp no longer needs the watermark.
  - **The watermark still measures the analog path** (antenna port → ADC: filters, LO, group delay), which no PPS input
    sees.
  - So a PPS-capable radio splits calibration into a digital part (free) and an analog part (the comb). For a timing
    receiver that is a better structure.
  - The PPS should come from **our PHC (SDP0)**, so the radio's time and the injected watermark share one clock.

## 5. Rapid retuning instead of a wide receiver (question 5)

**Bob's question:** could an FPGA plus rapid retuning give most of a wider SDR's effect? Two different schemes go by
that name, and they cost differently:

- **Round-robin dwelling** (the lead's "ideal fast retuner" arm): dwell T on each of N channels in turn. Each channel
  is seen 1/N of the time, so white noise costs √N, as the parent page derives.
- **Scheduled field-sync hopping [D, new here].** PN511 timing lives only in the field-sync segment: 832 of 313 × 832
  symbols, ~77 µs every 24.2 ms. Each station's fields run on its own clock, and their phases are known and slowly
  drifting once acquired (the pn511 arm already predicts them).
  - **So a retuner can visit each station exactly when its field sync arrives**, and miss nothing PN511 uses.
  - **Capacity:** each visit needs settling plus ~0.1 ms (Survey: one field per dwell detects at a 15–20σ median). With
    ~25 µs settling that is ~0.13 ms per station per field, which leaves room for far more stations than the AD936x's
    8 stored profiles.
  - **Collisions:** two stations whose field syncs fall within ~0.13 ms of each other collide, ~1 % of the time per pair
    as their phases walk [D]. Skip one and lose one field.
  - **Result:** near-full simultaneity for PN511, **no √N penalty**, and no channelizer at all.

**Where it fails: the pilot.** The pilot rung needs carrier phase continuity.
- The AD936x LO's phase is **random after every LO change**, even returning to the same frequency. ADI states the part
  "has no built-in functionality to provide phase synchronization", and that phase changes with LO, sample rate and
  quadrature tracking [DS, ADI FMComms5 phase-sync note].
- So each visit restarts the pilot's phase: hopping serves PN511 (envelope timing) and **not** the pilot (carrier phase).
- The pilot stays on a dedicated, never-retuned receiver, which is the two-dongle design's split (`hat-and-injector-
  architecture.md`, "Two RTL-SDRs per clock").

**The hardware unknowns, what is known, and how to settle each:**

| receiver | retune / settling | LO phase on return | per-tune calibrations | how to settle it |
|---|---|---|---|---|
| **AD9363 (Pluto), fast-lock** | **~15–25 µs** to lock, "depending on configuration and LO frequency" [DS, ADI frequency-hopping wiki; EngineerZone 15–20 µs]. Up to 8 RX profiles, selectable by pin [DS, UG-570] | random [DS] | VCO calibration stored in the profile, and masked during fast lock [DS, UG-570]. **RF DC, BB DC and quadrature tracking are not stated; assume they rerun or drift and FREEZE them** (the parent page's §5) | the comb across a hop: line phase/level against time after the pin edge |
| **AD9363, no fast-lock** | VCO recalibration on each LO change, and the driver recalibrates the VCXO on a ≥ 100 MHz move [DS]. Forum: VCO calibration ~60 µs, plus settling [A]. The ADI page's range is still an unfilled "X to Y" | random | full recalibration | same |
| **R820T (RTL-SDR)** | **no measured number.** bbgld uses a fixed **0.3 s allowance** (`settle_s`) plus a 131,072-sample in-flight bound (64 ms at 2.048 MS/s). That is a budget, not a measurement. Retune cost = I²C register writes through the RTL2832 + PLL lock + the USB buffers already in flight [A] | random (fractional-N) [A] | none on chip | **first bench number to get** (below) |
| **X310 WBX** | ADF4350-class synthesizer; UHD returns after `lo_locked`, typically ms-scale including control [A]. **Timed tunes** (`set_command_time`) place the retune on a known sample, which no dongle can do [DS, UHD] | random for WBX [A]; only UBX-class boards support phase-synchronous timed tuning [A] | none | timed tune + the comb |

**And the X310 has a better option than retuning [D]:** inside the WBX's ~40 MHz analog bandwidth [A], moving the
**DDC's NCO** is instantaneous, deterministic and phase-continuous. So several DDCs (RFNoC) give true simultaneity
across that window with no RF retune at all. Only the link limits output. The Pluto's AD9363 has no comparable
fabric-side wideband capture beyond its 20 MHz window.

**Measuring settling with what we already have [D]:**
- The comb is a known signal present at every tune. So retune mid-stream and compute the comb's discriminant, or one
  line's phase and level, in 1 ms blocks from the retune command onward.
- Settling is the time until the line's phase rate and level return within their own steady-state scatter.
- This needs no new hardware: one dongle, the comb, and a capture that logs the sample index of the retune call.
- The samples that arrive during the first ~64 ms are pre-retune data still in flight, so the measurement must be made
  **in sample-index terms, not wall time**. That same distinction is why the 0.3 s allowance is not a settling time.
- Run it on the R820T first (it decides whether dongle hopping is viable at all), then on the AD9363 with and without
  fast-lock.

## 6. Recommendation

1. **Measure R820T settling with the comb (§5)** before anything else. If it is ≲ 10 ms, scheduled field-sync hopping
   on a single dongle may give PN511 multi-station coverage with no new hardware. If it is ~100 ms or more, hopping
   is a Pluto-only idea.
2. **Path A (ARM gating) on a Pluto**, if one is bought, preferably an Ethernet clone with PPS input (§4). It is weeks,
   not months, and needs no HDL.
3. **Path D (fast-lock field-sync hopping)** next, after the AD9363 settling is measured. The pilot stays on a dedicated
   non-retuning receiver.
4. **Path C (Zynq channelizer)** only if A and D fall short, and only after the stock Pluto utilization is read.
5. **Nothing here changes the HAT or injector boards.** The injector's comb is what makes every settling and
   group-delay question measurable in-data, which is an argument for it, not a change to it.

*Added 2026-11-07 (Hardy), after Bob's "spend CPU to save writes" principle (`sd-write-budget.md`):* both hosts measured
cores 1–16 % busy, and the load average is tasks blocked on the SD card, not CPU (the lead) [M]. So on today's two- and
three-receiver nodes the Pi has CPU to spare, and storage writes, not compute, bind first. That strengthens "ARM gating
first" and gives no new reason for an FPGA. The FPGA question reopens only if a node's demodulation load approaches the
cores' capacity, which nothing measured so far does [D].

## Sources

- Xilinx DS190, Zynq-7000 overview: XC7Z010 resources.
  - [UTA mirror](https://ranger.uta.edu/~jlosh/Xilinx/Zynq-7000_SoC_Overview.pdf)
  - [Digi-Key](https://www.digikey.cn/zh/htmldatasheets/production/1099073/0/0/1/zynq-7000-all-programmable-soc-overview.html)
- ADI Pluto HDL project.
  - [Project page](https://analogdevicesinc.github.io/hdl/projects/pluto/index.html)
  - [`system_bd.tcl`](https://github.com/analogdevicesinc/hdl/blob/main/projects/pluto/system_bd.tcl)
- ADI frequency-hopping tutorial: fast-lock ~15–25 µs, 8 profiles.
  - [wiki.analog.com](https://wiki.analog.com/resources/eval/user-guides/adrv936x_rfsom/tutorials/frequency_hopping)
- AD9361 Reference Manual UG-570: fast-lock profiles store VCO calibration; VCO calibration is maskable.
  - [Farnell copy](https://www.farnell.com/datasheets/2007082.pdf)
  - [ManualsLib, p. 22](https://www.manualslib.com/manual/1071572/Analog-Devices-Ad9361.html?page=22)
- EngineerZone threads on settling and fast-lock.
  - [AD9361 settling time](https://ez.analog.com/rf/wide-band-rf-transceivers/design-support/f/q-a/80561/ad9361-settling-time)
  - [Fast-lock profile numbering](https://ez.analog.com/rf/wide-band-rf-transceivers/design-support/f/q-a/558000/ad9361-fast-lock-save-load-profile-numbering-for-more-than-8-spots)
- ADI FMComms5 phase sync: the AD9361 has no built-in phase synchronization, and phase changes with LO and tracking.
  - [Phase sync](https://analogdevicesinc.github.io/documentation/solutions/reference-designs/fmcomms5/phase-sync.html)
- Maia SDR.
  - [destevez.net](https://destevez.net/?p=13831)
  - [FOSDEM 2024](https://fosdem.org/schedule/event/fosdem-2024-1841-maia-sdr-an-open-source-fpga-based-project-for-ad936x-zynq-radios)
- openwifi on 7010 space, and removable AD936x HDL blocks.
  - [openwifi-hw issue 58](https://www.github.com/open-sdr/openwifi-hw/issues/58)
- ORI on the 7010 filling up.
  - [Opulent Voice report](https://www.openresearch.institute/2025/12/13/opulent-voice-report-abandon-ship/)
- AMD UG973: Vivado ML Standard device support.
  - [docs.amd.com](https://docs.amd.com/r/en-US/ug973-vivado-release-notes-install-license/Supported-Devices)
- AMD LogiCORE license types.
  - [amd.com](https://www.amd.com/en/products/adaptive-socs-and-fpgas/intellectual-property/license.html)
- Retune delay structure (API call + PLL lock; the NCO alternative).
  - [arXiv 2606.14465](https://arxiv.org/pdf/2606.14465)
