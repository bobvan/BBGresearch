# The i210 is far better documented publicly than the i226

**Researched 2026-09-06.** Graduated from memory 2026-09-25. All sources here are **public**; nothing on
this page derives from restricted material.

## What exists — `github.com/ssmiao/Intel-I210-network-card` (MIT, KiCad)

Described as "a standard PCIe x1 Ethernet Card Using Intel i210 chipset". It contains:

| file | what it is |
|---|---|
| `datasheet/i211-at-1g-base-t-reference-design-schematic.pdf` | Intel **"I211-AT REFERENCE SCHEMATIC"**, LAN Access Division Hillsboro, **doc 511123 rev 1.90, 2012-09-28**. 1G BASE-T copper: MDI + magnetics + RJ45, power (including diode-OR and power mux), decoupling, NVM + NVM lock, PCIe, LED, JTAG, and **SDP0–3 with pin numbers (63, 61, 62, 60)** |
| `datasheet/i210-is-reference-design-schematic(2).pdf` | Intel **"I210-AS/IS REFERENCE SCHEMATIC", doc 490116 rev 1.90** — the SerDes/SFP variant; useful for PCIe, power, clock, NVM and JTAG, not the copper PHY side |
| `datasheet/i210-datasheet-v-3-5.pdf` | the i210 datasheet |
| `PCBV3.0/inteli210AT.sch` + `.kicad_pcb` | a complete **KiCad i210-AT card**, schematic and layout |
| `DOS/FARTHING/Eeupdate.exe`, `NOMNG.bin`, `NCSI.bin` | **EEUpdate plus NVM config images**, with a FreeDOS flashing recipe in the README |

## The i211-AT reference transfers to the i210

The i210 datasheet carries a table covering both the i210 and i211 9×9 QFN packages and states that the
i210 uses a **64-pin 9 × 9 QFN with an exposed pad** — **same package, same family.** Verified pin-by-pin
against the i210's own pinout figure afterwards and it matched 22 of 22 on every pin checked.

## The public datasheet documents the internal NVM properly

Unlike the i226 datasheet, which defers decoupling, power sequencing and magnetics to restricted documents,
the **i210 datasheet carries its internal-NVM sections in full** — description, structures and programming
flows. **The flashless path is a documented, public design option**, which is the substantive reason the
i210 is the easier part to design around.

## Caveats to state before relying on this

1. **Provenance.** The repository's MIT licence covers the uploader's work, **not the Intel PDFs inside**.
   These are 2012 customer-facing reference schematics for a 2013 part, so far less fraught than the
   signed-firmware question on the newer part — **but it is Bob's call, not something to wave through**,
   especially if this heads toward a product.
2. The copper reference is for the **i211**, not the i210. Same package and family; **check the pinout
   rather than trusting it** — which is what the 22-of-22 verification above was for.
3. Also in that repository: an **OCP2PCIe** reference design in KiCad.

## A weaker second hit, recorded so it is not re-researched

`github.com/imagestream/kicad` (MIT) — Raspberry Pi CM4 router boards whose Ethernet sheet places
**WGI210CS** symbols. Promising context (CM4 + PCIe + i210, our exact situation) but **largely unwired**:
the Ethernet sheet is 104 bytes and the PCIe routing uses mini-PCIe slots rather than a soldered i210.
**Not a usable reference on its own.**
