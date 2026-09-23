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
    """Peak-vs-local-floor in dB, the floor level, the offset, and an edge flag.

    The floor is a MEDIAN over the guard annulus, never a mean. Two reasons, and the second is
    specific to these stations: a mean is moved by one neighbouring carrier, and WWV's own
    500/600 Hz AM tone sidebands land INSIDE the 400-2000 Hz annulus. They occupy ~20 bins of
    ~5600, so a median ignores them and a mean would quietly raise the floor and understate
    every WWV SNR in the map."""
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
    m = int(np.argmax(sig))
    off = (m - hw) * binhz
    # ⚠ AN ARGMAX AT THE WINDOW EDGE IS NOT A MEASUREMENT OF A CARRIER. If the receiver's
    # clock error pushes the carrier past +-halfwidth, the peak pins to the boundary and the
    # SNR is of whatever sits there. Measured in the AM band tonight, carriers on this dongle
    # sit +2.4 to +5.9 Hz off nominal, so 400 Hz is generous -- but "generous by the numbers I
    # have" is how tonight's occupancy classifier called two 50 kW stations empty.
    edge = abs(off) > 0.8 * halfwidth
    return (10 * np.log10(peak / max(floor, 1e-30)),
            10 * np.log10(max(floor, 1e-30)), off, edge)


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
        snr, fl, off, edge = carrier_snr(x, rate, 137000.0)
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


def report(path):
    """Paired comb-ON/comb-OFF verdicts, PER FREQUENCY.

    ⚠ DOES NOT AVERAGE THE DESENSE ACROSS THE BAND, and the refusal is deliberate. The comb
    envelope is 1/f, so 2.5 MHz carries ~12 dB more comb power than 10 MHz, and the compression
    that drives desense follows TOTAL injected power. Desense is therefore genuinely
    frequency-dependent, and one averaged number would hide exactly the structure worth having
    -- `aggregation-hides-the-signal` applied to a quantity that really does vary."""
    R = json.load(open(path))
    on, off = R.get("comb_on", {}), R.get("comb_off", {})
    print(f"as found: {R['_asfound'].get('ptp0/SDP0')} / {R['_asfound'].get('ptp0/SDP1')}"
          f"   restored: {R.get('_restored',{}).get('ptp0/SDP0')} / "
          f"{R.get('_restored',{}).get('ptp0/SDP1')}")
    print(f"\n{'station':10s} {'obs MHz':>8}  {'SNR on':>8} {'SNR off':>8} {'desense':>8}"
          f"  {'floor off':>9}  verdict")
    for nm, rf, obs, ident in STATIONS:
        a, b = on.get(nm), off.get(nm)
        if not b:
            continue
        de = (b["snr"] - a["snr"]) if a else float("nan")
        v = classify(b["snr"], comb_on=False, identity=None)
        al = " ALIASED-needs-identity" if b["aliased"] else ""
        print(f"{nm:10s} {obs/1e6:8.3f}  {a['snr'] if a else float('nan'):8.2f} "
              f"{b['snr']:8.2f} {de:+8.2f}  {b['floor']:9.2f}  {v}{al}")
    if off:
        f5 = next((v for k, v in off.items() if abs(v["obs"] - 5e6) < 3e5), None)
        f10 = next((v for k, v in off.items() if abs(v["obs"] - 10e6) < 3e5), None)
        if f5 and f10:
            d = f5["floor"] - f10["floor"]
            print(f"\nANTENNA-LEG CROSS-CHECK, comb-OFF so no 1/f assumption:")
            print(f"  floor(5) - floor(10) = {d:+.2f} dB   "
                  f"(night atmospheric noise predicts +10 to +20 dB)")
            print(f"  => {'CONFIRMS a 5 MHz attenuation of %.0f-%.0f dB' % (10-d, 20-d) if d < 5 else 'does NOT confirm the deficit -- the comb-on route needs re-examining'}")


def sweep(idx, rate, gain, nblk, secs, phase):
    from rtldirect import Rtl
    rows = {}
    for nm, rf, obs, ident in STATIONS:
        # ⚠ 0.7 MHz, NEVER 0.3. This dongle has an internal spur at a FIXED +300.664 kHz
        # baseband offset, independent of tuning, and `rtlsdr-two-receiver-traps` carries the
        # rule verbatim: "never tune target-0.3 MHz. Use ~0.7 MHz." The first version of this
        # file used 300e3 and parked every one of the eight targets beside it, which
        # manufactured a 30 dB "CHU 7.85" that vanished with the comb. The tell is in that
        # memory too: a peak whose offset repeats to 0.1 Hz across independent blocks.
        fc = obs + 700e3
        per = []
        for b in range(nblk):
            RX = Rtl(index=idx, rate=rate, freq=fc, direct=2, gain=gain)
            try:
                x, _ = RX.capture(int(rate * secs)); lo = float(RX.freq)
            finally:
                RX.close()
            per.append(carrier_snr(x, rate, obs - lo))
        snr = np.array([r[0] for r in per]); fl = np.array([r[1] for r in per])
        nedge = sum(1 for r in per if r[3])
        offs = np.array([r[2] for r in per])
        # A real carrier's apparent offset wanders with noise; a receiver spur does not.
        # Two free oscillators can never agree to the last digit -- if the offset is
        # bit-identical across independent blocks, you are sitting on a spur.
        spur = len(per) > 2 and float(offs.max() - offs.min()) < 0.05
        rows[nm] = dict(rf=rf, obs=obs, aliased=abs(rf - obs) > 1.0, lo=lo,
                        snr=float(np.median(snr)), snr_sd=float(np.std(snr)),
                        floor=float(np.median(fl)), off=float(np.median([r[2] for r in per])),
                        n=len(per), n_edge=nedge, off_spread=float(offs.max()-offs.min()),
                        spur=bool(spur), phase=phase)
        print(f"  {phase:8s} {nm:9s} {obs/1e6:7.3f} MHz  SNR {np.median(snr):6.2f} dB "
              f"(sd {np.std(snr):.2f})  floor {np.median(fl):7.2f} dB"
              f"{'  [ALIASED]' if abs(rf-obs)>1.0 else ''}"
              f"{'  *** %d/%d AT WINDOW EDGE -- SNR NOT OF A CARRIER ***' % (nedge, len(per))
                 if nedge else ''}"
              f"{'  *** OFFSET BIT-IDENTICAL (%.3f Hz spread) -- THIS IS A SPUR ***'
                 % float(offs.max()-offs.min()) if spur else ''}", flush=True)
    return rows


def find_dongle(serial):
    """Index of the dongle with this serial, or a clear failure naming what IS present.

    The bare `next(...)` this replaces raised StopIteration with no message when the named
    receiver was absent -- and receivers have been swapped four times in two days, so absent
    is the normal case rather than the exceptional one. A factory-default serial of
    `00000001` means either an unwritten dongle or one that has not been physically replugged
    since its EEPROM was written (see `rtlsdr-two-receiver-traps`); both are ambiguous and
    neither can be locked until it has a registry entry."""
    from rtldirect import serial_of, _lib
    present = {}
    for i in range(_lib.rtlsdr_get_device_count()):
        present[serial_of(i)] = i
    if serial in present:
        return present[serial]
    raise SystemExit(
        f"receiver {serial!r} is not on this host.\n"
        f"  present: {sorted(present) or '(none)'}\n"
        f"  Pass --serial with one of those, and check it has a radios.json entry -- an\n"
        f"  unregistered receiver cannot be locked, and an unlocked capture is how a\n"
        f"  neighbour's campaign gets corrupted silently.")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest(); sys.exit(0)
    if "--report" in sys.argv:
        report(sys.argv[sys.argv.index("--report") + 1]); sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--gain", type=float, default=40.2)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--blocks", type=int, default=5)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--ptp-dev", dest="dev", default="/dev/ptp0")
    ap.add_argument("--comb-hz", type=float, default=32000.0)
    ap.add_argument("--out", default="/home/bob/timestation_map.json")
    A = ap.parse_args()
    sys.path.insert(0, "/home/bob"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import require_signals as RS
    from radiolock import radio as _radio
    from rtldirect import serial_of, _lib
    sd_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

    on0, pps0, raw0 = comb_state()            # EXACT state to restore, read not assumed
    print(f"as found on {raw0['_host']}: comb_on={on0} pps_on={pps0}")
    print("  " + "  ".join(f"{k}={v}" for k, v in sorted(raw0.items())
                           if k.startswith("ptp0/") ))

    idx = find_dongle(A.serial)
    out = {"_asfound": raw0, "_meta": dict(gain=A.gain, rate=A.rate, blocks=A.blocks,
                                           secs=A.secs, comb_hz=A.comb_hz, t=time.time())}
    with _radio("bbgresearch-survey-11", "time-station map: comb+PPS toggled, Bob authorised",
                device="comb"), \
         _radio("bbgresearch-survey-11", "time-station availability map",
                resource=f"rtl={A.serial}"):
        try:
            # PAIRED. The comb-off half is what licenses an absence; the comb-on half measures
            # the desense that the rule rests on, so the run validates its own premise.
            if on0:
                out["comb_on"] = sweep(idx, A.rate, A.gain, A.blocks, A.secs, "comb-ON")
            RS.off(A.dev, 1, 1, sdpout=sd_); RS.off(A.dev, 0, 0, sdpout=sd_)
            time.sleep(1.5)
            now_on, now_pps, _ = comb_state()
            assert not now_on and not now_pps, "comb/PPS did not actually go off -- refusing"
            out["comb_off"] = sweep(idx, A.rate, A.gain, A.blocks, A.secs, "comb-OFF")
        finally:
            if on0:
                RS.arm(A.dev, 1, 1, A.comb_hz, sdpout=sd_)
            if pps0:
                RS.arm(A.dev, 0, 0, 1, sdpout=sd_)
            back_on, back_pps, raw1 = comb_state()
            out["_restored"] = raw1
            ok = (back_on == on0 and back_pps == pps0)
            print(f"\nRESTORED comb_on={back_on} pps_on={back_pps}  "
                  f"({'matches as-found' if ok else '*** DOES NOT MATCH AS-FOUND ***'})")
    json.dump(out, open(A.out, "w"), indent=1)
    print(f"wrote {A.out}")
