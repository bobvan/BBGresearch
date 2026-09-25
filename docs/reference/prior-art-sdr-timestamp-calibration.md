# Prior art: calibrating the absolute delay of an SDR receive chain

*Survey, 2026-09-10. Question asked: has anyone already calibrated a USRP X310's
receive timestamps, and is comb-plus-pulse injection into a commodity SDR a known
technique? Short answer: the mechanism is documented, the technique is established
in adjacent fields, the numbers we want are not published, and the one attempt to
fix it properly was never finished.*

## 1. Ettus documents the mechanism and explicitly declines to quantify it

Martin Braun (Ettus) on the `usrp-users` list, answering a report that
`set_command_time` produced a sample-rate-dependent delay on an X310:

- USRP timestamps **do not account for group delay** anywhere in the chain.
- The DDC's half-band filters contribute **"approximately 23 samples"**, plus CIC
  filters whose delay varies with decimation.
- The delay therefore **scales inversely with sample rate**, because different
  filters are switched in at different rates.
- UHD deliberately does not compensate: they "go with the simplest solution and
  don't", unlike GNU Radio's `declare_sample_delay()`. **"The application needs to
  handle [it] appropriately."**
- He declines to give figures: *"I always embarrass myself when doing math on the
  fly, so don't believe the exact numbers without doing the math yourself."*
- Running at the full 200 MHz master clock rate avoids the issue entirely.

**This is a direct, independent confirmation of our own measurement**, and it
locates our contribution precisely: Ettus states the shape of the effect and
declines the numbers.

| rate | our measured bias | in output samples |
|---|---|---|
| 25.00 MS/s | +831.5 ns | 20.787 |
| 12.50 MS/s | +1767.2 ns | 22.091 |
| 6.25 MS/s | +3662.6 ns | 22.891 |

Braun's "approximately 23 samples" against our 20.8–22.9 samples, arrived at from
opposite directions — his from the filter structure, ours from an injected
reference pulse — with our figure repeatable to ±1.3 ns. The residual variation
across rates (20.8 → 22.9) tracks the differing decimation chains, exactly as his
explanation predicts.

## 2. NIST hit the same problem on an X310 and did not finish the fix

Chao, Lee, Candell, Proctor, Shen & Lin, *Software-defined Radio Based Measurement
Platform for Wireless Networks* (NIST, coop. agreement 70NANB14H087) build a
latency-measurement platform on a **USRP X310** disciplined by IEEE 1588.

Their Fig. 11 places hardware Time-Stamping Units **immediately after the DDC on
receive and before the DUC on transmit**, "as close to the physical network
interface … as possible to mitigate timing uncertainty" — i.e. they identified the
DDC group-delay problem and proposed to timestamp *inside* the FPGA to avoid it,
with `Rx TSU` inserted between the existing `new_rx_framer` and `ddc_chain_x300`
modules.

A footnote and the conclusion both concede the point: **"Implementation of the
hardware TSU has not been completed yet"**, and the delivered system settles for
software timestamping at **"hundred-nanosecond or better"**.

So the FPGA route to this problem is proposed in the literature and left
unimplemented. **Calibrating the delay externally, by injecting a reference pulse
and measuring where it lands, gets the same answer without touching the FPGA.**

## 3. The right name for what we are measuring: *electrical absolute calibration*

The White Rabbit community has the vocabulary and the formal procedure. Jansweijer
et al. (Nikhef, VTT, NPL), *First electrical White Rabbit absolute calibration
inter-comparison* (arXiv 2201.08640, 2022) define it as calibrating

> "the time relationship between the internal timestamp and the external electrical
> time reference plane."

That is exactly our path bias, stated better than we had been stating it. The paper
also establishes the practice we should copy: devices calibrated **individually**
rather than as a bonded pair, so units can be swapped without an in-situ end-to-end
recalibration — which for a metro network of BBG clocks is the difference between a
deployable product and a lab demo. Their contribution is an **inter-comparison
between laboratories**, i.e. the same device calibrated independently and the
results compared — the discipline we should hold ourselves to.

**Adopt the term.** "Path bias" is our coinage; *electrical absolute calibration*
is the field's, and using it makes the work legible to the timing community.

## 4. The number to beat for pulse injection into a cheap SDR: 2.1 µs

The closest prior art to the BBG injector is PPS injection into an RTL-SDR's IF
stage, detected by correlating an expected pulse shape against the samples. Reported
accuracy: **worst case 5 samples, up to 2.1 µs at 2.4 MS/s** (see also
[the comb + PPS prior-art review](prior-art-comb-plus-pps-sdr-calibration.md)).

Two things follow. First, that is the bar: BBG's gen-1 target of 10 ns would be
**two orders of magnitude** better. Second, it is independent evidence for what we
concluded empirically today — **a single pulse is a poor observable.** Their limit
is the pulse-detection accuracy itself, not the reference.

Separately, Nanosecond-precision Time-of-Arrival Estimation for Aircraft Signals
with low-cost SDR Receivers (arXiv 1802.07016) shows ns-level ToA *is* reachable on
an RTL-SDR, with the binding constraints being the **8-bit ADC's dynamic range and
the fixed AGC** — both directly relevant to our injector level planning, and a
reminder that the injected comb has to coexist with the wanted signal inside 8 bits.

## 5. Comb generators as a phase standard are well established

Measuring group delay through a frequency converter with a comb generator is a
standard technique, not an invention of ours:

- *Group-Delay Measurement of Frequency-Converting Devices Using a Comb Generator*
  (IEEE Trans. Instrum. Meas.) — notably, the method "does not require access to, or
  even knowledge of, the LO signal", which is exactly our situation with a
  commodity dongle.
- Rohde & Schwarz app note 1EZ60 covers group delay and phase on frequency
  converters.
- Down-converter calibration standards use a **comb generator as the phase
  standard** alongside a power meter for magnitude.

This is strong support for the pivot proposed at the end of today's bench work:
**measure the comb's phase rather than hunt the pulse.** The comb is the
established phase standard; the pulse is the thing everyone struggles with.

## 6. Benchmarks from the timing community

- **BIPM GNSS receiver calibration**: combined uncertainty of absolute calibration
  quoted at **1.36 ns**. Relative calibration (the common technique) yields only the
  delay *difference* against a reference receiver — the same distinction we face
  between differential broadcast work and absolute time.
- Absolute GNSS calibration originated at Colorado University, operationalised by
  NRL, and requires a **GNSS hardware simulator** — expensive kit that BBG's
  injector is, in effect, a cheap substitute for.
- The X300/X310 PPS input wants a **5 Vpp** square wave; Ettus recommend an
  OctoClock with matched-length cables for multi-device work. Worth noting against
  our own 2.2 V loaded SDP drive.

## Where this leaves BBG

**Not novel:** comb generators as phase standards; the existence and mechanism of
DDC group delay; injecting a PPS into a cheap SDR; the concept of electrical
absolute calibration.

**Apparently unpublished, and ours to contribute:**
1. **Actual numbers for the X310's receive-chain timestamp bias versus sample rate.**
   Ettus explains the effect and declines to quantify it; NIST proposed an FPGA fix
   and did not finish it. A calibrated table with stated uncertainty appears to be a
   genuine gap, and we already have three points repeatable to ±1.3 ns.
2. **Comb-plus-pulse injection as a *combined* observable** — comb for precision,
   pulse only to resolve the integer. The prior art does one or the other: comb
   generators for group delay in instrumentation, pulses for cheap-SDR timing at
   2.1 µs. Using the pulse merely to resolve a 2 µs ambiguity, and the comb for the
   fine part, sidesteps the exact limit that pins the RTL-SDR work.
3. **Doing it on a commodity receiver rather than laboratory kit** — the BIPM
   absolute path needs a GNSS simulator; White Rabbit needs fibre and an FPGA.

## Sources

- [usrp-users: X310 set_command_time delay dependent on sampling rate](https://www.mail-archive.com/usrp-users@lists.ettus.com/msg18147.html)
- [Chao et al., Software-defined Radio Based Measurement Platform for Wireless Networks (NIST)](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=918707)
- [Jansweijer et al., First electrical White Rabbit absolute calibration inter-comparison, arXiv:2201.08640](https://arxiv.org/abs/2201.08640)
- [Nanosecond-precision ToA Estimation for Aircraft Signals with low-cost SDR Receivers, arXiv:1802.07016](https://arxiv.org/pdf/1802.07016)
- [Group-Delay Measurement of Frequency-Converting Devices Using a Comb Generator (IEEE)](https://ieeexplore.ieee.org/document/5446403/)
- [Rohde & Schwarz 1EZ60, Group Delay and Phase Measurement on Frequency Converters](https://scdn.rohde-schwarz.com/ur/pws/dl_downloads/dl_application/application_notes/1ez60/1EZ60_1E.pdf)
- [BIPM Guidelines for GNSS equipment calibration, Annex 1](https://webtai.bipm.org/ftp/pub/tai/publication/gnss-calibration/guidelines/archive/annex-1_operational-procedures-20210216.pdf)
- [Research on Absolute Calibration of GNSS Receiver Delay through Clock-Steering Characterization](https://www.mdpi.com/1424-8220/20/21/6063)
- [Ettus KB: X300/X310](https://kb.ettus.com/X300/X310)
- [Ettus KB: Synchronizing USRP Events Using Timed Commands](https://kb.ettus.com/Synchronizing_USRP_Events_Using_Timed_Commands_in_UHD)
- [Time and sample rate synchronization of RTL-SDR using a GPS receiver (IEEE)](https://ieeexplore.ieee.org/document/9092398/)
