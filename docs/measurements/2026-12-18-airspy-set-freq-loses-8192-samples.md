# The Airspy loses exactly 8,192 samples on some `airspy_set_freq` calls, silently; the watermark counts and locates them

*Caleb, 2026-12-18. Confidence: [M] measured, [D] derived, [A] assumed. Two receivers, two hosts, one day. No position,
bearing or address is given or needed; the watermark's own timing is published at full precision
(`../reference/site-privacy-and-rounding.md`).*

## Why it matters

A BBG clock times a broadcast signal by carrying time from an anchor tune, where the comb and PPS are resolved, to the
station's tune, through ONE continuous stream that the receiver retunes between segments. Every sample's time is its
index at the receiver's rate. A sample lost at the retune that nothing reports moves every later index: 8,192 samples
is 1.365 ms at 6 MS/s and 0.819 ms at 10 MS/s, against a target of 20 ns. The question since 12-17 (memory
`soapyairspy-silent-sample-loss`) was whether the Airspy's retune costs samples, and where in the stack. This page settles
the first and bounds the second, and records how the watermark solution (`wms`, GLOSSARY) now measures and corrects it
per capture.

## Conditions

| | MadHat, Airspy R2 | TimeHat, Airspy Mini |
|---|---|---|
| receiver | `airspy-2E596AD7`, firmware AirSpy NOS v1.0.0-rc10 (2016-09-19) | `airspy-2E9C7DD7`, firmware AirSpy MINI v1.0.0-rc10 (2016-09-19) |
| software | `src/bbg/airspy_stream.py` (stream version `2026-12-18-libairspy-direct`) through **libairspy 1.0.11 by ctypes**, no SoapySDR; one stream, `airspy_set_freq` between segments from the capture thread; 65,536-sample INT16_IQ transfers; `dropped_samples` read per transfer | same |
| rate | 10 MS/s (and 2.5 MS/s, the R2's other rate) | 6 MS/s |
| gains | LNA 5 / mixer 5 / VGA 5, AGC off, bias off | LNA 11 / mixer 8 / VGA 5, AGC off, bias off |
| PHC | i210 `001b21efd8bf` = /dev/ptp0, disciplined (adj +28,948 ppb); pins `2 0 / 2 1 / 1 0 / 0 0` before and after every run | i226 `54494d45006b` = /dev/ptp0, free-running at adj 0 during the blind cold-start run; pins `2 0 / 1 0 / 0 0 / 2 1` before and after |
| count against the PHC | every transfer's cumulative sample count paired with a PHC read taken after it (latency recorded) | same |
| RF | 03:3x–04:0xZ: Bob's short bench whip, NO watermark. From about 12:53Z: Bob's Wilkinson split carrying the injector network's comb and PPS (change notice, the lead) | the one-line V1 injector into the whip line, then a Wilkinson to the Mini (comb +30 dB, PPS slot 24–27 dB at Q) |
| plans | Q 30.048 MHz / X 162.55 MHz / Q (1.5 or 2.0 s / 1.0 s / 1.5 or 2.0 s); Q / Q / Q all 30.048 (1 s each); Q 4 s with no retune | Q 30.048 / X 207.0 / Q (2.0 / 1.0 / 2.0 s); Q / Q / Q all 30.048 (1.5 s each) |
| lock and blind rules | radiolock `airspy-2E596AD7`, run as root (ptp0 root-only) | radiolock `airspy-2E9C7DD7`, run as bob, no pins touched; outputs sealed (`chmod 000`) because the capture carries PHC times during the blind run; this page quotes sample counts, dB and ns differences only, never a PHC time |
| analysis | `airspy_stream.transport_verdict` (tests 1 and 2) on the sidecar; `wms.solve` (tests 3 and 4, comb-at-X) on the raw | same |

The four tests, as `wms` names them: **1** the transfer log's own drop count; **2** the cumulative count against the PHC
reads (a step in the delivery floor at a retune); **3** PPS edge to PPS edge in samples against the comb's rate (the exact
count of samples between two seconds); **4** closure of the comb's phase carried from one anchor to the next.

## 1. Count against the PHC: every `set_freq` on the R2 at 10 MS/s costs about 8,200 samples [M]

Six runs with the whip and no watermark (03:3x–04:0xZ). Test 2's step is the change in the delivery-floor deficit
(count minus PHC-elapsed × rate, lowest decile per segment) across each retune.

| run | rate | plan | test-2 steps (samples) | libairspy `dropped_samples` |
|---|---|---|---|---|
| r2clean1 | 10 MS/s | Q / X / Q | +8,210, +8,212 | 0 |
| r2clean2 | 10 MS/s | Q / X / Q | +8,215, +8,151 | 0 |
| r2same | 10 MS/s | Q / Q / Q, all 30.048 MHz | +8,213, +8,151 | 0 |
| r2block | 10 MS/s | Q / X / Q, callback blocked 0.4 s | +8,242, +8,156 | **3,538,944** in one transfer |
| r2low | 2.5 MS/s | Q / X / Q | −27, −3 | 0 |
| r2noretune | 10 MS/s | Q, 4 s, no retune | none | 0 |

- The step follows the **call**, not the frequency: r2same retunes to the same frequency and steps the same.
- At 2.5 MS/s there is no step (r2low); with no retune there is none (r2noretune).
- libairspy's own drop path works: blocking the callback made it report 3.5 M dropped samples (r2block). The 8,200 is not
  on that path.
- Within a segment the floor noise is 12–35 samples (sd of the lowest-decile deficits), so a step of 8,200 is 230 to 700
  sd. The first build's test-2 tolerance (32,768, half a transfer) passed r2clean1 and r2clean2; it is now
  max(1,000, 8 × the median segment floor noise). A safeguard that has never fired on the thing it exists for is not a
  safeguard (CLAUDE.md, *add a safeguard*).

Counting alone cannot say whether 8,200 samples were LOST or the delivery floor MOVED by 0.82 ms per call; the comb
decides.

## 2. The comb says LOST, and exactly 8,192 per event [M]

### 2a. R2 with the watermark feed, 10 MS/s (r2comb1, about 13:00Z)

Comb proved on both anchors (64 kHz grid +25.0 / +24.9 dB; 32 kHz 9.7; rivals under 3.7), receiver rate −0.031 /
−0.026 ppm, PPS slot 20.4 / 20.6 dB with margins 7.3 / 5.5 dB over the next slot. **Test 3: the count between the two PPS
edges is 16,405.8 samples SHORT of the comb's prediction over two retunes** (tolerance 0.5 sample at that build; a quarter
cell, 39 samples at 10 MS/s, since). Test 2 logged +12,716 and +7,684.

| quantity | value |
|---|---|
| test-3 gap | −16,405.8 samples = −2 × 8,192 − 21.8 |
| comb-at-X, 162.55 MHz, with one block assigned to EACH retune | **+15.8 ns**, coherence 1.00, sd 2.9 ns over 62 blocks |
| the same with both blocks at retune 1, or both at retune 2 | +6,716 and +6,684 ns |
| residual after the correction | 21.8 samples = the PPS edge's own scatter at 10 MS/s (slot margin 5.5 dB) |

Two blocks of 8,192 were lost, one at each retune. A block put at the wrong retune moves the excursion by 8,192 samples
= 52.43 comb cells, and the 0.43 cell shows as 6.7 µs; the right assignment closes to 16 ns [D].

### 2b. Mini on TimeHat, 6 MS/s (13:02–13:06Z), the exactness

Comb +30.3 / +30.2 dB on the 64 kHz grid, rate +3.48 to +3.52 ppm (the free-running i226 against the Mini's crystal), PPS
slot 24–27 dB with margins 3.8 to 6.7 dB.

| run | plan | test-2 steps (samples) | test 3 (samples, tolerance 23.4) | where, by comb-at-X / closure |
|---|---|---|---|---|
| mclean1 | Q / X 207 / Q | +12, +40 | −0.18 | no loss; **comb-at-X −0.0 ns**, coherence 0.99, sd 3.3 ns over 37 blocks |
| mclean2 | Q / X 207 / Q | +70, **+8,234** | **−8,188.8** | one block at retune 2: comb-at-X −2.4 ns; the rival assignment (retune 1) 5,961 ns |
| msame | Q / Q / Q, all 30.048 | **+8,209, +8,237** | **−8,192.07, −8,192.03** | one block at each retune (forced: one retune per Q pair); test-4 closure −0.1 ns |
| mblock | Q / X 207 / Q, callback blocked | +684,184, +20 | not run (test 1 fails) | libairspy reported 1,900,544 dropped |

- **The quantum is exactly 8,192 samples**: msame's two gaps read 8,192.07 and 8,192.03 against a PPS-edge scatter of a
  few hundredths of a sample at 6 dB margin. One 32 KB USB block of INT16 IQ.
- **It fires on SOME calls**: 3 of the 6 retunes in these three runs (0 of 2, 1 of 2, 2 of 2). On the R2 at 10 MS/s it
  fired on every call counted (8 of 8 in §1, 2 of 2 in §2a).
- A wrong assignment at 6 MS/s moves the excursion 8,192 samples = 87.38 cells; the 0.38 cell is 5.96 µs, mclean2's
  5,961 ns [D].
- mclean1 is also the first closure of the Hermite carry from Q across a 1 s excursion to 207 MHz against the comb there:
  0.0 ns, with the band delay D(207) − D(30.048) = −3.9 ns of 12-18 inside it (the carry is checked against the comb at X,
  so the band delay is measured, not assumed).

### 2c. The R2's other rate: no loss, and no comb (r2comb_low, 2.5 MS/s)

Test 2 steps −13 and +610 (floor noise 6); **the comb proof fails**: 64 kHz grid +4.7 / +4.9 dB against the 8 dB gate,
where the same feed gives +25 dB at 10 MS/s. The converter peak reads 0.009 against 0.058 at 10 MS/s: about 16 dB
lower. So 2.5 MS/s avoids the loss and cannot carry the watermark; **10 MS/s with the per-capture correction is the R2's
working mode** [M for this unit and feed].

## 3. Where in the stack [D], and what is bounded

- Above libairspy is excluded: the stream is read by ctypes from libairspy's callback, no SoapySDR, and the loss is below
  one transfer (65,536) while libairspy's own queue drop is whole transfers and was shown to fire (r2block, mblock).
- MEASURED: the loss is tied to the `airspy_set_freq` CALL on the same USB device while the bulk stream runs, not to the
  frequency changing (r2same, msame); it is one 32 KB block (8192.07 / 8192.03); it happens on some calls. The READING,
  not measured: a race between the control transfer and the bulk stream in the firmware or the USB stack. Which side drops
  the block is not shown; the discriminating test is in §5 (a stream paused around the retune, or a retune from another
  thread). The 12-17 SoapySDR captures (Survey's `seqcap`) lost 8,192 or 2 × 8,192 at retunes too, so it is not a property
  of the ctypes path either.
- The R2's count-step quantum is pinned only by the comb (2 × 8,192 over two retunes); its individual steps (8,151 to
  8,242) scatter by the delivery floor, see §4.
- Bound on the 12-17 "no retune shift (0 ± 5 ns)" from `calretune6`: that stream's count against the PHC showed no
  step at any of its 16 retunes, so the race did not fire there. The result stands for that stream and says nothing about
  the rate at which the race fires.

## 4. What `wms` does with it, and the trap in the count step

`wms.solve` (main since f00abb3) reads a test-3 gap within test 3's own tolerance of −k × 8,192 as a retune loss, enumerates
the assignments of the k blocks to the retunes between the Q pair, rebuilds anchors, PPS cell, second and the excursions on
the true index for each, and chooses by comb-at-X (the only discriminator: test 4 checks the TOTAL between consecutive Q,
which test 3 already fixed, so it cannot assign). The winner must close under 100 ns with every rival beyond 1 µs; a
capture whose loss cannot be located is refused, as is a gap that is not a whole number of blocks (its remainder printed,
so a device with another block size is seen). The record carries `retune_correction` {method count, samples, lost_at,
discriminator, closure_ns} per excursion, and `t_of` maps a recorded index through the located loss. Selftest: 8,192 at
retune 1, at retune 2, 2 × 8,192, a non-quantum 1,000 (refused), no comb at X with two or three Q (refused).

**Amended 2026-12-18 evening (the location score; `feature/wms-locate-on-comb`):** the winner's score was the maximum of its
comb-at-X D AND its test-4 closure, bounded at 100 ns. TimeHat's 18:45Z capture was refused with *"best assignment closes to
109 ns, next 5,931"*: the right assignment unambiguous and 9 ns over the bound. The closure term cannot choose between
assignments of one pair (test 3 fixes the pair's total, so every assignment closes the same) and only adds the bridge's gap
error as a floor; with the Mini's rate ramp inside Q0 that floor read +49 (16:20Z), +193 (16:35Z) and about +103 ns
(18:45Z, the −5,854.7 closure plus the 5,958 ns one block moves). A lost block shifts every later excursion's D by 5,958 ns
(8,192 samples modulo the cell at 6 MS/s) and leaves the in-X series smooth, so D after the candidate retune against that
spacing is the discriminator, and now the only one in the score: bound 500 ns (ten times the bridge's error, and the marks no
longer ride the bridge), every rival at least 2 µs away, the closure recorded beside each candidate and test 4 judged on the
chosen record under its own tolerance. Selftest, built because the 18:45Z raw expired: a 250 ppb stream-start rate transient
(τ 3 s) with one block lost at the first retune of a Q 1.2 / X 6 / Q 1.2 plan: D 1.0 ns against the rival's 5,964, located;
gap 1's closure 155 ns, which the old score would have refused.

**Amended 2026-12-18 night (the location's COST; main 09d9f5f):** the location enumerated the assignments of the lost blocks to
the retunes and rebuilt everything per assignment. MEASURED on TimeHat (Mini, 6 MS/s, three segments; 14 captures): 75 s with
no block lost, 195 s with one, 300 s with one at each retune, so about 110 s per lost block, 1.5 times the whole clean solve;
and the Mini loses a block at about half its retunes (8 of 14 captures), so the location was the common path. On MadHat (R2,
10 MS/s, five segments, a block at EVERY retune, so two per gap and 3 × 3 = 9 assignments) the solve took 18 min on one Pi
core; the same 21:15Z capture on one gt core, single-threaded, took 590.8 s, of which 574.6 s was ten calls of the build (57 s
each), so the 18 min was the location and nothing else (a Pi core is 2.3 to 6× slower per operation on this work, measured with
the same functions on both hosts). What the rebuild repeated for nothing: a Q's offset is FIXED across assignments (test 3 fixes
each pair's total), so its anchor and PPS cell are the same every time; the comb proof at an excursion does not depend on the
offset; and an excursion's series takes only k + 1 distinct offsets in a gap of k blocks. Those calls are now memoized inside
the solve on (segment, offset): same function, same arguments, so the record is byte-identical to the unmemoized one (checked
on four simulations and on the real 21:15Z capture). MEASURED after: TimeHat 21:20Z, one block at the second retune, 86.5 s
(was about 195); the MadHat 21:15Z raw on one gt core 590.8 → 176.9 s, located at one block per retune, both excursions timed
from their own comb. About 11 s per lost block remains, which is the excursion's own measurement at each distinct offset.

**The trap: a logged test-2 step is lost samples PLUS the change in the delivery-latency floor at that retune.** On
r2comb1 the steps were 12,716 and 7,684 for 8,192 lost at each: the floor moved +4,524 and −508 samples. A rule that
required each logged step to match the located loss could never pass the R2's only working mode, and was the first thing
written. Now: a stepped retune that lies between the first and last Q is covered by test 3, which counts every sample
between the two PPS edges and so cannot be hidden from; it is explained, its residual recorded as the floor shift and
flagged when half a quantum or more. A stepped retune OUTSIDE the Q bracket is covered by no comb test and stays fatal.
**Amended the same afternoon (main b71f762):** that rule first ran only when a loss had been LOCATED, so a step with NO loss
(test 3 passing) was still fatal; TimeHat's first RAM-spooled cycle (§6) was refused on it. Now test 1 PASS + test 3 PASS +
every stepped retune inside the Q bracket is explained the same way, with the residuals recorded against a located count of 0.

## 5. What this does NOT show

- Why the race fires on some calls and not others, and which side (firmware or host USB) drops the block. A capture
  that retunes from another thread, or that pauses the stream around the retune, was not tried.
- Whether the lost 8,192 samples are the block in flight AT the retune (so the time of the loss is the retune) or a block
  shortly after. The correction does not need to know: the count before the next anchor is what it fixes.
- Anything about other Airspy firmware; both units run v1.0.0-rc10 of 2016.
- The other loss (the lead, 2026-12-18 14:35Z): TimeHat's first production capture under bbgld (Mini, 6 MS/s, a five-segment
  Q / X / Q / X / Q plan) had libairspy report `dropped_samples` = 262,144 in ONE transfer, and the count stepped 262,164
  samples at the same retune; the 14:45Z sequence reported 2,097,152. That is libairspy's own queue-full drop path firing
  in whole transfers (4 × 65,536, 32 × 65,536): a DIFFERENT loss from the silent 8,192 (reported, whole transfers), caught
  by test 1. **Condition named (the lead, read back on gt's clock, 14:5xZ): the raw was going to the SD CARD**, because the RAM-spool cap (1024 MB)
  was below the sequence's 1.03 GB and three sequences wrote at 2.8 MB/s (`../design/sd-write-budget.md`: 0.2 MB/s is the
  card's budget); a queue-full under an SD write stall, three sequences 14:35, 14:40 and 14:45Z. Cap raised to 2048 MB and bbgld restarted at about 14:51Z; the first RAM-spooled cycle is 14:55Z and the drops stopped. The wms
  verdicts on those captures were pending when this was written; the 14:35Z raw expired before an arm reached it (no verdict).

## 6. The first production cycles, both producers (2026-12-18 14:55–15:45Z)

The arms run `wms.solve` on every capture bbgld spools; these are the first cycles under bbgld, with the Mini on TimeHat
(6 MS/s, Q 30.048 5 s / X-fm 105.5 13 s / Q 5 s / X-rf12 207 5 s / Q 5 s) and the R2 on MadHat (10 MS/s, the same plan, item
`coldstart`, from 15:04Z on Bob's go). Sidecars are on each host's card under `/var/lib/bbgld/spool/20261218/`; raws expire
from RAM after 280 s. Steps below are test 2's count-against-PHC steps at the four retunes, in samples (tolerance 1,000).
The R2 rows are the lead's readings of the sidecars; the TimeHat 14:55Z sidecar I read myself.

| cycle | unit | test 1 | steps Q→X-fm / X-fm→Q / Q→X-rf12 / X-rf12→Q | read |
|---|---|---|---|---|
| 14:55Z (26032b7a) | Mini | PASS, 0 dropped, 3,176 transfers | +3,519 / +242 / +120 / +91 | **no loss** (test 3 passed to 23 samples across the stepped retune): a 3.5 k delivery-floor shift at the first retune. Refused by the old gate (§4 amendment), would PASS under b71f762 [M] |
| 15:04Z (150442) | R2 | FAIL: 131,072 reported dropped in 2 transfers | 8,251 / 8,213 / 9,866 / 137,582 | one block per retune plus floor; the fourth carries the two whole-transfer drops plus 6,510 (0.79 block, not a quantum). bbgld had restarted 40 s before and the NANO1 worker was in a reopen loop: the restart window, not separated |
| 15:10Z (151000) | R2 | PASS, 0 dropped | 8,237 / 8,172 / 8,165 / 12,563 | one block per retune with the host quiet: **the R2 under bbgld loses a block on every `set_freq`**, as §1; the last retune's floor moved 4,371, the largest yet (5 s segments, the lowest-decile floor sees more of the USB schedule) |
| 15:25Z (f8226b87) | Mini | PASS | 11,713 / −227 / 624 / 91 | one block plus the same 3.5 k floor shift at the first retune; refused on **test 4 closure 62.1 ns** (below) |
| 16:00Z (card keep) | Mini | FAIL: 1,441,792 dropped in 1 transfer, INSIDE Q3 | 8,473 / 8,353 / 96 / 8,490 | the keep-to-card cycle (SD stall): three blocks lost at retunes 0, 1, 3 (test 3 −16,388.0 and −8,202.6) and the drop wrecks Q3's anchor (fit rms 507 ns, rate 1,074 ppb off), so the location could not close (1,071 ns) and closure read −6,484 ns; refused on test 1 and on those without NAMING the anchor: anchor gate added (fit rms > 50 ns refuses by name) [M] |
| 16:20Z (RAM copy) | Mini | PASS, 0 dropped | 178 / 335 / 34 / 178 | clean; wms PASS, closure +26.5 ns; the closure look above [M] |
| 16:25Z, 16:30Z | Mini | PASS | 3,565 / 166 / 178 / 85; 77 / 3,159 / 580 / 144 | PASSED under e532be4 (streamed wms), marks produced; the 3.5 k floor shift at retune 0 then at retune 1 (the lead) |
| 16:35Z (48b9e085) | Mini | PASS | 3,523 / 264 / 113 / 106 | refused on **test 4 closure −55.6 ns**; its record (the first written) read above |
| 15:35Z (36da1c6b) | Mini | PASS | 136 / 285 / 31 / 8,290 | one block at the LAST retune only (X-rf12→Q3), no floor shift at the first; refused on **test 4 closure 75.8 ns**, the HD arm alone |

**The 3,519-sample floor shift at Q→X-fm recurs on the Mini** (14:55Z, 15:25Z): same retune, same size to 2 samples, with
no loss on one and a loss on the other; absent at 15:35Z (136). A floor shift that repeats to 2 samples is not jitter; it
is the delivery latency settling to a different level after the first retune of the sequence (the stream starts at Q
30.048 MHz), on some cycles. Not explained. The block losses on the Mini land at different retunes on different cycles
(the first at 15:25Z, the last at 15:35Z, three of six in the morning's runs), as §2b found.

**Three defects in the solution that the bench captures could not show, found by these cycles [M]:**

1. *A gate with no path for the no-loss step* (14:55Z): fixed in b71f762, §4.
2. *Memory.* `wms.solve` materialised each segment as complex128 (16 bytes a sample, 28 at peak through the conversion):
   X-fm at 10 MS/s is 2.1 GB, and two arms solve the same capture at once. MadHat (8 GB): two minutes after its two arms
   began on the first 1.3 GB capture, the kernel's oom-killer took bbgad_hdradio at 15:11:16Z (anon-rss 2.86 GB; bbgad_atsc3
   had read 4.7 GB RSS with 1.4 GB in /dev/shm), bbgld's last health line was 15:15:51Z, the journal ends 15:16:07Z, and the
   BCM2835 hardware watchdog reset the host at 15:21:49Z (5 min timeout; nobody rebooted it), LOCKED again 15:24:25Z (the
   lead, from the kernel log). TimeHat's kernel killed bbgad_hdradio at 15:30:58Z (anon-rss 2.80 GB, the other arm at 2.1 GB).
   Fix: every analysis streams blocks from the capture file through a `pread` source (proof slices, a 2^21-sample rate FFT,
   one fold window, one 120,000-sample fine-time block, chunked PPS power, 64-sample edge windows). MEASURED on one simulated
   10 MS/s capture (Q 2 s / X 13 s / Q 2 s, 680 MB): peak RSS 367 MB streamed against 5,814 MB for the old code on the same
   file, every number identical (PPS edge samples to 0.01, comb-at-X to 0.01 ns; the rate differs 0.9 ppb from the shorter
   FFT); after trimming the FFT temporaries, 199 MB on the production plan (Q 5 / X 13 / Q 5). The selftest now solves
   that plan in a child process and asserts the peak (VmHWM, not `ru_maxrss`: an exec'd child's `ru_maxrss` carries the
   forking parent's high-water mark, 8,739 MB from the simulation in both). The arms' own decode paths were the larger
   half: Survey measured `channelize()` of a 13 s block at 10 MS/s peaking at 6.69 GB and `analyse_channel()` at 2.64 GB on
   gt, so the OOMs were decode plus solve together; her branch streams both to 1.0 and 0.8 GB behind a MemAvailable gate
   (`fix/arm-memory-streaming`).
3. *A one-sided closure test.* Test 4 as written runs once for three Q, extrapolating Q2's fitted end phase and end RATE
   linearly across the 5 s X-rf12 excursion to Q3's start, and never tests the Q0→Q2 gap across the 13 s X-fm. 62 and 76 ns
   over 5 s is 12 to 15 ppb between Q2's end rate and the gap's mean rate: the Mini's clock moving between tunes (a retune
   changes the tuner's dissipation) or the quadratic's endpoint derivative; the morning's Mini captures, with 0.8 to 2 s
   excursions, closed to 0.1 ns, so the 50 ns tolerance had never met a 5 s excursion. Not a wrong block assignment (5.96 µs),
   not a loss (test 3 fails at 23 samples; 62 ns is 0.37 sample), not a residual of the count (the count moves by whole
   blocks). The consequence is in the marks: inside an X their time rides the bridge, so across the 13 s X-fm it is
   uncertain by of order 100 ns with no test on that gap. The watermark is present during X; the fix is fine time from the
   X's own comb edges, the bridge for the cell integer only, closure on every pair by both end rates. Proposed, awaiting
   Bob's decision.

   **MEASURED on a clean capture (16:20Z, a RAM copy by the lead's hand, no drops, steps 178 / 335 / 34 / 178; wms PASS,
   closure as written +26.5 ns) and on the 16:35Z refusal record (−55.6 ns) [M].** Anchors: fit rms 3.6 / 0.5 / 1.7 ns
   (16:20Z) and 4.2 / 2.0 / 1.6 (16:35Z), coherence 0.998. **The Mini's rate ramps inside the first anchor on every
   capture**: Q0 −3479 → −3535 ppb start to end at 16:20Z, −3477 → −3527 at 16:35Z (and −3468 → −3526 at 16:00Z), while Q2
   and Q3 hold within 5 to 27 ppb; by Q2 the rate is back up 41 ppb. A stream-start transient of the receiver's clock.
   Closure three ways: gap 1 (14.1 s, X-fm, never tested as written) one-sided from Q0's end rate **+338.5 / +352.9 ns**,
   from Q2's start rate −241.3 / +32.5, trapezoid +48.6 / +192.7; gap 2 (6.1 s, X-rf12) +26.5 / −55.6 one-sided, −0.3 /
   −25.2 from the other end, +13.1 / −40.4 trapezoid. So test 4 would refuse every capture if it ran on the first gap, and
   no rule from the anchors' end rates predicts the gap to better than tens of ns: the rate does not move linearly.
   Comb-at-X against the bridge, per 20 ms block: **at 207 MHz flat, sd 3.4 and 4.1 ns** (237 blocks, coherence 0.989) at a
   constant **−13.8 and −25.9 ns** on the two captures, same gains (14/8/5), 15 min apart; at 105.5 MHz sd 17.5 and 12.2 ns
   with a bow (+9 → +27 → −19 ns by tenths of the 13 s excursion at 16:20Z), median +10.4 and −5.6. The comb at X measures
   the bridge's error directly: tens of ns across 13 s, a few ns across 5 s, plus a constant per tune that moved 12 ns in
   15 min and is not the morning's band delay (−3.9 ± 1.0 ns at 207, §1 of the band-delay page, other gains). `wms` records
   `band_delay` = 0.0 when comb-at-X is present (the D is a check, not applied), so every 207 mark today carries about −14 to
   −26 ns and every 105.5 mark the bow. Data: `/exp/caleb/timehat-keep-20261218T1620/` on gt (raw and sidecar),
   `/exp/caleb/timehat-refusals-20261218/` (the record); look script `closure_look.py` with them.

## Lessons

- **A count against a clock finds a candidate; only a second, independent count proves it.** Test 2 said "about 8,200
  per call, cumulative"; the alternative (the floor moving) was open until the PPS-against-comb count closed it. The
  same shape as the comb-grid test: a transport check and a physics check that agree are two witnesses.
- **The number that pins a quantum is the one with the smallest noise, not the one measured most often.** Eight R2
  steps of 8,151 to 8,242 did not pin it; two Mini gaps of 8,192.07 and 8,192.03 did.
- **A tolerance that never fired was not a tolerance** (test 2 at 32,768), and **a check that could never pass the real
  instrument was not a check** (the per-step rule in §4). Both were written in good faith on the same day; both were caught
  by running the thing on the hardware it exists for.
- **An earlier null is a bound on where it was looked for.** "No retune shift" held for the stream it was measured on
  and was read as a property of the receiver; the race simply had not fired there.
- **The production path is the test the bench cannot run** (§6). Three defects in the solution survived a green selftest,
  four real captures and a review, and the first hour under bbgld found all three: each lived in a condition the bench
  captures never had (a step without a loss, two arms on one 13 s excursion, a 5 s excursion). A selftest asserts what its
  author thought to vary; the daemon varies everything else.

## Archive

MadHat runs: `~/bbg-archive/madhat-r2-transport-20261218/` (sidecars, wms records, README with the six-run table;
raws deleted after analysis). TimeHat runs: sidecars and wms records sealed at
`/home/bob/sealed-airspy-caleb-20261218T1307Z` on TimeHat until the cold start is scored; the four raws (480 MB in
/dev/shm) deleted 2026-12-18 ~14:00Z on Bob's instruction. Registry rows: `tools/radios.json`, both Airspys. Memory:
`soapyairspy-silent-sample-loss`.
