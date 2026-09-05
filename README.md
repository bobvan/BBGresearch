# BBGresearch

**Can terrestrial broadcast transmitters serve as a backup for GNSS?**

GNSS (GPS, Galileo, and their peers) is the backbone of modern positioning, navigation, and
timing (PNT) — yet its signals are faint and easily jammed or spoofed. This project surveys
and analyzes whether existing **broadcast infrastructure** — digital television, FM/AM radio,
and other high-power terrestrial transmitters — can provide resilient PNT, with a particular
focus on **precise time and frequency**, when GNSS is degraded or denied.

## Scope

- **Timing first, positioning second.** A broadcast source may deliver excellent time
  transfer while offering only coarse positioning; the two are analyzed with separate
  accuracy, coverage, and integrity budgets.
- **Candidate carriers.** Digital TV (notably ATSC 3.0 / "NextGen TV" and the Broadcast
  Positioning System concept), signals of opportunity from existing broadcasts, low-frequency
  time-signal stations, and comparison against established terrestrial PNT such as eLoran.
- **What matters.** Achievable accuracy, coverage and propagation, traceability to UTC,
  resistance to jamming and spoofing, receiver complexity, and cost — versus the alternatives.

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

<!-- FILL IN: choose a license before making the repo public -->
