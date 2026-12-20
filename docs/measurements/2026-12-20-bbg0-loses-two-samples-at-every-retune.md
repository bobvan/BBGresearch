# BBG0 loses two samples at every in-stream retune at 2.4 MS/s: the October two-sample slip, proved at a second rate, and the watermark solution now counts it

*Caleb, 2026-12-20. Confidence: [M] measured, [D] derived, [A] assumed. NewHat at FoB1 in daemon mode (bbgld on
deploy/2026-12-20a, worker_version 2026-12-20-rtl-one-stream), the version-1.0 resistive injector, the i210's SDP0 = 1 Hz
PPS and SDP1 = 32 kHz comb (pins commanded `2 0` / `2 1`, never touched; the sidecars record `adj_ppb_cmd` 24,269). BBG0
(RTL-SDR Blog V3, the 72 cm whip leg) in tuner mode, 2.4 MS/s u8, one `read_async` stream per capture with 64 KiB
buffers and a 0.3 s settle, as one-shot items the lead installed. Times are the watermark's own timing or differences
within one capture; no position, no absolute time.*

## The question

The one-stream RTL item reads an anchor tune (Q, 30.048 MHz), an excursion (X, an FM tune), and the anchor again, in one
sample stream, so the watermark solution (`src/bbg/wms.py`) can carry time across the excursion. Four things were open:
the RTL's PHC-read latency against the position guard (whose +5 ms was measured on the Airspy only), whether a retune
loses samples, whether the comb is usable inside an FM excursion, and whether the PPS edge rules hold on real RTL data.

## The captures [M]

| capture | time (Z) | plan, seconds at each tune and nominal gain step | raw |
|---|---|---|---|
| A | 14:20:00 | Q 30.048 MHz 4 s @ 15.7 · X 103.9 MHz 6 s @ 3.7 · Q 30.048 MHz 4 s @ 15.7 | 72.4 MB |
| B | 14:35:00 | Q 30.048 4 s @ 15.7 · X 105.5 6 s @ 12.5 · Q 30.048 4 s @ 15.7 | 72.4 MB |
| C | 14:45:00 | Q 30.048 3.5 s @ 15.7 · Q 30.112 3.5 s, no gain write · Q 30.048 3.5 s @ 15.7 · Q 30.048 3.5 s, no gain write | 74.3 MB |

All four of C's tunes are odd 32 kHz harmonics within 64 kHz of each other, so any band delay between them is far under a
nanosecond, and a step between two of its anchors reads directly as samples. "No gain write" is the deployed code path
(a tune with `gain_db` null skips `set_gain`), not something the record shows: its per-segment `gain_db` is the gain in
force, 15.7 everywhere. The lead's 1083cd0 adds a per-segment `gain_written` flag for later sessions.

Transport was clean in all three: 1,105, 1,105 and 1,133 transfers of 32,768 samples, the worker's own count matching,
no overrun, no control error, no clipping (A's peaks 0.78 and 0.93 at the anchors and 0.44 at the excursion). Each copy
was checked against the sidecar's sha256 on gt and deleted from NewHat by name. Kept: gt
`/exp/caleb/bbg0-onestream-20261220/` with `caleb_onestream_SHA256SUMS`.

## 1. Every retune loses two samples [M]

Each anchor's fine time (the comb fundamental's family, a quadratic over the segment, rms 0.4 to 1.4 ns) is extrapolated
to the middle of the gap, about 0.36 s from each side, and the two are differenced. Test 3 (the PPS interval in samples
against the comb rate's prediction) measures the same loss independently. One sample at 2.4 MS/s is 416.67 ns.

| retune | comb step | in samples | PPS (test 3) |
|---|---|---|---|
| C: Q0 → Q1, +64 kHz, no gain write | −826.1 ns | −1.983 | −1.917 |
| C: Q1 → Q2, back, with a gain write | −829.1 ns | −1.990 | −1.964 |
| C: Q2 → Q3, a call to the same frequency, no gain write | −827.5 ns | −1.986 | −2.077 |
| A: Q0 → X → Q2 (two retunes, each with a gain write) | −863.8 / −810.6 ns | −4.019 total | −4.09 total |
| B: Q0 → X → Q2 (two retunes, each with a gain write) | −847.3 / −813.0 ns | −3.985 total | −3.73 total |

So at 2.4 MS/s BBG0's stream loses two samples on every `rtlsdr_set_center_freq`, whether or not the frequency changes and
whether or not a gain write follows. The gain write adds nothing. In A and B the split between the two retunes is not
determined by those captures alone: it trades exactly against the band delay of the FM tune relative to 30.048 MHz. C
removes that, and with two samples per retune A and B close (section 3).

**It is inside the dongle.** USB delivered every transfer; the logged count against the PHC (test 2) stepped 11.8 / 21.7,
−3.4 / −2.3 and 4.5 / 2.8 / −3.1 samples at the retunes, inside its own floor of 5.5 to 6.8 samples, so it cannot see two.
**It is not the receiver's clock:** the excursion comb in A and B fits a straight line at the anchors' rate (−103.0 and
−112.9 ns/s against anchors of −96 to −133 ns/s at their ends), 20.0 and 15.5 ns rms per 50 ms block.

## 2. This is the October slip, and it is samples, not a delay [M]

On 2026-10-06 BBG1's tuner-mode epoch closure read −1,963.6 ns over two retunes at 2.048 MS/s, −981.8 ns per retune, and
NANO1 (an R820T2 dongle on MadHat) −984 to −989 ns (`2026-10-06-tuner-vs-direct-epoch-closure-bbg1.md`). Two samples at
2.048 MS/s are 976.6 ns. That page's addendum called the two-sample reading "derived, not proved" and named the test:
"repeat at a second sample rate (2.4 MS/s should give 833 ns per retune)". C is that test, at 826 to 829 ns. A fixed
delay of about 1 µs would read 2.36 samples at 2.4 MS/s. So it is a loss of two samples, now on a third dongle (BBG1 and
BBG0 are RTL-SDR Blog V3 units, NANO1 a NooElec NESDR Nano 3) at two rates.

The remainder past exactly two samples is −7.7 to +7.2 ns per capture at 2.4 MS/s, mixed in sign between captures (A
−7.7 over its two retunes; B +6.4; C +4.2 to +7.2 each), about the size of BBG0's rate wander across a 0.7 s gap (the
anchors' end rates differ by 19 to 25 ppb within one capture). October's was +5 to +12 ns past two samples at 2.048 MS/s.
Recorded with that bound, not chased.

**What I missed.** The October result was on record and continuous-observation.md states it ("every tuner retune loses
exactly 2 samples"). I designed A and B as if the RTL's retune loss were unknown, and on 2026-12-20 morning wrote
`RETUNE_QUANTA["U8_IQ"] = None` with a comment calling the RTL's loss unmeasured; bbgld_radio's one-stream note said the
same. The lead has since indexed the RTL slip in memory beside the Airspy's 8,192-sample loss, from where both
searches started, and bbgld_radio's note now cites both measurements (dba116e).

## 3. What the watermark solution did with it [M]

Main's wms (40c99ac) refused all three captures, on test 4 (the closure between anchors): −1,638.7 ns (A), −1,622.7 ns
(B), and −826.3 / −828.8 / −827.3 ns (C), against 50 ns. Test 3 passed every time: its tolerance is a quarter cell, 9.375
samples at 2.4 MS/s, so the "loss quantum unmeasured" refusal for u8 captures never fired. The captures were refused,
but by the closure rather than by name.

On `feature/wms-rtl-retune-slip` the slip is **counted, not detected**: on a u8 capture in tuner mode, each segment's
offset is two samples per retune the sidecar RECORDS before it (an explicit `retune_calls` if present, else the
one-stream call record: `call_count` 0 with no PHC read around a call is the first segment, anything else one
`set_center_freq`; the lead's review asked for the record, not the segment's position). Tests 3 and 4 then check the
count in the same capture. Direct sampling is refused by name (its "about 0" is one dongle, BBG1 at 2.048 MS/s, the
standing the two-sample slip had before today); so is any rate other than 2.048 and 2.4 MS/s, and a segment with no call
record.

**What a wrong count does** [M, simulated; selftest case 13k]. A miscount leaves whole samples in test 4's closure, 417 ns
each at 2.4 MS/s, and test 4 has two regimes. Where a mark in the gap rides the bridge (no usable comb at the excursion),
its tolerance is 50 ns and a miscount is refused: a dongle slipping 3, counted as 2, closes at 834 ns and fails, and its
marks would have been 49 to 221 ns off. Where every excursion in the gap takes fine time from its own comb, test 4 is
only the cell-integer check (a quarter cell), the same miscount passes it, and no mark moves: each segment's fine time
is its own comb's, and the cell integer tolerates a quarter cell (marks within 5.4 ns of truth in the same simulation).
Comb minus bridge cannot see an even miscount, because the excursion's error sits halfway between the anchors'. So the
closure is the only witness, and it is in the record either way.

| capture | verdict | offsets (samples) | test 3 after the count | test 4 closure |
|---|---|---|---|---|
| A | PASS | 0, 2, 4 | −0.09 samples | 28.0 ns (tol 50) |
| B | PASS | 0, 2, 4 | +0.27 samples | 44.0 ns (tol 50) |
| C | PASS | 0, 2, 4, 6 | +0.08, +0.04, −0.08 | 7.0, 4.5, 6.1 ns |

B's 44 ns is close to the 50 ns tolerance that applies when the excursion's mark rides the bridge: 7.07 s between
anchors while BBG0's rate moves about 19 ppb. Airspy captures do not pass through any of this (the count applies to
`U8_IQ` only); the regression on four kept Airspy captures is in the branch's commit message.

## 4. The other answers from the same captures [M]

- **RTL PHC-read latency.** The PPS edge sits +0.038 to +0.043 ms past the least-delayed PHC read's bound on all eight
  anchors, against +0.2 to +2.1 ms on 423 Airspy anchors (`2026-12-20-newhat-rtl-legs-pps-edges-and-the-low-rate-comb.md`
  section 3). Well inside the position guard's −1 to +5 ms.
- **The PPS edge rules on real RTL data.** BBG0's two PPS edges fold almost equal, so every anchor excused the
  half-second partner (24.8 to 26.5 dB, 0.4999980 to 0.5000021 s from the chosen edge) and the PPS won by 12.8 to
  14.2 dB over the next rival (12.1 to 13.0 dB). Anchors named the whole or the half second about equally, and test 3
  counted half seconds. The 2-bin score and the reach guard (40c99ac) ran on all eight.
- **Comb at the anchors:** 64 kHz line 29.2 to 33.0 dB, anchor fit rms 0.39 to 1.41 ns, rate +0.10 to +0.13 ppm.
  `transfer_mod_cell_ns` 2,916.67, as predicted for 32,768-sample transfers at 2.4 MS/s.
- **A retune call** (`set_center_freq` plus the gain write) took 68.4 and 68.6 ms of PHC time in A.
- **The comb inside an FM excursion.** The coherent family (+8,971 Hz at 103.9 MHz, +8,955 Hz at 105.5 MHz) had
  coherence 0.892 and 0.894, just under COH_MIN 0.9, so wms took fine time from the bridge. After the count, the
  excursion comb minus the bridge is −15.0 ns (A) and −27.3 ns (B) [D: the FM band delay against 30.048 MHz plus the
  bridge's own error], with 20 and 16 ns rms per block. So at these two tunes a comb at coherence 0.89 would have given
  fine time consistent with the bridge to under 30 ns. That supports COH_MIN 0.85 here; 0.7 is untested (no family
  between 0.5 and 0.88 appeared). COH_MIN is not changed by this branch.

## Not established

- One dongle (BBG0) at 2.4 MS/s, tuner mode, three captures within 25 minutes, librtlsdr as installed on NewHat (its
  version is not in the record). NESDR1 at 2.4 MS/s is unmeasured; its leg carries no PPS, but the comb alone measures a
  slip in a capture like C.
- Direct sampling at 2.4 MS/s, and any rate other than 2.048 and 2.4 MS/s.
- Why a `set_center_freq` costs two samples. The gain write (`rtlsdr_set_tuner_gain_mode` and `rtlsdr_set_tuner_gain`)
  costs none [M]. In upstream librtlsdr both of those also toggle the RTL2832's I2C repeater, so if NewHat's build does
  the same, the repeater write alone is not it [A: NewHat's build not read].
