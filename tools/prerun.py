#!/usr/bin/env python3
"""prerun -- the standing pre-run procedure.  Run this before EVERY measurement run.

Bob, 2026-09-21: "Re-arm SDP0 and SDP1 and verify from the RF, but don't do this
ad-hoc -- it should be part of our normal pre-run procedure."

WHY THIS EXISTS AS A TOOL AND NOT A CHECKLIST.  Every precondition below has failed
silently at least once, and none of them raised an error when they did:

  * a reboot wiped the PEROUT arming; the pins read NONE and the analysis still
    returned a plausible comb spacing (2026-09-20, cost a night)
  * ts2phc locked perfectly to the WRONG SECOND because the kernel TAI offset was 0
  * `tm2servo` was not running for 6.6 h while its 5.2 ns figure was quoted as live;
    NOTHING in any log said which servo owned the clock (2026-09-21)
  * a 600 mA USB cap browned out a hub, and the kernel blamed the cable (2026-09-21)
  * an armed pin is STILL not a signal in the RF -- the injector may not be cabled

A checklist a human reads is a checklist a human skips.  This exits non-zero instead.

PHASES
  1  HOST      needs nothing.  Always runs.  `--host-only` stops here.
  2  ARM+PROVE needs a dongle and the radio lock.  Arms SDP0/SDP1 and proves BOTH
               from the RF by toggling each one -- an armed pin is not a signal.
  3  PROVENANCE  writes a JSON block to embed ALONGSIDE the data, so a run's
               preconditions are recoverable later.  Before 2026-09-20 nothing did
               this, which is why every earlier measurement's SDP state is now
               unrecoverable.

USAGE
    prerun.py --host-only                 # no radio; safe any time, changes nothing
    prerun.py --capture-mod wwvrun --out prerun.json
"""
import argparse, ctypes, ctypes.util, json, os, re, subprocess, sys, time

OK, WARN, FAIL = "ok", "WARN", "FAIL"
TAI_EXPECTED = 37          # TAI-UTC.  Read from the leapfile, never hard-coded in a check.


class Check:
    def __init__(self): self.rows = []; self.worst = OK
    def add(self, name, status, detail):
        self.rows.append((name, status, detail))
        if status == FAIL or (status == WARN and self.worst == OK):
            self.worst = FAIL if status == FAIL else WARN
        print(f"  [{status:^4}] {name:34s} {detail}", flush=True)
    def failed(self): return self.worst == FAIL


def sh(cmd, timeout=20):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True,
                              timeout=timeout).stdout.strip()
    except Exception as e:
        return f"<error: {e}>"


# ---------------------------------------------------------------- phase 1: host
def kernel_tai():
    class TX(ctypes.Structure):
        _fields_ = ([("modes", ctypes.c_int)] + [(f"a{i}", ctypes.c_long) for i in range(4)] +
                    [("status", ctypes.c_int)] + [(f"b{i}", ctypes.c_long) for i in range(8)] +
                    [("shift", ctypes.c_int)] + [(f"c{i}", ctypes.c_long) for i in range(5)] +
                    [("tai", ctypes.c_int), ("pad", ctypes.c_int * 11)])
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    t = TX(); libc.adjtimex(ctypes.byref(t))
    return t.tai


def leapfile_tai():
    """The AUTHORITATIVE current TAI-UTC, from the box's own leapfile -- not from memory."""
    for p in ("/var/lib/ntpsec/leap-seconds.list", "/usr/share/zoneinfo/leap-seconds.list"):
        if os.path.exists(p):
            last = [l.split() for l in open(p) if l.strip() and not l.startswith("#")]
            if last: return int(last[-1][1]), p
    return None, None


def phase1_host(c, ptp="/dev/ptp0", iface_pins="/sys/class/ptp/ptp0/pins"):
    print("\nPHASE 1 -- HOST PRECONDITIONS (changes nothing)\n")

    # --- the 37 s trap, checked against the leapfile rather than a constant -------
    want, src = leapfile_tai()
    tai = kernel_tai()
    if want is None:
        c.add("kernel TAI offset", WARN, f"tai={tai}, no leapfile found to check it against")
    elif tai == 0:
        c.add("kernel TAI offset", FAIL,
              f"tai=0 -- NOT SET.  ts2phc must not run; it would lock to the wrong second.")
    elif tai != want:
        c.add("kernel TAI offset", FAIL, f"tai={tai} but {os.path.basename(src)} says {want}")
    else:
        c.add("kernel TAI offset", OK, f"tai={tai} s, matches {os.path.basename(src)}")

    # --- PHC on the right second --------------------------------------------------
    out = sh(f"phc_ctl {ptp} cmp 2>&1 || sudo phc_ctl {ptp} cmp 2>&1")
    m = re.search(r"offset from CLOCK_REALTIME is (-?\d+)ns", out)
    if not m:
        c.add("PHC vs REALTIME", WARN, f"could not read: {out[:60]}")
    else:
        # phc_ctl prints REALTIME-PHC, i.e. the OPPOSITE sign to PHC-REALTIME.
        phc_minus_real = -int(m.group(1)) / 1e9
        err = abs(phc_minus_real - (want or TAI_EXPECTED))
        c.add("PHC vs REALTIME", OK if err < 0.002 else FAIL,
              f"PHC-REALTIME = {phc_minus_real:+.6f} s (want +{want or TAI_EXPECTED})")

    # --- WHICH servo owns the clock.  Nothing logs this. --------------------------
    servos = {n: sh(f"pgrep -c -x {n}") for n in ("ts2phc", "phc2sys", "chronyd")}
    servos["tm2servo"] = sh("pgrep -c -f '[t]m2servo.py'")
    live = [n for n, v in servos.items() if v.isdigit() and int(v) > 0]
    if len(live) == 0:
        c.add("PHC servo", FAIL, "NOTHING is steering the PHC")
    elif len(live) > 1:
        c.add("PHC servo", FAIL, f"MORE THAN ONE steering the PHC: {', '.join(live)}")
    else:
        c.add("PHC servo", OK, f"{live[0]} (and only it)")

    # --- ts2phc health is RECENT LOG OUTPUT, never systemctl ----------------------
    if "ts2phc" in live:
        log = sh("journalctl -u ts2phc -n 1 --no-pager -o short-unix 2>/dev/null")
        m = re.match(r"(\d+)", log)
        age = time.time() - int(m.group(1)) if m else 1e9
        off = re.search(r"offset\s+(-?\d+)", log)
        c.add("ts2phc liveness", OK if age < 10 else FAIL,
              f"last log line {age:.0f} s ago" + (f", offset {off.group(1)} ns" if off else ""))

    # --- USB power.  A browning-out dongle does not error, it returns bad data ----
    thr = sh("vcgencmd get_throttled")
    oc = sh("dmesg 2>/dev/null | grep -ci over-current") or "?"
    bits = int(thr.split("=")[1], 16) if "=" in thr and "0x" in thr else -1
    detail = f"{thr}, over-current events {oc}"
    if bits == 0 and oc == "0":
        c.add("USB power", OK, detail)
    elif bits & 0x1:
        c.add("USB power", FAIL, detail + "  <- UNDER-VOLTAGE NOW")
    else:
        c.add("USB power", WARN, detail + "  <- has occurred since boot")

    cap = sh("vcgencmd get_config usb_max_current_enable")
    c.add("USB current cap", OK if cap.endswith("=1") else WARN,
          f"{cap or 'unknown'}  ({'1.6 A' if cap.endswith('=1') else '600 mA across ALL ports'})")

    don = [l for l in sh("lsusb").splitlines() if "2838" in l]
    c.add("dongles enumerated", OK if don else FAIL, f"{len(don)} RTL2838 present")

    # --- pins, as found ------------------------------------------------------------
    pins = {}
    if os.path.isdir(iface_pins):
        for p in sorted(os.listdir(iface_pins)):
            pins[p] = open(os.path.join(iface_pins, p)).read().strip()
        names = {"0": "NONE", "1": "EXTTS", "2": "PEROUT", "3": "PHYSYNC"}
        desc = "  ".join(f"{k}={names.get(v.split()[0], '?')}" for k, v in pins.items())
        # SDP0 (PPS out) and SDP1 (comb out) NONE is the post-reboot state, and it is the
        # exact condition that cost a night on 2026-09-20: nothing errors, the analysis
        # just fits noise.  Phase 2 arms them; until it has, this is not "clear to run".
        unarmed = [k for k, v in pins.items()
                   if k in ("SDP0", "SDP1") and v.split()[0] == "0"]
        c.add("SDP pins as found", WARN if unarmed else OK,
              desc + (f"   <- {'/'.join(unarmed)} UNARMED, phase 2 required" if unarmed else ""))
    return pins


# ---------------------------------------------------------- phase 2: arm + prove
def phase2_arm_and_prove(c, capture_short, capture_long, rate, dev, comb_hz, sudo=True):
    print("\nPHASE 2 -- ARM, THEN PROVE FROM THE RF (an armed pin is not a signal)\n")
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import comb_arm_guard, require_signals
    # ABSOLUTE path: require_signals shells out to sdpout.py by name, so a bare name
    # silently requires CWD == tools/.  Bob hit this on combmeter at the bench; the same
    # defect was in here, because I fixed the copy and not the original.
    sdpout = os.path.join(here, "sdpout.py")

    try:
        comb_arm_guard.assert_armable(comb_hz)
        c.add(f"comb {comb_hz/1000:g} kHz realisable", OK, "2^c*5^d with c<=8")
    except Exception as e:
        c.add(f"comb {comb_hz/1000:g} kHz realisable", FAIL, str(e)[:70]); return None

    # THE TWO CHECKS NEED DIFFERENT BLOCK LENGTHS AND CANNOT SHARE ONE CAPTURE.
    # The comb loses coherence past ~0.9 s, so a short block scores it best; `pps_sigma`
    # folds at the dongle half-second and REFUSES anything under 2.4 s. Running both off
    # one 0.5 s capture failed the PPS arm with "need >= 2.4 s" after the comb had already
    # PROVED -- a real result thrown away by a block length.
    rep = {}
    for label, kw, cap in (("comb", dict(need_pps=False), capture_short),
                           ("pps", dict(need_comb=False), capture_long)):
        try:
            r = require_signals.require_comb_pps(cap, rate, dev=dev, comb_hz=comb_hz,
                                                 sdpout=sdpout, sudo=sudo, **kw)
            rep.update(r)
            for k, v in r.items():
                c.add(f"{k} proved in the RF", OK,
                      f"delta {v['delta']:+.2f}, bracket drift {v['drift']:.2f}")
        except Exception as e:
            c.add(f"{label} proved in the RF", FAIL, f"{type(e).__name__}: {str(e)[:58]}")
    return rep or None


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host-only", action="store_true", help="phase 1 only; touches nothing")
    ap.add_argument("--ptp", default="/dev/ptp0")
    ap.add_argument("--comb-hz", type=float, default=32000.0)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--capture-mod", help="module exposing capture(n)->complex array")
    ap.add_argument("--radio", help="radiolock resource, e.g. rtl-BBG1 -- prerun takes the "
                                    "lock and builds the capture adapter itself")
    ap.add_argument("--rtl-index", type=int, default=0)
    ap.add_argument("--freq", type=float, default=10e6, help="tune for the proof capture")
    ap.add_argument("--direct", type=int, default=2, help="direct-sampling branch (2 = Q)")
    ap.add_argument("--who", default="prerun")
    ap.add_argument("--proof-secs", type=float, default=0.5,
                    help="block length for each toggle arm; the comb needs ~0.9 s before "
                         "coherence is lost, so 0.5 s is inside the processing-gain window")
    ap.add_argument("--pps-secs", type=float, default=5.0,
                    help="block length for the PPS arm. The parity gate needs the 1 Hz "
                         "harmonics RESOLVED, and LONGER IS NOT BETTER. Measured null at "
                         "10 MHz: 3 s overlaps and discriminates nothing (armed +5.9 vs "
                         "disarmed +5.6); 5 s gives null +2.34 sd 0.65 with a 37.0 dB "
                         "margin; 8 s gives null +5.30 sd 1.37 and only 33.5 dB. 5 s is "
                         "the sweet spot in both directions")
    ap.add_argument("--out", help="write the provenance JSON here")
    a = ap.parse_args()

    c = Check()
    print("=" * 78); print("PRE-RUN PROCEDURE"); print("=" * 78)
    pins_before = phase1_host(c, a.ptp)

    proof = None
    if not a.host_only:
        if not (a.capture_mod or a.radio):
            c.add("phase 2", WARN,
                  "skipped: give --radio <resource> (or --capture-mod), or --host-only")
        elif c.failed():
            c.add("phase 2", FAIL, "SKIPPED -- fix the host failures first")
        elif a.radio:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from radiolock import radio
            import rtldirect
            # The lock is held across the WHOLE proof, because the proof TOGGLES the
            # injector: another agent capturing mid-toggle gets a block with no comb
            # and no error.  One holder per radio -- see agent-handoff-gotchas.
            # THE COMB LOCK IS NOT OPTIONAL HERE. Phase 2 toggles SDP1, which is
            # BENCH-WIDE: it feeds the splitter reaching every dongle, so holding a
            # receiver lock protects the receiver and nobody else's premise. On
            # 2026-09-22 this tool -- holding only the receiver lock -- disarmed and
            # re-armed the comb underneath a live two-hour twofreq run on the OTHER
            # dongle, four times, and nothing errored anywhere. combmeter took the comb
            # lock; this did not, because I added it to the copy and not the original.
            with radio(a.who, what="prerun proof", resource=a.radio), \
                 radio(a.who, what="prerun toggles SDP1 (bench-wide)", device="comb"):
                dev = rtldirect.Rtl(index=a.rtl_index, rate=a.rate, freq=a.freq,
                                    direct=a.direct)
                try:
                    # require_signals calls capture() with NO arguments -- it decides
                    # the block length itself so every toggle arm is identical.
                    ns = int(a.rate * a.proof_secs)
                    nl = int(a.rate * max(a.pps_secs, 5.0))
                    proof = phase2_arm_and_prove(
                        c, lambda: dev.capture(ns)[0], lambda: dev.capture(nl)[0],
                        a.rate, a.ptp, a.comb_hz)
                finally:
                    dev.close()
        else:
            mod = __import__(a.capture_mod)
            proof = phase2_arm_and_prove(c, mod.capture, a.rate, a.ptp, a.comb_hz)

    pins_after = {}
    if os.path.isdir(f"/sys/class/ptp/{os.path.basename(a.ptp)}/pins"):
        d = f"/sys/class/ptp/{os.path.basename(a.ptp)}/pins"
        pins_after = {p: open(os.path.join(d, p)).read().strip() for p in sorted(os.listdir(d))}

    print("\n" + "=" * 78)
    verdict = ("FAIL -- do not start the run" if c.failed() else
               "clear to run" if c.worst == OK else
               "NOT clear -- warnings above must be resolved (phase 2 arms the pins)")
    print(f"VERDICT: {verdict}")
    print("=" * 78)

    prov = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "host": os.uname().nodename, "verdict": c.worst,
            "pins_before": pins_before, "pins_after": pins_after,
            "comb_hz": a.comb_hz, "rf_proof": proof,
            "checks": [{"name": n, "status": s, "detail": d} for n, s, d in c.rows]}
    if a.out:
        json.dump(prov, open(a.out, "w"), indent=2)
        print(f"provenance -> {a.out}   (embed this ALONGSIDE the data)")
    return 1 if c.failed() else 0


if __name__ == "__main__":
    sys.exit(main())
