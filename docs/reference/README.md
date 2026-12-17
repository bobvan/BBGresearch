# Reference

Durable how-to and specification material — the things worth re-reading when the work
returns to a topic months later.

**This table is a complete index of the directory.** It was 8 rows against 30 pages until
2026-09-25, so most of the section was unreachable for anyone browsing rather than grepping —
the same failure as an un-indexed memory, one layer out. **Add a row in the same commit that
adds a page.**

| Document | Covers |
|---|---|
| [disciplining-a-nic-phc-to-an-external-pps.md](disciplining-a-nic-phc-to-an-external-pps.md) | Locking a NIC's hardware clock to an external PPS: the both-edges-only limitation, tools that fail silently on negative arguments, and why a residual phase offset is the calibration rather than a fault |
| [tone-frequency-estimation.md](tone-frequency-estimation.md) | Matching the FFT interpolator to the window — a mismatch biases by up to 0.7 bins, and the bias vanishes at the bin centre so it hides well |
| [eloran-signal-spec.md](eloran-signal-spec.md) | The UrsaNav ILA-40 eLoran signal specification tutorial — citation and why it matters (PDF in the shared doc cache, not the repo) |
| [kiwisdr-capture-notes.md](kiwisdr-capture-notes.md) | Capturing IQ from a KiwiSDR: the 20-byte IQ header, keepalive, `ext_api`, and why a null needs a positive control |
| [lf-loopstick-guide.md](lf-loopstick-guide.md) | Buying or winding a 60–100 kHz ferrite rod antenna |
| [1990-tv-carrier-frequency-transfer.md](1990-tv-carrier-frequency-transfer.md) | Prior art: broadcast carriers for frequency transfer, and why its enabling condition is gone |
| [prior-art-lineage.md](prior-art-lineage.md) | The established literature on broadcast common-view time transfer, and what remains distinctive here |
| [degeneracies-that-present-as-agreement.md](degeneracies-that-present-as-agreement.md) | Why a degeneracy whose degenerate outcome LOOKS like agreement survives review, when the same degeneracy showing as a contradiction would be caught — plus the detection heuristic and the pre-registration control |
| [pending-decisions-for-bob.md](pending-decisions-for-bob.md) | The live list of decisions only Bob can make, with what each one blocks and what it costs to wait — written down because it had been living in message traffic |
| [memory-recall-and-the-unindexed-files.md](memory-recall-and-the-unindexed-files.md) | How agent recall actually resolves: it is index-mediated, a memory is indexed at THREE layers (`MEMORY.md` hook → file `description:` → body), the loaded index is a stale snapshot during any un-indexing, and the byte cap and the per-hook length guideline are different limits |
| [rtlsdr-lossless-capture.md](rtlsdr-lossless-capture.md) | Capturing from an RTL-SDR without losing samples: use `librtlsdr` async via `ctypes`, never SoapySDR, and keep all three loss checks because no single one suffices |
| [us-metros-frame-stamped-time-sources.md](us-metros-frame-stamped-time-sources.md) | Which US metros have GPS-locked, frame-stamped time like London's DAB. From the FCC licensing database (2026-12-16): 38 single-frequency (DTS) TV stations, three of them ATSC 3.0 hosts (WNUV, KASW, KVCW); ATSC 3.0 hosts per metro; BPS; WTVK as the reason Chicago's ch10 is GPS-locked; HD Radio's frame number as GPS time (untested) |
| [broadcast-time-codes-as-anchors.md](broadcast-time-codes-as-anchors.md) | RBDS Clock Time (0.1 s spec, unreliable on air), PSIP System Time Table (±1 s at the last CRC byte, plus the leap-second count) and the ATSC 3.0 bootstrap as **anchors**: both ATSC 1.0/FM codes carry UTC but neither reaches the PN511 field (24 ms), so a ms-class mark is still needed; what each buys, and how we could receive them |
| [host-commissioning.md](host-commissioning.md) | **Commissioning a Pi 5 host that carries SDRs, an I210 PHC and a GNSS receiver — install AND a VERIFY command per item with its expected reading** (5 V/5 A → 1.6 A USB budget, udev, DVB blacklist, usbfs, serials, radio map, PHC identity and pins, discipline, TM2, tools md5, disk, liveness). Written 2026-09-27 after NewHat shipped without one of the six documented RTL-SDR fixes |
| [rtlsdr-gotchas.md](rtlsdr-gotchas.md) | The RTL-SDR traps that present as a hang or a plausible number, not an error: usbfs stall, `-g 0` = AGC, `-n` dead, **DVB kernel driver wedges both dongles after ~2,000 open/close cycles**, `-D` takes no argument, soname `.so.0`, callback-cancel runaway, unpreselected direct-sampling ADC, two processes on one dongle. Graduated from memory 2026-09-27 |
| [rtldirect-capture-runaway-and-usb-recovery.md](rtldirect-capture-runaway-and-usb-recovery.md) | The `rtldirect` runaway (a cancel issued from libusb's own callback thread, delivering 113× the requested samples), its fix, and the three checks that tell a wedged dongle from one a person unplugged — the error text is byte-identical |
| [simultaneous-capture-on-a-pi.md](simultaneous-capture-on-a-pi.md) | Running an X310 at 100 MB/s and an RTL-SDR at once on a Pi 5 — the overflows were a one-packet receive buffer, not contention |
| [noise-source-what-it-can-and-cannot-settle.md](noise-source-what-it-can-and-cannot-settle.md) | A cheap broadband noise source: which question it answers, and why one of its two outcomes is uninformative before you start |
| [folding-a-pulse-against-absolute-time.md](folding-a-pulse-against-absolute-time.md) | Folding a pulse against absolute time — four ways to measure nothing, and the scope of the defect each one introduces |
| [watermark-timestamping-introduction.md](watermark-timestamping-introduction.md) | **Start here for the technique.** Watermark timestamping in two pages: the problem (a $40 receiver has no timebase), the idea (inject a GNSS-disciplined comb and PPS into the antenna path and recover them from the same samples), the parts (fine time, coarse time), what has been measured against hardware timestamps, what goes wrong. A summary of the repository's record; the PTTI 2027 papers are the full account. |
| [frequency-comb-to-time-comb.md](frequency-comb-to-time-comb.md) | The comb as a ruler: sharp in time ⇔ sparse in frequency, and why that duality is the whole engineering idea |
| [subtick-sawtooth-regimes.md](subtick-sawtooth-regimes.md) | Sub-tick sawtooth on a PHC periodic output, stated generally — written after the `r = 0` correction propagated from PePPAR-Fix |
| [perout-on-the-i210.md](perout-on-the-i210.md) | Driving PEROUT on the i210 and what differs from the i226 |
| [ptp-grandmaster-offset-from-phc.md](ptp-grandmaster-offset-from-phc.md) | Whether a PTP grandmaster can announce a time offset from its own PHC, worked through per scenario |
| [i226-clocking-and-synce.md](i226-clocking-and-synce.md) | i226 clocking: ONE 25 MHz crystal (not two), XTAL1 capped at 2 V, and no SyncE in either the part or the driver |
| [igc-pps-driver-faults.md](igc-pps-driver-faults.md) | Three PPS faults in the stock `igc` driver — the BBG design depends on all three fixes |
| [i210-t1-sdp-header.md](i210-t1-sdp-header.md) | The retail I210-T1's 6-pin SDP header, measured: which pins are SDPs, which are ground, and which is unsafe to drive |
| [i210-public-design-resources.md](i210-public-design-resources.md) | The i210 is far better documented publicly than the i226 — all-public sources for schematic-level design |
| [i225-i226-interchange-and-signed-nvm.md](i225-i226-interchange-and-signed-nvm.md) | An i225 schematic transfers to an i226, but the part needs a signed NVM image |
| [prior-art-soop-timing-surveys.md](prior-art-soop-timing-surveys.md) | Surveying signals of opportunity for timing: the prior work, and a growing list of pitfalls each paper paid for |
| [prior-art-comb-plus-pps-sdr-calibration.md](prior-art-comb-plus-pps-sdr-calibration.md) | Is "comb plus PPS to calibrate an SDR" new? Asked because a PTTI abstract's novelty claim depends on the answer |
| [prior-art-sdr-timestamp-calibration.md](prior-art-sdr-timestamp-calibration.md) | Calibrating the absolute delay of an SDR receive chain — including an independent confirmation of our own measurement |
| [prior-art-rosum-dtv.md](prior-art-rosum-dtv.md) | Rosum / Rabinowitz & Spilker DTV positioning (2001–2011): structurally the BBG contributing-clock network, with a 2001 priority date |
| [agent-handoff-gotchas.md](agent-handoff-gotchas.md) | What will silently produce wrong answers on this bench — the shared-hardware rules, and the failure modes that do not error |
| [hardware-self-tests.md](hardware-self-tests.md) | An inventory of every check this project has built, what each one actually proves, and which have never fired |
| [instrumented-run-logging-schema.md](instrumented-run-logging-schema.md) | What an instrumented run must log: the quantity that would have to change for each known failure mode to stay invisible |
| [claude-md-publishing-audit.md](claude-md-publishing-audit.md) | Whether this repo is safe to publish, audited against its own NEVER list — `CLAUDE.md` first, then all 719 commits on every ref. Verdict yes, with the two bounds that make the negative honest, and why a leak audit must inspect its hits rather than count them |
| [lab-instruments.md](lab-instruments.md) | Bench instruments index: tinySA Ultra (self-check, limits), the uncalibrated noise source (notch check only), the FY6900-class function generator (known square, settable duty, USB), the X310, and the pads kit (claims until stepped) |
| [hosting-a-bbg-clock-privacy.md](hosting-a-bbg-clock-privacy.md) | Plain-language privacy explainer for a prospective host: what your BBG clock keeps, what goes to the metro-area BBG servers, what other clocks see (never your location), what contributing costs, and which parts are built today |
| [holdover-specs-industry-context.md](holdover-specs-industry-context.md) | How commercial NTP/PTP GNSS clocks (Meinberg, Microchip, Safran, Timebeat, Masterclock) state holdover: error-after-duration vs duration-to-error vs per-year, by oscillator class, and why none states it at our 5–60 min / 20 ns scale. Context for the HAT crystal spec |
| [published-gnss-timing-delay-calibrations.md](published-gnss-timing-delay-calibrations.md) | Published GNSS antenna/receiver delay calibrations as a transfer standard: none for an F9T, GRX1200 or NetRS without the Harxon CHX600A; Píriz's F9T 28 ns, AR20/GNSS-750 antenna delays, ranked options |
