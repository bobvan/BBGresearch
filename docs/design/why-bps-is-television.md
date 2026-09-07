# Why a broadcast timing standard landed on television, not radio

An analysis of the economics, not the physics. The physics question — could an FM subcarrier
or a sub-audible AM channel carry timing — has an easy answer: yes, badly, because timing
resolution scales with carrier frequency and a 50 Hz sub-audible channel is four orders of
magnitude worse than a UHF pilot.

The harder and more interesting question is why the effort exists on television at all, and
what it would take to mount a comparable one on radio.

> **Figures below are estimates, not measurements.** Transmitter counts and per-site costs
> are order-of-magnitude and should be verified before being used to argue anything.

## The decisive asymmetry is a capital cycle, not a cost

**Digital television required new exciters regardless.** Moving from the older modulation to
the current one is not a firmware change; it is new hardware at every site. The marginal cost
of specifying a disciplined reference in equipment being replaced anyway is small.

Radio is not in that position. Its transmitters work, nobody is being compelled to replace
them, and a timing standard would mean opening a functioning plant for a reason unrelated to
its own service. That is a far harder proposition than adding a line item to a transition
already under way.

## Half the work was already done for a different reason

**Single-frequency networks require transmitters to be locked to a common time reference** so
that the guard interval holds. That is a broadcast-engineering requirement with nothing to do
with navigation, and it means many digital television sites already have disciplined timing
installed and maintained.

**Radio has no equivalent.** Directional medium-wave arrays need precise *relative* phase
among their own towers, but not traceable absolute time. Frequency-modulated boosters
tolerate loose synchronisation. So on radio, every disciplined reference would be new cost
with no existing operational justification to share it with.

## And there are roughly nine times as many transmitters

| | approximate count |
|---|---|
| Full-power television | 1,750 |
| Frequency-modulated radio | 11,000 |
| Medium-wave radio | 4,500 |
| **Radio total** | **15,500 — about 8.9×** |

Translators and boosters are excluded; counting them widens the gap.

| Fleet cost, discipline only | at $3k/site | at $6k | at $30k |
|---|---|---|---|
| Full-power television | $5M | $10M | $52M |
| Radio | $46M | $93M | $465M |

## Holdover is the requirement that dominates everything

**A backup whose transmitters depend on the system it backs up is not a backup.** If every
transmitter is disciplined only by satellite, a wide-area denial takes down the alternative at
the same moment it takes down the primary. The standard therefore has to pay for holdover —
an oscillator good enough to coast through an outage — or for network-delivered time, at
every site.

At roughly $12k per site that is **$21M across full-power television and $186M across radio**.
This cost is nearly identical per site regardless of band, which means it multiplies the
count disparity rather than offsetting it.

## Who captures the value

Television broadcasters have been under sustained pressure to release spectrum. Demonstrating
a critical-infrastructure role is a defence of that spectrum, and the industry body leading
the timing effort is the same one that argues the retention case. The benefit is strategic and
accrues to the party paying.

Radio faces a different threat — audience loss to streaming — which a navigation role does
nothing to address. The party who would pay is not the party who would benefit.

## The one place radio has the stronger argument

**Medium-wave broadcasting already has a live "critical infrastructure" narrative**, built on
emergency alerting and pursued legislatively when vehicle manufacturers began removing
receivers. A resilient-timing role fits that argument exactly rather than competing with it,
and it is the one framing under which the investment case reads better on radio than on
television.

And technically, radio has the property this project cares most about: **it gets indoors.**
Ground-wave and low-frequency signals reach places ultra-high frequency does not. So the
sensible proposal is not a competing standard but a **coarse, penetrating rung** — microsecond
time where the precise signal cannot reach, with the precise signal taking over wherever it
does. That is the ladder this project already uses; standardising it is the interesting move.

One cheap idea from 1990 applies directly: a deliberate carrier phase change of a few seconds
every five minutes, slow enough not to disturb the programme, as a signal that a transmitter
is running under discipline. It costs nothing at the transmitter and requires no bandwidth.
