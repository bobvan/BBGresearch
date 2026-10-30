"""latency -- per-path processing-latency instrumentation for bbgld, bbgad and bbgnd (step 1 of
docs/design/realtime-latency-budget.md, the lead, 2026-10-29).  OBSERVE ONLY: nothing here changes behavior.

Bob's design principle (2026-10-29): EVERY code path that handles a timestamped stream checks its own latency, whether
the stream carries its own timestamp (TIM-TM2's edge time, NTP's sample time, an arm's t_obs) or we stamp it at first
touch (recv_mono at the read).  Delay can come from user-mode scheduling, kernel threads, or the network outside the box,
and only the path itself sees all three.  The stall detector here is a SUPPLEMENT: it cannot be the only observation,
because a stall that hits one reader (a USB transport pause, a congested link) leaves every other thread on time.

What a path records, per item: an AGE in seconds (now minus the item's own timestamp, on the clock that timestamp is
on -- name it), into a log2-binned histogram.  Histograms, not maxima: a high-water mark hides a regime of repeated
stalls below it (Hardy).  WARN/SHED here are PROVISIONAL and only COUNTED; step 3 sets them from step 2's data, and
step 4 attaches actions.  Negative ages are counted separately (a clock anomaly, not a fast path).

The response must never make things worse, and that applies to the instrumentation too: record() allocates nothing
per call beyond a dict lookup, takes one short lock, and logs only on the 1st/10th/100th/every 1000th exceedance."""
import math, threading, time

LO_S = 1e-3            # first bin edge: 1 ms
NBINS = 21             # 1 ms .. ~1048 s in powers of two, plus under (< 1 ms) and over (>= 2^20 ms)


def _bin(v, lo):
    if v < lo: return 0
    k = int(math.floor(math.log2(v / lo))) + 1
    return k if k <= NBINS else NBINS + 1


def bin_edges(lo=LO_S):
    """Lower edges of bins 1..NBINS+1 (bin 0 is [0, lo)); used to label a snapshot."""
    return [lo * 2 ** (k - 1) for k in range(1, NBINS + 2)]


class Path:
    """One data path's latency.  `clock` names what the age is measured on: 'mono' (time.monotonic at both ends),
    'realtime' (two REALTIME stamps, possibly on two hosts), or 'gps-realtime' (a GPS/UTC embedded time vs our
    REALTIME read stamp: corrupted by any REALTIME step, see StallDetector.clock_steps)."""

    def __init__(self, name, clock, warn=None, shed=None, unit="s", lo=LO_S, logf=None):
        self.name, self.clock, self.warn, self.shed, self.unit, self.lo, self.logf = name, clock, warn, shed, unit, lo, logf
        self.lock = threading.Lock()
        self.total = [0] * (NBINS + 2); self.minute = [0] * (NBINS + 2)
        self.n = self.n_neg = self.n_warn = self.n_shed = 0
        self.last = self.max = None; self.max_t = None; self.min_max = None    # min_max: this minute's max
        self.warn_logged = 0

    def record(self, age, now=None):
        if age is None: return
        try: age = float(age)
        except (TypeError, ValueError): return
        if age != age: return
        lvl = None
        with self.lock:
            self.n += 1; self.last = age
            if age < 0:
                self.n_neg += 1; return
            b = _bin(age, self.lo); self.total[b] += 1; self.minute[b] += 1
            if self.max is None or age > self.max: self.max, self.max_t = age, (time.time() if now is None else now)
            if self.min_max is None or age > self.min_max: self.min_max = age
            if self.shed is not None and age >= self.shed: self.n_shed += 1; lvl = "SHED"; k = self.n_shed
            elif self.warn is not None and age >= self.warn: self.n_warn += 1; lvl = "WARN"; k = self.n_warn
        if lvl and self.logf is not None and (k in (1, 10, 100) or k % 1000 == 0):
            try: self.logf(f"latency {self.name}: {age:.3f} {self.unit} >= {lvl} {self.shed if lvl == 'SHED' else self.warn:g} "
                           f"({self.clock}; #{k}; provisional threshold, observe-only)")
            except Exception: pass

    def quantile(self, q, counts=None):
        """Upper edge of the bin holding quantile q -- a BOUND, good to a factor of 2 by construction."""
        c = self.total if counts is None else counts; n = sum(c)
        if not n: return None
        acc = 0; target = q * n
        for b, x in enumerate(c):
            acc += x
            if acc >= target: return self.lo * 2 ** b if b <= NBINS else math.inf
        return math.inf

    def snapshot(self):
        with self.lock:
            nz = {str(b): x for b, x in enumerate(self.total) if x}
            return {"clock": self.clock, "unit": self.unit, "n": self.n, "neg": self.n_neg, "last": self.last,
                    "max": self.max, "max_t": self.max_t, "warn": self.warn, "shed": self.shed,
                    "n_warn": self.n_warn, "n_shed": self.n_shed, "lo": self.lo,
                    "p50_le": self.quantile(0.5), "p99_le": self.quantile(0.99), "p999_le": self.quantile(0.999), "bins": nz}

    def roll_minute(self):
        """This minute's histogram and max, then reset them: one compact latency-log row field."""
        with self.lock:
            row = {"bins": {str(b): x for b, x in enumerate(self.minute) if x}, "max": self.min_max}
            self.minute = [0] * (NBINS + 2); self.min_max = None
            return row


class Registry:
    def __init__(self, logf=None):
        self.paths = {}; self.lock = threading.Lock(); self.logf = logf; self.gauges = {}

    def path(self, name, clock, warn=None, shed=None, unit="s", lo=LO_S):
        with self.lock:
            p = self.paths.get(name)
            if p is None: p = self.paths[name] = Path(name, clock, warn, shed, unit, lo, self.logf)
            return p

    def record(self, name, age, clock="realtime", warn=None, shed=None, unit="s", lo=LO_S):
        self.path(name, clock, warn, shed, unit, lo).record(age)

    def gauge(self, name, value):
        """A level, not an age (a queue depth, the age of a queue's OLDEST item): last value and max."""
        with self.lock:     # snapshot() iterates gauges from another thread (Hardy F2)
            g = self.gauges.setdefault(name, {"last": None, "max": None})
            g["last"] = value
            if value is not None and (g["max"] is None or value > g["max"]): g["max"] = value

    def snapshot(self):
        with self.lock: ps = dict(self.paths); gs = {k: dict(v) for k, v in self.gauges.items()}
        return {"edges_lo_s": LO_S, "nbins": NBINS, "paths": {k: p.snapshot() for k, p in sorted(ps.items())}, "gauges": gs}

    def minute_row(self, now=None):
        with self.lock: ps = dict(self.paths); gs = {k: v["last"] for k, v in self.gauges.items()}
        return {"t": time.time() if now is None else now, "paths": {k: p.roll_minute() for k, p in sorted(ps.items())}, "gauges": gs}


class StallDetector:
    """A thread that wakes every `period` on CLOCK_MONOTONIC and records the EXCESS of its wake gap over the period
    (Hardy: the raw gap is the period on every healthy wake).  It sees whole-process and whole-host stalls -- a
    scheduler starve, a zram thrash, a SIGSTOP -- and nothing narrower, which is why it is never the only check.

    It also compares REALTIME's advance with MONOTONIC's over each wake: a difference above `step_s` is a REALTIME
    STEP (chrony, a manual date), counted in `clock_steps`, because every two-clock age (TM2 sample age, an arm's
    t_obs age, a peer's row age) is corrupted by exactly that and needs the flag beside it."""

    def __init__(self, reg, name="stall", period=0.25, warn=0.5, shed=2.0, step_s=0.05, logf=None):
        self.reg, self.period, self.step_s, self.logf = reg, period, step_s, logf
        self.p = reg.path(name, "mono", warn=warn, shed=shed)
        self.clock_steps = 0; self.last_step_s = None; self.last_step_t = None
        self._stop = threading.Event()

    def check(self, m0, r0, m1, r1):
        """One wake's arithmetic, separated from the thread so a selftest can FIRE it on constructed stamps."""
        excess = (m1 - m0) - self.period
        self.p.record(max(0.0, excess))
        step = (r1 - r0) - (m1 - m0)
        if abs(step) > self.step_s:
            self.clock_steps += 1; self.last_step_s = step; self.last_step_t = r1
            self.reg.gauge("clock_steps", self.clock_steps)
            if self.logf is not None:
                try: self.logf(f"latency: CLOCK_REALTIME stepped {step:+.3f} s against MONOTONIC (#{self.clock_steps}); "
                               "two-clock ages around this instant are wrong")
                except Exception: pass
        return excess, step

    def run(self):
        m0, r0 = time.monotonic(), time.time()
        while not self._stop.wait(self.period):
            m1, r1 = time.monotonic(), time.time()
            self.check(m0, r0, m1, r1); m0, r0 = m1, r1

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="stalldetector").start(); return self

    def stop(self): self._stop.set()


def fionread(fd):
    """Bytes already waiting in the kernel on `fd` (tty, socket, pipe) right after a read: PePPAR-Fix's queue_remains,
    as a count.  None when the fd does not support it.  A tty's TIOCINQ is FIONREAD on Linux."""
    import fcntl, struct, termios
    try:
        return struct.unpack("i", fcntl.ioctl(fd, termios.FIONREAD, b"\0\0\0\0"))[0]
    except (OSError, ValueError, TypeError):
        return None


def _selftest():
    logs = []; reg = Registry(logf=logs.append)
    p = reg.path("x", "mono", warn=1.0, shed=3.0)
    for v in (0.0005, 0.002, 0.002, 0.5, 1.5, 4.0, -0.1):
        p.record(v)
    s = p.snapshot()
    assert s["n"] == 7 and s["neg"] == 1 and s["n_warn"] == 1 and s["n_shed"] == 1, s
    assert s["bins"]["0"] == 1 and s["bins"]["2"] == 2, s["bins"]           # 0.5 ms under; 2 ms in [2,4) ms = bin 2
    assert s["max"] == 4.0 and s["p50_le"] == 0.004, s                     # median of 6 non-negative: the 2 ms bin, bound 4 ms
    assert any("SHED" in m for m in logs) and any("WARN" in m for m in logs), logs
    # log rate limit: 1st, 10th, 100th only, out of 150 sheds
    logs.clear()
    for _ in range(150): p.record(10.0)
    assert len([m for m in logs if "SHED" in m]) == 2, logs                 # #10 and #100 (the 1st was logged above)
    # a value past the top bin lands in overflow, and the quantile reports inf rather than a false bound
    q = reg.path("big", "mono"); q.record(5000.0); assert q.snapshot()["bins"] == {str(NBINS + 1): 1}
    # minute roll resets only the minute view
    r = reg.minute_row(); assert r["paths"]["x"]["max"] == 10.0 and reg.minute_row()["paths"]["x"]["bins"] == {}
    assert reg.snapshot()["paths"]["x"]["n"] == 157
    # FIRE the stall detector on constructed stamps: a 3 s freeze, then a +2 s REALTIME step with monotonic on time
    logs.clear(); sd = StallDetector(reg, period=0.25, logf=logs.append)
    ex, st = sd.check(100.0, 1e9, 103.25, 1e9 + 3.25); assert abs(ex - 3.0) < 1e-9 and abs(st) < 1e-9
    assert sd.p.n_shed == 1 and sd.clock_steps == 0
    ex, st = sd.check(103.25, 1e9 + 3.25, 103.5, 1e9 + 5.5); assert abs(st - 2.0) < 1e-9 and sd.clock_steps == 1
    assert any("stepped" in m for m in logs), logs
    # a COMPLIANT healthy wake must pass silently (the mirror of firing: hand it the good case)
    n0 = len(logs); sd.check(0.0, 0.0, 0.25, 0.25); assert len(logs) == n0 and sd.p.n_warn == 0
    # fionread on a pipe with 5 bytes waiting
    import os
    a, b = os.pipe(); os.write(b, b"12345"); assert fionread(a) == 5; os.read(a, 2); assert fionread(a) == 3
    os.close(a); os.close(b); assert fionread(-1) is None
    print("latency selftest: OK")


if __name__ == "__main__":
    _selftest()
