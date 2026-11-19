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
  K  the X310's timed capture, FAKE CLOCK: a start 7 s ahead comes back clean and the first recv is not made early (a fake
                                recv that times out like UHD's shows the first version would have failed every repetition)
  L  the X310's time set: the current second passes; one second wrong, either way, is refused; no PPS edge is refused
  M  an --x310-clock list that does not end on external is refused at parse time
  N  a capture with every sample present but a timestamp gap is complete, flagged, and kept
  P  a failed capture stays failed; the receiver is re-opened once before the next repetition and the sidecar says so
  Q  an optional receiver that keeps failing is re-opened three times, then dropped; the run continues
  R  a required receiver that keeps failing is re-opened three times, then the run stops
  S  the X310's PPS latch is read after a capture; a 100 ns fraction is reported
  T  --period-s spaces the repetitions (the overnight run's raw volume depends on it)
  J  comb_indicator             fires on a synthetic odd-harmonic comb (in noise, beside a strong carrier) and reads no comb
                                on noise plus the carrier alone
"""
import sys, os, io, json, glob, time, contextlib, tempfile, threading, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import wmcap as W

LOG = []
class Spec:
    def __init__(self, full, frac=0.0): self.full, self.frac = full, frac
    def get_full_secs(self): return self.full
    def get_frac_secs(self): return self.frac
@contextlib.contextmanager
def fake_radio(who, what="", device=None):
    LOG.append(("lock", device))
    try: yield
    finally: LOG.append(("unlock", device))

def mk_worker(rx, fail_open=False, unclean_at=None, unclean_from=None):
    def worker(cin, cout, a):
        opened = None; n = 0
        while True:
            job = cin.get()
            if job is None: return
            if job.get("reopen"): opened = None if rx != "x310" else "__reopen__"
            if rx == "x310":
                if job["clock"] != opened:
                    opened = job["clock"]; cout.put({"ev": "open", "rx": rx, "clock": opened}); continue
            elif opened is None:
                if fail_open: cout.put({"rx": rx, "clean": False, "exception": "RuntimeError: no device"}); continue
                opened = True; cout.put({"ev": "open", "rx": rx}); continue
            n += 1
            if unclean_at == n or (unclean_from is not None and n >= unclean_from): cout.put({"rx": rx, "clean": False, "errors": ["OVERFLOW"]}); continue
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
# P, Q, R: the capped re-open after a failed capture (the lead's conditions, 2026-11-16)
err, out, c = run(base + ["--out", d + "/p"], workers={"x310": mk_worker("x310"), "rtl": mk_worker("rtl"), "rsp": mk_worker("rsp", unclean_at=2)})
sides = [json.load(open(f)) for f in sorted(glob.glob(d + "/p/b*.json"), key=lambda f: json.load(open(f))["i"])]
ok("P one failed capture -> stays failed, receiver re-opened ONCE before the next repetition, recorded", err is None and len(sides) == 4
   and [bool(s_["rx"]["rsp"]["clean"]) for s_ in sides] == [True, False, True, True] and [bool(s_["reopened_before"]) for s_ in sides] == [False, False, True, False]
   and sides[2]["reopened_before"]["rsp"]["ok"] and "OVERFLOW" in sides[2]["reopened_before"]["rsp"]["why"] and len(json.load(open(d + "/p/run.json"))["opens"]["rsp"]) == 2)
err, out, c = run(["--rtl-serial", "TEST1", "--lead-s", "0.2", "--free-secs", "0.1", "--tunes", "5e6", "--reps", "8", "--out", d + "/q"],
                  workers={"x310": mk_worker("x310"), "rtl": mk_worker("rtl"), "rsp": mk_worker("rsp", unclean_from=1)})
nq = len(glob.glob(d + "/q/b*.json")); lastq = json.load(open(sorted(glob.glob(d + "/q/b*.json"), key=lambda f: json.load(open(f))["i"])[-1]))
ok("Q an OPTIONAL receiver that keeps failing -> 3 re-opens, then dropped, run continues", err is None and nq == 8 and "optional, dropped" in out and set(lastq["rx"]) == {"x310", "rtl"}
   and out.count("re-opened rsp") == 3)
err, out, c = run(["--rtl-serial", "TEST1", "--lead-s", "0.2", "--free-secs", "0.1", "--tunes", "5e6", "--reps", "8", "--out", d + "/r"],
                  workers={"x310": mk_worker("x310"), "rtl": mk_worker("rtl", unclean_from=1), "rsp": mk_worker("rsp")})
ok("R a REQUIRED receiver that keeps failing -> 3 re-opens, then the run STOPS", err is not None and "more than 3 re-opens" in err and out.count("re-opened rtl") == 3
   and len(glob.glob(d + "/r/b*.json")) == 4)
class U:
    def __init__(self, frac): self.frac = frac
    def get_time_last_pps(self): return Spec(1794837339, self.frac)
ok("S the PPS latch is read and a 100 ns fraction is flagged", W.x310_pps_latch(U(0.0)) == {"full": 1794837339, "frac_s": 0.0} and abs(W.x310_pps_latch(U(1e-7))["frac_s"] - 1e-7) < 1e-12
   and "error" in W.x310_pps_latch(object()))
ok("S slip verdict: external 0 -> False, external 100 ns -> True, just under a second -> True, INTERNAL -> None, no reading -> None",
   W.slip_verdict({"frac_s": 0.0}, "external") is False and W.slip_verdict({"frac_s": 1e-7}, "external") is True and W.slip_verdict({"frac_s": 1 - 1e-7}, "external") is True
   and W.slip_verdict({"frac_s": 3.1e-4}, "internal") is None and W.slip_verdict({"error": "x"}, "external") is None and W.slip_verdict({"frac_s": 1e-9}, "external") is False)
# T  --period-s: repetitions at least that far apart, target to target; without it they run back to back
ok("T next_start_wait arithmetic", W.next_start_wait(100.0, None, 120, 7) == 0 and W.next_start_wait(100.0, 90.0, 0, 7) == 0
   and abs(W.next_start_wait(100.0, 90.0, 120, 7) - 103.0) < 1e-9 and W.next_start_wait(400.0, 90.0, 120, 7) == 0)
err, out, c = run(["--rtl-serial", "TEST1", "--lead-s", "0.2", "--free-secs", "0.1", "--tunes", "5e6", "--reps", "3", "--period-s", "2", "--out", d + "/t"])
Ts = sorted(json.load(open(f))["T_unix"] for f in glob.glob(d + "/t/b*.json"))
ok("T a run with --period-s 2 spaces its repetitions by at least 2 s", err is None and len(Ts) == 3 and min(np.diff(Ts)) >= 2.0 and LOG[-1][0] == "unlock", f"targets {np.diff(Ts)} s apart")
# J
rng = np.random.default_rng(3); R, fc, n = 2.048e6, 10.3e6, 1 << 20; t = np.arange(n) / R
noise = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.05
carrier = 0.3 * np.exp(2j * np.pi * (10.0e6 - fc + 37.0) * t)
comb = sum(0.004 * np.exp(2j * np.pi * ((k * 32000.0) * (1 + 3.8e-6) - fc) * t + 1j * k) for k in range(293, 351, 2))      # each line 25 dB below the noise per sample, 35 dB above it in one FFT bin
nl, sc, npos = W.comb_indicator((noise + carrier + comb).astype(np.complex64), R, fc)
nl0, sc0, _ = W.comb_indicator((noise + carrier).astype(np.complex64), R, fc)
ok("J comb indicator fires on a comb and not on a carrier", nl >= 0.8 * npos and sc > 10 and nl0 <= 1 and abs(sc0) < 3, f"comb {nl}/{npos} {sc:+.1f} dB; no comb {nl0} lines {sc0:+.1f} dB")
# ---- the X310's two pure pieces, against a FAKE CLOCK (the lead's review, 2026-11-16: the fakes above have no clock)
class Clock:
    def __init__(self, t): self.t = t
    def now(self): return self.t
    def sleep(self, dt): self.t += max(dt, 1e-4)
class MD: pass
class FakeRx:
    """UHD's behaviour that matters: recv returns TIMEOUT if the stream has not started within its timeout."""
    def __init__(self, clk, start, rate, gap_at=None): self.clk, self.start, self.rate, self.sent, self.calls, self.gap_at = clk, start, rate, 0, [], gap_at
    def recv(self, view, md, timeout):
        self.calls.append((self.clk.t, timeout)); md.has_time_spec = False
        if self.clk.t + timeout < self.start: self.clk.t += timeout; md.error_code = "ErrorCode.timeout"; return 0
        self.clk.t = max(self.clk.t, self.start + self.sent / self.rate); k = view.shape[1]; view[0, :] = 0.25
        t = self.start + self.sent / self.rate + (3 / self.rate if (self.gap_at is not None and self.sent >= self.gap_at) else 0.0)
        md.error_code = "ErrorCode.none"; md.has_time_spec = True; md.time_spec = Spec(int(t // 1), t % 1.0); self.sent += k; self.clk.t += k / self.rate; return k
rate, n = 6.25e6, 750000
clk = Clock(1000.0); T = 1007.0; rx = FakeRx(clk, T - 60e-6, rate)
buf, st = W.x310_timed_capture(rx, MD(), rate, n, int(T) - 1, 1.0 - 60e-6, 1 << 18, now=clk.now, sleep=clk.sleep)
ok("K timed start 7 s ahead: clean, first recv not early", st["complete"] and abs(st["lost_samples_ts"]) < 0.5 and st["t0"][0] == int(T) - 1
   and abs(st["t0"][1] - (1.0 - 60e-6)) < 1 / rate and rx.calls[0][0] >= T - 0.6, f"first recv at T{rx.calls[0][0] - T:+.2f} s, t0 {st['t0']}")
clk = Clock(1000.0); rx = FakeRx(clk, T - 60e-6, rate); md = MD(); tmpbuf = np.zeros((1, 1000), np.complex64)
ok("K the fake does time out an early 3 s recv (so the test above can fail)", rx.recv(tmpbuf, md, 3.0) == 0 and "timeout" in md.error_code)
clk = Clock(1000.0); rx = FakeRx(clk, T - 60e-6, rate, gap_at=1 << 18)
buf, st = W.x310_timed_capture(rx, MD(), rate, n, int(T) - 1, 1.0 - 60e-6, 1 << 18, now=clk.now, sleep=clk.sleep)
ok("N a gapped capture is complete, flagged, and kept for saving", st["complete"] and abs(st["lost_samples_ts"]) >= 0.5, f"lost {st['lost_samples_ts']:.1f} samples by timestamp")
class FakeU:
    """A device whose PPS ticks with the fake clock; set_time_next_pps applies `skew` whole seconds of error."""
    def __init__(self, clk, skew=0, dead=False): self.clk, self.skew, self.dead, self.off = clk, skew, dead, -1000
    def get_time_last_pps(self): return Spec((1 if self.dead else int(self.clk.t // 1)) + self.off)
    def set_time_next_pps(self, spec): self.off = int(spec.full) - (int(self.clk.t // 1) + 1) + self.skew
clk = Clock(5000.3); sec = W.x310_set_time(FakeU(clk), Spec, now=clk.now, sleep=clk.sleep)
ok("L time set to the current second", sec == int(clk.t // 1), f"last_pps {sec}, host {clk.t:.2f}")
for skew in (1, -1):
    clk = Clock(5000.3)
    try: W.x310_set_time(FakeU(clk, skew=skew), Spec, now=clk.now, sleep=clk.sleep); bad = False
    except RuntimeError as e: bad = "not the current second" in str(e)
    ok(f"L time set {skew:+d} s wrong is REFUSED", bad)
clk = Clock(5000.3)
try: W.x310_set_time(FakeU(clk, dead=True), Spec, now=clk.now, sleep=clk.sleep); bad = False
except RuntimeError as e: bad = "no PPS edge" in str(e)
ok("L no PPS edge is REFUSED", bad)
# O  open_with_warmup: the RSPduo's first open after plug-in streams nothing (measured); one re-open, never more
seq = iter([False, True]); opened = []; closed = []
dev, n_op = W.open_with_warmup(lambda: opened.append(1) or len(opened), lambda dv: next(seq), lambda dv: closed.append(dv), sleep=lambda s_: None)
ok("O first probe empty -> re-opened once and used", n_op == 2 and dev == 2 and closed == [1])
opened.clear(); closed.clear()
dev, n_op = W.open_with_warmup(lambda: opened.append(1) or len(opened), lambda dv: True, lambda dv: closed.append(dv), sleep=lambda s_: None)
ok("O first probe clean -> no re-open", n_op == 1 and not closed)
opened.clear(); closed.clear()
try: W.open_with_warmup(lambda: opened.append(1) or len(opened), lambda dv: False, lambda dv: closed.append(dv), sleep=lambda s_: None); bad = False
except RuntimeError: bad = True
ok("O two empty probes -> refused, both closed, no third open", bad and len(opened) == 2 and closed == [1, 2])
# M
with contextlib.redirect_stderr(io.StringIO()):
    try: W.parse(base + ["--x310-clock", "external,internal"]); bad = False
    except SystemExit: bad = True
ok("M a clock list that does not end on external is refused at parse time", bad)
# U  the memory guard (2026-11-19: a 100 s RSPduo capture ran MadHat out of memory).  It must FIRE on that very case.
GB = 1e9
aU = W.parse(base + ["--receivers", "rsp", "--optional", "", "--free-secs", "100"])
try: W.mem_guard(aU, ["rsp"], available=6.7 * GB); bad = False; msg = ""
except SystemExit as e: bad = True; msg = str(e)
ok("U the 100 s RSPduo capture that ran MadHat out of memory is REFUSED, and the message names a length", bad and "REFUSED" in msg and "--free-secs must be under" in msg, msg[:90])
aU = W.parse(base + ["--receivers", "rsp", "--optional", "", "--free-secs", "60"])
try: W.mem_guard(aU, ["rsp"], available=6.7 * GB); bad = False
except SystemExit: bad = True
ok("U a 60 s RSPduo capture is refused too on that host (it took 4.1 GB of 6.7 and was luck)", bad)
aU = W.parse(base + ["--receivers", "rsp", "--optional", "", "--free-secs", "9"])
need, avail = W.mem_guard(aU, ["rsp"], available=6.7 * GB)
ok("U the standard 9 s capture passes and reports its need", 0.5 * GB < need < 1.0 * GB and avail == 6.7 * GB, f"need {need / GB:.2f} GB")
try: W.mem_guard(aU, ["rsp"], available=1.0 * GB); bad = False
except SystemExit: bad = True
ok("U the standard capture is refused on a host with 1 GB available", bad)
aU = W.parse(base + ["--receivers", "x310,rtl,rsp", "--optional", "", "--free-secs", "9"])
ok("U concurrent workers ADD", abs(W.mem_need_bytes(aU, ["x310", "rtl", "rsp"]) - sum(W.mem_need_bytes(aU, [r]) for r in ("x310", "rtl", "rsp"))) < 1 and W.mem_need_bytes(aU, ["rtl", "rsp"]) > W.mem_need_bytes(aU, ["rsp"]))
ok("U MemAvailable is read from this host", W.mem_available_bytes() > 1e8)
import shutil; shutil.rmtree(d)
print("WMCAP HARNESS: PASS")
