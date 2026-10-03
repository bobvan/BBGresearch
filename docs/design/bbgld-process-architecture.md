# bbgld process architecture: who owns which clock, and how observation code is replaced without losing state

**Decided with Bob, 2026-10-03.** Status: design; the chrony configs are drafts in `tools/node/` and nothing is
installed. Companion to `bbg-time-distribution-and-trust.md` (the metro/trust layer) and
`bbgld-phc-discipline-lessons.md` (what the discipline loop must do).

## 1 · Definitions

- A **BBG clock** is a host running `bbgld`. It owns a PHC and disciplines it.
- A **bbgnd host** runs the metro network daemon; typically a cloud VM with no PHC, no GNSS and no PTP.
- Both kinds run a stock time daemon (**chrony**, Plan A below) as **NTS server and measuring client**.

## 2 · Two clocks, one writer each (the fact that settles the design)

**No NTP daemon can discipline a PHC.** `chrony`, `ntpsec`, `ntpd` all steer `CLOCK_REALTIME` and nothing else.
So the question was never "do we let ntpsec control the PHC" — it cannot — but "who steers REALTIME".

| clock | written by | read by |
|---|---|---|
| **PHC** (i210/i226 SYSTIM, TAI) | **bbgld only** | SDP PEROUTs (watermark); `ptp4l` master-only (it never adjusts a GM's clock) |
| **CLOCK_REALTIME** (UTC) | **chronyd only**, slaved to the PHC via `refclock PHC … tai` | the NTS server; everything else on the host |

PTP is the ns-class product and reads the PHC directly; NTS is the ms-class product and reads REALTIME. There is no
`phc2sys`: the refclock is the bridge, and the UTC−TAI offset is applied there (PHC − REALTIME = +37 s).

## 3 · Plan A (chosen) and Plan B (fallback)

**A. chrony with a PHC refclock** — `refclock PHC /dev/ptp0 … tai prefer trust require` is the only selected source;
every network peer is `noselect` (**measured, never applied** — the "client without authority" as one word);
`hwtimestamp` stamps NTP packets with the PHC itself; NTS server built in. bbgld reads per-peer offset, RTT, root
dispersion, σ and **authentication state as actually negotiated** from `chronyc`, and re-references each peer to the
PHC using the refclock's own residual read in the same poll.

**B. ntpsec with an SHM refclock fed by bbgld** — works, matches the homelab's ntpsec, but adds an SHM writer inside
bbgld (one more thing that can die quietly), has no per-source `noselect`, and software timestamps only.

Rejected: an NTS client inside bbgld. NTS-KE is TLS 1.3 + ALPN + cookies + AEAD-wrapped NTP; once a BBG clock must
*serve* NTS a full daemon is on the box anyway, so bbgld writes zero network code and gets its arms by asking.

**Hardware timestamping matters only across a LAN** (Bob): over the Internet, path asymmetry in milliseconds dwarfs
the sub-µs slaving residual. Kept because it makes the arm bookkeeping exact and costs one line.

## 4 · Arms from chrony: one per peer, PHC-referenced

Each `noselect` peer is **its own Arm** — its per-arm bias state *is* that path's asymmetry plus that server's offset,
observable only while EXTINT is up (the warm-arm argument); averaging peers into one "chrony arm" would hide exactly
the disagreement an NTS arm exists to raise. Per arm: `auth` (`NONE` / `NTS` / `NTS_PINNED`, from `authdata`, so a NAK
fallback reads `NONE`), measured σ (never assigned by trust), `bound_ns = RTT/2 + rootdisp` (an interval, the only
defence against a delay attack, which NTS cannot see), provenance (refid/stratum; two peers behind one upstream are
one arm). The Marzullo intersection over the bounded arms is a **derived** row, not an arm. Veto policy (which arms
may raise the GNSS-integrity flag) is a separate decision, still Bob's.

## 5 · Replacing observation code without losing the KF or the discipline — PROCESS separation, not module reloading

Bob's requirement: a stable, long-running core keeps the KF and disciplines the PHC, while clock-observation code is
improved and **swapped in without losing state**. Python has `importlib.reload()`, and it is the wrong tool here:
reloading a module does not stop the old module's threads, does not update objects already holding old classes
(`isinstance` breaks), leaves module-level state behind, and — decisively — keeps the observation code **in the
same failure domain as the PHC owner**: an exception, a hang, or a 100 % spin in a new observer takes the discipline
loop with it. The 2026-10-03 bbgld incident (a dead tty spun one thread for five days while the HTTP thread kept
answering) is what one process with two jobs looks like when half of it fails.

**Design: `bbgld-core` + independent observer processes over a local socket.**

- **`bbgld-core`** (long-running, the only PHC writer): the KF, the PHC discipline loop, the heartbeat, the
  monitor. It **checkpoints KF state** (x, P, per-arm biases and their sd, the applied adj) to disk every few
  seconds, so even the core can be restarted: on restart it reloads the checkpoint, and the PHC has merely coasted
  on its last adj for the gap (measured 2026-10-03: a 47 s hold cost ~330 ns at the loop's then-current rate).
- **Observers** (one process per observation family — chrony peers, ATSC pilot, PN511, AM carriers, FM pilot …):
  each opens a Unix-domain socket to the core, sends a **manifest** (`{"hello": {"observer": "…", "version": "<git
  sha>", "arms": [{name, kind, auth, …}]}}`) and then **JSON-lines observations** (`{"arm", "t", "z_ns",
  "sigma_ns", "bound_ns", "auth", "meta"}`). The core registers arms on first manifest, logs every version change
  (provenance in the record), and marks an arm **stale** when its observer goes quiet — the same heartbeat rule as
  EXTINT. Stop the old observer, start the new one: the core never notices except for a logged version line and a
  few seconds of staleness on those arms. The KF and the servo state are untouched by construction.
- The scheduler (Bob's second cooperating system) later speaks the same socket in the other direction: the core
  publishes the priced observation queue; observers claim items as radios go idle.

Python supports all of this with the standard library (`socket`, `json`, `threading`); no plugin framework is
needed, and the process boundary is what gives the guarantee a reload cannot. Measured/derived/assumed: the two-clock
fact and chrony's capabilities are **documented behaviour** to verify on install (`leapsectz right/UTC` needs tzdata's
`right/` files); the failure-domain argument is **measured** on this project; the socket protocol is **proposed**.

## 6 · Review by the homelab's ntp agent, 2026-10-03 (checked on a Debian 13 host, not from memory)

- **Hard blocker, fixed:** `leapsectz right/UTC` fails on a stock node — tzdata 2026b ships no `right/` zones (moved
  to `tzdata-legacy`). Both configs now use `leapseclist /usr/share/zoneinfo/leap-seconds.list`, which stock tzdata
  does ship; keep it non-expired. Verify on install that chrony 4.6 honours it for the refclock `tai` conversion.
- `ntstrustedcerts <ID>` + `certset <ID>` is correct 4.x syntax for pinning our CA on some sources while public ones
  use the system store; the pin is only as good as the CA actually having issued each server's `ntsservercert`.
- `prefer`/`trust` are no-ops while every network source is `noselect`; `require` is the one doing the work. Kept.
- Serving half fine; `ntsdumpdir` must be writable by `_chrony`; i210 TX timestamping is single-entry so some served
  packets fall back to software stamps under a burst; `hwtimestamp` only reads the PHC, so single-writer holds.
- **Design point the lead had missed — liveness coupling, and it decides the production refclock.** With a direct PHC
  refclock, a *crashed* bbgld leaves a coasting PHC that still reads cleanly, so chrony serves stale time with low
  dispersion: this morning's "dead half behind a green light", relocated into chrony. With a **SOCK refclock fed by
  bbgld**, served-time confidence is coupled to bbgld's liveness and its self-assessed confidence: bbgld withholds
  samples when holdover σ exceeds the trust threshold, dispersion grows with age, the source times out, serving stops.
  SOCK samples carry no σ, so uncertainty is expressed by gating the feed; bbgld hands chrony UTC using the live leap
  offset it already has from GNSS, so the refclock `tai` conversion disappears. Cost accepted: bbgld becomes a hard
  dependency of REALTIME discipline — correct, it is the authority. **Agreed by the lead; Bob to decide.** Proposed
  sequence: PHC refclock for bring-up (prove the plumbing), SOCK before relying on holdover behaviour. Note this
  reinstates, in a safer form, the "bbgld writes a refclock feed" element of Plan B — the ntp agent's argument is what
  makes that cost worth paying, and §5's heartbeat rule ("the owner of the PHC must expose the age of its own error
  signal") is the same principle: here chrony is the consumer of that signal.

## 7 · Open

- Veto authority for NTS arms (one flags; two independent agree to veto a step — proposed, not decided).
- Review of both configs by the homelab's ntp agent before anything is installed; chrony is a departure from the
  homelab's ntpsec and the agent has already caught two errors on the trust page.
