"""xoadev -- ADEV of each host's free-running XO, read from the GNSS-locked EXTINT log as XO phase = integral of the
APPLIED frequency minus the PHC phase.  LOCKED, glitch-free rows only (observe-only windows are HOLDOVER and drop out).

Windows are keyed by the INTEGER SECOND and used only if x(t), x(t+tau) and x(t+2tau) all exist in one unbroken
integration.  The first version differenced over tau ROWS: NewHat's F9T drops a TM2 now and then (3,214 two-second steps
on 10-11), and with the ~28 ppm applied frequency inside x one missing row put ~28 us into a window -- 2.3e-7 at 10 s
(Caleb, 2026-10-11).  The selftest makes that case fire.
Usage: xoadev.py [--from UNIX] [--to UNIX] <dir-of-extint-csvs> ...   (/var/lib/bbgld/extint-*.csv from each host)
       xoadev.py --selftest
"""
import glob, math, sys

HOLE_S = 2.5          # a step longer than this ends the integration: no window may cross it


def series(d):
    pts = []
    for f in sorted(glob.glob(d + "/extint-*.csv")):
        for line in open(f):
            if line.startswith("#"): continue
            p = line.split(",")
            if len(p) < 17 or p[7] != "LOCKED" or p[3] != "1" or p[16] != "0" or abs(float(p[1])) > 300: continue
            pts.append((float(p[0]), float(p[4]), float(p[1])))
    pts.sort()
    return pts


def phase(pts):
    """{integer second: (segment, XO phase ns)}.  A missing row (a 2 s step) is integrated through, since the applied
    frequency is held between EXTINT samples; a hole longer than HOLE_S starts a new segment."""
    x, seg, acc, prev = {}, 0, 0.0, None
    for t, a, ph in pts:
        if prev is not None:
            if t - prev[0] > HOLE_S: seg += 1; acc = 0.0
            else: acc += prev[1] * (t - prev[0])
        x[int(round(t))] = (seg, acc - ph)
        prev = (t, a)
    return x


def adev(x, taus):
    out = {}
    for tau in taus:
        s, n = 0.0, 0
        for k, (sg, v0) in x.items():
            if k % max(1, tau // 10): continue
            a, b = x.get(k + tau), x.get(k + 2 * tau)
            if a is None or b is None or a[0] != sg or b[0] != sg: continue
            d = b[1] - 2 * a[1] + v0; s += d * d; n += 1
        if n > 5: out[tau] = (math.sqrt(s / (2 * n)) / tau * 1e-9, n)
    return out


def _selftest():
    """A 28 ppm applied frequency, a white XO at 1e-9 per second, and every 15th row DROPPED: the row-indexed version
    read ~1e-6 at 10 s on this; the time-keyed one must read the XO."""
    import random
    rng = random.Random(1)
    pts, t, xo = [], 1.0e9, 0.0
    for i in range(20000):
        xo += rng.gauss(0, 1.0)                     # ns per second: white FM, ADEV(tau) = 1e-9 / sqrt(tau)
        if i % 15 == 7: continue
        pts.append((t + i, 28000.0, -xo))           # logged PHC phase small; the constant 28 ppm is a pure ramp in x
    r = adev(phase(pts), [10, 100])
    for tau, (v, n) in r.items():
        want = 1e-9 / math.sqrt(tau)
        assert 0.7 * want < v < 1.3 * want, (tau, v, want)
    # the row-indexed difference (the 2026-10-11 bug) must FAIL on the same data, or this test proves nothing
    xs = [28000.0 * (p[0] - t) - p[2] for p in pts]
    d = [xs[j + 20] - 2 * xs[j + 10] + xs[j] for j in range(0, len(xs) - 20)]
    bad = math.sqrt(sum(v * v for v in d) / (2 * len(d))) / 10 * 1e-9
    assert bad > 10 * r[10][0], bad
    print("selftest OK -- dropped rows integrate through; ADEV within 30 % of the constructed XO at 10 and 100 s:",
          {k: f"{v:.2e}" for k, (v, n) in r.items()}, f"(row-indexed: {bad:.1e} at 10 s)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]: _selftest(); sys.exit()
    t0 = t1 = None
    while a and a[0].startswith("--"):
        if a[0] == "--from": t0 = float(a[1])
        if a[0] == "--to": t1 = float(a[1])
        a = a[2:]
    for h in a:
        pts = [p for p in series(h) if (t0 is None or p[0] >= t0) and (t1 is None or p[0] < t1)]
        r = adev(phase(pts), [10, 30, 100, 300, 1000, 3000])
        print(h, f"{len(pts)/3600:.1f} h LOCKED:", "  ".join(f"{t}s {v:.1e}" for t, (v, n) in r.items()))
