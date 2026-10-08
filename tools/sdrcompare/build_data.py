import json, math, numpy as np
th = json.load(open("th.json")); mh = json.load(open("mh.json")); D = {}
T = [161.25, 301.25, 521.25]
def best_nf(conv_rows, floor_rows, peak_max=0.9, step_tol=3.0):
    """conv_rows: [line, gain, conv, floor, peak]; floor_rows: [line, gain, floor1hz].  Keep gains whose conv still rises
    with gain (within step_tol of the previous step's slope) and whose peak < peak_max; NF = min(floor1hz) + 174."""
    out = {}
    for t in T:
        cr = sorted([r for r in conv_rows if abs(r[0] - t) < 0.01], key=lambda r: r[1])
        ok = set()
        for i, r in enumerate(cr):
            if r[4] >= peak_max: continue
            if i + 1 < len(cr):
                nxt = cr[i + 1]; dg = nxt[1] - r[1]; dc = nxt[2] - r[2]
                # r itself is fine if the conversion is still scaling INTO it from below
            if i > 0:
                prv = cr[i - 1]; dg = r[1] - prv[1]; dc = r[2] - prv[2]
                if dg > 0 and dc < 2.0: continue      # conversion stopped rising: compressed
            ok.add(r[1])
        fl = [r[2] for r in floor_rows if abs(r[0] - t) < 0.01 and r[1] in ok]
        out[t] = round(min(fl) + 174, 1) if fl else None
    return out
nf = {}
for ser in ("NANO1", "BBG1", "BBG2", "BBG3"):
    nf[ser] = best_nf(th["conv"][ser], th["floor1hz"][ser])
pl = best_nf(th["conv"]["Pluto"], th["floor1hz"]["Pluto"]); nf["Pluto clone"] = {k: (round(v - 1.59, 1) if v else None) for k, v in pl.items()}
w20 = {t: round(next(r[2] for r in mh["wbx_floor"] if abs(r[0] - t) < .01 and r[1] == 20) + 174, 1) for t in T}
nf["X310 WBX-120"] = w20
rs = {}
for t in T:
    good = [c["setting"] for c in mh["rsp_conv"] if abs(c["tune_mhz"] - t) < .01 and c["line_dbfs"] < -8]
    fl = [f["nf_db"] for f in mh["rsp_floor"] if abs(f["tune_mhz"] - t) < .01 and f["setting"] in good and "nf_db" in f]
    rs[t] = round(min(fl), 1)
nf["RSPduo"] = rs
D["nf"] = {k: [v[t] for t in T] for k, v in nf.items()}
# passband shapes (fraction of Nyquist, dB)
pb = {}
for k, v in th["passband"].items(): pb[k] = v
def fold(shape):
    a = np.array(shape, float); bins = np.linspace(0, 1, 41); res = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (np.abs(a[:, 0]) >= lo) & (np.abs(a[:, 0]) < hi)
        if m.sum(): res.append([round((lo + hi) / 2, 3), round(float(np.median(a[m, 1])), 2)])
    return res
pb["X310 WBX @6.25 MS/s"] = fold(mh["wbx_shape"]); pb["X310 LFRX @12.5 MS/s"] = fold(mh["lf_shape"])
eds = {}
for r in mh["rsp_noise"]:
    for q, v in r["edge_db"].items(): eds.setdefault(float(q), []).append(v)
pb["RSPduo @2 MS/s (1.536 MHz filter)"] = [[0.0, 0.0]] + [[q, round(float(np.median(v)), 2)] for q, v in sorted(eds.items())]
D["passband"] = pb
# conversion vs nominal gain at 521.25 MHz
cg = {}
for ser in ("NANO1", "BBG1", "BBG2", "BBG3", "Pluto"):
    cg[ser if ser != "Pluto" else "Pluto clone"] = [[r[1], r[2]] for r in th["conv"][ser] if abs(r[0] - 521.25) < .01]
cg["X310 WBX-120 (+10 dB pad run)"] = [[r[1], r[2]] for r in mh["wbx_conv"] if abs(r[0] - 521.25) < .01]
cg["RSPduo (gain = 59 − IFGR)"] = [[59 - c["ifgr_rb"], round(c["conv_db"], 2)] for c in mh["rsp_conv"] if abs(c["tune_mhz"] - 521.25) < .01]
D["convgain"] = cg
# HF response, each relative to its own ~10 MHz value
src_f = np.array([2, 6, 10, 14, 18, 22, 26, 30.0]); src = np.array([-53.8, -62.9, -68.7, -71.9, -74.0, -75.3, -76.4, -77.2])
def srcdb(f):
    lf = np.log10(f)
    if f < 2: return src[0] + (lf - math.log10(2)) * (src[1] - src[0]) / (math.log10(6) - math.log10(2))
    return float(np.interp(lf, np.log10(src_f), src))
hf = {}
for ser in ("BBG1", "BBG2"):
    pts = [[f, v - srcdb(f)] for f, v in th["ds_hf"][ser]]
    ref = next(v for f, v in pts if abs(f - 10) < .01); hf[ser + " (Q direct)"] = [[f, round(v - ref, 2)] for f, v in pts]
lf = [[r[0], r[2]] for r in mh["lf_conv"] if r[1] == 6.0]; ref = np.interp(10, [x[0] for x in lf], [x[1] for x in lf])
hf["X310 LFRX"] = [[f, round(v - ref, 2)] for f, v in lf]
b7 = mh["basic_7p8"]; ref7 = float(np.interp(10, [x[0] for x in b7], [x[1] for x in b7]))
b1 = [[r[0], r[2]] for r in mh["basic_conv"] if r[1] == 0.0 and r[0] < 30]; ref1 = float(np.interp(10, [x[0] for x in b1], [x[1] for x in b1]))
hf["X310 BasicRX"] = sorted([[f, round(v - ref1, 2)] for f, v in b1 if f < 7] + [[f, round(v - ref7, 2)] for f, v in b7], key=lambda p: p[0])
D["hf"] = hf
D["xtal"] = [["X310 (GNSSDO+ referenced)", 0.0], ["BBG3 (V4, TCXO)", 0.1], ["NANO1 (TCXO)", 0.5], ["BBG1", -1.0], ["BBG2", 3.4], ["Pluto clone, before xo_correction", 17.0], ["Pluto clone, after", 0.5]]
json.dump(D, open("sdr_compare.json", "w"))
print(json.dumps(D["nf"], indent=0)); print({k: v[:3] for k, v in D["hf"].items()}); print(D["passband"]["RSPduo @2 MS/s (1.536 MHz filter)"])
