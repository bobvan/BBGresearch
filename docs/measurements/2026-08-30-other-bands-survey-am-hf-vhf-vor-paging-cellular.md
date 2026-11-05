# The other bands: AM/MF, HF time stations, NOAA, VHF TV, VOR, airband, paging, cellular

*Graduated 2026-09-25 from five memory entries — `am-skywave-diurnal`, `hf-and-am-with-rspduo`,
`vhf-antenna-survey`, `opportunistic-bands-survey`, `cellular-timing-look` — carrying their figures
and their method traps. Measurements 2026-08-30 → 09-01, with a 2026-09-12 confirmation.*

## 1 · AM / MF — the cold-start rung exists, and it is daylight-only

**The whole band fits in one window.** 530–1700 kHz spans 1.17 MHz, so a single 2 MHz channel sees
every station at once. **21 carriers above 15 dB** on the 10 kHz raster (RSPduo + 46 cm dipole —
hopeless at MW but the signals are strong). Offsets are excellent and repeatable: **1110 kHz
+5.2 Hz · 1160 −0.3 · 1000 +0.8 · 890 +0.2**, repeating to **0.6 Hz** across separate captures at
different tuner centres. **And unlike FM, AM keeps its carrier by construction** — amplitude
modulation never suppresses it, so there is no J₀ collapse.

**But phase stability does not close the gap.** 240 s tracking of four carriers:

| pair | scatter | range |
|---|---|---|
| 1.000 vs 1.160 | 23.9° | **18.4 m** |
| 0.720 vs 1.160 | 34.8° | 30.9 m |
| 0.720 vs 1.000 | 45.8° | 44.3 m |
| any vs 1.110 | ~245° | ~190 m |

Fixing the 1.85 m lane at 162 MHz needs **<0.92 m — short by 20×**, with 1.110 MHz dragging the set.

### ⭐ The diurnal run settles the mechanism: it is skywave

4.5 h continuous, 16:27–21:00 local, sunset ~19:30, four carriers tracked simultaneously.
**720/1000 kHz differential TDEV at τ = 1 s, in 30-minute blocks:**

| 16:27 | 17:57 | 18:27 | 18:57 | 19:27 | 20:27 |
|---|---|---|---|---|---|
| 0.59 m | 0.60 m | 0.78 m | 1.44 m | 1.87 m | **3.02 m** |

**Monotonic, and beginning ~1 h *before* sunset as the D-layer starts decaying.** Against the
0.92 m threshold, **the AM rung closes in daylight and fails after dark.**

**Amplitude shows the mechanism directly** (mean |z|): 1110 kHz fell from 0.0083 to **0.000015 — a
factor of 310** — and 1160 from 0.0044 to 0.00034 (factor 10), while **720 and 1000 were
unchanged.** 720/1000 are strong local groundwave; the others are distant enough that skywave takes
over after dark and interferes. Pairs including them blow up to **13.6 m**.

**Two design consequences.** **(1) Station selection is a design parameter** — a
groundwave-dominated pair degrades 5×, a pair including a distant station 30×. **(2) Daytime-only is
an operational constraint, not a disqualification**: AM is needed only for *cold-start* ambiguity
resolution, and once integers are fixed they are held. **Resolve in daylight, hold overnight.**

⚠ **A curiosity worth remembering:** at τ = 10 s the 720/1000 pair sits at ~5 m **all night,
unchanged**. The damage is entirely at short τ — skywave fading averages out by ten seconds, but ten
seconds is already far too slow to resolve a 1.85 m lane.

## 2 · HF time stations, and a free in-band frequency reference

**WWV confirmed on 5 MHz and 15 MHz** by its 600 Hz tone (**31.5 and 34.4 dB** above local noise),
**absent at 10 MHz**. WWV alternates 500 Hz on odd minutes and 600 Hz on even, appearing identically
on all its carriers. **CHU (3.330 / 7.850 / 14.670) not detected — 6.6–9.1 dB, indistinguishable
from noise.**

**Why 10 MHz was empty: Bob's Rb leaks 10 MHz** (he confirmed it), which is also the source of the
exact-10-MHz-multiple comb seen from 620 to 1030 MHz. It dominates 10 MHz at **36.4 dB, a bare
carrier with no modulation**, and buries WWV there — but it is **useful as a free in-band frequency
reference at every 10 MHz multiple.**

**Architectural value:** WWV gives the network a UTC-traceable reference **sharing no infrastructure
with GNSS** — coarse, because skywave ruins its phase, but independent, which is exactly what
integrity monitoring against a spoofed anchor needs.

## 3 · NOAA weather radio — narrowband FM works where broadcast FM cannot

All seven channels fit one 2 MHz window. Rabbit ears at 46.11 cm per leg (a bent half-wave at
162.55 MHz), passive. Verified by repeating three times and requiring the peak to recur within
10 Hz and be a few bins wide:

| channel | line | spread over 3 runs | reading |
|---|---|---|---|
| 162.400 | 27.3 dB | **1.0 Hz** | clean carrier |
| 162.425 | 46.2 dB | 441 Hz | strong, carrier wanders |
| 162.500 | 30.7 dB | **1.0 Hz** | clean carrier |
| 162.550 | 36.7 dB | 12.4 Hz | strong, slight wander |

**Counterintuitive but explicable: the WEAKER transmitters give the cleaner carrier.** A distant
station's sidebands fall below the noise so only its residual carrier shows; a strong local one has
sidebands well above noise, and during speech J₀(β) collapses and the peak hops onto a sideband.

**Narrowband FM works where broadcast FM cannot** because **β ≈ 1–2 keeps J₀(β) positive**, against
broadcast FM's β ≈ 5–50 where J₀ oscillates through zero.

**Confirmed and refined 2026-09-12** (WBX, 18 dB gain, ±120 Hz search, 1 s estimates): a clean NOAA
carrier is certainly recoverable — **162.550 gave a 3.3 Hz spread over five runs** with the comb off
— **but which channel is clean changes between passes minutes apart.** NOAA transmits continuous
synthesised *voice*, so the residual carrier is strong during pauses and collapses during speech.
**The weaker-is-cleaner rule is a tendency, not a fixed ranking.**

⚠ **A same-day survey that called NOAA "unusable" was WRONG**, from a ±800 Hz search in 100 ms
windows (wide enough to catch voice sidebands) at 31 dB of gain with the comb running, inside the
compression knee.

⚠ **162.400 is spoiled by our own comb**: 5075 × 32 kHz lands exactly on it. **Generally, with comb
`f` and channel spacing `s`, coincidences repeat every `f/gcd(f,s)` channels** — every 800 kHz for
32 kHz against the 25 kHz aviation/weather grid, which also takes **120.000, 120.800, 122.400,
125.600 and 127.200 MHz.**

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

Offsets span **−832 to +252 Hz (~6.7 ppm)**, so these are independently referenced.

> ⚠ **RETRACTED 2026-09-25.** This entry read the 6.7 ppm spread as the norm and treated an
> apparent **8.5 ppb agreement between 162.425 and 162.525** as "a genuine co-sited/common-reference
> pair". **That candidate is withdrawn: the NWS transmitter list shows 162.525 is TWO co-channel
> transmitters** (Dixon and Kankakee, 300 W each at different distances), so its "frequency" was an
> argmax over two beating carriers and never a single transmitter's. **Four of the seven weather
> frequencies here are re-used by two sites.** See the ledger's §4 retraction.

## 4 · VHF TV pilots, and a shared reference that was a resolution artefact

Six passed an 18 dB threshold; four are credible (ch8 and ch11 showed **+2029 and +3689 Hz**
offsets, implausible for a licensed pilot — noise peaks). ch9, ch10 and ch13 **initially appeared to
agree to 19.6 ppb, with ch9 vs ch10 reading 0.0 Hz.**

⚠ **CORRECTED by an 1800 s tracking run — they do NOT share a reference.** Both earlier readings
were **resolution artefacts** (a 1.9 Hz bin and a coarse scan):

| quantity | value |
|---|---|
| static offset ch9 vs ch10 | 0.54 Hz = **2.9 ppb** |
| mean residual rate over 30 min | +26.7 mHz = +0.141 ppb |
| first half → second half | **−5.3 → +95.3 mHz** |

The rate offset itself moved **~0.53 ppb between halves**, and one oscillator would hold parts in
10¹² with no wander. So: independently referenced, ~1200× closer than the FM pair but **not locked**
— most likely separate good OCXOs, or one disciplined and one not.

That run was SNR-limited: mean |z| 0.00014/0.00028 against 0.0024 for the UHF pilots, giving
differential TDEV **1.186 ns at τ = 1 s against 0.299 ns at UHF**. The rabbit ears are cut for
162.55 MHz and these pilots sit at 186–192 MHz. **Differential ADEV does settle to ~3e−10 at long
τ, matching the UHF floor, so the short-τ degradation is measurement noise rather than the
transmitters.**

**Antenna verdict:** a clear win over the FM folded-T — weather radio went from 2 detections to 4,
VHF TV from 3 to 4–6.

**And the two VHF services are complementary:** weather radio gives ~4 transmitters on separate
channels, hence probably separate sites — the *distributed geometry* positioning needs. VHF TV gives
a co-sited cluster — excellent for timing, singular for geometry. **Neither alone does both.**

## 5 · VOR — the best non-broadcast candidate, and we are the limit

**110.0002 MHz (23.1 dB) and 112.0001 MHz (41.4 dB)** — both valid VOR channels, both within
0.2 kHz of nominal. VOR is **continuous** (unlike airband voice), reasonably high power, and carries
real periodic structure: a 30 Hz reference plus a **9960 Hz FM subcarrier**. At 108–118 MHz the
wavelength is long enough for decent building penetration.

140 s track of the 112.000 MHz carrier:

| τ | TDEV | ADEV |
|---|---|---|
| 0.1 s | 1.479 ns | 2.56e−08 |
| 1 s | 4.708 ns | 8.16e−09 |
| 10 s | 13.8 ns | 2.38e−09 |
| 30 s | 18.2 ns | 1.05e−09 |

Against the best ATSC pilot (0.023 ns at τ = 1 s (⚠ *corrected 2026-11-05: ch26 is TDEV 0.013 ns @1 s and ADEV 5.0e−12 @30 s, bounds vs the M600; `2026-09-02-ch26-ch27-overnight-recomputed.md`*)) that looks bad — **but the ADEV is still FALLING
at τ = 30 s, so the measurement is SNR-limited, not stability-limited.** Amplitude was 9.4e−5,
far below the ATSC pilots, because the dipole is cut for ~190 MHz. **VOR's true stability is better
than this measurement can resolve**, and it has the best building penetration of anything surveyed.
Carrier measured **~+98 Hz from 112.000000 (+880 ppb)** — well inside the ±0.002% VOR tolerance.

## 6 · Airband — intermittent, as expected

Activity near **118.4, 128.4 and 134.8 MHz**. ⚠ **Caveat on peak counts:** a wideband AM
transmission is reported as *many* peaks by a picker that dedups at 40 kHz, so "13 peaks around
128.4" is almost certainly **one** live transmission. Airband carriers exist only while someone is
talking, so the band is unsuitable as a continuous reference. Round-number lines at exactly
120.0000 and 125.0000 MHz are almost certainly internal artefacts, not aircraft.

## 7 · ⚠ Paging — the cyclostationary finding was RETRACTED

Occupancy: **929.6173 MHz at 46.8 dB** (strongest), plus 929.9330, 930.0000, 929.7097, 931.4766.

A first analysis appeared to find a clean harmonic family at **2441.9 Hz** (lines at 4883.8, 7325.6,
9767.5 Hz, ~38 dB) and was written up as a recoverable transmitter symbol clock. **That was wrong.**
Repeating with a **local** baseline at four frequencies:

| frequency | "2441.9 Hz" line at | SNR over local |
|---|---|---|
| 929.617 MHz | 2440.75 Hz | +11.2 dB |
| 930.500 MHz | 2414.98 Hz | +9.8 dB (absent) |
| 931.500 MHz | 2449.04 Hz | +10.7 dB |
| **935.000 MHz** (outside the band) | 2420.92 Hz | +8.7 dB (absent) |

**The frequency wanders over 34 Hz between captures and appears at similar strength outside the
allocation.** A real periodic structure would repeat exactly. What happened: the search took the
**maximum inside a window centred on the expected harmonic**, so "2×, 3×, 4×" relationships were
**guaranteed by construction**, and comparing against the **global** median (which |x|² beats at low
frequency regardless) inflated the apparent SNR.

**Two rules this cost:** compare candidate lines against a **LOCAL** baseline, and **repeat at a
control frequency where the signal should be absent** before believing a cyclostationary detection.

**Honest standing: inconclusive, SNR-limited.** Levels were −50 to −52 dB at every frequency
*including the empty control*, so the band is barely above noise on a VHF dipole. The *argument* for
paging remains attractive — **simulcast requires tight transmitter sync, so those clocks should be
good** — but nothing here demonstrates a recoverable observable.

*Method note: cyclostationary recovery via |x|² works on modulated signals with no CW carrier and
needs no knowledge of the data — a good general tool for "can this signal give timing at all".*

## 8 · Cellular — ranks below broadcast TV, and two answers do not need a measurement

- **Heading: no.** Direction of arrival needs multiple antennas or a rotating aperture. One antenna
  cannot give a bearing.
- **Range: not directly.** It needs the cell's surveyed position **and** its transmit epoch, and
  **LTE FDD cells are frequently not GPS-synchronised** (TDD must be). A network could estimate the
  cell clock the way BBG estimates a tower's — but that is the BBG architecture, not something read
  off one capture.

Measured on a VHF dipole, four octaves out of band, against a **local** neighbourhood in |x|²:

| band | wideband mean/median | 200 Hz line |
|---|---|---|
| 700 LTE b12/17 | **+8.4 dB** (occupied) | **+16.4 dB** |
| 850 LTE b5 | +2.8 dB | +5.9 (nothing) |
| 1900 PCS b2 | +4.7 dB | **+11.6 dB** |
| 2100 AWS b4 | +4.5 dB | +5.6 (nothing) |

**200 Hz is the 5 ms LTE frame/PSS period**, so 700 and 1900 MHz look like genuine detections; 700
is strongest and the only band with clear wideband occupancy.

⚠ **Detector trap — the first attempt was invalid.** It compared candidate lines against the
**global** median of |x|² and reported "LTE frame structure" at 100/200/1000 Hz in **all four bands,
including one it simultaneously classified as noise.** |x|² has a rising low-frequency baseline, so
*any* bin at 100–1000 Hz beats the global median whether a line exists or not. ⚠ **And even after
the fix, 1 kHz and 2 kHz lines appear in every band at 20–34 dB** and are almost certainly
instrumental. **Treat common-across-all-bands lines as suspect by default.**

## Method traps from this survey, collected

- ⚠ **Compare against a LOCAL baseline, never a global median.** Cost a retraction in paging and an
  invalid first pass in cellular — |x|² rises at low frequency, so the global median is beaten by
  anything.
- ⚠ **Repeat at a control frequency where the signal should be absent.** The paging retraction
  turned on 935.000 MHz reading the same as the occupied channels.
- ⚠ **RMS scatter about a linear fit is NOT comparable across records of different length** when the
  process has low-frequency wander — a 1200 s record shows far more than a 240 s one regardless of
  conditions. That made a morning record look **19× better** than an afternoon one when the truth
  was the reverse. **Use TDEV at matched τ.** *(This bit twice.)*
- ⚠ **A units bug: `np.genfromtxt` strips the dot from CSV headers**, so a column named `ph_1.000`
  returns as `ph_1000`; parsing that as MHz gave 1 GHz and made every figure **1000× optimistic.**
- ⚠ **Folding the AM envelope at 1 s to find WWV's tick FAILS** — it gave 5.45–6.82 for *everything*
  including a pure carrier, with inconsistent peak positions, because **the 600 Hz tone has exactly
  600 cycles per second so it survives the fold intact and swamps the 5 ms tick.** Use the
  600/500 Hz tone as the discriminator, not the tick.
