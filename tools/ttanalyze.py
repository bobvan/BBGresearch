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

BAND CHECK (the shadow-leakage question, Bob 2026-10-13).  A shadow KF never sees EXTINT, but it does see the steering
GNSS commands (and the PN511 unwrap runs on the GNSS-steered PHC), so GNSS LEAKS into it.  A real observe-only window has
no such leak.  So for each real window, at tau = 5 min / 20 min / 1 h, place its error against the distribution of the
same host's shadows at the same AGE (Caleb's review, 2026-10-14):
  * neighbourhood: spawned within +-NEAR_S (2 h) of the window's start -- a +-12 h one spans a diurnal cycle and mixes
    the crystal's hard hours with its easy ones;
  * EXCLUDED: any shadow whose [s0, s0+tau] overlaps an observe-only window -- the PHC is then steered by the KF, not
    GNSS, so that shadow has NO steering leak and belongs to the real population, not the leaky one;
  * one convention on both sides: error = estimate - EXTINT truth (real: kf_phase - phase, phase being the PHC against
    the EXTINT edge; shadow: shadow_phase - gnss_phase, gnss_phase being that same EXTINT phase).
Printed per (window, tau): the real signed error and the crystal's own drift over it (XO = phase - phase(0): how hard the
test was), the shadows' |err| p5/p50/p95 and SIGNED p50 (a leak can pin the shadows' sign near zero while the real window
carries a systematic -- abs() alone hides that), the real |err|'s percentile, n, and n_ind = shadows spawned >= tau apart
(neighbours 20 min apart share most of a 1 h interval, so n overstates the band's resolution).  READ "ABOVE p95" IN
AGGREGATE: k of N windows above p95 against the 5 % expected with no leak -- one window above it is a 1-in-20 event.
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
SHADOW_GLOB = "shadowkf-2*.csv"    # NOT shadowkf-*: that also matches shadowkf-upd-*, which has no err_ns (KeyError, 10-13)
BAND_TAUS = (300, 1200, 3600)
NEAR_S = 2 * 3600.0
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


def windows(rows, min_s=60.0, with_t0=False):
    """Contiguous observe_only runs with one tag -> list of (tag, [(tau, bbg_err, xo_err)]) (with_t0: (tag, pts, t0))."""
    out = []; cur = None
    for t, ph, kf, wh, tag in rows:
        if wh and cur is not None and tag == cur["tag"] and t - cur["last"] < 30.0:
            cur["pts"].append((t - cur["t0"], kf - ph, ph - cur["ph0"])); cur["last"] = t
            continue
        if cur is not None and cur["pts"] and cur["pts"][-1][0] >= min_s: out.append((cur["tag"], cur["pts"], cur["t0"]))
        cur = {"tag": tag, "t0": t, "ph0": ph, "last": t, "pts": [(0.0, kf - ph, 0.0)]} if wh else None
    if cur is not None and cur["pts"] and cur["pts"][-1][0] >= min_s: out.append((cur["tag"], cur["pts"], cur["t0"]))
    return out if with_t0 else [w[:2] for w in out]


def shadow_windows(paths, min_s=60.0, with_t0=False):
    """Rolling shadow KFs (bbgld 2026-10-11): shadowkf-YYYYMMDD.csv, one row per shadow per 10 s.  Each shadow is a GNSS
    outage that began at its spawn, measured WITHOUT taking the clock off GNSS -- err_ns = shadow phase - EXTINT phase.
    -> [(tag, [(age, err, nan)])], one window per shadow (keyed by file, id and spawn time: ids restart with bbgld)."""
    by = {}
    for p in sorted(paths):
        with open(p) as f:
            rd = csv.DictReader(f)
            if "err_ns" not in (rd.fieldnames or []): continue     # a shadowkf-upd-* (or any other) file: not a shadow error log
            for r in rd:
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
        if pts[-1][0] >= min_s: out.append((f"shadow{sid}@{time.strftime('%m-%d %H:%MZ', time.gmtime(t0))}", pts, t0))
    return out if with_t0 else [w[:2] for w in out]


def _at(pts, tau, col):
    """Median of column col over the band [0.9, 1.1] x tau, or None if the window does not reach 0.95 tau (a window
    ending at 0.95 tau gets its median over [0.9, 0.95] tau only -- so a 3600 s window still yields a 1 h point)."""
    if pts[-1][0] < 0.95 * tau: return None
    v = sorted(q[col] for q in pts if 0.9 * tau <= q[0] <= 1.1 * tau and q[col] == q[col])
    return v[len(v) // 2] if v else None


def _pct(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(round(p / 100.0 * (len(v) - 1))))]


def _n_ind(spawns, tau):
    """Greedy count of spawn times at least tau apart: the number of shadows whose [s0, s0+tau] do not overlap."""
    n, last = 0, None
    for s0 in sorted(spawns):
        if last is None or s0 - last >= tau: n += 1; last = s0
    return n


def band_check(real, shadows, taus=BAND_TAUS, near_s=NEAR_S):
    """real, shadows: windows WITH t0.  -> list of dicts, one per (real window, tau): the real signed error, the
    crystal's own drift, the age-matched shadows' |err| p5/p50/p95 and signed p50, the real |err|'s percentile, n, n_ind.
    A shadow counts if spawned within +-near_s of the window and its [s0, s0+tau] overlaps NO real window."""
    spans = [(t0, t0 + pts[-1][0]) for _, pts, t0 in real]
    out = []
    for tag, pts, t0 in real:
        for tau in taus:
            e = _at(pts, tau, 1)
            if e is None: continue
            use = [(s0, x) for _, sp, s0 in shadows if abs(s0 - t0) <= near_s
                   and not any(s0 < b and s0 + tau > a for a, b in spans)
                   for x in [_at(sp, tau, 1)] if x is not None]
            sh = [abs(x) for _, x in use]
            d = {"tag": tag, "t0": t0, "tau": tau, "err": e, "xo": _at(pts, tau, 2), "n": len(sh),
                 "n_ind": _n_ind([s0 for s0, _ in use], tau)}
            if sh:
                d.update(p5=_pct(sh, 5), p50=_pct(sh, 50), p95=_pct(sh, 95), sp50=_pct([x for _, x in use], 50),
                         pct=100.0 * sum(x <= abs(e) for x in sh) / len(sh))
            out.append(d)
    return out


def band_report(rows):
    lines = [f"{'window':>14} {'start':>12} {'tau':>7} {'real err':>9} {'XO drift':>9} {'shadow |err| p5/p50/p95':>24} "
             f"{'sh p50':>7} {'pctile':>7} {'n':>4} {'n_ind':>5}"]
    for d in rows:
        band = f"{d['p5']:.0f}/{d['p50']:.0f}/{d['p95']:.0f}" if d["n"] else "no shadows"
        flag = "  ABOVE p95" if d["n"] and abs(d["err"]) > d["p95"] else ""
        xo = "" if d["xo"] is None else f"{d['xo']:+.0f}"
        sp = "" if not d["n"] else f"{d['sp50']:+.0f}"
        lines.append(f"{d['tag']:>14} {time.strftime('%m-%d %H:%MZ', time.gmtime(d['t0'])):>12} {fmt_t(d['tau']):>7} {d['err']:+9.0f} {xo:>9} "
                     f"{band:>24} {sp:>7} {'' if not d['n'] else format(d['pct'], '.0f') + '%':>7} {d['n']:4d} {d['n_ind']:5d}{flag}")
    lines.append("AGGREGATE (expect ~5 % above p95 with no leak; read this, not any one row):")
    for tau in BAND_TAUS:
        r = [d for d in rows if d["tau"] == tau and d["n"]]
        if r: lines.append(f"  {fmt_t(tau):>7}: {sum(abs(d['err']) > d['p95'] for d in r)} of {len(r)} windows above the shadows' p95")
    lines.append("(ns; error = estimate - EXTINT truth on both sides; shadows spawned within +-%.0f h and not overlapping any "
                 "observe-only window; pctile = share of shadows with |err| <= the real one; n_ind = shadows >= tau apart)" % (NEAR_S / 3600))
    return "\n".join(lines)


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
    # the 10-13 crash: an upd file beside it must be neither globbed nor parsed
    with open(os.path.join(d, "shadowkf-upd-20261011.csv"), "w") as f:
        f.write("t,shadow,age_s,arms,z_adj_ns,age_obs_s,innov_ns,moved_ns,x0_ns,x1_ppb,phase_sd_ns\n1.0e9,1,0,x,0,0,0,0,0,0,0\n")
    g = glob.glob(os.path.join(d, SHADOW_GLOB)); assert g == [fn], g
    assert len(shadow_windows(glob.glob(os.path.join(d, "shadowkf-*.csv")))) == 2      # the old glob, now tolerated
    sw = shadow_windows(g); _, _, sb = report([], wins=sw)
    assert len(sw) == 2 and all(abs(r - 200.0) < 1e-6 for _, r, _ in sb), (len(sw), sb)
    # band check: 20 shadows at |err| = 10..200 ns (flat in age) near a real window; one real window at 150 ns, one at
    # 500 ns -- the first must rank at ~75 %, the second ABOVE p95 (100 %); a far shadow must not count
    # spawned 1200 s apart, all ENDING before the real windows open (so none overlaps at any tau <= 3600)
    shd = [(f"s{k}", [(a, 10.0 * (k + 1), float("nan")) for a in range(0, 4000, 10)], 1.0e9 - 3600 - 1200 * (k % 3) - 0.1 * k) for k in range(20)]
    shd.append(("far", [(a, 1e6, float("nan")) for a in range(0, 4000, 10)], 1.0e9 - 2 * NEAR_S))
    # a shadow alive DURING the window (spawned 200 s before it, so [s0, s0+tau] overlaps it at every tau) has no steering leak: it must be EXCLUDED, else it
    # would sit in the band at 1e6 and swing every percentile
    shd.append(("during", [(a, 1e6, float("nan")) for a in range(0, 4000, 10)], 1.0e9 - 200))
    real = [("r1", [(float(a), -150.0, 2.0 * a) for a in range(0, 4000)], 1.0e9), ("r2", [(float(a), 500.0, 0.0) for a in range(0, 4000)], 1.0e9)]
    bc = band_check(real, shd)
    r1 = [x for x in bc if x["tag"] == "r1"]; r2 = [x for x in bc if x["tag"] == "r2"]
    assert len(r1) == 3 and all(x["n"] == 20 and abs(x["pct"] - 75.0) < 1e-9 and x["err"] == -150.0 for x in r1), r1
    assert all(x["pct"] == 100.0 and abs(x["err"]) > x["p95"] for x in r2), r2
    assert r1[2]["xo"] == 7200.0 and r1[0]["p50"] in (100.0, 110.0) and r1[0]["sp50"] > 0, r1
    # n_ind: spawns at three offsets 1200 s apart -> 3 independent at 5 and 20 min, 1 at 1 h
    assert [x["n_ind"] for x in r1] == [3, 3, 1], [x["n_ind"] for x in r1]
    br = band_report(bc); assert "60 min: 2 of 2 windows above" not in br and "1 of 2 windows above" in br, br
    print(band_report(bc))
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
        sw = shadow_windows(glob.glob(os.path.join(CACHE, h, SHADOW_GLOB)), with_t0=True)
        print(f"-- {h} rolling shadow KFs (GNSS-free estimate, clock never taken off GNSS): {len(sw)} shadows")
        if sw: print(report([], osc, wins=[w[:2] for w in sw])[0])
        rw = windows(rows, with_t0=True)
        if rw and sw:
            print(f"-- {h} band check: each real observe-only window against the nearby shadows")
            print(band_report(band_check(rw, sw)))


if __name__ == "__main__":
    sys.exit(main())
