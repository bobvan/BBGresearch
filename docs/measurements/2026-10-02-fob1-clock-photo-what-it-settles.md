# The FoB1 clock, photographed: what a picture settles and what it cannot

*Caleb, 2026-10-02. Photo by Bob of the clock running at FoB1 that morning; reading by
me; Bob confirmed the reading correct the same day. Written so the evidence behind one
abstract sentence survives outside a transcript.*

![NewHat at FoB1, 2026-10-02](../images/2026-10-02-newhat-fob1-clock.jpeg)

`docs/images/2026-10-02-newhat-fob1-clock.jpeg` — 960 × 1280, 360 kB. The whole clock on
its 8½ × 11 in (216 × 279 mm) base, on a kitchen counter at FoB1. **Privacy check before
committing:** no position, no address, no credentials, nothing but hardware and a countertop;
the site is identified only by its FoB label, which is the publishable form.

## Why it was taken

The abstract claimed the watermark joins the received signal *"within a few centimeters of
the antenna's feedpoint."* A reviewer pass flagged that as a specific physical claim that had
to be true, and I could not verify it from the record alone. Bob supplied the photo and the
fact that the whole unit sits on one 8½ × 11 base. The photo answers the question and gives the
scale for a bound; both now stand in the abstract as:

> The clock is one unit on a 216 by 279 mm base: a GNSS antenna and timing receiver, the
> disciplined clock whose output pins emit the watermark, the resistive injection network, and
> the receivers. The whip antennas terminate directly on the injection network and the
> receivers mount directly on it, so the watermark joins the received signal within a few
> centimeters of the antenna's feedpoint and no RF path on the base exceeds 2 ns of
> propagation.

**The bound's arithmetic.** Base diagonal = √(216² + 279²) = 353 mm. In free space that is
1.18 ns; in coax at a velocity factor of 0.66 it is **1.78 ns**. Bob's instinct was "1 ns
corner to corner"; a reviewer who checks will check in coax, so the abstract says **under
2 ns**. No RF path on the base is as long as the diagonal, so the bound is loose.

## What the photo identifies with confidence

| component | where in the frame | basis |
|---|---|---|
| GNSS timing antenna | black puck on a green scalloped ring, left of center | shape; pigtail runs from it |
| F9T (u-blox ZED-F9T) enclosure | extruded aluminum box below the antenna, SMA on its end | the antenna pigtail lands on it |
| NewHat (Raspberry Pi 5) | board at lower left, blue tape **"HN"** | label |
| i210 NIC on its PCIe adapter | vertical green card standing on the Pi, heatsink and fan in front | Bob's "hard to see" — the fan hides most of it |
| resistive splitter / combiner boards | small green PCBs, three SMA each, center and top-center | form; they sit directly under the whip card |
| RTL-SDR Blog V3 (BBG0) | silver dongle, right of center, *"RTL-SDR.COM V3"* | label |
| NooElec NESDR SMArt v5 (NESDR1) | black dongle, far right, *"nooelec SMArt"* | label |
| the two whips | telescoping, on a white vertical card, yellow zip ties; **left visibly longer than right** | matches the record: 72 cm on the L leg, 14.4 cm on the U leg |
| PEROUT feeds | tan RG-316 pigtails from the NIC card to the combiner boards | routing |
| USB Wi-Fi dongle antenna | black stub with a hinged base, lower right | label *"WiFi AC"*; not in any RF path of ours |

## What the photo traces

- **Whip → combiner → receiver, with nothing in between.** Each whip base comes down the
  card to an SMA on the combiner board directly beneath it, and each dongle screws straight
  onto its combiner's output. **This is the fact the "few centimeters" sentence rests on**, and
  it is the one thing a document could not have established as firmly as a photograph.
- One pigtail from the NIC runs to the splitter at top center — read as **SDP1's comb dividing
  into the two legs**. A second pigtail goes to the L-leg combiner — read as **SDP0's PPS cabled
  to one leg only**, as the 2026-09-30 topology records (BBG0/L: comb via 20 dB pad + PPS, no
  pad; NESDR1/U: comb via 15 pF, no PPS).
- Thick black USB from each dongle, coiled, back to the Pi's USB ports — the sample path,
  whose latency does not enter a timestamp (the watermark is inside the samples).

## What the photo cannot resolve — taken from the record instead

| not resolvable from this frame | why | where the answer lives |
|---|---|---|
| which pigtail is SDP0 and which SDP1 | two identical RG-316 runs | `newhat-sdp-map`, the 09-30 topology |
| where the **20 dB pad** and the **15 pF capacitor** sit | an in-line SMA barrel and a small adapter are plausible near center, but the coiled USB cables cover that region | `2026-09-30-u-leg-capacitor-fixes-the-rail-and-uhf-appears.md` |
| two combiner boards or three | the center board is partly hidden | the 09-30 topology (one splitter + two combiners) |
| the F9T's PPS run to ~~SDP2~~ **SDP3** *(corrected 2026-10-19, measured; see the addendum)* | not distinguishable from the other thin cables | ~~`fob1-bringup-checklist.md`~~ the addendum below |

**The division of labor this illustrates:** a photograph is good at *"is this physically
arranged the way the document says"* and gives geometry for free; it is bad at *"which of two
identical cables is which."* Topology shape and scale came from the photo; the assignments
came from the record. If pad or capacitor position ever matters for a claim, a second photo
from the right-hand side with the USB loops moved would settle them in one frame.

## What this does NOT establish

- That the 20 dB pad and 15 pF capacitor are where the record says — unverified by this
  photo (see above); the record's pad values have disagreed with the bench three times in four
  days, so this remains "a claim until stepped."
- Any electrical length. 2 ns is a geometric bound on propagation across the base, not a
  measurement of the injection path delay (that is **+19 ± 20 ns**, `require_signals`, and
  includes the drivers).

## Addendum 2026-10-19 (the lead): the originals, the attic install, and the TP1 wire

*Bob supplied four original photos on 2026-10-19. Committed with all metadata stripped
losslessly: the EXIF, XMP and MPO extras are gone and the decoded pixels are byte-identical to the
originals. **The originals carried GPS position tags**, which are a NEVER row; none of that
survives. Capture times below are from the originals' metadata, in local time. Privacy check: no
address, no plate, nothing on the stored boxes beyond retail brand names; the site is named by its label and room
type only.*

| file | captured | shows |
|---|---|---|
| `2026-10-01-newhat-fob1-clock-countertop.jpeg` | 10-01 09:22 | full-resolution original (4284 × 5712) of the photo above, on a granite countertop before install |
| `2026-10-01-newhat-fob1-attic-wide.jpeg` | 10-01 11:14 | the clock as installed in the FoB1 attic, on the plywood deck, whips vertical |
| `2026-10-01-newhat-fob1-attic-closeup.jpeg` | 10-01 11:14 | the same, closer: the F9T front panel and the NIC card |
| `2026-10-01-newhat-fob1-attic-overhead.jpeg` | 10-01 11:15 | overhead: combiner boards, both dongles, the Pi |

**The date.** The image above is named 2026-10-02 and described as taken "that morning". The
original's capture time is **2026-10-01 09:22** local, so 10-02 is the day it was committed, not
the day it was taken. The file name is left as it is; it is referenced elsewhere.

**What the full-resolution frames settle that the 960-pixel copy could not:**
- **The F9T is an EVK-F9T**, not a bare module in a box. The close-up shows its front panel
  (the I²C/SPI slide switch, the **TP1** LED and **RF IN**), matching the EVK-F9T-20 user guide
  (doclib `EVK-F9T-UserGuide-UBX-21040453`).
- **A three-wire lead (white, maroon, black) leaves the EVK's 14-pin front connector** and runs to
  the NIC card. That connector carries pin 7 EXTINT and pin 8 TP1 (user guide, Table 4). Bob,
  2026-10-19, from these photos and memory: **EXTINT, TP1 and ground are twisted together** on
  the run to the i210's SDPs. The photo shows the lead; the twist is his account.

**TP1 lands on SDP3. MEASURED 2026-10-19 00:40Z** on NewHat (card 001b21f04ae4). SDP3 was
armed as EXTTS chan 0 for 12 s with `tools/sdpin.py` and released afterwards. It recorded 24
events: pulse width **10.000 ms** (the TP1 width set in RAM on 10-09), period 1.000000 s, rising
edge at the PHC's second to the nanosecond. SDP0/SDP1 were unchanged (2 0 / 2 1), bbgld stayed
LOCKED, and the EXTINT rows ran unbroken through the read. So the record's "F9T PPS → SDP2" was
wrong for FoB1; SDP2 is unwired.

**Why it matters.** A TP1 lead twisted with EXTINT is the leading mechanism for NewHat's EXTINT
oddities: the +10 ms (formerly +100 ms) stray edges at TP1's falling edge and, on Caleb's
inference, the 16 ns glitch at its rising edge. Pre-registered predictions for switching TP1 off
are in the `newhat-measurement-host` state notes. **SDP3 is also an i210 strapping pin**, so
TP1's level at a power-up reaches a strap; the straps are recorded as NVM-controlled, which is
not verified for this card. The HAT layout rule this produced (no pulse output twisted or bundled
with EXTINT) is in `docs/design/hat-and-injector-architecture.md`, item 6.
