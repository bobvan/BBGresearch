# The even-harmonic family at VHF is NOT duty error — one receiver, two tunes, 10× in n

**Measured 2026-09-25 to settle a disagreement with Survey about why comb/channel-grid coincidences are
only ~7–9 dB suppressed at VHF rather than the ~43 dB seen at HF.** Survey's position: the duty error
(6–28 ppm) explains it alone, since the even/odd ratio goes as |tan(πne)| and n is large at VHF. Mine:
the WBX front end inflates the even family. **Survey asked for the discriminating measurement and this
is it — the mechanism is in neither of our stories.**

## The discriminator, pre-registered

The duty term's even/odd ratio is **linear in harmonic number n**. Any additive term that carries the
comb's own envelope is **flat in n**. So one receiver at two widely separated tunes splits them, with no
cross-receiver calibration and no absolute reference.

My δ = 212 ± 20 ps (SDP0 LOW, 13 dB pad) is a **source** property, so it applies to any receiver. At a
32 kHz comb it is a duty error of **e = 6.78 ppm** — which pins Survey's 6–28 ppm range at its low end.

| at | duty-only prediction | duty + a flat −9.13 dB excess |
|---|---|---|
| 30.016 MHz (n = 938) | +33.98 dB | (the 30 MHz measurement itself) |
| 300.032 MHz (n = 9376) | **+13.87 dB** | **+5.16 dB** |

Separation 8.7 dB. Written down before the captures.

## Result

X310 WBX-120, antenna RX2 (the injector's own port), 2 MS/s, gain 0, `ref_locked=true`, SDP1 pad 13 dB
DECLARED, 50–51 harmonics per tune, all above floor + 15 dB.

| tune | n | ODD | EVEN | **split** | floor |
|---|---|---|---|---|---|
| 30.016 MHz | 938 | −70.58 dBFS | −78.96 | **+8.38 dB** | −127.5 dBFS/bin |
| 300.032 MHz | 9376 | −108.59 dBFS | −115.59 | **+7.00 dB** | −139.8 dBFS/bin |

**The split fell 1.38 dB across a 10× change in n. Duty requires it to fall 20.1 dB.**

In ratio terms the even/odd amplitude went 0.381 → 0.447, a factor of **1.17 for a factor of 10 in n** —
a log-log slope of **+0.068**, i.e. flat.

## What that settles, and what it does not

**Duty error is excluded as the dominant term at VHF.** It is not a matter of which duty value you
choose: *any* duty error gives slope +1, and the measurement gives +0.07. Survey's arithmetic was right
and their mechanism does not fit the data — which is a stronger reason than a disagreement about the
value of e.

**My attribution is not confirmed either.** I said the WBX front end inflates the even family. This
measurement excludes duty but cannot distinguish a receiver-side term from a source-side one, because
both are flat in n. So "the WBX inflates it 17×" should be read as "the even family at VHF is 25 dB above
duty", with the location unproven.

**A striking coincidence worth following:** the slope here (+0.068) is *the same* as the slope of the
SDP0-state-dependent term measured on the LFRX at 0.6–5 MHz (+0.068, 2026-09-24). Two receivers with
nothing in common, two decades apart in n, same flat signature — which is what a **source-side** term
would look like and is hard for a receiver-side one to produce twice. Suggestive, not established.

## Consequence for the collision table — Survey's practical conclusion stands

Coincidences between the comb and a channel grid are suppressed by only **7–9 dB at VHF**, not 43 dB. So
**plan the collision table at 800 kHz** (every coincidence, odd and even harmonics alike) rather than
1.6 MHz. Survey is right about the table.

But the **axis** is neither of the ones proposed. Not the front end (mine — same slope on two unrelated
receivers) and not n through a duty term (Survey's — slope +0.07, not +1). The suppression is
**roughly constant at ~7–9 dB wherever it has been measured above ~30 MHz**, which is the number a
band-planner needs and is more useful than either model, because it does not require knowing e or the
receiver.

**Corrected rule:** the even-harmonic suppression is ~43 dB at HF (n ≲ 200, direct sampling, measured)
and ~7–9 dB above 30 MHz (n ≳ 900, measured on the WBX at two tunes). Treat a grid coincidence as a real
collision anywhere above 30 MHz.
