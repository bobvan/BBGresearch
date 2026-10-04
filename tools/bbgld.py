#!/usr/bin/env python3
"""bbgld -- BBG Local Daemon: the ONE stateful process on a BBG clock (Bob, 2026-10-04).

OWNS: the PHC and its pins (steering is OPT-IN with explicit gains and refuses if another steerer is running),
the KF (checkpointed to disk so the daemon can restart without losing it), the EXECUTIVE (a phase machine with a
reloadable policy), the arm-daemon socket (bbgad@<arm> processes connect, announce their version and arms, and stream
observations; arms are added to the KF at runtime and marked stale when their daemon goes quiet), the radios (worker
subprocesses -- NOT YET; this version lists the registry and marks every radio "unmanaged"), and the web UI.
Design: docs/design/bbgld-process-architecture.md, docs/design/bbgld-radios-and-captures.md.

The paragraphs below are the 2026-09 skeleton's and remain true of what they describe.

bbgld -- SKELETON NOTES (2026-09). The KF plus a monitoring UI.

WHAT THIS IS AND IS NOT. Bob's architecture has two cooperating systems inside bbgld with
a prioritised observation list between them: one that decides which observations would most
reduce the clock's uncertainty, one that maps them onto SDRs as those go idle. NEITHER IS
HERE. This is the state half -- a KF with its arms, and a way to look at it from a phone --
so the shape is visible before the scheduler is written. The slots are named and empty
rather than stubbed with plausible behaviour, because a stub that returns something is
harder to notice than one that returns nothing.

WHY THE STDLIB AND NO FRAMEWORK. A BBG clock is a Pi in a box doing real-time DSP and PHC
discipline, and every dependency is something that can fail in the field on a machine
nobody is sitting at. `http.server` + Server-Sent Events covers live monitoring with zero
installs and no build step. SSE rather than WebSocket because monitoring is one-way, SSE
reconnects by itself, and it works on mobile Safari without ceremony.

That is a defensible gen-1 answer, not a placeholder. What would push us off it: control
endpoints wanting real request validation, more than a handful of concurrent viewers, or
anything bidirectional. FastAPI + uvicorn is the natural next step when one of those
arrives -- async fits a daemon that is already doing I/O, SSE stays a one-liner, and the
schema comes free. It is not needed yet.

THE EXTINT ARM IS FED FROM REAL HARDWARE. It reads UBX-TIM-TM2 and folds it into the
filter. It does NOT steer anything -- no PHC writes, no radio locks taken. The SoOP arms
are declared and UNFED on purpose: watch their bias sd stay at the 1e8 prior while EXTINT's
phase sd collapses, which is the observability property the whole holdover argument rests
on, visible rather than asserted.
"""
import argparse, json, os, queue, socket, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bbgkf import BBGKalman, Arm, accest_to_sigma, prioritise, holdover_phase_sd

VERSION = "2026-10-04"
STATE = {"t": 0.0, "version": VERSION, "clock": {}, "arms": [], "notes": [], "source": "none",
         "holdover": {}, "queue": [], "observers": [], "radios": [], "accounting": {},
         "phase": {"name": "COLD", "since": 0.0, "reason": "startup"},
         "steer": {"enabled": False, "applied_ppb": None, "mode": "observe-only", "rivals": []},
         "checkpoint": {"path": None, "saved": None, "restored_age_s": None},
         # Liveness of the measurement half, separate from the HTTP half (2026-10-03: a dead tty spun one
         # thread five days behind a green pill; "health is recent log output, not systemctl").
         "loop": {"state": "starting", "serial": None, "extint_age_s": None, "restarts": 0,
                  "last_error": None, "updated": 0.0}}
STALE_S = 5.0          # EXTINT is 1 Hz; this many seconds without one is a fault, not a gap
ARM_STALE_S = 30.0     # a bbgad arm with no observation for this long is stale
HOLDOVER_AFTER_S = 10.0
RECOVER_CONSISTENT_N = 10
BY_ID = "/dev/serial/by-id/usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00"
LOCK = threading.RLock()
SUBS = []


def log(msg):
    """Timestamped, flushed: a loop that stops MUST leave a line (the 09-28 death left a 66-byte log)."""
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "  " + msg, flush=True)


def set_loop(**kw):
    with LOCK:
        STATE["loop"].update(kw); STATE["loop"]["updated"] = time.time()


def publish():
    with LOCK:
        blob = json.dumps(STATE)
    for q in list(SUBS):
        try:
            q.put_nowait(blob)
        except queue.Full:
            pass


# ---------------------------------------------------------------- the KF, growable and checkpointed
def grow_kf(kf, new_arm):
    """Return a new BBGKalman with `new_arm` appended, PRESERVING every existing state and covariance.
    BBGKalman lays indices out as [phase, freq, tx_1..tx_N, path_1..path_N], so appending a bias arm shifts
    every existing path index; the copy goes through the index maps, never by position."""
    if any(a.name == new_arm.name for a in kf.arms):
        return kf
    kf2 = BBGKalman(kf.arms + [new_arm])
    m = {0: 0, 1: 1}
    for a in kf.arms:
        if a.bias:
            m[kf.tx_index[a.name]] = kf2.tx_index[a.name]
            m[kf.path_index[a.name]] = kf2.path_index[a.name]
    for i, j in m.items():
        kf2.x[j] = kf.x[i]
        for i2, j2 in m.items():
            kf2.P[j][j2] = kf.P[i][i2]
    return kf2


class Checkpoint:
    """KF + servo + phase state on disk, written atomically, so bbgld restarts without losing what it learned.
    The PHC merely coasts on its last adj during the gap (measured 2026-10-03: ~330 ns over a 47 s hold)."""
    def __init__(self, path, every_s=5.0):
        self.path, self.every_s, self.last = path, every_s, 0.0

    def save(self, kf, extra, now=None, force=False):
        now = time.time() if now is None else now
        if not force and now - self.last < self.every_s:
            return False
        d = {"t": now, "version": VERSION,
             "arms": [{"name": a.name, "sigma_ns": a.sigma_ns, "bias": a.bias, "tx_q": a.tx_q} for a in kf.arms],
             "x": list(kf.x), "P": [list(r) for r in kf.P], **extra}
        tmp = self.path + ".tmp"
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(tmp, "w") as f:
            json.dump(d, f)
        os.replace(tmp, self.path)
        self.last = now
        with LOCK:
            STATE["checkpoint"]["saved"] = now
        return True

    def load(self):
        if not os.path.exists(self.path):
            return None
        with open(self.path) as f:
            d = json.load(f)
        arms = [Arm(a["name"], a["sigma_ns"], bias=a["bias"], tx_q_ns2_s=a["tx_q"]) for a in d["arms"]]
        kf = BBGKalman(arms)
        if len(d["x"]) != kf.n:
            raise ValueError(f"checkpoint has {len(d['x'])} states, arms imply {kf.n}")
        kf.x = list(d["x"]); kf.P = [list(r) for r in d["P"]]
        return kf, d


# ---------------------------------------------------------------- the executive: phase machine + policy
PHASES = ("COLD", "ACQUIRE", "STEADY", "HOLDOVER", "RECOVER")
DEFAULT_POLICY = {
    # explore (survey) weight vs exploit (KF pricing) weight, by phase -- Bob's budget, not a constant
    "survey_weight": {"COLD": 0.0, "ACQUIRE": 1.0, "STEADY": 0.2, "HOLDOVER": 0.0, "RECOVER": 0.1},
    "steer_in": ["ACQUIRE", "STEADY"],            # phases in which EXTINT drives the PHC
    "holdover_after_s": HOLDOVER_AFTER_S,
    "recover_consistent_n": RECOVER_CONSISTENT_N,
    "recover_gate_sigmas": 3.0,
    "acquire_done_bias_sd_ns": 50.0,              # a SoOP arm counts as warm below this
}


class Executive:
    """Which phase the host is in, and what that means for priorities and steering.  Pure decisions from a
    snapshot; policy is DATA (a JSON file re-read when its mtime changes), so Bob tunes it without touching the loop."""
    def __init__(self, policy_path=None, now=None):
        self.phase, self.since, self.reason = "COLD", (time.time() if now is None else now), "startup"
        self.policy_path, self._pol_mtime = policy_path, None
        self.policy = dict(DEFAULT_POLICY)
        self.consistent = 0
        self.reload_policy()

    def reload_policy(self):
        if not self.policy_path or not os.path.exists(self.policy_path):
            return False
        mt = os.path.getmtime(self.policy_path)
        if mt == self._pol_mtime:
            return False
        with open(self.policy_path) as f:
            p = json.load(f)
        self.policy = {**DEFAULT_POLICY, **p}; self._pol_mtime = mt
        log(f"executive: policy reloaded from {self.policy_path}: {sorted(p)}")
        return True

    def _go(self, phase, reason, now):
        if phase != self.phase:
            log(f"executive: {self.phase} -> {phase}: {reason}")
            self.phase, self.since, self.reason = phase, now, reason
            self.consistent = 0

    def step(self, now, extint_age_s, extint_innov=None, soop_bias_sds=()):
        """extint_age_s None = never seen.  extint_innov = (y, S) of the latest EXTINT update, if any."""
        p = self.policy
        have_extint = extint_age_s is not None and extint_age_s <= p["holdover_after_s"]
        if self.phase == "COLD":
            if have_extint:
                self._go("ACQUIRE", "first valid EXTINT", now)
        elif self.phase in ("ACQUIRE", "STEADY"):
            if not have_extint:
                self._go("HOLDOVER", f"EXTINT age {extint_age_s} s" if extint_age_s is not None else "EXTINT lost", now)
            elif self.phase == "ACQUIRE" and soop_bias_sds and min(soop_bias_sds) < p["acquire_done_bias_sd_ns"]:
                self._go("STEADY", "a SoOP arm is warm", now)
        elif self.phase == "HOLDOVER":
            if have_extint:
                self._go("RECOVER", "EXTINT returned; validating against the arms", now)
        elif self.phase == "RECOVER":
            if not have_extint:
                self._go("HOLDOVER", "EXTINT lost again", now)
            elif extint_innov is not None:
                y, S = extint_innov
                if abs(y) <= p["recover_gate_sigmas"] * max(S, 1e-9):
                    self.consistent += 1
                else:
                    self.consistent = 0
                if self.consistent >= p["recover_consistent_n"]:
                    self._go("STEADY", f"{self.consistent} consistent EXTINT samples", now)
        return self.phase

    def may_steer(self):
        return self.phase in self.policy["steer_in"]

    def survey_weight(self):
        return float(self.policy["survey_weight"].get(self.phase, 0.0))

    def snapshot(self):
        return {"name": self.phase, "since": self.since, "reason": self.reason,
                "survey_weight": self.survey_weight(), "steer_allowed": self.may_steer()}


# ---------------------------------------------------------------- steering (opt-in) and its guard
RIVAL_PATTERNS = ("ts2phc", "tm2servo.py", "phc2sys", "ptp4l", "servosup.sh")


def rival_steerers(ps_text, self_pid=None):
    """Lines of a `ps -eo pid,args` listing that name another PHC steerer.  Two servos on one PHC each apply their own
    correction and the loop looks wildly unstable (bbg-startup.py's own comment; observed with 4 processes on one clock)."""
    out = []
    for line in ps_text.splitlines():
        parts = line.split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        pid, args = int(parts[0]), parts[1]
        if self_pid is not None and pid == self_pid:
            continue
        if "bbgld" in args:
            continue
        if any(p in args for p in RIVAL_PATTERNS):
            out.append(line.strip())
    return out


class Steering:
    """EXTINT -> PI -> PHC frequency, frequency-only.  Gains are EXPLICIT (lesson 10a: never derived from a run length).
    HOLDOVER holds the servo's INTEGRAL, never its output (pi-squelch-holds-the-integral)."""
    def __init__(self, dev, kp, ki):
        from tm2servo import Phc, PIServo
        self.phc = Phc(dev)
        f0 = self.phc.get_freq_ppb()
        self.servo = PIServo(kp, ki, initial_freq=f0)
        self.applied = f0
        log(f"steering: {dev} kp={kp} ki={ki} starting from adjfine {f0:+.1f} ppb")

    def restore(self, freq, integral):
        self.servo.freq, self.servo.integral = freq, integral

    def on_extint(self, ph_ns, allowed):
        if allowed:
            self.applied = self.servo.update(float(ph_ns), 1.0)
        else:
            self.applied = self.servo.hold_freq()
        self.phc.set_freq_ppb(self.applied)
        return self.applied


# ---------------------------------------------------------------- arms registry (side information the KF does not hold)
ARMINFO = {}   # name -> {"kind","auth","bound_ns","observer","stale_s"}
LAST = {}      # name -> time of last observation
INNOV = {}     # name -> last innovation
KF = [None]    # the one KF, replaced when it grows
EXEC = [None]


def register_arm(name, sigma_ns, bias=True, kind="SoOP", auth="NONE", observer=None, tx_q=None):
    with LOCK:
        kf = KF[0]
        if not any(a.name == name for a in kf.arms):
            KF[0] = grow_kf(kf, Arm(name, sigma_ns, bias=bias, tx_q_ns2_s=tx_q))
            log(f"arm registered: {name} ({kind}, sigma {sigma_ns} ns, auth {auth}) from {observer}")
        ARMINFO[name] = {"kind": kind, "auth": auth, "observer": observer, "stale_s": ARM_STALE_S,
                         "sigma_ns": float(sigma_ns)}
        LAST.setdefault(name, None); INNOV.setdefault(name, None)


def observe(name, z_ns, sigma_ns=None, t=None):
    with LOCK:
        kf = KF[0]
        if not any(a.name == name for a in kf.arms):
            raise KeyError(f"unknown arm {name}")
        y, S = kf.update(name, z_ns, sigma_ns)
        LAST[name], INNOV[name] = (time.time() if t is None else t), y
        return y, S


# ---------------------------------------------------------------- bbgad ingress: the observer socket
class ObserverServer:
    """Unix-domain socket; one JSON object per line.  First message MUST be
      {"hello": {"observer": "<name>", "version": "<git sha or tag>", "arms": [{"name","sigma_ns","kind","auth","bias"}]}}
    then any number of {"obs": {"arm","z_ns","sigma_ns","t"}}.  Arms are registered (the KF grows) on hello; every
    version change is LOGGED (provenance); on disconnect the observer's arms are marked disconnected."""
    def __init__(self, path):
        self.path = path
        self.observers = {}    # name -> dict
        self._srv = None

    def start(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        try: os.unlink(self.path)
        except FileNotFoundError: pass
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.bind(self.path); s.listen(16); self._srv = s
        threading.Thread(target=self._accept, daemon=True).start()
        log(f"bbgad socket listening on {self.path}")

    def _accept(self):
        while True:
            try:
                c, _ = self._srv.accept()
            except OSError as e:
                log(f"bbgad socket accept fault: {e}"); time.sleep(1); continue
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _serve(self, c):
        name = None
        try:
            f = c.makefile("r", encoding="utf-8")
            for line in f:
                line = line.strip()
                if not line: continue
                try:
                    m = json.loads(line)
                except ValueError:
                    log(f"bbgad {name or '?'}: bad JSON ignored"); continue
                if "hello" in m:
                    h = m["hello"]; name = str(h.get("observer", "?")); ver = str(h.get("version", "?"))
                    prev = self.observers.get(name)
                    if prev and prev.get("version") != ver:
                        log(f"bbgad {name}: VERSION CHANGE {prev['version']} -> {ver}")
                    self.observers[name] = {"name": name, "version": ver, "connected": time.time(),
                                            "last_msg": time.time(), "arms": [a["name"] for a in h.get("arms", [])],
                                            "state": "connected", "n_obs": 0}
                    for a in h.get("arms", []):
                        register_arm(a["name"], a.get("sigma_ns", 100.0), bias=a.get("bias", True),
                                     kind=a.get("kind", "SoOP"), auth=a.get("auth", "NONE"), observer=name,
                                     tx_q=a.get("tx_q_ns2_s"))
                    log(f"bbgad {name} v{ver} connected with arms {self.observers[name]['arms']}")
                elif "obs" in m:
                    if name is None:
                        log("bbgad: observation before hello ignored"); continue
                    o = m["obs"]
                    try:
                        observe(o["arm"], float(o["z_ns"]), o.get("sigma_ns"), o.get("t"))
                        ob = self.observers[name]; ob["last_msg"] = time.time(); ob["n_obs"] += 1
                    except KeyError as e:
                        log(f"bbgad {name}: {e}")
                elif "bye" in m:
                    break
        except Exception as e:
            log(f"bbgad {name or '?'} connection fault: {type(e).__name__}: {e}")
        finally:
            try: c.close()
            except Exception: pass
            if name and name in self.observers:
                self.observers[name]["state"] = "disconnected"; self.observers[name]["disconnected"] = time.time()
                log(f"bbgad {name} disconnected; its arms are now stale by construction")

    def snapshot(self):
        now = time.time()
        return [{**o, "age_s": now - o["last_msg"]} for o in self.observers.values()]


# ---------------------------------------------------------------- radios: registry only, until the workers land
def load_radios(path=os.path.join(HERE, "radios.json")):
    try:
        with open(path) as f:
            d = json.load(f)
        devs = d.get("devices", d)
        out = []
        for k, v in (devs.items() if isinstance(devs, dict) else enumerate(devs)):
            out.append({"name": v.get("name", k) if isinstance(v, dict) else str(v), "state": "unmanaged",
                        "item": None, "tune": None, "gain": None, "last_capture_age_s": None,
                        "opens": 0, "wedges": 0, "note": "worker subprocesses not yet implemented"})
        return out
    except Exception as e:
        return [{"name": "(registry unreadable)", "state": "error", "note": str(e)}]


# ---------------------------------------------------------------- the observation list (Bob's boundary) and snapshot
CANDIDATES = [
    {"name": "ATSC ch26 pilot", "arm": "atsc-ch26", "sigma_ns": 1.0,
     "secs": 3.5, "n_updates": 4, "tune": "521.31 MHz", "source": "arm pricing"},
    {"name": "ATSC ch22 pilot", "arm": "atsc-ch22", "sigma_ns": 2.5,
     "secs": 3.5, "n_updates": 4, "tune": "obs 22", "source": "arm pricing"},
    {"name": "AM 720 carrier", "arm": "am-720", "sigma_ns": 60.0,
     "secs": 10.0, "n_updates": 10, "tune": "0.720 MHz", "source": "arm pricing"},
    {"name": "band survey 2-30 MHz", "arm": "-", "kind": "survey",
     "sigma_ns": 0.0, "secs": 120.0, "tune": "sweep", "source": "survey budget"},
]
HORIZON_S = 300.0


def build_queue(kf, ex):
    """The executive's merged list: KF pricing (exploit) plus survey items admitted by the phase's survey weight
    (explore).  Each item says WHY it is there -- Bob wants to see where radio time goes."""
    ranked = prioritise(kf, [c for c in CANDIDATES if c.get("kind") != "survey"], HORIZON_S)
    w = ex.survey_weight()
    for c in CANDIDATES:
        if c.get("kind") == "survey":
            ranked.append({"name": c["name"], "tune": c["tune"], "secs": c["secs"], "after_ns": None,
                           "gain_ns": None, "bits": None, "per_s": None, "source": c["source"],
                           "note": f"explore item: admitted by phase {ex.phase} survey weight {w:.2f}"
                                   + ("" if w > 0 else " -- NOT admitted in this phase")})
    for r in ranked:
        r.setdefault("source", "arm pricing")
    return ranked


def snapshot_all(kf, ex, obs_server, steering, hsd, rank, src):
    now = time.time()
    with LOCK:
        STATE["t"] = now
        STATE["source"] = src
        STATE["clock"] = {"phase_ns": kf.phase, "phase_sd": kf.phase_sd, "freq_ppb": kf.freq, "freq_sd": kf.freq_sd}
        arms = []
        for a in kf.arms:
            info = ARMINFO.get(a.name, {})
            last = LAST.get(a.name)
            age = None if last is None else now - last
            stale = (age is None) or (age > info.get("stale_s", ARM_STALE_S) if a.bias else age > STALE_S)
            arms.append({"name": a.name,
                         "kind": info.get("kind", "EXTINT (defines phase)" if not a.bias else "SoOP"),
                         "auth": info.get("auth", "n/a" if not a.bias else "NONE"),
                         "observer": info.get("observer"),
                         "sigma_ns": a.sigma_ns,
                         "bias_ns": None if not a.bias else kf.bias(a.name),
                         "bias_sd": None if not a.bias else kf.bias_sd(a.name),
                         "last_s": age, "innov_ns": INNOV.get(a.name), "stale": stale})
        STATE["arms"] = arms
        STATE["holdover"] = {"horizon_s": HORIZON_S, "phase_sd_ns": hsd}
        STATE["queue"] = rank
        STATE["phase"] = ex.snapshot()
        STATE["observers"] = obs_server.snapshot() if obs_server else []
        if steering is not None:
            STATE["steer"].update({"enabled": True, "applied_ppb": steering.applied,
                                   "mode": "steering" if ex.may_steer() else "holding integral"})
        STATE["notes"] = [
            "bbgld owns the PHC, the KF, the executive and (soon) the radios; bbgad@<arm> processes feed the arms",
            ("STEERING the PHC from EXTINT, frequency-only" if steering else "passive: no PHC writes") + "; no radio locks taken",
            "SoOP arms are DECLARED by their bbgad and fed by it -- a stale arm is a quiet daemon, shown red",
            f"queue ranks by holdover phase sd at {HORIZON_S:.0f} s per second of radio time; survey items by phase weight",
            "radio workers are not implemented: every radio reads 'unmanaged'; the placer and time accounting follow them",
        ]
    publish()


# ---------------------------------------------------------------- the measurement loop
def kf_loop(serial, fake, ex, obs_server, steering, ckpt):
    kf = KF[0]
    src = "simulated" if fake else f"UBX-TIM-TM2 {serial}"
    hsd = [float("nan")]; rank = [[]]; nxt = [0.0]

    def reprice():
        hsd[0] = holdover_phase_sd(KF[0], HORIZON_S)
        rank[0] = build_queue(KF[0], ex)

    def snapshot():
        if time.time() >= nxt[0]:
            reprice(); nxt[0] = time.time() + 5.0
        snapshot_all(KF[0], ex, obs_server, steering, hsd[0], rank[0], src)
        if ckpt:
            try:
                ckpt.save(KF[0], {"phase": ex.phase,
                                  "servo": None if steering is None else
                                  {"freq": steering.servo.freq, "integral": steering.servo.integral, "applied": steering.applied}})
            except Exception as e:
                log(f"checkpoint save fault: {type(e).__name__}: {e}")

    last = LAST; innov = INNOV
    threading.Thread(target=ticker, args=(last, ex, steering), daemon=True).start()
    if fake:
        import random
        rng = random.Random(1)
        tp = tf = 0.0
        set_loop(state="ok", serial="simulated", last_error=None)
        while True:
            tf += rng.gauss(0, 1.7); tp += tf
            y, S = observe("extint", tp + rng.gauss(0, 2.19), accest_to_sigma(30.0))
            ex.step(time.time(), 0.0, (y, S), [KF[0].bias_sd(a.name) for a in KF[0].arms if a.bias])
            snapshot(); time.sleep(1.0)
    else:
        from tm2servo import tm2_stream, open_raw
        run_hardware(serial, kf, last, innov, snapshot, open_raw, tm2_stream,
                     on_extint=lambda ph, acc, ok: _extint_sample(ph, acc, ok, ex, steering))


def _extint_sample(ph, acc, ok, ex, steering):
    """One TIM-TM2 edge: fold into the KF, step the executive, steer if allowed."""
    if not ok:
        return
    y, S = observe("extint", ph, accest_to_sigma(acc))
    phase = ex.step(time.time(), 0.0, (y, S), [KF[0].bias_sd(a.name) for a in KF[0].arms if a.bias])
    if steering is not None:
        steering.on_extint(ph, ex.may_steer())
    return phase


def run_hardware(serial, kf, last, innov, snapshot, open_raw, tm2_stream,
                 window_s=10.0, backoff_s=2.0, max_restarts=None, on_extint=None):
    """Feed the EXTINT arm from the receiver and SURVIVE the receiver going away.

    tm2_stream(fd, secs) is a generator that runs for `secs` and yields per TIM-TM2.  On a tty
    whose device node was removed, read() returns EOF instantly, so the generator spins for
    `secs` yielding NOTHING and raising NOTHING.  Hence: short windows, and a window with zero
    yields is treated as a fault -- close, log, back off, reopen (by-id path survives
    re-enumeration; /dev/ttyACMn does not).  Any exception is logged with its text, never
    swallowed, and the loop continues.  `max_restarts` exists for the selftest only."""
    restarts = 0; fd = None
    while True:
        try:
            fd = open_raw(serial)
            set_loop(state="ok", serial=str(serial), last_error=None)
            log(f"EXTINT source open: {serial}")
            while True:
                got = 0
                for ph, acc, ok, *_ in tm2_stream(fd, window_s):
                    got += 1
                    if on_extint is not None:
                        on_extint(ph, acc, ok)          # predict() is time-driven by the ticker, not per edge
                    else:
                        kf.predict(1.0)
                        if ok:
                            y, _ = kf.update("extint", ph, accest_to_sigma(acc))
                            last["extint"], innov["extint"] = time.time(), y
                    snapshot()
                if got == 0:
                    raise OSError(f"no TIM-TM2 in {window_s:g} s on {serial}: EOF spin or receiver gone")
        except Exception as e:
            restarts += 1
            set_loop(state="reopening", last_error=f"{type(e).__name__}: {e}", restarts=restarts)
            log(f"EXTINT loop fault #{restarts}: {type(e).__name__}: {e} -- reopening in {backoff_s:g} s")
            try:
                if fd is not None: os.close(fd)
            except Exception:
                pass
            fd = None
            publish()
            if max_restarts is not None and restarts >= max_restarts:
                return restarts
            time.sleep(backoff_s)


def tick_once(last, stale_s=STALE_S, now=None, ex=None, steering=None, dt=None):
    """One heartbeat: PREDICT the KF by elapsed time (time-driven, so holdover covariance grows with no events),
    advance STATE.t and the EXTINT age, step the executive, hold the servo integral if steering is not allowed.
    A stuck measurement thread therefore shows as a growing age and a red pill, never a frozen snapshot."""
    now = time.time() if now is None else now
    age = None if last.get("extint") is None else now - last["extint"]
    with LOCK:
        if KF[0] is not None and dt:
            KF[0].predict(dt)
        L = STATE["loop"]
        L["extint_age_s"] = age
        if L["state"] in ("ok", "stale"):
            L["state"] = "stale" if (age is None or age > stale_s) else "ok"
        STATE["t"] = now
    if ex is not None:
        ex.reload_policy()
        soop = [KF[0].bias_sd(a.name) for a in KF[0].arms if a.bias] if KF[0] else []
        ex.step(now, age, None, soop)
        if steering is not None and not ex.may_steer() and (age is None or age > stale_s):
            steering.on_extint(0.0, False)          # hold the integral; never freeze the output
    publish()
    return STATE["loop"]["state"]


def ticker(last, ex=None, steering=None):
    prev = time.time()
    while True:
        try:
            now = time.time(); tick_once(last, ex=ex, steering=steering, now=now, dt=now - prev); prev = now
        except Exception as e:          # the heartbeat must not die quietly either
            log(f"ticker fault: {type(e).__name__}: {e}")
        time.sleep(1.0)


PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>bbgld</title>
<style>
:root{--bg:#f7f7f5;--fg:#16181d;--mut:#6b7280;--line:#e2e2df;--card:#fff;--ok:#0a7c4a;--warn:#a85b00}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#111317;--fg:#e8e8e6;--mut:#8b929e;--line:#262a31;--card:#181b21;--ok:#3ddc97;--warn:#f0a44a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.5 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
h1{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:0 0 14px;font-weight:600}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.lab{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut)}
.val{font:600 24px/1.2 ui-monospace,SFMono-Regular,Menlo,monospace;margin-top:4px;
font-variant-numeric:tabular-nums}
.sd{font-size:12px;color:var(--mut);font-variant-numeric:tabular-nums}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:560px}
th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);
text-align:right;padding:6px 10px;border-bottom:1px solid var(--line);font-weight:600}
th:first-child,td:first-child{text-align:left}
td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;
font-variant-numeric:tabular-nums;font-family:ui-monospace,Menlo,monospace}
.nm{font-family:inherit;font-weight:600}.un{color:var(--mut)}
.pill{display:inline-block;font:600 10px/1 ui-sans-serif;letter-spacing:.05em;
padding:4px 7px;border-radius:99px;border:1px solid var(--line);color:var(--mut)}
.pill.live{color:var(--ok);border-color:var(--ok)}
.pill.dead{color:#fff;background:#c0392b;border-color:#c0392b}
ul{margin:14px 0 0;padding-left:18px;color:var(--mut);font-size:12px}
</style>
<h1>bbgld &middot; clock state <span id=st class="pill">connecting</span> <span id=ph class="pill"></span> <span id=stv class="pill"></span></h1>
<div class=grid id=clock></div>
<div class=wrap><table><thead><tr><th>arm</th><th>kind</th><th>auth</th><th>daemon</th><th>sigma ns</th>
<th>bias ns</th><th>bias sd</th><th>innov ns</th><th>last</th></tr></thead>
<tbody id=arms></tbody></table></div>
<h1 style="margin-top:22px">radios</h1>
<div class=wrap><table><thead><tr><th>radio</th><th>state</th><th>item</th><th>tune</th><th>gain</th><th>last capture</th><th>opens</th><th>wedges</th></tr></thead>
<tbody id=radios></tbody></table></div>
<h1 style="margin-top:22px">arm daemons (bbgad)</h1>
<div class=wrap><table><thead><tr><th>daemon</th><th>version</th><th>arms</th><th>obs</th><th>state</th><th>last msg</th></tr></thead>
<tbody id=obs></tbody></table></div>
<h1 style="margin-top:22px">observation queue <span class=pill id=hz></span></h1>
<div class=wrap><table><thead><tr><th>observation</th><th>source</th><th>tune</th><th>cost s</th>
<th>holdover after</th><th>gain ns</th><th>bits</th><th>ns per s</th></tr></thead>
<tbody id=queue></tbody></table></div>
<ul id=notes></ul>
<script>
const f=(v,d)=>v===null||v===undefined?'&mdash;':(+v).toFixed(d);
function card(l,v,s){return `<div class=card><div class=lab>${l}</div>
<div class=val>${v}</div><div class=sd>${s}</div></div>`}
function render(s){
 const c=s.clock;
 clock.innerHTML=card('phase',f(c.phase_ns,1)+' ns','&plusmn; '+f(c.phase_sd,2))
  +card('frequency',f(c.freq_ppb,2)+' ppb','&plusmn; '+f(c.freq_sd,2))
  +card('source',s.source,(s.loop&&s.loop.last_error)?('ERROR: '+s.loop.last_error):(s.loop&&s.loop.extint_age_s!=null?('EXTINT '+f(s.loop.extint_age_s,1)+' s ago'):'passive'));
 const L=s.loop||{}; const bad=L.state!=='ok';
 st.textContent=bad?(L.state+(L.extint_age_s!=null?' · EXTINT '+f(L.extint_age_s,0)+' s ago':'')):'live';
 st.className='pill '+(bad?'dead':'live');
 const P=s.phase||{}; ph.textContent='phase '+(P.name||'?'); ph.className='pill '+(P.name==='HOLDOVER'?'dead':'');
 const S=s.steer||{}; stv.textContent=S.enabled?('steer '+S.mode+' '+f(S.applied_ppb,1)+' ppb'):'observe-only'; stv.className='pill';
 arms.innerHTML=s.arms.map(a=>{
  const unfed=a.last_s===null;
  return `<tr class=${unfed?'un':''} style="${a.stale&&!unfed?'color:#c0392b':''}"><td class=nm>${a.name}</td><td>${a.kind}</td><td>${a.auth||''}</td><td>${a.observer||''}</td>
  <td>${f(a.sigma_ns,2)}</td><td>${f(a.bias_ns,2)}</td><td>${f(a.bias_sd,1)}</td>
  <td>${f(a.innov_ns,2)}</td><td>${unfed?'never':f(a.last_s,1)+' s'}</td></tr>`}).join('');
 radios.innerHTML=(s.radios||[]).map(r=>`<tr class=${r.state==='unmanaged'?'un':''}><td class=nm>${r.name}</td><td>${r.state}</td><td>${r.item||''}</td><td>${r.tune||''}</td><td>${r.gain==null?'':r.gain}</td><td>${r.last_capture_age_s==null?'':f(r.last_capture_age_s,0)+' s'}</td><td>${r.opens}</td><td>${r.wedges}</td></tr>`).join('');
 obs.innerHTML=(s.observers||[]).map(o=>`<tr class=${o.state!=='connected'?'un':''} style="${o.state!=='connected'?'color:#c0392b':''}"><td class=nm>${o.name}</td><td>${o.version}</td><td style="text-align:left">${(o.arms||[]).join(', ')}</td><td>${o.n_obs}</td><td>${o.state}</td><td>${f(o.age_s,0)} s</td></tr>`).join('');
 const h=s.holdover||{};
 hz.textContent = h.phase_sd_ns==null?'':`holdover ${(+h.phase_sd_ns).toFixed(2)} ns @ ${h.horizon_s}s`;
 queue.innerHTML=(s.queue||[]).map(q=>{
  const dead=!(q.per_s>0);
  return `<tr class=${dead?'un':''}><td class=nm>${q.name}</td><td style="text-align:left">${q.source||''}</td><td>${q.tune||''}</td>
  <td>${f(q.secs,1)}</td><td>${f(q.after_ns,2)}</td><td>${f(q.gain_ns,2)}</td>
  <td>${f(q.bits,2)}</td><td><b>${f(q.per_s,3)}</b></td></tr>`
  +(q.note?`<tr class=un><td colspan=8 style="font-family:inherit;text-align:left">&nbsp;&nbsp;${q.note}</td></tr>`:'')}).join('');
 notes.innerHTML=s.notes.map(n=>`<li>${n}</li>`).join('');
}
const es=new EventSource('/api/stream');
es.onopen=()=>{st.textContent='connected';st.className='pill'};  // render() decides live/dead from s.loop
es.onerror=()=>{st.textContent='reconnecting';st.className='pill'};
es.onmessage=e=>render(JSON.parse(e.data));
</script>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _hdr(self, ctype, extra=()):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()

    def do_GET(self):
        if self.path == "/":
            self._hdr("text/html; charset=utf-8")
            self.wfile.write(PAGE.encode())
        elif self.path == "/api/state":
            with LOCK:
                b = json.dumps(STATE).encode()
            self._hdr("application/json"); self.wfile.write(b)
        elif self.path == "/api/stream":
            q = queue.Queue(maxsize=4); SUBS.append(q)
            self._hdr("text/event-stream",
                      [("Cache-Control", "no-cache"), ("Connection", "keep-alive")])
            try:
                with LOCK:
                    self.wfile.write(b"data: " + json.dumps(STATE).encode() + b"\n\n")
                self.wfile.flush()
                while True:
                    self.wfile.write(b"data: " + q.get().encode() + b"\n\n")
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                if q in SUBS: SUBS.remove(q)
        else:
            self.send_response(404); self.end_headers()


def default_paths():
    base = "/run/bbgld" if os.access("/run", os.W_OK) else os.path.expanduser("~/.local/state/bbgld")
    var = "/var/lib/bbgld" if os.access("/var/lib", os.W_OK) else os.path.expanduser("~/.local/state/bbgld")
    return os.path.join(base, "bbgad.sock"), os.path.join(var, "kf-checkpoint.json")


def main():
    sock_default, ckpt_default = default_paths()
    ap = argparse.ArgumentParser(description="bbgld -- the BBG local daemon")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--serial", default=BY_ID, help="receiver tty; default is the by-id path, which survives re-enumeration")
    ap.add_argument("--fake", action="store_true", help="simulate the EXTINT arm")
    ap.add_argument("--sock", default=sock_default, help="bbgad ingress Unix socket")
    ap.add_argument("--checkpoint", default=ckpt_default, help="KF/servo/phase checkpoint file")
    ap.add_argument("--no-checkpoint", action="store_true")
    ap.add_argument("--policy", default=None, help="executive policy JSON (re-read when it changes)")
    ap.add_argument("--steer", action="store_true", help="DISCIPLINE the PHC from EXTINT (opt-in; refuses if another steerer runs)")
    ap.add_argument("--phc", default="/dev/ptp0")
    ap.add_argument("--kp", type=float, default=None); ap.add_argument("--ki", type=float, default=None)
    ap.add_argument("--selftest", action="store_true", help="prove the loop survives a dead receiver, and the rest")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    log(f"bbgld {VERSION} starting")
    # the EXTINT arm defines phase; SoOP arms arrive from bbgad daemons
    KF[0] = BBGKalman([Arm("extint", 2.19, bias=False)])
    ARMINFO["extint"] = {"kind": "EXTINT (defines phase)", "auth": "GNSS", "observer": "bbgld", "stale_s": STALE_S, "sigma_ns": 2.19}
    LAST["extint"] = None; INNOV["extint"] = None
    ex = Executive(a.policy); EXEC[0] = ex
    ckpt = None if a.no_checkpoint else Checkpoint(a.checkpoint)
    restored = None
    if ckpt:
        STATE["checkpoint"]["path"] = a.checkpoint
        try:
            r = ckpt.load()
            if r:
                kf, d = r; KF[0] = kf; restored = d
                for arm in kf.arms:
                    ARMINFO.setdefault(arm.name, {"kind": "SoOP" if arm.bias else "EXTINT (defines phase)", "auth": "NONE",
                                                  "observer": "(checkpoint)", "stale_s": ARM_STALE_S, "sigma_ns": arm.sigma_ns})
                    LAST.setdefault(arm.name, None); INNOV.setdefault(arm.name, None)
                age = time.time() - d["t"]; STATE["checkpoint"]["restored_age_s"] = age
                log(f"checkpoint restored: {len(kf.arms)} arms, age {age:.0f} s, phase was {d.get('phase')}")
        except Exception as e:
            log(f"checkpoint NOT restored ({type(e).__name__}: {e}); starting fresh")
    steering = None
    if a.steer:
        if a.kp is None or a.ki is None:
            sys.exit("--steer requires explicit --kp and --ki (gains are never derived or defaulted; lesson 10a)")
        ps = subprocess.run(["ps", "-eo", "pid,args"], capture_output=True, text=True).stdout
        rivals = rival_steerers(ps, os.getpid())
        STATE["steer"]["rivals"] = rivals
        if rivals:
            sys.exit("REFUSING to steer: another PHC steerer is running:\n  " + "\n  ".join(rivals))
        steering = Steering(a.phc, a.kp, a.ki)
        if restored and restored.get("servo"):
            s = restored["servo"]; steering.restore(s["freq"], s["integral"]); log(f"servo state restored: freq {s['freq']:+.1f} ppb")
    STATE["radios"] = load_radios()
    obs = ObserverServer(a.sock); obs.start()
    threading.Thread(target=kf_loop, args=(a.serial, a.fake, ex, obs, steering, ckpt), daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), H)
    log(f"bbgld monitoring on http://0.0.0.0:{a.port}/   ({'STEERING' if steering else 'observe-only'}; bbgad socket {a.sock})")
    srv.serve_forever()


def _selftest_loop():
    """Three constructed faults, each of which the 2026-09-28 code would have passed silently."""
    import io, contextlib
    kf = BBGKalman([Arm("extint", 2.19, bias=False)]); last = {"extint": None}; innov = {"extint": None}
    snaps = []
    def snapshot(): snaps.append(time.time())
    # A. EOF spin: the stream yields twice, then every window yields nothing.
    calls = [0]
    def stream_eof(fd, secs):
        calls[0] += 1
        if calls[0] == 1:
            yield (12, 15, True); yield (-7, 15, True)
        time.sleep(min(secs, 0.05))      # a dead fd "runs" the window and yields nothing
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        n = run_hardware("/dev/fake0", kf, last, innov, snapshot, lambda s: 3, stream_eof,
                         window_s=0.1, backoff_s=0.01, max_restarts=2)
    assert n == 2 and STATE["loop"]["state"] == "reopening", (n, STATE["loop"])
    assert "no TIM-TM2" in STATE["loop"]["last_error"] and "no TIM-TM2" in out.getvalue(), out.getvalue()
    assert len(snaps) == 2, len(snaps)
    print("  A. dead-fd EOF spin -> fault logged, reopen attempted, state 'reopening'   PASS")
    # B. open fails (receiver unplugged, node gone): loop logs, backs off, keeps going.
    def open_missing(s): raise FileNotFoundError(2, "No such file or directory", s)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        n = run_hardware(BY_ID, kf, last, innov, snapshot, open_missing, stream_eof,
                         window_s=0.1, backoff_s=0.01, max_restarts=3)
    assert n == 3 and "FileNotFoundError" in STATE["loop"]["last_error"] and out.getvalue().count("fault #") == 3
    print("  B. receiver node missing -> 3 logged faults, loop still alive               PASS")
    # C. heartbeat: an EXTINT 10 s old turns the state 'stale' and exposes the age.
    set_loop(state="ok"); last["extint"] = time.time() - 10.0
    st = tick_once(last, stale_s=STALE_S)
    assert st == "stale" and 9.9 < STATE["loop"]["extint_age_s"] < 11, STATE["loop"]
    last["extint"] = time.time(); assert tick_once(last) == "ok"
    print("  C. heartbeat: 10 s without EXTINT -> 'stale' with age; fresh -> 'ok'        PASS")





def _selftest_daemon():
    import tempfile, io, contextlib
    # D. KF growth preserves every state and covariance; checkpoint round-trips.
    kf = BBGKalman([Arm("extint", 2.19, bias=False), Arm("a1", 10.0)])
    kf.predict(1.0); kf.update("extint", 12.0); kf.update("a1", 300.0)
    x0, P0 = list(kf.x), [list(r) for r in kf.P]
    kf2 = grow_kf(kf, Arm("a2", 20.0))
    assert kf2.n == kf.n + 2 and kf2.x[0] == x0[0] and kf2.x[1] == x0[1]
    assert abs(kf2.bias("a1") - kf.bias("a1")) < 1e-12 and abs(kf2.bias_sd("a1") - kf.bias_sd("a1")) < 1e-9
    assert kf2.P[0][kf2.tx_index["a1"]] == P0[0][kf.tx_index["a1"]]
    assert kf2.bias_sd("a2") > 1e3                     # the new arm starts at its honest prior
    d = tempfile.mkdtemp(); ck = Checkpoint(os.path.join(d, "kf.json"))
    assert ck.save(kf2, {"phase": "STEADY", "servo": {"freq": 26400.0, "integral": 2.64e7, "applied": 26400.0}}, force=True)
    kf3, meta = ck.load()
    assert [a.name for a in kf3.arms] == ["extint", "a1", "a2"] and kf3.x == kf2.x and kf3.P == kf2.P and meta["phase"] == "STEADY"
    print("  D. KF grows with x/P preserved; checkpoint round-trips arms, x, P, phase, servo       PASS")
    # E. bbgad socket end to end: hello registers arms, obs updates, disconnect marks stale, version change logged.
    KF[0] = BBGKalman([Arm("extint", 2.19, bias=False)]); ARMINFO.clear(); LAST.clear(); INNOV.clear()
    sock = os.path.join(d, "bbgad.sock"); srv = ObserverServer(sock)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        srv.start()
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock)
        c.sendall((json.dumps({"hello": {"observer": "nts-peers", "version": "v1",
                   "arms": [{"name": "nts:cloudflare", "sigma_ns": 2e6, "kind": "NTS", "auth": "NTS"}]}}) + "\n").encode())
        time.sleep(0.3)
        assert any(a.name == "nts:cloudflare" for a in KF[0].arms), [a.name for a in KF[0].arms]
        assert ARMINFO["nts:cloudflare"]["auth"] == "NTS"
        sd0 = KF[0].bias_sd("nts:cloudflare")
        c.sendall((json.dumps({"obs": {"arm": "nts:cloudflare", "z_ns": 1.5e6, "sigma_ns": 2e6}}) + "\n").encode())
        time.sleep(0.3)
        assert KF[0].bias_sd("nts:cloudflare") < sd0 and srv.observers["nts-peers"]["n_obs"] == 1
        c.close(); time.sleep(0.3)
        assert srv.observers["nts-peers"]["state"] == "disconnected"
        c2 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c2.connect(sock)
        c2.sendall((json.dumps({"hello": {"observer": "nts-peers", "version": "v2", "arms": []}}) + "\n").encode())
        time.sleep(0.3); c2.close()
    assert "VERSION CHANGE v1 -> v2" in out.getvalue(), out.getvalue()
    print("  E. bbgad socket: hello grows the KF, obs updates it, disconnect = stale, version change logged   PASS")
    # F. executive: COLD -> ACQUIRE on EXTINT, -> HOLDOVER on loss, -> RECOVER on return, -> STEADY after N consistent.
    ex = Executive(now=0.0)
    assert ex.step(1.0, None) == "COLD"
    assert ex.step(2.0, 0.5) == "ACQUIRE"
    assert ex.step(3.0, 0.5, None, [1e4]) == "ACQUIRE" and ex.step(4.0, 0.5, None, [10.0]) == "STEADY"
    assert ex.step(100.0, 30.0) == "HOLDOVER" and not ex.may_steer() and ex.survey_weight() == 0.0
    assert ex.step(200.0, 0.5) == "RECOVER"
    for i in range(9): assert ex.step(201.0 + i, 0.5, (1.0, 2.0)) == "RECOVER"
    assert ex.step(211.0, 0.5, (1.0, 2.0)) == "STEADY"
    ex.step(300.0, 30.0); ex.step(400.0, 0.5)
    assert ex.step(401.0, 0.5, (50.0, 2.0)) == "RECOVER" and ex.consistent == 0   # a 25-sigma innovation resets the count
    print("  F. executive: COLD>ACQUIRE>STEADY>HOLDOVER>RECOVER>STEADY, inconsistent EXTINT resets the gate   PASS")
    # G. the steer guard FIRES on a constructed process list and passes on a clean one.
    ps = " PID ARGS\n 24694 /usr/sbin/ts2phc -f /etc/linuxptp/ts2phc.conf -s generic -c eth1\n 999 python3 bbgld.py --steer\n 12 bash\n"
    r = rival_steerers(ps, self_pid=999)
    assert len(r) == 1 and "ts2phc" in r[0], r
    assert rival_steerers(" PID ARGS\n 12 bash\n 999 python3 bbgld.py --steer\n", self_pid=999) == []
    print("  G. steer guard: ts2phc present -> REFUSED; clean host -> allowed                                PASS")
    # H. policy is data: a JSON file changes the survey weight on reload.
    pol = os.path.join(d, "policy.json"); json.dump({"survey_weight": {"STEADY": 0.75}}, open(pol, "w"))
    ex2 = Executive(pol, now=0.0); ex2.step(1.0, 0.5); ex2.step(2.0, 0.5, None, [1.0])
    assert ex2.phase == "STEADY" and ex2.survey_weight() == 0.75
    print("  H. executive policy loaded from JSON (survey weight 0.75 in STEADY)                              PASS")


def _selftest():
    _selftest_loop()
    _selftest_daemon()
    print("selftest OK -- loop survives a dead receiver; KF grows and checkpoints; bbgad socket; executive; steer guard")


if __name__ == "__main__":
    main()
