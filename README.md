# BBGresearch

**BBG is Broadcast-Backed GNSS. Research question: can broadcast signals keep a clock on UTC via GPS through a local
GNSS outage, and indoors where GNSS never reaches?**

GNSS (GPS and its peers) delivers time to the nanosecond, almost everywhere. Its signals are also faint: they are
easily jammed or spoofed in one neighborhood, and they do not reach inside buildings. A metropolitan area is full of
other transmitters, such as television, FM and AM radio, weather and aviation services, that are far stronger and
reach indoors. None of them was built to carry time, but each runs on a clock.

This project asks whether a small network of clocks in one metro area can use those broadcasts to carry time from a
clock that has GNSS to a clock that has lost it, or never had it. The time such a clock delivers **is** UTC via GPS,
backed by broadcast time transfer. The authority on the project's goals is the charter,
[`docs/charter/project.md`](docs/charter/project.md); where this page and the charter differ, the charter is right.

## What this is, and what it is not

- **Broadcast-backed, not a GNSS backup.** We do not offer an alternative to GNSS, and we do not claim independence
  from it. Nothing else available matches its precision and reach. BBG carries GNSS time across the boundary of a local outage,
  or through a wall.
- **Signals of opportunity (SoOP), unmodified.** We use broadcast signals as they are transmitted today. That is the
  contrast with the Broadcast Positioning System (BPS), which builds a timing signal into upgraded television
  transmitters. The two are complementary.
- **Local outages are the target.** When GNSS is denied in one area, UTC via GPS still exists a few kilometers away,
  and broadcast time transfer can carry it in. If GNSS were lost across a whole metro area, BBG clocks could only
  hold frequency for longer by tracking the ensemble of broadcast clocks
  ([`docs/design/gnss-failure-classes.md`](docs/design/gnss-failure-classes.md)).
- **Timing first.** Positioning is considered, with its own budget: a signal can be excellent for time and weak for
  position.
- **Assembly, not invention.** The methods come from VLBI, fiber metrology and GNSS receiver calibration. What is new
  here is putting them together so that an inexpensive receiver with no timebase of its own can timestamp a signal it
  did not generate. Prior art is cited, not claimed.
- **No single source taken on faith.** A BBG clock checks GNSS, authenticated Internet time, other BBG clocks and an ensemble of independent broadcast clocks against each other, and against its own stability.

## How it works, in three sentences

A clock with a sky view disciplines its hardware clock to GNSS and timestamps the broadcast signals it receives. To
make those timestamps trustworthy on a $40 software-defined radio, the clock injects a **timing watermark** (a comb of
spectral lines and one pulse per second, both from the disciplined clock) into the receiver's antenna path, and
recovers the time of every sample from it afterward. Clocks exchange their observations over the Internet, so a clock
without GNSS can apply what the others measured to the same broadcasts it hears. The technique is introduced in
[`docs/reference/watermark-timestamping-introduction.md`](docs/reference/watermark-timestamping-introduction.md).

## Where the work stands (December 2026)

- **Step 0, done:** the two things the BBG idea cannot do without.
  Initial research resulted in two papers submitted for 
  the ION Precise Time and Time Interval meeting (PTTI 2027).
  - A survey showed that suitable signals exist in one
    metro area, Chicago.
  - A calibration study showed that signal arrival can be timestamped against GNSS on inexpensive
    receivers.

  Neither paper claimed
  broadcast time transfer; they established its foundations. The repository as those papers cite it is tagged
  [`ptti2027-submission`](https://github.com/bobvan/BBGresearch/tree/ptti2027-submission).
- **Step 1, under way:** time-transfer experiments between two bench clocks at two sites in the Chicago area, and the
  hardware design of prototype clocks.
- The target for prototype clocks is **20 ns RMS to UTC via GPS**.

## Constraints

- The work is self-funded: no fancy FPGAs and no atomic clock ensembles.
- The survey is of the Chicago and London metro areas. Hardware designs must work worldwide; the list of usable signals will
  differ by region.
- Clocks are hosted by friends of Bob.
- All work is open source.

## The hardware

A BBG clock is a Raspberry Pi 5 with an Intel timing network card, a GNSS receiver with event timestamping,
RTL-SDR receivers, and a separate low-frequency receiver, in a weatherproof enclosure, powered over Ethernet and
serving time by PTP. A high-stability oscillator is deliberately not part of it: where long holdover matters, that
oscillator belongs indoors.

## Finding your way around

| where | what |
|---|---|
| [`docs/charter/`](docs/charter/) | mission, goals, constraints and standing rules; changed only by Bob |
| [`GLOSSARY.md`](GLOSSARY.md) | the project's vocabulary; start here if a term is unfamiliar |
| [`docs/measurements/`](docs/measurements/) | what was measured, under what conditions, and what came out |
| [`docs/registrations/`](docs/registrations/) | tests written down before their data were read, with the scorers |
| [`docs/design/`](docs/design/) | decisions and the reasoning behind them |
| [`docs/reference/`](docs/reference/) | durable how-to and specification material |
| [`tools/`](tools/), [`src/`](src/) | measurement tools, and the clock's software |
| [`hw/`](hw/) | hardware design files |

**Wrong results are kept.** Measurement pages that were later retracted stay in the record, marked and indexed. A
record that showed only the findings that survived would overstate how much confidence the survivors deserve.

**Commit hashes.** The history was rewritten once before this repository was made public. Pages written earlier cite
commits by their old hashes; [`docs/reference/commit-hash-lookup.md`](docs/reference/commit-hash-lookup.md) resolves
them.

**Who wrote it.** The work is done by Bob and by Claude, an AI model made by Anthropic, working as several agents
with separate remits; `CLAUDE.md` is their standing instructions and is published as part of the record.

## Site privacy: rounded values, withheld raw data

Our observation sites are private homes, and a timing measurement good to nanoseconds is also a position good to
meters. So this repository **withholds the raw data and publishes location-revealing values only in rounded form**:
delays, arrival times and differences between sites appear to 0.1 ms or coarser, and positions, bearings and distances
from a site do not appear at all. The rounding is deliberate and is not the precision of the measurement. Stability,
noise, frequency offsets, instrument delays and signal levels locate nothing and are published in full.
The rule and its arithmetic: [`docs/reference/site-privacy-and-rounding.md`](docs/reference/site-privacy-and-rounding.md).

## License

BSD 3-Clause. See [`LICENSE`](LICENSE).
