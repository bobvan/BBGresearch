# The London i210's comb at rated pin current: no SDP0-state effect, and an edge displacement of 1.0 ns

**2026-12-04, Caleb. MEASURED, registered before the look; one arm of an A-B run (the DC blocks failed).**

> ⚠ **CORRECTED 2026-12-04 19:11Z (Caleb, MEASURED, registered before the look): the 1.0 ns below is NOT a property of
> the driver, the tap or its load. It is the truncation of the comb's edges onto the card's 8 ns tick at a frequency
> adjustment of EXACTLY ZERO**, which is how LonSky's clock was running that night (free, `phc_ctl` reading 0.000000 ppb).
> The comb's half-period is 1953.125 ticks, so at zero adjustment the rising edges' sub-tick phases are 0, .25, .5, .75
> and the falling edges' .125, .375, .625, .875: truncation moves the falling edges 1.000 ns earlier on average. At a
> generic adjustment both edges sweep the tick uniformly and the difference vanishes (computed: −0.002 ns at −19.3 ppm).
> **Test, same card and board, Airspy R2, even harmonics against odd:** servo running (about −19.3 ppm): −38 dB at
> 30.5 MHz and −35 dB at 91 MHz (floors); servo stopped and the adjustment set to exactly 0: **−20.4 and −10.6 dB,
> against −20.3 and −10.6 predicted for 1.0 ns**, with the sideband spacing at 7,999.5 Hz (8,000 predicted); servo
> running again: −41 and −29 dB (floors). At zero adjustment the sideband spacing is 32 kHz / 4, so the even harmonics
> ARE the odd lines' fourth-order sidebands: one thing seen two ways.
> **What stands:** the measurement (the even family scaled 10 dB with the pad: it was the source's), and the SDP0-state
> result. **What is withdrawn:** every reading of 1.0 ns as belonging to "that driver in that circuit", the comparison
> with the paper's 212 ps as a load effect (MadHat's 212 ps was measured at about +28 ppm, so it is not this effect and
> the two are different quantities), and the section *What 1.0 ns means for London*: a disciplined node does not show
> it. On this card under discipline the even/odd split reads as 0.05 to 0.14 ns (30 to 611 MHz, three receivers, same
> day). **Also tested and FAILED:** that the pin's DC load sets the asymmetry (a 50 Ω load on the tee with the blocks
> shorted: no rise). Not tested: other rational points of the adjustment; zero adjustment on MadHat's card.
> **A use:** strong even harmonics with sidebands at exactly 8,000 Hz mean the clock is not being steered.

> **Added 2026-12-04 19:18Z (Caleb, MEASURED):** the same 100 nF blocks pass the comb at full level (jumpers out against
> in: 42.7 against 42.8 dB at 30.5 MHz, 39.1 against 39.6 dB at 91 MHz, Airspy R2). The loss of that night was an
> intermittent contact, not failed capacitors. `2026-12-04-v1-one-line-board-vhf-uhf-values-and-comb-corner.md`.

## Result

- **At rated pin current, SDP0's state does not move the comb.** The even family differs by +0.06 ± 0.26 dB (5.3 MHz)
  and +0.16 ± 0.18 dB (10.3 MHz) between the two states of the 1 Hz PPS within each capture. On MadHat in September,
  with the pins driving pads and a resistive combiner (several times their rated current), the same difference was
  +7.1 dB. By the reading registered before the look, this SHRINKS: September's two-state effect came from the
  overloaded drivers.
- **δ = 1.0 ns on LonSky's i210, SDP3 through a 1 kΩ tap into a line terminated in 25 Ω (a 50 Ω load plus the 50 Ω
  receiver), DC blocks shorted:** 1.05 ns from the even family at 5.3 MHz (−35.2 dB against the odd envelope) and
  1.01 ns at 10.3 MHz (−29.7 dB), the same in both SDP0 states. The 5.4 dB rise between the two tunes fits a fixed edge
  displacement (5.8 dB predicted; a rise/fall-time difference would give 11.5 dB). The tap and its load are part of what
  sets the edges, so this is a property of that driver in that circuit, not "the i210's δ", any more than 212 ps was.
- **The overloaded pin gave the SMALLER δ.** The calibration paper's 212 ps (MadHat, pins into pads, SDP0 LOW) and this
  card's own overloaded reference (about 212 ps on SDP3, from Hardy's spectrum-analyzer tables, an upper-ish estimate)
  are about five times smaller than the London configuration's 1.0 ns. So the paper's number was better than the London
  configuration will be, not worse; section 6.3 must give its configuration beside the number.
- **The DC-block question is NOT answered.** The registered comparison needs both arms; the 100 nF blocks failed during
  the pad handling (they had passed the signal at 23:50Z with the bench in the blocked arm), so only the unblocked arm
  ran. The comparison waits for replaced capacitors.

## What 1.0 ns means for London, derived

By even/odd = |tan(π δ f)| with δ = 1.0 ns: the comb's even lines are about 30 dB under the odd ones at 10 MHz, about
10.7 dB under at 90 MHz, equal near 250 MHz, and 24.5 dB above them at 519 MHz, the odd family nulling near 500 MHz.
That is harmless for timing, which uses the odd lines (and at HF, where the evens are far down) and the harmonic fit;
but every level and parity statement about the London comb must use it: which family a detector scores at UHF, a grid
search's expected winner, and any level budget near 500 MHz, where the odd lines vanish.

## Conditions

- **Source:** the London i210 card (clock_name 98b78523d913) in LonSky, ad hoc: SDP0 a 1 Hz PPS and SDP3 a 32,000 Hz
  comb, established once by `tools/require_signals.establish(comb_pin=(3, 1), pps_pin=(0, 0))` at 23:49:36Z, released and
  re-established once before the run (Deviation 2). The PHC runs free: the comb is +18.8 to +18.9 ppm fast in the
  X310's time. SDP1 and SDP2 are bridged inputs and are never outputs (the pin guard, `src/bbg/phcguard.py`).
- **Watermark V1, one line:** pin → 100 nF (shorted by a jumper for this arm) → tap (SDP0 560 Ω, SDP3 1 kΩ) → V1's
  edge SMA → tee, a 50 Ω load on its antenna side → 1 m → 10 dB pad → X310 BasicRX port A. Pins within rating in this arm
  [D]: about 5.6 mA from SDP0 while high, 1.6 mA average from SDP3. Bob's meter readings across the taps are owed.
- **Receiver:** X310 BasicRX A, 6.25 MS/s, external reference, hardware-timed 0.6 s captures with the PHC-second PPS
  edge about 0.29 s in (Deviation 1: the free PHC's second sits at an arbitrary point in the GNSS second), tuned
  5.3 and 10.3 MHz, six each, 02:18:49Z onward. Linear: a 10 → 20 dB pad step moved the comb 9.8 and 10.0 dB; the
  DC-tune clip check read a peak of 0.13 of full scale.
- **Analysis:** `docs/registrations/2026-12-03-dcblock-v1/analyse_armA.py`: the comb's rate fitted per capture; the
  PPS edge from the comb-notched envelope; each half of the capture (5 ms kept clear of the edge) gives every even line
  against the mean of its two odd neighbors, floor-subtracted; δ = atan(10^(r/20)) / (π f).

## Also measured

- **PPS against the comb's edge grid,** within each capture: mean +15 ns (5.3 MHz) and +2 ns (10.3 MHz), scatter about
  25 ns per capture: far inside the half-cell (7.8 µs) that London's coarse time needs.
- **Comb levels** steady to 0.1 dB: odd lines −80.5 and −86.3 dBFS through the 10 dB pad.

## What went wrong, kept

- **The blocks failed mid-session** (23:52 to 23:55Z, during the pad handling): both comb and PPS fell by about 27 dB at
  the X310 and its floor rose 15 dB; Bob's scope located the loss in the blocks, and shorting them restored the signal
  exactly (−80.4 dBFS, as at 23:51Z). A capacitor that cracks or unseats when the SMA beside it is torqued will do it in
  the field too: V1 should place the blocks away from the edge connector or relieve the strain.
  ⚠ **Amended 2026-12-04 (Bob):** when he later moved the SMA tee to an antenna and BBG1, he found a **loose connector**
  on it. So an intermittent contact is confirmed in the path, which fits the reading that the comb's power was scattered
  rather than lost (its line 26 dB down at the peak but only 5 dB down summed over ±16 kHz, the floor up 15 dB). Where
  the bad contact was, at the tee's loose connector or at a block, is NOT separated: the scope placed the loss at the
  blocks and shorting them restored the signal, and the tee was found loose afterwards. "Cracked or unseated under
  torque" is therefore one candidate, not a finding; the London advice (blocks off the connector's pad, strain relief,
  re-read peak and floor after any connector is torqued) stands as a precaution either way.
- **Two slips of mine:** a wrong hash sent for the frozen registration (corrected within a minute), and one capture
  window moved the wrong way (it caught the PPS's half-second edge; the linearity result did not depend on it).

## Not tested

The DC block's effect (the A-B comparison); the pins' DC current (owed); δ at other taps or loads; the PPS's own edge
asymmetry; UHF; a disciplined PHC.

Registration, deviations and outcome: `docs/registrations/2026-12-03-dcblock-v1/` (frozen registration `d670e0c6…`).
