# E1b-A1: the JDS8000 generator's 32 kHz square is a WORSE harmonic comb than the i210 PEROUT — evens within 3 dB of the odds by 10 MHz, and they are the generator's

**Date** 2026-10-04, 22:10–22:35Z · **host** MadHat · **source** JDS8000-series generator CH1, **square (r11 = 1), 32.000 kHz
(r13), 5.000 Vpp (r15), duty fixed 50 %**, isolated DC supply, through the measured 30.00 dB pad · **analyzer** tinySA Ultra,
RBW 3 kHz (ladders) / 200 Hz (single lines), internal attenuator 20 dB unless stated, 251/401-point scans · **grid** the
generator's own 32 kHz; `n` = f / 32 kHz; odd lines populated, even positions the asymmetry signature · **status: MEASURED.**
Raw: `~/combprove/e1b-a1-generator-32k-square-*.json` on MadHat.

## The ladder

| window | n | odd median (dBm) | even median (dBm) | even − odd | 1/n prediction for odd, from 1.25 MHz |
|---|---|---|---|---|---|
| 1.0–1.5 MHz | ~39 | −25.5 | −39.0 | **−13.5 dB** | — |
| 3.0–3.5 | ~101 | −32.1 | −39.1 | **−7.0** | −33.8 |
| 9.8–10.3 | ~314 | −38.6 | −41.9 | **−3.2** | −43.6 |
| 19.8–20.3 | ~626 | −45.7 | −47.8 | **−2.0** | −49.6 |
| 29.8–30.3 | ~939 | −54.4 | −53.9 | **+0.5** | −53.1 |

The odds follow 1/n within ~1 dB to 30 MHz (a flat edge envelope: the "≤ 7 ns" edge spec is at least honest to 30 MHz). The
even positions are nearly **flat in absolute level** (−39 … −48 dBm) and so close on the odds with frequency, reaching parity
near 30 MHz. **For comparison the i210 PEROUT at n ≈ 300 has evens ~37 dB below the odds** (GLOSSARY, *Comb*; measured
2026-09-22). This source is 30 dB worse as a comb at HF.

## They are lines, not sidebands (200 Hz RBW, ±40 kHz around odd lines n = 101, 313, 625)

Every ±8 / ±16 / ±24 kHz position: −40 to −60 dBc, at or near the floor. The ±32 kHz positions: −6.5 / −3.0 / −2.0 dBc. So
the DDS edge-walk hypothesis — 275 MSa/s against 32 kHz gives frac(8593.75) = 0.75, hence an f_m of 8 kHz with its 4th order
on the even grid, our own `M·f_m` mechanism — is **falsified**: there is no 8 kHz ladder. The evens are genuine even harmonics.

## They are the generator's, not the analyzer's (attenuator step)

A comb into a slightly nonlinear analyzer makes second-order sums `f_j + f_k` that land exactly on the even grid, with ~100
odd lines summing pairwise onto each even point — a confound the single-tone 2nd-harmonic test cannot bound. Stepping the
tinySA's internal attenuator 10 → 20 → 30 dB: even − odd at 3.2 MHz **−7.8 / −7.0 / −7.5 dB**, at 10 MHz **−4.0 / −3.0 /
−3.2 dB**. Analyzer IM2 would have fallen 20 dB; it did not move. (This bounds distortion *downstream of the attenuator* only —
the standard limit of a receiver-gain sweep — which is exactly the half that matters here, since the other half *is* the source.)

## What it is not, and what remains open

Not a fixed edge-time asymmetry δ: that gives even/odd ∝ f (`|tan(π·δ·f)|`), and this ratio **saturates** toward 0 dB instead
of growing. Not a duty fraction (would be constant in n). Not the DDS walk (no sidebands). A two-time-constant edge (one fast,
one slow) predicts saturation at `(τ_slow − τ_fast)/(τ_slow + τ_fast)` but also a 6 dB loss of odd level as the slow edge drops
out, which the 1/n odds do not show — so the shape is open. It is frequency-regime dependent: the **10 MHz square** earlier
today had evens at **−37 dBc**, so the asymmetry belongs to how this unit synthesizes a low-frequency square, not to the output
stage alone. Not pursued further: the question was whether this generator can serve as the known-edge reference for the
PEROUT's δ, and the answer is no.

## Absolute level — noticed after the fact (23:05Z)

The "odds follow 1/n" above is a statement about SHAPE. In absolute terms they are far too hot for a square: 5.000 Vpp displayed
is 2.5 Vpp into 50 Ω, whose fundamental is +14.0 dBm and whose 39th harmonic is −17.8 dBm → **−47.8 dBm after the 30 dB pad**;
measured **−25.5**. At n = 313 the ideal is −65.9 after the pad; measured **−38.6** — ~22–27 dB above an ideal square's
harmonics. (The 10 MHz square's own fundamental read −16.5, exactly the ideal, so the pad and scale are right.) So the generator's
HF ladder, odd AND even, is dominated by per-edge content — a glitch or ring whose spectrum is nearly flat — not by the square
itself; a flat per-edge term populates odd and even positions alike, which is why even/odd tends to 0 dB rather than growing with
f. The PEROUT's ladder is consistent with an ideal ~1 Vpp-into-50 Ω square (n = 39 at −64 dBm through 43.3 dB → −20.7 at the pin;
4A/π with A ≈ 0.5 V gives +8 dBm fundamental, −23.8 at n = 39). Open: which edge, and what the per-edge waveform is — an
oscilloscope question, not pursued.

## Consequences

1. **E1b/E6b as written (generator square = known edge, PEROUT = unknown) is inverted for this instrument.** At 32 kHz the
   PEROUT is the cleaner square by ~30 dB in even-harmonic content. The generator remains useful as a **level** reference (its
   amplitude scale is linear to 0.04 dB and its sine level is on its label) and as a **frequency** reference to its crystal, but
   not as an edge reference below ~10 MHz. Plan amended.
2. A sentence for the paper's instrument-comparison material: an inexpensive DDS function generator's square wave carried
   even harmonics within 3 dB of its odd harmonics at the 300th harmonic, where the NIC's PEROUT pin carried them 37 dB down —
   the PHC pin is a better harmonic comb source than the bench instrument bought to check it.
3. **A2 (PEROUT into the tinySA, same method)** is still worth doing: it gives the PEROUT's HF even/odd on a third analyzer
   (after the dongles and the X310), i.e. a cross-instrument check of δ ≈ 212 ps — the i210 leg through 10 + 3 **plus the 30 dB**
   (43.3 dB total, measured) so the 32 kHz fundamental stays under the tinySA's −35 dBm mixer rule.
