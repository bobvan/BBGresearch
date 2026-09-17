#!/usr/bin/env python3
"""Analyse a comb-referenced run: does removing the receiver's oscillator help, and where?

THE CLAIM UNDER TEST is narrow and Survey set the expectation before the run: at short tau
the comb buys almost nothing, because the TCXO was never the limit there. The win is at
long tau. A result that shows no improvement at 25 s and a large one at 1000 s is the
predicted outcome, not a disappointment.

OVERLAPPING ALLAN DEVIATION on FRACTIONAL FREQUENCY y = (f - f0)/f0, where f0 is the
channel's own mean. Blocks are irregularly spaced (one channel every other block, and any
unusable block leaves a hole), so tau is built from the MEDIAN spacing and gaps are
excluded from each pair rather than interpolated across -- interpolating would invent
stability that was never measured.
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


def adev(t, y, taus):
    """Overlapping ADEV with explicit gap handling. t in seconds, y fractional."""
    out = []
    dt = float(np.median(np.diff(t))) if len(t) > 2 else 1.0
    for tau in taus:
        m = max(1, int(round(tau/dt)))
        if 2*m >= len(y):
            out.append((tau, None, 0)); continue
        # average over m-sample windows, requiring the window to be gap-free
        s, n = 0.0, 0
        for i in range(len(y) - 2*m):
            # require the three sample points to be where they should be in time
            if abs((t[i+m]-t[i]) - m*dt) > 0.5*dt or abs((t[i+2*m]-t[i+m]) - m*dt) > 0.5*dt:
                continue
            s += (y[i+2*m] - 2*y[i+m] + y[i])**2
            n += 1
        out.append((tau, math.sqrt(s/(2*n))/1.0 if n else None, n))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    a = ap.parse_args()
    meta, rows = load(a.path)
    print(f"  file: {a.path}")
    if meta:
        print(f"  chain: {meta.get('chain','?')}")
        print(f"  cadence {meta.get('period')} s, gain {meta.get('gain')} dB, "
              f"comb {meta.get('comb_hz')} Hz")
    good = [r for r in rows if r.get("carrier_corrected_hz")]
    span = (rows[-1]["t"] - rows[0]["t"])/3600 if len(rows) > 1 else 0
    print(f"\n  === HEALTH ===")
    print(f"  {len(rows)} blocks over {span:.2f} h, {len(good)} usable "
          f"({100*len(good)/max(len(rows),1):.1f}%)")
    unclean = sum(1 for r in rows if not r.get("clean"))
    clipped = sum(1 for r in rows if (r.get("clip_frac") or 0) > 1e-4)
    print(f"  captures not clean: {unclean}    blocks with clipping: {clipped}")

    chans = sorted({r["chan"] for r in good})
    per = {}
    for ch in chans:
        g = [r for r in good if r["chan"] == ch]
        t = np.array([r["t"] for r in g]); t -= t[0]
        fu = np.array([r["carrier"]["hz"] for r in g])
        fc = np.array([r["carrier_corrected_hz"] for r in g])
        per[ch] = (t, fu, fc, g)
        print(f"\n  === ch{ch}: {len(g)} blocks ===")
        print(f"  pilot SNR      {np.mean([r['carrier']['snr_db'] for r in g]):6.1f} dB "
              f"(min {min(r['carrier']['snr_db'] for r in g):.1f})")
        print(f"  comb discrim   {np.mean([r['comb']['discriminant_db'] for r in g]):6.1f} dB")
        print(f"  pedestal mid   {np.mean([r['comb']['mid_db'] for r in g]):6.1f} dB over floor")
        print(f"  clock error    {np.mean([r['comb']['ppm'] for r in g]):+7.3f} ppm, "
              f"drift over run {(np.mean([r['comb']['ppm'] for r in g[-20:]]) - np.mean([r['comb']['ppm'] for r in g[:20]])):+.3f} ppm")
        print(f"  r per-block SE {np.mean([r['comb']['r_sem_ppm'] for r in g]):.5f} ppm "
              f"= {np.mean([r['comb']['r_sem_ppm'] for r in g])*1e-6*fc.mean():.2f} Hz at the carrier")
        print(f"  pilot scatter  uncorrected {np.std(fu):8.2f} Hz   "
              f"CORRECTED {np.std(fc):8.2f} Hz   ratio {np.std(fu)/max(np.std(fc),1e-9):5.2f}x")
        pn = [r["pn511"] for r in g if r.get("pn511")]
        if pn:
            best = [p["best"] for p in pn]
            det = sum(1 for p in pn if p["n_over"] > 0)
            print(f"  PN511          {np.mean(best):5.1f} sigma mean, range "
                  f"{min(best):.1f}-{max(best):.1f}, detections {det}/{len(pn)} blocks")

    print(f"\n  === ADEV of fractional frequency: does the comb help, and where? ===")
    taus = [25, 50, 100, 200, 400, 800, 1600, 3200, 6400]
    for ch in chans:
        t, fu, fc, g = per[ch]
        yu = (fu - fu.mean())/fu.mean()
        yc = (fc - fc.mean())/fc.mean()
        au, ac = adev(t, yu, taus), adev(t, yc, taus)
        print(f"\n  ch{ch}   {'tau':>7} {'uncorrected':>14} {'comb-corrected':>16} "
              f"{'gain':>8} {'pairs':>7}")
        for (tau, vu, nu), (_, vc, nc) in zip(au, ac):
            if vu is None or vc is None or nc < 3:
                continue
            print(f"        {tau:7.0f} {vu:14.3e} {vc:16.3e} {vu/vc:7.2f}x {nc:7d}")

    if len(chans) == 2:
        print(f"\n  === ch{chans[0]} - ch{chans[1]} differential ===")
        print("  NOTE: blocks alternate, so the two arms are SEQUENTIAL with a one-block")
        print("  offset, not simultaneous. Do not quote this below tau ~ 2 block periods.")
        t0, _, f0, _ = per[chans[0]]
        t1, _, f1, _ = per[chans[1]]
        n = min(len(f0), len(f1))
        d = (f0[:n]/f0[:n].mean()) - (f1[:n]/f1[:n].mean())
        ad = adev(t0[:n], d, taus)
        print(f"        {'tau':>7} {'differential ADEV':>19} {'pairs':>7}")
        for tau, v, nn in ad:
            if v is not None and nn >= 3:
                print(f"        {tau:7.0f} {v:19.3e} {nn:7d}")
        print("\n  Both arms are comb-referenced, so each has its own TCXO removed; a")
        print("  differential that is WORSE than either arm alone is the standing evidence")
        print("  that no two transmitters share a reference.")


if __name__ == "__main__":
    main()
