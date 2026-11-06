#!/usr/bin/env python3
"""bbgad@exchange -- this BBG clock's side of the inter-clock exchange (docs/design/inter-clock-exchange-over-ntrip.md).

EVERY connection is outbound from the clock (Bob, 2026-10-05):
  out: PUSH this clock's 1313 frames to the caster as NTRIP v1 SOURCE on mount = this host's name.
  in:  GET each peer's mount from the caster and decode its 1313 frames, stamping RECEIPT time on every frame.
  obs: PUSH this clock's PN511 observations (sub-type 1) to its "<host>-OBS" upload mount, readable by bbgnd ALONE.
First step (design §6): heartbeats only (sub-type 3) -- prove the path, its latency and its health before any payload that
can move a clock.  Health per peer goes to bbgld ("exchange:<peer>": age of the last heartbeat, latency, peer phase/code).
Latency is REALTIME-at-receipt minus the frame's GPS time, so it carries both hosts' system-clock errors (ms-class): a path
health figure, not a timing measurement.
    BBGAD_ARGS="--caster gt:2113 --peers NewHat --password-file /etc/bbg/caster-pw"
"""
import argparse, csv, io, json, os, socket, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rtcm1313 as R
VERSION = "2026-11-06-tailfill"
GPS_UTC = 18      # leap seconds, GPS - UTC
GPS_EPOCH_UNIX = 315964800


def gps_ns_now():
    return int((time.time() - GPS_EPOCH_UNIX + GPS_UTC) * 1e9)


def bbgld_state(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as r: return json.load(r)
    except Exception:
        return None


def pusher(a, me, stop):
    while not stop.is_set():
        try:
            h, p = a.caster.split(":"); s = socket.create_connection((h, int(p)), timeout=10)
            s.sendall(f"SOURCE {a.password} /{me}\r\nSource-Agent: NTRIP bbgad-exchange/{VERSION}\r\n\r\n".encode())
            rep = s.recv(64)
            if not rep.startswith(b"ICY 200"):
                print(f"caster refused the source: {rep!r}; retry in 30 s", flush=True); s.close(); time.sleep(30); continue
            print(f"pushing /{me} to {a.caster}", flush=True)
            while not stop.is_set():
                st = bbgld_state(a.state_url) or {}
                L = st.get("loop", {}); clk = st.get("clock", {})
                f = R.hb_encode(me, gps_ns_now(), (st.get("mode") or st.get("phase") or {}).get("name", "?"), (st.get("provenance") or "?")[-7:],
                                L.get("extint_age_s"), clk.get("phase_sd"), len(st.get("arms", [])))
                s.sendall(f); time.sleep(a.period)
        except Exception as e:
            print(f"push fault: {type(e).__name__}: {e}; retry in 10 s", flush=True); time.sleep(10)


def obs_rows(text, header=None):
    """Parse complete CSV lines; returns (rows, header).  `text` must end at a line boundary."""
    lines = text.splitlines()
    if header is None:
        if not lines: return [], None
        header = next(csv.reader([lines[0]])); lines = lines[1:]
    return [dict(zip(header, r)) for r in csv.reader(lines) if r], header


TAIL_BYTES_PER_ROW = 4096      # generous: an obs row is ~300 B; the read grows until n rows are found or the file is exhausted


def tail_rows(path, n):
    """(header, last n rows as dicts, byte offset of the end of the last complete line), reading only the file's HEAD
    LINE and its TAIL.  2026-11-06 (MEASURED on NewHat): the old backfill read the WHOLE log (44 MB) and parsed every row
    into a dict, and both stayed referenced for the life of the connection -- ~520 MB per bbgad@exchange within two
    minutes of a start, 820 MB after ten hours of ~12-minute reconnects, which drove NewHat into zram thrash and stalled
    bbgld's EXTINT path (14 LOCKED->HOLDOVER drops overnight).  Memory is now bounded by n, whatever the file's size."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        header_line = f.readline()
        if not header_line.endswith(b"\n"):
            # empty, or the header line is still being written (e.g. just after a rotation): behave exactly as the old
            # parse did -- no header, nothing sent, offset 0 -- so the tailing loop takes the first COMPLETE line as the
            # header.  A partial header here would key every row wrong for the whole connection, silently (Caleb, 11-06).
            return None, [], 0
        hdr_end = f.tell()
        if n <= 0:
            # obs_backfill 0 = send nothing (the old code's rows[-0:] sent EVERYTHING -- a deliberate change); just find
            # the end of the last complete line, scanning back in blocks so a long partial tail cannot land us mid-line
            pos = size
            while pos > hdr_end:
                st = max(hdr_end, pos - 65536); f.seek(st); blk = f.read(pos - st); k = blk.rfind(b"\n")
                if k >= 0: break
                pos = st
            header = next(csv.reader([header_line.decode(errors="replace").strip()]))
            return header, [], (st + k + 1) if pos > hdr_end else hdr_end
        want = max(n, 1) * TAIL_BYTES_PER_ROW
        while True:
            start = max(hdr_end, size - want)
            f.seek(start); chunk = f.read(size - start)
            end = chunk.rfind(b"\n") + 1
            body = chunk[:end]
            if start > hdr_end:                       # mid-file: drop the partial first line
                body = body[body.find(b"\n") + 1:]
            lines = body.decode(errors="replace").splitlines()
            if len(lines) >= n or start == hdr_end: break
            want *= 4
    header = next(csv.reader([header_line.decode(errors="replace").strip()]))
    rows = [dict(zip(header, r)) for r in csv.reader(lines[-n:] if n > 0 else []) if r]
    return header, rows, start + end


def obs_pusher(a, me, stop):
    """PUSH this clock's PN511 observations to its "<me>-OBS" UPLOAD mount (2026-10-06, replacing bbgnd's ssh pull).
    ⚠ Raw arrivals locate the sender with public transmitter sites, so this mount is readable by bbgnd ALONE (the caster
    refuses every other reader, the clocks' own source password included).  On every (re)connect the last `obs_backfill`
    rows are re-sent -- observations are idempotent by (slot, channel), so a dropped link or a bbgnd restart costs nothing --
    then new rows as the log grows.  A heartbeat every 30 s keeps the source alive between 240 s sessions (the caster drops
    a source silent for 60 s)."""
    mount = f"{me}-OBS"
    while not stop.is_set():
        try:
            if not os.path.exists(a.obs_log):
                time.sleep(30); continue
            h, p = a.caster.split(":"); s = socket.create_connection((h, int(p)), timeout=10)
            s.sendall(f"SOURCE {a.password} /{mount}\r\nSource-Agent: NTRIP bbgad-exchange/{VERSION}\r\n\r\n".encode())
            rep_ = s.recv(64)
            if not rep_.startswith(b"ICY 200"):
                print(f"caster refused /{mount}: {rep_!r}; retry in 30 s", flush=True); s.close(); time.sleep(30); continue
            header, back, pos = tail_rows(a.obs_log, a.obs_backfill)   # bounded memory: head line + tail only
            for r in back:
                s.sendall(R.obs_encode(r))
            sent = len(back); del back; ka = 0.0
            print(f"pushing /{mount}: backfilled {sent} rows from {a.obs_log}", flush=True)
            while not stop.is_set():
                size = os.path.getsize(a.obs_log)
                if size < pos:                                   # replaced or rotated: start over (bbgnd dedups)
                    raise ConnectionResetError(f"{a.obs_log} shrank; re-sending")
                if size > pos:
                    with open(a.obs_log, "rb") as f:
                        f.seek(pos); chunk = f.read(size - pos)
                    end = chunk.rfind(b"\n") + 1
                    if end:
                        new, header = obs_rows(chunk[:end].decode(errors="replace"), header)
                        for r in new: s.sendall(R.obs_encode(r))
                        pos += end
                if time.time() - ka > 30:
                    s.sendall(R.hb_encode(me, gps_ns_now(), "?", "obs", None, None, 0)); ka = time.time()
                time.sleep(5)
        except Exception as e:
            print(f"obs push fault: {type(e).__name__}: {e}; retry in 10 s", flush=True); time.sleep(10)


def puller(a, peer, report, stop):
    while not stop.is_set():
        try:
            h, p = a.caster.split(":"); s = socket.create_connection((h, int(p)), timeout=30)
            s.sendall(f"GET /{peer} HTTP/1.0\r\nUser-Agent: NTRIP bbgad-exchange/{VERSION}\r\n\r\n".encode())
            head = s.recv(64)
            if not head.startswith(b"ICY 200") and not head.startswith(b"HTTP/1.1 200"):
                report(peer, None, f"caster has no live /{peer} (got {head[:24]!r})"); s.close(); time.sleep(5); continue
            buf = head.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in head else b""
            s.settimeout(3 * a.period + 5)
            while not stop.is_set():
                d = s.recv(4096)
                if not d: raise ConnectionError("caster closed the stream")
                t_rx = time.time(); buf += d
                frames, used = R.parse_frames(buf); buf = buf[used:]
                for pl in frames:
                    if R.msg_number(pl) != R.MSG: continue
                    hb = R.hb_decode(pl)
                    if hb: report(peer, hb, None, t_rx)
        except Exception as e:
            report(peer, None, f"{type(e).__name__}: {e}"); time.sleep(10)


def _selftest():
    """tail_rows must equal the old whole-file parse's last n rows, on files with and without a trailing partial line, with
    n larger than the file, and with lines longer than the per-row guess; and its memory must not scale with the file."""
    import tempfile, tracemalloc
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "obs.csv")
        rows = [f"{i},{i * 3},chan{i % 7},{'x' * (i % 50)}" for i in range(20000)]
        open(p, "w").write("slot,z,channel,pad\n" + "\n".join(rows) + "\n" + "20000,1,partial")   # no newline: partial
        data = open(p, "rb").read(); end = data.rfind(b"\n") + 1
        old, hdr = obs_rows(data[:end].decode())
        for n in (1, 600, 19999, 20000, 25000):
            h, new, off = tail_rows(p, n)
            assert h == hdr and new == old[-n:], n
            assert off == end, (off, end)
        # Caleb's edges: empty file, header still being written, header only, n = 0 with a long partial tail
        e = os.path.join(td, "e.csv"); open(e, "w").close()
        assert tail_rows(e, 600) == (None, [], 0)
        open(e, "w").write("slot,z,cha")
        assert tail_rows(e, 600) == (None, [], 0)
        open(e, "w").write("slot,z,channel,pad\n")
        assert tail_rows(e, 600) == (["slot", "z", "channel", "pad"], [], 19)
        open(e, "w").write("slot,z,channel,pad\n1,2,ch1,x\n" + "9" * 9000)
        h0, r0, o0 = tail_rows(e, 0)
        assert r0 == [] and o0 == len("slot,z,channel,pad\n1,2,ch1,x\n"), o0
        assert tail_rows(p, 0)[2] == end
        global TAIL_BYTES_PER_ROW
        keep = TAIL_BYTES_PER_ROW; TAIL_BYTES_PER_ROW = 4                                 # force the grow loop
        try: assert tail_rows(p, 600)[1] == old[-600:]
        finally: TAIL_BYTES_PER_ROW = keep
        big = os.path.join(td, "big.csv")                                                 # ~40 MB, like NewHat's log
        with open(big, "w") as f:
            f.write("slot,z,channel,pad\n")
            line = "123456,98765.4321,ch33," + "y" * 260 + "\n"
            for _ in range(140000): f.write(line)
        tracemalloc.start(); tail_rows(big, 600); peak = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
        assert peak < 20e6, f"peak {peak / 1e6:.1f} MB for 600 rows of a 40 MB file"
    print(f"selftest OK -- tail_rows == whole-file parse for n in 1..25000 (partial last line, grow loop forced); empty / "
          f"partial-header / header-only files return the old (None, [], 0) or header-only result; n=0 lands on a line end; "
          f"600-row backfill of a 40 MB log peaks at {peak / 1e6:.1f} MB")


def main():
    if "--selftest" in sys.argv:
        _selftest(); return
    ap = argparse.ArgumentParser(description="bbgad@exchange -- outbound-only NTRIP exchange of 1313 frames")
    ap.add_argument("--caster", required=True); ap.add_argument("--peers", default="")
    ap.add_argument("--password-file", default="/etc/bbg/caster-pw"); ap.add_argument("--me", default=socket.gethostname())
    ap.add_argument("--period", type=float, default=10.0); ap.add_argument("--sock", default="/run/bbgld/bbgad.sock")
    ap.add_argument("--state-url", default="http://127.0.0.1:8787/api/state")
    ap.add_argument("--obs-log", default="/var/lib/bbgld/pn511-obs-v3.csv", help="per-session observation log to push ('' = none)")
    ap.add_argument("--obs-backfill", type=int, default=600, help="rows re-sent on every (re)connect")
    a = ap.parse_args(); a.password = open(a.password_file).read().strip()
    stop = threading.Event(); lock = threading.Lock(); bsock = [None]
    def report(peer, hb, err, t_rx=None):
        if hb:
            lat = t_rx - (hb["gps_ns"] / 1e9 + GPS_EPOCH_UNIX - GPS_UTC)
            summ = f"{peer}: heartbeat {lat*1e3:+.0f} ms after its GPS stamp; peer mode {hb.get('mode', hb.get('phase'))}, code {hb['code']}, EXTINT age {hb['extint_age_s']:.1f} s, {hb['arms']} arms"
            msg = {"health": {"key": f"exchange:{peer}", "ok": True, "max_age_s": 3 * a.period + 10, "t": time.time(), "summary": summ}}
        else:
            msg = {"health": {"key": f"exchange:{peer}", "ok": False, "max_age_s": 3 * a.period + 10, "t": time.time(), "summary": f"{peer}: {err}"}}
        with lock:
            for _ in range(2):
                try:
                    if bsock[0] is None:
                        bsock[0] = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); bsock[0].connect(a.sock)
                        bsock[0].sendall((json.dumps({"hello": {"observer": "exchange", "version": VERSION, "arms": []}}) + "\n").encode())
                    bsock[0].sendall((json.dumps(msg) + "\n").encode()); break
                except OSError:
                    bsock[0] = None
    threading.Thread(target=pusher, args=(a, a.me, stop), daemon=True).start()
    if a.obs_log:
        threading.Thread(target=obs_pusher, args=(a, a.me, stop), daemon=True).start()
    for p in [x for x in a.peers.split(",") if x]:
        threading.Thread(target=puller, args=(a, p, report, stop), daemon=True).start()
    while True: time.sleep(3600)


if __name__ == "__main__":
    main()
