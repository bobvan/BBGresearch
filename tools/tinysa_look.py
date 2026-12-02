#!/usr/bin/env python3
"""First look at a clock-generator output on the tinySA Ultra: the comb's two families and any sideband ladder.
Caleb, 2026-12-02, written before the look (run that day at sha256 12207dd2ef10637f; the off-harmonic peak list was added after).  Runs on the analyzer's host from the public clone's tools/ (tinysa.py takes the
`tinysa` lock).  It READS the analyzer only; it writes nothing to any board.  Predictions: FROZEN_PREDICTIONS_arm_B_20261202.md.

  tinysa_look.py --label NAME --fc HZ --dev /dev/serial/by-id/... [--delta-ns 1.0] [--tunes 91e6,151e6,251e6,351e6]
  tinysa_look.py --label control_load --fc 0 --dev ...        (no comb expected: the analyzer's own lines)
  tinysa_look.py --selftest                                    (no hardware)
Spans are centred 1 MHz above the round tunes so that no multiple of 10 MHz (a reference's harmonic) falls in a span:
at 31,250 Hz every multiple of 10 MHz is an EVEN-harmonic position."""
import argparse, json, math, os, sys, time
import numpy as np

def line_threshold(v, control_max=None):
    """The level above which a bin is called a LINE.  With a control sweep of the same span, points, scans and RBW: its own
    maximum + 3 dB.  Without one: median + (sqrt(2 ln N) + 2) robust sd of this sweep, never less than median + 8 dB, so
    that the threshold knows how many bins it searched and how noisy a bin is (fewer scans averaged = larger sd).  On
    2026-12-02 a fixed median + 8 dB called noise a line in every single-scan sweep of 450 points."""
    med = float(np.median(v))
    if control_max is not None: return float(control_max) + 3.0, "control max + 3 dB"
    low = v[v <= med]; sd = 1.4826 * float(np.median(med - low)) if len(low) else 1.0
    k = (math.sqrt(2 * math.log(len(v))) + 2.0) * sd
    return med + max(8.0, k), "median + %.1f dB (%d bins, robust sd %.2f dB)" % (max(8.0, k), len(v), sd)

def analyse(f, v, fc, delta_ns, out=sys.stdout, control_max=None, n_scans=None):
    """f, v: one averaged scan (Hz, dBm).  Returns a dict; prints one line."""
    floor = float(np.median(v)); thr, how = line_threshold(v, control_max)
    r = {"floor_dbm": floor, "span": [float(f[0]), float(f[-1])], "line_threshold_dbm": thr, "threshold_rule": how, "n_scans": n_scans}
    if not fc:
        k = int(np.argmax(v)); r.update(peak_dbm=float(v[k]), peak_hz=float(f[k]))
        print(f"    no comb expected: floor {floor:.1f} dBm, strongest {v[k]:.1f} dBm at {f[k]/1e6:.4f} MHz ({v[k]-floor:+.1f} dB over the floor)", file=out); return r
    step = float(np.median(np.diff(f))); w = max(1, int(round(0.2 * fc / step)))           # search +-0.2 of a spacing around each harmonic
    fam = {0: [], 1: []}; taken = np.zeros(len(f), bool)
    for n in range(int(math.ceil(f[0] / fc)), int(math.floor(f[-1] / fc)) + 1):
        k = int(np.argmin(np.abs(f - n * fc))); lo, hi = max(0, k - w), min(len(f), k + w + 1)
        if lo == 0 or hi == len(f): continue
        j = lo + int(np.argmax(v[lo:hi])); fam[n % 2].append((n, float(v[j]))); taken[lo:hi] = True
    odd = np.array([x[1] for x in fam[1]]); even = np.array([x[1] for x in fam[0]])
    if not len(odd) or not len(even): print("    too few harmonics in the span", file=out); return r
    mo, me = float(np.median(odd)), float(np.median(even)); weak = min(mo, me); margin = weak - floor
    fmid = 0.5 * (f[0] + f[-1]); pred = 20 * math.log10(abs(math.tan(math.pi * delta_ns * 1e-9 * fmid))) if delta_ns else None
    # Off-harmonic LINES, not the off-harmonic maximum: on 2026-12-02 the maximum reported the noise floor relative to the
    # comb ("-18 dBc") in spans that held no line at all.  A line is a local peak over line_threshold().
    off = [(float(f[i]), float(v[i])) for i in range(1, len(v) - 1)
           if not taken[i] and v[i] >= v[i - 1] and v[i] >= v[i + 1] and v[i] > thr]
    ladder = (max(x[1] for x in off) - max(mo, me)) if off else None; bound = thr - max(mo, me)
    r.update(odd_dbm=mo, even_dbm=me, n_odd=len(odd), n_even=len(even), even_minus_odd_db=me - mo, weak_over_floor_db=margin,
             readable=bool(margin >= 10.0), predicted_even_minus_odd_db=pred, strongest_off_harmonic_dbc=ladder,
             off_harmonic_lines=off, off_harmonic_bound_dbc=bound)
    s = f"    odd {mo:.1f} dBm ({len(odd)} lines), even {me:.1f} dBm ({len(even)}), floor {floor:.1f}: even - odd {me-mo:+.1f} dB"
    s += f"; weak family {margin:+.1f} dB over the floor -> {'READABLE' if margin >= 10 else 'a BOUND only'}"
    if pred is not None: s += f"; predicted {pred:+.1f} dB" + (f" ({'within' if abs(me - mo - pred) <= 3 else 'OUTSIDE'} 3 dB)" if margin >= 10 else "")
    s += (f"; {len(off)} off-harmonic line(s), strongest {ladder:+.1f} dBc" if off else f"; no off-harmonic line (bound {bound:+.1f} dBc)")
    print(s, file=out); return r

def selftest():
    rng = np.random.default_rng(3); f = np.linspace(91e6 - 112e3, 91e6 + 112e3, 450); fc = 32000.0
    def synth(split_db, ladder_dbc=None):
        v = -95 + rng.normal(0, 1.0, len(f))
        for n in range(int(f[0] // fc) + 1, int(f[-1] // fc) + 1):
            lvl = -50.0 + (split_db if n % 2 == 0 else 0.0); k = int(np.argmin(np.abs(f - n * fc))); v[k] = max(v[k], lvl)
            if ladder_dbc is not None: v[int(np.argmin(np.abs(f - (n * fc + 8000))))] = lvl + ladder_dbc
        return v
    r = analyse(f, synth(-10.6), fc, 1.0); assert r["readable"] and abs(r["even_minus_odd_db"] + 10.6) < 1.5 and r["strongest_off_harmonic_dbc"] is None, "noise must not be reported as a line"
    r = analyse(f, synth(-60.0), fc, 1.0); assert not r["readable"], "a weak family under the floor must be a bound, not a split"
    r = analyse(f, synth(-10.6, ladder_dbc=-5.0), fc, 1.0); assert r["strongest_off_harmonic_dbc"] is not None and r["strongest_off_harmonic_dbc"] > -30, "a sideband ladder must be seen"
    r = analyse(f, -95 + rng.normal(0, 1.0, len(f)), 0, None); assert "peak_dbm" in r
    for scans in (1, 3):                                                                  # noise alone must never be called a line
        hits = 0
        for _ in range(200):
            p = np.mean(rng.exponential(1.0, (scans, 450)), axis=0); thr, _h = line_threshold(-115 + 10 * np.log10(p))
            hits += bool((-115 + 10 * np.log10(p)).max() > thr)
        assert hits <= 6, f"noise called a line in {hits} of 200 sweeps of {scans} scan(s)"
    print("SELFTEST PASS: noise alone is not called a line at 1 or 3 scans (200 sweeps each);", end=" ")
    print(" a readable split read; a weak family under the floor reported as a bound; a ladder seen; the no-comb case handled")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label"); ap.add_argument("--fc", type=float); ap.add_argument("--dev"); ap.add_argument("--delta-ns", type=float, default=None)
    ap.add_argument("--tunes", default="91e6,151e6,251e6,351e6"); ap.add_argument("--span", type=float, default=224e3); ap.add_argument("--points", type=int, default=450)
    ap.add_argument("--scans", type=int, default=3); ap.add_argument("--rbw", default="1"); ap.add_argument("--attenuate", default="10")
    ap.add_argument("--out", default=os.path.expanduser("~/tinysa-look")); ap.add_argument("--who", default="caleb"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--control", help="a saved record of the SAME spans, points, scans and RBW on a load or an empty connector: its maximum per span + 3 dB is the line threshold")
    g = ap.parse_args()                                                                    # --help ends HERE, before any hardware
    if g.selftest: selftest(); sys.exit(0)
    if not (g.label and g.dev and g.fc is not None): ap.error("--label, --fc and --dev are required")
    if "by-id" not in g.dev: ap.error("--dev must be a /dev/serial/by-id/ path, never a bare tty number")
    if "1a86" in g.dev or "CH340" in g.dev.upper(): ap.error("that by-id path is the CH340 of another instrument, not the tinySA")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.expanduser("~/bbg/main/tools"))
    from tinysa import TinySA
    ctl = {round(t["tune"]): max(t["dbm"]) for t in json.load(open(g.control))["tunes"] if "dbm" in t} if g.control else None
    os.makedirs(g.out, exist_ok=True); rec = {"label": g.label, "fc_hz": g.fc, "delta_ns": g.delta_ns, "t_host_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tunes": []}
    with TinySA(dev=g.dev, who=g.who, what=f"tinySA look: {g.label}") as t:
        t.cmd(f"attenuate {g.attenuate}"); t.cmd(f"rbw {g.rbw}"); rec["conditions"] = t.conditions(); print("  conditions:", rec["conditions"])
        for tune in [float(x) for x in g.tunes.split(",")]:
            vs = []
            for _ in range(g.scans):
                f, v = t.scan(tune - g.span / 2, tune + g.span / 2, g.points)
                if v is not None: vs.append((f, v))
            # The analyzer sometimes returns a scan one point short (seen 2026-12-02: 449 of 450); averaging unequal scans
            # raised and lost the pass.  Keep the scans of the commonest length and SAY how many were dropped.
            if vs:
                L = max(set(len(x[1]) for x in vs), key=lambda n: sum(len(y[1]) == n for y in vs)); dropped = sum(len(x[1]) != L for x in vs)
                keep = [x for x in vs if len(x[1]) == L]; f = keep[0][0]; vs = [x[1] for x in keep]
                if dropped: print(f"  {tune/1e6:.3f} MHz: dropped {dropped} scan(s) of unequal length")
            if not vs: print(f"  {tune/1e6:.3f} MHz: NO SCAN returned"); rec["tunes"].append({"tune": tune, "error": "no scan"}); continue
            v = 10 * np.log10(np.mean(10 ** (np.array(vs) / 10), axis=0))                 # power average of the scans
            cm = ctl.get(round(tune)) if ctl else None
            print(f"  {tune/1e6:.3f} MHz, {len(vs)} scans:"); r = analyse(f, v, g.fc, g.delta_ns, control_max=cm, n_scans=len(vs)); r.update(tune=tune, f=f.tolist(), dbm=v.tolist()); rec["tunes"].append(r)
    p = os.path.join(g.out, f"look-{g.label}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"); json.dump(rec, open(p, "w")); print("  saved", p)
