#!/usr/bin/env python3
"""bbgad@exchange -- this BBG clock's side of the inter-clock exchange (docs/design/inter-clock-exchange-over-ntrip.md).

EVERY connection is outbound from the clock (Bob, 2026-10-05):
  out: PUSH this clock's 1313 frames to the caster as NTRIP v1 SOURCE on mount = this host's name.
  in:  GET each peer's mount from the caster and decode its 1313 frames, stamping RECEIPT time on every frame.
First step (design §6): heartbeats only (sub-type 3) -- prove the path, its latency and its health before any payload that
can move a clock.  Health per peer goes to bbgld ("exchange:<peer>": age of the last heartbeat, latency, peer phase/code).
Latency is REALTIME-at-receipt minus the frame's GPS time, so it carries both hosts' system-clock errors (ms-class): a path
health figure, not a timing measurement.
    BBGAD_ARGS="--caster gt:2113 --peers NewHat --password-file /etc/bbg/caster-pw"
"""
import argparse, json, os, socket, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rtcm1313 as R
VERSION = "2026-10-05"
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
                f = R.hb_encode(me, gps_ns_now(), (st.get("phase") or {}).get("name", "?"), (st.get("provenance") or "?")[-7:],
                                L.get("extint_age_s"), clk.get("phase_sd"), len(st.get("arms", [])))
                s.sendall(f); time.sleep(a.period)
        except Exception as e:
            print(f"push fault: {type(e).__name__}: {e}; retry in 10 s", flush=True); time.sleep(10)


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


def main():
    ap = argparse.ArgumentParser(description="bbgad@exchange -- outbound-only NTRIP exchange of 1313 frames")
    ap.add_argument("--caster", required=True); ap.add_argument("--peers", default="")
    ap.add_argument("--password-file", default="/etc/bbg/caster-pw"); ap.add_argument("--me", default=socket.gethostname())
    ap.add_argument("--period", type=float, default=10.0); ap.add_argument("--sock", default="/run/bbgld/bbgad.sock")
    ap.add_argument("--state-url", default="http://127.0.0.1:8787/api/state")
    a = ap.parse_args(); a.password = open(a.password_file).read().strip()
    stop = threading.Event(); lock = threading.Lock(); bsock = [None]
    def report(peer, hb, err, t_rx=None):
        if hb:
            lat = t_rx - (hb["gps_ns"] / 1e9 + GPS_EPOCH_UNIX - GPS_UTC)
            summ = f"{peer}: heartbeat {lat*1e3:+.0f} ms after its GPS stamp; peer phase {hb['phase']}, code {hb['code']}, EXTINT age {hb['extint_age_s']:.1f} s, {hb['arms']} arms"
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
    for p in [x for x in a.peers.split(",") if x]:
        threading.Thread(target=puller, args=(a, p, report, stop), daemon=True).start()
    while True: time.sleep(3600)


if __name__ == "__main__":
    main()
