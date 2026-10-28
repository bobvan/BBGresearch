#!/usr/bin/env python3
"""ttcampaign -- continuous TIME-TRANSFER test cycles between two BBG clocks (Bob, 2026-10-11).  Runs on gt.

One CYCLE at interval i, four phases of length i each:
  1. BOTH    both clocks discipline from GNSS
  2. B-OUT   A on GNSS; B in GNSS OBSERVE-ONLY (a local outage by construction: bbgld HOLDOVER, phase from the broadcast
             arms only, EXTINT measured and logged as truth)
  3. BOTH    as 1 -- B re-acquires and both settle
  4. A-OUT   the mirror of 2
Intervals cycle through --intervals (seconds).  Every window is opened with a MANDATORY expiry of i + --margin, so a dead
orchestrator, a lost ssh or a gt reboot leaves the clock back on GNSS by itself; on exit (SIGTERM/Ctrl-C) both hosts are
explicitly restored.  Before an outage the TARGET must be LOCKED and the OTHER clock LOCKED (it is the GNSS reference the
SigNetCorr is built from); otherwise that outage is SKIPPED and logged, never forced.

The data are not here: each bbgld writes gnss-shadow-YYYYMMDD.csv (truth beside the KF's broadcast-only estimate) and
tools/ttanalyze.py pulls and reduces them.  This file only drives the toggles and keeps the campaign log (JSON lines).

  ttcampaign.py --dry-run                 # print the schedule of the next cycles, touch nothing
  ttcampaign.py                           # run (normally under tmux or a user unit on gt)
  ttcampaign.py --restore                 # end any open window on both hosts and exit
  ttcampaign.py --selftest
"""
import argparse, json, os, signal, subprocess, sys, time

CTL = "python3 ~/bbg/prod/src/bbg/bbgldctl.py"
API = "curl -s -m5 http://127.0.0.1:8787/api/state"
DEFAULT_INTERVALS = (300, 600, 1200, 1800, 3600)   # short first (Bob, 2026-10-11): prove the timing and the analysis


def phases(i, a, b):
    """The four phases of one cycle: (name, host held in observe-only or None, duration)."""
    return [("BOTH", None, i), (f"{b}-OUT", b, i), ("BOTH", None, i), (f"{a}-OUT", a, i)]


class Hosts:
    """ssh to the lab hosts.  Replaced by a fake in the selftest."""
    def run(self, host, cmd, timeout=30):
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, cmd],
                           capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()

    def state(self, host):
        rc, out, err = self.run(host, API)
        if rc != 0 or not out: return None
        try: return json.loads(out)
        except ValueError: return None

    def gnss(self, host, action, for_s=None, tag=""):
        cmd = f"{CTL} gnss {action}" + (f" --for {for_s:.0f} --tag {tag} --who ttcampaign" if action == "observe-only" else " --who ttcampaign")
        rc, out, err = self.run(host, cmd)
        try: return json.loads(out).get("ctl", {})
        except ValueError: return {"ok": False, "error": err or out or f"rc {rc}"}


WARM_SD_NS, FRESH_S = 200.0, 600.0


def remote_arm_warm(st):
    """The target needs a TIME-TRANSFER arm before an outage means anything: a 'remote GNSS' arm (bbgad@signet, the
    SigNetCorr) observed within FRESH_S with bias sd under WARM_SD_NS.  Without one, the outage only measures the clock
    coasting on its own transmitter-rate model -- a different experiment, and not the one being logged."""
    for a in (st or {}).get("arms", []):
        if "remote GNSS" in str(a.get("kind", "")) and a.get("last_s") is not None and a["last_s"] < FRESH_S \
                and a.get("bias_sd") is not None and a["bias_sd"] < WARM_SD_NS:
            return True
    return False


def mode_of(st):
    m = (st or {}).get("mode") or {}
    return m.get("name") if isinstance(m, dict) else m


class Campaign:
    def __init__(self, hosts, a, b, intervals, margin, log_path, now=time.time, sleep=time.sleep):
        self.h, self.a, self.b, self.intervals, self.margin = hosts, a, b, list(intervals), margin
        self.log_path, self.now, self.sleep = log_path, now, sleep
        self.stop = False

    def log(self, **ev):
        ev = {"t": round(self.now(), 1), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.now())), **ev}
        try:
            print(json.dumps(ev), flush=True)
        except (BrokenPipeError, OSError):
            pass        # a dead stdout (a killed tee) must never stop the restore that follows a SIGTERM (2026-10-11)
        if self.log_path:
            os.makedirs(os.path.dirname(self.log_path) or ".", exist_ok=True)
            with open(self.log_path, "a") as f: f.write(json.dumps(ev) + "\n")

    def restore_all(self, why):
        for host in (self.a, self.b):
            r = self.h.gnss(host, "restore")
            self.log(ev="restore", host=host, why=why, ok=r.get("ok"), observe_only=r.get("observe_only"), error=r.get("error"))

    def wait(self, secs):
        end = self.now() + secs
        while not self.stop and self.now() < end:
            self.sleep(min(30.0, end - self.now()))

    def outage(self, target, other, i, tag):
        st_t, st_o = self.h.state(target), self.h.state(other)
        mt, mo = mode_of(st_t), mode_of(st_o)
        if mt != "LOCKED" or mo != "LOCKED":
            self.log(ev="skip", host=target, tag=tag, i=i, why=f"precondition: {target} {mt}, {other} {mo} (both must be LOCKED)")
            self.wait(i); return False
        if not remote_arm_warm(st_t):
            self.log(ev="skip", host=target, tag=tag, i=i, why=f"precondition: {target} has no warm, fresh remote-GNSS (signet) arm")
            self.wait(i); return False
        r = self.h.gnss(target, "observe-only", for_s=i + self.margin, tag=tag)
        self.log(ev="open", host=target, tag=tag, i=i, ok=r.get("ok"), until=r.get("until"), error=r.get("error"))
        if not r.get("ok"):
            self.wait(i); return False
        self.wait(i)
        r = self.h.gnss(target, "restore")
        self.log(ev="close", host=target, tag=tag, i=i, ok=r.get("ok"), observe_only=r.get("observe_only"), error=r.get("error"))
        return True

    def run(self, cycles=None):
        self.log(ev="start", a=self.a, b=self.b, intervals=self.intervals, margin=self.margin)
        self.restore_all("clean start")
        k = 0
        while not self.stop and (cycles is None or k < cycles):
            i = self.intervals[k % len(self.intervals)]
            for name, held, dur in phases(i, self.a, self.b):
                if self.stop: break
                tag = f"tt{k:04d}-{name}-{i:.0f}"
                self.log(ev="phase", cycle=k, phase=name, i=i, tag=tag)
                if held is None:
                    self.wait(dur)
                else:
                    self.outage(held, self.b if held == self.a else self.a, i, tag)
            k += 1
        self.restore_all("stop")
        self.log(ev="end", cycles=k)


def _selftest():
    """The fake host records every call.  Branches made to fire: a full cycle opens exactly one window per OUT phase with
    expiry i+margin and closes it; a precondition failure SKIPS (no window opened); a refused open is logged and waited out;
    stop restores both hosts."""
    WARM = [{"kind": "SigNetCorr ATSC19-PN511 via FoB1 (remote GNSS)", "last_s": 100.0, "bias_sd": 25.0}]
    class Fake(Hosts):
        def __init__(self): self.calls = []; self.modes = {"A": "LOCKED", "B": "LOCKED"}; self.refuse = False; self.arms = {}
        def state(self, host): return {"mode": {"name": self.modes[host]}, "arms": self.arms.get(host, WARM)}
        def gnss(self, host, action, for_s=None, tag=""):
            self.calls.append((host, action, for_s, tag))
            if action == "observe-only" and self.refuse: return {"ok": False, "error": "refused"}
            return {"ok": True, "observe_only": action == "observe-only", "until": None}
    clock = [1.0e9]
    def now(): return clock[0]
    def sleep(s): clock[0] += s
    f = Fake(); c = Campaign(f, "A", "B", [600], 60, None, now=now, sleep=sleep)
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        c.run(cycles=1)
    opens = [x for x in f.calls if x[1] == "observe-only"]
    assert [o[0] for o in opens] == ["B", "A"] and all(o[2] == 660 for o in opens), opens
    assert abs(clock[0] - 1.0e9 - 4 * 600) < 1e-6, clock[0] - 1.0e9
    assert f.calls[-2:] == [("A", "restore", None, ""), ("B", "restore", None, "")]
    f2 = Fake(); f2.modes["A"] = "HOLDOVER"; c2 = Campaign(f2, "A", "B", [600], 60, None, now=now, sleep=sleep)
    with contextlib.redirect_stdout(io.StringIO()):
        c2.run(cycles=1)
    assert not [x for x in f2.calls if x[1] == "observe-only"], f2.calls        # neither outage may open: one clock not LOCKED
    f4 = Fake(); f4.arms["A"] = [{"kind": "SigNetCorr x (remote GNSS)", "last_s": 100.0, "bias_sd": 900.0}]
    c4 = Campaign(f4, "A", "B", [600], 60, None, now=now, sleep=sleep)
    with contextlib.redirect_stdout(io.StringIO()):
        c4.run(cycles=1)
    assert [x[0] for x in f4.calls if x[1] == "observe-only"] == ["B"], f4.calls       # A's arm is not warm: only B's outage opens
    f3 = Fake(); f3.refuse = True; c3 = Campaign(f3, "A", "B", [600], 60, None, now=now, sleep=sleep); t0 = clock[0]
    with contextlib.redirect_stdout(io.StringIO()):
        c3.run(cycles=1)
    assert abs(clock[0] - t0 - 2400) < 1e-6
    print("selftest OK -- one window per OUT phase at i+margin, closed after i; precondition failures (mode, cold signet arm) skip; refusal waited "
          "out; both hosts restored at start and stop")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", default="NewHat"); ap.add_argument("--b", default="MadHat")
    ap.add_argument("--intervals", default=",".join(str(x) for x in DEFAULT_INTERVALS), help="seconds, cycled")
    ap.add_argument("--margin", type=float, default=120.0, help="expiry beyond the interval (the safety, s)")
    ap.add_argument("--cycles", type=int, default=None)
    ap.add_argument("--log", default=os.path.expanduser("~/bbg-tt/campaign.jsonl"))
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--restore", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return _selftest()
    iv = [float(x) for x in a.intervals.split(",")]
    if a.dry_run:
        t = time.time()
        for k in range(len(iv)):
            for name, held, dur in phases(iv[k], a.a, a.b):
                print(f"{time.strftime('%m-%d %H:%MZ', time.gmtime(t))}  cycle {k}  {name:12s} {dur/60:6.0f} min"
                      + (f"   {held} observe-only, expiry +{a.margin:.0f} s" if held else ""))
                t += dur
        print(f"one pass of {len(iv)} intervals: {4 * sum(iv) / 3600:.1f} h"); return
    c = Campaign(Hosts(), a.a, a.b, iv, a.margin, a.log)
    if a.restore: c.restore_all("--restore"); return
    def _stop(*_): c.stop = True
    signal.signal(signal.SIGTERM, _stop); signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGHUP, _stop)          # tmux kill-session sends SIGHUP: it must restore too (2026-10-11, it did not)
    c.run(cycles=a.cycles)


if __name__ == "__main__":
    sys.exit(main())
