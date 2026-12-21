#!/usr/bin/env python3
"""Score the RDS common-view registration (REGISTRATION.md, this directory): P1 yield, P2 precision, P3 stability, P4 outliers.
    score.py MADHAT_OBS.jsonl NEWHAT_OBS.jsonl [--fine]
Medians and other between-site differences are printed rounded to 0.1 ms unless --fine (NOTES only)."""
import os, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
import rds_commonview as cv

def main(a_path, b_path, fine=False):
    A, B = cv.load(a_path), cv.load(b_path)
    # the window is on CAPTURE START (host seconds), so a pair's two halves are in or out together
    def first_ok(L): return min(float(o["t_capture_start"]) for v in L.values() for o in v if o.get("t_capture_start") is not None)
    t0 = max(first_ok(A), first_ok(B)) - 2.0; t1 = t0 + 24 * 3600
    rows, dup = cv.pair(A, B)
    rows = [(k, a, b) for k, a, b in rows if a.get("t_capture_start") is not None and b.get("t_capture_start") is not None
            and t0 <= float(a["t_capture_start"]) < t1 and abs(float(a["t_capture_start"]) - float(b["t_capture_start"])) <= 2.0]
    t0 = int(t0 * 1e9) + 37 * 10 ** 9                                   # as a PHC (TAI) time, for the quarters of P3
    s = cv.summarize(rows, fine=True); rnd = (lambda v: round(v, 4)) if fine else (lambda v: round(v, 1))   # computed exact; printed rounded
    print(f"window: 24 h from the first PASS observation at both hosts; pairs {len(rows)}; ambiguous keys {dup}")
    for pi, v in s["stations"].items():
        print(f"  {pi}: n {v['n']}, robust sd {v['robust_sd_ms']:.4f} ms, median {rnd(v['median_ms'])} ms{'' if fine else ' (0.1 ms)'}")
    n_best = max([v["n"] for v in s["stations"].values()] or [0])
    p1 = n_best >= 20; print(f"P1 yield (>= 20 pairs on a station): {'PASS' if p1 else 'NOT MET'} (best {n_best})")
    if not p1: print("P2-P4 not scored"); return
    rs = s["pooled"]["robust_sd_ms"]
    print(f"P2 precision (pooled robust sd < 0.5 ms): {'PASS' if rs < 0.5 else 'FAIL'} ({rs:.4f} ms; below 0.05 ms: {'yes' if rs < 0.05 else 'no'})")
    p3 = True
    for pi, v in s["stations"].items():
        d = sorted([(a["mark_phc_ns"], (a["mark_phc_ns"] - b["mark_phc_ns"]) / 1e6) for k, a, b in rows if k[0] == pi])
        med = float(np.median([x for _, x in d])); qs = []
        for q in range(4):
            x = [y for t, y in d if t0 + q * 6 * 3600e9 <= t < t0 + (q + 1) * 6 * 3600e9]
            if x: qs.append(float(np.median(x)) - med)
        ok = all(abs(x) <= 0.1 for x in qs); p3 &= ok
        print(f"  P3 {pi}: quarter medians minus the window's: {[rnd(x) for x in qs]} ms -> {'ok' if ok else 'MOVES'}")
    print(f"P3 stability (each quarter within 0.1 ms): {'PASS' if p3 else 'FAIL'}")
    # REPORT, not a pass mark: the residuals split by the watermark's fine-time source at the two marks
    by_src = {}
    for k, a, b in rows:
        r = (a["mark_phc_ns"] - b["mark_phc_ns"]) / 1e6 - s["stations"][k[0]]["median_ms"]
        by_src.setdefault((str(a.get("fine_time_source")), str(b.get("fine_time_source"))), []).append(r)
    for src, r in sorted(by_src.items()):
        print(f"  by fine-time source (MadHat, NewHat) {src}: n {len(r)}, residual median {np.median(r):+.4f} ms, robust sd {cv.robust_sd(r):.4f} ms")
    big = [(k, round(r, 3)) for k, a, b in rows for r in [(a["mark_phc_ns"] - b["mark_phc_ns"]) / 1e6 - s["stations"][k[0]]["median_ms"]] if abs(r) > 5.0]
    print(f"P4 outliers (no residual > 5 ms): {'PASS' if not big else 'FAIL'} ({len(big)}){'' if not big else ': ' + str(big[:10])}")

if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(args[0], args[1], fine="--fine" in sys.argv)
