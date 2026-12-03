#!/usr/bin/env python3
"""Crosstalk between two combs on two outputs, from saved tinysa_look records (reads files only; no hardware).
Caleb, 2026-12-02, written before the ptBoat look.   crosstalk_from_records.py OWN_FC OTHER_FC record.json [control.json]
At each ODD harmonic of OTHER_FC inside a span: the maximum within +-1.5 kHz, PROVIDED no harmonic of OWN_FC is within
4 kHz of it.  A crosstalk LINE is one that exceeds the threshold: the control record's own maximum in that span + 3 dB
when a control is given (same points, scans, RBW), else the span's median + 10 dB.  Reported relative to the median of
OWN_FC's odd lines (same +-1.5 kHz window).  --selftest needs nothing."""
import sys, json, numpy as np
def lines(fc, lo, hi, parity=None):
    n = np.arange(int(lo // fc), int(hi // fc) + 2); n = n[n * fc >= lo]; n = n[n * fc <= hi]
    return [int(x) for x in n if parity is None or x % 2 == parity]
def win(f, v, f0, w=1500.0):
    m = np.abs(f - f0) <= w; return float(v[m].max()) if m.any() else None
def crosstalk(f, v, own, other, thr):
    lo, hi = f[0] + 2000, f[-1] - 2000
    ownl = [win(f, v, n * own) for n in lines(own, lo, hi, 1)]; ref = float(np.median(ownl)) if ownl else None
    allown = np.array([n * own for n in lines(own, f[0], f[-1])]); out = []
    for n in lines(other, lo, hi, 1):
        f0 = n * other
        if len(allown) and np.min(np.abs(allown - f0)) < 4000: continue
        out.append((n, win(f, v, f0)))
    seen = [(n, x) for n, x in out if x > thr]
    return dict(own_odd_dbm=ref, n_own=len(ownl), n_checked=len(out), threshold_dbm=thr, seen=seen,
                worst_dbm=max((x for _, x in out), default=None))
def report(own, other, rec, ctl=None):
    for i, t in enumerate(rec["tunes"]):
        if "f" not in t: continue
        f, v = np.array(t["f"]), np.array(t["dbm"])
        thr = (max(ctl["tunes"][i]["dbm"]) + 3.0) if ctl else float(np.median(v)) + 10.0
        r = crosstalk(f, v, own, other, thr)
        if r["own_odd_dbm"] is None or not r["n_checked"]: print(f"  {t['tune']/1e6:.0f} MHz: nothing to check"); continue
        if r["seen"]: s = "CROSSTALK LINES at n=" + ",".join(str(n) for n, _ in r["seen"]) + f", strongest {max(x for _, x in r['seen']) - r['own_odd_dbm']:+.1f} dB re own odd lines"
        else: s = f"no line of the other comb; bound {thr - r['own_odd_dbm']:+.1f} dB re own odd lines"
        print(f"  {t['tune']/1e6:.0f} MHz: own odd {r['own_odd_dbm']:.1f} dBm ({r['n_own']}), {r['n_checked']} positions of the other comb checked, threshold {thr:.1f} dBm ({'control max + 3' if ctl else 'median + 10'}): {s}")
def selftest():
    rng = np.random.default_rng(5); f = np.linspace(91e6 - 112e3, 91e6 + 112e3, 450)
    def synth(leak):
        v = -115 + rng.normal(0, 1.0, len(f))
        for n in lines(32000, f[0], f[-1], 1): v[np.argmin(np.abs(f - n * 32000))] = -93
        if leak is not None:
            for n in lines(31250, f[0], f[-1], 1): v[np.argmin(np.abs(f - n * 31250))] = -93 + leak
        return v
    r = crosstalk(f, synth(None), 32000, 31250, -105.0); assert r["n_checked"] >= 3 and not r["seen"], "noise called crosstalk"
    r = crosstalk(f, synth(-8.0), 32000, 31250, -105.0); assert len(r["seen"]) == r["n_checked"] and abs(max(x for _, x in r["seen"]) - r["own_odd_dbm"] + 8) < 0.5, "a leak 8 dB under was not read"
    r = crosstalk(f, synth(-30.0), 32000, 31250, -105.0); assert not r["seen"], "a leak under the threshold must be a bound"
    print("SELFTEST PASS: no leak -> none; a leak 8 dB under read as -8 dB at every position; a leak under the threshold reported as a bound")
if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    if len(sys.argv) < 4 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0)
    report(float(sys.argv[1]), float(sys.argv[2]), json.load(open(sys.argv[3])), json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None)
