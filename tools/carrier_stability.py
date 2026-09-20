#!/usr/bin/env python3
"""Separate real carriers from search artefacts by TEMPORAL stability.

Written after an overnight AM-band census returned 38 "carriers" of which **two** were real.
The other 36 were the injected comb: where no carrier exists, a peak search inside a window
wider than the comb's exclusion mask finds comb structure instead, and the recovered "offset"
is a deterministic function of the channel's position modulo the comb spacing — so unrelated
channels report *identical* offsets.

Two discriminators, both computable from data a census already produces:

  STABILITY   a real carrier holds its frequency across blocks; an artefact does not.
              Measured: real 0.022-0.044 Hz, artefact 38.6-636.8 Hz.  A gap of 884x with
              NO OVERLAP, which is why a threshold anywhere in the decade between them works.

  COINCIDENCE two independent transmitters cannot share an offset to 0.01 Hz.  Measured:
              +-739.97 Hz on four channels, identical to 0.01 Hz, with identical standard
              deviations.  *This tell was already in the record* — the TV survey of
              2026-09-01 caught receiver spurs the same way and wrote down "identical offsets
              across different channels is the tell" — and it was not reached for, because
              that entry is filed under tuned-receiver LO spurs and this was an LO-free
              receiver with an injected comb.

WHY NOT JUST WIDEN THE COMB MASK: the artefacts sit 345-1016 Hz from their channel centres.
Excluding that much would blank most of a 10 kHz raster, removing real carriers to suppress
artefacts.  Stability costs nothing and removes only the artefacts.

WHAT IT DOES NOT DO: a stable artefact would pass.  Anything phase-locked to the receiver's
own timebase — a spur at an exact multiple of a clock — is stable by construction.  Use the
coincidence test alongside, and keep the injected-signal-off control, which remains the only
test that distinguishes injected from off-air with no assumptions at all.
"""
import numpy as np

def stability_filter(per_channel, sd_max_hz=5.0, min_blocks=100):
    """per_channel: {channel_id: [offset_hz, ...] across blocks} -> (kept, rejected).

    `sd_max_hz` sits in the empty decade between the two measured populations; it is not a
    tuned parameter and any value from ~1 to ~30 Hz gives the same answer on this data.
    """
    kept, rejected = {}, {}
    for ch, offs in per_channel.items():
        o = np.asarray([x for x in offs if x is not None], float)
        if o.size < min_blocks:
            rejected[ch] = dict(reason="too few blocks", n=int(o.size)); continue
        sd = float(np.std(o)); med = float(np.median(o))
        rec = dict(n=int(o.size), median_hz=med, sd_hz=sd)
        (kept if sd <= sd_max_hz else rejected).setdefault(ch, rec)
        if sd > sd_max_hz: rejected[ch]["reason"] = "unstable across blocks"
    return kept, rejected

def coincidence_flags(medians, tol_hz=0.5):
    """medians: {channel_id: median_offset_hz} -> {|offset|: [channels]} for shared values.

    Independent transmitters do not share an offset.  Any group larger than one is
    instrumental until shown otherwise, and the tighter the agreement the stronger the case:
    four channels agreeing to 0.01 Hz is not a coincidence, it is a mechanism.
    """
    groups = {}
    for ch, m in medians.items():
        key = round(abs(float(m)) / tol_hz) * tol_hz
        groups.setdefault(key, []).append(ch)
    return {k: v for k, v in groups.items() if len(v) > 1}
