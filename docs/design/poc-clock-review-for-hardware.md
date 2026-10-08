# PoC clock results, read for the hardware

**Hardy, 2026-10-07.** This is assignment 3 of `docs/charter/agents/hardy.md`. It reads the bench-prototype ("PoC") clock
record from FoB0 and FoB1 and asks one question: **what does it require of the HAT and the injector board?** It adds no
measurement. Every number below was re-read against its source page, which is named beside it.

Confidence marks follow the house rule:
- **[M]** measured on the source page;
- **[D]** derived;
- **[A]** assumed.

Board decisions referenced here are in `hardware-record-review.md`: i210, an injector board plus a TimeHAT-form HAT, and
an LF SDR built from a TIA and a PHC-clocked ADC.

## The PoC clocks as built

| | FoB0 — MadHat (timelab) | FoB1 — NewHat (an attic) | earlier: clkPoC3 |
|---|---|---|---|
| PHC | I210-T1 card, bare crystal | I210-T1 card, bare crystal; DS3231 RTC on the HAT stack | i210 |
| GNSS / EXTINT | ZED-X20P on USB, EXTINT marks SDP0 | ZED-F9T on USB, EXTINT marks SDP0 | ZED-X20P, with a TICC as external truth |
| discipline | ts2phc → bbgld | tm2servo → bbgld (~10-06) | tm2servo |
| watermark | SDP0 1 Hz PPS, SDP1 32 kHz comb, resistive combiners and pads | the same; L leg 20 dB pad, U leg 3 dB + 15 pF series cap; pad values **never verified by stepping** | — |

Sources: `measurements/2026-10-01-fob1-first-light.md`, `design/fob1-rf-chain-configuration.md`,
`design/bbgld-phc-discipline-lessons.md`.

## What the clocks achieved, against the 20 ns RMS target

| configuration | result | source |
|---|---|---|
| clkPoC3, tm2servo kp 0.704 / ki 0.256 | **5.2 ns** detrended sd by the external TICC [M] | `2026-09-19-tm2-servo-tuning-and-external-check.md` |
| MadHat, bbgld (X20P) | phase rms **6.1–6.7 ns**; TDEV 5.4 / 3.4 / 1.1 ns at 1 / 10 / 100 s [M] | lessons, replay and §15 |
| NewHat, bbgld (F9T), good samples | **14.5 ns rms** [M] | `2026-10-06-fob0-fob1-pn511-common-view-overnight.md` |
| NewHat in the attic, tm2servo at the old kp 0.044 / ki 0.001 | **409 ns rms, peak ±1.4 µs** [M]; F9T accEst 11–16 ns throughout, so the receiver is cleared and the oscillator plus the loop are the problem | `2026-10-02-newhat-phc-servo-excursion-reference-cleared.md` |

**Reading for the hardware.** The 20 ns target is met on the bench hardware with the right loop. The hardware's margin is
thin, though: 14.5 ns at FoB1 leaves 5.5 ns for everything downstream of the PHC, including the watermark chain and the
SDR timestamping. The failures (409 ns, ±1.4 µs) all trace to the **oscillator environment and the loop**, never the
receiver. Hardware can buy back margin on those two items.

## Findings that bind the HAT

1. **The PHC crystal is the dominant disturbance, and nothing senses it.**
   - **+239 ppb/°C** at the HAT-stack DS3231 (r = 0.967, 14.7 h), and +105 ppb/°C at r = 0.62 the next night [M] (the servo-excursion page, 10-03 amendments).
   - Open-loop ADEV **3.5e-9 at 2 s rising to 1.6e-8 at 512 s**, trend −58 ppb/h, on MadHat [M] (lessons).
   - The i210 has no thermal sensor.
   - ⚠ The ~10 ppb/°C figure in `2026-09-19-two-i210-crystal-comparison.md` was already amended in place to a correlation through ambient. It is **not** a live conflict.
   - **Requirements:**
     - a TCXO, not a bare crystal [D]. The charter makes a TCXO adequate and an OCXO a non-goal. A ±280 ppb-class TCXO cuts the thermal term by orders of magnitude against 239 ppb/°C.
     - a **temperature sensor on the oscillator's copper** (field req. 1).
     - DNP footprints for a PWM heater (field req. 2).
2. **The TM2 path's latency is irregular, and that is what limits the gains.**
   - TM2 over USB showed a dt histogram of 1 s ×332 and 5 s ×569, with latency ~0.1–1 s [M] (lessons table).
   - A stale-reader start (1,028 ms behind for ~10 s) and a ~4 s stall were both measured [M]; the root cause is open.
   - kp 0.704 / ki 0.256 goes unstable once latency reaches about one sample, so both hosts now run kp 0.4 / ki 0.08 [M] (lessons §15).
   - **Requirement [D]:** put the GNSS module on a **dedicated UART** with its timepulse to an SDP, not USB, so the observation path has a fixed, short latency. This does not prove that USB caused the stalls (that is open), but it removes a non-deterministic stage from the one path that sets the loop's stability margin.
3. **PEROUT state cannot be trusted from software.**
   - A PHC step killed the SDP1 comb (26.1 → 0.7 dB) while sysfs still read armed [M] (lessons).
   - An igb reset zeroes TSAUXC/TSSDP (CLAUDE.md RULE 1).
   - **Requirement:** a hardware readback of both PEROUTs. Either an SDP-to-SDP loopback into an EXTTS, or a small counter on the HAT, so bbgld can detect loss without re-arming (RULE 2's "detect, never silently repair").
4. **Boot ordering.**
   - igb seeds SYSTIM at 4.61 s and the DS3231 sets the system clock at 5.02 s, so the PHC seeds from stale time [M] (`reference/host-commissioning.md`).
   - **Requirement:** the HAT RTC must be readable before igb probes, or bbgld must re-seed. Specify the RTC with that ordering in mind. Fit GNSS V_BCKP to shorten re-acquisition [D]; F9T time to a steerable sample was ~115 s in the attic [M].
5. **Power and RFI.**
   - Only a negotiated 5 V / 5 A supply lifts the Pi 5's USB budget to 1.6 A; below that it is 600 mA.
   - On a 3 A supply, brownouts reset the i226 and silently un-armed PEROUTs (Caleb, `host-commissioning.md`).
   - A PoE splitter's **186.59 kHz** converter put harmonics in the AM band [M] (`2026-09-06-poe-splitter-rfi.md`).
   - Supply ripple once faked a PPS [M] (`2026-09-21-bbg0-off-arm-was-the-power-supply.md`).
   - **Requirements:**
     - PoE PD plus converter on the HAT, with a switching frequency chosen clear of AM and the comb grid, and filtered;
     - switchable VBUS per dongle, to recover wedges;
     - a supply sized for 5 V / 5 A.
6. **Storage must not stall the timing path** [M]: ext4 writeback stalled the TM2 reader for 2–13 s (lessons §16). This is mostly software. The hardware part is to specify NVMe or a high-endurance card, not a nearly full SD.

## Findings that bind the injector board

1. **Settable attenuation on each antenna leg, ahead of the injection point.**
   - FoB1's ch22 arrives 29 dB hotter than at FoB0 and rails the 8-bit converter at the lowest gain tried [M] (`fob1-rf-chain-configuration.md`, run9).
   - **This is a per-site value, so it must be settable:** a DSA, or at least a pad footprint.
2. **A high-pass in each direct-sampling or UHF leg.**
   - A 15 pF series cap (corner about 106 MHz) took the U leg's DC rail from 52 % to 0 % [M] (`2026-09-30-u-leg-capacitor-fixes-the-rail-and-uhf-appears.md`).
   - Caleb's 10-06 WBX result bounds what a cap does: it protects only a receiver listening below its corner, and in-band comb harmonics compress the receiver. **A pad does what the cap cannot** [M].
   - Design both in. Run clip checks tuned to DC (CLAUDE.md).
3. **The comb level has a window, not a target.**
   - The comb alone drove NANO1 to 0.88 of full scale [M].
   - Comb-on PPS detection fell from 92σ to 24σ, and notching recovered 65σ [M] (`injector-level-budget.md`).
   - The 1/f rolloff spans ~28 dB from 10 to 250 MHz, about one PE4312's 31.5 dB range [D].
   - **Requirement:** a DSA per watermark component, plus a separate UHF-weighted branch.
4. **Never let the combiner see `func=NONE`.**
   - A released pin moved the comb −3.5 dB, and up to 12 dB across runs [M] (CLAUDE.md RULE 2).
   - **Requirement:** buffer both PEROUTs on the HAT. Then the injector is driven by a defined source whatever the pin does, and the buffer's enable becomes the deliberate "off" state.
5. **Minimize connectors.** A marginal connection cost about 10 dB at VHF/UHF, and reseating fixed it [M] (`2026-09-27-the-uhf-vhf-comb-null-is-newhats-chain.md`). One board with U.FL test points replaces a cabled box (`injector-shielding-and-attenuator.md`).
6. **Pad values are claims until stepped.** Every pad in the record has disagreed with the bench at least once. On the board, make each fixed attenuation a footprint that the acceptance test steps, and log the setting beside every capture (CLAUDE.md RULE 2.2).

## Where the record is still unsettled (open, not contradictions)

- **Loop delay.** Lessons §10's **~41 s** belongs to the tm2servo era at kp 0.044 / ki 0.001 (a ~600 s limit cycle). The ~1 s picture belongs to bbgld (§15). Separately, MadHat's "full-sample delay" was re-attributed to a stale reader, whose root cause is open. The two figures describe different regimes; neither falsifies the other.
- **The fast 15–25 min excursions** at NewHat are not explained by the HAT-stack temperature (r +0.40) [M]. The standing hypothesis is forced air across a bare crystal. A TCXO plus an oscillator-mounted sensor (HAT item 1) is also the experiment that would settle it.
- **Pad values at both sites** are unverified by stepping.
- **SigNetCorr's −668 / −985 ns constant** in the MadHat free-run recovery is unexplained (`2026-10-06-signetcorr-recovers-madhat-free-run.md`). It is not a hardware item yet.

## What this sets up

The LF SDR's PoC tests (assignment 4) should copy the method that made these results trustworthy:
- an external truth instrument: the X310 LFRX, as the TICC was for clkPoC3;
  ⚠ *2026-10-07 (the lead):* the LFRX is **not installed** — Bob swapped in a BasicRX (1–250 MHz) at ~22:15Z; see
  `lf-sdr-poc-tests.md` LF-0 for the reinstall-or-verify choice.
- terminator-first baselines, i.e. a 50 Ω load first;
- predecessor-state invariance (RULE 2);
- recording the operating point beside every capture.
