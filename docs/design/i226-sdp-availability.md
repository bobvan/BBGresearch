# i226 SDP availability — and why a documentation search got it wrong

> **⚠ SOURCE RESTRICTION.** The detailed strap-pin assignments, pull-up values and datasheet wording behind
> this page come from **Intel CNDA documents** and **must not** appear in this repository, which is intended
> to become public. What follows is deliberately limited to **design-level conclusions** and to
> **measurements we made ourselves**. The restricted detail stays in the memory store and `NOTES/`.
>
> **Consequence for the memory cleanup: `i226-strapping-and-sdp3` must KEEP its index line.** Its content
> cannot fully graduate here, so un-indexing it would make CNDA-sourced detail unreachable rather than
> relocated.

Graduated in part from memory 2026-09-25.

## The i226 has no SDP strapping hazard — unlike the i210

On the **i210**, SDP1 doubles as a **power-up strap** (public i210 datasheet), which is a real design
hazard: a pin you intend to drive is sampled at reset. **No i226 SDP is a strapping pin.** Instead two of
the i226's SDPs are multiplexed with **JTAG**, and the JTAG controller holds itself in reset when its reset
pin is left open — so **leaving that pin unconnected makes the SDPs simply work.** Cleaner than the i210 in
this specific respect.

The i226 does have straps, but they sit on the SPI-flash and JTAG output pins rather than on any SDP. One of
them is the same *class* of hazard as the i210's PCIe-disable strap — just not on a pin we want for timing.

## SDP3 IS bonded out — measured, and it overturned a documentation-based conclusion

**Our own measurement, 2026-09-08:** a PEROUT on pin index 3 drove a **clean 500 kHz square wave on the
TimeHAT's spare U.FL**. The register bits reach a physical pad.

That **retracted** a conclusion reached by documentation search a few days earlier. That search was
thorough — thirteen PDFs, every hardware document — and found SDP3 in none of the pin tables, none of the
reference material, and only in a software manual. The conclusion drawn was *"SDP3 has registers but no
documented package pin."*

> **The transferable lesson: documentation absence is not hardware absence.** A negative from a document
> search is a statement about the documents. SDP3 is almost certainly multiplexed onto a pin listed under
> another name — exactly as two other SDPs are multiplexed with JTAG — so the search was looking for a
> label that was never going to be there. **A two-minute measurement settled what thirteen PDFs could
> not.**

## What it changed, and what it did not

The retracted reading had two consequences that are now void: that the cross-clock measurement plan (which
wanted a second timestamp input) was impossible on the i226, and that TimeHAT's advertised spare U.FL
contradicted its own specification. Both dissolve — the pin is real.

**It does not change the i210 choice**, which rests on the signed-NVM supply question rather than on SDP
count. It removes a supporting argument, not the decision. **The i210 does keep four documented SDP pins**
(public datasheet), which remains a genuine advantage.

## Status of the NVM blocker

Bob subsequently obtained a document set that **includes the signed NVM image**, so the firmware-supply
obstacle described elsewhere no longer applies. **A custom i226 board is viable again** — the remaining
choice is about SDP count and oscillator, not about document access.
