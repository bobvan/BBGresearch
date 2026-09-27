# ⚠ RETRACTED 2026-09-27: the watermark WORKS on NewHat — this page's headline was my own false negative

> ## ✅ RETRACTION, 2026-09-27 12:0x–12:4xZ. The comb AND the PPS are in the RF. Nothing was wrong with the hardware.
>
> **What settled it: Bob put a DMM on header pin 2.** SDP0 read **1 PPS, 50% duty, 0 to 2.1 V**. The
> i210 datasheet gives `VOH` ≥ `VCC3P3 − 0.2` (≈3.1 V) at −100 µA and ≥ **2.4 V at −8 mA**, so 2.1 V
> is *below* the 8 mA figure: the pin was driving a real ~50 Ω load, not an open cable. One
> ten-second measurement established both that the pin emits and that its cable is connected —
> neither of which any amount of software could have told us, because a PEROUT period cannot be read
> back and `SDP0=[2 0]` is driver state.
>
> Then, toggle-proved on BBG0 at 6.432 MHz (= 32 kHz × 201, an odd harmonic):
>
> | | result |
> |---|---|
> | **PPS 1 Hz on SDP0** | **+25.94 dB** (OFF +0.50/+0.55 → ON +25.94), bracket drift 0.06 |
> | **PPS 1 Hz on SDP1** | **+16.17 dB**, delta +15.29 |
> | **comb 32 kHz, both pins driven** | **+9.50 dB** at 2.048 MS/s, **+10.85 dB** at 2.4 MS/s, clean 4/4, `short_buffers` 0 |
>
> So the header cabling, the pads, the combiner, the split and the per-leg whip combiners all pass
> signal. **Six paths did not read zero; my measurements of them did.**
>
> ### Why the original result was wrong — and one hypothesis I raised and killed myself
>
> **The cause I can evidence:** every sweep on this page released the *other* pin to `func=NONE`
> before each test. That is the CLAUDE.md row **I wrote on 2026-09-24**: `func=NONE` is not an off
> arm, it **latches** high, low or high-Z depending on where in its cycle it was disabled, and
> presents the resistive combiner a different load — 0.16 dB tight *within* a run, **12 dB across
> runs, sign reversing**. I violated it in two consecutive sweeps, in a script whose docstring cited
> the cumulative-`TSSDP` hazard from the same document.
>
> Measured 2026-09-27 with SDP1 held at 32 kHz and only SDP0 changing: `NONE` → **+12.04 / +12.62
> dB**, driven 1 Hz → **+8.38 / +9.36 dB**. A reproducible **−3.5 dB**, matching the documented
> 1.7–5.2 dB for SDP0's emitted spectrum.
>
> **A hypothesis I proposed and refuted within minutes:** that 2.4 MS/s was dropping samples and
> destroying comb coherence, since every failing test used 2.4 MS/s and the first passing one used
> 2.048. Measured: **+10.85 dB at 2.4 MS/s, clean 4/4, `short_buffers` 0** — the rate was never
> implicated. Recorded because it was my leading theory and it was wrong, and because checking the
> buffer counters instead of writing it up is the only reason it did not become a second false
> finding on top of the first.
>
> ### ⚠ The honest residual, stated rather than papered over
>
> **−3.5 dB does not account for the original +2.82 dB against +12.6 dB in nominally the same
> configuration hours later**, and the comb clears the +8.00 dB absolute gate in *both* SDP0 states
> today. So the released pin explains why the measurement was **UNRELIABLE**, not a clean
> suppression. I am leaving that gap unexplained rather than inventing a second mechanism after the
> first one died. **What is solid: every reading taken with the other pin DRIVEN shows the comb
> present, at both rates.** The lesson does not need the mechanism — the arm was against an
> undefined condition, so no number from it means anything either way.
>
> ### What survives from this page
>
> - **The card swap** (§ below) stands: NewHat's i210 is `001b21f04ae4`, the card the record calls
>   NewHat's is in MadHat, and the 8-vs-16 ns tick comparison was one card in two hosts. Independent
>   of the RF and unaffected.
> - **SDP2 and SDP3 still see nothing** from the F9T's PPS, and the **F9T's EXTINT still reports zero
>   TIM-TM2** while SDP0 demonstrably emits. Bob's 2.1 V implies a **single** ~50 Ω load — a tee into
>   two would read ≈1.54 V — so that specific tee or cable is the suspect. Still open, now scoped to
>   two legs rather than the whole header, and not a gate on the watermark.
> - **`tm2servo` and `ubx.py tm2` only READ TIM-TM2 and neither enables it.** Unaffected and still a
>   real trap.
>
> **Everything below is retained as written, and its comb and PPS conclusions are withdrawn.**

# ~~NewHat pre-deployment check: the SDP header reads zero in BOTH directions, while everything else works~~ (RETRACTED, see above)

**2026-09-27 03:22–03:33 UTC** (2026-09-26 evening CDT), on **NewHat**, hours before its FoB1
deployment. Requested by Bob at bedtime: *"Check you see the expected dongles and comb. Also check
that you see PPS from SDP0 on EXTINT of the F9T. And if you want PPS from the F9T it's on SDP3 if
we're lucky. I broke SDP2 where it would normally be."*

**Confidence: measured.** Every number below is from a capture or a receiver message, with the
conditions stated. Nothing here is inferred from the record.

## The headline, and what it is NOT

**Four independent signal paths through the i210's SDP header all read zero, and everything that
does not use that header works.** The dongles are the expected pair and both hear off-air
broadcast; the ZED-F9T has a 3-D fix on 18 satellites with `tAcc` 28 ns.

| path | direction | result |
|---|---|---|
| SDP1 32 kHz comb → injector → BBG0 | out | **absent** (−0.26 dB, needs +6) |
| SDP1 32 kHz comb → injector → NESDR1 | out | **absent** (−0.07 dB) |
| SDP0 → the same, on the other pin | out | **absent** (+0.39 / +0.26 dB) |
| SDP0 1 Hz PPS → F9T EXTINT → UBX-TIM-TM2 | out | **absent** (0 messages in 15 s, TM2 enabled) |
| F9T PPS → SDP3 (EXTTS) | in | **absent** (0 events in 12 s) |
| F9T PPS → SDP2 (EXTTS) | in | **absent** (0 events in 12 s) — Bob: SDP2 is broken |

**This is not a "the comb is absent" result and must not be filed as one.** A single absent comb is
consistent with a pad, a cable, a branch setting or a pin map. Six zeros sharing exactly one
component are a statement about that component.

## ⚠ FIRST, THE CONFOUND THAT CHANGES WHAT EVERY "NewHat" MEASUREMENT MEANS: THE CARDS SWAPPED HOSTS

`/sys/class/ptp/ptp0/clock_name` on NewHat now reads **`001b21f04ae4`**. The card recorded as
NewHat's in `newhat-measurement-host` — measured 2026-09-15 — is **`001b21efd8bf`**, and that is
the MAC on **MadHat's** `eth1` today (`00:1b:21:ef:d8:bf`, matched exactly).

So there are **two reworked I210-T1s, one in each host**, and they are not where the record says:

| card | 2026-09-14 … 09-21 | now |
|---|---|---|
| `001b21efd8bf` | **NewHat** — every NewHat measurement in the record | **MadHat** |
| `001b21f04ae4` | (not in service) | **NewHat** — reworked by Bob 2026-09-26, no measurement history at all |

Two consequences, and the second is the load-bearing one:

1. **`newhat-sdp-map` does not describe NewHat.** "SDP0 = PPS, SDP1 = comb, SDP2 = GNSS PPS in"
   was established on the card now in MadHat. NewHat's card has no verified pin map, which is why
   this check swept the pin instead of assuming it.
2. **The 8 ns / 16 ns tick comparison was ONE CARD IN TWO HOSTS, not two cards.** The tick chase
   (`2026-09-26-perout-edge-granularity-is-16ns.md`) contrasted "NewHat measured 8 ns on 09-18"
   against "MadHat behaves as a 16 ns ramp on 09-26" and called it *"a real 2× on identical
   silicon"*. It was not merely identical silicon — **it was the same physical part**, which the
   card move dates to ~09-22, between the two measurements. This does not overturn the resolution
   (a period-2 subharmonic filling half-orders at UHF, 8 ns on both); it **removes the last
   remaining alternative**, because a per-unit silicon difference is no longer available as an
   explanation. The phrase "identical silicon" understated the constraint and should read "the
   same card".

**How this was nearly missed.** The check printed `clock_name` only because RULE 1 says to log the
pin state beside the data, and the card's identity was added to that line on general principle.
Nothing was looking for a card swap. **A host name is not a hardware identity** — and every state
doc here is keyed by host.

## 1 · The dongles — the expected pair, by serial

```
dongles: BBG0 (index 1), NESDR1 (index 0)
dongle inventory MATCHES the expected pair ['BBG0', 'NESDR1']
```

Indices are reversed from the order one might assume, which is the usual reason to key on the
serial: an index is a position, a serial is an identity.

## 2 · The receive side is fully wired and live — so this is not "nothing is plugged in"

Off-air signals need no SDP, so this arm is independent of everything above. 1.5 s per capture,
2.4 MS/s, `nh_antcheck.py`, pins untouched.

| dongle | band | branch | ADC rms / peak | strongest line |
|---|---|---|---|---|
| BBG0 | UHF ch22 | tuner | 0.0433 / 0.1969 | **ATSC pilot, 518.3089 MHz, +44.58 dB** |
| BBG0 | FM | tuner | 0.1970 / 1.1288 | 98.7253 MHz, +37.58 dB |
| BBG0 | MF 1.0 MHz | `direct=2` (Q) | 0.1838 / 1.3080 | 1.0560 MHz, +72.53 dB |
| NESDR1 | UHF ch22 | tuner | 0.0511 / 0.2665 | 519.9998 MHz +41.38; pilot window **+36.36 dB** |
| NESDR1 | FM | tuner | 0.1378 / 0.9420 | 98.6612 MHz, +45.45 dB |
| NESDR1 | MF 1.0 MHz | `direct=1` (I) | 0.0384 / 0.0447 | **0.0000 MHz** — the DC spike, not a carrier |

The pilot landed within **500 Hz** of `channel_edge(22) + PILOT_OFFSET` = 518.3094 MHz, on a tune
0.9 MHz away from it — a real pilot, not an argmax on noise. Both whips are connected and both
receivers work. **NESDR1's MF peak is the DC spike**, so that cell is not evidence of an antenna;
its UHF and FM rows are.

## 3 · The comb: swept across the pin, because the pin map is unverified on this card

`nh_combsweep.py`. 3 captures per arm, medianed (a single MF capture spreads 4–6 dB and a
single-shot bracket has already reported a working leg as broken). `sdprelease.py` between arms,
because `igb_pin_perout()` sets a pin's output-enable and never clears any other pin's — without
the release, arming SDP0 would ADD an output while SDP1 kept emitting.

On-grid-vs-mid-grid at 32 kHz, carriers notched, relative to the all-OFF arm:

| leg | tune | comb on SDP1 | comb on SDP0 |
|---|---|---|---|
| BBG0, `direct=2` | 6.432 MHz | **−0.26 dB** | **+0.39 dB** |
| NESDR1, `direct=1` | 6.432 MHz | **−0.07 dB** | **+0.26 dB** |
| BBG0, tuner | 519.209 MHz | **−0.29 dB** | **+0.38 dB** |
| NESDR1, tuner | 519.209 MHz | **+0.26 dB** | **+0.88 dB** |

Absolute on/mid sat at **+2.1 to +3.3 dB** in all twelve cells — the empty-spectrum baseline, not a
reduced comb. The gate is +6 dB of delta and +8 dB absolute.

**6.432 MHz = 32 kHz × 201 is deliberately an ODD harmonic** on the PEROUT grid, so the tune sits on
a populated line rather than in one of the empty even windows.

**SDP2 and SDP3 were never armed as outputs.** SDP2 is broken; SDP3 is a strapping pin *and* the pin
the F9T's PPS is meant to drive into, so driving it would be output-against-output contention.

## 4 · The F9T: healthy, listening, and it has never seen an edge

```
MOD=ZED-F9T  FWVER=TIM 2.20  PROTVER=29.20  hwVersion=00190000
fix 3D  numSV 18  gnssFixOK True  validDate/validTime/fullyResolved True  tAcc 28 ns
```

So the GNSS antenna is connected and the receiver has a good time base — it is not the weak link.

**A defect found on the way, which would have broken the FoB1 discipline silently.** TIM-TM2 was
absent from the stream, and **neither `ubx.py tm2` nor `tm2servo.py` enables it — both only read
it.** `tm2servo` is the planned FoB1 PHC discipline; on a receiver with TM2 disabled it would have
waited forever on an error signal that was never turned on. That is a silent failure in the
direction that produces **no** data rather than wrong data, so it would have read as "the servo has
not converged yet".

It turned out TM2 was **already enabled** here: `CFG-MSGOUT-UBX_TIM_TM2_USB = 0x2091017b = 1`. So
the fix is in the tooling, not this receiver's config — `ubx.py` gained `valget`, `valset`, `pvt`
and `tm2on`, and `tm2on` **derives** the key rather than reciting it: it VALGETs the five port keys
of a message already emitting (NAV-PVT read `USB = 1`, the other four `0`), takes that offset, and
applies it to TIM-TM2's base. A recalled key ID would be a declared constant with no verification
path, the class of defect that has now cost this project two servo failures.

With TM2 enabled and SDP0 armed at 1 Hz: **0 TIM-TM2 messages in 15 s.** TM2 is emitted when an
EXTINT edge is timestamped, so enabled-and-silent means **no edge has arrived.**

## 5 · What this does and does not pin down — and the SDP0/SDP3 asymmetry that matters

**SDP0 and SDP1 are on the STOCK header** (pins 2 and 4, established by measurement in
`docs/reference/i210-t1-sdp-header.md`). **They need no rework.** Only SDP2 and SDP3 do. So the six
zeros split into two different questions, and conflating them would send someone to the wrong place:

| zero | what it can be | what it CANNOT be |
|---|---|---|
| comb/PPS out on SDP0, SDP1 | the header pigtails are not cabled to the watermark network; **or** the PEROUT is not emitting — for which **`eth1` having no link** is a live candidate, see below | a rework failure — these pins are factory-routed |
| F9T PPS in on SDP3 | not cabled; **or** the rework did not take; **or** the same no-link question, if it gates the SDP block as a whole | — |

**Remote measurement cannot separate "not cabled" from "not emitting".** A PEROUT period cannot be
read back and the driver accepting the request proves only that the driver obeyed. The pins were
left reading `SDP0=[2 0] SDP1=[2 1]` — armed — and that is a claim about the driver, not the copper.

### ⚠ A THIRD CANDIDATE, UNCONSTRAINED BY ANY MEASUREMENT WE HAVE: `eth1` HAS NO LINK

NewHat's `eth1` reads `<NO-CARRIER,BROADCAST,MULTICAST,UP>` — administratively up, **physically
unplugged**. So there is nothing to "bounce" and nothing I could change remotely; the question is
whether `igb` will drive an SDP at all with the PHY down.

**Our record cannot answer it, and the reason is a selection effect.** Every comb this project has
ever measured was taken with `eth1` carrying traffic:

| when | host | `eth1` | comb |
|---|---|---|---|
| 2026-09-14 … 09-21 | NewHat (card `001b21efd8bf`) | **UP** — the X310 sat on a private link on it | worked |
| 2026-09-22 … now | MadHat (same card) | **UP, LOWER_UP** — the X310 moved with it | works |
| 2026-09-27 | NewHat (card `001b21f04ae4`) | **NO-CARRIER** | absent |

The X310 has always lived on `eth1`, so link-up was never a variable — it came free with every
measurement. **A condition that has never varied has never been tested**, and it is invisible
precisely because it was constant; nobody chose it. (Same shape as `decisions-that-didnt-feel-like-decisions`: audit
what you did *not* argue about.)

I have no basis to predict the answer. SDP output is GPIO off the part and SYSTIM runs from the
internal 25 MHz, which argues the PHY is irrelevant; against that, an i210 with no link can enter
reduced-power states, and "SDP survives them" is an assumption, not a datum. **Mark it assumed.**

**Why this one matters more than a cable does: at FoB1 there may be no `eth1` link at all.** The
X310 is not deploying. If PEROUT needs link, the watermark dies at the remote site for a reason that
has nothing to do with the rework or the cabling, and it dies *silently* — an unarmed-looking comb
that fits noise. That makes this a candidate **deployment blocker**, not a bench detail.

**Cheap to settle, and it does not need the jumper:** plug NewHat's `eth1` into any switch (or
MadHat) so the PHY links, then re-run the comb sweep with nothing else changed. If the comb appears,
the answer is in hand and both other hypotheses are dead. Order it FIRST — it costs one patch cable
and it is the only one of the three that could still bite after the header is proved.

### The one-minute bench test that settles it, and retires an old open risk at the same time

**Jumper the SDP0 header pin to the SDP3 header pin. Arm PEROUT 1 Hz on SDP0 and EXTTS on SDP3.**

- Events appear → the stock output pin emits, the reworked input pin receives, the driver path is
  good, and **every zero above is cabling.**
- No events → the fault is in the part, the rework or the driver, and no amount of cabling helps.

It needs no external hardware, no antenna and no injector. It also happens to be the probe
`i210-t1-sdp-header.md` has been asking for since 2026-09-14: *"SDP2 and SDP3 have never been
verified working on an i210 by this project… Retiring that risk costs one sacrificial card.
Cochran's rework brings the pins out… Then re-run the two probes above."* Bob's rework of
`001b21f04ae4` **is** that experiment, and tonight is its first data point — currently null, but
confounded with cabling, which is exactly what the loopback removes.

## Conditions, for reproduction

- Host NewHat, booted 2026-09-26 21:53 local, kernel `6.18.39+rpt-rpi-2712`, `igb`, PHC
  `/dev/ptp0` = `001b21f04ae4`, `n_pins 4  n_ext_ts 2  n_per_out 2  max_adj 62499999`.
- `eth1` is **DOWN / NO-CARRIER** throughout (the card is not on a network). The PHC and its SDPs
  do not require link, but this is recorded because it has not been separately verified on this
  card and is a candidate explanation for a non-emitting PEROUT.
- **`ts2phc` disabled and not running**; the PHC is free-running. No PHC discipline was active, so
  nothing here depends on a servo state.
- Tools from `main` in `~/tools` (`sdpout.py`, `sdprelease.py`, `sdpin.py`, `require_signals.py`,
  `rtldirect.py`, `radiolock.py`); `ubx.py` pushed during this session with the additions above.
- Locks held: `comb` (bench-wide), `rtl-BBG0`, `rtl-NESDR1` for the sweep; the two dongle locks for
  the antenna check; none for the F9T (it is not in the registry).
- Scripts: `nh_verify.py`, `nh_combsweep.py`, `nh_antcheck.py` on the host under `/home/bob`.

## Correction to my own run, recorded because the claim was printed

`nh_verify.py` printed *"both generators left ARMED — SDP0 1 Hz PPS, SDP1 32 kHz comb"* on a path
where that was **false**: `require_comb_pps` raises on the comb arm and never reaches the PPS arm,
so SDP0 was still `[0 0]` when the line printed. The pin dump on the following line showed
`SDP0=[0 0]` and contradicted it. **A fixed end-of-run message is a claim about state that the run
may not have reached** — the pin dump is the evidence and the sentence was decoration. Same family
as a change notice reporting an intent rather than a verified transition.
