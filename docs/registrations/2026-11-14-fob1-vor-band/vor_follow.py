#!/usr/bin/env python3
"""Follow FoB1 VOR-band pieces in NewHat's RAM (/dev/shm/vor_fob1), reduce each on gt, keep the first piece's raw as the sample,
and delete each reduced piece from the host (literal, pattern-checked paths; after the result is written and flushed).
Reduction per piece (REGISTRATION.md is the rule; this file implements it and nothing more):
  1. a 1 Hz power spectrum averaged over the piece; the strongest line within +-2.5 kHz of every 50 kHz VOR channel in the capture;
  2. every channel whose line is >= 15 dB over the spectrum's median is a CANDIDATE; for each, the carrier and its +-9960 Hz
     subcarriers are mixed to DC and reduced to 4 kS/s with x310track.Reducer, then scored with x310track_score's level, phase
     and VOR checks (30 Hz AM, subcarrier excess, identifier by folding) -- the functions frozen on 2026-11-13;
  3. equal-spacing ladders among all lines >= 15 dB are reported (a comb from the host would show as one).
Transfer is rsync --bwlimit=2000 (the NewHat rule).
usage: vor_follow.py HOST LABEL STATE_DIR --until 2026-11-14T16:10:00Z [--delete]   |   vor_follow.py --reduce FILE.u8 FC FS   |   --selftest"""
import sys, os, re, json, time, calendar, subprocess
import numpy as np
T = "/home/bob/git/BBGresearch-survey/tools/"
def _load(name, strip_main=False):
    src = open(T + name + ".py").read().replace('if "-h" in sys.argv or "--help" in sys.argv or len(sys.argv) < 2: print(__doc__); sys.exit(0)', "")
    if strip_main: src = src.split('if __name__ == "__main__":')[0]
    g = {"__name__": name, "__file__": T + name + ".py"}; exec(compile(src, name, "exec"), g); return g
XT, SC = _load("x310track", True), _load("x310track_score", True)
FS_OUT = 4000.0                       # reduced rate: 2,048,000 / 512, the SAME 4 kS/s as the X310 tracks, so the carrier's alias in a subcarrier track (1960 Hz) stays outside the 800-1800 Hz reference band (at 4096 S/s it fell inside it)
HOSTDIR = "/dev/shm/vor_fob1"; PIECE_RE = re.compile(r"^[A-Za-z0-9]+_vor_[0-9]{8}T[0-9]{6}Z_p[0-9]{2}$"); CAND_DB = 15.0


def read_chunks(path, fs, secs=1.0):
    n = int(fs * secs)
    with open(path, "rb") as fh:
        while True:
            b = fh.read(2 * n)
            if len(b) < 2 * n: break
            u = np.frombuffer(b, np.uint8).astype(np.float32); yield ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5


def reduce_piece(path, fc, fs):
    n = int(fs); w = np.hanning(n).astype(np.float32); P = np.zeros(n); k = 0; clip = 0; tot = 0
    for x in read_chunks(path, fs):
        P += np.abs(np.fft.fft(x * w)) ** 2; k += 1; a = np.abs(x.view(np.float32)); clip += int((a >= 0.99).sum()); tot += a.size
    P /= max(k, 1); f = np.fft.fftfreq(n, 1 / fs) + fc; med = np.median(P); db = 10 * np.log10(P / med)
    chans = np.arange(np.ceil((fc - 0.45 * fs) / 50e3), np.floor((fc + 0.45 * fs) / 50e3) + 1) * 50e3; rows = []
    for c in chans:
        m = np.abs(f - c) <= 2500
        if abs(c - fc) < 3000: continue                                           # the tuner's own DC term
        j = np.flatnonzero(m)[np.argmax(db[m])]; rows.append((float(c), float(f[j]), float(db[j])))
    cands = [r for r in rows if r[2] >= CAND_DB]; out = dict(seconds=k, clip_frac=clip / max(tot, 1), median_db_ref=float(10 * np.log10(med)),
                                                           channels=[dict(channel_hz=c, line_hz=l, db=round(d, 1)) for c, l, d in rows], candidates=[])
    strong = np.flatnonzero(db >= CAND_DB); lines = []
    for j in strong[np.argsort(db[strong])[::-1]][:5000]:
        if all(abs(f[j] - l) > 5e3 for l in lines): lines.append(float(f[j]))
        if len(lines) >= 400: break
    lad, rest = XT["find_ladders"](lines) if len(lines) >= 6 else ([], lines)
    out["ladders"] = [{k_: v for k_, v in L.items() if k_ != "members"} for L in lad]; out["lines_over_15db"] = len(lines)
    dec = int(round(fs / FS_OUT)); assert abs(fs / dec - FS_OUT) < 1e-6, "capture rate must be a whole multiple of 4000 S/s"; XT["DEC"] = dec
    for c, l, d in cands:
        red = {"car": XT["Reducer"](l - fc, fs), "subhi": XT["Reducer"](l + 9960 - fc, fs), "sublo": XT["Reducer"](l - 9960 - fc, fs)}; z = {k_: [] for k_ in red}; n0 = 0
        for x in read_chunks(path, fs):
            for k_, r in red.items(): z[k_].append(r.block(x, n0))
            n0 += len(x)
        z = {k_: np.concatenate(v)[int(FS_OUT):] for k_, v in z.items()}; lv = SC["level_db_1hz"](z["car"], FS_OUT)
        res = dict(channel_hz=c, line_hz=l, scan_db=round(d, 1), level_db_1hz=round(lv, 1), nearest_ladder_hz=XT["nearest_ladder_line"](lad, l)[0])
        try:
            f0, t, ph, step, R, phR = SC["phase_series"](z["car"], FS_OUT, lv)
            res.update(vor=SC["vor_checks"](z["car"], FS_OUT, f0, phR, R, {"hi": z["subhi"], "lo": z["sublo"]}), unwrap_rate_hz=R)
        except ValueError as e: res.update(phase_error=str(e))
        out["candidates"].append(res)
    return out


def show(o, tag=""):
    print(f"{tag} {o['seconds']} s, clip fraction {o['clip_frac']:.2e}, {o['lines_over_15db']} lines >= 15 dB, ladders {o['ladders']}")
    for c in o["candidates"]:
        v = c.get("vor"); i_ = v["ident"] if v else {}
        print(f"   {c['channel_hz']/1e6:.2f} MHz: line {c['line_hz']/1e6:.6f}, {c['level_db_1hz']} dB/1 Hz; " + (f"30 Hz AM {v['am_30hz_db']} dB, subcarrier {v['subcarrier_9960']}, VOR-like {v['vor_like']}, identifier {i_.get('letters') if i_.get('identified') else None}" if v else f"not scored: {c.get('phase_error')}"))


def safe_delete(host, base):
    if not PIECE_RE.match(base): raise SystemExit(f"refusing delete of {base!r}")
    for ext in (".u8", ".json", ".stderr"): subprocess.run(["ssh", "-n", host, "rm", "-f", "--", f"{HOSTDIR}/{base}{ext}"], check=False)


def selftest():
    rng = np.random.default_rng(3); fs = 2048000.0; fc = 113025000.0; secs = 40; n = int(fs); p = "/tmp/claude-1000/vor_selftest.u8"; os.makedirs(os.path.dirname(p), exist_ok=True)
    key_unit = 0.1; code = {"D": "-..", "P": ".--.", "A": ".-"}
    with open(p, "wb") as fh:
        for s_ in range(secs):
            t = s_ + np.arange(n) / fs; key = np.zeros(n); q0 = (s_ // 8) * 8 + 0.7
            q = q0
            for ch in "DPA":
                for sy in code[ch]:
                    L = key_unit * (3 if sy == "-" else 1); key[(t >= q) & (t < q + L)] = 1; q += L + key_unit
                q += 2 * key_unit
            env = 1 + 0.3 * np.cos(2 * np.pi * 30 * t) + 0.3 * np.cos(2 * np.pi * 9960 * t + 16 * np.sin(2 * np.pi * 30 * t)) + 0.15 * key * np.cos(2 * np.pi * 1020 * t)
            x = 0.08 * env * np.exp(2j * np.pi * (113.90e6 + 80.0 - fc) * t) + 0.05 * (rng.standard_normal(n) + 1j * rng.standard_normal(n)) + 0.05 * np.exp(2j * np.pi * (112.60e6 - fc) * t)
            u = np.empty(2 * n, np.uint8); u[0::2] = np.clip(np.round(x.real * 127.5 + 127.5), 0, 255); u[1::2] = np.clip(np.round(x.imag * 127.5 + 127.5), 0, 255); u.tofile(fh)
    o = reduce_piece(p, fc, fs); os.remove(p); show(o, "selftest")
    c = {round(k["channel_hz"] / 1e6, 2): k for k in o["candidates"]}
    assert 113.90 in c and c[113.90]["vor"]["vor_like"] and c[113.90]["vor"]["subcarrier_9960"]["present"], c.get(113.90)
    assert 112.60 in c and not c[112.60]["vor"]["vor_like"], c.get(112.60)                    # a bare carrier is a candidate and is NOT VOR-like
    print("selftest: a synthetic VOR is found and VOR-like (identifier: %s); a bare carrier on the raster is found and rejected   PASS" % c[113.90]["vor"]["ident"].get("letters"))


def main():
    a = sys.argv[1:]
    if a[0] == "--selftest": return selftest()
    if a[0] == "--reduce": o = reduce_piece(a[1], float(a[2]), float(a[3])); show(o, a[1]); json.dump(o, open(a[1] + ".vor.json", "w"), indent=1); return
    host, label, sd = a[0], a[1], a[2]; until = calendar.timegm(time.strptime(a[a.index("--until") + 1], "%Y-%m-%dT%H:%M:%SZ")); delete = "--delete" in a
    if os.path.realpath(sd).startswith("/exp/") and not os.path.ismount("/exp"): raise SystemExit("refusing: /exp is not mounted (off the home node it is a read-only placeholder)")
    for d in ("results", "sample", "tmp"): os.makedirs(os.path.join(sd, d), exist_ok=True)
    tmp = os.path.join(sd, "tmp"); done_p = os.path.join(sd, "done.json"); done = set(json.load(open(done_p))) if os.path.exists(done_p) else set()
    while True:
        ls = subprocess.run(["ssh", "-n", host, f"ls {HOSTDIR} 2>/dev/null"], capture_output=True, text=True).stdout.split()
        ready = sorted({f[:-5] for f in ls if f.endswith(".json") and f.startswith(label + "_vor_")})
        for base in ready:
            if base in done or not PIECE_RE.match(base): continue
            rs = subprocess.run(["rsync", "-a", "--bwlimit=2000", "--partial"] + [f"{host}:{HOSTDIR}/{base}{e}" for e in (".u8", ".json", ".stderr")] + [tmp + "/"])
            if rs.returncode != 0: print(f"{time.strftime('%FT%TZ', time.gmtime())} rsync of {base} failed (rc {rs.returncode}); will retry", flush=True); continue
            m = json.load(open(os.path.join(tmp, base + ".json"))); lp = os.path.join(tmp, base + ".u8")
            err = open(os.path.join(tmp, base + ".stderr"), errors="replace").read() if os.path.exists(os.path.join(tmp, base + ".stderr")) else ""
            o = reduce_piece(lp, float(m["fc"]), float(m["fs"])); o["piece"] = m; o["rtl_sdr_stderr"] = err[-2000:]
            want = int(m["fs"]) * int(m["secs"]) * 2; o["clean"] = bool(m.get("rc") == 0 and os.path.getsize(lp) == want and "lost" not in err.lower())   # a piece with lost-sample lines is NOT clean
            show(o, base + ("" if o["clean"] else "  ** NOT CLEAN **"))
            with open(os.path.join(sd, "results", base + ".vor.json"), "w") as fh: json.dump(o, fh, indent=1); fh.flush(); os.fsync(fh.fileno())
            os.rename(lp, os.path.join(sd, "sample", base + ".u8")) if not done else os.remove(lp)
            done.add(base)
            with open(done_p + ".tmp", "w") as fh: json.dump(sorted(done), fh); fh.flush(); os.fsync(fh.fileno())
            os.replace(done_p + ".tmp", done_p)
            if delete: safe_delete(host, base)
        if time.time() > until and not [b for b in ready if b not in done]: break
        time.sleep(30)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0)
    main()
