#!/usr/bin/env python3
"""bbgad_rtc -- OBSERVE-ONLY RTC frequency-witness reader (the lead, 2026-12-22; Bob's go the same day).

Times the RTC's one-second rollover against CLOCK_MONOTONIC_RAW (the SoC crystal, which nothing steers) and
CLOCK_REALTIME (disciplined) about every --cadence seconds, and appends one JSON line per edge.  It is the data-collection
half of the frequency witness (docs/design, page owed): a host's RTC rate against RAW, binned by temperature over months,
is what lets bbgld accept or reject a source's frequency claim.  Not yet an arm: it sends nothing to bbgld.

What it touches, and what it deliberately does not:
  * reads ONLY sysfs: /sys/class/rtc/<rtc>/since_epoch (mode 0444), the thermal zones, hwmon, the RTC battery voltage;
    no privilege needed, so it runs as an ordinary user;
  * NEVER opens /dev/rtcN.  That device is single-open, and a reader holding it would block the writer (bbgld, later);
  * NEVER reads the PHC.  A PHC read inside ~1 ms of an adjtime may truncate the step (H-SW-14, a hypothesis under test),
    and the PHC's history comes from bbgld's own logs (the applied adj) anyway;
  * the kernel's 11-minute copy (active while the sync flag is clear) moves the edge by the drift since the last copy.  For
    a SLOW RTC (slower than ~23 ppm, 15 ms / 659 s) the edge jumps EARLIER than the window: a refind, cause "early", with
    step_ms = the drift, i.e. a measurement.  For a FAST or slightly slow RTC it lands inside the window and shows only as a
    phase step, found offline in the phase residuals (Caleb's review, 2026-12-22).  Fit the free rate piecewise between copies;
  * writes to no clock, and never changes RTC charging: it RECORDS charging_voltage and flags non-zero (the cells fitted
    are not rechargeable), detecting, never repairing.

Method (measured on TimeHat 12-22: a sysfs read takes 1.48 ms, the bracket is about +-1.6 ms, scatter 0.53 ms rms per
edge): poll the seconds count; the rollover happened after the last read showing s BEGAN and before the first read
showing s+1 ENDED; the edge is that bracket's midpoint.  After the first edge it predicts the next from the measured
rate and polls only a short window around it; a miss (the phase moved: someone wrote the RTC) falls back to a full
search and is flagged `refind`.  Each record carries what the history needs beside the edge: the kernel's sync flag
(while it is CLEAR the kernel's 11-minute mode copies REALTIME into the RTC, which is a phase reset), the kernel's applied
frequency, temperatures, the battery voltage, and boot_id.  Identity: a SHA-256 key of the Pi board serial, NEVER the
serial itself, plus the RTC driver's name.  Disk: ~400 B per record at 30 s, ~13 B/s, far inside the 0.2 MB/s SD budget.

    bbgad_rtc.py --out DIR [--rtc rtc0] [--cadence 30]       bbgad_rtc.py --once       bbgad_rtc.py --selftest
"""
import argparse, collections, ctypes, ctypes.util, glob, hashlib, json, math, os, random, socket, subprocess, sys, time

VERSION = "2026-12-22-observe-3"
NS = 1_000_000_000


# ----------------------------------------------------------------------------------------------------------- the edge
class Witness:
    """Finds RTC second edges.  read() -> int seconds; clock() -> (raw_ns, rt_ns); sleep(seconds).  All injected, so the
    selftest drives the same code against a simulated RTC."""

    def __init__(self, read, clock, sleep, cadence_s=30.0):
        self.read, self.clock, self.sleep, self.cadence = read, clock, sleep, cadence_s
        self.last = None          # (edge_raw_ns, value) of the last edge found
        self.rate = 0.0           # PREDICTOR's RTC rate against RAW (+ = RTC fast), for the window and step_ms: the MEDIAN
        self.pairs = collections.deque(maxlen=41)  # of the last 41 pair rates (~20 min, about +-4 ppm), which one in-window
                                                   # step (a fast RTC's kernel copy) cannot move

    def _poll(self, stop_raw):
        """Poll until the value steps by exactly one, or the clock passes stop_raw (-> None).  A step by anything else
        (a write landing mid-poll) is counted and is not an edge."""
        prev, n, jumps = None, 0, 0
        while True:
            a = self.clock(); v = self.read(); b = self.clock(); n += 1
            if n == 1:
                self.first_value = v
            if prev is not None:
                if v == prev[1] + 1:
                    lo = prev[0]
                    return {"value": v, "raw": (lo[0] + b[0]) // 2, "rt": (lo[1] + b[1]) // 2,
                            "half_ns": (b[0] - lo[0]) // 2, "reads": n, "jumps": jumps}
                if v != prev[1]:
                    jumps += 1
            prev = (a, v)
            if b[0] > stop_raw:
                return None

    def predict(self, w):
        raw0, v0 = self.last
        return raw0 + int((w - v0) * NS / (1.0 + self.rate))

    def observe(self):
        """One edge, about `cadence` after the last.  Returns the edge dict (with refind and rate_ppm) or None."""
        refind, cause, e, p, wake_late_ms = False, None, None, None, None
        if self.last is not None:
            v0 = self.last[1]
            w = v0 + max(1, round(self.cadence))
            while True:
                dt_ns = (w - v0) * NS
                before, after = 15_000_000 + dt_ns // 10_000, 40_000_000 + dt_ns // 10_000   # 15/40 ms + 100 ppm
                p = self.predict(w)
                if p - before > self.clock()[0] + 1_000_000:
                    break
                w += 1
            target = p - before
            self.sleep((target - self.clock()[0]) / NS)
            wake_late_ms = round((self.clock()[0] - target) / 1e6, 3)
            e = self._poll(p + after)
            if e is None or e["value"] != w:
                # WHY the window missed (Caleb's review): the window opened past the edge because we woke late; the
                # edge came EARLY (first read already shows w: a slow RTC's kernel copy jumps the edge earlier by the
                # drift since the last copy); it came LATE (no step by p + after); or the value JUMPED (a write mid-poll)
                if wake_late_ms > before / 1e6 - 1.0:
                    cause = "wake_late"
                elif self.first_value >= w:
                    cause = "early"
                elif e is None:
                    cause = "late"
                else:
                    cause = "jump"
                refind, e = True, None
        if e is None:
            e = self._poll(self.clock()[0] + int(1.3 * NS))
        if e is None:
            self.last = None
            return None
        step_ms = round((e["raw"] - self.predict(e["value"])) / 1e6, 3) if refind else None   # found minus predicted, RAW
        rate_ppm = None
        if self.last is not None and not refind:
            dv, draw = e["value"] - self.last[1], e["raw"] - self.last[0]
            if dv >= 10:
                r = dv * NS / draw - 1.0
                self.pairs.append(r)
                self.rate = sorted(self.pairs)[len(self.pairs) // 2]
                rate_ppm = round(r * 1e6, 3)   # the PAIR rate: about +-25 ppm at 30 s (0.5 ms per edge); fit many edges offline
        self.last = (e["raw"], e["value"])
        e.update(refind=refind, cause=cause, step_ms=step_ms, wake_late_ms=wake_late_ms, rate_ppm=rate_ppm)
        return e


def phase_ms(rt_ns, value):
    """The RTC's second boundary minus REALTIME's, wrapped to (-500, +500] ms."""
    d = (rt_ns - value * NS) % NS
    if d > NS // 2:
        d -= NS
    return d / 1e6


# -------------------------------------------------------------------------------------------------------- the context
class _TV(ctypes.Structure): _fields_ = [("s", ctypes.c_long), ("us", ctypes.c_long)]
class _TX(ctypes.Structure):
    _fields_ = [("modes", ctypes.c_uint), ("offset", ctypes.c_long), ("freq", ctypes.c_long), ("maxerror", ctypes.c_long),
                ("esterror", ctypes.c_long), ("status", ctypes.c_int), ("constant", ctypes.c_long),
                ("precision", ctypes.c_long), ("tolerance", ctypes.c_long), ("time", _TV), ("tick", ctypes.c_long),
                ("ppsfreq", ctypes.c_long), ("jitter", ctypes.c_long), ("shift", ctypes.c_int), ("stabil", ctypes.c_long),
                ("jitcnt", ctypes.c_long), ("calcnt", ctypes.c_long), ("errcnt", ctypes.c_long), ("stbcnt", ctypes.c_long),
                ("tai", ctypes.c_int), ("pad", ctypes.c_int * 11)]
_libc = None


def kernel_sync():
    """Read-only adjtimex (modes 0): {'unsync', 'kern_freq_ppm', 'maxerr_us'}."""
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    t = _TX(); _libc.adjtimex(ctypes.byref(t))
    return {"unsync": bool(t.status & 0x40), "kern_freq_ppm": round(t.freq / 65536, 4), "tick_us": t.tick,
            "maxerr_us": t.maxerror}


def _rd(p):
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return None


def temps():
    out = {}
    for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        v = _rd(z + "/temp")
        if v and v.lstrip("-").isdigit():
            out["tz:" + (_rd(z + "/type") or os.path.basename(z))] = int(v) / 1000
    for h in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        v, name = _rd(h + "/temp1_input"), _rd(h + "/name") or os.path.basename(h)
        if v and v.lstrip("-").isdigit() and name != "cpu_thermal":
            out["hw:" + name] = int(v) / 1000
    try:
        r = subprocess.run(["vcgencmd", "measure_temp", "pmic"], capture_output=True, text=True, timeout=3).stdout
        if r.startswith("temp="):
            out["pmic"] = float(r[5:].split("'")[0])
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return out


def battery(rtc):
    d = "/sys/class/rtc/" + rtc
    b, c, o = _rd(d + "/battery_voltage"), _rd(d + "/charging_voltage"), _rd(d + "/offset")
    out = {}
    if o is not None and o.lstrip("-").isdigit(): out["rtc_offset_ppb"] = int(o)   # the RTC's trim, where the driver has one
    if b and b.isdigit(): out["batt_uv"] = int(b)
    if c and c.isdigit():
        out["chg_uv"] = int(c)
        if int(c) != 0: out["CHARGING_NONZERO"] = True       # the fitted cells are NOT rechargeable: detect, never repair
    return out


def identity(rtc, serial_path="/sys/firmware/devicetree/base/serial-number"):
    s = (_rd(serial_path) or "").strip("\x00").strip()
    board = hashlib.sha256(("pi-board:" + s).encode()).hexdigest()[:16] if s else None
    name = _rd(f"/sys/class/rtc/{rtc}/name")
    rkey = hashlib.sha256(f"{board}|{name}".encode()).hexdigest()[:16] if board and name else None
    return {"board_key": board, "rtc": rtc, "rtc_name": name, "rtc_key": rkey}


def header(rtc, cadence, here):
    sha = hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16]
    commit = _rd(os.path.join(here, "VERSION"))
    up = _rd("/proc/uptime")
    return dict(kind="start", v=1, version=VERSION, script_sha256=sha, commit=commit, host=socket.gethostname(),
                kernel=os.uname().release, boot_id=_rd("/proc/sys/kernel/random/boot_id"),
                uptime_s=float(up.split()[0]) if up else None, cadence_s=cadence,
                clocksource=_rd("/sys/devices/system/clocksource/clocksource0/current_clocksource"), **identity(rtc))


def record(e, rtc):
    r = dict(kind="edge", v=1, value=e["value"], t_raw_ns=e["raw"], t_rt_ns=e["rt"], half_us=round(e["half_ns"] / 1e3, 1),
             phase_ms=round(phase_ms(e["rt"], e["value"]), 4), reads=e["reads"], jumps=e["jumps"], refind=e["refind"],
             cause=e["cause"], step_ms=e["step_ms"], wake_late_ms=e["wake_late_ms"], rate_ppm=e["rate_ppm"])
    r.update(kernel_sync()); r["temps"] = temps(); r.update(battery(rtc))
    return r


# --------------------------------------------------------------------------------------------------------------- main
def sd_notify(msg="READY=1"):
    """systemd Type=notify without libsystemd.  Sent after the FIRST record of a boot (edge, miss or error), so the unit's
    Before=ntpsec/chrony ordering holds until a reading EXISTS, not merely until the process forked (alpha, 2026-12-22).
    An error or a miss also notifies: a dead RTC must never hold the time daemon (the unit's 15 s start timeout is the
    backstop)."""
    addr = os.environ.get("NOTIFY_SOCKET")
    if not addr:
        return False
    if addr.startswith("@"):
        addr = "\0" + addr[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sk:
        sk.connect(addr); sk.sendall(msg.encode())
    return True


def real_read(rtc):
    p = f"/sys/class/rtc/{rtc}/since_epoch"
    def read():
        with open(p) as f:
            return int(f.read())
    return read


def real_clock():
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW), time.clock_gettime_ns(time.CLOCK_REALTIME)


def run(a):
    here = os.path.dirname(os.path.abspath(__file__))
    wit = Witness(real_read(a.rtc), real_clock, lambda s: time.sleep(max(0.0, s)), a.cadence)
    day, f, seq, notified = None, None, 0, False
    while True:
        try:
            e = wit.observe()
            rec = record(e, a.rtc) if e else dict(kind="miss", v=1, t_rt_ns=time.time_ns())
        except (OSError, ValueError) as x:          # e.g. EINVAL while the RTC holds no valid time (no battery, cold)
            wit.last = None
            rec = dict(kind="error", v=1, t_rt_ns=time.time_ns(), err=f"{type(x).__name__}: {x}")
        if a.once:
            print(json.dumps(header(a.rtc, a.cadence, here))); print(json.dumps(rec)); return 0
        d = time.strftime("%Y%m%d", time.gmtime(rec["t_rt_ns"] / NS))
        if d != day:
            if f: f.close()
            os.makedirs(a.out, exist_ok=True)
            f = open(os.path.join(a.out, f"rtcw-{d}.jsonl"), "a", buffering=1)
            f.write(json.dumps(header(a.rtc, a.cadence, here)) + "\n"); day = d
        seq += 1; rec["seq"] = seq
        f.write(json.dumps(rec) + "\n")
        if not notified:
            notified = True; sd_notify()
        if rec["kind"] != "edge":
            time.sleep(a.cadence)


# ----------------------------------------------------------------------------------------------------------- selftest
class _SimRTC:
    """A simulated RTC: second value w begins at raw time ((w - E)*1e9 - phase0) / (1 + r); each read takes `lat` ns and
    samples the counter at a uniformly random instant inside itself.  write(shift) moves the phase, as a kernel write does."""

    def __init__(self, rate_ppm, phase0_ns, lat_ns=1_480_000, epoch=1_800_000_000, seed=1):
        self.now, self.r, self.ph, self.lat, self.E = 5 * NS, rate_ppm * 1e-6, phase0_ns, lat_ns, epoch
        self.rng = random.Random(seed)

    def value_at(self, t): return self.E + math.floor((t * (1 + self.r) + self.ph) / NS)
    def edge_of(self, w): return ((w - self.E) * NS - self.ph) / (1 + self.r)
    def clock(self): self.now += 300; return self.now, self.now + self.E * NS
    def read(self):
        t = self.now + self.rng.uniform(0, self.lat); self.now += self.lat; return self.value_at(t)
    overshoot_ns = 0
    def sleep(self, s): self.now += int(max(0.0, s) * NS) + self.overshoot_ns


def selftest():
    sim = _SimRTC(rate_ppm=+48.0, phase0_ns=0.377 * NS)
    w = Witness(sim.read, sim.clock, sim.sleep, 30.0)
    e1 = w.observe()
    assert e1 and not e1["refind"], e1
    err = abs(e1["raw"] - sim.edge_of(e1["value"]))
    assert err <= e1["half_ns"] + 1000 and e1["half_ns"] < 1_700_000, (err, e1)
    edges = [w.observe() for _ in range(12)]
    assert all(e and not e["refind"] for e in edges), "the predicted window missed on a steady RTC"
    assert all(e["reads"] < 60 for e in edges), [e["reads"] for e in edges]          # windowed, not full-second polls
    assert all(abs(e["raw"] - sim.edge_of(e["value"])) <= e["half_ns"] + 1000 for e in edges)
    assert all(29 <= b["value"] - a["value"] <= 31 for a, b in zip(edges, edges[1:]))
    rates = [e["rate_ppm"] for e in edges if e["rate_ppm"] is not None]
    assert len(rates) == 12 and all(abs(r - 48.0) < 80 for r in rates), rates         # a 30 s pair: +-25 ppm-class
    assert abs(sum(rates) / len(rates) - 48.0) < 10, rates
    # a FAST RTC's kernel copy jumps the edge LATER (here 30 ms, ~45 ppm x 659 s): INSIDE the window, so no refind, only a
    # phase step in the record -- the named limit
    ph0 = phase_ms(edges[-1]["rt"], edges[-1]["value"]); sim.ph -= 30_000_000
    e = w.observe()
    assert e and not e["refind"] and e["cause"] is None and phase_ms(e["rt"], e["value"]) - ph0 > 25.0, e
    w.observe()
    # a SLOW RTC's kernel copy jumps the edge EARLIER by ~30 ms: the window opens after it -> refind, cause "early", and
    # step_ms MEASURES the jump (Caleb's prediction for TimeHat and MadHat, made to fire here)
    sim.ph += 30_000_000
    e = w.observe()
    assert e and e["refind"] and e["cause"] == "early" and e["rate_ppm"] is None, e
    assert abs(e["step_ms"] + 30.0) < 3.0, e["step_ms"]          # edge noise ~0.5 ms + predictor error
    assert abs(e["raw"] - sim.edge_of(e["value"])) <= e["half_ns"] + 1000
    e = w.observe()
    assert e and not e["refind"], "did not re-lock after a refind"
    # a big LATE move (0.41 s later) -> refind, cause "late"
    sim.ph -= 0.41 * NS
    e = w.observe()
    assert e and e["refind"] and e["cause"] == "late" and abs(e["step_ms"] - 410.0) < 3.0, e
    w.observe()
    # a late WAKE (a loaded Pi overshooting the 15 ms margin) is named as such, not mistaken for a phase move
    sim.overshoot_ns = 25_000_000
    e = w.observe(); sim.overshoot_ns = 0
    assert e and e["refind"] and e["cause"] == "wake_late" and abs(e["step_ms"]) < 3.0, e
    e = w.observe()
    assert e and not e["refind"] and e["wake_late_ms"] < 1.0, e
    # ...and a write landing MID-POLL (the value steps by 5) is a jump, never an edge
    sim2 = _SimRTC(rate_ppm=0.0, phase0_ns=0.5 * NS, seed=2); w2 = Witness(sim2.read, sim2.clock, sim2.sleep)
    orig = sim2.read; state = {"n": 0}
    def jumpy():
        state["n"] += 1
        if state["n"] == 20: sim2.E += 4
        return orig()
    w2.read = jumpy
    e = w2.observe()
    assert e and e["jumps"] >= 1 and abs(e["raw"] - sim2.edge_of(e["value"])) <= e["half_ns"] + 1000, e
    # phase wrap
    assert phase_ms(10 * NS + 400_000_000, 10) == 400.0 and phase_ms(10 * NS + 600_000_000, 10) == -400.0
    assert phase_ms(10 * NS - 2_000_000, 10) == -2.0
    # identity never carries the serial; a COMPLIANT input passes (the mirror test)
    import tempfile
    with tempfile.NamedTemporaryFile("w", delete=False) as t:
        t.write("abcdef0123456789\x00"); sp = t.name
    idn = identity("rtc-does-not-exist", sp); os.unlink(sp)
    assert idn["board_key"] and "abcdef0123456789" not in json.dumps(idn) and idn["rtc_key"] is None, idn
    # READY reaches systemd's socket (the mechanism that makes Before= hold until a reading exists)
    with tempfile.TemporaryDirectory() as td:
        sp = os.path.join(td, "notify"); rx = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); rx.bind(sp)
        old = os.environ.get("NOTIFY_SOCKET"); os.environ["NOTIFY_SOCKET"] = sp
        try:
            assert sd_notify() and rx.recv(64) == b"READY=1"
        finally:
            rx.close()
            if old is None: os.environ.pop("NOTIFY_SOCKET")
            else: os.environ["NOTIFY_SOCKET"] = old
    # charging is detected, never repaired
    assert "CHARGING_NONZERO" not in battery("rtc-does-not-exist")
    print("selftest OK -- edges within their brackets, windowed polls < 60 reads, rate 48 ppm recovered, a slow RTC's copy FIRES "
          "refind 'early' with step_ms -30, a late move is 'late', a late wake is 'wake_late', a fast RTC's copy is a "
          "step only, re-locks, a mid-poll write is a jump not an edge, phase wraps, no serial in the identity")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Observe-only RTC frequency-witness reader (sysfs only, no privilege).")
    ap.add_argument("--out", default=os.path.expanduser("~/bbg/rtcw/log"))
    ap.add_argument("--rtc", default="rtc0")
    ap.add_argument("--cadence", type=float, default=30.0)
    ap.add_argument("--once", action="store_true", help="find one edge, print header + record, exit")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    return selftest() if a.selftest else run(a)


if __name__ == "__main__":
    sys.exit(main())
