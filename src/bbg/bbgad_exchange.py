#!/usr/bin/env python3
"""bbgad@exchange -- this BBG clock's side of the inter-clock exchange (docs/design/inter-clock-exchange-over-ntrip.md).

EVERY connection is outbound from the clock (Bob, 2026-10-05):
  out: PUSH this clock's 1313 frames to the caster as NTRIP v1 SOURCE on mount = this host's name.
  in:  GET each peer's mount from the caster and decode its 1313 frames, stamping RECEIPT time on every frame.
  obs: PUSH this clock's PN511 observations (sub-type 1) to its "<host>-OBS" upload mount, readable by bbgnd ALONE,
       and on the SAME connection its MARK observations (sub-type 1 version 2: HD and ATSC 3.0 bootstrap marks, 2026-12-18)
       tailed from --marks-log, one rtcm1313.mark_to_json line per observation as the producing arm writes them.
First step (design §6): heartbeats only (sub-type 3) -- prove the path, its latency and its health before any payload that
can move a clock.  Health per peer goes to bbgld ("exchange:<peer>": age of the last heartbeat, latency, peer phase/code).
Latency is REALTIME-at-receipt minus the frame's GPS time, so it carries both hosts' system-clock errors (ms-class): a path
health figure, not a timing measurement.
    BBGAD_ARGS="--caster gt:2113 --peers NewHat --password-file /etc/bbg/caster-pw"
"""
import argparse, csv, io, json, os, socket, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rtcm1313 as R
import csvtail
from csvtail import tail_rows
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


def tail_lines(path, n):
    """The last n COMPLETE lines of a text file and the offset just past the last newline, reading back from the end in
    growing chunks (bounded memory, like tail_rows).  n = 0 -> ([], that offset)."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        want = 4096
        while True:
            start = max(0, size - want); f.seek(start); buf = f.read(size - start)
            end = buf.rfind(b"\n") + 1
            body = buf[:end]
            lines = body.split(b"\n")[:-1] if end else []
            if start > 0: lines = lines[1:]                     # the first piece may be a partial line
            if len(lines) >= n or start == 0:
                return [x.decode(errors="replace") for x in lines[len(lines) - n:]] if n else [], start + end
            want *= 4


def send_marks(s, lines, me):
    """Encode and send each JSON line as a 1313 MARK frame.  A line that cannot be encoded EXACTLY is skipped, LOUDLY, with
    its reason, and the rest still go: one bad line must not stop a producer.  -> (sent, skipped)."""
    sent = skipped = 0
    for ln in lines:
        if not ln.strip(): continue
        try:
            o = R.mark_from_json(ln)
            if o.get("producer") is None: o["producer"] = me
            fr = R.mark_encode(o)
        except (ValueError, KeyError, TypeError) as e:
            skipped += 1
            print(f"MARK line SKIPPED ({type(e).__name__}: {e}): {ln[:120]}", flush=True); continue
        s.sendall(fr); sent += 1
    return sent, skipped


def obs_pusher(a, me, stop):
    """PUSH this clock's PN511 observations to its "<me>-OBS" UPLOAD mount (2026-10-06, replacing bbgnd's ssh pull).
    ⚠ Raw arrivals locate the sender with public transmitter sites, so this mount is readable by bbgnd ALONE (the caster
    refuses every other reader, the clocks' own source password included).  On every (re)connect the last `obs_backfill`
    rows are re-sent -- observations are idempotent by (slot, channel), so a dropped link or a bbgnd restart costs nothing --
    then new rows as the log grows.  A heartbeat every 30 s keeps the source alive between 240 s sessions (the caster drops
    a source silent for 60 s)."""
    mount = f"{me}-OBS"
    marks_log = getattr(a, "marks_log", "") or ""; poll = getattr(a, "poll_s", 5.0)
    while not stop.is_set():
        try:
            have_obs = bool(a.obs_log) and os.path.exists(a.obs_log)
            have_marks = bool(marks_log) and os.path.exists(marks_log)
            if not (have_obs or have_marks):
                time.sleep(30); continue
            h, p = a.caster.split(":"); s = socket.create_connection((h, int(p)), timeout=10)
            s.sendall(f"SOURCE {a.password} /{mount}\r\nSource-Agent: NTRIP bbgad-exchange/{VERSION}\r\n\r\n".encode())
            rep_ = s.recv(64)
            if not rep_.startswith(b"ICY 200"):
                print(f"caster refused /{mount}: {rep_!r}; retry in 30 s", flush=True); s.close(); time.sleep(30); continue
            header, pos, sent = None, 0, 0
            if have_obs:
                header, back, pos = tail_rows(a.obs_log, a.obs_backfill)   # bounded memory: head line + tail only
                for r in back:
                    s.sendall(R.obs_encode(r))
                sent = len(back); del back
            mpos, msent, mskip = 0, 0, 0
            if have_marks:                                       # MARK frames: same mount, same connection
                lines, mpos = tail_lines(marks_log, getattr(a, "marks_backfill", 600))
                msent, mskip = send_marks(s, lines, me)
            ka = 0.0
            print(f"pushing /{mount}: backfilled {sent} PN511 rows from {a.obs_log or '-'} and {msent} marks "
                  f"({mskip} skipped) from {marks_log or '-'}", flush=True)
            while not stop.is_set():
                if have_obs:
                    size = os.path.getsize(a.obs_log)
                    if size < pos:                               # replaced or rotated: start over (bbgnd dedups)
                        raise ConnectionResetError(f"{a.obs_log} shrank; re-sending")
                    if size > pos:
                        with open(a.obs_log, "rb") as f:
                            f.seek(pos); chunk = f.read(size - pos)
                        end = chunk.rfind(b"\n") + 1
                        if end:
                            new, header = obs_rows(chunk[:end].decode(errors="replace"), header)
                            for r in new: s.sendall(R.obs_encode(r))
                            pos += end
                elif a.obs_log and os.path.exists(a.obs_log):
                    raise ConnectionResetError(f"{a.obs_log} appeared; reconnecting to backfill it")
                if marks_log and os.path.exists(marks_log):
                    if not have_marks: raise ConnectionResetError(f"{marks_log} appeared; reconnecting to backfill it")
                    size = os.path.getsize(marks_log)
                    if size < mpos: raise ConnectionResetError(f"{marks_log} shrank; re-sending")
                    if size > mpos:
                        with open(marks_log, "rb") as f:
                            f.seek(mpos); chunk = f.read(size - mpos)
                        end = chunk.rfind(b"\n") + 1
                        if end:
                            send_marks(s, chunk[:end].decode(errors="replace").split("\n"), me); mpos += end
                if time.time() - ka > 30:
                    s.sendall(R.hb_encode(me, gps_ns_now(), "?", "obs", None, None, 0)); ka = time.time()
                time.sleep(poll)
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
        keep = csvtail.TAIL_BYTES_PER_ROW; csvtail.TAIL_BYTES_PER_ROW = 4                 # force the grow loop
        try: assert tail_rows(p, 600)[1] == old[-600:]
        finally: csvtail.TAIL_BYTES_PER_ROW = keep
        big = os.path.join(td, "big.csv")                                                 # ~40 MB, like NewHat's log
        with open(big, "w") as f:
            f.write("slot,z,channel,pad\n")
            line = "123456,98765.4321,ch33," + "y" * 260 + "\n"
            for _ in range(140000): f.write(line)
        tracemalloc.start(); tail_rows(big, 600); peak = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
        assert peak < 20e6, f"peak {peak / 1e6:.1f} MB for 600 rows of a 40 MB file"
    marks_note = _selftest_marks_push()
    print(f"selftest OK -- tail_rows == whole-file parse for n in 1..25000 (partial last line, grow loop forced); empty / "
          f"partial-header / header-only files return the old (None, [], 0) or header-only result; n=0 lands on a line end; "
          f"600-row backfill of a 40 MB log peaks at {peak / 1e6:.1f} MB; {marks_note}")


def _selftest_marks_push():
    """MARK observations from a marks log, through obs_pusher and a real in-process caster, read back by bbgnd's reader
    password: backfill on connect, then lines appended live; an unencodable line skipped with the rest still sent; exact
    labels and a MISSING verdict preserved (bbgnd, not the pusher, refuses it)."""
    import tempfile, types
    from fractions import Fraction
    import bbgnd_caster as C, base64
    spw, rpw = "s", "r"; C.READER_PW[0] = rpw
    ls = socket.socket(); ls.bind(("127.0.0.1", 0)); ls.listen(8); port = ls.getsockname()[1]
    def acc():
        while True:
            c, ad = ls.accept(); threading.Thread(target=C.serve, args=(c, ad, spw), daemon=True).start()
    threading.Thread(target=acc, daemon=True).start()
    TF = Fraction(65536 * 10 ** 9, 44100)
    def line(i, **kw):
        o = {"producer": "MadHat", "sigclock": "HD-105900", "observable": 3, "freq_hz": 105_900_000,
             "t_gps_ns": 1_480_000_000 * 10 ** 9 + i, "mark_gps_ns": 1_480_000_017 * 10 ** 9 + i,
             "label_gps_ns": (995_910_647 + i) * TF, "sd_ns": 200.0, "wms_verdict": "PASS", "wms_id": f"w{i}",
             "capture_id": f"c{i}", "chain": "airspy6", "systematic_sd_ns": {"band_delay": 400.0}}
        o.update(kw); return R.mark_to_json(o) + "\n"
    with tempfile.TemporaryDirectory() as td:
        tp = os.path.join(td, "t.jsonl")                                     # tail_lines' edges first
        body = "".join(f"line-{i}-{'z' * (i % 300)}\n" for i in range(500)); open(tp, "w").write(body + "partial")
        L, off = tail_lines(tp, 2)
        assert L == [f"line-498-{'z' * 198}", f"line-499-{'z' * 199}"] and off == len(body), (L[:1], off)
        assert tail_lines(tp, 0) == ([], len(body)) and len(tail_lines(tp, 10_000)[0]) == 500
        assert tail_lines(tp, 450)[0][0] == f"line-50-{'z' * 50}"           # forces the read-back to grow
        open(tp, "w").write("partial-only"); assert tail_lines(tp, 5) == ([], 0)
        mp = os.path.join(td, "marks.jsonl")
        open(mp, "w").write(line(0) + line(1) + line(2, wms_id="x" * 30) + line(3))      # line 2 cannot be encoded
        a = types.SimpleNamespace(caster=f"127.0.0.1:{port}", password=spw, obs_log="", obs_backfill=10, marks_log=mp,
                                  marks_backfill=50, poll_s=0.1)
        stop = threading.Event()
        threading.Thread(target=obs_pusher, args=(a, "MADHAT", stop), daemon=True).start()
        def reader():
            for _ in range(100):
                g = socket.create_connection(("127.0.0.1", port))
                g.sendall(b"GET /MADHAT-OBS HTTP/1.0\r\nUser-Agent: NTRIP t\r\nAuthorization: Basic " +
                          base64.b64encode(f"bbgnd:{rpw}".encode()) + b"\r\n\r\n")
                g.settimeout(5); h = g.recv(64)
                if h.startswith(b"ICY 200"): return g, (h.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in h else b"")
                g.close(); time.sleep(0.05)
            raise AssertionError("upload mount never appeared")
        g, buf = reader()
        got = {}
        def drain(want, until):
            nonlocal buf
            while len(got) < want and time.time() < until:
                fr, used = R.parse_frames(buf); buf = buf[used:]
                for pl in fr:
                    d = R.mark_decode(pl)
                    if d: got[d["capture_id"]] = d
                if len(got) < want:
                    try: buf += g.recv(4096)
                    except socket.timeout: pass
        drain(3, time.time() + 10)
        assert set(got) == {"c0", "c1", "c3"}, sorted(got)                    # the bad line skipped, the rest sent
        with open(mp, "a") as f: f.write(line(4) + line(5, wms_verdict=None))
        drain(5, time.time() + 10)
        stop.set()
        assert set(got) == {"c0", "c1", "c3", "c4", "c5"}, sorted(got)
        assert got["c4"]["label_gps_ns"] == (995_910_647 + 4) * TF and got["c5"]["wms_verdict"] is None
    C.READER_PW[0] = None
    return ("tail_lines exact at its edges (partial last line, n=0, n past the file, a grown read-back); MARK lines pushed "
            "through a real caster: backfill on connect and live appends arrive, an unencodable line "
            "is skipped loudly with the rest still sent, exact labels and a missing verdict preserved")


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
    ap.add_argument("--marks-log", default="", help="MARK observations to push, one rtcm1313.mark_to_json line each ('' = none)")
    ap.add_argument("--marks-backfill", type=int, default=600, help="mark lines re-sent on every (re)connect")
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
    if a.obs_log or a.marks_log:
        threading.Thread(target=obs_pusher, args=(a, a.me, stop), daemon=True).start()
    for p in [x for x in a.peers.split(",") if x]:
        threading.Thread(target=puller, args=(a, p, report, stop), daemon=True).start()
    while True: time.sleep(3600)


if __name__ == "__main__":
    main()
