# Comb processing gain: +3 dB per doubling to ~0.9 s, lost by 7 s (2026-09-17)

**Conditions.** RTL-SDR BBG0 at 521 MHz. **One 7 s capture**, then FFTs of increasing length taken from
the *same samples*, so integration time is the only variable. Graduated from memory 2026-09-25.

| T | line-over-floor | step |
|---|---|---|
| 0.109 s | 20.93 dB | — |
| 0.218 s | 24.13 | +3.20 |
| 0.437 s | 26.99 | +2.86 |
| 0.874 s | 30.07 | +3.08 |
| 1.748 s | 30.71 | +0.64 |
| 3.495 s | 33.87 | +3.16 |
| 6.991 s | 29.12 | **−4.75** |

**Textbook +3 dB per doubling out to ~0.9 s**, ragged beyond ~1.7 s, and **lost by 7 s** — the dongle's
free-running LO drifts and the line smears across bins. Standard captures use 0.437 s, so **~3 dB is
free by doubling**; beyond that the LO drift must be removed first.

## Why the comb can sit under the noise

Processing gain is analysis bandwidth over bin width: **2.4 MHz / 2.29 Hz = 60.2 dB.** A line 60 dB below
the in-band noise *power* still arrives at 0 dB SNR in its own bin. A further **10·log₁₀(75) = 18.8 dB**
is available from combining the ~75 lines coherently (the fringe-search / folding route) — the on/mid
discriminant deliberately does **not** use that, since its median across lines is a precision improvement
rather than a detection gain.

**The budget is set by the pedestal, not the lines.** The comb raises a broadband floor 19–25 dB below
its own lines, and that is what desenses other signals.

## The phase CRLB, and the sign of a bias that was got wrong once

For per-bin SNR *S*: `σ_φ = 1/√(2S)` rad and `σ_t = σ_φ/(2πf)`. At 521 MHz with S = 45 dB that is 1.2 ps
— **but S here is peak-over-MEDIAN, and the median of a χ²₂ power distribution is `ln2 × mean`, i.e.
1.59 dB BELOW the mean.** So peak-over-median **overstates** S, which **understates** σ_t.

**Corrected: σ_t = 1.46 ps, 65.7 dB below the 2.8 ns bench floor** — not 67.3 dB, and **not** "erring in
the safe direction": it errs the other way. Derivation independently confirmed by the lead. **Do not
quote the uncorrected form in a paper.**

## Terminology

"**Discriminant**" here means on-grid median minus mid-grid median, in dB. It is a **contrast between two
medians**, not the SNR of a single line, and it is capped by the pedestal.
