# Exchanging observations and corrections between BBG clocks — over NTRIP, with RTCM 3 framing

**Bob, 2026-10-05:** *"We're close to wanting to send observations, corrections, or time between MadHat and NewHat.
NTRIP is my first guess, and I'd rather not roll it all from scratch. Maybe define some new four-digit numbers for the
RTCM types NTRIP already carries?"*  Status: design (lead). Stack choice pending PePPAR-Fix's answer on what they run.

## 1 · What actually has to cross between clocks

Not time itself — time between BBG clocks rides PTP/NTS. What has to cross is what makes **common view** work:

| content | from → to | used by | latency budget |
|---|---|---|---|
| **per-SoOP observation**: "at GPS epoch t, arm X read z ± σ against my clock, and my clock was GNSS-referenced (class)" | every BBG clock → every peer / bbgnd | the peer's KF (`observe_tx`, which bbgkf already implements for REMOTE reports) and bbgnd's network solve | seconds — transmitter clocks are slow; the GLOSSARY correction-latency budget (half a carrier cycle: ~66 s AM, 3.2 s FM) bounds the carrier-phase arms |
| **transmitter-clock correction**: "transmitter X's clock is offset by c ± σ (and rate r) against UTC via GPS, valid at t" | a GNSS-good clock (or bbgnd) → clocks in outage | the outage clock's KF — this is the **network GNSS** clock class | as above |
| **raw GNSS observations** (standard RTCM MSM, e.g. 1077) | each site → peer | classic GNSS common-view time transfer between the sites — an INDEPENDENT check of the inter-site clock difference, the truth E(τ) is scored against | minutes; post-processing is fine |
| **heartbeat / health** | all | liveness of the path itself (the lesson of every silent failure here) | 10 s |

The local KF measures each arm's **sum** `tx_i + path_i`; a remote report is only useful as `tx_i` if the reporter's own
`path_i` is calibrated (Caleb's per-receiver delay) — until then the exchange still supports common view, because a
constant `path_i` difference between two sites is a constant in the differential.

## 2 · Why NTRIP is the right carrier (agreeing with Bob)

- **Existing casters and clients** — no protocol to write; HTTP-based, many-to-many through a caster (each clock is an
  NTRIP *server* to its own mountpoint and a *client* of its peers' — base == rover, role at runtime, as in the node design).
- **RTCM 3 framing gives us CRC-24Q, length and parsers for free**, and standard messages (MSM) for the GNSS half.
- It is the GNSS community's own transport, which reads well in a paper: "corrections for broadcast signals, carried
  exactly like RTK corrections".
- What NTRIP does **not** give: authentication worth the name (v1 basic auth in clear) — so §5.

> **Renamed 2026-10-06 (Bob):** the correction payload is `BBG-SIGCORR`, which carries a **SigNetCorr** (from bbgnd) or a
> **SigLocalCorr** (from a clock), flagged. It was `BBG-TXC`. It corrects a **SigClock**, the clock behind one observable
> signal, not a whole transmitter. GLOSSARY *SigClock*.

## 3 · Message types — RTCM 3 proprietary block, used ONLY on our own caster

RTCM 3 message types are 12-bit; **4001–4095 is the proprietary block, assigned by RTCM SC-104 to companies** (several
are taken by receiver vendors and by IGS). Rules: (1) pick numbers verified unassigned, or apply to SC-104 for one
company number and sub-type inside it; (2) until then, **never publish them on a public caster** (onocoy, RTK2go) where a
collision would confuse someone else's receivers; (3) one company number with a **sub-type field** is the RTCM-idiomatic
pattern (vendors do exactly this), so we need ONE number, not several.

Draft payload (one proprietary type, sub-typed; all times GPS, all values integers with stated LSBs):

| sub-type | name | fields |
|---|---|---|
| 1 | **BBG-OBS** | reporter id; GPS epoch (s + ns); arm id (kind + transmitter id: ATSC channel + FCC facility id, FM/AM frequency + call, PN511/pilot/comb/EXTTS); value z (ns, LSB 0.1 ns, signed 40-bit); σ (ns); reporter clock class (local GNSS / network GNSS / network holdover / local holdover); flags (calibrated path? watermark proven?) |
| 2 | **BBG-SIGCORR** | transmitter id; GPS epoch; clock offset vs UTC-via-GPS (ns); rate (ppb, LSB 0.001); σ_offset, σ_rate; reporter id and class; validity (s) |

> **BBG-SIGCORR body versions (as built, `src/bbg/rtcm1313.py`).** Version 1: PN511 and the pilot (offset a double, ns).
> Version 2 (2026-12-18): a SigClock whose observable is a MARK on a LABEL GRID (HD frame, ATSC 3.0 bootstrap): offset `theta`
> = B = arrival minus label, a double in ns, with the exact rational period, the grid phase, step count and flags; it refused
> any `theta` beyond 2^53 ns (about 104 days), because a double no longer resolves 1 ns there. **Version 3 (2026-12-19, Bob:
> "we will need it for dynamic range"):** the same body with `theta` as **int64 whole seconds plus a double of nanoseconds in
> [0, 1e9)**, so a station bias of any size travels to 1 ns and better; it was forced by two live refusals, the first whole HD
> publication on the 1980-epoch label (B 3.16e17 ns, 2026-12-18) and 105.1 MHz's exciter counter near the year 2000 (B about
> 8.5e17 ns, 2026-12-19). The decoder takes versions 2 and 3 and returns a version-3 `theta` as an exact Fraction; a consumer
> must keep its arithmetic exact (Fraction plus float is a float again, and 8.5e17 + 12.3 in a double is 8.5e17 to 128 ns).
> Transition: deploy the consumers before bbgnd emits version 3; a consumer on an older decoder now logs the unknown version
> instead of skipping it quietly.
| 3 | **BBG-HB** | reporter id; GPS epoch; code version (git describe hash, 7 hex); executive phase; EXTINT age; arm count |

Positions are **never** carried (RTCM 1005/1006 station coordinates included) — a NEVER row; site labels only.

## 4 · Where it lives in the process structure

- **`bbgad@exchange-out`** subscribes to bbgld's state (arm innovations/biases, executive phase) and publishes BBG-OBS /
  BBG-SIGCORR / BBG-HB frames to this clock's mountpoint; optionally relays the receiver's raw MSM.
- **`bbgad@exchange-in`** is an NTRIP client of the peers' mountpoints; it turns BBG-SIGCORR into `observe_tx` on the matching
  arm (the KF already has the measurement model: H picks `tx_i` alone, because the peer's path is not ours) and BBG-OBS into
  logged common-view pairs; it reports path health (age per peer).
- **The caster** runs on a homelab host both sites can reach; later, `bbgnd` subscribes to every mountpoint and publishes
  its network solution as BBG-SIGCORR on its own.

## 5 · Trust (ties to the NTS page)

A corrections stream is an attack surface: a forged BBG-SIGCORR moves a clock in outage. So: **NTRIP v2 over TLS** to the
caster, client and server certificates from the same private CA that pins NTS (`certset`), and the KF treats remote
reports as an arm — gated by the RECOVER-style consistency check, never applied blindly. Plain-text NTRIP v1 only on the lab
LAN during bring-up.

## 6 · First step
One caster, two mountpoints (MadHat, NewHat), BBG-HB only — prove the path, its latency and its health reporting before any
payload that can move a clock. Then BBG-OBS for the arms both sites share (NTP is useless for this; PN511/pilot when NANO1
is on the TV feed), logged as common-view pairs; BBG-SIGCORR into the KF last.

## 7 · PePPAR-Fix's answer (2026-10-05) — what to reuse, and one collision already known

- **4076 is taken: IGS SSR**, which PePPAR-Fix decodes in production — and it is the pattern to copy: ONE type, sub-types
  in the payload (GPS 021–026, GLONASS 041–047, Galileo 061–067, BDS 101–107). They do not know what else in 4001–4095 is
  assigned; **assume others are**. Their warning, adopted: "only on a private caster" is the reasoning that produces a
  collision the day the stream leaves the lab — so the number is chosen from the RTCM register (or applied for) BEFORE the
  first frame, not after.
- **Parsing:** pyrtcm reliably returns the type number and raw payload; for a custom type plan to `struct`-unpack the
  payload ourselves (their production pattern: try the attribute path, check a needed field actually populated, else
  fall back to raw parsing — `scripts/ssr_corrections.py`).
- **Caster: RTKLIB `str2str`**, not a hand-roll and not their own `ntrip_caster.py` (NTRIP v1, written for peer bootstrap,
  never deployed — reference code). `str2str` is already their relay plumbing on gt. Its constraint: it is PULL-oriented,
  so each clock's `bbgad@exchange-out` serves its frames on a local TCP port and the caster pulls them
  (`str2str -in tcpcli://<clock>:<port> -out ntripc://:<port>/<MOUNT>`), rather than each clock pushing as an NTRIP server.
  Pushing to a public caster later is a separate problem (their `docs/local-caster-onocoy-plan.md`).
- **Their client is hand-rolled** (socket + ssl + base64) because they stamp every frame with CLOCK_MONOTONIC on receipt;
  we want the same — a correction's age is part of its uncertainty — so `bbgad@exchange-in` reads the socket itself.
- **Publish-subscribe, decided:** NTRIP v1 has no back-channel. Our exchange is broadcast (observations, corrections,
  heartbeats); anything needing request/acknowledgement is out of scope for this carrier.
- Worth reading before building: their `docs/ntrip-recaster-options.md` and the production × research / correction ×
  observation matrix in `docs/local-caster-onocoy-plan.md`.

## 8 · Decisions (Bob, 2026-10-05) and the connection direction, measured

- **Message number 1313** for all BBG frames (sub-typed), "until we build public infrastructure; we control everything
  until then, so moving to an assigned number is easy; a 'free' proprietary number could be assigned tomorrow — same
  situation." Recorded caveat, for the transition: 1313 sits in the range RTCM uses for STANDARD messages (1001 upward,
  extended over the years — e.g. the 1300-series coordinate-transformation messages), so the same could-be-assigned risk
  exists in principle; what makes it safe now is the same thing Bob names — every producer and consumer is ours. The
  number is one constant in one module.
- **The caster runs on gt.** Later it is bbgnd's front door on a public IP.
- **Every connection is initiated BY the BBG clock, outbound** (Bob): bbgnd/the caster sits on a public address and
  accept()s; bbgld never accept()s anything from outside. A clock is an NTRIP *server* PUSHING its frames to the caster
  (outbound) and an NTRIP *client* pulling its peers' mountpoints (outbound). This reverses §7's str2str pull design,
  which would have needed the caster to connect INTO each clock.
- **Measured on gt:** the installed RTKLIB `str2str` can push (`-out ntrips://`, as the gt relays already do) but as a
  caster (`-in ntripc://`) it **accepted 0 of 4,096 pushed bytes** — it serves subscribers, it does not take sources. So
  the caster is purpose-built: `src/bbg/bbgnd_caster.py`, a minimal NTRIP caster that accepts SOURCE (v1) / POST (v2) pushes
  and serves GET subscribers and a sourcetable — PePPAR-Fix's `scripts/ntrip_caster.py` as reference. It is the first
  piece of bbgnd.

## 9 · Position privacy — clocks trust bbgnd with position, never each other (Bob's question, 2026-10-05)

**Bob:** *"Any bbgld that sends raw GNSS observations is giving up its position. Can clock A benefit from the observations
of clock B without knowing B's location? Can clocks trust bbgnd with position, but not be required to disclose it to each
other?"* **Yes, to both** (derived, not yet built). GNSS corrections settled the same question: an OSR service ships
observations, which describe a place, and an SSR service ships satellite clock and orbit states, which describe
the satellite. Peers exchange only SSR-style **transmitter states**. Only bbgnd sees **observations**.

**What leaks position.** The table in §1 understated this.

| content | leaks the sender's position? | why |
|---|---|---|
| raw GNSS MSM (1077…) | **yes, to metres** | anyone with broadcast ephemerides can solve for position from pseudoranges |
| raw per-SoOP arrivals `z_i = tx_i + d_i/c + rx_i + clk` | **yes** | public licence records give the transmitter positions. Differences `z_i − z_j` are TDOAs, so three transmitters with angular spread give a **multilateration fix**. This is the positioning corollary, used against the sender. How well depends on the sender's HDOP: co-sited full-power towers reveal almost nothing, and scattered LPTV reveals a lot. |
| transmitter-clock correction BBG-SIGCORR `c_i` | **no** | it is a property of the transmitter. The sender removed its own `d_i/c` before sending, and nothing in `c_i` is a function of where the sender is |
| per-satellite clock offset (CGGTTS `REFSYS`-style: my clock − GPS time, per SV, geometry removed with my own position) | **no** | the time community's position-free form of GNSS common view. Exchange this, **never** the header that carries coordinates |
| heartbeat (BBG-HB) | no | reporter label, GPS stamp, phase, code version, arm count (checked against `rtcm1313.hb_encode`) |
| NTRIP sourcetable `STR` | no | `bbgnd_caster` writes lat/lon `0.00` and no country (checked). Keep it that way; a standard caster fills them in |
| the TCP connection itself | GeoIP-coarse, **to the caster only** | clocks initiate every connection (§8), so peers never learn each other's addresses. Bob's connection-direction decision gives this for free |

**The flow that keeps it.**
1. **Clock → bbgnd, private.** Raw GNSS MSM and raw SoOP arrivals go to a **per-clock upload mount that only bbgnd may
   read**. bbgnd holds every site's surveyed position, which is the trust Bob described. It is a NEVER row for the repo
   and stays on bbgnd's host.
2. **bbgnd → metro, public to members.** bbgnd runs the network solve and publishes **BBG-SIGCORR transmitter states** for the
   metro. It may also publish **per-clock offsets** (clock X − UTC via GPS), which are position-free, so a clock can see
   where its peers stand without seeing where they are.
3. **Clock in outage.** It applies `c_i` to its own arrivals, using its **own** position, which it knows: `clk_A = z_A,i −
   c_i − d_A,i/c − rx_A,i`. This carries the same information as direct common view with a GNSS-good B. A loses nothing.
4. **Peer to peer, optional.** A clock may publish its **own** BBG-SIGCORR, computed with its own position. That is still
   position-free, so a metro without a bbgnd can run peer to peer.

**What A gives up: auditing B.** A cannot check B's raw observations, so A depends on whoever made `c_i`. That makes bbgnd
a trust anchor, which the design already accepts: at least two bbgnd per metro, so two detect a disagreement and three
resolve it. A also keeps its own consistency gate (§5). A forged `c_i` is an attack on time, not on privacy, and §5
covers it.

**Residual leaks, bounded.**
- **The transmitter set.** A clock's own TXC covers the transmitters it can hear, which places it in a coverage area.
  That is a metro-sized region, and it vanishes when bbgnd publishes the aggregated network solve instead of
  per-contributor streams. Prefer the aggregate.
- **An uncalibrated `rx_i`** contaminates the sender's `c_i` with its hardware delay. That is an accuracy problem, not a
  privacy one. It is why `c_i` is only "tx-only" once receiver delay is calibrated (Caleb's remit). Until then a TXC
  stream is honest about the sum it measured.
- **Common view between two named peers without bbgnd** would need `d_B,i`, which is B's position. That is exactly the
  exchange this design forbids. Route it through bbgnd's per-clock offsets instead.

**To build, in order.**
- Caster ACLs: per-mount read rights, so upload mounts are bbgnd-only. Today `bbgnd_caster` serves any mount to any
  password holder, which is fine for heartbeat-only traffic and not for observations.
- The BBG-SIGCORR and per-clock-offset payloads.
- Never relay MSM to a metro mount.

A checklist line for any new message type: *could a receiver of this, plus public data, solve for the sender's position?*
If so, it goes on an upload mount, never a metro mount.

## 10 · Built (2026-10-06): observations travel as 1313/OBS on bbgnd-only upload mounts

Bob asked to replace bbgnd's ssh pull with something RTCM-like. §9's flow, step 1, is now built. Code is
`deploy/2026-10-06f`.

- **`BBG-OBS`, sub-type 1, version 1.** One PN511 segment observation, exactly the per-session log row: slot, channel,
  detection, epoch-fit health, `y`, σ, fold peak and control, ε of both epochs, sample indices, closure, gain, ADC peak,
  logged station rate. **114 B per frame**, big-endian, with missing values as NaN. No position is ever encoded.
  `rtcm1313.obs_encode/obs_decode`, with a round-trip selftest.
- **Clock side.** `bbgad@exchange` follows the clock's `pn511-obs-v3.csv` and pushes each new row to the upload mount
  **`<clock>-OBS`**, outbound like everything else.
  - On every reconnect it re-sends the last 600 rows. Observations are idempotent by (slot, channel), so a dropped link
    costs nothing.
  - A heartbeat frame every 30 s keeps the source alive between 240 s sessions.
- **Caster.** An `-OBS` mount is served **only with bbgnd's reader password** (`~/.bbg-bbgnd-reader-pw` on gt, 0600,
  never committed). Its selftest shows readers refused anonymously, with a wrong password, and **with the clocks' own
  source password**, so no clock can read another's raw arrivals. With no reader password configured, it **fails
  closed**. It keeps the last ~2 MB per upload mount and replays it to a reconnecting reader.
- **bbgnd** reads the `-OBS` mounts into its local cache, deduplicated by (slot, channel). Files fetched by ssh before
  the change stay as a static archive.
- **Verified end to end,** first on gt with a test caster and the real pusher: 30 rows backfilled, 9 appended, and a
  bbgnd restart duplicated nothing, with every field matching. Then live on both clocks: 93 rows backfilled each, and
  the 14:56Z session's rows arrived within seconds.
- **Bandwidth.** 3 channels every 240 s is ~1.4 B/s of payload. The 30 s keepalive adds ~2 B/s. This is in line with the
  well-under-1 kbit/s estimate.

**Still to build from §9:** the `BBG-SIGCORR` payload, SigNetCorr publication on a metro mount, TLS, and per-clock
reader credentials if more than one bbgnd reads.
