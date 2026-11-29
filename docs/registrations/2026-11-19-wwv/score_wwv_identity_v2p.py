"""Scores PREREGISTERED_wwv_identity_v2.md on one or more RSPduo captures.  Written BEFORE any antenna capture (Caleb,
2026-11-19).  usage: score_wwv_identity_v2.py CAPTURE_DIR [CAPTURE_DIR ...]
Every threshold is a constant below and is stated in the rule; nothing is chosen from the data."""
import sys
# PARAMETERISED COPY of the frozen script (Caleb, 2026-11-19, before any 5 or 15 MHz data).  The ONLY changes are: the
# carrier, the tune and the two comb lines that set the scale come from --carrier-mhz (5, 10 or 15), and "exactly 10 MHz"
# becomes "exactly the carrier".  Every threshold and every line of logic is the frozen one's.
_c = float(sys.argv[sys.argv.index("--carrier-mhz") + 1]); del sys.argv[sys.argv.index("--carrier-mhz"):sys.argv.index("--carrier-mhz") + 2]
_P = {5.0: (5300000.0, 155, 157), 10.0: (10300700.0, 311, 313), 15.0: (15300000.0, 467, 469)}[_c]
CARRIER_HZ = _c * 1e6; N_LO, N_HI = _P[1], _P[2]
import numpy as np, sys, glob, json
FS, FC, DEC, CH = 2.0e6, _P[0], 500, 2000000; RATE = FS / DEC
WWV = {**{m: 500 for m in (4,6,12,14,16,20,22,24,26,28,32,34,36,38,40,42,52,54,56,58)}, **{m: 600 for m in (1,3,5,7,11,13,15,17,19,21,23,25,27,31,33,35,37,39,41,53,55,57)}, 2: 440}
WWVH = {**{m: 500 for m in (3,5,7,11,13,21,23,25,27,31,33,35,37,39,41,43,44,45,47,48,49,50,51,53,55,57)}, **{m: 600 for m in (2,4,6,12,20,22,24,26,28,32,34,36,38,40,42,46,52,54,56,58)}, 1: 440}
PIECE_S, ON_DB, ON_DB_FALLBACK, GATE_DB, SKIRT_DB, TICK_SIGMA, CTRL_SIGMA = 2.5, 5.0, 6.0, 10.0, 25.0, 8.0, 5.0
def narrow(a, f_rf):
    N = len(a); M = N // DEC; z = np.empty(M, complex); fb = f_rf - FC
    for i in range(0, N, CH):
        blk = np.asarray(a[i:i + CH]).astype(np.float32); x = (blk[:, 0] + 1j * blk[:, 1]) / 32767; t = (np.arange(len(x)) + i) / FS
        y = x * np.exp(-2j * np.pi * fb * t); z[i // DEC:i // DEC + len(y) // DEC] = y[:len(y) // DEC * DEC].reshape(-1, DEC).mean(1)
    return z
def spec(z, pad=8):
    n = len(z); w = np.hanning(n); Z = np.fft.fftshift(np.fft.fft(z * w, pad * n)) / w.sum(); return np.fft.fftshift(np.fft.fftfreq(pad * n, 1 / RATE)), 20 * np.log10(np.abs(Z) + 1e-20)
def peak(f, P, lo, hi):
    m = (f > lo) & (f < hi); i = np.argmax(P[m]); return float(f[m][i]), float(P[m][i])
def bandpow(z, tt, off, seg):
    zz = z[seg] * np.exp(-2j * np.pi * off * tt[seg]); n = len(zz) // 2000 * 2000; zc = zz[:n].reshape(-1, 2000); w = np.hanning(2000)   # 0.5 s, 2 Hz
    return 10 * np.log10(np.mean(np.abs(np.fft.fft(zc * w, axis=1)[:, [0, 1, -1]]).max(1) ** 2) / w.sum() ** 2)
def fold_stat(z, tt, off, t_start, mask=None):
    """1 s fold of the power in +-100 Hz about +off and -off, 5 ms bins.  Returns (robust sigma of the peak, its phase s, fold)."""
    out = np.zeros(200); cnt = np.zeros(200)
    for sgn in (1, -1):
        zz = z * np.exp(-2j * np.pi * sgn * off * tt); n = len(zz) // 20 * 20; p = np.abs(zz[:n].reshape(-1, 20).mean(1)) ** 2         # 5 ms boxcar = +-100 Hz
        ph = ((t_start + (np.arange(len(p)) + 0.5) * 0.005) % 1.0 / 0.005).astype(int) % 200
        np.add.at(out, ph, p); np.add.at(cnt, ph, 1)
    fo = out / np.maximum(cnt, 1); use = np.ones(200, bool) if mask is None else ~mask
    med = np.median(fo[use]); mad = 1.4826 * np.median(np.abs(fo[use] - med)) + 1e-30; i = int(np.argmax(np.where(use, fo, -1)))
    return float((fo[i] - med) / mad), i * 0.005, fo
overall = []
for d in sys.argv[1:]:
    fn = glob.glob(d + "/*_rsp.npy")[0]; a = np.load(fn, mmap_mode="r"); N = len(a); T = N / FS
    r = json.load(open(glob.glob(d + "/b*.json")[0]))["rx"]["rsp"]; t_start = r["t_post_host"] - r["report"]["received"] / FS
    c311 = peak(*spec(narrow(a, N_LO * 32000.0)), -20, 20); c313 = peak(*spec(narrow(a, N_HI * 32000.0)), -20, 20)
    sc = (c313[0] - c311[0] + 64000) / 64000; f10 = N_LO * 32000.0 + c311[0] + (CARRIER_HZ - N_LO * 32000.0) * sc
    z = narrow(a, f10); tt = np.arange(len(z)) / RATE; f, P = spec(z); res = 1.0 / T; floor = float(np.median(P[(np.abs(f) < 45) & (np.abs(f) > 2)]))
    L = peak(f, P, -res, res); idx = np.where((np.abs(f) >= 2.5 * res) & (np.abs(f) <= 2.0))[0]
    cand = sorted([(float(P[i]), float(f[i])) for i in idx if P[i] >= P[i - 1] and P[i] >= P[i + 1] and P[i] >= floor + GATE_DB and P[i] >= L[1] - SKIRT_DB], reverse=True)
    keep = []
    for lv, fq in cand:                                                     # up to three, at least 2.5 r apart from each other
        if all(abs(fq - q) >= 2.5 * res for _, q in keep): keep.append((lv, fq))
        if len(keep) == 3: break
    print(f"== {d.rstrip('/').split('/')[-1]}: stream start {int(t_start % 3600 // 60):02d}:{t_start % 60:06.3f}, {T:.1f} s, comb 313 {c313[1]:.1f} dBFS, resolution {res:.3f} Hz, floor {floor:.1f} dBFS")
    print(f"   GATE 1: L {L[1]:.1f} dBFS at {L[0] / sc:+.3f} Hz; resolved second carriers: " + (", ".join(f"{lv:.1f} dBFS at {fq / sc:+.3f} Hz" for lv, fq in keep) if keep else "NONE (fallback gate: tones about the blended peak, both sidebands, switching)"))
    for resolved, C in ([(True, fq) for _, fq in keep] if keep else [(False, L[0])]):
        thr = ON_DB if resolved else ON_DB_FALLBACK; print(f"  -- carrier at {C / sc:+.3f} Hz ({'resolved' if resolved else 'blended'})")
        K = int(PIECE_S * RATE); rows = []
        ctl = np.median([bandpow(z, tt, C + s_ * o, slice(k, k + K)) for k in range(0, len(z) - K + 1, K) for o in (550.0, 650.0) for s_ in (1, -1)])
        for k in range(0, len(z) - K + 1, K):
            seg = slice(k, k + K); t0 = t_start + k / RATE; minute = int(t0 % 3600 // 60); s0 = t0 % 60; s1 = s0 + PIECE_S
            v = {T_: (bandpow(z, tt, C + T_, seg), bandpow(z, tt, C - T_, seg)) for T_ in (500.0, 600.0, 440.0)}
            pres = {T_: min(v[T_]) >= ctl + thr for T_ in v}; kind = "on" if (s0 >= 2.5 and s1 <= 45.0) else ("off" if (s0 >= 47.5 and s1 <= 60.0) else "edge")
            rows.append((minute, s0, kind, v, pres))
            print(f"   min {minute:02d} s {s0:5.1f}-{s1 % 60:4.1f} [{kind:4s}] WWV {WWV.get(minute, 0):3d} WWVH {WWVH.get(minute, 0):3d} | 500: {v[500.0][0]:6.1f} {v[500.0][1]:6.1f} {'P' if pres[500.0] else '.'} | 600: {v[600.0][0]:6.1f} {v[600.0][1]:6.1f} {'P' if pres[600.0] else '.'} | 440: {v[440.0][0]:6.1f} {v[440.0][1]:6.1f} {'P' if pres[440.0] else '.'}")
        print(f"   control level (median at +-550, +-650 Hz) {ctl:.1f} dBFS; PRESENT = both sides >= control + {thr:.0f} dB")
        on = [r_ for r_ in rows if r_[2] == "on" and WWV.get(r_[0])]; off = [r_ for r_ in rows if r_[2] == "off"]
        if len(on) < 4 or len(off) < 2: tone = "NOT TESTABLE (needs 4 on-pieces in a WWV tone minute and 2 off-pieces)"
        else:
            f_on = sum(r_[4][float(WWV[r_[0]])] for r_ in on) / len(on); f_off = sum(any(r_[4].values()) for r_ in off) / len(off)
            sw = True
            if not resolved:                                                    # fallback: the switch at second 45 must be seen
                mins = sorted(set(r_[0] for r_ in on)); sw = any(any(r_[0] == m_ and r_[2] == "on" and r_[1] >= 35 and r_[4][float(WWV[m_])] for r_ in rows) and
                                                                 not any(r_[0] == m_ and r_[2] == "off" and any(r_[4].values()) for r_ in rows) and any(r_[0] == m_ and r_[2] == "off" for r_ in rows) for m_ in mins)
            tone = ("PASS" if (f_on >= 0.7 and f_off <= 0.1 and sw) else "FAIL") + f" (scheduled tone present in {f_on:.0%} of {len(on)} on-pieces; any pair present in {f_off:.0%} of {len(off)} off-pieces{'' if resolved else '; switch at second 45 seen: ' + str(sw)})"
        s_c1, ph1, fo1 = fold_stat(z, tt, 700.0, t_start); s_c2, ph2, fo2 = fold_stat(z, tt, 1300.0, t_start)
        mask = np.zeros(200, bool)
        for fo in (fo1, fo2):
            med = np.median(fo); mad = 1.4826 * np.median(np.abs(fo - med)) + 1e-30
            for i in np.where((fo - med) / mad >= CTRL_SIGMA)[0]: mask[[(i - 2) % 200, (i - 1) % 200, i, (i + 1) % 200, (i + 2) % 200]] = True
        s_t, ph_t, fo_t = fold_stat(z, tt, 1000.0, t_start, mask); near = min(ph_t, 1 - ph_t) <= 0.100
        tick = ("PASS" if (s_t >= TICK_SIGMA and near) else "FAIL") + f" (1000 Hz fold peak {s_t:.1f} robust sigma at phase {ph_t * 1000:.0f} ms of the UTC second; controls 700 Hz {s_c1:.1f}, 1300 Hz {s_c2:.1f}; {int(mask.sum())} of 200 bins masked as broadband)"
        print(f"   TONE TEST: {tone}\n   TICK TEST: {tick}")
        overall.append((resolved, tone, tick))
print("SUMMARY:", " | ".join(f"{'resolved' if r else 'blended'}: tone {t.split(' (')[0]}, tick {k.split(' (')[0]}" for r, t, k in overall))
