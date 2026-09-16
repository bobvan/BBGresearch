#!/usr/bin/env python3
"""Overlapping ADEV/TDEV and availability statistics from an atsc_long.py log.

The frequency series is the ATSC pilot measured against the dongle's own TCXO, so BOTH are in
every number -- the comb is not visible on this receiver at UHF, so there is no way to remove
the receiver here.  Reported as what it is: the stability a single uncalibrated cheap node
sees, which is an upper bound on the transmitter's own.

Availability is reported beside it because a survey that gives only stability is answering
half the question: "usable a quarter of the time in third-of-a-second stretches" is more
actionable than any single number.

Usage: adev.py [csv]
"""
import sys, numpy as np

def overlapping_adev(y, tau0, ms):
    out = []
    for m in ms:
        if m < 1 or m > len(y)//4: continue
        # average into m-length bins, overlapping
        c = np.concatenate([[0.0], np.cumsum(y)])
        ybar = (c[m:]-c[:-m])/m                 # overlapping m-sample averages
        d = ybar[m:]-ybar[:-m]
        if d.size < 4: continue
        out.append((m*tau0, np.sqrt(0.5*np.mean(d**2)), d.size))
    return out

def overlapping_tdev(x, tau0, ms):
    """TDEV from the phase series via the modified Allan variance."""
    out = []
    N = len(x)
    for m in ms:
        if m < 1 or 3*m > N-1: continue
        s = 0.0; cnt = 0
        # modified Allan: average the second difference over m offsets
        for j in range(0, N-3*m+1):
            acc = np.sum(x[j+2*m:j+3*m] - 2*x[j+m:j+2*m] + x[j:j+m])
            s += (acc/m)**2; cnt += 1
        if cnt < 4: continue
        mvar = s/(2*cnt*(m*tau0)**2)
        out.append((m*tau0, (m*tau0)/np.sqrt(3.0)*np.sqrt(mvar), cnt))
    return out

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "/home/bob/atsc_long.csv"
    rows = [l.split(",") for l in open(path) if l.strip() and not l.startswith("#")]
    t   = np.array([float(r[0]) for r in rows])
    f   = np.array([float(r[3]) if r[3] != "nan" else np.nan for r in rows])
    pil = np.array([float(r[2]) for r in rows])
    sig = np.array([float(r[5]) if r[5] != "nan" else np.nan for r in rows])
    nov = np.array([int(r[7]) for r in rows]); nsl = np.array([int(r[8]) for r in rows])
    jit = np.array([float(r[9]) if r[9] != "nan" else np.nan for r in rows])
    sat = np.array([float(r[11]) if r[11] != "nan" else np.nan for r in rows])
    cln = np.array([int(r[12]) for r in rows])
    good = np.isfinite(f) & (cln == 1)
    span = (t[-1]-t[0])/3600
    print(f"{len(rows)} blocks over {span:.2f} h; {good.sum()} usable, "
          f"{(~good).sum()} excluded (capture not clean or no fit)")
    if good.sum() < 20: sys.exit("not enough data yet")

    tau0 = float(np.median(np.diff(t)))
    y = (f[good]-pil[good])/pil[good]
    print(f"sampling {tau0:.1f} s; mean fractional offset {np.mean(y)*1e6:+.4f} ppm "
          f"(dongle TCXO + transmitter), sd {np.std(y)*1e9:.2f} ppb")

    ms = [1,2,4,8,16,32,64,128,256,512]
    print(f"\n{'tau (s)':>9} {'ADEV':>12} {'TDEV (ns)':>12} {'n':>7}")
    ad = dict((a, (b, c)) for a, b, c in overlapping_adev(y, tau0, ms))
    x = np.concatenate([[0.0], np.cumsum(y)*tau0])          # phase, seconds
    td = dict((a, (b, c)) for a, b, c in overlapping_tdev(x, tau0, ms))
    for m in ms:
        tau = m*tau0
        if tau not in ad and tau not in td: continue
        a = f"{ad[tau][0]:.3e}" if tau in ad else "--"
        d = f"{td[tau][0]*1e9:.1f}" if tau in td else "--"
        n = ad[tau][1] if tau in ad else td[tau][1]
        print(f"{tau:9.0f} {a:>12} {d:>12} {n:>7}")

    print(f"\n=== PN511 availability over {span:.2f} h ===")
    frac = nov[good]/np.maximum(nsl[good], 1)
    print(f"  fields over 8 sigma: median {np.median(frac)*100:.1f}% of slots, "
          f"worst block {frac.min()*100:.1f}%, best {frac.max()*100:.1f}%")
    print(f"  blocks with >=90% of fields recovered: "
          f"{(frac>=0.9).mean()*100:.1f}%  |  with none: {(frac==0).mean()*100:.1f}%")
    print(f"  best-peak sigma: median {np.median(sig[good]):.1f}, "
          f"min {np.nanmin(sig[good]):.1f}, max {np.nanmax(sig[good]):.1f}")
    jj = jit[good][np.isfinite(jit[good])]
    if jj.size:
        print(f"  arrival jitter within a block: median {np.median(jj):.1f} ns, "
              f"range {jj.min():.1f}-{jj.max():.1f} ns")
    print(f"  saturation max {np.nanmax(sat[good])*100:.4f}%")
