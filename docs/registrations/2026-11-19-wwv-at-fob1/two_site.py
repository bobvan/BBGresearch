"""Two-site comparison (REGISTRATION-fob1: 'TWO-SITE COMPARISON').  FoB1: carrier offset per 13 s piece in the dongle's frame,
re-estimated on a 64x zero-padded spectrum within +-0.15 Hz of the scorer's peak (the frozen scorer's 4x padding quantises to
0.019 Hz, coarser than the wander to be compared: a DEVIATION, estimator only, recorded).  FoB0: Caleb's carrier_mid_hz
(tone-pair midpoint on the comb's scale), used rows only.  Paired by UTC minute; first differences between consecutive minutes."""
import sys, json, glob, csv, numpy as np, importlib.util
sys.argv = ["x"]; sp = importlib.util.spec_from_file_location("fs", "fob1_score.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
S = json.load(open("fob1_series_score.json")); f1 = {}
for row, jf in zip(S, sorted(glob.glob("/exp/survey/fob1_wwv/FoB1ser_*_p??.json"))):
    if not row["present"]: continue
    s, x, fs, fc, t0, est = m.load(jf); z, rate = m.narrow(x, fs, 10e6 + row["off_hz"] - fc); n = len(z); w = np.hanning(n)
    Z = np.abs(np.fft.fftshift(np.fft.fft(z * w, 64 * n))); f = np.fft.fftshift(np.fft.fftfreq(64 * n, 1 / rate)); k = np.abs(f) <= 0.15; i = np.argmax(Z[k])
    mn = int(t0 // 60) % 60; f1[(int(t0 // 3600) % 24, mn)] = (row["off_hz"] + float(f[k][i]), row["over_db"], t0 % 60)
f0 = {}
for r in csv.DictReader(open("/home/bob/bbg-archive/calibration-paper-sources/10mhz-hunt-20261118/wwv_series_3/wwv_carrier_series.csv")):
    if r["used"] == "True": h, mi, se = r["utc"].split(":"); f0[(int(h), int(mi))] = (float(r["carrier_mid_hz"]), float(r["L_dbfs"]), float(r["start_s"]))
common = sorted(set(f0) & set(f1)); print(f"FoB1 minutes with a carrier: {len(f1)}; FoB0 used minutes: {len(f0)}; common: {len(common)}")
a = np.array([f1[k][0] for k in common]); b = np.array([f0[k][0] for k in common]); tm = np.array([k[0] * 60 + k[1] for k in common])
print("minute  FoB1(dongle frame)  FoB0(comb scale)"); [print(f"  {k[0]:02d}:{k[1]:02d}   {x:+.4f}          {y:+.4f}") for k, x, y in zip(common, a, b)]
cons = np.diff(tm) == 1; da = np.diff(a)[cons]; db = np.diff(b)[cons]
r_lvl = np.corrcoef(a - np.polyval(np.polyfit(tm, a, 1), tm), b)[0, 1]
r = np.corrcoef(da, db)[0, 1]; n = len(da)
# significance by permutation of FoB0's differences
rng = np.random.default_rng(1); perm = np.array([np.corrcoef(da, rng.permutation(db))[0, 1] for _ in range(20000)]); p = float((np.abs(perm) >= abs(r)).mean())
print(f"FIRST DIFFERENCES (consecutive common minutes): n = {n}; correlation r = {r:+.3f} (permutation p = {p:.4f}); sd FoB1 {da.std():.4f} Hz, sd FoB0 {db.std():.4f} Hz, sd of the difference of differences {(da - db).std():.4f} Hz")
print(f"(not registered, for reading only) levels: correlation of FoB1 offsets with a line removed against FoB0 offsets: r = {r_lvl:+.3f} over {len(a)} minutes; FoB1 range {a.min():+.3f} to {a.max():+.3f}, FoB0 range {b.min():+.3f} to {b.max():+.3f} Hz")
json.dump(dict(common=[list(k) for k in common], fob1=a.tolist(), fob0=b.tolist(), n_diff=n, r_diff=float(r), p_perm=p, sd_fob1=float(da.std()), sd_fob0=float(db.std()), sd_dd=float((da - db).std()), r_detrended_levels=float(r_lvl)), open("two_site.json", "w"), indent=1)
