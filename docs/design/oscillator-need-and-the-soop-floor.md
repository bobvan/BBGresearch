# How much oscillator does a BBG clock need? The SoOP floor and the knee

**The lead, 2026-10-11.** This page answers Bob's question of 2026-10-11:

> We assume some SoOP stability floor that we'll expect to find wherever a BBG clock might be installed … we should be able
> to compute a point where more oscillator stability doesn't buy us anything. Is that a fair way to think about it? Does it
> matter if we have two SDRs or one?

Marks: **[M]** measured, **[D]** derived, **[A]** assumed.

## Short answer

- **The framing is fair, with one refinement.** The floor that matters is the **common-view** floor: what is left of the
  SoOP phase after the network removes the transmitter's own clock (SigNetCorr). It is not the stability of the raw
  signal at one site.
- **Measured today [M]:** that floor is **15–17 ns TDEV** from 4 to 16 minutes, and 18 ns at 2 minutes (⚠ corrected 2026-11-13, Survey: this said
  "from 2 to 16 minutes", against this page's own table below; a re-run from the hosts' logs reproduced the table, with 266
  sessions against the 267 stated). Over 1–2 h, from older data, it is
  **25–30 ns**. This is for three ATSC 1.0 PN511 arms at a 30 s cadence.
- **Where more oscillator stops helping [D]:** the knee is at **σ_y ≈ 1e-10 over 30–60 s**.
  - Above the knee, the clock's error is the oscillator's walk between observations, about σ_y × 30 s.
  - Below the knee, it is the floor, and an OCXO or a rubidium buys at most 2–5 ns more.
- **Where the oscillators sit:**
  - **TCXO [A]:** 3e-10 to 1e-9, so it lands at **26–45 ns**, just above the 20 ns gen-1 target.
  - **Today's NIC crystals [M]:** 1.4e-8 (MadHat) and 3e-8 (NewHat), so **400–900 ns**. That is far above the knee, and
    it is what the shadow KFs have been measuring.
- ⚠ *Corrected 2026-10-11:* in the 30 s era the crystals measure 8e-9 (NewHat) and 1.1e-8 (MadHat), so **240–330 ns**.
  NewHat's 3e-8 was a tool bug plus the 240 s capture cycle. See *Today's oscillators*.
- **Two SDRs matter, and how they are used matters more.**
  - On today's crystals, a second SDR at the same cadence **halves** the error (**2×**), not the 21 % I told Bob earlier.
    That figure assumed the noise-averaging regime, and we are not in it.
  - Near the knee, a second rotation buys almost nothing.
  - The bigger lever is a second SDR tracking an **ATSC pilot carrier continuously**. It turns the transmitter's frequency
    into the clock's flywheel. This is **[D]**, and it depends on the queued pilot frequency arm.
  - ⚠ **CORRECTED 2026-10-11 (Survey's numbers, item 3 below):** this bullet said the flywheel "reaches OCXO-class error
    with a TCXO or worse". That rested on an X310 figure. On one RTL-SDR with today's comb correction, the absolute
    pilot chain measures ~2e-10 at 10–80 s, which is **at the knee**: about 23 ns, TCXO-benign class, not OCXO class.
    The transmitters themselves bound at ≲ 3e-11 at 240 s, so the cost is in the receiver chain, and improving that
    chain is how to reach the floor.

## The model [D]

A clock in a GNSS outage is steered by SoOP observations alone, taken every T0. Its time error is a trade between two
terms, and the best averaging time τ sets the balance:

- **Averaging over τ** brings the SoOP error down to TDEV_cv(τ). That is the **measured** common-view curve, so it carries
  the white-noise region and the floor without a model.
- **Over the same τ** the oscillator wanders by about σ_y(τ)·τ.

```
E(σ_y) ≈ min over τ ≥ T0 of  sqrt( TDEV_cv(τ)² + (σ_y·τ)² )
```

This is order-of-magnitude: the constant in front of σ_y·τ depends on the noise type and on the filter.

**Two regimes fall out:**

- **Oscillator-limited** (σ_y·T0 ≫ the noise of one observation): the best τ is a single observation, and
  **E ≈ σ_y·T0**. Each observation resets the clock and nothing gets averaged. E then scales with T0, which is why a
  second SDR at the same cadence halves it.
- **Floor-limited** (σ_y small): the best τ lengthens until it reaches the floor, and **E ≈ the floor**. More oscillator
  stability only lengthens the τ over which the same floor is reached.

**The knee** is where σ_y·τ reaches the floor at the τ where the white region ends. Measured, the white region ends at
60–120 s with the floor at ~16 ns, so the knee is about 16 ns / 100 s, roughly **1e-10–2e-10**.

The earlier closed form, E ≈ σ_y^(1/3)·(s·√T0)^(2/3), assumed **s = 150 ns** per observation and white noise continuing
indefinitely. Both assumptions are now replaced by measurements: s ≈ 30–40 ns, and white noise ends near 100 s.

## Measured inputs [M]

### The SoOP floor: common view MadHat − NewHat, pn511 ch19/24/33

**Conditions:**

- Both clocks were LOCKED to their own GNSS through EXTINT, so the SoOP phase y is read against a GNSS-locked PHC. The
  oscillator is removed by construction.
- The unwrap is rate-predicted at the station rates of 2026-10-11 (+93.2, +79.0, +22.8 ns/s). The fitted rates
  reproduced these to 0.05 ns/s on both hosts.
- Each observation is referred to its slot epoch by `rate × (t_A − t_B)`. Without this step the common view reads
  **156–200 ns** on ch19/24 against 71 ns on ch33. The rates rank the same way, so that excess is capture-time mismatch
  times the station rate, not the receivers.
- The four gt-campaign observe-only windows, plus 15 min after each, are excluded.
- Tools: `tools/soopphase.py`, `tools/soopcv.py`.

**3-arm mean, 30 s cadence (2026-10-11 20:20–23:15Z, 267 sessions, 2.9 h).** The mean is taken over each session's
three arms:

| τ | 30 s | 60 s | 120 s | 240 s | 480 s | 960 s |
|---|---|---|---|---|---|---|
| TDEV_cv, ns | 33 | 19 | 18 | 17 | 17 | 15 |

**Per arm:** 44–54 ns at 30 s and 14–22 ns at 960 s.

**Longer τ, from the 240 s-cadence era (10-10 03Z – 10-11 17Z, two ~13.6 h segments):**

| τ | 1920 s | 3840 s | 7680 s | 15360 s |
|---|---|---|---|---|
| TDEV_cv, ns | 29–38 | 25–30 | 11–31 | 9 |

The 15360 s point comes from one segment, with few windows.

**Single site, for contrast.** The 3-arm mean at one host reads 12–18 ns from 60 s to 1920 s at 30 s cadence. That is no
worse than common view at short τ. But it carries the transmitter's own clock, so at long τ it grows: NewHat ch19 reads
**400 ns at 2.1 h and 1.2 µs at 8.5 h** in the 240 s era, while the same arm in common view is 10–20 ns. **The long-τ
floor exists only after SigNetCorr**, which is why this page uses the common-view number.

**Arms are not independent.**

- Their first differences correlate +0.42 to +0.46 on NewHat and +0.11 to +0.15 on MadHat at 30 s cadence. They
  correlated +0.57 to +0.81 at 240 s.
- So three arms beat one by less than √3 (33 vs 44–54 ns at 30 s). The common part is in the receiver, the watermark or
  the PHC, not in any transmitter.

### Today's oscillators: the NIC crystals

Each host's XO is read from its EXTINT log as XO phase = ∫applied − PHC phase. Only LOCKED rows are used, with the
glitch rows dropped (`tools/xoadev.py`, 2026-10-11 12–23Z).

| host | hours | σ_y 30 s | 100 s | 300 s | 1000 s |
|---|---|---|---|---|---|
| MadHat | 10.6 | 1.4e-8 | 1.3e-8 | 1.7e-8 | 2.2e-8 |
| NewHat | 7.0 | 3.4e-8 | 2.7e-8 | 3.3e-8 | 9.7e-8 |

These sit 10–30× above a TCXO's typical figure. NewHat's 10 s value (2.3e-7) is not understood and is not used. It is
consistent with the crystal following the capture load (Caleb's 27 ppb pk-pk fold) but is not shown to be that.

⚠ **CORRECTED 2026-10-11 (Caleb found the bug): the NewHat row above is partly a TOOL ARTEFACT and partly the 240 s
era.**
- **The bug:** `xoadev.py` took second differences over τ ROWS, not τ seconds. NewHat's F9T drops a TM2 now and then
  (3,214 two-second steps on 10-11; MadHat has 4). With the ~28 ppm applied frequency inside x, one missing row put about
  28 µs into a window. That is the 2.3e-7.
- **The fix:** the tool now keys x by the integer second and integrates through a dropped row. Its selftest constructs
  the dropped-row case: the row-indexed version reads 1.5e-6 on it, and the fixed one reads the constructed XO.
- **The 240 s era:** Caleb's re-test shows NewHat's crystal cycle **collapsed when the cadence went to 30 s**. The
  applied-frequency fold at 240 s went from 74 ppb p-p (10-10 evening, 240 s cadence) to 3.9 ppb p-p (10-11 evening,
  30 s cadence). The near-constant capture duty is the likely reason; heat versus supply is still open.
  (`docs/measurements/2026-10-11-newhat-240s-crystal-cycle-was-capture-load.md`, branch papers/calibration-writeup.)

Re-measured with the fixed tool [M]:

| host, span | hours | σ_y 10 s | 30 s | 100 s | 300 s | 1000 s |
|---|---|---|---|---|---|---|
| MadHat, 10-11 12Z on | 10.7 | 3.4e-8 | 1.4e-8 | 1.3e-8 | 1.7e-8 | 2.3e-8 |
| NewHat, 10-11 12Z on | 7.1 | 2.1e-8 | 1.5e-8 | 2.4e-8 | 3.1e-8 | 8.0e-8 |
| MadHat, 30 s era (19:51:52Z on) | 3.3 | 1.8e-8 | 1.1e-8 | 1.3e-8 | 1.3e-8 | 1.4e-8 |
| **NewHat, 30 s era (19:51:52Z on)** | 2.8 | 1.7e-8 | **8.0e-9** | **6.9e-9** | 1.4e-8 | 1.9e-8 |

Caleb's independent figures for NewHat's 30 s era are 5.9e-9 at 30 s and 6.4e-9 at 100 s.

## Result: error in a GNSS outage by oscillator class

From `tools/oscneed.py` with the measured TDEV_cv above. T0 is 30 s for one SDR and 15 s for two. The two-SDR column
assumes the second SDR's noise is independent, so it is an **upper bound** on the benefit.

| oscillator | σ_y over 30–300 s | E, 1 SDR | best τ | E, 2 SDRs |
|---|---|---|---|---|
| NewHat XO, 240 s era — tool artefact plus capture cycle, see the correction above | 3e-8 | ~900 ns | 30 s (one observation) | ~450 ns |
| MadHat XO [M] | 1.4e-8 | **~420 ns** | 30 s | ~210 ns |
| NewHat XO, 30 s era [M, corrected 10-11] | 8.0e-9 | **~240 ns** | 30 s | ~120 ns |
| MadHat XO, 30 s era [M, corrected 10-11] | 1.1e-8 | **~330 ns** | 30 s | ~170 ns |
| TCXO, outdoor [A] | 1e-9 | 45 ns | 30 s | 36 ns |
| TCXO, benign [A] | 3e-10 | 26 ns | 60 s | 25 ns |
| *the knee* | 1e-10 | 20 ns | 60 s | 19 ns |
| OCXO [A] | 1e-11 | 17 ns | 240 s | 17 ns |
| double-oven OCXO [A] | 2e-12 | 15 ns | ~1000 s | 16 ns |
| rubidium [A] | 1e-12 | 15 ns | ~1000 s | 16 ns |

**Cross-check against the live shadow KFs [M].** These are bbgld's rolling GNSS-free filters, deployed 11m–11n:

- **MadHat:** 310–810 ns rms at 2–20 min ages, against 420 ns predicted.
- **NewHat:** 190–300 ns at 2–30 min, against 900 ns predicted, so the model overestimates NewHat by 3–4×. *(Superseded;
  see the correction below.)*

These come from a first tally of four shadows per host since the 11m deploy (n = 2–4 per bin).

Both are 10–50× the SoOP floor, so both are in the oscillator-limited regime, as the table says. **What the shadows
report today is the crystal, not BBG's floor.** But the ordering between hosts is **inverted and unexplained**: NewHat's
crystal reads worse by ADEV and its shadows do better. Either its short-τ ADEV is overstated (the 10 s value already is),
or the shadow plant captures part of its load-driven wander. The replay below is the test.

⚠ **RESOLVED 2026-10-11 (Caleb): the paradox was the tool and the cadence, not the model.** Every shadow tallied here
ran in the 30 s era. There NewHat's crystal is 2× *better* than MadHat's, so the predictions become:
- **NewHat:** σ_y·T0 = 8.0e-9 × 30 s ≈ **240 ns**, against 190–300 ns measured.
- **MadHat:** 1.1e-8 × 30 s ≈ **330 ns**, against 310–810 ns measured.

Both now agree to within the scatter of a four-shadow tally, and the host ordering matches. That is still [D] against a
small sample; the replay remains the real test. A side result for bbgld scheduling: **the 30 s cadence is better for
NewHat's clock in its own right**, because it quiets the capture-load drive on the crystal.

## What this says

1. **The knee is about 1e-10 at a 30 s cadence.** That is between a good TCXO and an OCXO. Below it, an oscillator buys
   less than 5 ns. Above it, error grows as σ_y·T0.

2. **The 20 ns gen-1 target is close to the measured floor.** The floor alone is 15–17 ns at minutes and 25–30 ns at
   hours. A TCXO adds 10–30 ns on top, through the σ_y·T0 term. The PTP and calibration terms of the budget come on top
   of both.
   - This is the finding to watch. It says the target is met only if the SoOP side improves, the oscillator side
     improves, or both. It does **not** say an oven is needed.

3. **The cheapest oscillator improvement is a continuous pilot carrier, not an oven [D, inputs partly A].**
   - A clock that tracks an ATSC pilot's carrier phase without a break knows its own frequency, corrected by the
     pilot SigClock's SigNetCorr rate, to the transmitter's stability.
   - The ch26 pilot measured ADEV ~~9.3e-12~~ **5.0e-12** at 30 s (⚠ *corrected 2026-11-05 (the lead's recompute, `2026-09-02-ch26-ch27-overnight-recomputed.md`): the 09-02 analysis slipped 15 cycles on ch26 and used a non-standard TDEV; corrected ch26 TDEV **0.013 ns @1 s**, ADEV **5.0e-12 @30 s**, both BOUNDS against the M600 reference*; and the reference was the **M600**, not the GNSSDO). That was on the X310 against the ~~GNSSDO~~ M600, **not on a Pi and RTL-SDR**,
     so for this hardware the figure is [A].
   - At that stability the clock sits on the floor (17 ns row) with a TCXO, or with today's XO if the carrier loop's
     bandwidth beats the crystal's walk.
   - ⚠ **CORRECTED 2026-10-11: the Pi/RTL figures are now measured, and the absolute chain is ~20× worse than the X310's
     [M, Survey].** Two sources, each with its own reading:
     - **The transmitters (source side): a bound.** This is the Allan-type statistic of the same-session pilot frequency
       DIFFERENCE between two stations, where the dongle's ε cancels. Each value is a ~2 s segment (81 fields) once per 240 s slot, so the dead time is ~99 %. *(Corrected 2026-10-11: Survey had first read the segment's start index as a 7.47 s length.)*
       - NewHat NESDR1, 10-08 15Z → 10-09 16Z, n = 374. ch24−ch33 reads 4.0e-11 at 240 s, 2.2e-11 at 960 s and 1.2e-11
         at 1 h. Pairs with ch19 run 5–7e-11 and rise at 4 h.
       - MadHat NANO1, one feed only (10-08 21Z → 10-09 16Z): ch24−ch33 reads 1.3e-10 at 240 s, 6.8e-11 at 960 s and 3.5e-11 at 1 h.
       - Survey's page: `docs/measurements/2026-10-11-atsc-pilot-pair-stability-on-a-dongle.md` (commit c46d26d on `docs/run6`; tool `tools/pilot_pair_stability.py`).
       - If the two pilots are independent and comparable, each is ≲ 3e-11 at 240 s and ≲ 1e-11 at 1 h. A part common to
         both transmitters would hide in the difference.
     - **One dongle's absolute chain (what gen-1 delivers today):** BBG0 on MadHat, ch22 pilot, comb-corrected
       (`docs/measurements/2026-09-21-overnight-ch22-comb-proved.md`). ADEV 2.1e-10 at 10 s, 2.0e-10 at 20 s,
       2.8e-10 at 80 s, 6.5e-10 at 320 s and 2.2e-9 at 1280 s. The dongle and the comb-correction chain dominate this,
       not the pilot.
     - **So [D]:** a flywheel at ~2e-10 lands at about **23 ns** on the result table, between the TCXO-benign row and the
       knee. That is well below a free XO's 400–900 ns, but not the 17 ns OCXO row. It beats an outdoor TCXO (45 ns)
       only if it holds ~2e-10 out to the 60 s τ the table picks. It does, but by 320 s it has degraded to 6.5e-10.
     - **The lever is therefore the receiver chain, not the transmitter.** The source is ≲ 1e-11, so reaching the floor
       through a pilot means improving the single-dongle frequency recovery by ~10× at 30–300 s.
   - This is the charter's own reason for the OCXO non-goal ("tracking an ensemble of stable broadcast clocks") turned
     into a number.
   - Caveats:
     - the pilot wraps every 1.9 ns at UHF, so the tracking must not slip a cycle;
     - pilot and PN511 are two SigClocks until shown to share a reference (only the pilot's *frequency* is needed);
     - the pilot frequency arm is queued, not built.

4. **One SDR or two.**
   - **Today, on XOs:** a second SDR at the same 30 s cadence halves the error (2×), because the error is σ_y·T0.
   - **Near the knee:** a second rotation buys 1–9 ns.
   - **Best use:** one SDR rotates PN511 time marks while the other holds a pilot carrier continuously. Two identical
     rotations are the weaker choice.
   - The 21 % figure I gave Bob on 2026-10-11 (E ∝ T0^(1/3)) holds only in a white-noise regime we are not in.
     **Withdrawn.**

5. **The cell constraint is not the binding one at 30 s.** Between sessions the clock must stay within ±7.8 µs (half
   the 15.6 µs PN511 ambiguity cell), which allows 260 ppb at a 30 s cadence. NewHat's worst measured move was 112 ppb
   in 60 s, which is inside it. At the old 240 s cadence the limit was 32 ppb, and NewHat broke it.

## What this does not yet cover

- **One pair of clocks, one evening, three ATSC 1.0 arms from one metro.** The floor is a property of these transmitters,
  receivers and watermarks. "Wherever a BBG clock might be installed" (Bob's premise) needs other metros and other
  signal classes.
- **The floor is common view between two GNSS-locked clocks.** A clock in an outage leans on SigNetCorr from the
  network, so its floor is its own share plus the network's. With many contributors the network share shrinks toward
  the single-site part.
- **No diurnal coverage at 30 s cadence yet:** 2.9 h after excluding the windows. The 240 s era already shows a 1–2 h
  floor (25–30 ns) higher than the minutes floor (15–17 ns).
- **The oscillator classes are datasheet-typical [A]**, and an outdoor TCXO's σ_y depends on the enclosure. The HAT
  carries a TCXO (`hat-and-injector-architecture.md`); its σ_y on a roof is a measurement to make, not a number to look up.

## The measured version (next)

Run once there is a day of 30 s-cadence data: from 2026-10-11 ~20:20Z, so after ~20:20Z on 10-12.

1. **Replay.** Feed the GNSS-locked SoOP observation series through bbgkf with the shadow plant. Because the oscillator
   is removed in that series, any oscillator's phase can be added: a synthetic process for each class, or a host's real
   XO phase from its EXTINT log. The output is E against outage age for each class, on real SoOP data.
2. **Calibrate the replay against reality before trusting it.** With MadHat's real XO added, the replay must reproduce
   the live MadHat shadow errors bin by bin. The shadows are an independent measurement of the same thing, so this is
   the check that can fail.
3. **Re-measure the floor over 24 h** with `tools/soopcv.py`, including the diurnal structure Caleb found in the station
   rate.
4. **Re-run `oscneed.py`** on the 24 h curve and replace the table above. The [A] rows stay [A] until a TCXO is measured
   on a HAT.
