# MadHat ch19's +0.9 µs after watermark-proof is not a tuner group-delay change (2026-10-09)

⚠ **RESOLVED the same day (lead): there was no ch19 effect at all.** It was an ALIAS in the offline analysis. ch19's folded phase y (mod 15,625 ns) was turned into a drift rate from 240 s session pairs, so the rate is only known modulo 15,625 / 240 = **65.1 ns/s**. ch19's true drift (+92.76 ns/s, matching its in-session station_rate_ppb of −92.3, opposite sign by convention) lies outside the unaliased ±32.5 ns/s range, and the refit took the wrong alias (+27.65). A session starting 14 s late then carries 65.1 × 14 = **911 ns**. With the right alias, delayed minus normal is **−14 ns** (sd 120); ch24 +13, ch33 +23. Production was never affected. The mechanism proposed below (start offset × rate error) had the right form; the "rate error" was in the analysis, not the station. The comb result on this page stands as the independent check that nothing in the receiver moved.

**Caleb, from the lead's kept PN511 sessions** (MadHat, NANO1 on the TV antenna via the window feedthrough since 10-08 22:21Z,
gain 37.2, 2.048 MS/s). **Confidence: measured** (comb result); the mechanism proposed at the end is a hypothesis.

**The effect (lead, 10-09):** pn511 sessions that start ~15 s late because they follow the watermark-proof item (3 per hour)
read ch19 ≈ −0.9 µs against the other sessions; ch24/ch33 do not move, NewHat (no watermark item) shows nothing. The session
**closure** is the same for both kinds to 10 ns (−3920 vs −3910 ns median), so it is not a sample-accounting slip.

**The test:** the 32 kHz comb passes NANO1's tuner with the broadcast signal, so within a tuned segment the phase of its 64 kHz
lines against RF frequency gives comb position + tuner group delay (mod 15.625 µs). The **difference between two segments of
one session** cancels the comb position up to terms that are the same in every session. If ch19's tuner delay grew ~0.9 µs after
the watermark item, ch24 − ch19 would differ by ~0.9 µs between the two kinds of session. Tool: `tools/combdelay.py`
(grid by a median over rival offsets; complex amplitude per line at its fitted frequency; delay by phase-coherence maximisation).
23–25 comb lines per UHF segment, coherence 0.6–1.0.

| ch24 − ch19 comb delay | sessions | median | mean | sd |
|---|---|---|---|---|
| following watermark-proof | 11 | ≈ −2400 ns | ≈ −2370 | ≈ 380 |
| normal | 13 | −2673 | −2559 | 494 |

They agree within ~190 ns, about one standard error; a 0.9 µs tuner effect would have put the normal sessions near −1480 ns.
**So ch19's tuner group delay does not depend on what the radio did before the session, and a per-segment comb correction would
not remove the shift.** Every comb-based quantity in the session (closure, the comb's group delay) is the same for both kinds;
only the PN511 ch19 arrival differs, so the cause lies in the PN511 arithmetic.

**Hypothesis (not yet tested):** the delayed sessions start ~15 s later; if ch19's arrival is placed on a field grid anchored to
session time and its period is ~60 ppb off the station's real field rate, 15 s × 60 ppb = 0.90 µs, and only an off-rate station
shows it. Checks proposed to the lead: ch19's station rate against nominal; scaling of the offset with each session's actual start
delay; which time the fold's grid is anchored to.

**Method note, from the retention side:** the standing pn511 keep was 1-in-30 slots (2 h), a multiple of watermark-proof's 20 min,
so every routinely kept session was a delayed one and normal sessions were never kept, which hid this comparison until a temporary
keep. Changed to 1-in-31 on both hosts (lead, 10-09), coprime with the watermark period (CLAUDE.md's coprime-periods row).
