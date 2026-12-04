#!/usr/bin/env python3
"""tm2servo -- steer an i210 PHC from the phase error a GNSS receiver reports for our own PPS.

THE LOOP.  SDP0 emits a 1 Hz PEROUT into the receiver's EXTINT.  The receiver time-marks that
edge against GNSS and reports it as UBX-TIM-TM2.  Phase error = (tow of rising edge) mod 1 s,
signed.  A PI servo drives the PHC's frequency to hold that at zero.

LIFTED FROM PePPAR-Fix, with thanks -- their answers saved a week:
  * PIServo below is scripts/peppar_fix/servo.py verbatim (47 lines, zero project imports),
    including the integral pre-load that makes a glide-slope handoff bumpless.
  * The one-sided late-edge filter is their ExtintLateEdgeFilter design, including the
    load-bearing escape hatch: after N consecutive rejects, FORCE-ACCEPT and re-baseline.
    A persistent late offset is a real phase step, and a filter that can blind the sole
    observer forever is worse than the artifact it removes.
  * Their LQR result, which is why this is a PI: a 10x change in LQR phase gain moved
    TDEV(100 s) from 187 ps to 172 ps.  The control law was not the lever; EKF process
    noise, innovation gating and anti-windup slew were.

THREE THINGS THIS GUARDS AGAINST, each because somebody already got bitten:

  1. SQUELCH -- **THE GATE BELOW DOES NOT WORK.  MEASURED 2026-09-20, antenna pull.**
     The premise was right: the receiver does keep time-marking on a dead fix.  The gate
     was wrong.  Over six minutes with the antenna physically disconnected the TIM-TM2
     flags did not change by a single BIT -- flags=0xF5, timeBase=2 (UTC), valid=1,
     identical to the locked state, zero squelched samples.  `timeBase == UTC and valid`
     is INERT on a ZED-X20P: it is not merely insufficient, it never fires at all.

     `accEst` is the field that responds -- 30 -> 127 ns over those six minutes, monotonic,
     and the only thing in the message that moved.  It is GRADED, not boolean.

     The gate is left in place because it still checks message validity, which is all it
     ever actually tested.  It is NOT a fix-loss detector and must not be relied on as one.

     And squelching is not obviously right even when you can detect the loss: following the
     fix-less receiver beat coasting by 20x here (66 ns RMS vs 1306 ns over six minutes),
     because the GNSS module has a TCXO and this NIC has a plain XO.  The decision is a
     COMPARISON between two degrading sources and inverts on hardware with a better local
     oscillator.  See docs/measurements/2026-09-20-antenna-pull-extint-squelch.md.
  2. RINGING.  A receiver's EXTINT input-shaping network can ring below logic-low and
     re-cross, producing a spurious LATE edge that wins by last-write-wins.  Measured on an
     F9P: 425 ns fixed delay, +180-400 ns spurious edges, 24.8% of edges, 308 us excursion
     when EXTINT was the sole observer.  Clean on an F9T.  Unknown on the ZED-X20P.
     The tell is that spurious edges are STRICTLY ONE-DIRECTIONAL -- 169 late / 0 early.
  3. STEP FROM PPS, NOT FROM A SYSTEM-CLOCK READ.  `phc_ctl set` carries the write latency
     into the phase; ours showed up as 34 ms of offset that was never a clock error at all.
     The TM2 phase IS the hardware-latched truth, so step by what TM2 says.

Usage:
  tm2servo.py <ptpdev> <serial> gain            -- measure the sign and gain of adjfine
  tm2servo.py <ptpdev> <serial> step            -- step once by the TM2-measured phase, verify
  tm2servo.py <ptpdev> <serial> run [secs]      -- close the loop
"""
import collections, ctypes, fcntl, os, select, struct, sys, termios, time

# ---------------------------------------------------------------- PHC frequency control
ADJ_FREQUENCY, ADJ_SETOFFSET, ADJ_NANO = 0x0002, 0x0100, 0x2000

# TIM-TM2 accEst sanity bound, nanoseconds.  A sample is used only if the receiver says
# valid, the time base is traceable (GNSS or UTC), and accEst is at or under this.  See the
# squelch comment in tm2_stream: this is a SANITY BOUND, not a fix-loss detector.  Override
# with TM2_ACC_MAX_NS in the environment when characterising a degraded antenna.
ACC_MAX_NS = int(os.environ.get("TM2_ACC_MAX_NS", "1000"))

class Timex(ctypes.Structure):
    _fields_ = [("modes", ctypes.c_uint), ("offset", ctypes.c_long), ("freq", ctypes.c_long),
                ("maxerror", ctypes.c_long), ("esterror", ctypes.c_long), ("status", ctypes.c_int),
                ("constant", ctypes.c_long), ("precision", ctypes.c_long),
                ("tolerance", ctypes.c_long), ("time_sec", ctypes.c_long),
                ("time_usec", ctypes.c_long), ("tick", ctypes.c_long), ("ppsfreq", ctypes.c_long),
                ("jitter", ctypes.c_long), ("shift", ctypes.c_int), ("stabil", ctypes.c_long),
                ("jitcnt", ctypes.c_long), ("calcnt", ctypes.c_long), ("errcnt", ctypes.c_long),
                ("stbcnt", ctypes.c_long), ("tai", ctypes.c_int), ("pad", ctypes.c_int * 11)]

_libc = ctypes.CDLL("libc.so.6", use_errno=True)

class Timespec(ctypes.Structure):
    _fields_ = [("tv_sec", ctypes.c_long), ("tv_nsec", ctypes.c_long)]

class Phc:
    def __init__(self, dev):
        self.fd = os.open(dev, os.O_RDWR)
        self.clkid = ((~self.fd) << 3) | 3
    def _adj(self, tx):
        r = _libc.clock_adjtime(self.clkid, ctypes.byref(tx))
        if r < 0:
            raise OSError(ctypes.get_errno(), "clock_adjtime failed")
        return r
    def set_freq_ppb(self, ppb):
        tx = Timex(); tx.modes = ADJ_FREQUENCY
        tx.freq = int(round(ppb * 65536.0 / 1000.0))    # scaled ppm
        self._adj(tx)
    def get_freq_ppb(self):
        tx = Timex(); self._adj(tx)
        return tx.freq * 1000.0 / 65536.0
    sign = None                                          # +1 plain, -1 inverted: MEASURED once per PROCESS, cached
    def _adjoffset_raw(self, ns):
        tx = Timex(); tx.modes = ADJ_SETOFFSET | ADJ_NANO
        s = int(ns // 1_000_000_000); r = int(ns - s * 1_000_000_000)
        tx.time_sec, tx.time_usec = s, r                # tv_usec holds ns under ADJ_NANO
        self._adj(tx)
    def phc_minus_realtime_ns(self):
        """PHC minus CLOCK_REALTIME, bracketed by two REALTIME reads (good to tens of us: enough to see a sign)."""
        ts = Timespec(); rt = Timespec()
        _libc.clock_gettime(0, ctypes.byref(rt)); a = rt.tv_sec * 10**9 + rt.tv_nsec
        _libc.clock_gettime(self.clkid, ctypes.byref(ts)); p = ts.tv_sec * 10**9 + ts.tv_nsec
        _libc.clock_gettime(0, ctypes.byref(rt)); b = rt.tv_sec * 10**9 + rt.tv_nsec
        return p - (a + b) // 2
    def _measure_sign(self, probe_ns=1_000_000):
        d0 = self.phc_minus_realtime_ns(); self._adjoffset_raw(probe_ns); d1 = self.phc_minus_realtime_ns()
        self._adjoffset_raw(-probe_ns)                  # undo: net zero whatever the sign
        moved = d1 - d0
        if abs(moved - probe_ns) < probe_ns // 4: return +1
        if abs(moved + probe_ns) < probe_ns // 4: return -1
        raise RuntimeError(f"ADJ_SETOFFSET sign probe inconclusive: asked {probe_ns:+d} ns, moved {moved:+d} ns")
    def step_ns(self, ns):
        """Step the PHC by `ns` with the HONEST sign (positive = PHC forward).

        THE SIGN OF ADJ_SETOFFSET IS A PROPERTY OF THE KERNEL, NOT OF THE PART.  MEASURED inverted on the i210 on
        2026-09-19 (asking for -57.7 ms moved the phase +58.1 ms; our memory recorded the same on the i226), and
        MEASURED PLAIN on LonSky's i210 under kernel 6.18.65 on 2026-12-04 (asked -7.98 ms, moved +7.98 ms through the
        old inverting code).  So it is never assumed: the first step in each process measures it with a +1 ms probe that is
        undone (net zero), caches it, and every step is checked against PHC minus REALTIME afterwards.  A step also
        kills a frequency-mode PEROUT (the comb): step first, then arm."""
        if Phc.sign is None:
            Phc.sign = self._measure_sign()
            print(f"  ADJ_SETOFFSET sign on this host: {'PLAIN' if Phc.sign > 0 else 'INVERTED'} (measured)", flush=True)
        d0 = self.phc_minus_realtime_ns(); self._adjoffset_raw(Phc.sign * ns); moved = self.phc_minus_realtime_ns() - d0
        if abs(ns) >= 400_000 and abs(moved - ns) > abs(ns) // 4:
            raise RuntimeError(f"step_ns: asked {ns:+d} ns, PHC moved {moved:+d} ns: refusing to continue")
        return moved

# ---------------------------------------------------------------- PePPAR-Fix servo.py, verbatim
class PIServo:
    """PePPAR-Fix scripts/peppar_fix/servo.py, with ONE sign changed for our convention.

    THEIR pre-load is `integral = -initial_freq/ki`, so the first update(0) returns
    -initial_freq.  That is correct for a caller whose actuator NEGATES the servo output.
    Ours does not: our plant is dphi/dt = D - g*f with g = +0.9945 ns/s per ppb (measured),
    so holding phi at zero requires f = +D, and the servo must START at +initial_freq.

    Lifting the class without its call site cost a 2*f0 = 56,000 ppb discontinuity at t=0:
    the servo commanded -28,069 ppb when it should have commanded +28,069, phase ran away,
    and the integral spent 300 s unwinding it.  The sign of a pre-load is part of the
    interface between a controller and its actuator, and it is invisible in the class.
    """
    def __init__(self, kp, ki, max_ppb=62_500_000.0, initial_freq=0.0):
        self.kp, self.ki, self.max_ppb = kp, ki, max_ppb
        self.integral = initial_freq / ki if ki != 0 else 0.0
        self.freq = initial_freq
    def update(self, offset_ns, dt=1.0):
        output = self.kp * offset_ns + self.ki * (self.integral + offset_ns * dt)
        if abs(output) < self.max_ppb:
            self.integral += offset_ns * dt
        self.freq = max(-self.max_ppb, min(self.max_ppb, output))
        return self.freq
    def reset(self, current_freq):
        if self.ki != 0: self.integral = current_freq / self.ki
        self.freq = current_freq

    def hold_freq(self):
        """The frequency to hold when the error signal stops being trustworthy.

        NOT self.freq.  The output is kp*offset + ki*integral, and the
        proportional term is a response to the CURRENT sample's noise -- it is
        not part of the frequency estimate.  Freezing the output freezes that
        kick along with the estimate.

        MEASURED 2026-09-20: stopping the servo at x16 with a -18 ns sample on
        the input froze kp*(-18) = -12.7 ppb into the held frequency.  The
        resulting coast drifted at -17.5 ppb and walked 5.1 us in 5.3 min --
        essentially all of it this artefact, since the correct hold value was
        20.5 ppb away.  At x16 the proportional term jitters +-4.4 ppb sample
        to sample, so freezing the output picks a random frequency error of
        that size.  The integral alone is the estimate."""
        return self.ki * self.integral

# ---------------------------------------------------------------- one-sided late-edge filter
class LateEdgeFilter:
    """PePPAR's ExtintLateEdgeFilter design, with two fixes earned the hard way here.

    ONE-SIDED, as theirs: reject only edges LATER than prediction, because an early edge is
    never ringing and a genuine speed-up must pass.

    FIX 1 -- FIT AGAINST TIME, NOT AGAINST ACCEPTED-SAMPLE INDEX.  My first version fitted
    the trend against the index of accepted samples.  The moment anything is rejected the
    accepted samples are no longer evenly spaced, the index-based prediction lags a positive
    drift, the next genuine edge looks LATE, and it is rejected too.  Self-reinforcing: the
    filter blinds itself, the servo stops updating, and phase ran away to 0.68 ms in 300 s.

    FIX 2 -- ESCAPE ON RATE AS WELL AS ON RUN LENGTH.  Their hatch force-accepts after N
    CONSECUTIVE rejects.  Mine never fired, because the failure interleaved rejects with
    accepts and never reached a run of 8.  A rejection RATE over a window catches the
    interleaved case that a run-length counter cannot see.
    """
    def __init__(self, reject_ns=50.0, window=16, warmup=4, max_consecutive_rejects=8,
                 rate_window=30, max_reject_rate=0.34):
        self.reject_ns, self.window, self.warmup = reject_ns, window, warmup
        self.maxrej = max_consecutive_rejects
        self.rate_window, self.max_reject_rate = rate_window, max_reject_rate
        self._acc = collections.deque(maxlen=window)          # (t, phase) pairs
        self._recent = collections.deque(maxlen=rate_window)  # 1 = rejected
        self._consec = 0
        self.n_acc = self.n_rej = self.n_rebase = 0
    def _rebaseline(self, t, phase_ns, why):
        self._acc.clear(); self._acc.append((t, phase_ns))
        self._recent.clear(); self._consec = 0
        self.n_rebase += 1; self.n_acc += 1
        self.last_rebaseline = why
        return True
    def accept(self, t, phase_ns):
        if len(self._acc) < self.warmup:
            self._acc.append((t, phase_ns)); self._recent.append(0); self.n_acc += 1
            return True
        ts = [a for a, _ in self._acc]; ys = [b for _, b in self._acc]; n = len(ts)
        mt = sum(ts)/n; my = sum(ys)/n
        den = sum((x-mt)**2 for x in ts)
        b = (sum((x-mt)*(y-my) for x, y in zip(ts, ys))/den) if den else 0.0
        pred = my + b*(t - mt)                                # <- against TIME
        if phase_ns - pred > self.reject_ns:
            self._consec += 1; self.n_rej += 1; self._recent.append(1)
            if self._consec >= self.maxrej:
                return self._rebaseline(t, phase_ns, "run")   # a persistent late offset is real
            if (len(self._recent) == self.rate_window
                    and sum(self._recent)/self.rate_window > self.max_reject_rate):
                return self._rebaseline(t, phase_ns, "rate")  # interleaved blinding
            return False
        self._consec = 0; self._acc.append((t, phase_ns)); self._recent.append(0)
        self.n_acc += 1
        return True

# ---------------------------------------------------------------- UBX / TIM-TM2
SYNC = b"\xb5\x62"
def _ck(b):
    a = c = 0
    for x in b: a = (a+x) & 0xFF; c = (c+a) & 0xFF
    return bytes((a, c))

def open_raw(dev):
    fd = os.open(dev, os.O_RDWR | os.O_NOCTTY)
    try:
        a = termios.tcgetattr(fd); a[0] = a[1] = a[3] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a)
    except termios.error: pass
    return fd

GPS_EPOCH_UNIX = 315964800          # 1980-01-06T00:00:00Z
GPS_MINUS_UTC_S = 18                 # leap seconds since 2017-01-01; a timeBase-GNSS (1) TM2 is on GPS time


def tm2_edge_unix(wnR, towMsR, towSubMsR, timeBase):
    """The UTC instant of the edge a TIM-TM2 reports, from the message's OWN week/TOW.  timeBase 2 (UTC) needs no leap
    correction; 1 (GNSS, taken as GPS) does.  Used for the arrival LATENCY, not for timing: ms resolution is plenty."""
    t = GPS_EPOCH_UNIX + wnR * 604800 + towMsR / 1e3 + towSubMsR / 1e9
    return t - (GPS_MINUS_UTC_S if timeBase == 1 else 0)


def _pending(fd):
    """Bytes waiting in the kernel on fd (TIOCINQ == FIONREAD on Linux); None where unsupported."""
    try:
        return struct.unpack("i", fcntl.ioctl(fd, termios.FIONREAD, b"\0\0\0\0"))[0]
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def tm2_stream(fd, seconds, on_other=None):
    """Yield (phase_signed_ns, accEst, ok, flags, timeBase, valid, latency_s, count, wnR, towMsR, frame, fall_minus_rise_ns,
    recv_mono, pending_bytes) per rising edge.
    recv_mono, pending_bytes (2026-10-29, the latency plan's step 1): time.monotonic() at the read() that completed the frame,
    and the bytes STILL waiting in the tty right after it (FIONREAD) -- PePPAR-Fix's queue_remains as a count.  A frame
    read from a backlog is late by construction; these say so without a second clock.  Appended, so unpackers that end in
    *_ are unaffected.
    frame (2026-10-09): the complete raw UBX frame, for a byte-for-byte decode comparison with PePPAR-Fix (pyubx2).

    count, wnR, towMsR (2026-10-08, Bob): the raw edge counter and the edge's own week / ms-of-week, so a sample can be
    audited after the fact.  NewHat's F9T (and PePPAR's) intermittently reports a valid, newRisingEdge, normal-accEst edge
    whose towMsR is ~900 ms SHORT (reads +100 ms mod 1 s); whether count steps by one across it says whether the receiver
    thinks it saw an extra edge or mislabelled an ordinary one.  docs/measurements/2026-10-08-f9t-tm2-tow-short-900ms.md

    latency_s (2026-10-07, Bob): the time from the EDGE (the message's own wnR/towMsR) to the moment its bytes were READ
    here.  The servo's stability depends on it -- with PI gains 0.704/0.256 a TM2 that lands a full second after its edge
    makes the loop diverge -- and it moves whenever the baud rate or the set of enabled messages changes, so it is measured
    on every edge rather than assumed.  Stamped at the read() that completed the frame: a host-clock (chrony) quantity,
    good to ~1 ms, never a timing input.
    ok is the SQUELCH: timeBase == UTC and the valid bit set.

    The raw bits are exposed because the question an antenna pull asks is not
    "did we squelch" but WHICH bit dropped and HOW LONG after the fix was lost.
    A receiver that keeps asserting valid/UTC on a dead fix is a different, and
    much worse, failure than one that drops them promptly."""
    buf = b""; end = time.time() + seconds
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], max(0.0, end - time.time()))
        if not r: break
        buf += os.read(fd, 4096); t_read = time.time(); m_read = time.monotonic(); pend = _pending(fd)
        while True:
            i = buf.find(SYNC)
            if i < 0 or len(buf)-i < 8: buf = buf[max(0, len(buf)-4096):]; break
            cls, mid = buf[i+2], buf[i+3]
            ln = struct.unpack("<H", buf[i+4:i+6])[0]
            if len(buf)-i < 8+ln: break
            body = buf[i+2:i+6+ln]; ok = _ck(body) == buf[i+6+ln:i+8+ln]
            buf = buf[i+8+ln:]
            if ok and on_other is not None and (cls, mid) != (0x0D, 0x03):
                try: on_other(cls, mid, body[4:], t_read)     # other UBX messages, for logging only (never timing)
                except Exception: pass
            if not ok or (cls, mid) != (0x0D, 0x03) or ln < 28: continue
            pl = body[4:]
            ch, flags, count = struct.unpack("<BBH", pl[0:4])
            wnR = struct.unpack("<H", pl[4:6])[0]
            towMsR, towSubMsR = struct.unpack("<II", pl[8:16])
            accEst = struct.unpack("<I", pl[24:28])[0]
            wnF = struct.unpack("<H", pl[6:8])[0]; towMsF, towSubMsF = struct.unpack("<II", pl[16:24])
            # falling minus rising edge, ns (2026-10-10): -8 ns on NewHat's glitched seconds (rise, sub-tick dip, rise;
            # the RISE reported is the last one, 16 ns late), -500 ms on clean 50 %-duty seconds.  None across a week change.
            fall_minus_rise = (((towMsF - towMsR) * 1_000_000 + (towSubMsF - towSubMsR)) if wnF == wnR else None)
            if count == 0: continue                       # firmware duplicate, not ringing
            if not (flags & 0x80): continue               # no new rising edge
            timeBase = (flags >> 3) & 0x03; valid = bool(flags & 0x40)
            ns = towMsR*1_000_000 + towSubMsR
            ph = ns % 1_000_000_000
            # SQUELCH.  timeBase: 0 = receiver-local, 1 = GNSS, 2 = UTC.  ACCEPT BOTH
            # TRACEABLE BASES.  `timeBase == 2` alone was INERT on the ZED-X20P (which
            # always reports UTC, hence the header note) and TOTAL on this ZED-F9T, which
            # reports GNSS: it rejected 100% of samples and aborted `step` with "only 0
            # usable samples (10 squelched)" on 2026-09-28 while accEst was 14-17 ns and
            # every sample was valid.  One predicate, two receivers, and NEITHER behaviour
            # was the intended one -- so the base is checked for traceability only, and
            # accEst carries the numeric gate as the header already argued it should.
            # ⚠ ACC_MAX_NS is a SANITY BOUND, NOT A FIX-LOSS DETECTOR: the 2026-09-20
            # antenna pull moved accEst only 30 -> 127 ns over six minutes, well inside
            # this bound, and the header's point stands that squelching may be the wrong
            # response anyway (following the fix-less receiver beat coasting by 20x).
            ok = valid and timeBase in (1, 2) and accEst <= ACC_MAX_NS
            yield ((ph - 1_000_000_000 if ph > 500_000_000 else ph), accEst,
                   ok, flags, timeBase, valid, t_read - tm2_edge_unix(wnR, towMsR, towSubMsR, timeBase), count, wnR, towMsR,
                   SYNC + body + _ck(body), fall_minus_rise, m_read, pend)

# ---------------------------------------------------------------- commands
# Guarded so this file can be IMPORTED as a library.  It could not be: argv was parsed at
# module level, so `from tm2servo import tm2_stream` raised IndexError on sys.argv[2].
# The KF needs tm2_stream as the EXTINT arm's reader, and sdpout.py has the same wart.
if __name__ == "__main__":
    dev, ser, cmd = sys.argv[1], sys.argv[2], sys.argv[3]
    phc = Phc(dev); fd = open_raw(ser)

    def drift_over(seconds, label):
        """Return ns/s of phase slope, and the samples, printing squelch/filter health."""
        xs, sq = [], 0
        for ph, acc, ok, _fl, _tb, _v, *_ in tm2_stream(fd, seconds):
            if not ok: sq += 1; continue
            xs.append(ph)
        if len(xs) < 4: sys.exit(f"  only {len(xs)} usable samples ({sq} squelched) -- aborting")
        n = len(xs); t = list(range(n)); mt = sum(t)/n; mv = sum(xs)/n
        b = sum((a-mt)*(v-mv) for a, v in zip(t, xs))/sum((a-mt)**2 for a in t)
        print(f"  {label}: n={n} squelched={sq}  slope {b:+.1f} ns/s  mean phase {mv/1e6:+.3f} ms")
        return b, xs

    if cmd == "gain":
        f0 = phc.get_freq_ppb()
        print(f"  current adjfine = {f0:+.1f} ppb")
        d0, _ = drift_over(20, "baseline")
        TEST = 100_000.0                                      # +100 ppm
        phc.set_freq_ppb(f0 + TEST); print(f"  applied {f0+TEST:+.1f} ppb (+100 ppm test)")
        d1, _ = drift_over(20, "stepped ")
        phc.set_freq_ppb(f0); print(f"  restored {f0:+.1f} ppb")
        dd = d1 - d0
        print(f"\n  drift changed {dd:+.1f} ns/s for {TEST/1000:+.0f} ppb applied")
        print(f"  gain = {dd/TEST:+.4f} ns/s per ppb.  Expect -1.0000:")
        print(f"    a POSITIVE frequency adjustment speeds the PHC up, so our edge arrives EARLIER")
        print(f"    each second and the measured phase DECREASES.")
        print(f"  => servo sign is {'CORRECT as written' if dd < 0 else '*** INVERTED -- flip it ***'}")

    elif cmd == "step":
        _, xs = drift_over(10, "before  ")
        ph = xs[-1]
        print(f"  stepping PHC by {-ph} ns (from TM2, i.e. PPS-latched truth, not a clock read)")
        phc.step_ns(-ph)
        time.sleep(2)
        _, xs2 = drift_over(10, "after   ")
        print(f"\n  phase {ph/1e6:+.3f} ms -> {xs2[-1]/1e6:+.3f} ms")
        if abs(xs2[-1]) > 400_000_000:
            print("  *** REFUSING: |phase| > 400 ms after a step.  Stepping a PHC with PEROUT armed")
            print("      produced a 500 MS PEROUT OFFSET in 9 of 10 PePPAR runs on an i226 -- and")
            print("      500 ms is exactly our +/-500 ms wrap boundary, so the error is of")
            print("      ambiguous sign and a servo would chase it. Re-arm the PEROUT and retry.")
            sys.exit(2)
        print("  (the inversion is compensated inside step_ns; a DOUBLING here would mean it is not)")

    elif cmd == "run":
        secs = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0
        # Tunable from the environment so a sweep does not need an edit per point.
        # zeta = kp / (2*sqrt(ki)); omega_n = sqrt(ki); time constant ~ 1/(zeta*omega_n).
        KP = float(os.environ.get("KP", 0.044))
        KI = float(os.environ.get("KI", 0.001))
        f0 = phc.get_freq_ppb()
        servo = PIServo(KP, KI, initial_freq=f0)
        # MEASURED 2026-09-19: the late-edge filter belongs OUTSIDE this loop, not inside it.
        # Raw TM2 with the servo disconnected gave 0 late / 0 early beyond 50 ns in 184
        # predictions -- the ZED-X20P shows no ringing (the F9P showed 24.8%).  Inside the loop
        # the same filter rejected 31% of edges, because a PI changes the frequency every sample
        # and a LINEAR predictor cannot track a drift the servo is actively bending.  The filter
        # was rejecting the servo's own control action.
        #   reject_ns=0 disables it; pass a threshold to re-enable on a receiver that needs one.
        rej = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
        filt = LateEdgeFilter(reject_ns=rej) if rej > 0 else None
        print(f"  PI kp={KP} ki={KI}  starting from adjfine {f0:+.1f} ppb, {secs:.0f} s")
        print(f"  {'t':>5} {'phase ns':>10} {'freq ppb':>11}  notes")
        logf = open(os.environ["LOG"], "w") if os.environ.get("LOG") else None
        t0 = time.time(); hist = []
        for ph, acc, ok, _fl, _tb, _v, *_ in tm2_stream(fd, secs):
            note = ""
            if not ok:
                # A squelched sample used to be printed and dropped.  During an
                # antenna pull the squelched samples ARE the measurement, so they
                # are logged with their flag bits and never silently discarded.
                if logf:
                    logf.write(f"{time.time()-t0:.3f},{ph},SQUELCHED,{_fl},{_tb},{int(_v)},{acc}\n"); logf.flush()
                print(f"  {time.time()-t0:5.0f} {ph:10d} {'--':>11}  SQUELCHED  "
                      f"flags=0x{_fl:02x} timeBase={_tb} valid={int(_v)}")
                continue
            if filt and not filt.accept(time.time()-t0, ph): print(f"  {time.time()-t0:5.0f} {ph:10d} {'--':>11}  late-edge reject"); continue
            f = servo.update(float(ph), 1.0)
            phc.set_freq_ppb(f); hist.append(ph)
            if logf: logf.write(f"{time.time()-t0:.3f},{ph},{f:.1f},{_fl},{_tb},{int(_v)},{acc}\n"); logf.flush()
            if len(hist) % 5 == 1 or abs(ph) < 100:
                print(f"  {time.time()-t0:5.0f} {ph:10d} {f:+11.1f}  {note}")
        if len(hist) > 10:
            import statistics
            tail = hist[-min(30, len(hist)//2):]
            if filt: print(f"\n  filter: accepted {filt.n_acc} rejected {filt.n_rej} rebaselined {filt.n_rebase}")
            else:    print(f"\n  filter: DISABLED (receiver measured clean)")
            print(f"  last {len(tail)} samples: mean {statistics.mean(tail):+.1f} ns  "
                  f"RMS {(sum(x*x for x in tail)/len(tail))**0.5:.1f} ns  sd {statistics.pstdev(tail):.1f} ns")

    elif cmd == "coast":
        # Converge, then SQUELCH CORRECTLY and let the PHC coast.
        #
        # This is the holdover arm of "is it better to follow a degraded receiver or
        # to stop listening?".  Getting it right requires holding the servo's
        # frequency ESTIMATE (the integral), not its instantaneous output -- see
        # PIServo.hold_freq.  Three earlier attempts at this measurement were all
        # too pessimistic about coasting, twice because the coast inherited a bad
        # frequency from a poorly-converged arm and once because it froze the
        # proportional kick.
        secs = float(sys.argv[4]) if len(sys.argv) > 4 else 300.0
        KP = float(os.environ.get("KP", 0.704)); KI = float(os.environ.get("KI", 0.256))
        f0 = phc.get_freq_ppb()
        servo = PIServo(KP, KI, initial_freq=f0)
        logf = open(os.environ["LOG"], "w") if os.environ.get("LOG") else None
        print(f"  converging {secs:.0f} s at kp={KP} ki={KI} from {f0:+.1f} ppb")
        t0 = time.time(); n = 0
        for ph, acc, ok, _fl, _tb, _v, *_ in tm2_stream(fd, secs):
            if not ok: continue
            f = servo.update(float(ph), 1.0); phc.set_freq_ppb(f); n += 1
            if logf: logf.write(f"{time.time()-t0:.3f},{ph},{f:.1f},{_fl},{_tb},{int(_v)},{acc}\n"); logf.flush()
        hold = servo.hold_freq()
        print(f"\n  converged on {n} samples")
        print(f"  instantaneous output : {servo.freq:+.1f} ppb   <- freezing THIS is the bug")
        print(f"  held (integral only) : {hold:+.1f} ppb")
        print(f"  difference           : {servo.freq - hold:+.1f} ppb of proportional kick discarded")
        phc.set_freq_ppb(hold)
        print(f"\n  COAST START {time.strftime('%H:%M:%S', time.gmtime())} UTC -- PHC now open loop at {hold:+.1f} ppb")
