#!/usr/bin/env python3
"""One holder per RADIO, enforced by the kernel rather than by agent discipline.

flock(2) is per-file, so N radios are N lock files and N independent holders, with every
property intact: the kernel frees the lock when the holder dies, the locks live on the host
that owns the hardware rather than in a worktree, and acquisition is non-blocking so a clash
EXITS with who holds it instead of retrying.

Three decisions worth stating, because each one trades convenience for a loud failure:

  1. A DEVICE IS ALWAYS REQUIRED.  Not "required once there is more than one radio" -- a
     rule that only bites later is one nobody has practised when it starts to matter, and
     the failure it prevents (taking the wrong radio's lock) is silent.  Unconditional means
     the four-radio bench needs no behaviour change and nothing remembered.

  2. THE VOCABULARY IS COMMITTED; THE WIRING IS NOT.  radios.json names devices and is shared
     by every worktree.  Addresses, serials and absolute paths are site configuration and
     live in a local map on the measurement host -- this repo goes public.

  3. PREFER resource= TO device=.  A script that DECLARES "usrp" and then opens a different
     USRP is unprotected, and silently so.  Resolving the lock from the resource string the
     script is about to hand the driver removes the gap between what it claims and what it
     touches.  device= remains for radios with no natural identifier.

Usage:

    from radiolock import radio
    with radio("my-session", "what I am doing", resource="addr=..."):   # preferred
        ...
    with radio("my-session", "what I am doing", device="usrp"):          # when no id exists

    radiolock.py --status                 # every device on the bench
    radiolock.py --status --device usrp   # just one
    radiolock.py --hold-for <pid> --device usrp --who NAME --what "..."
"""
import argparse, fcntl, json, os, socket, sys, time

HERE       = os.path.dirname(os.path.abspath(__file__))
REGISTRY   = os.environ.get("RADIO_REGISTRY", os.path.join(HERE, "radios.json"))
LOCAL_MAP  = os.environ.get("RADIO_LOCAL_MAP", os.path.expanduser("~/.radios.local.json"))
LOCK_DIR   = os.environ.get("RADIO_LOCK_DIR", os.path.expanduser("~"))

class RadioBusy(RuntimeError): pass
class RadioUnknown(RuntimeError): pass

def _registry():
    try:
        with open(REGISTRY) as fh:
            return json.load(fh).get("devices", {})
    except Exception as e:
        raise RadioUnknown(f"cannot read device registry {REGISTRY}: {e}")

def _local():
    try:
        with open(LOCAL_MAP) as fh:
            return json.load(fh)
    except Exception:
        return {}

def resolve(device=None, resource=None):
    """Return (device_name, lock_path).  Exactly one of device/resource."""
    devs = _registry()
    if resource is not None:
        by_res = _local().get("by_resource", {})
        name = by_res.get(resource)
        if name is None:
            # devargs often carry extras ("addr=X,recv_frame_size=8000"); match on the
            # identifying key rather than demanding the caller pass a bare address.
            import re as _re
            for key, val in by_res.items():
                k = key.split("=", 1)
                if len(k) == 2 and _re.search(r"(^|,)\s*%s\s*=\s*%s\s*(,|$)"
                                              % (_re.escape(k[0]), _re.escape(k[1])),
                                              str(resource)):
                    name = val; break
        if name is None:
            raise RadioUnknown(
                f"resource {resource!r} is not in the local map ({LOCAL_MAP}).\n"
                f"  Known resources: {sorted(by_res) or '(none)'}\n"
                f"  Add it there, or pass device= explicitly.")
    elif device is not None:
        name = device
    else:
        raise RadioUnknown(
            "no radio named.  Pass resource= (preferred) or device=.\n"
            f"  Known devices: {sorted(devs)}\n"
            "  A default is deliberately NOT provided: taking the wrong radio's lock is silent.")
    if name not in devs:
        raise RadioUnknown(f"unknown device {name!r}.  Known: {sorted(devs)}")
    return name, os.path.join(LOCK_DIR, devs[name]["lock"])

class radio:
    def __init__(self, who, what="", device=None, resource=None, exit_on_busy=True):
        self.who, self.what = who, what
        self.name, self.path = resolve(device, resource)
        self.exit_on_busy = exit_on_busy
        self.f = None

    def __enter__(self):
        self.f = open(self.path, "a+")
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError):
            h = {}
            try:
                with open(self.path) as fh: h = json.load(fh)
            except Exception: pass
            age = time.time() - h.get("since", time.time())
            msg = (f"RADIO '{self.name}' BUSY -- held by {h.get('who','?')} on "
                   f"{h.get('host','?')} pid {h.get('pid','?')} for {age/60:.1f} min: "
                   f"{h.get('what','')}\n"
                   f"  Do NOT retry.  Ask the holder, or kill it deliberately and say so.")
            self.f.close(); self.f = None
            if self.exit_on_busy: sys.exit("  " + msg)
            raise RadioBusy(msg)
        self.f.seek(0); self.f.truncate()
        json.dump({"who": self.who, "what": self.what, "device": self.name,
                   "pid": os.getpid(), "host": socket.gethostname(), "since": time.time()},
                  self.f)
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

def _status_one(name, path):
    f = open(path, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, OSError):
        h = {}
        try:
            with open(path) as fh: h = json.load(fh)
        except Exception: pass
        age = time.time() - h.get("since", time.time())
        print(f"  {name:12s} HELD  {h.get('who','?')} on {h.get('host','?')} "
              f"pid {h.get('pid','?')}, {age/60:.1f} min: {h.get('what','')}")
        return 1
    fcntl.flock(f, fcntl.LOCK_UN); f.close()
    print(f"  {name:12s} FREE")
    return 0

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--status", action="store_true")
    p.add_argument("--device")
    p.add_argument("--resource")
    p.add_argument("--hold-for", type=int, metavar="PID")
    p.add_argument("--who", default="unknown")
    p.add_argument("--what", default="")
    a = p.parse_args()
    if a.status:
        devs = _registry()
        names = [a.device] if a.device else sorted(devs)
        held = 0
        for n in names:
            try: _, path = resolve(device=n)
            except RadioUnknown as e: print(f"  {n}: {e}"); continue
            held += _status_one(n, path)
        sys.exit(1 if held else 0)
    if a.hold_for:
        if not os.path.exists(f"/proc/{a.hold_for}"):
            sys.exit(f"  pid {a.hold_for} is not running -- nothing to hold for")
        with radio(a.who, a.what, device=a.device, resource=a.resource) as r:
            print(f"  holding '{r.name}' for pid {a.hold_for}: {a.what}", flush=True)
            while os.path.exists(f"/proc/{a.hold_for}"): time.sleep(5)
            print(f"  pid {a.hold_for} exited; '{r.name}' released", flush=True)
        sys.exit(0)
    p.print_help()

if __name__ == "__main__":
    main()
