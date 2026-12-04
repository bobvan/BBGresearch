# FROZEN REGISTRATION: does a DC block in Watermark V1's tap move its timing? (Caleb, frozen 2026-12-03 23:49Z)
Consolidates REGISTRATION_dcblock_ab_v3_DRAFT.md and its appended changes (kept beside this file). Nothing is looked at
before this file is hashed.

QUESTION (Bob, through Hardy): does the DC block (100 nF C0G per tap) change the timing we use, and what load does it
remove from the pins?

SOURCE: the London i210 card (clock_name 98b78523d913) in LonSky, AD HOC: at the start, from ~/bbg/prod/tools at bd71012
or later, require_signals.establish(/dev/ptp0, comb_hz=32000.0, pps_hz=1.0, comb_pin=(3, 1), pps_pin=(0, 0)); the
returned dict recorded. The pin guard (no output on SDP1/SDP2) runs inside it first, and the run also reads the pin table
and refuses if SDP1 or SDP2 carries a PEROUT. Pins never released or re-armed inside the run; no PHC step after arming;
left PEROUT (defined) at the end. The PHC runs FREE (no GNSS PPS yet; -19.03 ppm against the lab PPS, Hardy 23:26Z).
BENCH (Bob, relayed by Hardy 23:44 and 23:50Z): pin -> 100 nF (jumper across it) -> tap R -> V1's edge SMA; taps SDP0
(PPS) 560 ohm, SDP3 (comb) 1 kOhm; tee with a 50 ohm LOAD on the antenna side (the DC path); through side -> 1 m cable ->
10 dB pad (as relayed; marking not read by me) -> X310 BasicRX PORT A. The bare 30 dB pad is OFF SDP0: V1's taps are the
pins' ONLY load. BasicRX port B contents and the pin-to-V1 wire lengths: NOT GIVEN at freeze. MadHat's interim injector
feeds the test leg on WBX TX/RX, not BasicRX A: one watermark path to BasicRX A.
ARMS: B = jumpers OUT (blocks IN circuit; Bob: "Jumpers out means caps in circuit"); A = jumpers IN (blocks shorted).
ORDER: B - A - B - A - B, Bob moving both jumpers together, each change's minute recorded. The bench starts in B.
CAPTURE: on MadHat, tools/wmcap.py (commit recorded) --receivers x310 --x310-subdev Basic --x310-antenna A (read back),
--tunes 5e6,10e6 (receivers at carrier + 300 kHz), --x310-rate 6.25e6, --x310-pre 0.3 --x310-span 0.6 (each capture
holds 0.3 s of SDP0 LOW and 0.3 s HIGH), 6 repetitions per tune per arm, external reference asserted; label "watermark
source: LonSky's pins via V1, NOT MadHat's" (wmcap's own pin check reads MadHat's pins, held by bbgld; it says nothing
about this source). Raw pulled to gt by wmcap_pull.sh.
BEFORE ARM 1: (a) the first capture is the RF verification: comb lines on the 32 kHz grid and a PPS edge at the second, or
STOP; (b) the DC-tune clip check at 10 dB; (c) pad 10 -> 20 dB must drop the comb lines 10 +-1.5 dB; if so run at 10 dB,
else 20 -> 30 dB must be 10 +-1.5 and run at 20 dB; then fixed. This proves the RECEIVER linear only.
MEASURED per arm:
- T0 (Bob, a meter): DC voltage across each tap R; current = V/R.
- T12: per capture, the PPS edge's position relative to the comb's edge grid, wrap(t_p - tau_c) modulo 15.625 us, with
  t_p and tau_c by tools/wmcap_time.py's method (comb line phases against RF frequency; the PPS from the comb-notched
  envelope). Common PHC drift cancels.
- T3: delta from the even/odd split, even line against the odd envelope at its own frequency, floor-subtracted, at
  absolute harmonic numbers, in each capture's HIGH half and LOW half separately.
- T4: comb line level (median of odd lines) and the X310's sample peak.
PREDICTIONS:
- T0: arm A, SDP3 about 1.6 mA average (3.2 mA while high), SDP0 about 5.6 mA while high; arm B about zero DC on both.
- T12: |mean(A) - mean(B)| less than twice the scatter between same-arm blocks. At 5 and 10 MHz the high-pass adds well
  under 0.1 ns, so a larger A - B is the LOAD, not the filter. For London: any T12 well inside 7.8 us.
- T4: |A - B| < 0.5 dB.
- T3: A - B registered as a QUESTION, reported with its scatter.
- T5 (question, with readings fixed now): in arm B, the HIGH-minus-LOW even-family difference at 5 MHz. September (MadHat,
  pins into pads): +7.1 dB. Under 2.0 dB = SHRINKS (supports the overload reading of the September deltas); 5.1 to 9.1
  dB = STAYS (the i210's or the network's own; September stands); between = PARTIAL. The LOW-state delta reported beside
  212 ps and beside this card's overloaded reference (SDP3 about 212 ps, SDP0 about 150 ps, Hardy's tinySA, upper-ish
  estimates: lines only 10 to 12 dB clear, analyzer distortion unbounded): reported, not scored.
PASS for Bob's question: T12 and T4 within their bounds = "the block does not move the timing we use"; T0 = the load it
removes. Anything outside is reported with which quantity it is in.
AFTER: LonSky's pins left PEROUT (defined); V1 and its cabling left as Bob chooses; change notices.
