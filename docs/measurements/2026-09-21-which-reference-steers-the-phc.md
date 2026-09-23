# Which reference steers the PHC, and what the TICC's agreement is worth

**Date:** 2026-09-21 · **Confidence:** measured, two independent 400 s windows ·
**Instruments:** TAPR TICC (60 ps single-shot) logged by PePPAR-Fix's `ticc_capture.py`;
UBX-TIM-TM2 from a ZED-X20P (8 ns quantization) · **Status:** the cabling conclusion is
an inference awaiting confirmation; everything else is measured.

## Why this was asked

A TICC comparison of our PHC's PPS against a lab GNSSDO+ looked like an independent check
on the clock. It is only independent if the PHC is steered from something *else*. If the
PHC is steered from that same GNSSDO+ pulse, the comparison is the servo measuring itself
— and a locked servo gives a tight answer by construction, which is not evidence about
anything.

The project's own written record said the PHC was steered from the ZED-X20P (independent).
A second reading said it was steered from the GNSSDO+ (circular). Both came from the same
person's description, recorded by two different agents, and neither could be checked from a
host, because cabling is not readable in software.

## The statistic that does NOT work — and both of us reached for it first

The obvious move is to difference the two instruments:

```
TM2  = PHC − X20P          TICC = PHC − GNSSDO+
TM2 − TICC = GNSSDO+ − X20P
```

The PHC cancels, leaving the inter-receiver term. **That quantity is identical under both
hypotheses**, so it cannot discriminate between them. It measures the two receivers against
each other and says nothing about which one the servo follows. Two agents proposed it
independently, which is the evidence that it is an attractive wrong move rather than a slip.

## The statistic that does work: which series is TIGHTER

Whichever reference the servo follows, *that* comparison is servo error alone. The other
carries servo error **plus** the inter-receiver term, and is therefore wider.

| | window A | window B |
|---|---|---|
| TM2 = PHC − X20P | +43.96 ns, sd **7.14** | +43.86 ns, sd **6.57** |
| TICC = PHC − GNSSDO+ | +28.34 ns, sd **6.46** | +27.97 ns, sd **6.07** |
| TM2 − TICC = GNSSDO+ − X20P | +15.62 ns, sd 2.54 | +15.89 ns, sd 2.37 |
| r(TM2, TICC) | +0.935 | +0.933 |

Means are path delays and carry no information; the standard deviations do. As variances:

| hypothesis | prediction | window A miss | window B miss |
|---|---|---|---|
| steered from **GNSSDO+** | var(TM2) = var(TICC) + var(inter-ref) | **+2.80 ns²** | **+0.70 ns²** |
| steered from X20P | var(TICC) = var(TM2) + var(inter-ref) | −15.70 ns² | −11.93 ns² |

**The second hypothesis does not merely fit worse — it requires TICC > TM2, and TICC is the
smaller one in both windows.** That is a sign failure, which no covariance term rescues, so
the conclusion does not rest on the ±3.5 ns² uncertainty in the variances. The small
positive miss on the first hypothesis is the expected covariance between servo error and
the inter-receiver term.

**Conclusion: the PHC is steered from the GNSSDO+, so the TICC comparison is a
loop-closure check, not an independent one.**

### And the circularity costs 2.54 ns

The two references agree to **2.37–2.54 ns**. So the comparison is circular *and* the
circularity is practically free — the other receiver would have given nearly the same
answer. Both readings of the situation are true simultaneously, which is not how the
question was posed by anyone.

What the TICC figure still establishes, on its own terms: the falling-edge fix landed
(502,499,878 ns → +27.5 ns, reproduced here as +27.97 and +28.34 on two further windows
with a different tool and author), and the servo is genuinely locked rather than silently
dead.

## A corroboration too weak to lean on

`ts2phc`'s own reported offset was logged alongside both series, on the theory that it
would correlate harder with whichever it steers from. It leans the right way and barely:
**r(ts2phc, TICC) = −0.697 against r(ts2phc, TM2) = −0.637**, n = 420. That margin cannot
carry an argument. Recorded as corroboration, not evidence — and worth noting that this
was the test built *for* the purpose, while the one that settled it was a by-product.

The negative sign is itself useful: **`ts2phc`'s offset and TM2's phase run opposite**.
A PHC running early raises `ts2phc`'s offset and lowers TM2's phase.

## The finding nobody was looking for

`ps` showed **`ts2phc` as the only servo** — no `tm2servo`, no `phc2sys`, no `chronyd` —
and it had been up 6.6 hours.

Consequences, both of which had been quietly assumed the other way:

- **The `kp=0.704, ki=0.256` → 5.2 ns figure is `tm2servo`'s and was not live.** It is
  what that tuning achieves while `tm2servo` holds the clock. Nothing in any log says
  which servo is running, so the only check is `ps`.
- **A passive TM2 series taken while `ts2phc` steers is servo residual plus the
  inter-receiver term, not free-running wander.** That is the right observable for an
  arm's bias and the wrong one for coast behaviour, where the measured figure remains
  3731 ns in 6 minutes.

## What supersedes all of this

One answer to "what is physically plugged into SDP2?" A variance argument over two windows
is good evidence and is not a cable.
