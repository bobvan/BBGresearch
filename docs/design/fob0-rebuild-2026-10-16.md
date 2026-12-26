# FoB0 rebuild, Friday 2026-10-16: the plan

*Lead: BBGresearch, folding three halves: Hardy (injector hardware,
[fob0-interim-injector-build.md](fob0-interim-injector-build.md)), Caleb (levels and calibration), Survey (antennas,
dongles, common view). Written 2026-10-16. Marks: [M] measured, [D] derived, [A] assumed.*

## What Bob asked for

1. **PiFace** running again.
2. **MadHat's comb generation and injection rebuilt robustly**, so other bench work doesn't bump it. Eras A/B/C on
   MadHat each came from re-dressing or a cleaning crew [M].
3. **TimeHat as a BBG clock with no GNSS**, with all the dongles and SoOP it can use, to test time transfer to clocks
   that never have GNSS.

## Decisions Bob needs to make before Friday

| # | question | recommendation |
|---|---|---|
| 1 | Which dongles are on the shelf and working? On the bus now: MadHat NANO1 + BBG2, TimeHat BBG1, NewHat BBG0 (FoB1). | TimeHat needs 2-3. BBG3 and the R820T are the candidates, then NESDR1. |
| 2 | PiFace's role: GNSS reference, another BBG clock, or back to PePPAR? Its last record is undervoltage on GPIO power. | Power it from the 5 V 5 A supply first. The role is Bob's call. |
| 3 | TimeHat goes to **daemon mode**: bbgld owns the i226 PHC, PePPAR-Fix's ptp4l (serverOnly, free_running, running now) stops, and the SDPs get our roles. | Yes. The lead tells peppar-fix-30 once Bob confirms. The handback stays "all SDPs NONE". |
| 4 | Is MadHat's injection rebuilt to the **same electrical values** (Caleb) or the **passive tee** (Hardy)? | **Same values on MadHat Friday, the tee on TimeHat from day one, and the tee on MadHat ~3 days later as its own change.** See below. |
| 5 | Are the buffer parts (SN74LVC2G17/1G17, the LDO, SOT-23 breakouts) on hand? | If not, order now. The buffer is a later drop-in, not Friday. |
| 6 | DB8e indoors or outdoors? | Either works for the first week. Record its location type and feedline length. |

## The one disagreement, and how it's resolved (item 4)

- **Caleb:** rebuild to the same electrical values (PPS pad 3 dB, comb pad 13 dB, resistive combiner, watermark before
  Wilkinson #1) and change only the mechanics. Every level, δ and inter-dongle agreement on record is at those values [M].
- **Hardy:** Friday is a new era anyway, so build the passive tee now. Each SDP gets its own series R and C onto the
  line, with no pads and no shared combiner node. It removes SDP0's DC load step, a candidate for the 1 Hz code step.
- **Resolution:** both are right about different things. The tee's effects are things we want to MEASURE: the EXTINT
  arm step when SDP0's load goes, and the change in the 1 Hz step. They are only attributable as a one-variable change,
  by the same argument Hardy makes for the buffer. So:
  - **MadHat Friday:** the new plate and coax pigtails, at today's electrical values. Fingerprint it (below).
  - **TimeHat Friday:** the tee from day one. TimeHat has no characterization worth preserving: its RF path changed
    unannounced after 10-08 [M].
  - **MadHat ~Mon 10-19:** swap the module for the tee box (four captive SMAs, plus the 47 Ω), then a ≥ 24 h before/after fold.
  - **Buffer later:** its own change after that.
  - The cost is one extra MadHat visit, which Bob can make (unlike NewHat).

## MadHat (FoB0, GNSS-referenced), Friday

- **Mechanics** (Hardy's page, *MadHat* and *Mechanical*):
  - A keyed, glued housing on I210-T1 header pins 1-4, never 5 or 6.
  - A pigtail board with **0 Ω links, the 47 Ω footprints left EMPTY** (the 47 Ω goes in Monday with the tee), then
    captive RG-316 ≤ 30 cm. This replaces the ~150 cm of wire, the prime suspect for the dressing-dependent levels
    (Caleb [A]).
  - ⚠ **That wire-to-coax change is itself electrical**, unavoidable, and the point of the rebuild. It is era D's
    defining change, so "same values" means same pads and network, not the same chain (Hardy).
  - **Today's network (3 dB and 13 dB pads, both combiners) is built as a MODULE** with four SMA bulkheads (PPS, COMB,
    ANT, OUT). The tee box shares its ports, spacing and mounting holes, so Monday's swap is four nuts and ~10 min,
    with nothing else moving. Keep the removed module, labeled, as the swap-back control (Hardy's page, *Staging*).
  - One plate carrying the pads, the watermark combiner, the antenna combiner and Wilkinson #1. Everything screwed or
    clamped, no free SMA chain longer than two parts, SMAs torqued.
- **Electrics:** unchanged. PPS 3 dB, comb 13 dB, resistive, watermark joins BEFORE Wilkinson #1. That's what made two
  dongles agree to 0.8 ns in the wander test [M].
- **SDP0 and SDP1 driven from first power-on.** Never func=NONE (RULE 2).
- **The foam comes off for header work.** Put it back, log the time, and expect ~1 h of crystal re-settle.
- **Antenna and dongles as now:** Mornixol (roof) → injection → Wilkinson #1 → NANO1 (bbgld survey: pn511 ×3 and the
  watermark proofs) and BBG2 (continuous ch33, contobs).

## TimeHat (FoB0, never GNSS), Friday

**Hardware:**
- The **tee box** (Hardy).
- **Comb on SDP0**, the HAT's SMA, at 32 kHz as now: proven, 25/25 lines on 10-06 [M].
- **PPS on SDP3**, the U.FL, only after a loopback into SDP1 ("Input" SMA) as EXTTS shows it lands on the PHC second.
  - Stock igc puts 1 PPS in frequency mode, off the second (`igc-pps-driver-faults.md`, fault 1).
  - TimeHat runs 6.12.75 with an igc module from `updates/dkms` [M, 10-16]. That is probably the TimeHAT patch, but
    the loopback decides.
- **Nothing hangs on the HAT's connectors.** Use jumpers tied to the plate within 3 cm, and mate the U.FL once and tack
  it. **Cut the SDP0 (comb) jumper to ≈ 18 cm or 36 cm of RG-316** (half-waves at 585 MHz), never ≈ 9 or 27 cm. With no
  source resistor and a ~1 kΩ tee input, odd quarter-waves resonate, up to ~+6 dB and drifting with flexing and
  temperature (Hardy [D]).
- **Contingency, DNP on both tee boxes:** a UHF branch on the COMB tap only (220 Ω ‖ 2.2 pF), ≈ +11 dB at 585 MHz, fitted
  only if the ch33 margin is short. Never on the PPS tap. Re-check ≤ 10 % ADC peak after fitting (Hardy).

**Antennas** (Survey):
- **DB8e**, both halves combined, aimed at the main co-sited towers. This is standing configuration B: separate antennas,
  which is realistic. It changes antenna AND host together, so independent wander there means antenna-or-host; only the
  three-leg version (below) separates the two (Survey).
- **The VOR dipole** for the VHF arms: FM 19 kHz, VOR, NOAA 162.55.
- Check ADC peak on the DB8e leg, and fit an FM band-stop if it's needed.
  - ⚠ *Corrected 2026-10-16 (Survey):* this line used to say "DB4e0 indoors carried FM +25 dB and VHF ch8 +15 dB above
    the Mornixol [M]". **That reading was the tinySA's LNA in compression, not the antenna.** On the NEW antenna FM drives
    the LNA ~20 dB into compression and the "ch8" line is FM's 2nd harmonic made inside the tinySA (−52 dBm LNA on, −92
    off, at 181.76 MHz) [M]. For DB4e0 on 10-14 the same mechanism is [D]: the same FM clamp value (−32), a ch8 excess and
    a raised floor, but no LNA-off check was taken, and DB4e0 has since moved. The 10-14 DB4e0 levels likely understate
    UHF, so their margins over the Mornixol are unreliable.
  - **Take antenna level sets with the tinySA LNA off.** With it off the tinySA is linear (att 0 vs 10 within ±1.5 dB).
    Firmware V0.4.5.1 refuses `attenuate` with the LNA on.
  - **What still stands:** a strong FM carrier can compress a front end, so a dongle's ADC peak still needs checking.
- There is no MF/HF antenna, so AM and WWV are dropped. NTS gives the integer second.

**Dongles** (Survey): three fit the 1.6 A budget, ~0.9 A.
- **BBG1, continuous ch33** on DB8e. It is BBG0's matched pair (FoB1's continuous dongle), not BBG2's model (an
  RTL-SDR V3, 2022). So the MadHat-TimeHat chain-delay difference must be calibrated by the zero-baseline test, not
  assumed equal (Survey, correcting her own earlier note).
- **A survey/epoch dongle** (BBG3 or the R820T) running pn511 ch19/24/33.
- The VHF arms either get a third dongle on the dipole, or the survey dongle sits on a resistive sum of the DB8e leg
  and the dipole. A third dongle is cleaner.
- ch24 does not go on the continuous arm: it switches between two references ~96 ppb apart [M].
- **The continuous legs need the watermark visible at UHF (ch33, ~585 MHz)** on BOTH hosts, so each continuous stream
  is tied to its PHC in place, without HF-epoch retunes. This comes from Survey's run5 two-site result (10-16) [M]:
  continuous observation reached TDEV 11-12 ns at 2-16 min, against 15-16 ns duty-cycled from the same fields, so
  1.3-1.4×. The floor at ≥ 5 min matches an unresolved per-tie residual of 7-17 ns, so the TIE is the limit, not the
  observable. MadHat's NANO1 already sees the comb at UHF (too strongly at gain 40.2). BBG2 and BBG1 have to be
  checked, inside the ≤ ~10 % ADC-peak bound. This is option 1 of `continuous-observation.md` *Tying a continuous
  stream to the PHC*.
  - **Measure it in fingerprint step (b), per continuous dongle at ch33 and its running gain** (Caleb): the comb's RMS
    share of the ADC, PN511 folded σ, and comb line SNR. Masking is a comb-to-ATSC RATIO at the ADC, not a property of
    the pad. On a strong feed, 13 dB is likely fine [A]; that failed only on 10-05's ~10 dB weaker indoor feed.
  - **Pass line (Survey, the tie owner): ≥ 40 dB per line in 2 s COHERENT integration (Hann, ENBW ~0.75 Hz), on ≥ 10
    lines, after notching the pilot and the strongest ATSC energy.** That is ≈ 9 dB in a 1 kHz Welch RBW. The two
    differ by 31 dB, so always say which. MadHat adds +4 dB for Monday's tee: ≥ 44 dB (≈ 13 dB at 1 kHz) on today's
    network. TimeHat: ≥ 40 dB through its tee. 26-40 dB means "works, no gain": < 5 ns, no better than today's HF tie.
    - **Order:** use ONE fixed PM order m*, the strongest at the tune, for every harmonic, and record it with adj. Never
      sum orders for timing, because they carry different phases. If m* sits near a zero of J_m*, use the next order,
      and re-check m* after any change in adj regime (Survey).
    - **Scope:** step (b) runs into a 50 Ω load, so no ATSC is present. With the antenna on, the same SNR must hold after
      the notch, and the comb must not raise the ADC peak.
    - Why 40: σ_τ ≈ 10^(−SNR/20) / (2π · f_rms · √N), with f_rms ≈ 0.5 MHz. With N = 10, < 5 ns needs ~26 dB and < 1 ns
      needs ~40 dB. The HF tie already leaves 5-12 ns per tie, so a UHF tie must aim at ~1 ns or it buys nothing [D].
    - It is necessary, not sufficient. The HF tie is already systematics-limited (SNR predicts ~0.02 ns, chunk scatter
      0.3 ns), and at UHF the lines are M ≈ 4.7 sawtooth sidebands, with the period-2 modulation, sharing the band
      with ATSC.
  - **No-touch check already run (Caleb, from NANO1's ~10.5k roof-feed sessions since 10-08, comb on, gain 40.2):** ch33
    folds ~27× over control with ATSC-segment adc_peak median 0.35, so 13 dB is fine on BBG2's leg [D]. **But ch24's
    adc_peak is 1.000 at 40.2 on nearly every session.** That is the feed, not the comb, and it says only that SOMETHING
    clipped (ch24 still folds on 99.9 % of sessions, so it may be rare 8VSB peaks). Carry clip_frac into the obs row
    first: bbgld computes it at ~1162 and drops it today. Then set a ch24-only gain if clip_frac > 1e-3 (Survey).
  - **A visible UHF comb is not yet a good UHF tie.** At n ≈ 18,000 the lines are M-th PM sidebands, and 519 MHz showed
    a period-2 edge modulation. Before a UHF tie replaces the HF-epoch tie, run both on the same captures for a few hours
    and gate on the difference (UHF tie) − (HF tie) at the same epochs (Caleb's statistics, 10-16). This is the real gate:
    - (a) mean |μ| ≤ 2 ns with standard error ≤ 1 ns. The run length is set by the difference's MEASURED sd: if it
      carried the HF closure's 7-17 ns per tie, that is ≥ ~150 ties, i.e. overnight, not 1 h. A ≤ 2 ns gate over 1 h
      would sit below its own noise.
    - (b) slope of the difference ≤ 1 ns/h, so drift can't hide inside a passing mean.
    - (c) the UHF tie's OWN precision: the sd of successive-tie differences / √2, which must reach ~1 ns.
    - **The difference also discriminates run5's floor** (lead): both ties sit in one capture against one PHC, so no
      EXTINT or servo term enters. If its sd is ≪ 7-17 ns, run5's unresolved per-tie residual was the TRUTH side (e at
      the ties), not the comb tie.
    - **But the difference does NOT cancel the retune slip** (Caleb): the two ties sit on different tunes, so it carries
      any per-retune sample slip (still open: the ~10-15 ns retune closure, the epochslip test). A quiet difference
      clears both the tie and the slip. A noisy one is split by the HF-epoch closure that brackets the retunes: if the
      closure is quiet and the difference noisy, the noise is the UHF tie.
    - **Run it on MadHat first:** its EXTINT has no glitch correction (1 s noise 4-6 ns), so it is the cleaner test.

**Truth** (Caleb + Survey): TimeHat must never STEER from GNSS, but something must MEASURE it, or nothing scores the
transfer.
- GNSSDO+ PPS through a **PPS distribution amp**, NOT another TEE leg, which would change the edge everyone else times.
  Re-measure MadHat's PPS arms after adding it.
- It goes into SDP1 (EXTTS) after the loopback check is done. Record the cable length to ~10 cm (0.5 ns).
- **"Never applied" is structural.** Log the truth through a plain EXTTS logger (`sdpin.py`-style). NOT `bbgad@extts`:
  that folds into the KF as a bias arm. And NOT bbgld's EXTINT path.

**Software: the long pole, and it is ours, not Friday's.**
- bbgld today leaves STARTING only on "first valid EXTINT".
- In HOLDOVER it holds a frequency; it does not steer from SoOP. Steering from SigNetCorr ("network GNSS") is not
  implemented.
- So a never-GNSS bbgld needs, in order:
  - **(i) A never-GNSS start and measure-only mode: NEW CODE, small but real** (Caleb's read of origin/main, 10-16).
    - CALIBRATING does NOT give it: EXTINT still folds into the KF and the arm biases. `gnss_withheld` is always False
      in CALIBRATING, so every ok edge reaches `observe("extint")`; only steering is withheld. That is deliberate
      (~212: "arm biases stay learnable").
    - Observe-only HOLDOVER does withhold EXTINT from the KF. But it is a capped window entered from LOCKED.
    - With the truth on a separate logger, TimeHat's bbgld has no EXTINT and sits in STARTING forever.
    - So we need: initial time from NTS, then a mode that runs the KF on SoOP alone, with no EXTINT arm. It holds the
      PHC first; it steers in (iii).
    - **Interim, if wanted:** back-to-back observe-only HOLDOVER windows on TimeHat, with the truth PPS as EXTINT.
      Honest about what they are, and not never-GNSS: the arm biases were learned against EXTINT just before each
      window. ⚠ bbgld's EXTINT is TIM-TM2 from a u-blox receiver timing the PHC's PPS, not a raw EXTTS. So the interim
      needs a receiver on TimeHat (PePPAR's F9T on the TimeHAT, if fitted and Bob agrees) or a new EXTTS-as-EXTINT path [A].
  - **(iii) Steering from the KF with SigNetCorr in**, via `bbgad@exchange-in` → `observe_tx`. This is the real
    network-GNSS clock.
  - **(iv) bbgnd off the 240 s solve cadence** (Bob, 10-16): event-driven, or at least at the fastest clock's cadence.
- Friday's hardware is useful from the interim on; the never-GNSS result needs (i).

## Common view and the zero-baseline test (later, not Friday)

- **Zero baseline:** TimeHat on a leg of the Mornixol feed, beside MadHat. Geometry and wander cancel, so it calibrates
  the chain-delay difference (Caleb's test order: zero baseline before separate antennas). It needs:
  - the split BEFORE either watermark, with each clock injecting on its own leg;
  - more isolation than one Wilkinson gives: 5.7 dB at 100 MHz, 25.6 at 519 [M];
  - **different comb frequencies per host**, so every fit names its PHC. **Caleb: 31.25 kHz on TimeHat** (period
    32,000 ns, divides 1 s; tick-clean at adj = 0, so record adj beside every TimeHat f_m). Odd-odd coincidences never
    happen for either pairing. A 32 kHz odd line meets the other comb's EVEN line at 4 MHz × odd (every 8 MHz) for
    31.25 kHz, against 0.8 MHz × odd (every 1.6 MHz) for 25 kHz. That matters only at VHF/UHF, where the evens are
    within ~1-16 dB of the odds, and the fits can mask the short known list (Caleb + lead). Confirm i226 realizability first: `comb_arm_guard` is i210-derived. Prove the other clock's comb is ≥ 20 dB
    down at each dongle, AND check the other clock's PPS parity there: the PPS picks the cell, so a cross-host PPS
    could flip a cell choice (Survey).
  - **Schedule it after MadHat's tee swap,** so both legs have like injection (Caleb).
- **Survey's three-leg version** (MadHat BBG2 on the Mornixol; TimeHat BBG3 on a Mornixol leg; TimeHat BBG1 on the
  DB8e) does both tests at once, at the cost of one more dongle.

## Recorded at build time (Caleb). This is the fingerprint every later bump is detected against.

- **Pads measured additively,** never by removal: add a known pad and require ~10 dB per 10 dB on the comb. Label each
  pad with its MEASURED value (09-26: 30 + 2 was fitted where 1 + 2 was believed).
- **Every cable:** type, impedance, measured length, photo. The feedlines to ~10 cm, with a velocity factor or a TDR
  reading. MadHat's ~14 m (75 Ω) is the uncalibrated segment upstream of the watermark.
- **Receiver map:** serial → leg → host → USB port, read back. Pin dump plus `adj`. `codedrift`.
- **Per dongle, in order:**
  - (a) 50 Ω load, watermark off;
  - (b) 50 Ω load, watermark on, at 10 MHz / 162.55 / ~519 MHz: the reference fingerprint;
  - (c) antenna on.
- **Levels:** "same as 09-26, verified" on MadHat. Bounds for any later change:
  - comb line SNR ≥ 28 dB;
  - comb ≤ ~10 % of ADC peak at VHF/UHF [A];
  - comb pad ≤ 13 dB (δ);
  - any level reduction is ONE labelled step attenuator after the combiner;
  - PPS ≥ 20σ, never pad 0.
- **No campaign until (a)-(c) are done** on both hosts.

## Order of work on Friday

1. **Hive:** change notice that the bench is going down. bbgld stays up on MadHat, but its data is flagged.
2. **MadHat:**
   - plate and pigtails at the same values;
   - foam back on;
   - fingerprints (a)-(c);
   - change notice opening era D, whose defining change is the wire-to-coax swap.
3. **TimeHat:**
   - the lead or Caleb stops ptp4l (after decision 3), arms the comb (SDP0) and the PPS (SDP3);
   - loopback check;
   - the truth PPS, after the distribution amp is in;
   - re-measure MadHat's PPS arms;
   - tee, antennas, dongles;
   - fingerprints;
   - change notice.
4. **PiFace:** power, boot, role.
5. **Afterwards, remote:** the interim observe-only windows on TimeHat while (i) is built. Survey pre-registers the
   first TimeHat common-view result.

## Change notices Friday will need

- MadHat injection rebuild: a new era for every MadHat RF characterization.
- TimeHat daemon mode, pins and RF chain.
- The PPS distribution amp on the GNSSDO+ (it touches everyone's EXTINT arm).
- DB8e location and feedline.
- Dongle-to-leg map by serial.
- PiFace's role.
