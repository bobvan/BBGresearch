#!/usr/bin/env python3
"""bbgad@extts -- an external PPS IN as a COMPARISON arm (Bob, 2026-10-05: "a PPS IN is for comparison, never steering").

Timestamps an external 1 PPS on an i210/i226 SDP pin with the PHC (EXTTS) and feeds bbgld one observation per second:
    z_ns = -(PHC timestamp of the edge, wrapped to the nearest second)
which is the same sign convention as the EXTINT arm (tm2servo's phase: PHC ahead => negative), so the arm's KF bias is
the offset of THIS reference from the steering one (on MadHat: GNSSDO+ vs the X20P) plus cable/receiver delays.  Never
steers -- it is a bias arm.  It cannot be steered FROM by construction: bbgld folds it into the KF; only EXTINT drives
the servo.

Edges: the i210 timestamps BOTH edges (rising-only is rejected), so a 5 ms pulse yields a falling edge ~+5 ms; only the
edge within +-gate of a whole second is the observation.  Everything else is COUNTED and reported as health: on MadHat a
stray edge +143..+196 us after the PPS has been on SDP2 since 2026-10-04 16:32Z (Caleb), cause open.

Pin hygiene (RULE 2 / phcguard): refuses on a host whose PHC is declared off-limits; claims only its own pin and EXTTS
channel, which must not be held by another pin (it checks the table first, like sdprelease); never touches a PEROUT.
    bbgad_extts.py --pin 2 --chan 0 --name gnssdo-pps --sigma 5        (as root)
    bbgad_extts.py --selftest
"""
import argparse, fcntl, json, os, select, socket, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
VERSION = "2026-10-05"
MAGIC = ord('=')
def _ioc(d, nr, size): return (d << 30) | (size << 16) | (MAGIC << 8) | nr
EXTTS1, PIN_GET2, PIN_SET2 = _ioc(1, 2, 16), _ioc(3, 15, 96), _ioc(1, 16, 96)
PF_NONE, PF_EXTTS = 0, 1
ENABLE = 1 << 0
EVENT_FMT = "<qIIII2I"; EVENT_SZ = struct.calcsize(EVENT_FMT)   # ptp_extts_event: {s64 sec,u32 nsec,u32 rsv} u32 index, u32 flags, u32 rsv[2] = 32 B


def wrap_ns(sec, nsec):
    """Offset of a timestamp from the nearest whole second, ns, in (-5e8, 5e8]."""
    return nsec - 1_000_000_000 if nsec > 500_000_000 else nsec


def classify(events, gate_ns, width_ns=5_000_000, width_tol_ns=100_000):
    """events: (sec, nsec) within one wall second.  Returns (pps_offset_ns or None, n_falling, n_stray).
    The PPS edge is the one within +-gate of a whole second; the falling edge is expected at +width; anything else is a
    STRAY -- a defect of the comparison input, counted and reported, never observed."""
    offs = [wrap_ns(s, n) for s, n in events]
    near = [o for o in offs if abs(o) <= gate_ns]
    falling = [o for o in offs if abs(o - width_ns) <= width_tol_ns]
    stray = len(offs) - len(near) - len(falling)
    if len(near) != 1:
        return None, len(falling), stray + len(near)
    return near[0], len(falling), stray


def labels(events, gate_ns, width_ns=5_000_000, width_tol_ns=100_000):
    """Per event: (offset_ns, 'pps' | 'falling' | 'stray').  Same rule as classify(), event by event, for the raw log."""
    out = []
    for s_, n_ in events:
        o = wrap_ns(s_, n_)
        out.append((o, "pps" if abs(o) <= gate_ns else "falling" if abs(o - width_ns) <= width_tol_ns else "stray"))
    return out


LOG_COLS = "t_host,sec,nsec,offset_ns,class,observed"


def _log_events(path, now, events, gate_ns, width_ns, observed_off):
    """EVERY raw EXTTS event, gated or not (2026-10-11, Bob: fix the extts logging).  During MadHat's 10-10/11 free-run the
    PHC drifted past the +-20 us gate within ~75 s and every GNSSDO+ edge was counted as a stray and DISCARDED -- the one
    X20P-independent record of that window was lost.  A gate is DATA (CLAUDE.md): what it rejects must be recoverable."""
    if not path: return
    new = not os.path.exists(path)
    with open(path, "a") as f:
        if new: f.write(LOG_COLS + "\n")
        for (s_, n_), (o, c) in zip(events, labels(events, gate_ns, width_ns)):
            f.write(f"{now:.3f},{s_},{n_},{o},{c},{int(c == 'pps' and observed_off == o)}\n")


def pin_table(fd, n=4):
    out = {}
    for i in range(n):
        b = fcntl.ioctl(fd, PIN_GET2, struct.pack("<64sIII5I", b"", i, 0, 0, 0, 0, 0, 0, 0))
        _nm, _idx, func, chan = struct.unpack("<64sIII5I", b)[:4]; out[i] = (func, chan)
    return out


def run(a):
    from phcguard import require_writable
    require_writable(a.dev, "bbgad@extts")
    if a.log is None: a.log = f"/var/lib/bbgld/extts-{a.name}.csv"
    fd = open(a.dev, "rb+", buffering=0)
    tab = pin_table(fd)
    holder = [p for p, (f, c) in tab.items() if f == PF_EXTTS and c == a.chan and p != a.pin]
    if holder:
        sys.exit(f"REFUSING: EXTTS ch{a.chan} is held by SDP{holder[0]}; pick a free channel. Nothing changed.")
    if tab.get(a.pin, (0, 0))[0] not in (PF_NONE, PF_EXTTS):
        sys.exit(f"REFUSING: SDP{a.pin} is {tab[a.pin]} (a PEROUT?) -- this daemon never repurposes a driven pin.")
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", a.pin, PF_EXTTS, a.chan, 0, 0, 0, 0, 0))
    fcntl.ioctl(fd, EXTTS1, struct.pack("<II2I", a.chan, ENABLE, 0, 0))
    print(f"EXTTS ch{a.chan} <- SDP{a.pin} armed; arm '{a.name}' sigma {a.sigma} ns; gate +-{a.gate_us} us", flush=True)
    sock = None; n_obs = n_fall = n_stray = n_missing = 0; last_health = 0.0
    def connect():
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.connect(a.sock)
        s.sendall((json.dumps({"hello": {"observer": f"extts-{a.name}", "version": VERSION,
                   "arms": [{"name": a.name, "sigma_ns": a.sigma, "kind": "PPS IN (comparison)", "auth": "GNSS (separate receiver)", "bias": True}]}}) + "\n").encode())
        return s
    pend = []; sec_open = None
    try:
        while True:
            r, _, _ = select.select([fd], [], [], 1.5)
            now = time.time()
            if r:
                buf = os.read(fd.fileno(), EVENT_SZ)
                if len(buf) == EVENT_SZ:
                    sec, nsec, _rsv, idx, *_ = struct.unpack(EVENT_FMT, buf)
                    if idx == a.chan: pend.append((sec, nsec))
            # close a second's window 0.6 s after its first event
            if pend and (sec_open is None): sec_open = now
            if sec_open is not None and now - sec_open > 0.6:
                off, fa, st = classify(pend, a.gate_us * 1000, int(a.width_ms * 1e6))
                try:
                    _log_events(a.log, now, pend, a.gate_us * 1000, int(a.width_ms * 1e6), off)
                except OSError as e:
                    print(f"extts log write failed: {e}", flush=True)
                n_fall += fa; n_stray += st; pend = []; sec_open = None
                if off is None:
                    n_missing += 1
                else:
                    try:
                        if sock is None: sock = connect()
                        sock.sendall((json.dumps({"obs": {"arm": a.name, "z_ns": -float(off), "sigma_ns": a.sigma, "t": now}}) + "\n").encode())
                        n_obs += 1
                    except OSError as e:
                        print(f"bbgld unreachable ({e}); retrying", flush=True); sock = None
            if now - last_health > 60 and sock is not None:
                ok = n_missing == 0 and n_stray == 0
                msg = {"health": {"key": f"extts:{a.name}", "ok": ok, "max_age_s": 300, "t": now,
                       "summary": f"SDP{a.pin} last ~60 s: {n_obs} PPS obs, {n_fall} falling edges, {n_stray} STRAY edges, {n_missing} s without a PPS edge",
                       "detail": {"obs": n_obs, "falling": n_fall, "stray": n_stray, "missing": n_missing}}}
                try: sock.sendall((json.dumps(msg) + "\n").encode())
                except OSError: sock = None
                n_obs = n_fall = n_stray = n_missing = 0; last_health = now
    finally:
        try: fcntl.ioctl(fd, EXTTS1, struct.pack("<II2I", a.chan, 0, 0, 0))
        except OSError: pass


def _selftest():
    assert wrap_ns(5, 999_999_000) == -1000 and wrap_ns(5, 1200) == 1200
    # MadHat's measured second: PPS at -737 ns, stray +143 us, falling edge +5.000 ms
    assert EVENT_SZ == 32
    off, fa, st = classify([(9, 999_999_263), (10, 143_000), (10, 5_000_000)], 20_000)
    assert off == -737 and fa == 1 and st == 1, (off, fa, st)             # MadHat: one stray per second
    off, fa, st = classify([(9, 999_999_263), (10, 5_000_000)], 20_000)
    assert off == -737 and fa == 1 and st == 0                             # a clean input
    off, fa, st = classify([(10, 143_000), (10, 5_000_000)], 20_000)       # PPS missing: no observation
    assert off is None
    off, fa, st = classify([(10, 100), (10, 900)], 20_000)                 # two edges in the gate: ambiguous, refuse
    assert off is None
    # the 2026-10-10/11 MadHat free-run: the PHC 9.19 ms off, so the GNSSDO+ edge lands far outside the gate.  It must still
    # be LOGGED, with its offset, as a stray -- the case that was lost.
    import tempfile
    p = os.path.join(tempfile.mkdtemp(), "x.csv"); ev = [(10, 9_190_000), (10, 14_190_000)]
    off, fa, st = classify(ev, 20_000)
    _log_events(p, 123.0, ev, 20_000, 5_000_000, off)
    rows = open(p).read().splitlines()
    assert off is None and rows[0] == LOG_COLS and rows[1].split(",")[3:] == ["9190000", "stray", "0"], rows
    _log_events(p, 124.0, [(9, 999_999_263), (10, 5_000_000)], 20_000, 5_000_000, -737)
    assert open(p).read().splitlines()[3].endswith("-737,pps,1"), open(p).read()
    print("selftest OK -- the PPS edge is the one inside the gate; stray and falling edges are counted, never observed; "
          "EVERY edge is logged, including a free-running PHC's 9.19 ms 'stray'")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@extts -- external PPS as a comparison arm")
    ap.add_argument("--dev", default="/dev/ptp0"); ap.add_argument("--pin", type=int, default=2); ap.add_argument("--chan", type=int, default=0)
    ap.add_argument("--name", default="gnssdo-pps"); ap.add_argument("--sigma", type=float, default=5.0)
    ap.add_argument("--gate-us", type=float, default=20.0); ap.add_argument("--width-ms", type=float, default=5.0); ap.add_argument("--sock", default="/run/bbgld/bbgad.sock")
    ap.add_argument("--log", default=None, help="raw event CSV, every edge gated or not (default /var/lib/bbgld/extts-<name>.csv; '' = off)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    _selftest() if a.selftest else run(a)
