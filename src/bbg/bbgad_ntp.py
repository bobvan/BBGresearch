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

VERSION = "2026-10-05"


def parse_ntpq(text):
    """Rows of `ntpq -pn` -> list of dicts: tally, remote, refid, st, when_s, reach, delay_ms, offset_ms, jitter_ms."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^([ *+#ox.-])(\S+)\s+(\S+)\s+(\d+)\s+\S+\s+(\S+)\s+\S+\s+(\S+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", line)
        if not m: continue
        tally, remote, refid, st, when, reach, delay, off, jit = m.groups()
        w = when
        when_s = (0 if w == "-" else int(w[:-1]) * 60 if w.endswith("m") else int(w[:-1]) * 3600 if w.endswith("h") else int(w))
        out.append({"tally": tally.strip(), "remote": remote, "refid": refid, "st": int(st), "when_s": when_s, "reach": reach,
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
    print("selftest OK -- ntpq rows parsed (incl. 17m and '-'), unreachable peers kept but not observed, sign pinned both ways")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@ntp -- per-peer NTP/NTS arms from the time daemon")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--dev", default="/dev/ptp0")
    ap.add_argument("--conf", default="/etc/ntpsec/ntp.conf"); ap.add_argument("--tai-utc", type=float, default=37.0)
    ap.add_argument("--period", type=float, default=16.0); ap.add_argument("--floor-ms", type=float, default=0.5)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    _selftest() if a.selftest else run(a)
