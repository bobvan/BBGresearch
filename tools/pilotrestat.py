#!/usr/bin/env python3
"""pilotrestat.py -- re-derive ADEV/TDEV from a two-pilot X310 phase log (t, phase, amplitude per pilot at 10 Hz),
unwrapping the phase in a way that cannot slip cycles silently.

Why this exists (2026-11-05): the 2026-08/09 analyses ran np.unwrap on the stored 10 Hz phase directly. A pilot
2.9-3.3 Hz off nominal advances 1.8-2.1 rad per 0.1 s sample, leaving ~1.1 rad of margin to the +-pi branch cut, so
noise slips whole cycles: 15 on ch26 (deep fades) and ~16,000 on the weaker ch27 over the 6 h 2026-09-02 run.
docs/measurements/2026-09-02-ch26-ch27-overnight-recomputed.md.

Method: de-rotate the COMPLEX pilot (amp*e^{j*phase}) by a rate fixed in advance, average K samples, unwrap there, add
the rotation back.  The rate of the weaker pilot is NOT taken from its own unwrapped slope (that is the slipped
quantity): it is the stronger pilot's rate plus the differential's rate, both of which unwrap cleanly.  Reports
OADEV and standard (MDEV-based) TDEV from allantools, plus how many >2 rad steps remain after averaging (the slip
check: it must be ~0 for the row to be trusted).

Usage:  pilotrestat.py <csv> <colA> <colB> <f_pilotA_Hz> <f_pilotB_Hz>
  2026-09-02 ch26/27:  pilotrestat.py overnight_2627.csv A B 542309440.5594 548309440.5594
  2026-08-31 ch9/10:   pilotrestat.py ch9_ch10_long.csv 9 10 186309440.5594 192309440.5594
Columns are read as ph<col> and a<col>.  `--selftest` builds a synthetic slipping case and requires the method to
recover it while naive unwrap does not (no hardware, no data needed).
"""
import sys
import numpy as np


def rate_hz(t, z):
    """Rate of a phasor series that unwraps cleanly (caller's responsibility: check the step count)."""
    return np.polyfit(t, np.unwrap(np.angle(z)), 1)[0] / (2 * np.pi)


def series(t, z, s_hz, K):
    """De-rotate by s_hz, average K samples, unwrap, re-rotate. Returns (t_K, phase_rad, n_steps_over_2rad)."""
    n = len(z) // K * K
    zr = (z * np.exp(-2j * np.pi * s_hz * t))[:n].reshape(-1, K).mean(1)
    tk = t[:n].reshape(-1, K).mean(1)
    u = np.unwrap(np.angle(zr))
    return tk, u + 2 * np.pi * s_hz * tk, int(np.sum(np.abs(np.diff(u)) > 2.0))


def stats(t, ph, f, taus, rate):
    import allantools as at
    x = ph / (2 * np.pi * f)
    x = x - np.polyval(np.polyfit(t, x, 1), t)
    taus = np.array([v for v in taus if v <= (t[-1] - t[0]) / 3])
    _, ad, _, _ = at.oadev(x, rate=rate, data_type="phase", taus=taus)
    _, td, _, _ = at.tdev(x, rate=rate, data_type="phase", taus=taus)
    return list(zip(taus, ad, td)), np.ptp(x)


def analyse(t, zA, zB, fA, fB, K=10):
    dt = np.median(np.diff(t))
    zD = zB * np.conj(zA)
    # the stronger pilot and the differential: seed with a 1 s average of a rough rate, then refine once
    def refine(z):
        s = rate_hz(t, z)
        for _ in range(3):
            tk, p, _ = series(t, z, s, K)
            s += np.polyfit(tk, p - 2 * np.pi * s * tk, 1)[0] / (2 * np.pi)
        return s
    rA, rD = refine(zA), refine(zD)
    out = {}
    for name, z, s, f in (("A", zA, rA, fA), ("B", zB, rA + rD, fB), ("B-A", zD, rD, (fA + fB) / 2)):
        rows = []
        r01, _ = stats(t, np.unwrap(np.angle(z * np.exp(-2j * np.pi * s * t))) + 2 * np.pi * s * t, f, [dt], 1 / dt)
        tk, p, steps = series(t, z, s, K)
        rK, pk = stats(tk, p, f, [1, 3, 10, 30, 100, 300, 1000, 3000, 5000], 1 / (K * dt))
        off = np.polyfit(tk, p, 1)[0] / (2 * np.pi)
        out[name] = dict(offset_hz=off, ppb=off / f * 1e9, steps=steps, pkpk_ns=pk * 1e9, rows=r01 + rK)
    return out


def selftest():
    """A weak pilot 3.2 Hz off at 10 Hz, white phase noise 0.45 rad/sample: naive unwrap must slip, this must not."""
    rng = np.random.default_rng(1)
    t = np.arange(1, 36001) * 0.1
    zA = np.exp(1j * (2 * np.pi * -2.87 * t + rng.normal(0, 0.1, t.size)))
    zB = np.exp(1j * (2 * np.pi * -3.27 * t + rng.normal(0, 0.45, t.size)))
    naive = np.polyfit(t, np.unwrap(np.angle(zB)), 1)[0] / (2 * np.pi)
    r = analyse(t, zA, zB, 542e6, 548e6)
    print(f"naive B rate {naive:+.4f} Hz, method B rate {r['B']['offset_hz']:+.4f} Hz (truth -3.2700), steps {r['B']['steps']}")
    assert abs(naive + 3.27) > 0.05, "selftest case does not slip under naive unwrap: it tests nothing"
    assert abs(r["B"]["offset_hz"] + 3.27) < 1e-3 and r["B"]["steps"] == 0, "method failed on the slipping case"
    print("selftest PASS (naive slips, method recovers)")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__); sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        selftest(); sys.exit(0)
    path, ca, cb, fA, fB = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
    d = np.genfromtxt(path, delimiter=",", names=True)
    t = d["t"]
    zA = d["a" + ca] * np.exp(1j * d["ph" + ca]); zB = d["a" + cb] * np.exp(1j * d["ph" + cb])
    r = analyse(t, zA, zB, fA, fB)
    for k, lab in (("A", ca), ("B", cb), ("B-A", f"{cb}-{ca}")):
        v = r[k]
        print(f"== {lab}: offset {v['offset_hz']:+.4f} Hz = {v['ppb']:+.3f} ppb; steps>2rad after averaging {v['steps']}; "
              f"detrended pk-pk {v['pkpk_ns']:.1f} ns")
        print("   tau_s  OADEV      TDEV_ns")
        for a, b, c in v["rows"]:
            print(f"   {a:6g}  {b:.2e}   {c * 1e9:.3f}")
