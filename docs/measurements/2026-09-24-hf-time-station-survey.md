# HF time stations overnight: WWV on four bands, CHU on none — and an identity chain that half works

**2026-09-24, 01:28–03:20 UTC.** RSPduo 1905005D32 on the single injector feed, VOR dipole
(cut ~113 MHz) as the antenna, **comb disarmed for the whole session** (Bob-authorised) and
restored to `SDP1 2 1` afterwards, verified against the as-found readback. *Confidence:
measured for the carrier survey; the identity chain is INCOMPLETE and is reported as such.*

## Why the comb had to be off

The comb spoils ±16 kHz around every line through its PM sidebands at ±k·4457.1 Hz. Checked
against the actual ±400 Hz search window rather than a round number:

| band | nearest comb feature | |
|---|---|---|
| WWV 20 MHz | **0 Hz** | **exactly comb harmonic 625** |
| CHU 14.67 | 172 Hz | inside the window |
| WWV 2.5 / 5 / 15, CHU 7.85 | 457–1086 Hz | thin |
| CHU 3.33, WWV 10 | 1828–2000 Hz | clear |

WWV 20 MHz is **on** a comb line, not near one, so that band is unmeasurable with the comb
armed — and it is the band with the best propagation.

## Carrier survey — 68 minutes, 197 visits per band

| band | SNR med | offset med | offset sd | verdict |
|---|---|---|---|---|
| **WWV 10** | **56.84 dB** | +1.35 Hz | **0.05 Hz** | detected |
| **WWV 20** | **48.02** | −69.11 | 0.18 | detected |
| WWV 15 | 22.77 | +0.90 | 10.70 | detected |
| WWV 2.5 | 23.19 | −129.36 | 18.39 | detected |
| WWV 5 | 23.59 | +0.98 | 152.75 | intermittent |
| CHU 3.33 | 12.54 | −338.28 | 258.57 | **not detected** |
| CHU 7.85 | 10.39 | −32.16 | 226.93 | **not detected** |
| CHU 14.67 | 11.00 | +108.72 | 201.24 | **not detected** |

**The offset scatter is the discriminator, not the level.** A real carrier repeats its offset;
an argmax chasing noise wanders over the search window. All three CHU frequencies wander by
200–260 Hz at 10–12 dB — a null across the whole Canadian service.

### The injector is not in these numbers either — checked, not assumed (added 2026-09-24)

Caleb reported the same day that **the comb is 87% of the receiver noise floor at 2 MHz** and 18%
at 5 MHz at the 13 dB pad, so any weak-carrier limit below ~3 MHz taken with the comb armed is
partly a statement about the pad. **These rows are not, and the run's own log proves it rather
than the prose above:** the header record carries `SDP1: 0 0` and **0 of 1577 logged records**
show SDP1 as PEROUT, with a per-visit assertion that would have aborted if it had been re-armed.

That leaves the other pin. **`SDP0: 2 0` — the PPS was armed for the whole run**, and a 1 Hz
pulse puts harmonics every 1 Hz across the entire ±400 Hz search window: 800 candidate lines the
argmax could have locked to. Caleb's finding that disarming SDP0 moves the comb's even harmonics
by 8–9 dB says the pin does deliver real energy into the path, so this is not a hypothetical.

It is also directly testable from data already taken. If PPS harmonics were driving the argmax,
the offsets would sit on integer hertz; a pure noise argmax is uniform in the fractional part,
mean 0.250 and sd 0.144.

| band | n | med SNR | mean \|frac\| | sd | |
|---|---|---|---|---|---|
| CHU 3.33 | 197 | 12.54 | **0.2435** | 0.1419 | uniform |
| CHU 7.85 | 197 | 10.39 | **0.2525** | 0.1416 | uniform |
| CHU 14.67 | 197 | 11.00 | **0.2481** | 0.1399 | uniform |
| WWV 2.5 | 197 | 23.19 | 0.2318 | 0.1443 | uniform |
| WWV 15 | 197 | 22.77 | 0.2354 | 0.1470 | uniform |
| WWV 5 | 197 | 23.59 | 0.1504 | 0.1231 | part-time carrier |
| WWV 20 | 197 | 48.02 | 0.1665 | 0.1011 | carrier, offset −69.11 → frac 0.11 |
| WWV 10 | 197 | 56.84 | **0.3475** | **0.0485** | carrier, offset +1.35 → frac 0.35 |

**All three CHU nulls are uniform to the third decimal.** No 1 Hz structure, so the PPS is not in
them. The test also validates itself on the positive controls: WWV 10 and WWV 20 land on exactly
the fractional part their fitted offsets predict, with a quarter to a third of the scatter.

**So the bound on these rows is the antenna and nothing else in the chain** — which is the next
section, and is the reason the null survives being taken on a dipole cut for 113 MHz.

### ⚠ And the antenna control for that null is inside the data

The antenna is a VOR dipole cut for ~113 MHz, used at HF far below resonance, so *every* level
here is a property of that antenna as much as of the band — a negative taken on it would
normally be weak. **It is not weak here, because WWV and CHU provide their own control:**

| pair | separation | WWV | CHU | gap |
|---|---|---|---|---|
| **WWV 15.000 vs CHU 14.670** | **330 kHz, 2.2 %** | 22.77 dB | 11.00 dB | **+11.77** |
| WWV 2.5 vs CHU 3.33 | 830 kHz | 23.19 | 12.54 | +10.65 |
| WWV 5 vs CHU 7.85 | 2850 kHz | 23.59 | 10.39 | +13.20 |

**WWV 15.000 and CHU 14.670 are 2.2 % apart in frequency.** A dipole 8× below resonance has
essentially flat response across that span, as does the feed and the receiver behind it; both
were measured in the same cycle, minutes apart, at the same gain. WWV is **11.8 dB stronger and
holds its offset to 10.7 Hz while CHU wanders 201 Hz.**

So the null is **not an antenna artefact**: same antenna, same feed, same receiver, same minute,
2.2 % apart, one detected and the other not. What it remains bounded by is *this site on this
night* — CHU is lower-powered than WWV and the paths differ — so the defensible claim is **"CHU
was not receivable here on this night while WWV was, on an antenna that heard WWV at 23 dB on
the adjacent frequency"**, which is a far stronger negative than the antenna alone would allow.

**Two anomalies.** WWV 2.5 holds a *stable* carrier at **−52 ppm** where 5/10/15 all agree near
+0.1 ppm; WWV 20 sits at −69 Hz, or −3.4 ppm. Either those are not WWV or something shares
those channels. **A carrier measurement cannot tell you which** — which is what the identity
dwells were for.

## Identity by tick structure — PARTIAL, and the failure is ours

`wwvtick` scores 1 Hz tick structure and matches WWV's 29/59 second omission. Its selftest
separates noise (+10.8 dB), plain ticks (+7.3) and real WWV (+24.9) cleanly. On air:

| band | carrier | fold dB | 29/59 code dB |
|---|---|---|---|
| WWV 15 | 23 dB | **16.09** | 11.05 |
| WWV 20 | 48 | **10.40** | 7.60 |
| WWV 5 | 24 | **8.75** | 4.62 |
| WWV 2.5 | 23 | 2.81 | 9.42 |
| WWV 10 | **57** | 1.97 | 8.30 |

**Three bands show genuine 1 Hz modulation structure.** That is real identity evidence and it
is more than a carrier measurement can give. But two things are wrong and neither is the band:

1. **Fold strength anti-correlates with carrier strength.** WWV 10 at 57 dB shows 1.97 dB of
   fold while WWV 15 at 23 dB shows 16.09. Strength is not the limit, so something in the
   demodulation is frequency- or level-dependent in a way not yet understood.
2. **The 29/59 matched filter never fires** — 11.05 dB at best against the 24.9 dB the selftest
   reaches, and 10.8 dB is its noise reference. So the minute-phase stage is failing on real
   data even where ticks are plainly present.

**No band is identity-confirmed. The WWV 2.5 anomaly is therefore still open.**

## Three capture bugs found in one night, all mine, all in the chain and not the signal

Worth recording together because they share a shape: **each is invisible to the tool's own
selftest, because the selftest starts downstream of the defect.**

1. **Stitched capture.** 5 s chunks concatenated as if seamless; every boundary slipped the
   1 Hz fold. Same signal: **1.48 dB stitched, 7.69 dB continuous.**
2. **Fractional audio rate.** `second_profile` does `spb = int(round(arate))`, and at 250 kS/s
   `envelope` yields 4032.2581 Hz — 64 ppm, slipping the fold **12.8 ms over 200 s** against a
   5 ms tick. **Invisible at short dwells and worse the longer you look**: 12 s scored 7.69 dB
   and 200 s scored 1.17 on the same signal. A detection that degrades with integration is not
   weak, it is broken.
3. **`finally` does not survive SIGTERM.** The comb restore was written in a `finally`
   *specifically* to survive a kill. Python's default SIGTERM disposition terminates without
   unwinding, so it did not run — and the next tool then read the comb as already off and
   skipped its own restore in turn. Fixed with handlers that raise; verified against a live
   kill rather than asserted.

Also measured: **the RSPduo silently promotes 100 k and 200 k rate requests to 2 MS/s** while
honouring 250 k, 500 k, 1 M and 2 M. Read `r.rate` back; never trust the request.

## Next

The identity chain needs **daylight debugging, not more night attempts** — specifically why a
57 dB carrier yields no fold. Until then no WWV band here is confirmed by modulation, and the
survey's "detected" flags mean *a stable carrier is present*, nothing more.
