#!/usr/bin/env python3
"""Airband ATIS/AWOS v4: rotation-invariant voice-modulation detection plus a GAIN-STEP origin test (Survey, 2026-10-31).

Written after the 10-31 confirmatory night (`2026-10-31-airband-confirmatory-night-gyy-mdw-not-confirmed.md`).
- That night's in-phase-only statistic (Re q, which measures m^2 - beta^2) read GYY "FM-like".
- A post-hoc Im q showed GYY carries strong voice-correlated modulation whose AM/PM mix rotates through the night.
- Whether the AM->PM conversion is the transmitter's or our front end's is open.
v4 is FROZEN and hashed before its night is read. It reuses v3's per-capture measurement, the dominant cluster (W = 50 Hz,
>= 60 %), (a) >= +15 dB, (b) >= 50 % and (c) member sd < 50 Hz, unchanged. Design per Caleb.

CAPTURE (nightscan --gains): the same 7 airband tunes and ch22 control as 10-29/10-31, PLUS an FM-band load tune ("FM load"
at 98.0 MHz). The gain ALTERNATES by cycle, A = 29.7 dB on even cycles and B = 19.7 dB on odd ones. Both arms therefore span
the whole night, time-matched.

PER CAPTURE, per channel: v3's line / offset / IMAGE fields, plus the COMPLEX coherent statistic zc = sum(q)/sqrt(sum|q|^2/2)
(q = X(k+j)X(k-j)c*^2/|c|^2, j over 300-3000 Hz), and complex nulls zn_J with mismatched sidebands X(k+j)X(k-j-J),
J in (8, 13, 21, 34).

PER CHANNEL (members only):
  S_arm   sd of the null components (Re and Im of every zn_J pooled), per gain arm.
  blocks  1-hour UTC blocks from the run start; a block-arm cell counts if it holds >= MIN_CELL (5) members.
  Z_b     = sum(zc in cell)/sqrt(n_cell)/S_arm, complex.
  D2      = sum over counted cells of |Z_b|^2. Under the null it is chi-square with 2 * n_cells dof. Rotation-invariant within a
          block, incoherent across blocks, so a carrier whose AM/PM mix drifts over the night is not cancelled.
  DETECTED iff chi2.sf(D2, 2 * n_cells) <= P_DET (1e-4; family-wise over 11 channels <= ~1e-3). The same D2 is computed from
          the first null (J = 13) and printed beside it as a check: it must NOT be detected.
  OBSERVED (a voice-modulated carrier) iff (a), (b), dominant, (c), DETECTED, and no IMAGE flag.
  character: half-angle = 0.5 * arg(sum of Z_b), degrees; 0 = pure AM, +-90 = pure PM; beta/m = tan(abs(half-angle)).

STEP-DOWNS: a capture whose APPLIED gain differs from its cycle's request (nightscan's gain_stepped, a clip step-down) is
  EXCLUDED from both arms; the count per arm is printed.

ORIGIN TEST (DETECTED channels only):
  GAIN GATE   the step must be seen IN THE DATA, since librtlsdr's gain readback is a cached echo. The FM-load tune's median
              ADC rms in A must exceed B's by >= 6 dB, and so must the channel's own tune. Otherwise the origin test is VOID.
  W     = sum over blocks having BOTH arms counted of Z_A,b * conj(Z_B,b).   DELTA = 0.5 * arg(W) (A minus B), degrees.
  CI    95 % from 2000 bootstrap resamples of those blocks (fixed seed 1).
  TRANSMITTER-consistent  iff abs(DELTA) < 10 and the CI lies inside (-15, +15).
  RECEIVER-consistent     iff abs(DELTA) >= 10 and the CI excludes 0.
  otherwise UNDETERMINED (also if fewer than 4 paired blocks).
  Physics: receiver AM->PM is a compression effect, so it should SHRINK at the lower gain, moving B's half-angle toward 0 relative
  to A. A transmitter's AM->PM does not care about our gain.
  LOAD COVARIATE (reported, no verdict): the Spearman correlation, within each arm, of each block's half-angle with the block's
  median FM-load rms.

REGISTERED PREDICTIONS:
  GYY  OBSERVED (DETECTED), on a dominant cluster within 300 Hz of -670 Hz raw BBG1 offset. Origin: NO prediction; both
       outcomes are defined above.
  JOT  NOT DETECTED.   ARR  NOT DETECTED.
  MDW, ORD and the rest: no prediction (underpowered at m = 0.3 on 10-31).
  POWER: on 10-31 GYY gave abs(Z) 12.5 over 225 members at g29.7. With about half the captures in each arm, and if g19.7
  costs < ~6 dB of line SNR, D2 for GYY is expected to exceed the threshold by a wide margin. The origin test's angle needs
  abs(Z_arm) of ~6 or more per arm for a ~5 degree se. If B's line drops by more than ~6 dB, expect UNDETERMINED there.
Captures are streamed (ssh cat) into memory, never written on the analysis host.
usage: airbandcarriers4.py RUNDIR [--host H] [--out FILE.jsonl]   |   airbandcarriers4.py --selftest"""
import json, os, subprocess, sys
import numpy as np
from scipy.stats import chi2, spearmanr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from airbandcarriers import CHANNELS, CTRL_HZ, WIN, ANN, LINE_DB, FRAC, SD_HZ, CTRL_DB, CTRL_FRAC, from_u8
from airbandcarriers2 import spectrum

W_HZ, DOM_FRAC = 50.0, 0.60
NULL_J = (8, 13, 21, 34)
P_DET, MIN_CELL, BLOCK_S = 1e-4, 5, 3600.0
GATE_DB, TX_DEG, TX_CI, RX_DEG, MIN_PAIRS, NBOOT = 6.0, 10.0, 15.0, 10.0, 4, 2000
IMG_HZ, IMG_DB = 3500.0, 10.0
FM_LABEL = "FM load"


def _zc(X, k, j, lo):
    c = X[k]; q = X[k + j] * X[k - lo] * np.conj(c) ** 2 / (np.abs(c) ** 2)
    return complex(np.sum(q) / np.sqrt(np.sum(np.abs(q) ** 2) / 2.0))


def measure(f, X, fc, nominal, win=WIN):
    off = nominal - fc
    if abs(off) + ANN[1] > 0.45 * (f[-1] - f[0]): return None
    P = np.abs(X) ** 2; d = f - off
    w = np.abs(d) <= win; ann = (np.abs(d) >= ANN[0]) & (np.abs(d) <= ANN[1]); med = np.median(P[ann])
    k = int(np.flatnonzero(w)[np.argmax(P[w])]); df = f[1] - f[0]
    j = np.arange(int(np.ceil(300 / df)), int(3000 / df) + 1)
    bb = float(f[k]); mi = np.abs(f + bb) <= 20.0
    z = _zc(X, k, j, j); zn = [_zc(X, k, j, j + J) for J in NULL_J]
    return {"line_db": float(10 * np.log10(P[k] / med)), "off_hz": float(f[k] - off), "bb_hz": bb,
            "img_db": float(10 * np.log10(np.max(P[mi]) / med)) if mi.any() else -99.0,
            "zr": z.real, "zi": z.imag, "znr": [v.real for v in zn], "zni": [v.imag for v in zn]}


def _members(rows):
    hit = [r for r in rows if r["line_db"] >= LINE_DB]
    if not hit: return hit, [], None
    offs = np.array([r["off_hz"] for r in hit]); cnt = np.array([np.sum(np.abs(offs - o) <= W_HZ) for o in offs])
    top = offs[cnt == cnt.max()]; centre = float(top[np.argmin(np.abs(top))])
    return hit, [r for r in hit if abs(r["off_hz"] - centre) <= W_HZ], centre


def _cells(mem, S, use_null=False):
    cells = {}
    for r in mem:
        z = complex(r["znr"][1], r["zni"][1]) if use_null else complex(r["zr"], r["zi"])
        cells.setdefault((r["block"], r["arm"]), []).append(z)
    return {k: np.sum(v) / np.sqrt(len(v)) / S[k[1]] for k, v in cells.items() if len(v) >= MIN_CELL}


def judge(rows, rms_tune, rms_fm, fm_by_block=None):
    """rows: per-capture measures with 'arm' ('A'/'B'), 'block' (int) added. rms_tune/rms_fm: {'A': [..], 'B': [..]}
    linear ADC rms of this channel's tune and of the FM-load tune."""
    rows = [r for r in rows if r]
    if not rows: return {"n": 0, "verdict": "NOT IN SPAN"}
    hit, mem, centre = _members(rows); frac = len(hit) / len(rows); nm = len(mem)
    out = {"n": len(rows), "n_line": len(hit), "frac": round(frac, 3), "median_line_db": round(float(np.median([r["line_db"] for r in rows])), 2)}
    if not mem: return dict(out, verdict="NOT OBSERVED", why="no (a) capture")
    dom = nm >= DOM_FRAC * len(hit); sd = float(np.std([r["off_hz"] for r in mem])) if nm > 1 else float("nan")
    S = {}
    for arm in ("A", "B"):
        v = [x for r in mem if r["arm"] == arm for x in (r["znr"] + r["zni"])]
        S[arm] = float(np.std(v, ddof=1)) if len(v) > 2 else float("nan")
    Zb = _cells(mem, S); Zn = _cells(mem, S, use_null=True)
    D2 = float(sum(abs(z) ** 2 for z in Zb.values())); dof = 2 * len(Zb); p = float(chi2.sf(D2, dof)) if dof else 1.0
    D2n = float(sum(abs(z) ** 2 for z in Zn.values())); pn = float(chi2.sf(D2n, 2 * len(Zn))) if Zn else 1.0
    det = dof > 0 and p <= P_DET
    tot = sum(Zb.values()) if Zb else 0j; ha = float(np.degrees(0.5 * np.angle(tot))) if Zb else float("nan")
    arm_ha = {a: float(np.degrees(0.5 * np.angle(sum(z for k, z in Zb.items() if k[1] == a)))) for a in ("A", "B")
              if any(k[1] == a for k in Zb)}
    bb = float(np.median([r["bb_hz"] for r in mem]))
    img = abs(bb) < IMG_HZ or float(np.median([r["img_db"] for r in mem])) >= float(np.median([r["line_db"] for r in mem])) + IMG_DB
    obs = frac >= FRAC and dom and nm > 1 and sd < SD_HZ and det and not img
    db = lambda a: 20 * np.log10(np.median(a)) if len(a) else float("nan")
    gate_fm = db(rms_fm.get("A", [])) - db(rms_fm.get("B", [])); gate_tn = db(rms_tune.get("A", [])) - db(rms_tune.get("B", []))
    origin = {"gate_fm_db": round(gate_fm, 2), "gate_tune_db": round(gate_tn, 2)}
    if det:
        if not (gate_fm >= GATE_DB and gate_tn >= GATE_DB): origin["verdict"] = "VOID (gain step not seen in the data)"
        else:
            bl = sorted({k[0] for k in Zb if (k[0], "A") in Zb and (k[0], "B") in Zb})
            if len(bl) < MIN_PAIRS: origin.update(verdict="UNDETERMINED", why=f"{len(bl)} paired blocks")
            else:
                pr = np.array([Zb[(b, "A")] * np.conj(Zb[(b, "B")]) for b in bl])
                delta = float(np.degrees(0.5 * np.angle(pr.sum())))
                rng = np.random.default_rng(1); bs = []
                for _ in range(NBOOT):
                    s = pr[rng.integers(0, len(pr), len(pr))]; bs.append(np.degrees(0.5 * np.angle(s.sum())))
                lo, hi = (float(v) for v in np.percentile(bs, [2.5, 97.5]))
                if abs(delta) < TX_DEG and -TX_CI < lo and hi < TX_CI: v = "TRANSMITTER-consistent"
                elif abs(delta) >= RX_DEG and (lo > 0 or hi < 0): v = "RECEIVER-consistent"
                else: v = "UNDETERMINED"
                origin.update(verdict=v, delta_deg=round(delta, 1), ci95_deg=[round(lo, 1), round(hi, 1)], paired_blocks=len(bl))
        if fm_by_block:
            for a in ("A", "B"):
                ks = sorted(b for (b, arm) in Zb if arm == a and (b, a) in fm_by_block)
                if len(ks) >= 4:
                    rho = spearmanr([np.degrees(0.5 * np.angle(Zb[(b, a)])) for b in ks], [fm_by_block[(b, a)] for b in ks])
                    origin[f"load_spearman_{a}"] = round(float(rho.statistic), 2)
    r2 = lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(v, 2)
    return dict(out, cluster_hz=round(centre, 1), n_members=nm, dominant=bool(dom), member_sd_hz=r2(sd),
                null_sd={a: r2(v) for a, v in S.items()}, cells=len(Zb), D2=round(D2, 1), p_det=float(f"{p:.3g}"),
                null_D2=round(D2n, 1), null_p=float(f"{pn:.3g}"), detected=bool(det), half_angle_deg=r2(ha),
                half_angle_by_arm={a: round(v, 1) for a, v in arm_ha.items()}, image_flag=bool(img), bb_hz=round(bb, 1),
                origin=origin, verdict="OBSERVED" if obs else "NOT OBSERVED")


def fetch(host, path):
    if host is None: return np.fromfile(path, np.uint8)
    return np.frombuffer(subprocess.run(["ssh", host, f"cat {path}"], capture_output=True, check=True).stdout, np.uint8)


def run(d, host=None, outp=None):
    txt = (subprocess.run(["ssh", host, f"cat {d}/scan.jsonl"], capture_output=True, text=True, check=True).stdout
           if host else open(os.path.join(d, "scan.jsonl")).read())
    recs = [json.loads(l) for l in txt.splitlines()]
    meta = next(r for r in recs if r.get("kind") == "meta"); gc = meta.get("gain_cycle")
    assert gc and len(gc) == 2 and gc[0] > gc[1], f"v4 needs a two-arm --gains run, A high then B low: {gc}"
    t0 = meta["t"]; caps = [r for r in recs if r.get("kind") == "cap" and r.get("raw")]
    arm = lambda r: "A" if r["cyc"] % 2 == 0 else "B"; blk = lambda r: int((r["t"] - t0) // BLOCK_S)
    for r in caps: assert r.get("gain_req_cycle") == gc[r["cyc"] % 2], ("arm/gain mismatch", r["cyc"], r.get("gain_req_cycle"))
    stepped = {"A": sum(1 for r in caps if r.get("gain_stepped") and arm(r) == "A"), "B": sum(1 for r in caps if r.get("gain_stepped") and arm(r) == "B")}
    caps = [r for r in caps if not r.get("gain_stepped")]
    rms_fm = {"A": [], "B": []}; fm_blk = {}; rms_tune = {}; per = {k: [] for k in CHANNELS}; ctrl = []
    fo = open(outp, "w") if outp else None
    for r in caps:
        a = arm(r); b = blk(r)
        if r["label"] == FM_LABEL:
            rms_fm[a].append(r["rms"]); fm_blk.setdefault((b, a), []).append(r["rms"]); continue
        rms_tune.setdefault(r["fc_hz"], {"A": [], "B": []})[a].append(r["rms"])
        x = from_u8(fetch(host, os.path.join(d, r["raw"]))); f, X = spectrum(x, r["rate_hz"]); fc = r["fc_hz"]
        if abs(CTRL_HZ - fc) < 1.0e6:
            m = measure(f, X, fc, CTRL_HZ, win=5000.0); ctrl.append(m["line_db"] if m else -99.0); continue
        for k, nom in CHANNELS.items():
            m = measure(f, X, fc, nom)
            if m:
                m.update(cyc=r["cyc"], arm=a, block=b, fc_hz=fc); per[k].append(m)
                if fo: fo.write(json.dumps(dict(m, ch=k)) + "\n")
    fmb = {k: float(20 * np.log10(np.median(v))) for k, v in fm_blk.items()}
    res = {}
    for k, rows in per.items():
        fcs = {r["fc_hz"] for r in rows}
        rt = {"A": [x for fc in fcs for x in rms_tune[fc]["A"]], "B": [x for fc in fcs for x in rms_tune[fc]["B"]]}
        res[k] = judge(rows, rt, rms_fm, fmb)
    cf = float(np.mean(np.array(ctrl) >= CTRL_DB)) if ctrl else 0.0
    print(json.dumps({"run": d, "gain_cycle": gc, "raw_captures_used": len(caps), "excluded_stepped_down": stepped,
                      "fm_load_rms_dbfs": {a: round(float(20 * np.log10(np.median(v))), 2) for a, v in rms_fm.items() if v},
                      "control": {"n": len(ctrl), "frac_alive": round(cf, 3), "median_db": round(float(np.median(ctrl)), 1) if ctrl else None, "VOID": cf < CTRL_FRAC},
                      "channels": res}, indent=1))


def selftest(nc=48, n=1 << 20):
    fs = 2.048e6; rng = np.random.default_rng(41); t = np.arange(n) / fs; fc = 124.5e6; nom = 124.8e6
    fr = np.fft.rfftfreq(n, 1 / fs); band = (fr > 300) & (fr < 3000); h = np.hanning(n)
    amp = lambda L: np.sqrt(10 ** (L / 10) * np.sum(h ** 2)) / np.sum(h)
    def voice():
        v = np.fft.irfft(np.where(band, rng.normal(size=fr.size) + 1j * rng.normal(size=fr.size), 0), n); return v / np.std(v)
    def carrier(L, m, beta_deg, off=-700.0):   # A*(1 + (m + j*beta)*v): voice-correlated AM+PM; half-angle = atan(beta/m)
        beta = m * np.tan(np.radians(beta_deg)); v = voice()
        return (amp(L) * (1 + (m + 1j * beta) * v) * np.exp(2j * np.pi * (nom - fc + off + rng.uniform(0, 1)) * t)).astype(np.complex64)
    def night(gen, gate=True):
        rows = []
        for i in range(nc):
            a = "A" if i % 2 == 0 else "B"; x = (rng.normal(size=n) + 1j * rng.normal(size=n)).astype(np.complex64) + (gen(a, i // 12) if gen.__code__.co_argcount == 2 else gen(a))
            f, X = spectrum(x, fs); m = measure(f, X, fc, nom)
            if m: m.update(arm=a, block=i // 12); rows.append(m)      # 12 per block -> 6 per arm >= MIN_CELL
        g = 10 ** (10 / 20) if gate else 1.0                 # a 10 dB step seen in the data, or none
        rt = {"A": [0.02 * g] * (nc // 2), "B": [0.02] * (nc // 2)}
        return judge(rows, rt, {"A": [0.05 * g] * (nc // 2), "B": [0.05] * (nc // 2)})
    res = {
        "TX: same angle both arms": night(lambda a: carrier(36, 0.3, 50.0)),
        "RX: B 30 deg nearer AM": night(lambda a: carrier(36, 0.3, 50.0 if a == "A" else 20.0)),
        "gain not seen": night(lambda a: carrier(36, 0.3, 50.0), gate=False),
        # GYY 10-31: the AM/PM mix ROTATES through the night (half-angle 5 -> 67 deg); same in both arms. This is the case v4 exists for
        "rotating mix (GYY-like)": night(lambda a, b: carrier(34, 0.3, (5.0, 45.0, 57.0, 67.0)[b])),
        "CW 36": night(lambda a: (amp(36) * np.exp(2j * np.pi * (nom - fc - 700 + rng.uniform(0, 1)) * t)).astype(np.complex64)),
        "noise": night(lambda a: 0),
    }
    for k, v in res.items():
        print(f"  {k:26s} line {v['median_line_db']:5.1f} cells {v.get('cells')} D2 {v.get('D2')} p {v.get('p_det')} null_p {v.get('null_p')} "
              f"half {v.get('half_angle_by_arm')} origin {v.get('origin', {}).get('verdict')} {v.get('origin', {}).get('delta_deg')} {v.get('origin', {}).get('ci95_deg')} -> {v['verdict']}")
    t_ = res["TX: same angle both arms"]
    assert t_["verdict"] == "OBSERVED" and t_["detected"] and t_["null_p"] > 1e-3, t_
    assert all(abs(v - 50.0) < 15 for v in t_["half_angle_by_arm"].values()), t_["half_angle_by_arm"]
    assert t_["origin"]["verdict"] == "TRANSMITTER-consistent", t_["origin"]
    r_ = res["RX: B 30 deg nearer AM"]; assert r_["detected"] and r_["origin"]["verdict"] == "RECEIVER-consistent" and r_["origin"]["delta_deg"] > 10, r_["origin"]
    assert res["gain not seen"]["origin"]["verdict"].startswith("VOID"), res["gain not seen"]["origin"]
    assert not res["CW 36"]["detected"] and res["CW 36"]["verdict"] == "NOT OBSERVED", res["CW 36"]
    assert res["noise"]["verdict"] == "NOT OBSERVED", res["noise"]
    g_ = res["rotating mix (GYY-like)"]; assert g_["verdict"] == "OBSERVED" and g_["origin"]["verdict"] == "TRANSMITTER-consistent", g_
    print("selftest OK -- voice AM+PM detected at any mix, including one ROTATING through the night; same angle both arms -> TRANSMITTER-consistent; a 30 deg arm shift -> "
          "RECEIVER-consistent; no gain step in the data -> VOID; CW not detected; noise not observed")


if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest()
    else:
        a = sys.argv[1:]; host = a[a.index("--host") + 1] if "--host" in a else None
        outp = a[a.index("--out") + 1] if "--out" in a else None; run(a[0], host, outp)
