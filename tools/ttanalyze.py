#!/usr/bin/env python3
"""ttanalyze -- reduce the time-transfer campaign (tools/ttcampaign.py) to Bob's question:

    How long would a local GNSS outage have to be for a BBG clock to do better than a typical TCXO in holdover?
    An OCXO?  A double-oven OCXO?  Rubidium?

INPUT: each host's gnss-shadow-YYYYMMDD.csv (bbgld, one row per EXTINT edge): phase_ns = the PHC against GNSS (truth,
measured even in observe-only), kf_phase_ns = the KF's PREDICTED phase for that edge, read before the edge is folded in.

PER OUTAGE WINDOW (a run of observe_only=1 rows with one tag), tau = time since the window opened:
    BBG error(tau)  = kf_phase - phase    the broadcast-only estimate against truth: what a BBG clock steering to its
                                          KF would deliver.  (MEASURED.)
    XO error(tau)   = phase - phase(0)    this host's own XO free-running at the held frequency: an UN-disciplined
                                          commodity NIC crystal in holdover, the floor every class below must beat.  (MEASURED.)
Across windows, RMS by tau bin.

OSCILLATOR CLASSES -- ASSUMED, typical-datasheet values, NOT measured here; edit OSC or pass --osc FILE (JSON).  Holdover
time error after GNSS discipline ends: x(tau) = y0*tau + D*tau^2/2, y0 the effective fractional-frequency error over the
outage (residual from discipline plus environmental wander), D the aging rate.  Deliberately simple: the answer is a
crossover time, and at a crossover a factor of 2 in a parameter moves it by ~sqrt(2) in the aging-dominated regime.

THE ANSWER per class: the outage length above which the BBG clock's measured RMS error is SMALLER than the class's
modelled holdover error -- i.e. the smallest tau beyond which osc(tau) > BBG_rms(tau) for every measured bin.  Beyond the
longest measured window the BBG error is held at its last bin and the crossover is flagged EXTRAPOLATED.

  ttanalyze.py --pull                 # scp the shadow logs from both hosts into the cache, then analyse
  ttanalyze.py                        # analyse what is cached
  ttanalyze.py --selftest
"""
import argparse, csv, glob, json, math, os, subprocess, sys, time

CACHE = os.path.expanduser("~/bbg-tt/shadow")
DAY = 86400.0
OSC = {   # ASSUMED (class-typical), see docstring.  y0 dimensionless, D per second.
    "TCXO":        {"y0": 1e-9,  "D": 1e-9 / DAY},
    "OCXO":        {"y0": 1e-11, "D": 1e-10 / DAY},
    "double-oven OCXO": {"y0": 2e-12, "D": 2e-11 / DAY},
    "rubidium":    {"y0": 1e-12, "D": 5e-11 / (30 * DAY)},
}
BINS = [30, 60, 120, 300, 600, 1200, 1800, 3600, 7200, 14400, 28800, 57600, 86400]


def osc_error_ns(p, tau):
    return (p["y0"] * tau + 0.5 * p["D"] * tau * tau) * 1e9


def load(paths):
    rows = []
    for p in sorted(paths):
        with open(p) as f:
            for r in csv.DictReader(f):
                if r.get("ok") != "1" or not r.get("kf_phase_ns"): continue
                rows.append((float(r["t_edge"]), float(r["phase_ns"]), float(r["kf_phase_ns"]), r["observe_only"] == "1", r.get("tag", "")))
    rows.sort()
    return rows


def windows(rows, min_s=60.0):
    """Contiguous observe_only runs with one tag -> list of (tag, [(tau, bbg_err, xo_err)])."""
    out = []; cur = None
    for t, ph, kf, wh, tag in rows:
        if wh and cur is not None and tag == cur["tag"] and t - cur["last"] < 30.0:
            cur["pts"].append((t - cur["t0"], kf - ph, ph - cur["ph0"])); cur["last"] = t
            continue
        if cur is not None and cur["pts"] and cur["pts"][-1][0] >= min_s: out.append((cur["tag"], cur["pts"]))
        cur = {"tag": tag, "t0": t, "ph0": ph, "last": t, "pts": [(0.0, kf - ph, 0.0)]} if wh else None
    if cur is not None and cur["pts"] and cur["pts"][-1][0] >= min_s: out.append((cur["tag"], cur["pts"]))
    return out


def shadow_windows(paths, min_s=60.0):
    """Rolling shadow KFs (bbgld 2026-10-11): shadowkf-YYYYMMDD.csv, one row per shadow per 10 s.  Each shadow is a GNSS
    outage that began at its spawn, measured WITHOUT taking the clock off GNSS -- err_ns = shadow phase - EXTINT phase.
    -> [(tag, [(age, err, nan)])], one window per shadow (keyed by file, id and spawn time: ids restart with bbgld)."""
    by = {}
    for p in sorted(paths):
        with open(p) as f:
            for r in csv.DictReader(f):
                t, age = float(r["t"]), float(r["age_s"])
                # key by file and id; a bbgld restart reuses ids, seen as the age going BACKWARDS (not by rounding t - age,
                # which flips by a second and split one shadow into several, 2026-10-11)
                runs = by.setdefault((os.path.basename(p), r["shadow"]), [[]])
                if runs[-1] and age < runs[-1][-1][0]: runs.append([])
                runs[-1].append((age, float(r["err_ns"]), float("nan"), t))
    flat = {}
    for (fn, sid), runs in by.items():
        for run in runs:
            if run: flat[(fn, sid, run[0][3] - run[0][0])] = [q[:3] for q in run]
    by = flat
    out = []
    for (fn, sid, t0), pts in sorted(by.items(), key=lambda kv: kv[0][2]):
        pts.sort()
        if pts[-1][0] >= min_s: out.append((f"shadow{sid}@{time.strftime('%m-%d %H:%MZ', time.gmtime(t0))}", pts))
    return out


def by_bin(wins, col):
    """RMS of column col (1 = BBG, 2 = XO) in each tau bin.  Each window that REACHES the bin contributes its own mean
    square over the band [0.8, 1.25] x bin (one value per window, so a long window is not over-weighted against short
    ones, and one noisy edge does not stand for a window); the windows' mean squares are averaged."""
    res = []
    for b in BINS:
        ms = []
        for _, pts in wins:
            if pts[-1][0] < b * 0.95: continue
            v = [q[col] for q in pts if 0.8 * b <= q[0] <= 1.25 * b and q[col] == q[col]]
            if v: ms.append(sum(x * x for x in v) / len(v))
        if ms: res.append((b, math.sqrt(sum(ms) / len(ms)), len(ms)))
    return res


def crossover(bbg, p):
    """Smallest measured tau from which osc > BBG at every later measured bin; else extrapolate with the last BBG value."""
    if not bbg: return None, "no data"
    for k, (tau, rms, n) in enumerate(bbg):
        if all(osc_error_ns(p, t2) > r2 for t2, r2, _ in bbg[k:]):
            if k == 0: return tau, "at or below the shortest measured outage"
            # interpolate inside the bracketing bins on log tau
            t1, r1, _ = bbg[k - 1]
            lo, hi = math.log(t1), math.log(tau)
            for _ in range(60):
                mid = 0.5 * (lo + hi); tm = math.exp(mid)
                rb = r1 + (rms - r1) * (mid - math.log(t1)) / (math.log(tau) - math.log(t1))
                lo, hi = (mid, hi) if osc_error_ns(p, tm) <= rb else (lo, mid)
            return math.exp(hi), "measured"
    last = bbg[-1][1]; lo, hi = math.log(bbg[-1][0]), math.log(1e9)
    for _ in range(80):
        mid = 0.5 * (lo + hi); lo, hi = (mid, hi) if osc_error_ns(p, math.exp(mid)) <= last else (lo, mid)
    return math.exp(hi), f"EXTRAPOLATED (BBG held at its last bin, {last:.0f} ns rms at {bbg[-1][0]:.0f} s)"


def fmt_t(s):
    return f"{s:.0f} s" if s < 120 else f"{s/60:.0f} min" if s < 7200 else f"{s/3600:.1f} h" if s < 3 * DAY else f"{s/DAY:.1f} d"


def report(rows, osc=OSC, wins=None):
    wins = windows(rows) if wins is None else wins
    lines = [f"{len(wins)} observe-only windows: " + ", ".join(f"{t} ({fmt_t(p[-1][0])})" for t, p in wins)]
    bbg, xo = by_bin(wins, 1), by_bin(wins, 2)
    lines.append(f"{'tau':>8} {'BBG rms ns':>11} {'XO rms ns':>10} {'n':>3}   " + " ".join(f"{k:>16}" for k in osc))
    xm = {b: r for b, r, _ in xo}
    for b, r, n in bbg:
        lines.append(f"{fmt_t(b):>8} {r:11.0f} {xm.get(b, float('nan')):10.0f} {n:3d}   " + " ".join(f"{osc_error_ns(p, b):16.0f}" for p in osc.values()))
    lines.append("")
    lines.append("A BBG clock beats a class in holdover once the outage is longer than:")
    out = {}
    for k, p in osc.items():
        t, how = crossover(bbg, p); out[k] = (t, how)
        lines.append(f"  {k:18s} {'-' if t is None else fmt_t(t):>10}   {how}")
    lines.append("(oscillator classes are ASSUMED typical values -- see OSC; BBG and XO columns are MEASURED)")
    return "\n".join(lines), out, bbg


def pull(hosts):
    for h in hosts:
        d = os.path.join(CACHE, h); os.makedirs(d, exist_ok=True)
        subprocess.run(["rsync", "-a", f"{h}:/var/lib/bbgld/gnss-shadow-*.csv", f"{h}:/var/lib/bbgld/shadowkf-*.csv", d + "/"], check=False)


def _selftest():
    """Synthetic shadow rows: LOCKED stretches, then windows where truth drifts (a free-running XO at 5 ppb) and the KF's
    broadcast estimate tracks it with a bounded 150 ns error.  The reducer must find every window, report the BBG error at
    ~150 ns (not the XO's microseconds), and give crossovers in class order TCXO < OCXO < DOCXO < Rb, the short ones
    measured and the long ones extrapolated.  A window with no data path (kf blank) is dropped, not read as zero."""
    import random
    rng = random.Random(5); rows = []; t = 1.0e9
    for k, dur in enumerate((900, 1800, 3600, 7200, 14400)):
        for s in range(600): rows.append((t, rng.gauss(0, 10), rng.gauss(0, 10), False, "")); t += 1
        for s in range(dur):
            ph = 5.0 * s + rng.gauss(0, 10)
            rows.append((t, ph, ph + rng.gauss(0, 150), True, f"w{k}")); t += 1
    rep, out, bbg = report(rows)
    assert len(windows(rows)) == 5, len(windows(rows))
    assert all(100 < r < 200 for _, r, _ in bbg), bbg
    ts = [out[k][0] for k in OSC]
    assert all(a < b for a, b in zip(ts, ts[1:])), ts
    assert out["TCXO"][1] in ("measured", "at or below the shortest measured outage") and out["rubidium"][1].startswith("EXTRAPOLATED"), out
    # rolling shadow logs: two shadows (one per bbgld restart, same id) are two windows, keyed apart by spawn time
    import tempfile
    d = tempfile.mkdtemp(); fn = os.path.join(d, "shadowkf-20261011.csv")
    with open(fn, "w") as f:
        f.write("t,shadow,age_s,shadow_phase_ns,shadow_sd_ns,gnss_phase_ns,err_ns,used,refused\n")
        for t0 in (1.0e9, 1.0e9 + 50000):
            for a in range(0, 3600, 10): f.write(f"{t0 + a},1,{a},0,0,0,{200.0 * (1 if a % 20 else -1)},0,0\n")
    sw = shadow_windows([fn]); _, _, sb = report([], wins=sw)
    assert len(sw) == 2 and all(abs(r - 200.0) < 1e-6 for _, r, _ in sb), (len(sw), sb)
    print(rep); print("selftest OK")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pull", action="store_true"); ap.add_argument("--hosts", default="NewHat,MadHat")
    ap.add_argument("--osc", help="JSON file replacing the oscillator classes"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return _selftest()
    hosts = a.hosts.split(",")
    if a.pull: pull(hosts)
    osc = json.load(open(a.osc)) if a.osc else OSC
    for h in hosts:
        rows = load(glob.glob(os.path.join(CACHE, h, "gnss-shadow-*.csv")))
        print(f"== {h} ({len(rows)} rows)")
        print(report(rows, osc)[0] if rows else "  no observe-only data cached")
        sw = shadow_windows(glob.glob(os.path.join(CACHE, h, "shadowkf-*.csv")))
        print(f"-- {h} rolling shadow KFs (GNSS-free estimate, clock never taken off GNSS): {len(sw)} shadows")
        if sw: print(report([], osc, wins=sw)[0])


if __name__ == "__main__":
    sys.exit(main())
