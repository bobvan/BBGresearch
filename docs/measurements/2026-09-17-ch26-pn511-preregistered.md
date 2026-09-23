# Pre-registered: does the pad restore PN511 on ch26?

**Date:** 2026-09-17, written BEFORE the test · **Status:** prediction, not result

## Why this is pre-registered

I was about to publish the claim that **"the stability standout is the channel whose payload
a cheap node cannot recover"** — that ch26, our best transmitter by ADEV, cannot be used as
a timing reference on an RTL-SDR. It is a striking claim and it is **wrong**. Survey had
already detected PN511 on ch26 at **13.5 σ on 78 of 82 fields**, sixteen hours earlier, on
the same antenna and the same dongle (`docs/measurements/2026-09-16-pn511-on-a-dongle.md`,
verified on the `survey` branch).

So the non-detection is real in *my* configuration and is not a property of the channel. It
is a property of a configuration and a moment, read as a property of a signal — which is
the exact error mode this project keeps producing. Writing the prediction down first is the
only way the answer counts as a test rather than as an explanation chosen afterwards.

## The two measurements

| when | comb path | ch | pilot | PN511 | fields |
|---|---|---|---|---|---|
| 2026-09-16 ~22:00 | **30 dB pad** | 22 | 53.0 dB | 20.2 σ | 83/83 |
| 2026-09-16 ~22:00 | **30 dB pad** | **26** | **46.7 dB** | **13.5 σ** | **78/82** |
| 2026-09-17 midday | **no pad** | 22 | 54.5 dB | 16.5 σ | 36/36 |
| 2026-09-17 midday | **no pad** | **26** | **43.5 dB** | **7.5 σ** | **0/36** |

Mirrored-band controls clean in both runs, so neither is a sideband error.

## Two causes are superposed, and these data cannot separate them

σ scales with amplitude ratio, so the σ changes correspond to effective SNR changes of
**+1.8 dB on ch22 and +5.1 dB on ch26**.

- **The comb's pedestal is common-mode** across channels. It cannot produce a 4.7 dB
  *relative* difference between two channels measured minutes apart through the same chain.
- **The pilots themselves moved apart**: ch22 **up 1.5 dB**, ch26 **down 3.2 dB**. That is
  the sky, not the injector — time of day, propagation, or something at that transmitter.

So at least two effects are present and neither of us can separate them from what we have.

## The prediction

When Bob refits the **30 dB pad**, everything else unchanged:

| if ch26 reads | then |
|---|---|
| **13–22 σ** (restored) | the comb's pedestal was the dominant cause, and removing the pad costs a cheap node its ambiguity rung on weaker channels |
| **near 7.5 σ** (unchanged) | ch26's own received level is the cause, the injector is innocent, and the drop is diurnal or transmitter-side |
| in between | both, and the split is roughly readable from where it lands |

The 6.2 h run now in progress records ch26's PN511 every block, so **whether it crosses into
detection during the day is itself a measurement** — if it does, last night's 13.5 σ stops
being an awkward outlier and becomes the first sample of a diurnal pattern.

## What survives of the withdrawn claim

**The separable claim stands; ch26 is just not the example.** "Usable as a frequency
reference" and "usable as a timing reference with the ambiguity rung" really are different
properties with different thresholds — PN511 needs more SNR than the pilot does.

**ch10 is the clean example**: 54.3 dB of pilot — *stronger* than ch22's 53.0 dB — and
**zero field syncs in 83 slots**, with its best peak below its own shuffled control. A
carrier you can lock is not a carrier you can time.

## A schema convention this produced

Earlier today a new run appended to an existing file and 33 blocks carried no `pn511` key at
all. That was caught only because an **absent key** is a different signature from a **present
null**: absent means old code wrote the row, null means the call ran and failed. That
distinction only exists if the loop *always* writes the key. Adopt it as a rule — it is how
the next person to append to an existing file will notice they have done so.
