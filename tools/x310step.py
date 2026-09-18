#!/usr/bin/env python3
r"""Locate the frequency where the comb's fitted intercept steps by ~4388 Hz.

MEASURED on the LO-free BasicRX (`2026-09-18-comb-offset-is-not-an-LO.md`): the
fitted intercept is ~0 Hz at 50-60 MHz and ~+4388 Hz at 70-80 MHz, with 64 MHz
returning half the step and an elevated fit residual -- the signature of two line
families present at once.  This maps the transition.

WHAT THE SHAPE WILL MEAN
  * a SHARP edge -> one family stops and another starts, so something in the
    injector or the comb generator changes state at a particular frequency.
  * a GRADUAL crossover -> both families exist throughout and their relative
    strength varies, so the step is where they cross in amplitude, not where
    either begins.  Then the 50% point is a property of the two envelopes and not
    a boundary at all.
The fit residual discriminates too: it is elevated wherever the fit is averaging
a mixture, so the residual should peak across the crossover and be low on both
plateaus.

ORDER IS SHUFFLED as a matter of course.  Drift is only ~12 Hz/min here against a
4388 Hz step, so it cannot confound this one -- but a monotonic sweep already
manufactured a false result once today, and the habit is cheaper than the
re-analysis.
"""
import argparse, json, os, random, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rspclock import analyse
from radiolock import radio
from x310cap import X310

MIN_DISC_DB = 6.0


def measure(r, fc, nfft, nsamp, reps=1, comb_hz=None):
    out = []
    r.set_freq_checked(fc, tol_hz=1e3)
    for _ in range(reps):
        x, rep = r.capture(nsamp)
        if x is None or not rep["clean"]:
            continue
        res = analyse(x, r.freq, r.rate, nfft, comb_hz)
        del x
        c = res.get("comb") or {}
        if c.get("lo_err_hz") is None:
            continue
        if (c.get("discriminant_db") or -99) < MIN_DISC_DB:
            continue
        out.append({"lo_err_hz": c["lo_err_hz"], "ppm": c["ppm"],
                    "fit_resid_hz": c["fit_resid_hz"],
                    "discriminant_db": c["discriminant_db"],
                    "lines_used": c["lines_used"], "parity": c["parity"]})
    if not out:
        return None
    m = {k: float(np.median([o[k] for o in out]))
         for k in ("lo_err_hz", "ppm", "fit_resid_hz", "discriminant_db")}
    m["n_ok"] = len(out)
    m["spread_hz"] = float(max(o["lo_err_hz"] for o in out)
                           - min(o["lo_err_hz"] for o in out))
    m["parities"] = sorted({o["parity"] for o in out})
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--f-lo", type=float, default=58e6)
    ap.add_argument("--f-hi", type=float, default=68e6)
    ap.add_argument("--points", type=int, default=21)
    ap.add_argument("--rate", type=float, default=4e6)
    ap.add_argument("--nfft", type=int, default=1 << 21)
    ap.add_argument("--capture-s", type=float, default=0.6)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--refine-khz", type=float, default=50.0)
    ap.add_argument("--seed", type=int, default=20260918)
    ap.add_argument("--comb", type=float, default=None,
                    help="the comb frequency actually injected, Hz")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="x310step.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="locate the comb intercept step")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    grid = list(np.linspace(a.f_lo, a.f_hi, a.points))
    order = list(range(len(grid)))
    random.Random(a.seed).shuffle(order)
    print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")
    print(f"  {a.points} points {a.f_lo/1e6:.3f}-{a.f_hi/1e6:.3f} MHz, shuffled, "
          f"{a.reps} blocks each, {a.nfft/a.rate*1e3:.0f} ms analysed\n")

    res = {}
    with radio(a.who, a.what, resource=a.addr), open(a.out, "a") as fh:
        r = X310(a.addr, rate=a.rate, freq=grid[0], gain_reduction=0.0,
                 subdev_match=a.subdev, antenna=a.antenna)
        try:
            for i in order:
                fc = float(grid[i])
                m = measure(r, fc, a.nfft, nsamp, a.reps, a.comb)
                rec = {"t": time.time(), "fc": fc, "config": a.config,
                       "coarse": True, **(m or {"why": "no trusted fit"})}
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                if m:
                    res[fc] = m
            print("       MHz      lo_err Hz   spread   resid Hz   disc dB  parity")
            for fc in sorted(res):
                m = res[fc]
                print(f"   {fc/1e6:9.4f}  {m['lo_err_hz']:+10.2f}  {m['spread_hz']:7.2f}  "
                      f"{m['fit_resid_hz']:9.4f}  {m['discriminant_db']:7.1f}  "
                      f"{','.join(m['parities'])}")
            if len(res) < 4:
                print("\n  too few points to locate a step"); return
            f = np.array(sorted(res))
            v = np.array([res[k]["lo_err_hz"] for k in f])
            lo_plateau, hi_plateau = np.median(v[:3]), np.median(v[-3:])
            mid = 0.5 * (lo_plateau + hi_plateau)
            print(f"\n  plateaus: {lo_plateau:+.2f} Hz below, {hi_plateau:+.2f} Hz above; "
                  f"midpoint {mid:+.2f} Hz")
            # transition width: the span over which lo_err sits between the plateaus
            band = (v > min(lo_plateau, hi_plateau) + 0.1 * abs(hi_plateau - lo_plateau)) & \
                   (v < max(lo_plateau, hi_plateau) - 0.1 * abs(hi_plateau - lo_plateau))
            if band.any():
                print(f"  intermediate at {band.sum()} coarse point(s): "
                      f"{f[band].min()/1e6:.4f} - {f[band].max()/1e6:.4f} MHz "
                      f"-- a CROSSOVER, not a sharp edge")
            else:
                print("  no intermediate coarse point -- consistent with a SHARP edge")
            k = int(np.argmax(np.abs(np.diff(v))))
            lo_f, hi_f = f[k], f[k + 1]
            print(f"  largest jump between {lo_f/1e6:.4f} and {hi_f/1e6:.4f} MHz "
                  f"({v[k]:+.1f} -> {v[k+1]:+.1f} Hz)")
            if a.refine_khz <= 0:
                return
            print(f"\n  bisecting to {a.refine_khz:.0f} kHz on the midpoint {mid:+.1f} Hz")
            below_is_low = v[k] < mid
            while (hi_f - lo_f) > a.refine_khz * 1e3:
                mfq = 0.5 * (lo_f + hi_f)
                m = measure(r, mfq, a.nfft, nsamp, a.reps, a.comb)
                rec = {"t": time.time(), "fc": mfq, "config": a.config,
                       "bisect": True, **(m or {"why": "no trusted fit"})}
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                if not m:
                    print(f"    {mfq/1e6:.4f} MHz unusable -- stopping"); break
                print(f"    {mfq/1e6:9.4f} MHz  lo_err {m['lo_err_hz']:+9.2f}  "
                      f"resid {m['fit_resid_hz']:.4f}")
                if (m["lo_err_hz"] < mid) == below_is_low:
                    lo_f = mfq
                else:
                    hi_f = mfq
            else:
                print(f"\n  STEP at {0.5*(lo_f+hi_f)/1e6:.4f} MHz "
                      f"+-{(hi_f-lo_f)/2e3:.0f} kHz")
        finally:
            r.close()
    print(f"\n  wrote {a.out}")


if __name__ == "__main__":
    main()
