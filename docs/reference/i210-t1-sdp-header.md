# The I210-T1's SDP header, measured

**2026-09-14.** The retail Intel Ethernet Server Adapter I210-T1 carries a 6-pin (2×3, 0.1″)
header exposing some of the controller's Software Definable Pins. The published sources
document **only two of the six pins**, and both leave the rest explicitly open:

- Richard Cochran's [i210-rework](https://linuxptp.sourceforge.net/i210-rework/i210-rework.html)
  gives pin 2 = SDP0, pin 3 = GND, pin 4 = SDP1; pins 1, 5, 6 are "?".
- jclark's [pc-ptp-ntp-guide](https://github.com/jclark/pc-ptp-ntp-guide/blob/main/pps-nic.md)
  carries a TODO: *"Top left is probably GND. Bottom right might be SDP2. Bottom left is
  probably not GND."*

This closes it by measurement. **Numbering is across the short axis first, then down**, with
the RJ45 to the left.

| pin | position | signal | established by |
|---|---|---|---|
| 1 | top-left | **GND** | DMM continuity to bracket |
| 2 | top-right | **SDP0** | PPS applied, timestamped by EXTTS on SDP0 |
| 3 | mid-left | **GND** | DMM continuity to bracket |
| 4 | mid-right | **SDP1** | PPS applied, timestamped by EXTTS on SDP1 |
| 5 | bottom-left | **not any SDP** | 1 kΩ to GND; PPS at 2.36 V invisible to all four SDPs |
| 6 | bottom-right | **`NVM_SI`** (i210 pin 12) | traced to W25Q16JV pin 5 (flash DI); see below |

**So the card gives two usable SDPs, not four** — pins 5 and 6 are a flash-security jumper,
not SDPs at all. jclark's guess that bottom-right might be SDP2 is **wrong**: it is `NVM_SI`.

## Why pin 6 was not tested

It reads **60 Ω one way and −2 Ω with the leads reversed**. A resistor reads the same both
ways; asymmetry means a junction or an actively driven node, and a negative reading means
current is leaving the pin into the meter. Either an output transistor holding it low, or a
49.9 Ω series termination into a pin driving low. Driving 2.5 V into 60 Ω is **42 mA**, far
above the SDP rating.

The safe test, not yet run: 3.3 V through **10 kΩ**, limiting current to ~0.33 mA regardless
of what is on the other side. Too weak to overcome pin 5's 1 kΩ pull-down, but ample for a
high-impedance input.

## Pin 6 identified: it is `NVM_SI`, the flash-security strap

**Traced on the board 2026-09-15 (Bob):** header pin 6 goes to **pin 5 of a Winbond
W25Q16JVNIQ**, a 2 MB SPI flash. On the WSON-8 package pin 5 is **DI** — the flash's data
*input*.

The i210 datasheet (333016 rev 3.7) names its NVM pins from the **flash's** perspective, which
is the opposite of the natural reading and worth stating plainly:

```
NVM_SI    pin 12    T/s   Output   Connect this lead to the input of the Flash.
NVM_SO    pin 14    T/s   Input    Connect this lead to the output of the Flash.
```

So header **pin 6 = i210 pin 12 = `NVM_SI`**, an output driving the flash's DI. That explains
the electrical signature that stopped us probing it: **~60 Ω, asymmetric, sourcing current** is
a driven SPI line, not a floating GPIO.

### What shorting pins 5 and 6 does

Table 2-1 lists `NVM_SI` with an external `PD/PU` and footnote 4:

> **"When pulled up, Flash security features are enabled."**

`NVM_SI` is the **`SECURITY_EN` strap**. Pin 5's 1 kΩ to ground is the provisioned pull-down,
so **the jumper disables NVM security**. §3.4.3 gives the intent:

> "By disabling the `SECURITY_EN` strapping option, the iNVM lines left blank become writable
> again… useful for fixing iNVM values that were programmed wrongly, or if boards are resold to
> a third party who wants to further customize the iNVM. For example, the third party might
> want a different MAC address or device ID."

And §3.3: with an invalid NVM Validity field or no Flash detected, auto-load from Flash is not
performed — the blank-NVM fallback that the Intel support forums describe reaching with this
same jumper.

### Why this matters to BBG more than the pinout does

The custom-board option for the **i225/i226 was blocked by an RSA-signed 1 MB NVM image** that
cannot be synthesised ([[i225-vs-i226-and-nvm]] in memory). The i210 instead has a **documented
Intel mechanism for precisely our case** — a third party programming their own MAC and device
ID. With flashless iNVM operation, a custom BBG HAT needs no signed image and no flash chip.

**Three cautions.** It is a **reset-time strap**, so jumper before power-up. The datasheet says
`SECURITY_EN` must be **re-enabled after** an iNVM write cycle. And this is the pin that bricks
cards: security off plus a bad write is how boards end up needing an external SPI programmer.

> **A distinction this project had blurred:** memory records the i210 as needing "NO external
> flash (iNVM flashless)". That is true as a *capability*. **This card nonetheless carries a
> W25Q16JV.** Flashless-capable and shipped-flashless are different claims.

## Method — and the control that makes the nulls mean anything

Two complementary probes, because a pin that cannot be driven as an **output** may still work
as an **input**:

1. **Self-labelling outputs.** Arm two PEROUT channels at deliberately distinct frequencies
   (1 Hz and 4 Hz) so a pin identifies *which* channel it carries, not merely that it is
   active.
2. **EXTTS input detection.** Apply a PPS to one header pin at a time and see which SDP
   timestamps it.

**The first four EXTTS runs all returned zero, and none of them were trustworthy**, because
the detector had never detected anything — a broken detector and a genuine null are
indistinguishable. Moving the PPS to pin 2 produced 24 events in 12 s: 2 per second (both
edges), pulse width 5.000 ms with no spread, period 0.999970 s.

That period is itself a cross-check. It implies **+29.7 ppm**, against **−30.3 ppm** measured
hours earlier by differencing the free-running PHC against the system clock — two unrelated
routes to the same oscillator agreeing to a part in 10⁴. Only after that did the pin-5 null
become a result.

> Adding the pin-4 run gives a *negative* control for free: with the PPS on pin 4, SDP1
> reported and **SDP0 reported nothing**. The input path has no crosstalk and no sticky
> routing — unlike the output path below.

## Two driver behaviours found along the way

### `TSSDP` routing is cumulative, and `off` does not release a pin

`igb_pin_perout()` sets `ts_sdp_en[pin]` and **never clears the bit for any other pin**; the
PEROUT disable path (`on == 0`) touches only `TSAUXC`. Setting a pin's function to
`PTP_PF_NONE` does not help either — `pin_set` only calls the driver's `verify()`, which
touches no hardware.

**Consequence: muxing a channel onto a different pin ADDS an output rather than moving it.**
This produced a genuinely confusing observation — SDP2 and SDP3 were armed at 1 Hz and 4 Hz,
and those frequencies appeared on the *SDP0 and SDP1* header pins, because those pins were
still routed to channels 0 and 1 from an earlier arming.

The only code path that clears the bit is `igb_pin_extts()`:

```c
/* Make sure this pin is not enabled as an output. */
tssdp &= ~ts_sdp_en[pin];
```

...and it runs only when an EXTTS channel is actually **enabled** on that pin. Hence
`sdprelease.py`: mux to EXTTS, enable, disable, drop to NONE.

### EXTTS needs the **v1** ioctl, and both edges are timestamped

`PTP_EXTTS_REQUEST2` forces `PTP_STRICT_FLAGS` on and rejects a request with no edge bit.
This `igb` (kernel 6.18.39) rejects any flag beyond `PTP_ENABLE_FEATURE`, so v2 gives
`EOPNOTSUPP` with an edge and `EINVAL` without one — **a dead end in both directions**. The v1
`PTP_EXTTS_REQUEST` passes flags through and works.

Because `PTP_RISING_EDGE` is rejected, **both edges are timestamped**: budget 2 events per PPS,
and compute the period from every *other* event. Taking consecutive gaps instead reports
`period − pulse width`, which looked like a 5000 ppm clock error until the arithmetic was
checked.

> This partially contradicts the claim in memory that the i210 "does single-edge EXTTS
> natively" (from the driver's `supported_extts_flags`). **Measured here: it does not**, at
> least on this kernel. Worth resolving before the design depends on it.

## What this means for a custom i210 board

The two-SDP limit is a property of **this card**, not of the controller — Intel's own
reference design routes all four SDPs to an 8-pin header (`CONN8`: SDP0/8, SDP1/6, SDP2/4,
SDP3/2, alternating with grounds). A custom board can have all four.

**But SDP2 and SDP3 have never been verified working on an i210 by this project.** They were
armed, `igb` accepted the request without error, and no output was observed anywhere
reachable. On the T1 that is fully explained by the pins not reaching the header — yet "not
routed on this card" and "does not work" are indistinguishable from outside, and a board
design that assumes four working SDPs is resting on the untested case.

**Retiring that risk costs one sacrificial card.** Cochran's rework brings the pins out; the
chip pins are **SDP0 = 63, SDP1 = 61, SDP2 = 62, SDP3 = 60**. Then re-run the two probes above.

Three consequences for a three-signal BBG clock — PPS out and comb out to the injector, plus
PPS in for `ts2phc`:

- **A stock I210-T1 cannot do all three.** Two SDPs, three signals. This is why the research
  host's PHC ran free, 800 s from UTC: there was no pin for the GNSS PPS, not a missing config.
- **`--align` is mandatory** on every PEROUT ([the i210 PEROUT reference](perout-on-the-i210.md)).
- **50% duty is the only option** — `PTP_PEROUT_DUTY_CYCLE` returns `EOPNOTSUPP` on `igb`, so a
  comb from this part is odd-harmonics-only.

## Tools

`phcout.py` (PEROUT, aligned by default), `sdprelease.py` (the EXTTS trick to genuinely
release an output), `extsee.py` (EXTTS listener with pulse-width and period reporting). All on
the measurement host; none are in this repo yet.
