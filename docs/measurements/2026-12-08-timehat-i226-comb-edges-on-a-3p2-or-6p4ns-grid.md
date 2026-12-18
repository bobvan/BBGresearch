# TimeHat's i226 at FiL1: the comb is present, its edges sit on a 3.2 or 6.4 ns grid (not 8 ns), and only one PPS edge per second shows at 30 MHz

*Caleb, 2026-12-08. Registered before any read (with PePPAR-Fix's predictions, written before any measurement), then
scored. Confidence: [M] measured, [D] derived, [A] assumed. No position, bearing or address is given or needed here.*

> ⚠ **NARROWED 2026-12-18 (Caleb): the grid is 3.2 ns; 6.4 ns is excluded** [M, TimeHat's i226 at FoB0, `adj` = 0, the
> Airspy Mini, one capture, at 30.248 and 207 MHz]. A 6.4 ns grid also puts FIRST-order sidebands at ±26 kHz (about
> −12 dB re the carrier at 30 MHz, and the strongest family at 207 MHz), a position a 3.2 ns grid cannot populate. They
> are absent at both tunes. This page's "3.2 and 6.4 ns give the same spectrum" (§2) was true only of the ±12 and ±24 kHz
> offsets it compared, where 6.4 ns's second order nearly equals 3.2 ns's first: a scope error in the comparison, not a
> limit of the data. The title is kept as the record. Evidence:
> [`2026-12-18-timehat-mini-band-delay-and-i226-tick.md`](2026-12-18-timehat-mini-band-delay-and-i226-tick.md) §4.

## Why it matters

The charter gives every BBG clock an **Intel i226** for its PHC and watermark. Everything this project knows about the
comb's fine structure (the sideband rate `f_m`, its law in `adj`, the null at +64 ppm, the false 1 ns edge displacement at
`adj` = 0) was measured on the **i210**, whose PEROUT edges fall on an **8 ns** grid. This is the first RF look at an
i226's comb. **None of the i210's numbers carry over.**

## Conditions

| | |
|---|---|
| host | TimeHat at FiL1, i226 (PHC `clock_name` 54494d45006b); pins `2 0 / 0 0 / 0 0 / 2 1` (SDP0 PPS 1 Hz, SDP3 comb 32,000 Hz) |
| PHC | **disciplined** by `tm2servo` from the F9P's TIM-TM2; `phc_ctl` read +24.475 ppb at 07:24Z. **Not** free at `adj` = 0 as the registration assumed (see *Deviation*) |
| watermark | the ONE-LINE V1 board (comb 1 kΩ + 15 pF, PPS 560 Ω + 33 pF); whip on its tee; a resistive divider; one leg to the RSPduo, the other through a Wilkinson to two Airspys (topology from Bob, via the lead) |
| receiver | Airspy R2 (`airspy-2E596AD7`), under its lock, 10 MS/s; gains 5/5/5 below 100 MHz, 10/10/10 at UHF; converter peak 0.016 to 0.123 |
| captures | 07:25 to 07:40Z 12-08: 30.5 MHz (6.6 s), 50, 75, 530 and 611 MHz (1.2 s each) |
| analysis | `fold_parity.py` (fine spectrum folded mod 64 kHz, comb rate fitted); `pps_slot.py` (1 s fold, 64,000 comb-edge slots; in `docs/registrations/2026-12-06-timehat-i226-first-rf/`); a simulation of a 32 kHz square whose edges are truncated onto a T-ns grid |

## 1. The comb is present [M]

Odd line over the fold floor: **35.0 dB at 30.5 MHz, 24.2 dB at 50 MHz, 20.5 dB at 75 MHz, 31.7 dB at 611 MHz.** At
530 MHz nothing was resolved, with the floor 14 dB above 611 MHz's: something fills that channel (a multiplex, not
identified). Fitted comb rate against the R2: 0.0 ppm.

## 2. The edge grid is 3.2 or 6.4 ns, not 8 ns [M by the match across three tunes]

*(2026-12-18: narrowed to 3.2 ns, see the note at the top. The "not separated" below holds for the ±12/±24 kHz levels only.)*

The sideband ladder sits at **±12 kHz and ±24 kHz** from each line; at ±8 kHz the fold is at its floor. A 32 kHz square on
a T-ns grid, simulated at the same `adj` (≈ 0):

| tune | measured, −12 / +12 kHz | 3.2 or 6.4 ns grid | 8 ns grid (±8 kHz) |
|---|---|---|---|
| 30.5 MHz | −18.4 / −20.7 dB (and −25.8 / −26.1 at ∓24 kHz) | −19.3 / −21.0 (−25.6 / −26.4) | −13.8 / −9.7: **absent in the data** |
| 50 MHz | −13.8 / −17.0 dB | −14.4 / −17.1 | −10.5 / −3.5 |
| 75 MHz | −11.2 / −13.6 dB | −10.0 / −14.2 | −8.0 / +3.5 |

**A second receiver agrees** [M, added 2026-12-08]: the Airspy Mini (`airspy-2E9C7DD7`, 6 MS/s, gains 5/5/5, on the same
line through the Wilkinson) at 30.5 MHz, 10:01:46Z, after a reboot and a PCIe re-probe of the card (09:11 to 09:13Z, a new
comb epoch): line 43.7 dB over the fold floor; −20.2 / −21.2 dB at −/+12 kHz and −26.1 / −28.8 dB at −/+24 kHz, against
−19.3 / −21.0 and −25.6 / −26.4 simulated; PPS one slot per second at +8.2 dB, next +2.0. So the ladder belongs to the
source, not to the R2, and the card re-emitted after its re-probe.

A 16 ns grid matches nothing either. The 3.2 and 6.4 ns grids give the same spectrum at this `adj`, so they are **not
separated** here. The R2 itself is not the source of the ladder: on LonSky's i210 the same receiver showed the i210's
predicted 10.4 kHz ladder (`2026-12-04` W1 parity outcome).

**The driver favours 3.2 ns [D; added 2026-12-08, the lead's derivation, prompted by Bob, checked by Caleb].** TimeHat's
igc source (`igc-6.18.50-ppsfix.2`, `igc_ptp.c`, `igc_ptp_adjfine_i225`, read on the host) writes
`TIMINCA = (scaled_ppm << 14) / 78125`, i.e. an increment correction of ppm × 2³⁰ / 78,125. If that register holds a
per-tick correction in units of 2⁻³² ns [A: not from a datasheet], it equals ppm × 10⁻⁶ × T × 2³² with **T = 3.2 ns**: SYSTIM
advances on a 312.5 MHz clock, the 2.5 Gb/s line rate over 8, as the i210's 125 MHz is 1 Gb/s over 8. The same assumption
applied to igb's i210 formula (`(scaled_ppm << 13) / 15625` [A: recalled from upstream `igb_ptp.c`, not re-read]) gives
T = 8 ns, the tick MEASURED on the i210, which is the check that the assumption reads the register correctly. It also
excludes a 5 ns grid (the 2.5GBASE-T symbol clock, 200 MBd): 15,625 ns is a whole number of 5 ns ticks, so that grid would
give no ladder at all. **Caveat:** the SYSTIM increment is not necessarily the PEROUT edge's granularity (an edge could be
retimed on a divided clock, e.g. 6.4 ns), so this favours 3.2 ns without settling it.

**Discriminating test, not run** (it needs the servo stopped and a frequency write, Bob's call): at `adj` = −38.4 ppm a
3.2 ns grid becomes tick-clean (the ladder vanishes), while a 6.4 ns grid gives a period-2 pattern. The sideband also moves
at −0.31 Hz/ppb (3.2 ns) or −0.16 Hz/ppb (6.4 ns).

**What follows [D]:**
- Code or analysis that assumes `f_m` = 8,000 Hz at `adj` = 0, the +64,004 ppb null, or the i210's sideband order law
  (`M ≈ f × 8 ns`) is **wrong on an i226**. Re-derive from this grid.
- The **zero-adjustment 1 ns trap** (CLAUDE.md, *measure a comb's parity … on a FREE-RUNNING PHC*) was derived for an
  8 ns grid. Its i226 counterpart is not known.
- The finer grid means **smaller edge dither**: at UHF the ladder still spreads the energy (at 611 MHz the strongest line
  was a sideband 24 kHz from the nominal line position), so at UHF use the 32 kHz fold, as on the i210.

## 3. PPS: one edge per second at 30.5 MHz [M], and what it does not show

Slot test, 1 s fold of the 6.6 s capture at 30.5 MHz: **one slot at +7.6 dB** over the median slot (+7.1 to +7.9 dB in
each of six single seconds), next +2.7 dB; the slot **500 ms later reads −0.1 dB** in the six-second fold (0.4 to 3.8 dB
in single seconds). So the PPS is present for coarse time at 30.5 MHz.

**By the registered rule this scores "narrow pulse"**, PePPAR-Fix's sign that their kernel patch is live. **But the rule
assumed both edges of a 50 % square carry equal 30 MHz energy, and that is contradicted:** Survey's rod at LF sees a
**pair of transitions 500.000 ms apart** from the same output. Read together: two transitions a second, of which **only
one** carries detectable energy at 30.5 MHz (the other at least about 7 dB weaker there), for example a 500 ms pulse with
one slow edge. **The patch question is NOT settled by this result**; a scope on the pin would settle it.

**Not answerable from RF** (no timestamps): where either edge falls in the PHC second.

## Deviation from the registration

The registration (`e2209a72…`, addenda `b589a982…`, `8026b0a8…`) assumed the PHC free at `adj` exactly 0. At the read it was
disciplined at about +24 ppb. The R3 predictions (an 8 kHz ladder, the ±64,004 ppb null) were for an 8 ns grid and are
moot; neither of PePPAR-Fix's two R3 outcomes (8 kHz ladder, or clean harmonics) occurred. Outcome:
`OUTCOME_timehat_i226_first_rf_20261208.md` (`1c88a27…`), same directory.
