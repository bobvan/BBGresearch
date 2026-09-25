# The comb's total power desenses the front end by 15 dB — but not the epoch (2026-09-12)

**Conditions.** X310 WBX-120 at VHF, comb running, gain swept 6 → 31.5 dB. Graduated from memory
2026-09-25.

## It is the comb's TOTAL power, not any single line

Comb-line SNR against WBX gain:

| gain | 6 dB | 12 | 18 | **24** | 28 | **31.5** |
|---|---|---|---|---|---|---|
| line SNR | 38.2 dB | 38.9 | 39.7 | **40.3** | 40.1 | **32.9** |

A **7.4 dB collapse past the knee at 24 dB gain**, with the **ADC at only 2 % of full scale** — so this
is **analogue compression in the WBX**, not converter clipping. The distinction matters because an
ADC-headroom check passes cleanly through it.

## 15 dB of desense on a real signal 3 MHz away

A genuine signal at **118.225 MHz**, 3 MHz from the tune, read **25.3 dB comb-off against 10.4 dB
comb-on** at 31.5 dB gain — **≈15 dB of desense.**

## But it does not reach the comb epoch, and the test that shows it had to be interleaved

A **paired, interleaved** test of comb epoch jitter at 12 versus 28 dB gain gave **+0.82 ± 0.75 ns —
not significant.** The structure is why: pairs 0–2 were good at *both* gains (~1 ns), pairs 3–5 poor at
*both* (2–6 ns). **The variation is temporal and common-mode — the PHC servo, not the gain.**

A non-interleaved sweep run first *did* suggest a gain effect, and it was confounded. Same trap as the
frequency blocks: without interleaving, anything that drifts during the sweep is attributed to the swept
variable.

**Why the asymmetry:** comb-derived quantities average many lines and survive compression; a weak
broadcast signal being measured *alongside* the comb does not.

## How to apply

Keep the WBX **at or below ~24 dB with the comb running**, and expect any weak-signal measurement made
with the comb on to be **optimistic by up to ~15 dB**. This is the VHF counterpart of the earlier dongle
finding; the comb pad is the lever, and **it needs re-checking per band** — the comb's harmonic amplitude
falls with frequency while the front-end gain does not.
