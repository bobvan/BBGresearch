#!/usr/bin/env python3
"""bbgldctl -- talk to a running bbgld over its Unix socket.

  bbgldctl status                                  # radios, schedule, accounting (one JSON blob)
  bbgldctl release rtl-BBG3 --for 1800 --who caleb # bbgld closes the worker and drops the lock; LOUD event
  bbgldctl reopen rtl-BBG3                          # before the deadline
  bbgldctl request rtl-BBG3 --tunes 'wwv5@5.0@2,ch22@518.31@0' --nsamp 1048576 --gain 29.7 --cls calibration --who caleb
        # the request interface (Caleb): operating point under the caller's control, handle and lock held by bbgld,
        # file + sidecar paths printed as the captures land
  bbgldctl subscribe                                # print every capture-ready event until Ctrl-C
  bbgldctl gnss status                              # GNSS observe-only window state
  bbgldctl gnss observe-only --for 3600 --tag tt-c12-B   # a local GNSS outage by construction: EXTINT measured, not applied;
                                                    # the expiry is MANDATORY and is the safety (max 2 days)
  bbgldctl gnss restore                             # end the window now
"""
import argparse, json, os, socket, sys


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sock", default=default_sock())
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("release"); r.add_argument("radio"); r.add_argument("--for", dest="for_s", type=float, default=1800); r.add_argument("--who", default=os.environ.get("USER", "?"))
    o = sub.add_parser("reopen"); o.add_argument("radio")
    q = sub.add_parser("request"); q.add_argument("radio"); q.add_argument("--tunes", required=True); q.add_argument("--nsamp", type=int, default=1 << 20)
    q.add_argument("--gain", type=float, default=29.7); q.add_argument("--rate", type=float, default=2.048e6); q.add_argument("--cls", default="calibration"); q.add_argument("--who", default=os.environ.get("USER", "?"))
    sub.add_parser("subscribe")
    g = sub.add_parser("gnss"); g.add_argument("action", choices=("status", "observe-only", "restore"))
    g.add_argument("--for", dest="for_s", type=float); g.add_argument("--until", type=float, help="unix seconds")
    g.add_argument("--tag", default=""); g.add_argument("--who", default=os.environ.get("USER", "?"))
    a = ap.parse_args()
    if a.cmd == "gnss" and a.action == "observe-only" and a.for_s is None and a.until is None:
        sys.exit("gnss observe-only needs --for or --until (the expiry is the safety)")
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(a.sock); f = c.makefile("r", encoding="utf-8")
    def send(m): c.sendall((json.dumps(m) + "\n").encode())
    if a.cmd == "status":
        send({"ctl": {"op": "status"}}); print(f.readline().strip()); return
    if a.cmd == "release":
        send({"ctl": {"op": "release", "radio": a.radio, "for_s": a.for_s, "who": a.who}}); print(f.readline().strip()); return
    if a.cmd == "reopen":
        send({"ctl": {"op": "reopen", "radio": a.radio}}); print(f.readline().strip()); return
    if a.cmd == "request":
        tunes = parse_tunes(a.tunes)
        for t in tunes: t.setdefault("gain_db", a.gain); t.setdefault("rate_hz", a.rate); t.setdefault("nsamp", a.nsamp); t.setdefault("keep", True)
        send({"request": {"radio": a.radio, "tunes": tunes, "cls": a.cls, "who": a.who}})
        n = 0
        for line in f:
            m = json.loads(line)
            if "capture" in m:
                cap = m["capture"]; print(f"{cap.get('label')}: ok={cap.get('ok')} iq={cap.get('iq')} meta={cap.get('meta')}"); n += 1
                if n >= len(tunes): break
            elif "ctl" in m: print(line.strip())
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
