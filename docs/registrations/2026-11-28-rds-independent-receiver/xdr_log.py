#!/usr/bin/env python3
"""xdr_log.py -- log every line a TEF6686_ESP32 radio sends in XDR-GTK mode, each with the host's arrival time.
Survey, 2026-11-28. DEVIATION from the registration (which assumed RDS Spy lines and a listen-only logger): this
firmware (2.00.15 Mod16 by Megatron) is silent until a client sends "x"; this writes that one line and nothing else
(tuning only with --tune-khz, on Bob's word of 11-28; else none). Lines: T<kHz> tuned frequency, P<PI> block A, R<B><C><D><ee> blocks B, C, D and an
error byte, S.. signal. usage: xdr_log.py --port /dev/ttyUSB0 --label 90.9 --out DIR --seconds N   (--help: no hardware)"""
import sys, os, time, argparse
if "-h" in sys.argv or "--help" in sys.argv: print(__doc__); sys.exit(0)
ap = argparse.ArgumentParser(add_help=False); ap.add_argument("--port", required=True); ap.add_argument("--label", required=True); ap.add_argument("--out", required=True); ap.add_argument("--seconds", type=float, required=True); ap.add_argument("--tune-khz", type=int); a = ap.parse_args()
import serial
os.makedirs(a.out, exist_ok=True); fn = os.path.join(a.out, f"xdr_{a.label}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.tsv")
s = serial.Serial(a.port, 115200, timeout=0.2); time.sleep(2.5); s.reset_input_buffer(); s.write(b"x\n")
if a.tune_khz: time.sleep(1.0); s.write(b"T%d\n" % a.tune_khz); time.sleep(1.5)      # Bob, 11-28: "get you control of the frequency"
t_end = time.time() + a.seconds; buf = b""; n = n4a = 0
with open(fn, "w") as f:
    f.write(f"# port {a.port} label {a.label} start_unix {time.time():.6f} mode XDR-GTK (one 'x' written)\n# host_unix\tmonotonic_s\tline\n")
    while time.time() < t_end:
        c = s.read(1)
        if not c: continue
        buf += c + s.read(s.in_waiting or 0); now = time.time(); mono = time.monotonic()
        while b"\n" in buf:
            ln, buf = buf.split(b"\n", 1); ln = ln.decode("ascii", "replace").strip()
            if not ln: continue
            f.write(f"{now:.6f}\t{mono:.6f}\t{ln}\n"); n += 1
            if ln.startswith("R") and len(ln) >= 13 and (int(ln[1:5], 16) >> 11) == 0b01000: n4a += 1; print("4A", time.strftime("%H:%M:%S", time.gmtime(now)), "%.3f" % (now % 60), ln, flush=True)
s.close(); print(fn, "lines", n, "group 4A", n4a)
