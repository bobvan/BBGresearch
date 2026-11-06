"""Fired test of rxdispersion daemon mode (Caleb, 2026-11-06): bbgld active -> no sdpout call ever; pins unchanged at end.
Variants used in review: SDP1 not PEROUT -> refuses; --control-only with noise -> no coherent peak.  Off-host, no hardware."""
import sys, types, contextlib, numpy as np
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
calls = []
import subprocess
real = subprocess.run
def fake_run(a, **k):
    calls.append(list(a))
    if a[:2] == ["systemctl", "is-active"]: return types.SimpleNamespace(returncode=0)   # bbgld ACTIVE
    raise AssertionError(f"unexpected subprocess in daemon mode: {a}")
subprocess.run = fake_run
rl = types.ModuleType("radiolock"); rl.radio = lambda *a, **k: contextlib.nullcontext(); sys.modules["radiolock"] = rl
import rxdispersion as R
R.pin_state = lambda: {"SDP0": "2 0", "SDP1": "2 1", "SDP2": "1 0", "SDP3": "0 0"}
class X310:
    def __init__(self, **k): self.rate=12.5e6; self.subdev="BasicRX"; self.antenna="A"; self.clock_source=self.time_source="external"; self.ref_locked=True
    def set_freq_checked(self, f): return f
    def capture(self, n):
        x = R._synth_comb(self.rate, 64000.0, n, tau_ns=100.0, noise=0.01) if hasattr(R, "_synth_comb") else None
        return x, {"clean": True, "t0_secs": 1.6, "time_referenced": False}
xc = types.ModuleType("x310cap"); xc.X310 = X310; sys.modules["x310cap"] = xc
sys.argv = ["rxdispersion.py", "--radio", "x310", "--rate", "12.5e6", "--bands", "30e6,40e6", "--secs", "0.05", "--reps", "2"]
R.main()
print("subprocess calls:", calls)
assert all(c[:2] == ["systemctl", "is-active"] for c in calls), "an sdpout call was made in daemon mode"
print("DAEMON-MODE HARNESS: no pin was touched  PASS")
