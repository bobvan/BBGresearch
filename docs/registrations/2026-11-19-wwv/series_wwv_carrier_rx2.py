"""The WWV carrier's frequency on the comb's scale, one value per 9 s RSPduo capture.  Written BEFORE the series (Caleb,
2026-11-19).  usage: series_wwv_carrier.py CAPTURE_DIR [--csv out.csv]
WHICH LINE IS WWV'S CARRIER is decided by the tones, not by strength or position: the scheduled WWV tone (NIST table)
gives a sideband on each side; their MIDPOINT is the carrier's frequency, whatever else sits near 10 MHz.  A capture is
USED only if both sidebands of the scheduled tone are found at least 8 dB over the local floor and within 0.5 Hz of
+-tone about a common centre that lies within 2 Hz of 10 MHz.  Reported per capture: the midpoint (the carrier, by
construction), the strongest line within 0.15 Hz of it and its level, the laboratory line L (within 1/T of exactly
10 MHz) and its level, the two sideband levels.  Captures in minutes where WWV has no tone are listed as 'no tone
scheduled' and not used.  Every threshold is a constant here."""
import sys
# AMENDED 2026-11-20 ~08:00Z, before any Friday data (Amendment 1 to the Friday registration): a used capture must ALSO
# have the line at the sidebands' midpoint at least CARRIER_DB over the sidebands' floor; and the summary prints the
# median and MAD-sd beside the mean and sd.  Nothing else differs from series_wwv_carrier_rx.py (59c46585...).
# RECEIVER-PARAMETERISED COPY (Caleb, 2026-11-20, before any Friday data): --rx rsp (default) or rtl.  For rtl: 2.048 MS/s,
# uint8 samples, sidecar fields at the top level, decimation 512 (so the narrow-band rate is 4 kHz as for rsp), and a comb-line
# search of +-80 Hz in place of +-20 Hz, because a dongle's crystal and tune rounding move the lines by tens of hertz.
# Nothing else differs from series_wwv_carrier_p.py.
# PARAMETERISED COPY of the frozen script (Caleb, 2026-11-19, before any 5 or 15 MHz data).  The ONLY changes are: the
# carrier, the tune and the two comb lines that set the scale come from --carrier-mhz (5, 10 or 15), and "exactly 10 MHz"
# becomes "exactly the carrier".  Every threshold and every line of logic is the frozen one's.
_c = float(sys.argv[sys.argv.index("--carrier-mhz") + 1]); del sys.argv[sys.argv.index("--carrier-mhz"):sys.argv.index("--carrier-mhz") + 2]
_P = {5.0: (5300000.0, 155, 157), 10.0: (10300700.0, 311, 313), 15.0: (15300000.0, 467, 469)}[_c]
CARRIER_HZ = _c * 1e6; N_LO, N_HI = _P[1], _P[2]
RX = 'rsp'
if '--rx' in sys.argv:
    RX = sys.argv[sys.argv.index('--rx') + 1]; del sys.argv[sys.argv.index('--rx'):sys.argv.index('--rx') + 2]
assert RX in ('rsp', 'rtl')
import numpy as np, sys, glob, json, datetime
FS, FC, DEC, CH = (2.0e6, _P[0], 500, 2000000) if RX == 'rsp' else (2.048e6, _P[0], 512, 2048000); RATE = FS / DEC; LINE_HW = 20 if RX == 'rsp' else 80; SB_DB, SB_TOL, CEN_MAX = 8.0, 0.5, 2.0; CARRIER_DB = 20.0
WWV = {**{m: 500 for m in (4,6,12,14,16,20,22,24,26,28,32,34,36,38,40,42,52,54,56,58)}, **{m: 600 for m in (1,3,5,7,11,13,15,17,19,21,23,25,27,31,33,35,37,39,41,53,55,57)}, 2: 440}
def narrow(a, f_rf):
    N = len(a); M = N // DEC; z = np.empty(M, complex); fb = f_rf - FC
    for i in range(0, N, CH):
        blk = np.asarray(a[i:i + CH]).astype(np.float32); x = ((blk[:, 0] + 1j * blk[:, 1]) / 32767) if RX == 'rsp' else (((blk[:, 0] - 127.5) + 1j * (blk[:, 1] - 127.5)) / 127.5); t = (np.arange(len(x)) + i) / FS
        y = x * np.exp(-2j * np.pi * fb * t); z[i // DEC:i // DEC + len(y) // DEC] = y[:len(y) // DEC * DEC].reshape(-1, DEC).mean(1)
    return z
def spec(z, pad=16):
    n = len(z); w = np.hanning(n); Z = np.fft.fftshift(np.fft.fft(z * w, pad * n)) / w.sum(); return np.fft.fftshift(np.fft.fftfreq(pad * n, 1 / RATE)), 20 * np.log10(np.abs(Z) + 1e-20)
def peak(f, P, lo, hi):
    m = (f > lo) & (f < hi); i = np.argmax(P[m]); return float(f[m][i]), float(P[m][i])
rows = []; d = sys.argv[1]
for jf in sorted(glob.glob(d + "/b*.json")):
    s = json.load(open(jf)); r = s["rx"].get(RX)
    if not r or not r.get("file"): continue
    a = np.load(d + "/" + r["file"], mmap_mode="r"); T = len(a) / FS; t_start = r["t_post_host"] - r["report"]["received"] / FS
    minute = int(t_start % 3600 // 60); sec = t_start % 60; tone = WWV.get(minute)
    c311 = peak(*spec(narrow(a, N_LO * 32000.0), 8), -LINE_HW, LINE_HW); c313 = peak(*spec(narrow(a, N_HI * 32000.0), 8), -LINE_HW, LINE_HW)
    sc = (c313[0] - c311[0] + 64000) / 64000; f10 = N_LO * 32000.0 + c311[0] + (CARRIER_HZ - N_LO * 32000.0) * sc
    z = narrow(a, f10); f, P = spec(z); f = f / sc; res = 1.0 / T; L = peak(f, P, -res, res)
    row = {"utc": datetime.datetime.fromtimestamp(t_start, datetime.UTC).strftime("%H:%M:%S"), "minute": minute, "start_s": round(sec, 1), "len_s": T, "tone_hz": tone or 0,
           "comb313_dbfs": round(c313[1], 1), "scale_ppm": round((sc - 1) * 1e6, 4), "L_hz": round(L[0], 4), "L_dbfs": round(L[1], 1), "used": False, "why": ""}
    if not tone: row["why"] = "no tone scheduled"
    elif sec + T > 45.0 or sec < 1.0: row["why"] = "capture not wholly within seconds 1 to 45"
    else:
        up = peak(f, P, tone - CEN_MAX - SB_TOL, tone + CEN_MAX + SB_TOL); fl_u = float(np.median(P[(f > tone - 40) & (f < tone + 40)]))
        # the lower sideband is searched over the same span as the upper, then the pair must agree on a centre
        dn = peak(f, P, -tone - CEN_MAX - SB_TOL, -tone + CEN_MAX + SB_TOL); fl_d = float(np.median(P[(f > -tone - 40) & (f < -tone + 40)]))
        cen = (up[0] + dn[0]) / 2; sep = (up[0] - dn[0]) / 2
        row.update(sb_up_dbfs=round(up[1], 1), sb_dn_dbfs=round(dn[1], 1), sb_floor_dbfs=round((fl_u + fl_d) / 2, 1), pair_half_sep_hz=round(sep, 4))
        if up[1] < fl_u + SB_DB or dn[1] < fl_d + SB_DB: row["why"] = "a sideband under 8 dB over its floor"
        elif abs(sep - tone) > SB_TOL: row["why"] = "the two sidebands are not +-tone about one centre"
        elif abs(cen) > CEN_MAX: row["why"] = "centre more than 2 Hz from 10 MHz"
        else:
            c = peak(f, P, cen - 0.15, cen + 0.15)
            if c[1] < (fl_u + fl_d) / 2 + CARRIER_DB: row["why"] = "no carrier at the midpoint 20 dB over the sidebands' floor"; row.update(line_near_mid_dbfs=round(c[1], 1))
            else: row.update(used=True, carrier_mid_hz=round(cen, 4), line_near_mid_hz=round(c[0], 4), line_near_mid_dbfs=round(c[1], 1))
    rows.append(row)
    print(f"  {row['utc']} min {minute:02d} s {sec:4.1f} tone {tone or 0:3d} | L {row['L_hz']:+.3f} Hz {row['L_dbfs']:6.1f} | " + (f"WWV carrier (midpoint) {row['carrier_mid_hz']:+.4f} Hz; line there {row['line_near_mid_hz']:+.4f} Hz {row['line_near_mid_dbfs']:6.1f} dBFS; sidebands {row['sb_up_dbfs']:.1f} / {row['sb_dn_dbfs']:.1f} (floor {row['sb_floor_dbfs']:.1f})" if row["used"] else f"NOT USED: {row['why']}"), flush=True)
u = [r for r in rows if r["used"]]
if u:
    v = np.array([r["carrier_mid_hz"] for r in u]); print(f"  USED {len(u)} of {len(rows)}: WWV carrier on the comb's scale, midpoint: mean {v.mean():+.4f} Hz, sd {v.std(ddof=1) if len(v) > 1 else float('nan'):.4f} Hz, min {v.min():+.4f}, max {v.max():+.4f}  (10 ppb = 0.1 Hz)")
    med = float(np.median(v)); mad = 1.4826 * float(np.median(np.abs(v - med))); print(f"  median {med:+.4f} Hz, MAD-sd {mad:.4f} Hz, robust standard error 1.2533 * MAD-sd / sqrt(n / 3) = {1.2533 * mad / np.sqrt(len(v) / 3):.4f} Hz")
else: print(f"  USED 0 of {len(rows)}")
if "--csv" in sys.argv:
    import csv; keys = sorted(set(k for r in rows for k in r)); w = csv.DictWriter(open(sys.argv[sys.argv.index("--csv") + 1], "w"), keys); w.writeheader(); [w.writerow(r) for r in rows]
