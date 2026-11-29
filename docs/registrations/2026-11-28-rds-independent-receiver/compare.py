#!/usr/bin/env python3
"""Radio (TEF6686 on clkPoc3) against our chain (BBG1 at TimeHat, rdsct.py), per REGISTRATION 5bd9bc8e. e = arrival - named minute."""
import json, glob, calendar, numpy as np
ST = ["90.1", "91.5", "94.3", "101.1", "101.9", "104.3", "104.7"]
def clusters(v):
    v = sorted(v); out = []
    for x in v:
        if out and x - out[-1][-1] < 3: out[-1].append(x)
        else: out.append([x])
    return out
R = {}; Rf = {}; yld = {}
for s in ST:
    e = []; fld = set(); n = 0
    for f in sorted(glob.glob(f"radio/xdr_{s}_20261129T*.tsv")):
        for ln in open(f):
            p = ln.rstrip("\n").split("\t")
            if len(p) < 3 or not p[2].startswith("R") or len(p[2]) < 15: continue
            n += 1; r = p[2]
            try: B, C, D = int(r[1:5], 16), int(r[5:9], 16), int(r[9:13], 16)
            except ValueError: continue
            if (B >> 11) != 0b01000 or r[13:15] != "00": continue
            mjd = ((B & 3) << 15) | (C >> 1); h = ((C & 1) << 4) | (D >> 12); m = (D >> 6) & 63; off = (-1 if D & 32 else 1) * (D & 31) * 0.5
            utc = (mjd - 40587) * 86400 + h * 3600 + m * 60; e.append(float(p[0]) - utc); fld.add(off)
    R[s] = e; Rf[s] = fld; yld[s] = n
O = {}; Of = {}
for f in sorted(glob.glob("ours/*.out.json")):
    d = json.load(open(f))
    for s, v in d["stations"].items():
        for c in v.get("ct", []): O.setdefault(s, []).append(c["error_s"]); Of.setdefault(s, set()).add(c["local_offset_h"])
ref_r = np.median(clusters(R["90.1"])[0]); ref_o = np.median(clusters(O["90.1"])[0])
print("reference 90.1: radio e %.3f s (n=%d), ours e %.3f s (n=%d); radio - ours = %.3f s (the radio's and clkPoc3's own delay, not a result)" % (ref_r, len(R["90.1"]), ref_o, len(O["90.1"]), ref_r - ref_o))
for s in ST:
    cr = clusters(R.get(s, [])); co = clusters(O.get(s, []))
    if len(R.get(s, [])) < 3: print(f"{s}: radio delivered {len(R.get(s, []))} clock groups ({yld[s]} groups in all): NOT COMPARED; ours: " + ", ".join("%.2f s (n=%d)" % (np.median(c), len(c)) for c in co)); continue
    print(f"{s}: offset field radio {sorted(Rf[s])} ours {sorted(Of.get(s, []))} {'EQUAL' if Rf[s] == Of.get(s) else 'DIFFER'}")
    print("    radio copies: " + ", ".join("%.3f s (n=%d, spread %.0f ms)" % (np.median(c), len(c), 1e3 * (max(c) - min(c))) for c in cr) + " | ours: " + ", ".join("%.3f s (n=%d, spread %.0f ms)" % (np.median(c), len(c), 1e3 * (max(c) - min(c))) for c in co))
    if s != "90.1" and co:
        Dr = np.median(cr[0]) - ref_r; Do = np.median(co[0]) - ref_o; print("    D_radio %+.3f s  D_ours %+.3f s  difference %+.3f s -> %s (limit 0.15 s); whole minutes: radio %d ours %d" % (Dr, Do, Dr - Do, "PASS" if abs(Dr - Do) <= 0.15 else "FAIL", round(np.median(cr[0]) / 60), round(np.median(co[0]) / 60)))
