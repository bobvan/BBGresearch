#!/usr/bin/env python3
"""bbgnd_caster -- a minimal NTRIP caster: the first piece of bbgnd (docs/design/inter-clock-exchange-over-ntrip.md §8).

Every connection is initiated by a BBG clock (Bob, 2026-10-05): this process only accept()s.
  * SOURCE (NTRIP v1)   "SOURCE <password> /<MOUNT>"           -> the clock PUSHES its stream to <MOUNT>
  * POST   (NTRIP v2)   "POST /<MOUNT> HTTP/1.1", Ntrip-Version  -> same, v2
  * GET    "/<MOUNT>"   -> a subscriber receives every byte pushed to <MOUNT> from now on
  * GET    "/"          -> the sourcetable (STR lines, format "RTCM 3" with "1313" in the details)
One source per mount (a second SOURCE for a live mount is refused, never silently replaces it).  Slow subscribers are
dropped rather than allowed to stall the source.  No positions are ever placed in the sourcetable (a NEVER row).
Measured why it exists: the installed RTKLIB str2str, as a caster, accepted 0 of 4,096 pushed bytes.
Bring-up only: plain TCP and a shared source password on the lab network; NTRIP v2 over TLS with the NTS CA is the
production requirement (§5).   bbgnd_caster.py --port 2113 --password-file ~/.bbg-caster-pw     bbgnd_caster.py --selftest
"""
import collections, argparse, base64, os, queue, socket, sys, threading, time

VERSION = "2026-10-05"
MOUNTS = {}          # name -> {"src": addr, "since": t, "subs": [Queue], "bytes": n, "last": t}
LOCK = threading.Lock()


def log(m): print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "  " + m, flush=True)


def sourcetable():
    lines = []
    with LOCK:
        for m in sorted(MOUNTS):
            lines.append(f"STR;{m};{m};RTCM 3;1313(1);0;;;;0.00;0.00;0;0;bbgld;none;N;N;0;BBG clock {m}")
    body = "\r\n".join(lines + ["ENDSOURCETABLE"]) + "\r\n"
    return ("SOURCETABLE 200 OK\r\nServer: bbgnd_caster/" + VERSION + "\r\nContent-Type: text/plain\r\n"
            f"Content-Length: {len(body)}\r\n\r\n" + body).encode()


def read_head(c):
    buf = b""
    while b"\r\n\r\n" not in buf and b"\n\n" not in buf:
        d = c.recv(1024)
        if not d: break
        buf += d
        if len(buf) > 8192: break
    head, _, rest = buf.partition(b"\r\n\r\n") if b"\r\n\r\n" in buf else buf.partition(b"\n\n")
    return head.decode(errors="replace").splitlines(), rest


def is_obs(mount):
    """An UPLOAD mount ("<clock>-OBS"): raw observations that locate the sender, readable by bbgnd ALONE (exchange §9)."""
    return mount.upper().endswith("-OBS")


def basic_pw(hdr):
    auth = hdr.get("authorization", "")
    if not auth.lower().startswith("basic "): return None
    try: return base64.b64decode(auth[6:]).decode().split(":", 1)[-1]
    except Exception: return None


READER_PW = [None]          # bbgnd's reader password; None = no reader at all, so -OBS mounts are unreadable (fails closed)
RING_BYTES = 2_000_000      # per -OBS mount: replayed to a reader on connect, so a bbgnd restart loses nothing recent


def serve(c, addr, password):
    try:
        c.settimeout(15); lines, rest = read_head(c)
        if not lines: return
        first = lines[0].split(); hdr = {l.split(":", 1)[0].strip().lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
        if first[0] == "SOURCE" and len(first) >= 3:                                   # NTRIP v1 push
            ok = first[1] == password; mount = first[2].lstrip("/")
            return push(c, addr, mount, ok, rest, b"ICY 200 OK\r\n\r\n", b"ERROR - Bad Password\r\n")
        if first[0] == "POST" and len(first) >= 2:                                      # NTRIP v2 push
            auth = hdr.get("authorization", ""); ok = False
            if auth.lower().startswith("basic "):
                try: ok = base64.b64decode(auth[6:]).decode().split(":", 1)[-1] == password
                except Exception: ok = False
            return push(c, addr, first[1].lstrip("/"), ok, rest, b"HTTP/1.1 200 OK\r\nNtrip-Version: Ntrip/2.0\r\n\r\n",
                        b"HTTP/1.1 401 Unauthorized\r\n\r\n")
        if first[0] == "GET" and len(first) >= 2:
            mount = first[1].lstrip("/")
            if not mount:
                c.sendall(sourcetable()); return
            with LOCK: known = mount in MOUNTS
            if not known:
                c.sendall(sourcetable()); return
            if is_obs(mount) and (READER_PW[0] is None or basic_pw(hdr) != READER_PW[0]):
                c.sendall(b"HTTP/1.1 401 Unauthorized\r\n\r\n"); log(f"REFUSED reader {addr[0]} on upload mount /{mount}"); return
            v2 = "ntrip-version" in hdr
            c.sendall(b"HTTP/1.1 200 OK\r\nNtrip-Version: Ntrip/2.0\r\nContent-Type: gnss/data\r\n\r\n" if v2 else b"ICY 200 OK\r\n\r\n")
            q = queue.Queue(maxsize=256)
            with LOCK:
                MOUNTS[mount]["subs"].append(q); backlog = list(MOUNTS[mount].get("ring", []))
            for chunk in backlog:                   # replay the recent upload history first (frames are idempotent by key)
                c.sendall(chunk)
            log(f"subscriber {addr[0]} on /{mount}")
            c.settimeout(None)
            try:
                while True:
                    c.sendall(q.get())
            finally:
                with LOCK:
                    if mount in MOUNTS and q in MOUNTS[mount]["subs"]: MOUNTS[mount]["subs"].remove(q)
                log(f"subscriber {addr[0]} left /{mount}")
    except Exception as e:
        log(f"{addr[0]}: {type(e).__name__}: {e}")
    finally:
        try: c.close()
        except Exception: pass


def push(c, addr, mount, ok, rest, ok_reply, bad_reply):
    if not ok:
        c.sendall(bad_reply); log(f"REFUSED source {addr[0]} for /{mount}: bad password"); return
    with LOCK:
        if mount in MOUNTS and MOUNTS[mount].get("src"):
            c.sendall(b"ERROR - Mount Point Taken\r\n"); log(f"REFUSED second source {addr[0]} for live /{mount}"); return
        m = MOUNTS.setdefault(mount, {"subs": []}); m.update(src=addr[0], since=time.time(), bytes=0, last=None)
        if is_obs(mount): m.setdefault("ring", collections.deque()); m.setdefault("ring_bytes", 0)
    c.sendall(ok_reply); log(f"source {addr[0]} -> /{mount}")
    c.settimeout(60)
    try:
        data = rest
        while True:
            if data:
                with LOCK:
                    m["bytes"] += len(data); m["last"] = time.time(); subs = list(m["subs"])
                    if "ring" in m:
                        m["ring"].append(data); m["ring_bytes"] += len(data)
                        while m["ring_bytes"] > RING_BYTES: m["ring_bytes"] -= len(m["ring"].popleft())
                for q in subs:
                    try: q.put_nowait(data)
                    except queue.Full:
                        with LOCK:
                            if q in m["subs"]: m["subs"].remove(q)
                        log(f"dropped a slow subscriber on /{mount}")
            data = c.recv(4096)
            if not data: break
    finally:
        with LOCK: m["src"] = None
        log(f"source left /{mount} after {m['bytes']} B")


def main():
    ap = argparse.ArgumentParser(description="bbgnd_caster -- minimal NTRIP caster, clocks connect in")
    ap.add_argument("--port", type=int, default=2113); ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--password-file", default=os.path.expanduser("~/.bbg-caster-pw"))
    ap.add_argument("--reader-password-file", default=os.path.expanduser("~/.bbg-bbgnd-reader-pw"),
                    help="bbgnd's reader password for <clock>-OBS upload mounts (absent = no one may read them)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return _selftest()
    password = open(a.password_file).read().strip()
    if os.path.exists(a.reader_password_file): READER_PW[0] = open(a.reader_password_file).read().strip()
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind((a.bind, a.port)); s.listen(32)
    log(f"bbgnd_caster {VERSION} listening on {a.bind}:{a.port}")
    while True:
        c, addr = s.accept(); threading.Thread(target=serve, args=(c, addr, password), daemon=True).start()


def _selftest():
    import socket as so
    pw = "test-pw"; s = so.socket(); s.bind(("127.0.0.1", 0)); s.listen(8); port = s.getsockname()[1]
    def acc():
        while True:
            c, a = s.accept(); threading.Thread(target=serve, args=(c, a, pw), daemon=True).start()
    threading.Thread(target=acc, daemon=True).start()
    src = so.create_connection(("127.0.0.1", port)); src.sendall(f"SOURCE {pw} /MADHAT\r\nSource-Agent: t\r\n\r\n".encode())
    assert src.recv(64).startswith(b"ICY 200 OK")
    bad = so.create_connection(("127.0.0.1", port)); bad.sendall(b"SOURCE wrong /EVIL\r\n\r\n"); assert b"Bad Password" in bad.recv(64)
    dup = so.create_connection(("127.0.0.1", port)); dup.sendall(f"SOURCE {pw} /MADHAT\r\n\r\n".encode()); assert b"Taken" in dup.recv(64)
    sub = so.create_connection(("127.0.0.1", port)); sub.sendall(b"GET /MADHAT HTTP/1.0\r\nUser-Agent: NTRIP t\r\n\r\n"); assert sub.recv(64).startswith(b"ICY 200 OK")
    time.sleep(0.2); src.sendall(b"\xd3hello"); sub.settimeout(3); got = sub.recv(64); assert got == b"\xd3hello", got
    st = so.create_connection(("127.0.0.1", port)); st.sendall(b"GET / HTTP/1.0\r\n\r\n"); t = st.recv(4096).decode()
    assert "STR;MADHAT" in t and "ENDSOURCETABLE" in t and "1313" in t
    # UPLOAD mount: readable by bbgnd's reader password ONLY -- not anonymously, not with a wrong one, and NOT with the clocks'
    # own source password (a clock must not read another clock's raw observations); replay of recent history on connect
    READER_PW[0] = "reader-pw"
    up = so.create_connection(("127.0.0.1", port)); up.sendall(f"SOURCE {pw} /MADHAT-OBS\r\n\r\n".encode()); assert up.recv(64).startswith(b"ICY 200")
    time.sleep(0.2); up.sendall(b"\xd3early"); time.sleep(0.2)
    def get(auth):
        g = so.create_connection(("127.0.0.1", port)); h = b"GET /MADHAT-OBS HTTP/1.0\r\nUser-Agent: NTRIP t\r\n"
        if auth: h += b"Authorization: Basic " + base64.b64encode(f"bbgnd:{auth}".encode()) + b"\r\n"
        g.sendall(h + b"\r\n"); g.settimeout(3); return g, g.recv(64)
    for who in (None, "wrong", pw):
        _, r = get(who); assert r.startswith(b"HTTP/1.1 401"), (who, r)
    g, r = get("reader-pw"); assert r.startswith(b"ICY 200"), r
    got = r.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in r else b""
    while b"early" not in got: got += g.recv(64)                        # the replay delivers what was pushed BEFORE we connected
    up.sendall(b"\xd3late"); got2 = g.recv(64); assert got2 == b"\xd3late", got2
    READER_PW[0] = None
    _, r = get("reader-pw"); assert r.startswith(b"HTTP/1.1 401")        # no reader password configured: fails closed
    print("selftest OK -- push accepted, wrong password and duplicate source refused, subscriber receives the bytes, sourcetable "
          "lists the mount; -OBS upload mount refused anonymously, with a wrong password and with the clocks' source password, "
          "served with the reader password including a replay of earlier data, and closed to all when no reader is configured")


if __name__ == "__main__":
    main()
