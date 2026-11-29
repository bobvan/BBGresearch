"""Scores P1, P2, P3 of PREREGISTERED_x310_wm_vs_hw_20261122.md on R1's watermark_vs_hardware.csv, as written there.
Written 2026-11-22 while wmcap_time.py was still running on R1, before its output was read."""
import csv, sys, numpy as np
r = [x for x in csv.DictReader(open(sys.argv[1]))]; r.sort(key=lambda x: int(x["T_unix"]))
ok = [x for x in r if x["D_corr_ns"] != ""]; print(f"captures analysed {len(r)}, with an EXTTS offset {len(ok)}")
T = np.array([int(x["T_unix"]) for x in ok]); D = np.array([float(x["D_ns"]) for x in ok]); Dc = np.array([float(x["D_corr_ns"]) for x in ok]); off = np.array([float(x["extts_offset_ns"]) for x in ok])
snap = np.array([float(x["snap_ns"]) for x in ok]); adj = np.array([float(x["applied_ppb"]) for x in ok])
print(f"span {T[0]} to {T[-1]} ({(T[-1]-T[0])/60:.1f} min); adj {adj.min():.0f} to {adj.max():.0f} ppb; EXTTS offset {off.min():.1f} to {off.max():.1f} ns")
steps = np.abs(np.diff(Dc)); so = np.abs(np.diff(off)); print(f"largest adjacent step: D_corr {steps.max():.1f} ns, offset {so.max():.1f} ns  (step rule: > 20 ns)")
tens = [slice(i, i + 10) for i in range(0, len(ok) - len(ok) % 10, 10)]
for name, v in (("D_corr", Dc), ("D (uncorrected)", D)):
    sd = np.array([v[s].std(ddof=1) for s in tens]); mn = np.array([v[s].mean() for s in tens]); dm = np.abs(np.diff(mn))
    mad = lambda a: 1.4826 * np.median(np.abs(a - np.median(a)))
    print(f"{name}: mean {v.mean():.2f} ns, median {np.median(v):.2f}; whole-run sd {v.std(ddof=1):.2f} (MAD-sd {mad(v):.2f})")
    print(f"   within-ten sd: mean {sd.mean():.2f} ns (median {np.median(sd):.2f}, max {sd.max():.2f}) over {len(tens)} tens")
    print(f"   sd of the ten-means {mn.std(ddof=1):.2f} ns (MAD-sd {mad(mn):.2f}); range {mn.min():.2f} to {mn.max():.2f}; largest neighbour difference {dm.max():.2f} ns")
    if name == "D_corr":
        print(f"   P1 (mean within-ten sd <= 3.0 ns): {'PASS' if sd.mean() <= 3.0 else 'FAIL'}   P2 (sd of ten-means <= 3.0 ns): {'PASS' if mn.std(ddof=1) <= 3.0 else 'FAIL'}   "
              f"P3 (no neighbouring ten-means differ by > 8 ns): {'PASS' if dm.max() <= 8.0 else 'FAIL'}")
print(f"PPS edge alone against the comb edge (snap): mean {snap.mean():.1f} ns, sd {snap.std(ddof=1):.2f}; within-ten sd mean {np.mean([snap[s].std(ddof=1) for s in tens]):.2f} ns")
print(f"EXTTS offset: sd over the run {off.std(ddof=1):.2f} ns; within-ten sd mean {np.mean([off[s].std(ddof=1) for s in tens]):.2f} ns; corr(D, offset) {np.corrcoef(D, off)[0,1]:+.2f}")
