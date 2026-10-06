#!/usr/bin/env python3
"""tinySA Ultra: see its own calibration before trusting anything else it says (Bob, 2026-10-04).

Jumper the CAL output to the RF input with a short SMA cable, then:
  1. version + the device's own `help`   -- recorded, so the command set we rely on is in the record
  2. `selftest`                           -- the built-in self test (uses the CAL -> RF jumper on the Ultra);
                                             every line recorded, PASS/FAIL counted
  3. `caloutput 30` and MEASURE it        -- the 30 MHz reference's peak in dBm, and its odd harmonics up to
                                             ~870 MHz: a square's odd harmonics fall as 1/n (-9.5, -14.0,
                                             -16.9, -19.1 ... dB), so the deviation from that is the analyzer's
                                             flatness PLUS the CAL output's own roll-off -- recorded as the pair,
                                             not attributed
  4. `caloutput off`
This WRITES NO CALIBRATION into the instrument.  A level-cal command, if `help` lists one, is reported and left
for Bob to apply deliberately (it is a persisting instrument setting: change notice).
"""
import sys, os, json, time, glob, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--dev", help="serial port; default: the first /dev/serial/by-id/* that looks like a tinySA")
ap.add_argument("--who", default="caleb")
ap.add_argument("--store", default=os.path.expanduser("~/combprove"))
ap.add_argument("--no-selftest", action="store_true")
args = ap.parse_args()
sys.path.insert(0, "/home/bob/tools")
import numpy as np
from tinysa import TinySA
def find_dev():
    if args.dev: return args.dev
    c = [p for p in glob.glob("/dev/serial/by-id/*") if "tinysa" in p.lower() or "stm" in p.lower() or "acm" in p.lower()]
    if not c:
        for p in sorted(glob.glob("/dev/ttyACM*")): c.append(p)
    if not c: raise SystemExit("no tinySA serial port found (plug it into this host's USB)")
    return c[0]   # keep the by-id path; the wrapper locks by registry name
dev = find_dev()
rec = {"instrument": "tinysa-ultra", "dev": dev, "utc": time.strftime("%Y-%m-%dT%H%M%SZ", time.gmtime()), "steps": {}}
print(f"  port {dev}")
with TinySA(dev=dev, who=args.who, what="tsacal: tinySA self-check, CAL->RF jumper") as t:
    rec["version"] = t.cmd("version"); print("  version:", " | ".join(rec["version"]))
    helpl = t.cmd("help", quiet_s=4.0); rec["help"] = helpl
    cmds = " ".join(helpl).lower(); rec["has_levelcal"] = ("levelcal" in cmds or "level_cal" in cmds)
    print(f"  help lists {len(' '.join(helpl).split())} tokens; level-cal command present: {rec['has_levelcal']}")
    if not args.no_selftest:
        st = t.cmd("selftest", settle=1.0, quiet_s=90.0); rec["steps"]["selftest"] = st
        npass = sum(1 for l in st if "pass" in l.lower()); nfail = sum(1 for l in st if "fail" in l.lower())
        print(f"  selftest: {len(st)} lines, {npass} PASS, {nfail} FAIL"); [print("     ", l) for l in st[:40]]
    rec["steps"]["caloutput_on"] = t.cmd("caloutput 30", settle=0.6); time.sleep(1.0)
    f, v = t.scan(29.5e6, 30.5e6, points=450); fund = None
    if v is not None:
        i = int(np.argmax(v)); fund = (float(f[i]), float(v[i])); print(f"  CAL 30 MHz: peak {v[i]:.2f} dBm at {f[i]/1e6:.4f} MHz   (floor median {np.median(v):.1f} dBm)")
    rec["steps"]["cal_fundamental"] = fund
    harm = {}
    for n in (3, 5, 7, 9, 11, 15, 19, 21, 25, 29):
        fc = 30e6 * n
        if fc > 900e6: break
        f, v = t.scan(fc - 0.5e6, fc + 0.5e6, points=300)
        if v is None: continue
        i = int(np.argmax(v)); harm[n] = (float(f[i]), float(v[i]), float(np.median(v)))
        rel = v[i] - fund[1] if fund else float("nan"); ideal = 20 * np.log10(1.0 / n)
        print(f"     harmonic {n:2d} at {f[i]/1e6:8.3f} MHz: {v[i]:7.2f} dBm   rel {rel:+6.2f} dB   1/n ideal {ideal:+6.2f}   deviation {rel-ideal:+6.2f} dB   (floor {np.median(v):.1f})")
    rec["steps"]["cal_harmonics"] = harm
    rec["steps"]["caloutput_off"] = t.cmd("caloutput off"); rec["conditions"] = t.conditions()
os.makedirs(args.store, exist_ok=True)
p = os.path.join(args.store, f"tinysa-selfcal-{rec['utc']}.json"); json.dump(rec, open(p, "w"), indent=1)
print(f"  CAL output OFF; nothing written to the instrument.  persisted {p}")
