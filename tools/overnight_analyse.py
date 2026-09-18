#!/usr/bin/env python3
"""Analyse the two-dongle overnight run: does the comb earn its keep, and where?

FOUR QUESTIONS, and only the first needs one dongle:

1. THE CROSSOVER. The comb's clock ratio carries ~0.025 ppm of block-to-block scatter
   while the dongle's short-term stability is ~0.0025 ppm, so correcting ADDS noise at
   short tau. It can only win once the TCXO has drifted further than the comb's own noise,
   which today's 0.5 ppm over 6.2 h puts near tau ~ 3000 s. Every previous run was too
   short to reach it. ADEV corrected against uncorrected, versus tau, locates it.

2. THE CALIBRATION FLOOR (hours 4-8, both dongles on ch22). Two receivers, one antenna,
   one signal, each comb-referenced independently -- so THE TRANSMITTER CANCELS COMPLETELY
   and whatever remains is our own calibration error. Without this, "corrected is better at
   long tau" is confounded: the corrected trace could simply be transmitter-limited, and
   the floor could not be claimed as ours.

3. THE CROSS-TRANSMITTER DIFFERENTIAL (hours 0-4, ch19 against ch22). Both arms
   comb-corrected, so both TCXOs are removed and what is left is transmitter against
   transmitter.

4. THE WARM-UP CURVE. Both dongles are referenced to the SAME comb, so their clock ratios
   are directly comparable and BBG1's thermal settling is measurable rather than assumed.
   That is a number a field node's spec can use: how long after power-up is a calibration
   trustworthy?

ADEV is overlapping, on fractional frequency, with gaps excluded from each estimate rather
than interpolated across -- interpolating invents stability that was never measured.
"""
import json, math, sys, argparse
import numpy as np


def load(path):
    meta, rows = None, []
    for line in open(path):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("cond") == "_meta" and meta is None:
            meta = d
        elif d.get("cond") == "m":
            rows.append(d)
    return meta, rows


def adev(t, y, taus, dt=None):
    """Overlapping Allan deviation of FRACTIONAL FREQUENCY y, sampled at times t.

    THE FORMULA MATTERS AND I GOT IT WRONG FIRST. The familiar second-difference form
    applies to PHASE data; applied to frequency it returns nonsense, and the self-test
    caught it -- white FM came out with slope -0.012 instead of -0.5 and a pure frequency
    drift came out -0.488 instead of +1.0. Frequency data must either be averaged over m
    samples and first-differenced, or integrated to phase first. This integrates:

        x[k] = sum_{i<k} y[i]*dt          (phase, seconds)
        sigma_y^2(tau) = <(x[i+2m] - 2x[i+m] + x[i])^2> / (2 tau^2)

    Gaps are EXCLUDED from an estimate rather than interpolated across; interpolating
    invents stability that was never measured.
    """
    out = []
    if len(t) < 4:
        return [(tau, None, 0) for tau in taus]
    dt = dt or float(np.median(np.diff(t)))
    x = np.concatenate([[0.0], np.cumsum(y[:-1])*dt])      # frequency -> phase
    for tau in taus:
        m = max(1, int(round(tau/dt)))
        if 2*m >= len(x):
            out.append((tau, None, 0)); continue
        s = n = 0
        for i in range(len(x) - 2*m):
            if (abs((t[i+m]-t[i]) - m*dt) > 0.5*dt
                    or abs((t[i+2*m]-t[i+m]) - m*dt) > 0.5*dt):
                continue
            s += (x[i+2*m] - 2*x[i+m] + x[i])**2
            n += 1
        tau_eff = m*dt
        out.append((tau, math.sqrt(s/(2*n))/tau_eff if n else None, n))
    return out


def series(rows, serial, chan, key="carrier_corrected_hz", t0=None, t1=None):
    q = [r for r in rows if r.get("serial") == serial and r.get("chan") == chan
         and r.get(key) is not None]
    if t0 is not None:
        q = [r for r in q if r["t"] >= t0]
    if t1 is not None:
        q = [r for r in q if r["t"] < t1]
    if not q:
        return np.array([]), np.array([])
    return np.array([r["t"] for r in q]), np.array([r[key] for r in q])


def pair(rows, sa, ca, sb, cb, key, t0=None, t1=None, tol=20.0):
    """Match blocks from two dongles taken within tol seconds of each other."""
    ta, fa = series(rows, sa, ca, key, t0, t1)
    tb, fb = series(rows, sb, cb, key, t0, t1)
    if len(ta) < 4 or len(tb) < 4:
        return np.array([]), np.array([]), np.array([])
    ts, xa, xb = [], [], []
    j = 0
    for i in range(len(ta)):
        while j+1 < len(tb) and abs(tb[j+1]-ta[i]) < abs(tb[j]-ta[i]):
            j += 1
        if abs(tb[j]-ta[i]) <= tol:
            ts.append(ta[i]); xa.append(fa[i]); xb.append(fb[j])
    return np.array(ts), np.array(xa), np.array(xb)


TAUS = [30, 60, 120, 240, 480, 960, 1920, 3840, 7680, 15360]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("path")
    ap.add_argument("--switch-h", type=float, default=4.0)
    a = ap.parse_args()
    meta, rows = load(a.path)
    if not rows:
        sys.exit("  no rows")
    t0 = meta["t0"] if meta else rows[0]["t"]
    span = (rows[-1]["t"] - t0)/3600
    sw = t0 + a.switch_h*3600
    print(f"  {a.path}: {len(rows)} rows over {span:.2f} h")
    if meta:
        print(f"  chain: {meta.get('chain','?')}")
        print(f"  plan : {meta.get('plan')}")

    print("\n  === HEALTH ===")
    for ser in sorted({r["serial"] for r in rows}):
        q = [r for r in rows if r["serial"] == ser]
        good = [r for r in q if r.get("carrier_corrected_hz")]
        bad = sum(1 for r in q if not r.get("clean"))
        clip = sum(1 for r in q if (r.get("clip_frac") or 0) > 1e-4)
        print(f"  {ser}: {len(q)} rows, {len(good)} usable "
              f"({100*len(good)/max(len(q),1):.1f}%), {bad} unclean, {clip} clipped")

    print("\n  === 4. WARM-UP: both dongles against the SAME comb ===")
    print(f"  {'hour':>6} " + " ".join(f"{s:>12}" for s in sorted({r['serial'] for r in rows}))
          + f" {'difference':>12}")
    sers = sorted({r["serial"] for r in rows})
    for h in range(int(span)+1):
        lo, hi = t0 + h*3600, t0 + (h+1)*3600
        vals = []
        for s in sers:
            v = [r["comb"]["ppm"] for r in rows
                 if r["serial"] == s and lo <= r["t"] < hi
                 and r.get("comb") and r["comb"].get("ppm") is not None]
            vals.append(float(np.median(v)) if v else float("nan"))
        d = vals[1]-vals[0] if len(vals) == 2 else float("nan")
        print(f"  {h:6d} " + " ".join(f"{v:+12.4f}" for v in vals) + f" {d:+12.4f}")

    print("\n  === 1. THE CROSSOVER: does correcting help, and from what tau? ===")
    for ser, chan in (("BBG0", "22"),):
        t, fu = series(rows, ser, chan, "carrier_hz")
        _, fc = series(rows, ser, chan, "carrier_corrected_hz")
        n = min(len(fu), len(fc))
        if n < 20:
            print(f"  {ser} ch{chan}: too few"); continue
        yu = (fu[:n]-fu[:n].mean())/fu[:n].mean()
        yc = (fc[:n]-fc[:n].mean())/fc[:n].mean()
        au, ac = adev(t[:n], yu, TAUS), adev(t[:n], yc, TAUS)
        print(f"\n  {ser} ch{chan}, {n} blocks")
        print(f"  {'tau s':>7} {'uncorrected':>14} {'comb-corrected':>16} {'gain':>8} {'pairs':>7}")
        for (tau, vu, _), (_, vc, nc) in zip(au, ac):
            if vu is None or vc is None or nc < 3:
                continue
            mark = "  <-- correction wins" if vc < vu else ""
            print(f"  {tau:7.0f} {vu:14.3e} {vc:16.3e} {vu/vc:7.2f}x {nc:7d}{mark}")

    print("\n  === 2. THE CALIBRATION FLOOR: two receivers, one signal, transmitter cancelled ===")
    for key, lab in (("carrier_hz", "uncorrected"), ("carrier_corrected_hz", "comb-corrected")):
        ts, xa, xb = pair(rows, "BBG0", "22", "BBG1", "22", key, t0=sw)
        if len(ts) < 20:
            print(f"  {lab}: only {len(ts)} matched pairs"); continue
        d = xa/xa.mean() - xb/xb.mean()
        ad = adev(ts, d, TAUS)
        print(f"\n  {lab}: {len(ts)} matched pairs over {(ts[-1]-ts[0])/3600:.2f} h")
        print(f"  {'tau s':>7} {'differential ADEV':>19} {'pairs':>7}")
        for tau, v, nn in ad:
            if v is not None and nn >= 3:
                print(f"  {tau:7.0f} {v:19.3e} {nn:7d}")
    print("\n  The comb-corrected row is the calibration's OWN floor: same antenna, same")
    print("  signal, so the transmitter divides out and only receiver+comb remain.")

    print("\n  === 3. CROSS-TRANSMITTER: ch19 against ch22, both comb-corrected ===")
    ts, xa, xb = pair(rows, "BBG0", "22", "BBG1", "19", "carrier_corrected_hz", t1=sw)
    if len(ts) >= 20:
        d = xa/xa.mean() - xb/xb.mean()
        print(f"  {len(ts)} matched pairs over {(ts[-1]-ts[0])/3600:.2f} h")
        print(f"  {'tau s':>7} {'differential ADEV':>19} {'pairs':>7}")
        for tau, v, nn in adev(ts, d, TAUS):
            if v is not None and nn >= 3:
                print(f"  {tau:7.0f} {v:19.3e} {nn:7d}")
    else:
        print(f"  only {len(ts)} matched pairs")

    print("\n  === PN511 availability, and the interferer ===")
    for ser in sers:
        for chan in sorted({r["chan"] for r in rows if r["serial"] == ser}):
            q = [r for r in rows if r["serial"] == ser and r["chan"] == chan]
            pn = [r["pn511"] for r in q if r.get("pn511")]
            iq = [r["comb"]["interferer"] for r in q
                  if r.get("comb") and r["comb"].get("interferer")]
            det = sum(1 for p in pn if p["n_over"] > 0)
            s = f"  {ser} ch{chan}: "
            if pn:
                s += (f"PN511 {np.mean([p['best'] for p in pn]):.1f} sigma, "
                      f"{det}/{len(pn)} detecting")
            if iq:
                off = np.array([x["offset_hz"] for x in iq])
                real = np.abs(off) > 1000
                s += (f" | second comb present in {real.sum()}/{len(iq)} blocks"
                      + (f", median offset {np.median(off[real]):+.0f} Hz, "
                         f"{np.median([x['level_rel_db'] for x in iq]):+.1f} dB rel ours"
                         if real.any() else " (offsets ~0: our own even harmonics)"))
            print(s)


if __name__ == "__main__":
    main()
