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


# ---- 2026-11-15: --save-raw and --settle-s (the lead's request after the 50 MHz first-capture pattern) ----
#  H  daemon mode, --save-raw on tmpfs, --settle-s 0,0.5, bands 30,31,30,31 x reps 2:
#     raw saved for pos 1 only, int16 round trip LOSSLESS, sidecar carries the operating point, settle cycles PER TUNE
#     (each tune sees both values -- a per-retune alternation would give 30 MHz only 0 s and 31 MHz only 0.5 s)
#  I  --save-raw on a non-tmpfs directory -> refused before any capture
import json, tempfile, glob, io, numpy as np

class X310Clean(X310):
    def capture(self, n, bulk=None):
        rng = np.random.default_rng(7)
        q = rng.integers(-2000, 2000, size=(n, 2)).astype(np.float32) / 32768.0   # sc16-representable values
        return (q[:, 0] + 1j * q[:, 1]).astype(np.complex64), {"clean": True, "recv_mode": "bulk", "t0_secs": 1.6}
    tune = {"actual_rf_hz": 30e6, "actual_dsp_hz": 0.0}


def run_raw(extra, outdir):
    sleeps = []
    def fake_run(a, **k):
        if a[:2] == ["systemctl", "is-active"]:
            return types.SimpleNamespace(returncode=0)
        raise AssertionError(f"unexpected subprocess: {a}")
    subprocess.run = fake_run; R.subprocess.run = fake_run
    R.pin_state = lambda: {"SDP0": "2 0", "SDP1": "2 1", "SDP2": "1 0", "SDP3": "0 0"}
    R.time.sleep = lambda s: sleeps.append(s)
    xc.X310 = X310Clean
    sys.argv = ["rxdispersion.py", "--radio", "x310", "--rate", "12.5e6", "--secs", "0.001",
                "--bands", "30e6,31e6,30e6,31e6", "--reps", "2", "--save-raw", outdir] + extra
    buf = io.StringIO(); refused = None
    try:
        with contextlib.redirect_stdout(buf):
            R.main()
    except SystemExit as e:
        refused = str(e)
    xc.X310 = X310
    return refused, sleeps, buf.getvalue()


shm = tempfile.mkdtemp(prefix="rxdisp_h_", dir="/dev/shm")
refused, sleeps, out = run_raw(["--settle-s", "0,0.5"], shm)
npys = sorted(glob.glob(os.path.join(shm, "*.npy")))
okH = refused is None and len(npys) == 4 and all("_pos1" in p for p in npys)
q = np.load(npys[0]); meta = json.load(open(npys[0][:-4] + ".json"))
x_ref, _ = X310Clean().capture(int(12.5e6 * 0.001))
okH &= np.array_equal(q[:, 0], np.round(x_ref.real * 32768).astype(np.int16))           # lossless
okH &= all(k in meta for k in ("tune", "bbgld", "pins", "settle_s", "pos", "ifgr", "antenna", "rate"))
okH &= sleeps == [0.5, 0.5]            # visit 2 of each tune: settle[1]; visit 1: settle[0] = 0 -> no sleep
okH &= "EMPTY CELL" not in out and "30.000M 0s:2 0.5s:2" in " ".join(out.split())
print(f"  H: save-raw tmpfs + settle 0,0.5 -> {len(npys)} raw files, sleeps {sleeps}, lossless, sidecar ok   {'PASS' if okH else 'FAIL'}")
if not okH: print(out)
assert okH, "H"
for f_ in glob.glob(os.path.join(shm, "*")): os.remove(f_)
os.rmdir(shm)

home = tempfile.mkdtemp(prefix="rxdisp_i_", dir=os.path.expanduser("~"))
refused, sleeps, out = run_raw([], home)
okI = refused is not None and "not tmpfs" in refused and not glob.glob(os.path.join(home, "*"))
print(f"  I: save-raw on a non-tmpfs dir -> {'REFUSED' if refused else 'ran'}   {'PASS' if okI else 'FAIL'}")
os.rmdir(home)
assert okI, "I"
print("SAVE-RAW / SETTLE HARNESS: PASS")

# J  the empty-cell flag must FIRE on a design that leaves one: each tune visited ONCE with --settle-s 0,0.5 means no tune
#    ever sees 0.5 s. (A check that has never fired is not evidence -- CLAUDE.md, *add a safeguard*.)
shm = tempfile.mkdtemp(prefix="rxdisp_j_", dir="/dev/shm")
refused, sleeps, out = run_raw(["--settle-s", "0,0.5", "--save-raw-n", "0"], shm)   # two visits per tune: no empty cell expected
def run_once():
    subprocess.run = lambda a, **k: types.SimpleNamespace(returncode=0)
    R.subprocess.run = subprocess.run
    xc.X310 = X310Clean
    sys.argv = ["rxdispersion.py", "--radio", "x310", "--rate", "12.5e6", "--secs", "0.001",
                "--bands", "30e6,31e6", "--reps", "1", "--settle-s", "0,0.5"]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        R.main()
    xc.X310 = X310
    return buf.getvalue()
outJ = run_once()
okJ = "EMPTY CELL" in outJ and "EMPTY CELL" not in out
print(f"  J: one visit per tune with two settle values -> empty cell {'FLAGGED' if 'EMPTY CELL' in outJ else 'missed'}   {'PASS' if okJ else 'FAIL'}")
os.rmdir(shm)
assert okJ, "J"
