# Chicago television: what is on air, how stable it is, and why the strong stations are useless for position

**2026-08-31 → 09-02, X310 referenced to the GPS-disciplined M600** — so pilot offsets are
**absolute**, not relative, which was a first for the project; all earlier work could measure only
differentials. *Graduated 2026-09-25 from five memory entries (`vhf-atsc-complete-survey`,
`atsc-pilot-survey-x310`, `transmitter-drift-measured`, `atsc-path-vs-transmitter`,
`chicago-tv-geometry-hdop`), carrying their figures rather than their topics.*

**Pilot = channel lower edge + 309,440.559 Hz.** The rounded 309,441 is wrong and matters at this
precision. Antenna on RF A / RX2, WBX-120 at its 31.5 dB maximum, 25 MS/s captures stepping the LO.

## 1 · Low VHF is empty; high VHF has exactly three

**ch2–6 (54–88 MHz): nothing at all** — consistent with US broadcasters abandoning low VHF.
ch8, ch11, ch12, ch13 showed only noise peaks (offsets of thousands of Hz).

| ch | pilot | offset vs GPS | amplitude |
|---|---|---|---|
| **ch7** | 174.309441 MHz | **+110.514 Hz = +634 ppb** | 1.12e−3 |
| **ch9** | 186.309441 MHz | **−0.086 ppb** | 2.96e−4 |
| **ch10** | 192.309441 MHz | **−0.047 ppb** | 1.64e−3 |

ch7 confirmed at 0.238 Hz resolution: a line at **+110.531 Hz, 42.4 dB over median**, dominant by
27 dB, with **nothing at the nominal frequency**.

**This is a disciplined-versus-undisciplined control pair, which is stronger evidence about clock
sources than stability alone.** ch7 sits **~5,700× further off nominal** than ch9/ch10 — same band,
same antenna, same capture. A free-running OCXO drifts ~1 ppb/day, so holding 0.1 ppb needs active
correction, and **two independent transmitters agreeing to 0.2 ppb requires a shared external
reference — almost certainly GPS.** ch7 has none. *(Worth checking whether ch7 is ATSC 3.0, which
is OFDM and has no 8VSB pilot at all, in which case the +110 Hz line is something else.)*

Measured a second time the same day at finer resolution: **ch9 −0.5 Hz / SNR 30.3 dB**, **ch10
−0.3 Hz / 41.4 dB** — both within half a hertz, i.e. **2.6e−9 at 190 MHz against GPS**. They are
6 MHz apart, so **both fit one 12.5 MS/s capture centred at 189.309441 MHz**.

### Station identifications (verified against RabbitEars) — and why ch7 is 5,700× worse

Bob checked "major Chicago OTA channels" and found only RF 12, which prompted a re-check. **The
majors list is misleading: RF 7, 9 and 10 are all real licensed LOW-POWER stations**, absent from
major-station tables. The measurements were correct.

| RF | callsign | virtual | city | power |
|---|---|---|---|---|
| 7 | **WCHU-LD** | 3-01 ShopHQ | Oakwood Hills, IL | low |
| 9 | **KPDS-LD** | 49-1…49-7 | Chicago, IL | low |
| 10 | **WTVK** | 59-1…59-4 | Oswego, IL | low |
| 12 | **WBBM-TV** | 2-1 CBS 2 | Chicago, IL | **full** |

Majors are all UHF: WGN-TV RF 19, WLS-TV RF 22, WMAQ-TV RF 33.

**This explains the +634 ppb.** WCHU-LD is low-power, and low-power operators run cheaper,
undisciplined exciters — so the disciplined-versus-undisciplined contrast has a physical cause.

⚠ **What stability alone cannot settle.** ch10's ADEV bottoms near τ = 10 s (5.1e−11) and then
*rises* as random-walk FM — free-running behaviour. **But a GPSDO looks exactly like that inside its
loop time constant** (typically 100–1000 s), turning over only beyond it. A 300 s record cannot see
the turnover; the decisive test is a multi-hour run showing ADEV turn over.

### ⭐ RF 12 is the ATSC 3.0 lighthouse, and the NULL there is the key positive result

**WBBM-TV RF 12 is Chicago's ATSC 3.0 lighthouse**, hosting NextGen TV for WBBM plus WFLD, WMAQ,
WGN and WGBO. **ATSC 3.0 is OFDM, not 8VSB, so it has NO 8VSB pilot** — which is exactly why an
8VSB-pilot detector finds nothing at **204.309441 MHz** despite RF 12 being the only **full-power**
VHF station in the market. **The detector was right; the signal is a different kind.**

**This is the channel the BBG research actually wants, because BPS rides on ATSC 3.0.** Timing work
on RF 12 needs the **ATSC 3.0 bootstrap** — a known synchronisation sequence at the start of each
frame, 4.5 MHz wide — not a CW pilot. Different processing chain, and the natural next build.

### ⚠ The trap that produced a wrong ch7 number

Tracking pilots by accumulating a DFT bin over 0.1 s blocks gives an effective bandwidth of only
about **±5 Hz** (first null at 1/0.1 s). **ch7's pilot at +110 Hz was suppressed to nothing and the
tracker followed noise near DC, reporting a plausible −1.4 ppb.** The tell was the *amplitude*:
ch7 read 6.0e−5 despite a **stronger** survey SNR than ch9's 3.4e−4. Fixing it with a residual mix
raised ch7's amplitude **18× to 1.12e−3**.

**Always sanity-check tracked amplitude against survey SNR — a mis-tracked pilot still produces
smooth, believable phase.**

### Method: three pilots in one capture

Centre **183.309441 MHz at 25 MS/s** puts ch7 at −9 MHz, ch9 at +3, ch10 at +9 — all exact k/25
ratios, and one 0.1 s block is 2,500,000 = 100,000 × 25 samples, so each phasor table repeats
identically every block (precompute once, one `np.dot` per channel per block; zero overflows at
25 MS/s on the Pi 5). For a pilot needing a **residual** offset (ch7), multiply the table by
`exp(−2jπ·f_res·k/fs)`; that breaks block repetition, but the difference is only a per-block
constant applied analytically to the dot product — exact and free.

## 2 · About twenty UHF pilots, and the outliers are the interesting ones

VHF-high: ch7 +109 Hz/37.5 dB · **ch9 −0.5/30.3** · **ch10 −0.3/41.4** · ch11 +5083/16.5 ·
ch13 −3.5/22.9

UHF: ch18 +10.9/31.9 · ch19 −45.4/46.5 · ch21 −18.1/42.0 · ch22 −588/38.3 · ch23 +2.2/32.2 ·
ch24 −42.2/42.0 · ch26 +8.0/44.7 · ch27 +29.1/42.7 · ch28 −0.5/39.4 · ch29 −3.2/40.8 ·
ch30 −72.5/37.4 · ch31 −0.7/46.6 · ch32 −3.5/47.3 · ch33 −0.3/47.6 · ch34 +2.0/45.0 ·
ch35 −60.3/48.1 · ch36 +26.3/34.2

**Most sit within a few Hz of nominal — GPS-locked exciters.** The handful hundreds of Hz to kHz
off (ch7, ch11, ch22, ch30, ch35) are the outliers worth attention.

## 3 · Absolute drift: most transmitters hold better than 0.13 ppb over ten minutes

`fine_offset2.py`, 8 s at 1 MS/s, parabolic interpolation on log-magnitude, ~0.01 Hz resolution.

| ch | drift Hz | drift ppb |
|---|---|---|
| 21 | −0.0002 | **−0.0004** |
| 17 | +0.0062 | +0.013 |
| 31 | −0.0106 | −0.019 |
| 19 | −0.0398 | −0.080 |
| 24 | −0.0510 | −0.096 |
| 35 | +0.0689 | +0.116 |
| 22 | −0.0652 | −0.126 |
| **25** | −0.4319 | **−0.805 (outlier, 6× the pack)** |
| 23 | *bad* | locked onto ch22's line — discard |

**That is the number that matters for holdover: a broadcast transmitter is a usable frequency
reference over the intervals a network solution needs.**

⚠ **ch21's −0.0004 ppb is beyond the claimed precision** (0.01 Hz at 512 MHz is ~0.02 ppb) — treat
it as *unmeasurably small*, not as a real 4e−13.

### Extended to two hours, which is the headline stability number

| ch | span ppb over 2 h | drift ppb/hour |
|---|---|---|
| 17 | **0.129** | −0.038 |
| 19 | 0.190 | +0.024 |
| 35 | 0.192 | −0.045 |
| 21 | 0.348 | −0.150 |
| 24 | 0.488 | +0.156 |
| 31 | 0.775 | −0.414 |
| 25 | 0.868 | −0.154 |

**Over two hours every clean channel stayed within 0.87 ppb and the best three within 0.2 ppb**,
drifting at **−0.41 to +0.16 ppb/hour**. At the one-hour baseline, seven of nine held within
**0.15 ppb** (spans 0.116, 0.129, 0.132, 0.146, 0.149, 0.488, **0.805** for ch25), drifting −0.24 to
+0.12 ppb/hour. **The one-hour span matches the ten-minute span, which suggests a stability FLOOR
rather than a drift trend** at these timescales.

**What it means for BBG:** at ~0.1 ppb/hour a transmitter accumulates ~0.36 µs of time error per
hour open-loop — but the network continuously estimates the tower clock, so the drift rate only sets
**how often the estimate must be refreshed: about every 100 s to hold 10 ns**, which is undemanding.

### ⚠ Tuning-settle bug: a capture can return the PREVIOUS channel

ch22 and ch23 produced absurd spans (**1101 and 1130 ppb**). Inspection: **ch22's final value was
−18.4155 Hz, which is ch21's value; ch23's was ch22's.** Measurement order was
17,19,21,22,23,24,25,31,35 — an **off-by-one**, because occasionally the LO has not settled after
`set_rx_freq` and the capture returns the previous channel's signal. `fine_offset2.py` sleeps 0.7 s
after tuning and **that is sometimes not enough.**

**Lengthen the settle, and validate by checking each measured offset against the previous channel's
— if they match, discard.** This is the same failure that produced the bogus ch23 drift at ten
minutes, so **it recurs and must be guarded, not merely noticed.**

### ⚠ An 84 dB unidentified carrier that is a POOR timing source — amplitude says nothing about clock quality

**549.447924 MHz at 84.2 dB, clean CW** (one bin within 3 dB of peak at 0.238 Hz) — **stronger than
any ATSC pilot measured** (best 68 dB). It survived dual-LO RF matching, so it is genuine RF and not
a receiver spur. It sits inside the ch27 allocation (548–554 MHz) but **1.448 MHz above the lower
edge, where 8-VSB has nothing.** Not a 10 MHz harmonic, not the comb, not a pilot. Candidate:
**cable-TV leakage.** Unresolved.

Tracked for 150 s: frequency offset **+0.077 ppb** (so the frequency estimate was sound), but

| τ | TDEV | ADEV |
|---|---|---|
| 0.1 s | 0.159 ns | 2.8e−09 |
| 1 s | **1.129 ns** | 2.0e−09 |
| 10 s | 20.6 ns | 3.6e−09 |

Against the best ATSC pilot (ch26) at **0.004 ns @0.1 s and 0.023 ns @1 s**:
*(Note 2026-11-05, the lead: those two ch26 figures are from a separate session: 2026-08-31 14:51 CDT, 300 s,
`ch26_27_long.csv`, with ch26 at 2.6× the 09-02 amplitude. Recomputed with `tools/pilotrestat.py`, the run has no
slips. **0.004 ns at 0.1 s reproduces**; at 1 s the standard TDEV is **0.016 ns**, and 0.023 was τ·OADEV/√3. The
session is unconfirmed on two counts:
- its recorded ch26 offset (+13.2 ppb) disagrees with −5.30 ppb in the 09-01 and 09-02 runs;
- its 6× lower per-sample phase noise is more than the 2.6× amplitude ratio explains.
So it is a single unrepeated 5-minute session. Cite `2026-09-02-ch26-ch27-overnight-recomputed.md` (0.036 ns at
0.1 s, 6 h) instead.)* **this carrier is 16 dB
STRONGER and ~50× WORSE at τ = 1 s.** Flat ADEV near 2e−9 with TDEV rising as τ¹ or steeper is a
free-running cheap oscillator.

**Lesson: AMPLITUDE SAYS NOTHING ABOUT CLOCK QUALITY.** Signal strength and timing usefulness are
independent, exactly as accuracy and stability turned out to be. **Do not rank candidate timing
sources by SNR.** Two further strong unidentified lines are uncharacterised: **349.64876 MHz
(55.2 dB)** and **398.14209 MHz (51.2 dB)**.

## 4 · The 108 ns wander is the transmitter, not the path

> ⚠ **CORRECTED 2026-11-05 (the lead): this section's statistics were computed on a phase series that slipped cycles.**
> The 10 Hz pilot phase was unwrapped naively. ch26 slipped 15 cycles (+27.7 ns) and ch27 about 16,300, so:
> - ch27's figures are wrong;
> - the three-cornered hat below is withdrawn, including "ch26 own TDEV(100 s) ≈ 0.37 ns" and "the reference
>   dominates";
> - ch26's 9.34e-12 at 30 s becomes 5.00e-12.
>
> The 108.9 ns peak to peak survives (109.3 ns). The phase-versus-amplitude correlations were computed on the slipped
> series and have not been redone. The recomputed numbers and the method are in
> `2026-09-02-ch26-ch27-overnight-recomputed.md`. Nothing below is deleted.

Analysis of the 6 h ch26 record, prompted by PePPAR needing a *path*-stability figure — whether a
broadcast tower is a usable non-GNSS independence input, not whether it is a frequency standard.

Over 21600 s, amplitude swung **−31.7 to +7.5 dB** about median (39.1 dB min to max; a memory entry's "32 dB" was wrong) while detrended phase wandered
**108.9 ns pk-pk** — and **phase wander does not track fading at any scale**:

| smoothing | corr(phase, amp) | corr(\|dphase\|, amp) |
|---|---|---|
| 10 s | +0.020 | −0.054 |
| 60 s | +0.023 | −0.044 |
| 600 s | +0.024 | −0.060 |

Interpolating over the weak half of the samples barely moves TDEV: **−19% at τ=1 s, −5% at 10 s,
−0% at 100 s and 1000 s.** So fades inject measurement noise only at short τ; the slow wander is
independent of them.

**Attribution.** Amplitude-fading multipath is ruled out. Tropospheric delay variation on a metro-scale
terrestrial path is bounded near **5 ns** (refractivity swings of tens of ppm × the path length), far short of
108 ns. And 108 ns over 21600 s is **5e−12 fractional — exactly oscillator scale**, consistent with
the measured ADEV ~1e−11 at long τ. **The 108 ns is the transmitter's oscillator.**

**So the path looks stable at the nanosecond level over hours**, which makes a broadcast tower a
viable mid-τ input. ⚠ *Caveat: this is inference — absence of amplitude correlation plus a
troposphere bound — not a direct path measurement. Measuring the path alone needs two spatially
separated receivers on the SAME transmitter: common transmitter, independent paths. That is the BBG
differential architecture, and it is the experiment that would settle it.*

### ⚠ CORRECTION 2026-09-02 — solving the hat for BOTH unknowns changes the reading

I reported σ_ref but not σ_ch26. Solving the same three equations for both:

| τ | ref est | **ch26 OWN** | status |
|---|---|---|---|
| 0.1 | 0.016 | 0.032 | transmitter dominates, clean |
| 10 | 0.119 | **negative** | **MODEL WRONG — correlated clocks** |
| 30 | 0.115 | 0.115 | degenerate (abs27 == diff to 3 dp) |
| 100 | 0.509 | **0.367** | **reference DOMINATES** |
| 300 | 3.100 | 1.902 | reference dominates |
| 1000 | negative | 24.042 | inconsistent |

1. **ch26 is QUIETER than the measured absolute** — TDEV(100 s) ≈ **0.37 ns, not 0.627**. The towers
   are better than reported; the quoted detection floor was mostly the GPSDO.
2. At τ = 100 s it is better conditioned than feared: σ_ref² is dominated by the well-determined
   abs26² (0.393) rather than the cross term (0.062), and ±0.001 ns on the differential moves ref
   only ±3%. **Ill-conditioning is real at τ ≥ 300 s and fatal at 1000 s.**
3. **A NEGATIVE own-variance at τ = 10 means the MODEL is wrong, not noisy** — the classic
   three-cornered-hat signature of correlated "independent" clocks.

**And the hat's "ref" is not the M600 alone.** Both channels come from ONE capture, ONE LO, ONE
antenna and front end, so the common-mode term is M600 + LO + front end + (shared path, if the
transmitters are co-sited — and Chicago full-power largely is). **The hat cannot separate those.**

**The M600 has two documented problems** (from PePPAR's topology notes): it was measured
*scope-noisier* than the box they chose instead as GPS phase reference for a differential
experiment; and it is fed **GPS L1 ONLY**, so uncorrected ionospheric delay lands straight in its
phase — **and iono wander lives at exactly the τ where the hat says the reference takes over.**

**A testable prediction follows: the reference term should be DIURNAL and worse by day.** Our 6 h
run was 23:10–05:10, all night, when iono is quietest. **Repeating the same ch26/27 pair in daytime
tests it directly**, since a tower's oscillator should not care about time of day and L1 iono
certainly does. Cheap and decisive.

⚠ **A census of other channel pairs does NOT retire this** — every pair shares the same M600, so the
reference stays common-mode and uncancelled. A quieter ch27 improves conditioning; it does not make
the reference observable.

**Capability this implies for a GNSS-disagreement detector:** the comparison noise floor is the
tower's TDEV, so a **100 s window detects GNSS excursions above ~2 ns (3σ)** and a 1000 s window
above **~36 ns** — framed as an excursion bound rather than a variance figure.

## 5 · Geometry: the strong stations are worth nothing for position

> ⚠ **CORRECTED 2026-12-26 (Survey, from the lead's finding): the HDOP of 0.70, the 297° spread and the suburban rows are
> WRONG [D, on FCC transmitter coordinates M].** They were computed from each station's city of licence, and most of these
> stations do not transmit from it. Recomputed from the FCC's transmitter coordinates (its query of 2026-12-25), at two
> public stand-in points (O'Hare's FAA reference point, and Schaumburg), with the same model (horizontal position plus clock,
> each distinct site once, every site assumed heard):
> - **This page's heard set has 5 distinct transmitter sites, not 11:** Willis Tower, the John Hancock Center, Trump Tower and
>   the Aon Center downtown, and WODN-LD at Portage IN (RF13).
> - **Of the ten towns below, only Portage and one low-power tower south-west of Aurora are away from downtown.** That tower
>   carries WAUR-LD (Aurora, RF29) and WSPY-LD (Earlville, RF30), and both channels also carry a strong downtown station
>   (WSNS-TV, WDCI-LD) that the pilot more likely was.
> - **The rest transmit downtown:** Oakwood Hills' WCHU-LD from Trump Tower; Arlington Heights from Hancock (WRJK-LD, RF36) and
>   Willis (WEDE-CD, RF28); Naperville (WWTO-TV, RF32), Oswego (WTVK), Plano (WLPD-CD), Sugar Grove (W27EB-D) and Joliet
>   (WGBO-DT) from Hancock; Aurora's WXFT-DT (RF22) from Willis.
> - **HDOP 180 at O'Hare and 334 at Schaumburg, with 13° of spread: effectively singular,** like the downtown-only row. With
>   the south-west tower counted as heard, 6.8 and 9.1.
> - **The method reproduces the old number:** the same set placed at the licence-city centres gives 0.72 at O'Hare.
> - **So the scattered low-power stations do not supply Chicago's geometry; its suburban FM main sites do [D].**
>   - TimeHat's FoB0 TV set (the 2026-12-22 census: the four downtown buildings plus WYIN, RF17) gives 47 and 90.
>   - Adding the seven FM stations TimeHat identified there by RDS or HD Radio, each at its main FM site, gives 1.65 and 3.10
>     over 10 sites; FM alone gives 2.0 and 3.6.
>   - Two of those FM stations run on-channel boosters, so their arrival is not one site's.
> - **NOAA weather radio, which the note below demotes against the 0.70, wins after all:** NWS's own sites give 1.07 to 1.17
>   at the same stand-ins (nearest four or five) [D, every site assumed heard].
> - **The singular downtown row stands, and so does the inversion's first half:** the strong stations carry the timing value
>   and no geometry. What changes is who carries the geometry.
> - **It had been found once before:** a private map of 2026-11-07 noted that "nearly all suburban-licensed Class A/LPTV
>   stations transmit from the downtown buildings too", and the finding was not carried into this page.
> - Nothing below is deleted.

Computed from published transmitter cities plus a generic north-west suburban reference point
(**not** Bob's site; the qualitative result is insensitive to the exact spot). `scratchpad/hdop.py`.

| transmitter set | HDOP |
|---|---|
| downtown only — all full-power, co-sited Willis/Hancock | **SINGULAR — no position solution** |
| downtown + 2 suburban | 1.20 |
| 4 suburban only | 1.03 |
| **all 11 sites** | ~~**0.70**~~ *(licence cities; from FCC sites 5 distinct sites and effectively singular, 2026-12-26)* |

Azimuth spread across all sites: **297°**.

**Chicago's full-power TV is essentially two downtown towers close together.** From a receiving
site outside the city they subtend one azimuth — so the geometry matrix is **singular and no position can
be solved from them at all, however strong they are.**

**The scattered low-power stations supply all of it:** Oakwood Hills · Arlington Heights ·
Portage IN · Naperville · Oswego · Aurora · **Plano** · Sugar Grove · Earlville · Joliet. *(Per-site bearings withheld
2026-10-29: computed from a stand-in point near the observation site, they locate its region. The spread (297°) and HDOP are kept.)* All sites together give **HDOP 0.70 — comparable to good GNSS.**

**The two station classes carry complementary value and it is the inverse of what SNR suggests:**
full-power co-sited stations (40–59 dB pilots) have **timing value and zero positioning value**;
the weak scattered ones carry the geometry. *Anyone re-deriving the positioning case will reach for
the strong transmitters, which is exactly backwards.*

> ⚠ **This supersedes a role-table claim, found while graduating these entries.** The ledger listed
> NOAA weather radio as **best for positioning geometry at HDOP 1.07**, "better than the TV sites".
> That comparison was against the *singular downtown subset*. **The full TV set gives 0.70, and even
> four suburban TV sites give 1.03 — both better than NOAA's 1.07**, whose own site positions were
> never recorded and one of which (Willis Tower) sits on the singular structure. Corrected in the
> ledger.
>
> Note also that **Plano appears in both networks** — TV and NOAA's KXI-58 on 162.400 MHz —
> so the two services partly share sites, and their geometries are not independent.
> *(Corrected 2026-12-26: both claims in this note fall with the licence cities. The TV figures it cites are licence-city
> geometry, NOAA's own sites give 1.07 to 1.17, and Plano's TV station, WLPD-CD, transmits from the Hancock Center, so the
> two services do not share a site there. See the correction at the top of this section.)*
