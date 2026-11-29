#!/usr/bin/env python3
"""friday_score2 (Survey, 2026-11-20): friday_score.py plus the two things AMENDMENT-friday-3 registers for the NOON window.
Written and hashed before any noon sample was read.
  1. REPEATABILITY on SECOND differences of consecutive-minute pilot readings over the 15 periodic minutes:
     1.4826 x MAD / sqrt(6), in ppb; USABLE iff <= 1.0.  (The first-difference figure is still printed.)
  2. --resolved PIECE.json ...: the resolved look at the 10 MHz line in each 35 s identity piece (Caleb's gate): strongest
     line L within +-100 Hz of 10 MHz; a SECOND COMPONENT is a local maximum between 2.5 r and 2.0 Hz from L (r = 1/T), at
     least 10 dB over the floor (median within 45 Hz excluding 2 Hz) and no more than 25 dB below L; up to three, strongest
     first, at least 2.5 r apart.  MORE THAN ONE CARRIER iff at least 4 of 6 pieces show one; ONE CARRIER iff at most 1.
usage: friday_score2.py DIR PREFIX F_PILOT_HZ   |   friday_score2.py --resolved PIECE.json [...]"""
import sys, json, glob, os, numpy as np, importlib.util
_sp = importlib.util.spec_from_file_location("fr", os.path.join(os.path.dirname(os.path.abspath(__file__)), "friday_score.py")); fr = importlib.util.module_from_spec(_sp)
_argv = sys.argv; sys.argv = ["x"]; _sp.loader.exec_module(fr); sys.argv = _argv
def second_diff_ppb(tp, vp, fp):
    k = [i for i in range(len(tp) - 2) if abs(tp[i + 1] - tp[i] - 60) < 5 and abs(tp[i + 2] - tp[i + 1] - 60) < 5 and tp[i] - tp[0] < 900]
    dd = np.array([vp[i + 2] - 2 * vp[i + 1] + vp[i] for i in k]) / fp * 1e9
    return (float(1.4826 * np.median(np.abs(dd - np.median(dd))) / 6 ** 0.5) if len(dd) >= 5 else float("nan")), len(dd)
def resolved(files):
    n2 = 0; out = []
    for jf in files:
        s, x, fs, fc, t0 = fr.read(jf); z, rate = fr.narrow(x, fs, 10e6 - fc, 50); n = len(z); w = np.hanning(n)
        Z = 20 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(z * w, 8 * n))) / w.sum() + 1e-20); f = np.fft.fftshift(np.fft.fftfreq(8 * n, 1 / rate))
        m = np.abs(f) <= 100; i0 = np.flatnonzero(m)[np.argmax(Z[m])]; L = (float(f[i0]), float(Z[i0])); r = 1.0 / (n / rate); g = f - L[0]
        floor = float(np.median(Z[(np.abs(g) < 45) & (np.abs(g) > 2)])); idx = np.where((np.abs(g) >= 2.5 * r) & (np.abs(g) <= 2.0))[0]
        cand = sorted([(float(Z[i]), float(g[i])) for i in idx if Z[i] >= Z[i - 1] and Z[i] >= Z[i + 1] and Z[i] >= floor + 10 and Z[i] >= L[1] - 25], reverse=True); keep = []
        for lv, fq in cand:
            if all(abs(fq - q) >= 2.5 * r for _, q in keep): keep.append((lv, fq))
            if len(keep) == 3: break
        n2 += bool(keep); out.append(dict(piece=os.path.basename(jf), L_hz=L[0], L_dbfs=L[1], floor_dbfs=floor, second=[dict(off_hz=fq, rel_db=lv - L[1]) for lv, fq in keep]))
        print(f"   {os.path.basename(jf)[:-5]}: L {L[1]:.1f} dBFS at {L[0]:+.3f} Hz, floor {floor:.1f}; second components: " + (", ".join(f"{fq:+.3f} Hz ({lv - L[1]:+.1f} dB)" for lv, fq in keep) or "none"))
    v = "MORE THAN ONE CARRIER" if n2 >= 4 and len(files) >= 5 else ("ONE CARRIER" if n2 <= 1 else "NOT DECIDED")
    print(f"RESOLVED LOOK: a second component in {n2} of {len(files)} pieces -> {v}"); json.dump(dict(verdict=v, pieces=out), open("friday_resolved.json", "w"), indent=1)
if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(0)
    if sys.argv[1] == "--resolved": resolved(sys.argv[2:])
    else:
        w = fr.run(sys.argv[1], sys.argv[2], float(sys.argv[3])); sd, n = second_diff_ppb(np.array(w["pilot_t"]), np.array(w["pilot_hz"]), float(sys.argv[3]))
        print(f"   REPEATABILITY (AMENDMENT-friday-3, second differences): {sd:.2f} ppb per reading over {n} triples -> scale {'USABLE' if sd <= 1.0 else 'UNUSABLE'} (limit 1.0)")
        w["repeatability2_ppb"] = sd; w["usable2"] = bool(sd <= 1.0); json.dump(w, open(f"friday_{sys.argv[2]}.json", "w"), indent=1)
