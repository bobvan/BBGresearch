#!/usr/bin/env python3
"""LonSky boot, step 1: find the i210 by clock_name, wait for a synchronized wall clock, put the PHC on TAI, exec the servo.
The lead, 2026-12-05.  Why each wait exists: on 12-03 this host booted 2 h 41 min slow; on 12-05 the card left the PCIe
bus with sysfs still answering; after a re-probe the PHC restarts from system time on UTC seconds, not TAI."""
import glob, os, subprocess, sys, time
NAME = os.environ.get("BBG_CLOCK_NAME", "98b78523d913")
PIN = os.environ.get("BBG_PPS_PIN", "1"); WIDTH = os.environ.get("BBG_PPS_WIDTH_MS", "100")
TOOLS = "/home/bob/bbg/prod/tools"
def find():
    for p in sorted(glob.glob("/sys/class/ptp/ptp*")):
        try:
            if open(p + "/clock_name").read().strip() == NAME: return "/dev/" + os.path.basename(p)
        except OSError: pass
    return None
dev = None
for _ in range(60):
    dev = find()
    if dev: break
    time.sleep(2)
if not dev: sys.exit(f"bbg boot: no PHC with clock_name {NAME} after 120 s (card off the bus? check dmesg for 'PCIe link lost')")
if "link lost" in subprocess.run(["dmesg"], capture_output=True, text=True).stdout.lower():
    print("bbg boot: WARNING: dmesg holds 'link lost' this boot; continuing, but the card dropped at least once", flush=True)
print(f"bbg boot: PHC {dev} ({NAME})", flush=True)
for i in range(180):                                   # up to 15 min for NTS; never start on an unsynchronized wall clock
    if "NTPSynchronized=yes" in subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized"], capture_output=True, text=True).stdout: break
    if i % 12 == 0: print("bbg boot: waiting for a synchronized wall clock", flush=True)
    time.sleep(5)
else:
    sys.exit("bbg boot: wall clock not synchronized after 15 min; not starting (the PHC would be set to a wrong second)")
# PHC to TAI = REALTIME + 37 s, to the second only (the servo does the sub-second part); no outputs are armed yet.
subprocess.run(["phc_ctl", dev, "set"], check=True, capture_output=True)
subprocess.run(["phc_ctl", dev, "adj", "37"], check=True, capture_output=True)
print("bbg boot: PHC set to REALTIME + 37 s (TAI); starting the servo", flush=True)
os.execv("/usr/bin/python3", ["python3", "-u", TOOLS + "/extts_servo.py", dev, "--pin", PIN, "--chan", "0",
                              "--pulsewidth-ms", WIDTH, "--log", "/home/bob/extts_servo.csv"])
