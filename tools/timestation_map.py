#!/usr/bin/env python3
"""Time-station availability map: which of WWV/CHU are receivable here, and how well.

WHAT THIS IS FOR. `bbgld` wants a local availability map as a runtime input, and the time
stations are the controlled version of the diurnal question already measured on the AM band
(which GAINS 2.4 dB of median SNR after dark while LOSING 38% of its usable carriers). Here the
transmitter is known, the power is known, the schedule is known, the reference is caesium, and
the modulation proves identity -- so a diurnal curve means something a broadcast band's cannot.

⚠ THE CENTRAL RULE, AND IT IS ENFORCED RATHER THAN DOCUMENTED: AN ABSENCE MAY NOT BE REPORTED
FROM A COMB-ON CAPTURE. Measured on this bench, a real signal 3 MHz from the comb read 25.3 dB
comb-off against 10.4 dB comb-on -- ~15 dB of desense -- and on the dongle the comb runs ~30 dB
hotter than it needs to be, which "eats 8-bit dynamic range" and already drops PPS detection
from 92 to 24 sigma. So a station that is genuinely receivable can read as absent with the comb
running. "Not detected with a strong comb present" is not "not available", and an availability
map whose negatives are void is worse than no map. Comb-ON captures yield BOUNDS only.

⚠ AND THE COMB STATE IS READ FROM THE PIN, NEVER PASSED IN. A constant in a script is a claim
about hardware; this reads /sys/class/ptp/*/pins/SDP1 and records it beside every row. An
8-hour run once declared 32 kHz with both pins NONE and fitted noise into a plausible answer.

FREQUENCIES. Direct sampling puts Nyquist at 14.4 MHz, so five stations are in band and three
only ALIAS into it:

    WWV  2.500  5.000  10.000      in band
    CHU  3.330  7.850              in band   <- 7.850 is the untested gap between a broken
                                                5 MHz and a clean 10 MHz
    WWV 15.000 -> 13.800           aliased
    WWV 20.000 ->  8.800           aliased
    CHU 14.670 -> 14.130           aliased

An aliased detection is inadmissible on frequency alone -- you cannot tell from where a peak
lands what you are hearing. It becomes admissible only with an IDENTITY test on the modulation.
⚠ CHU DOES NOT USE WWV'S SECOND-29/59 OMISSION, so a WWV-shaped matched filter reads CHU as
absent with the station plainly there. Identity gates are keyed per station, never shared.
"""
import os, sys, glob, json, time, argparse
import numpy as np

STATIONS = [
    # name, true RF Hz, in-band observation Hz, identity scheme
    ("WWV2.5",   2.5e6,   2.5e6,  "wwv"),
    ("CHU3.33",  3.330e6, 3.330e6, "chu"),
    ("WWV5",     5.0e6,   5.0e6,  "wwv"),
    ("CHU7.85",  7.850e6, 7.850e6, "chu"),
    ("WWV10",   10.0e6,  10.0e6,  "wwv"),
    ("WWV20",   20.0e6,   8.800e6, "wwv"),   # aliased about 14.4 MHz
    ("WWV15",   15.0e6,  13.800e6, "wwv"),   # aliased
    ("CHU14.67",14.670e6,14.130e6, "chu"),   # aliased
]
ADC_HZ = 28.8e6


class WrongHost(RuntimeError):
    """The pins being read are not the bench's. Never catch this to continue."""


def comb_state(dev_glob="/sys/class/ptp/ptp*/pins", strict=True):
    """READ the pins. Returns (comb_on, pps_on, raw) -- never a caller's assertion.

    ⚠ AND CHECK THEY ARE THE RIGHT PINS. Run on a workstation this finds four PTP devices with
    every pin at `0 0` and cheerfully reports comb_on=False -- a confident answer from the
    wrong host, which is the exact failure shape this file exists to prevent. The bench's i210
    always has SDP2 on EXTTS for the GNSS PPS, so an all-NONE map means either a dead bench or
    the wrong machine; both must stop the run rather than licence an ABSENT."""
    raw = {}
    for d in sorted(glob.glob(dev_glob)):
        for pin in sorted(glob.glob(os.path.join(d, "SDP*"))):
            try:
                raw[f"{os.path.basename(os.path.dirname(d))}/{os.path.basename(pin)}"] = \
                    open(pin).read().strip()
            except OSError:
                pass
    raw["_host"] = os.uname().nodename
    f = lambda k: any(v.split()[0] == "2" for kk, v in raw.items()
                      if kk.endswith(k) and kk != "_host")
    if strict and not any(v.split()[0] != "0" for kk, v in raw.items()
                          if kk != "_host" and v):
        raise WrongHost(
            f"every SDP on {raw['_host']} reads NONE across {len(raw)-1} pins. The bench keeps "
            f"SDP2 on EXTTS, so this is the wrong host or a dead bench -- refusing to report a "
            f"comb state, because a false 'comb off' would licence an ABSENT verdict.")
    return f("SDP1"), f("SDP0"), raw


def alias_of(f_rf, adc=ADC_HZ):
    """Where a real RF frequency lands after direct sampling at `adc`.

    Fold into the first Nyquist zone: period `adc`, mirrored about adc/2. The first version
    of this rounded to the nearest multiple of adc/2, which put 7.85 MHz -- comfortably INSIDE
    zone 1 -- at 6.55 MHz. Caught by the selftest, which is why the expected values are
    written out per station rather than derived from the same function being tested."""
    r = f_rf % adc
    return adc - r if r > adc / 2.0 else r


def carrier_snr(x, rate, f_bb, halfwidth=400.0, guard=2000.0):
    """Peak-vs-local-floor in dB, plus the floor level, both at baseband offset f_bb.

    The floor is a MEDIAN over the guard annulus -- a mean is moved by one neighbouring
    carrier, and this band is full of them."""
    n = 1 << int(np.floor(np.log2(x.size)))
    X = np.fft.fft(np.asarray(x[:n], dtype=np.complex128) * np.hanning(n))
    P = X.real**2 + X.imag**2
    binhz = rate / n
    k0 = int(round(f_bb / binhz))
    hw = max(int(halfwidth / binhz), 3)
    g = max(int(guard / binhz), hw + 10)
    sig = P[(np.arange(k0 - hw, k0 + hw + 1)) % n]
    ann = np.concatenate([P[(np.arange(k0 - g, k0 - hw)) % n],
                          P[(np.arange(k0 + hw + 1, k0 + g)) % n]])
    floor = float(np.median(ann))
    peak = float(sig.max())
    off = (int(np.argmax(sig)) - hw) * binhz
    return 10 * np.log10(peak / max(floor, 1e-30)), 10 * np.log10(max(floor, 1e-30)), off


def classify(snr_db, comb_on, identity=None, min_snr=12.0):
    """The gate. A comb-ON capture can say PRESENT or BOUNDED -- never ABSENT."""
    if snr_db >= min_snr:
        if identity is False:
            return "UNCONFIRMED"          # level is there, identity test failed
        return "PRESENT" if identity else "PRESENT(level only)"
    if comb_on:
        return "BOUNDED"                  # <-- the refusal: not detected, but not absent
    return "ABSENT(>%.0f dB)" % min_snr


def _selftest():
    rate, n = 2.4e6, 1 << 20
    t = np.arange(n) / rate
    rng = np.random.default_rng(0)
    print("alias arithmetic (direct sampling, Nyquist %.1f MHz):" % (ADC_HZ / 2e6))
    for nm, rf, want, _ in STATIONS:
        got = alias_of(rf)
        flag = "OK" if abs(got - want) < 1 else "MISMATCH"
        print(f"  {nm:9s} {rf/1e6:7.3f} MHz -> {got/1e6:7.3f}  (expected {want/1e6:7.3f})  {flag}")
        assert flag == "OK", f"{nm} alias wrong"

    print("\ncarrier_snr recovers an injected tone at a known level:")
    for want in (30.0, 18.0, 9.0):
        a = 10 ** (want / 20) * 0.02
        x = a * np.exp(2j * np.pi * 137000.0 * t) + 0.02 * (
            rng.standard_normal(n) + 1j * rng.standard_normal(n))
        snr, fl, off = carrier_snr(x, rate, 137000.0)
        print(f"  injected {want:5.1f} dB -> measured {snr:6.1f} dB, offset {off:+.2f} Hz")
        assert snr > want, "processing gain should put measured ABOVE the injected ratio"

    print("\nTHE GATE -- a comb-ON capture must never emit ABSENT:")
    rows = [(5.0, True), (5.0, False), (25.0, True), (25.0, False)]
    for snr, comb in rows:
        v = classify(snr, comb, identity=True)
        print(f"  snr {snr:5.1f} dB, comb {'ON ' if comb else 'OFF'} -> {v}")
        assert not (comb and v.startswith("ABSENT")), "comb-ON emitted an absence"
    assert classify(5.0, True, True) == "BOUNDED"
    assert classify(5.0, False, True).startswith("ABSENT")
    assert classify(25.0, True, False) == "UNCONFIRMED", "level without identity is not presence"

    try:
        on, pps, raw = comb_state()
        print(f"\npin readback on {raw['_host']}: comb_on={on} pps_on={pps}")
    except WrongHost as e:
        print(f"\nWrongHost correctly raised: {e}")
        print("  (expected off the bench -- this is the guard firing, not a failure)")
    print("\nSELFTEST PASSED -- aliases correct, SNR recovers injected levels, and the gate")
    print("refuses to call anything absent while the comb is running.")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest(); sys.exit(0)
    print(__doc__)
