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
frequency.  It establishes in exactly TWO cases, and the log line says which, because each is a NEW COMB EPOCH:
"after a STEP" (one it has just seen: the servo's, or its own PHC-to-TAI), and "first lock since supervisor start"
(sysfs cannot say whether the pins survived whatever restarted the supervisor, so it sets them: RULE 2).  It never
re-arms otherwise: loss is detected elsewhere, never silently repaired.  A failing establish is tried 3 times, then
left alone until the next STEP or restart, and says the pins may be unarmed."""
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

def establish(dev, why):
    from phcguard import require_output_allowed
    require_output_allowed(dev, [0, 3], tool="bbg-watermark")       # refuses SDP1/SDP2 on this card by its marker
    import require_signals as r
    got = r.establish(dev, comb_hz=COMB, pps_hz=1.0, comb_pin=(3, 1), pps_pin=(0, 0))
    say(f"ESTABLISHED ({why}; NEW COMB EPOCH) {got.get('established')} pins {got.get('pins_readback')}")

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
    need = False; armed_once = False; tries = 0
    while True:
        # EVERY iteration re-finds the card and re-checks TAI (Hardy's review): after a PCI re-probe the ptp number can
        # change and the PHC restarts on UTC seconds; to_tai steps only when the PHC is off TAI, so a plain servo restart
        # with the comb running still does not step.
        dev = find()
        if not dev: sys.exit("bbg-watermark: the PHC is gone (card off the bus); exiting so systemd restarts from step 1")
        if to_tai(dev): need = True; tries = 0
        p = subprocess.Popen(["/usr/bin/python3", "-u", TOOLS + "/extts_servo.py", dev, "--pin", PIN, "--chan", "0",
                              "--pulsewidth-ms", WIDTH, "--log", "/home/bob/extts_servo.csv"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        good = 0
        for line in p.stdout:
            line = line.rstrip(); print("  servo: " + line, flush=True)
            if "LOST" in line: good = 0
            if "STEP" in line and "confirmed" not in line: need = True; good = 0; tries = 0
            m = re.search(r"phase\s+([+-]?\d+) ns", line)
            if m:
                good = good + 1 if abs(int(m.group(1))) <= 200 else 0       # the servo prints every 10th sample, and any > 1 us
                if good >= 3 and (need or not armed_once) and tries < 3:  # three printed samples in a row within 200 ns
                    why = "after a STEP" if need else "first lock since supervisor start"
                    try:
                        establish(dev, why); need = False; armed_once = True; tries = 0
                    except Exception as e:
                        tries += 1; good = 0
                        say(f"ESTABLISH FAILED ({tries} of 3; {why}): {type(e).__name__}: {e}"
                            + ("; NOT trying again until the next STEP or restart: the pins may be UNARMED" if tries >= 3 else ""))
        rc = p.wait(); say(f"servo exited rc={rc}; restarting it in 10 s (pins left as they are unless it steps)")
        time.sleep(10)

if __name__ == "__main__":
    main()
