#!/usr/bin/env python3
"""bbgad@ntp -- each NTP/NTS peer of the host's time daemon as its OWN arm, re-referenced to the PHC.

Reads the daemon's per-peer measurements (ntpsec `ntpq -pn` today; chrony's `chronyc -c sources/sourcestats/authdata` when
a host moves to chrony -- docs/design/bbgld-process-architecture.md), never steers, never talks NTP itself.  One arm per
peer, because each peer's bias is that path's asymmetry plus that server's offset, and averaging peers would hide exactly
the disagreement a network arm exists to show.

Re-reference: ntpq's offset o = T_peer - T_sys.  With d = (PHC - CLOCK_REALTIME) - TAI_UTC, the PHC's error against the
peer is e = d - o, and the arm observation (EXTINT's sign convention, PHC ahead => negative) is z = o - d.
Per peer the arm carries: auth (from the daemon's config: 'nts' on the server line => NTS(configured, not verified);
else NONE), refid/stratum (PROVENANCE: peers sharing one upstream are one source, not N), sigma = max(jitter, floor).
Only a NEW sample (ntpq 'when' reset) is sent.  Millisecond-class: in the KF these arms are near-zero weight while EXTINT
is up; their job is liveness, disagreement and the coarse bound (time-distribution-and-trust).
    bbgad_ntp.py [--period 16] [--tai-utc 37]      bbgad_ntp.py --selftest
"""
import argparse, ctypes, json, os, re, socket, subprocess, sys, time

VERSION = "2026-11-05-witness"


def parse_ntpq(text):
    """Rows of `ntpq -pn` -> list of dicts: tally, remote, refid, st, when_s, reach, delay_ms, offset_ms, jitter_ms."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^([ *+#ox.-])(\S+)\s+(\S+)\s+(\d+)\s+\S+\s+(\S+)\s+(\S+)\s+(\S+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", line)
        if not m: continue
        tally, remote, refid, st, when, poll, reach, delay, off, jit = m.groups()
        w = when
        when_s = (0 if w == "-" else int(w[:-1]) * 60 if w.endswith("m") else int(w[:-1]) * 3600 if w.endswith("h") else int(w))
        try: poll_s = int(poll[:-1]) * (60 if poll.endswith("m") else 3600 if poll.endswith("h") else 86400 if poll.endswith("d") else 1) \
            if poll[-1:].isalpha() else int(poll)
        except ValueError: poll_s = None
        out.append({"tally": tally.strip(), "remote": remote, "refid": refid, "st": int(st), "when_s": when_s, "poll_s": poll_s, "reach": reach,
                    "delay_ms": float(delay), "offset_ms": float(off), "jitter_ms": float(jit)})
    return out


def nts_peers(conf="/etc/ntpsec/ntp.conf"):
    try:
        return {l.split()[1] for l in open(conf) if l.strip().startswith(("server", "pool")) and re.search(r"\bnts\b", l)}
    except OSError:
        return set()


def phc_minus_realtime(dev="/dev/ptp0"):
    class TS(ctypes.Structure): _fields_ = [("s", ctypes.c_long), ("ns", ctypes.c_long)]
    lib = ctypes.CDLL("libc.so.6", use_errno=True)
    fd = os.open(dev, os.O_RDONLY); clk = ((~fd) << 3) | 3
    a, b, c = TS(), TS(), TS()
    lib.clock_gettime(0, ctypes.byref(a)); lib.clock_gettime(clk, ctypes.byref(b)); lib.clock_gettime(0, ctypes.byref(c))
    os.close(fd)
    rt = (a.s + c.s) / 2 + (a.ns + c.ns) / 2e9
    return (b.s + b.ns / 1e9) - rt


def observation(offset_ms, d_s):
    """z in ns: o - d, with o the peer offset and d = (PHC - REALTIME) - TAI_UTC."""
    return offset_ms * 1e6 - d_s * 1e9


# ---------------------------------------------------------------- the NTP PHASE WITNESS (2026-11-05)
# ONE absolute observation for bbgld's EXTINT phase-move cross-check: w = PHC - UTC(NTP) in EXTINT's sign convention, i.e.
# the phase an HONEST EXTINT edge would read now.  REALTIME is the transfer clock (ntpd disciplines it to the peers), so
# w = o_sys - d with o_sys ntpd's own combined offset and d = (PHC - REALTIME) - TAI_UTC read NOW; the peers' individual
# offsets (each its own `when` old) only feed the agreement test, which involves no PHC and so no PHC drift.  Its integer
# comes from the time daemon, never the KF, so its cell is infinite -- the one property every other arm on NewHat lacked.
# INDEPENDENCE GUARD (designed with Caleb and ntp-98): the witness is the SET of peers proven independent of this host's
# clocks and of the BBG solve; anything not positively cleared fails CLOSED to 'unresolved', which gates the witness only
# (timekeeping goes on).  Re-checked on every evaluation.
LOCAL_DRIVERS = ("refclock", "fudge")
BRIDGES = ("phc2sys", "chronyd", "timemaster")


def conf_lines(conf, _seen=None):
    """Every non-comment line of the ntpd config and its includefiles.  Raises OSError if any file cannot be read --
    an unreadable include is a config the guard cannot clear."""
    seen = set() if _seen is None else _seen
    if conf in seen: return []
    seen.add(conf); out = []
    for raw in open(conf):
        l = raw.split("#", 1)[0].strip()
        if not l: continue
        out.append(l)
        if l.split()[0] == "includefile" and len(l.split()) > 1:
            out += conf_lines(l.split()[1], seen)
    return out


def guard_config(lines):
    """None if clear, else why not: no local reference clock (ntpsec's SHM and PPS drivers are `refclock shm|pps`, caught by
    the first token), no `fudge`, no 127.127.* pseudo-address.  A whole-line shm/pps regex was dropped (ntp-98's review): it
    fired on an innocently named server such as pps.ntp.example."""
    for l in lines:
        w = l.split(); k = w[0].lower()
        if k in LOCAL_DRIVERS: return f"local reference clock configured ({l})"
        if k in ("server", "peer", "pool") and len(w) > 1 and w[1].startswith("127.127."): return f"local driver address ({l})"
    return None


def running_bridges(proc="/proc"):
    """Names of PHC->REALTIME bridges (or other clock daemons) running on this host."""
    found = set()
    try:
        for pid in os.listdir(proc):
            if not pid.isdigit(): continue
            try: c = open(f"{proc}/{pid}/comm").read().strip()
            except OSError: continue
            if c in BRIDGES: found.add(c)
    except OSError:
        found.add("<cannot read /proc>")
    return sorted(found)


def fleet_ips(path):
    """Every address of every BBG clock and bbgnd host listed in the fleet file ({"hosts": [...]}), as PARSED ip_address
    objects -- compared with the parsed peer, never as text, so an IPv6 address in another textual form cannot slip past
    (ntp-98's review).  Raises on a missing file or a name that does not resolve: either means a peer cannot be CLEARED."""
    import ipaddress
    hosts = json.load(open(path))["hosts"]
    ips = set()
    for h in hosts:
        try: ips.add(ipaddress.ip_address(h)); continue
        except ValueError: pass
        infos = socket.getaddrinfo(h, None)
        if not infos: raise OSError(f"fleet host {h} resolves to nothing")
        ips |= {ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos}
    return ips


FLEET_CACHE = {"ips": None, "mtime": None, "t": 0.0}
FLEET_REFRESH_S = 600.0


def fleet_cached(path, now=None):
    """fleet_ips() resolved once and refreshed every FLEET_REFRESH_S or when the file changes; a DNS failure on a refresh
    keeps the last good set (ntp-98: a resolver blip must not disable the witness).  Fails CLOSED (None) only if the file
    is unreadable or has never resolved."""
    now = time.time() if now is None else now
    try: mt = os.path.getmtime(path)
    except OSError: FLEET_CACHE.update(ips=None, mtime=None); return None
    if FLEET_CACHE["ips"] is not None and mt == FLEET_CACHE["mtime"] and now - FLEET_CACHE["t"] < FLEET_REFRESH_S:
        return FLEET_CACHE["ips"]
    try:
        FLEET_CACHE.update(ips=fleet_ips(path), mtime=mt, t=now)
    except (OSError, ValueError, KeyError, TypeError):
        if mt != FLEET_CACHE["mtime"]: FLEET_CACHE.update(ips=None, mtime=mt)   # a CHANGED file must resolve, or fail closed
    return FLEET_CACHE["ips"]


def parse_rv(text):
    """`ntpq -c rv` -> dict of the system variables the witness needs (offset ms, leap, stratum, sys_jitter ms)."""
    v = {}
    for m in re.finditer(r"(\w+)=(\"[^\"]*\"|[^,\s]+)", text):
        v[m.group(1)] = m.group(2).strip('"')
    out = {"leap": v.get("leap"), "stratum": int(v["stratum"]) if v.get("stratum", "").isdigit() else None}
    for k in ("offset", "sys_jitter", "rootdisp"):
        try: out[k] = float(v[k])
        except (KeyError, ValueError): out[k] = None
    return out


def witness(peers, rv, lines, bridges, fleet, d_s, phc_rt_s, tai_utc, min_up=3, max_spread_ms=5.0, asym_ms=2.0,
            delay_frac=0.5, max_age_polls=3.0, cal_delay_ms=None):
    """The witness from one evaluation's readings (pure, so the selftest can drive every branch).  Returns the message
    dict: resolved, w_ns, bound_ns, why, n_up, spread_ns, peers.
    BOUND (ntp-98's review, 2026-11-06): B = max(asym_ms, delay_frac * median survivor delay) + max(sys_jitter, SEM), with
    SEM = sd of the per-UPSTREAM offsets / sqrt(n_up).  The asymmetry term scales with the MEASURED path delay (an NTP offset's
    error is bounded by delay/2), so a bad-Wi-Fi night widens B and the witness goes 'unresolved' rather than mislabel an honest
    edge; delay_frac below 0.5 is a HOST CALIBRATION and must cite its measurement.  The range of offsets is only the outlier
    GATE: as an uncertainty term it grows with more peers, which is backwards."""
    def no(why, **kw): return dict(resolved=False, why=why, **kw)
    if lines is None: return no("ntpd config unreadable")
    g = guard_config(lines)
    if g: return no(g)
    if bridges: return no(f"clock bridge running: {', '.join(bridges)}")
    if fleet is None: return no("fleet list unavailable: peers cannot be cleared of being BBG clocks")
    import ipaddress
    for p in peers:
        try: a = ipaddress.ip_address(p["remote"])
        except ValueError: return no(f"peer {p['remote']} is not a network address")
        if a.is_loopback or p["remote"].startswith("127.127.") or p["st"] == 0:
            return no(f"local reference in the peer table ({p['remote']} refid {p['refid']})")
    if round(phc_rt_s) != round(tai_utc):
        return no(f"PHC - REALTIME = {phc_rt_s:+.3f} s, not +{tai_utc:.0f} s: wrong second, the witness says nothing")
    if rv is None or rv.get("offset") is None: return no("ntpd system variables unavailable")
    if rv.get("leap") in ("11", "3"): return no("ntpd reports itself unsynchronised (leap 11)")
    if not any(p["tally"] == "*" for p in peers): return no("ntpd has no system peer")
    sysp = next(p for p in peers if p["tally"] == "*")
    def fresh(p, k): return p.get("poll_s") is None or p["when_s"] < k * p["poll_s"]
    if not fresh(sysp, 2.0):
        return no(f"system peer {sysp['remote']} last sampled {sysp['when_s']} s ago (poll {sysp['poll_s']} s)")
    def ours(p): return ipaddress.ip_address(p["remote"]) in fleet
    used = [p for p in peers if p["tally"] in ("*", "+") and p["reach"] != "0" and not ours(p) and fresh(p, max_age_polls)]
    excl = [p["remote"] for p in peers if ours(p)]
    ups = {}
    for p in used: ups.setdefault(p["refid"] if p["st"] > 1 else p["remote"], []).append(p)
    if len(ups) < min_up:
        return no(f"sparse: {len(ups)} independent upstream(s) among the selected network peers, need {min_up}"
                  + (f" ({len(excl)} excluded as fleet)" if excl else ""), n_up=len(ups))
    offs = [p["offset_ms"] for p in used]
    spread = max(offs) - min(offs)
    if spread > max_spread_ms:
        return no(f"peers disagree: spread {spread:.2f} ms > {max_spread_ms:.2f} ms", n_up=len(ups), spread_ns=spread * 1e6)
    up_off = [sorted(q["offset_ms"] for q in v)[len(v) // 2] for v in ups.values()]
    mu = sum(up_off) / len(up_off)
    sem = (sum((x - mu) ** 2 for x in up_off) / (len(up_off) - 1)) ** 0.5 / len(up_off) ** 0.5
    dly = sorted(p["delay_ms"] for p in used)[len(used) // 2]
    if delay_frac < 0.5:
        # a CALIBRATED delay_frac is valid only on the path it was measured on (Caleb's review, 11-06): queueing asymmetry
        # -- e.g. our own bulk pulls up FoB1's uplink -- always shows first as ADDED delay, so inflation -> unresolved
        if cal_delay_ms is None:
            return no(f"delay_frac {delay_frac} is a calibration but no calibration delay was given (--witness-cal-delay-ms)", n_up=len(ups))
        if dly > 1.3 * cal_delay_ms or dly > cal_delay_ms + 5.0:
            return no(f"path delay inflated: median survivor delay {dly:.1f} ms vs {cal_delay_ms:.1f} ms in the calibration window "
                      f"(asymmetry no longer bounded by the calibration)", n_up=len(ups), delay_ns=dly * 1e6)
    asym = max(asym_ms, delay_frac * dly)
    bound_ms = asym + max(sem, rv.get("sys_jitter") or 0.0)
    return dict(resolved=True, w_ns=observation(rv["offset"], d_s), bound_ns=bound_ms * 1e6, n_up=len(ups),
                spread_ns=spread * 1e6, asym_ns=asym * 1e6, sem_ns=sem * 1e6, delay_ns=dly * 1e6,
                why=f"{len(used)} peers, {len(ups)} independent upstreams"
                + (f", {len(excl)} excluded as fleet" if excl else ""), peers=[p["remote"] for p in used])


def ntpq_rv():
    return parse_rv(subprocess.run(["ntpq", "-c", "rv"], capture_output=True, text=True, timeout=10).stdout)


def run(a):
    last_when = {}; sock = None; announced = set()
    while True:
        try:
            if sock is None:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); sock.connect(a.sock); announced = set()
            peers = parse_ntpq(subprocess.run(["ntpq", "-pn"], capture_output=True, text=True, timeout=10).stdout)
            nts = nts_peers(a.conf); d = phc_minus_realtime(a.dev) - a.tai_utc
            new_arms = [p for p in peers if p["remote"] not in announced]
            if new_arms:
                arms = [{"name": f"ntp:{p['remote']}", "sigma_ns": max(p["jitter_ms"], a.floor_ms) * 1e6, "bias": True,
                         "prior_sd_ns": 10e6,      # an NTP path's offset+asymmetry is honestly unknown to ~10 ms a priori
                         "kind": f"NTP st{p['st']} refid {p['refid']}",
                         "auth": "NTS(configured, not verified)" if p["remote"] in nts else "NONE"} for p in peers]
                sock.sendall((json.dumps({"hello": {"observer": "ntp", "version": VERSION, "arms": arms}}) + "\n").encode())
                announced |= {p["remote"] for p in peers}
            for p in peers:
                k = p["remote"]
                if k in last_when and p["when_s"] >= last_when[k]:
                    last_when[k] = p["when_s"]; continue          # no new sample since last look
                last_when[k] = p["when_s"]
                if p["reach"] == "0": continue
                # TIMESTAMPED (2026-10-06): the peer's offset was measured `when` seconds ago (ntpq 'when', 1 s steps, 1 min once
                # it prints "m"), so that is the instant z describes; bbgld relates it to now through the KF frequency.  d is
                # read NOW, not at the sample: PHC - REALTIME moves at most ~0.3 us/s even free-running, i.e. tens of us over
                # one poll -- three orders below this arm's ms-class sigma, so it is not worth a history.
                now = time.time()
                sock.sendall((json.dumps({"obs": {"arm": f"ntp:{k}", "z_ns": observation(p["offset_ms"], d),
                                                  "sigma_ns": max(p["jitter_ms"], a.floor_ms) * 1e6, "t": now,
                                                  "t_obs": now - p["when_s"]}}) + "\n").encode())
            try: lines = conf_lines(a.conf)
            except OSError: lines = None
            fleet = fleet_cached(a.fleet)
            try: rv = ntpq_rv()
            except (OSError, subprocess.SubprocessError): rv = None
            wit = witness(peers, rv, lines, running_bridges(), fleet, d, d + a.tai_utc, a.tai_utc,
                          a.witness_min_up, a.witness_max_spread_ms, a.witness_asym_ms, a.witness_delay_frac,
                          cal_delay_ms=a.witness_cal_delay_ms)
            wit["t"] = time.time()
            sock.sendall((json.dumps({"witness": wit}) + "\n").encode())
            ups = {}
            for p in peers: ups.setdefault(p["refid"] if p["st"] > 1 else p["remote"], []).append(p["remote"])
            sock.sendall((json.dumps({"health": {"key": "ntp:peers", "ok": any(p["reach"] != "0" for p in peers), "max_age_s": 600,
                "t": time.time(), "summary": f"{len(peers)} peers, {len(ups)} independent upstream(s): "
                + "; ".join(f"{u} <- {len(v)}" for u, v in ups.items()) + f"; PHC-REALTIME-TAI {d*1e6:+.1f} us"}}) + "\n").encode())
        except (OSError, subprocess.SubprocessError) as e:
            print(f"fault: {type(e).__name__}: {e}; retry", flush=True); sock = None
        time.sleep(a.period)


def _selftest():
    sample = """     remote           refid      st t when poll reach   delay   offset   jitter
===============================================================================
*10.168.60.5     .GPS.            1 u 1002 1024  377   0.1613   0.2208   1.5536
+10.168.60.20    10.168.60.5      2 u   17m 1024  377   0.3015  -0.1251   1.4590
 10.168.60.28    10.168.60.5      2 u    -  1024    0   0.0000   0.0000   0.0000"""
    rows = parse_ntpq(sample)
    assert [r["remote"] for r in rows] == ["10.168.60.5", "10.168.60.20", "10.168.60.28"] and rows[1]["when_s"] == 1020 and rows[0]["tally"] == "*"
    assert rows[2]["reach"] == "0"
    # sign: a peer 0.22 ms AHEAD of the system clock, PHC exactly REALTIME + 37 s => system (and PHC) behind => z positive
    assert abs(observation(0.2208, 0.0) - 220800.0) < 1e-6
    # PHC 5 us ahead of REALTIME+37 s: the PHC is 5 us further ahead of the peer than the system clock is
    assert abs(observation(0.0, 5e-6) - (-5000.0)) < 1e-6
    # ---- the witness and its guard: a COMPLIANT host must resolve (the test of the test), and every guard must FIRE
    peers = [dict(tally="*", remote="162.159.200.1", refid="10.20.8.4", st=3, when_s=30, reach="377", delay_ms=12.0, offset_ms=0.4, jitter_ms=0.3),
             dict(tally="+", remote="23.186.168.1", refid=".GPS.", st=1, when_s=40, reach="377", delay_ms=20.0, offset_ms=1.1, jitter_ms=0.5),
             dict(tally="+", remote="198.51.100.7", refid=".PPS.", st=1, when_s=50, reach="377", delay_ms=25.0, offset_ms=-0.6, jitter_ms=0.6),
             dict(tally="+", remote="203.0.113.9", refid="192.0.2.1", st=2, when_s=20, reach="377", delay_ms=30.0, offset_ms=0.2, jitter_ms=0.4),
             dict(tally=" ", remote="192.0.2.55", refid=".INIT.", st=16, when_s=0, reach="0", delay_ms=0.0, offset_ms=0.0, jitter_ms=0.0)]
    rv = parse_rv('associd=0 status=0615 leap_none, sync_ntp, 1 event, clock_sync,\nversion="ntpd ntpsec-1.2.3", leap=00, '
                  'stratum=3, precision=-20, rootdelay=12.3, rootdisp=20.1,\noffset=0.350000, frequency=-12.3, sys_jitter=0.420000')
    assert rv["leap"] == "00" and rv["stratum"] == 3 and abs(rv["offset"] - 0.35) < 1e-12 and abs(rv["sys_jitter"] - 0.42) < 1e-12
    conf = ["server time.cloudflare.com nts bias -0.0025 iburst", "server ntp1.wiktel.com nts iburst", "driftfile /var/lib/ntpsec/ntp.drift"]
    import ipaddress as _ip
    for p in peers: p["poll_s"] = 1024
    W = lambda **kw: witness(**{**dict(peers=peers, rv=rv, lines=conf, bridges=[], fleet=set(), d_s=-4.4e-3, phc_rt_s=37.0 - 4.4e-3,
                                       tai_utc=37.0), **kw})
    ok = W()
    assert ok["resolved"] and ok["n_up"] == 4 and abs(ok["w_ns"] - (0.35e6 + 4.4e6)) < 1.0 and ok["peers"][0] == "162.159.200.1", ok
    # B = max(asym, 0.5 x median survivor delay 25 ms) + max(sys_jitter 0.42, SEM over 4 upstreams 0.35): 12.5 + 0.42 ms
    assert abs(ok["bound_ns"] - (12.5 + 0.42) * 1e6) < 1.0 and abs(ok["spread_ns"] - 1.7e6) < 1.0 and abs(ok["sem_ns"] - 0.3497e6) < 100, ok
    cal = W(delay_frac=0.05, cal_delay_ms=24.0)                                 # a cited host calibration: asym floor 2 ms
    assert abs(cal["bound_ns"] - (2.0 + 0.42) * 1e6) < 1.0
    assert not W(delay_frac=0.05)["resolved"]                                   # a calibration without its delay: refused
    assert not W(delay_frac=0.05, cal_delay_ms=18.0)["resolved"]                # 25 > 1.3 x 18: inflated
    assert "inflated" in W(delay_frac=0.05, cal_delay_ms=19.0)["why"]           # 25 > 19 + 5
    # more agreeing INDEPENDENT peers must not WIDEN B (the range-based term did)
    more = peers + [dict(tally="+", remote="192.0.2.77", refid="198.18.0.1", st=2, when_s=10, poll_s=1024, reach="377", delay_ms=25.0,
                         offset_ms=0.3, jitter_ms=0.4)]
    assert W(peers=more)["bound_ns"] <= ok["bound_ns"] + 1.0
    fired = {
        "refclock":  W(lines=conf + ["refclock gpsd unit 0"]),
        "127.127":   W(lines=conf + ["server 127.127.28.0"]),
        "refclock shm": W(lines=conf + ["refclock shm unit 0"]),
        "unreadable": W(lines=None),
        "bridge":    W(bridges=["phc2sys"]),
        "no fleet":  W(fleet=None),
        "local peer": W(peers=peers + [dict(tally=" ", remote="127.127.22.0", refid=".PPS.", st=0, when_s=1, reach="377",
                                             delay_ms=0.0, offset_ms=0.0, jitter_ms=0.0)]),
        "wrong second": W(phc_rt_s=36.0),
        "unsync":    W(rv={**rv, "leap": "11"}),
        "no rv":     W(rv=None),
        "no sys peer": W(peers=[{**p, "tally": "+" if p["tally"] == "*" else p["tally"]} for p in peers]),
        "fleet excl -> sparse": W(fleet={_ip.ip_address("203.0.113.9"), _ip.ip_address("198.51.100.7")}),
        "stale sys peer": W(peers=[{**p, "when_s": 3000} if p["tally"] == "*" else p for p in peers]),
        "stale agreement peers -> sparse": W(peers=[p if p["tally"] == "*" else {**p, "when_s": 4000} for p in peers]),
        "spread":    W(peers=[{**p, "offset_ms": 5.0} if p["remote"] == "23.186.168.1" else p for p in peers]),
    }
    for k, v in fired.items():
        assert not v["resolved"] and v["why"], (k, v)
    assert "sparse" in fired["fleet excl -> sparse"]["why"] and "excluded as fleet" in fired["fleet excl -> sparse"]["why"]
    # a peer sharing one upstream is ONE source: two peers behind one refid count once
    two = [peers[0], {**peers[3], "refid": "10.20.8.4", "st": 3}, peers[1]]
    assert not W(peers=two)["resolved"] and W(peers=two)["n_up"] == 2
    # config with an includefile is followed, and a missing one fails closed
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        inc = os.path.join(td, "inc.conf"); main = os.path.join(td, "ntp.conf")
        open(inc, "w").write("refclock shm unit 0  # a gpsd bridge\n")
        open(main, "w").write(f"server time.cloudflare.com nts\nincludefile {inc}\n")
        assert guard_config(conf_lines(main)) is not None
        open(main, "w").write(f"server time.cloudflare.com nts\nincludefile {td}/missing.conf\n")
        try: conf_lines(main); raise AssertionError("missing include did not fail")
        except OSError: pass
        open(main, "w").write("# refclock in a comment is not a refclock\nserver time.cloudflare.com nts\n")
        assert guard_config(conf_lines(main)) is None
        fl = os.path.join(td, "fleet.json"); open(fl, "w").write('{"hosts": ["127.0.0.1", "localhost"]}')
        assert _ip.ip_address("127.0.0.1") in fleet_ips(fl)
        assert guard_config(["server pps.ntp.example nts iburst"]) is None          # an innocent name no longer fires
        # IPv6 in another textual form is still matched (parsed, not string-compared)
        assert _ip.ip_address("2001:0db8:0000:0000:0000:0000:0000:0001") in {_ip.ip_address("2001:db8::1")}
        # the cache: a resolver failure on refresh keeps the last good set; a missing file fails closed
        open(fl, "w").write('{"hosts": ["localhost"]}'); os.utime(fl, (1, 1)); FLEET_CACHE.update(ips=None, mtime=None, t=0.0)
        good = fleet_cached(fl, now=1000.0); assert good                       # resolved through getaddrinfo
        _gai = socket.getaddrinfo
        try:
            socket.getaddrinfo = lambda *a, **k: (_ for _ in ()).throw(OSError("resolver down"))
            assert fleet_cached(fl, now=1000.0 + FLEET_REFRESH_S + 1) == good
        finally:
            socket.getaddrinfo = _gai
        os.remove(fl); assert fleet_cached(fl, now=5000.0) is None
    print("selftest OK -- ntpq rows parsed (incl. 17m and '-'), unreachable peers kept but not observed, sign pinned both ways; "
          f"witness RESOLVES on a compliant host and every one of {len(fired)} guards fires closed; shared upstreams count once; "
          "includefiles followed, a missing one fails closed, a commented refclock passes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@ntp -- per-peer NTP/NTS arms from the time daemon")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--dev", default="/dev/ptp0")
    ap.add_argument("--conf", default="/etc/ntpsec/ntp.conf"); ap.add_argument("--tai-utc", type=float, default=37.0)
    ap.add_argument("--period", type=float, default=16.0); ap.add_argument("--floor-ms", type=float, default=0.5)
    ap.add_argument("--fleet", default="/etc/bbg/fleet.json", help='{"hosts": [...]}: every BBG clock and bbgnd host (all names)')
    ap.add_argument("--witness-min-up", type=int, default=3); ap.add_argument("--witness-max-spread-ms", type=float, default=5.0,
        help="outlier GATE on the range of the selected peers' offsets.  Basis: MEASURED NewHat 2026-11-06 00:43Z, 3.45 ms over its 4 "
             "survivors (Wi-Fi), while PHC-vs-ntpd-REALTIME agreed with EXTINT to 1.5 ms over 13 h (11-01/02): the range is a worst pair, not the witness's error")
    ap.add_argument("--witness-asym-ms", type=float, default=2.0, help="FLOOR on the path-asymmetry term")
    ap.add_argument("--witness-delay-frac", type=float, default=0.5,
        help="asymmetry term = this x the median survivor delay (0.5 = the delay/2 hard bound); lower only as a cited host calibration")
    ap.add_argument("--witness-cal-delay-ms", type=float, default=None,
        help="median survivor delay in the calibration window; REQUIRED with delay_frac < 0.5 (delay > 1.3x or +5 ms -> unresolved)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    _selftest() if a.selftest else run(a)
