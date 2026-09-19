#!/usr/bin/env python3
r"""Fold the spectrum modulo the comb spacing to see what rides on every line.

WHY FOLD.  Sidebands on a comb are invisible to line-hunting: counting local
maxima finds the comb's own noise pedestal (thousands of peaks at ~600 Hz
spacing), and any minimum-separation rule manufactures whatever spacing it
enforces -- a dedup radius of 8 kHz produced a confident "median spacing
8796.7 Hz" that was purely the threshold.  Folding assumes nothing about where
lines are, uses every harmonic at once, and is what VLBI phase-cal does
(`comb-timestamping-prior-art`).

EXACT FOLDING, NO INTERPOLATION.  Choose nfft so the comb spacing is an INTEGER
number of bins (`nfft = comb * nfft / rate` integral), and snap the tuned centre
to a multiple of the comb spacing so bin nfft/2 lands on a harmonic.  Then the
spectrum reshapes into whole comb periods and averages with no resampling.  The
tool computes the nfft for you and refuses if it cannot be made exact.

WHAT IT FOUND (2026-09-18): every comb line carries sidebands at +-4395 Hz and
harmonics, which is PHASE modulation of depth tau ~2.45 ns -- see
`docs/measurements/2026-09-18-comb-phase-modulation-4.4kHz.md`.  Phase modulation
is identified by the sideband/carrier ratio RISING with RF (beta = 2*pi*f*tau);
amplitude modulation would be flat.

THE COMB FREQUENCY IS A CONDITION, NOT A CONSTANT.  Pass --comb to match what is
actually being injected.  A wrong value does not fail; it folds at the wrong
period and smears real structure into the floor.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from radiolock import radio


def plan_fft(comb_hz, rate, want_seconds):
    """Smallest nfft >= want_seconds*rate for which comb_hz is a whole number of
    bins.  bins_per_comb = comb*nfft/rate, so nfft must be a multiple of
    rate/gcd(comb, rate)."""
    from math import gcd
    c, r = int(round(comb_hz)), int(round(rate))
    step = r // gcd(c, r)                  # nfft must be a multiple of this
    need = int(want_seconds * rate)
    nfft = ((need + step - 1) // step) * step
    bpc = c * nfft // r
    if c * nfft % r:
        raise SystemExit(f"cannot fold exactly: {comb_hz} Hz at {rate} S/s")
    return nfft, bpc


def fold_once(r, comb_hz, fc_want, nfft, bpc, frac=0.40):
    fc = round(fc_want / comb_hz) * comb_hz      # centre ON a comb harmonic
    got = r.set_freq_checked(fc, tol_hz=1e3)
    if abs(got - fc) > 1.0:
        return None, {"why": f"tuned {got} not {fc}"}
    x, rep = r.capture(nfft)
    if x is None or not rep["clean"]:
        return None, {"why": "capture not clean", "capture": rep}
    X = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                   * np.hanning(nfft)))
    pw = np.abs(X) ** 2
    del X, x
    c = nfft // 2
    nper = int(frac * nfft / bpc)
    if nper < 4:
        return None, {"why": "too few comb periods in the passband"}
    prof = pw[c - nper * bpc: c + nper * bpc].reshape(2 * nper, bpc).mean(axis=0)
    del pw
    prof = np.roll(prof, bpc // 2)
    off = (np.arange(bpc) - bpc // 2) * (r.rate / nfft)
    return (off, prof), {"fc": got, "periods": 2 * nper, "capture": rep}


def peak_near(off, prof, target, halfwidth, binhz):
    m = np.abs(off - target) < halfwidth
    idx = np.where(m)[0]
    if len(idx) < 3:
        return None, None
    k = idx[int(np.argmax(prof[idx]))]
    if k < 1 or k >= len(prof) - 1:
        return None, None
    a, b, c = np.log(prof[k - 1]), np.log(prof[k]), np.log(prof[k + 1])
    d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
    return float(off[k] + d * binhz), float(prof[k])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--radio", default="x310", choices=["x310", "rsp", "rtl"])
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--devargs", default="driver=sdrplay")
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--comb", type=float, required=True,
                    help="the comb frequency ACTUALLY being injected, in Hz")
    ap.add_argument("--freqs", default="59e6")
    ap.add_argument("--rate", type=float, default=4e6)
    ap.add_argument("--index", type=int, default=0, help="rtl device index")
    ap.add_argument("--device", default="rtl-BBG0", help="rtl lock name")
    ap.add_argument("--gain-reduction", type=float, default=0.0)
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--sidebands", type=int, default=3)
    ap.add_argument("--fm", type=float, default=None,
                    help="expected modulation frequency, Hz; omit to search")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="combfold.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="fold the spectrum modulo the comb spacing")
    a = ap.parse_args()

    nfft, bpc = plan_fft(a.comb, a.rate, a.seconds)
    binhz = a.rate / nfft
    print(f"  CONFIG DECLARED: {a.config!r} · comb DECLARED {a.comb:.1f} Hz "
          f"-- neither is verifiable by this script.")
    print(f"  nfft {nfft} ({nfft/a.rate:.3f} s, {binhz:.4f} Hz/bin), "
          f"{bpc} bins per comb period -- exact, no interpolation\n")

    lockkw = ({"resource": a.addr} if a.radio == "x310"
              else {"resource": a.devargs} if a.radio == "rsp"
              else {"device": a.device})
    with radio(a.who, a.what, **lockkw), open(a.out, "a") as fh:
        freqs = [float(v) for v in a.freqs.split(",")]
        if a.radio == "x310":
            from x310cap import X310
            r = X310(a.addr, rate=a.rate, freq=freqs[0], gain_reduction=0.0,
                     subdev_match=a.subdev, antenna=a.antenna)
            r.set_ifgr(a.gain_reduction)
        elif a.radio == "rsp":
            from rspcap import Rsp
            r = Rsp(a.devargs, rate=a.rate, freq=freqs[0], ifgr=59.0, rfgr=0.0)
        else:
            from rtlbands import RtlAdapter, tuner_steps
            r = RtlAdapter(a.index, a.rate, freqs[0], tuner_steps(a.index))
            r.set_ifgr(a.gain_reduction)
        try:
            for want in freqs:
                got, meta = fold_once(r, a.comb, want, nfft, bpc)
                if got is None:
                    print(f"  {want/1e6:.3f} MHz: {meta.get('why')}")
                    continue
                off, prof = got
                med = float(np.median(prof))
                pc_f, pc = peak_near(off, prof, 0.0, 0.05 * a.comb, binhz)
                # find the modulation frequency from the strongest non-carrier peak
                if a.fm:
                    fm = a.fm
                else:
                    mask = np.abs(off) > 0.02 * a.comb
                    fm = abs(float(off[np.where(mask)[0][
                        int(np.argmax(prof[mask]))]]))
                rows = []
                for h in range(1, a.sidebands + 1):
                    for sgn in (+1, -1):
                        f0, p = peak_near(off, prof, sgn * h * fm,
                                          0.25 * fm, binhz)
                        if f0 is None:
                            continue
                        rows.append({"harmonic": sgn * h, "offset_hz": f0,
                                     "db_over_median": 10 * np.log10(p / med),
                                     "implied_fm_hz": f0 / (sgn * h)})
                rec = {"t": time.time(), "comb_hz": a.comb, "config": a.config,
                       "fc": meta["fc"], "periods": meta["periods"],
                       "carrier_db": 10 * np.log10(pc / med) if pc else None,
                       "fm_hz": fm, "sidebands": rows}
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                print(f"  == {meta['fc']/1e6:.4f} MHz, {meta['periods']} comb "
                      f"periods folded, comb {a.comb:.0f} Hz ==")
                print(f"     carrier          {rec['carrier_db']:7.2f} dB")
                for w in sorted(rows, key=lambda d: d["harmonic"]):
                    print(f"     sideband {w['harmonic']:+d}  "
                          f"{w['offset_hz']:+10.3f} Hz  "
                          f"{w['db_over_median']:7.2f} dB   "
                          f"implies f_m {w['implied_fm_hz']:9.3f} Hz")
                if rows:
                    best = max(rows, key=lambda d: d["db_over_median"])
                    others = [w["db_over_median"] for w in rows if w is not best]
                    contrast = (best["db_over_median"] - max(others)) if others else None
                    top = max(best["db_over_median"], rec["carrier_db"] or -99)
                    print(f"     strongest line {top:.2f} dB; "
                          f"carrier-to-strongest-sideband "
                          f"{(rec['carrier_db'] or float('nan')) - best['db_over_median']:+.2f} dB")
                got_fm = [w["implied_fm_hz"] for w in rows]
                if len(got_fm) > 1:
                    print(f"     f_m = {np.mean(got_fm):.3f} Hz "
                          f"(spread over harmonics {max(got_fm)-min(got_fm):.3f} Hz)")
                print()
        finally:
            r.close()
    print(f"  wrote {a.out}")


if __name__ == "__main__":
    main()
