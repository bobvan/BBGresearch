"""comb_epoch slope under estimator variants, on BBG2 contobs epochs and NANO1 kept ep0 (read-only; Caleb 2026-10-29).
Variants: search +-400 / +-40 Hz, unweighted / SNR-weighted slope.  Uses the deployed comb_lines logic re-implemented
with a search parameter and weights; the deployed function is also run unchanged as a check."""
import bisect, glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.expanduser("~/bbg/prod/src/bbg")); sys.path.insert(0, os.path.expanduser("~/bbg/prod/tools"))
import bbgad_pn511 as B
F0 = B.F0; FS = 2048000.0; FC = 30.048e6
def lines_centred(x, search, eps0):
    """comb_lines, but each window centred on the line's PREDICTED baseband position for a prior eps0 (two-pass), so a
    narrow search does not miss lines displaced by the receiver's own scale (fc*eps, ~-95 Hz on BBG2)."""
    nfft = min(1 << 21, 1 << int(np.floor(np.log2(x.size))))
    X = np.fft.fft(x[:nfft] * np.hanning(nfft)); P = np.abs(X) ** 2; L = np.log(P + 1e-30); b = FS / nfft; out = []
    for n in range(int(np.ceil((FC - 0.4 * FS) / F0)), int((FC + 0.4 * FS) / F0) + 1):
        if n % 2 == 0: continue
        i0 = int(round((n * F0 * (1 + eps0) - FC) / b)); k = int(search / b); win = np.arange(i0 - k, i0 + k + 1) % nfft
        j = int(np.argmax(P[win])); a, bb, c = L[win[max(j - 1, 0)]], L[win[j]], L[win[min(j + 1, len(win) - 1)]]
        den = a - 2 * bb + c; d = 0.5 * (a - c) / den if den != 0 else 0.0; idx = win[j]
        snr = 10 * np.log10(P[idx] / np.median(P[win])) if False else 10 * np.log10(P[idx] / np.median(P[np.arange(i0 - int(400 / b), i0 + int(400 / b) + 1) % nfft]))
        if snr < 15.0: continue
        out.append((n, ((idx if idx < nfft / 2 else idx - nfft) + d) * b, 0.0, snr))
    return out
def slope(x, search, weighted, eps0=None):
    ls = B.comb_lines(x, FS, FC, search=search) if eps0 is None else lines_centred(x, search, eps0)
    if len(ls) < 8: return None, len(ls)
    n = np.array([l[0] for l in ls]); fo = np.array([l[1] for l in ls]); w = np.array([10 ** (l[3] / 20) for l in ls])
    A = np.vstack([n * F0, np.ones_like(n)]).T; y = fo + FC
    W = np.sqrt(w) if weighted else np.ones_like(w)
    co = np.linalg.lstsq(A * W[:, None], y * W, rcond=None)[0]
    return (co[0] - 1) * 1e9, len(ls)
def run(x):
    r = {}
    _, e, nl = B.comb_epoch(x, FS, FC); r["dep"] = None if e is None else e * 1e9; r["nl"] = nl
    r["s400w"] = slope(x, 400.0, True)[0]
    if e is not None:
        r["c40u"] = slope(x, 40.0, False, e)[0]; r["c40w"] = slope(x, 40.0, True, e)[0]; r["c10w"] = slope(x, 10.0, True, e)[0]
    return r
out = {"bbg2": [], "nano1": []}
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
for g in groups:
    x = np.concatenate([B.u8(f) for _, f in g[:2]])          # comb_lines uses only the first 2^21 samples anyway
    i = bisect.bisect_right(ks, g[0][0]) - 1
    out["bbg2"].append({"t": nt[ks[i]] if i >= 0 else None, **run(x)})
for f in sorted(glob.glob("/var/lib/bbgld/spool/2026102[5-8]/*_rtl-NANO1_ep0.iq")):
    try: m = json.load(open(f[:-3] + ".json")); x = B.u8(f)
    except (FileNotFoundError, ValueError): continue                # bbgld's spool eviction can remove a file mid-run
    out["nano1"].append({"t": m.get("t_sample0"), "adj": m.get("adj_ppb"), **run(x)})
print(json.dumps(out))
