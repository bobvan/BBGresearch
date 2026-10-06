#!/usr/bin/env python3
"""Terminated noise-floor and birdie baseline -- the FIRST step for any new receiver, and the
thing to RE-RUN whenever a later result surprises you (Bob, 2026-09-26).

Why first, and why it is the baseline rather than merely the convenient setup:
  * it is a property of the RECEIVER ALONE -- no injector, no antenna, no chain to declare;
  * it is the trivial bench setup, so there is nothing to mis-wire;
  * it is the ONLY receiver measurement that is EXACTLY REPRODUCIBLE later.  A 50 ohm load is
    a 50 ohm load in six months; "the chain as it was that day" is not.  That is what makes it
    a baseline you can diff against instead of a number you can only re-quote.

So it PERSISTS, and each run DIFFS against the most recent prior record for that receiver.  A
reproducible measurement that is not retained buys nothing -- the reproducibility is only
realised at the comparison.

THE GATE KNOWS HOW MANY BINS IT SEARCHED.  For N bins of exponentially-distributed noise power
the expected maximum is about ln(N) times the mean, i.e. 10*log10(ln N / ln 2) dB above the
MEDIAN -- 13.2 dB at N = 2^21.  A "+10 dB over the median" gate is therefore BELOW the noise
ceiling and passes thousands of empty bins; the first version of this file did exactly that and
reported 3572 spurs.  The gate is computed from N, with margin, and DC plus the band edges are
excluded because the DDC's own DC spike and the +-rate/2 decimation edges are instrumental.
"""
import json, os, sys, time, math, glob, argparse

# ---- CLI FIRST, before any hardware import: --help must never touch the bench (CLAUDE.md, the
# ---- rsp* lesson -- a --help that starts a gain sweep and toggles SDP1 is how a bench gets disarmed).
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", default=os.environ.get("DONGLE", "rtl-NESDR1").replace("rtl-", ""),
                help="dongle EEPROM serial (registry name is rtl-<serial>); default $DONGLE or NESDR1")
ap.add_argument("--direct", choices=["1", "2", "registry"], default="registry",
                help="direct-sampling branch: 1 (I) / 2 (Q) explicitly, or 'registry' to read the MEASURED "
                     "branch from radios.json (refuses if none). A NEW dongle has no registry entry: pass the "
                     "branch the ADC-liveness sweep (adcsweep.py) proved, and say so in --basis")
ap.add_argument("--basis", default="", help="one line on how --direct was established (recorded in the JSON)")
ap.add_argument("--mode", choices=["direct", "tuner"], default="direct",
                help="direct (HF, 0-14.4 MHz windows) or tuner (R820T path; needs --tunes in Hz)")
ap.add_argument("--tunes", type=float, nargs="*", help="override tune list in Hz (tuner mode requires it)")
ap.add_argument("--reps", type=int, default=int(os.environ.get("REPS", "3")))
ap.add_argument("--holder", default=os.environ.get("RADIOLOCK_HOLDER", "caleb-birdies"),
                help="radiolock holder name")
ap.add_argument("--store", default=os.environ.get("BIRDIE_STORE", "/home/bob/birdies"))
ap.add_argument("--selftest", action="store_true", help="exercise the gate and analyser on synthetic data; no hardware")
ap.add_argument("--gain", type=float, default=0.0, help="tuner-mode gain in dB (R820T table); ignored in direct mode. Take the baseline at gain 0 (converter floor) AND a representative gain (29.7) -- spurs that scale with gain sit ahead of the gain stage")
ap.add_argument("--input", default="50 ohm terminator at the dongle",
                help="what is on the connector, recorded verbatim in the JSON; say ASSUMED if you did not see it")
args = ap.parse_args()

NAME   = f"rtl-{args.serial}"
RATE   = 2.4e6
NSAMP  = 1 << 21
REPS   = args.reps
TUNES  = args.tunes if args.tunes else [1.2e6, 3.6e6, 6.0e6, 8.4e6, 10.8e6, 13.2e6]
MARGIN = 6.0                      # dB above the expected noise maximum
EDGE   = 0.06                     # fraction of each band edge to exclude
DCEX   = 3e3                      # Hz either side of the tune centre to exclude
STORE  = args.store
if args.mode == "tuner" and not args.tunes:
    ap.error("--mode tuner needs --tunes (Hz); the direct-sampling windows do not apply above 24 MHz")

sys.path.insert(0, "/home/bob/tools")
import numpy as np


def branch_for(name, registry="/home/bob/tools/radios.json"):
    with open(registry) as fh:
        dev = json.load(fh)["devices"].get(name)
    if dev is None or "direct_branch" not in dev:
        raise KeyError(f"{name}: no measured direct_branch -- refusing to guess")
    return int(dev["direct_branch"])


def index_of_serial(serial):
    for i in range(rd._lib.rtlsdr_get_device_count()):
        if rd.serial_of(i) == serial:
            return i
    raise RuntimeError(f"no dongle with serial {serial!r}")


def gate_db(nbins):
    """dB above the MEDIAN that the noise maximum is expected to reach, plus margin."""
    return 10.0*math.log10(math.log(nbins)/math.log(2.0)) + MARGIN


def analyse(x, rate, tune):
    n = 1 << int(np.floor(np.log2(x.size)))
    X = np.fft.fftshift(np.fft.fft(x[:n]*np.hanning(n)))
    P = (X.real.astype(np.float64)**2 + X.imag.astype(np.float64)**2)/float(n)**2
    f = tune + np.fft.fftshift(np.fft.fftfreq(n, 1.0/rate))
    keep = np.ones(n, bool)
    e = int(EDGE*n)
    keep[:e] = keep[-e:] = False                      # +-rate/2 decimation edges
    keep[np.abs(f - tune) < DCEX] = False             # the DDC's own DC spike
    med = float(np.median(P[keep]))
    db = 10*np.log10(P/med + 1e-300)
    g = gate_db(int(keep.sum()))
    hits = np.flatnonzero(keep & (db > g))
    out = {}
    for i in hits:
        k = round(f[i]/2000.0)                        # 2 kHz buckets: one line, one row
        if k not in out or db[i] > out[k][1]:
            out[k] = (float(f[i]), float(db[i]))
    # PERSIST THE MARGIN, NOT THE VERDICT.  A spur count of zero hides how close the loudest
    # feature came to the gate, and that margin is the quantity a future baseline comparison
    # needs -- a birdie appearing later shows up as the margin shrinking long before it shows
    # up as a count going from 0 to 1.
    ib = int(np.argmax(np.where(keep, db, -np.inf)))
    return med, out, g, float(db[ib]), float(f[ib])


def modal_spacing(freqs):
    if len(freqs) < 4:
        return None
    d = np.diff(np.sort(np.array(freqs)))
    d = d[d > 1e3]
    if d.size < 3:
        return None
    h, edges = np.histogram(d, bins=60)
    j = int(np.argmax(h))
    return float((edges[j] + edges[j+1])/2), int(h[j]), int(d.size)


def main():
    global rd, radio
    import rtldirect as rd
    from radiolock import radio
    if args.mode == "tuner":
        br = 0
    elif args.direct == "registry":
        br = branch_for(NAME)
    else:
        br = int(args.direct)
        if not args.basis:
            ap.error("--direct given explicitly: --basis must say how it was established (e.g. 'adcsweep 2026-10-03')")
    idx = index_of_serial(args.serial)
    rec = {"receiver": NAME, "mode": args.mode, "branch": br, "branch_basis": args.basis or "registry",
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "rate": RATE, "nsamp": NSAMP, "reps": REPS, "input": args.input, "tuner_gain_db": (args.gain if args.mode == "tuner" else None),
           "windows": {}}
    print(f"  {NAME}  mode={args.mode} branch={br}  TERMINATED  {REPS} reps/window")
    print(f"  gate: +{gate_db(NSAMP):.1f} dB over the window median "
          f"(expected noise max +{gate_db(NSAMP)-MARGIN:.1f} dB for {NSAMP} bins, +{MARGIN:.0f} margin)")
    print(f"  excluded: DC +-{DCEX/1e3:g} kHz and the outer {EDGE*100:g}% of each band edge\n")
    with radio(args.holder, "terminated birdie baseline", device=NAME):
        for tune in TUNES:
            r = rd.Rtl(idx, rate=RATE, freq=tune, direct=br, gain=(args.gain if args.mode == "tuner" else None))
            seen, meds, pk, maxes = None, [], 0.0, []
            for _ in range(REPS):
                x, _rep = r.capture(NSAMP)
                pk = max(pk, float(np.abs(x).max()))
                med, s, g, mx, mxf = analyse(x, RATE, tune)
                maxes.append((mx, mxf))
                meds.append(med)
                seen = dict(s) if seen is None else {k: (s[k][0], min(seen[k][1], s[k][1]))
                                                     for k in (seen.keys() & s.keys())}
            r.close()
            fl = 10*np.log10(float(np.median(meds)) + 1e-300)
            sp = modal_spacing([v[0] for v in seen.values()])
            top = sorted(seen.values(), key=lambda v: -v[1])[:4]
            mx, mxf = min(maxes)          # the WEAKEST of the per-rep maxima: repeatable margin
            rec["windows"][f"{tune/1e6:g}"] = {
                "floor_db": fl, "adc_peak": pk, "n_spurs": len(seen),
                "loudest_db_over_floor": mx, "loudest_hz": mxf, "gate_db": g,
                "modal_spacing_hz": (sp[0] if sp else None),
                "top": [{"hz": t[0], "db_over_floor": t[1]} for t in top]}
            print(f"  tune {tune/1e6:5.1f} MHz  ADCpeak {pk:7.5f}  floor {fl:8.2f} dB  "
                  f"spurs {len(seen):3d}" + (f"  modal spacing {sp[0]/1e3:8.2f} kHz "
                                             f"({sp[1]}/{sp[2]} gaps)" if sp else ""))
            print(f"       loudest in-band feature {mxf/1e6:9.5f} MHz at +{mx:5.2f} dB "
                  f"(gate +{g:.1f}, so margin {mx-g:+.2f} dB)")
            for t in top:
                print(f"       {t[0]/1e6:9.5f} MHz   +{t[1]:6.2f} dB")

    os.makedirs(STORE, exist_ok=True)
    tag = f"{NAME}-{args.mode}" + (f"-g{args.gain:g}" if args.mode == "tuner" else f"-d{br}")
    prior = sorted(glob.glob(os.path.join(STORE, f"{tag}-*.json")))
    path = os.path.join(STORE, f"{tag}-{rec['utc'].replace(':','')}.json")
    with open(path, "w") as fh:
        json.dump(rec, fh, indent=1)
    print(f"\n  persisted {path}")

    if prior:
        with open(prior[-1]) as fh:
            old = json.load(fh)
        print(f"  DIFF against {os.path.basename(prior[-1])} ({old.get('utc')}):")
        print(f"    {'window':>8}  {'floor now':>10} {'floor was':>10} {'delta':>7}   "
              f"{'spurs now':>9} {'was':>5}")
        for k, w in rec["windows"].items():
            o = old.get("windows", {}).get(k)
            if not o:
                print(f"    {k:>8}  {w['floor_db']:10.2f} {'-':>10} {'-':>7}   "
                      f"{w['n_spurs']:9d} {'-':>5}")
                continue
            print(f"    {k:>8}  {w['floor_db']:10.2f} {o['floor_db']:10.2f} "
                  f"{w['floor_db']-o['floor_db']:+7.2f}   {w['n_spurs']:9d} {o['n_spurs']:5d}")
    else:
        print("  no prior record for this receiver -- this IS the baseline")


def selftest():
    rng = np.random.default_rng(1)
    n = NSAMP
    noise = (rng.standard_normal(n) + 1j*rng.standard_normal(n)) / 127.5
    med, spurs, g, mx, _ = analyse(noise, RATE, 6.0e6)
    assert len(spurs) == 0, f"gate passed {len(spurs)} empty bins on pure noise (gate +{g:.1f} dB)"
    t = np.arange(n) / RATE
    tone = noise + 0.02*np.exp(2j*np.pi*300e3*t)      # one line, 300 kHz off the tune
    med2, spurs2, g2, mx2, mxf = analyse(tone, RATE, 6.0e6)
    assert len(spurs2) == 1 and abs(mxf - 6.3e6) < 3e3, f"gate missed the synthetic spur: {spurs2}"
    print(f"  selftest OK: gate +{g:.1f} dB; 0 spurs on noise (loudest {mx:+.2f} dB vs gate); "
          f"1 spur on noise+tone at {mxf/1e6:.4f} MHz (+{mx2:.1f} dB)")

if __name__ == "__main__":
    if args.selftest:
        selftest()
    else:
        main()
