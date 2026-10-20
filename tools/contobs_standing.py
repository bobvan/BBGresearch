#!/usr/bin/env python3
"""contobs_standing -- keep ONE continuous contobs run going on one radio, indefinitely, under bbgld leases (the lead,
2026-10-18; Bob: "get continuous observations going").

Each SEGMENT is one contobs run (one output directory, one sample-index axis) of --hours, under a bbgld LEASE
(`bbgldctl lease`).  bbgld revokes a lease whenever it leaves its lease modes (LOCKED, CALIBRATING) -- that ends the segment,
and this loop asks for a new lease once bbgld grants one again.  A refused lease is retried every --retry-s.  A segment that
ended because the disk guard fired (contobs's STOP_DISK_LOW event) STOPS this loop: nothing here deletes data, so a full disk
needs a person.

  contobs_standing.py --serial BBG2 --chan 33 --gain 32.8 --hf-gain 19.7 --base ~/contobs/standing
  stop: touch <base>/STOP (the running segment is stopped within ~1 s), or SIGTERM.
  A bbgld RESTART orphans the lease (the new bbgld does not know it and its worker churns on BUSY), so the loop ends the
  segment when bbgld's extint-<start>.csv changes and asks the new bbgld for a lease (2026-10-18, NewHat 16:46Z).
  contobs_standing.py --selftest      (the loop's decisions, with stand-in commands; no radio, no bbgld)

Every segment start and end is a line in <base>/standing.jsonl.  Starting or stopping this loop is a CHANGE NOTICE (a
long run started or ended), and so is a change of radio, channel or gain.
"""
import argparse, glob, json, os, selectors, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BBGLDCTL = os.path.expanduser("~/bbg/prod/src/bbg/bbgldctl.py")


def log(base, **kw):
    kw = {"t": round(time.time(), 3), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **kw}
    with open(os.path.join(base, "standing.jsonl"), "a") as f: f.write(json.dumps(kw) + "\n")
    print(json.dumps(kw), flush=True)


def segment_cmd(a, out):
    inner = [sys.executable, os.path.join(HERE, "contobs.py"), "--serial", a.serial, "--chan", str(a.chan), "--gain", str(a.gain),
             "--hf-gain", str(a.hf_gain), "--hours", str(a.hours), "--epoch-every", str(a.epoch_every), "--out", out,
             "--min-free-gb", str(a.min_free_gb), "--max-used-frac", str(a.max_used_frac), "--tie-s", str(a.tie_s)]
    if a.lease_cmd: return a.lease_cmd + inner                             # selftest stand-in
    return [sys.executable, BBGLDCTL, "lease", f"rtl-{a.serial}", "--for", str(int(a.hours * 3600 + 900)), "--who", "contobs-standing", "--"] + inner


def bbgld_instance():
    """A token that changes when bbgld restarts: it opens a new extint-<start>.csv each time it starts."""
    f = sorted(glob.glob("/var/lib/bbgld/extint-*.csv"))
    return os.path.basename(f[-1]) if f else None


def disk_stopped(out):
    try:
        with open(os.path.join(out, "events.jsonl")) as f:
            return any('"STOP_DISK_LOW"' in l for l in f)
    except OSError:
        return False


def loop(a, sleep=time.sleep):
    os.makedirs(a.base, exist_ok=True); stop = {"sig": False}; child = {"p": None}
    def on_sig(*_):
        stop["sig"] = True
        if child["p"] is not None:
            try: os.killpg(child["p"].pid, signal.SIGTERM)
            except ProcessLookupError: pass
    for s_ in (signal.SIGTERM, signal.SIGINT): signal.signal(s_, on_sig)
    log(a.base, ev="standing_start", serial=a.serial, chan=a.chan, gain=a.gain, hf_gain=a.hf_gain, hours=a.hours, pid=os.getpid())
    nseg = 0
    while not stop["sig"] and not os.path.exists(os.path.join(a.base, "STOP")) and (a.max_segments is None or nseg < a.max_segments):
        out = os.path.join(a.base, f"{os.uname()[1]}-{a.serial}-ch{a.chan}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}")
        k = 1
        while os.path.exists(out + ("" if k == 1 else f"-{k}")): k += 1      # never reuse a directory: two segments in one
        out = out + ("" if k == 1 else f"-{k}")                               # second (a quick retry) would append to one run
        t0 = time.time()
        child["p"] = p = subprocess.Popen(segment_cmd(a, out), start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log(a.base, ev="segment_start", out=out, pid=p.pid)
        tail = []; inst0 = a.instance_fn(); why_end = None
        sel = selectors.DefaultSelector(); sel.register(p.stdout, selectors.EVENT_READ)
        while True:                                                        # stream the child's output; every second, watch for
            if sel.select(timeout=1.0):                                    # STOP and for a bbgld restart (2026-10-18: a blocking
                line = p.stdout.readline()                                 # readline sat 2 min on a quiet child after STOP)
                if line: tail = (tail + [line.rstrip()])[-20:]
                elif p.poll() is not None: break
            elif p.poll() is not None: break
            if why_end is None:
                if os.path.exists(os.path.join(a.base, "STOP")): why_end = "STOP"
                elif inst0 is not None and a.instance_fn() not in (None, inst0):
                    why_end = "bbgld restarted: the new bbgld does not know this lease"   # its workers then churn on BUSY
                if why_end:
                    try: os.killpg(p.pid, signal.SIGTERM)
                    except ProcessLookupError: pass
        sel.close()
        rc = p.wait(); child["p"] = None; dur = time.time() - t0
        refused = rc == 3 and any("lease refused" in l for l in tail)
        log(a.base, ev="segment_end", out=out, rc=rc, secs=round(dur, 1), refused=refused, ended_by=why_end, tail=tail[-5:])
        if refused:
            try: os.rmdir(out)                                             # a refused lease never created anything in it
            except OSError: pass
            sleep(a.retry_s); continue
        nseg += 1
        if disk_stopped(out):
            log(a.base, ev="standing_stop", reason="disk guard fired in the segment; a person must free space (nothing here deletes data)"); return "disk"
        if dur < a.min_segment_s or (why_end or "").startswith("bbgld"): sleep(a.retry_s)                         # a quick failure (revoke, open error): back off
    log(a.base, ev="standing_stop", reason="STOP file or signal" if (stop["sig"] or os.path.exists(os.path.join(a.base, "STOP"))) else "max_segments")
    return "stopped"


def _selftest():
    """The loop's three decisions, with stand-in commands in place of bbgldctl+contobs: a refused lease is retried without
    counting a segment; a normal segment is followed by the next; a segment whose events.jsonl says STOP_DISK_LOW ends the
    loop.  Fires each branch once and checks the log."""
    import tempfile
    d = tempfile.mkdtemp(); sleeps = []
    script = os.path.join(d, "fake.sh")
    open(script, "w").write("""#!/bin/sh
n=$(cat "$STATE" 2>/dev/null || echo 0); echo $((n+1)) > "$STATE"
for a in "$@"; do case "$prev" in --out) out="$a";; esac; prev="$a"; done
if [ "$n" = 0 ]; then echo "lease refused: not in a lease mode" >&2; exit 3; fi
mkdir -p "$out"
if [ "$n" = 2 ]; then echo '{"ev": "STOP_DISK_LOW"}' > "$out/events.jsonl"; fi
echo segment $n ok; exit 0
""")
    os.chmod(script, 0o755); os.environ["STATE"] = os.path.join(d, "n")
    a = argparse.Namespace(serial="X", chan=33, gain=1.0, hf_gain=1.0, hours=0.001, epoch_every=300.0, base=os.path.join(d, "b"),
                           min_free_gb=2.0, max_used_frac=0.78, tie_s=1, retry_s=7.0, min_segment_s=0.0, max_segments=None, lease_cmd=[script],
                           instance_fn=lambda: None)
    r = loop(a, sleep=lambda s: sleeps.append(s))
    ev = [json.loads(l) for l in open(os.path.join(a.base, "standing.jsonl"))]
    ends = [e for e in ev if e["ev"] == "segment_end"]
    assert r == "disk", r
    assert [e["refused"] for e in ends] == [True, False, False], ends
    assert sleeps == [7.0], sleeps                                          # only the refusal backed off
    assert ends[1]["out"] != ends[2]["out"] and all(os.path.isdir(e["out"]) for e in ends[1:]), ends   # same-second segments: two dirs
    # a QUIET child (no output) must still be stopped within seconds of STOP, and a bbgld restart must end the segment and re-lease
    import threading
    quiet = os.path.join(d, "quiet.sh"); open(quiet, "w").write("#!/bin/sh\nexec sleep 60\n"); os.chmod(quiet, 0o755)
    b2 = argparse.Namespace(**{**vars(a), "base": os.path.join(d, "b2"), "lease_cmd": [quiet], "max_segments": 2})
    tok = ["e1.csv"]; b2.instance_fn = lambda: tok[0]
    threading.Timer(1.5, lambda: tok.__setitem__(0, "e2.csv")).start()
    threading.Timer(4.5, lambda: open(os.path.join(b2.base, "STOP"), "w").close()).start()
    t0 = time.time(); sl2 = []; r2 = loop(b2, sleep=lambda s: sl2.append(s)); dt = time.time() - t0
    e2 = [json.loads(l) for l in open(os.path.join(b2.base, "standing.jsonl"))]; en2 = [e["ended_by"] for e in e2 if e["ev"] == "segment_end"]
    assert r2 == "stopped" and e2[-1]["reason"] == "STOP file or signal" and dt < 8 and en2[0].startswith("bbgld restarted") and en2[1] == "STOP" and sl2 == [7.0], (r2, dt, en2, sl2)
    print(f"selftest OK -- refused lease retried after {sleeps[0]} s without counting a segment; a normal segment was followed by the next; "
          f"the disk guard's STOP_DISK_LOW ended the loop ({len(ends)} segment_end rows); "
          f"a silent child: a bbgld restart ended its segment and re-leased after the back-off, STOP ended the next, in {dt:.1f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial"); ap.add_argument("--chan", type=int, default=33)
    ap.add_argument("--gain", type=float); ap.add_argument("--hf-gain", type=float, default=19.7)
    ap.add_argument("--hours", type=float, default=24.0); ap.add_argument("--epoch-every", type=float, default=300.0)
    ap.add_argument("--base", default=os.path.expanduser("~/contobs/standing"))
    ap.add_argument("--min-free-gb", type=float, default=2.0); ap.add_argument("--tie-s", type=int, default=1)
    ap.add_argument("--max-used-frac", type=float, default=0.78)   # below bbgld's --disk-budget 0.80 (Hardy's review B1)
    ap.add_argument("--retry-s", type=float, default=120.0); ap.add_argument("--min-segment-s", type=float, default=300.0)
    ap.add_argument("--max-segments", type=int, default=None); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(); a.lease_cmd = None; a.instance_fn = bbgld_instance
    if a.selftest: _selftest()
    else:
        if not a.serial or a.gain is None: sys.exit("--serial and --gain are required")
        loop(a)
