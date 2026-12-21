#!/usr/bin/env python3
"""Common view of RDS clock-time groups between two bbgad@rds observation logs (Survey, 2026-12-21; design:
docs/design/rds-common-view-anchor.md).

Pairs the SAME emission seen at two receivers -- same SigClock (PI on one frequency), same stated MJD/hour/minute, same copy
index -- and reports, per
station and pooled, the difference of the two marks: d = mark(A) - mark(B).  d is the two PHC clocks' difference plus the two
propagation paths' difference plus the two chains' delays; the station's error, its encoder's sawtooth and its late groups
cancel because they are in the emission.  On two GNSS-locked observers the clocks agree, so the SCATTER of d about each
station's own median is the common-view precision.

PRIVACY.  d itself is a between-site difference (delay class): by default the median and range are printed ROUNDED TO 0.1 ms
(docs/reference/site-privacy-and-rounding.md) and only the scatter, counts and outliers (residuals about the station's
median) at full resolution; no per-pair d and no per-host lateness is printed.  --fine prints everything, for NOTES only.

    rds_commonview.py A.jsonl B.jsonl [--fine] [--json out.json]
    rds_commonview.py --selftest
"""
import argparse, json, sys
import numpy as np

OUTLIER_K = 5.0       # a pair whose d is more than this many robust sds from its station's median is listed as an outlier


def load(path):
    out = {}
    for line in open(path):
        line = line.strip()
        if not line: continue
        o = json.loads(line)
        if o.get("wms_verdict") != 0 or o.get("mark_phc_ns") is None: continue
        ct = o.get("ct") or {}
        if ct.get("invalid") or ct.get("minute") is None: continue
        sig = o.get("sigclock") or f"rds:{o['pi']}@{(o.get('freq_hz') or 0) / 1e6:.1f}"
        key = (sig, ct.get("mjd"), ct.get("hour"), ct.get("minute"), int(o.get("copy", 0)))
        out.setdefault(key, []).append(o)
    return out


def pair(a, b):
    """-> list of (key, oa, ob).  A key seen twice in one log (two segments or two items catching one group) is ambiguous and
    is left out, with a count."""
    rows = []; dup = 0
    for k in sorted(set(a) & set(b)):
        if len(a[k]) != 1 or len(b[k]) != 1: dup += 1; continue
        rows.append((k, a[k][0], b[k][0]))
    return rows, dup


def robust_sd(x):
    x = np.asarray(x, float); return float(1.4826 * np.median(np.abs(x - np.median(x)))) if x.size else float("nan")


def summarize(rows, fine=False):
    by = {}
    for k, oa, ob in rows: by.setdefault(k[0], []).append((k, (oa["mark_phc_ns"] - ob["mark_phc_ns"]) / 1e6))
    rnd = (lambda v: round(v, 4)) if fine else (lambda v: round(v, 1))      # ms: full, or 0.1 ms
    out = {"stations": {}, "pooled": {}}; resid = []
    for pi, kv in sorted(by.items()):
        d = np.array([v for _, v in kv]); med = float(np.median(d)); rs = robust_sd(d); r = d - med; resid += list(r)
        outl = [(kk, round(float(v - med), 3)) for kk, v in kv if rs > 0 and abs(v - med) > OUTLIER_K * rs]
        out["stations"][pi] = {"n": int(d.size), "median_ms": rnd(med), "range_ms": [rnd(float(d.min())), rnd(float(d.max()))],
                               "robust_sd_ms": round(rs, 4), "sd_ms": round(float(d.std()), 4), "outliers": outl}
    resid = np.array(resid)
    out["pooled"] = {"n": int(resid.size), "robust_sd_ms": round(robust_sd(resid), 4) if resid.size else None,
                     "sd_ms": round(float(resid.std()), 4) if resid.size else None,
                     "note": "residuals about each station's own median (the median holds the path difference and the chains)"}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("a", nargs="?"); ap.add_argument("b", nargs="?")
    ap.add_argument("--fine", action="store_true"); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: selftest(); return
    if not (a.a and a.b): ap.error("two observation logs, or --selftest")
    A, B = load(a.a), load(a.b); rows, dup = pair(A, B); s = summarize(rows, fine=a.fine); s["ambiguous_keys"] = dup
    s["only_a"] = len(set(A) - set(B)); s["only_b"] = len(set(B) - set(A))
    for pi, v in s["stations"].items():
        print(f"{pi}: n {v['n']}, robust sd {v['robust_sd_ms']:.3f} ms (sd {v['sd_ms']:.3f}), median {v['median_ms']} ms, range {v['range_ms']} ms"
              f"{'' if a.fine else ' [0.1 ms rounding]'}; outliers {len(v['outliers'])}")
    p = s["pooled"]; print(f"pooled: n {p['n']}, robust sd {p['robust_sd_ms']} ms, sd {p['sd_ms']} ms; only in A {s['only_a']}, only in B {s['only_b']}, ambiguous {dup}")
    if a.json: json.dump(s, open(a.json, "w"), indent=1, default=str)


def selftest():
    import os, tempfile
    rng = np.random.default_rng(11); wd = tempfile.mkdtemp(prefix="rdscv_"); fa, fb = os.path.join(wd, "a.jsonl"), os.path.join(wd, "b.jsonl")
    clock_ns = 1.234e6; path = {"1234": 0.08e6, "4321": -0.03e6}; sd_ns = 0.2e6; n_by = {}
    with open(fa, "w") as ha, open(fb, "w") as hb:
        for m in range(40):
            for pi in ("1234", "4321"):
                # the station's error is a sawtooth of tens of ms plus an occasional second-scale late group: it must CANCEL
                emit = (1_795_000_000 + 60 * m) * 10 ** 9 + int(((-9e6 * m) % 87.58e6) + (2.5e9 if m % 13 == 0 else 0))
                for cp in ((0, 1) if m % 7 == 0 else (0,)):
                    e2 = emit + cp * 9_900_000_000
                    base = {"pi": pi, "ct": {"mjd": 61390, "hour": m // 60, "minute": m % 60}, "copy": cp, "wms_verdict": 0}
                    ha.write(json.dumps(dict(base, mark_phc_ns=int(e2 + clock_ns + path[pi] + rng.normal(0, sd_ns)))) + "\n")
                    if m != 5: hb.write(json.dumps(dict(base, mark_phc_ns=int(e2 + rng.normal(0, sd_ns)))) + "\n")
        hb.write(json.dumps({"pi": "1234", "ct": {"mjd": 61390, "hour": 0, "minute": 6}, "copy": 0, "wms_verdict": 1, "mark_phc_ns": 0}) + "\n")
    A, B = load(fa), load(fb); rows, dup = pair(A, B); s = summarize(rows, fine=True)
    for pi in ("1234", "4321"):
        v = s["stations"][f"rds:{pi}@0.0"]; want = (clock_ns + path[pi]) / 1e6
        assert v["n"] == 39 + 6 - (1 if 5 % 7 == 0 else 0), v["n"]       # 40 minutes, copies at m % 7 == 0, minute 5 missing in B
        assert abs(v["median_ms"] - want) < 0.15, (v["median_ms"], want)
        assert 0.15 < v["robust_sd_ms"] / np.sqrt(2) < 0.3, v["robust_sd_ms"]      # two receivers' 0.2 ms each, in quadrature
    assert s["stations"]["rds:1234@0.0"]["n"] == s["stations"]["rds:4321@0.0"]["n"] and dup == 0
    # the FAIL verdict in B was not loaded (it would have paired minute 6 a second time or added a key)
    assert all(o["wms_verdict"] == 0 for v in B.values() for o in v)
    coarse = summarize(rows); assert coarse["stations"]["rds:1234@0.0"]["median_ms"] == round(coarse["stations"]["rds:1234@0.0"]["median_ms"], 1)
    for f in (fa, fb): os.remove(f)
    os.rmdir(wd)
    print(f"rds_commonview selftest OK: the station's sawtooth and late groups cancel; medians recover the clock + path to 0.15 ms; "
          f"robust sd {s['pooled']['robust_sd_ms']:.3f} ms from two 0.2 ms receivers; copies paired; a FAIL verdict and a one-sided minute left out; "
          "default output rounds the median to 0.1 ms")


if __name__ == "__main__":
    main()
