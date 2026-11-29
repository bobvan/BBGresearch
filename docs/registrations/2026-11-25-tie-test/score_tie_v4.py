#!/usr/bin/env python3
"""Scorer v4 for the tie test (PREREGISTERED_tie_test_20261125.md, Amendments 1-3, DEVIATION_1: the X310 loader only).  Caleb, 2026-11-25, written before any
capture of the run.  A = X310 field-sync arrivals (Survey's JSON rows); B = pn511c obs-v2 rows (standing, or the ungated
replay).  Reports, per chain_block, each later tie pair against the block's first: n whole comb cells and remainder r.
  score_tie.py --x310 A.jsonl --obs B.csv --station ch33 [--inject BLOCK:PAIRINDEX:CELLS] [--selftest]"""
import argparse, csv, json, sys
import numpy as np
CELL = 15625.0            # ns
TFN = 24.1972e-3          # s, the nominal field period Survey folds on (her message of 11-25)
TFN_NS = 24197200        # the same period in integer ns
UTC_BASE = 1795564800.0  # the run's device time is UTC seconds since 00:00Z 2026-11-25 (RUN.json utc_base; Survey 11-26); used when a row carries none
def load_a(path):
    """v2 (DEVIATION_1): the field-sync phase is formed from t0_full_secs + t0_frac_secs + each field's arrival, the integer
    second folded on the field period in INTEGER ns, because Survey's v_s omits the integer second (her AMENDMENT-3)."""
    t, v = [], []
    for l in open(path):
        l = l.strip()
        if not l: continue
        r = json.loads(l)
        if not r.get("clean", False) or not r.get("fields"): continue
        full = int(r["t0_full_secs"]); frac = float(r["t0_frac_secs"]); ub = int(round(float(r.get("utc_base", UTC_BASE))))
        base = (((ub + full) * 1_000_000_000) % TFN_NS) * 1e-9          # v4 (DEVIATION_2): fold ABSOLUTE time, so a change of utc_base between blocks cannot step the phase
        ph = np.array([(base + frac + float(f[1])) % TFN for f in r["fields"]])
        ph = (ph - ph[0] + TFN / 2) % TFN - TFN / 2 + ph[0]                              # fields of one capture, unwrapped about the first
        t.append(float(r.get("utc_base", UTC_BASE)) + full + frac); v.append(float(np.median(ph)) % TFN)
    t = np.array(t); v = np.array(v); o = np.argsort(t); t, v = t[o], v[o]
    u = v.copy()
    for i in range(1, len(u)): u[i] = v[i] + TFN * np.round((u[i - 1] - v[i]) / TFN)      # unwrap on the field period
    return t, u * 1e9
def load_b(path, station):
    rows = []
    for r in csv.DictReader(l for l in open(path) if not l.startswith("#")):
        if r["station"] != station: continue
        rows.append((float(r["t_mid_unix"]), float(r["z_ns"]), r["segment"] + "/" + r["chain_block"], (r["tie_a_iref"], r["tie_b_iref"])))
    return rows
def score(ta, a, rows, inject=None, max_gap=90.0, out=sys.stdout):
    tb = np.array([r[0] for r in rows]); z = np.array([r[1] for r in rows])
    k = np.searchsorted(ta, tb); ok = (k > 0) & (k < len(ta))
    ok[ok] &= (ta[k[ok]] - ta[k[ok] - 1]) <= max_gap                                       # no interpolation across a hole in A
    D = np.full(len(rows), np.nan); D[ok] = z[ok] - np.interp(tb[ok], ta, a)
    blocks = {}
    for i, r in enumerate(rows):
        if ok[i]: blocks.setdefault(r[2], {}).setdefault(r[3], []).append(i)
    if inject:
        bname, pi, cells = inject; pairs = list(blocks[bname].values())
        for p in pairs[pi:]: D[p] += cells * CELL
    # one straight line, from pairs of rows WITHIN a block 600 to 900 s apart (Theil-Sen): the two reductions may fold on
    # slightly different field periods and the two time scales differ in rate; a line can neither make nor hide a step
    sl = []
    for b in blocks.values():
        idx = np.array(sorted(i for p in b.values() for i in p))
        if len(idx) < 2: continue
        tt, dd = tb[idx], D[idx]; step = max(1, len(idx) // 200)
        for i in range(0, len(idx), step):
            j = np.searchsorted(tt, tt[i] + 600.0); j2 = np.searchsorted(tt, tt[i] + 900.0)     # 10 to 15 min apart: few pairs span any one step
            if j < j2: sl.append((dd[j:j2] - dd[i]) / (tt[j:j2] - tt[i]))
    slope = float(np.median(np.concatenate(sl))) if sl else 0.0
    D = D - slope * (tb - tb[ok][0])
    N = 0; slips = []; odd = []; refs = []; events = []
    print(f"rows {len(rows)}, usable {int(ok.sum())}; line removed {slope:+.4f} ns/s; blocks {len(blocks)}", file=out)
    for bname, b in blocks.items():
        pairs = list(b.items()); dref = float(np.median(D[pairs[0][1]])); refs.append(((dref % (TFN * 1e9)) + CELL / 2) % CELL - CELL / 2)
        prev = 0
        for pi, (pid, idx) in enumerate(pairs[1:], 1):
            m = float(np.median(D[idx])) - dref; n = int(np.round(m / CELL)); r = m - n * CELL; N += 1
            if n != prev: events.append((bname, pi, n - prev, r))
            prev = n
            if n != 0: slips.append((bname, pi, n, r))
            if abs(r) > 1000.0: odd.append((bname, pi, n, r))
        print(f"  block {bname}: tie pairs {len(pairs)}, rows {sum(len(i) for _, i in pairs)}, span {(tb[pairs[-1][1][-1]] - tb[pairs[0][1][0]]) / 3600:.2f} h", file=out)
    span = (tb[ok].max() - tb[ok].min()) / 3600 if ok.any() else 0.0
    print(f"N (later tie pairs) = {N}; covered {span:.2f} h", file=out)
    for s in events: print(f"  SLIP EVENT block {s[0]} at tie pair {s[1]}: {s[2]:+d} cells (remainder {s[3]:+.0f} ns)", file=out)
    print(f"  tie pairs standing off the block's first by whole cells: {len(slips)}", file=out)
    for s in odd: print(f"  T2 remainder over 1 us: block {s[0]} pair {s[1]}: n = {s[2]:+d}, r = {s[3]:+.0f} ns", file=out)
    rr = np.array(refs); print("block references modulo the cell (ns), about their median: " + " ".join(f"{x:+.0f}" for x in ((rr - np.median(rr) + CELL / 2) % CELL - CELL / 2)), file=out)
    if N < 30 or span < 3.0: verdict = "INCONCLUSIVE (needs N >= 30 and 3 h)"
    elif events: verdict = f"{len(events)} of {N} ties slipped"
    else: verdict = f"no whole-cell slip in {N} ties"
    print("T1: " + verdict + ("; T2: all remainders within 1 us" if not odd else f"; T2: {len(odd)} unexplained step(s)"), file=out)
    return N, events, odd
def selftest():
    rng = np.random.default_rng(1); ta = np.arange(0, 6 * 3600, 30.0) + 1.8e9; rate = 22e-9
    a = []
    for t in ta:                                                                           # Survey's row form: fields = [index, arrival after the first sample, sigma]
        full = int(t); frac = t - full; truth = 0.011 + rate * (t - ta[0]) + rng.normal(0, 15e-9)
        first = (truth - (full % TFN) - frac) % TFN
        a.append(json.dumps(dict(t0_full_secs=full, t0_frac_secs=frac, utc_base=0.0, clean=True, fields=[[k, first + k * TFN + rng.normal(0, 30e-9), 1.0] for k in range(20)])))
    open("/tmp/_tie_a.jsonl", "w").write("\n".join(a))
    with open("/tmp/_tie_b.csv", "w") as f:
        f.write("# x\nt_mid_unix,station,z_ns,chain_block,tie_a_iref,tie_b_iref,segment\n")
        for i, t in enumerate(ta[2:-2] + 7.0):
            blk = 1 + int(i >= 300); tie = i // 10
            f.write(f"{t},ch33,{(0.004 + (rate + 3e-10) * (t - ta[0])) * 1e9 + blk * 3 * 24197200.0 + rng.normal(0, 150):.3f},{blk},{tie},{tie + 1},S\n")
    t, u = load_a("/tmp/_tie_a.jsonl"); rows = load_b("/tmp/_tie_b.csv", "ch33")
    N, s, o = score(t, u, rows); assert N > 30 and not s and not o, "clean case failed"
    N, s, o = score(t, u, rows, inject=("S/1", 12, 2)); assert len(s) == 1 and s[0][1] == 12 and s[0][2] == 2, "injected two-cell slip not found as ONE event of +2"
    print("SELFTEST PASS: clean case clean; two cells injected at pair 12 of block S/1 found as n = +2")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--x310"); ap.add_argument("--obs"); ap.add_argument("--station", default="ch33"); ap.add_argument("--inject"); ap.add_argument("--selftest", action="store_true")
    g = ap.parse_args()
    if g.selftest: selftest(); sys.exit(0)
    inj = None
    if g.inject: b, p, c = g.inject.rsplit(":", 2); inj = (b, int(p), int(c))
    t, u = load_a(g.x310); score(t, u, load_b(g.obs, g.station), inject=inj)
