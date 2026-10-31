#!/usr/bin/env python3
"""Airband ATIS/AWOS v3: the CONFIRMATORY night for GYY and MDW (Survey, 2026-10-31; Bob freed the dipole + BBG1).

Frozen, hashed and sent to the lead and Caleb BEFORE any airband channel of the 2026-10-31 night was read. Capture started
02:46Z under the same plan as 10-29 (8 tunes, g29.7, 2^22 at 2.048 MS/s, period 120 s); before the freeze only the operating
point (ADC peak, clip) and the ch22 control were looked at. Design per Caleb's review of v2 and his pre-freeze critique.

Per raw capture, per assigned channel in span (v1/v2 constants: WIN, ANN, LINE_DB = +15, FRAC = 0.5, SD_HZ = 50):
  line, offset      the peak within +-WIN of nominal, dB over the annulus median (as v2);
  z_cap             v2's coherent AM statistic, q(j) = X(k+j) X(k-j) c*^2/|c|^2, j over 300-3000 Hz;
  z_null            the SAME statistic with MISMATCHED sidebands, X(k+j) X(k-j-J), J in NULL_J (>= 4 bins: the Hann
                    window's bin correlation is -2/3 at 1 bin, 1/6 at 2, ~0 beyond). It keeps the carrier, the noise, the
                    window correlation and any second line and destroys only AM's upper/lower coherence, so its spread is
                    the scale Z needs, measured on THIS night (v2's Z was not in sigma units: sd 1.44-1.61 under CW).
Per channel over the night:
  (a)  capture has line >= +15 dB;   (b) (a) in >= 50 % of the channel's captures;
  DOMINANT CLUSTER  centre = the (a) offset with the most (a) offsets within +-W_HZ of it (ties -> nearer 0);
                    members = (a) captures within +-W_HZ of the centre; dominant iff members >= 60 % of (a) captures.
                    W_HZ = 50 was set from the 10-29 night (training data, already seen): GYY's line drifts (member sd
                    13 Hz), so +-25 Hz held only 52 % of its captures and +-50 Hz 73 %; MDW 81 / 82 %.
  (c)  member offset sd < 50 Hz;
  Z    = sum(z_cap over members)/sqrt(n_m);  S = sd of z_null pooled over members and NULL_J;  Z3 = Z / S;
  (d)  AM iff Z3 >= +4;  FM-like iff Z3 <= -4;
       NOT-AM (at m >= 0.3) iff Z3 <= E - 4, E = expected Z3 for AM at m = 0.3 at the members' median line level,
         E = MU_REF * 10^((L - L_REF)/10) * sqrt(n_m) / S   (MU_REF per capture at L_REF, simulated at this geometry);
       otherwise UNDETERMINED, and E is printed beside it.
  IMAGE flag        the RTL's IQ imbalance mirrors about DC: flag if abs(baseband offset) < 3.5 kHz, or if the spectrum at
                    the mirror (-baseband offset, +-20 Hz) is >= the line itself + 10 dB (the line may be an image).
  OBSERVED          iff (a), (b), dominant, (c), AM, and not IMAGE.
  Night VOID unless the ch22 control (518.309 MHz) shows >= +20 dB in >= 95 % of cycles.
Family-wise: Z3 >= 4 is ~3e-5 one-sided per channel if Gaussian; over 11 channels < 0.1 %.

REGISTERED PREDICTIONS (falsifiable by this night):
  GYY, MDW: OBSERVED (AM on a dominant cluster). Their 10-29 clusters sat at -720 / -230 Hz raw BBG1 offset; a dominant
            cluster more than 300 Hz from that is reported as a DIFFERENT line, and the prediction as failed.
            Power at m = 0.3 (from MU_REF): GYY ~32 dB with ~200 members gives E ~ 12; MDW ~27 dB with ~240 gives E ~ 4,
            so MDW is MARGINAL at m = 0.3 and passes only if its modulation is deeper (10-29 suggested it is).
  JOT, ARR: NOT-AM.   ORD: UNDETERMINED unless its line is above the floor (E >= 8).
Raw is STREAMED (ssh cat per capture into memory); nothing raw is written locally. Per-capture reductions go to --out.
usage: airbandcarriers3.py RUNDIR [--host H] [--out FILE.jsonl]   |   airbandcarriers3.py --selftest"""
import json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from airbandcarriers import CHANNELS, CTRL_HZ, WIN, ANN, LINE_DB, FRAC, SD_HZ, CTRL_DB, CTRL_FRAC, from_u8
from airbandcarriers2 import spectrum

Z3_AM = 4.0
W_HZ, DOM_FRAC = 50.0, 0.60
NULL_J = (8, 13, 21, 34)                  # mismatch offsets, bins
MU_REF, L_REF = 0.57, 28.2                # mean z_cap per capture, AM m=0.3, at measured line L_REF dB (2^22 @ 2.048 MS/s,
                                          # random sub-bin offset, n = 210, se 0.09; Survey 2026-10-31)
IMG_HZ, IMG_DB = 3500.0, 10.0


def _z(X, k, j, lo):
    c = X[k]; q = X[k + j] * X[k - lo] * np.conj(c) ** 2 / (np.abs(c) ** 2)
    return float(np.sum(q.real) / np.sqrt(np.sum(np.abs(q) ** 2) / 2.0))


def measure(f, X, fc, nominal, win=WIN):
    off = nominal - fc
    if abs(off) + ANN[1] > 0.45 * (f[-1] - f[0]): return None
    P = np.abs(X) ** 2; d = f - off
    w = np.abs(d) <= win; ann = (np.abs(d) >= ANN[0]) & (np.abs(d) <= ANN[1]); med = np.median(P[ann])
    k = int(np.flatnonzero(w)[np.argmax(P[w])]); df = f[1] - f[0]
    j = np.arange(int(np.ceil(300 / df)), int(3000 / df) + 1)
    line = float(10 * np.log10(P[k] / med)); bb = float(f[k])
    mi = np.abs(f + bb) <= 20.0
    img = float(10 * np.log10(np.max(P[mi]) / med)) if mi.any() else -99.0
    return {"line_db": line, "off_hz": float(f[k] - off), "bb_hz": bb, "img_db": img,
            "z_cap": _z(X, k, j, j), "z_null": [_z(X, k, j, j + J) for J in NULL_J]}


def judge(rows):
    rows = [r for r in rows if r]
    if not rows: return {"n": 0, "verdict": "NOT IN SPAN"}
    hit = [r for r in rows if r["line_db"] >= LINE_DB]; frac = len(hit) / len(rows)
    out = {"n": len(rows), "n_line": len(hit), "frac": round(frac, 3),
           "median_line_db": round(float(np.median([r["line_db"] for r in rows])), 2)}
    if not hit: return dict(out, verdict="NOT OBSERVED", why="no (a) capture")
    offs = np.array([r["off_hz"] for r in hit]); cnt = np.array([np.sum(np.abs(offs - o) <= W_HZ) for o in offs])
    top = offs[cnt == cnt.max()]; centre = float(top[np.argmin(np.abs(top))])
    mem = [r for r in hit if abs(r["off_hz"] - centre) <= W_HZ]; nm = len(mem); dom = nm >= DOM_FRAC * len(hit)
    sd = float(np.std([r["off_hz"] for r in mem])) if nm > 1 else float("nan")
    zn = np.array([z for r in mem for z in r["z_null"]]); S = float(np.std(zn, ddof=1)) if zn.size > 2 else float("nan")
    Z = float(np.sum([r["z_cap"] for r in mem]) / np.sqrt(nm)) if nm else float("nan"); Z3 = Z / S if S > 0 else float("nan")
    L = float(np.median([r["line_db"] for r in mem])) if nm else float("nan")
    E = MU_REF * 10 ** ((L - L_REF) / 10) * np.sqrt(nm) / S if S > 0 else float("nan")
    if Z3 >= Z3_AM: mod = "AM"
    elif Z3 <= -Z3_AM: mod = "FM-like"
    elif Z3 <= E - Z3_AM: mod = "NOT-AM"
    else: mod = "UNDETERMINED"
    bb = float(np.median([r["bb_hz"] for r in mem])) if nm else 0.0
    img = bool(nm) and (abs(bb) < IMG_HZ or float(np.median([r["img_db"] for r in mem])) >= L + IMG_DB)
    obs = frac >= FRAC and dom and nm > 1 and sd < SD_HZ and mod == "AM" and not img
    r2 = lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(v, 2)
    return dict(out, cluster_hz=round(centre, 1), n_members=nm, dominant=bool(dom), member_sd_hz=r2(sd), member_line_db=r2(L),
                null_sd=r2(S), null_mean=r2(float(np.mean(zn)) if zn.size else float("nan")), z_raw=r2(Z), z3=r2(Z3),
                expected_z3_am03=r2(float(E)), modulation=mod, image_flag=img, bb_hz=round(bb, 1),
                verdict="OBSERVED" if obs else "NOT OBSERVED")


def fetch(host, path):
    if host is None: return np.fromfile(path, np.uint8)
    p = subprocess.run(["ssh", host, f"cat {path}"], capture_output=True, check=True); return np.frombuffer(p.stdout, np.uint8)


def run(d, host=None, outp=None):
    meta = (subprocess.run(["ssh", host, f"cat {d}/scan.jsonl"], capture_output=True, text=True, check=True).stdout
            if host else open(os.path.join(d, "scan.jsonl")).read())
    caps = [r for r in (json.loads(l) for l in meta.splitlines()) if r.get("kind") == "cap" and r.get("raw")]
    per = {k: [] for k in CHANNELS}; ctrl = []; fo = open(outp, "w") if outp else None
    for r in caps:
        x = from_u8(fetch(host, os.path.join(d, r["raw"]))); f, X = spectrum(x, r["rate_hz"]); fc = r["fc_hz"]
        if abs(CTRL_HZ - fc) < 1.0e6:
            m = measure(f, X, fc, CTRL_HZ, win=5000.0); ctrl.append(m["line_db"] if m else -99.0)
            if fo: fo.write(json.dumps({"cyc": r["cyc"], "ch": "CTRL", "line_db": ctrl[-1]}) + "\n")
            continue
        for k, nom in CHANNELS.items():
            m = measure(f, X, fc, nom)
            if m:
                per[k].append(dict(m, cyc=r["cyc"]))
                if fo: fo.write(json.dumps(dict(m, cyc=r["cyc"], ch=k)) + "\n")
    cf = float(np.mean(np.array(ctrl) >= CTRL_DB)) if ctrl else 0.0
    print(json.dumps({"run": d, "raw_captures": len(caps),
                      "control": {"n": len(ctrl), "frac_alive": round(cf, 3), "median_db": round(float(np.median(ctrl)), 1) if ctrl else None, "VOID": cf < CTRL_FRAC},
                      "channels": {k: judge(v) for k, v in per.items()}}, indent=1))


def selftest(nc=40):
    fs, n = 2.048e6, 1 << 22; rng = np.random.default_rng(31); t = np.arange(n) / fs; fc = 124.5e6; nom = 124.8e6
    fr = np.fft.rfftfreq(n, 1 / fs); band = (fr > 300) & (fr < 3000); h = np.hanning(n)
    amp = lambda L: np.sqrt(10 ** (L / 10) * np.sum(h ** 2)) / np.sum(h)
    def voice():
        v = np.fft.irfft(np.where(band, rng.normal(size=fr.size) + 1j * rng.normal(size=fr.size), 0), n); return v / np.std(v)
    def tone(L, off, env=1.0, ph=0.0):
        return (amp(L) * env * np.exp(1j * (2 * np.pi * (nom - fc + off) * t + ph))).astype(np.complex64)
    am = lambda L, off=-700.0: tone(L, off + rng.uniform(0, 1), 1 + 0.3 * voice())
    cw = lambda L, off=-700.0: tone(L, off + rng.uniform(0, 1))
    fm = lambda L, off=-700.0: tone(L, off + rng.uniform(0, 1), 1.0, 0.3 * voice())
    def night(gen):
        rows = []
        for i in range(nc):
            x = (rng.normal(size=n) + 1j * rng.normal(size=n)).astype(np.complex64) + gen(i)
            f, X = spectrum(x, fs); rows.append(measure(f, X, fc, nom))
        return judge(rows)
    res = {
        # the COMPLIANT case: an AM carrier on a dominant cluster, a stronger CW line stealing the peak in 25 % of captures
        "AM 36 + rival": night(lambda i: am(36) + (cw(40, 400.0) if i % 4 == 0 else 0)),
        "AM 33 + steady rival 430 Hz": night(lambda i: am(33, -230.0) + cw(29, 200.0)),
        "CW 36": night(lambda i: cw(36)),
        "AM 22 (below floor)": night(lambda i: am(22)),
        "FM 36": night(lambda i: fm(36)),
        "two lines 50/50": night(lambda i: am(36) if i % 2 else am(36, 400.0)),
        "noise": night(lambda i: 0),
    }
    for k, v in res.items():
        print(f"  {k:20s} line {v['median_line_db']:6.1f}  members {v.get('n_members')}  S {v.get('null_sd')}  z3 {v.get('z3')}"
              f"  E {v.get('expected_z3_am03')}  {v.get('modulation', '-'):12s} {v['verdict']}")
    a = res["AM 36 + rival"]
    assert a["verdict"] == "OBSERVED" and a["modulation"] == "AM" and abs(a["cluster_hz"] + 700) <= 2 and a["n_members"] >= 0.7 * nc, a
    assert 1.0 < a["null_sd"] < 2.2, a                                   # the null carries the window correlation (sd > 1)
    r = res["AM 33 + steady rival 430 Hz"]; assert r["modulation"] == "AM" and abs(r["cluster_hz"] + 230) <= 2 and r["dominant"], r
    c = res["CW 36"]; assert c["modulation"] == "NOT-AM" and c["verdict"] == "NOT OBSERVED", c
    assert res["AM 22 (below floor)"]["modulation"] == "UNDETERMINED", res["AM 22 (below floor)"]
    m = res["FM 36"]; assert m["modulation"] in ("FM-like", "NOT-AM") and m["verdict"] == "NOT OBSERVED", m
    assert res["two lines 50/50"]["dominant"] is False and res["two lines 50/50"]["verdict"] == "NOT OBSERVED", res["two lines 50/50"]
    assert res["noise"]["verdict"] == "NOT OBSERVED", res["noise"]
    E = a["expected_z3_am03"]; assert 0.4 * E < a["z3"] < 2.5 * E, (a["z3"], E)   # MU_REF consistent with this AM case
    print("selftest OK -- AM-with-rival observed on its dominant cluster; CW not-AM; weak AM undetermined; FM not observed; "
          "no dominant cluster when two lines split; noise not observed; MU_REF consistent")


if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest()
    else:
        a = sys.argv[1:]; host = a[a.index("--host") + 1] if "--host" in a else None
        outp = a[a.index("--out") + 1] if "--out" in a else None; run(a[0], host, outp)
