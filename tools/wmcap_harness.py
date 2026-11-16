"""Fired tests of wmcap's safety and bookkeeping (Caleb, 2026-11-16).  Off-host, no hardware: the pins, bbgld's state, the
radio lock and the three receivers are faked; the real main() runs, with real worker PROCESSES, real files and the real
backpressure loop.

  A  --help / --plan            touch nothing: no lock, no pin read, no file
  B  SDP1 not PEROUT            refused before any lock or process (the tool never arms)
  C  SDP0 not PEROUT            refused likewise
  D  a normal run, 3 receivers  locks: every radio + comb, each taken ONCE and held across all repetitions; one sidecar
                                per repetition carrying pins, bbgld, T and each receiver's record; raw written; the X310 is
                                re-opened exactly when the clock source changes; nothing in the code path can arm a pin
  E  the optional receiver fails to open   -> the run continues with two
  F  a required receiver fails to open     -> the run stops
  G  out directory not tmpfs    refused
  H  the cap                    with nothing draining, the run stops after the drain timeout and deletes nothing; with a
                                drain, it waits and continues
  I  a capture that is not clean is recorded and NOT retried
  J  comb_indicator             fires on a synthetic odd-harmonic comb (in noise, beside a strong carrier) and reads no comb
                                on noise plus the carrier alone
"""
import sys, os, io, json, glob, time, contextlib, tempfile, threading, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import wmcap as W

LOG = []
@contextlib.contextmanager
def fake_radio(who, what="", device=None):
    LOG.append(("lock", device))
    try: yield
    finally: LOG.append(("unlock", device))

def mk_worker(rx, fail_open=False, unclean_at=None):
    def worker(cin, cout, a):
        opened = None; n = 0
        while True:
            job = cin.get()
            if job is None: return
            if rx == "x310":
                if job["clock"] != opened:
                    opened = job["clock"]; cout.put({"ev": "open", "rx": rx, "clock": opened}); continue
            elif opened is None:
                if fail_open: cout.put({"rx": rx, "clean": False, "exception": "RuntimeError: no device"}); continue
                opened = True; cout.put({"ev": "open", "rx": rx}); continue
            n += 1
            if unclean_at == n: cout.put({"rx": rx, "clean": False, "errors": ["OVERFLOW"]}); continue
            np.save(os.path.join(job["out"], job["stem"] + f"_{rx}.npy"), np.zeros((25000, 2), np.int16))     # 0.1 MB
            cout.put({"rx": rx, "clean": True, "file": job["stem"] + f"_{rx}.npy", "clock_seen": job["clock"], "comb_lines": 30, "comb_positions": 31,
                      "comb_on_mid_db": 25.0, "adc_peak": 0.2})
    return worker

def run(argv, sdp0="2 0", sdp1="2 1", workers=None, fs="tmpfs"):
    LOG.clear(); calls = {"pin": 0}
    def pins(): calls["pin"] += 1; return {"SDP0": sdp0, "SDP1": sdp1, "SDP2": "1 0", "SDP3": "0 0"}
    env = {"pin_state": pins, "bbgld_state": lambda *a, **k: {"applied_ppb": 29000.0, "exec_mode": "LOCKED"}, "radio": fake_radio,
           "workers": workers or {r: mk_worker(r) for r in ("x310", "rtl", "rsp")}, "fs_type": lambda p: fs}
    buf = io.StringIO(); err = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf): W.main(argv, env)
    except SystemExit as e: err = str(e)
    return err, buf.getvalue(), calls

def ok(name, cond, extra=""):
    print(f"  {name}: {'PASS' if cond else 'FAIL'}  {extra}"); assert cond, name

base = ["--rtl-serial", "TEST1", "--lead-s", "0.2", "--free-secs", "0.1", "--tunes", "5e6,10e6", "--reps", "2"]
d = tempfile.mkdtemp(prefix="wmcap_h_", dir="/dev/shm")

# A
err, out, c = run(base + ["--plan", "--out", d + "/a"]); ok("A --plan touches nothing", err is None and c["pin"] == 0 and not LOG and not os.path.exists(d + "/a"))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    try: W.parse(["--help"])
    except SystemExit as e: ok("A --help exits 0", e.code == 0)
# B, C
for nm, kw in (("B SDP1 NONE refused", dict(sdp1="0 0")), ("C SDP0 NONE refused", dict(sdp0="0 0"))):
    err, out, c = run(base + ["--out", d + "/bc"], **kw); ok(nm, err and "never arms" in err and not LOG and not os.path.exists(d + "/bc"))
# D
err, out, c = run(base + ["--out", d + "/d", "--x310-clock", "external,internal,external", "--label", "harness"])
side = sorted(glob.glob(d + "/d/b*.json")); head = json.load(open(d + "/d/run.json"))
locks = [x for x in LOG if x[0] == "lock"]; s0 = json.load(open(side[0]))
ok("D ran", err is None and len(side) == 12, f"{len(side)} sidecars")
ok("D locks once each, held throughout", sorted(x[1] for x in locks) == ["comb", "rspduo", "rtl-TEST1", "usrp"] and len(LOG) == 8 and all(x[0] == "lock" for x in LOG[:4]))
ok("D sidecar complete", all(k in s0 for k in ("pins", "bbgld", "T_unix", "x310_clock", "carrier_hz", "fc_hz", "label", "rx")) and set(s0["rx"]) == {"x310", "rtl", "rsp"}
   and s0["fc_hz"] == s0["carrier_hz"] + 300e3)
ok("D X310 re-opened per clock block", [m["clock"] for m in head["opens"]["x310"]] == ["external", "internal", "external"] and len(head["opens"]["rtl"]) == 1)
ok("D every rep saw its block's clock", all(json.load(open(f))["rx"]["x310"]["clock_seen"] == json.load(open(f))["x310_clock"] for f in side))
ok("D raw written, run.json closed", len(glob.glob(d + "/d/*.npy")) == 36 and "pins_at_end" in head and head["reps_all_clean"] == 12)
src = open(W.__file__).read()
ok("D source never imports subprocess or names sdpout", "import subprocess" not in src and "sdpout" not in src and "phcout" not in src)
# E, F
err, out, c = run(base + ["--out", d + "/e"], workers={"x310": mk_worker("x310"), "rtl": mk_worker("rtl"), "rsp": mk_worker("rsp", fail_open=True)})
ok("E optional receiver absent -> continues", err is None and "running without it" in out and set(json.load(open(sorted(glob.glob(d + "/e/b*.json"))[0]))["rx"]) == {"x310", "rtl"})
err, out, c = run(base + ["--out", d + "/f"], workers={"x310": mk_worker("x310"), "rtl": mk_worker("rtl", fail_open=True), "rsp": mk_worker("rsp")})
ok("F required receiver absent -> stops", err is not None and "rtl failed to open" in err and not glob.glob(d + "/f/b*.json") and [x[0] for x in LOG].count("unlock") == 4)
# G
err, out, c = run(base + ["--out", d + "/g"], fs="ext4"); ok("G non-tmpfs refused", err and "not tmpfs" in err and not LOG)
# H
err, out, c = run(base + ["--out", d + "/h", "--cap-mb", "2.0", "--x310-span", "0.001", "--drain-timeout-s", "3"])
nh = len(glob.glob(d + "/h/*.npy"))
ok("H cap with no drain -> stops, deletes nothing", err is not None and "stayed above" in err and nh >= 3 and "is the puller running" in out, f"{nh} raw files kept")
stop = threading.Event()
def drain():
    while not stop.is_set():
        for f in glob.glob(d + "/h2/*.npy"): os.remove(f)
        time.sleep(0.3)
th = threading.Thread(target=drain, daemon=True); th.start()
err, out, c = run(base + ["--out", d + "/h2", "--cap-mb", "2.0", "--x310-span", "0.001", "--drain-timeout-s", "30"]); stop.set(); th.join()
ok("H cap with a drain -> completes", err is None and len(glob.glob(d + "/h2/b*.json")) == 4)
# I
err, out, c = run(base + ["--out", d + "/i"], workers={"x310": mk_worker("x310", unclean_at=2), "rtl": mk_worker("rtl"), "rsp": mk_worker("rsp")})
sides = [json.load(open(f)) for f in sorted(glob.glob(d + "/i/b*.json"))]
ok("I unclean capture recorded, not retried", err is None and len(sides) == 4 and sum(not s["rx"]["x310"]["clean"] for s in sides) == 1 and "NOT CLEAN" in out
   and json.load(open(d + "/i/run.json"))["reps_not_clean"] == 1)
# J
rng = np.random.default_rng(3); R, fc, n = 2.048e6, 10.3e6, 1 << 20; t = np.arange(n) / R
noise = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.05
carrier = 0.3 * np.exp(2j * np.pi * (10.0e6 - fc + 37.0) * t)
comb = sum(0.004 * np.exp(2j * np.pi * ((k * 32000.0) * (1 + 3.8e-6) - fc) * t + 1j * k) for k in range(293, 351, 2))      # each line 25 dB below the noise per sample, 35 dB above it in one FFT bin
nl, sc, npos = W.comb_indicator((noise + carrier + comb).astype(np.complex64), R, fc)
nl0, sc0, _ = W.comb_indicator((noise + carrier).astype(np.complex64), R, fc)
ok("J comb indicator fires on a comb and not on a carrier", nl >= 0.8 * npos and sc > 10 and nl0 <= 1 and abs(sc0) < 3, f"comb {nl}/{npos} {sc:+.1f} dB; no comb {nl0} lines {sc0:+.1f} dB")
import shutil; shutil.rmtree(d)
print("WMCAP HARNESS: PASS")
