#!/usr/bin/env python3
"""One-call PN511 Field Sync scoring for a captured block — drop-in for a capture loop.

Written so a caller never has to guess argument conventions: pass the block, the sample rate,
the ACTUAL LO and the pilot's nominal frequency, and get a dict or None.  The pilot-relative
band is derived from `lo` and `pilot_hz`, so retuning or a different channel needs no change.

It never raises.  Any failure returns None and the caller writes a null — because a wrong guess
silently producing plausible sigma figures is worse than an absent column, and a correlation
that throws should not take a six-hour capture loop down with it.

The reference is cached per (rate, lo, pilot) so the cost after the first block is one FFT
correlation, a few tens of ms at 2.4 MS/s.
"""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pn511_core as P

_CACHE = {}

def pn511_block(iq, rate, lo, pilot_hz, guard=0.45):
    """Score the Field Syncs in one block.

    iq       complex baseband block (numpy complex64/128)
    rate     sample rate in Hz (the ACTUAL rate, not the requested one)
    lo       the ACTUAL LO in Hz, from the device, not what was asked for
    pilot_hz the channel's nominal pilot = lower_edge + 309440.559

    returns dict(best, median, n_over, n_slots, jitter_ns, field_ppm, band_lo, band_hi)
            or None if the block cannot be scored.
    """
    try:
        if iq is None or np.size(iq) < 4096:
            return None
        # PILOT-RELATIVE band actually captured.  The capture spans [lo-rate/2, lo+rate/2] in
        # absolute terms, so relative to the pilot it spans (lo-pilot) +- rate/2.  Note the sign:
        # it is lo MINUS pilot.  Getting it backwards mirrors the window onto the suppressed
        # lower sideband, where 8-VSB has almost nothing, and yields a plausibly low sigma
        # rather than an error.
        off = float(lo) - float(pilot_hz)
        half = guard * float(rate)
        band = (off - half, off + half)
        key = (round(float(rate), 3), round(float(lo), 3), round(float(pilot_hz), 3))
        ref = _CACHE.get(key)
        if ref is None:
            ref = P.reference(float(rate), float(lo), float(pilot_hz), [band])
            _CACHE[key] = ref
        x = np.asarray(iq, dtype=np.complex128)       # float32 fft preserves dtype under numpy 2
        s = P.score(P.correlate(x, ref), float(rate))
        fp = s.get("field_period_s")
        return dict(best=float(s["best"]), median=float(s["median"]),
                    n_over=int(s["n_over"]), n_slots=int(s["n_slots"]),
                    jitter_ns=(float(s["jitter_ns"]) if s.get("jitter_ns") == s.get("jitter_ns")
                               else None),
                    field_ppm=((fp - P.FIELD_T)/P.FIELD_T*1e6) if fp else None,
                    band_lo=band[0], band_hi=band[1])
    except Exception:
        return None
