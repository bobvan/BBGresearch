# Can a PTP grandmaster announce a time offset from its own PHC?

*Researched 2026-09-10, at Bob's request, to rule the idea in or out.*

## The idea

Normally a grandmaster's PHC is steered to GPS time, and PTP packets inherit both frequency
and phase from it. Steering the phase, though, disturbs everything else the PHC drives —
in BBG's case the PPS and the comb, whose mutual alignment is the whole point.

So: let the PHC free-run, so PPS and comb edges stay perfectly aligned to each other;
measure the PHC's phase against GPS with the GNSS receiver's EXTINT timestamp; and have the
grandmaster add that dynamically-measured bias to what it announces.

## The mechanism exists

`ptp4l` has per-port configuration options that bias hardware timestamps
([ptp4l(8)](https://manpages.debian.org/unstable/linuxptp/ptp4l.8.en.html)):

- **`egressLatency`** — "the difference in nanoseconds between the actual transmission time
  at the reference plane and the reported transmit time stamp. **This value will be added to
  egress time stamps obtained from the hardware.**" Default 0.
- **`ingressLatency`** — "…**will be subtracted from ingress time stamps** obtained from the
  hardware." Default 0.
- **`delayAsymmetry`** — the transmit/receive path difference.

In two-step mode the Follow_Up's `preciseOriginTimestamp` comes from the hardware egress
timestamp, so `egressLatency` shifts the time the grandmaster announces **without touching
the PHC at all**. That is exactly the requested capability. Both options are present in the
installed linuxptp 4.2 (verified in the `ptp4l` binary and man page).

### Both knobs are needed, not just one

Setting `egressLatency = B` alone does *not* shift a client by B. With `t1` biased by B:

```
offset  = ((t2 − t1 − B) − (t4 − t3)) / 2 = offset_true − B/2
```

— the client moves by only **B/2**, and the computed mean path delay is corrupted by the
same amount. Biasing the ingress side equally and oppositely fixes both:

```
egressLatency = +B,  ingressLatency = −B
    =>  offset = ((t2 − t1 − B) − (t4 + B − t3)) / 2 = offset_true − B
```

which is consistent with the physical statement "this grandmaster's clock reads B late" in
both directions, and leaves the path-delay calculation undistorted.

## Whether it is *practical* depends entirely on how fast B changes

**Scenario A — fully free-running PHC (the literal proposal).** The i226's crystal here sits
about **11 ppm** off, so B grows at ~11 µs/s. Holding 10 ns needs an update every
`10 ns ÷ 11 µs/s ≈ 0.9 ms` — roughly **1100 updates per second**. A config reload is out of
the question, and even a management message at 1 kHz is unrealistic. **Rule this out.**

**Scenario B — steer frequency, never step phase.** This is the version worth keeping. BBG's
KF/LQR drives the PHC's *frequency* only:

- the PHC is syntonized to GPS, so **the comb runs at the correct frequency** — removing the
  11 ppm slide that ruins absolute measurements;
- PPS and comb still derive from one continuously-running timebase, so they stay aligned to
  each other and **no phase step ever disturbs them**;
- B becomes a slowly-varying constant, moved only by residual frequency error. At a
  fractional error of 1e-11, B drifts 10 ns in ~1000 s, so an update every **~15 minutes**
  suffices.

Scenario B gets the benefit Bob is after — no phase steps — while keeping the update rate
trivial. It also happens to fix the problem that wrecked a day of absolute measurements.

## The runtime-update question: partly unresolved

A static config value is reloaded only at startup, which is fine for Scenario B's 15-minute
cadence but inelegant. There is reportedly a **`PORT_CORRECTIONS_NP`** management TLV that
gets and sets `egressLatency`, `ingressLatency` and `delayAsymmetry` while `ptp4l` runs,
described as "enabling an external process to compensate for changes in the network and
timestamping asymmetries" — which is precisely the intended use.

**But it is not available here.** The installed `pmc` (linuxptp 4.2, Debian trixie) lists
only `PORT_DATA_SET_NP`, `PORT_PROPERTIES_NP`, `PORT_STATS_NP`, `PORT_SERVICE_STATS_NP` and
`PORT_HWCLOCK_NP`, and neither the installed binaries nor the Debian *unstable* man page
mention `PORT_CORRECTIONS_NP`. It appears in the release notes of
[libptpmgmt](https://github.com/erezgeva/libptpmgmt), a separate management library. So
treat it as **plausible but unconfirmed for stock linuxptp**; before relying on it, check
the upstream source for the version in use.

## Verdict

**Not impossible — the opposite.** The mechanism is a documented, first-class feature of
the grandmaster implementation, and it needs no patch for a static or slowly-updated bias.

What fails is only the *fully free-running* variant, and it fails on update rate rather than
on principle. The hybrid — frequency-steered, phase-unstepped, constant bias carried in
`egressLatency`/`ingressLatency` — is practical today, and is strictly better for BBG than
the conventional configuration because it removes the phase steps that would otherwise
disturb the PPS/comb alignment.

Worth a bench test before committing to it: confirm that a client actually follows
`egressLatency` by the full amount when `ingressLatency` is set oppositely, since the
B-versus-B/2 subtlety above is exactly the kind of thing that is easy to get wrong and hard
to notice.
