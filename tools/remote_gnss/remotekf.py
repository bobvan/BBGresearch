#!/usr/bin/env python3
"""remotekf.py PTPDEV SERIAL OBS_CSV TRUTH_CSV SECONDS -- steer a PHC by FREQUENCY ONLY from remote-GNSS observations, with a
two-state Kalman filter running HERE (Bob, 2026-12-11: the loop is on the steered clock; the other clock only supplies
observations).  Run only after the GNSS servo has been STOPPED.  Supersedes remotesteer.py (a PI that was too slow for
this crystal: 9.2 us rms on 12-10/11; replayed on that night's real rate this filter gives ~3 us at 10-min cadence).

OBS_CSV (appended by the pairing job on this host): "unix_time,est_ns,sigma_ns,signal[,...]"; est_ns estimates the SAME
quantity as TIM-TM2's phase_ns (same sign: positive means the PHC needs MORE frequency).
State: x = PHC phase error (ns), d = the PHC's natural rate (ppb = ns/s).  Plant: dx/dt = d - f, f = applied adjfine.
Each observation: predict to its time with the frequency actually applied, gate (|innovation| > GATE sigma of its predicted
variance is rejected and logged, never silently), update weighted by its sigma.  Control: f = d_hat + x_hat/TAU, re-evaluated
every 10 s from the PREDICTED state, so the loop keeps steering sensibly between observations and through gaps.
Never steps; never touches pins.  DRY=1: reads and computes, sets nothing, does not open the GNSS port.
TRUTH_CSV: every TIM-TM2 edge (measured, NOT applied): unix_read_time, tm2_phase_ns, accEst_ns, ok, adjfine_ppb, x_hat_ns,
d_hat_ppb.  Env: F0 (start rate, ppb), Q (rate random walk, ppb/sqrt(s), default 0.05), TAU (s, default 900), GATE (5)."""
import os, sys, time
sys.path.insert(0, "/home/bob/bbg/prod/tools")
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] != "--selftest":
    from tm2servo import Phc, open_raw, tm2_stream

class KF:
    def __init__(self, d0, q=0.1, tau=300.0, gate=5.0, p_x=100.0, p_d=2.0, fmax=200.0):
        # p_x, p_d: the prior at hand-over is the LOCK STATE (the clock was just within ~50 ns of GPS and its rate known to
        # ~2 ppb), not ignorance.  A wide prior let the first biased observation move the state by 3.3 us (12-11 morning).
        self.x, self.d, self.q, self.tau, self.gate, self.fmax = 0.0, d0, q, tau, gate, fmax
        self.P = [[p_x * p_x, 0.0], [0.0, p_d * p_d]]; self.f = d0; self.t = None; self.d0 = d0
        self.C = 0.0; self.hist = []      # C(t) = integral of (d_hat - f) dt: how far the clock is expected to have moved
    def predict(self, t):
        if self.t is None: self.t = t; return
        dt = t - self.t
        if dt <= 0: return
        self.x += (self.d - self.f) * dt; self.C += (self.d - self.f) * dt
        self.hist.append((t, self.C)); self.hist = self.hist[-400:]
        (a, b), (c, e) = self.P
        self.P = [[a + dt * (b + c) + dt * dt * e, b + dt * e], [c + dt * e, e + self.q * self.q * dt]]; self.t = t
    def update(self, t, z, sigma, sig=None):
        """Returns (accepted, innovation, innovation_sigma).  An observation describes the clock at its CAPTURE time t, and
        arrives ~2 min later; it is carried forward to now by the movement the filter expects over that interval,
        z + C(now) - C(t).  (Run 3, 12-11: using a 2-min-old observation as if current left the state 440 ns rms off with
        observations good to 90 ns.)  A rejected observation changes nothing."""
        self.predict(max(t, self.t or t))
        if self.hist and t < self.t:
            c_then = min(self.hist, key=lambda h: abs(h[0] - t))[1]; z = z + (self.C - c_then)
        s = (self.P[0][0] + sigma * sigma) ** 0.5; r = z - self.x
        if abs(r) > self.gate * s:
            # A gate must not lock the filter out: ONE wild observation is rejected, but a SECOND in a row that agrees with
            # the first (same sign, within 3 of its own sigma plus the drift allowed between them) means the STATE is wrong
            # (the crystal's rate jumped), so open the covariance and take it.  (Family: a veto must expire, 11-19.)
            prev = getattr(self, "_rej", None); self._rej = (z, sigma, sig)
            # ...and the second must come from a DIFFERENT signal (Survey, 12-11): one block that has gone two-state, like
            # dab-12A on 2026-12-11, agrees with itself every time and must never re-open the filter alone.
            same = prev is not None and sig is not None and prev[2] == sig
            if prev is None or same or (z > self.x) != (prev[0] > self.x) or abs(z - prev[0]) > 3 * (sigma + prev[1]) + 0.5 * abs(r):
                return False, r, s
            self.P[0][0] += r * r; self.P[1][1] += 10.0 ** 2; s = (self.P[0][0] + sigma * sigma) ** 0.5
        self._rej = None
        k0, k1 = self.P[0][0] / (s * s), self.P[1][0] / (s * s)
        self.x += k0 * r; self.d += k1 * r
        (a, b), (c, e) = self.P
        self.P = [[a - k0 * a, b - k0 * b], [c - k1 * a, e - k1 * b]]
        return True, r, s
    def control(self):
        f = self.d + self.x / self.tau
        self.f = max(self.d0 - self.fmax, min(self.d0 + self.fmax, f)); return self.f

def selftest():
    import random
    random.seed(3); ok = True
    for name, drift in (("constant rate, 5 ppb start error", lambda k: 30.0), ("rate ramps 6 ppb/h", lambda k: 30 + 6 * k / 360),
                        ("rate steps +8 ppb", lambda k: 30.0 if k < 400 else 38.0)):
        kf = KF(25.0, q=0.05, tau=900.0, p_x=2000.0, p_d=10.0); x = 0.0; t = 0.0; xs = []
        for k in range(1080):                                   # 3 h in 10 s steps, an observation every 300 s, 900 ns noise
            x += (drift(k) - kf.f) * 10; t += 10; kf.predict(t)
            if k % 30 == 29: kf.update(t, x + random.gauss(0, 900), 900)
            kf.control(); xs.append(x)
        rms = (sum(v * v for v in xs[360:]) / len(xs[360:])) ** 0.5
        good = rms < 2500; ok &= good; print(f"  {name}: rms after 1 h {rms:.0f} ns  {'PASS' if good else 'FAIL'}")
    kf = KF(30.0); kf.predict(0.0); kf.predict(600.0)
    acc, r, s = kf.update(600.0, 150_000.0, 900.0)                # a wild observation must be REJECTED and leave the state alone
    good = (not acc) and kf.x == 0.0; ok &= good; print(f"  outlier 150 us rejected: {'PASS' if good else 'FAIL'}")
    acc, r, s = kf.update(660.0, 151_000.0, 900.0)                # ...but a SECOND agreeing one means the state is wrong: taken
    good = acc and kf.x > 100_000; ok &= good; print(f"  second agreeing outlier re-opens the filter: {'PASS' if good else 'FAIL'}")
    kf = KF(30.0); kf.predict(0.0); kf.predict(600.0); kf.update(600.0, 150_000.0, 900.0, "dab-12A")
    acc, r, s = kf.update(660.0, 151_000.0, 900.0, "dab-12A")   # the SAME signal agreeing with itself: still rejected
    good = (not acc) and kf.x == 0.0; ok &= good; print(f"  same signal twice does not re-open: {'PASS' if good else 'FAIL'}")
    acc, r, s = kf.update(720.0, 150_500.0, 900.0, "dab-11B")   # a different signal agreeing: re-opens
    good = acc and kf.x > 100_000; ok &= good; print(f"  a different signal agreeing re-opens: {'PASS' if good else 'FAIL'}")
    kf = KF(30.0); kf.predict(0.0); kf.predict(600.0); kf.update(600.0, 150_000.0, 900.0)
    acc, r, s = kf.update(660.0, -90_000.0, 900.0)                # two wild ones that DISAGREE: both rejected
    good = (not acc) and kf.x == 0.0; ok &= good; print(f"  two disagreeing outliers both rejected: {'PASS' if good else 'FAIL'}")
    acc, r, s = kf.update(700.0, 1500.0, 900.0); good = acc and 0 < kf.x < 1500; ok &= good
    print(f"  honest 1.5 us observation accepted, x_hat {kf.x:.0f} ns: {'PASS' if good else 'FAIL'}")
    kf2 = KF(30.0); kf2.x = 5000.0; good = kf2.control() > 30.0; ok &= good     # SIGN: positive phase -> more frequency
    print(f"  sign (positive phase raises frequency): {'PASS' if good else 'FAIL'}")
    print("selftest OK" if ok else "selftest FAILED"); sys.exit(0 if ok else 1)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest": selftest()
    dev, ser, obs, truth, secs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5])
    DRY = os.environ.get("DRY") == "1"
    phc = Phc(dev); fd = None if DRY else open_raw(ser)
    f0 = float(os.environ["F0"]) if os.environ.get("F0") else phc.get_freq_ppb()
    par = {"Q": os.environ.get("Q", 0.1), "TAU": os.environ.get("TAU", 300), "GATE": os.environ.get("GATE", 5), "PX": 100, "PD": 2}
    try:   # /home/bob/holdtest/kf_params.txt ("Q=0.1 TAU=300 GATE=4") overrides the environment: retune between phases
        par.update(kv.split("=") for kv in open("/home/bob/holdtest/kf_params.txt").read().split() if "=" in kv)   # without editing a running script
    except OSError: pass
    kf = KF(f0, q=float(par["Q"]), tau=float(par["TAU"]), gate=float(par["GATE"]), p_x=float(par["PX"]), p_d=float(par["PD"]))
    setf = (lambda f: None) if DRY else phc.set_freq_ppb
    say = lambda m: print(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {m}", flush=True)
    setf(f0); kf.predict(time.time())
    say(f"{'DRY RUN, applies nothing: ' if DRY else ''}REMOTE KF START: rate {f0:+.3f} ppb, q {kf.q} tau {kf.tau} gate {kf.gate} prior {par['PX']} ns / {par['PD']} ppb, obs {obs}")
    seen = os.path.getsize(obs) if os.path.exists(obs) else 0     # only observations written AFTER start count
    t_end = time.time() + secs; n_acc = n_rej = 0
    with open(truth, "a") as tf:
        tf.write(f"# REMOTE KF START {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} rate {f0:+.3f} q {kf.q} tau {kf.tau}\n")
        while time.time() < t_end:
            if DRY: time.sleep(10)
            else:
                for ph, acc, ok, *_ in tm2_stream(fd, 10):
                    tf.write(f"{time.time():.3f},{ph},{acc},{int(ok)},{phc.get_freq_ppb():.3f},{kf.x:.0f},{kf.d:.3f}\n")
                tf.flush()
            if os.path.exists(obs) and os.path.getsize(obs) > seen:
                with open(obs) as cf:
                    cf.seek(seen); new = cf.read(); seen = cf.tell()
                for line in new.splitlines():
                    if not line or line.startswith("#"): continue
                    p = line.split(",")
                    try: t, z, sg = float(p[0]), float(p[1]), max(100.0, float(p[2])); sig = p[3] if len(p) > 3 else "?"
                    except (ValueError, IndexError): say(f"unparsed observation: {line[:80]!r}"); continue
                    if time.time() - t > 900: say(f"{sig}: observation {time.time()-t:.0f} s old: ignored"); continue
                    a, r, s = kf.update(t, z, sg, sig); n_acc += a; n_rej += (not a)
                    say(f"{sig}: obs {z:+.0f} +- {sg:.0f} ns, innovation {r:+.0f} ({r/s:+.1f} sigma): "
                        f"{'used' if a else 'REJECTED'}; x_hat {kf.x:+.0f} ns, rate {kf.d:+.3f} ppb")
            kf.predict(time.time()); f = kf.control(); setf(f)
    say(f"REMOTE KF END: {n_acc} observations used, {n_rej} rejected; last {'would-be ' if DRY else ''}adjfine {kf.f:+.3f} ppb")
