#!/usr/bin/env python3
"""bbg-startup -- bring a PoC clock's PHC up ONCE at boot, then hand it to the servo supervisor.

Bob, 2026-09-30: whoever OWNS the PHC may step it, ONCE at startup. Until bbgld exists the
owner on NewHat is tm2servo under servosup.sh, and this is its startup. It embodies the order
that cost two comb discontinuities on 09-28 when done the other way round:

    verify the time source  ->  step the PHC onto TAI (integer offset)  ->  arm both PEROUTs
    with --align  ->  hand to the servo (frequency-only from here on)

And Bob's rule for the RTC: even with a coin cell fitted, ASSUME IT CAN BE CORRUPTED and check
it skeptically against trusted external references (GNSS, NTP over NTS). So the system clock is
never stepped FROM; it is stepped from only after NTS says it is synchronized AND, where a GNSS
fix is available, GNSS UTC agrees with it. Disagreement REFUSES -- the node stays undisciplined
and says so, rather than serving a clean-looking wrong second (the wrong-second trap, which on
09-28 was 13 days wide).

Run as root. Idempotent: re-running re-steps, which is exactly what a second boot needs.
"""
import ctypes, os, struct, subprocess, sys, time, termios

PTP = "/dev/ptp0"
GNSS = "/dev/serial/by-id/usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00"
TAI_UTC = 37.0
NTS_WAIT_S = 600
GNSS_LISTEN_S = 30
AGREE_S = 2.0

def log(msg):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "  " + msg, flush=True)

# ------------------------------------------------------------------ the decision, PURE so it can be fired
def decide(nts_synced, gnss_utc, realtime, agree_s=AGREE_S):
    """Return ('step', reason) | ('refuse', reason). gnss_utc is None when no valid fix was seen."""
    if not nts_synced:
        return ("refuse", "NTS never reported synchronized; nothing trustworthy to step from")
    if gnss_utc is None:
        return ("step", "NTS synchronized; GNSS unavailable -- SINGLE-SOURCE, flagged, no cross-check possible")
    d = realtime - gnss_utc
    if abs(d) > agree_s:
        return ("refuse", "NTS-synced system clock disagrees with GNSS UTC by %+.3f s (> %.1f s): "
                          "REFUSING to step, PHC left undisciplined" % (d, agree_s))
    return ("step", "NTS synchronized and GNSS UTC agrees to %+.3f s" % d)

# ------------------------------------------------------------------ sources
def nts_synced():
    try:
        out = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        return out == "yes"
    except Exception:
        return False

def gnss_utc(dev, secs):
    """Minimal NAV-PVT reader: returns the first valid (date+time) UTC as a unix float, or None."""
    try:
        fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        attr = termios.tcgetattr(fd); attr[3] &= ~termios.ECHO; termios.tcsetattr(fd, termios.TCSANOW, attr)
    except termios.error:
        pass
    buf = b""; end = time.time() + secs
    try:
        while time.time() < end:
            try: buf += os.read(fd, 4096)
            except BlockingIOError: time.sleep(0.05); continue
            while True:
                i = buf.find(b"\xb5\x62")
                if i < 0 or len(buf) - i < 8: break
                ln = struct.unpack("<H", buf[i+4:i+6])[0]
                if len(buf) - i < 8 + ln: break
                cls, mid = buf[i+2], buf[i+3]; pl = buf[i+6:i+6+ln]; buf = buf[i+8+ln:]
                if (cls, mid) == (0x01, 0x07) and len(pl) >= 92:
                    year, = struct.unpack("<H", pl[4:6]); mon, day, hh, mm, ss = pl[6], pl[7], pl[8], pl[9], pl[10]
                    valid = pl[11]; fixType = pl[20]
                    if (valid & 0b11) == 0b11 and fixType in (2, 3, 4, 5):
                        import calendar
                        return float(calendar.timegm((year, mon, day, hh, mm, ss, 0, 0, 0)))
    finally:
        os.close(fd)
    return None

# ------------------------------------------------------------------ PHC
class TS(ctypes.Structure): _fields_ = [("s", ctypes.c_long), ("ns", ctypes.c_long)]
_rt = ctypes.CDLL("librt.so.1", use_errno=True)

def phc_step_to_tai():
    fd = os.open(PTP, os.O_RDWR); clkid = ((~fd) << 3) | 3
    now = time.time(); time.sleep(1.0 - (now % 1.0) + 0.002)          # land just after a second tick
    tgt = time.time() + TAI_UTC
    ts = TS(); ts.s = int(tgt); ts.ns = int((tgt - int(tgt)) * 1e9)
    if _rt.clock_settime(ctypes.c_int(clkid), ctypes.byref(ts)):
        raise OSError(ctypes.get_errno(), "clock_settime(PHC)")
    t = TS(); _rt.clock_gettime(ctypes.c_int(clkid), ctypes.byref(t))
    return (t.s + t.ns / 1e9) - time.time()

def arm(pin, chan, hz):
    p = subprocess.run([sys.executable, "/home/bob/tools/sdpout.py", PTP, "perout", "--pin", str(pin),
                        "--chan", str(chan), "--freq", str(hz), "--align"], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("arming SDP%d failed:\n%s%s" % (pin, p.stdout, p.stderr))

# ------------------------------------------------------------------ main
def main():
    log("bbg-startup: waiting up to %d s for NTS" % NTS_WAIT_S)
    t0 = time.time(); ok = False
    while time.time() - t0 < NTS_WAIT_S:
        if nts_synced(): ok = True; break
        time.sleep(10)
    log("NTS synchronized: %s" % ok)
    g = gnss_utc(GNSS, GNSS_LISTEN_S) if ok else None
    rt = time.time()
    log("GNSS UTC: %s   REALTIME: %.3f" % (("%.0f" % g) if g else "unavailable", rt))
    verdict, why = decide(ok, g, rt)
    log("DECISION: %s -- %s" % (verdict.upper(), why))
    if verdict != "step":
        log("PHC NOT stepped, PEROUTs NOT armed, servo NOT started. Node is UNDISCIPLINED and this is deliberate.")
        return 2
    off = phc_step_to_tai()
    log("PHC stepped: PHC - REALTIME = %+.6f s (want +%.0f)" % (off, TAI_UTC))
    if abs(off - TAI_UTC) > 0.005:
        log("REFUSING: post-step offset off by %+.3f s -- not arming, not serving" % (off - TAI_UTC)); return 3
    arm(1, 1, 32000); arm(0, 0, 1)
    log("PEROUTs armed with --align: SDP1 32 kHz comb, SDP0 1 Hz PPS  (RULE 1: prove from the RF separately)")
    log("handing to servosup.sh (frequency-only from here; no further steps)")
    os.execv("/bin/bash", ["/bin/bash", "/home/bob/servosup.sh"])

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        cases = [
            (dict(nts_synced=False, gnss_utc=None,   realtime=1e9),      "refuse", "no NTS"),
            (dict(nts_synced=True,  gnss_utc=None,   realtime=1e9),      "step",   "NTS only, flagged"),
            (dict(nts_synced=True,  gnss_utc=1e9,    realtime=1e9+0.4),  "step",   "agree 0.4 s"),
            (dict(nts_synced=True,  gnss_utc=1e9,    realtime=1e9+5.0),  "refuse", "disagree 5 s"),
            (dict(nts_synced=True,  gnss_utc=1e9,    realtime=1e9-1138038), "refuse", "the 13-day case"),
        ]
        bad = 0
        for kw, want, lbl in cases:
            got, why = decide(**kw)
            flag = "OK " if got == want else "***"
            if got != want: bad += 1
            print("  %s %-18s -> %-6s  %s" % (flag, lbl, got, why[:70]))
        print("  selftest %s" % ("PASS" if not bad else "FAIL (%d)" % bad))
        sys.exit(1 if bad else 0)
    sys.exit(main())
