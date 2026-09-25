# An i225 schematic transfers to an i226 — but the part needs a signed NVM image

**Researched 2026-09-06 from the public combined I225/I226 datasheet plus a public forum teardown thread.**
Graduated from memory 2026-09-25. Nothing here derives from restricted material.

## For board design the two parts are interchangeable

- **Same package:** a 56-pin, 7 × 7 mm VQFN, 0.4 mm pitch, exposed pad — with **one shared pin table and
  one pinout figure**, no per-part variants.
- Searching the whole datasheet, only **two** differences exist: **IEEE 802.3az EEE (i226 only)** and
  **ultra-low power at cable disconnect, 18 mW (i226 only)**. Both are feature/firmware level, not layout.

> **So an i225 schematic is directly usable for an i226 design.**

Two caveats. The datasheet notes that i225 v1 (B1 stepping) reaches 2.5 GbE only on select switches and
routers — the known early-i225 link-stability problem, fixed by the i226 C-step — so **an old i225 schematic
may carry workarounds that are now unnecessary.** And **firmware/NVM does not transfer**: the device IDs are
i226-specific (0x125B LM, 0x125C V, 0x125D IT, 0x5503 LMvP).

## The real obstacle is the signed NVM, not the schematic

The part **requires an external SPI flash, 1 MB minimum** (2 MB if an option ROM is wanted), and one block
is a **"Secured Image" protected by an RSA signature** — a header, a ~364 KB firmware module for the
embedded controller loaded at power-up, and a PHY module loaded by the PHY cluster.

> **That block cannot be synthesised.**

The **unsigned** parts — the legacy EEPROM blocks holding MAC, device and subsystem IDs — **are**
user-writable. So the signed blob must come from Intel under NDA or be copied from an existing part, while
the configuration around it can be written freely. **Whether reusing an Intel-signed image on one's own
board is licensed is a question for Bob, not a technical detail.**

A public forum data point confirms both the requirement and a concrete BOM part: someone dumped a working
image from an i226-V board — 1024 kB, from a **Winbond W25Q80DV** (8 Mbit).

## Availability of open designs: essentially nil

- Intel's reference schematic and design checklist are **NDA-only**, needing a developer-zone premier
  account and a business email. The public datasheet repeatedly defers to them for decoupling, power
  sequencing and magnetics.
- The one open i225 schematic the forum thread cited is **gone — 404, and the account no longer exists.**
  No mirrors or forks findable.
- **No Time Appliances Project repository carries i226 hardware:** TimeNIC publishes only its driver,
  TimeStick uses a different part entirely, and Switchberry is a switch.

## Consequence for the plan

Designing the i226 down to the chip is **more than schematic work** — it needs a **signed firmware supply**
as well. Three routes, cheapest first:

1. **Ask the Time Appliances Project.** TimeHAT is theirs, openly documented, and they publish the driver
   fix. A schematic or a variant is a cheap email.
2. **Request NDA access.** Unblocks everything properly, and is worth doing anyway if this heads toward a
   product.
3. **TimeHAT as the i226 carrier plus a BBG mezzanine.** The objection that modifying TimeHAT is as much
   work as a new board does not apply to a mezzanine, which is a separate board rather than a modification.

**Status:** Bob subsequently obtained a document set that includes the signed image, so this blocker no
longer applies in practice. **The reasoning is kept because the licensing question it raises is unresolved**
and would return for anyone reproducing the design.
