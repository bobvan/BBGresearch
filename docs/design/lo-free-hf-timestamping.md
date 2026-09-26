# What an LO hides, and what removing it would let us measure

*Design note, 2026-09-10, prompted by Bob's question: the X310's HF boards have no LO, and
the RTL-SDR can direct-sample. With no LO in the way, what can we measure about
timestamping that we currently cannot?*

**Short answer: yes, there is a real difference, and one specific unresolved question would
be settled immediately.** But "no LO" removes one of the two unknowns in our measurements,
not both — the capture-start epoch survives untouched.

## What an analog LO actually does to us

1. **Its phase is arbitrary.** At capture start the LO sits at an unknown phase. That phase
   is *common* to every comb line, so it moves the fringe intercept and leaves the slope —
   and therefore the group delay — alone. This is why comb fringe work survives an LO at
   all. But it means the absolute phase of any *single* carrier is unknowable, so one
   carrier can never supply absolute time.
2. **Retuning resets it.** Each tune draws a fresh arbitrary phase, so phase measurements
   cannot be chained across retunes.
3. **It couples frequency error into the RF axis.** On the RTL-SDR the tuner LO and the
   sample clock come from one 28.8 MHz crystal, so a fractional error scales the whole
   absolute frequency — the effect measured directly in the three-way comparison, where it
   was −0.985 ppm and the comb removed it to −0.090 ppm.
4. **Its IF filter disperses.** Group delay varies across the passband, so phase is not
   linear in frequency and no single delay fits all comb lines.

Point 4 is the live one. On the RTL-SDR the fringe function has **two comparable peaks,
3.43 µs apart at coherence 0.678 and 0.654**, and the `argmax` hops between them —
manufacturing every spurious "drift" measured in that session. The leading hypothesis is
the R820T's IF filter, and it is currently **untested**.

## What direct sampling changes

With no mixer, downconversion is a digital NCO derived from the sample clock itself, so the
phase relationship between the RF and the sample clock is preserved by construction rather
than randomised by an analog oscillator. Concretely:

- **The dispersion question gets a decisive answer.** If the second fringe peak collapses
  in direct-sampling mode, the R820T's IF filter is confirmed as the cause; if it survives,
  the cause is in the RTL2832U's decimation chain or in our own estimator, and the
  hypothesis on record is wrong. Either outcome is worth more than the current uncertainty.
- **Carrier phase becomes meaningful within a capture.** With the RF-to-sample-clock
  relationship rigid, the phase of a carrier is tied to the sample index. A feature located
  in the stream — the injected PPS edge — then fixes the phase of everything else exactly,
  making the PPS → comb → carrier chain coherent rather than three loosely coupled
  measurements.
- **Group delay becomes predictable.** Without an analog IF filter, the delay is dominated
  by digital decimation stages whose response is calculable, so a measured τ can be checked
  against theory instead of only against another instrument.
- **It removes a difference between the two receivers.** An X310 HF board and an RTL-SDR in
  direct-sampling mode are both LO-free, so a comparison between them isolates ADC, filters
  and clock — no mixer in either path.

## What it does *not* change

**The epoch.** Direct sampling makes the LO phase deterministic; it does not give the
RTL-SDR a hardware timestamp. The capture still starts at an arbitrary moment, so the comb
still fixes delay only modulo its ambiguity and the absolute cycle count is still unknown.
The PPS remains mandatory on a cheap receiver — direct sampling makes the PPS *more*
useful, not less necessary.

Worth being precise about the wording too: what replaces the analog LO is a **digital NCO**,
not nothing. Its phase is deterministic given the sample clock and the tune, which is the
property we want, but it is only truly absent if the band is captured with no digital shift
at all.

## The bonus that may matter most: a traceable on-air reference

The three-way comparison had to use an FM carrier, which is a poor reference — FM
transmitters here wander by 127–367 Hz RMS, and the FM band forced a ±3 kHz search window
to stop the receivers locking onto different stations. The GPS-referenced VHF ATSC pilots
would be far better, but the X310 loses the comb entirely at 180 MHz.

**HF has WWV**, at 5, 10 and 15 MHz — a transmitter that is itself traceable, which neither
FM nor (for our purposes) ATSC gives us. Measuring a traceable carrier with a comb-
disciplined cheap receiver is a much stronger statement than measuring a wandering one.

Two supporting points: comb lines are **stronger** at HF, since a square wave's harmonic
amplitude at a fixed RF falls as `f0/f` — at 10 MHz the harmonic number is 200 against 1000
at 50 MHz, roughly 14 dB in our favour. And the RTL-SDR's direct-sampling range (to about
14.4 MHz, Nyquist of 28.8 MHz) covers 5 and 10 MHz WWV comfortably.

## Recommended experiment, in order

1. **RTL-SDR in direct-sampling mode (`-D 2`), comb only, at ~10 MHz.** Look at the fringe
   function. One peak or two? This settles the dispersion question and costs one capture.
2. If the fringe cleans up, repeat the **two-rate τ separation** there. It failed before for
   two reasons; this removes one of them and leaves the epoch as the sole obstacle, which
   is a much sharper statement than the current mixed result.
3. **WWV as the on-air reference**, replacing the FM carrier in the three-way comparison.
   The accuracy floor then stops being the transmitter.
4. **X310 HF board against the dongle**, both LO-free, once the above works.

---

## Attempted 2026-09-10: blocked on hardware, not on principle

Step 1 could not be run. On the dongle currently connected, `rtl_sdr -D 2` reports

```
Enabled direct sampling mode, input 2/Q.
Reading samples in async mode...
Allocating 15 zero-copy buffers
```

and then delivers **zero bytes** — at 2.048, 1.024 and 0.25 MS/s, and with `-D 3`. A normal
tuner capture on the same dongle moments later returns 54 MB in 12 s, and
`usbfs_memory_mb` is 1000, so this is not the usbfs stall that has caught us before. Direct
sampling specifically produces no data on this unit.

An earlier characterisation found that the V1 dongle here *can* direct sample. That is the
other dongle — the one unplugged when its antenna was moved to the X310's RF A RX2 input.
**The test needs that dongle plugged back in**, and it remains worth running: it is still
the cheapest decisive answer to whether the R820T's IF filter causes the two-peak fringe.

The X310 HF-board half of the plan is unaffected and could be done independently.

*Debugging note, since it cost time: `python3` block-buffers stdout to a pipe or file, so a
script killed by `timeout` prints nothing at all. It looked like an instant silent failure
when it was a hang inside the first capture. Use `python3 -u` for anything that may be
killed.*

### RESOLVED 2026-09-11: direct sampling works, and the dispersion hypothesis is confirmed

**The earlier negative result was wrong, and wrong in an important way.** Direct sampling
does stream on this host — through **SoapySDR**, not the `rtl_sdr` CLI. The CLI returns zero
bytes; `writeSetting("direct_samp", "2")` after opening the device streams at full rate.
(SoapySDR refuses to open a device if `direct_samp` is added to the *enumeration* dict —
"no match" — so it has to be set after opening, which is why this was missed.)

A 2022-vintage RTL-SDR Blog V3 was used. First, that the comb reaches it at all, and that
direct sampling is what makes it visible:

| mode | ON/OFF ratio **at** comb bins | ON/OFF **between** bins (control) |
|---|---|---|
| `direct_samp=0` (through the R820T) | −1.22 dB | −1.40 dB |
| **`direct_samp=2`** | **+46.27 dB** | +0.23 dB |

Physically sensible: the R820T cannot tune to 10 MHz (it bottoms out near 24 MHz), so normal
mode sees nothing, while the ADC sampling HF directly sees the comb 46 dB above the
comb-off state with a flat control.

**Then the actual question — one fringe peak or two:**

| | through the R820T at 50 MHz | direct sampling at 10 MHz |
|---|---|---|
| best coherence | 0.678 | **0.999** |
| competing peak | 0.654, **3.43 µs** away | 0.486, **0.3 µs** away |
| top/second | ≈1.04 (argmax hops) | **2.05** |
| comb OFF control | — | **0 lines found** |

> **Coherence 0.999 against 0.678.** The two comparable peaks seen through the tuner are
> gone. The hypothesis on record — that the R820T's IF filter disperses the phase so that no
> single delay fits all lines — **is confirmed.**

The remaining secondary peaks sit ±0.3 µs from the main one, which is the natural sidelobe
spacing for a 2.4 MHz aperture, not a competing solution. With the tuner removed the delay
estimate is unambiguous.

**Consequence:** the RTL-SDR is usable for precision comb work after all, provided it is run
in direct sampling at HF. What could not be made to work at 50 MHz through the tuner works
essentially perfectly at 10 MHz without it. The epoch problem is unchanged — the dongle
still has no hardware timestamps, so the PPS remains necessary.

### Both dongles do HF, and they are near-identical where it matters

> ## ⚠ WHICH BRANCH IS WIRED IS PER UNIT, NOT PER RTL-SDR (amended 2026-09-26)
>
> Everything below is measured on **RTL-SDR Blog** units, where the **Q** branch (`direct=2`)
> is the wired one. **A NooElec NESDR SMArt v5 is the OPPOSITE:** measured 2026-09-26 on the
> bench, `direct=1` (**I**) gives MF 8.0 dB and HF 7.4 dB of comb discriminant, while
> `direct=2` (Q) reads 2.5 dB — absent. `direct=2` additionally **rails at LF/MF (ADC peak
> 1.000)** on that unit.
>
> So "only the Q branch is wired" is true of the Blog units and **false as a statement about
> RTL-SDRs**. Applied to a NESDR it selects the dead branch, returns nothing, and invites the
> conclusion that the receiver cannot do HF — which is the identical failure this document was
> written to correct, one hardware generation later. The last time that happened it produced
> three confident negatives and sent Bob to the bench at midnight.
>
> **Try both branches on any unwrapped unit and record which one answered**, as a condition of
> every HF result. The discriminant is cheap: the wired branch beats its between-bins control
> by tens of dB and the unwired one sits at or below it.
>
> `CLAUDE.md`'s recognition row still reads *"open an RTL-SDR for HF → `direct=2`, the Q branch
> — ONLY the Q branch is wired"*. Its evidence column names BBG0; **its action column does
> not**, and the action column is the half that fires. Flagged for Bob — CLAUDE.md is his.

BBG0 (an early-2026 RTL-SDR Blog unit) was tested the same way for comparison with BBG2
(the 2022 V3). Both stream direct-sampling at full rate through SoapySDR, and the branch
selectivity is clean on both — **on these units** only the Q branch is wired:

| BBG0 mode | comb at bins | control between bins |
|---|---|---|
| `direct_samp=2` (Q) | **+40.00 dB** | +2.98 dB |
| `direct_samp=1` (I) | +1.29 dB | +3.00 dB |
| `direct_samp=0` (tuner) | +0.04 dB | −1.17 dB |

| | BBG0 (2026) | BBG2 (2022 V3) |
|---|---|---|
| comb line median | 45.3 dB | **51.4 dB** |
| comb ON/OFF at bins | +40.0 dB | **+46.3 dB** |
| control between bins | +2.98 dB | **+0.23 dB** |
| **fringe coherence** | **0.998** | **0.999** |
| top/second peak | **2.21** | 2.05 |
| comb-off control | 1 line | 0 lines |

**The headline is that coherence is the same** — 0.998 against 0.999. The LO-free advantage
is a property of bypassing the tuner, not of the particular vintage, so it is not confined
to the older V3. BBG2 does deliver about **6 dB more comb** and a markedly cleaner
between-bins control (+0.23 dB against +2.98 dB), which makes it the better unit for
marginal work, but both are usable.

The recovered fringe delays (+2.449 µs for BBG0, −4.264 µs for BBG2) are **not comparable** —
but *not* for the reason given here originally. **Corrected 2026-09-14:** re-arming does not
randomise the phase. They are incomparable because they are **two different receivers** with
their own path delays, measured **without any pulse**, so neither has an epoch at all. *(Mechanism corrected 2026-09-14: arming a frequency-mode PEROUT whose period divides one second is **deterministic**, not arbitrary — 15 interleaved armings span 6.8 ns of 15625, KS rejects uniformity at p = 1.8e-5. See [the divisor rule](../design/phc-phase-vs-syntonization.md).)*

### Clock error, and what limits measuring it

BBG0's own sample-clock error, from the comb's line spacing (the comb is a GNSS-traceable
ruler when `ts2phc` is healthy — it divides the disciplined SYSTIM and sits within ~1 ppb):

> **+0.44 ± 0.29 ppm**, consistent with the TCXO these units carry.

Getting even that took care, and the constraint is worth recording: **SoapySDR cannot
deliver long contiguous blocks through Python on this host.**

| block length | outcome |
|---|---|
| 262144 (109 ms) | every capture had a mid-block overflow — no result at all |
| 65536 (27 ms) | +1.371 ppm, sd 2.081 (one 5.5 ppm outlier) |
| **32768 (14 ms)** | **+0.442 ppm, sd 0.288** |

Shorter blocks give *better* answers, which is the signature of dropped samples rather than
of noise — a drop corrupts the time axis and therefore every frequency derived from it. Note
also that the overflow flag on the **first** read after activation is a stale-buffer artefact
that always reports at sample 0; only an overflow after data has started flowing means real
loss, and rejecting on the first one throws away every capture.

The residual 0.29 ppm scatter is simply integration time: 14 ms of data against the 0.5 s
used for the 0.003 ppm figure obtained with the X310.

### Both clock errors, and they differ by ~4 ppm

| dongle | clock error | block | note |
|---|---|---|---|
| **BBG0** (2026) | **+0.44 ± 0.29 ppm** | 14 ms | |
| **BBG2** (2022 V3) | **−3.48 ± 0.37 ppm** | 27 ms | robust fit |

BBG2 first appeared hopelessly noisy — ±2.5 ppm at 14 ms blocks, and ±5.1 ppm at 7 ms —
which was puzzling because it has *more* comb signal than BBG0. Three things were separated:

- **Not warm-up.** All ten reps spanned 4.4 s, far too short for a thermal transient.
- **Not broadcast contamination.** Direct sampling has no front-end filter, so the whole HF
  band folds in and a shortwave carrier near a comb bin can drag that line. A robust fit
  (reject lines >3σ from the fit, refit) rejected only **0.9 lines per capture** and moved
  the answer by 0.08 ppm. Within each capture the low-half and high-half estimates agree
  (−0.40 ± 0.98 ppm), so the lines are consistent with one another.
- **It was integration time**, compounded by contiguity. At 27 ms the scatter falls to
  0.37 ppm. Frequency precision scales as 1/T, so shorter blocks are genuinely worse — the
  earlier impression that shorter blocks helped came from comparing standard deviations of
  four or five samples, which carry ~35 % uncertainty each and cannot support that
  conclusion.

**This agrees with earlier work on these units**, which measured −3.04 and +1.20 ppm for the
two dongles — the same ~4 ppm separation, same signs, from an independent measurement.

**Contiguity limits both, at different lengths.** BBG2 could not produce a single clean
55 ms block in ten attempts; BBG0 failed at 109 ms. Both manage 27 ms and 14 ms. The
thresholds are not directly comparable because the intermediate lengths were not tested on
both, but long-block capture through SoapySDR is the practical ceiling on this path for
either unit.

### Earlier, superseded: confirmed on a second dongle, 2026-09-11

Bob swapped in the other dongle — now re-serialised **BBG0**, which incidentally fixes the
identical-serial problem that stopped SoapySDR selecting between them. It fails identically:
**0 bytes** for `-D 2` at 2.4 and 1.024 MS/s and `-D 3` at 2.048 MS/s, while a normal
capture moments later returns 25 MB. Tested from a verified-clean device using a graceful
SIGINT rather than SIGKILL, with no USB complaints in `dmesg`.

Both units have since been tested separately — they are now re-serialised **BBG0** and
**BBG1**, each verified to report its own EEPROM serial across a full USB re-enumeration —
and both fail identically.

So this is not a property of either unit. **Direct sampling does not stream on this
host/hardware combination**, and the LO-free experiment needs different hardware — a dongle
with the V3 direct-sampling path actually wired, or the X310 HF boards, whose half of the
plan remains unaffected and untried.

*Operational note: `usb_claim_interface error -6` appears when a `timeout`-killed `rtl_sdr`
has not released the interface. Check for stray processes before drawing conclusions from a
failed capture.*
