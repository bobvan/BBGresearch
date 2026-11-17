# HF time stations overnight: WWV on four bands, CHU on none — and an identity chain that half works

> ⚠ **CORRECTION 2026-11-17 (Survey): the "WWV 10" rows on this page are UNVERIFIED AS WWV; presumed the laboratory carrier.**
> Tier: PRESUMED the same carrier, not shown. Evidence page:
> [2026-11-17](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md), which shows from kept data that FoB0's strong 10 MHz
> carrier of 2026-09-23 was steady, unmodulated and local. Raw from this session has not been looked for or re-examined
> (2026-11-17); if any is found, the test is the 100 Hz, 500 Hz and 600 Hz tones and the ticks.
> - **What this page's own numbers say.** "WWV 10" read 56.84 dB with its offset held to 0.05 Hz, and showed **1.97 dB**
>   of one-second tick structure against **16.09 dB** on WWV 15 at 23 dB. That mismatch was filed below as "something in
>   the demodulation … not yet understood". The simpler reading is that the 10 MHz carrier carried no ticks because it was
>   not WWV. Its level did vary (sd 1.87 dB, range 7.34 dB over 68 minutes), less than WWV 5 and WWV 15 (4.2–4.9 dB sd)
>   and more than the 20 MHz internal feature (0.50 dB), so the fade test on this page does not decide it either way.
> - **Wrong as written:** "detected" for WWV 10 in every table; the title's "four bands"; "the clean 10 MHz row is not
>   threatened" (that sentence excluded one internal feature of the receiver, not a carrier radiated in the lab); and
>   the use of WWV 10 as a positive control for the offset-fraction test and as the strong-carrier case in the tick
>   comparison.
> - **Stands:** WWV 15 (16.09 dB of tick fold) and WWV 5 (8.75 dB), which showed the modulation; the CHU non-detections;
>   the questioning of WWV 20; and every statement about method. A WWV frequency is not safe by arithmetic (a laboratory
>   reference's harmonics fall on several of them): what identifies WWV is its modulation, shown.
> - The original text is kept below as written.

**2026-09-24, 01:28–03:20 UTC.** RSPduo 1905005D32 on the single injector feed, VOR dipole
(cut ~113 MHz) as the antenna, **comb disarmed for the whole session** (Bob-authorised) and
restored to `SDP1 2 1` afterwards, verified against the as-found readback. *Confidence:
measured for the carrier survey; the identity chain is INCOMPLETE and is reported as such.*

## Why the comb had to be off

The comb spoils ±16 kHz around every line through its PM sidebands at ±k·4457.1 Hz. Checked
against the actual ±400 Hz search window rather than a round number:

| band | nearest comb feature | |
|---|---|---|
| WWV 20 MHz | **0 Hz** | **exactly comb harmonic 625** |
| CHU 14.67 | 172 Hz | inside the window |
| WWV 2.5 / 5 / 15, CHU 7.85 | 457–1086 Hz | thin |
| CHU 3.33, WWV 10 | 1828–2000 Hz | clear |

WWV 20 MHz is **on** a comb line, not near one, so that band is unmeasurable with the comb
armed — and it is the band with the best propagation.

## Carrier survey — 68 minutes, 197 visits per band

| band | SNR med | offset med | offset sd | verdict |
|---|---|---|---|---|
| **WWV 10** | **56.84 dB** | +1.35 Hz | **0.05 Hz** | detected |
| ~~WWV 20~~ | 48.02 | −69.11 | 0.18 | ⚠ **NOT a WWV detection** — does not fade; see below |
| WWV 15 | 22.77 | +0.90 | 10.70 | detected |
| WWV 2.5 | 23.19 | −129.36 | 18.39 | detected ⚠ compressed |
| WWV 5 | 23.59 | +0.98 | 152.75 | intermittent ⚠ compressed |
| CHU 3.33 | 12.54 | ~~−338.28~~ | 258.57 | ⚠ **not detected, COMPRESSED**; offset is a WINDOW ARTEFACT |
| CHU 7.85 | 10.39 | −32.16 | 226.93 | ⚠ **not detected, COMPRESSED** — see correction below |
| CHU 14.67 | 11.00 | ~~+108.72~~ | 201.24 | **not detected** (clean headroom — load-bearing); offset clipped |

**The offset scatter is the discriminator, not the level.** A real carrier repeats its offset;
an argmax chasing noise wanders over the search window. All three CHU frequencies wander by
200–260 Hz at 10–12 dB — a null across the whole Canadian service.

### ⚠ QUESTIONED 2026-09-24 — WWV 20's "detection" may not be WWV

Prompted by Caleb finding a **stable −100 dBFS carrier 47 Hz from 10 MHz on a *terminated*
X310/LFRX input** — i.e. generated inside the box. That is not retroactive here (this run is on
the RSPduo), but it is the right question to ask of my own rows, and one fails it.

If every offset were one receiver clock error, the implied ppm must be constant:

| band | offset | sd | implied ppm | headroom |
|---|---|---|---|---|
| WWV 10 | +1.35 | 0.05 | +0.135 | clean |
| WWV 15 | +0.90 | 10.70 | +0.060 | clean |
| **WWV 20** | **−69.11** | **0.18** | **−3.455** | compressed |
| WWV 2.5 | −129.36 | 18.39 | −51.744 | compressed |

**WWV 20 is 25× larger than WWV 10's implied ppm and opposite in sign, yet its sd of 0.18 Hz is
the second tightest in the run.** A wrong-frequency feature held to 0.18 Hz is not WWV wandering.
The RSPduo's clock error is −0.035 ppm (one value over 52:1 of RF), so −3.455 ppm is three orders
off it and nothing here is the clock.

**Two candidate causes, and I am not picking one:**

1. **Uncorrected LO offset** — benign, and the RSPduo's LO offset is *documented* to run +0.9 Hz
   to −14.4 kHz depending on tune. A fixed per-tune LO error lands directly in the offset and
   would be exactly this stable. This is CLAUDE.md's own "use the actual LO, not the requested
   one" pitfall.
2. **An internal spur or an intermodulation product** — malignant. Note that **both questionable
   rows (WWV 20, WWV 2.5) are compressed and both clean rows are not**, and compression
   manufactures products that are stable because their parents are.

**They are distinguished by one cheap control: a terminated-input capture at the same tunes.** An
internal feature survives disconnection; an off-air carrier does not; an LO offset produces no
carrier at all. That is the control Caleb used, and it is the one this run lacks.

**Why this matters more than an ordinary doubt: stability is the survey's ranking axis.** A
spurious internal carrier does not merely intrude on a measurement — *it ranks well*, because it
inherits the stability of whatever generated it. Any survey that ranks candidates by stability
must include a terminated-input control, or its best-looking entries are its most suspect ones.

#### It does not fade — and that settles it on the balance of evidence

Caleb ran the no-antenna control on the RSPduo (open port, not 50 Ω — so it picks up *more*,
which makes a positive weak and a negative strong) and found a feature **+20.98 Hz from 20 MHz
at +38.1 dB, holding to 0.01 Hz across a 26 dB change in drive.** At 10 MHz the no-antenna
feature is at −1155.85 Hz, ~1157 Hz from my +1.35 Hz — **a different feature, so the clean
10 MHz row is not threatened.** Absolute offsets are not comparable between our sessions (the
RSPduo's LO offset is unstable between tunes and sessions), so only *presence* transfers.

But the decisive test was already in my own data and neither of us had run it. **An off-air HF
carrier fades; an internal feature does not.** Sorting the run's bands by SNR variability:

| band | med SNR | sd | range | headroom | verdict |
|---|---|---|---|---|---|
| **WWV 20** | 48.02 | **0.50** | **2.38** | compressed | **questioned** |
| CHU 7.85 | 10.39 | 0.86 | 4.60 | compressed | not detected |
| CHU 14.67 | 11.00 | 0.98 | 5.32 | clean | not detected |
| WWV 2.5 | 23.19 | 1.50 | 8.63 | compressed | questioned |
| WWV 10 | 56.84 | 1.87 | 7.34 | clean | detected |
| CHU 3.33 | 12.54 | 2.19 | 10.24 | compressed | not detected |
| WWV 5 | 23.59 | 4.21 | 18.69 | compressed | detected |
| WWV 15 | 22.77 | 4.87 | 24.97 | clean | detected |

**WWV 20 is the flattest band in the run, and it groups with the non-detections rather than the
detections.** Two things resist explaining that away:

1. **Higher SNR should mean *less* scatter, not more.** WWV 10 is 8.8 dB stronger than WWV 20
   and **3.7× more variable**. Measurement noise cannot produce that ordering; propagation can,
   and a signal that is not propagating has neither.
2. **Compression does not sort it.** If the flatness came from compression the compressed bands
   would cluster — they do not. WWV 5 is compressed with sd 4.21, second *highest* in the run,
   while clean CHU 14.67 sits at 0.98.

And the physics agrees: the run is **20:28–22:20 local**, and a ~1500 km path at 20 MHz is
normally **closed after dark**. A 48 dB carrier steady to 2.38 dB peak-to-peak across 68 minutes
of darkness is not a 20 MHz skywave signal.

**Status: WWV 20 is NOT a WWV detection on the balance of evidence** — wrong offset, no fading,
grouped with the nulls, present without the antenna, and against propagation. It is **not yet
attributed**, because an open port is not a terminated one and the LO-offset explanation is not
excluded; a 50 Ω terminated capture in one session would settle where it comes from. WWV 2.5
carries the same doubt more weakly (sd 1.50, −51.7 ppm implied).

**The method point stands regardless of what the control finds: fading is a free liveness test
for any off-air HF claim, and it needs no extra capture — only the variability of data already
taken.** This run had 197 visits per band and the test was available from the first hour.

#### And the ±400 Hz search window CLIPS two of the CHU rows

Caleb's window lesson from the same evening — *a search window is a **condition** of the
measurement and must be sized from the feature's own measured wander, which means the wander has
to be measured first* — applied to this run. A window narrower than the wander piles counts at
the edge and biases the median toward centre. Over a half-width W a noise argmax is uniform with
sd = W/√3 = 230.9 Hz, and ~2 of 197 blocks should land in the outermost 1% of the window:

| band | median | sd | at −W | at +W | reading |
|---|---|---|---|---|---|
| **CHU 3.33** | −338.28 | 258.57 | **25** | 2 | **CLIPPED — 12.7× the uniform expectation** |
| CHU 14.67 | +108.72 | 201.24 | 1 | **6** | pile-up, ~3×, marginal |
| CHU 7.85 | −32.16 | 226.93 | 2 | 1 | uniform, as expected for noise |
| WWV 2.5 / 5 / 10 / 15 / 20 | | 0.05–152.75 | 0 | 0 | well inside |

**What this does and does not change.** The verdicts are unaffected — the pile-up is at the
*edge*, not at zero, and CHU's carrier would sit near zero offset, so this is not CHU appearing
after all. **But the quoted offsets for the two CHU rows are window artefacts, not measurements**:
−338.28 and +108.72 Hz are where a clipped distribution's median falls, and they should not be
read as anything about those frequencies. Something real sits at or beyond the low edge at
3.33 MHz and the window was too narrow to characterise it.

**It also shows the limit of the fractional-part control above.** That test found CHU 3.33
"uniform to the third decimal" — and it still does, because the fractional part of a clipped
distribution is uniform too. **The two tests are complementary: one asks whether the argmax sits
on a 1 Hz grid, the other whether it fits inside the window.** Passing the first says nothing
about the second, and I read the first as though it characterised the distribution.

### ⚠ CORRECTION 2026-09-24 — 62% of these blocks were COMPRESSED, and two CHU nulls are downgraded

Caleb hit ADC compression on an unrelated sweep the same day and named the confound. I had
**logged `adc_peak` on every block of this run and never evaluated it** — the third silent
variant in CLAUDE.md's row on this (measured, then never evaluated), committed by someone who
had just quoted the rule. Against the RSPduo's 0.4 ceiling:

| band | over 0.4 | median peak | IFGR | med SNR | |
|---|---|---|---|---|---|
| WWV 2.5 | **100%** | 0.671 | 32 | 23.19 | **compressed** |
| CHU 3.33 | **100%** | 0.680 | 32 | 12.54 | **compressed** |
| WWV 5 | **100%** | 0.698 | 20 | 23.59 | **compressed** |
| CHU 7.85 | **100%** | 0.739 | 20 | 10.39 | **compressed** |
| WWV 20 | **100%** | 0.681 | 20 | 48.02 | **compressed** |
| WWV 10 | 0% | 0.313 | 50 | 56.84 | clean |
| CHU 14.67 | 0% | 0.334 | 50 | 11.00 | clean |
| WWV 15 | 0% | 0.270 | 50 | 22.77 | clean |

**985 of 1576 blocks, 62%.** And the mechanism is in the IFGR column, which makes it a design
error rather than bad luck: IFGR is a *reduction*, so 20 is more gain than 50. **The per-band
gain calibration optimised for SNR and not for headroom** — it turned gain up wherever the
antenna delivered least, which is precisely where I most wanted sensitivity, and drove exactly
those bands into compression. A calibration that maximises signal walks into this every time.

**What this costs.** Compression desenses a weak carrier in the presence of strong ones, which
is the direction that matters for a null: it makes a real signal *less* detectable. So
**CHU 3.33 and CHU 7.85 are downgraded from "not detected" to "not detected, compressed" —
they no longer bound the Canadian service.** The uniform fractional-part result above still says
nothing was detected, but it cannot separate "no carrier present" from "carrier desensed away".

**What survives, and it is the headline.** The antenna control was always the load-bearing part
of this null, and **both of its members are clean**: WWV 15 at 0.270 and CHU 14.67 at 0.334, the
same IFGR 50, 2.2% apart in frequency, +11.77 dB apart in level. So *"CHU is absent where WWV is
present, at effectively the same frequency through the same antenna"* is unaffected by
compression. The claim narrows from three CHU frequencies to one cleanly-bounded one.

**The general lesson is not "check headroom".** It is that **a gain calibration and a headroom
budget pull in opposite directions, and nothing errors when the wrong one wins.** The operating
point was recorded faithfully and sat unread in the file for a day.

#### The calibration was RIGHT. The run violated it and nothing compared them.

Re-reading the tool rather than the data: `ADC_TARGET, ADC_CEIL = 0.30, 0.40` are **named
constants**, `calibrate()` picks per band the trial nearest 0.30 among those **≤ 0.40**, and it
even prints *"cannot reach ceiling — hot band"* when it cannot. The calibration did its job and
chose gains measuring ≤ 0.40. The run then read **0.67–0.74** at those same nominal gains.

**Capture length is not the cause.** Calibration captures 0.25 s (N = 5×10⁵), the run 2.0 s
(N = 4×10⁶); a Gaussian maximum grows as √(2 ln N), so 8× the samples is a **1.076×** peak —
0.40 → 0.43, not 0.67. Settling immediately after `set_freq`/`set_ifgr` is the leading candidate,
and **it cannot be tested, because `calibrate()` PRINTS its per-band peaks and never writes
them.** The numbers that would settle it exist only in terminal scrollback. *The retain-the-raw
rule applies to a calibration, not only to a measurement* — a calibration **is** a measurement,
and this one reduced itself to a single chosen integer.

**But the defect worth fixing is not the cause.** It is that the ceiling was a constant in the
file, `adc_peak` was computed on every block and written to every record, and **the two were
never compared.** Both fixed in `tools/hf_timestation_survey.py`: the run loop now marks
`over_ceil` in the row and says so once per band, and `calibrate()` persists every trial into the
header as `cal_trials`.

**Fired against the run's own data, because a guard that has only ever passed is not evidence:**

| | |
|---|---|
| first warning | **cycle 0, 0.0 s** — WWV 2.5 at 0.656 |
| all five bands flagged by | **18.0 s** |
| blocks it would have marked | 985 of 1576 (62%) |
| run length | 6720 s |

**The entire run was diagnosable in its first 18 seconds**, from a comparison between two values
already present in the same source file.

#### The blank channel this run lacked, and why the fix is measured not transferred

All eight tunes sat on real station frequencies, so **nothing ever measured what `carrier()`
returns where no carrier exists.** And the omission is structural: the floor is the median of an
annulus from ±1500 to ±12000 Hz, so **it never samples inside the ±400 Hz search window.** A spur
inside the window is found by the argmax *and* excluded from the floor — counted twice in the same
direction, an SNR that **rises as the interference gets worse**. WWV 20 read 48.02 dB that way.

`tools/hf_timestation_survey.py --blank-every 3` now measures a blank beside every band, rotating
four offsets (137.3 / 211.7 / 283.9 / 367.1 kHz) checked against the 5 kHz broadcast raster and
the 32/64 kHz comb grids; 449.3 kHz was rejected for sitting 0.02 of a step off the 64 kHz grid.
All four are recorded per band rather than only their median, because the things a blank must also
miss — LO-offset spurs, images of strong in-band carriers — have **no grid and move with the
tune**, so an offset clear at one band can be occupied at the next.

⚠ **A floor figure from another chain is a bound, not a correction.** Caleb measures the discrete
spur background 11–14 dB above the noise median — on the **LFRX at gain 0, through a resistive
combiner, with two driven PEROUTs on the node**, where the forest is substantially the bench's own
injector. Applied to the pessimistic end it would move this run's detections from 22.8–23.6 dB to
**8.8–9.6 dB** and leave the three CHU nulls *more* clearly null (their verdict came from offset
scatter, not level, and WWV 10 keeps 42.8 dB). **That column is an upper bound on a hypothetical,
not a restatement of these margins** — the RSPduo on an antenna will have a different and probably
smaller forest. It motivates the blank; it does not replace it. The blanks will give the real
per-band figure, which is worth more than anything transferred from another chain.

#### ⚠ And the audit's own limit: `adc_peak` cannot see front-end compression

Caleb's finding the same evening, on the X310 but general: **a clip check at the measurement
centre frequency cannot see a clip that is out of band.** Tuned to DC the LFRX reported 3.03% of
samples at full scale; tuned to 6.25 MHz, **0.0000%** — the flat top that is clipping is out of
band, the clip is upstream of the DDC, and the DDC then reports honestly on an already-destroyed
signal.

On the RSPduo `adc_peak` is measured **after** the tuner and IF filter, so the same hole applies:
**front-end compression in the LNA/mixer happens before the filter and is invisible to it.** So
the clean/compressed split above is a statement about **ADC headroom only**. The three "clean"
rows mean *the ADC was not clipping*, **not** *the front end was not compressed* — and 0.5–1.7 MHz
MW broadcast is exactly the kind of out-of-band overload an HF survey sits next to. Settling that
needs a separate low-rate look near DC with **its** clip fraction recorded alongside, which this
run does not have.

### The injector is not in these numbers either — checked, not assumed (added 2026-09-24)

Caleb reported the same day that **the comb is 87% of the receiver noise floor at 2 MHz** and 18%
at 5 MHz at the 13 dB pad, so any weak-carrier limit below ~3 MHz taken with the comb armed is
partly a statement about the pad. **These rows are not, and the run's own log proves it rather
than the prose above:** the header record carries `SDP1: 0 0` and **0 of 1577 logged records**
show SDP1 as PEROUT, with a per-visit assertion that would have aborted if it had been re-armed.

That leaves the other pin. **`SDP0: 2 0` — the PPS was armed for the whole run**, and a 1 Hz
pulse puts harmonics every 1 Hz across the entire ±400 Hz search window: 800 candidate lines the
argmax could have locked to. Caleb's finding that disarming SDP0 moves the comb's even harmonics
by 8–9 dB says the pin does deliver real energy into the path, so this is not a hypothetical.

It is also directly testable from data already taken. If PPS harmonics were driving the argmax,
the offsets would sit on integer hertz; a pure noise argmax is uniform in the fractional part,
mean 0.250 and sd 0.144.

| band | n | med SNR | mean \|frac\| | sd | |
|---|---|---|---|---|---|
| CHU 3.33 | 197 | 12.54 | **0.2435** | 0.1419 | uniform |
| CHU 7.85 | 197 | 10.39 | **0.2525** | 0.1416 | uniform |
| CHU 14.67 | 197 | 11.00 | **0.2481** | 0.1399 | uniform |
| WWV 2.5 | 197 | 23.19 | 0.2318 | 0.1443 | uniform |
| WWV 15 | 197 | 22.77 | 0.2354 | 0.1470 | uniform |
| WWV 5 | 197 | 23.59 | 0.1504 | 0.1231 | part-time carrier |
| WWV 20 | 197 | 48.02 | 0.1665 | 0.1011 | carrier, offset −69.11 → frac 0.11 |
| WWV 10 | 197 | 56.84 | **0.3475** | **0.0485** | carrier, offset +1.35 → frac 0.35 |

**All three CHU nulls are uniform to the third decimal.** No 1 Hz structure, so the PPS is not in
them. The test also validates itself on the positive controls: WWV 10 and WWV 20 land on exactly
the fractional part their fitted offsets predict, with a quarter to a third of the scatter.

**So the bound on these rows is the antenna and nothing else in the chain** — which is the next
section, and is the reason the null survives being taken on a dipole cut for 113 MHz.

### ⚠ And the antenna control for that null is inside the data

The antenna is a VOR dipole cut for ~113 MHz, used at HF far below resonance, so *every* level
here is a property of that antenna as much as of the band — a negative taken on it would
normally be weak. **It is not weak here, because WWV and CHU provide their own control:**

| pair | separation | WWV | CHU | gap |
|---|---|---|---|---|
| **WWV 15.000 vs CHU 14.670** | **330 kHz, 2.2 %** | 22.77 dB | 11.00 dB | **+11.77** |
| WWV 2.5 vs CHU 3.33 | 830 kHz | 23.19 | 12.54 | +10.65 |
| WWV 5 vs CHU 7.85 | 2850 kHz | 23.59 | 10.39 | +13.20 |

**WWV 15.000 and CHU 14.670 are 2.2 % apart in frequency.** A dipole 8× below resonance has
essentially flat response across that span, as does the feed and the receiver behind it; both
were measured in the same cycle, minutes apart, at the same gain. WWV is **11.8 dB stronger and
holds its offset to 10.7 Hz while CHU wanders 201 Hz.**

So the null is **not an antenna artefact**: same antenna, same feed, same receiver, same minute,
2.2 % apart, one detected and the other not. What it remains bounded by is *this site on this
night* — CHU is lower-powered than WWV and the paths differ — so the defensible claim is **"CHU
was not receivable here on this night while WWV was, on an antenna that heard WWV at 23 dB on
the adjacent frequency"**, which is a far stronger negative than the antenna alone would allow.

**Two anomalies.** WWV 2.5 holds a *stable* carrier at **−52 ppm** where 5/10/15 all agree near
+0.1 ppm; WWV 20 sits at −69 Hz, or −3.4 ppm. Either those are not WWV or something shares
those channels. **A carrier measurement cannot tell you which** — which is what the identity
dwells were for.

## Identity by tick structure — PARTIAL, and the failure is ours

`wwvtick` scores 1 Hz tick structure and matches WWV's 29/59 second omission. Its selftest
separates noise (+10.8 dB), plain ticks (+7.3) and real WWV (+24.9) cleanly. On air:

| band | carrier | fold dB | 29/59 code dB |
|---|---|---|---|
| WWV 15 | 23 dB | **16.09** | 11.05 |
| WWV 20 | 48 | **10.40** | 7.60 |
| WWV 5 | 24 | **8.75** | 4.62 |
| WWV 2.5 | 23 | 2.81 | 9.42 |
| WWV 10 | **57** | 1.97 | 8.30 |

**Three bands show genuine 1 Hz modulation structure.** That is real identity evidence and it
is more than a carrier measurement can give. But two things are wrong and neither is the band:

1. **Fold strength anti-correlates with carrier strength.** WWV 10 at 57 dB shows 1.97 dB of
   fold while WWV 15 at 23 dB shows 16.09. Strength is not the limit, so something in the
   demodulation is frequency- or level-dependent in a way not yet understood.
2. **The 29/59 matched filter never fires** — 11.05 dB at best against the 24.9 dB the selftest
   reaches, and 10.8 dB is its noise reference. So the minute-phase stage is failing on real
   data even where ticks are plainly present.

**No band is identity-confirmed. The WWV 2.5 anomaly is therefore still open.**

## Three capture bugs found in one night, all mine, all in the chain and not the signal

Worth recording together because they share a shape: **each is invisible to the tool's own
selftest, because the selftest starts downstream of the defect.**

1. **Stitched capture.** 5 s chunks concatenated as if seamless; every boundary slipped the
   1 Hz fold. Same signal: **1.48 dB stitched, 7.69 dB continuous.**
2. **Fractional audio rate.** `second_profile` does `spb = int(round(arate))`, and at 250 kS/s
   `envelope` yields 4032.2581 Hz — 64 ppm, slipping the fold **12.8 ms over 200 s** against a
   5 ms tick. **Invisible at short dwells and worse the longer you look**: 12 s scored 7.69 dB
   and 200 s scored 1.17 on the same signal. A detection that degrades with integration is not
   weak, it is broken.
3. **`finally` does not survive SIGTERM.** The comb restore was written in a `finally`
   *specifically* to survive a kill. Python's default SIGTERM disposition terminates without
   unwinding, so it did not run — and the next tool then read the comb as already off and
   skipped its own restore in turn. Fixed with handlers that raise; verified against a live
   kill rather than asserted.

Also measured: **the RSPduo silently promotes 100 k and 200 k rate requests to 2 MS/s** while
honouring 250 k, 500 k, 1 M and 2 M. Read `r.rate` back; never trust the request.

## Next

The identity chain needs **daylight debugging, not more night attempts** — specifically why a
57 dB carrier yields no fold. Until then no WWV band here is confirmed by modulation, and the
survey's "detected" flags mean *a stable carrier is present*, nothing more.
