#!/usr/bin/env python3
"""Implements REGISTRATION.md (77e822b8) + AMENDMENT-1 (37da3037), with BOUNDARY.md (the lead's measured wired switch).
usage: nts_anchor.py CSVDIR WIFI_END_UTC [WIRED_START_UTC]   -> RESULT.json + printed summary
Rows: mode LOCKED only; 2 h excluded after any restart, a restart being a gap > 300 s between consecutive rows of a host;
rows with abs(w) > 1 s are failed reads (the 20:57:18Z NewHat row) and are excluded and counted.
NewHat (FoB1) rows: Wi-Fi window t < WIFI_END; wired window t >= WIRED_START (analysed separately, never pooled).
MadHat (FoB0) rows: one window (wired throughout). Quantity 3 pairs NewHat Wi-Fi rows with MadHat rows within 32 s.
Sign: w = o_sys - d (ns); e_i = offset_i - d, with offset_i in ms from the peer JSON."""
import sys, os, glob, csv, json, calendar, time
import numpy as np

csvdir = sys.argv[1]
utc = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))
WIFI_END = utc(sys.argv[2]); WIRED_START = utc(sys.argv[3]) if len(sys.argv) > 3 else None


def load(host):
    rows = []
    for f in sorted(glob.glob(os.path.join(csvdir, f"{host}-witness-*.csv"))):
        with open(f) as fh:
            for r in csv.DictReader(fh):
                try: rows.append(dict(t=float(r["t_unix"]), mode=r["mode"], w=float(r["w_ns"]), d=float(r["d_ns"]),
                                      peers=json.loads(r["peers_json"]) if r["peers_json"] else []))
                except (ValueError, KeyError): continue
    rows.sort(key=lambda r: r["t"]); return rows


def clean(rows):
    out, bad, restart_until, last = [], 0, -1, None
    for r in rows:
        if last is not None and r["t"] - last > 300: restart_until = r["t"] + 7200
        last = r["t"]
        if r["mode"] != "LOCKED" or r["t"] < restart_until: continue
        if abs(r["w"]) > 1e9: bad += 1; continue
        out.append(r)
    return out, bad


def stats(x):
    x = np.asarray(x, float)
    if len(x) < 3: return dict(n=int(len(x)))
    med = np.median(x)
    return dict(n=int(len(x)), median_ms=round(med / 1e6, 4), sd_ms=round(np.std(x) / 1e6, 4),
                mad_ms=round(1.4826 * np.median(np.abs(x - med)) / 1e6, 4),
                p5_ms=round(np.percentile(x, 5) / 1e6, 4), p95_ms=round(np.percentile(x, 95) / 1e6, 4),
                maxabs_ms=round(np.max(np.abs(x)) / 1e6, 4),
                anchor_resolution_p95_ms=round(np.percentile(np.abs(x - med), 95) / 1e6, 4))


def per_server(rows):
    by = {}
    for r in rows:
        for p in r["peers"]:
            try: off = float(p.get("offset_ms")) * 1e6
            except (TypeError, ValueError): continue
            by.setdefault(p.get("remote"), []).append((r["t"], off - r["d"]))
    return by


res = {}
mad_rows, mad_bad = clean(load("MadHat"))
new_rows, new_bad = clean(load("NewHat"))
wifi = [r for r in new_rows if r["t"] < WIFI_END]
wired = [r for r in new_rows if WIRED_START and r["t"] >= WIRED_START]
res["MadHat_FoB0"] = dict(rows=len(mad_rows), failed_reads=mad_bad, q1_w=stats([r["w"] for r in mad_rows]),
                          note="MadHat ntpsec SELECTS LAN GPS servers; q1 there is NOT an NTS anchor. Its NTS figure is q2 (noselect peers).",
                          q2={k: stats([e for _, e in v]) for k, v in per_server(mad_rows).items()})
res["NewHat_FoB1_wifi"] = dict(rows=len(wifi), failed_reads=new_bad, window_end=sys.argv[2], q1_w=stats([r["w"] for r in wifi]),
                               q2={k: stats([e for _, e in v]) for k, v in per_server(wifi).items()})
if wired:
    res["NewHat_FoB1_wired"] = dict(rows=len(wired), window_start=sys.argv[3], q1_w=stats([r["w"] for r in wired]),
                                    q2={k: stats([e for _, e in v]) for k, v in per_server(wired).items()})
# q3: last-hop upper bound per server, Wi-Fi NewHat vs MadHat, paired within 32 s
pm, pn = per_server(mad_rows), per_server(wifi); q3 = {}
for k in set(pm) & set(pn):
    tm = np.array([t for t, _ in pm[k]]); em = np.array([e for _, e in pm[k]]); o = np.argsort(tm); tm, em = tm[o], em[o]
    diffs = []
    for t, e in pn[k]:
        i = np.searchsorted(tm, t)
        for j in (i - 1, i):
            if 0 <= j < len(tm) and abs(tm[j] - t) <= 32: diffs.append(e - em[j]); break
    if len(diffs) >= 3:
        q3[k] = dict(n=len(diffs), median_ms=round(float(np.median(diffs)) / 1e6, 4), sd_ms=round(float(np.std(diffs)) / 1e6, 4))
res["q3_wifi_last_hop_upper_bound"] = q3
res["mean_note"] = "any mean includes ntpsec's hand-set -2.5 ms per-server bias"
json.dump(res, open("RESULT.json", "w"), indent=1)
print(json.dumps({k: (v.get("q1_w") if isinstance(v, dict) and "q1_w" in v else None) for k, v in res.items()}, indent=1))
