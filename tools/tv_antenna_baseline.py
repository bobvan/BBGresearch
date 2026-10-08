#!/usr/bin/env python3
"""TV-antenna level baseline on the tinySA (Survey, 2026-10-08, Bob's before/after antenna move).
Usage: tv_antenna_baseline.py <tag> [n_sweeps] [--att N]   tag e.g. before / after / load
Per sweep: UHF 470-608 MHz, VHF-high 174-216 MHz, FM 88-108 MHz (450 pts each, RBW 100 kHz), plus 51-pt pilot scans
(RBW 3 kHz) on ch19/22/24/25/33/34/35. Settings are set explicitly, read back, recorded, and RESTORED at exit."""
import sys, os, json, time
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from tinysa import TinySA
tag = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else 20
att = 0     # the 'before' baseline ran at attenuate 0 (readback), LNA on, RBW 100 kHz -- keep after/load identical
if '--att' in sys.argv: att = int(sys.argv[sys.argv.index('--att') + 1])
PIL = 309440.559
def edge(ch): return ((174 + 6 * (ch - 7)) if ch <= 13 else (470 + 6 * (ch - 14))) * 1e6
UHF = list(range(14, 37)); VHF = list(range(7, 14)); PCH = [19, 22, 24, 25, 33, 34, 35]
def chan_means(f, v, chans):
    out = {}
    for ch in chans:
        e = edge(ch); m = (f >= e + 0.5e6) & (f <= e + 5.5e6)
        if m.sum() >= 3: out[ch] = float(10 * np.log10(np.mean(10 ** (v[m] / 10))))
    return out
T = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
rec = {"tag": tag, "t_start": T, "sweeps": []}
with TinySA(who="survey", what=f"TV antenna baseline '{tag}' (Bob): FM/VHF/UHF levels, {n} sweeps") as t:
    orig = t.conditions(); rec["conditions_found"] = orig
    try:
        t.cmd("lna on"); rec["lna"] = "on (set explicitly; conditions() does not report it)"
        t.cmd("rbw 100")
        if att is None:                                   # linearity check on the strongest UHF channels
            lv = {}
            for a in (0, 10):
                t.cmd(f"attenuate {a}"); f, v = t.scan(470e6, 608e6, 450)
                lv[a] = chan_means(f, v, UHF)
            top = sorted(lv[0], key=lambda c: -lv[0][c])[:5]
            d = {c: round(lv[0][c] - lv[10][c], 2) for c in top}
            rec["linearity_att0_minus_att10_dB"] = d
            att = 0 if all(abs(x - 10) <= 1.0 for x in d.values()) else 10
            print("linearity (att0-att10 on strongest 5 UHF channels, expect 10):", d, "-> attenuate", att, flush=True)
        t.cmd(f"attenuate {att}"); c = t.conditions(); rec["conditions_used"] = c
        got_att = (c.get("attenuate") or "").split()[0]; got_rbw = (c.get("rbw") or "")
        if got_att != str(att) or not got_rbw.startswith("100"):
            raise SystemExit(f"REFUSED: requested attenuate {att} / rbw 100 kHz, tinySA reads back attenuate {got_att} / rbw {got_rbw}")
        rec["attenuate"] = att
        for i in range(n):
            sw = {"t": time.time()}
            f, v = t.scan(470e6, 608e6, 450); sw["uhf"] = chan_means(f, v, UHF)
            f, v = t.scan(174e6, 216e6, 450); sw["vhf"] = chan_means(f, v, VHF)
            f, v = t.scan(88e6, 108e6, 450)
            sw["fm_mean_dbm"] = float(10 * np.log10(np.mean(10 ** (v / 10)))); sw["fm_top"] = sorted([(round(float(a) / 1e6, 2), float(b)) for a, b in zip(f, v)], key=lambda x: -x[1])[:8]
            t.cmd("rbw 3"); pil = {}
            for ch in PCH:
                p0 = edge(ch) + PIL; f, v = t.scan(p0 - 50e3, p0 + 50e3, 51, quiet_s=6.0)
                if v is not None: pil[ch] = float(v.max())
            t.cmd("rbw 100"); sw["pilot_peak_dbm_rbw3k"] = pil
            rec["sweeps"].append(sw)
            print(f"sweep {i+1}/{n}: ch22 {sw['uhf'].get(22, float('nan')):.1f} ch24 {sw['uhf'].get(24, float('nan')):.1f} ch33 {sw['uhf'].get(33, float('nan')):.1f} dBm/100k; FM mean {sw['fm_mean_dbm']:.1f}", flush=True)
    finally:
        # restore what we found
        try:   # Caleb's display state for Bob (channels 21-25), restored explicitly
            for c in ("attenuate 0", "lna on", "rbw 30", "sweep start 512000000", "sweep stop 542000000", "resume"):
                t.cmd(c)
            rec["conditions_restored"] = t.conditions(); rec["restored_cmds"] = "attenuate 0; lna on; rbw 30; sweep 512-542 MHz; resume"
        except Exception as e:
            rec["restore_error"] = repr(e)
out = os.path.expanduser(f"~/survey_tv_antenna/tv-baseline-{tag}-{T}.json"); os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(rec, open(out, "w")); print("saved", out)
def summ(key, chans):
    for ch in chans:
        x = np.array([s[key][ch] for s in rec["sweeps"] if ch in s[key]])
        if x.size: print(f"  {key} ch{ch:2d}: median {np.median(x):6.1f} dBm/100k  sd {x.std(ddof=1) if x.size>1 else 0:.2f}")
summ("uhf", UHF); summ("vhf", VHF)
for ch in PCH:
    x = np.array([s["pilot_peak_dbm_rbw3k"][ch] for s in rec["sweeps"] if ch in s["pilot_peak_dbm_rbw3k"]])
    if x.size: print(f"  pilot ch{ch}: median {np.median(x):6.1f} dBm/3k  sd {x.std(ddof=1) if x.size>1 else 0:.2f}")
x = np.array([s["fm_mean_dbm"] for s in rec["sweeps"]]); print(f"  FM band mean: median {np.median(x):.1f} dBm/100k sd {x.std(ddof=1):.2f}")
print("conditions found:", rec["conditions_found"]); print("restored:", rec.get("conditions_restored"))
