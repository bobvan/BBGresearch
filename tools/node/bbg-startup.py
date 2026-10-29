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
import ctypes, os, re, struct, subprocess, sys, time, termios

PTP = "/dev/ptp0"
GNSS = "/dev/serial/by-id/usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00"
TAI_UTC = 37.0
# Where sdpout.py and tm2servo.py live (2026-10-29, installing on MadHat): /home/bob/tools on both hosts holds September
# copies, while the deployed tree is ~/bbg/prod/tools. Set BBG_TOOLS in the unit to pick the deployed one; the default
# is unchanged so NewHat behaves as before.
TOOLS = os.environ.get("BBG_TOOLS", "/home/bob/tools")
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
    """Is there a TRUSTWORTHY BOUND on the system clock's gross error?

    ⚠ THIS NO LONGER GATES ON `timedatectl NTPSynchronized`, AND THAT IS A BUG FIX, NOT A
    RELAXATION. MEASURED on NewHat 2026-09-30: that flag reports the INVERSE of the kernel's
    STA_UNSYNC bit, and the kernel clears STA_UNSYNC only when ntpd reports a small maxerror.
    On a host whose only reachable sources are WAN NTS peers with ~55 ms jitter, maxerror
    starts at ntp's 16 s MAXDISPERSE ceiling and comes down only slowly (read directly at
    one instant: adjtimex status=0x0041, STA_PLL set AND STA_UNSYNC set, maxerror
    16,000,000 us).

    ⚠ CORRECTED: an earlier version of this comment said the flag "can NEVER become true".
    That was WRONG -- extrapolating one snapshot of maxerror into a structural impossibility.
    Measured afterwards on the same host: it DID clear, at 556 s of ntpd uptime, maxerror
    falling to 42,817 us and status to 0x2001 with STA_UNSYNC clear. The real shape is a
    RACE THE GATE NARROWLY LOSES: this host needs ~560-620 s, and a 600 s budget measured
    from ~13 s after ntpd starts is a coin flip. On the cold boot it lost -- timed out at
    the full 600 s and left the node undisciplined, pins NONE, PHC 15.9 days stale, unit
    failed. A coin-flip gate on a deployed node is still unfit; and the deeper objection is
    untouched, because timedatectl reports the KERNEL's confidence in SUB-MS DISCIPLINE,
    which is not the question this gate asks.

    What we ask instead is the question the gate actually needs answered -- "is my clock
    bounded, so it is safe to authorise ONE step?" -- via peer agreement (`ntsgate`,
    formulation from the homelab's ntp agent): >=4 reachable NTS peers agreeing within a
    generous window, median-based so one falseticker cannot drag it, and high-delay peers
    trimmed on UNCERTAINTY rather than on their opinion.

    ⚠ A PASS HERE STILL DOES NOT MEAN THE CLOCK IS RIGHT -- it means the error is measurable
    and bounded. `decide()` remains the thing that refuses, and its GNSS cross-check is
    unchanged and still does the real work of catching a wrong second.
    """
    # ntpd's OWN state, logged for the record. leap 11 = unsynchronised alarm.
    leap = None
    try:
        rv = subprocess.run(["ntpq", "-c", "rv 0 leap,offset"],
                            capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"leap=(\d+)", rv)
        leap = m.group(1) if m else None
    except Exception:
        pass
    try:
        td = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                            capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        td = "?"

    try:
        sys.path.insert(0, "/home/bob")
        import ntsgate
        ok, m_ms, bound_ms, d = ntsgate.measure()
    except Exception as e:
        log("  gate: ntsgate unavailable (%s) -- FALLING BACK to timedatectl" % e)
        return td == "yes"

    log("  gate: ntsgate ok=%s  clock error %s  bounded +/-%s  agreeing=%d  "
        "[ntpd leap=%s, timedatectl=%s, logged not gated]"
        % (ok, "n/a" if m_ms is None else "%+.1f ms" % m_ms,
           "n/a" if bound_ms is None else "%.0f ms" % bound_ms,
           d.get("n_agree", 0), leap, td))
    for note in d.get("notes", []):
        log("  gate: " + note)
    return bool(ok)

def gnss_utc(dev, secs):
    """Minimal NAV-PVT reader: returns the first valid (date+time) UTC as a unix float, or None."""
    try:
        fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except OSError:
        return None
    # ⚠ FULL RAW MODE. The first version disabled ECHO only and left CANONICAL mode on, so
    # reads waited for a line terminator that binary UBX never sends: NAV-PVT was arriving at
    # 5 messages per 12 s and the reader saw nothing, so the GNSS cross-check silently fell back
    # to SINGLE-SOURCE with a 24-SV 3D fix at tAcc 26 ns available. A safety gate that degrades
    # silently is worse than one that fails, so this is the fix, not a workaround.
    try:
        a = termios.tcgetattr(fd)
        a[0] &= ~(termios.IXON | termios.IXOFF | termios.ICRNL | termios.INLCR | termios.IGNCR
                  | termios.BRKINT | termios.INPCK | termios.ISTRIP)
        a[1] &= ~termios.OPOST
        a[2] = (a[2] & ~(termios.CSIZE | termios.PARENB)) | termios.CS8
        a[3] &= ~(termios.ECHO | termios.ECHONL | termios.ICANON | termios.ISIG | termios.IEXTEN)
        a[6][termios.VMIN] = 0
        a[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a)
    except (termios.error, OSError):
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
    p = subprocess.run([sys.executable, os.path.join(TOOLS, "sdpout.py"), PTP, "perout", "--pin", str(pin),
                        "--chan", str(chan), "--freq", str(hz), "--align"], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("arming SDP%d failed:\n%s%s" % (pin, p.stdout, p.stderr))

# ------------------------------------------------------------------ main
def fine_step_then_arm_comb(run=subprocess.run, armf=None):
    """The TM2 fine step, then SDP1 -- armed on EVERY path (Caleb, 2026-10-29).  A non-zero return was already handled,
    but run(timeout=180) RAISES TimeoutExpired when tm2servo hangs (no TM2: antenna out, port busy), and an uncaught raise
    would exit before the comb is armed and leave SDP1 at func=NONE -- undefined (RULE 2), the cold-boot state this unit
    exists to prevent.  Returns True if the fine step completed."""
    armf = arm if armf is None else armf
    done = False
    try:
        p = run([sys.executable, os.path.join(TOOLS, "tm2servo.py"), PTP, GNSS, "step"],
                capture_output=True, text=True, timeout=180)
        for line in (p.stdout + p.stderr).strip().split("\n"):
            if line.strip():
                log("  step: " + line.strip())
        done = p.returncode == 0
        if not done:
            log("fine-step did not complete; the loop will pull in from the pulse offset instead")
    except subprocess.TimeoutExpired:
        log("fine-step TIMED OUT after 180 s (no TM2? antenna out or port busy); the loop will pull in instead")
    except Exception as e:
        log("fine-step FAILED (%s: %s); the loop will pull in instead" % (type(e).__name__, e))
    armf(1, 1, 32000)
    log("SDP1 32 kHz comb armed with --align AFTER the last step  (RULE 1: prove both from the RF separately)")
    return done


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
    # ORDER (Caleb, 2026-10-29): a PHC STEP kills the FREQUENCY-mode PEROUT (the SDP1 comb) while sysfs still reads 2 1,
    # and the target-time SDP0 PPS survives it (RULE 1, measured 2026-09-28).  The fine step needs TM2, which needs SDP0's
    # edges, so: coarse step -> arm SDP0 -> TM2 fine step -> arm SDP1 LAST, after the last step, by construction.
    arm(0, 0, 1)
    log("SDP0 1 Hz PPS armed with --align (target-time mode: survives the fine step)")

    # ⚠ THE FOURTH STEP, WHICH THE FIRST VERSION OMITTED. The documented order (2026-09-28) is
    # step to an integer UTC offset -> arm with --align -> FINE-STEP from TM2 -> close the loop.
    # ⚠ MISLABEL CORRECTED 2026-09-30 (Bob: "maybe double digit ns, but nothing larger should be
    # uncorrected"). This comment used to read "the TM2 phase still carries the SDP0 pulse-path
    # delay (~4-6 ms)". That is WRONG BY SIX ORDERS OF MAGNITUDE and the name is wrong too: the
    # measured SDP0 pulse-path delay is **+19 +/- 20 ns** (comb-period-must-divide-one-second), and
    # 10 ms of coax would be ~2000 km. The comment was then repeated in a report as though it were
    # a measurement of that term -- a mislabelled comment seeding a wrong description, which is the
    # same failure as the stale "pool entries count towards maxclock" comment found the same night.
    #
    # WHAT THE MS-SCALE RESIDUAL ACTUALLY IS: the NTS ERROR THE COARSE STEP INHERITED. The coarse
    # step sets PHC = REALTIME + 37, and REALTIME is ntpsec's estimate -- good to tens of ms on
    # WAN NTS peers, not to ns. TM2 then measures the PHC against the GNSS PPS and sees that error.
    # MEASURED on the 2026-09-30 21:46Z cold boot: ntsgate put the clock at +14.6 ms at the gate;
    # TM2 read +9.862 ms; the fine-step removed it; TM2 now sits at +185..+206 ns with
    # PHC - REALTIME = +36.9988 s, where the 1.2 ms is REALTIME's OWN residual, not the PHC's.
    #
    # So THIS STEP IS WHAT MAKES THE PHC GNSS-ACCURATE RATHER THAN NTS-ACCURATE -- ms to sub-us.
    # For a 20 ns product that is not a nicety, it is the step that makes the number possible, and
    # its magnitude will differ every boot with whatever offset ntpsec happens to carry.
    # Without the fine-step, `run` tries to servo that ms-scale error out, and
    # `run` tries to servo that out: measured a -242 ppm excursion and multi-ms ringing on a
    # delay-limited loop. With it, the loop started at 3.5 us and walked monotonically in.
    # `step` needs the serial port to itself, so nothing may hold it here.
    log("fine-step from TM2 (removes the NTS error the coarse step inherited -- GNSS-latched)")
    fine_step_then_arm_comb()

    # DAEMON MODE (2026-10-05): when this host has /etc/bbg/bbgld.env, bbgld owns the PHC from here (charter rules.md:
    # a host is in ad-hoc mode OR daemon mode, never both).  This script still does the boot's ONE step and the arming --
    # the order above is unchanged -- and then EXITS, so bbgld.service (After=bbg-startup.service, which is a oneshot)
    # starts on a PHC that is already GNSS-accurate.  servosup is NOT launched: two steerers on one PHC is the
    # 2026-09-30 failure, and bbgld's own steer guard would refuse to start against tm2servo anyway.
    if os.path.exists("/etc/bbg/bbgld.env"):
        log("daemon mode (/etc/bbg/bbgld.env present): PHC stepped and armed; exiting so bbgld.service takes it")
        return 0
    log("handing to servosup.sh (frequency-only from here; no further steps)")
    # ⚠ UNDER flock, so a supervisor already running is not duplicated. Two servos on one PHC
    # each apply their own correction and the loop appears wildly unstable -- observed tonight,
    # 4 processes on one clock. And NEVER `rm` the lock file to "reset" it: a fresh file is a
    # fresh inode, the old holder's lock no longer conflicts, and the exclusion silently stops
    # working. That is how the duplicates arose.
    os.execv("/usr/bin/flock", ["/usr/bin/flock", "-n", "/home/bob/.servosup.lock",
                                "/bin/bash", "/home/bob/servosup.sh"])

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
        # FIRED (Caleb, 2026-10-29): a hung fine step must still arm SDP1; and a clean one too (the compliant case)
        def _hang(*a, **k): raise subprocess.TimeoutExpired(a[0], 180)
        class _P: returncode, stdout, stderr = 0, "ok", ""
        for lbl, runner in (("fine-step TIMEOUT", _hang), ("fine-step OK", lambda *a, **k: _P())):
            armed = []
            fine_step_then_arm_comb(run=runner, armf=lambda *a: armed.append(a))
            ok_ = armed == [(1, 1, 32000)]
            if not ok_: bad += 1
            print("  %s %-18s -> SDP1 armed %s" % ("OK " if ok_ else "***", lbl, armed))
        for kw, want, lbl in cases:
            got, why = decide(**kw)
            flag = "OK " if got == want else "***"
            if got != want: bad += 1
            print("  %s %-18s -> %-6s  %s" % (flag, lbl, got, why[:70]))
        print("  selftest %s" % ("PASS" if not bad else "FAIL (%d)" % bad))
        sys.exit(1 if bad else 0)
    sys.exit(main())
