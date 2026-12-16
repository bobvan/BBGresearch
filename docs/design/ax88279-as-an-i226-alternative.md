# AX88279 USB 2.5GbE as an alternative to the i226

**Question.** A BBG node needs one timing part that can emit a pulse-per-second, emit a comb at an
arbitrary frequency, and capture an incoming GNSS pulse — three pin functions at once. The i226
does this with 4 software-definable pins, 2 periodic outputs and 2 external timestamp channels,
which fits pulse out + comb out + GNSS pulse in exactly — with nothing spare. ASIX's
**AX88279** is a USB 2.5GbE controller that advertises IEEE 1588v2. Would it do instead, and free
the Raspberry Pi 5's single PCIe lane?

> ## Short answer: **no. The shipping driver exposes zero timing pins.**
>
> `n_pins = 0`, `n_per_out = 0`, `n_ext_ts = 0`, `pps = 0`, and the `enable` callback is an
> unconditional `-EOPNOTSUPP` stub. The part has a software-visible PTP clock for packet
> timestamping and nothing that reaches a pin.
>
> Even the one open board that *does* get a pulse out of it has only **ONE** bidirectional 1588
> pin — so it could never do GNSS pulse in *and* a comb out simultaneously, which is the whole
> requirement.

## What was examined

Three independent sources, which is what makes this settled rather than a failure to find
something:

1. **The TimeStickV2 open hardware** (`github.com/armando-jp/TimeStickV2`), whose schematic shows
   the AX88279 pinout directly.
2. **ASIX's own documents** — `AX88279_Datasheet_v100` (23 pp), `Product_Introduction_v104`, and
   the product brief.
3. **The shipping driver source** — ASIX `DRIVER_VERSION 4.0.0`, `ax_ptp.c`.

All three agree. That matters because "I could not find a timing pin" is a negative that needs its
bound; here the bound is the driver's own capability structure, which is not a place a feature can
hide.

## The decisive finding: ONE 1588 pulse pin, and it is bidirectional

On TimeStickV2, `GPIO14 (1588_PSS)` pin 46 is the single 1588 pulse pin — net `279_1PPS_IO`. The
board needs **three muxes** (two 74LVC1G3157 plus buffers) and a 3-position DIP switch purely to
route that one pin three ways:

| DIP position | route |
|---|---|
| 1 | `279 → SMA` (pulse out) |
| 2 | `279 ← SMA` (pulse in) |
| 3 | `279 ← GNSS` (pulse in from the on-board receiver) |

**Never two at once.** The only other 1588-named pin is `GPIO15 (1588_TOD)` pin 47, which is a
serial time-of-day output, *not* a pulse — and that board leaves it unconnected, wiring time-of-day
to GPIO6/GPIO7 instead.

So even on the most favourable reading — a board built by someone who wanted timing out of this
part — the AX88279 cannot do pulse-in and comb-out simultaneously. That is the i226's whole
advantage for BBG and it is not a small one.

## The datasheet is worse than silent — it documents no timing pin at all

- **Block diagram.** "PTP 1588" sits *inline in the datapath*: Packet Buffer SRAM ↔ Memory
  Arbiter ↔ COE ↔ **PTP 1588** ↔ XGMAC Core ↔ PHY ↔ RJ-45. **No external pins leave that block.**
  The only signals leaving the chip at all are RJ-45, SPI flash, the USB connector, the 25 MHz
  crystal, and Reset.
- **PTP section text.** "This is only used for saving PTP information, modify timestamp field and
  modify correction field." That is packet timestamping and correction-field update — not
  PHC-with-pins language.
- **Pin table.** GPIO0, 1, 2, 3, 6, 7, 10, 14, 15 are each just "General Purpose I/O N", with no
  alternate functions listed. The functional description even contradicts the pin table: "There
  are 3 general-purpose I/O pins for SPI flash and 2 LED pins."

So the `1588_PSS` and `1588_TOD` labels on TimeStickV2 come from ASIX's TOD Suite documentation or
a reference design, **not from the public datasheet**. Anyone designing from the datasheet alone
would conclude the part has no timing pins, and would be right about the mainline software.

## Settled from the driver source

`ax88279_ptp_clock` in `ax_ptp.c`:

```c
.max_adj   = 100000000,
.n_ext_ts  = 0,
.pps       = 0,
.n_per_out = 0,
.n_pins    = 0,
.verify    = NULL,
.pin_config = NULL,
.enable    = ax_ptp_enable,   /* { return -EOPNOTSUPP; } */
```

**Zero timing pins, and the enable callback is a stub** — shared verbatim with the AX88179A and
AX772D. Only `adjtime`, `adjfine`, `gettime64` and `settime64` are implemented: a software-visible
clock for packet timestamping, exactly as the datasheet says.

**There is no proprietary escape hatch either.** `ax_ioctl.h` defines no TOD, PPS, 1588 or GPIO
command, and the only `gpio` symbol anywhere in the tree is `Pme_gpio_sel` — a power-management
event pin — inside the eFuse programmer structures.

Whatever TimeStickV2's pulse comes from, it comes from the separate `AX88279_Linux_TOD_Suite`
package, which is not this driver and is not public.

**Hypothesis, untested and flagged as such:** the chip has a pipelined RISC core plus SPI flash for
a firmware image. If the pulse is not in the PTP hardware block, it may be **firmware toggling a
GPIO** — which would explain why it needs a special driver-plus-firmware suite rather than being a
datasheet feature. If that is what it is, jitter would be far worse than a hardware periodic
output, and a clean 50 kHz comb is almost certainly unreachable. Nothing here confirms it; it is
the reading that fits the evidence.

## Addendum 2026-12-15 (Hardy): the pulse is a hardware 1 PPS with a settable width, and its PERIOD is fixed

Bob asked whether the part can put out any frequency other than 1 PPS, i.e. a comb. **No, as far as the register map in
ASIX's own driver shows** (driver 4.0.0, `ax_ptp.c` and `ax_ptp.h`; the current 4.2.0 of 2026-10-13 was not examined).
What the earlier reading above missed is that the driver does program a pulse output, just not through the PHC's
pin interface:

- **Each chip has a PPS enable bit** in its timer block: `AX_PTP_LCK_CTRL0_PPS_EN` (`PTP_LCK_PPS_EN` on the AX88279A),
  and the per-chip `ptp_pps_ctrl()` sets or clears a single bit (AX88179A: bit 24 of PBUS 0x1894; AX88279: bit 14 of
  0xF8C8). The driver turns it on at link-up and off at link-down.
- **The only other pulse register is its HIGH TIME:** `AX_PTP_PPS_ACTIVE_TIME` / `PTP_LCK_PPS_ASSERT_TIME`, written
  with 0x1DCD6500 = **500,000,000 ns**. So the pulse asserts at each rollover of the timer's seconds and stays high for a
  set number of nanoseconds. **There is no period register:** the period is the timer's second.
- `TIMER_PERIOD` (written 10 or 8) is the timer's **increment per clock** (10 ns or 8 ns, with a fractional `ADDEND`
  for rate trim), not a pulse period.

So the hypothesis above that the pulse is **firmware toggling a GPIO is NOT supported** for the AX88179A and AX88279:
it is generated by the timer hardware, enabled by a bit. The AX88279A differs: its `ptp_pps_ctrl(enable)` does nothing
and disable sends a vendor "PTP software mode" STOP command, so its PTP runs under on-chip firmware; it uses the same
500 ms assert-time register. [M from source, not from a chip: the register map was READ in ASIX's driver; no pulse was scoped on any of these chips.]

**What would make a comb, and why not to:** forcing `TIMER_PERIOD` (ns per clock) far above its true value would make
the timer roll its "second" faster, so the pulse would come out at (clock rate × increment) / 1e9: 32 kHz would need an
increment of 320,000 ns per 10 ns clock. That would turn the PHC into a comb generator and stop it being a clock, and
the field's width and the chip's behavior with such a value are unknown [A, untested]. A comb is better made elsewhere
(the board's clockgen, the Pi's PIO, or the i210/i226).

## Reference: a plain 25 MHz crystal

TimeStickV2 fits an **ABM3-25.000MHZ-D2Y-T — 25 MHz, ±20 ppm quartz**, and ASIX specify a "Single
25 MHz Crystal clock source". Fine while PTP-disciplined; poor for holdover, and short-term
stability is a crystal's. Compare the i226, which is also a single 25 MHz crystal part
(see [../reference/i226-clocking-and-synce.md](../reference/i226-clocking-and-synce.md)) — so this
is not a point of difference, just a point not to assume away.

## Driver maintenance: out-of-tree

`ax_usb_nic.ko` ships from ASIX's `AX88279_Linux_TOD_Suite`, "Linux kernel up to 6.14.x Driver,
Version 4.1.0" — **not mainline**. That is the same DKMS maintenance burden that broke across the
6.12 → 6.18 kernel churn on the research host. A part whose timing capability exists only in an
out-of-tree vendor module is a part whose timing capability disappears on a kernel upgrade.

## What is genuinely good about it

Recorded because the verdict above should not be read as the part being bad:

- **USB rather than PCIe.** It frees the Pi 5's single PCIe lane and is hot-pluggable. For a design
  that wants a camera, an NVMe or a second radio on that lane, that is a real advantage.
- **BBG does not need 2.5GbE throughput**, so the part is not oversized for the job.
- The chip claims IEEE 1588v2 and 802.1AS, ordinary and boundary clock, one-step and two-step.

**And USB is not itself a timestamping problem** — this is worth stating because it is the
objection people reach for first and it is wrong. 1588 timestamps are captured *in NIC hardware*,
so USB latency delays the *delivery* of a captured event, not the accuracy of its value. Where USB
jitter does hurt is reading and setting the clock from the host. The reason to reject the AX88279
is the missing pins, not the bus.

## Related

- [lan743x-as-an-i210-alternative.md](lan743x-as-an-i210-alternative.md) — the other alternative
  surveyed, and the mirror-image result: Microchip's part has the *outputs* but the mainline driver
  refuses the *input*, so it is a patch rather than a rebuild. Both surveys ended at the driver,
  not the silicon, which is the pattern to expect.
- [../reference/i225-i226-interchange-and-signed-nvm.md](../reference/i225-i226-interchange-and-signed-nvm.md)
  — why the incumbent stays the incumbent.
