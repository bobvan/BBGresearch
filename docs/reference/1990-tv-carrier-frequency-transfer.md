# Prior art: television video carriers for frequency transfer (1990)

**Burkhardt, E. E., "Precise Frequency Calibration Using Television Video Carriers",
*Proceedings of the 22nd Annual Precise Time and Time Interval (PTTI) Applications and
Planning Meeting*, Vienna VA, 4–6 December 1990, pp. 231–233.**
NASA NTRS 19910016458 · DTIC ADA239372 (full proceedings).

The closest historical antecedent to this project: someone doing broadcast-carrier
frequency transfer, with published numbers, thirty-five years ago.

## What was done

The US Naval Observatory operated a **phase-stable video carrier on WTTG channel 5,
Washington DC at 77.24 MHz**, locked to *"the same cesium beam standard controlling the
TOC of line-10"*. A 100 kW transmitter, usable to about **150 miles (240 km)** with a short
wire antenna.

The receiving method was strikingly cheap. A local quartz standard — itself phase-tracked
against a 60 kHz time signal — drove a synthesizer **1 kHz away** from the video carrier
(77.239 against 77.240 MHz). The resulting beat note went to one trace of a dual-trace
oscilloscope, and 1 kHz divided from the same quartz went to the other. Frequency
difference showed up as drift between the traces.

| Configuration | Result |
|---|---|
| 95 miles, three-foot wire antenna | **parts in 10⁹ in a few minutes** |
| Expanded-scale oscilloscope observation | **parts in 10¹¹ in 10 minutes** |

At 77.24 MHz a fractional difference of 1×10⁻⁹ gives one beat cycle every 12.94 seconds —
which is what makes an oscilloscope a sufficient instrument.

## Why it matters here, and where it diverges

**The enabling condition no longer exists.** That carrier was traceable because *USNO
maintained it that way*. Modern digital television transmitters are not disciplined to
anything, and our own measurements found no two sharing a reference — the same result we
found for FM and for AM.

That difference is the whole architectural argument for this project. Burkhardt's method
**required the transmitter to be traceable**; ours explicitly must not, which is why the
work here is differential and network-based rather than a direct comparison against a
broadcast carrier.

Two of his 1990 observations have simply survived intact:

- On MF: *"While phase stable standard broadcast stations (0.54–1.6 MHz) could be used,
  **none are currently in operation** (North America)."* Still true — our AM survey found no
  shared references among Chicago-area transmitters.
- On LF: *"European users can use stabilized broadcast carriers (90–200 kHz)."* Also still
  true, and consistent with what is receivable in Europe today.

## Details worth carrying forward

**He preferred low-VHF channels (2–6, 55.25–83.26 MHz)** for range and propagation phase
stability, and warned that UHF is *"subject to phase jitter proportional to frequency
increase"*. Our own measurements put the most stable channel in UHF — but at a far shorter
range, where the transmitter dominates rather than the path. The two findings are about
different limits, and both can hold.

**He proposed an integrity signal**: a deliberate carrier phase change lasting a few seconds
every five minutes, to indicate the carrier was running under precise control, with a
transition slow enough (~50 ms) not to disturb the picture. That is a neat and very cheap
answer to the traceability-signalling problem, and it anticipates the modern approach of
carrying timing information inside the broadcast itself.

**Frequency came fast; time came slowly.** The video carrier gave frequency in minutes,
while the line-10 time-of-coincidence needed *"an hour or longer under stable propagation"*.
The same split appears in this project: carrier phase gives excellent short-term stability,
but the epoch has to come from elsewhere.

**His coverage argument still reads well.** One precisely-controlled station in each of the
top ten television markets would have served over a third of the US population; the top
twenty, over 45%.
