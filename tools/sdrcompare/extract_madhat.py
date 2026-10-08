import json, glob, os
os.chdir(os.path.expanduser("~/caleb-x310")); out = {}
def L(p): return json.load(open(sorted(glob.glob(p))[-1]))
def first(p): return json.load(open(sorted(glob.glob(p))[0]))
out["wbx_conv"] = [[r["line_mhz"], r["gain"], round(r["conv_db"], 2), round(r["floor_dbm_hz"], 1), round(r["peak"], 3)] for r in json.load(open("x310uhf-wbx-conv-20261006T142903Z.json"))["rows"]]
out["wbx_floor"] = [[r["line_mhz"], r["gain"], round(r["floor_1hz_dbm_hz"], 1)] for r in json.load(open("x310uhf-wbx-floor-20261006T143033Z.json"))["rows"]]
out["lf_conv"] = [[r["line_mhz"], r["gain"], round(r["conv_db"], 2)] for r in json.load(open("x310uhf-lf-conv-20261006T144728Z.json"))["rows"]]
out["lf_floor"] = [[r["line_mhz"], r["gain"], round(r["floor_1hz_dbm_hz"], 1)] for r in json.load(open("x310uhf-lf-floor-20261006T144903Z.json"))["rows"]]
out["basic_7p8"] = [[r["line_mhz"], round(r["conv_db"], 2)] for r in L("x310uhf-basic-conv-20261007T2237*.json")["rows"]]
out["basic_conv"] = [[r["line_mhz"], r["gain"], round(r["conv_db"], 2)] for r in L("x310uhf-basic-conv-20261007T2233*.json")["rows"]]
out["basic_floor"] = [[r["line_mhz"], r["gain"], round(r["floor_1hz_dbm_hz"], 1)] for r in L("x310uhf-basic-floor-*.json")["rows"]]
for k, p in (("wbx_shape", "x310passband-wbx-noise46-g20-2026*.json"), ("lf_shape", "x310passband-lf-noise46-12p5-*.json")):
    d = first(p); out[k] = d["shape"]
out["wbx_noise"] = [[t["centre_hz"] / 1e6, round(sorted(b["dbfs_hz"] for b in t["bands"] if abs(b["frac_nyq"]) <= 0.3)[len([1 for b in t["bands"] if abs(b["frac_nyq"]) <= 0.3]) // 2], 2)] for t in first("x310passband-wbx-noise46-g20-2026*.json")["rows"]]
for k, p in (("rsp_conv", "rspchar-conv-*.json"), ("rsp_floor", "rspchar-floor-*.json"), ("rsp_noise", "rspchar-noise-*.json"), ("rsp_term", "rspchar-term-*.json")):
    d = L(p); out[k] = d["rows"]
for r in out["rsp_noise"]: r.pop("bands", None)
print(json.dumps(out))
