#!/usr/bin/env python3
"""bbgldctl -- talk to a running bbgld over its Unix socket.

  bbgldctl status                                  # radios, schedule, accounting (one JSON blob)
  bbgldctl release rtl-BBG3 --for 1800 --who caleb # bbgld closes the worker and drops the lock; LOUD event
  bbgldctl reopen rtl-BBG3                          # before the deadline
  bbgldctl lease rtl-BBG2 --for 3600 --who survey -- python3 contobs.py --serial BBG2 ...
        # LEASE (Bob, 2026-10-12): release + run the command in its own process group + register its pid + reopen when
        # it exits.  bbgld REVOKES the lease (SIGTERM the group, SIGKILL after a grace) at the deadline or the moment the
        # clock leaves LOCKED/CALIBRATING; the command must tolerate being killed.  Exit status is the command's.
  bbgldctl revoke rtl-BBG2                          # take a lent radio back now (the same path a GNSS outage takes)
  bbgldctl preempt rtl-BBG2                         # cut the item running on it now, ANY class, arms too (the code path
                                                    # a mode change takes, which itself cuts only preempt_classes)
  bbgldctl request rtl-BBG3 --tunes 'wwv5@5.0@2,ch22@518.31@0' --nsamp 1048576 --gain 29.7 --cls calibration --who caleb
        # the request interface (Caleb): operating point under the caller's control, handle and lock held by bbgld,
        # file + sidecar paths printed as the captures land
  bbgldctl subscribe                                # print every capture-ready event until Ctrl-C
  bbgldctl gnss status                              # GNSS observe-only window state
  bbgldctl gnss observe-only --for 3600 --tag tt-c12-B   # a local GNSS outage by construction: EXTINT measured, not applied;
                                                    # the expiry is MANDATORY and is the safety (max 2 days)
  bbgldctl gnss restore                             # end the window now
"""
import argparse, json, os, signal, socket, subprocess, sys


def default_sock():
    return "/run/bbgld/bbgad.sock" if os.path.exists("/run/bbgld/bbgad.sock") else os.path.expanduser("~/.local/state/bbgld/bbgad.sock")


def parse_tunes(spec):
    out = []
    for part in spec.split(","):
        p = part.strip().split("@")
        d = {"label": p[0], "fc_hz": float(p[1]) * 1e6}
        if len(p) > 2: d["direct"] = int(p[2])
        if len(p) > 3: d["keep"] = bool(int(p[3]))
        out.append(d)
    return out


def one(sock, msg):
    """One request, one reply, on a fresh connection (a lease outlives any one connection, and bbgld may restart)."""
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.settimeout(10); c.connect(sock)
    try:
        c.sendall((json.dumps(msg) + "\n").encode()); return json.loads(c.makefile("r", encoding="utf-8").readline()).get("ctl", {})
    finally:
        c.close()


def lease(a):
    cmd = a.command
    if not cmd: print("lease: no command after --", file=sys.stderr); return 2
    r = one(a.sock, {"ctl": {"op": "release", "radio": a.radio, "for_s": a.for_s, "who": a.who, "wrapper": True}})
    if not r.get("ok"): print(f"lease refused: {r.get('error')}", file=sys.stderr); return 3
    print(json.dumps({"lease": "granted", **r}), flush=True)
    child = subprocess.Popen(cmd, start_new_session=True)               # its own group: a revoke signals exactly this
    try:
        print(json.dumps({"lease": "lessee", **one(a.sock, {"ctl": {"op": "lessee", "radio": a.radio, "pid": child.pid, "lease_id": r["lease_id"]}})}), flush=True)
    except OSError as e:
        print(f"lease: could not register pid {child.pid}: {e} -- bbgld revokes an unregistered lease after "
              f"lessee_register_s, finding the lock's holders by their open fds", file=sys.stderr)
    def fwd(sig, _):
        try: os.killpg(child.pid, sig)
        except ProcessLookupError: pass
    for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(sg, fwd)
    rc = child.wait()
    lid = r["lease_id"]
    try: r = one(a.sock, {"ctl": {"op": "reopen", "radio": a.radio, "who": a.who, "lease_id": lid}})
    except OSError as e: r = {"ok": False, "error": str(e)}
    print(json.dumps({"lease": "ended", "rc": rc, "reopen": r}), flush=True)
    return rc if rc >= 0 else 128 - rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sock", default=default_sock())
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("release"); r.add_argument("radio"); r.add_argument("--for", dest="for_s", type=float, default=1800); r.add_argument("--who", default=os.environ.get("USER", "?"))
    r.add_argument("--pid", type=int, help="the lessee's pid (its process group is what a revoke signals)")
    r.add_argument("--no-preempt", action="store_true", help="refused on a production BBG clock")
    o = sub.add_parser("reopen"); o.add_argument("radio")
    v = sub.add_parser("revoke"); v.add_argument("radio"); v.add_argument("--who", default=os.environ.get("USER", "?"))
    pp = sub.add_parser("preempt"); pp.add_argument("radio"); pp.add_argument("--who", default=os.environ.get("USER", "?"))
    l = sub.add_parser("lease"); l.add_argument("radio"); l.add_argument("--for", dest="for_s", type=float, required=True)
    l.add_argument("--who", default=os.environ.get("USER", "?"))
    q = sub.add_parser("request"); q.add_argument("radio"); q.add_argument("--tunes", required=True); q.add_argument("--nsamp", type=int, default=1 << 20)
    q.add_argument("--gain", type=float, default=29.7); q.add_argument("--rate", type=float, default=2.048e6); q.add_argument("--cls", default="calibration"); q.add_argument("--who", default=os.environ.get("USER", "?"))
    sub.add_parser("subscribe")
    g = sub.add_parser("gnss"); g.add_argument("action", choices=("status", "observe-only", "restore"))
    g.add_argument("--for", dest="for_s", type=float); g.add_argument("--until", type=float, help="unix seconds")
    g.add_argument("--tag", default=""); g.add_argument("--who", default=os.environ.get("USER", "?"))
    argv = sys.argv[1:]
    # the lessee's command is everything after the FIRST '--' (an argparse REMAINDER positional swallowed --for: the
    # end-to-end selftest M2 found it, 2026-10-12)
    tail = argv[argv.index("--") + 1:] if "--" in argv else []
    a = ap.parse_args(argv[:argv.index("--")] if "--" in argv else argv); a.command = tail
    if a.cmd == "gnss" and a.action == "observe-only" and a.for_s is None and a.until is None:
        sys.exit("gnss observe-only needs --for or --until (the expiry is the safety)")
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(a.sock); f = c.makefile("r", encoding="utf-8")
    def send(m): c.sendall((json.dumps(m) + "\n").encode())
    if a.cmd == "status":
        send({"ctl": {"op": "status"}}); print(f.readline().strip()); return
    if a.cmd == "release":
        send({"ctl": {"op": "release", "radio": a.radio, "for_s": a.for_s, "who": a.who, "pid": a.pid,
                      "preemptible": not a.no_preempt}}); print(f.readline().strip()); return
    if a.cmd == "revoke":
        send({"ctl": {"op": "revoke", "radio": a.radio, "who": a.who}}); print(f.readline().strip()); return
    if a.cmd == "preempt":
        send({"ctl": {"op": "preempt", "radio": a.radio, "who": a.who}}); print(f.readline().strip()); return
    if a.cmd == "lease":
        c.close(); sys.exit(lease(a))
    if a.cmd == "reopen":
        send({"ctl": {"op": "reopen", "radio": a.radio}}); print(f.readline().strip()); return
    if a.cmd == "request":
        tunes = parse_tunes(a.tunes)
        for t in tunes: t.setdefault("gain_db", a.gain); t.setdefault("rate_hz", a.rate); t.setdefault("nsamp", a.nsamp); t.setdefault("keep", True)
        send({"request": {"radio": a.radio, "tunes": tunes, "cls": a.cls, "who": a.who}})
        n = 0; mine = None
        for line in f:
            m = json.loads(line)
            if "capture" in m:
                cap = m["capture"]
                if cap.get("item") != mine:
                    continue    # another item's capture (a request also sees every broadcast): not ours (Caleb, 2026-10-12)
                if cap.get("preempted"):
                    print(f"PREEMPTED: {cap.get('item')} on {cap.get('device')} ({cap.get('why')}) -- no further captures"); sys.exit(4)
                print(f"{cap.get('label')}: ok={cap.get('ok')} iq={cap.get('iq')} meta={cap.get('meta')}"); n += 1
                if n >= len(tunes): break
            elif "ctl" in m:
                print(line.strip())
                if mine is None: mine = m["ctl"].get("item")
                if not m["ctl"].get("ok", True): sys.exit(1)
        return
    if a.cmd == "gnss":
        m = {"op": "gnss", "who": a.who}
        if a.action == "observe-only":
            m.update(observe_only=True, tag=a.tag, **({"for_s": a.for_s} if a.for_s is not None else {"until": a.until}))
        elif a.action == "restore":
            m["observe_only"] = False
        send({"ctl": m}); r = f.readline().strip(); print(r)
        sys.exit(0 if json.loads(r).get("ctl", {}).get("ok") else 1)
    if a.cmd == "subscribe":
        send({"subscribe": {"all": True}})
        for line in f: print(line.strip())


if __name__ == "__main__":
    main()
