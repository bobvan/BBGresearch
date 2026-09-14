#!/usr/bin/env python3
"""Wait on an ARTEFACT, never on a process match.

`pgrep -f <script>` matches its own command line. Over ssh the remote shell's argv contains the
pattern, so the match succeeds whether or not the job is running. It has produced two opposite
failures in this project on the same day:

  * an until-loop that spun for 10 hours after its job had finished, because pgrep kept
    matching itself; and
  * a waiter that reported a run had STARTED when it had not, so the loop could never fire and
    a 3.6 h overnight baseline would silently never have launched.

The bracket trick (`pgrep -f 'walk[.]py'`) fixes the first and is easy to forget. This helper
removes the choice: it has no process mode at all. Wait on the thing the job PRODUCES.

    waitfor.py --file out.txt                      # exists and is non-empty
    waitfor.py --lines out.txt:25                  # at least 25 lines
    waitfor.py --grep out.txt:"done,"              # contains a string
    waitfor.py --grow out.txt --stall 300          # still being appended to; fail if stalled
    waitfor.py --lines out.txt:25 --timeout 3600

Exit 0 when satisfied, 2 on timeout, 3 if a --grow file stops growing. Non-zero is loud on
purpose: a waiter that exits 0 when it gave up is the same class of bug as the pgrep match.
"""
import argparse, os, sys, time

def _lines(p):
    try:
        with open(p, "rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return -1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="path: exists and is non-empty")
    ap.add_argument("--lines", help="path:N — at least N lines")
    ap.add_argument("--grep", help="path:STRING — file contains STRING")
    ap.add_argument("--grow", help="path — must keep growing")
    ap.add_argument("--stall", type=float, default=600, help="--grow: fail after this many s without growth")
    ap.add_argument("--timeout", type=float, default=86400)
    ap.add_argument("--interval", type=float, default=10)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if not any((a.file, a.lines, a.grep, a.grow)):
        ap.error("give one of --file/--lines/--grep/--grow. There is deliberately no process mode.")

    t0 = time.time()
    last_n, last_change = None, time.time()
    while time.time() - t0 < a.timeout:
        if a.file and os.path.exists(a.file) and os.path.getsize(a.file) > 0:
            if not a.quiet: print(f"  {a.file} present and non-empty")
            return 0
        if a.lines:
            p, n = a.lines.rsplit(":", 1)
            have = _lines(p)
            if have >= int(n):
                if not a.quiet: print(f"  {p} has {have} lines (wanted {n})")
                return 0
        if a.grep:
            p, s = a.grep.split(":", 1)
            try:
                if s in open(p, errors="replace").read():
                    if not a.quiet: print(f"  {p} contains {s!r}")
                    return 0
            except OSError:
                pass
        if a.grow:
            n = _lines(a.grow)
            if n != last_n:
                last_n, last_change = n, time.time()
            elif time.time() - last_change > a.stall:
                print(f"  {a.grow} STALLED at {n} lines for {a.stall:.0f} s", file=sys.stderr)
                return 3
        time.sleep(a.interval)
    print(f"  TIMEOUT after {a.timeout:.0f} s", file=sys.stderr)
    return 2

if __name__ == "__main__":
    sys.exit(main())
