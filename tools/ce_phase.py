"""Same BBG2 epochs, two estimators on identical samples: bbgad comb_epoch (line FREQUENCIES, first 2^21 samples) vs
contobs_tie.tie_epoch (line PHASE advance across chunks, eps_tie).  Read-only.  Caleb 2026-10-29."""
import bisect, glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.expanduser("~/bbg/prod/src/bbg")); sys.path.insert(0, os.path.expanduser("~/bbg/prod/tools")); sys.path.insert(0, os.path.expanduser("~/contobs/v7"))
import bbgad_pn511 as B, contobs_tie as T
seg = os.path.expanduser("~/contobs/standing/MadHat-BBG2-ch33-20261023T150434Z")
nt = {}
for l in open(seg + "/chunks.jsonl"):
    q = json.loads(l); nt[q["n0"]] = q["t"]
ks = sorted(nt); CH = 1048576
files = sorted(glob.glob(seg + "/epochs/*.u8"), key=lambda f: int(os.path.basename(f)[:-3]))
groups = []; cur = []
for f in files:
    n0 = int(os.path.basename(f)[:-3])
    if cur and n0 != cur[-1][0] + CH: groups.append(cur); cur = []
    cur.append((n0, f))
if cur: groups.append(cur)
out = []
for g in groups:
    x = np.concatenate([B.u8(f) for _, f in g[:8]]).astype(np.complex64)
    _, e_f, nl = B.comb_epoch(x[:2 * CH], 2048000.0, 30.048e6)
    rows = {}
    for k0 in (0, 4):
        if len(g) >= k0 + 4:
            row, _ = T.tie_epoch(x[k0 * CH:(k0 + 4) * CH], g[k0][0], 2048000.0, CH, 30.048e6, -e_f, 1)
            rows[k0] = row.get("eps_tie_ppm")
    i = bisect.bisect_right(ks, g[0][0]) - 1
    out.append({"t": nt[ks[i]], "eps_freq_ppb": e_f * 1e9, "eps_tie0_ppb": None if rows.get(0) is None else rows[0] * 1e3, "eps_tie4_ppb": None if rows.get(4) is None else rows[4] * 1e3, "nch": len(g)})
print(json.dumps(out))
