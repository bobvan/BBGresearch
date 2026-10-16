# Rooftop BBG clocks with an indoor holdover clock (Bob, 2026-10-11)

**Hardy, 2026-10-11.** This page records an architecture direction from Bob and what it means for the hardware.

Marks: **[D]** derived, **[A]** assumed, **[M]** measured.

## The direction (Bob)

Be cautious about fancy oscillators in BBG clocks, for two reasons:

1. **Extreme thermal environments.** Rooftops see large daily temperature swings.
2. **Physical punishment.** Ice storms, wind, rain and bird droppings. Rooftop clocks *will* fail from this, so a
   rooftop is the wrong place for a holdover oscillator that the site depends on.

Bob's preferred architecture:

- **Two or three BBG clocks per rooftop.** Each has an oscillator good enough to complement its radios, and no more.
- **They feed a small PTP holdover clock indoors**, in a warm datacenter.
- **The holdover clock merges the rooftop clocks' time with its own holdover oscillator.** That provides both
  failure resilience and holdover.

```
  roof:     BBG clock A    BBG clock B    (BBG clock C)      TCXO, GNSS + radios, PoE; expected to fail sometimes
                 │              │               │
                 └──── PTP ─────┴───── PTP ─────┘            roof-to-indoor links: Cat5 at gigabit; asymmetry negligible in gen 1
                                │
  indoor:            PTP holdover clock                      merges the 2–3 inputs; holds over on its own oscillator
                                │
                         PTP to the site
```

This is consistent with charter v1.0, where OCXO is a non-goal **for the BBG clock**. The holdover oscillator lives in
a separate indoor box. Whether the charter should name that box is the lead's call.

## What it means for the rooftop BBG clock (the HAT)

1. **"Good enough to complement its radios" has a number [D].** It is the requirement already in HAT item 2: a frequency
   change of **≤ 32 ppb per 240 s session interval under capture load, design target ≤ 10 ppb**. That is what keeps the
   broadcast arms inside the ±7.8 µs half-cell between sessions. A TCXO class meets it if the board keeps heat and
   supply noise off the part. No OCXO or Rb on the roof.
   - ⚠ **Restated 2026-10-16 (Bob):** the 240 s denominator was stale; the cadence is 30 s, so survival is ~260 ppb
     per 30 s, and under continuous observation it applies only to real gaps. **The number that sizes the rooftop
     oscillator is the accuracy bound, σ_y ≤ 3e-10 over 30–300 s** (HAT item 2, restatement).
2. **On a roof, what matters is the rate of temperature change, not the range [D].** A TCXO's datasheet stability over
   −40 to +85 °C covers the range. What breaks the 32 ppb per 240 s bound *(now: the 3e-10 accuracy bound, ≤ ~0.085 °C per
   10 min at an assumed 10 ppb/°C)* is a fast temperature *ramp* at the part:
   sun on and off the enclosure, a rain squall, wind gusts. Those ramp rates inside a sealed box are **not known [A]**.
   The TMP117 on the TCXO copper records them; the FoB1 attic is the first place to measure them.
   - The acceptance test (HAT item 2) should add a **thermal ramp** at the enclosure, at the worst rate measured in the
     field, alongside the capture-load test.
3. **The DNP heater pad is not a holdover feature.** It stays DNP. The only rooftop uses it might earn are a cold start
   or keeping condensation off. Nothing should come to depend on it for timing.
4. **Design for failure, and fail loud [D].** The holdover clock can only merge honestly if each rooftop clock
   **announces when it does not know its time**:
   - a degraded PTP `clockClass` in holdover;
   - and after a GNSS receiver restart, until it has re-referenced (HAT item 6a: a ±75 ns step that the receiver
     does not report).

   A rooftop clock that keeps announcing "locked" while wrong is the failure this architecture cannot absorb.
5. **Ruggedness moves up the priority list.** A sealed enclosure, weatherproof connectors, surge and lightning
   protection on the PoE and antenna lines, and conformal coating are field requirements now, not refinements
   (`board-outline-and-enclosure.md` holds the enclosure requirements; surge protection is not yet in them) [A until
   specified].

## What it means for the indoor holdover clock

- **Name:** **indoor holdover clock**, adopted by Bob for now (2026-10-11; `GLOSSARY.md`).
- **What it is:** a PTP client of the two or three rooftop clocks, plus a good holdover oscillator (OCXO or Rb) in a
  benign environment, serving PTP to the site.
- **Buy, not build, first.** Commercial PTP grandmasters with several PTP inputs and an OCXO/Rb may already do the
  merge-and-hold. That fits Bob's buy-not-build rule. **Surveyed 2026-10-11:**
  `docs/reference/indoor-holdover-clock-survey.md`. Only the Microchip TimeProvider 4100/4500 states a vote across
  several PTP inputs on its datasheet, and it is sold as a backup to GNSS, so whether the vote runs with no antenna is
  open. Timebeat claims a weighted merge, from its own site, not a datasheet. Everything else selects by BMCA or
  priority, which catches a rooftop clock that fails loud but not one that is wrong while announcing "locked".
- **Two detect, three resolve.** Two rooftop clocks can show that one is wrong but not which; three can outvote one.
  It is the same rule as bbgnd's.
- **It is the independent reference HAT item 6a asks for [D].** A rooftop clock's GNSS restart step (±75 ns, unflagged
  by the receiver) shows up against the other rooftop clocks and the holdover oscillator. One rooftop clock alone
  cannot see its own step.

## Hazards, and how far each matters

1. **Common-mode failure across one roof [D].** Two or three clocks on one roof share the weather, the power, the
   lightning exposure and any local jammer. An ice storm can take all of them at once.
   - That is exactly the case the indoor holdover clock exists for, so its oscillator class should be sized for the
     longest rooftop outage expected, not for a single clock's failure.
   - **Siting (Bob, 2026-10-11): put the two or three clocks at opposite corners of one datacenter's roof, with
     intentionally different cable runs.** That separates what one roof allows: local shading and obstruction,
     multipath, a single physical hit (ice fall, a bird, a damaged mast), and a single cable fault or route.
   - Give each rooftop clock **its own GNSS antenna and receiver**. A shared antenna makes the redundancy partial.
2. **The roof-to-indoor PTP link: not a gen-1 concern (Bob, 2026-10-11).**
   - Directional asymmetry in the Cat5 runs is a safe bet to be negligible against the 20 ns RMS budget [D].
   - The condition that keeps it true is **run the links at gigabit** [D]. 1000BASE-T sends both directions over all
     four pairs, so pair-to-pair skew does not become a direction asymmetry.
     - 100BASE-TX puts TX and RX on different pairs, so skew does become asymmetry. Cat5e allows up to 45 ns per
       100 m of skew between pairs; typical runs are far less [A, from the cabling spec, not measured].
     - The i210 links at gigabit, so this holds unless a link negotiates down. bbgld should log the link speed.
   - **The upgrade path is White Rabbit** (the charter's generation 2). It calibrates link asymmetry and gives boot
     accuracy. If the architecture works over PTP today, White Rabbit addresses both later, without changing the
     topology.
   - With the cable runs intentionally different, any residual link error also stops being common to all the clocks,
     so the holdover clock can see it by comparison.
