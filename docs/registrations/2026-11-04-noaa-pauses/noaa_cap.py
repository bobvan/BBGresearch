#!/usr/bin/env python3
"""NOAA continuous record for noaapauses.py (Survey, 2026-11-04). Under rtl-BBG1's radiolock: one rtl_sdr run, 240 kS/s at
162.475 MHz, fixed tuner gain, N samples, to OUT.u8, with stderr and a JSON sidecar. --help is hardware-free."""
import sys, os, json, time, subprocess
if "-h" in sys.argv or "--help" in sys.argv: print(__doc__); sys.exit(0)
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
from radiolock import radio
out, minutes, gain = sys.argv[1], float(sys.argv[2]), sys.argv[3]
N = int(240000 * 60 * minutes)
meta = {"t_start": time.time(), "utc_start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "serial": "BBG1", "fs": 240000,
        "fc": 162475000, "gain_req": gain, "n_samples": N,
        "antenna_claim": "1.14 m VHF dipole (Bob), direct to BBG1, no pad, no injector",
        "analysis": "noaapauses.py, frozen before this capture", "channel": "162.425 MHz KZZ-81 Lockport (single transmitter)"}
with radio("survey", f"NOAA continuous {minutes:.0f} min on BBG1 (Bob approved)", device="rtl-BBG1"):
    with open(out + ".stderr", "w") as e:
        rc = subprocess.run(["rtl_sdr", "-d", "BBG1", "-f", "162475000", "-s", "240000", "-g", gain, "-n", str(N), out + ".u8"], stderr=e).returncode
meta.update(rc=rc, t_end=time.time(), bytes=os.path.getsize(out + ".u8") if os.path.exists(out + ".u8") else None)
json.dump(meta, open(out + ".json", "w"), indent=1); print(json.dumps(meta))
