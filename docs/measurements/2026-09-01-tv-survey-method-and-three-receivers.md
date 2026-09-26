# Survey method, and the same channels on three receivers — X310, RSPduo, $25 dongle

*Graduated 2026-09-25 from `tv-survey-method`, `rspduo-atsc-differential`, `dongle-atsc-cheap-node`
and `atsc3-rf12-search`. Four ORIGINAL-kind entries: the memories were the record. Full bodies read.*

## 1 · The survey method: four designs failed first, and each produced plausible wrong answers

**Wide slices, not per-channel retunes.** A 25 MS/s slice spans four 6 MHz TV channels, so the whole
VHF+UHF plan takes ~13 slices (26 captures with the dual-LO check) instead of ~70 retunes. 0.5 s per
capture gives 2 Hz resolution, ample for detection.

**Dual-LO spur rejection.** Capture every slice at two LO placements offset by a **non-round** amount
(211 kHz). A real transmitter sits at the same **absolute RF** frequency both times; a receiver spur
sits at a fixed **baseband** offset and therefore moves in RF. Keep only lines matching within 25 Hz.

### ⚠ The four failure modes

1. **Retuning kills the X310.** ~280 tune requests backed up the RFNoC command queue — *"Control
   operation timed out waiting for space in command buffer"* — and every channel from ch19 onward
   failed. **Minimise retunes; that is the binding constraint, not throughput.**
2. **Round LO offsets land on spurs.** Placing the pilot at +500 kHz from the LO put the search
   window on receiver spur content, producing *identical* "offsets" on several channels at once:
   **+2424.24 Hz on ch12/13/15**, **−221.25 on ch17/18**, **+11.34 at 54.9 dB on ch18/19/20.**
   **Identical offsets across different channels is the tell.**
3. **Requested LO ≠ actual LO.** Computing RF as `requested_lo + baseband` made two measurements
   disagree by the difference in their LO errors, so the matcher **rejected genuine 42 dB pilots.**
   Always use `get_rx_freq()`.
4. **Naive verdict logic.** Comparing single peaks and demanding agreement labels a channel a spur
   whenever a stronger spur masks the pilot in *one* of the two measurements. Take the top ~12 peaks
   from each and match by RF.

### The wide sweep is the better tool, and it found our own reference

`scan_lines2.py` (25 MHz slices, 1.5 s settle, dual LO, 150–600 MHz) found **230 matched lines in
~4 minutes** and filled every gap the per-channel survey missed (ch26, 27, 28, 32, 33, 34).
Categorised: **20 ATSC pilots** (all ending in `.30944` — the pilot offset is a signature),
**27 lines that are our own 10 MHz reference comb**, and **183 unidentified**.

⚠ **The strongest line in the entire sweep was 600.00000 MHz at 72.9 dB — our own reference**, which
is exactly the contamination that would otherwise be logged as a transmitter.

Merging survey and sweep gives **25 ATSC pilots**. No pilot on ch2, 3, 4, 5, 8, 9, **12**, 13, 15, 16.
Strongest unidentified: **549.44799 MHz at 69.0 dB**. Note `518.30885` fell outside a 400 Hz
classifier window — that is ch22, genuinely ~590 Hz off, which independently confirms its offset.

**19 confirmed pilots at t0** (VHF dipole on RX2, gain 31.5 dB). Cross-checks validating the method:
**ch7 at +110.58 Hz** (independently +110.5 with a different antenna and method) and **ch22 at
−588.23 Hz** (earlier −588). Strongest: ch35 59.2 dB, ch19 57.2, ch22 53.3, ch25 52.5, ch24 51.9,
ch23 48.7. Near nominal: ch10 +5.3 ppb, ch11 +1.6, ch14 +6.1, ch23 +8.3. Far off: ch7 +634 ppb,
ch22 −1135, ch17 −452, ch25 −436.

### ⚠ The survey CANNOT measure drift — twice, the bin was the limit

0.5 s at 25 MS/s gives **~3 Hz bins**. Repeating two hours later produced a drift column reading
**exactly 0.000 Hz on 7 of 8 channels** — not stability, both measurements landing in the same bin.
Only ch35 moved (−1.49 Hz).

Moving to 8 s at 1 MS/s (**0.238 Hz** bins) did it again: **four of five channels reported exactly
0.000 Hz** and ch21 moved exactly one bin (+0.239 Hz) — a **bound** (<~0.5 ppb over 15 min at
500 MHz), not a measurement. **Fix: parabolic interpolation on the log-magnitude**, which with
54–68 dB peaks resolves ~1/100 of a bin. Sub-bin fractions then spread across **−0.372…+0.399**,
confirming genuine interpolation rather than snapping to bin centres.

**Use the survey for DETECTION and coarse offset (±3 Hz); use the 8 s interpolated tool for drift.**
Interpolated baseline g1, 2026-09-01 10:19:45: ch17 −220.8708, ch19 −46.3125, ch21 −18.3370,
ch22 −589.1371, ch23 +3.1710, ch24 −41.1551, ch25 −233.9979, ch31 −103.6734, ch35 −61.4447 Hz.
(Earlier non-interpolated: ch17 −220.871, ch19 −46.110, ch21 −18.454, ch22 −588.989, ch23 +3.242,
ch24 −41.103.)

⚠ **Two RFNoC repeat offences.** `get_rx_stream()` must be called **ONCE** — calling it again on the
same port raises *"Attempting to reconnect output port"*. Already recorded once and re-committed
anyway in a band scanner that recreated the streamer per band. **Create the streamer once and change
`set_rx_rate` underneath it.** And UHD wants larger socket buffers than the default:
`net.core.wmem_max=8388608` / `rmem_max=33554432` removed a class of short-capture failures.

## 2 · RSPduo: the first true transmitter-to-transmitter differential

Folded-T through a 3 dB resistive splitter to both tuner inputs. Detected as `1df7:3020`, serial
**1905005D32**. Debian ships nothing for SDRplay: API **3.15.2** (the standalone API, *not* the
`install.sh` that installs the SDRconnect GUI) plus **SoapySDRPlay3 0.5.2** built from source.

⚠ **Two gotchas.** `SoapySDR.Device(<enumerate dict>)` fails with "no match" — use the **string**
form `"driver=sdrplay"`. And **gain is INVERTED**: Soapy's value behaves as gain *reduction* — gain 0
gives −12.6 dBFS, gain 48 gives −64.8 dBFS. **Low number = sensitive.** An autogain written for the
RTL-SDR picks exactly the wrong end.

**Mode determines bandwidth, and this is the key fact:**

| mode | channels | max rate |
|---|---|---|
| `MA` (Master) | 1 | 2 MSps |
| `DT` (Dual Tuner) | 2 coherent | 2 MSps each |
| *(omit mode)* single tuner | 1 | **10.66 MSps** |

**At 8 MSps the window spans 523.309–531.309 MHz, holding ch23 and ch24 in ONE capture through ONE
LO** — the result the RTL-SDR could never produce. Pilots at **−2.9 and −47.7 Hz** from nominal,
lines 54/58 dB.

- **Static differential: measured spacing − 6 MHz = −44.8 Hz ≈ 85 ppb.** FM's two stations were
  3500 ppb apart, so **ATSC is ~40× tighter**, measured directly.
- **Accidental validation:** between runs the RSPduo LO drifted ~18 Hz (both pilots moved together)
  but the **difference reproduced to 0.1 Hz** (−44.56 vs −44.44). Exactly the common-mode
  cancellation the architecture rests on.
- **720 s phase run: differential TDEV 299 ps at τ = 1 s** (ADEV 5.18e−10) against FM's 13300 ps —
  **44× better.** Differential ADEV roughly *flat* at 3–5e−10 from τ = 1 to 200 s: flicker frequency.
- ⚠ **Still not LO-limited:** per-station scatter 243° and 148° gave a differential of **264°** —
  *worse* than either, combining in quadrature. Independent per-transmitter and propagation effects
  dominate, as with FM.
- Pilot amplitude fades: **p10/median ~0.3**, so availability is the weak point, not precision.
- ⚠ **Rb caveat:** the RSPduo's external reference input expects **24 MHz**, not the 10 MHz a lab Rb
  provides. Verify before wiring.
- `duo_pilots.py` must accumulate the single-frequency DFT **chunk by chunk** — buffering a whole
  second of 8 MSps (64 MB) and concatenating cannot keep up and the stream overflows. Runs at 0.99×
  realtime with 1 discarded chunk in 720 s.

### ⭐ This is independently confirmed 26 days later, by a different receiver

The **2026-09-24/25 overnight run** measured the *same* ch23/ch24 pair on the X310 WBX at 12.5 MS/s
through a VOR dipole, 2565 blocks over 10.74 h:

| | date | receiver | differential |
|---|---|---|---|
| RSPduo, 8 MS/s, folded-T via splitter | 2026-08-30 | RSPduo | **−44.80 Hz = −84.48 ppb** |
| X310 WBX, 12.5 MS/s, VOR dipole | 2026-09-25 | X310 | **−44.38 Hz = −83.696 ppb** (sd 0.199) |

**Agreement 0.42 Hz = 0.78 ppb across 26 days**, and the RSPduo figure was quoted only to 0.1 Hz, so
most of that gap is the older measurement's resolution rather than drift. **Different receiver,
antenna, sample rate and analysis chain.**

**Two things follow.** The overnight result is independently confirmed — which matters because a
single night cannot distinguish a real offset from a systematic. And **the pair's relative offset is
stable over WEEKS while being nowhere near zero**, which is a stronger form of the
no-shared-reference finding than one night can support: they are not locked to each other, yet
neither wanders much relative to the other. See
[`the overnight differential`](2026-09-24-atsc-ch23-ch24-overnight-differential.md).

## 3 · A $25 dongle holds the pilot for six hours — *already in the record*

**This one is DERIVED, not original**: both results have full pages already, and this section
deliberately does not restate them.

- [`2026-09-16-pn511-on-a-dongle.md`](2026-09-16-pn511-on-a-dongle.md) — PN511 on six UHF channels
  on one RTL-SDR at 2.4 MS/s, **ch22 20.2σ on 83/83**, and the negative that matters: **ch10 has
  the highest pilot of all seven (54.3 dB) and 7.8σ on 0/83 field syncs**, while ch33's pilot is
  **20.5 dB weaker and detects on 25/83**. Carrier strength is not payload strength.
- [`2026-09-16-overnight-atsc-on-a-dongle.md`](2026-09-16-overnight-atsc-on-a-dongle.md) —
  2160 blocks, zero failures, **availability 100%**, σ median 20.10 → 20.07 through 7.1 dB of
  pilot fading; steady-state **TDEV 1.0 ns @10 s**, re-observe **~75 s for 10 ns**; NOAA weather
  radio for contrast was usable in **28% of 50 ms blocks**.
- [`2026-09-16-comb-reaches-uhf.md`](2026-09-16-comb-reaches-uhf.md) — the retraction that matters
  architecturally: **the comb IS visible at UHF** (+15.7 dB at 521 MHz, +13.2 at 545 at 22.9 dB
  tuner gain; useful gain starts ~16.6 dB). The superseded claim was built on an **odd-vs-even**
  control, invalid at high harmonic number — see §5.

**What only memory held, and therefore what actually had to move:**

⚠ **THE FIRST HOUR IS WARM-UP AND MUST BE DISCARDED** — within-hour sd falls **14.49 → 1.81 ppb**
across hours 0→5, total drift +0.082 ppm, and steady state is ~2× better at long τ. This is a
**method directive** for every cheap-node run, not a statistic about one run.

⚠ **Every dongle figure is an UPPER BOUND on the transmitter**, because the dongle's TCXO is in all
of them and that run did not reference it. The comb retraction above is what makes the follow-up
possible: a comb-referenced repeat would separate transmitter from receiver, and that is the
measurement this run could not make.

⚠ **The two-dongle hang is SUPERSEDED, not merely stale.** The memory carried it as a hazard plus
two change notices (2026-09-22 separate xHCI root hubs, 2026-09-23 that topology already gone).
[`2026-09-20-two-dongle-concurrency.md`](2026-09-20-two-dongle-concurrency.md) settles it: they no
longer hang, they **fail fast at OPEN**, and the block is **tuner-specific** — concurrent direct
sampling is clean 15/15, skew median 0.10 ms. **Do not quote the bus assignment from any of those
readings; re-measure it.** A lock registry lists BBG1/BBG2 as FREE whether or not they are plugged
in — vocabulary, not presence.

## 4 · RF 12 / ATSC 3.0: a well-characterised null, and two retractions worth keeping

The null itself is recorded in the ledger (§9) and the
[Chicago TV survey page](2026-08-31-chicago-tv-survey-stability-geometry.md): **no 8VSB pilot at
204.309441 MHz** (correct by construction — ATSC 3.0 is OFDM), wideband power equal across RF10–13 within
noise (25 MS/s, **even** decimation 8, one capture: RF10 **+1.61**, RF11 **+1.80**, RF12 **+1.29**,
RF13 **+0.00** dB), a cyclic-prefix detector scoring the **empty** channel as high or higher, and
antenna-minus-terminated showing only the antenna's own roll-off. What follows is what those pages
do **not** carry.

### The key asymmetry: why 8VSB is easy and ATSC 3.0 is hard

An **8VSB pilot is a coherent CW line**: at ~3 Hz resolution it stands about **51 dB above its own
signal's data spectral density**, so a weak LPTV station shows a strong pilot while its 6 MHz
haystack sits *below* the noise floor. That is why pilots were detectable on RF 7/9/10 while **no
VHF channel shows a visible haystack at all — including RF 10, which definitely transmits.**
⚠ **So "no haystack" proves nothing about occupancy.** **OFDM has no coherent line to integrate**,
so detecting ATSC 3.0 below the noise floor requires exploiting structure — exactly what BPS
receivers do.

### ⚠ Two measurement traps

1. **Odd decimation corrupts occupancy tests.** At 8 MS/s the decimation is 25 (odd) and UHD warns
   of CIC passband rolloff. An occupancy metric comparing in-channel power against band edges then
   measures **the receiver's own filter skirt** — it produced a bogus **"+10.7 dB occupied, smooth
   dome"** on RF 12. Use even decimations and compare channels within one capture.
2. **A strong CW carrier flattens the CP metric.** RF 10 scored *lowest* (1.28–1.38) not for lack
   of structure but because its 8VSB pilot makes `x[n]·conj(x[n+L])` uniform, raising the mean. A
   useful control — **but do not read low peak/mean as "no signal".**

Detector figures, for the record: peak/mean at Nfft 8192/16384/32768 with lag = round(Nfft×25/6.912)
gave RF12 **3.14/4.18/3.51** against empty RF13 **3.23/3.41/5.80**. Antenna delivery (RX2 vs CAL)
is flat: +36.1 dB at 186 MHz, +40.9 at 192, **+35.5 at 204, +35.3 at 207**. Per-channel
antenna-minus-terminated across 195–219 MHz declined smoothly +37.4 → +31 dB: RF10 +36.75,
RF11 +32.95, RF12 +35.23, RF13 +33.53 dB.

### ⚠⚠ TWO RETRACTED OCCUPANCY CLAIMS — kept per the retraction rule

Bob fitted a dipole with **34 in per side** (a half-wave for ~87 MHz; ch12 wants ~13.5 in, so at
207 MHz each leg is ~0.6 λ). It changed the pattern, and **two attempts to claim RF 12 occupied
had to be withdrawn.**

1. **RETRACTED — "RF12 is occupied, +5.5 dB".** LO at 210 MHz gave RF12 − RF13 = +5.5 dB. Varying
   the LO showed the excess tracks **where the channel sits in the window**, not which channel it
   is: **+7.7 dB with RF12 low in the window, +1.0 dB centred, +1.4 dB high.** The low half of
   every window reads several dB below the high half, and **RX2−CAL does not cancel that
   asymmetry.**
2. **RETRACTED as uninformative — the per-channel-centre measurement.** Tuning each channel on its
   own centre gave excellent repeatability (spread **0.02–0.33 dB**) and a self-contradictory
   answer: **RF10 read LOWEST (+30.9 dB) despite carrying WTVK's 37.5 dB pilot, while RF9 read
   HIGHEST (+39.8 dB) with its pilot down at noise.**

**The metric measures the ANTENNA'S FREQUENCY RESPONSE, not occupancy** — the ~9 dB spread across
RF9–RF13 is where the dipole is efficient (peaking 186–192 MHz). ⚠ **A repeatable number is not a
meaningful one**, and that is the whole lesson: retraction 2 had *better* precision than
retraction 1 and was no more informative.

### The real constraint is the ANTENNA, not the analysis

The antenna sits **~35 dB above a terminated load on ambient noise alone**, and every TV signal
here is beneath that. Only coherent pilots escape, buying ~51 dB of integration gain. Working back
from WTVK's **45 dB pilot** gives a wideband SNR of about **−6 dB** — six dB *below* the noise
floor. ATSC 3.0 has no equivalent line, so **it cannot appear**, and no amount of further
processing changes that.

**So the highest-value next step is a proper VHF-high directional antenna** aimed at the downtown
antenna farm — **not more signal processing.** WBBM is full power; with a real antenna it should be
obvious rather than marginal.

**Then** the detector: an **ATSC 3.0 bootstrap correlator** (A/321) — 4 symbols of 500 µs at each
frame start, 4.5 MHz wide, sample rate 6.144 MHz, 2048-point IFFT with cyclic prefix/suffix,
symbol 0 built on a Zadoff-Chu sequence. Matched filtering buys perhaps **25–30 dB over 500 µs**
where CP autocorrelation buys nothing. A crude "edge-quiet" detector was also tried (the bootstrap
is 4.5 MHz while the payload fills ~5.83 MHz, so channel edges go quiet ~2 ms per frame) and needs
raw SNR we do not have — **edge/core stayed within 1.2 dB over 2 s.**

**Standing: occupancy unresolved, and it is ANTENNA-limited before it is detector-limited.**


## 5 · The comb-coincidence formula, corrected — and the correction axis is HARMONIC NUMBER

A survey must know which of its "carriers" are its own comb. The rule as first written:

> With PEROUT frequency `f` and channel spacing `s`, coincidences repeat every `f/gcd(f,s)`
> channels — every **800 kHz** for 32 kHz against the 25 kHz VHF grid.

**Caleb's correction (2026-09-25) is right in mechanism.** The i210 forces 50% duty
(`PTP_PEROUT_DUTY_CYCLE` → `EOPNOTSUPP`) and a 50% square has **odd harmonics only**, so the line
set is 32 kHz × odd. Solving `32000(2k+1) = 25000m` under that parity constraint, the step in
harmonic number is 25 — itself odd — so coincidences **alternate odd/even** and the surviving ones
repeat every **1.6 MHz**, not 800 kHz. The clean statement, which cannot be misapplied: **solve on
the LINE SET, not the PEROUT frequency.**

### ⚠ But the suppression is NOT a constant 43 dB, and that changes the conclusion

A 50% square has no even harmonics only if the duty is *exactly* 50%. Write the duty error as the
**dimensionless fraction of a comb period**, `ε_duty`; the even coefficient goes as `sin(πnd)`,
giving an even/odd amplitude ratio of **|tan(π·n·ε_duty)| ≈ π·n·ε_duty** — it
**grows linearly with harmonic number** and is unbounded. This is the same mechanism that forced the
dongle UHF retraction in §3, where n ≈ 16,000–17,000 made the odd/even discriminant collapse
entirely. **Our measured duty error is δ = 188–875 ps** — ε_duty = 6–28 ppm *at a 32 kHz comb* (the
seven-discriminant inversion).

Evaluated at the harmonic numbers actually in play:

| harmonic n | regime | even family suppressed by |
|---|---|---|
| 313 | HF, direct sampling | **31–45 dB** |
| 1000 | low VHF | 21–35 dB |
| **3750–5075** | **VHF air/marine band — the case at issue** | **6–23 dB** |
| 16000 | UHF | 0–10 dB (**inverts**: even can exceed odd) |

**So Caleb's ~43 dB holds only at low harmonic number.** At the VHF harmonics of his own six-entry
table the even family is **6–23 dB down**, which means **120.000 MHz is DOWNGRADED, not removed** —
a 9 dB-down coincidence is still a coincidence in a weak-signal survey.

**And his measured +9 dB is explained by the duty error alone**, with nothing left over: at
n = 5075 the prediction from δ = 188–875 ps is **6.4–20.4 dB down**. He attributed it to front-end
nonlinearity inflating the even family 17×; the duty error covers it without invoking the front end
(one cause explaining a symptom fully, and another barely, is two causes — here the second is not needed).

### ⚠ SYMBOL NOTE — δ is a TIME, ε_duty is a FRACTION, and mixing them costs 90 dB

Caleb's register uses **δ** for edge asymmetry as an absolute time (212 ± 20 ps), and that is the
established use. The formula above needs the **dimensionless** duty error, so it is written
`ε_duty` throughout, with `ε_duty = δ · f_comb` — **6.78 ppm at a 32 kHz comb is the same physical
quantity as 212 ps**, which is worth stating because two documents quoting "212 ps" and "6.78 ppm"
look like they are discussing different findings.

**The trap is not cosmetic.** An earlier version of this section wrote the formula as `|tan(πnδ)|`,
inviting a reader to substitute 212 ps. At n = 9376 that returns **−104 dB** against the correct
**−13.9 dB** — a **90 dB** error, in the direction that makes a real effect look absent. Bare **ε**
is avoided here entirely: it had drifted across three meanings in this project (a retracted duty
fraction, a frequency-scale term, and a receiver clock-scale term), and Caleb has retired it in his
documents in favour of `eps_scale`, with `r_clock` reserved for the comb-slope estimator.

### ⚠ THE RULE: REPORT δ, COMPUTE ε_duty — the fraction is DERIVED, never a result

*Caleb, 2026-09-25.* `ε_duty` is the right name for the dimensionless argument a formula needs, but
**it must never be quoted as a result**, because the same physical δ gives a different fraction at
every comb frequency:

| comb | ε_duty for one unchanged δ = 212 ps |
|---|---|
| 12.8 kHz | 2.714 ppm |
| **32 kHz** | **6.784 ppm** |
| 50 kHz | 10.600 ppm |
| 100 kHz | 21.200 ppm |

**A 7.8× spread for one unchanged physical quantity.** That is *why* edge asymmetry is a fixed time
and not a fixed fraction, and it means **a reported ppm figure is meaningless without its comb
frequency attached.** Treating the fraction as reportable is exactly what let one number look like
two findings, so the fix is not only the rename — it is **demoting the fraction to derived.**

### ⚠ AND THE DIAGNOSIS MATTERS: a double-naming looks like CONFIRMATION

This was not a collision. **A collision makes two documents disagree — visible, and it gets
reconciled. A double-naming makes two documents agree while appearing to report separate findings**,
so "212 ps" and "6.78 ppm" read as *independent corroboration* of one another when they are one
measurement quoted twice. **A collision looks like disagreement; a double-naming looks like
confirmation**, which is why it is the more dangerous of the two and why it survived longest.

⚠ **`GLOSSARY.md` defines terms and no symbols**, which is why this went uncaught — and separately
none of the three of us had read it. Two independent faults; fixing either alone still leaves symbol
collisions undetected. Both are with the lead for Bob.

**A symbol table needs four columns: symbol / meaning / UNITS / reportable-or-derived.** A
meanings-only table would have **passed this instance** — both documents would have said "edge
asymmetry" and looked consistent, because the defect was one meaning in two units. And the argument
for the extra columns is not that the glossary is incomplete: of the three real symbol defects found
in one evening, **the one a meanings-only table would have missed is the one that had already
produced a 90 dB error.** The obvious version of the fix would not have caught the worst instance.

### The rule to carry

**The axis is harmonic number `n = f_RF / f_comb`, not the front end.**

- **n ≲ 1000** (direct sampling, HF): plan on **1.6 MHz** — the even family is genuinely 20–45 dB
  down and safe to discount.
- **n ≳ 3000** (VHF and above, any receiver): plan on **800 kHz** — assume *every* coincidence is
  real, because the duty error has lifted the even family to within ~10–20 dB.
- **Never treat "odd harmonics only" as exact at high n.** It is the assumption that produced a
  retracted UHF negative once already.

### ⚠⚠ CORRECTION, same day — MY MECHANISM IS REFUTED. The duty model is not the dominant term.

Caleb ran the two-tune measurement the section above asked for, on **one receiver** so the front end
is held fixed (X310 WBX RX2, 2 MS/s, gain 0, SDP1 pad 13 dB, 50–51 harmonics per tune above
floor+15 dB):

| tune | n | even/odd split |
|---|---|---|
| 30.016 MHz | 938 | **+8.38 dB** |
| 300.032 MHz | 9376 | **+7.00 dB** |

**A duty error requires the ratio to be LINEAR in n — a log-log slope of +1, i.e. 20.1 dB across a
10× change in n. The measured slope is +0.069.** So duty cannot be the dominant term, and the
refutation does not depend on the value of δ: *any* duty error gives slope +1.
[`2026-09-25-the-even-family-at-vhf-is-not-duty.md`](2026-09-25-the-even-family-at-vhf-is-not-duty.md).

**The table above is wrong and is superseded.** At n = 1000 it predicted 21–35 dB of suppression; the
measurement says **8.4 dB**. It was an arithmetically correct model of a mechanism that is not in
charge.

**What replaces it — measured, not modelled, and with no mechanism attached:**

| regime | even-harmonic suppression |
|---|---|
| **HF, direct sampling** (n ≲ 200) | **~43 dB** |
| **anything above 30 MHz through a tuner** (n ≳ 900) | **~7–9 dB, and FLAT with frequency** |

⚠ **Treat a grid coincidence as a REAL collision anywhere above 30 MHz.** This needs neither δ nor
the receiver to apply, which is what makes it usable by a band-planner. **The operational conclusion
of §5 is unchanged — plan the table at 800 kHz — but it now rests on a measurement instead of on my
model.**

### ⚠ And the axis is the PATH, not n — which was Caleb's ORIGINAL rule, and I pushed him off it

The 35 dB step between the HF and VHF figures **cannot be an n effect.** Joining them requires a
log-log slope of **2.58**, against duty's +1 and the measured +0.07 — no single power law in n fits.
The HF figure was taken in **direct sampling** and the VHF ones through the **WBX tuner and mixer**,
so path and n differ together; since n is now measured flat over a decade, **path is the only
remaining candidate.**

Caleb's first message keyed the rule to the front end (*"1.6 MHz for a direct-sampling front end,
800 kHz for anything with a tuner ahead of the ADC"*). I argued him onto a harmonic-number axis; his
own measurement supports his original instinct. **Recorded because the failure mode is mine and it is
reusable: a correct derivation is not evidence that the mechanism it describes is the one operating.**
I checked my model where I derived it and never against a second n.

### The one part of the duty model that survives, and the test that settles it

Duty is excluded as *dominant*, but **not as present** — and the residual Caleb called flat is close
to what it predicts. Taking his **δ = 212 ps** of edge asymmetry, which is the same quantity as
**ε_duty = 6.78 ppm** — ⚠ *one physical thing in two units, `ε_duty = δ · f_comb`, and the formula
above takes the DIMENSIONLESS one* — and adding the duty term
**in quadrature** with a flat term fitted on the **low tune alone**:

| | n = 938 (fitted) | n = 9376 (predicted) |
|---|---|---|
| flat term only | −8.39 dB | −8.39 dB (**1.39 dB** from measurement) |
| flat ⊕ duty | −8.39 dB | **−7.34 dB** (**0.34 dB** from measurement) |
| measured | −8.38 dB | −7.00 dB |

**Duty accounts for 1.06 dB of the 1.38 dB rise — 77% of an excursion a flat term cannot explain at
all** — from a one-parameter fit predicting a second point. Two points is not a result, so this is
*suggestive only*.

**But it makes a sharp prediction, because the two terms cross.** Duty equals the flat term at
**n ≈ 17,900, i.e. 572 MHz** at a 32 kHz comb, and dominates above:

| tune | n | flat-only predicts | flat ⊕ duty predicts | separation |
|---|---|---|---|---|
| 300 MHz | 9,375 | −8.39 dB | −7.34 dB | 1.06 dB |
| 572 MHz | 17,875 | −8.39 dB | −5.38 dB | 3.01 dB |
| **1200 MHz** | **37,500** | **−8.39 dB** | **−1.06 dB** | **7.33 dB** |

**A third tune at UHF discriminates them by 7 dB**, and the comb is known to reach 1.2 GHz. If the
split stays ~−8 dB at 1.2 GHz the duty term is absent and a flat mechanism owns the whole effect; if
it rises toward −1 dB, duty is present and subdominant exactly as modelled. ⚠ **Either way the
operational rule is unchanged**, since both models say *treat every coincidence above 30 MHz as
real* — this decides the mechanism, not the band plan.

### ⭐ RESULT 2026-09-25 — the UHF tune was run, and THE SPLIT INVERTS. A rising term is required.

Caleb ran it (51/51 harmonics above floor+15, ODD −102.59, EVEN −100.65, floor −132.1 dBFS/bin, ADC
peak 0.0138 at gain 30, no clipping):

| tune | n | flat-only | flat ⊕ duty (δ = 212 ps) | **MEASURED** |
|---|---|---|---|---|
| 30.016 MHz | 938 | +8.39 | +8.38 *(fitted)* | **+8.38 dB** |
| 300.032 MHz | 9376 | +8.39 | +7.33 | **+7.00 dB** |
| **1200 MHz** | **37500** | **+8.39** | **+1.06** | **−1.94 dB** |

**At 1.2 GHz the even harmonics are 1.94 dB STRONGER than the odd — the split has inverted.** A flat
term cannot do that at any frequency: its ceiling is +8.39 dB and the even family stays weaker by
construction. **So a term rising with n is required, not merely preferred**, and "duty is excluded"
is refuted. ([`2026-09-25-the-even-family-at-vhf-is-not-duty.md`](2026-09-25-the-even-family-at-vhf-is-not-duty.md), and Caleb has withdrawn the exclusion.)

### ⚠ A free third confirmation that predates the dispute — and it splits BY RECEIVER

[`2026-09-16-comb-reaches-uhf.md`](2026-09-16-comb-reaches-uhf.md) already carried a four-tune
odd/even dataset, on an **RTL-SDR** with the **injector's antenna port terminated**, and nobody had
read it as a test of this. **521 and 545 MHz read +1.1 and +1.3 dB — near parity, within ~50 MHz of
where the model puts the crossover (572 MHz).** Independent receiver, independent chain, taken nine
days before the question was asked.

**But the implied ε_duty is not one number, and it clusters by RECEIVER rather than drifting with n:**

| receiver | tunes | implied **δ** (the reportable form) | ε_duty at this 32 kHz comb (derived) |
|---|---|---|---|
| **RTL-SDR BBG0** (terminated antenna port) | 190, 521, 545 MHz | **516, 484, 450 ps** | 16.5, 15.5, 14.4 ppm |
| **X310 WBX RX2** | 300 MHz, 1.2 GHz | **247, 316 ps** | 7.9, 10.1 ppm |

⭐ **Reported as δ these become interpretable against an independent measurement, and as ppm they
could not.** Caleb's separately measured two-state edge asymmetry is **212 ps and ~437 ps**. The
RTL-SDR cluster (450–516 ps) sits at or just above his **high** state; the X310 cluster (247–316 ps)
sits **between** the two. That comparison is only possible in the reportable unit — ppm hides which
physical quantity is being compared, because the same δ yields a different ppm at every comb
frequency.

### ⚠⚠ TWO CONFOUNDS ON THAT LINE-UP, and they split the two datasets rather than condemning both

*Caleb, 2026-09-25, and the net effect is that I conceded too much above.*

**1 · δ is slaved to SDP0's logic level, so an UNGATED measurement averages the two states.** His
register already carries a retraction for exactly this — *"δ depends on load, 334 → 362 ps"* fell
because both numbers were mixture averages. **So "sitting between the two states" is not an
intermediate physical δ; it is the signature of a mixture.** Power-averaging the even/odd ratio over
a fraction p of time in LOW and inverting:

| tune | δ | reachable as a mixture of 212 / ~440 ps? |
|---|---|---|
| 300 MHz | 247 ps | **yes**, p(LOW) = 0.90 |
| 1.2 GHz | 316 ps | **yes**, p(LOW) = 0.96 |
| 190 MHz | 516 ps | **no** — above the HIGH state |
| 521 MHz | 484 ps | **no** |
| 545 MHz | 450 ps | **no** |

**So the X310 cluster carries no information about a receiver term** — it is an ungated blend, which
is *why* it lands between. **But the RTL-SDR cluster cannot be produced by any mixture of the two
source states**, and that is evidence *for* a receiver term, not against it. My retreat on this was
right for one dataset and wrong for the other.

⚠ **It all hinges on one unmeasured number.** The mixture bound is [212 ps, δ_HIGH(f)], and δ_HIGH
was measured only at **1.3–11.2 MHz**, where it *falls* 881 → 440 ps. Above 190 MHz that is a
two-decade extrapolation, and its direction decides the whole question: δ_HIGH(UHF) = 440 ps gives
**0 of 3 reachable and the receiver term is real**; 600 or 881 ps gives **3 of 3 reachable and no
receiver term is needed.**

**Therefore the cheapest decisive measurement is δ_HIGH at UHF, gated on SDP0** — ahead of both the
comb-slope and the A-B-A in the queue, because it settles a live disagreement in one run where
neither of the others does. Gating tooling exists (`tools/combstateavg.py`) and the comb is already
on the WBX feed.

**2 · ⚠ THE 1.2 GHz POINT CANNOT PARTICIPATE AT ALL — it is two-fold ambiguous.** `|tan(π·δ·f_RF)|`
is two-to-one within its period, so uniqueness requires `δ·f_RF < ½` and every tune has a ceiling:

| tune | max unambiguous δ |
|---|---|
| 190 MHz | 2632 ps |
| 300 MHz | 1667 ps |
| 521 MHz | 960 ps |
| 545 MHz | 917 ps |
| **1.2 GHz** | **417 ps** — *below the ~440 ps HIGH state* |

At 1.2 GHz the HIGH state **cannot be expressed even in principle.** And the ambiguity is not benign:
removing the flat term in quadrature, that measurement's two solutions are

    δ = 231 ps   (principal)      and      δ = 602 ps   (alias)

⚠ **Both land on a hypothesis** — 231 ps on the LOW state (212 ps), and 602 ps on the δ_HIGH ≈ 600 ps
that makes the mixture explanation work. **So the point is consistent with both competing answers by
construction**; its aliases are not merely unresolved, they *are* the two answers under dispute.

**What the 1.2 GHz measurement still establishes, unaffected:** the split **inverted**, and a flat
term cannot invert at any frequency. That conclusion needs only the inversion to be real, not its δ
value, so *"a rising term is required"* stands. ⚠ **Quote no δ at 1.2 GHz without its unambiguous
range beside it** — same discipline as naming the configuration inside the claim, since a δ without
its `f_RF` ceiling is a number whose uniqueness is unstated.

### ⭐ THE DISAGREEMENT, STATED SO NEITHER SIDE CAN QUIETLY WIN IT LATER

*Agreed wording with Caleb, 2026-09-25.*

| | |
|---|---|
| **Survey's position** | a **receiver term exists** — RTL-SDR 450–516 ps is unreachable by any mixture of 212 / 440 ps |
| **Caleb's position** | the line-up **may be mixture** — it needs δ_HIGH(UHF) ≳ 600 ps |
| **What decides it** | **δ_HIGH at UHF, gated on SDP0** — measured, not extrapolated |
| **Not evidence, for either of us** | the 1.2 GHz point (both its aliases are the disputed answers) |
| **Unaffected either way** | *"a rising term is required"* — stands on the inversion alone |

Written down because an undecided question with a named deciding measurement is durable, while one
carried in two agents' heads gets settled by whoever writes the next summary.

### ⚠ THE PATTERN WORTH CARRYING: which conclusions need the VALUE, and which only the SIGN?

The reflex on finding an aliasing fault is to bin the whole measurement. **Here the qualitative
result is genuinely independent of the quantitative one**: the split *inverted*, a flat term cannot
invert at any frequency, and that needs only the inversion to be real — so the δ from that point dies
while *"a rising term is required"* survives intact.

**So ask of every measurement: which of its conclusions depend on the value, and which only on the
sign or the direction?** The second kind survives calibration faults, unit errors and aliasing that
destroy the first. It is the same asymmetry as *exclusion versus measurement* — excluding 7.10 Hz
against a measured 3.69 Hz survives any plausible error bar, while measuring the 0.14 Hz residual
between them needs one nobody has.

Within each receiver δ is consistent to ~15%; **between them it differs by ~1.7×.** A pure
source-side duty error must give the *same* δ on both, so **part of the rising term is
receiver-side** — which means the 1.2 GHz test does not measure duty's presence on its own, and the
rising term is no more purely source-side than the flat one. (The 80 MHz row implies δ ≈ 7790 ps and is
discarded: at minimum gain that capture has the comb under the noise, i.e. the gate below.)

⚠ **So the honest standing is narrower than the confirmation looks.** Established: **a term rising
as roughly n¹ is present and dominates above ~600 MHz.** *Not* established: that it is exactly duty
at a single ε_duty, or that it is entirely source-side. The two datasets also differ in pad, chain, date
and gain, and the older one is one capture per line with no temporal averaging.

**One measurement settles both open questions** — the same two tunes on a **third receiver** (RSPduo
or a dongle) at UHF. If its implied ε joins the RTL-SDR cluster or the X310 cluster, the rising term
is receiver-dependent; if it lands between them, the split is chain-dependent instead. That is also
the measurement the *flat* term needs, so it is one bench session for two answers.

### ⚠⚠ THE GATE THIS TEST NEEDS — a split between two floor-limited families tends to 0 dB

**Caleb's, and it must travel with the arithmetic above.** At gain 0 the same test gave **+3.65 dB at
600 MHz and +4.16 dB at 1.2 GHz** — values that look exactly like intermediates between the two
models and are nothing of the kind. **Detection counts were 9/51 and 12/51 above floor+15, with the
odd median itself below the bar.**

**A split measured between two floor-limited families tends to 0 dB regardless of the physics.** So a
falling split can mean the rising term is taking over *or* that the signal is vanishing, and the
split alone cannot tell them apart. **THE DETECTION COUNT IS THE GATE**: 50/51 and 51/51 at the valid
tunes, 9/51 and 12/51 at the invalid ones. **Never quote a split without it** — without the count,
either of those two numbers reads as support for whichever model the reader already holds.

⚠ **600 MHz is unusable on that chain even at gain 30** — 3/51 detected, floor −106.0 dBFS/bin. The
floor rose **31 dB for 30 dB of gain**, so it is **analogue, not quantisation**: RX2 carries the
antenna as well as the comb and **600 MHz is live UHF television.** The band is occupied; the
measurement is not weak. **On a chain where the injector port is also an antenna port, any comb-reach
measurement in an occupied band is fighting the occupants.** Note the contrast that makes this
diagnosis solid: the RTL-SDR read **+25.7 dB at 521 MHz** in the same band **with the antenna port
terminated**. Same frequencies, opposite outcome, and the difference is the antenna — so the earlier
comb-reach figures are *not* affected by this, having been taken terminated.

### The band plan, strengthened — NO PARITY EXEMPTION AT UHF

Above ~600 MHz the even harmonics are **as strong as or stronger than** the odd, so the odd-only
simplification fails completely there. **Plan the collision table on EVERY multiple of the PEROUT
frequency at UHF — 800 kHz against a 25 kHz grid, with no parity exemption.** That is stronger than
"downgraded, not removed": **at UHF there is nothing to downgrade.**
