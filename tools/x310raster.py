#!/usr/bin/env python3
r"""Does the fitted LO offset track the tuning request, or stay put?

THE QUESTION.  Three receivers of three different architectures report a comb-
referenced LO offset near -14.4 kHz at UHF (RTL-SDR -14.8, RSPduo -14.4, X310
-14.4), while the RSPduo reads +0.9 Hz at 10 MHz.  On the X310 that offset is
-28 ppm at 516.5 MHz, which a GNSS-disciplined LO cannot have.  So either the
receivers are not tuned where they report, or the comb is not where we think it
is.  See `2026-09-18-x310-known-bad-reference-RESULT.md`.

THE DISCRIMINATOR.  Change the REQUESTED frequency by a known delta and watch the
fitted offset:

    lo_err(f0 + d) - lo_err(f0)  ~=  -d   ->  the LO did NOT move.  It is stuck on
                                             a synthesiser raster and get_rx_freq()
                                             is not reporting the whole truth.
                                             The comb is innocent.
    lo_err(f0 + d) - lo_err(f0)  ~=   0   ->  the LO tracked the request exactly.
                                             The offset belongs to the comb or to
                                             the analysis, not to the tuning.

The X310 is the right instrument for this precisely because its reference is known
good, so the LO is the only free variable left in the tuning path.

DELTAS SPAN SIX DECADES, and deliberately include 16 kHz (half a comb spacing),
32 kHz (exactly one) and 64 kHz (two).  A raster coarser than a comb spacing and
one finer than it produce completely different signatures, and the harmonic-
numbering ambiguity that started this lives at exactly half a spacing.

ORDER IS SHUFFLED, and the base frequency is re-measured every few points.  The
reference drifts -- measured at -0.025 ppm/min while warming
(`rspduo-clock-and-lo`), which is 13 Hz/min at 516 MHz and would swamp the small
deltas.  A monotonic sweep would confound drift with the effect exactly as it did
this morning, where "-2.5 Hz per kHz tuned" and "-24 Hz per minute" were the same
straight line.  The interleaved base points MEASURE the drift so it can be removed.
"""
import argparse, json, os, random, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rspclock import analyse
from radiolock import radio
from x310cap import X310

DELTAS_HZ = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1_000, 2_000, 5_000,
             10_000, 16_000, 20_000, 32_000, 50_000, 64_000, 100_000]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--base", type=float, default=516.5e6)
    ap.add_argument("--rate", type=float, default=4e6)
    ap.add_argument("--nfft", type=int, default=1 << 21)
    ap.add_argument("--capture-s", type=float, default=0.6)
    ap.add_argument("--gain-reduction", type=float, default=6.0)
    ap.add_argument("--base-every", type=int, default=4,
                    help="re-measure the base frequency every N points, to track drift")
    ap.add_argument("--seed", type=int, default=20260918)
    ap.add_argument("--comb", type=float, default=None,
                    help="the comb frequency actually injected, Hz")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="x310raster.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="X310 LO raster: does lo_err track the request?")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    deltas = [d * s for d in DELTAS_HZ for s in (+1, -1)]
    random.Random(a.seed).shuffle(deltas)
    # interleave base measurements
    plan = []
    for i, d in enumerate(deltas):
        if i % a.base_every == 0:
            plan.append(0.0)
        plan.append(float(d))
    plan.append(0.0)

    print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")
    print(f"  base {a.base/1e6:.6f} MHz, {a.rate/1e6:.3f} MS/s, "
          f"{a.nfft/a.rate*1e3:.0f} ms analysed")
    print(f"  {len(plan)} points ({plan.count(0.0)} base), shuffled, seed {a.seed}\n")
    print("       delta Hz   reported-request   lo_err Hz    d(lo_err)   clock ppm  resid")

    rows = []
    with radio(a.who, a.what, resource=a.addr), open(a.out, "a") as fh:
        r = X310(a.addr, rate=a.rate, freq=a.base, gain_reduction=a.gain_reduction)
        try:
            for d in plan:
                req = a.base + d
                got = r.set_freq_checked(req, tol_hz=1e6)
                res = analyse_block(r, a.nfft, nsamp, a.comb)
                row = {"t": time.time(), "delta_hz": d, "requested_hz": req,
                       "reported_hz": got, "reported_minus_request": got - req,
                       "config": a.config, **res}
                rows.append(row)
                fh.write(json.dumps(row) + "\n"); fh.flush()
                if res.get("lo_err_hz") is None:
                    print(f"   {d:+11.0f}   {got-req:+14.3f}   -- {res.get('why','no fit')}")
                else:
                    print(f"   {d:+11.0f}   {got-req:+14.3f}   {res['lo_err_hz']:+11.1f}"
                          f"               {res['ppm']:+9.4f}  {res['fit_resid_hz']:6.3f}")
        finally:
            r.set_freq(a.base)
            r.close()

    judge(rows, a.base)
    print(f"\n  wrote {a.out}")


def analyse_block(r, nfft, nsamp, comb_hz=None):
    x, rep = r.capture(nsamp)
    if x is None or not rep["clean"]:
        return {"why": "capture not clean", "capture": rep}
    res = analyse(x, r.freq, r.rate, nfft, comb_hz)
    del x
    c = res.get("comb") or {}
    return {"lo_err_hz": c.get("lo_err_hz"), "ppm": c.get("ppm"),
            "fit_resid_hz": c.get("fit_resid_hz"),
            "grid_resid_hz": res.get("comb", {}).get("resid_hz"),
            "n_lines": c.get("n_lines"), "capture": rep,
            "why": None if c.get("lo_err_hz") is not None else "no comb fit"}


def judge(rows, base):
    ok = [r for r in rows if r.get("lo_err_hz") is not None]
    if len(ok) < 6:
        print("\n  too few usable points to judge")
        return
    t = np.array([r["t"] for r in ok]); t -= t[0]
    d = np.array([r["delta_hz"] for r in ok])
    lo = np.array([r["lo_err_hz"] for r in ok])
    base_m = d == 0.0
    print(f"\n  {len(ok)}/{len(rows)} points usable, {base_m.sum()} at the base frequency")
    if base_m.sum() >= 3:
        # drift, measured on the base points ALONE -- they share one frequency,
        # so anything they show over time is drift and nothing else
        c = np.polyfit(t[base_m], lo[base_m], 1)
        print(f"  DRIFT, from the base points only: {c[0]*60:+.2f} Hz/min "
              f"(scatter about it {np.std(lo[base_m]-np.polyval(c,t[base_m])):.2f} Hz)")
        lo_corr = lo - np.polyval(c, t)          # remove drift before judging
    else:
        print("  too few base points to measure drift -- NOT removed")
        lo_corr = lo - lo.mean()
    off = ~base_m
    x, y = d[off], lo_corr[off] - np.mean(lo_corr[base_m]) if base_m.sum() else lo_corr[off]
    s = np.polyfit(x, y, 1)[0]
    print(f"\n  d(lo_err) / d(request) = {s:+.4f}")
    print(f"     -1 means the LO did NOT move (synthesiser raster; get_rx_freq lies)")
    print(f"      0 means the LO tracked exactly (offset belongs to comb/analysis)")
    print("\n     delta Hz   d(lo_err) drift-removed   ratio")
    for dd in sorted(set(abs(v) for v in x)):
        m = np.abs(x) == dd
        for sgn in (+1, -1):
            mm = m & (np.sign(x) == sgn)
            if mm.any():
                v = float(np.mean(y[mm]))
                print(f"   {sgn*dd:+11.0f}   {v:+18.2f}          {v/(sgn*dd):+7.3f}")


if __name__ == "__main__":
    main()
