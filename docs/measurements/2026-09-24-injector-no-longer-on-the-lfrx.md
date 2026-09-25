# The injector is no longer on the LFRX — all four inputs, measured (2026-09-24, late evening)

**Status: measured, decisive, and it contradicts the topology recorded earlier the same day.** The
comb was demonstrably on LFRX RX A until ~22:00 and is absent from every LFRX input by ~23:00.
Something was disconnected in between.

## Method

X310 Radio#1 (LF RX, 0x630f), 12.5 MS/s, centre 6.25 MHz, gain 0, 1 s, harmonics n = 40..351
(1.28–11.23 MHz). SDP1 pad 13 dB DECLARED, SDP1 armed at 32 kHz throughout. `tools/combdirect.py`,
which **never arms** — it reads the pin state, refuses if SDP1 is not already PEROUT, and its only
PHC contact is a read of `adj_ppm`. Pins `2 0 / 2 1 / 1 0 / 0 0` **before and after**.

All four LFRX inputs were tested, because *which connector a cable is in* is a **declared** value
with no readback — the same rule this project applies to pad values, applied to a connector.

| LFRX input | harmonics above floor+15 dB | ODD median | floor | ADC peak |
|---|---|---|---|---|
| A | **2 of 312** | −142.65 dBFS | −152.3 dBFS/bin | 0.03775 |
| B | **2 of 312** | −141.61 | −151.4 | 0.00771 |
| AB | **2 of 312** | −139.31 | −148.9 | 0.03835 |
| BA | **3 of 312** | −139.10 | −148.8 | 0.03838 |

**Pre-registered expectation, written before the captures: 312 of 312 with ODD ≈ −70.6 dBFS**, being
what this exact command returned on the recorded topology. Result is 70 dB below that.

## Why this is positive evidence of absence, not a failed detection

Three independent signatures inside the same data, which is what distinguishes "the comb is gone"
from "the detector missed it":

1. **ADC peak 0.008–0.038 against 0.48–0.55** earlier the same evening. The signal is not
   attenuated, it is absent.
2. **The noise floor FELL**, to −148…−152 dBFS/bin from −144. This is the strongest of the three,
   because it is a *prediction*: the comb was measured as **87 % of the floor power at 2 MHz** and
   18 % at 5 MHz, so removing it must *lower* the floor — and it did, by the right order.
3. **The odd/even split collapsed from +54 dB to 0.0–0.2 dB.** ODD and EVEN medians agree to
   ≤0.17 dB on every input, which is what two samples of the same noise floor look like. There is
   no parity because there is no comb to have one.

The 2–3 of 312 windows clearing the 15 dB gate is the expected false-positive rate of a windowed
maximum over 268 bins, not a weak comb.

## Attribution — what is established and what is not

**Established:** the comb reaches nothing on the LFRX, and it *was* on RX A earlier the same day.
Every measurement in `2026-09-24-comb-asymmetry-is-slaved-to-sdp0.md` proved the comb from the RF in
its own capture — 69 of 69 harmonics significant, odd family at −63.6 dBFS, and the odd level
tracking Bob's pad changes at 10.00 and 10.06 dB per 10 dB. **Those results stand**; a comb that was
not on that input could not have produced them. This is what RULE 1 is for: the question is
answerable at all because presence was proved per capture rather than assumed.

**Not established:** *why*. The ordinary explanation is that the combiner output was moved when the
VOR dipole was connected to Radio#0, which also explains Survey's independent finding of the comb on
that antenna at 162 MHz. But radiated pickup at the measured 46–76 dB of per-frequency isolation is
sufficient to put the comb on a dipole in the same room **with no cable moved at all**, so the
antenna half does not by itself prove a rewire. Together with the LFRX absence, a physical move is
the likely explanation. It needs one yes/no from Bob, not a cable trace.

## Two corrections to my own reasoning, both caught by Survey

1. I claimed Survey's Radio#1 arm was **vacuous because the LFRX cannot tune 162 MHz.** It was at
   **DC, 2 MS/s, harmonics 1–27** — in band by a factor of 35, and where a 32 kHz comb is
   *strongest* under its 1/f envelope. Their negative was real and my objection was the empty one.
2. I expected antenna **A** to return 312/312 and it did not. Survey's "comb absent on the LFRX" was
   correct exactly as they stated it.

What survives of my objection is only the attribution point above — and that was worth making, since
the first report attributed both halves to a rewire. **Detection theirs, and correct; attribution
still open.**

## Consequence for anything measured from here

Any LFRX measurement taken after ~22:00 on 2026-09-24 has **no comb**, and `injector-rf-topology`
must not be loaded as current until Bob has answered. The state doc is genuinely contradicted now —
on this evidence, which is what the earlier "contradicted" label lacked.
