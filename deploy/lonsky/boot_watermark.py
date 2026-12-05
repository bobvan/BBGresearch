#!/usr/bin/env python3
"""LonSky's ad hoc watermark supervisor: card -> wall clock -> PHC second -> servo -> lock -> establish, in that order.

The lead, 2026-12-05.  One process owns the order, so it cannot be broken by a restart:
  1. find the i210 by clock_name (the ptp number can change); exit loudly if it is not on the bus (12-05: "PCIe link lost"
     left sysfs answering over a dead card);
  2. wait for a synchronized wall clock (12-03: this host booted 2 h 41 min slow);
  3. put the PHC on TAI (REALTIME + 37 s) ONLY IF it is not already there, and READ IT BACK (the step's sign differs
     between kernels); a restart with the PHC already right does not step, so it does not kill a running comb;
  4. run tools/extts_servo.py as a child and read its output;
  5. ESTABLISH the pins (PPS SDP0, comb SDP3, through phcguard) once the servo is locked, and AGAIN after any STEP the
     servo reports (a step kills a frequency-mode PEROUT while sysfs still prints it armed);
  6. if the servo exits (loss of lock, a crash), restart it after 10 s; step 5 follows whatever it does.
With NO PPS edges (the receiver lost its fix: its pulse stops) the servo neither steps nor exits: it holds its last
frequency.  This never re-arms a pin for any reason other than a step it has just seen (RULE 2: detect, do not repair)."""
import glob, os, re, subprocess, sys, time
NAME = os.environ.get("BBG_CLOCK_NAME", "98b78523d913"); PIN = os.environ.get("BBG_PPS_PIN", "1")
WIDTH = os.environ.get("BBG_PPS_WIDTH_MS", "100"); COMB = float(os.environ.get("BBG_COMB_HZ", "32000"))
TOOLS = "/home/bob/bbg/prod/tools"
sys.path.insert(0, TOOLS); sys.path.insert(0, "/home/bob/bbg/prod/src/bbg")
def say(s): print(f"bbg-watermark: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {s}", flush=True)

def find():
    for p in sorted(glob.glob("/sys/class/ptp/ptp*")):
        try:
            if open(p + "/clock_name").read().strip() == NAME: return "/dev/" + os.path.basename(p)
        except OSError: pass
    return None

def phc_ahead_s(dev):
    """PHC minus CLOCK_REALTIME in seconds, from phc_ctl cmp (it prints REALTIME minus PHC: negative = PHC ahead)."""
    out = subprocess.run(["phc_ctl", dev, "cmp"], capture_output=True, text=True); m = re.search(r"is (-?\d+)ns", out.stdout + out.stderr)
    if not m: raise RuntimeError("phc_ctl cmp gave no offset: " + (out.stdout + out.stderr)[-120:])
    return -int(m.group(1)) / 1e9

def to_tai(dev):
    a = phc_ahead_s(dev)
    if abs(a - 37.0) < 0.5:
        say(f"PHC already on TAI (ahead of REALTIME by {a:.3f} s): no step"); return False
    subprocess.run(["phc_ctl", dev, "set"], check=True, capture_output=True)
    subprocess.run(["phc_ctl", dev, "adj", "37"], check=True, capture_output=True)
    b = phc_ahead_s(dev)
    if abs(b - 37.0) >= 0.5: sys.exit(f"bbg-watermark: PHC-to-TAI did not take: was {a:.3f} s, now {b:.3f} s ahead (want 37). Not starting.")
    say(f"PHC stepped to TAI: was {a:.3f} s, now {b:.3f} s ahead of REALTIME"); return True

def establish(dev):
    from phcguard import require_output_allowed
    require_output_allowed(dev, [0, 3], tool="bbg-watermark")       # refuses SDP1/SDP2 on this card by its marker
    import require_signals as r
    got = r.establish(dev, comb_hz=COMB, pps_hz=1.0, comb_pin=(3, 1), pps_pin=(0, 0))
    say(f"ESTABLISHED {got.get('established')} pins {got.get('pins_readback')}")

def main():
    dev = None
    for _ in range(60):
        dev = find()
        if dev: break
        time.sleep(2)
    if not dev: sys.exit(f"bbg-watermark: no PHC with clock_name {NAME} after 120 s (card off the bus? dmesg: 'PCIe link lost')")
    if "link lost" in subprocess.run(["dmesg"], capture_output=True, text=True).stdout.lower():
        say("WARNING: dmesg holds 'link lost' this boot")
    say(f"PHC {dev} ({NAME})")
    for i in range(180):
        if "NTPSynchronized=yes" in subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized"], capture_output=True, text=True).stdout: break
        if i % 12 == 0: say("waiting for a synchronized wall clock")
        time.sleep(5)
    else:
        sys.exit("bbg-watermark: wall clock not synchronized after 15 min; not starting")
    need = to_tai(dev)                                               # True if the PHC was stepped: pins must be established after lock
    armed_once = False
    while True:
        p = subprocess.Popen(["/usr/bin/python3", "-u", TOOLS + "/extts_servo.py", dev, "--pin", PIN, "--chan", "0",
                              "--pulsewidth-ms", WIDTH, "--log", "/home/bob/extts_servo.csv"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        good = 0
        for line in p.stdout:
            line = line.rstrip(); print("  servo: " + line, flush=True)
            if "STEP" in line and "confirmed" not in line: need = True; good = 0
            m = re.search(r"phase\s+([+-]?\d+) ns", line)
            if m:
                good = good + 1 if abs(int(m.group(1))) <= 200 else 0       # the servo prints every 10th sample, and any > 1 us
                if good >= 3 and (need or not armed_once):                # three printed samples in a row within 200 ns
                    try: establish(dev); need = False; armed_once = True
                    except Exception as e: say(f"ESTABLISH FAILED: {type(e).__name__}: {e}"); time.sleep(30)
        rc = p.wait(); say(f"servo exited rc={rc}; restarting it in 10 s (pins left as they are until it steps or locks)")
        time.sleep(10)
        if not find(): sys.exit("bbg-watermark: the PHC is gone (card off the bus); exiting so systemd restarts from step 1")

if __name__ == "__main__":
    main()
