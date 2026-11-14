"""Fired test of rxdispersion's pin safety (Caleb, 2026-11-06; rewritten 2026-11-14 after the lead's review of 4e41762).
Off-host, no hardware: subprocess, the radio lock, the pin readback, bbgld's log and the X310 are all faked.

The rule under test: the tool touches a pin ONLY with an explicit --arm, and --arm is refused when bbgld is active or the
comb is already established on SDP1.  The old guard failed OPEN: any non-zero `systemctl is-active` armed the comb.
Cases:
  A  bbgld active, no --arm               -> runs, no sdpout call
  B  systemctl returns NON-ZERO, no --arm -> runs, no sdpout call   (the lead's case: the old code ARMED here)
  C  systemctl is MISSING, no --arm       -> runs, no sdpout call
  D  --arm while bbgld active             -> refused, no sdpout call
  E  --arm, bbgld inactive, SDP1 PEROUT   -> refused, no sdpout call
  F  --arm, bbgld inactive, SDP1 NONE     -> the ad-hoc path runs and calls sdpout (proves the guard is not just "never")
  G  no --arm, SDP1 NONE                  -> refused (the comb is not established)
"""
import sys, os, types, contextlib, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
rl = types.ModuleType("radiolock"); rl.radio = lambda *a, **k: contextlib.nullcontext(); sys.modules["radiolock"] = rl
import rxdispersion as R


class X310:
    def __init__(self, **k):
        self.rate = 12.5e6; self.subdev = "BasicRX"; self.antenna = "A"
        self.clock_source = self.time_source = "external"; self.ref_locked = True
    def set_freq_checked(self, f): return f
    def capture(self, n, bulk=None):
        return None, {"clean": False, "recv_mode": f"bulk {bulk}" if bulk else "per-packet"}   # no data needed: pins are the test
xc = types.ModuleType("x310cap"); xc.X310 = X310; sys.modules["x310cap"] = xc
R.bbgld_state = lambda *a, **k: {"t": 0.0, "age_s": 1.0, "applied_ppb": 29000.0, "exec_mode": "LOCKED"}


def run(case, systemctl, sdp1, extra):
    calls = []
    def fake_run(a, **k):
        calls.append(list(a))
        if a[:2] == ["systemctl", "is-active"]:
            if systemctl == "missing": raise FileNotFoundError("systemctl")
            return types.SimpleNamespace(returncode=0 if systemctl == "active" else 3)
        if "sdpout" in " ".join(map(str, a)) or (len(a) > 2 and str(a[2]).endswith("sdpout.py")):
            return types.SimpleNamespace(returncode=0, stderr="", stdout="")
        raise AssertionError(f"unexpected subprocess: {a}")
    subprocess.run = fake_run; R.subprocess.run = fake_run
    R.pin_state = lambda: {"SDP0": "2 0", "SDP1": sdp1, "SDP2": "1 0", "SDP3": "0 0"}
    R.time.sleep = lambda s: None
    sys.argv = ["rxdispersion.py", "--radio", "x310", "--rate", "12.5e6", "--bands", "30e6", "--secs", "0.01"] + extra
    refused = None
    try:
        R.main()
    except SystemExit as e:
        refused = str(e)
    except FileNotFoundError as e:      # bbgld_active() itself must not be what decides a no-arm run
        refused = f"FileNotFoundError {e}"
    sd = [c for c in calls if not c[:2] == ["systemctl", "is-active"]]
    return refused, sd


cases = [("A", "active", "2 1", [], False, False),
         ("B", "nonzero", "2 1", [], False, False),
         ("C", "missing", "2 1", [], False, False),
         ("D", "active", "2 1", ["--arm"], True, False),
         ("E", "nonzero", "2 1", ["--arm"], True, False),
         ("F", "nonzero", "0 0", ["--arm"], False, True),
         ("G", "nonzero", "0 0", [], True, False)]
for name, sc, sdp1, extra, want_refused, want_sdpout in cases:
    refused, sd = run(name, sc, sdp1, extra)
    got_refused = refused is not None and "refused" in refused.lower() or (refused is not None and "refusing" in refused.lower())
    ok = (bool(sd) == want_sdpout) and (got_refused == want_refused)
    print(f"  {name}: systemctl {sc:8s} SDP1 '{sdp1}' {' '.join(extra) or '(no flag)':8s} -> "
          f"{'REFUSED' if got_refused else 'ran'}, sdpout calls {len(sd)}   {'PASS' if ok else 'FAIL'}"
          + ("" if ok else f"   [{refused}] {sd}"))
    assert ok, name
print("PIN-SAFETY HARNESS: a pin is touched only with --arm, on an ad-hoc host with the comb not yet established   PASS")
