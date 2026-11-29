#!/usr/bin/env python3
"""fs_score -- X310 field-sync series -> TDEV against tau and the registered verdict (Survey, 2026-11-25).
Usage: fs_score.py <rows.jsonl> [--selftest]
Per station: capture values v (seconds, mod the nominal field period) at tau0 = 30 s -> unwrapped, a straight line removed,
5-sigma outliers about a 21-point running median dropped and counted, holes kept as holes -> standard TDEV
(tools/soopphase.tdev: second differences of m-averages over 6) at m = 1..128; >= 10 terms or it is a bound."""
import sys, json, math, numpy as np
sys.path.insert(0, "/home/bob/git/BBGresearch-survey/tools")
from soopphase import tdev
FIELD_T = 313 * 832 / (4.5e6 * 684 / 286); TAU0 = 30.0; MS = (1, 2, 4, 8, 16, 32, 64, 128)
def series(rows):
    """rows: (t_rel_s, v_s or None). Returns the 30 s grid of residuals in ns (None = hole), drops, and the fitted rate."""
    ok = [(t, v) for t, v in rows if v is not None]; ok.sort()
    t = np.array([a for a, _ in ok]); v = np.array([b for _, b in ok]); u = v.copy()
    for i in range(1, u.size):
        u[i] -= FIELD_T * round((u[i] - u[i - 1]) / FIELD_T)             # steps are << half a field between captures
    co = np.polyfit(t, u, 1); r = (u - np.polyval(co, t)) * 1e9
    keep = np.ones(r.size, bool)
    for i in range(r.size):
        w = r[max(0, i - 10):i + 11]; med = np.median(w); s = np.median(np.abs(w - med)) * 1.4826 + 1e-9
        if abs(r[i] - med) > 5 * s: keep[i] = False
    co = np.polyfit(t[keep], u[keep], 1); r = (u - np.polyval(co, t)) * 1e9
    k = np.round((t - t[0]) / TAU0).astype(int); grid = [None] * (k.max() + 1)
    for kk, rr, g in zip(k, r, keep):
        if g: grid[kk] = float(rr)
    return grid, int((~keep).sum()), int(r.size), float(co[0])
def score(grid):
    out = []
    for m in MS:
        v, n = tdev(grid, m)
        if v is not None: out.append(dict(tau_s=m * TAU0, tdev_ns=v, terms=n, bound=n < 10))
    x = np.array([g for g in grid if g is not None]); med = np.median(x)
    a = np.array([(grid[i], grid[i + 1]) for i in range(len(grid) - 1) if grid[i] is not None and grid[i + 1] is not None])
    lag1 = float(np.corrcoef(a[:, 0], a[:, 1])[0, 1]) if len(a) > 10 else None
    d = {r["tau_s"]: r["tdev_ns"] for r in out if not r["bound"]}; verdict = "not decided (no 16 min point)"
    if 30.0 in d and 960.0 in d:
        q = d[960.0] / d[30.0]; verdict = "averages down" if q < 0.5 else ("flat" if q <= 1.5 and q >= 1 / 1.5 else ("rises" if q > 1.5 else "falls, by less than half"))
    return dict(tdev=out, robust_sd_ns=float(np.median(np.abs(x - med)) * 1.4826), rms_ns=float(x.std()), lag1=lag1, verdict=verdict)
def selftest():
    rng = np.random.default_rng(3); n = 960; t = np.arange(n) * TAU0
    def run(noise): 
        v = (0.004 + 80e-9 * t + noise) % FIELD_T; rows = [(a, b) for a, b in zip(t, v)]
        for i in (100, 101, 500): rows[i] = (rows[i][0], None)                    # holes
        rows[300] = (rows[300][0], (rows[300][1] + 5e-6) % FIELD_T)               # one gross outlier
        g, drop, tot, rate = series(rows); return score(g), drop, rate
    w, drop, rate = run(rng.normal(0, 200e-9, n)); d = {r["tau_s"]: r["tdev_ns"] for r in w["tdev"]}
    assert 1 <= drop <= 4 and abs(rate - 80e-9) < 2e-11 and 170 < d[30.0] < 230 and w["verdict"] == "averages down" and abs(w["lag1"]) < 0.1, (drop, rate, d, w["verdict"])
    assert 0.12 < d[960.0] / d[30.0] < 0.25, d                                        # white PM: TDEV falls as m^-1/2 (1/sqrt(32) = 0.18)
    rw, _, _ = run(np.cumsum(rng.normal(0, 30e-9, n))); assert rw["verdict"] == "rises", rw["verdict"]
    fl, _, _ = run(np.convolve(rng.normal(0, 60e-9, n + 400), np.arange(1, 401) ** -0.5, "valid")[:n]); 
    # AMENDMENT 3: values as the reducer writes them (folded WITHOUT the integer second) must come out right once restored
    tt = np.arange(n) * TAU0; true = (0.004 + 80e-9 * tt + rng.normal(0, 50e-9, n)); asred = (true - tt) % FIELD_T          # reducer drops the whole seconds
    g2, _, _, rate2 = series([(a, (b + math.fmod(a, FIELD_T)) % FIELD_T) for a, b in zip(tt, asred)]); d2 = {r["tau_s"]: r["tdev_ns"] for r in score(g2)["tdev"]}
    assert abs(rate2 - 80e-9) < 2e-11 and 40 < d2[30.0] < 60, (rate2, d2[30.0])
    gbad, _, _, rbad = series(list(zip(tt, asred))); assert abs(rbad) > 1e-6, rbad                                         # the old path: a nonsense rate
    print("selftest OK: white 200 ns -> TDEV(30 s) %.0f ns, ratio 16 min/30 s %.2f, '%s'; random walk -> '%s'; correlated -> '%s' (ratio %.2f)"
          % (d[30.0], d[960.0] / d[30.0], w["verdict"], rw["verdict"], fl["verdict"], {r["tau_s"]: r["tdev_ns"] for r in fl["tdev"]}[960.0] / {r["tau_s"]: r["tdev_ns"] for r in fl["tdev"]}[30.0]))
if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    R = [json.loads(l) for l in open(sys.argv[1])]; s0 = min(r["t0_full_secs"] for r in R)
    for ch in sorted({r["ch"] for r in R}):
        rr = [r for r in R if r["ch"] == ch]; rows = [((r["t0_full_secs"] - s0) + r["t0_frac_secs"], ((r["v_s"] + math.fmod(r["t0_full_secs"] - s0, FIELD_T)) % FIELD_T) if (r.get("clean", True) and r["v_s"] is not None) else None) for r in rr]   # AMENDMENT 3: the integer second restored
        g, drop, tot, rate = series(rows); sc = score(g)
        print(f"RF {ch}: {tot} values of {len(rr)} captures, {drop} outliers dropped ({100 * drop / max(tot, 1):.1f} %{', NOT CLEAN' if drop > 0.05 * tot else ''}), "
              f"rate {rate * 1e9:+.2f} ns/s, robust sd {sc['robust_sd_ns']:.1f} ns, rms {sc['rms_ns']:.1f} ns, lag-1 {sc['lag1']}, verdict: {sc['verdict']}")
        for r in sc["tdev"]: print(f"   tau {r['tau_s']:6.0f} s  TDEV {r['tdev_ns']:8.2f} ns  terms {r['terms']}{'  (BOUND)' if r['bound'] else ''}")
