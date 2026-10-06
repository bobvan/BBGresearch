# Hosting a BBG clock: what it shares, and with whom

*For anyone considering hosting a BBG clock in their home or building. Written 2026-10-05. Most of what follows is
the **design**, and some of it is not built yet. The section [Where this stands today](#where-this-stands-today)
says which parts exist now.*

## The short version

- **Your clock's location is the sensitive part.** Your BBG clock needs to know where it is to within a few meters.
  That location goes to the **metro-area BBG servers** and nowhere else.
- **Other BBG clocks never learn where yours is.** The information that passes between clocks is about the radio and
  TV *transmitters*, not about the clocks that heard them.
- **Raw radio recordings stay on your clock.** They are kept briefly, then overwritten. They leave only when someone
  asks for a specific one.
- **Contributing is your choice.** A BBG clock can use the network without contributing anything back. Then even the
  metro-area servers do not need to know where it is.

## What a BBG clock does, in one paragraph

Your BBG clock keeps accurate time (UTC via GPS) and serves it to devices on your local network. When it can see GPS
satellites, it takes time from them directly. When it cannot, because it is indoors or GPS is being jammed nearby,
it listens to ordinary broadcast stations: TV, FM and AM radio. Other BBG clocks in the metro area that still have GPS
measure those same transmitters. Comparing notes lets your clock carry GPS-quality time into a place GPS cannot reach.
The notes are what this page is about.

## Why location matters, and why it is handled carefully

To turn "when did this TV signal reach me?" into "what time is it?", your clock must subtract how long the signal took
to travel from the transmitter. That depends on the distance, so it depends on where your clock is. This is why a
BBG clock needs its position to within a few meters:

- **A clock with a view of the sky** works its position out from GPS by itself.
- **An indoor clock** is told its position when it is set up.

Measurements made *at* a clock can reveal its location too, and not only its stored position:

- **Raw GPS measurements** let anyone with public satellite data compute where the receiver is, to within a few
  meters.
- **Raw broadcast timing** does too, and this is less obvious. Transmitter locations are public records. The
  differences in when your clock hears three or more transmitters in different directions are enough to locate it,
  the same way GPS works.

So the design never lets these raw measurements reach other clocks.

## Who receives what

| information | stays on your clock | metro-area BBG servers | other BBG clocks |
|---|---|---|---|
| your clock's **position** | yes | **yes, if you contribute** | **never** |
| **raw GPS measurements** (sky-view clocks) | yes | yes, if you contribute | never |
| **raw broadcast timing**: when each station's signal arrived | yes | yes, if you contribute | never |
| **transmitter corrections**: "this TV station's clock runs this far from UTC" | yes | yes | **yes**, as a property of the transmitter |
| your clock's **offset from UTC**: how far it is from correct time | yes | yes | yes. It is a number of nanoseconds and says nothing about place |
| **status**: a site label, "alive", a time stamp, health and software version | yes | yes | yes |
| **raw radio recordings**: chunks of spectrum in the bands being measured | yes, briefly | only a specific recording, on explicit request | never |
| your **internet address** | — | seen when your clock connects, as any website would | **never**. Clocks only connect *out* to the servers, never to each other |
| **time served on your local network** | yes | no | no |

### What the metro-area BBG servers do with your information

The metro-area servers collect raw measurements and positions from every contributing clock. They work out each
transmitter's clock error, then publish **transmitter corrections** for the whole metro area. Your clock combines
those corrections with its *own* knowledge of where it is to get the time. The arithmetic that needs positions
happens in only two places: on your clock, using your own position, and on the metro-area servers, using positions
given to them in trust. It never happens on another member's clock.

A transmitter correction describes the transmitter, not whoever measured it. Your clock removes its own travel-time
calculation before reporting, so nothing in a correction depends on where your clock is.

### What other BBG clocks see

Other clocks receive the metro-wide transmitter corrections, each clock's offset from UTC, and status messages.
From these they can tell that your clock exists and is healthy, and how accurate it is. They cannot tell where it is.

Your clock appears under a **site label** that you and the project agree on. Pick one that does not identify you or
your address.

## If you do not contribute

Contributing measurements is a **choice the clock's owner makes**. It is independent of whether the clock has a view of
the sky.

- **A non-contributing clock** downloads transmitter corrections and uses them with its own position. It sends no raw
  measurements, so **the metro-area servers do not need its position at all**. Its position never leaves the clock.
  The servers still see its internet address when it connects. It may also send a status message so the network can
  tell it is running.
- **A contributing clock** helps everyone else, most of all clocks indoors or in a GPS outage. The cost is trusting
  the metro-area servers with its position and raw measurements.

## What stays on your clock, and for how long

Your clock's radio records short chunks of radio spectrum in the bands it is scheduled to measure. These bands are
chosen for broadcast stations. A recording is the raw radio signal, which includes whatever was on the air in that
band. A strong nearby transmitter in the same band, such as a neighbor's device, could appear in a raw recording too.
The clock does not record your home network or anything on it.

| what | kept on your clock | leaves your clock? |
|---|---|---|
| full raw recordings | **minutes**, until processed | no |
| a small sample of raw recordings | a rolling window; the oldest are overwritten when space runs low | only a specific recording, on explicit request |
| narrow extracts around each station of interest | weeks | on request |
| measurement summaries and the clock's own logs | long term | yes, summaries are what a contributing clock reports |

Every deletion is logged, so the project can count what it is missing without keeping everything.

## Trust, and what protects it

- **You trust the metro-area BBG servers** with your position and raw measurements, if you contribute. You do not have
  to trust other clocks with anything.
- **Each metro area is designed to have at least two servers.** Two can detect when one disagrees with the other, and
  three can tell which one is wrong.
- **Your clock checks what it receives.** A correction that disagrees with what your clock already knows is held back
  rather than applied. This protects your clock's time, not your privacy. A false correction is an attack on time.
- **Connections are designed to be encrypted and authenticated**, with certificates from the project's own authority.
  See below for where that stands.

## What could still give something away

These are the leaks that remain in the design. They are listed so you can judge them.

- **Which stations your clock can hear** places it within a metro-area coverage region. The design limits this by
  publishing corrections for the metro area as a whole rather than one clock's at a time.
- **Your internet address** is visible to the metro-area servers, as it is to any website you visit. That gives a
  rough location, typically your provider's region.
- **The metro-area servers hold your position.** Whoever runs them must protect it like any other personal data. In
  this project's own records, a host site's position is never published, and sites are named only by label.

## Where this stands today

BBG is a research prototype. As of 2026-10-05:

| part | status |
|---|---|
| clocks connect only outward; clocks never connect to each other | **built and running** |
| exchange of **status messages** between two prototype clocks through a project server | **built and running** |
| the server's directory lists **no location** for any clock | **built** and checked |
| exchange of **transmitter corrections** and **UTC offsets** | designed, not built |
| keeping raw measurements **readable only by the metro-area servers** | designed, **not built**. Nothing but status messages flows yet, so nothing raw is exposed |
| **encrypted connections** | designed, **not built**. Today's connections are password-protected on the project's own server and network, which is acceptable only while they carry status messages |
| on-clock retention: brief raw, a rolling sample, logged deletion | designed. Prototype clocks follow it approximately |

During this research phase, prototype host sites are people who have agreed to help the project. The project's own
lab copies **measurement summaries** from those clocks for analysis, and copies a raw recording only when a specific
question needs it. Host positions are never written into the project's public records.

*Design detail for engineers: `docs/design/inter-clock-exchange-over-ntrip.md` §9 (position privacy) and
`docs/design/observation-retention-plan.md`.*
