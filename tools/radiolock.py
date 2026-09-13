#!/usr/bin/env python3
"""One holder for the radio, enforced by the kernel rather than by agent discipline.

Why flock(2) and not a PID file or a token in the repo:

  * **The kernel releases it when the holder dies.** A crashed capture, a killed session, a
    reboot -- the lock is gone the instant the process is. A PID/token file survives its
    owner, and a stale lock that blocks every future capture is just a new silent failure
    wearing the opposite sign: everything reports "radio busy" forever and nobody can tell
    that from a real campaign.
  * **It lives on the host that owns the hardware**, not in a worktree. Worktrees are the
    thing that does NOT share state; the measurement host is shared by construction, so the
    lock belongs there. It also then covers a human at a shell, not just agents.
  * **It fails loudly.** Acquisition is non-blocking and a failure EXITS with who holds it
    and since when. It never retries -- attempt-and-retry is precisely how two agents end up
    interleaved on one streamer.

This is advisory locking: it protects code that asks for it. That is the honest limit, and
it is why the rule stays in CLAUDE.md too. The lock makes the common case safe and the
failure legible; the rule covers the rest.

Use as a context manager:

    from radiolock import radio
    with radio("bbgresearch-66", "PN511 ch22/24 interleaved, 4.5 h"):
        ...capture...

Or hold on behalf of an already-running job (adopts an existing campaign):

    radiolock.py --hold-for <pid> --who NAME --what "description"

Check without taking it:

    radiolock.py --status
"""
import argparse, fcntl, json, os, socket, sys, time

LOCK_PATH = os.environ.get("RADIO_LOCK", "/home/bob/.radio.lock")

class RadioBusy(RuntimeError):
    pass

class radio:
    def __init__(self, who, what="", path=LOCK_PATH, exit_on_busy=True):
        self.who, self.what, self.path = who, what, path
        self.exit_on_busy = exit_on_busy
        self.f = None

    def _holder(self):
        try:
            with open(self.path) as fh:
                return json.load(fh)
        except Exception:
            return None

    def __enter__(self):
        self.f = open(self.path, "a+")
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError):
            h = self._holder() or {}
            age = time.time() - h.get("since", time.time())
            msg = (f"RADIO BUSY -- held by {h.get('who','?')} on {h.get('host','?')} "
                   f"pid {h.get('pid','?')} for {age/60:.1f} min: {h.get('what','')}\n"
                   f"  Do NOT retry.  Ask the holder, or kill it deliberately and say so.")
            self.f.close(); self.f = None
            if self.exit_on_busy:
                sys.exit("  " + msg)
            raise RadioBusy(msg)
        self.f.seek(0); self.f.truncate()
        json.dump({"who": self.who, "what": self.what, "pid": os.getpid(),
                   "host": socket.gethostname(), "since": time.time()}, self.f)
        self.f.flush(); os.fsync(self.f.fileno())
        return self

    def __exit__(self, *exc):
        if self.f:
            try:
                self.f.seek(0); self.f.truncate(); self.f.flush()
                fcntl.flock(self.f, fcntl.LOCK_UN)
            finally:
                self.f.close(); self.f = None
        return False

def _status(path):
    f = open(path, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, OSError):
        try:
            with open(path) as fh: h = json.load(fh)
        except Exception:
            h = {}
        age = time.time() - h.get("since", time.time())
        print(f"HELD by {h.get('who','?')} on {h.get('host','?')} pid {h.get('pid','?')} "
              f"for {age/60:.1f} min: {h.get('what','')}")
        return 1
    fcntl.flock(f, fcntl.LOCK_UN); f.close()
    print("FREE")
    return 0

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--status", action="store_true")
    p.add_argument("--hold-for", type=int, metavar="PID")
    p.add_argument("--who", default="unknown")
    p.add_argument("--what", default="")
    p.add_argument("--path", default=LOCK_PATH)
    a = p.parse_args()
    if a.status:
        sys.exit(_status(a.path))
    if a.hold_for:
        if not os.path.exists(f"/proc/{a.hold_for}"):
            sys.exit(f"  pid {a.hold_for} is not running -- nothing to hold for")
        with radio(a.who, a.what, a.path):
            print(f"  holding radio lock for pid {a.hold_for}: {a.what}", flush=True)
            while os.path.exists(f"/proc/{a.hold_for}"):
                time.sleep(5)
            print(f"  pid {a.hold_for} exited; lock released", flush=True)
        sys.exit(0)
    p.print_help()

if __name__ == "__main__":
    main()
