# MadHat's PHC was unreferenced from 16:32:29Z: ts2phc timestamped 32 kHz comb edges on SDP2 and thrashed ±100 ppm for six hours, reporting `s2` throughout

**Date** 2026-10-04 · **host** MadHat (i210, ts2phc 4.x from SDP2 EXTTS ch0, `pulsewidth 5020000`, `extts_polarity both`) ·
**found** 22:3xZ by Caleb reading the journal beside an unrelated tinySA measurement; **held** 22:43:19Z on Bob's go ·
**status: MEASURED (journal), cause INFERRED, fix PENDING.** Credit: Survey (the 62,521 ns = two 32 kHz periods reading, and the
run11 adj log that bounds the clean period); the lead (the servo-locks-one-comb-edge reading of the "+20 ns" line, and the
sequence/hold decision as PHC owner).

## What the journal shows

- Two days of `offset` lines: **79,346 of 247,869 beyond 1 µs, the first at 2026-10-04T16:32:29Z, none before.** Until
  16:32:28Z the servo sat at −6 … −12 ns, `freq −27,7xx` (applied adj +27.7 ppm). At 16:32:29Z a second line appears at
  **+125,021 ns**, then every second carries **three** lines: one near +16 … +23 ns, one at **+62.5 µs**, one at **+93.8 µs**
  (or a large negative value as the servo overshoots). 3,488 of ~4,300 bad offsets in the last 30 min sit **exactly on the
  31.25 µs grid** — the 32 kHz PEROUT period — at 2, 3 and 4 periods.
- `freq` swung **−272,799 … +9,994 ppb** over the day, i.e. ±140 ppm, within each second. State stayed `s2`.
- One ts2phc process the whole time; the two interleaved log formats are duplicate `use_syslog 1` + stdout logging.
- **PHC − CLOCK_REALTIME at the hold: +37.000396 s** — the thrash dragged phase 396 µs; it did not step.

## Reading

ts2phc's EXTTS on SDP2 was receiving the **comb's own edges** (phase-locked to the PPS, so at integer comb periods after it).
Whether the true PPS was still present is **not decidable from the journal**: the lead's point stands that a servo fed only comb
edges locks one of them to the second boundary and reports ~0 ns for it — so the "+20 ns" line is not evidence of a PPS. Either
way the PHC had **no valid external reference from 16:32:29Z**, and its SDP0 PPS and SDP1 comb were dragged ±100 µs / ±140 ppm
every second: `phc-internal-pps-is-circular`, realised in hardware. The driver's pin dump read `2 0 / 2 1 / 1 0 / 0 0`
throughout — sysfs cannot see this.

**Cause, inferred:** 16:32Z (11:32 CDT) is the minute Bob disconnected the **X20P and the TICC/Arduino** from MadHat
(USB change notice of that hour). An unplug that *adds* edges to an input fits an **unpowered TICC whose probe leads were left
on the SDP header**: a dead input stage conducts between its channels, so SDP1's 3.3 V comb reaches the SDP2 line through it.
Alternatives not excluded: a tee/ground disturbed on the SDP2 PPS feed. Header inspection pending (Bob).

## What is void, what is clean

- **Void:** every MadHat PHC-referenced timing quantity 16:32:29Z → restore: the SDP0 PPS phase, the comb epoch, any
  comb-frequency fit. Today's NANO1 watermark/leg-swap/PPS-gate results were all **before** 16:32Z and stand. The A2 tinySA
  ladder (22:4xZ) stands for **levels** (±140 ppm of 1–30 MHz is ≤ 4 kHz, inside a 3 kHz-RBW line's capture window) and is
  void for sideband structure — the fine scans taken under the thrash showed smeared, non-repeating peaks.
- **Clean:** Survey's run11 (MadHat captures 01:42–12:00Z; her adj log 27.40–27.95 ppm, sd 0.14, no excursion); the X310
  (references the GNSSDO+ 10 MHz/PPS directly, not the PHC); NewHat entirely.

## The hold (22:43:19Z, Bob's decision, executed by Caleb)

`systemctl stop ts2phc`; `phc_ctl /dev/ptp0 freq 27892` (read back **27,891.998 ppb**, the last known-good applied adj from
Survey's 12:00Z sample); no step, no PEROUT re-arm, epoch unchanged. **MadHat's PHC is free-running at a held adj until the
SDP2 PPS feed is verified clean and ts2phc restarted** — the restart's acceptance test: ≥ 60 s of one edge per second at ±20 ns
with no 31.25 µs multiples, PHC − REALTIME at +37 s, then RULE 1 from the RF on NANO1 (comb grid and PPS parity). Bob's
question — *isn't a held PHC the better reference for these measurements?* — is right for spectral work: f_m is a function of
adj, so a constant adj gives a fixed ladder and lines that stand still, which even a healthy servo (±50 ppb wander) does not.

## What the hold made measurable at once (A2, PEROUT via 43.3 dB into the tinySA, 200 Hz RBW)

At adj = +27,892 ppb the formula gives **f_m = 32 kHz · frac(3906.25 / 1.000027892) = 4,514 Hz** (edge convention: 4,513 —
the two agree at an 8 ns tick and would give 2.26 vs 34.3 kHz at 16 ns). Measured: **+4,500 Hz at n = 625 (−14.5 dBc) and at
n = 939 (−9.0 dBc)**, one 100 Hz bin from prediction, growing with n as a first-order PM sideband. Third analyzer, known adj,
8 ns tick confirmed independently of the dongles and the X310. Unidentified: peaks at +5.9 / +17.1 kHz on n = 313 and a pair
near −1.25 kHz on n = 625 (saved spectra `~/combprove/e1b-a2-held-line-n*.npy`).

## Restore and the SDP2 feed as found (~23:15Z)

Bob restored the watermark (SDP1 via 10 + 3, SDP0 via 3 dB, no cap at FoB0, combined, terminated injection → NANO1) and
re-plugged the X20P. **RF proof from NANO1 with nothing re-armed** (`combprove`, pins read `2 0 / 2 1` before and after): comb
on/mid +30.3 dB at 100 MHz, +39.5 at 162.55; declared spacing wins its rivals; PPS parity +23.7 dB at 162.55 (−3.0 at 100, as
in the earlier record). **SDP2 read directly (`sdpin`, 12 s, servo stopped): 35 events, not 24** — each second an edge at
.999263, a **stray edge +143 µs later**, and the falling edge at **+5.000 ms**. The stray is not on the comb grid (4.6 periods),
so it is not the TICC coupling. **Bob (23:25Z): SDP2 is still the tee off the GNSSDO+ PPS, nothing else on it, unchanged** — so
the stray edge is a second threshold crossing ON the GNSSDO+ line: a disturbance on the pulse itself, or a ground disturbance
that arrived with the X20P's USB re-plug. **Discriminator run 23:35Z (X20P unplugged, 0 u-blox on USB): 34 events in 12 s, stray edge still present and MOVED — +143 µs at
23:15Z, +196 µs at 23:35Z** (≈ 70 ppb drift). A drifting stray is a second pulse from a slowly drifting clock, and the one such
source on that header is the **PHC's own SDP0 PPS**, free-running on the held adj. So the mechanism is the same crosstalk that put
comb edges on SDP2 at 16:32Z — SDP0/SDP1 outputs into the SDP2 input — and the one header change at 16:32Z was the TICC going
unpowered with its probe leads attached (an unpowered input stage conducts between channels). The PPS leg is 10 dB hotter than
the comb leg, hence PPS leaks over the EXTTS threshold now while the comb no longer does. X20P cleared. Bob removed the TICC's leg from the SDP0 tee (23:45Z; SDP0 now goes only to the X20P EXTINT and the 3 dB watermark leg):
**still 35 events, stray at +172 µs** — not monotonic (143 → 196 → 172), so not a steady-drift clock. Arithmetic then excludes
BOTH PHC outputs: the GNSSDO edge sits at .999703 in PHC time, so SDP0's PPS (fires at the PHC second) would appear +297 µs after
it, not +172; and .999875 is not on the comb's 15.625 µs edge grid (63.99 periods). **The stray is on the GNSSDO+ PPS line
itself**, wandering 140–200 µs after the rising edge, absent before 16:32Z. Bob then removed the SDP0 → 3 dB watermark leg too (23:50Z; SDP0 → X20P EXTINT only): **still 35 events, stray at +166 µs**.
SDP0's wiring is fully excluded, as the arithmetic said. The stray is on the **GNSSDO+ PPS line or the i210's SDP2 input**,
wandering 140–200 µs after the rising edge, since 16:32Z. Not resolvable from the host; tomorrow: (1) GNSSDO+ front-panel
lock status; (2) GNSSDO+ PPS straight into SDP2 with the tee removed — stray gone → tee/X310 leg, stray stays → GNSSDO+ output or
i210 input, then the powered TICC as the probe; (3) `ts2phc.pulsewidth 5000000`; (4) restart and acceptance test. PHC stays
held meanwhile. At 23:50Z NANO1's watermark carried the comb only (SDP0 leg off). **Superseded 01:55Z (Survey, measured lsusb/eeprom; wiring per Bob):** NANO1 is off MadHat, BBG3 is the only RTL-SDR, the UHF TV antenna is on the watermark divider with 13 dB on SDP1 and the 3 dB SDP0 leg back in; Survey's BBG3 first light carries the RF proof. PHC still held, ts2phc still stopped. And the pulse is **5.000 ms wide where `ts2phc.conf` declares 5,020,000 ns**: the
`ts2phc-pulsewidth-midpoint` trap, present before today. **ts2phc stays stopped; PHC stays held.** Tomorrow's fix: one PPS
source on SDP2, `ts2phc.pulsewidth 5000000`, then the acceptance test. Side effect to know: `sdpin` releases its EXTTS request
on exit, so the pin dump now reads SDP2 `0 0`; the ts2phc restart re-requests it.

## Superseded plan (2026-10-05, Bob via the lead)

**A PPS IN is for COMPARISON to other clocks, never for steering the PHC.** MadHat's PHC will be steered by bbgld from its own
X20P over EXTINT/TIM-TM2 (SDP0 PPS out → X20P EXTINT, wired), as NewHat is; **ts2phc on SDP2 retires and is NOT restarted.** So
the 5.000 vs 5.020 ms pulsewidth stops mattering, and the SDP2 stray edge becomes a defect of the comparison arm, not a
prerequisite for discipline. It is still worth chasing because the same GNSSDO+ PPS reaches the **X310** through the tee — if
the stray is on the GNSSDO+ output, X310 `set_time_next_pps` work is exposed. Next test: tee removed, bare GNSSDO+ output read
with `sdpin` (EXTTS only, no servo). The PHC stays held at +27,892 ppb until `bbgld --steer` takes it (needs the X20P on USB).

## Hold ended (2026-10-05, the lead's verified notice)

**15:45:44Z** bbgld fine-stepped the PHC from the X20P's TIM-TM2 by **+11,139,745 ns** (the held PHC had drifted 11.14 ms ahead in
~17 h at +27,892 ppb — i.e. the held adj was ~+0.18 ppm off GNSS on average, the XO's tempco over a day and a night);
post-step PHC − REALTIME 36.999968 s. **15:46:06Z** `establish(32000, 1)`, step first then arm: **MadHat's comb epoch is the
15:46:06Z arming**; nothing before it (and nothing in 10-04 16:32Z → 10-05 15:46Z) is comparable to anything after. bbgld owns
the PHC from EXTINT (kp 0.704, ki 0.256), ts2phc DISABLED; converged within a minute to ±15 ns innovation, adj
+27,885 … +27,935 ppb. RF proof on BBG3 after the re-arm: the lead's, pending.

## The SDP2 stray edge is gone (2026-10-05 19:10Z, the lead's verified notice)

SDP2 is now EXTTS ch0 held continuously by `bbgad@extts` as a COMPARISON arm (never steering). Its health count in the first
minutes: 60 PPS, 60 falling edges, **zero stray edges** — the +143…+196 µs stray of 10-04 23:15–23:50Z is gone. What cleared it is
not established; the day's re-cabling (X20P re-plugged, TICC off, SDP0 tee legs removed) is the obvious suspect. The arm flags any
return red with a timestamp. Reference-vs-reference: GNSSDO+ PPS sits −54 ns (sd 0.5 ns) against the X20P-steered PHC, cables,
tee and receivers included.

## Lessons

1. **Six hours to notice, and only by accident.** A continuous RF watermark proof (the proposed `bbgad@watermark` observer)
   would have raised this at 16:33Z. The lead's framing: this is now the strongest single argument for building it first.
2. **`s2` is not health.** `ts2phc-silent-failure` already lists five quiet deaths; add a sixth: a *loud* failure that reports
   lock — three samples a second, two of them 60–90 µs off, state `s2`. Health is the offset *distribution*, not the state.
3. **An unplug is a wiring change** (`wiring-history-is-the-suspect`): the USB change notice of 16:32Z was sent and acked, and
   nobody asked what the departing instruments' *other* leads were connected to.
