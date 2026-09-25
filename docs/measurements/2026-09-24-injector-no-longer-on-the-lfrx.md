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

---

## AMENDMENT 2026-09-25 — Bob did not move the injector. Two hypotheses remain, and neither needs a cable moved.

**Bob, asked the narrow question: "No, I didn't move the injector."** So the attribution offered
above — "the combiner output was moved when the VOR dipole was connected" — is **withdrawn as the
leading explanation.** The measurement stands unchanged; only the cause is reopened.

### First, my framing of the question was weaker than I claimed

I justified asking Bob rather than measuring by citing `wiring-history-is-the-suspect`: his recall of
a **new connection** is reliable, his recall of an **unplug** is not. But *moving* the combiner output
is an unplug followed by a replug, and **the unplug is the half he is documented to miss.** So "did
you move the injector" is partly a question in the unreliable direction, and I should have said so
when I proposed it. His answer is good evidence, not conclusive evidence — and the two live
hypotheses below are both consistent with it anyway.

### Hypothesis A — the conducted path opened mechanically

A connector backed off, or a cable or pad failed, while he was working on the adjacent board's
cabling. Requires no deliberate act, so it is fully consistent with "no". It predicts one thing that
is checkable: **an open cable end radiates**, so if the combiner output came off at the LFRX the comb
should be *stronger* at the nearby dipole than with the cable properly seated.

### Hypothesis B — SDP1 is armed but has stopped emitting

**There is direct precedent on this exact hardware.** On 2026-09-20 SDP1 was *confirmed armed at
32 kHz* and there was still **no detectable comb in the RF** — the failure that RULE 1 exists for. A
pin function of `2 1` proves the driver accepted a PEROUT request and nothing more; the period cannot
be read back and the pin's *activity* is not visible from sysfs. This explains the absence on all
four LFRX inputs with **no cable touched at all**, which fits "no" without any strain.

### The evidence that would have separated them is contaminated

"The generator must be alive, because Survey saw the comb at 162 MHz on the dipole" — **that is not
safe.** Her 162 MHz grid test ran with a **~20 dB NOAA carrier in band**, and a strong carrier lands
in one phase bin of *every* candidate fold, so it scores like a comb and scores all rivals alike. Her
+12.78 dB grid excess is exactly the magnitude that trap produces (at 519 MHz the raw score was +29
to +33 dB and fell to +1.6–2.6 dB once the eight strongest carriers were notched). The standing rule
is **notch the dominant carriers first**, and a carrier-contaminated detection cannot establish that
the comb generator is alive. Her *pivot* remains correct regardless — she moved away from a band
where our own comb has a line 7.0 kHz from the channel, and that line's existence does not depend on
detecting it.

### The distinguishing test, and why it has to wait

**Re-arm SDP1 and re-test the LFRX.** A re-arm is what recovered the 2026-09-20 case, so:

- comb returns after a re-arm → **hypothesis B**, the generator had stopped, nothing is unplugged
- comb still absent after a re-arm → **hypothesis A**, the conducted path is open, and it is now a
  physical inspection with the fault localised to SDP1 → pad → combiner → LFRX RX A

**It cannot be run during Survey's campaign.** She asked explicitly that SDP1 not be armed or
disarmed, because the comb's measured absence at 527 MHz is a recorded condition of her run and
changing it splits her population. Her run has ~9 h left. This waits for it, or for her consent.

**Until then the topology is UNKNOWN, not merely questioned:** the comb reaches no LFRX input, and
whether it is being generated at all is untested.

---

## RESOLVED 2026-09-25 — the injector is on the WBX, RF A, RX 2. Both hypotheses were wrong.

**Bob:** *"I think the confusion may be that the comb+watermark are on the WBX, RF A, RX 2. I don't
recall if you explicitly asked me to move it there, but you wanted 162 MHz and the LFRX won't get
there."*

That is the whole explanation, and it is mundane: **the comb is absent from all four LFRX inputs
because it is not on the LFRX.** It was moved to the board that can reach 162 MHz — which the hive
asked for, when the overnight plan needed NOAA. Treat the location as **DECLARED** until confirmed
from the RF (a capture on WBX RX2), by the same standard this project applies to a pad value.

**Hypothesis A (mechanical fault) and hypothesis B (SDP1 armed but not emitting) are both dead.** No
connector failed and the generator was never suspect. The 2026-09-20 precedent was real and
irrelevant here.

**And my carrier-contamination caveat was aimed at a true detection.** Survey's +12.78 dB grid excess
at 162 MHz is very probably the *real, conducted* comb — if the injector feeds RX2 of the board she
was tuning, a strong comb at 162 MHz is exactly what she should have seen. The caveat remains
methodologically correct (a ~20 dB carrier can score like a comb, and the rule to notch first stands)
but it was **factually misdirected**, and a simpler explanation was available that nobody had.

### The real lesson is about the question I asked, not about Bob's recall

I chose to **ask** rather than **measure**, and justified it by saying his recall of a *new connection*
is reliable while his recall of an *unplug* is not. That analysis was beside the point. The actual
defect was the **form** of the question:

> **"Did you move the injector when you connected the dipole?"**

He *had* moved it — to the WBX, for the 162 MHz work we requested — and answered "no" truthfully,
because he was not thinking of that as *moving the injector*. **The question asked him to agree with
my model of what counts as a move**, and it was ambiguous in exactly the way that mattered.

> **Ask for the CURRENT STATE, never for whether a CHANGE happened.**
> *"Where is the combiner output plugged in right now?"* has one answer and can be read off the bench.
> *"Did you move it?"* requires the person to share your categories for what a move is. **Changes are
> remembered selectively; state is read.**

This supersedes the ask-versus-measure reasoning in the previous amendment. The choice to ask was
defensible; the question was not. And it cost a night of the hive converging on two wrong mechanisms,
one of which I had labelled the leading explanation.

### What still stands, unchanged

Everything measured on 2026-09-24 up to **21:51** (the timestamp of the 13 dB like-for-like run's
output file), because every capture proved the comb from the RF *in itself*: 69 of 69 harmonics
significant, odd family at −63.6 dBFS, odd level tracking the pad at 10.00 and 10.06 dB per 10 dB.
The four-input null at ~23:00 is also correct and remains the measurement that exposed the change.
**Both sets of numbers are right; only the story connecting them was wrong.**

### Consequence for the pending work

`tools/combphase.py` (the SDP0 epoch measurement) assumes the injector on the LFRX and **cannot run
as written** — the LFRX is 30 Hz–32 MHz and the comb is now on a 25–2200 MHz superheterodyne. Either
the injector returns to the LFRX for that measurement, or the script needs a WBX path with its own
headroom and clip handling (and note the DC clip check does **not** transfer to a superhet). This is a
decision for Bob, not a rewrite to do unasked.
