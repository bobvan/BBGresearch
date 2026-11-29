# BBGresearch

**Research question: Can terrestrial broadcast transmitters backup GNSS?**

GNSS (GPS, Galileo, and their peers) is the backbone of modern positioning, navigation, and
timing (PNT) — yet its signals are faint and easily jammed or spoofed locally. This project surveys
existing metro-area **broadcast infrastructure** — digital television, FM/AM radio, paging,
and other high-power terrestrial transmitters — to determine if they can provide resilient PNT, with a particular
focus on **precise time and frequency**, when GNSS is locally degraded or denied. Limiting
this research to signals of opportunity separates it from designs like BPS that require
retrofitting existing broadcast transmitters.

If this research finds adequate signals, it opens the door for a broadcast-backed GNSS service, or "BBG" for short.
Much like typical RTK base/rover designs, such a service will require a metro-area network of fixed observation stations
analogous to RTK base stations called BBG anchor clocks.
Failure resilience and improved HDOP will come from geographic distribution of anchor clocks accurately timestamping
their GNSS and broadcast signals.

The anchor clocks support a network of BBG client clocks running PNT solutions.
Some clients may exchange their observations, forming a network of BBG peer clocks.

## Constraints

* This work is self-funded. No fancy FPGAs or atomic clock ensembles.
* Only the Chicago metro will be surveyed initially.
That's the location of our timelab and where we have enough friends who could host prototype clocks.
  * But hardware designs must cover signals found worldwide.
* Initial BBG anchor clock sites will be "friends of Bob"
* Our survey results and tools are open source.
* For now, it's just Claude and Bob working in the repo, but collaborators are welcome.
* We're aiming to recover calibrated GPS time to 15 ns to 1 𝜎 accuracy.

## Proofs of Concept

**Useful signals survey** Signals of opportunity must be present with the necessary stability and signal strength.
**Economical calibrated signal timestamping** It must be possible to take calibrated timestamps of broadcast signals using SDRs.
Moreover, a self-funded metro network can't require lab-grade SDRs.

## Scope

- **Timing first, positioning second.** A broadcast source may deliver excellent time
  transfer while offering only coarse positioning; the two are analyzed with separate
  accuracy, coverage, and integrity budgets.
- **Candidate carriers.** Digital TV, FM and AM radio, aviation beacons, paging networks,
  and weather radio are signals of opportunity from existing broadcasts.
  These can be combined with high-frequency time stations like WWV, and with
  low-frequency time-signal stations like WWVB, DCF77, MSF, eLoran, etc.
- **What matters.** Achievable accuracy, coverage and propagation, traceability to UTC,
  resistance to jamming and spoofing, receiver complexity, and cost — versus the alternatives.

## Site privacy: rounded values, withheld raw data

Our observation sites are private homes, and a timing measurement good to nanoseconds is also a position good to
meters. So this repository **withholds the raw data and publishes location-revealing values only in rounded form**:
delays, arrival times and differences between sites appear to 0.1 ms or coarser, and positions, bearings and distances
from a site do not appear at all. The rounding is deliberate and is not the precision of the measurement. Stability,
noise, frequency offsets, instrument delays and signal levels locate nothing and are published in full.
The rule and its arithmetic: [`docs/reference/site-privacy-and-rounding.md`](docs/reference/site-privacy-and-rounding.md).

## The research record

Results are logged as they are produced, rather than only when a topic is finished — the
work moves between topics and returns to them, so each result is dated and stands alone.

- **[`docs/measurements/`](docs/measurements/)** — what was measured, under what conditions,
  and what came out. Including the results that were later **retracted**, which are kept
  deliberately: a record showing only the findings that survived would overstate how much
  confidence the survivors deserve.
- **[`docs/design/`](docs/design/)** — decisions and the reasoning behind them.
- **[`docs/reference/`](docs/reference/)** — durable how-to and specification material.
- **[`hw/`](hw/)** — hardware design files.

[`docs/README.md`](docs/README.md) states the conventions.

## Status

Early-stage research. Measurement work so far covers digital television pilots, FM, AM,
low-frequency time signals and eLoran, using software-defined radios against a
GPS-disciplined reference.

## License

BSD 3-Clause. See [`LICENSE`](LICENSE).
