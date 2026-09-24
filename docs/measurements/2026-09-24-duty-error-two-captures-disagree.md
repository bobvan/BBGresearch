# ⚠ SUPERSEDED-IN-DOUBT 2026-09-24 (same day): the split may not be a duty error at all

Everything below reads the even/odd split as a duty error `e`. **Caleb's clean n-sweep
(Cloud-IQ, PPS OFF, pad 33 dB, 7 tunes) shows the split FLAT — rising 3 dB over 9.9× in n
where a duty error requires a 19.9 dB FALL (`|tan(πne)|` ≈ πne, 20 dB/decade).** And the
n-dependence itself changes with operating point (pad-13/PPS-on: −15.8 dB; pad-33/PPS-off:
+3 dB), which a fixed duty law cannot do. So the `e` values in this file (14, 238, 8.9) are
likely the artefact of forcing a constant even/odd ratio through a model that assumes the
ratio ∝ n — NOT PEROUT duty errors. The tick-model "fit" to the BasicRX 14 (0.5002×28≈14)
was a single-tune coincidence, never validated against the n-dependence it predicts.

**NOT yet settled:** at pad 33 the ADC peak is 0.0018–0.0257 (30–55 dB below operating), so
"flat in n" could be the receiver floor on the even positions. Caleb is running the
discriminator (ATT 0/−10/−20 with PPS off: split unchanged = real content; split shrinks
with ATT = fixed receiver artefact). And a proper re-take needs declared SDP0, declared
comb+PPS pads, AND an n-sweep in one run — the last is the validity check this whole file
lacked. Kept in full below per the never-delete rule; read it as "what we thought before the
n-sweep," not as duty measurements.

---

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

## Update: Caleb's provenance closes four candidates, and the surviving one is the ARM PHASE

`combcurve.json`: RTL-SDR dongle, `direct=2`, 2.4 MS/s, tune 9.984 MHz, **comb 32 000.0 Hz**,
2026-09-21 15:02 CDT; `adj` bracketed at **28.31–28.35 ppm** all that day. So both captures
were 32 kHz at ~28 ppm `adj`.

**My aliasing argument was wrong in the way Caleb said, and verified:** `200e6/32000 = 6250`
is even, so `m mod 6250` and `6250 − m` both preserve parity — 0 parity violations in 20000
harmonics. Even→even, odd→odd. And the `1/m²` envelope means the aliased sum reads within
0.43 dB of the clean single-harmonic `|tan(πne)|` (the m=312 term dominates the m=5938 alias
by 25 dB). So aliasing neither mixes parity nor shifts the ratio. **Both measurements are
clean reads of `|tan(πne)|`** — which makes the disagreement worse, not better.

**And my −36.9 dB is robust to the harmonic-number uncertainty** (combcap's tune isn't in
the `.npy`): at e = 14 ppm the ratio is −41 to −28 dB across n = 200–900, because the wrap
period is 1/(2e) = 35,700 harmonics. To read −37 dB at e = 238 ppm would need n within ~19
of a 4202-harmonic wrap; the plausible n≈333 gives −12 dB. So my capture is **not** e = 238
under any reasonable tune. The two captures genuinely have different `e`.

**Four candidates now dead** (comb frequency, servo, aliasing, PPS-filling-evens — the last
because the PPS's 32 kHz harmonic is ~36 dB below a comb odd line, 24 dB too weak). What
survives:

1. **The receiver** — dongle vs BasicRX impose different even/odd responses. Testable.
2. **A real PEROUT state change between 09-21 and 09-22.** And the specific mechanism I'd
   propose: **`e` depends on the PEROUT start phase relative to the SYSTIM tick grid, which
   RESETS on every re-arm.** `e` is set by where *both* edges land on the 8 ns tick grid,
   and that depends on the epoch, not only on `adj` and period. SDP1 was re-armed many times
   across 09-21/22 (the prerun incident, the campaign restarts). If arm phase sets `e`, then
   two arms at identical `adj` and frequency give different `e` — exactly what we see, with
   no contradiction. This would make `e` a **per-arm** property, not a fixed one.

## The discriminator, refined

Caleb's "one fresh dongle capture at 9.984/32 kHz, parity + `adj`" separates *receiver* from
*PEROUT-changed*. But a fresh capture is a new arm, so if it reads −37 that could be either
"PEROUT changed" **or** "this arm's phase differs from combcurve's." The clean test of the
arm-phase hypothesis is **capture → re-arm SDP1 → capture again, one session, same `adj`**:
if `e` (by parity) changes across the re-arm with nothing else touched, arm phase is
confirmed as the hidden variable, and it belongs in the watermark provenance as a per-arm
quantity measured after each arm — not assumed from `adj`.
