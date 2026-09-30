# Time distribution and trust: bbgld serves NTS, bbgnd clusters it, two per metro

**Bob's architecture, stated 2026-09-27.** Recorded verbatim first, then the reasoning, the
arithmetic, and the two places I think it needs an addition. This is the **trust and distribution**
layer; the **observability** layer (transmitter biases, phase centre, trust weights, six observers)
is separate and lives in [network-observability.md](network-observability.md).

> *"Any host running bbgld with GNSS will have a disciplined PHC. It should run phc2sys. It should be
> an NTS server.*
>
> *Any host running bbgnd should take NTS feeds from all hosts running bbgld. Ntpsec or an equivalent
> time daemon will perform clustering analysis and comparison with the host's own timebase. Outside
> the case of a metro-wide, gradual spoofing, it should be a trustworthy reference for hosts booting.*
>
> *And every metro area should have at least two hosts running bbgnd."*

## 1 · Why `phc2sys` is not optional, demonstrated the same day

A BBG clock disciplines its **PHC** from GNSS — `ts2phc` from a PPS on an SDP, or `tm2servo` from
UBX-TIM-TM2 on EXTINT. **That says nothing about `CLOCK_REALTIME`.** They are different clocks, and
nothing bridges them unless something is told to.

**NewHat proved the gap on 2026-09-27**, hours before this architecture was written: its PHC was
present and steerable while its **system clock was 13 d 4 h 7 m 18 s wrong**, and every timestamp
written on that host — including measurements of mine — carried the error. The PHC was fine. Nothing
connected it to the clock that names files and validates certificates.

`phc2sys` is that bridge, and Bob's line puts it in the right place: **on any bbgld host with GNSS,
because that is exactly the host that has something worth distributing.** Two consequences worth
stating, since they are the difference between this working and looking like it works:

- **Direction matters.** `phc2sys -s <phc> -c CLOCK_REALTIME` steers the system clock *from* the PHC.
  The reverse direction (system → PHC) would feed NTP jitter into the reference and is the wrong way
  round for a GNSS-disciplined node.
- **The leap-second offset is real and has bitten us.** PHC runs TAI, `CLOCK_REALTIME` runs UTC, and
  `PHC − REALTIME` should read **+37 s**. The existing `ts2phc-wrong-second-trap` memory is about
  exactly this, and it is the check that makes a wrong bridge visible instead of silent.

## 2 · Why a bbgld host should be an NTS server

It has GNSS-grade absolute time and a disciplined PHC. Serving that as **NTS** rather than plain NTP
means a consumer can use it **without trusting the network path** — authentication is the whole point,
and it is what makes the feed usable by a host that cannot see the sky.

**NTS is already present and merely unconfigured** on our hosts: NewHat's `ntpsec` ships
`# nts enable` and `# server time.cloudflare.com nts` commented out in `/etc/ntpsec/ntp.conf`. So the
server side is configuration, not software.

## 3 · Why bbgnd is the right consumer, and what clustering buys

bbgnd is the only role with **M > 1** — the same property that makes it own the network solve makes it
the right place to compare clocks. Taking NTS from *all* bbgld hosts gives a time daemon what its
selection/clustering/combining algorithms are for: reject falsetickers, weight the survivors, and
compare the result against the host's **own** timebase, which is an independent check a single feed
cannot provide.

### Quorum arithmetic — "at least two" is the threshold for DETECTION, not for RESOLUTION

| bbgnd per metro | what it can do |
|---|---|
| 1 | nothing; a single opinion cannot be wrong in a detectable way |
| **2** | **DETECT disagreement** — but not say which one is lying |
| 3 | **RESOLVE** it, by majority |

Bob's "at least two" is right as a floor and worth reading precisely: **two gives you an alarm, three
gives you an answer.** This is the same shape as the observability layer's "six observers, not four,
because four has zero redundancy and cannot detect a bad peer" — one role short of redundancy is a
role that cannot tell you it is broken.

## 4 · The boot problem — this IS the answer to "do we need an RTC?"

A host booting with a dead clock needs absolute time from somewhere before it can do anything
date-dependent. bbgnd is that somewhere, which is why this architecture removes the RTC requirement
for **indoor** nodes too, not just sky-view ones.

⚠ **But NTS has a bootstrap circularity, and it has to be closed deliberately.** NTS-KE is a TLS 1.3
handshake, and PKI path validation checks certificate `notBefore`/`notAfter`. **A host at 1970 fails
the handshake**, so NTS cannot supply the very time it needs to run. Days-stale usually passes
(certificates are valid for months), and systemd's forward-only epoch floor gets you days-stale — so
the circularity is shallow rather than fatal. It is still the one place the plan depends on luck.

**Proposed fix, and it removes the clock from the trust path entirely: PIN the bbgnd's key.** NTS's
security comes from the NTS-KE key exchange, not from PKI dates. If a BBG node ships with its metro's
bbgnd public key pinned, authentication no longer needs a valid clock — date validation is what needs
the clock, and pinning bypasses it. **A pinned NTS peer is bootable from 1970; a PKI-validated one is
not.** For a fleet where the operator controls both ends, pinning is also less work than certificate
lifecycle management.

For **sky-view** nodes the circularity does not arise: GNSS reports `fullyResolved` UTC seconds after
acquisition, so a bbgld host bootstraps itself and never needs the RTC or the network.

## 5 · The named exception, and one addition that closes it

Bob names the limit precisely: *"outside the case of a metro-wide, gradual spoofing."* That is the
right exception and the **gradual** half is the hard half:

- A **fast, local** spoof is detectable — sources disagree, clustering rejects the outlier.
- A **slow, metro-wide** pull moves every local source together. Nothing disagrees, so clustering has
  nothing to reject. **Agreement is guaranteed when every input shares the attack**, which is the same
  degeneracy this project keeps meeting: a consensus among correlated sources is not evidence.

**So bbgnd should take at least one NON-LOCAL NTS source in addition to the local bbgld hosts.**
A metro-wide RF attack cannot move a distant authenticated server's clock — it is in a different
attack class, reachable only by an adversary who also controls the Internet path *and* holds the NTS
keys. That single addition converts Bob's stated exception from "the case where this fails" into "the
case this is designed to catch", and it costs one config line. Confidence: **derived**, and it follows
directly from why NTS is worth using at all.

## 6 · What this layer does NOT deliver

**NTS is a frequency and coarse-time reference, not the product.** At millisecond phase noise it can
never deliver the gen-1 **10 ns** target; that comes from the local PHC and PTP. Its jobs are: give a
booting host a usable clock, bound oscillator drift between GNSS and broadcast fixes, and provide one
trust path a *local* RF adversary cannot reach. Expecting time-transfer accuracy from it would be a
category error, and the useful framing is Bob's own: *over time it nails the frequency.*

## Confidence

**Bob's architecture: his decision, recorded as given.** The `phc2sys` gap is **measured** (NewHat,
2026-09-27). The quorum arithmetic and the NTS/TLS bootstrap circularity are **derived**. Key pinning
and the non-local NTS source are **proposals** of mine, not yet his. Nothing here is implemented:
`tools/bbgld.py` is a skeleton and there is no `bbgnd`.

## Amendment 2026-09-30 — pinning does not skip certificate dates; the RTC is what closes the boot circularity today

From the homelab ntp agent, who read this page: (1) the name a named NTS source needs is for SNI and certificate matching, not for
a resolver — **`/etc/hosts` on the node** gives an authenticated source that resolves with no DNS at boot, so the "NTS is named"
objection to a boot anchor is answered with stock tooling; (2) **stock ntpsec/chrony key- or CA-pinning still enforces
notBefore/notAfter**, so the key-pinning proposal above does NOT by itself make a node bootable from a stale clock — until a
build is shown to skip date validation, what works is an **RTC (DS3231 outdoors) that keeps the clock inside a long-validity
certificate window** plus a bbgnd certificate issued with long validity; pinning remains the endgame; (3) plain-IP anchors for
the pre-NTS window are untrusted liveness only — never `prefer`red, bounded by the RTC and the step limit so a spoofed plain
source cannot move the clock further than the RTC makes plausible; (4) one leap-second lane (smeared or not) for the whole
external set. Details: `docs/reference/host-commissioning.md` §5a.
