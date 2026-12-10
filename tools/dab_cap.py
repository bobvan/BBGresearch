#!/usr/bin/env python3
"""dab_cap.py OUTDIR SECONDS GAIN_DB BLOCK [BLOCK ...] : DAB Band III captures on BBG1 (J2) at 2.4 MS/s, one process, one
lock held across the sequence (Caleb, 2026-12-09). Receive only; arms nothing; refuses to start inside Survey's runner window
(minute%10 == 6 from second 30 to minute%10 == 7 second 30). Writes OUTDIR/<block>.cs16 (int16 I/Q, full scale 1.0 = 16384) and OUTDIR/<block>.json (operating
point: serial, tune, rate, gain, start time, adc peak, rms, clean, and the watermark servo's latest phase/freq journal line)."""
import sys, os, json, time, subprocess
if len(sys.argv) < 5 or sys.argv[1].startswith("-"): print(__doc__); sys.exit(0)
sys.path.insert(0, os.path.expanduser("~/bbg/prod/tools"))
import numpy as np
from radiolock import radio
from rtldirect import Rtl
# EN 50248 / ETSI TS 101 980 Band III block centres, MHz
T = """5A 174.928 5B 176.640 5C 178.352 5D 180.064 6A 181.936 6B 183.648 6C 185.360 6D 187.072 7A 188.928 7B 190.640 7C 192.352
7D 194.064 8A 195.936 8B 197.648 8C 199.360 8D 201.072 9A 202.928 9B 204.640 9C 206.352 9D 208.064 10A 209.936 10N 210.096
10B 211.648 10C 213.360 10D 215.072 11A 216.928 11N 217.088 11B 218.640 11C 220.352 11D 222.064 12A 223.936 12N 224.096
12B 225.648 12C 227.360 12D 229.072 13A 230.784 13B 232.496 13C 234.208 13D 235.776 13E 237.488 13F 239.200""".split()
BLOCKS = {T[i]: float(T[i + 1]) * 1e6 for i in range(0, len(T), 2)}
OUT, secs, g = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); names = sys.argv[4:]
bad = [b for b in names if b not in BLOCKS]
if bad: sys.exit("unknown block(s): %s" % bad)
R, SER = 2.4e6, "BBG1"
need = len(names) * (secs + 2.5) + 5
t = time.gmtime(); sec = (t.tm_min % 10) * 60 + t.tm_sec
if not (sec + need < 6 * 60 + 30 or sec > 7 * 60 + 30) or (sec > 7 * 60 + 30 and sec + need > 600 + 6 * 60 + 30):
    sys.exit("refused: %.0f s run would overlap Survey's runner window (minute%%10 6:30 to 7:30); now %02d:%02d" % (need, t.tm_min, t.tm_sec))
os.makedirs(OUT, exist_ok=True)
def servo():
    try:
        s = subprocess.run(["journalctl", "-u", "bbg-watermark", "-n", "40", "--no-pager"], capture_output=True, text=True, timeout=10).stdout
        L = [l for l in s.splitlines() if "servo:" in l]; return L[-1][L[-1].find("servo:"):] if L else None
    except Exception as e: return "unreadable: %s" % e
with radio("caleb", "DAB trueness: " + " ".join(names), device="rtl-" + SER):
    for b in names:
        fc = BLOCKS[b]; t0 = time.time(); sv = servo()
        rx = Rtl(serial=SER, rate=R, freq=fc, direct=0, gain=g)
        try: x, rep = rx.capture(int(R * secs))
        finally: rx.close()
        if x is None: print(json.dumps({"block": b, "failed": True})); continue
        x = x.astype(np.complex64); a = np.empty(2 * len(x), np.int16); a[0::2] = np.round(x.real * 16384); a[1::2] = np.round(x.imag * 16384); a.tofile(os.path.join(OUT, b + ".cs16"))
        op = {"block": b, "fc": fc, "rate": R, "serial": SER, "line": "J2", "gain": g, "seconds": secs,
              "t_start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)), "servo_before": sv, "servo_after": servo(),
              "adc_peak": round(float(max(np.abs(x.real).max(), np.abs(x.imag).max())), 3), "rms": round(float(np.sqrt(np.mean(np.abs(x) ** 2))), 4),
              "clean": rep.get("clean")}
        json.dump(op, open(os.path.join(OUT, b + ".json"), "w")); print(json.dumps({k: op[k] for k in ("block", "t_start", "adc_peak", "rms", "clean")}), flush=True)
print("released", time.strftime("%H:%M:%SZ", time.gmtime()))
