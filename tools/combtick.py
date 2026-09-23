#!/usr/bin/env python3
r"""Measure the SYSTIM tick by fitting the comb's sideband envelope.

The comb's PEROUT edge is quantized to one SYSTIM tick, producing a sawtooth
phase modulation whose spectral lines are `|sinc(a - k)|` with `a = f / f_tick`
(`2026-09-18-comb-phase-modulation-4.4kHz.md`).  So the RATIO of the carrier to
the k=1 line measures `f_tick` directly:

    carrier - k1  =  20*log10( |sinc(a)| / |sinc(a-1)| )      dB

WHY A WIDE SWEEP AND NOT REPEATS AT THE CROSSOVER.  The obvious measurement is
the crossing at f_tick/2, where the two lines are equal -- but that is exactly
where the ratio is FLATTEST, so it has the least leverage per measurement.  A
1.6% change in f_tick moves the predicted ratio by 0.16 dB at 30 MHz and 0.57 dB
at 95 MHz.  Fitting the whole envelope beats any number of repeats at the
crossing, and an earlier attempt to locate the crossing directly ended up resting
on a single -2.3 sigma point.

REQUIRES AN LO-FREE RECEIVER.  The fold's offset 0 is a true multiple of the comb
spacing only if the receiver is tuned where it reports.  On anything with an LO
the profile is displaced by an unknown amount and k cannot be identified -- see
the failed RTL-SDR attempt in that document.  BasicRX has no mixer, so offset 0
is the grid by construction.

AND A BAND THE RECEIVER CAN HANDLE.  The same document records a null test that
failed because 118-137 MHz is the aeronautical AM band and real carriers survive
the fold (60 periods suppress a carrier by only ~18 dB).  This sweep stays below
100 MHz, and every point reports its third-strongest line so contamination is
visible rather than silently folded into the fit.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combfold import plan_fft
from radiolock import radio
from x310cap import X310


def profile(r, comb, fc_want, nfft, bpc):
    fc = round(fc_want / comb) * comb
    got = r.set_freq_checked(fc, tol_hz=1e3)
    x, rep = r.capture(nfft)
    if x is None or not rep["clean"]:
        return None, None, None
    X = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                   * np.hanning(nfft)))
    pw = np.abs(X) ** 2
    del X, x
    c = nfft // 2
    nper = int(0.40 * nfft / bpc)
    prof = pw[c - nper * bpc: c + nper * bpc].reshape(2 * nper, bpc).mean(axis=0)
    del pw
    prof = np.roll(prof, bpc // 2)
    off = (np.arange(bpc) - bpc // 2) * (r.rate / nfft)
    return got, off, 10 * np.log10(prof / np.median(prof))


def level_at(off, db, target, halfwidth):
    m = np.abs(off - target) < halfwidth
    idx = np.where(m)[0]
    if len(idx) < 3:
        return None
    return float(db[idx].max())


def third_line(off, db, exclude, guard=1500.0):
    """Strongest peak that is NOT one of the lines we expect -- a contamination
    monitor.  A real carrier surviving the fold shows up here."""
    i = np.where((db[1:-1] > db[:-2]) & (db[1:-1] > db[2:]))[0] + 1
    i = i[np.argsort(-db[i])]
    for k in i:
        if all(abs(off[k] - e) > guard for e in exclude):
            return float(off[k]), float(db[k])
    return None, None


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--fm", type=float, default=4400.0)
    ap.add_argument("--rate", type=float, default=4e6)
    ap.add_argument("--seconds", type=float, default=1.0)
    ap.add_argument("--f-lo", type=float, default=30e6)
    ap.add_argument("--f-hi", type=float, default=95e6)
    ap.add_argument("--points", type=int, default=17)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="combtick.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="measure the SYSTIM tick from the sideband envelope")
    a = ap.parse_args()

    nfft, bpc = plan_fft(a.comb, a.rate, a.seconds)
    print(f"  CONFIG DECLARED: {a.config!r} · comb DECLARED {a.comb:.0f} Hz")
    print(f"  nfft {nfft} ({nfft/a.rate:.3f} s), {bpc} bins per comb period, exact")
    print(f"  {a.points} points {a.f_lo/1e6:.0f}-{a.f_hi/1e6:.0f} MHz, {a.reps} passes each\n")
    print("       MHz    carrier dB    k1 dB    carrier-k1   spread   contaminant")

    fs, ratios, sds = [], [], []
    with radio(a.who, a.what, resource=a.addr), open(a.out, "a") as fh:
        grid = np.linspace(a.f_lo, a.f_hi, a.points)
        r = X310(a.addr, rate=a.rate, freq=grid[0], gain_reduction=0.0,
                 subdev_match=a.subdev, antenna=a.antenna)
        try:
            for want in grid:
                vals, meta = [], None
                for _ in range(a.reps):
                    got, off, db = profile(r, a.comb, float(want), nfft, bpc)
                    if got is None:
                        continue
                    c0 = level_at(off, db, 0.0, 0.05 * a.comb)
                    c1 = level_at(off, db, a.fm, 0.25 * a.fm)
                    if c0 is None or c1 is None:
                        continue
                    xo, xd = third_line(off, db, [0.0, a.fm, -a.fm,
                                                  2 * a.fm, -2 * a.fm])
                    vals.append((c0, c1, xo, xd))
                    meta = got
                if not vals:
                    print(f"   {want/1e6:8.3f}   -- no usable pass")
                    continue
                c0 = float(np.median([v[0] for v in vals]))
                c1 = float(np.median([v[1] for v in vals]))
                d = np.array([v[0] - v[1] for v in vals])
                xd = float(np.median([v[3] for v in vals if v[3] is not None] or [np.nan]))
                xo = vals[0][2]
                # a contaminant within 6 dB of the weaker real line is a problem
                dirty = xd > min(c0, c1) - 6.0
                fh.write(json.dumps({"t": time.time(), "fc": meta, "comb_hz": a.comb,
                                     "carrier_db": c0, "k1_db": c1,
                                     "ratio_db": c0 - c1, "n": len(vals),
                                     "sd_db": float(d.std()),
                                     "contaminant_hz": xo, "contaminant_db": xd,
                                     "dirty": bool(dirty), "config": a.config}) + "\n")
                fh.flush()
                print(f"   {meta/1e6:8.3f}   {c0:8.2f}  {c1:8.2f}   {c0-c1:+9.2f}  "
                      f"{d.std():6.2f}   {xd:6.1f} dB @ {xo:+8.0f} Hz"
                      + ("   <- DIRTY, excluded" if dirty else ""))
                if not dirty:
                    fs.append(meta); ratios.append(c0 - c1)
                    sds.append(max(d.std(), 0.15))
        finally:
            r.close()

    fs, ratios, sds = np.array(fs), np.array(ratios), np.array(sds)
    if len(fs) < 4:
        print("\n  too few clean points to fit")
        return
    def pred(f, t):
        A = f / t
        return 20 * np.log10(np.abs(np.sinc(A)) / np.abs(np.sinc(A - 1)))
    grid_t = np.linspace(105e6, 150e6, 4501)
    chi = np.array([np.sum(((ratios - pred(fs, t)) / sds) ** 2) for t in grid_t])
    k = int(np.argmin(chi))
    best, cmin = grid_t[k], chi[k]
    lo = grid_t[:k][chi[:k] > cmin + 1]
    hi = grid_t[k:][chi[k:] > cmin + 1]
    lo = lo[-1] if len(lo) else grid_t[0]
    hi = hi[0] if len(hi) else grid_t[-1]
    print(f"\n  {len(fs)} clean points")
    print(f"  f_tick = {best/1e6:.3f} MHz  (tick {1e9/best:.4f} ns)")
    print(f"  1 sigma  {lo/1e6:.3f} .. {hi/1e6:.3f} MHz  "
          f"(tick {1e9/hi:.4f} .. {1e9/lo:.4f} ns)")
    print(f"  chi2_min {cmin:.2f} on {len(fs)-1} dof")
    for lab, t in (("8.0000 ns (nominal 125 MHz)", 125e6),
                   ("8.1300 ns (123.001 MHz)", 123.001e6)):
        d2 = np.sum(((ratios - pred(fs, t)) / sds) ** 2) - cmin
        print(f"    {lab:30s} delta-chi2 {d2:6.2f}  "
              f"{'consistent' if d2 <= 4 else 'EXCLUDED at >2 sigma'}")
    print(f"\n  wrote {a.out}")


if __name__ == "__main__":
    main()
