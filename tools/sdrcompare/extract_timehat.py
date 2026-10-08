import json, glob, numpy as np, os
os.chdir(os.path.expanduser("~/combprove")); out = {}
def shape(psd, ref_frac=0.1, nb=40):
    p = np.asarray(psd, float); n = len(p); fr = (np.arange(n) - n / 2) / (n / 2)       # fftshifted, -1..1 Nyquist
    ref = np.median(p[np.abs(fr) <= ref_frac]); edges = np.linspace(0, 1, nb + 1); res = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (np.abs(fr) >= lo) & (np.abs(fr) < hi)
        if m.sum(): res.append([round((lo + hi) / 2, 3), round(float(np.median(p[m]) - ref), 2)])
    return res
# RTL in-tile shape (tuner mode, noise source on)
for f in ["passband-NANO1-on-20261006T123833Z.json", "passband-BBG1-on-20261006T020109Z.json", "passband-BBG2-on-20261006T013905Z.json", "passband-BBG3-on-20261006T020727Z.json"]:
    d = json.load(open(f)); shapes = []
    for r in d["runs"]:
        p = np.asarray(r["psd_dbfs_bin"], float)
        if p.ndim == 1 and len(p) > 64: shapes.append(np.array(shape(p))[:, 1])
    fr = [x[0] for x in shape(np.asarray(d["runs"][0]["psd_dbfs_bin"], float))]
    out.setdefault("passband", {})["%s @%.3f MS/s" % (d["serial"], d["runs"][0]["rate"] / 1e6)] = [[a, round(float(b), 2)] for a, b in zip(fr, np.median(shapes, axis=0))]
# Pluto in-tile shapes per rate
d = json.load(open("plutopassband-on46-20261006T025504Z.json")); byrate = {}
for r in d["runs"]:
    if r.get("psd"): byrate.setdefault(r["rate"], []).append(np.array(shape(np.asarray(r["psd"], float)))[:, 1])
for rate, v in byrate.items():
    fr = [x[0] for x in shape(np.asarray(next(r["psd"] for r in d["runs"] if r["rate"] == rate), float))]
    out["passband"]["Pluto @%.3f MS/s" % (rate / 1e6)] = [[a, round(float(b), 2)] for a, b in zip(fr, np.median(v, axis=0))]
# direct-sampling HF centre level vs tune (noise source on)
for f in ["dspassband-BBG1-on-20261006T015708Z.json", "dspassband-BBG2-on-20261006T015011Z.json"]:
    d = json.load(open(f)); out.setdefault("ds_hf", {})[d["serial"]] = [[r["tune"] / 1e6, round(r["centre_dbfs_bin"], 2)] for r in d["runs"]]
# dongle conversion and floors vs gain
for f in sorted(glob.glob("dongleuhf-*.json")):
    d = json.load(open(f)); ser = f.split("-")[1]; rows = d.get("rows", d)
    out.setdefault("conv", {})[ser] = [[r["line_mhz"], r.get("gain_rb", r.get("gain_nom")), round(r["conv_db"], 2), round(r["floor_dbm_hz"], 1), round(r["peak"], 3)] for r in rows]
for f in sorted(glob.glob("donglefloor-*.json")):
    d = json.load(open(f)); ser = f.split("-")[1]; rows = d.get("rows", d) if isinstance(d, dict) else d
    out.setdefault("floor1hz", {})[ser] = [[r["line_mhz"], r.get("gain_nom", r.get("gain")), round(r["floor_1hz_dbm_hz"], 1)] for r in rows]
d = json.load(open(sorted(glob.glob("plutouhf-conv-*.json"))[-1])); out["conv"]["Pluto"] = [[r["line_mhz"], r["gain"], round(r["conv_db"], 2), round(r["floor_dbm_hz"], 1), round(r["peak"], 3)] for r in d["rows"]]
d = json.load(open(sorted(glob.glob("plutouhf-floor-*.json"))[-1])); out["floor1hz"]["Pluto"] = [[r["line_mhz"], r["gain"], round(r["floor_1hz_dbm_hz"], 1)] for r in d["rows"]]
print(json.dumps(out))
