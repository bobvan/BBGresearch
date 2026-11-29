#!/usr/bin/env python3
"""mk_mpx.py <window.u8> <station MHz> <out.s16>: FM MPX at 240 kS/s as S16LE for redsea, via rdsct.station_mpx (ours)."""
import sys, json, numpy as np
sys.path.insert(0, "/home/bob/git/BBGresearch-survey/NOTES/rds-track-20261125"); import rdsct as R
w, mhz, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]; side = json.load(open(w[:-3] + ".json")); fs = float(side["rate_hz"]); fc = float(side["freq_hz"])
raw = np.fromfile(w, np.uint8); iq = ((raw[0::2].astype(np.float32) - 127.5) + 1j * (raw[1::2].astype(np.float32) - 127.5)) / 127.5; del raw
mpx = R.station_mpx(iq, fs, mhz * 1e6 - fc)                       # Hz of deviation at fs/10
(np.clip(mpx / 150e3, -1, 1) * 32000).astype("<i2").tofile(out)   # +-150 kHz full scale
phi, fp, amp = R.pilot_phase(mpx, fs / 10)
json.dump(dict(source=w, station_mhz=mhz, fs_mpx=fs / 10, n=int(mpx.size), pilot_hz=float(fp), line=R.sample_time_line(side)), open(out + ".json", "w")); print("wrote", out, mpx.size, "pilot", round(fp, 3))
