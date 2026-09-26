# LAN7430/LAN7431 as an alternative to the i210

**2026-09-19.** Can Microchip's LAN743x do the SDP tricks we do on the i210 — a comb and a pulse
out of PEROUT, and a GNSS 1 PPS in via EXTTS?

> ## Short answer: **the outputs yes, the input no.**
>
> `PTP_PF_PEROUT` is supported on any GPIO. **`PTP_PF_EXTTS` is refused by the mainline driver
> on both parts** — and EXTTS is how `ts2phc` gets the GNSS pulse into the PHC. Without it a
> LAN743x clock cannot be disciplined from GNSS at all.
>
> **The silicon can do it; the driver will not.** That makes it a patch, not a rebuild — but it
> is a patch that has to exist before the part is designed in.

## The gate, quoted

`drivers/net/ethernet/microchip/lan743x_ptp.c`, the `verify` callback:

```c
switch (func) {
case PTP_PF_NONE:
case PTP_PF_PEROUT:
        break;                        /* allowed */
case PTP_PF_EXTTS:
        if (!adapter->is_pci11x1x)
                result = -1;          /* REFUSED on LAN7430/LAN7431 */
        break;
case PTP_PF_PHYSYNC:
default:
        result = -1;
}
```

`is_pci11x1x_chip()` matches PCI device IDs **A011/A041** — Microchip's PCI11x1x PCIe-switch-plus-
Ethernet family. The LAN7430 and LAN7431 have their own IDs and are therefore **false**. The
driver advertises `n_ext_ts = 8`, but every attempt to assign a pin to `PTP_PF_EXTTS` fails
verification, so the capability is unreachable.

**The hardware is not the limitation.** Datasheet DS00002631G:

> *"A 1588 Clock Events sub-module provides … timestamp related GPIO event generation. **GPIO
> pins can be used to trigger a timestamp capture when configured as an input**, or output a
> signal based on a 1588 Clock timer compare event."*
>
> *"**1588 GPIOs** — This block provides for **time stamping GPIO input events** and for
> outputting clock comparison-based interrupt status."*
>
> *"**Each GPIO has the ability to be used as a 1588 input or output.**"*

So this is the same shape as the `igc` PPS work already in our record — silicon capability that
the stock driver does not expose, fixed by a patch we wrote once before.

## Side by side

| | **i210** (`igb`) | **LAN7430** (`lan743x`) | **LAN7431** (`lan743x`) |
|---|---|---|---|
| pins | 4 SDPs | 4 GPIOs, **multiplexed with PHY LEDs** | **12 GPIOs** |
| PEROUT channels | 2 | 2 | 2 |
| **EXTTS** | **2, working** | **refused by driver** | **refused by driver** |
| `max_adj` | ±62,499,999 ppb | **±31,249,999 ppb** | ±31,249,999 ppb |
| `pps` capability flag | 1 | **0** | 0 |
| `PTP_PEROUT_DUTY_CYCLE` | `EOPNOTSUPP` | untested | untested |
| Ethernet PHY | **integrated** | **integrated** | **external RGMII/MII required** |
| flashless operation | iNVM | integrated OTP, or external EEPROM | same |

## What each difference costs us

**EXTTS is the showstopper for a sky-view clock.** BBG needs three pins: PPS out and comb out to
the injector, and the GNSS PPS *in* for `ts2phc`. The LAN743x supplies the two outputs and not
the input. Note the consequence is narrower than it looks: **an indoor clock disciplined over PTP
by `ptp4l` never uses EXTTS**, so the part would serve there. But splitting the fleet across two
NICs contradicts the BBG clock definition in `CLAUDE.md` (*What BBG is*), whose whole point is
that every clock carries the same
timing chain and only GNSS+PoE differ.

**`max_adj` halved, and it cuts both ways.**

- *Against*: the deliberate crystal offset for [PHY spur steering](steering-the-phy-spurs.md)
  spends the same budget. With a good TCXO the available offset falls from ~±60 ppm to ~±28.75.
- *For*: the [SYSTIM tick-quantization null](systim-tick-quantization-of-the-comb.md) needs
  **64 ppm** of correction to reach `f_m → 0`, and the i210's ±62.5 ppm clears that by only
  **2.4%** — a margin we flagged as uncomfortably close. At ±31.25 ppm it is clear by **2×**.
  The hazard we were relying on a thin margin to avoid becomes structurally unreachable.

**12 GPIOs is a genuine advantage** — but only on the LAN7431, which needs an **external RGMII
PHY**. That is a real board cost against the i210's and LAN7430's integrated PHY, and it adds a
second clocked device next to the antenna feed, which the 156.25 kHz raster work says is exactly
what we are trying to have less of. **The LAN7430's 4 GPIOs are multiplexed with the PHY LEDs**,
the same class of constraint as the i210's SDP strapping.

**Flashless is parity, not an advantage.** The i210's iNVM was a decisive argument against the
i226; the LAN743x has integrated OTP "for EEPROM displacement", so neither part needs external
flash.

## Recommendation

**Do not design it in on the strength of 12 GPIOs.** The pin count is the visible difference and
the EXTTS gate is the one that decides it.

Two things would change the answer, in order:

1. **Write and test the EXTTS patch on an evaluation board first** (EVB-LAN7431-EDS exists and
   brings GPIO headers out to SMA). Until a GNSS PPS has been timestamped by a LAN743x under
   Linux, the part cannot be costed. We have done this class of patch before on `igc`, so the
   risk is schedule rather than feasibility.
2. **Verify duty-cycle support.** The i210 refuses `PTP_PEROUT_DUTY_CYCLE`, which turned out to
   matter — duty controls even-harmonic content and therefore raster collisions. If the LAN743x
   supports it, that is a real advantage and currently the only one that is not cancelled by
   something else.

Until then the i210 remains the part we can build with, and this document is the reason why
rather than an unexamined default.

## Related

[ax88279-as-an-i226-alternative.md](ax88279-as-an-i226-alternative.md) — the other alternative
surveyed, and the mirror image of this one. ASIX's part has no timing pins in its shipping driver
at all (`n_pins = 0`), and even the one open board that gets a pulse out of it has a single
bidirectional pin, so it can never do pulse in and comb out at once. **Both surveys ended at the
driver rather than the silicon** — which is the pattern to expect, and the reason a pin count in a
datasheet is not a capability.
