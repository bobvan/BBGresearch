# Injector on WBX RF A RX2 — confirmed from the RF, and the WBX cannot measure duty (2026-09-25)

## The topology is confirmed

Bob's declared location — comb+PPS on the X310 **WBX-120, RF A, antenna RX2** — is now **verified from
the RF**, closing the DECLARED status recorded in
`2026-09-24-injector-no-longer-on-the-lfrx.md`.

`combdirect.py --subdev WBX --antenna RX2 --freq 30e6 --rate 2e6 --comb 32000 --pad-db 13 --gain 0`.
Chosen at 30 MHz because the comb's 1/f envelope makes each line ~15 dB stronger there than at the
162 MHz where Survey measured +12.78 dB of grid excess, so a null would have been unambiguous.

| | |
|---|---|
| frontend | `WBX-120 RX+GDB`, ant=RX2, 2 MS/s, centre 30 MHz, gain 0, `ref_locked=true` |
| harmonics | n = 913..962 (29.216–30.784 MHz) |
| detected | **50 of 50 above floor + 15 dB**, at +47 to +58 dB over floor |
| line positions | on grid to **±0.04 Hz** |
| ADC peak | 0.029, clean, floor −127.8 dBFS/bin |

Pre-registered before the capture: the comb should appear strongly if the injector is on RX2. It did.
**Both earlier hypotheses — mechanical fault, and SDP1 armed-but-not-emitting — are now excluded by
measurement rather than by argument.**

This also independently supports Survey's 162 MHz detection being the real conducted comb, and
retires the carrier-contamination caveat I raised against it: the comb is demonstrably conducted into
that port.

## The consequence: the WBX front end swamps the quantity `combphase.py` exists to measure

The odd/even split here is **+9.13 dB** (ODD −70.04, EVEN −79.17 dBFS). On the LFRX at the same
13 dB pad it was **+54 dB**.

Taking the established edge asymmetry **δ = 212 ± 20 ps** (measured SDP0-LOW, 13 dB pad, 2–5 MHz) and
propagating it with the duty model `even/odd = |tan(πδf)|`:

| at 30.016 MHz | |
|---|---|
| split predicted from δ = 212 ps | **+33.98 dB** |
| split measured on WBX RX2 | **+9.13 dB** |
| **excess even-harmonic energy** | **+24.85 dB** |

So the even family on this receiver carries **~25 dB more energy than the comb's own edge asymmetry
accounts for**, and an analysis that took it at face value would report an apparent δ of **3565 ps**
against a true 212 ps — a factor of 17.

The ADC is not the cause: peak 0.029 is 30 dB below full scale. The candidate is **second-order
distortion in the WBX's own front end** — an LNA and a mixer, where the LFRX has neither. Two odd
harmonics sum to an even one, so any second-order term feeds exactly the even family. This is the same
mechanism established on 2026-09-24 for SDP0's output transistor, now appearing ~25 dB stronger in a
receiver that contains active stages. **Not established** — the discriminating test is a comb-level
sweep (second order scales 2 dB per dB, duty not at all), which needs a pad change.

## Operational consequence, which answers a pending decision

**`tools/combphase.py` must not be pointed at the WBX.** It measures the comb's epoch shift between
SDP0's logic states by fitting odd-harmonic *phase*, and while phase is more robust than amplitude,
the same front end that adds 25 dB of even-harmonic energy has no reason to leave odd-harmonic phase
untouched at the ~45 ps level the measurement targets. The measurement needs the **LFRX** — a
direct-sampling front end with no LNA and no mixer, which is why it was the right receiver for the
whole 2026-09-24 campaign.

So the choice is not "give `combphase.py` a WBX path". It is: **the injector returns to the LFRX when
that measurement is wanted**, and the WBX keeps it while on-air work at VHF/UHF is wanted. They are
different jobs needing different front ends, and the single injector feed can only serve one at a time.

**And the general rule this instance reinforces:** a parity split or any small feature of a large
signal is a *fragile* measurand — it collects contributions from every nonlinearity in the path, so
the receiver must be chosen for linearity, not for reach. Reach and linearity are the trade, and the
LFRX's 30 Hz–32 MHz limit is the price of having neither an LNA nor a mixer in front of the ADC.
