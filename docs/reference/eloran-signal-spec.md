# eLoran signal specification — reference

## Primary source

**Helwig, A., Offermans, G., Stout, C., Schue, C. (UrsaNav):
"eLoran System Definition and Signal Specification Tutorial."
International Loran Association, ILA-40, November 2011.**

Cached in the fleet document library as `ursanav-ila40` (group `bbg`); retrieve the local
path with `doclib path ursanav-ila40`.

**Not committed here deliberately.** It is a third-party vendor document and this repository
is intended to become public, so the PDF stays in the shared cache and only the citation
lives in the repo. That is the same rule applied to datasheets and standards elsewhere in
this project.

## Why it matters to this work

eLoran is the comparison baseline for terrestrial timing — high power, low frequency, hard
to jam, excellent for time and coarse for position. This tutorial is the closest thing to a
consolidated signal specification in open literature, covering:

- **Loran pulse shape** and the timing-control regime, which is what determines whether a
  receiver can resolve the third-cycle crossing rather than a pulse envelope
- **The Loran Data Channel**, the mechanism by which corrections and integrity information
  ride the signal
- **eLoran versus Loran-C** — what the "e" actually adds, which matters because the Chinese
  chains this project can observe are Loran-C being upgraded rather than clean-sheet eLoran
- Service-provider architecture split into core service and application service, which maps
  onto the distinction this project draws between a transmitter's own timing and the
  differential corrections a local network supplies

## Where it connects

- Chain observations and the attempt to detect GRI 6780 from Vietnam and Hong Kong are in
  the retracted [Hanoi survey](../measurements/2026-09-07-hanoi-lf-mf-survey.md); a
  detection attempt done properly will need the pulse-shape and cycle-identification detail
  from this document.
- Antenna design for the 100 kHz band is in the
  [LF loopstick guide](lf-loopstick-guide.md).
- Measured European reception, including Anthorn's GRI 6731 at 41 dB in London, is recorded
  in the project's LF survey notes.

## Status

Skimmed, not yet worked through. When an eLoran reception attempt is next scoped, the
pulse-shape and timing-control sections are the ones to read first — cycle identification is
the whole problem, and an envelope detection without it is not a timing measurement.
