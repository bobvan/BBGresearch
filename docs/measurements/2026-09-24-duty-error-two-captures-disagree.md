# The comb duty error differs between two captures, and nothing we've named explains it

**2026-09-24 · direct even/odd parity (no fit), on retained raw · Confidence: measured, OPEN**

Two direct parity measurements of the i210 PEROUT duty error `e`, via
`even/odd = |tan(π·n·e)|`, disagree by a factor of ~17 and the disagreement is not yet
explained.

| capture | receiver | even−odd | even−mid | implied `e` (n≈312) |
|---|---|---|---|---|
| `combcurve.npy` (Caleb) | (provenance TBD) | −12.5 dB | 36–51 dB | **238 ppm** |
| `combcap.npy` (lead, BasicRX, 12.5 MS/s, 2026-09-22) | X310 BasicRX | **−36.9 dB** | +26.8 dB | **~14 ppm** |

Both are direct parity — no fit has to converge — so neither is a fit artefact. On the
BasicRX capture the even harmonics are **present** (26.8 dB above the empty mid-grid
control) but **37 dB below the odds**; on Caleb's they are only 12.5 dB below.

## What is ruled out

- **Not the servo.** `d(duty)/d(adj) = 0.5002`, so moving `e` from 14 to 238 ppm needs
  Δadj = **448 ppm**. The servo trims tens of ppb. It cannot bridge this.
- **Not BasicRX aliasing making my evens spuriously weak.** The BasicRX is unfiltered at
  200 MS/s and `200e6/32000 = 6250` exactly, so every absolute comb harmonic aliases onto
  the output grid — an output bin sums many harmonics of *mixed* parity, which washes the
  even/odd distinction *toward equal* (evens look stronger). Aliasing therefore cannot make
  evens look 37 dB weaker; if anything the true suppression on the BasicRX is deeper.
- **Not a broken fit on my side** (Caleb's hypothesis about the 64 kHz reading). The parity
  confirms the evens really are 37 dB down on the BasicRX, so "strong lines 64 kHz apart"
  was the correct read. The 9737 Hz residual from the 32 kHz *fit* was indeed a broken fit
  — but broken *because* the evens are absent, which is consistent, not contradictory.

## What remains

Two internally-consistent captures describe different PEROUT duty states, and the servo
cannot be the difference. The pivotal unknown is **`combcurve.npy`'s provenance** —
receiver, rate, date, and especially the PEROUT frequency and `adj` at capture. Candidates
that survive: a different comb frequency (changes the tick-count/period ratio and hence
`e`), a different `--align`/start configuration, or a genuine change in PEROUT hardware
state between the two dates.

**The discriminating measurement is parity on a capture that is neither BasicRX (aliasing)
nor of unknown provenance:** a dongle or RSPduo capture at a known `adj`, at HF, with raw
retained. The BBG2 validation run (2026-09-23, 9.984 MHz) may qualify if it kept raw.

## The conclusion that holds regardless

**`e` is measurable per capture by parity and must not be inferred globally.** My earlier
"e ≈ 15 ppm reconciles all three bands" was a fit to `|tan(π·n·e)|` across bands, and that
function wraps every time `n·e` crosses 0.5 — at n = 16281 (UHF) a 15 vs 238 ppm difference
is many wraps, so *any* single `e` can be made to "reconcile" three points by luck. The
band-reconciliation was never evidence. Parity at a single known `n` is. So
`rxdispersion.line_spacing()`'s caveat should become: **verify the even/odd ratio per
capture by parity; never infer comb spacing from a spacing fit, and never infer a global
duty error from a multi-band amplitude match.**
