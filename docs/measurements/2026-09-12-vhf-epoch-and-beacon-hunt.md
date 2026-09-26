# Why VHF sits exactly at the edge, and a beacon hunt that mostly found our own comb

**2026-09-12, unattended session.** Three things were tried: the VHF three-way with the
short matched windows that the comb-scaling work suggested, a hunt for beacons with stable
carriers, and a test of whether receiver gain is hurting us.

## VHF still does not resolve, and now we know why

Re-ran the three-way with the comb and the carrier measured over the same 10 ms window, so
the PHC servo's wander is common-mode:

| | |
|---|---|
| RTL vs X310-GNSS | −0.91 ± **1.34 ns** (n=15) |
| scatter pure chance would give over a 5.20 ns period | 1.50 ns |

1.34 against 1.50 is **0.6 σ** — no better than before. The test has almost no power at this
carrier period, and more samples barely help: even n=100 would leave it under 2 σ.

The reason emerged from the gain work below. **The comb's epoch at VHF is sometimes about
1 ns and sometimes about 5 ns**, varying on a timescale of tens of seconds. The ladder needs
under 2.6 ns to resolve a 5.20 ns cycle, so VHF is not marginal-on-average — it is *sometimes
fine and sometimes not*, which is exactly what produces a result sitting on the chance line.

## Gain: compression is real, but it is not what limits us

Comb-line SNR against WBX gain, with ADC rms only 2 % of full scale throughout — so this is
analog compression in the WBX, not converter clipping:

| gain | 6 | 12 | 18 | 24 | 28 | 31.5 dB |
|---|---|---|---|---|---|---|
| comb line SNR | 38.2 | 38.9 | 39.7 | **40.3** | 40.1 | **32.9** |

Every VHF run so far used 28 dB, just below the collapse. But a **paired, interleaved** test
of epoch jitter at 12 versus 28 dB — interleaved because consecutive captures are confounded
by servo wander — gives a paired difference of **+0.82 ± 0.75 ns, not significant**.

The structure of the data is the finding: pairs 0–2 were good at *both* gains (≈1 ns), pairs
3–5 poor at *both* (2–6 ns). **The variation is temporal and common to both gains.** Gain
costs comb-line SNR; it does not reach the epoch. What reaches the epoch is the PHC servo.

## The beacon hunt: mostly our own comb

Looking for what FM lacked — a *stable discrete* carrier. Each candidate's frequency was
measured in ten consecutive 100 ms windows; a real AM carrier holds to millihertz, an
FM-modulated one wanders by kilohertz.

Most of the apparent winners were the injector. **Aviation and weather channels sit on a
25 kHz grid, and against a 32 kHz comb every 32nd channel — each 800 kHz — coincides
exactly.** 120.000, 120.800, 122.400, 125.600, 127.200 and 162.400 MHz all read offset
≈ 0.0 Hz with sub-Hz scatter, and the on/off test confirmed 162.400 as ours (+24.2 dB drop).

> ### ⚠ THE COMB-OFF CONTROL EXISTS FOR ONE OF THE SIX (Caleb, 2026-09-25)
>
> The **+24.2 dB drop was measured on 162.400 only.** The other five are attributed to the comb by
> *grid coincidence alone* — and **120.000, 120.800, 122.400, 125.600 and 127.200 MHz are all live
> ATC frequencies.**
>
> **At a coincidence, "detected on the grid" and "it is our comb" are the same measurement**, because
> a coincidence means the comb line and the transmitter are at the same frequency *by construction*.
> A ≈0.0 Hz reading with sub-Hz scatter therefore does not distinguish them: our comb reads ≈0.0 Hz
> because it shares the receiver's clock, and an ATC carrier on the grid reads ≈0.0 Hz because the
> grid is what we are measuring against. **Only the comb-off control separates the two**, and it was
> run once.
>
> **This does not weaken the entries for their purpose.** Their purpose is *these channels are
> unusable as survey carriers*, and that is true under either attribution — a channel where our own
> comb may be indistinguishable from the transmitter cannot support a clean measurement. What is
> **not** established is *which* signal each reading was. ⚠ **Do not cite any of the five as evidence
> that the comb reaches that frequency**; only 162.400 carries a control that supports that.
>
> The cheap fix, whenever the bench is next free at low VHF: **comb-off on all six.** Two captures.

The general rule, matching what the AM band taught: with comb frequency `f` and channel
spacing `s`, coincidences repeat every `f / gcd(f, s)` channels. For 32 kHz against 25 kHz
that is every 32 channels; moving the comb to 160 kHz would push it to every 160 channels
(4 MHz), at the cost of a coarser 3.125 µs ambiguity and fewer lines per window.

> ### ⚠ CORRECTION 2026-09-25 — the formula needs the LINE SET, and the fix is n-dependent
>
> Caleb pointed out that the i210 forces 50% duty (`PTP_PEROUT_DUTY_CYCLE` → `EOPNOTSUPP`), so a
> perfect square wave has **odd harmonics only** and the line spacing is 64 kHz, not 32. Solving
> under that parity constraint, the step in harmonic number is 25 (odd), so coincidences alternate
> odd/even and the surviving ones repeat every **1.6 MHz**. **Solve on the LINE SET, not the PEROUT
> frequency** — the form above is right only for a comb with a line at every multiple of `f`.
>
> **But the even family is not absent, and its suppression grows with harmonic number.** With duty
> error δ the even/odd amplitude ratio is `|tan(πnδ)| ≈ πnδ`. Our measured δ is **6–28 ppm**, so at
> the harmonics here (n ≈ 3750–5075) the even family is only **6–23 dB down** — not the ~43 dB that
> holds at HF harmonic numbers (n ≈ 313). At UHF (n ≈ 16,000) it inverts entirely, which is the
> mechanism behind the retracted dongle UHF negative.
>
> **So the entries STAND, 120.000 MHz included.** It is downgraded from an exact-line coincidence to
> an even-harmonic one ~9 dB down, which in a weak-signal survey is still a coincidence — **and it
> was MEASURED at ≈0.0 Hz with sub-Hz scatter**, so a parity argument cannot remove it. An argument
> may question an attribution; it must not overturn a detection.
>
> **Rule to carry: the axis is harmonic number `n = f_RF/f_comb`, not the front end.** Plan the
> collision table on **1.6 MHz** for n ≲ 1000 (direct sampling, HF) and on **800 kHz** for n ≳ 3000
> (VHF and up, any receiver). Full derivation:
> [`2026-09-01-tv-survey-method-and-three-receivers.md`](2026-09-01-tv-survey-method-and-three-receivers.md) §5.
>
> ### ⚠⚠ SUPERSEDED, same day — the duty mechanism above is REFUTED
>
> Caleb measured the odd/even split on ONE receiver at two tunes a decade apart in n (X310 WBX RX2):
> **938 → +8.38 dB, 9376 → +7.00 dB, a log-log slope of +0.069.** A duty error requires slope **+1**
> (20.1 dB across 10× in n), so **duty is not the dominant term** — and that holds for any δ. My
> n-table (21–35 dB at n ≈ 1000) predicted 8.4 dB wrongly by ~25 dB.
>
> **Replace the mechanism with the measurement, which is simpler and needs neither δ nor the
> receiver:** even-harmonic suppression is **~43 dB at HF in direct sampling** and **~7–9 dB anywhere
> above 30 MHz through a tuner, flat with frequency.** ⚠ **Treat a grid coincidence as a REAL
> collision anywhere above 30 MHz.** The 35 dB HF→VHF step cannot be an n effect (it needs slope
> 2.58) — **the axis is the signal PATH, not harmonic number.**
>
> **The conclusion of this section is unchanged: the entries all STAND and the table is planned at
> 800 kHz.** Only the reason changed, from my model to a measurement.
> [`2026-09-25-the-even-family-at-vhf-is-not-duty.md`](2026-09-25-the-even-family-at-vhf-is-not-duty.md)
> and [`2026-09-01-tv-survey-method-and-three-receivers.md`](2026-09-01-tv-survey-method-and-three-receivers.md) §5.

What survived:

| signal | verdict |
|---|---|
| 113.000 MHz | mostly a comb artefact 558 Hz away; the real signal beneath is only 14.4 dB |
| **118.225 MHz** | a **real** transmission — 25.3 dB comb-off — but **intermittent** ATC voice, not a beacon. It vanished mid-sweep and the search wandered to −545 Hz |
| NOAA 162.425–162.550 | **see the correction below — this line was wrong** |

### Correction: NOAA weather radio *does* give a recoverable carrier

The line above was wrong, and an earlier survey in this repo had already established why.
Two mistakes made it: a **±800 Hz search in 100 ms windows**, wide enough to land on the
first voice sidebands, and **31 dB of WBX gain with the comb running** — inside the
compression measured in the same session.

Redone at 18 dB gain, ±120 Hz, 1 s estimates, five runs per state:

| channel | comb OFF level / spread | comb ON level / spread | note |
|---|---|---|---|
| 162.400 | 21.5 dB / 59.2 Hz | 43.8 dB / 2.4 Hz | **our comb's 5075th harmonic sits on it** |
| 162.425 | 41.2 dB / 74.6 Hz | 43.5 dB / 6.2 Hz | |
| 162.500 | 17.5 dB / 65.9 Hz | 17.7 dB / 0.3 Hz | |
| **162.550** | **25.0 dB / 3.3 Hz** | 21.0 dB / 62.1 Hz | clean in the comb-off pass |

So a clean carrier is certainly there — but **which** channel shows it changes between passes
taken minutes apart. That is the point: NOAA transmits continuous synthesised **voice**, so
the residual carrier is strong during pauses and collapses during speech, exactly as J0(β)
says. Narrowband FM works where broadcast FM cannot because β ≈ 1–2 keeps J0 positive, while
broadcast FM's β ≈ 5–50 makes J0 oscillate through zero.

The earlier survey found 162.400 and 162.500 repeating to **1.0 Hz** over three runs, with
162.425 wandering at 441 Hz, and explained the counter-intuitive ordering: the *weaker*
transmitters give the *cleaner* carrier, because a distant station's sidebands fall below the
noise leaving only the residual carrier, while a strong local one's sidebands rise above it
and the peak hops onto a sideband. Tonight's ranking differs, which is consistent with a
time-varying, speech-gated phenomenon rather than a fixed property of each channel.

**Revised verdict.** NOAA weather radio is a usable carrier source with an availability
caveat, not an unusable one — and it carries a geometric bonus the FM band does not: four
separate transmitters give HDOP 1.07. A deployed receiver would take the carrier when it is
clean and skip when it is not, which is the same availability engineering the ATSC pilot
already needs.

**Also note 162.400 is now spoiled by our own comb** (5075 × 32 kHz lands exactly on it), one
more instance of the 25 kHz-grid coincidence.

VOR remains untested in earnest — continuous AM with a constant carrier is exactly the right
shape, and the one candidate here was swamped by a comb artefact 558 Hz away.

## One incidental finding worth keeping

At 31.5 dB gain the comb **desensed a real 3 MHz-distant signal by about 15 dB** (118.225 MHz
read 25.3 dB comb-off against 10.4 dB comb-on). The comb's total power, not any individual
line, is doing that. It does not affect comb-derived quantities, but it will matter for any
measurement of a weak broadcast signal made with the comb running.

## Where this leaves the ladder

The path to VHF is not a rung and not more gain. **It is the servo.** The epoch is already
good enough roughly half the time; making the PHC's frequency steering tighter would take it
below 2.6 ns consistently, and the VHF pilot would then resolve without an intermediate rung
at all. That is the same conclusion the design note reached from the other direction.
