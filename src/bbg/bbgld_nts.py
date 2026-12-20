#!/usr/bin/env python3
"""bbgld_nts -- the cold start's SECOND from NTS: a PHC-referenced, provably bounded UTC interval (Bob, 2026-12-20).

Bob's rule (2026-12-20): count PROVENANCE, not broadcast owners.  The second comes from NTS -- at least two operators
agreeing within their bounds -- and the fine time from one SoOP whose correction is current, locked and not step-pending;
a second broadcaster is a confirmation, not a requirement.  His premise: a clock that can reach bbgnd can reach NTS.  Why
it is the more independent witness: every SigNetCorr today rests on ONE producer (MadHat) through ONE bbgnd, so a fault
there moves every station's bias together and two broadcasters still agree; the NTS servers share none of that path.

What this module is.  ntpd runs MEASURE-ONLY on the host (every server `noselect`, `disable ntp`, `disable kernel`): it
never disciplines the system clock, so this code never relies on the system clock being right.  It reads ntpd's
per-exchange record (`rawstats`: the four timestamps of every packet) and a ring of (REALTIME, PHC) pairs it takes itself,
and turns each exchange into the PHC's error against that server at that exchange's PHC time:

    o   = ((rec - org) + (xmt - dst)) / 2         the server's clock minus REALTIME, at dst            (RFC 5905)
    dly = (dst - org) - (xmt - rec)               the round trip
    E   = (PHC - REALTIME)(dst) - TAI_UTC - o     the PHC's error against the server: PHC - TAI, the cold start's E0 sign
    lam = dly/2 + rootdelay/2 + rootdisp          the server's own bound (RFC 5905's synchronization distance): an HONEST
                                                  server's E lies within lam of the truth, whatever the path asymmetry

REALTIME cancels exactly (it appears in o and in PHC - REALTIME, read at the same instant through the ring), so neither
its error nor its rate enters.  The consensus is Marzullo's over OPERATORS (servers of one operator are one witness): the
largest set of operator intervals with a common point, which must hold at least `nts_min_operators` and a strict majority of
the operators heard.  Its intersection is the NTS interval; the cold start takes the frame whose time falls in it.

BLIND (TimeHat): PHC - REALTIME and every E here are the PHC's error to a few ms.  They are computed in-process and logged
only in the decision record beside the step values it already holds; nothing here prints them.

    python3 bbgld_nts.py --selftest
"""
import bisect, os, re, subprocess, sys, threading, time

NTP_UNIX = 2208988800                     # NTP era-0 seconds at the Unix epoch
TAI_UTC_S = 37

POLICY = {"nts_min_operators": 2,         # Bob, 2026-12-20: "at least two operators agreeing"
          "nts_max_dt_s": 120.0,          # an exchange used for a mark must be this close to it in PHC time
          "nts_rate_ppm": 100.0,          # the PHC crystal's tolerance; the carry is (|applied adj| + this) x the gap (Survey: adj can
                                          # exceed any crystal bound -- the i226 allows 62,500 ppm)
          "nts_floor_ns": 1.0e6}          # the NTS interval's half-width is never taken below 1 ms


def parse_rawstats(line):
    """One ntpsec rawstats line -> dict, or None.  Fields: MJD, s, srcadr, dstadr, org, rec, xmt, dst (NTP seconds, decimal),
    leap, version, mode, stratum, poll, precision, rootdelay (s), rootdisp (s), refid, ..."""
    w = line.split()
    if len(w) < 17: return None
    try:
        org, rec, xmt, dst = (float(x) for x in w[4:8])
        return {"src": w[2], "org": org, "rec": rec, "xmt": xmt, "dst": dst, "leap": int(w[8]), "mode": int(w[10]),
                "stratum": int(w[11]), "rootdelay": float(w[14]), "rootdisp": float(w[15]), "refid": w[16]}
    except ValueError:
        return None


def root_of(row, operators=None):
    """The upstream a server's time comes from, for counting WITNESSES (Survey, 2026-12-20): two stratum-2 operators on one stratum-1
    are one witness.  A stratum >= 2 server whose refid is an IPv4 address names that upstream; otherwise (stratum 1, a refid like
    GPS or PPS, an internal or hashed refid) the server's own operator is its root."""
    rid = row.get("refid") or ""
    if (row.get("stratum") or 0) >= 2 and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", rid):
        return "upstream:" + rid
    return operator_of(row["server"], operators)


def operator_of(host, overrides=None):
    """The operator a server belongs to: an explicit map first, else the registrable part of its name (last two labels).
    Servers of one operator share infrastructure and count as ONE witness."""
    if overrides and host in overrides: return overrides[host]
    if not host or re.fullmatch(r"[\d.:]+", host): return host
    return ".".join(host.rstrip(".").split(".")[-2:])


class DRing:
    """(REALTIME ns, PHC - REALTIME ns) pairs, in time order; d_at(t) interpolates."""
    def __init__(self, keep_s=3600.0):
        self.t, self.d, self.keep = [], [], keep_s * 1e9

    def add(self, rt_ns, d_ns):
        if self.t and rt_ns <= self.t[-1]: return
        self.t.append(rt_ns); self.d.append(d_ns)
        while self.t and self.t[0] < rt_ns - self.keep: self.t.pop(0); self.d.pop(0)

    def d_at(self, rt_ns, max_gap_s=30.0, max_rate=1e-3):
        """PHC - REALTIME at REALTIME rt_ns, interpolated between bracketing pairs at most max_gap_s apart; None outside, and None
        across a JUMP (Survey): the two pairs may differ only by a rate (|REALTIME's| <= 500 ppm plus the PHC's) x the gap + 1 ms,
        so a REALTIME step between them -- which would move every exchange inside the gap -- refuses rather than interpolates."""
        i = bisect.bisect_left(self.t, rt_ns)
        if i < len(self.t) and self.t[i] == rt_ns: return self.d[i]
        if i == 0 or i == len(self.t): return None
        t0, t1 = self.t[i - 1], self.t[i]
        if t1 - t0 > max_gap_s * 1e9: return None
        if abs(self.d[i] - self.d[i - 1]) > max_rate * (t1 - t0) + 1e6: return None
        return self.d[i - 1] + (self.d[i] - self.d[i - 1]) * (rt_ns - t0) / (t1 - t0)


def sample(r, host, d_ns, tai_utc_s=TAI_UTC_S):
    """A rawstats record and PHC - REALTIME at its dst -> one NTS observation of the PHC's error, or None."""
    if d_ns is None or r["mode"] != 4 or r["leap"] == 3 or r["stratum"] in (0, 16): return None
    o = ((r["rec"] - r["org"]) + (r["xmt"] - r["dst"])) / 2.0
    dly = (r["dst"] - r["org"]) - (r["xmt"] - r["rec"])
    if dly < 0: return None
    dst_ns = int(round((r["dst"] - NTP_UNIX) * 1e9))
    return {"server": host, "t_phc_ns": dst_ns + int(d_ns), "E_ns": float(d_ns) - tai_utc_s * 1e9 - o * 1e9,
            "bound_ns": (dly / 2.0 + r["rootdelay"] / 2.0 + r["rootdisp"]) * 1e9, "delay_ns": dly * 1e9, "stratum": r["stratum"],
            "refid": r.get("refid")}


def consensus(rows, t_ref_ns, policy=None, operators=None):
    """NTS rows (sample() dicts) -> the NTS interval at PHC time t_ref_ns.  Pure, so the selftest drives every branch.
    -> {'ok', 'E_ns', 'h_ns', 'n_operators', 'n_heard', 'members', 'per_operator', 'why'}"""
    pol = dict(POLICY, **(policy or {}))
    best = {}
    if any("adj_ppm" in r and r["adj_ppm"] is None for r in rows):
        # the feed could not read the PHC's applied adj: the carry from an exchange to the mark has no bound, so NTS offers none
        return {"ok": False, "why": "NTS: the PHC's applied rate could not be read, so no exchange can be carried to the mark",
                "n_heard": 0, "per_operator": []}
    for r in rows:
        dt = abs(r["t_phc_ns"] - t_ref_ns) / 1e9
        if dt > pol["nts_max_dt_s"]: continue
        b = r["bound_ns"] + dt * (abs(r.get("adj_ppm") or 0.0) + pol["nts_rate_ppm"]) * 1e3     # ppm x s = us; x 1e3 = ns
        op = operator_of(r["server"], operators)
        if op not in best or b < best[op]["b"]:
            best[op] = {"operator": op, "server": r["server"], "E": r["E_ns"], "b": b, "dt_s": round(dt, 1), "stratum": r.get("stratum"),
                        "refid": r.get("refid"), "root": root_of(r, operators)}
    heard = sorted(best)
    if len(heard) < pol["nts_min_operators"]:
        return {"ok": False, "why": f"NTS: {len(heard)} operator(s) heard within {pol['nts_max_dt_s']:.0f} s of the mark, need "
                                    f"{pol['nts_min_operators']}", "n_heard": len(heard), "per_operator": list(best.values())}
    # Marzullo: sweep the interval ends; the deepest overlap and the members that make it
    ev = sorted([(v["E"] - v["b"], -1, op) for op, v in best.items()] + [(v["E"] + v["b"], +1, op) for op, v in best.items()])
    depth, top, lo, hi = 0, 0, None, None
    for i, (x, kind, op) in enumerate(ev):
        if kind == -1:
            depth += 1
            if depth > top: top, lo, hi = depth, x, ev[i + 1][0]
        else:
            depth -= 1
    # EVERY region at the top depth (Survey, 2026-12-20): the sweep keeps the FIRST, so a later disjoint region of equal depth -- a wide
    # honest server agreeing with an honest one in one place and with a liar in another -- was ignored, and the order of the sweep
    # chose between truth and the liar.  Two disjoint top regions are a split, refused; never a choice
    regions, depth = [], 0
    for i, (x, kind, op) in enumerate(ev):
        if kind == -1:
            depth += 1
            if depth == top: regions.append((x, ev[i + 1][0]))
        else:
            depth -= 1
    disjoint = any(r0 > hi + 1e-6 or r1 < lo - 1e-6 for r0, r1 in regions)
    members = sorted(op for op, v in best.items() if v["E"] - v["b"] <= lo + 1e-6 and v["E"] + v["b"] >= hi - 1e-6)
    roots = sorted({best[op]["root"] for op in members})
    out = {"n_heard": len(heard), "n_operators": top, "members": members, "roots": roots, "n_roots": len(roots),
           "per_operator": sorted(best.values(), key=lambda v: v["operator"])}
    if disjoint:
        return dict(out, ok=False, split=True, why=f"NTS: two disjoint sets of {top} operators agree (a wide server sits in both): split")
    if top >= pol["nts_min_operators"] and len(roots) < pol["nts_min_operators"]:
        return dict(out, ok=False, why=f"NTS: {top} operators agree but they share upstreams ({', '.join(roots)}): "
                                       f"{len(roots)} independent witness(es), need {pol['nts_min_operators']}")
    if top < pol["nts_min_operators"]:
        return dict(out, ok=False, split=True, why=f"NTS: no {pol['nts_min_operators']} operators agree (largest agreeing set {top} of {len(heard)})")
    if 2 * top <= len(heard):
        return dict(out, ok=False, split=True, why=f"NTS: {top} of {len(heard)} operators agree, not a majority")
    h = max((hi - lo) / 2.0, pol["nts_floor_ns"])
    return dict(out, ok=True, E_ns=(lo + hi) / 2.0, h_ns=h,
                why=f"NTS: {top} of {len(heard)} operators agree ({', '.join(members)}), half-width {h / 1e6:.1f} ms")


class NtsFeed:
    """Live rows for consensus(): tails ntpd's rawstats, maps addresses to server names through ntpq, and keeps its own ring
    of PHC - REALTIME.  Everything in memory; nothing printed but faults."""
    def __init__(self, rawstats="/var/log/ntpsec/rawstats", dev="/dev/ptp0", tai_utc_s=TAI_UTC_S, keep_s=3600.0, period_s=5.0):
        self.path, self.dev, self.tai, self.keep, self.period = rawstats, dev, tai_utc_s, keep_s, period_s
        self.ring = DRing(keep_s); self.rows = []; self.hosts = {}; self.pending = []
        self.lock = threading.Lock(); self.off = None; self.ino = None; self.last_hosts = 0.0; self.fault = None; self.adj = []; self.adj_fault = None

    def _adj_ppm(self):
        """The PHC's APPLIED frequency adjustment, ppm: clock_adjtime with modes = 0 (read-only)."""
        import ctypes
        class TX(ctypes.Structure):
            _fields_ = [("modes", ctypes.c_uint), ("offset", ctypes.c_long), ("freq", ctypes.c_long), ("maxerror", ctypes.c_long),
                        ("esterror", ctypes.c_long), ("status", ctypes.c_int), ("constant", ctypes.c_long), ("precision", ctypes.c_long),
                        ("tolerance", ctypes.c_long), ("tv_sec", ctypes.c_long), ("tv_usec", ctypes.c_long), ("tick", ctypes.c_long),
                        ("ppsfreq", ctypes.c_long), ("jitter", ctypes.c_long), ("shift", ctypes.c_int), ("stabil", ctypes.c_long),
                        ("jitcnt", ctypes.c_long), ("calcnt", ctypes.c_long), ("errcnt", ctypes.c_long), ("stbcnt", ctypes.c_long),
                        ("tai", ctypes.c_int), ("pad", ctypes.c_int * 11)]
        lib = ctypes.CDLL("libc.so.6", use_errno=True)
        fd = os.open(self.dev, os.O_RDONLY)
        try:
            t = TX(); t.modes = 0
            if lib.clock_adjtime(((~fd) << 3) | 3, ctypes.byref(t)) < 0: raise OSError(ctypes.get_errno(), "clock_adjtime")
        finally:
            os.close(fd)
        return t.freq / 65536.0

    def _d_now(self):
        import ctypes
        class TS(ctypes.Structure): _fields_ = [("s", ctypes.c_long), ("ns", ctypes.c_long)]
        lib = ctypes.CDLL("libc.so.6", use_errno=True)
        fd = os.open(self.dev, os.O_RDONLY); clk = ((~fd) << 3) | 3
        try:
            a, b, c = TS(), TS(), TS()
            lib.clock_gettime(0, ctypes.byref(a)); lib.clock_gettime(clk, ctypes.byref(b)); lib.clock_gettime(0, ctypes.byref(c))
        finally:
            os.close(fd)
        rt = (a.s * 10 ** 9 + a.ns + c.s * 10 ** 9 + c.ns) // 2
        return rt, b.s * 10 ** 9 + b.ns - rt

    def _refresh_hosts(self):
        out = subprocess.run(["ntpq", "-c", "associations"], capture_output=True, text=True, timeout=10).stdout
        ids = [l.split()[1] for l in out.splitlines() if re.match(r"^\s*\d+\s+\d+\s", l)]
        m = {}
        for a in ids:
            rv = subprocess.run(["ntpq", "-c", f"rv {a} srcadr,srchost"], capture_output=True, text=True, timeout=10).stdout
            ad = re.search(r"srcadr=([^,\s]+)", rv); hs = re.search(r'srchost="?([^",\s]+)', rv)
            if ad: m[ad.group(1)] = hs.group(1) if hs else ad.group(1)
        if m: self.hosts = m
        self.last_hosts = time.time()

    def _read_new(self):
        try: st = os.stat(self.path)
        except OSError: return []
        if self.ino != st.st_ino: self.ino, self.off = st.st_ino, (st.st_size if self.off is None else 0)   # first open: from now
        if st.st_size < self.off: self.off = 0
        if st.st_size == self.off: return []
        with open(self.path, "rb") as f:
            f.seek(self.off); chunk = f.read(st.st_size - self.off)
        nl = chunk.rfind(b"\n")
        if nl < 0: return []
        self.off += nl + 1
        return [r for r in (parse_rawstats(x.decode(errors="replace")) for x in chunk[:nl].split(b"\n")) if r]

    def step(self):
        rt, d = self._d_now(); self.ring.add(rt, d)
        try: a = abs(self._adj_ppm())
        except OSError as e:                                    # never let a failed rate read stop the exchanges being read:
            a = None                                            # it makes consensus refuse BY NAME instead
            if self.adj_fault != str(e): print(f"nts feed: the PHC's applied adj could not be read ({e}): NTS will refuse", flush=True)
            self.adj_fault = str(e)
        else:
            if self.adj_fault: print("nts feed: the PHC's applied adj is readable again", flush=True)
            self.adj_fault = None
        self.adj.append((rt, a)); self.adj = [x for x in self.adj if x[0] >= rt - self.keep * 1e9]
        if time.time() - self.last_hosts > 600: self._refresh_hosts()
        self.pending += self._read_new()
        keep = []
        for r in self.pending:
            dst_ns = int(round((r["dst"] - NTP_UNIX) * 1e9))
            if dst_ns > self.ring.t[-1]: keep.append(r); continue        # the ring has not passed this exchange yet
            s = sample(r, self.hosts.get(r["src"], r["src"]), self.ring.d_at(dst_ns), self.tai)
            if s:
                with self.lock: self.rows.append(s)
        self.pending = keep[-200:]
        with self.lock:
            cut = self.rows[-1]["t_phc_ns"] - self.keep * 1e9 if self.rows else 0
            self.rows = [r for r in self.rows if r["t_phc_ns"] >= cut]

    def run(self):
        while True:
            try: self.step(); self.fault = None
            except Exception as e:
                if str(e) != self.fault: print(f"nts feed: {type(e).__name__}: {e}", flush=True)
                self.fault = str(e)
            time.sleep(self.period)

    def snapshot(self):
        """The rows, each stamped with the LARGEST |applied adj| seen over the ring's window: the rate the carry must cover."""
        a = None if any(x[1] is None for x in self.adj) else max((x[1] for x in self.adj), default=0.0)
        with self.lock: return [dict(r, adj_ppm=a) for r in self.rows]


def _selftest():
    import random
    rnd = random.Random(20261220)
    # a REAL ntpsec rawstats line (TimeHat, 2026-12-20 01:14Z), with the exchange arithmetic checked by hand
    L = ("61394 4447.813 149.56.214.17 10.168.61.163 4006718047.774953431 4006718048.133946490 4006718048.134090615 "
         "4006718047.813726435 0 4 4 2 2 -25 0.001205 0.000107 206.126.112.211 0 0 0")
    r = parse_rawstats(L); assert r and r["stratum"] == 2 and r["mode"] == 4 and abs(r["rootdelay"] - 0.001205) < 1e-12, r
    s = sample(r, "time.txryan.com", 37 * 10 ** 9 + 5_000_000)     # PHC - REALTIME = 37 s + 5 ms
    o = ((r["rec"] - r["org"]) + (r["xmt"] - r["dst"])) / 2
    assert abs(s["E_ns"] - (5e6 - o * 1e9)) < 1.0 and abs(s["delay_ns"] - 38_628_879) < 2000, s
    assert abs(s["bound_ns"] - (s["delay_ns"] / 2 + 602_500 + 107_000)) < 1.0, s
    assert sample(dict(r, stratum=16), "x", 0) is None and sample(r, "x", None) is None
    assert operator_of("ohio.time.system76.com") == "system76.com" and operator_of("ntp2.wiktel.com") == "wiktel.com"
    assert operator_of("x.example", {"x.example": "OpX"}) == "OpX"
    print("rawstats + sample OK: a real exchange gives offset, round trip and the RFC 5905 bound", flush=True)
    # DRing: interpolation inside, None outside and across a gap
    dr = DRing(); [dr.add(t * 10 ** 9, 1000 + t) for t in (0, 10, 20)]
    assert dr.d_at(15 * 10 ** 9) == 1015 and dr.d_at(25 * 10 ** 9) is None and dr.d_at(-1) is None
    dr.add(80 * 10 ** 9, 1080); assert dr.d_at(50 * 10 ** 9) is None
    # a REALTIME STEP between two pairs (Survey): 50 ms in 5 s is no rate -- refused, not interpolated
    dj = DRing(); dj.add(0, 0); dj.add(5 * 10 ** 9, 50_000_000); assert dj.d_at(2 * 10 ** 9) is None
    dj2 = DRing(); dj2.add(0, 0); dj2.add(5 * 10 ** 9, 2_000_000); assert dj2.d_at(2 * 10 ** 9) == 800_000      # 400 ppm: a rate
    # consensus: E_true is the PHC's error; honest servers sit within their bound of it
    E_true, T = -1_234_567_890_123.0, 10 ** 18
    def row(server, err_ms, bound_ms, dt_s=5.0):
        return {"server": server, "t_phc_ns": T + int(dt_s * 1e9), "E_ns": E_true + err_ms * 1e6, "bound_ns": bound_ms * 1e6}
    honest = [row("time.cloudflare.com", +3, 10), row("ohio.time.system76.com", -4, 14), row("time.cifelli.xyz", +1, 19),
              row("stratum1.time.cifelli.xyz", +2, 20), row("time.txryan.com", -2, 19), row("ntp1.wiktel.com", 0, 15)]
    c = consensus(honest, T)
    assert c["ok"] and c["n_heard"] == 5 and c["n_operators"] == 5 and abs(c["E_ns"] - E_true) <= c["h_ns"], c
    assert c["h_ns"] <= 10e6 + 1, c                                   # no wider than the tightest member
    # a LIAR minority (two operators 300 ms off, agreeing with each other) is outvoted
    liars = honest + [row("a.liar1.net", 300, 5), row("b.liar2.net", 302, 5)]
    c = consensus(liars, T); assert c["ok"] and abs(c["E_ns"] - E_true) <= c["h_ns"] and "liar1.net" not in c["members"], c
    # 2 against 2: no majority -> refused
    c = consensus([row("a.op1.net", 0, 5), row("a.op2.net", 1, 5), row("a.op3.net", 300, 5), row("a.op4.net", 301, 5)], T)
    assert not c["ok"] and c["split"] and ("majority" in c["why"] or "disjoint" in c["why"]), c     # 2 v 2: two disjoint top regions
    # one operator (two servers) is ONE witness
    c = consensus([row("ntp1.wiktel.com", 0, 5), row("ntp2.wiktel.com", 0, 5)], T); assert not c["ok"] and "1 operator" in c["why"], c
    # an exchange too far from the mark is not used; a near one is carried with the rate bound
    c = consensus([row("a.op1.net", 0, 5, dt_s=500), row("a.op2.net", 0, 5)], T); assert not c["ok"], c
    c = consensus([row("a.op1.net", 0, 5, dt_s=60), row("a.op2.net", 0, 5, dt_s=60)], T)
    assert c["ok"] and abs(c["per_operator"][0]["b"] - (5e6 + 60 * 100e3)) < 1, c
    # ... and the carry covers the APPLIED adj too (Survey): 500 ppm applied over 60 s adds 30 ms
    c = consensus([dict(row("a.op1.net", 0, 5, dt_s=60), adj_ppm=-500.0), dict(row("a.op2.net", 0, 5, dt_s=60), adj_ppm=-500.0)], T)
    assert abs(c["per_operator"][0]["b"] - (5e6 + 60 * 600e3)) < 1, c
    c = consensus([dict(row("a.op1.net", 0, 5), adj_ppm=None), dict(row("a.op2.net", 0, 5), adj_ppm=None)], T)
    assert not c["ok"] and "applied rate could not be read" in c["why"], c          # an unreadable rate refuses by name
    # THE MARZULLO TIE (Survey, 2026-12-20): A honest and wide, B honest and tight at the truth, C a liar inside A.  Two disjoint regions of
    # depth 2; the sweep's order used to choose -- the truth one way round, the LIAR mirrored.  Both are now a split, refused
    for sgn in (+1, -1):
        c = consensus([row("a.wide.net", sgn * 150, 200), row("b.true.net", 0, 5), row("c.liar.net", sgn * 300, 5)], T)
        assert not c["ok"] and c.get("split") and "disjoint" in c["why"], (sgn, c)
    # INDEPENDENCE BY UPSTREAM (Survey): two stratum-2 operators whose refid names ONE upstream are one witness
    up = lambda r, rid: dict(r, stratum=2, refid=rid)
    c = consensus([up(row("a.op1.net", 0, 5), "192.0.2.7"), up(row("a.op2.net", 1, 5), "192.0.2.7")], T)
    assert not c["ok"] and "share upstreams" in c["why"] and c["n_roots"] == 1, c
    c = consensus([up(row("a.op1.net", 0, 5), "192.0.2.7"), up(row("a.op2.net", 1, 5), "192.0.2.8")], T); assert c["ok"] and c["n_roots"] == 2, c
    assert root_of({"server": "ntp1.wiktel.com", "stratum": 1, "refid": "GPS"}) == "wiktel.com"
    # the floor: two near-identical tight intervals never give a sub-ms half-width
    c = consensus([row("a.op1.net", 0, 0.2), row("a.op2.net", 0.1, 0.2)], T); assert c["ok"] and c["h_ns"] == 1e6, c
    # randomised: honest servers within their bounds always contain the truth
    for _ in range(300):
        rows = [row(f"s.op{k}.net", rnd.uniform(-1, 1) * b, b) for k, b in enumerate(rnd.uniform(3, 40) for _ in range(rnd.randint(2, 7)))]
        c = consensus(rows, T)
        assert c["ok"] and abs(c["E_ns"] - E_true) <= c["h_ns"] + 1, c
    # THE FEED with an unreadable adj (no hardware): step() keeps reading exchanges, consensus refuses BY NAME, and it recovers
    import tempfile
    fd_ = NtsFeed(os.path.join(tempfile.mkdtemp(), "rawstats"), "/dev/null")
    fd_._d_now = lambda: (10 ** 18, 37 * 10 ** 9); fd_._refresh_hosts = lambda: None; fd_._read_new = lambda: []
    def _deny(): raise OSError(13, "Permission denied")
    fd_._adj_ppm = _deny
    for _ in range(3): fd_.step()
    fd_.rows = [{"server": "a.op1.net", "t_phc_ns": 10 ** 18, "E_ns": 0.0, "bound_ns": 5e6},
                {"server": "a.op2.net", "t_phc_ns": 10 ** 18, "E_ns": 0.0, "bound_ns": 5e6}]
    c = consensus(fd_.snapshot(), 10 ** 18); assert not c["ok"] and "could not be read" in c["why"], c
    fd_._adj_ppm = lambda: -3.0; fd_.adj = []; fd_.step()
    c = consensus(fd_.snapshot(), 10 ** 18); assert c["ok"] and abs(c["per_operator"][0]["b"] - 5e6) < 1, c
    print("consensus OK: operators not servers; liars outvoted; no majority refused; rate carry incl. applied adj; floor; truth always "
          "inside; a Marzullo tie between disjoint regions is a split either way round; one upstream is one witness; a REALTIME jump refuses", flush=True)
    print("bbgld_nts selftest OK", flush=True)


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
    else: print(__doc__)
