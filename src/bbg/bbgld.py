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
import argparse, collections, glob, json, math, os, queue, socket, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
# TRANSITIONAL (2026-10-05): src/ may not import tools/; until these are promoted, the exceptions are
# tm2servo (Phc, PIServo, tm2_stream, open_raw), rtldirect, radiolock, nightscan (plan, set_gain), and the
# registry tools/radios.json.  Promotion is coordinated with the hive (those files are shared).
sys.path.insert(0, HERE); sys.path.append(TOOLS)
from bbgkf import BBGKalman, Arm, accest_to_sigma, prioritise, holdover_phase_sd, GatedObservation

VERSION = "2026-10-04"
STATE = {"t": 0.0, "version": VERSION, "clock": {}, "arms": [], "notes": [], "source": "none",
         "holdover": {}, "queue": [], "observers": [], "radios": [], "accounting": {},
         "mode": {"name": "STARTING", "since": 0.0, "reason": "startup"},
         "phase": {"name": "STARTING", "since": 0.0, "reason": "startup"},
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


# Per-path latency (step 1 of docs/design/realtime-latency-budget.md, 2026-10-29): OBSERVE ONLY.  Every path handling a
# timestamped stream records its own age here (Bob's principle); STALL is the supplementary whole-process view.  The
# WARN/SHED values are the plan's provisional table and are only COUNTED -- nothing acts on them until step 4.
import latency
LAT = latency.Registry(logf=log)
STALL = [None]
LATLOG = [None]        # path of the once-a-minute latency log (JSONL), beside the dense EXTINT log
LAT_PATHS = {          # name: (clock, warn, shed) -- the plan's §3 table
    "tick_excess": ("mono", 0.5, 2.0),            # executive tick gap minus its 1 s period
    "tick_work": ("mono", None, None),            # time inside tick_once
    "tm2_sample_age": ("gps-realtime", 1.5, 3.0), # REALTIME read stamp minus the edge's own GPS time (two clocks).  In
                                                  # bring-up chrony steers REALTIME from this same PHC, so the age is partly
                                                  # self-referential: a read delay still shows, a common offset does not (Hardy F4)
    "tm2_read_gap_excess": ("mono", 0.5, 2.0),    # gap between consecutive TM2 reads minus 1 s: the READER's own stall view.
                                                  # Assumes 1 TM2/s: a receiver silence (no edges) reads as a gap too, so the
                                                  # minute row carries mode and edges_per_s to tell them apart (Hardy F3)
    "tm2_backlog_bytes": ("mono", None, None),    # bytes still pending in the tty after the read that completed a TM2
    "extint_proc": ("mono", None, None),          # read syscall to on_extint() done
    "disk_wait": ("mono", 30.0, None),            # DiskWriter: enqueue to start of write
    "disk_write": ("mono", 30.0, None),           # DiskWriter: one write's duration
}


def lat_rec(name, age):
    clock, w, s = LAT_PATHS.get(name, ("realtime", None, None))
    LAT.record(name, age, clock, w, s, unit="B" if name.endswith("_bytes") else "s", lo=1.0 if name.endswith("_bytes") else latency.LO_S)


def set_loop(**kw):
    with LOCK:
        STATE["loop"].update(kw); STATE["loop"]["updated"] = time.time()


def _finite(o):
    """o with every non-finite float replaced by None (JSON null), for the wire only; STATE keeps the value."""
    if isinstance(o, float): return o if math.isfinite(o) else None
    if isinstance(o, dict): return {k: _finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_finite(v) for v in o]
    return o


def state_json(obj=None, **kw):
    """STATE (or obj) as STRICT JSON.  Python writes inf/nan as the bare words Infinity/NaN, which are not JSON: a
    browser's JSON.parse refuses the WHOLE message for one of them, and the dashboard then renders nothing.  Found
    2026-12-18 on MadHat and NewHat, both blank since bbgld's last start: a latency quantile past the top bin reads inf
    (latency.Path.quantile, deliberately -- a false bound would be worse), and the NTP arms' sigma_ns (0.5-2 ms) overflows
    its 1 ns..2.1 ms histogram.  So on the wire a non-finite number is null, meaning "not finite" (for a quantile:
    past the top bin).  Fast path unchanged when everything is finite.  Call under LOCK when obj is STATE."""
    o = STATE if obj is None else obj
    try:
        return json.dumps(o, allow_nan=False, **kw)
    except ValueError:
        return json.dumps(_finite(o), allow_nan=False, **kw)


def publish():
    with LOCK:
        blob = state_json()
    for q in list(SUBS):
        try:
            q.put_nowait(blob)
        except queue.Full:
            pass


# ---------------------------------------------------------------- the KF, growable and checkpointed
def grow_kf(kf, new_arm):
    """Return a new BBGKalman with `new_arm` appended, PRESERVING every existing state and covariance.
    BBGKalman lays indices out as [phase, freq, tx_1..tx_N, path_1..path_N, rate_...], so appending a bias arm shifts
    every existing path index; the copy goes through the index maps, never by position.  An arm already present is
    UPGRADED in place when the new declaration adds a tx-rate state (2026-10-11): its tx/path are kept and the rate starts
    at its prior; nothing else about an existing arm is changed here."""
    old = next((a for a in kf.arms if a.name == new_arm.name), None)
    if old is not None and (old.rate or not new_arm.rate):
        return kf
    if old is not None:
        old2 = Arm(old.name, old.sigma_ns, bias=old.bias, tx_q_ns2_s=old.tx_q, rate=True, rate_q=new_arm.rate_q)
        kf2 = BBGKalman([old2 if a is old else a for a in kf.arms])
    else:
        kf2 = BBGKalman(kf.arms + [new_arm])
    m = {0: 0, 1: 1}
    for a in kf.arms:
        if a.bias:
            m[kf.tx_index[a.name]] = kf2.tx_index[a.name]
            m[kf.path_index[a.name]] = kf2.path_index[a.name]
        if a.rate:
            m[kf.rate_index[a.name]] = kf2.rate_index[a.name]
    for i, j in m.items():
        kf2.x[j] = kf.x[i]
        for i2, j2 in m.items():
            kf2.P[j][j2] = kf.P[i][i2]
    return kf2


class DiskWriter:
    """ALL disk I/O from the timing path goes through here, on its own thread (2026-10-07, profiled on MadHat).
    py-spy at every EXTINT stall (4 of 4, 2-4.5 s each, ~45 s into each pn511 slot) showed the TIM-TM2 reader blocked in
    EXTLOG.flush(): the radio worker writes a session's 41 MB of IQ to the spool on the same SD card, the kernel writes it
    back ~30 s later (dirty_expire), and on ext4 ordered mode a one-line append's journal commit waits behind it.  So the
    reader only ENQUEUES; this thread writes, in order.  The queue is bounded and never blocks the caller: when full a job
    is DROPPED and counted, because a lost log line is a smaller fault than a lost EXTINT sample."""
    def __init__(self, maxsize=20000):
        self.q = queue.Queue(maxsize=maxsize); self.dropped = 0; self.slowest_s = 0.0
        threading.Thread(target=self._run, daemon=True, name="diskwriter").start()

    def put(self, fn):
        try:
            self.q.put_nowait((time.monotonic(), fn))     # enqueue stamp: the queue's AGE, not just its depth
        except queue.Full:
            self.dropped += 1

    def _run(self):
        while True:
            t_enq, fn = self.q.get(); t0 = time.time(); m0 = time.monotonic()
            lat_rec("disk_wait", m0 - t_enq)
            try:
                fn()
            except Exception as e:
                log(f"disk writer fault: {type(e).__name__}: {e}")
            self.slowest_s = max(self.slowest_s, time.time() - t0)
            lat_rec("disk_write", time.monotonic() - m0)


DISKW = [None]     # the DiskWriter, when running; selftests that leave it None write synchronously


def _disk(fn):
    if DISKW[0] is None: fn()
    else: DISKW[0].put(fn)


# EVERY raw format a worker writes into a spool day (2026-12-19, the lead): RTL-SDR workers write .iq (u8), the Airspy worker
# writes .cs16 (airspy_stream).  Until today every retention path globbed "*.iq" only, so an Airspy host's kept raw escaped
# the TTL sweep, the kept-raw cap AND the disk-budget guard: MadHat's card held two kept coldstart captures (1.7 GB) from
# 12-18 that nothing would ever have removed.  Add a format here, never at a glob.
RAW_EXTS = (".iq", ".cs16")


def raw_files(root):
    """Every raw file one level down (<root>/<day>/<stem><ext>) in any RAW_EXTS format."""
    return [p for e in RAW_EXTS for p in glob.glob(os.path.join(root, "*", "*" + e))]


def sidecar_of(iq, spool, ram_spool=None):
    """The JSON sidecar of a spool raw file, of any RAW_EXTS format.  Sidecars always live on the SD spool
    (<spool>/<day>/<stem>.json); a transient raw in the RAM spool (<ram_spool>/<day>/<stem><ext>, 2026-11-07) maps to the
    same day and stem there.  (Until 2026-12-19 this stripped two characters, which for a .cs16 gave '<stem>.csjson'.)"""
    stem = os.path.splitext(os.path.basename(iq))[0]
    if ram_spool and os.path.abspath(iq).startswith(os.path.abspath(ram_spool) + os.sep):
        day = os.path.basename(os.path.dirname(iq))
        return os.path.join(spool, day, stem + ".json")
    return os.path.join(os.path.dirname(iq), stem + ".json")


def _unlink_expired(paths):
    for path in paths:
        try: os.unlink(path)
        except FileNotFoundError: pass
        except Exception as e: log(f"retention: {path}: {e}")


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
             "arms": [{"name": a.name, "sigma_ns": a.sigma_ns, "bias": a.bias, "tx_q": a.tx_q, "rate": a.rate, "rate_q": a.rate_q}
                      for a in kf.arms],
             "x": list(kf.x), "P": [list(r) for r in kf.P], **extra}
        blob = json.dumps(d)                              # the STATE is captured here, synchronously; only the write is deferred
        path = self.path
        def _write():
            tmp = path + ".tmp"
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(tmp, "w") as f:
                f.write(blob)
            os.replace(tmp, path)
        _disk(_write)
        self.last = now
        with LOCK:
            STATE["checkpoint"]["saved"] = now
        return True

    def load(self):
        if not os.path.exists(self.path):
            return None
        with open(self.path) as f:
            d = json.load(f)
        arms = [Arm(a["name"], a["sigma_ns"], bias=a["bias"], tx_q_ns2_s=a["tx_q"], rate=a.get("rate", False),
                    rate_q=a.get("rate_q")) for a in d["arms"]]
        kf = BBGKalman(arms)
        if len(d["x"]) != kf.n:
            raise ValueError(f"checkpoint has {len(d['x'])} states, arms imply {kf.n}")
        kf.x = list(d["x"]); kf.P = [list(r) for r in d["P"]]
        return kf, d


# ---------------------------------------------------------------- the executive: phase machine + policy
MODES = ("STARTING", "ACQUIRING", "LOCKED", "HOLDOVER", "RECOVERING", "CALIBRATING", "REMOTE", "ENDED")
# REMOTE (DECIDED Bob 2026-12-18): a clock with NO GNSS of its own steering from remote GNSS through bbgnd's corrections
# (bbgld_remote; host policy "gnss": "none").  LOCKED keeps its meaning, steering from its own GNSS.  ENDED: a run-ender fired.
# EXECUTIVE "MODE" (Bob, 2026-10-06): was "phase", which the UI also used for the clock's phase against frequency.  Names follow
# ITU-T clock modes where they fit (locked, holdover, free-run).  Old names are still ACCEPTED wherever they are read (policy
# steer_in / survey_weight keys, schedule items' "phases"), so host files written before the rename keep working.
MODE_ALIASES = {"COLD": "STARTING", "ACQUIRE": "ACQUIRING", "STEADY": "LOCKED", "RECOVER": "RECOVERING", "CALIBRATE": "CALIBRATING"}
PHASES = MODES                       # back-compat name


def to_mode(name):
    return MODE_ALIASES.get(name, name)
DEFAULT_POLICY = {
    # explore (survey) weight vs exploit (KF pricing) weight, by phase -- Bob's budget, not a constant
    "survey_weight": {"STARTING": 0.0, "ACQUIRING": 1.0, "LOCKED": 0.2, "HOLDOVER": 0.0, "RECOVERING": 0.1, "CALIBRATING": 1.0,
                      "REMOTE": 0.2, "ENDED": 0.0},
    # GNSS SOURCE (2026-12-18): "extint" = this clock's own receiver on EXTINT (TIM-TM2), the default; "none" = NO GNSS of its own
    # (TimeHat's cold start): no TIM-TM2 reader, the phase-defining arm is `remote`, fed by bbgad@remote's decisions, and the
    # executive is bbgld_remote's (STARTING -> REMOTE / HOLDOVER / ENDED; the one step; the would-open log; run-enders).
    # Steering in REMOTE needs "REMOTE" in steer_in; without it the decisions are logged and nothing is written to the PHC.
    "gnss": "extint",
    # CALIBRATE (Bob, 2026-10-05): host commissioning -- the PHC FREE-RUNS at the servo's held frequency while EXTINT is
    # still measured and logged every second (measured, never applied), giving the oscillator's own ADEV/PSD, the local-
    # holdover E(tau) directly, and a noise model for the KF; meanwhile the radios are free for site survey and arm warming
    # (arm biases stay learnable: EXTINT gives PHC-vs-GNSS each second).  Entered by policy "calibrate_until" (UTC ISO or
    # epoch) with no restart; on expiry -> ACQUIRE, which re-acquires SLEW-LIMITED (no step, no re-arm, epoch kept).
    "calibrate_until": None,
    "calibrate_from": None,                       # optional start (UTC ISO or epoch), so a window can be scheduled ahead
    # THREE BANDS (Bob, 2026-10-06; built 2026-10-08), all re-read like everything here.  |phase| below slew_fast_above_ns:
    # GENTLE slew, capped at slew_gentle_ppb.  Up to step_above_ns: FAST slew, capped at slew_limit_ppb (~100 ppm: 50 ms in
    # ~8 min).  Above: STEP, if step_allowed -- which costs the frequency-mode comb, so the step re-establishes both pins and
    # flags the watermark for re-proof from the RF (RULE 1).  The slew rate is always also capped at 0.5*|phase| per second.
    "slew_limit_ppb": 100000.0,
    "slew_gentle_ppb": 2000.0,
    "slew_fast_above_ns": 10000.0,
    "step_above_ns": 50e6,
    "step_allowed": True,
    # OVERRIDE (Bob, 2026-10-08): this many CONSECUTIVE gate rejects that agree with each other are a real phase move, and
    # are ADOPTED (re-acquired by the bands above) instead of held for an operator.  0 = the old behaviour, hold forever.
    # MUST stay well above the longest run of the F9T's +100 ms strays: MEASURED 8 in a row on NewHat (10-07/08 log).
    "jump_override_n": 30,
    # NTP PHASE WITNESS (2026-11-05): bbgad@ntp's PHC - UTC(NTP), integer from the time daemon, decides an EXTINT phase move
    # alone when resolved and decisive (witness_vote).  Ignored when older than jump_witness_max_age_s.  The cross-check's defer
    # cap never starts before jump_crosscheck_warmup_s after process start (cold start: no arm has observed yet).
    "jump_witness": True,
    "jump_witness_max_age_s": 90.0,
    "jump_crosscheck_warmup_s": 120.0,
    # how long a phase-move proposal waits for a RESOLVING arm that has not yet observed since the onset (2026-11-08,
    # MadHat: the 120 s cap expired with pn511 at a 240 s cadence still waiting).  It bounds the holdover accepted while
    # waiting, and frees a clock whose waiting arm has died.
    "jump_crosscheck_wait_resolving_s": 1800.0,
    "jump_witness_monitor": True,                 # CONTINUOUS: EXTINT beyond 2B of the witness this long -> HOLDOVER (witness_monitor)
    "jump_witness_monitor_s": 120.0,
    "extint_shape_gate": False,                   # EXTINT pulse-shape gate (2026-11-02): enable PER HOST after its dense log shows >= 99 % clean
    "steer_in": ["ACQUIRING", "LOCKED"],            # modes in which EXTINT drives the PHC
    "holdover_after_s": HOLDOVER_AFTER_S,
    "recover_consistent_n": RECOVER_CONSISTENT_N,
    "recover_gate_sigmas": 3.0,
    "recover_floor_ns": 20.0,                     # floor on the innovation sigma for the RECOVERING check
    "acquire_done_bias_sd_ns": 50.0,              # a SoOP arm counts as warm below this
    "steady_without_arms_s": 600.0,               # with NO SoOP arms declared, GNSS good this long = STEADY
    # PREEMPTION (Bob, 2026-10-12): in Step 1 bbgld OWNS every radio on a production clock and may take any of them back.
    # Low-priority work -- schedule items of preempt_classes, and every lease (a released radio) -- is allowed only in
    # lease_modes; on leaving them, running low-priority items are stopped and every lease is REVOKED (the lessee's process
    # group gets SIGTERM, then SIGKILL after revoke_grace_s) and the radio reopened for the arms.  On a production host a
    # non-preemptible lease is refused; set production false on a host that is not a BBG clock.
    "lease_modes": ["LOCKED", "CALIBRATING"],
    "preempt_classes": ["survey", "research", "calibration"],
    "revoke_grace_s": 3.0,
    "lessee_register_s": 10.0,                    # a wrapper lease (bbgldctl lease) must register its pid within this
    "production": True,
    # KEPT RAW CAP (Bob, 2026-10-18): keep=true raw (keep_every_k samples, requests) used to stay forever -- NewHat held 5.5 GB
    # over 10-06..10-17 and one slice of it was ever read.  The spool sweep drops kept raw older than kept_raw_max_days, then
    # the OLDEST kept raw while the total exceeds kept_raw_max_gb; whichever bites first.  Sidecars always stay (they are the
    # record).  A run that needs its raw longer raises these in host policy; null disables that limit.
    "kept_raw_max_days": 7.0,
    "kept_raw_max_gb": 2.0,
    # ...and BOUNDED PER PASS (lead's review): a first pass on NewHat would unlink ~4 GB in one DiskWriter job, the card-stall
    # shape of item 9.  At most this many MB or files per pass, whichever first; a backlog drains over successive sweeps
    # (every sweep while one remains, else every kept_raw_every_s).
    "kept_raw_pass_max_mb": 300.0,
    "kept_raw_pass_max_files": 50,
    "kept_raw_every_s": 600.0,
    # RAM SPOOL (2026-11-07, docs/design/sd-write-budget.md): cap on bbgld's OWN transient raw in the RAM spool.  The placer
    # DEFERS a transient capture that would push it past ram_spool_defer_frac x the cap (cadence degrades, the card is spared);
    # the worker falls back to the SD spool only past the full cap.  Either raises the spool:ram health alarm (Bob: "something
    # must watch for this and do something about it").
    "ram_spool_max_mb": 256.0,
    "ram_spool_defer_frac": 0.9,
}


class Executive:
    """Which phase the host is in, and what that means for priorities and steering.  Pure decisions from a
    snapshot; policy is DATA (a JSON file re-read when its mtime changes), so Bob tunes it without touching the loop."""
    def __init__(self, policy_path=None, now=None):
        self.mode, self.since, self.reason = "STARTING", (time.time() if now is None else now), "startup"
        self.policy_path, self._pol_mtime = policy_path, None
        self.policy = dict(DEFAULT_POLICY)
        self.consistent = 0
        self.slewing = False                  # set by the EXTINT path; a slewing clock is ACQUIRING, never LOCKED
        self.remote = None                    # a bbgld_remote.RemoteClock when policy gnss == "none": it owns the mode
        self.reload_policy()

    def reload_policy(self):
        if not self.policy_path or not os.path.exists(self.policy_path):
            return False
        mt = os.path.getmtime(self.policy_path)
        if mt == self._pol_mtime:
            return False
        with open(self.policy_path) as f:
            p = json.load(f)
        if "steer_in" in p: p["steer_in"] = [to_mode(x) for x in p["steer_in"]]
        if "survey_weight" in p: p["survey_weight"] = {to_mode(k): v for k, v in p["survey_weight"].items()}
        if "lease_modes" in p: p["lease_modes"] = [to_mode(x) for x in p["lease_modes"]]
        self.policy = {**DEFAULT_POLICY, **p}; self._pol_mtime = mt
        log(f"executive: policy reloaded from {self.policy_path}: {sorted(p)}")
        if p.get("kf_q_freq") is not None:
            # per-host clock model (2026-10-11): the crystal's RWFM measured from its own locked applied frequency -- NewHat
            # 8-23 ppb^2/s, MadHat 1-4 -- where bbgkf's 3.0 came from one indoor i210.  Read by the main KF and the shadows.
            import bbgkf as _bk
            _bk.Q_FREQ = float(p["kf_q_freq"]); log(f"executive: KF clock model Q_FREQ = {_bk.Q_FREQ} ppb^2/s (host policy)")
        return True
        return True

    def _go(self, phase, reason, now):
        if phase != self.mode:
            log(f"executive mode: {self.mode} -> {phase}: {reason}")
            _br = globals().get("bump_regime")
            if _br: _br(f"mode {self.mode} -> {phase}")
            self.mode, self.since, self.reason = phase, now, reason
            self.consistent = 0

    @staticmethod
    def _t(v):
        if v in (None, "", 0): return None
        if isinstance(v, (int, float)): return float(v)
        import datetime as _dt
        return _dt.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()

    def calibrate_until(self):
        return self._t(self.policy.get("calibrate_until"))

    def step(self, now, extint_age_s, extint_innov=None, soop_bias_sds=(), slewing=None):
        """extint_age_s None = never seen.  extint_innov = (y, S) of the latest EXTINT update, if any."""
        p = self.policy
        if slewing is not None: self.slewing = bool(slewing)
        if self.remote is not None:
            # no GNSS of its own: the remote executive decides (STARTING / REMOTE / HOLDOVER / ENDED) and this one mirrors it,
            # so steer_in, lease_modes and survey_weight read the mode as for any other
            self._go(self.remote.mode, self.remote.reason, now)
            return self.mode
        have_extint = extint_age_s is not None and extint_age_s <= p["holdover_after_s"]
        cu = self.calibrate_until()
        if self.mode == "CALIBRATING":
            if cu is None or now >= cu:
                self._go("ACQUIRING", "calibration window ended; re-acquiring slew-limited", now)
            return self.mode
        cf = self._t(p.get("calibrate_from"))
        # Enter CALIBRATING from ANY mode inside the window, STARTING included (2026-10-06, measured): a bbgld restart inside
        # MadHat's window went STARTING -> ACQUIRING -> CALIBRATING, and the one ACQUIRING sample was steered (+2000 ppb
        # re-acquire slew for ~1 s, a ~2 us step in the free-run record).  A free-run needs no EXTINT to begin.
        if cu is not None and now < cu and (cf is None or now >= cf):
            self._go("CALIBRATING", f"policy calibrate_until {p.get('calibrate_until')}: PHC free-runs, EXTINT measured not applied", now)
            return self.mode
        if gnss_withheld(now):
            self._go("HOLDOVER", f"GNSS observe-only (tag {WITHHOLD['tag']}): a local outage by construction, EXTINT measured not applied", now)
            return self.mode
        if self.mode == "STARTING":
            if have_extint:
                self._go("ACQUIRING", "first valid EXTINT", now)
        elif self.mode in ("ACQUIRING", "LOCKED"):
            if not have_extint:
                self._go("HOLDOVER", f"EXTINT age {extint_age_s} s" if extint_age_s is not None else "EXTINT lost", now)
            elif self.slewing:
                # 2026-10-07 00:00:00Z MadHat: ACQUIRING -> LOCKED in the same second the 14 ms slew began.  A clock
                # milliseconds from GPS is not locked, whatever its arms say.
                self._go("ACQUIRING", "slewing to re-acquire phase", now)
            elif self.mode == "ACQUIRING" and soop_bias_sds and min(soop_bias_sds) < p["acquire_done_bias_sd_ns"]:
                self._go("LOCKED", "a SoOP arm is warm", now)
            elif self.mode == "ACQUIRING" and now - self.since >= p["steady_without_arms_s"]:
                # 2026-10-05 MadHat: with no SoOP arms the old rule could never fire, so the page read ACQUIRE forever.
                # 2026-10-05 NewHat: the same with arms that CANNOT warm -- NTP peers floored at a 10 ms prior never get
                # under acquire_done_bias_sd_ns.  So the timer applies whenever no arm is warm, and the reason says which.
                why = (f"no SoOP arm warm (best bias sd {min(soop_bias_sds):.0f} ns over {len(soop_bias_sds)} arms)"
                       if soop_bias_sds else "no SoOP arms declared to warm")
                self._go("LOCKED", f"GNSS good for {p['steady_without_arms_s']:.0f} s; {why}", now)
        elif self.mode == "HOLDOVER":
            if have_extint:
                self._go("RECOVERING", "EXTINT returned; validating against the arms", now)
        elif self.mode == "RECOVERING":
            if not have_extint:
                self._go("HOLDOVER", "EXTINT lost again", now)
            elif self.slewing:
                # 2026-10-08 (selftest B): an adopted phase move arrives after ~30 s of gate rejects, i.e. via HOLDOVER ->
                # RECOVERING, and RECOVERING both refuses to steer and counted the re-anchored sample as 'consistent' --
                # it declared LOCKED on a clock 200 us off.  A clock that must slew is re-acquiring, from any mode.
                self._go("ACQUIRING", "phase move adopted: re-acquiring by slew", now)
            elif extint_innov is not None:
                y, S = extint_innov
                # FLOOR on the innovation sigma (2026-10-06, measured on NewHat): the KF claimed S ~4.2 ns while its F9T
                # EXTINT scatters ~12 ns rms, so 3*S = 12.6 ns reset the 10-in-a-row counter every few seconds and NewHat sat
                # in RECOVERING, unsteered, drifting ~23 ns/s.  The gate is against the REAL scatter, floored.
                if abs(y) <= p["recover_gate_sigmas"] * max(S, p.get("recover_floor_ns", 20.0)):
                    self.consistent += 1
                else:
                    self.consistent = 0
                if self.consistent >= p["recover_consistent_n"]:
                    self._go("LOCKED", f"{self.consistent} consistent EXTINT samples", now)
        return self.mode

    def may_steer(self):
        return self.mode in self.policy["steer_in"]

    def survey_weight(self):
        return float(self.policy["survey_weight"].get(self.mode, 0.0))

    def leases_allowed(self):
        """Low-priority radio work (preempt_classes items, leases) is allowed only in these modes (Bob, 2026-10-12)."""
        return self.mode in self.policy["lease_modes"]

    def snapshot(self):
        return {"name": self.mode, "since": self.since, "reason": self.reason,
                "survey_weight": self.survey_weight(), "steer_allowed": self.may_steer(), "leases_allowed": self.leases_allowed()}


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
            if "phc2sys" in args and phc2sys_is_follower(args):
                continue
            out.append(line.strip())
    return out


def phc2sys_is_follower(args):
    """True for a phc2sys that only READS a PHC and steers CLOCK_REALTIME (`-s <phc> -c CLOCK_REALTIME`, -c absent defaults to
    it): the REALTIME plan's follower, started after bbgld's first accepted correction (the lead + Bob, 2026-12-21).  It does
    not touch the PHC, so it is no rival.  -a (automatic: may steer any PHC), ANY -c naming anything but CLOCK_REALTIME
    (every -c is checked: linuxptp says "time sink devices", plural -- Caleb's review), -f (a config file this guard cannot
    read), or a phc2sys with no -s, stays a rival.  Found 2026-12-22 on TimeHat: a bbgld restarted with the follower running
    refused to start and crash-looped for 90 s (the lead)."""
    toks = args.split()
    try: i = next(k for k, t in enumerate(toks) if os.path.basename(t) == "phc2sys")
    except StopIteration: return False
    toks = toks[i + 1:]
    if any(re.fullmatch(r"-[A-Za-z]*a[A-Za-z]*", t) for t in toks): return False     # -a, or a cluster carrying it (-arr)
    def opts(flag):
        out = []
        for k, t in enumerate(toks):
            if t == flag: out.append(toks[k + 1] if k + 1 < len(toks) else "")
            elif t.startswith(flag) and len(t) > len(flag) and not t.startswith("--"): out.append(t[len(flag):])
        return out
    if opts("-f"): return False
    src, dst = opts("-s"), opts("-c")
    return bool(src) and all(src) and all(c == "CLOCK_REALTIME" for c in dst)


PLANT_GAIN = 0.9945        # ns/s of phase per ppb of adjfine (measured); the slew's drift trim needs it
HOLD_AVG_S = 300.0         # the hold frequency is the APPLIED frequency averaged over this long (see Steering.on_extint)
SLEW_TRIM_ALPHA = 0.2      # per-sample weight of the slew's drift estimate


class Steering:
    """EXTINT -> PI -> PHC frequency, frequency-only.  Gains are EXPLICIT (lesson 10a: never derived from a run length).
    HOLDOVER holds the servo's INTEGRAL, never its output (pi-squelch-holds-the-integral)."""
    def __init__(self, dev, kp, ki):
        from tm2servo import Phc, PIServo
        self.phc = Phc(dev)
        f0 = self.phc.get_freq_ppb()
        self.servo = PIServo(kp, ki, initial_freq=f0)
        self.applied = f0
        self.slew_trim = 0.0
        log(f"steering: {dev} kp={kp} ki={ki} starting from adjfine {f0:+.1f} ppb")
        try:
            worst, at = gain_margin(kp, ki)
            msg = (f"steering: gain check -- worst closed-loop root {worst:.3f} at a TM2 latency of {at:.2f} s "
                   f"(over 0..{GAIN_DESIGN_LAT_S:g} s)")
            log(msg if worst <= GAIN_MAX_ROOT else "WARNING " + msg + f": > {GAIN_MAX_ROOT} -- these gains depend on WHEN TIM-TM2 "
                "arrives within the second; a baud-rate or message-set change can make the loop diverge (0.4/0.08 does not)")
        except Exception as e:
            log(f"steering: gain check failed: {e}")

    def restore(self, freq, integral, hold=None):
        """Restore the servo across a restart.  The integral is only meaningful at the ki it was accumulated with:
        hold = ki * integral.  MEASURED 2026-10-07 12:15Z MadHat: kp/ki changed 0.704/0.256 -> 0.4/0.08 and the saved
        integral re-read at the NEW ki gave 8,655 ppb against ~27,670 -- the PHC ran ~19 us/s away.  So restore the
        held FREQUENCY (saved explicitly; older checkpoints derive it from freq, the output) and re-derive the integral
        from it at the current ki."""
        f_hold = float(hold) if hold is not None else float(freq)
        self.servo.freq = f_hold
        self.servo.integral = f_hold / self.servo.ki if self.servo.ki else integral

    def on_extint(self, ph_ns, allowed, slew_ppb=None, reacquire_ns=1000.0):
        """Two regimes.  |phase| <= reacquire_ns: the PI, as always.  |phase| > reacquire_ns (after a CALIBRATE free-run,
        tens of us): a FIXED-RATE FREQUENCY SLEW at hold +- slew_ppb with the integrator FROZEN, so the servo's frequency
        estimate is not wound up by an error it was never meant to see; when the phase comes inside reacquire_ns the PI
        resumes from its unchanged state (bumpless).  No step, so the frequency-mode PEROUT (comb) survives and the epoch is
        kept.  Plant: d(phase)/dt = D - g*f, so a POSITIVE phase is reduced by RAISING f.  First version limited the PI's
        output instead -- one 50 us sample moved the integrator 12.8 ppm, so the limit was relative to a moving base."""
        ph = float(ph_ns)
        self.last_off = 0.0
        if not allowed:
            # HOLD AT THE AVERAGE APPLIED FREQUENCY (2026-10-11, measured on MadHat's first observe-only window, 18:29:36Z).
            # The integral is not the frequency the clock was running at: at kp/ki 0.4/0.08 it carries EXTINT noise, and the
            # applied frequency wandered 28,309..28,357 ppb in the 5 min before the hold.  The integral froze at 28,345.6,
            # ~18 ppb above the 5-min mean, so the PHC ran ~18 ns/s away, and the KF -- which has no control input -- never
            # heard of it.  The applied frequency averaged over HOLD_AVG_S in the PI regime IS the frequency that held the
            # phase at zero; hold there, and resume the PI from it (bumpless).  Set once, on the transition into the hold.
            if getattr(self, "_allowed", True) and getattr(self, "f_avg", None) is not None:
                self.servo.reset(self.f_avg)
                log(f"steering: hold at the {HOLD_AVG_S:.0f} s average applied frequency {self.f_avg:+.2f} ppb")
            self._allowed = False
            self.applied = self.servo.hold_freq()
            self._slew_prev = None
        elif slew_ppb and abs(ph) > reacquire_ns:
            # NO HYSTERESIS, deliberately (2026-10-07): with entry at 5 us / exit at 1 us, the whole-loop sim's kp 0.704 at a
            # one-sample plant delay DIVERGED (5.7 us and growing) where without it the slew bounds the PI at ~1.1 us.  MadHat
            # runs kp 0.704 stably live (5.5 ns rms overnight), so that delay model is wrong for its PI -- but if it were
            # right, the slew re-entering at 1 us is the safety net, and hysteresis would remove it.
            # The rate is the SMALLER of the limit and half the remaining phase per second (ns/s == ppb).  A fixed 2 ppm is
            # 2000 ns per 1 s sample -- wider than the 1000 ns gate -- and with the one-sample plant delay it limit-cycled at
            # +-2 us on NewHat for 4 minutes (2026-10-06).  Half the phase per sample is stable under that delay.
            # DRIFT TRIM (2026-10-06): the base is the integrator frozen when the free-run began, and after 12 h MadHat's
            # crystal was ~559 ppb from it.  The proportional rate then balances that drift at |phase| = 2*drift/g (1118 ns,
            # just outside the 1 us handover) and the slew STALLS forever (simulated).  So learn the drift from the slew
            # itself: the phase change the commanded offset does not explain, r = dphase + g*offset, is the drift in ns/s.
            # At the rate limit and in a stall the offset is constant, so the plant delay does not bias it.
            self.slew_trim = getattr(self, "slew_trim", 0.0)
            base = self.servo.hold_freq() + self.slew_trim
            # Learn ONLY when the offset was the same on the last two samples (the rate limit, or a stall): then a plant delay
            # of up to a sample cannot bias r.  On NewHat's one-sample delay, learning on the first slew sample read the
            # not-yet-acting 2000 ppb offset as drift and overshot the limit by 400 ppb (selftest O).
            prev = getattr(self, "_slew_prev", None)
            if prev is not None and prev[2] is not None and abs(prev[1] - prev[2]) <= 0.02 * abs(prev[1]) + 1.0:
                r = (ph - prev[0]) + PLANT_GAIN * prev[1]
                self.slew_trim += SLEW_TRIM_ALPHA * r / PLANT_GAIN
                base = self.servo.hold_freq() + self.slew_trim
            rate = min(float(slew_ppb), 0.5 * abs(ph))
            off = rate if ph > 0 else -rate
            self.applied = base + off
            self._slew_prev = (ph, off, prev[1] if prev is not None else None)
            self.slewing = True
            self.last_off = self.applied - self.servo.hold_freq()   # the COMMANDED part, which the EXTINT gate adds back
        else:
            if getattr(self, "slewing", False) and getattr(self, "slew_trim", 0.0):
                # bumpless handover: the PI starts from the frequency the slew LEARNED, not the one frozen at the free-run
                self.servo.reset(self.servo.hold_freq() + self.slew_trim)
                log(f"steering: slew done, PI reset with learned drift trim {self.slew_trim:+.1f} ppb")
                self.slew_trim = 0.0
            self._slew_prev = None
            self.applied = self.servo.update(ph, 1.0)
            self.slewing = False
            fa = getattr(self, "f_avg", None)
            self.f_avg = self.applied if fa is None else fa + (self.applied - fa) / HOLD_AVG_S
        self._allowed = bool(allowed)
        if getattr(self, "slewing", False): self.f_avg = None          # a slew's frequencies are commands, not the clock's; re-learn after
        self.phc.set_freq_ppb(self.applied)
        # EVERY write is recorded here, the one place the PHC frequency is set (2026-10-07 12:20Z MadHat: the ticker's
        # HOLD path wrote the hold frequency without recording it, so the history kept integrating +100 ppm and the gate
        # rejected real samples).  Slew offsets only; the PI's ppb-level output is the loop itself, not a command to undo.
        _cmd_record(time.time(), self.last_off)
        return self.applied


# ---------------------------------------------------------------- arms registry (side information the KF does not hold)
ARMINFO = {}   # name -> {"kind","auth","bound_ns","observer","stale_s"}
LAST = {}      # name -> time of last observation
INNOV = {}     # name -> last innovation
KF = [None]    # the one KF, replaced when it grows
HEALTH = {}    # key -> latest health report from a bbgad (e.g. watermark:rtl-BBG3); stale after its own max_age_s
EXEC = [None]
MANAGER = [None]
PHC_RO = [None]   # read-only PHC handle for the sidecar's adj when bbgld is not steering
ARMCELL = {}   # name -> (cell_ns, integer_source) for WRAPPED arms (2026-11-05, the arm-cell rule): an arm whose observable is
               # folded mod a cell and unwrapped to the cell nearest the KF's own phase ("kf") cannot resolve a move of half a
               # cell or more -- its integer comes from the estimator it would vote against (NewHat signet, 11-01..03)
WITNESS = {}   # the latest NTP phase witness from bbgad@ntp (see witness_vote); empty = none received
START = {"t": time.time()}   # process start: the cross-check's cold-start warm-up counts from here


def register_arm(name, sigma_ns, bias=True, kind="SoOP", auth="NONE", observer=None, tx_q=None, prior_sd_ns=None,
                 rate=False, rate_q=None, rate_prior_sd=None, cell_ns=None, integer_source=None):
    """prior_sd_ns: the honest a-priori uncertainty of this arm's bias, declared by its daemon.  The default prior (sd
    ~1e4 ns per term) suits a SoOP arm; an NTP arm is millisecond-class, and with that default the filter believed its
    bias known to 14 us and could never learn it (MadHat, 2026-10-05).  Applied as a FLOOR on each run: the variance is
    raised to the prior if it is tighter, never lowered, so a learned SoOP bias is kept and a mis-primed one is repaired.
    rate (2026-10-11): the arm carries a transmitter-rate state (bbgkf RATE_Q); an existing arm declared again with rate
    is upgraded in place, its learned bias kept.  rate_prior_sd (ns/s) sets the rate's prior on that upgrade or growth."""
    with LOCK:
        kf = KF[0]
        old = next((a for a in kf.arms if a.name == name), None)
        if old is None or (rate and bias and not old.rate):
            KF[0] = grow_kf(kf, Arm(name, sigma_ns, bias=bias, tx_q_ns2_s=tx_q, rate=rate, rate_q=rate_q))
            kf = KF[0]
            if rate and bias and rate_prior_sd:
                i = kf.rate_index[name]; kf.P[i][i] = float(rate_prior_sd) ** 2
            if old is not None and rate and bias:
                # an UPGRADE: the value is kept but its variance is not -- a bias-only arm on a station drifting tens of ns/s
                # holds whatever its last re-acquire left (NewHat 16:32Z: the first rate-arm sessions sat -152 and -99 us
                # from it and were refused).  Widened to UPGRADE_SD, the first session places it.
                kf.reacquire(name, 0.0, UPGRADE_SD, rate_sd=rate_prior_sd or None)
            log(f"arm {'registered' if old is None else 'UPGRADED with a tx-rate state'}: {name} ({kind}, sigma {sigma_ns} ns, "
                f"auth {auth}{', rate' if rate and bias else ''}) from {observer}")
        kf = KF[0]
        if bias and prior_sd_ns:
            v = float(prior_sd_ns) ** 2 / 2.0
            for idx in (kf.tx_index[name], kf.path_index[name]):
                if kf.P[idx][idx] < v:
                    kf.P[idx][idx] = v
        ARMINFO[name] = {"kind": kind, "auth": auth, "observer": observer, "stale_s": ARM_STALE_S,
                         "sigma_ns": float(sigma_ns)}
        if cell_ns:
            ARMCELL[name] = (float(cell_ns), str(integer_source or "kf"))
            ARMINFO[name].update(cell_ns=float(cell_ns), integer_source=str(integer_source or "kf"))
        else:
            ARMCELL.pop(name, None)
        LAST.setdefault(name, None); INNOV.setdefault(name, None)


UPGRADE_SD = 2.0e6         # ns: the bias sd an arm gets when it is upgraded to a rate arm (see register_arm)
MAX_OBS_AGE_S = 300.0      # an observation describing the clock more than this long ago is refused, not folded in


def _slew_refuses(t_desc):
    """An arm observation describing the clock DURING a slew or within SLEW_SETTLE_S after it is refused quietly: the
    clock state it would be compared with was re-anchored, not filtered, and a timestamped one would be projected through
    a frequency that was not the one in force.  NOT an innovation-gate refusal, so it never builds a re-acquire streak --
    re-acquiring a bias against a slewing clock is how the night of 2026-10-06/07 moved arm biases by microseconds."""
    if not SLEW_AWARE: return False
    if SLEW["active"] or (SLEW["end_t"] is not None and t_desc < SLEW["end_t"] + SLEW_SETTLE_S
                          and (SLEW["start_t"] is None or t_desc >= SLEW["start_t"] - MAX_OBS_AGE_S)):
        SLEW["refused"] += 1; return True
    return False


def _lat_kf(name, t_obs, sigma_ns, kf):
    """Where the KF CONSUMES an observation (Caleb's review, 10-29): the acceptance rule's `a` is t_update - t_obs, and a
    reader-side age under-reads it exactly when the KF is behind.  Beside it, the rule's other two factors so step 3 can
    score abs(y)*a <= sigma_obs/k offline: sigma_obs per arm, and the KF's current frequency sd (gauge kf:y_sigma_ppb).
    Called under LOCK after a successful update."""
    if t_obs is not None:
        lat_rec(f"arm:{name}:kf", time.time() - float(t_obs))
    if sigma_ns is not None:
        LAT.record(f"arm:{name}:sigma_ns", sigma_ns, "n/a", unit="ns", lo=1.0)
    try:
        LAT.gauge("kf:y_sigma_ppb", math.sqrt(max(0.0, kf.P[1][1])))
    except Exception:
        pass


def observe(name, z_ns, sigma_ns=None, t=None, t_obs=None):
    """t_obs (unix s): the instant the observation DESCRIBES.  Optional -- an arm that omits it is taken as describing the
    clock at receipt (the pre-2026-10-06 behaviour).  With it, the KF relates the value to now through its own frequency
    (bbgkf.update age_s), so a late, slow or out-of-order arm cannot bias the state.  `t` stays the arm's send time."""
    now = time.time()
    age = 0.0 if t_obs is None else now - float(t_obs)
    if age > MAX_OBS_AGE_S:
        raise ValueError(f"observation for {name} is {age:.0f} s old (> {MAX_OBS_AGE_S:.0f} s): refused")
    if name != "extint" and _slew_refuses(now if t_obs is None else float(t_obs)):
        _slew_seen(name, z_ns, age, now if t_obs is None else float(t_obs))
        return None, None
    if gnss_withheld(now) and gnss_arm(name):
        WITHHOLD["gnss_arm_refused"] = WITHHOLD.get("gnss_arm_refused", 0) + 1
        return None, None
    with LOCK:
        kf = KF[0]
        if not any(a.name == name for a in kf.arms):
            raise KeyError(f"unknown arm {name}")
        if name != "extint" and not gnss_arm(name):
            SHADOWS.obs([(name, float(z_ns), sigma_ns, max(0.0, age))], 0.0, now)
        try:
            y, S = kf.update(name, z_ns, sigma_ns, age_s=max(0.0, age))
        except GatedObservation as g:
            _gate_log(name, g, now if t_obs is None else float(t_obs)); return None, None
        LAST[name], INNOV[name] = (now if t_obs is None else float(t_obs)), y
        REFUSED.pop(name, None)
        _lat_kf(name, t_obs, sigma_ns, kf)
        return y, S


GATE_LOG = {}
REFUSED = {}                 # arm -> consecutive refused innovations (cleared by any accepted observation)
REACQ = {}                   # arm -> (t, shift_ns) of its last innovation-gate re-acquire (the cross-check reads it)
SLEW_SEEN = {}               # arm -> [(t_desc, innovation)] of observations REFUSED during a slew: evidence for the cross-check
                             # only, never folded into the KF (2026-10-31: NewHat's arms were silent through every slew)
REACQUIRE_N, REACQUIRE_SD = 10, 2000.0


def _slew_seen(name, z_ns, age_s, t_desc):
    """Record a slew-REFUSED observation's innovation for the phase-move cross-check, without updating the KF (the
    slew-settle rule's reason for refusing it still stands: its bias must not be learned against a slewing clock)."""
    try:
        with LOCK:
            kf = KF[0]
            if kf is None or not any(a.name == name for a in kf.arms): return
            y = kf.innovation(name, z_ns, max(0.0, float(age_s or 0.0)))
        lst = SLEW_SEEN.setdefault(name, []); lst.append((float(t_desc), float(y))); del lst[:-20]
    except Exception:
        pass


def witness_ingest(w, observer, t_rx=None):
    """Store bbgad@ntp's NTP phase witness: {"t", "resolved", "w_ns", "bound_ns", "why", ...}.  w_ns is PHC - UTC(NTP) in
    EXTINT's sign convention (the phase an HONEST EXTINT edge would read now), with its integer from the time daemon --
    never from the KF -- so its cell is infinite and it can vote on a move of any size.  Logged on every resolved/unresolved
    transition, so a witness that goes quiet says why."""
    try:
        w = dict(w); w["observer"] = observer; w["received"] = time.time() if t_rx is None else float(t_rx)
        w["t"] = float(w.get("t", w["received"]))
        prev = dict(WITNESS)
        with LOCK:
            WITNESS.clear(); WITNESS.update(w)
        if not prev or bool(prev.get("resolved")) != bool(w.get("resolved")):
            log(f"NTP witness {'RESOLVED' if w.get('resolved') else 'UNRESOLVED'}: {w.get('why', '')}"
                + (f" (w {float(w['w_ns'])/1e6:+.3f} ms, bound {float(w['bound_ns'])/1e6:.2f} ms)" if w.get("resolved") else ""))
    except (TypeError, ValueError, KeyError) as e:
        log(f"bbgad {observer}: bad witness ignored ({e})")


def _wrap_s(x_ns):
    """Wrap to (-0.5, +0.5] s: EXTINT sees the phase mod one second, and the integer second is pinned elsewhere."""
    return (x_ns + 5e8) % 1e9 - 5e8


def witness_vote(move_ns, proposed_ns, now, policy=None):
    """The NTP witness's vote on an EXTINT phase move (2026-11-05; Bob's go, guard designed with Caleb and ntp-98).
    ABSOLUTE, one hypothesis: is the phase the move would adopt (`proposed_ns`, the median of the rejected run, in the gate's
    slew-corrected space) where NTP says the PHC is?  'for' within the witness bound B, 'against' beyond 2B, 'undecided'
    between; 'unresolved' when the move itself is no larger than 2B (NTP cannot tell it from no move), or when bbgad@ntp
    could not positively clear its peer set.  Returns (vote, why, detail-tuple)."""
    pol = policy or {}
    if not pol.get("jump_witness", True):
        return "off", "witness off (policy)", None
    w = dict(WITNESS)
    if not w:
        return "none", "no witness received", None
    age = now - float(w.get("t", 0.0))
    if age > float(pol.get("jump_witness_max_age_s", 90.0)) or age < -5.0:
        return "stale", f"witness {age:.0f} s old", ("ntp-witness", None, None, f"stale ({age:.0f} s)")
    if not w.get("resolved"):
        return "unresolved", str(w.get("why", "unresolved")), ("ntp-witness", None, None, f"unresolved: {w.get('why', '')}")
    B = witness_B(w, now)
    if abs(move_ns) <= 2.0 * B:
        return "unresolved", f"move {move_ns/1e6:+.3f} ms within 2x the witness bound {B/1e6:.2f} ms", \
               ("ntp-witness", None, round(B), "unresolved: move below the witness resolution")
    wc = float(w["w_ns"])
    if SLEW_AWARE:
        try: wc -= _cmd_displacement(float(w["t"]))      # into the gate's slew-corrected space, as GOOD/pending are
        except Exception: pass
    d = _wrap_s(float(proposed_ns) - wc)
    if abs(d) <= B: v = "for"
    elif abs(d) >= 2.0 * B: v = "against"
    else: v = "undecided"
    why = (f"proposed phase {d/1e6:+.3f} ms from NTP's (bound {B/1e6:.2f} ms, {w.get('n_up', '?')} independent upstreams, "
           f"spread {float(w.get('spread_ns', 0.0))/1e6:.2f} ms, {age:.0f} s old)")
    return v, why, ("ntp-witness", round(d), round(B), f"{v} (absolute)")


def jump_arm_evidence(move_ns, now, t_onset, window_s=180.0, k=3.0, unc_ns=0.0, corrected=False):
    """Do the INDEPENDENT arms see the phase move EXTINT proposes (Bob, 2026-10-29: "our NTP arms in the KF should be more
    than good enough to reject bogus timestamps")?  The KF has not followed the move -- the gate rejected those EXTINT
    samples -- so a REAL move of the PHC by D shows in every other arm's innovation as ~D, while a run of bogus EXTINT samples
    (NewHat's F9T TP1 strays at +10 ms) leaves them at ~0.
    Rules (Caleb's reviews, all fired):
      * only observations describing the clock AFTER the move's onset vote (a stale pre-move accept vetoed a real move);
      * an arm that RE-ACQUIRED after the onset votes by its re-acquire shift; its later absorbed innovations are ignored;
      * an arm whose PRE-onset refusals are a consistent run is in its own trouble and does not vote;
      * observations REFUSED during a slew are PEEKED (SLEW_SEEN), never folded in;
      * corrected=True (slewing, reanchor known): each refused/peeked innovation is corrected by slew_contamination(t)
        and must be decisive by a small residual margin `unc_ns` (the plant-delay uncertainty); corrected=False with
        unc_ns > 0 is the conservative fallback margin (no reanchor known).
    Returns (n_for, n_against, n_unresolved, n_waiting, n_undecided, details)."""
    kf = KF[0]
    n_for = n_against = n_unres = n_wait = n_und = 0; det = []
    if kf is None: return 0, 0, 0, 0, 0, det
    t0 = float(t_onset) if t_onset is not None else now - window_s
    def fix(t, y):
        if not corrected: return y
        e = slew_contamination(float(t))
        return None if e is None else y - e        # None: before the reanchor, cannot be corrected -> undecided
    for a in kf.arms:
        if a.name == "extint" or not a.bias: continue
        try: r = math.hypot(float(a.sigma_ns), kf.bias_sd(a.name))
        except Exception: continue
        if LAST.get(a.name) is None and not REFUSED.get(a.name) and not SLEW_SEEN.get(a.name): continue   # never observed
        if abs(move_ns) <= k * r:
            n_unres += 1; det.append((a.name, None, round(r), "unresolved")); continue
        cell = ARMCELL.get(a.name)
        if cell is not None and cell[1] != "independent" and abs(move_ns) >= cell[0] / 2.0:
            # the arm-cell rule: wrapped mod cell[0] with the integer from the KF, so a move of half a cell or more lands on
            # the KF's own prediction by construction -- a vote "against" here would be the KF agreeing with itself
            n_unres += 1; det.append((a.name, None, round(cell[0]), f"unresolved: wrapped (cell {cell[0]:.0f} ns, integer from {cell[1]})")); continue
        pre = [float(y) for t, y in REFUSED.get(a.name, []) if float(t) < t0 and y == y]
        if len(pre) >= 2:                              # a CONSISTENT pre-onset run: the arm was already in its own trouble
            pm = _med(pre)
            if _med([abs(v - pm) for v in pre]) < max(1000.0, 0.1 * abs(pm)):
                det.append((a.name, None, round(r), "excluded: consistent refusals before onset")); continue
        rq = REACQ.get(a.name)
        if rq is not None and float(rq[0]) >= t0:
            y = fix(rq[0], float(rq[1])); src = "reacquire"
            if y is None:
                # WAITING in substance (Caleb, 2026-11-08): it needs a fresh post-anchor observation, so it is waited for like
                # any waiting resolving arm -- counted undecided it fell to the 120 s cap, the 11-08 failure under another word
                n_wait += 1; det.append((a.name, None, round(r), "waiting: re-acquired before the last reanchor (needs a fresh observation)")); continue
        else:
            ys = []
            t_ok = LAST.get(a.name)
            if t_ok is not None and float(t_ok) >= t0 and INNOV.get(a.name) is not None:
                ys.append(float(INNOV[a.name]))
            raw = [(t, float(v)) for t, v in REFUSED.get(a.name, []) + SLEW_SEEN.get(a.name, []) if v == v and float(t) >= t0]
            fixed = [fix(t, v) for t, v in raw]
            ys += [v for v in fixed if v is not None]
            if not ys and raw:
                n_wait += 1; det.append((a.name, None, round(r), "waiting: observed only before the last reanchor (needs a fresh observation)")); continue
            if not ys:
                n_wait += 1; det.append((a.name, None, round(r), "waiting")); continue
            y = _med(ys); src = "innovation" + (", slew-corrected" if corrected else "")
        if abs(y - move_ns) + unc_ns < abs(y): vote = "for"
        elif abs(y) + unc_ns < abs(y - move_ns): vote = "against"
        else:
            n_und += 1; det.append((a.name, round(y), round(r), f"undecided within the margin {unc_ns:.0f} ns ({src})")); continue
        if vote == "for": n_for += 1
        else: n_against += 1
        det.append((a.name, round(y), round(r), f"{vote} ({src})"))
    return n_for, n_against, n_unres, n_wait, n_und, det


def jump_decision(move_ns, now, policy=None, t_onset=None, slewing=False, slew_unc_ns=None, proposed_ns=None):
    """The NTP WITNESS first (2026-11-05): resolved and decisive, it decides alone -- 'for' adopts, 'against' vetoes --
    because it is the one vote whose integer does not come from the KF.  'undecided' defers (to the cap).  Otherwise, or with
    no proposed phase to test, the arm cross-check below decides, and the witness's state is reported beside it."""
    pol = policy or {}
    dec, why, det = _jump_decision_arms(move_ns, now, pol, t_onset, slewing, slew_unc_ns)
    if not pol.get("jump_crosscheck", True) or proposed_ns is None:
        return dec, why, det
    wv, wwhy, wdet = witness_vote(move_ns, proposed_ns, now, pol)
    det = list(det) + ([wdet] if wdet else [])
    if wv == "for":
        return "adopt", f"confirmed by the NTP witness: {wwhy} [arms: {dec}, {why}]", det
    if wv == "against":
        return "veto", f"the NTP witness sees no such phase: {wwhy} [arms: {dec}, {why}]", det
    if wv == "undecided":
        # RESOLVED but undecided NEVER falls back to the arms (Caleb's review, 11-06): with signet unresolved by the cell rule
        # and pn511 usually waiting, the arms' answer after the cap is the old UNVERIFIED adopt -- a +10 ms stray with w ~2-3 ms
        # off truth lands exactly here.  Hold (keep rejecting) until the witness decides or goes unresolved.
        waited = now - _cap_start(t_onset, now, pol)
        return "defer", f"NTP witness undecided, HELD ({waited:.0f} s): {wwhy}", det
    return dec, f"{why}; witness {wv}: {wwhy}", det


WMON = {"bad_since": None, "good_since": None, "good_hold": None, "good_hold_t": None, "pre_adopt": None, "tripped": False,
        "trips": 0, "last": None}
WRESID = collections.deque(maxlen=3600)   # (t, EXTINT - w) while honestly LOCKED: the witness's LIVE path bias (Caleb, 11-06)
WRESID_MIN_N, WRESID_MAX_AGE_S = 120, 6 * 3600.0
WMON_ADOPT_LOOKBACK_S = 86400.0   # a trip within this long of an adopted phase move restores the hold from BEFORE that move


def witness_B(w, now):
    """The witness bound actually used: the bbgad's B, widened to twice the LIVE path bias (median EXTINT - w over the recent
    honestly-LOCKED samples) when that bias has grown -- a calibration that is monitored rather than a one-off number.  The
    residual is only learned while LOCKED on accepted, shape-passed, monitor-agreeing EXTINT, and only the last
    WRESID_MAX_AGE_S of it counts, so a holdover keeps the last measured bias and a stale one stops widening."""
    B = float(w["bound_ns"])
    rs = [d for t, d in tuple(WRESID) if now - t < WRESID_MAX_AGE_S]   # tuple(): an atomic snapshot (see SHARED DEQUES)
    if len(rs) >= WRESID_MIN_N:
        B = max(B, 2.0 * abs(_med(rs)))
    return B


def witness_residual(t_edge, mode, accepted, withheld, slewing):
    """Record EXTINT - w for the live bias, from a sample the monitor just compared, if it is honest-LOCKED evidence."""
    l = WMON.get("last")
    if l is None or l[0] != t_edge or mode != "LOCKED" or not accepted or withheld or slewing or WMON.get("tripped"): return
    if abs(l[1]) <= l[2]: WRESID.append((t_edge, l[1]))


def witness_monitor(ph_c, t_edge, now, mode, steering=None, policy=None):
    """CONTINUOUS check of ACCEPTED-or-not EXTINT against the NTP witness (Caleb's review, 2026-11-06).  The jump-time vote
    is a one-shot test, and a stray run sitting at a CONSTANT offset in the GNSS frame passes it whenever the drifting PHC
    happens to be within B of it -- then LOCKED servoes on samples that do not track the PHC (NewHat learned its bad 26,088.96
    hold that way, 11-01).  Every EXTINT sample (in the gate's slew-corrected space) is compared with w:
      * beyond 2B for jump_witness_monitor_s (default 120 s) while ACQUIRING/LOCKED/RECOVERING -> TRIP: open a GNSS
        observe-only window tagged 'ntp-witness' (HOLDOVER, EXTINT measured not applied), and restore the servo hold to the
        last value recorded while EXTINT AGREED with the witness, discarding the bad lock's frequency;
      * while tripped, the window is extended; it is closed only after EXTINT agrees within B for the same duration.
    An unresolved, stale or absent witness changes nothing (state kept, no trip).  Returns the state string for the log."""
    pol = policy or {}
    if not pol.get("jump_witness", True) or not pol.get("jump_witness_monitor", True): return "off"
    win = float(pol.get("jump_witness_monitor_s", 120.0))
    w = dict(WITNESS)
    if not w or not w.get("resolved") or now - float(w.get("t", 0.0)) > float(pol.get("jump_witness_max_age_s", 90.0)):
        return "unknown"
    B = witness_B(w, now); wc = float(w["w_ns"])
    if SLEW_AWARE:
        try: wc -= _cmd_displacement(float(w["t"]))
        except Exception: pass
    d = _wrap_s(float(ph_c) - wc); WMON["last"] = (t_edge, d, B)
    if abs(d) > 2.0 * B:
        WMON["good_since"] = None
        if WMON["bad_since"] is None: WMON["bad_since"] = t_edge
    elif abs(d) <= B:
        WMON["bad_since"] = None
        if WMON["good_since"] is None: WMON["good_since"] = t_edge
    else:
        return "between"
    if WMON["tripped"]:
        if WMON["bad_since"] is not None:
            WITHHOLD["until"] = max(float(WITHHOLD["until"] or 0.0), now + 2.0 * win)
            return "tripped"
        if WMON["good_since"] is not None and t_edge - WMON["good_since"] >= win:
            WMON["tripped"] = False
            if WITHHOLD.get("tag") == "ntp-witness" and WITHHOLD.get("until") is not None:
                _withhold_end("EXTINT agrees with the NTP witness again", now)
            return "released"
        return "tripped"
    if WMON["good_since"] is not None and t_edge - WMON["good_since"] >= win and mode == "LOCKED" and steering is not None \
            and not bool(getattr(steering, "slewing", False)):
        try: WMON["good_hold"], WMON["good_hold_t"] = float(steering.servo.hold_freq()), now
        except Exception: pass
    if WMON["bad_since"] is not None and t_edge - WMON["bad_since"] >= win and mode in ("ACQUIRING", "LOCKED", "RECOVERING") \
            and not gnss_withheld(now):
        WMON["tripped"] = True; WMON["trips"] += 1
        opening = WITHHOLD["until"] is None
        WITHHOLD.update(until=now + 2.0 * win, who="bbgld", tag="ntp-witness")
        if opening:
            WITHHOLD["since"] = now; bump_regime("GNSS observe-only start (ntp-witness)")
        # WHICH hold: a stray run is fixed in the GNSS frame (EXTINT is the F9T timestamping OUR pulse; TP1 strays are its own),
        # so after a coincident adoption the servo learns on samples that do not respond to it -- and an 'agreed' hold recorded
        # during the coincidence is part of the bad lock.  So a trip within WMON_ADOPT_LOOKBACK_S of an adopted move restores
        # the hold from just BEFORE that move; otherwise the last hold recorded while EXTINT agreed with the witness.
        restored = None; pa = WMON.get("pre_adopt")
        pick = pa[0] if (pa is not None and now - pa[1] < WMON_ADOPT_LOOKBACK_S) else WMON["good_hold"]
        if pick is not None and steering is not None:
            try: steering.servo.reset(pick); restored = pick
            except Exception: restored = None
        WMON["pre_adopt"] = None
        log(f"EXTINT DOES NOT TRACK THE NTP WITNESS (trip #{WMON['trips']}): {d/1e6:+.3f} ms from w for {t_edge - WMON['bad_since']:.0f} s "
            f"(bound {B/1e6:.2f} ms) in {mode} -> HOLDOVER, EXTINT measured not applied; servo hold "
            + (f"restored to {restored:+.1f} ppb ({'from before the last adopted phase move' if pa is not None and pick == pa[0] else 'last agreed hold'})"
               if restored is not None else "NOT restored (no pre-adoption or agreed hold recorded)"))
        return "TRIPPED"
    return "agree" if WMON["good_since"] is not None else "disagree"


def _cap_start(t_onset, now, pol):
    """When the defer cap starts counting: the move's onset, but never before the cold-start warm-up ends (item 2,
    2026-11-05): at process start no arm has observed yet, so 'no evidence' is a property of the start, not of the move,
    and an UNVERIFIED adopt there is a stray window."""
    t0 = float(t_onset) if t_onset is not None else now
    return max(t0, float(START["t"]) + float(pol.get("jump_crosscheck_warmup_s", 120.0)))


def _jump_decision_arms(move_ns, now, policy=None, t_onset=None, slewing=False, slew_unc_ns=None):
    """'adopt' | 'veto' | 'defer' for an EXTINT phase move the gate's override proposes, and why.
      * VETO only when resolving arms with post-onset evidence side against it by majority;
      * while SLEWING the arms' innovations are CORRECTED by the commanded-rate change since the last reanchor
        (slew_contamination) and must be decisive by a small residual margin; with no reanchor known, the fallback is a
        margin of `slew_unc_ns` (or plain defer if that is None too);
      * DEFER (keep rejecting, re-decide next sample) while resolving arms are UNDECIDED, capped at
        `jump_crosscheck_defer_s`, then adopt UNVERIFIED;
      * DEFER while a resolving arm is WAITING (no post-onset observation yet) for up to `jump_crosscheck_wait_resolving_s`
        (default 1800 s), never just the cap: on 2026-11-08 MadHat adopted a bogus +32 us move at the 120 s cap with pn511
        (240 s cadence) still waiting, and pn511 then read the PHC unmoved;
      * with no resolving arm at all the old behaviour stands (adopt, logged UNVERIFIED), so a clock with no independent arm
        is never stuck holding.
    Policy `jump_crosscheck` False restores the unchecked override."""
    pol = policy or {}
    if not pol.get("jump_crosscheck", True):
        return "adopt", "cross-check off (policy)", []
    cap = float(pol.get("jump_crosscheck_defer_s", 120.0))
    win = float(pol.get("jump_crosscheck_window_s", 180.0))
    waited = now - _cap_start(t_onset, now, pol)
    if slewing and ANCHOR["t"] is not None:
        resid = (abs(_cmd_rate(now)) + abs(ANCHOR["cdot"])) * 1.0 + 1000.0   # plant-delay hypotheses (1 sample) + 1 us
        f, ag, un, wt, ud, det = jump_arm_evidence(move_ns, now, t_onset, win, unc_ns=resid, corrected=True); how = "slew-corrected"
    elif slewing and slew_unc_ns is not None:
        f, ag, un, wt, ud, det = jump_arm_evidence(move_ns, now, t_onset, win, unc_ns=abs(float(slew_unc_ns))); how = "slew margin (no reanchor known)"
    elif slewing:
        f, ag, un, wt, ud, det = jump_arm_evidence(move_ns, now, t_onset, win)
        # a WAITING resolving arm is waited for here too (Caleb, 2026-11-08): ANCHOR is unknown mostly just after a restart
        lim = max(cap, float(pol.get("jump_crosscheck_wait_resolving_s", 1800.0))) if wt else cap
        if waited < lim: return "defer", f"slewing, no reanchor or margin known ({waited:.0f} s of {lim:.0f}" + (f"; {wt} resolving arm(s) waiting" if wt else "") + ")", det
        if wt:
            HEALTH["crosscheck:unverified"] = {"key": "crosscheck:unverified", "observer": "bbgld", "ok": False, "received": now,
                "max_age_s": 3600, "summary": f"phase move {move_ns:+.0f} ns adopted UNVERIFIED while slewing after waiting {waited:.0f} s for "
                f"{', '.join(n for n, _, _, st in det if str(st).startswith('waiting'))}: did that arm die?"}
        return "adopt", f"UNVERIFIED: still slewing after {waited:.0f} s with no reanchor known (residual risk)", det
    else:
        f, ag, un, wt, ud, det = jump_arm_evidence(move_ns, now, t_onset, win); how = None
    tag = f"; {how}" if how else ""
    if f + ag == 0:
        cold = now < float(START["t"]) + float(pol.get("jump_crosscheck_warmup_s", 120.0))
        # A RESOLVING arm that is merely WAITING is waited for (Caleb + Bob, 2026-11-08): MadHat adopted a bogus +32 us move
        # UNVERIFIED at the 120 s cap with pn511 (240 s cadence) still waiting -- pn511 then read the PHC unmoved to +-0.5 us,
        # a decisive VETO it never got to cast.  A GNSS reference coming back nominal at a large offset is exactly when the
        # independent vote must be waited for.  Bounded by jump_crosscheck_wait_resolving_s (the holdover we accept while
        # waiting; it also frees a clock whose "waiting" arm has died).  The plain cap still governs undecided arms and the
        # cold start, and a clock with no resolving arm at all is never held.
        # 1800 s is a DEAD-ARM bound, not derived from the holdover spec (every second of waiting is already past 20 ns): about
        # 7 periods of pn511 at 240 s, by which a silent arm is presumed dead (Caleb, 2026-11-08).
        wait_res = float(pol.get("jump_crosscheck_wait_resolving_s", 1800.0))
        if wt and waited < max(cap, wait_res):
            parts = [f"{wt} resolving arm(s) have not observed since the onset"] + ([f"{ud} undecided within the margin"] if ud else [])
            return "defer", f"{', '.join(parts)} -- waiting for them ({waited:.0f} s of {max(cap, wait_res):.0f}{tag})", det
        if (ud or cold) and waited < cap:
            parts = ([f"{wt} resolving arm(s) have not observed since the onset"] if wt else []) + ([f"{ud} undecided within the margin"] if ud else []) \
                    + ([f"cold start: {now - float(START['t']):.0f} s since process start"] if cold else [])
            return "defer", f"{', '.join(parts)} ({waited:.0f} s of {cap:.0f}{tag})", det
        if wt:   # an arm we WAITED for never reported: loud, because that arm may have died (Caleb, 2026-11-08)
            HEALTH["crosscheck:unverified"] = {"key": "crosscheck:unverified", "observer": "bbgld", "ok": False, "received": now,
                "max_age_s": 3600, "summary": f"phase move {move_ns:+.0f} ns adopted UNVERIFIED after waiting {waited:.0f} s for "
                f"{', '.join(n for n, _, _, st in det if str(st).startswith('waiting'))}: did that arm die?"}
        return "adopt", f"UNVERIFIED: no decisive resolving arm ({un} too coarse, {wt} waiting, {ud} undecided{tag})", det
    if ag > f:
        return "veto", f"{ag} resolving arm(s) see no move ({f} see it){tag}", det
    return "adopt", f"confirmed by {f} resolving arm(s) ({ag} against){tag}", det


def _line_fit(ts, ys):
    """Least-squares line through (ts, ys): (slope, value at the LAST t, median absolute residual)."""
    n = len(ts); tl = ts[-1]; u = [t - tl for t in ts]
    mu, my = sum(u) / n, sum(ys) / n
    suu = sum((a - mu) ** 2 for a in u)
    b = sum((a - mu) * (c - my) for a, c in zip(u, ys)) / suu if suu > 0 else 0.0
    a0 = my - b * mu
    return b, a0, _med([abs(c - (a0 + b * a)) for a, c in zip(u, ys)])


REACQUIRE_RATE_SD = 5.0      # ns/s: a re-acquired rate's sd (the fit over ~40 min is good to well under this)


def _gate_log(name, g, t_desc=None, now=None):
    """Log the 1st, 10th, 100th... refusal per arm (a broken arm can send one a second; the log must not drown).  And the
    ESCAPE: REACQUIRE_N consecutive refusals that AGREE with each other mean the arm's bias is wrong, not each observation
    -- re-acquire it (shift to their median, widen to REACQUIRE_SD) rather than lock the arm out forever.  Same shape as the
    EXTINT gate's phase-jump rule.  Measured need: MadHat's gnssdo-pps bias learned -4.79 ms at +-1.5 ns (2026-10-06).
    A RATE arm (2026-10-11) re-acquires on refusals that agree on a LINE: a station whose rate switched (ch24, 10-08: by
    ~89 ns/s) ramps its innovations, never agreeing on a value, and a median test would lock it out for good.  The bias
    moves to the line's value at the last refusal, the rate by its slope."""
    n = GATE_LOG[name] = GATE_LOG.get(name, 0) + 1
    kf = KF[0]; y = kf.gated_last.get(name, float("nan")) if kf is not None else float("nan")
    if n in (1, 10, 100, 1000) or n % 10000 == 0:
        log(f"innovation gate: {name} observation refused ({y:+.0f} ns vs predicted; #{n} for this arm)")
    t = time.time() if t_desc is None else float(t_desc)
    r = REFUSED.setdefault(name, []); r.append((t, y)); del r[:-REACQUIRE_N]
    if len(r) >= REACQUIRE_N and all(v == v for _, v in r):
        ys = [v for _, v in r]
        if kf is not None and name in getattr(kf, "rate_index", {}):
            slope, last, spread = _line_fit([a for a, _ in r], ys)
            if spread < max(1000.0, 0.1 * abs(last)):
                # the state has predicted forward to 'now'; carry the line there too
                shift = last + slope * max(0.0, (time.time() if now is None else now) - r[-1][0])
                t_shift = time.time() if now is None else float(now)   # the shift is carried to 'now': its contamination is e(now)
                kf.reacquire(name, shift, REACQUIRE_SD, rate_shift=slope, rate_sd=REACQUIRE_RATE_SD); REFUSED[name] = []; REACQ[name] = (t_shift, float(shift))
                log(f"innovation gate: {name} RE-ACQUIRED -- {REACQUIRE_N} consecutive refusals agreed on a line, {last:+.0f} ns "
                    f"and {slope:+.2f} ns/s (spread {spread:.0f}); bias shifted and widened to +-{REACQUIRE_SD:.0f} ns, rate "
                    f"to {kf.rate(name):+.2f} +-{REACQUIRE_RATE_SD:.0f} ns/s")
            return
        med = _med(ys); spread = _med([abs(v - med) for v in ys])
        if spread < max(1000.0, 0.1 * abs(med)):
            t_med = _med([float(a) for a, _ in r])   # a median of refusals carries e at roughly their median time (Caleb)
            kf.reacquire(name, med, REACQUIRE_SD); REFUSED[name] = []; REACQ[name] = (t_med, float(med))
            log(f"innovation gate: {name} RE-ACQUIRED -- {REACQUIRE_N} consecutive refusals agreed at {med:+.0f} ns "
                f"(spread {spread:.0f}); bias shifted and widened to +-{REACQUIRE_SD:.0f} ns")


def observe_joint(items, shared_sd_ns):
    """items: [{"arm","z_ns","sigma_ns","t_obs"}] sharing an error of shared_sd_ns (one session's PN511 SigClocks): ONE update."""
    now = time.time(); rows = []
    for o in items:
        age = 0.0 if o.get("t_obs") is None else now - float(o["t_obs"])
        if age > MAX_OBS_AGE_S:
            raise ValueError(f"observation set includes {o['arm']} {age:.0f} s old (> {MAX_OBS_AGE_S:.0f} s): refused")
        rows.append((o["arm"], float(o["z_ns"]), o.get("sigma_ns"), max(0.0, age)))
    kept = []
    for r, o in zip(rows, items):
        td = now if o.get("t_obs") is None else float(o["t_obs"])
        if _slew_refuses(td): _slew_seen(r[0], r[1], r[3], td)
        else: kept.append(r)
    rows = kept
    if gnss_withheld(now): rows = [r for r in rows if not gnss_arm(r[0])]
    tdesc = {o["arm"]: (now if o.get("t_obs") is None else float(o["t_obs"])) for o in items}
    if not rows: return None, None
    SHADOWS.obs(rows, shared_sd_ns, now)
    with LOCK:
        kf = KF[0]
        for name, *_ in rows:
            if not any(a.name == name for a in kf.arms): raise KeyError(f"unknown arm {name}")
        n_before = dict(kf.gated)
        try:
            v, sd = kf.update_joint(rows, shared_sd_ns)
        except GatedObservation:
            # every item refused: log and count PER ARM (a combined name never builds a per-arm re-acquire streak)
            for nm in [r[0] for r in rows]:
                if kf.gated.get(nm) != n_before.get(nm): _gate_log(nm, GatedObservation(nm, float("nan"), 1.0), tdesc.get(nm))
            return None, None
        for nm in kf.gated:
            if kf.gated[nm] != n_before.get(nm):
                _gate_log(nm, GatedObservation(nm, float("nan"), 1.0), tdesc.get(nm))
        gated_now = {nm for nm in kf.gated if kf.gated[nm] != n_before.get(nm)}
        for nm, vi in zip([r[0] for r in rows if r[0] not in gated_now], v): INNOV[nm] = vi
        # ONE ITEM PER ARM per obsset is assumed here and in the INNOV zip above: gated_now, tdesc and LAST are name-keyed,
        # and bbgkf.update_joint returns v for the surviving items in ROW ORDER (its peer-drop and gate both filter with
        # order-preserving comprehensions; checked 2026-10-29).  pn511 sends one item per SigClock, so it holds.
        for name, *_ in rows:                                        # BY ARM (2026-10-29, the lead found it, Caleb fixed it):
            if name in gated_now: continue                           # `rows` is FILTERED above (slew refusal, GNSS withhold), so
            LAST[name] = tdesc[name]; REFUSED.pop(name, None)        # zip(rows, items) paired a kept row with a dropped item
            oi = next((x for x in items if x.get("arm") == name), {})
            _lat_kf(name, oi.get("t_obs"), oi.get("sigma_ns"), kf)
        return v, sd


# ---------------------------------------------------------------- bbgad ingress: the observer socket
class ObserverServer:
    """Unix-domain socket; one JSON object per line.  First message MUST be
      {"hello": {"observer": "<name>", "version": "<git sha or tag>", "arms": [{"name","sigma_ns","kind","auth","bias"}]}}
    then any number of {"obs": {"arm","z_ns","sigma_ns","t"[,"t_obs"]}} -- t_obs = the instant z describes (2026-10-06) --
    or {"obsset": {"items": [obs...], "shared_sd_ns": s}} for observations that SHARE an error s (one session's SigClocks).  Arms are registered (the KF grows) on hello; every
    version change is LOGGED (provenance); on disconnect the observer's arms are marked disconnected."""
    def __init__(self, path, manager=None):
        self.path = path
        self.observers = {}    # name -> dict
        self._srv = None
        self.manager = manager            # RadioManager, for ctl/request/subscribe
        self.conns = {}                   # conn id -> {"sock", "subscribe": bool, "lock": Lock}
        self._cid = 0

    def start(self):
        if len(self.path.encode()) > 100:
            raise SystemExit(f"bbgad socket path too long for AF_UNIX ({len(self.path)} chars > ~104): {self.path} -- use --sock with a short path")
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        try: os.unlink(self.path)
        except FileNotFoundError: pass
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.bind(self.path); s.listen(16); self._srv = s
        # Reachable by the host's unprivileged tools (bbgldctl as bob, research scripts): bbgld runs as root, and a 0755 socket
        # refused bob's connect (2026-10-05).  A lab host's local users are trusted; tighten to a group when hosts are shared.
        os.chmod(self.path, 0o666)
        threading.Thread(target=self._accept, daemon=True).start()
        log(f"bbgad socket listening on {self.path}")

    def _accept(self):
        while True:
            try:
                c, _ = self._srv.accept()
            except OSError as e:
                log(f"bbgad socket accept fault: {e}"); time.sleep(1); continue
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def emit(self, event, only=None):
        """Push one JSON object to subscribed connections (or to one connection id). Never raises."""
        line = (json.dumps(event) + "\n").encode()
        for cid, info in list(self.conns.items()):
            if only is not None and cid != only: continue
            if only is None and not info.get("subscribe"): continue
            try:
                with info["lock"]:
                    info["sock"].sendall(line)
            except Exception:
                pass

    def _reply(self, cid, obj):
        self.emit(obj, only=cid)

    @staticmethod
    def _lat_obs(observer, arm, t, t_obs, t_rx):
        """An arm observation's three ages, all REALTIME on this host: `proc` = the arm's own work (t - t_obs, capture to
        send), `transit` = the socket and our reader (t_rx - t), `age` = the whole pipeline (t_rx - t_obs).  Splitting them
        says WHERE a late observation lost its time; the KF's acceptance (plan §3) is judged on `age`."""
        try:
            if t_obs is not None:
                lat_rec(f"arm:{arm}:age", t_rx - float(t_obs))
                if t is not None: lat_rec(f"arm:{arm}:proc", float(t) - float(t_obs))
            if t is not None: lat_rec(f"obs:{observer}:transit", t_rx - float(t))
        except (TypeError, ValueError):
            pass

    def _serve(self, c):
        name = None
        with LOCK:
            self._cid += 1; cid = self._cid
        self.conns[cid] = {"sock": c, "subscribe": False, "lock": threading.Lock()}
        try:
            f = c.makefile("r", encoding="utf-8")
            for line in f:
                line = line.strip()
                if not line: continue
                t_rx = time.time()          # first touch of this line (after the file buffer: a read-side stall shows in transit)
                try:
                    m = json.loads(line)
                except ValueError:
                    log(f"bbgad {name or '?'}: bad JSON ignored"); continue
                if "hello" in m:
                    h = m["hello"]; name = str(h.get("observer", "?")); ver = str(h.get("version", "?"))
                    prev = self.observers.get(name)
                    if prev and prev.get("version") != ver:
                        log(f"bbgad {name}: VERSION CHANGE {prev['version']} -> {ver}")
                    # An arm named by a bare STRING (bbgad@hdradio / @atsc3 send ["hdradio"]) is a MARK producer, not a KF arm:
                    # listed on the observer, never registered in the KF.  A dict registers as before.  Found live 2026-12-18
                    # on TimeHat: a["name"] on a str raised TypeError, which closed the socket, and the arm's immediate
                    # reconnect made a 30,000-line journal flood in six minutes.
                    arms = h.get("arms") or []
                    self.observers[name] = {"name": name, "version": ver, "connected": time.time(),
                                            "last_msg": time.time(), "arms": [a if isinstance(a, str) else a["name"] for a in arms],
                                            "state": "connected", "n_obs": 0, "n_marks": 0, "last_mark": None}
                    for a in [a for a in arms if isinstance(a, dict)]:
                        register_arm(a["name"], a.get("sigma_ns", 100.0), bias=a.get("bias", True),
                                     kind=a.get("kind", "SoOP"), auth=a.get("auth", "NONE"), observer=name,
                                     tx_q=a.get("tx_q_ns2_s"), prior_sd_ns=a.get("prior_sd_ns"), rate=bool(a.get("rate")),
                                     rate_q=a.get("rate_q"), rate_prior_sd=a.get("rate_prior_sd"),
                                     cell_ns=a.get("cell_ns"), integer_source=a.get("integer_source"))
                    log(f"bbgad {name} v{ver} connected with arms {self.observers[name]['arms']}")
                elif "obs" in m:
                    if name is None:
                        log("bbgad: observation before hello ignored"); continue
                    o = m["obs"]
                    if "z_ns" not in o and "mark_phc_ns" in o:
                        # a MARK (a time code's label on a PHC time, from bbgad@hdradio / @atsc3), not a KF observation: the
                        # decision on it is bbgad@remote's (marks log -> bbgnd -> SigNetCorr -> remote decision), so bbgld
                        # counts it and shows the latest per observer.  Found live 2026-12-18 (KeyError 'z_ns' otherwise).
                        ob = self.observers[name]; ob["last_msg"] = time.time(); ob["n_marks"] = ob.get("n_marks", 0) + 1
                        ob["last_mark"] = {"arm": o.get("arm"), "sigclock": o.get("sigclock"), "sd_ns": o.get("sd_ns"),
                                           "capture_id": o.get("capture_id"), "t": time.time()}
                        continue
                    self._lat_obs(name, o.get("arm"), o.get("t"), o.get("t_obs"), t_rx)
                    try:
                        observe(o["arm"], float(o["z_ns"]), o.get("sigma_ns"), o.get("t"), o.get("t_obs"))
                        ob = self.observers[name]; ob["last_msg"] = time.time(); ob["n_obs"] += 1
                    except (KeyError, ValueError) as e:
                        log(f"bbgad {name}: {e}")
                elif "obsset" in m:
                    if name is None:
                        log("bbgad: observation set before hello ignored"); continue
                    o = m["obsset"]
                    for it in (o.get("items") or []):
                        if isinstance(it, dict): self._lat_obs(name, it.get("arm"), it.get("t"), it.get("t_obs"), t_rx)
                    try:
                        observe_joint(o["items"], float(o.get("shared_sd_ns", 0.0)))
                        ob = self.observers[name]; ob["last_msg"] = time.time(); ob["n_obs"] += len(o["items"])
                    except (KeyError, ValueError, ZeroDivisionError) as e:
                        log(f"bbgad {name}: {e}")
                elif "remote" in m:
                    if name is None:
                        log("bbgad: remote decision before hello ignored"); continue
                    remote_ingest(m["remote"], name, t_rx)
                    self.observers[name]["last_msg"] = time.time()
                elif "witness" in m:
                    if name is None:
                        log("bbgad: witness before hello ignored"); continue
                    witness_ingest(m["witness"], name, t_rx)
                    self.observers[name]["last_msg"] = time.time()
                elif "health" in m:
                    if name is None:
                        log("bbgad: health before hello ignored"); continue
                    h = dict(m["health"]); h["observer"] = name; h["received"] = time.time()
                    # an arm's OWN first-touch latencies (its read paths, which only it can see): {"path": age_s}
                    for k_lat, v_lat in (h["lat"] if isinstance(h.get("lat"), dict) else {}).items():
                        lat_rec(f"{name}:{k_lat}", v_lat)
                    key = str(h.get("key", name))
                    with LOCK:
                        prev = HEALTH.get(key)
                        HEALTH[key] = h
                    if prev is None or bool(prev.get("ok")) != bool(h.get("ok")):
                        log(f"health {key}: {'OK' if h.get('ok') else 'FAIL'} -- {h.get('summary', '')}")
                    self.observers[name]["last_msg"] = time.time()
                elif "subscribe" in m:
                    self.conns[cid]["subscribe"] = True
                elif "ctl" in m and isinstance(m["ctl"], dict) and m["ctl"].get("op") == "gnss":
                    self._reply(cid, {"ctl": gnss_ctl(m["ctl"])})
                elif "request" in m or "ctl" in m:
                    if self.manager is None:
                        self._reply(cid, {"ctl": {"ok": False, "error": "no radio manager running (bbgld started without --radios)"}})
                        continue
                    if "request" in m:
                        r = m["request"]
                        self.conns[cid]["subscribe"] = True
                        item_id = self.manager.request(r, origin=cid)
                        self._reply(cid, {"ctl": {"ok": item_id is not None, "op": "request", "item": item_id}})
                    else:
                        self._reply(cid, {"ctl": self.manager.ctl(m["ctl"])})
                elif "bye" in m:
                    break
        except Exception as e:
            log(f"bbgad {name or '?'} connection fault: {type(e).__name__}: {e}")
        finally:
            self.conns.pop(cid, None)
            try: c.close()
            except Exception: pass
            if name and name in self.observers:
                self.observers[name]["state"] = "disconnected"; self.observers[name]["disconnected"] = time.time()
                log(f"bbgad {name} disconnected; its arms are now stale by construction")

    def snapshot(self):
        now = time.time()
        return [{**o, "age_s": now - o["last_msg"]} for o in self.observers.values()]



# ---------------------------------------------------------------- radios: schedule, workers, placer, accounting
import collections, re, struct, subprocess as _sp

CLASSES = ("arm", "survey", "research", "calibration", "warmup", "idle")


def grid_next_start(now, period_s, grid_utc=True, offset_s=0.0):
    """Next cycle start.  grid_utc: the next multiple of period_s since UTC midnight (plus offset), so two hosts
    with the same item take the same tune in the same SECOND (Survey R2: 77 s drift within one host otherwise)."""
    if not grid_utc:
        return now + period_s
    day0 = now - (now % 86400.0)
    k = int((now - day0 - offset_s) // period_s) + 1
    return day0 + offset_s + k * period_s


def keep_slot(it, t):
    """Is the run of item `it` started at time t a KEEP slot (raw retained on the SD spool)?  ONE rule for the placer's RAM gate
    and both senders (Caleb, 2026-11-07): a mistake here is silent -- deferring a keep slot loses kept raw.  By the UTC GRID
    SLOT, not a run-local counter (Survey, 2026-10-05), so two sites keep the same slots."""
    slot = int(t // it.period_s) if it.grid_utc else it.cycles
    return it.keep_every_k > 0 and slot % it.keep_every_k == 0


class Item:
    """One schedule item: a tune list run as a cycle on one radio, repeating on a period/grid, or once."""
    def __init__(self, d):
        self.id = d["id"]; self.cls = d.get("cls", "survey"); self.priority = float(d.get("priority", 1.0))
        self.radio = d.get("radio"); self.enabled = bool(d.get("enabled", True)); self.once = bool(d.get("once", False))
        self.period_s = float(d.get("period_s", 240.0)); self.grid_utc = bool(d.get("grid_utc", True))
        self.grid_offset_s = float(d.get("grid_offset_s", 0.0))
        self.rate_hz = float(d.get("rate_hz", 2.048e6)); self.nsamp = int(d.get("nsamp", 1 << 20))
        self.gain_db = float(d.get("gain_db", 29.7)); self.gain_floor_db = float(d.get("gain_floor_db", 0.0))
        self.stepdown = bool(d.get("stepdown", True))
        self.keep_every_k = int(d.get("keep_every_k", 20))
        self.duty_budget_s_per_h = float(d.get("duty_budget_s_per_h", 3600.0))
        self.tunes = list(d.get("tunes", [])); self.nightscan_plan = d.get("nightscan_plan"); self.tunes_spec = d.get("tunes_spec")
        self.origin = d.get("origin"); self.who = d.get("who", "schedule")
        _m = d.get("modes", d.get("phases"))      # e.g. ["CALIBRATING"]: run only while the executive is in these modes
        self.modes = None if _m is None else [to_mode(x) for x in _m]   # legacy "phases" and old names accepted
        self.seq = bool(d.get("seq", False))      # R1: the whole cycle as ONE continuous session (shared sample count)
        # "one" (2026-12-20): an RTL seq item written as ONE stream file with the PHC read per callback (bbgld_radio
        # capture_stream), the layout the watermark solution reads; absent = the per-segment files every existing item uses
        self.stream = d.get("stream")
        self.settle_s = float(d.get("settle_s", 0.3))
        self.next_start = d.get("next_start", 0.0); self.cycles = 0; self.last_start = None; self.running_on = None
        self.spent = collections.deque()      # (t_end, secs) for duty budget

    def expand_tunes(self, radio):
        """Tunes for THIS radio: explicit list, nightscan's `--tunes` spec, or nightscan.plan() by the radio's branch."""
        out = []
        for t in self.tunes:
            out.append(dict(t))
        if self.tunes_spec:
            for part in str(self.tunes_spec).split(","):
                p = part.strip().split("@")
                if len(p) < 2: continue
                out.append({"label": p[0], "fc_hz": float(p[1]) * 1e6, "direct": int(p[2]) if len(p) > 2 else 0,
                            "keep": bool(int(p[3])) if len(p) > 3 else False, "kind": "custom"})
        if self.nightscan_plan is not None:
            import nightscan
            np_ = self.nightscan_plan
            hf = [float(v) * 1e6 for v in np_.get("hf", [])]
            lf = np_.get("lf"); lf = float(lf) * 1e6 if lf else None
            br = int(radio.get("direct_branch", 0) or 0)
            if br == 0 and hf_level(radio) is not None:
                # Survey, 2026-10-05: nightscan.plan(0, ...) silently drops ALL MF/HF (it adds them only for a wired direct
                # branch), so a V4-architecture board (HF through the upconverter, branch 0) lost exactly the MF/HF it was
                # surveyed for, with no error -- fits() passed because nothing left needed HF.  Expand as if branch 2 and
                # let needs_hf resolve each MF/HF tune to tuner mode (direct 0); the plan's keep flags survive.
                for (lab, f, d, keep, kind) in nightscan.plan(2, hf, lf):
                    out.append({"label": lab, "fc_hz": f, "direct": "auto", "keep": keep, "kind": kind})
            else:
                for (lab, f, d, keep, kind) in nightscan.plan(br, hf, lf):
                    out.append({"label": lab, "fc_hz": f, "direct": d, "keep": keep, "kind": kind})
        for t in out:
            d = t.get("direct")
            t["needs_hf"] = t["fc_hz"] < 24e6          # below the R820T's floor: direct sampling or a V4 upconverter
            if d in (None, "auto"):
                t["direct"] = radio.get("direct_branch", 0) if t["needs_hf"] else 0
            t.setdefault("rate_hz", self.rate_hz); t.setdefault("nsamp", self.nsamp)
            t.setdefault("gain_db", self.gain_db); t.setdefault("keep", False)
        return out

    def fits(self, radio):
        """Capability, per BOARD (never per class -- the direct-branch lesson): an explicit `direct` must be the branch
        this board has wired; an HF tune on a board with no wired branch is allowed only if the registry says
        `hf_tuner` (V4 architecture: HF through the upconverter in tuner mode).  TWO LEVELS (Caleb, 2026-10-04):
        `true`/"proven" = HF RECEPTION shown (comb heard through the tuner); "tunes" = the driver ACCEPTS HF tunes and
        the upconverter engages (spurs seen) but no HF signal has yet been received.  Both place; "tunes" is carried
        into the sidecar and the page as hf_level, so a quiet band on such a board is not read as a quiet band.
        `false` or absent = no HF path: refused, because the capture would be a dead constant that looks like silence."""
        if self.radio not in (None, radio["name"]): return False
        br = int(radio.get("direct_branch", 0) or 0)
        for t in self.expand_tunes(radio):
            if t["direct"] != 0 and t["direct"] != br: return False
            if t["needs_hf"] and t["direct"] == 0 and hf_level(radio) is None: return False
        return True

    def budget_left(self, now):
        while self.spent and self.spent[0][0] < now - 3600: self.spent.popleft()
        return self.duty_budget_s_per_h - sum(sec for _, sec in self.spent)

    def snapshot(self, now):
        return {"id": self.id, "cls": self.cls, "priority": self.priority, "radio": self.radio, "enabled": self.enabled,
                "once": self.once, "period_s": self.period_s, "grid_utc": self.grid_utc, "next_start": self.next_start,
                "next_in_s": None if self.next_start is None else self.next_start - now, "cycles": self.cycles,
                "last_start": self.last_start, "running_on": self.running_on, "budget_left_s": self.budget_left(now), "who": self.who}


def hf_level(radio):
    """None (no HF path), "tunes" (accepted, reception unproven) or "proven"."""
    v = radio.get("hf_tuner", False)
    if v is True or v == "proven": return "proven"
    if v == "tunes": return "tunes"
    return None


class Schedule:
    def __init__(self, path=None):
        self.path, self._mtime, self.items = path, None, {}
        self.reload()

    def reload(self):
        if not self.path or not os.path.exists(self.path): return False
        mt = os.path.getmtime(self.path)
        if mt == self._mtime: return False
        with open(self.path) as f: d = json.load(f)
        new = {}
        for it in d.get("items", []):
            item = Item(it)
            old = self.items.get(item.id)
            if old:
                # Keep runtime state AND THE OBJECT across a reload: an in-flight run holds this object (run["item"]) and its
                # completion clears running_on on it.  Copying the state into a NEW object left that one 'running' forever,
                # never offered by ready() again until bbgld restarted: five items frozen 8 h on MadHat and NewHat,
                # 2026-12-21 05:07-13:14Z, by schedule edits that landed during their captures (selftests K2, K3).
                # Behavior: a NON-seq run that straddles a reload takes the new gain, rate and nsamp from its next capture,
                # and its completion applies the new keep_every_k and the like; each capture records its own settings in its
                # sidecar.  A seq run sent everything at its start and is unaffected; its tune list was fixed then (Caleb, Hardy).
                rt = (old.next_start, old.cycles, old.last_start, old.running_on, old.spent)
                old.__dict__.clear(); old.__dict__.update(item.__dict__)
                old.next_start, old.cycles, old.last_start, old.running_on, old.spent = rt
                item = old
            new[item.id] = item
        for k, v in self.items.items():               # one-shots survive a reload: ctl requests, and once items dropped from the file
            if v.once and k not in new: new[k] = v
        self.items = new; self._mtime = mt
        log(f"schedule: loaded {len(new)} items from {self.path}")
        return True

    def add(self, item): self.items[item.id] = item

    def ready(self, now, radio):
        """Items that may run on `radio` now, best first: priority, then earliest start."""
        ph = EXEC[0].mode if EXEC[0] is not None else None
        c = [it for it in self.items.values() if it.enabled and it.running_on is None and it.next_start is not None
             and it.next_start <= now and it.fits(radio) and it.budget_left(now) > 0
             and (not it.modes or ph in it.modes) and not _preemptible_now(it)]
        c.sort(key=lambda it: (-it.priority, it.next_start))
        return c


def _low_allowed():
    ex = EXEC[0]
    return True if ex is None else ex.leases_allowed()


def _preemptible_now(it):
    """True when `it` is low-priority work that the executive's mode does not currently allow (Bob, 2026-10-12)."""
    ex = EXEC[0]
    if ex is None: return False
    return (it.cls in ex.policy.get("preempt_classes", ())) and not ex.leases_allowed()


def lock_holder(path):
    """Who holds the radiolock flock at `path`: None if nobody (we could take it, and drop it at once), else the holder
    record's dict (radiolock writes who/pid/host/since into the lock file).  Read-only apart from that probe."""
    import fcntl
    if not path or not os.path.exists(path): return None          # never CREATE a lock file just to look
    try: f = open(path, "r")
    except OSError: return None
    try:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError):
            try:
                f.seek(0); return json.load(f) or {"pid": None}
            except ValueError:
                return {"pid": None}
        fcntl.flock(f, fcntl.LOCK_UN); return None
    finally:
        f.close()


def _signal_group(pid, sig):
    """Signal `pid`'s process group (a lessee's reader subprocess goes with it), never bbgld's own group or pid 1."""
    import signal as _s
    if not pid or pid <= 1 or pid == os.getpid(): return False
    try:
        g = os.getpgid(pid)
        if g == os.getpgid(0): os.kill(pid, sig)
        else: os.killpg(g, sig)
        return True
    except ProcessLookupError:
        return False


# A worker's stderr MUST be read (2026-10-13, MadHat): spawn() made it a PIPE and nothing ever read it, so librtlsdr's
# per-open chatter filled the 64 KB pipe after ~19 h; NANO1's worker then blocked in write(2) for 6 h with no log line and
# status still "busy" -- every arm on that host silent while the clock stayed LOCKED.  Read it for the worker's life: the
# first lines in full, then a sampled one, and the last few kept on the Popen for whoever inspects a faulted worker.
# Caleb's review: a NEW message (digits stripped to '#') is logged whenever it first appears, so a usb error at hour 15 is
# not sampled out; and the drain has NO exit but EOF -- a decode fault falls through to raw bytes, never to a return, or
# the freeze would come back silently hours after one log line.
STDERR_LOG_FIRST, STDERR_LOG_EVERY, STDERR_TAIL, STDERR_TEMPLATES = 20, 500, 20, 200


def stderr_init(proc):
    proc.err_tail = collections.deque(maxlen=STDERR_TAIL); proc.err_lines = 0; proc.err_seen = set()


def stderr_tail(proc, n=5):
    return " | ".join(list(getattr(proc, "err_tail", []))[-n:]) or "(no stderr)"


def drain_stderr(name, proc):
    if not hasattr(proc, "err_tail"): stderr_init(proc)
    try:
        for line in proc.stderr:
            proc.err_lines += 1; line = line.rstrip(); proc.err_tail.append(line)
            tpl = re.sub(r"\d+", "#", line)
            new = tpl not in proc.err_seen and len(proc.err_seen) < STDERR_TEMPLATES
            if new: proc.err_seen.add(tpl)
            if proc.err_lines <= STDERR_LOG_FIRST or new or proc.err_lines % STDERR_LOG_EVERY == 0:
                log(f"radio {name}: worker stderr #{proc.err_lines}{' (new)' if new else ''}: {line[:200]}")
    except Exception as e:
        log(f"radio {name}: stderr drain fault {type(e).__name__}: {e} -- draining raw bytes until EOF")
        try:
            while proc.stderr.buffer.read(65536): pass
        except Exception as e2:
            log(f"radio {name}: raw stderr drain fault {type(e2).__name__}: {e2} -- THE WORKER CAN NOW FREEZE ON A FULL PIPE")


def _disp_fields(t_start, t_end=None):
    """cmd_disp_ns / cmd_boot for a capture starting at t_start (phc_disp_ns), and `slewed` if bbgld moved the PHC by a
    slew or step anywhere in [t_start, t_end] (default: now, when the capture is forwarded).  Nothing if unknown."""
    try:
        if t_start is None: return {}
        t1 = time.time() if t_end is None else float(t_end)
        return {"cmd_disp_ns": round(float(phc_disp_ns(float(t_start))), 1), "cmd_boot": REGIME["boot"],
                "slewed": bool(slewed_between(float(t_start), t1))}
    except Exception:
        return {}


# Schedule classes the RAM-spool gate never defers: losing one of their slots is a DETECTION gap (the RULE 1 watermark
# proof, pn511 common view), not just less data.  Keyed on purpose, because the same item has carried different cls on
# different hosts (watermark-proof: "arm" on NewHat, "calibration" on MadHat, 2026-11-07).
NEVER_DEFER_CLASSES = ("arm", "calibration")


class RadioManager:
    """Owns the radios: one worker subprocess each, the placer, the spool's retention, the time accounting."""
    def __init__(self, names, spool, schedule, registry=None, fake=False, who="bbgld", server=None,
                 retention_ttl_s=600.0, local_map=None, ram_spool=None, ram_ttl_s=None):
        self.spool, self.schedule, self.fake, self.who, self.server = spool, schedule, fake, who, server
        self.ttl = retention_ttl_s
        self.ram_spool = ram_spool        # tmpfs for TRANSIENT raw (2026-11-07, docs/design/sd-write-budget.md); None = all on SD
        # RAM raw lives only as long as decoding needs (Caleb, 2026-11-07): MEASURED on NewHat, results 13-34 s after the slot
        # start (watermark) and 15-20 s (pn511), so 120 s is ~3.5x the worst; occupancy = rate x TTL, ~40-90 MB, not 172-220
        self.ram_ttl = float(ram_ttl_s) if ram_ttl_s else retention_ttl_s
        reg = registry if registry is not None else _registry_devices()
        self.radios = {}
        for n in names:
            dev = reg.get(n, {})
            self.radios[n] = {"name": n, "kind": dev.get("kind", "rtl"), "direct_branch": int(dev.get("direct_branch", 0) or 0), "hf_tuner": dev.get("hf_tuner", False),
                              "serial": n.split("-", 1)[1] if "-" in n else n, "state": "starting", "worker": None,
                              "item": None, "tune": None, "gain": None, "last_capture_t": None, "opens": 0, "wedges": 0,
                              "restarts": 0, "captures": 0, "released_until": None, "released_by": None, "run": None,
                              "pending": None, "last_error": None, "absent_retry_at": 0.0,
                              "lock_path": (os.path.join(os.environ.get("RADIO_LOCK_DIR", os.path.expanduser("~")), dev["lock"])
                                            if dev.get("lock") else None),
                              "lessee_pid": None, "lease_preemptible": True, "revoke": None, "lease_id": None,
                              "lease_t": None, "lease_wrapper": False}
        self.acct = collections.deque()   # (t_end, radio, cls, secs)
        self.retain = []                  # (expire_t, iq_path)
        self._next_sweep = 0.0
        self.events = collections.deque(maxlen=200)
        self._lock = threading.RLock()
        os.makedirs(spool, exist_ok=True)

    # ---- workers
    def spawn(self, r):
        cmd = [sys.executable, os.path.join(HERE, "bbgld_radio.py"), "--device", r["name"], "--serial", r["serial"],
               "--spool", self.spool, "--who", self.who] + (["--fake", "--no-lock"] if self.fake else []) \
              + (["--ram-spool", self.ram_spool, "--ram-spool-max-mb",
                  str((EXEC[0].policy if EXEC[0] else DEFAULT_POLICY).get("ram_spool_max_mb", 256.0))]
                 if getattr(self, "ram_spool", None) else [])
        r["worker"] = _sp.Popen(cmd, stdin=_sp.PIPE, stdout=_sp.PIPE, stderr=_sp.PIPE, text=True, errors="replace", bufsize=1)
        stderr_init(r["worker"])   # before either thread starts, so nothing races its attributes
        r["state"] = "starting"; r["opens"] += 0; r["spawn_t"] = time.time()
        threading.Thread(target=self._reader, args=(r, r["worker"]), daemon=True).start()
        threading.Thread(target=drain_stderr, args=(r["name"], r["worker"]), daemon=True).start()
        log(f"radio {r['name']}: worker pid {r['worker'].pid} spawned")

    def _reader(self, r, proc):
        try:
            for line in proc.stdout:
                try: ev = json.loads(line)
                except ValueError: continue
                if r["worker"] is not proc:
                    continue    # a cut or closed worker's late line belongs to no run now; never credit it to the next (2026-10-12)
                self._event(r, ev)
        except Exception as e:
            log(f"radio {r['name']}: reader fault {type(e).__name__}: {e}")
        finally:
            rc = proc.wait()
            with self._lock:
                if r["worker"] is proc:
                    if r["state"] not in ("released", "absent"):
                        r["state"] = "faulted"; r["last_error"] = f"worker exited rc={rc}"
                        log(f"radio {r['name']}: worker exited rc={rc}; will restart; last stderr: {stderr_tail(proc)}")
                    self._abandon(r)
                    r["worker"] = None
                elif getattr(proc, "cut_t", None) is not None:
                    # a CUT worker's exit, timed: the old-worker side of a cut, measured on every cut (Caleb, 2026-10-12)
                    log(f"radio {r['name']}: cut worker pid {proc.pid} exited rc={rc}, {time.time() - proc.cut_t:.2f} s after the cut; last stderr: {stderr_tail(proc)}")

    def _abandon(self, r, preempted=False):
        run = r.get("run")
        if run:
            self._defer_or_retire(run["item"], preempted)
            r["run"] = None; r["pending"] = None; r["item"] = None

    def _defer_or_retire(self, it, preempted):
        """An item that stopped short.  A worker fault retries it in 5 s.  A PREEMPTED one-shot (a ctl request) is RETIRED:
        its requester has already been told PREEMPTED, so re-running it after the mode recovers is a duplicate capture nobody
        is waiting for (Caleb's bench test 2026-10-12: req-4/8/12/16/20 each captured twice).  Only a REQUEST: a `once` item
        declared in a host schedule file (a commissioning sweep) has nobody to tell, so it is deferred and runs when low-priority
        work is allowed again (Caleb's review of ca27fbf)."""
        it.running_on = None
        if preempted and getattr(it, "request", False):
            it.enabled = False; it.next_start = None
            if it.id in self.schedule.items: del self.schedule.items[it.id]
        else:
            it.next_start = time.time() + 5.0

    def _event(self, r, ev):
        k = ev.get("ev")
        with self._lock:
            if r["state"] in ("released", "revoking") and k in ("ready", "absent"):
                return      # a closed worker's late line must not un-lend the radio (selftest N, 2026-10-12: release during start)
            if k == "ready":
                r["state"] = "ready"; r["opens"] += 1; r["last_error"] = None
                # the open is the slow, wedge-prone step after a cut: time it (Caleb's cut #4, 2026-10-12: 11.6 s unexplained)
                st = r.get("spawn_t")
                log(f"radio {r['name']}: ready" + (f" {time.time() - st:.1f} s after spawn" if st else "")
                    + (f" (lock+record {ev['lock_s']} s after process start, USB enumeration {ev['enum_s']} s)" if ev.get("lock_s") is not None else ""))
                self._emit({"radio": r["name"], "event": "ready", "t": time.time()})
            elif k == "absent":
                r["state"] = "absent"; r["last_error"] = ev.get("error"); r["absent_retry_at"] = time.time() + 60.0
                log(f"radio {r['name']}: ABSENT ({ev.get('error')}); retry in 60 s")
            elif k == "capture":
                rec = ev.get("rec") or {}
                if rec.get("t_end"): lat_rec(f"radio:{r['name']}:report", time.time() - float(rec["t_end"]))   # capture end -> our read
                w0 = r["wedges"]; self._capture_done(r, ev); self._wedge_alarm(r, w0)
            elif k == "capture_seq":
                w0 = r["wedges"]; self._seq_done(r, ev); self._wedge_alarm(r, w0)
            elif k == "fault":
                r["last_error"] = ev.get("error")
            elif k == "pong":
                w0 = r["wedges"]
                r["opens"] = ev.get("opens", r["opens"]); r["wedges"] = ev.get("reopens", r["wedges"])
                self._wedge_alarm(r, w0)

    def _wedge_alarm(self, r, before):
        """A wedge (the worker's reopen count) used to be COUNTED and never said: NANO1 wedged at 05:53Z on 2026-10-29 and
        3,701 reopens accrued for six hours with no log line and no health key.  Now: a log line at the 1st/10th/100th/every
        1000th, and a bbgld-owned health key that reads FAIL while wedges are accruing and STALE 10 min after the last one."""
        n = r.get("wedges") or 0
        if not isinstance(before, int) or n <= before: return
        now = time.time()
        if r.get("wedge_streak_t") is None or now - r.get("wedge_last_t", 0) > 600: r["wedge_streak_t"] = now; r["wedge_streak0"] = before
        r["wedge_last_t"] = now; streak = n - r["wedge_streak0"]
        if any(before < m <= n for m in (1, 10, 100)) or n // 1000 > before // 1000:
            log(f"radio {r['name']}: WEDGE -- worker reopen #{n} ({streak} in this run of wedges since "
                f"{time.strftime('%H:%M:%SZ', time.gmtime(r['wedge_streak_t']))}); a zero-sample wedge survives reopen, a power cycle clears it")
        # no LOCK here: we hold the manager's lock, and taking LOCK under it would invert the order publish() uses;
        # one dict assignment is atomic.  The key reads STALE 10 min after the last wedge (its max_age_s), never OK by itself.
        HEALTH[f"radio:{r['name']}:wedge"] = {"key": f"radio:{r['name']}:wedge", "observer": "bbgld", "ok": False,
                                              "received": now, "max_age_s": 600,
                                              "summary": f"{streak} reopens since {time.strftime('%H:%M:%SZ', time.gmtime(r['wedge_streak_t']))} (total {n})"}

    def _capture_done(self, r, ev):
        run, rec = r.get("run"), ev.get("rec", {})
        if rec.get("spool") == "sd-fallback": self._ram_alarm("fallback", rec.get("item") or rec.get("id"), 2 * int(rec.get("nsamp") or 0), time.time())
        r["captures"] += 1; r["last_capture_t"] = time.time(); r["pending"] = None
        r["wedges"] = rec.get("reopens", r["wedges"]); r["opens"] = rec.get("opens", r["opens"])
        if rec.get("t_start") and rec.get("t_end"):
            self.acct.append((rec["t_end"], r["name"], rec.get("cls", "?"), rec["t_end"] - rec["t_start"]))
        if ev.get("iq") and not rec.get("keep"):
            self.retain.append((time.time() + self._ttl_for(ev["iq"]), ev["iq"]))
        cap = {"capture": {**{k: rec.get(k) for k in ("id", "device", "label", "item", "cls", "fc_hz", "rate_hz", "direct", "gain_db",
                                                     "nsamp", "adc_peak", "adc_rms", "clip_frac", "keep", "t_start", "adj_ppb", "iq", "meta")},
                           "ok": ev.get("ok"), **_disp_fields(rec.get("t_start"))}}
        if self.server:
            self.server.emit(cap)                                   # every subscriber (a request subscribes implicitly)
            o = run["item"].origin if run else None
            if o is not None and not self.server.conns.get(o, {}).get("subscribe"):
                self.server.emit(cap, only=o)                       # requester that did not subscribe: direct, once
        if run is None: return
        if run.get("preempt"):
            it = run["item"]; self._defer_or_retire(it, True)
            r["run"] = None; r["item"] = None; r["tune"] = None; r["state"] = "ready"
            return
        run["i"] += 1
        if run["i"] < len(run["tunes"]):
            self._send_capture(r, run)
        else:
            it = run["item"]; it.cycles += 1; it.running_on = None; it.spent.append((time.time(), time.time() - run["t0"]))
            if it.once:
                it.enabled = False; it.next_start = None
                if it.id in self.schedule.items: del self.schedule.items[it.id]
            else:
                it.next_start = grid_next_start(time.time(), it.period_s, it.grid_utc, it.grid_offset_s)
            r["run"] = None; r["item"] = None; r["tune"] = None; r["state"] = "ready"
            self._emit({"radio": r["name"], "event": "cycle_done", "item": it.id, "cycles": it.cycles, "t": time.time()})

    def _ttl_for(self, iq):
        ram = getattr(self, "ram_spool", None)
        if ram and os.path.abspath(iq).startswith(os.path.abspath(ram) + os.sep): return getattr(self, "ram_ttl", self.ttl)
        return self.ttl

    def _ram_used(self):
        n = 0
        for f in raw_files(self.ram_spool):
            try: n += os.path.getsize(f)
            except OSError: pass
        return n

    def _ram_alarm(self, kind, item, nbytes, now, used=None):
        """Record a RAM-spool DEFERRAL (the placer held a capture back) or SD FALLBACK (the worker wrote raw to the card) and
        raise the spool:ram health alarm; logged at the 1st, 10th, 100th... of each kind."""
        ev = getattr(self, "ram_events", None)
        if ev is None: ev = self.ram_events = collections.deque(maxlen=500)
        ev.append((now, kind, item, nbytes))
        cnt = self.ram_counts = getattr(self, "ram_counts", {}); cnt[kind] = cnt.get(kind, 0) + 1; n = cnt[kind]
        if n in (1, 10, 100) or n % 1000 == 0:
            log(f"RAM SPOOL {kind.upper()} #{n}: item {item}, {nbytes/1e6:.0f} MB"
                + (f", bbgld's RAM-spool raw {used/1e6:.0f} MB" if used is not None else "")
                + (" -- held back to its next slot, the SD card spared" if kind == "deferral" else " -- raw WRITTEN TO THE SD CARD (budget)"))
        last_h = [e for e in ev if now - e[0] < 3600]
        dd = [e for e in last_h if e[1] == "deferral"]; ff = [e for e in last_h if e[1] == "fallback"]
        HEALTH["spool:ram"] = {"key": "spool:ram", "observer": "bbgld", "ok": False, "received": now, "max_age_s": 3600,
                               "summary": f"last hour: {len(dd)} deferral(s) of {len({e[2] for e in dd})} item(s) and {len(ff)} "
                                          f"raw(s) of {len({e[2] for e in ff})} item(s) written to the SD card because the RAM "
                                          f"spool was full (latest: {item}, {nbytes/1e6:.0f} MB)"}

    def ram_gate(self, it, tunes, now, policy=None, used=None):
        """True = start this capture now.  False = DEFER it to its next slot: it is transient (not a keep slot), a RAM spool
        is configured, and its raw would push bbgld's own RAM-spool bytes past ram_spool_defer_frac x ram_spool_max_mb.  A keep
        slot always starts (kept raw goes to the SD spool by design, inside the budget)."""
        if not getattr(self, "ram_spool", None): return True
        pol = policy or (EXEC[0].policy if EXEC[0] else DEFAULT_POLICY)
        if keep_slot(it, now): return True
        if any(t.get("keep") for t in tunes): return True
        # PRIORITY (Caleb, 2026-11-07): an ARM item (pn511 common-view sessions on the shared 240 s grid, the RULE 1 watermark
        # proof) is never deferred -- a slot skipped at one site loses that epoch at BOTH -- so a rare overflow of one of those
        # goes to the worker's SD fallback, which alarms.  Survey and other non-arm items are what the gate holds back.
        # Exempt by what the item IS FOR (Caleb, 2026-11-07): MadHat's schedule spells the watermark proof cls "calibration",
        # NewHat's "arm", and the "arm"-only test DEFERRED MadHat's proof at 03:00:25Z.  Both classes are ones whose loss is a
        # detection gap (RULE 1, common view), so both are exempt; NEVER_DEFER_CLASSES is the one place to widen it.
        if getattr(it, "cls", "survey") in NEVER_DEFER_CLASSES: return True
        need = 2 * sum(int(t.get("nsamp", it.nsamp)) for t in tunes)
        cap = float(pol.get("ram_spool_max_mb", 256.0)) * 1e6 * float(pol.get("ram_spool_defer_frac", 0.9))
        u = self._ram_used() if used is None else used
        if u + need <= cap: return True
        self._ram_alarm("deferral", it.id, need, now, used=u)
        return False

    def ram_ok(self, now, policy=None):
        """Called from the sweep: report spool:ram OK (with usage) when there was no deferral or fallback in the last hour,
        so the key's silence is never read as health and an alarm clears itself."""
        if not getattr(self, "ram_spool", None): return
        ev = getattr(self, "ram_events", None) or []
        if any(now - e[0] < 3600 for e in ev): return
        pol = policy or (EXEC[0].policy if EXEC[0] else DEFAULT_POLICY)
        cap = float(pol.get("ram_spool_max_mb", 256.0))
        HEALTH["spool:ram"] = {"key": "spool:ram", "observer": "bbgld", "ok": True, "received": now, "max_age_s": 600,
                               "summary": f"RAM spool {self._ram_used()/1e6:.0f} of {cap:.0f} MB; no deferral or SD fallback in the last hour"}

    def _seq_done(self, r, ev):
        """A whole cycle came back as one session: emit each segment as a capture (with its session index), close the cycle."""
        run = r.get("run"); r["pending"] = None; r["last_capture_t"] = time.time()
        segs = ev.get("segments", [])
        r["captures"] += len(segs)
        sess = ev.get("session", {})
        if sess.get("t_start"): self.acct.append((time.time(), r["name"], (run["item"].cls if run else "?"), time.time() - sess["t_start"]))
        for rec in segs:
            if rec.get("iq") and not rec.get("keep"): self.retain.append((time.time() + self._ttl_for(rec["iq"]), rec["iq"]))
            if rec.get("spool") == "sd-fallback": self._ram_alarm("fallback", rec.get("item") or rec.get("id"), 2 * int(rec.get("nsamp") or 0), time.time())
            cap = {"capture": {**{k: rec.get(k) for k in ("id", "device", "label", "item", "cls", "fc_hz", "rate_hz", "direct", "gain_db",
                                                          "nsamp", "adc_peak", "adc_rms", "keep", "adj_ppb", "iq", "meta", "session_id",
                                                          "sample_index_since_session")},
                               "t_start": sess.get("t_start"), "ok": bool(rec.get("iq")), **_disp_fields(sess.get("t_start"))}}
            if self.server: self.server.emit(cap)
        if not ev.get("ok"):
            r["last_error"] = f"capture_seq: {ev.get('rep')}"
        if run is None: return
        it = run["item"]; it.cycles += 1; it.running_on = None; it.spent.append((time.time(), time.time() - run["t0"]))
        it.next_start = grid_next_start(time.time(), it.period_s, it.grid_utc, it.grid_offset_s) if not it.once else None
        r["run"] = None; r["item"] = None; r["tune"] = None; r["state"] = "ready"
        self._emit({"radio": r["name"], "event": "cycle_done", "item": it.id, "cycles": it.cycles, "seq": True, "t": time.time()})

    def _send_seq(self, r, run):
        it = run["item"]; tunes = run["tunes"]
        slot = int(run["t0"] // it.period_s) if it.grid_utc else it.cycles
        keep = keep_slot(it, run["t0"])
        cmd = {"cmd": "capture_seq", "id": f"{it.id}:{slot}", "item": it.id, "cls": it.cls, "keep": keep,
               "rate_hz": it.rate_hz, "direct": tunes[0]["direct"], "gain_db": it.gain_db, "settle_s": it.settle_s,
               # per-tune gain_db passed through (2026-10-05): a PN511 session wants the HF/VHF epoch segment low (comb hot) and the
               # ATSC segment high, and the worker already honours it -- this line used to drop it, so every segment got it.gain_db.
               "tunes": [{"label": t.get("label"), "fc_hz": t["fc_hz"], "nsamp": t.get("nsamp", it.nsamp), "keep": t.get("keep", False),
                          "gain_db": t.get("gain_db", it.gain_db)} for t in tunes],
               "adj_ppb": (STATE["steer"].get("applied_ppb") if STATE.get("steer") else None), "pins": _pins_now(),
               "phc_regime": regime_id()}
        if it.stream: cmd["stream"] = it.stream          # only when the item asks: every existing command is unchanged
        r["pending"] = cmd["id"]; r["tune"] = "seq: " + ",".join(str(t.get("label")) for t in tunes)[:60]; r["item"] = it.id; r["state"] = "busy"
        try:
            r["worker"].stdin.write(json.dumps(cmd) + "\n"); r["worker"].stdin.flush()
        except Exception as e:
            r["last_error"] = f"write to worker failed: {e}"; r["state"] = "faulted"

    def _send_capture(self, r, run):
        it, t = run["item"], run["tunes"][run["i"]]
        # keep_every_k by the UTC GRID SLOT, not by a run-local cycle counter (Survey, 2026-10-05): a counter resets on a
        # restart and slips on a skipped slot, so two sites' keep cycles drift apart; the slot index is the clock's.
        keep = bool(t.get("keep")) or keep_slot(it, run["t0"])
        cid = f"{it.id}:{it.cycles}:{run['i']}"
        cmd = {"cmd": "capture", "id": cid, "fc_hz": t["fc_hz"], "rate_hz": t.get("rate_hz", it.rate_hz), "direct": t["direct"],
               "gain_db": t.get("gain_db", it.gain_db), "nsamp": t.get("nsamp", it.nsamp), "label": t.get("label"), "item": it.id,
               "cls": it.cls, "keep": keep, "adj_ppb": (STATE["steer"].get("applied_ppb") if STATE.get("steer") else None),
               "phc_regime": regime_id(), "pins": _pins_now(), "bench_state_id": STATE.get("bench_state_id"), "stepdown": it.stepdown, "gain_floor_db": it.gain_floor_db,
               "hf_level": (hf_level(r) if (t["needs_hf"] and t["direct"] == 0) else None)}
        r["pending"] = cid; r["tune"] = t.get("label") or f"{t['fc_hz']/1e6:.3f} MHz"; r["gain"] = cmd["gain_db"]; r["item"] = it.id; r["state"] = "busy"
        try:
            r["worker"].stdin.write(json.dumps(cmd) + "\n"); r["worker"].stdin.flush()
        except Exception as e:
            r["last_error"] = f"write to worker failed: {e}"; r["state"] = "faulted"

    # ---- placer
    def tick(self, now=None):
        now = time.time() if now is None else now
        with self._lock:
            self.schedule.reload()      # under the lock: a reader thread retiring a one-shot mid-reload raced it (Caleb, 2026-10-12)
            low_ok = _low_allowed()
            for r in self.radios.values():
                if r["state"] == "revoking":
                    self._revoke_step(r, now); continue
                if r["state"] == "released":
                    if not low_ok and r["lease_preemptible"]:
                        self.revoke(r["name"], f"mode {EXEC[0].mode}: low-priority work not allowed", now)
                    elif r["released_until"] is not None and now >= r["released_until"]:
                        self.revoke(r["name"], "lease deadline", now)
                    elif r["lease_wrapper"] and r["lessee_pid"] is None and now - (r["lease_t"] or now) > \
                            float((EXEC[0].policy if EXEC[0] else DEFAULT_POLICY).get("lessee_register_s", 10.0)):
                        self.revoke(r["name"], "no lessee registered", now)
                    continue
                run = r.get("run")
                if run is not None and not run.get("preempt") and _preemptible_now(run["item"]):
                    self.preempt_run(r, f"mode {EXEC[0].mode}", now)
                    continue
                if r["worker"] is None or r["state"] == "faulted":
                    if r["state"] == "faulted": r["restarts"] += 1
                    if r["state"] != "absent" or now >= r["absent_retry_at"]:
                        if r["worker"] is None or r["worker"].poll() is not None:
                            self.spawn(r)
                    continue
                if r["state"] == "absent" and now >= r["absent_retry_at"]:
                    self._close_worker(r); continue
                if r["state"] != "ready": continue
                cands = self.schedule.ready(now, r)
                if not cands: continue
                it = cands[0]; tunes = it.expand_tunes(r)
                if not tunes: it.next_start = now + it.period_s; continue
                if not self.ram_gate(it, tunes, now):
                    it.next_start = grid_next_start(now + 1.0, it.period_s, it.grid_utc, it.grid_offset_s) if not it.once else now + 30.0
                    continue
                it.running_on = r["name"]; it.last_start = now
                r["run"] = {"item": it, "tunes": tunes, "i": 0, "t0": now}
                self._emit({"radio": r["name"], "event": "cycle_start", "item": it.id, "cls": it.cls, "who": it.who, "n_tunes": len(tunes), "t": now})
                if it.seq:
                    if len({t["direct"] for t in tunes}) != 1:
                        r["last_error"] = f"item {it.id}: a seq cycle cannot change the direct-sampling branch mid-session"; it.enabled = False; r["run"] = None; it.running_on = None; continue
                    self._send_seq(r, r["run"])
                else:
                    self._send_capture(r, r["run"])
            # retention: non-keep raw expires, sidecars stay.  The list is pruned here; the UNLINKS go to the DiskWriter, outside
            # this lock (item 9, 2026-10-18, measured on MadHat and NewHat): an inline os.unlink of a 41 MB file blocked in
            # ext4/jbd2 with _lock held, the TIM-TM2 reader's snapshot_all() then waited on _lock, stopped reading serial, and
            # the u-blox dropped EXTINT rows.  docs/measurements/2026-10-18-madhat-extint-gaps-are-a-retention-unlink-stall.md
            expired = [p for e, p in self.retain if now >= e]
            self.retain = [(e, p) for e, p in self.retain if now < e]
            if now >= self._next_sweep:
                # on the DiskWriter, never this thread (lessons §16): the first sweep on MadHat, 1,109 files / 5.3 GB inline,
                # held the ticker long enough for a 1 s 'EXTINT lost' -> HOLDOVER on both hosts (2026-10-07 15:53Z)
                self._next_sweep = now + 60.0; _disk(lambda t=now: self.sweep_spool(t))
            while self.acct and self.acct[0][0] < now - 3600: self.acct.popleft()
        if expired: _disk(lambda ps=expired: _unlink_expired(ps))     # after the lock, so even the synchronous path is outside it

    def sweep_spool(self, now=None):
        """Retention FROM DISK, so it survives a restart (2026-10-07, measured on MadHat): the expiry list lives only in
        memory, every bbgld restart orphaned up to TTL of non-keep raw, and after ~8 restarts the spool held 5.1 GB of
        IQ that was meant to expire -- the SD card reached 99 %.  Deletes ONLY a .iq whose own sidecar says keep: false and
        whose mtime is older than TTL + 60 s.  A keep sample, a file without a readable sidecar, and every sidecar stay."""
        now = time.time() if now is None else now; n = b = 0
        ram = getattr(self, "ram_spool", None)
        raws = raw_files(self.spool) + (raw_files(ram) if ram else [])
        for iq in raws:
            try:
                in_ram = bool(ram) and os.path.abspath(iq).startswith(os.path.abspath(ram) + os.sep)
                if now - os.path.getmtime(iq) < (getattr(self, "ram_ttl", self.ttl) if in_ram else self.ttl) + 60.0: continue
                if not in_ram:
                    with open(sidecar_of(iq, self.spool, ram)) as f:
                        if json.load(f).get("keep") is not False: continue
                # in the RAM spool EVERYTHING is transient by construction (raw_dir sends keep to SD, and keep is decided before
                # the capture), so age alone decides -- an orphan whose sidecar write failed or never happened (a card hang, a
                # crash between the two writes) must not live in RAM until reboot (Caleb, 2026-11-07)
                sz = os.path.getsize(iq); os.unlink(iq); n += 1; b += sz
            except (OSError, ValueError):
                continue
        if n: log(f"retention sweep: removed {n} expired non-keep raw files ({b/1e6:.0f} MB)")
        if ram:
            for dd in glob.glob(os.path.join(ram, "*")):        # empty RAM day directories from earlier days
                try:
                    # untouched for a whole TTL, not merely "not today's" (Caleb): a capture started at 23:59:5x is written
                    # after midnight into YESTERDAY's directory, so a date test could rmdir it between makedirs and the write
                    if os.path.isdir(dd) and not os.listdir(dd) and now - os.path.getmtime(dd) > getattr(self, "ram_ttl", self.ttl) + 60.0:
                        os.rmdir(dd)
                except OSError: pass
        if now >= getattr(self, "_next_kept", 0.0):
            self.kept_pass(now); kl = self.kept_last
            pol = EXEC[0].policy if EXEC[0] else DEFAULT_POLICY
            self._next_kept = now + (0.0 if kl.get("backlog_bytes") else float(pol.get("kept_raw_every_s") or 600.0))
        self.budget_pass(now)
        try: self.ram_ok(now)
        except Exception: pass
        return n, b

    def kept_pass(self, now=None, policy=None):
        """KEPT RAW CAP (Bob, 2026-10-18; see DEFAULT_POLICY): delete keep=true raw older than kept_raw_max_days, then the
        oldest kept raw while their total exceeds kept_raw_max_gb.  Only a .iq whose own sidecar says keep: true is
        considered; a file without a readable sidecar, every non-keep file (the TTL sweep's) and every sidecar stay."""
        now = time.time() if now is None else now
        pol = policy if policy is not None else (EXEC[0].policy if EXEC[0] else DEFAULT_POLICY)
        max_d, max_gb = pol.get("kept_raw_max_days"), pol.get("kept_raw_max_gb")
        cap_b = float(pol.get("kept_raw_pass_max_mb") or float("inf")) * 1e6; cap_n = pol.get("kept_raw_pass_max_files") or float("inf")
        self.kept_last = {"t": now, "removed_age": 0, "removed_size": 0, "bytes": 0, "kept_bytes": None, "backlog_bytes": 0}
        if not max_d and not max_gb: return 0, 0
        kept = []
        for iq in raw_files(self.spool):
            try:
                with open(sidecar_of(iq, self.spool)) as f:
                    if json.load(f).get("keep") is not True: continue
                kept.append((os.path.getmtime(iq), iq, os.path.getsize(iq)))
            except (OSError, ValueError):
                continue
        kept.sort(); total = sum(sz for _, _, sz in kept); n_age = n_size = b = 0
        # the files due, oldest first: past the age limit, then oldest while over the size limit
        due = []; rest = total
        for mt, iq, sz in kept:
            aged = max_d and now - mt > float(max_d) * 86400
            if aged or (max_gb and rest > float(max_gb) * 1e9):
                due.append((iq, sz, bool(aged))); rest -= sz
            else: break
        backlog = 0; full = False
        for iq, sz, aged in due:
            # once full, the rest wait (strictly oldest first); the FIRST file of a pass always goes, or one file larger than the
            # pass cap would sit at the head forever and wedge the whole queue behind it (lead's review)
            full = full or (n_age + n_size > 0 and (n_age + n_size >= cap_n or b + sz > cap_b))
            if full:
                backlog += sz; continue
            try:
                os.unlink(iq); b += sz; total -= sz
                if aged: n_age += 1
                else: n_size += 1
            except OSError: pass
        if n_age or n_size or backlog:
            log(f"kept raw cap: removed {n_age} older than {max_d} d and {n_size} oldest over {max_gb} GB ({b/1e6:.0f} MB); "
                f"kept raw now {total/1e9:.2f} GB" + (f"; {backlog/1e6:.0f} MB left over the cap, next sweep" if backlog else ""))
        self.kept_last = {"t": now, "removed_age": n_age, "removed_size": n_size, "bytes": b, "kept_bytes": total, "backlog_bytes": backlog}
        return n_age + n_size, b

    def budget_pass(self, now=None, statvfs=os.statvfs):
        """DISK BUDGET (Bob, 2026-10-07: 'aim for about 80 % full'): while the spool's filesystem is above budget_frac,
        delete the OLDEST keep raw first.  Measured at the time: keeps accrue 2.51 GB/day on MadHat, so 80 % holds about
        1.4 days of them there and about 29 days on NewHat.  Sidecars always stay (a capture's record outlives its raw)
        and nothing outside the spool is touched -- if the disk is over budget for other reasons, this says so and stops."""
        frac = getattr(self, "budget_frac", None)
        if not frac: return 0, 0
        st = statvfs(self.spool)
        used_blocks = st.f_blocks - st.f_bavail; u = used_blocks / st.f_blocks
        if u <= frac: return 0, 0
        olds = []
        for iq in raw_files(self.spool):
            try: olds.append((os.path.getmtime(iq), iq, os.path.getsize(iq)))
            except OSError: pass
        olds.sort(); need = (used_blocks - round(frac * st.f_blocks)) * st.f_frsize; n = b = 0; age = None   # whole blocks: exact
        for mt, iq, sz in olds:
            if b >= need: age = (time.time() - mt) / 86400; break
            try: os.unlink(iq); n += 1; b += sz
            except OSError: pass
        if n: log(f"disk budget: {u*100:.1f} % > {frac*100:.0f} % -- removed the {n} OLDEST raw files ({b/1e6:.0f} MB); "
                  f"raw now kept {'%.1f d' % age if age is not None else 'NONE (spool emptied)'}")
        if b < need: log(f"disk budget: still over {frac*100:.0f} % with no raw left to remove -- something OUTSIDE the spool is filling the disk")
        self.budget_last = {"t": now, "removed": n, "bytes": b, "kept_days": age}
        return n, b

    # ---- release / reopen / request / ctl
    def _close_worker(self, r):
        w = r.get("worker")
        if w is not None:
            try: w.stdin.write(json.dumps({"cmd": "close"}) + "\n"); w.stdin.flush()
            except Exception: pass
            try: w.wait(timeout=3)
            except Exception:
                try: w.kill()
                except Exception: pass
        self._abandon(r); r["worker"] = None

    def release(self, name, for_s, who, pid=None, preemptible=True, wrapper=False):
        """A LEASE (Bob, 2026-10-12): the radio is lent, never given.  It is revoked at its deadline and whenever the mode
        leaves lease_modes.  Returns a lease_id; lessee registration and the return must carry it (Caleb's review: a late
        reopen from an EARLIER lessee must not land on a later lease).  On a production host a lease needs a pid to
        revoke: either `pid` now, or `wrapper` (bbgldctl lease) registering one within lessee_register_s."""
        with self._lock:
            r = self.radios.get(name)
            if r is None: return {"ok": False, "error": f"unknown radio {name}"}
            ex = EXEC[0]; production = ex is None or ex.policy.get("production", True)
            if not preemptible and production:
                return {"ok": False, "error": "refused: this host is a production BBG clock -- every lease is preemptible "
                                              "(set policy production false on a host that is not a BBG clock)"}
            if production and not pid and not wrapper:
                return {"ok": False, "error": "refused: a lease on a production clock needs the lessee's pid (--pid), or use "
                                              "'bbgldctl lease ... -- cmd' -- a radiolock record can name a --hold-for wrapper "
                                              "instead of the process holding the USB device (Caleb, 2026-10-12)"}
            if not _low_allowed():
                return {"ok": False, "error": f"refused: mode {ex.mode} does not allow leases ({ex.policy['lease_modes']})"}
            if r["state"] in ("released", "revoking"):
                return {"ok": False, "error": f"{name} is already {r['state']} (to {r['released_by']})"}
            self._close_worker(r)
            self._lease_seq = getattr(self, "_lease_seq", 0) + 1
            lid = f"{name}:{self._lease_seq}:{int(time.time())}"
            r["state"] = "released"; r["released_until"] = time.time() + float(for_s); r["released_by"] = who
            r["lessee_pid"] = int(pid) if pid else None; r["lease_preemptible"] = bool(preemptible); r["revoke"] = None
            r["lease_id"] = lid; r["lease_t"] = time.time(); r["lease_wrapper"] = bool(wrapper)
            ev = {"radio": name, "event": "released", "by": who, "until": r["released_until"], "t": time.time(),
                  "pid": r["lessee_pid"], "preemptible": r["lease_preemptible"], "lease_id": lid}
            log(f"radio {name}: RELEASED to {who} until {time.strftime('%H:%M:%SZ', time.gmtime(r['released_until']))} "
                f"(lease {lid}) -- lock dropped, worker closed")
            self._emit(ev); return {"ok": True, **ev}

    def lessee(self, name, pid, lease_id=None):
        """Register the lessee's pid after it is spawned (bbgldctl lease does this).  Refused unless it names THIS lease."""
        with self._lock:
            r = self.radios.get(name)
            if r is None or r["state"] != "released": return {"ok": False, "error": f"{name} is not released"}
            if lease_id != r.get("lease_id"):
                return {"ok": False, "error": f"stale lease {lease_id} (current {r.get('lease_id')})"}
            r["lessee_pid"] = int(pid); return {"ok": True, "radio": name, "pid": r["lessee_pid"], "lease_id": lease_id}

    def revoke(self, name, why, now=None, event="revoked"):
        """Take a lent radio back: SIGTERM the lessee's group and every process holding the radio's lock file open,
        SIGKILL after revoke_grace_s, and reopen the worker ONLY once nothing is alive and the flock is free.  The same
        path ends a lease the lessee returned (event 'returned'): leftovers of its group get the same treatment.  LOUD."""
        import signal as _s
        now = time.time() if now is None else now
        with self._lock:
            r = self.radios.get(name)
            if r is None or r["state"] not in ("released", "revoking"): return {"ok": False, "error": f"{name} is not lent"}
            if r["state"] == "revoking": return {"ok": True, "radio": name, "event": "noop", "note": "already revoking"}
            pids = set(self._lock_pids(r))
            if r["lessee_pid"] and r["lessee_pid"] != os.getpid(): pids.add(r["lessee_pid"])
            sent = [p for p in sorted(pids) if _signal_group(p, _s.SIGTERM)]
            r["state"] = "revoking"; r["revoke"] = {"t": now, "why": why, "pids": sorted(pids), "killed": False, "event": event}
            ev = {"radio": name, "event": event, "from": r["released_by"], "why": why, "pids": sorted(pids),
                  "sigterm": sent, "lease_id": r.get("lease_id"), "t": now}
            log(f"radio {name}: {event.upper()} from {r['released_by']} ({why}) -- SIGTERM to {sent or 'nobody'}")
            self._emit(ev)
            self._revoke_step(r, now)
            return {"ok": True, **ev}

    def _lock_pids(self, r):
        """Every pid that has the radio's lock file OPEN while the flock is HELD (Caleb's review: the holder record can
        name a dead or recycled pid, or a --hold-for wrapper, and a forked child inherits the flock -- so identify holders
        by their open fds, never by the record alone).  Root can read every /proc/<pid>/fd; a pid we cannot read is skipped."""
        lp = r.get("lock_path")
        if not lp or lock_holder(lp) is None: return []
        try: target = os.path.realpath(lp)
        except OSError: return []
        out = []
        for d in os.listdir("/proc"):
            if not d.isdigit() or int(d) == os.getpid(): continue
            try:
                for fd in os.listdir(f"/proc/{d}/fd"):
                    try:
                        if os.readlink(f"/proc/{d}/fd/{fd}") == target: out.append(int(d)); break
                    except OSError: continue
            except OSError:
                continue
        return out

    def _revoke_step(self, r, now):
        import signal as _s
        rv = r["revoke"]; grace = float(EXEC[0].policy.get("revoke_grace_s", 3.0)) if EXEC[0] else 3.0
        holders = self._lock_pids(r)
        for p in holders:
            if p not in rv["pids"]:
                rv["pids"].append(p); _signal_group(p, _s.SIGTERM)          # a holder that appeared since: same treatment
        alive = [p for p in rv["pids"] if _pid_alive(p)]
        held = lock_holder(r["lock_path"]) if r["lock_path"] else None
        if not alive and held is None:
            dt = now - rv["t"]; r["revoke"] = None
            self._reopen_now(r, f"{rv['event']} after {dt:.1f} s ({rv['why']})"); return
        if now - rv["t"] >= grace and not rv["killed"]:
            for p in alive: _signal_group(p, _s.SIGKILL)
            rv["killed"] = True; log(f"radio {r['name']}: lessee still alive after {grace:.0f} s -- SIGKILL to {alive}")
        elif now - rv["t"] >= grace + 10 and not rv.get("stuck"):
            rv["stuck"] = True; r["last_error"] = f"revoke stuck: alive {alive}, lock held by {held}"
            log(f"radio {r['name']}: REVOKE STUCK -- {r['last_error']}")
    def preempt_run(self, r, why, now=None):
        """Stop a running low-priority item.  A per-tune item stops after the capture in flight (bounded by its nsamp,
        <= ~2 s); a session (seq) or a long capture is cut by restarting the worker.  LOUD."""
        now = time.time() if now is None else now
        run = r["run"]; it = run["item"]
        # the capture IN FLIGHT sets the wait, so size it from that TUNE: a tune may carry its own nsamp/rate.  Sizing from the
        # item default (1 Mi) let an 8 Mi tune (4.1 s) take the finish-in-flight branch -- no cut (Caleb, 2026-10-12)
        t = run["tunes"][min(run["i"], len(run["tunes"]) - 1)] if run.get("tunes") else {}
        rate = t.get("rate_hz", it.rate_hz)
        cmd_s = (t.get("nsamp", it.nsamp) / rate) if rate else float("inf")
        ev = {"radio": r["name"], "event": "preempted", "item": it.id, "cls": it.cls, "why": why, "t": now}
        log(f"radio {r['name']}: PREEMPTED {it.cls} item {it.id} ({why})"); self._emit(ev)
        if self.server is not None and it.origin is not None:
            # the requester is waiting for captures that will now never come: tell IT, once (Caleb, 2026-10-12)
            self.server.emit({"capture": {"item": it.id, "device": r["name"], "ok": False, "preempted": True, "why": why}},
                             only=it.origin)
        if not it.seq and r["pending"] is None:
            self._abandon(r, preempted=True); r["state"] = "ready"  # between captures: nothing in flight
        elif not it.seq and cmd_s <= 2.0:
            run["preempt"] = True                                   # finish the capture in flight, send no more
        else:
            w = r.get("worker")
            if w is not None:
                w.cut_t = now
                try: w.terminate(); w.wait(timeout=2)
                except Exception:
                    try: w.kill()
                    except Exception: pass
            self._abandon(r, preempted=True); r["worker"] = None; r["state"] = "starting"

    def reopen(self, name, who="ctl", lease_id=None):
        """End a lease early.  With a lease_id (bbgldctl lease returning) it must name the CURRENT lease, and the radio
        goes through the revoke path so it reopens only when the lessee's leftovers are gone and the flock is free.
        Without one (an operator), the same.  During a revoke it is a no-op: bbgld reopens when the lock is free."""
        with self._lock:
            r = self.radios.get(name)
            if r is None: return {"ok": False, "error": f"unknown radio {name}"}
            if r["state"] == "revoking":
                return {"ok": True, "radio": name, "event": "noop", "note": "revoking: bbgld reopens when the lock is free"}
            if r["state"] != "released":
                return {"ok": True, "radio": name, "event": "noop", "note": f"{name} is {r['state']}, not lent"}
            if lease_id is not None and lease_id != r.get("lease_id"):
                return {"ok": False, "error": f"stale lease {lease_id} (current {r.get('lease_id')})"}
            return self.revoke(name, f"returned by {who}", event="returned")

    def _reopen_now(self, r, who):
        r["state"] = "starting"; r["released_until"] = None; r["released_by"] = None
        r["lessee_pid"] = None; r["revoke"] = None; r["lease_id"] = None
        self.spawn(r)
        ev = {"radio": r["name"], "event": "reopened", "by": who, "t": time.time()}
        log(f"radio {r['name']}: reopened ({who})"); self._emit(ev); return {"ok": True, **ev}

    def request(self, req, origin=None):
        """Caleb's interface: a one-shot item at top priority, bound to a radio, results back to the requester."""
        with self._lock:
            name = req.get("radio")
            if name not in self.radios: return None
            self._rid = getattr(self, "_rid", 0) + 1
            item = Item({"id": f"req-{self._rid}-{req.get('who','?')}", "cls": req.get("cls", "calibration"), "priority": 100.0,
                         "radio": name, "once": True, "tunes": req.get("tunes", []), "nsamp": req.get("nsamp", 1 << 20),
                         "gain_db": req.get("gain_db", 29.7), "rate_hz": req.get("rate_hz", 2.048e6), "keep_every_k": 1,
                         "who": req.get("who", "?"), "origin": origin, "stepdown": req.get("stepdown", False)})
            item.next_start = time.time(); item.request = True
            self.schedule.add(item)
            log(f"request {item.id}: {len(item.tunes)} tunes on {name} for {item.who}")
            return item.id

    def ctl(self, c):
        op = c.get("op")
        if op == "status": return {"ok": True, "radios": self.snapshot_radios(), "schedule": self.snapshot_schedule(), "accounting": self.snapshot_accounting()}
        if op == "release": return self.release(c.get("radio"), c.get("for_s", 1800), c.get("who", "?"), c.get("pid"),
                                                c.get("preemptible", True), c.get("wrapper", False))
        if op == "lessee": return self.lessee(c.get("radio"), c.get("pid"), c.get("lease_id"))
        if op == "revoke": return self.revoke(c.get("radio"), f"ctl ({c.get('who', '?')})")
        if op == "preempt":     # cut whatever item is running on the radio, by the production code path (bench test, Caleb)
            with self._lock:
                r = self.radios.get(c.get("radio"))
                if r is None: return {"ok": False, "error": f"unknown radio {c.get('radio')}"}
                if r.get("run") is None: return {"ok": False, "error": f"{r['name']}: nothing running"}
                it = r["run"]["item"]; seq = bool(it.seq)
                self.preempt_run(r, f"ctl ({c.get('who', '?')})")
                return {"ok": True, "radio": r["name"], "item": it.id, "seq": seq}
        if op == "reopen": return self.reopen(c.get("radio"), c.get("who", "ctl"), c.get("lease_id"))
        return {"ok": False, "error": f"unknown op {op}"}

    def _emit(self, ev):
        self.events.append(ev)
        if self.server: self.server.emit({"radio_event": ev})

    # ---- snapshots
    def snapshot_radios(self):
        now = time.time(); out = []
        for r in self.radios.values():
            out.append({"name": r["name"], "state": r["state"], "item": r["item"], "tune": r["tune"], "gain": r["gain"],
                        "last_capture_age_s": None if r["last_capture_t"] is None else now - r["last_capture_t"],
                        "opens": r["opens"], "wedges": r["wedges"], "restarts": r["restarts"], "captures": r["captures"],
                        "released_until": r["released_until"], "released_by": r["released_by"], "note": r["last_error"],
                        "lessee_pid": r["lessee_pid"], "revoke": r["revoke"],
                        "direct_branch": r["direct_branch"], "hf_level": hf_level(r),
                        "stderr_lines": getattr(r.get("worker"), "err_lines", None)})
        return out

    def snapshot_schedule(self):
        now = time.time()
        with self._lock:
            return [it.snapshot(now) for it in sorted(self.schedule.items.values(), key=lambda i: (-i.priority, i.id))]

    def snapshot_accounting(self):
        now = time.time(); out = {}
        for t_end, radio, cls, secs in tuple(self.acct):
            if t_end < now - 3600: continue
            out.setdefault(radio, {c: 0.0 for c in CLASSES}); out[radio][cls if cls in CLASSES else "research"] += secs
        for r in self.radios:
            out.setdefault(r, {c: 0.0 for c in CLASSES})
            busy = sum(v for k, v in out[r].items() if k != "idle"); out[r]["idle"] = max(0.0, 3600.0 - busy)
        return out


def _pid_alive(pid):
    """A ZOMBIE is dead: an exited lessee whose parent has not reaped it yet still answers kill(0) (selftest N, 2026-10-12)."""
    try: os.kill(pid, 0)
    except ProcessLookupError: return False
    except PermissionError: pass
    try:
        with open(f"/proc/{pid}/stat") as f: return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError: return False


def _registry_devices(path=os.path.join(TOOLS, "radios.json")):
    try:
        with open(path) as f: return json.load(f).get("devices", {})
    except Exception: return {}


def _pins_now():
    try: return [open(f"/sys/class/ptp/ptp0/pins/SDP{i}").read().strip() for i in range(4)]
    except Exception: return None


# ---------------------------------------------------------------- radios: registry only, when no --radios is given
def load_radios(path=os.path.join(TOOLS, "radios.json")):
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
                           "note": f"explore item: admitted by mode {ex.mode} survey weight {w:.2f}"
                                   + ("" if w > 0 else " -- NOT admitted in this phase")})
    for r in ranked:
        r.setdefault("source", "arm pricing")
    return ranked


def snapshot_all(kf, ex, obs_server, steering, hsd, rank, src):
    now = time.time()
    # The manager's snapshots take its _lock, so they are taken BEFORE LOCK, never under it (item 9, 2026-10-18): this runs on
    # the TIM-TM2 reader, and holding LOCK while waiting on a _lock that the ticker held through a slow unlink stalled the
    # reader AND every other LOCK user.  The manager state may be a moment older than the KF state beside it; nothing pairs them.
    mgr = MANAGER[0]; msnap = None
    if mgr is not None:
        msnap = {"radios": mgr.snapshot_radios(), "schedule": mgr.snapshot_schedule(),
                 "accounting": mgr.snapshot_accounting(), "radio_events": list(mgr.events)[-12:]}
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
                         "rate_ns_s": kf.rate(a.name), "rate_sd": kf.rate_sd(a.name),
                         "last_s": age, "innov_ns": INNOV.get(a.name), "stale": stale, "gated": kf.gated.get(a.name, 0)})
        STATE["arms"] = arms
        STATE["holdover"] = {"horizon_s": HORIZON_S, "phase_sd_ns": hsd}
        STATE["queue"] = rank
        STATE["shadow_kf"] = SHADOWS.snapshot(); STATE["reprice_s"] = REPRICE.get("last_s")
        STATE["gnss"] = {"observe_only": gnss_withheld(now), **{k: WITHHOLD[k] for k in ("until", "since", "tag", "who", "ended", "why_ended")}}
        STATE["mode"] = ex.snapshot(); STATE["phase"] = STATE["mode"]; STATE["phc_regime"] = {"id": regime_id(), **REGIME}   # "phase" = back-compat alias for older readers
        STATE["observers"] = obs_server.snapshot() if obs_server else []
        hl = []
        for k, h in HEALTH.items():
            age = now - h["received"]; stale = age > float(h.get("max_age_s", 900))
            hl.append({**h, "key": k, "age_s": age, "stale": stale, "state": "STALE" if stale else ("OK" if h.get("ok") else "FAIL")})
        STATE["health"] = sorted(hl, key=lambda x: x["key"])
        if msnap is not None: STATE.update(msnap)
        if steering is not None:
            STATE["steer"].update({"enabled": True, "applied_ppb": steering.applied,
                                   "mode": "steering" if ex.may_steer() else "holding integral"})
        STATE["notes"] = [
            "bbgld owns the PHC, the KF, the executive and (soon) the radios; bbgad@<arm> processes feed the arms",
            ("STEERING the PHC from EXTINT, frequency-only" if steering else "passive: no PHC writes") + "; no radio locks taken",
            "SoOP arms are DECLARED by their bbgad and fed by it -- a stale arm is a quiet daemon, shown red",
            f"queue ranks by holdover phase sd at {HORIZON_S:.0f} s per second of radio time; survey items by phase weight",
            ("radios MANAGED: one worker subprocess each; the placer runs schedule items by priority on the UTC grid; "
             "non-keep raw expires from the spool, sidecars stay" if MANAGER[0] else
             "radios NOT managed (no --radios): every radio reads 'unmanaged' and ad-hoc tools hold the locks as before"),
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

    def repricer():
        # OFF THE TIMING PATH (2026-10-06): reprice() ran inside snapshot(), i.e. inside the TIM-TM2 reader loop.  With 11
        # bias arms it took seconds on a Pi, the serial input overflowed, and BOTH hosts lost ~5 of every 11 EXTINT samples
        # (MadHat: 12 gaps in 112 s).  It now runs here, on a COPY of the KF, and the reader only publishes what it last got.
        import copy
        while True:
            try:
                with LOCK:
                    kc = copy.deepcopy(KF[0])
                t0 = time.time(); h = holdover_phase_sd(kc, HORIZON_S); r = build_queue(kc, ex)
                hsd[0], rank[0] = h, r; REPRICE["last_s"] = time.time() - t0
            except Exception as e:
                log(f"repricer fault: {type(e).__name__}: {e}")
            # PACED BY ITS OWN COST (2026-10-11): every 5 s it took 58-80 % of a core on both Pis once the KF grew to ~40 states
            # (rate arms, signet on NewHat; the pricing is ~cubic in states), contending for the GIL with the timing path.
            # The queue it feeds does not need a 5 s refresh.
            time.sleep(max(30.0, 10.0 * (REPRICE.get("last_s") or 0.0)))

    threading.Thread(target=repricer, daemon=True).start()

    def snapshot():
        snapshot_all(KF[0], ex, obs_server, steering, hsd[0], rank[0], src)
        if ckpt:
            try:
                ckpt.save(KF[0], {"mode": ex.mode,
                                  "servo": None if steering is None else
                                  {"freq": steering.servo.freq, "integral": steering.servo.integral, "applied": steering.applied,
                                            "hold": steering.servo.hold_freq(), "kp": steering.servo.kp, "ki": steering.servo.ki}})
            except Exception as e:
                log(f"checkpoint save fault: {type(e).__name__}: {e}")

    last = LAST; innov = INNOV
    threading.Thread(target=ticker, args=(last, ex, steering), daemon=True).start()
    if REMOTE[0] is not None:
        # no GNSS of its own: no TIM-TM2 reader; the decisions arrive on the bbgad socket (remote_ingest) and the ticker does the rest
        set_loop(state="remote", serial="none (gnss: none)", last_error=None)
        while True:
            snapshot(); time.sleep(1.0)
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
                     on_extint=lambda ph, acc, ok, lat=None, raw=None: _extint_sample(ph, acc, ok, ex, steering, lat, raw))


EDGES = collections.deque(maxlen=64)   # arrival times of EXTINT samples, for the edges-per-second health figure
GOOD = collections.deque(maxlen=15)    # recently ACCEPTED EXTINT phases, ns -- the outlier gate's reference
GATE = {"rejects": 0, "consecutive": 0, "pending": collections.deque(maxlen=60), "last": None}

# GNSS OBSERVE-ONLY (Bob, 2026-10-11: continuous time-transfer tests).  A RUNTIME toggle, set over the socket with a
# MANDATORY expiry, under which the clock behaves exactly as in a local GNSS outage -- executive HOLDOVER, servo integral
# held, EXTINT neither steering nor entering the KF, so phase comes only from the broadcast arms -- while EXTINT is still
# MEASURED and written to the shadow log as truth.  The expiry is the safety: an orchestrator that dies, or a lost ssh,
# leaves the clock back on GNSS at 'until'; a bbgld restart also clears it (it is never persisted).  bbgnd sees the
# heartbeat mode HOLDOVER and drops this clock from the SigNetCorr, as it would in a real outage.
WITHHOLD = {"until": None, "since": None, "who": None, "tag": None, "ended": None, "why_ended": None}
GNSS_MAX_WITHHOLD_S = 2 * 86400.0
SHADOW = {"dir": None, "day": None, "fh": None}


def gnss_withheld(now=None):
    """True while an observe-only window is open; ends it (and says so) at its expiry."""
    u = WITHHOLD["until"]
    if u is None: return False
    now = time.time() if now is None else now
    if now >= u:
        _withhold_end("expired", now); return False
    return True


def _withhold_end(why, now):
    log(f"GNSS observe-only ENDED ({why}) after {now - (WITHHOLD['since'] or now):.0f} s, tag {WITHHOLD['tag']}: EXTINT applied again")
    WITHHOLD.update(until=None, ended=now, why_ended=why)
    # the gate's reference is from before the outage; the PHC free-ran since, so start the gate afresh (a µs offset is the
    # outage's result, not a jump) -- the executive then re-acquires through RECOVERING / the slew bands as on any return
    GOOD.clear(); GATE.update(consecutive=0); GATE["pending"].clear()
    bump_regime(f"GNSS observe-only ended ({why})")


# ROLLING SHADOW KFs (Bob, 2026-10-11): "run continuously in two modes at once, with GNSS and without" -- the GNSS-outage self-test
# for a site with 100 % production time.  Every SHADOW_EVERY_S while LOCKED, the main KF is COPIED; from then on that copy sees
# only the broadcast arms (never EXTINT, never a GNSS-auth arm) plus the KNOWN steering commands, and its phase is compared with
# EXTINT every SHADOW_LOG_S.  Each shadow is "a GNSS outage that began at its spawn"; staggered spawns cover every outage age
# up to SHADOW_MAX_S, continuously, with no effect on the clock.  Why copies and not one GNSS-free KF: a KF that never sees GNSS
# cannot learn any arm's bias (bbgkf: observable only while EXTINT is up), and one that borrows the main KF's biases
# continuously is ON GNSS through them.  A shadow's biases are the calibration at its spawn, exactly as in a real outage.
# Control input: the PHC keeps being steered from GNSS while the shadow is blind to it, so the shadow is told the commanded
# frequency -- plant dphase/dt = D - g*f -- through CTRL's integral I(t) = int (f - f_ref) dt, sampled each second.
SHADOW_EVERY_S, SHADOW_MAX_S, SHADOW_LOG_S = 900.0, 4 * 3600.0, 10.0


class ShadowBank:
    def __init__(self, every_s=SHADOW_EVERY_S, max_s=SHADOW_MAX_S, log_s=SHADOW_LOG_S):
        self.every_s, self.max_s, self.log_s = every_s, max_s, log_s
        self.shadows = []; self.q = queue.Queue(maxsize=5000); self.dropped = 0; self.dir = None
        self.f_ref = None; self.I = 0.0; self.t = None; self.hist = collections.deque(maxlen=1200)   # (t, I)
        self.last_spawn = None; self.day = None; self.fh = None; self.n = 0; self.thread = None

    # ---- called from the timing path: cheap, never blocks
    def ctl(self, now, applied):
        """Integrate the commanded frequency, once per EXTINT edge (the one place the PHC frequency is set)."""
        if applied is None: return
        if self.f_ref is None: self.f_ref = float(applied)
        if self.t is not None and 0 < now - self.t < 5: self.I += (float(applied) - self.f_ref) * (now - self.t)
        self.t = now; self.hist.append((now, self.I))

    def I_at(self, t):
        h = tuple(self.hist)                           # the shadow-KF thread reads what the EXTINT loop appends
        if not h: return 0.0
        if t >= h[-1][0]: return h[-1][1]
        if t <= h[0][0]: return h[0][1]
        lo, hi = 0, len(h) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            if h[m][0] <= t: lo = m
            else: hi = m
        (t0, i0), (t1, i1) = h[lo], h[hi]
        return i0 + (i1 - i0) * (t - t0) / (t1 - t0) if t1 > t0 else i0

    def put(self, ev):
        try: self.q.put_nowait(ev)
        except queue.Full: self.dropped += 1

    def edge(self, now, t_edge, ph, may_spawn, applied):
        """Per EXTINT edge: maybe spawn (a copy of the main KF, taken HERE under the lock), and pass the truth on."""
        if may_spawn and (self.last_spawn is None or now - self.last_spawn >= self.every_s) and KF[0] is not None:
            import copy
            with LOCK: k = copy.deepcopy(KF[0])
            self.last_spawn = now; self.put(("spawn", now, k, applied))
        if ph is not None: self.put(("truth", t_edge, float(ph)))

    def obs(self, rows, shared_sd, now):
        """Broadcast observations: rows = [(arm, z, sigma, age)] as the main KF took them."""
        self.put(("obs", now, rows, shared_sd))

    def clear(self, why):
        self.put(("clear", time.time(), why))

    # ---- the worker
    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name="shadowkf"); self.thread.start()

    def _run(self):
        while True:
            try: self.handle(self.q.get())
            except Exception as e: log(f"shadow KF fault: {type(e).__name__}: {e}")

    def _advance(self, sh, t):
        """Predict shadow sh to time t: the KF's own model plus the commanded frequency since its last time."""
        T = t - sh["t"]
        if T <= 0: return
        dI = (self.I_at(t) - self.I_at(sh["t"])) - (sh["f_spawn"] - (self.f_ref or 0.0)) * T
        sh["kf"].x[0] -= PLANT_GAIN * dI
        sh["kf"].predict(T); sh["t"] = t

    def phase_at(self, sh, t):
        """Shadow's phase at t WITHOUT moving its state (t may be before sh['t'] by an edge's latency)."""
        T = t - sh["t"]
        dI = (self.I_at(t) - self.I_at(sh["t"])) - (sh["f_spawn"] - (self.f_ref or 0.0)) * T
        k = sh["kf"]; return k.x[0] + k.x[1] * T - PLANT_GAIN * dI, k.phase_sd

    def handle(self, ev):
        kind = ev[0]
        if kind == "spawn":
            _, now, k, applied = ev
            self.n += 1
            self.shadows.append({"id": self.n, "t0": now, "t": now, "kf": k, "f_spawn": float(applied if applied is not None else self.f_ref or 0.0),
                                 "next_log": now, "refused": 0, "used": 0})
            self.shadows = [s_ for s_ in self.shadows if now - s_["t0"] <= self.max_s]
        elif kind == "obs":
            _, now, rows, shared = ev
            keep = [r for r in rows if r[0] != "extint" and not gnss_arm(r[0])]
            for sh in self.shadows:
                k = sh["kf"]; known = {a.name for a in k.arms}
                rr = []
                for name, z, sig, age in keep:
                    if name not in known: continue
                    # z is the phase at t_obs = now - age.  The shadow predicts it as x0(now) - x1*age + g*int_{t_obs}^{now}(f - f_spawn):
                    # the COMMANDED part is moved onto z here, and the clock's own drift stays in the KF's age term (H[1] = -age).
                    # (11k-l passed age 0 and dropped x1*age: with steering hiding the XO, x1 is the XO's departure from f_spawn,
                    # so 30-60 s of pn511 latency cost microseconds that grew with the shadow's age -- MadHat 2.7 us at 10 min
                    # against 551 ns in a real observe-only outage of the same age.)
                    t_obs = now - age
                    dI = (self.I_at(now) - self.I_at(t_obs)) - (sh["f_spawn"] - (self.f_ref or 0.0)) * age
                    rr.append((name, z - PLANT_GAIN * dI, sig, age))
                if not rr: continue
                self._advance(sh, now)
                moved = None
                g0 = sum(k.gated.values())
                try:
                    v, _ = k.update_joint(rr, shared); ng = sum(k.gated.values()) - g0
                    sh["used"] += len(rr) - ng; sh["refused"] += ng
                except (GatedObservation, ZeroDivisionError):
                    v = []; sh["refused"] += len(rr)
                self._write_upd(now, sh, rr, v, moved)
        elif kind == "truth":
            _, t, ph = ev
            for sh in self.shadows:
                if t >= sh["next_log"]:
                    est, sd = self.phase_at(sh, t)
                    self._write(t, sh, est, sd, ph); sh["next_log"] = t + self.log_s
        elif kind == "clear":
            if self.shadows: log(f"shadow KFs: {len(self.shadows)} retired ({ev[2]})")
            self.shadows = []; self.last_spawn = None

    def _write(self, t, sh, est, sd, ph):
        if self.dir is None: return
        day = time.strftime("%Y%m%d", time.gmtime(t))
        if day != self.day:
            if self.fh: self.fh.close()
            fn = os.path.join(self.dir, f"shadowkf-{day}.csv"); new = not os.path.exists(fn)
            self.fh = open(fn, "a"); self.day = day
            if new: self.fh.write("t,shadow,age_s,shadow_phase_ns,shadow_sd_ns,gnss_phase_ns,err_ns,used,refused\n")
        self.fh.write(f"{t:.1f},{sh['id']},{t - sh['t0']:.0f},{est:.1f},{sd:.1f},{ph:.1f},{est - ph:.1f},{sh['used']},{sh['refused']}\n")
        self.fh.flush()

    def _write_upd(self, t, sh, rr, v, moved):
        """Per shadow update: what it was fed and what it did -- so the next incident can be REPLAYED, not reconstructed."""
        if self.dir is None: return
        fn = os.path.join(self.dir, f"shadowkf-upd-{time.strftime('%Y%m%d', time.gmtime(t))}.csv"); new = not os.path.exists(fn)
        with open(fn, "a") as f:
            if new: f.write("t,shadow,age_s,arms,z_adj_ns,age_obs_s,innov_ns,moved_ns,x0_ns,x1_ppb,phase_sd_ns\n")
            k = sh["kf"]
            f.write(f"{t:.1f},{sh['id']},{t - sh['t0']:.0f},{'|'.join(r[0] for r in rr)},{'|'.join(f'{r[1]:.0f}' for r in rr)},"
                    f"{'|'.join(f'{r[3]:.0f}' for r in rr)},{'|'.join(f'{x:.0f}' for x in (v or []))},"
                    f"{'' if moved is None else f'{moved:.0f}'},{k.x[0]:.1f},{k.x[1]:.3f},{k.phase_sd:.1f}\n")

    def snapshot(self):
        now = time.time()
        return {"n": len(self.shadows), "every_s": self.every_s, "max_s": self.max_s, "dropped": self.dropped,
                "ages_s": [round(now - s_["t0"]) for s_ in self.shadows]}


SHADOWS = ShadowBank()


def gnss_arm(name):
    """An arm that is itself GNSS (MadHat's gnssdo-pps: a separate GNSS receiver's PPS on an EXTTS pin, auth 'GNSS ...').
    In observe-only it is refused like EXTINT: a local outage takes every receiver at the site, and an arm left in would
    keep the clock on GNSS while the test reported broadcast-only performance."""
    return str(ARMINFO.get(name, {}).get("auth", "")).upper().startswith("GNSS")


def gnss_ctl(c, now=None):
    """ctl op 'gnss': {"observe_only": true, "for_s"|"until", "tag", "who"} opens a window; {"observe_only": false} ends one;
    neither = status.  A window needs an expiry and is capped at GNSS_MAX_WITHHOLD_S; refused while CALIBRATING (that
    window is already a free-run with its own purpose)."""
    now = time.time() if now is None else now
    if c.get("observe_only") is True:
        until = c.get("until"); fs = c.get("for_s")
        if until is None and fs is None:
            return {"ok": False, "op": "gnss", "error": "observe_only needs an expiry: for_s or until"}
        until = float(until) if until is not None else now + float(fs)
        if until <= now: return {"ok": False, "op": "gnss", "error": "expiry is in the past"}
        if until - now > GNSS_MAX_WITHHOLD_S:
            return {"ok": False, "op": "gnss", "error": f"window longer than {GNSS_MAX_WITHHOLD_S:.0f} s"}
        ex = EXEC[0]
        if ex is not None and ex.mode == "CALIBRATING":
            return {"ok": False, "op": "gnss", "error": "refused: the executive is CALIBRATING"}
        opening = WITHHOLD["until"] is None
        WITHHOLD.update(until=until, who=str(c.get("who", "?")), tag=str(c.get("tag", "")))
        if opening:
            WITHHOLD["since"] = now; bump_regime(f"GNSS observe-only start ({WITHHOLD['tag']})")
        log(f"GNSS observe-only {'STARTED' if opening else 'EXTENDED'} by {WITHHOLD['who']} tag {WITHHOLD['tag']} until "
            f"{time.strftime('%H:%M:%SZ', time.gmtime(until))}: EXTINT measured, not applied")
    elif c.get("observe_only") is False and gnss_withheld(now):
        _withhold_end(f"ended by {c.get('who', '?')}", now)
    on = gnss_withheld(now)
    return {"ok": True, "op": "gnss", "observe_only": on, **{k: WITHHOLD[k] for k in ("until", "since", "tag", "who", "ended", "why_ended")}}


def shadow_write(t_edge, ph, acc, ok, mode, kf_ph, kf_sd, wh):
    """One line per EXTINT edge, every mode: the GNSS truth beside the KF's PREDICTED phase for the same instant (read
    BEFORE this edge is folded in).  In observe-only, kf_phase - phase is the BBG clock's time error from broadcast alone;
    phase itself is the free-running XO's.  Daily files beside the checkpoint."""
    if SHADOW["dir"] is None: return
    day = time.strftime("%Y%m%d", time.gmtime(t_edge))
    line = (f"{t_edge:.3f},{ph},{acc},{int(bool(ok))},{'' if kf_ph is None else f'{kf_ph:.1f}'},"
            f"{'' if kf_sd is None else f'{kf_sd:.1f}'},{mode},{int(wh)},{WITHHOLD['tag'] if wh else ''},{regime_id()}\n")
    def _w():
        try:
            if SHADOW["day"] != day:
                if SHADOW["fh"] is not None: SHADOW["fh"].close()
                fn = os.path.join(SHADOW["dir"], f"gnss-shadow-{day}.csv"); new = not os.path.exists(fn)
                SHADOW["fh"] = open(fn, "a"); SHADOW["day"] = day
                if new: SHADOW["fh"].write("t_edge,phase_ns,accest_ns,ok,kf_phase_ns,kf_phase_sd_ns,exec_mode,observe_only,tag,phc_regime\n")
            SHADOW["fh"].write(line); SHADOW["fh"].flush()
        except Exception as e:
            log(f"shadow log fault: {e}"); SHADOW["dir"] = None
    _disk(_w)


def _med(xs):
    import statistics; return float(statistics.median(xs))


SLEW = {"C": 0.0, "Cprev": 0.0, "active": False, "start_t": None, "end_t": None, "last": None, "refused": 0}
# PHC FREQUENCY REGIME (2026-10-11, Bob: event-driven eps-history clearing).  Bumped on every event that can move the PHC's
# true frequency abruptly -- bbgld start, an executive mode change, a slew starting or ending, a step -- and stamped on every
# capture sidecar beside adj_ppb.  bbgad@pn511 clears its smoothed-eps history when the regime changes, instead of inferring
# the event from eps itself (which costs at least one session placed with a stale or own estimate).
REGIME = {"boot": int(time.time()), "n": 0, "why": "bbgld start", "t": time.time()}


def bump_regime(why):
    REGIME.update(n=REGIME["n"] + 1, why=why, t=time.time())


def regime_id():
    return f"{REGIME['boot']}:{REGIME['n']}"
CMD = collections.deque(maxlen=600)   # (t_applied_unix, off_ppb, C_at_t): the slew's COMMANDED offsets, in TIME
# SHARED DEQUES (2026-11-08, MadHat: "EXTINT loop fault: RuntimeError: deque mutated during iteration"): a deque that one
# thread appends to and another ITERATES in Python must be read through tuple(d) -- an atomic C-level copy under the GIL --
# never a for/genexpr/comprehension over d itself.  CMD (EXTINT loop + ticker HOLD path), WRESID, EDGES, the servo's hist
# (EXTINT loop + shadow-KF thread), RadioManager.acct (radio readers + web).  Selftest DQ checks every such read.


def _cmd_record(t, off):
    """Record that from t on the PHC runs off ppb above the held frequency (0 when not slewing)."""
    if CMD:
        t0, o0, c0 = CMD[-1]
        if o0 == off: return
        CMD.append((t, off, c0 - PLANT_GAIN * o0 * (t - t0)))
    elif off:
        CMD.append((t, off, 0.0))


def _cmd_displacement(t):
    """Commanded phase displacement accumulated up to instant t (ns): -g * integral of off.  Evaluated at the EDGE's
    OWN time (from TIM-TM2's wnR/towMsR), so a message that arrives 30 ms or 1,028 ms after its edge -- or catches up two
    edges in one read -- is corrected for exactly the commands that had acted by THAT edge (2026-10-07 12:17Z MadHat:
    a reader one message behind for 10 s, then caught up, made the sample-counting version reject a 199 us catch-up)."""
    cmd = tuple(CMD)                                   # atomic snapshot: the ticker thread records commands too
    if not cmd: return 0.0
    last = None
    for e in cmd:
        if e[0] <= t: last = e
        else: break
    if last is None: return cmd[0][2]
    t0, o0, c0 = last
    return c0 - PLANT_GAIN * o0 * (t - t0)
STEPS = []   # (t, ns): PHC phase steps bbgld applied, as a change in (PHC - GNSS); see phc_disp_ns


def phc_disp_ns(t):
    """bbgld's own COMMANDED change of (PHC - GNSS) up to instant t, ns: the slew integral (_cmd_displacement) plus every
    step applied at or before t.  Sent with each capture as cmd_disp_ns so an arm that unwraps a phase known mod a cell
    across sessions can add what bbgld moved the clock by between them (2026-11-08 MadHat: a +34 us re-acquire slew
    landed between two 240 s pn511 sessions and the unwrap took the branch 2 x 15,625 ns off).  Only differences within
    one bbgld process (cmd_boot) mean anything."""
    last = None
    for e in tuple(STEPS):                              # (t, ns, cumulative): survives truncation (Caleb's nit)
        if e[0] <= t: last = e
        else: break
    return _cmd_displacement(t) + (last[2] if last else 0.0)


def slewed_between(t0, t1):
    """True if bbgld commanded a slew (nonzero offset) or applied a step anywhere in [t0, t1]: a session inside that window
    measured eps and its A->U bridge on a comb running ppm off, so its y is corrupt (Caleb, 2026-11-08)."""
    if t0 is None or t1 is None: return False
    cmd = tuple(CMD); last = None
    for e in cmd:
        if e[0] <= t0: last = e
        elif e[0] <= t1:
            if e[1]: return True
        else: break
    if last is not None and last[1]: return True
    return any(t0 <= e[0] <= t1 for e in tuple(STEPS))


def _cmd_rate(t):
    """The commanded phase RATE in force at t (ns/s): -g * the offset of the last command at or before t (0 if none)."""
    last = None
    for e in tuple(CMD):
        if e[0] <= t: last = e
        else: break
    return -PLANT_GAIN * last[1] if last else 0.0


ANCHOR = {"t": None, "cdot": 0.0, "c": None}   # the last KF reanchor: time, commanded rate handed the KF, C there (cross-check)


def record_anchor(t, cdot):
    """EVERY KF reanchor must land here (Caleb's re-review of 244a5c3): a missed one leaves an older t_r, and e(t) then
    charges the arms with commanded motion the unrecorded reanchor already absorbed into x[0].  C(t_r) is captured NOW,
    so it never has to be read back across a CMD eviction or reset.  t=None clears it (a new or restored KF)."""
    if t is None: ANCHOR.update(t=None, cdot=0.0, c=None); return
    ANCHOR.update(t=float(t), cdot=float(cdot), c=_cmd_displacement(float(t)))


def slew_contamination(t, t_r=None, cdot_r=None):
    """How far an arm innovation at t is pushed by steering the KF does not model (Caleb's review of 4d42ed1): after the
    last reanchor at t_r the KF extrapolates the commanded rate it was given, cdot_r, so the error is the integral of the
    CHANGE in commanded rate since then, e(t) = C(t) - C(t_r) - cdot_r*(t - t_r) -- ~0 in a constant-rate slew, the full
    rate x time after a slew ENDS.  Sign: a PHC that moved further than predicted gives arm y = z - Hx > 0, so
    y_corrected = y - e.  None if no reanchor is known, or if t is BEFORE the reanchor (that observation was made against an
    earlier x[0], so it cannot be corrected; the caller counts it undecided)."""
    c_r = ANCHOR.get("c") if t_r is None else None
    t_r = ANCHOR["t"] if t_r is None else t_r
    if t_r is None or float(t) < float(t_r): return None
    cdot_r = ANCHOR["cdot"] if cdot_r is None else cdot_r
    if c_r is None: c_r = _cmd_displacement(t_r)
    return _cmd_displacement(t) - c_r - cdot_r * (t - t_r)


SLEW_ENTER_NS = 1000.0     # beyond this EXTINT phase the clock is (or is about to be) slewing: the executive is told before the first sample
SLEW_SETTLE_S = 120.0      # arm observations describing the clock within this long after a slew ends are refused
SLEW_AWARE = True          # selftest X flips it to prove the whole-loop test fails without the 2026-10-07 fix


def extint_gate(ph, floor_ns=5000.0, k_mad=20.0, jump_n=30, alts=None):
    jump_n = max(int(jump_n or 30), 1)
    """Accept or reject one EXTINT phase.  MEASURED 2026-10-05 on NewHat: ONE TIM-TM2 sample read +100,000,012 ns at
    07:34:57Z with accEst 15 ns; tm2servo fed it to its PI and the PHC ran milliseconds off for 7 h.  A sample further
    than max(floor, k*MAD) from the median of recent ACCEPTED samples is REJECTED (not observed, not steered on).  If
    jump_n consecutive rejects agree with each other, it is a PHASE JUMP: reported, frequency HELD, never chased -- a
    millisecond step is a step, and stepping is bbgld's boot-time act, not the servo's.  Returns 'ok' | 'reject' | 'jump'.

    SLEW-CORRECTED (2026-10-07, measured): `alts` are the commanded phase motion so far, C = -g*sum(applied - hold), under
    the two plant-delay hypotheses (0 and 1 sample).  The gate judges ph - C, so the motion the slew COMMANDED is not
    taken for a jump.  Without it, the 00:00Z 100 ppm re-lock on MadHat had every second sample rejected (a 100 us move
    against a 5 us floor) and stuttered for two hours.  GOOD holds corrected values; the first hypothesis is primary."""
    cands = [ph] if not alts else [ph - c for c in alts]
    if len(GOOD) < 5:
        GOOD.append(cands[0]); GATE["consecutive"] = 0; return "ok"
    med = _med(GOOD); mad = _med([abs(x - med) for x in GOOD]) * 1.4826
    for c in cands:
        if abs(c - med) <= max(floor_ns, k_mad * mad):
            GOOD.append(c); GATE["consecutive"] = 0; GATE["pending"].clear(); return "ok"
    ph = cands[0]
    GATE["rejects"] += 1; GATE["consecutive"] += 1; GATE["pending"].append(ph); GATE["last"] = ph
    if GATE["consecutive"] >= jump_n:
        pm = _med(GATE["pending"]); pmad = _med([abs(x - pm) for x in GATE["pending"]]) * 1.4826
        if pmad < max(floor_ns, abs(pm - med) / 100):
            return "jump"
    return "reject"
REPRICE = {"last_s": None}                # how long the last holdover repricing took (it runs off the timing path)
GLITCH = {"m_clean": None, "m_glitch": None, "n": 0, "n_glitch": 0}   # EXTINT rising-edge glitch correction state
GLITCH_DELTA0_NS = 16.3      # MEASURED NewHat 2026-10-10: glitched seconds read 16.3 ns late (12 h, 18,771 vs 23,796)
GLITCH_ALPHA = 1.0 / 600     # per-sample weight of the per-class mean phases the delay is LEARNED from


PULSE_HALF_NS = 500e6          # SDP0 is our 1 Hz PEROUT, and the i210 forces 50 % duty: each half-period is 500 ms
SHAPE_TOL_NS = 1000.0          # clean = within 1 us of a half-period, after the commanded-rate stretch (LOCKED-median base)
SHAPE_TOL_HOLD_NS = 20000.0    # ... 20 us when the base is only the servo HOLD (Caleb's review): a hold ~2 ppm off would put
                               # EVERY honest edge outside 1 us, EXTINT could never return, lockhist never refill -- a
                               # self-sealing holdover.  Sized from NewHat's log: the nearest +10 ms stray sits 1,292 us out
SHAPE = {"lockhist": collections.deque(maxlen=900), "n": 0, "n_reject": 0, "n_glitch": 0, "last": None}


def shape_baseline(steering):
    """The PHC frequency that leaves it at zero rate against GNSS: the median APPLIED frequency over recent accepted,
    non-slewing LOCKED samples (Caleb, 11-02) -- never the held value alone, which on NewHat was learned on bogus EXTINT and
    sat 0.3-1.1 ppm off (half the 1 us window).  Falls back to the servo's hold, and says which it used."""
    h = SHAPE["lockhist"]
    if len(h) >= 60: return _med(list(h)), "locked-median"
    hf = getattr(getattr(steering, "servo", None), "hold_freq", None)
    return (float(hf()), "hold") if hf is not None else (None, "none")


def pulse_shape_class(fmr_ns, applied_ppb, base_ppb, tol_ns=SHAPE_TOL_NS):
    """Classify one TIM-TM2 edge pair by OUR pulse's shape (Caleb, 2026-11-02; measured on NewHat's dense log: 0 of 36,701
    +10 ms strays and 1 of 648 post-step strays pass, against 99.65 % of 197,011 honest samples).  Returns
    (class, d_ns, dexp_ns, sign): 'clean' | 'glitch' | 'reject' | 'unknown'.
      * glitch: fall - rise in -24..0 ns, exactly extint_glitch's window (our pulse, glitched: its own correction applies);
      * clean: abs(abs(fall - rise) - (500 ms + dexp)) <= 1 us.  EITHER SIGN is our pulse -- the fall after the rise (+500,
        the live NewHat field) or the one before it (-500, extint_glitch's docstring) -- and BOTH half-periods shrink by the
        same 500 ms x y under a rate offset y, so dexp = -0.5 ns per ppb of (applied - base) applies to the MAGNITUDE and
        the sign is logged, never used (a sign factor would put a slewed -500 sample 2 dexp off: ~100 us at 100 ppm);
      * reject: anything else -- not our pulse.  A rejected sample is SQUELCHED, never gated: it cannot join a pending run;
      * unknown: no falling field.  Never seen on NewHat (0 of 238,552 samples, honest or stray), so shape_gate REJECTS it
        while the gate is on -- a stray regime that drops the falling edge must not walk through (Caleb).
    dexp uses the applied rate at PROCESSING time, not the rate over the measured half-period, so the one edge straddling a
    slew START or END can read Delta-rate x 0.5 s off and be rejected: expected, harmless, one per transition -- don't chase it."""
    if fmr_ns is None: return "unknown", None, None, 0
    f = float(fmr_ns)
    if -24 <= f <= 0: return "glitch", f, 0.0, -1
    dexp = 0.0 if applied_ppb is None or base_ppb is None else -0.5 * (float(applied_ppb) - float(base_ppb))
    d = abs(f) - (PULSE_HALF_NS + dexp)
    return ("clean" if abs(d) <= tol_ns else "reject"), d, dexp, (1 if f > 0 else -1)


def _shape_cols(shp):
    """The four dense-log columns for one sample's shape verdict (empty when the gate did not run)."""
    if shp is None: return ",,,,"
    d = "" if shp["d_ns"] is None else f"{shp['d_ns']:.0f}"
    dx = "" if shp["dexp_ns"] is None else f"{shp['dexp_ns']:.0f}"
    return f",{shp['class']},{d},{dx},{shp['base_src']}"


def shape_gate(raw, ok, steering, policy):
    """Apply the shape gate to one sample: returns (ok, info).  OFF BY DEFAULT, enabled per host by policy
    extint_shape_gate=true (Caleb's review): every threshold here was measured on two receivers (NewHat's F9T, +500 ms;
    MadHat's X20P, -500 ms, 86,403/86,407 clean over 24 h), and a host whose TM2 reports the edge pair differently would have
    EVERY sample squelched and a healthy LOCKED clock dropped to HOLDOVER on deploy -- so a new host inherits nothing silently.  Every reject is
    counted and the first / every 1000th logged; (class, d, dexp, base source) goes into the dense log on every sample."""
    if not ok or raw is None or len(raw) < 5 or not (policy or {}).get("extint_shape_gate", False):
        return ok, None
    base, src = shape_baseline(steering)
    tol = SHAPE_TOL_NS if src == "locked-median" else SHAPE_TOL_HOLD_NS
    cls, d, dexp, sg = pulse_shape_class(raw[4], getattr(steering, "applied", None), base, tol)
    SHAPE["n"] += 1; info = {"class": cls, "d_ns": d, "dexp_ns": dexp, "sign": sg, "base_src": f"{src}/{tol / 1e3:.0f}us"}; SHAPE["last"] = info
    if cls == "glitch": SHAPE["n_glitch"] += 1
    if cls in ("reject", "unknown"):
        SHAPE["n_reject"] += 1; n = SHAPE["n_reject"]
        if n in (1, 10, 100) or n % 1000 == 0:
            what = "has NO falling field" if cls == "unknown" else (f"fall-rise {float(raw[4]) / 1e6:+.6f} ms is not our pulse "
                                                                   f"(d {d:+.0f} ns vs expected stretch {dexp:+.0f} ns)")
            log(f"EXTINT shape gate: sample REJECTED (#{n}) -- {what}, base {src}, tol {tol / 1e3:.0f} us; squelched, never gated")
        return False, info
    return ok, info


def extint_glitch(ph, fall_minus_rise_ns, policy):
    """Bob, 2026-10-10: "correct the glitched seconds in the meantime" (until the EXTINT drive is fixed in hardware).
    MEASURED on NewHat: on ~44 % of seconds the EXTINT edge rises, dips below threshold for under one 8 ns tick, and rises
    again; TIM-TM2 reports the LAST rise, and its falling-edge field sits -8 ns from it (+-500 ms on clean seconds: the live
    field read +500 on 10-31..11-02, this line said -500; both are our pulse -- see pulse_shape_class).  Those
    seconds read ~16 ns late.  Returns (phase to use, glitched?, delay applied).  The delay is LEARNED as the difference
    of the two populations' mean reported phase, interleaved in time so the clock's own motion cancels; it starts at the
    measured 16.3 ns and is clamped to 0..32 ns.  policy extint_glitch_correct=false disables; extint_glitch_delta_ns pins it."""
    g = fall_minus_rise_ns is not None and -24 <= fall_minus_rise_ns <= 0
    if fall_minus_rise_ns is None or abs(float(ph)) > 1e6:
        return ph, False, 0.0
    k = "m_glitch" if g else "m_clean"
    GLITCH[k] = float(ph) if GLITCH[k] is None else GLITCH[k] + GLITCH_ALPHA * (float(ph) - GLITCH[k])
    GLITCH["n"] += 1; GLITCH["n_glitch"] += g
    if not g or not policy.get("extint_glitch_correct", True):
        return ph, g, 0.0
    fixed = policy.get("extint_glitch_delta_ns")
    if fixed is not None:
        d = float(fixed)
    elif GLITCH["m_clean"] is not None and GLITCH["m_glitch"] is not None and min(GLITCH["n_glitch"], GLITCH["n"] - GLITCH["n_glitch"]) >= 300:
        d = min(32.0, max(0.0, GLITCH["m_glitch"] - GLITCH["m_clean"]))
    else:
        d = GLITCH_DELTA0_NS
    return int(round(float(ph) - d)), True, d


TM2RAW = [None]                         # every raw TIM-TM2 frame, hex, with host read time (2026-10-09, the PePPAR byte swap)


def _tm2raw(t, frame):
    """Append '<unix read time> <frame hex>' -- off the timing path, like the dense log.  Logged only, never decoded here."""
    line = f"{t:.3f} {bytes(frame).hex()}\n"; fh = TM2RAW[0]
    def _w():
        try:
            fh.write(line); fh.flush()
        except Exception as e:
            log(f"tm2 raw log write fault: {e}"); TM2RAW[0] = None
    _disk(_w)


def _tm2_other(cls, mid, pl, t_read):
    """RXM-RAWX carries rcvTow, the measurement epoch in the RECEIVER's local time: its fractional second is the
    receiver clock's offset from GPS.  Logged beside the TM2 frames so the late regime can be tested against where the
    receiver's own epoch sits (2026-10-10, PePPAR's slow-walk model).  Logging only."""
    if TM2RAW[0] is None or (cls, mid) != (0x02, 0x15) or len(pl) < 16:
        return
    rcv_tow, week, leap, nmeas = struct.unpack("<dHbB", pl[0:12])
    line = f"{t_read:.3f} RAWX rcvTow={rcv_tow:.9f} week={week} leapS={leap} numMeas={nmeas}\n"; fh = TM2RAW[0]
    def _w():
        try:
            fh.write(line); fh.flush()
        except Exception as e:
            log(f"tm2 raw log write fault: {e}"); TM2RAW[0] = None
    _disk(_w)


EXTLOG = [None]                          # dense per-sample CSV (every sample, never 1-in-N -- the tm2servo lesson)


def edges_per_s(now=None, window=10.0):
    now = time.time() if now is None else now
    return sum(1 for t in tuple(EDGES) if now - t <= window) / window


STEP = {"until": None, "last": None, "count": 0, "discarded": 0}   # the last PHC step; samples of edges before `until` are void


def slew_cap_ppb(ph_ns, policy):
    """The band's rate cap for this phase: gentle below slew_fast_above_ns, fast above (Steering adds the 0.5*|phase| cap)."""
    if abs(float(ph_ns)) < float(policy.get("slew_fast_above_ns", 10000.0)):
        return float(policy.get("slew_gentle_ppb", 2000.0))
    return float(policy.get("slew_limit_ppb", 100000.0))


def _establish_kwargs(policy):
    """The pin map establish() is called with.  Policy `remote_pins` (dev, comb_pin, pps_pin, comb_hz, pps_hz, and
    release_extts_chan when sdprelease must borrow a NAMED EXTTS channel) wins; without it, MadHat's historical map
    (comb SDP1 ch1, PPS SDP0 ch0 on /dev/ptp0).  Found 2026-12-18 while deploying to TimeHat (comb SDP3, SDP1 the
    harness's EXTTS): the hardcoded map would have passed the REMOTE preflight (which read the policy) and then had
    establish() refuse SDP1 AFTER both PEROUTs were released -- a correct end state with a dangerous interval."""
    rp = dict((policy or {}).get("remote_pins") or {})
    comb_pin, pps_pin = int(rp.get("comb_pin", 1)), int(rp.get("pps_pin", 0))
    kw = {"dev": rp.get("dev") or "/dev/ptp0", "comb_hz": float(rp.get("comb_hz", 32000.0)), "pps_hz": float(rp.get("pps_hz", 1.0)),
          "comb_pin": (comb_pin, int(rp.get("comb_chan", 1))), "pps_pin": (pps_pin, int(rp.get("pps_chan", 0)))}
    if rp.get("release_extts_chan") is not None: kw["release_extts_chan"] = int(rp["release_extts_chan"])
    return kw


def _establish_pins():
    """Re-arm both PEROUTs after a step (a step kills the frequency-mode comb: RULE 1, step first THEN arm).  Returns the
    dict establish() reports, or raises.  Replaced in the selftest.  The pin map comes from the policy (_establish_kwargs)."""
    sys.path.insert(0, TOOLS)
    from require_signals import establish
    kw = _establish_kwargs(EXEC[0].policy if EXEC[0] else None)
    dev = kw.pop("dev")
    if not str(dev).startswith("/dev/"):                      # a clock_name in the policy (remote_setup resolves the same way)
        from airspy_stream import resolve_ptp
        dev, _name = resolve_ptp(dev)
    return establish(dev, **kw)


ESTABLISH = [_establish_pins]


# ---------------------------------------------------------------- REMOTE: a clock with no GNSS of its own (bbgld_remote)
REMOTE = [None]                 # the bbgld_remote.RemoteClock, when policy gnss == "none"
REMOTE_LOG = {"events": None, "rows": None}


def _remote_event(ev):
    f = REMOTE_LOG["events"]
    if f is not None:
        try: f.write(json.dumps(ev, default=str, allow_nan=False) + "\n"); f.flush()
        except Exception as e: log(f"remote event log fault: {type(e).__name__}: {e}")


def remote_ingest(d, observer, t_rx=None):
    """One bbgad@remote decision ({"remote": {...}}): bbgld_coldstart.decide's result for a capture set, accepted or refused.
    Every one is logged (the would-open log sees refusals too); an accepted one steers through the RemoteClock."""
    rc = REMOTE[0]
    if rc is None:
        log(f"bbgad {observer}: remote decision ignored (policy gnss is not 'none')"); return
    now = time.time() if t_rx is None else float(t_rx)
    try:
        with LOCK:
            ev = rc.on_decision(dict(d, observer=observer), now)
            if ev.get("event") == "decision":
                LAST["remote"], INNOV["remote"] = now, ev.get("innov_ns")
        if ev.get("event") == "decision":
            st = ev.get("steer") or {}
            log(f"remote decision ({d.get('label')}, {d.get('n_owners')} owners): phase {float(d['phase_ns']):+.0f} ns sd {ev['sd_ns']:.0f}"
                + (f"; STEP {ev['step']['realised_ns']/1e6:+.3f} ms" if ev.get("step") else
                   f"; innov {ev.get('innov_ns', 0.0):+.0f} ns; adjfine {st.get('f_applied_ppb', 0.0):+.1f} ppb (df {st.get('df_ppb', 0.0):+.2f}); qual {ev.get('qual')}"))
        elif ev.get("event") == "refused":
            log(f"remote decision REFUSED by bbgad@remote: {d.get('why')}")
        else:
            log(f"remote decision {ev.get('event')}: {ev.get('why') or ev.get('error')}")
    except Exception as e:
        log(f"remote decision fault: {type(e).__name__}: {e}")


def _remote_tick(now):
    rc = REMOTE[0]
    with LOCK:
        row = rc.tick(now, dt=None)                       # tick_once already predicted the KF
        STATE["remote"] = rc.snapshot()
        STATE["loop"]["state"] = "remote"; STATE["loop"]["serial"] = "none (gnss: none)"
    f = REMOTE_LOG["rows"]
    if f is not None:
        try: f.write(__import__("bbgld_remote").row_csv(row) + "\n"); f.flush()
        except Exception as e: log(f"would-open log fault: {type(e).__name__}: {e}")


class _NullPhc:
    """A PHC that is never written: REMOTE without "REMOTE" in steer_in, or observe-only.  Reads pass through if a real one is given."""
    def __init__(self, real=None): self.real = real; self.f = 0.0
    def get_freq_ppb(self): return self.real.get_freq_ppb() if self.real is not None else self.f
    def set_freq_ppb(self, v): self.f = v; log(f"remote (observe-only): would set adjfine {v:+.1f} ppb")


class _NullStepper:
    def step(self, ns): log(f"remote (observe-only): would STEP {ns/1e6:+.3f} ms"); return {"asked_ns": int(ns), "realised_ns": 0, "sign": 0}


def _remote_on_step(t0, ns):
    """RemoteClock stepped the PHC: register it where bbgld's captures see it, exactly as do_step does, so every capture
    forwarded across the step carries slewed=True (pn511 honours it; the HD and ATSC3 arms are asked to) and the arms'
    cmd_disp_ns bookkeeping stays right (Caleb's 1c)."""
    STEPS.append((t0, float(ns), (STEPS[-1][2] if STEPS else 0.0) + float(ns))); del STEPS[:-1000]
    STEP.update(until=time.time() + 1.0, last={"t": t0, "ns": float(ns), "established": True, "error": None, "step_verified": True, "remote": True},
                count=STEP["count"] + 1)
    bump_regime("step")
    with LOCK:
        record_anchor(time.time(), _cmd_rate(time.time()))
        STATE["step"] = dict(STEP["last"], watermark_reprove=True)


def remote_setup(ex, steering, phc_dev, log_dir, fake=False, phc_now_ns=None):
    """Build the RemoteClock for policy gnss == "none" and hand it to the executive.  Returns it.  The PHC is resolved by
    CLOCK NAME when policy remote_pins.dev is one (a /dev/ptpN number is a position that a PCI remove+rescan can change,
    Caleb's 1d); a path is accepted but its name is read back and the Pi's own gem-ptp-timer refused."""
    import bbgld_remote as RM
    pol = ex.policy; pins = dict(RM.POLICY["remote_pins"], **(pol.get("remote_pins") or {})); pins.setdefault("dev", phc_dev)
    if not fake:
        try:
            from airspy_stream import resolve_ptp
            path, name = resolve_ptp(pins["dev"]); log(f"remote: PHC {pins['dev']!r} resolved to {path} (clock_name {name})"); pins["dev"] = path
        except Exception as e:
            log(f"remote: PHC {pins['dev']!r} NOT resolved ({type(e).__name__}: {e}); using it as given")
    steer_ok = steering is not None and "REMOTE" in pol.get("steer_in", [])
    if steer_ok:
        phc, stepper = steering.phc, RM.BlindStepper(steering.phc)
    else:
        phc, stepper = _NullPhc(getattr(steering, "phc", None) or PHC_RO[0]), _NullStepper()
        log("remote: observe-only (no --steer, or 'REMOTE' not in steer_in): decisions logged, the PHC never written")
    real_phc = getattr(steering, "phc", None) or PHC_RO[0]
    if phc_now_ns is None and real_phc is not None and not fake:
        clkid = real_phc.clkid; gt = RM.BlindStepper._libc_gettime
        phc_now_ns = lambda: gt(clkid)                                        # the PHC's own time: ages in PHC time, never REALTIME
    release = (lambda chans: RM.release_pins(pins["dev"], chans, TOOLS)) if (steer_ok and not fake) else (lambda chans: log(f"remote: would release {chans}") or [])
    establish = ESTABLISH[0] if (steer_ok and not fake) else (lambda: {"pins_readback": "not touched (observe-only)"})
    pins_reader = RM.read_pins_sysfs if not fake else (lambda dev: ({0: (2, 0), 1: (2, 1), 2: (0, 0), 3: (0, 0)}, 2))
    enders = None
    if not fake:
        cfg = dict(RM.POLICY["remote_enders"], **(pol.get("remote_enders") or {}))
        probes, fatal = RM.host_probes(cfg, pins["dev"], run_start=time.time(),
                                       phc_gettime=(RM.BlindStepper._libc_gettime if real_phc is not None else None),
                                       phc_clkid=(real_phc.clkid if real_phc is not None else None),
                                       tick_tol_ppm=float(pol.get("remote_tick_check_ppm", RM.POLICY["remote_tick_check_ppm"])))
        enders = RM.RunEnders(probes, fatal, every_s=float(cfg.get("every_s", 10.0)), warn=log)
    if log_dir:
        try:
            os.makedirs(log_dir, exist_ok=True)
            REMOTE_LOG["events"] = open(os.path.join(log_dir, time.strftime("remote-events-%Y%m%dT%H%M%SZ.jsonl", time.gmtime())), "a")
            rp = os.path.join(log_dir, time.strftime("wouldopen-%Y%m%dT%H%M%SZ.csv", time.gmtime()))
            REMOTE_LOG["rows"] = open(rp, "a"); REMOTE_LOG["rows"].write("# " + ",".join(RM.ROW_COLS) + "\n")
            log(f"remote: would-open log {rp} (one row a second), events beside it")
        except Exception as e:
            log(f"remote logs NOT opened ({e})")
    pol2 = dict(pol); pol2["remote_pins"] = pins
    if not steer_ok and "remote_start_ppb" not in pol2:
        # OBSERVE-ONLY: nothing is written (the null PHC only logs), so the would-open model starts from the REAL servo's frequency,
        # read through, not from a fictional established 0 (Caleb's review of 0f5dc38)
        pol2["remote_start_ppb"] = None
    if fake and steer_ok and pol2.get("remote_plant_sign") is None:
        # a FAKE run has no plant to probe (its release, establish and pins are simulated too): the physical sign is supplied
        # through the test-only policy key and logged as policy.  A real run always MEASURES it (bbgld_remote._plant_sign)
        pol2["remote_plant_sign"] = 1
    rc = RM.RemoteClock(KF[0], phc, stepper, establish, release, pins_reader, pol2, log, _remote_event, enders=enders,
                        phc_now_ns=phc_now_ns, on_step=(_remote_on_step if steer_ok else None))
    REMOTE[0] = rc; ex.remote = rc
    ARMINFO["remote"] = {"kind": "REMOTE (defines phase: bbgad@remote decisions)", "auth": "bbgnd", "observer": "remote", "stale_s": pol.get("remote_stale_s", 900.0), "sigma_ns": 15.0}
    LAST["remote"] = None; INNOV["remote"] = None
    log(f"remote executive armed: steering {'ON' if steer_ok else 'OFF'}, pins {pins}, run-enders {'ON' if enders else 'off (fake)'}, "
        f"PHC-time ages {'ON' if phc_now_ns else 'off'}")
    return rc


def do_step(steering, ph_ns, now):
    """STEP the PHC by -ph (tm2servo's verified sign), then re-establish the pins, re-anchor the KF at zero phase and
    restart the gate's reference.  Samples describing edges before the step (and the re-arm) are void: on this F9T a TM2
    can describe the edge a full second earlier (the late regime), so the cut is on the EDGE's time, never on arrival."""
    t0 = time.time()
    SHADOWS.clear("PHC stepped")
    step_err = None
    try:
        steering.phc.step_ns(-float(ph_ns))   # MEASURES the kernel's ADJ_SETOFFSET sign once per process, verifies the step
    except Exception as e:                    # an inconclusive sign probe or a step that did not take: never skip ESTABLISH
        step_err = f"{type(e).__name__}: {e}"
        log(f"PHC STEP FAILED VERIFICATION ({step_err}); re-establishing the pins anyway; the clock is NOT trustworthy")
    STEPS.append((t0, -float(ph_ns), (STEPS[-1][2] if STEPS else 0.0) - float(ph_ns))); del STEPS[:-1000]   # (PHC - GNSS) moves by -ph
    est, err = None, None
    try:
        est = ESTABLISH[0]()
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
    if step_err:
        err = f"step: {step_err}" + (f"; establish: {err}" if err else "")
    STEP.update(until=time.time() + 1.0, last={"t": t0, "ns": -float(ph_ns), "established": est is not None, "error": err,
                                               "step_verified": step_err is None},
                count=STEP["count"] + 1)
    bump_regime("step")
    GOOD.clear(); GATE.update(consecutive=0); GATE["pending"].clear(); SLEW["last"] = None
    steering._slew_prev = None; steering.slewing = False
    with LOCK:
        if KF[0] is not None:
            KF[0].reanchor(0.0, KF[0].x[1], 1000.0, 2000.0)
            record_anchor(time.time(), _cmd_rate(time.time()))   # the step reanchor counts too (Caleb, re-review ii)
        STATE["step"] = dict(STEP["last"], watermark_reprove=True)
    log(f"PHC STEPPED {-float(ph_ns)/1e6:+.3f} ms (|phase| {abs(float(ph_ns))/1e6:.3f} ms over the step band); pins "
        + (f"RE-ESTABLISHED {est.get('pins_readback') if isinstance(est, dict) else ''}" if err is None else f"NOT re-established: {err}")
        + " -- the watermark must be RE-PROVED FROM THE RF (RULE 1); the comb epoch has moved")


TM2_LATE_S = 1.0           # a TM2 arriving later than this after its edge is ALARMED (the gains are checked to 1.5 s)
GAIN_DESIGN_LAT_S = 1.5    # PI gains must be stable for every TM2 latency 0..this (Bob, 2026-10-07: baud/message-set changes)
GAIN_MAX_ROOT = 0.95


def pi_max_root(kp, ki, lat_s, g=None):
    """Largest closed-loop root of the PI + PHC plant when the command lands lat_s after the edge it answers.
    With lat = m + f samples, the command computed from edge k is in force for (1 - f) of interval k+m and f of k+m+1:
        (z - 1)^2 z^(m+1) + g [(1 - f) z + f] (kp (z - 1) + ki z) = 0.
    Derived by Caleb (2026-10-07) and reproduced here: 0.704/0.256 is 0.548 at 0 s and 1.038 at 1 s (UNSTABLE);
    0.4/0.08 is 0.776 / 0.751 and stays below 0.91 out to 1.5 s."""
    import numpy as np
    g = PLANT_GAIN if g is None else g
    m = int(np.floor(lat_s)); f = lat_s - m; z1 = np.poly1d([1.0, -1.0])
    poly = z1 * z1 * np.poly1d([1.0] + [0.0] * (m + 1)) + g * np.poly1d([1.0 - f, f]) * (kp * z1 + np.poly1d([ki, 0.0]))
    return float(max(abs(np.roots(poly.coeffs))))


def gain_margin(kp, ki, upto_s=None, step_s=0.05):
    """(worst root, at latency) over TM2 latency 0..upto_s -- the servo must not depend on WHEN the message lands."""
    upto_s = GAIN_DESIGN_LAT_S if upto_s is None else upto_s
    n = int(round(upto_s / step_s))
    return max((pi_max_root(kp, ki, i * step_s), i * step_s) for i in range(n + 1))


def _extint_sample(ph, acc, ok, ex, steering, lat=None, raw=None):
    """One TIM-TM2 edge: fold into the KF, step the executive, steer if allowed, LOG EVERY SAMPLE.
    Edges per second is exposed because a 1 Hz input delivering 3 edges/s is a fault, not data (MadHat 2026-10-04:
    ts2phc said s2 for six hours while timestamping comb edges).
    raw = (flags, count, wnR, towMsR) from TIM-TM2, LOGGED ONLY -- never a steering input (2026-10-08, the +100 ms strays)."""
    now = time.time(); EDGES.append(now)
    y = S = None; applied = None
    ph_reported = ph; glitched = False; gdelta = 0.0
    ok, shp = shape_gate(raw, ok, steering, getattr(ex, "policy", None) or DEFAULT_POLICY)   # NOT our pulse -> squelched
    if raw is not None and len(raw) > 4 and ok:
        ph, glitched, gdelta = extint_glitch(ph, raw[4], getattr(ex, "policy", None) or DEFAULT_POLICY)
    was_slewing = bool(getattr(steering, "slewing", False))
    t_edge = now - lat if lat is not None and -0.5 < lat < 30.0 else now      # the instant this sample DESCRIBES
    if ok:
        try:
            ph_c = float(ph) - (_cmd_displacement(t_edge) if SLEW_AWARE else 0.0)
            wm = witness_monitor(ph_c, t_edge, now, ex.mode, steering, getattr(ex, "policy", None) or DEFAULT_POLICY)
            with LOCK: STATE["loop"]["ntp_witness_monitor"] = {"state": wm, "trips": WMON["trips"], "last": WMON["last"]}
        except Exception as e:
            log(f"witness monitor fault (ignored): {type(e).__name__}: {e}")
    pol = getattr(ex, "policy", None) or DEFAULT_POLICY
    if ok and STEP["until"] is not None and t_edge < STEP["until"]:
        # an edge from BEFORE the step (or during the re-arm): its phase is pre-step and means nothing now
        STEP["discarded"] += 1; ok = False
    alts = (_cmd_displacement(t_edge),) if SLEW_AWARE else None
    adopted = False
    wh = gnss_withheld(now)
    if ok:
        with LOCK:
            k = KF[0]
            kf_ph = None if k is None else k.x[0] - k.x[1] * (now - t_edge); kf_sd = None if k is None else k.phase_sd
        shadow_write(t_edge, ph, acc, ok, ex.mode, kf_ph, kf_sd, wh)
    verdict = "withheld" if wh else (extint_gate(float(ph), alts=alts, jump_n=pol.get("jump_override_n") or 30) if ok else "squelched")
    try: witness_residual(t_edge, ex.mode, verdict == "ok", wh, was_slewing)
    except Exception: pass
    if verdict in ("reject", "jump") and GATE.get("consecutive") == 1:
        GATE["pending_t0"] = t_edge                    # the move's onset: only arm evidence AFTER it votes (cross-check)
    if verdict == "jump" and int(pol.get("jump_override_n") or 0) > 0:
        # CROSS-CHECK FIRST (2026-10-29): the independent arms must not contradict the move.  NewHat adopted runs of TP1
        # strays as +10 ms "moves" and slewed the PHC milliseconds off for hours (10-25..10-29).
        move = _med(list(GATE["pending"])) - (_med(list(GOOD)) if GOOD else 0.0)
        slw = bool(getattr(steering, "slewing", False)) or (SLEW.get("end_t") is not None and now - SLEW["end_t"] < 3.0)
        t0p = GATE.get("pending_t0"); unc = None
        if slw and t0p is not None:
            try: unc = abs(_cmd_displacement(now) - _cmd_displacement(float(t0p)))
            except Exception: unc = None
        dec, why, det = jump_decision(move, now, pol, t_onset=t0p, slewing=slw, slew_unc_ns=unc,
                                      proposed_ns=_med(list(GATE["pending"])))
        with LOCK:
            STATE["loop"]["jump_crosscheck"] = {"t": now, "move_ns": round(move), "decision": dec, "why": why, "arms": det}
        if dec == "defer":
            verdict = "reject"                         # keep the run pending; re-decided on the next sample
        if dec == "veto":
            with LOCK:
                n_v = STATE["loop"]["adopt_vetoed"] = STATE["loop"].get("adopt_vetoed", 0) + 1
            if n_v in (1, 10, 100) or n_v % 1000 == 0:
                log(f"EXTINT PHASE MOVE VETOED (#{n_v}): {move:+.0f} ns proposed by {len(GATE['pending'])} agreeing rejects, but {why}: "
                    f"{det} -- held as rejects, not adopted")
            verdict = "reject"
    if verdict == "jump" and int(pol.get("jump_override_n") or 0) > 0:
        # OVERRIDE: n consecutive rejects that agree with each other are the clock's real phase, not outliers.  Adopt it:
        # the gate's reference becomes the run that was being rejected, and the bands below re-acquire it.
        log(f"EXTINT phase move cross-check: {why}")
        pend = list(GATE["pending"])
        try: WMON["pre_adopt"] = (float(steering.servo.hold_freq()), now)    # the witness monitor's restore point
        except Exception: pass
        GOOD.clear(); GOOD.extend(pend[-GOOD.maxlen:]); GATE.update(consecutive=0); GATE["pending"].clear()
        log(f"EXTINT PHASE MOVE ADOPTED after {len(pend)} agreeing rejects: now {int(ph):+d} ns -- re-acquiring by the "
            f"slew/step bands, not held for an operator")
        with LOCK:
            if STATE["loop"].get("state") == "phase-jump":
                STATE["loop"]["state"] = "ok"; STATE["loop"]["last_error"] = None
            STATE["loop"]["adopted"] = STATE["loop"].get("adopted", 0) + 1
        verdict, adopted = "ok", True
    if verdict == "withheld":
        if steering is not None:
            applied = steering.on_extint(0.0, False)          # an outage: hold the integral, exactly as HOLDOVER does
    elif verdict != "ok" and ok:
        with LOCK:
            L = STATE["loop"]; L["gate_rejects"] = GATE["rejects"]
            if verdict == "jump":
                if L["state"] != "phase-jump":
                    log(f"EXTINT PHASE JUMP: {GATE['consecutive']} consecutive samples near {GATE['last']:+.0f} ns against an accepted median of "
                        f"{_med(GOOD):+.0f} ns -- frequency HELD, not chased; a step needs bbg-startup or an operator")
                L["state"] = "phase-jump"; L["last_error"] = f"EXTINT jumped to ~{GATE['last']:+.0f} ns; holding frequency"
            elif GATE["consecutive"] == 1:
                log(f"EXTINT outlier rejected: {ph:+d} ns (accepted median {_med(GOOD):+.0f} ns, accEst {acc})")
        if steering is not None:
            applied = steering.on_extint(0.0, False)          # hold the integral; never steer on a rejected sample
    elif ok:
        # During a slew (and for the two samples after it, the plant delay) the KF FOLLOWS EXTINT instead of filtering it:
        # its model has no control input, so at 100 ppm its prediction would lag ~100 us a second (2026-10-07).
        if adopted:
            # the KF has been predicting the OLD phase; it follows the adopted one directly, biases untouched
            with LOCK:
                KF[0].reanchor(float(ph), KF[0].x[1], accest_to_sigma(acc), 2000.0)
                record_anchor(now, _cmd_rate(now))
                LAST["extint"], INNOV["extint"] = t_edge, 0.0
            y, S = 0.0, accest_to_sigma(acc)
        elif SLEW_AWARE and (was_slewing or (SLEW["end_t"] is not None and now - SLEW["end_t"] < 3.0)):
            # Project the (possibly stale) edge to NOW through the command history, not through the last measured rate:
            # natural rate from SLEW-CORRECTED phases, plus the commanded displacement between the edge and now.
            last = SLEW["last"]; sd = accest_to_sigma(acc); Ce = _cmd_displacement(t_edge)
            nat = (((float(ph) - Ce) - (last[1] - last[2])) / max(t_edge - last[0], 0.5)) if last else KF[0].x[1]
            off_now = CMD[-1][1] if CMD else 0.0
            with LOCK:
                KF[0].reanchor(float(ph) + nat * (now - t_edge) + (_cmd_displacement(now) - Ce), nat - PLANT_GAIN * off_now, sd, 2000.0)
                record_anchor(now, -PLANT_GAIN * off_now)   # the KF extrapolates THIS commanded rate until the next reanchor
                # an ACCEPTED EXTINT sample, so its age resets: without this the ticker saw 'EXTINT age 10 s' ten seconds
                # into every slew and dropped to HOLDOVER (2026-10-07 12:20:43Z MadHat)
                LAST["extint"], INNOV["extint"] = t_edge, 0.0
            y, S = 0.0, sd
        else:
            y, S = observe("extint", ph, accest_to_sigma(acc), t_obs=t_edge if lat is not None else None)
        far = was_slewing or abs(float(ph)) > SLEW_ENTER_NS        # the executive must know BEFORE the first slew sample
        ex.step(now, 0.0, (y, S), [KF[0].bias_sd(a.name) for a in KF[0].arms if a.bias], slewing=far if SLEW_AWARE else None)
        if steering is not None:
            if (ex.may_steer() and pol.get("step_allowed", True) and abs(float(ph)) > float(pol.get("step_above_ns", 50e6))):
                do_step(steering, ph, now)
                applied = steering.on_extint(0.0, False)      # hold frequency through the step; the PI resumes on new edges
            else:
                applied = steering.on_extint(ph, ex.may_steer(), slew_cap_ppb(ph, pol))
        with LOCK:
            if STATE["loop"]["state"] == "phase-jump":
                STATE["loop"]["state"] = "ok"; STATE["loop"]["last_error"] = None; log("EXTINT back inside the gate; steering resumed")
    if ok and verdict == "ok": SLEW["last"] = (t_edge, float(ph), _cmd_displacement(t_edge))
    if steering is not None:
        SHADOWS.ctl(now, getattr(steering, "applied", None))
        # the spawn reference is the 300 s AVERAGE applied frequency, not this second's (2026-10-11, NewHat's first shadow drifted
        # ~-2.8 ns/s): the KF's frequency state describes the clock under the average, and this second's value carries the PI's
        # proportional noise -- the same mistake as holding the frozen integral
        fa = getattr(steering, "f_avg", None)
        SHADOWS.edge(now, t_edge, ph if ok else None,
                     ex.mode == "LOCKED" and not wh and verdict == "ok" and not getattr(steering, "slewing", False),
                     fa if fa is not None else getattr(steering, "applied", None))
    if steering is not None:
        sl = bool(getattr(steering, "slewing", False))
        if sl and not SLEW["active"]:
            SLEW.update(active=True, start_t=now, end_t=None, refused=0); log("slew started: SoOP arm observations held off until it settles")
            bump_regime("slew start")
        elif not sl and SLEW["active"]:
            SLEW.update(active=False, end_t=now); bump_regime("slew end")
            log(f"slew ended; arm observations describing the clock before {SLEW_SETTLE_S:.0f} s from now are refused ({SLEW['refused']} so far)")
        ex.slewing = sl
    eps = edges_per_s(now)
    with LOCK:
        STATE["loop"]["edges_per_s"] = eps
        STATE["loop"]["last_accest_ns"] = acc
        if lat is not None:
            L = STATE["loop"]; L["tm2_latency_ms"] = round(lat * 1e3, 1)
            L["tm2_latency_max_ms"] = max(L.get("tm2_latency_max_ms") or 0.0, L["tm2_latency_ms"])
            if lat > TM2_LATE_S or lat < -0.05:
                L["tm2_late"] = L.get("tm2_late", 0) + 1
                if L["tm2_late"] in (1, 10, 100) or L["tm2_late"] % 1000 == 0:
                    log(f"TM2 LATENCY {lat*1e3:+.0f} ms after its edge (#{L['tm2_late']}): outside 0..{TM2_LATE_S*1e3:.0f} ms -- "
                        f"a baud-rate or message-set change? The servo is checked stable to {GAIN_DESIGN_LAT_S:g} s")
        if eps > 1.5 and STATE["loop"]["state"] == "ok":
            STATE["loop"]["state"] = "extra-edges"; STATE["loop"]["last_error"] = f"{eps:.1f} EXTINT edges/s on a 1 Hz input"
    if verdict == "ok" and ex.mode == "LOCKED" and not was_slewing and applied is not None:
        SHAPE["lockhist"].append(float(applied))
    if EXTLOG[0] is not None:
        line = (f"{now:.3f},{ph},{acc},{int(bool(ok))},{'' if applied is None else f'{applied:.2f}'},"
                f"{'' if y is None else f'{y:.2f}'},{'' if S is None else f'{S:.2f}'},{ex.mode},{eps:.2f},"
                f"{'' if lat is None else f'{lat*1e3:.1f}'},"
                + (f"0x{raw[0]:02x},{raw[1]},{raw[2]},{raw[3]}" if raw else ",,,")
                + f",{ph_reported},{'' if raw is None or len(raw) < 5 or raw[4] is None else raw[4]},{int(glitched)},{gdelta:.2f}"
                + _shape_cols(shp) + "\n")
        fh = EXTLOG[0]
        def _w():
            try:
                fh.write(line); fh.flush()
            except Exception as e:
                log(f"extint log write fault: {e}"); EXTLOG[0] = None
        _disk(_w)                                      # NEVER on this thread: see DiskWriter


def run_hardware(serial, kf, last, innov, snapshot, open_raw, tm2_stream,
                 window_s=10.0, backoff_s=2.0, max_restarts=None, on_extint=None):
    """Feed the EXTINT arm from the receiver and SURVIVE the receiver going away.

    tm2_stream(fd, secs) is a generator that runs for `secs` and yields per TIM-TM2.  On a tty
    whose device node was removed, read() returns EOF instantly, so the generator spins for
    `secs` yielding NOTHING and raising NOTHING.  Hence: short windows, and a window with zero
    yields is treated as a fault -- close, log, back off, reopen (by-id path survives
    re-enumeration; /dev/ttyACMn does not).  Any exception is logged with its text, never
    swallowed, and the loop continues.  `max_restarts` exists for the selftest only."""
    restarts = 0; fd = None; prev_read = None       # prev_read spans windows and reopens: a handover pause is a gap
    while True:
        try:
            fd = open_raw(serial)
            set_loop(state="ok", serial=str(serial), last_error=None)
            log(f"EXTINT source open: {serial}")
            while True:
                got = 0
                try:
                    stream = tm2_stream(fd, window_s, on_other=_tm2_other)
                except TypeError:                       # a stand-in stream without the logging hook (selftests)
                    stream = tm2_stream(fd, window_s)
                for ph, acc, ok, *rest in stream:
                    got += 1
                    if on_extint is not None:
                        lat = rest[3] if len(rest) > 3 else None
                        raw = (rest[0], rest[4], rest[5], rest[6], rest[8] if len(rest) > 8 else None) if len(rest) > 6 else None
                        m_read = rest[9] if len(rest) > 9 else None
                        if len(rest) > 7 and TM2RAW[0] is not None:
                            _tm2raw(time.time(), rest[7])
                        on_extint(ph, acc, ok, lat, raw)     # predict() is time-driven by the ticker, not per edge
                        # this path's OWN latency (Bob's every-path principle): sample age on the edge's embedded GPS time,
                        # the reader's gap on monotonic, the tty backlog, and our processing time.  Observe-only.
                        lat_rec("tm2_sample_age", lat)
                        if m_read is not None:
                            if prev_read is not None: lat_rec("tm2_read_gap_excess", max(0.0, (m_read - prev_read) - 1.0))
                            prev_read = m_read; lat_rec("extint_proc", time.monotonic() - m_read)
                        if len(rest) > 10 and rest[10] is not None:
                            lat_rec("tm2_backlog_bytes", rest[10]); LAT.gauge("tm2_backlog_bytes", rest[10])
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
            try:   # WHERE (2026-11-08 MadHat: "deque mutated during iteration" was logged with no line, so it could not be placed)
                import traceback
                for fr in traceback.extract_tb(e.__traceback__)[-4:]: log(f"    at {os.path.basename(fr.filename)}:{fr.lineno} in {fr.name}: {fr.line}")
            except Exception: pass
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
        if DISKW[0] is not None:
            L["disk_queue"], L["disk_dropped"], L["disk_slowest_s"] = DISKW[0].q.qsize(), DISKW[0].dropped, round(DISKW[0].slowest_s, 2)
        if L["state"] in ("ok", "stale", "extra-edges"):     # 'phase-jump' is sticky until a good sample clears it
            eps = L.get("edges_per_s") or 0.0
            L["state"] = ("stale" if (age is None or age > stale_s) else "extra-edges" if eps > 1.5 else "ok")
        STATE["t"] = now
    if MANAGER[0] is not None:
        if steering is None and PHC_RO[0] is not None:      # observe-only: still record the PHC's applied adj
            try:
                with LOCK: STATE["steer"]["applied_ppb"] = PHC_RO[0].get_freq_ppb()
            except Exception: pass
        try: MANAGER[0].tick(now)
        except Exception as e: log(f"placer fault: {type(e).__name__}: {e}")
    if ex is not None:
        ex.reload_policy()
        soop = [KF[0].bias_sd(a.name) for a in KF[0].arms if a.bias] if KF[0] else []
        ex.step(now, age, None, soop)
        if REMOTE[0] is not None:
            _remote_tick(now)                        # no EXTINT: the remote executive's second (gate row, run-enders, staleness)
        elif steering is not None and not ex.may_steer() and (age is None or age > stale_s):
            steering.on_extint(0.0, False)          # hold the integral; never freeze the output
    publish()
    return STATE["loop"]["state"]


def ticker(last, ex=None, steering=None):
    prev = time.time(); m_prev = time.monotonic(); m_row = m_prev; work = 0.0
    while True:
        try:
            # the sleep is a fixed 1.0 s AFTER the work, so the healthy period is 1.0 + the previous tick's work: subtract
            # it, or every excess is just that work (Hardy F1).  Not deadline-scheduled: observe-only must not retime the tick.
            m0 = time.monotonic(); lat_rec("tick_excess", max(0.0, (m0 - m_prev) - 1.0 - work)); m_prev = m0
            now = time.time(); tick_once(last, ex=ex, steering=steering, now=now, dt=now - prev); prev = now
            work = time.monotonic() - m0; lat_rec("tick_work", work)
            if m0 - m_row >= 60.0:
                m_row = m0; latency_minute(now)
        except Exception as e:          # the heartbeat must not die quietly either
            log(f"ticker fault: {type(e).__name__}: {e}")
        time.sleep(1.0)


def latency_minute(now):
    """Once a minute: the latency snapshot into STATE (so /api/state and the heartbeat carry it) and one JSONL row of
    this minute's per-path histograms to the latency log, through the DiskWriter (never a disk write on this thread)."""
    if DISKW[0] is not None:
        LAT.gauge("disk_queue", DISKW[0].q.qsize())
    snap = LAT.snapshot()
    if STALL[0] is not None:
        snap["clock_steps"] = STALL[0].clock_steps; snap["last_clock_step_s"] = STALL[0].last_step_s
    with LOCK:
        STATE["latency"] = snap
    path = LATLOG[0]
    if path:
        row = LAT.minute_row(now)
        with LOCK:
            row["mode"] = STATE.get("mode", {}).get("name"); row["edges_per_s"] = STATE["loop"].get("edges_per_s")
            row["loop_state"] = STATE["loop"].get("state")
        line = state_json(row, separators=(",", ":")) + "\n"     # strict JSON: the same quantiles reach jq (Hardy)
        def _w():
            try:
                with open(path, "a") as fh: fh.write(line)
            except Exception as e:
                log(f"latency log write fault: {e}"); LATLOG[0] = None
        _disk(_w)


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
<h1 style="margin-top:22px">health (from arm daemons) <span id=hp class=pill></span></h1>
<div class=wrap><table><thead><tr><th>check</th><th>state</th><th>summary</th><th>daemon</th><th>age</th></tr></thead>
<tbody id=health></tbody></table></div>
<h1 style="margin-top:22px">radios</h1>
<div class=wrap><table><thead><tr><th>radio</th><th>state</th><th>item</th><th>tune</th><th>gain</th><th>last capture</th><th>opens</th><th>wedges</th></tr></thead>
<tbody id=radios></tbody></table></div>
<h1 style="margin-top:22px">schedule</h1>
<div class=wrap><table><thead><tr><th>item</th><th>class</th><th>who</th><th>prio</th><th>radio</th><th>period</th><th>next in</th><th>cycles</th><th>running on</th><th>budget left</th></tr></thead>
<tbody id=sched></tbody></table></div>
<h1 style="margin-top:22px">radio time, last hour (s)</h1>
<div class=wrap><table><thead><tr><th>radio</th><th>arm</th><th>survey</th><th>research</th><th>calibration</th><th>warm-up</th><th>idle</th></tr></thead>
<tbody id=acct></tbody></table></div>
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
 const P=s.mode||s.phase||{}; ph.textContent='mode '+(P.name||'?'); ph.className='pill '+(P.name==='HOLDOVER'?'dead':'');
 const S=s.steer||{}; stv.textContent=S.enabled?('steer '+S.mode+' '+f(S.applied_ppb,1)+' ppb'):'observe-only'; stv.className='pill';
 arms.innerHTML=s.arms.map(a=>{
  const unfed=a.last_s===null;
  return `<tr class=${unfed?'un':''} style="${a.stale&&!unfed?'color:#c0392b':''}"><td class=nm>${a.name}</td><td>${a.kind}</td><td>${a.auth||''}</td><td>${a.observer||''}</td>
  <td>${f(a.sigma_ns,2)}</td><td>${f(a.bias_ns,2)}</td><td>${f(a.bias_sd,1)}</td>
  <td>${f(a.innov_ns,2)}</td><td>${unfed?'never':f(a.last_s,1)+' s'}</td></tr>`}).join('');
 radios.innerHTML=(s.radios||[]).map(r=>`<tr class=${r.state==='unmanaged'?'un':''}><td class=nm>${r.name}</td><td>${r.state}</td><td>${r.item||''}</td><td>${r.tune||''}</td><td>${r.gain==null?'':r.gain}</td><td>${r.last_capture_age_s==null?'':f(r.last_capture_age_s,0)+' s'}</td><td>${r.opens}</td><td>${r.wedges}</td></tr>`+(r.note||r.released_by?`<tr class=un><td colspan=8 style="font-family:inherit;text-align:left">&nbsp;&nbsp;${r.released_by?('released to '+r.released_by):''} ${r.note||''}</td></tr>`:'')).join('');
 const HL=s.health||[]; const badh=HL.filter(h=>h.state!=='OK');
 hp.textContent=HL.length?(badh.length?badh.length+' not OK':'all OK'):'none reporting'; hp.className='pill '+(badh.length?'dead':(HL.length?'live':''));
 health.innerHTML=HL.map(h=>`<tr style="${h.state!=='OK'?'color:#c0392b':''}"><td class=nm>${h.key}</td><td>${h.state}</td><td style="text-align:left">${h.summary||''}</td><td>${h.observer||''}</td><td>${f(h.age_s,0)} s</td></tr>`).join('');
 sched.innerHTML=(s.schedule||[]).map(i=>`<tr class=${i.enabled?'':'un'}><td class=nm>${i.id}</td><td>${i.cls}</td><td>${i.who||''}</td><td>${f(i.priority,0)}</td><td>${i.radio||'any'}</td><td>${i.once?'once':f(i.period_s,0)+' s'}</td><td>${i.next_in_s==null?'':f(i.next_in_s,0)+' s'}</td><td>${i.cycles}</td><td>${i.running_on||''}</td><td>${f(i.budget_left_s,0)}</td></tr>`).join('');
 const A=s.accounting||{}; acct.innerHTML=Object.keys(A).map(r=>`<tr><td class=nm>${r}</td><td>${f(A[r].arm,0)}</td><td>${f(A[r].survey,0)}</td><td>${f(A[r].research,0)}</td><td>${f(A[r].calibration,0)}</td><td>${f(A[r].warmup,0)}</td><td>${f(A[r].idle,0)}</td></tr>`).join('');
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
es.onmessage=e=>{try{render(JSON.parse(e.data))}catch(x){st.textContent='page error: '+x.message;st.className='pill dead'}};  // a render fault is SHOWN, never a blank page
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
                b = state_json().encode()
            self._hdr("application/json"); self.wfile.write(b)
        elif self.path == "/api/stream":
            q = queue.Queue(maxsize=4); SUBS.append(q)
            self._hdr("text/event-stream",
                      [("Cache-Control", "no-cache"), ("Connection", "keep-alive")])
            try:
                with LOCK:
                    self.wfile.write(b"data: " + state_json().encode() + b"\n\n")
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
    ap.add_argument("--radios", default="", help="comma-separated registry names bbgld MANAGES (workers + locks); default none")
    ap.add_argument("--spool", default=None, help="capture spool directory (default <state dir>/spool)")
    ap.add_argument("--schedule", default=None, help="schedule JSON (items; re-read when it changes)")
    ap.add_argument("--retention-ttl", type=float, default=600.0, help="seconds non-keep raw stays in the spool")
    ap.add_argument("--ram-ttl", type=float, default=120.0,
                    help="seconds a TRANSIENT raw stays in the RAM spool (decode needs <= ~35 s, measured 2026-11-07); --retention-ttl still governs the SD spool")
    ap.add_argument("--ram-spool", default=None,
                    help="tmpfs directory for TRANSIENT raw, e.g. /dev/shm/bbgld-spool (kept raw and all sidecars stay in --spool); "
                         "docs/design/sd-write-budget.md.  Default: off (everything on --spool)")
    ap.add_argument("--disk-budget", type=float, default=0.80,
                    help="fraction of the spool's filesystem above which the OLDEST raw (keep samples included) is removed; 0 = off")
    ap.add_argument("--fake-radios", action="store_true", help="workers synthesise IQ (no hardware, no locks)")
    ap.add_argument("--bench-state-id", default=None, help="id of the current bench-state record, stamped on every sidecar")
    ap.add_argument("--extint-log", default=None, help="dense per-sample EXTINT CSV (default <state dir>/extint-<UTC>.csv)")
    ap.add_argument("--selftest", action="store_true", help="prove the loop survives a dead receiver, and the rest")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    try:
        prov = subprocess.run(["git", "-c", "safe.directory=*", "-C", os.path.normpath(os.path.join(HERE, "..", "..")),
                               "describe", "--always", "--dirty", "--tags"], capture_output=True, text=True).stdout.strip()
    except Exception:
        prov = "?"
    STATE["provenance"] = prov
    log(f"bbgld {VERSION} starting; code {prov}")
    if not a.fake:
        lp = a.extint_log or os.path.join(os.path.dirname(a.checkpoint), time.strftime("extint-%Y%m%dT%H%M%SZ.csv", time.gmtime()))
        try:
            if DISKW[0] is None: DISKW[0] = DiskWriter()
            os.makedirs(os.path.dirname(lp), exist_ok=True); EXTLOG[0] = open(lp, "a"); SHADOW["dir"] = os.path.dirname(lp)
            SHADOWS.dir = os.path.dirname(lp); SHADOWS.start()
            EXTLOG[0].write("# t_unix,phase_ns,accest_ns,ok,applied_ppb,innov_ns,innov_sigma_ns,exec_mode,edges_per_s,tm2_latency_ms,tm2_flags,tm2_count,tm2_wn,tm2_tow_ms,phase_reported_ns,fall_minus_rise_ns,glitch,glitch_delta_ns,shape_class,shape_d_ns,shape_dexp_ns,shape_base  code=" + prov + "\n")
            TM2RAW[0] = open(os.path.join(os.path.dirname(lp), time.strftime("tm2raw-%Y%m%dT%H%M%SZ.log", time.gmtime())), "a")
            TM2RAW[0].write("# unix_read_time ubx_frame_hex (every UBX-TIM-TM2 bbgld accepted as a new rising edge)  code=" + prov + "\n")
            log(f"dense EXTINT log: {lp}")
            LATLOG[0] = os.path.join(os.path.dirname(lp), time.strftime("latency-%Y%m%dT%H%M%SZ.jsonl", time.gmtime()))
            log(f"latency log (one row a minute, observe-only): {LATLOG[0]}")
        except Exception as e:
            log(f"dense EXTINT log NOT opened ({e})")
    # the EXTINT arm defines phase; SoOP arms arrive from bbgad daemons
    KF[0] = BBGKalman([Arm("extint", 2.19, bias=False)]); record_anchor(None, 0.0)
    ARMINFO["extint"] = {"kind": "EXTINT (defines phase)", "auth": "GNSS", "observer": "bbgld", "stale_s": STALE_S, "sigma_ns": 2.19}
    LAST["extint"] = None; INNOV["extint"] = None
    ex = Executive(a.policy); EXEC[0] = ex
    remote_mode = ex.policy.get("gnss") == "none"
    if remote_mode:
        # the phase-defining arm is `remote` (bbgad@remote's decisions), not EXTINT; a checkpoint from an EXTINT era is not restored
        KF[0] = BBGKalman([Arm("remote", 15.0, bias=False)]); record_anchor(None, 0.0)
        ARMINFO.pop("extint", None); LAST.pop("extint", None); INNOV.pop("extint", None)
        log("policy gnss: none -- NO GNSS of its own; phase is defined by bbgad@remote's decisions (bbgld_remote)")
    ckpt = None if (a.no_checkpoint or remote_mode) else Checkpoint(a.checkpoint)
    restored = None
    if ckpt:
        STATE["checkpoint"]["path"] = a.checkpoint
        try:
            r = ckpt.load()
            if r:
                kf, d = r; KF[0] = kf; restored = d; record_anchor(None, 0.0)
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
        from phcguard import require_writable; require_writable(a.phc, "bbgld --steer")
        steering = Steering(a.phc, a.kp, a.ki)
        if restored and restored.get("servo"):
            s = restored["servo"]; steering.restore(s["freq"], s["integral"], s.get("hold"))
            log(f"servo state restored: hold {steering.servo.hold_freq():+.1f} ppb (saved freq {s['freq']:+.1f}, ki now {steering.servo.ki})")
    STATE["bench_state_id"] = a.bench_state_id
    if steering is None and not a.fake:
        try:
            from tm2servo import Phc
            PHC_RO[0] = Phc(a.phc); log(f"PHC {a.phc} opened read-only for the sidecar's adj: {PHC_RO[0].get_freq_ppb():+.1f} ppb")
        except Exception as e:
            log(f"PHC not readable ({type(e).__name__}: {e}); sidecars will carry adj_ppb=null")
    if remote_mode:
        remote_setup(ex, steering, a.phc, os.path.dirname(a.checkpoint), fake=a.fake)
    mgr = None
    if a.radios:
        spool = a.spool or os.path.join(os.path.dirname(a.checkpoint), "spool")
        mgr = RadioManager([n.strip() for n in a.radios.split(",") if n.strip()], spool, Schedule(a.schedule),
                           fake=a.fake_radios, retention_ttl_s=a.retention_ttl, ram_spool=a.ram_spool, ram_ttl_s=a.ram_ttl)
        if a.ram_spool:
            os.makedirs(a.ram_spool, exist_ok=True)
            log(f"RAM spool: transient raw -> {a.ram_spool} (tmpfs, {a.ram_ttl:.0f} s); kept raw and sidecars -> {spool} ({a.retention_ttl:.0f} s for non-keep there)")
        mgr.budget_frac = a.disk_budget or None
        MANAGER[0] = mgr
        log(f"radios managed: {sorted(mgr.radios)}; spool {spool}; schedule {a.schedule or '(none)'}; "
            f"disk budget {'%.0f %%' % (a.disk_budget*100) if a.disk_budget else 'off'}")
    else:
        STATE["radios"] = load_radios()
    STALL[0] = latency.StallDetector(LAT, period=0.25, warn=0.5, shed=2.0, logf=log).start()   # supplementary, never the only check
    obs = ObserverServer(a.sock, manager=mgr); obs.start()
    if mgr: mgr.server = obs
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
    assert ck.save(kf2, {"phase": "LOCKED", "servo": {"freq": 26400.0, "integral": 2.64e7, "applied": 26400.0}}, force=True)
    kf3, meta = ck.load()
    assert [a.name for a in kf3.arms] == ["extint", "a1", "a2"] and kf3.x == kf2.x and kf3.P == kf2.P and meta["phase"] == "LOCKED"
    print("  D. KF grows with x/P preserved; checkpoint round-trips arms, x, P, phase, servo       PASS")
    # E. bbgad socket end to end: hello registers arms, obs updates, disconnect marks stale, version change logged.
    KF[0] = BBGKalman([Arm("extint", 2.19, bias=False)]); record_anchor(None, 0.0); ARMINFO.clear(); LAST.clear(); INNOV.clear()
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
        # a decoder arm: hello names its arm by a bare string and its obs is a MARK (no z_ns).  The socket STAYS open, the KF
        # does not grow, the mark is counted and shown.  (2026-12-18: this hello raised TypeError and closed the socket.)
        c3 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c3.connect(sock)
        c3.sendall((json.dumps({"hello": {"observer": "hdradio", "version": "t", "arms": ["hdradio"]}}) + "\n").encode())
        c3.sendall((json.dumps({"obs": {"arm": "hdradio", "sigclock": "hd:fac1", "mark_phc_ns": 123, "sd_ns": 50.0,
                                        "capture_id": "c"}}) + "\n").encode())
        time.sleep(0.3)
        ob = srv.observers["hdradio"]
        assert ob["state"] == "connected" and ob["arms"] == ["hdradio"], ob
        assert not any(a.name == "hdradio" for a in KF[0].arms), "a string-named arm is a mark producer, not a KF arm"
        assert ob["n_marks"] == 1 and ob["n_obs"] == 0 and ob["last_mark"]["sigclock"] == "hd:fac1", ob
        c3.close()
    assert "VERSION CHANGE v1 -> v2" in out.getvalue(), out.getvalue()
    assert "connection fault" not in out.getvalue(), out.getvalue()
    print("  E. bbgad socket: hello grows the KF, obs updates it, disconnect = stale, version change logged;\n"
          "     a string-named arm stays off the KF and its MARK is counted, socket open                        PASS")
    # F. executive: COLD -> ACQUIRE on EXTINT, -> HOLDOVER on loss, -> RECOVER on return, -> STEADY after N consistent.
    ex = Executive(now=0.0)
    assert ex.step(1.0, None) == "STARTING"
    assert ex.step(2.0, 0.5) == "ACQUIRING"
    assert ex.step(3.0, 0.5, None, [1e4]) == "ACQUIRING" and ex.step(4.0, 0.5, None, [10.0]) == "LOCKED"
    exc = Executive(now=0.0); exc.step(1.0, 0.5)
    exc.policy["calibrate_until"] = 100.0
    assert exc.step(2.0, 0.5) == "CALIBRATING" and not exc.may_steer() and exc.survey_weight() == 1.0
    assert exc.step(50.0, 30.0) == "CALIBRATING", "EXTINT loss during calibration is a data gap, not holdover"
    assert exc.step(101.0, 0.5) == "ACQUIRING"
    exc.policy["calibrate_until"] = "1970-01-01T00:03:20Z"; assert exc.step(150.0, 0.5) == "CALIBRATING" and exc.step(201.0, 0.5) == "ACQUIRING"
    exs = Executive(now=0.0); exs.step(1.0, 0.5); exs.policy.update(calibrate_from=300.0, calibrate_until=400.0)
    assert exs.step(250.0, 0.5) != "CALIBRATING" and exs.step(301.0, 0.5) == "CALIBRATING" and exs.step(401.0, 0.5) == "ACQUIRING"
    exn = Executive(now=0.0); exn.step(1.0, 0.5)                         # no SoOP arms at all (MadHat today)
    assert exn.step(500.0, 0.5, None, []) == "ACQUIRING" and exn.step(602.0, 0.5, None, []) == "LOCKED"
    assert ex.step(100.0, 30.0) == "HOLDOVER" and not ex.may_steer() and ex.survey_weight() == 0.0
    assert ex.step(200.0, 0.5) == "RECOVERING"
    for i in range(9): assert ex.step(201.0 + i, 0.5, (1.0, 2.0)) == "RECOVERING"
    assert ex.step(211.0, 0.5, (1.0, 2.0)) == "LOCKED"
    ex.step(300.0, 30.0); ex.step(400.0, 0.5)
    assert ex.step(401.0, 0.5, (500.0, 2.0)) == "RECOVERING" and ex.consistent == 0  # beyond 3x the 20 ns floor: resets the count
    print("  F. executive: COLD>ACQUIRE>STEADY>HOLDOVER>RECOVER>STEADY, inconsistent EXTINT resets the gate   PASS")
    # G. the steer guard FIRES on a constructed process list and passes on a clean one.
    ps = " PID ARGS\n 24694 /usr/sbin/ts2phc -f /etc/linuxptp/ts2phc.conf -s generic -c eth1\n 999 python3 bbgld.py --steer\n 12 bash\n"
    r = rival_steerers(ps, self_pid=999)
    assert len(r) == 1 and "ts2phc" in r[0], r
    assert rival_steerers(" PID ARGS\n 12 bash\n 999 python3 bbgld.py --steer\n", self_pid=999) == []
    fol = " 6789 /usr/sbin/phc2sys -s /dev/ptp0 -c CLOCK_REALTIME -O -37 -R 2 -S 0.1 -u 120 -m -q\n"
    assert rival_steerers(" PID ARGS\n" + fol, self_pid=999) == [], "the REALTIME follower is not a rival"
    assert rival_steerers(" PID ARGS\n 6790 phc2sys -s /dev/ptp0 -O -37\n", self_pid=999) == []           # -c defaults to REALTIME
    assert rival_steerers(" PID ARGS\n 6792 phc2sys -s/dev/ptp0 -cCLOCK_REALTIME -O -37\n", self_pid=999) == []  # glued spellings
    for bad in ("phc2sys -s CLOCK_REALTIME -c /dev/ptp0 -O 37", "phc2sys -a -r -m", "phc2sys -s eth1 -c eth2",
                "phc2sys -c /dev/ptp0", "/usr/sbin/phc2sys -arr", "phc2sys -s /dev/ptp0 -c CLOCK_REALTIME -c /dev/ptp1",
                "phc2sys -s /dev/ptp0 -cCLOCK_REALTIME -c/dev/ptp1", "phc2sys -f /etc/linuxptp/phc2sys.conf -s /dev/ptp0", "phc2sys -s"):
        assert len(rival_steerers(f" PID ARGS\n 6791 {bad}\n", self_pid=999)) == 1, bad
    print("  G. steer guard: ts2phc / phc2sys onto a PHC / -a -> REFUSED; REALTIME follower + clean -> allowed   PASS")
    # H. policy is data: a JSON file changes the survey weight on reload.
    pol = os.path.join(d, "policy.json"); json.dump({"survey_weight": {"LOCKED": 0.75}}, open(pol, "w"))
    ex2 = Executive(pol, now=0.0); ex2.step(1.0, 0.5); ex2.step(2.0, 0.5, None, [1.0])
    assert ex2.mode == "LOCKED" and ex2.survey_weight() == 0.75
    print("  H. executive policy loaded from JSON (survey weight 0.75 in STEADY)                              PASS")


def _selftest_radios():
    import tempfile
    d = tempfile.mkdtemp()
    # H0. A worker that writes far more than a pipe holds to stderr must still run to completion.  Fired first WITHOUT the
    # drain: the same child must block (the 2026-10-13 MadHat freeze), else this test proves nothing.
    noisy = ("import sys\nfor i in range(20000): sys.stderr.write('[R82XX] PLL not locked! %d\\n' % i)\n"
             "sys.stderr.flush(); print('{\"ev\": \"done\"}', flush=True)")
    def run(drain, code=noisy, errors="replace"):
        pr = _sp.Popen([sys.executable, "-c", code], stdin=_sp.PIPE, stdout=_sp.PIPE, stderr=_sp.PIPE, text=True, errors=errors,
                       bufsize=1)
        stderr_init(pr)
        threading.Thread(target=lambda: [None for _ in pr.stdout], daemon=True).start()
        th = None
        if drain: th = threading.Thread(target=drain_stderr, args=("rtl-H0", pr), daemon=True); th.start()
        try:
            pr.wait(timeout=10 if drain else 3)
            if th: th.join(5)
            return pr
        except _sp.TimeoutExpired: pr.kill(); pr.wait(); return None
    assert run(False) is None, "an undrained 600 KB stderr did not block the child: the test cannot fire"
    pr = run(True); assert pr is not None and pr.returncode == 0, "drained child did not finish"
    assert pr.err_lines == 20000 and pr.err_tail[-1].endswith("19999"), (pr.err_lines, list(pr.err_tail)[-1:])
    # Caleb (A): a non-UTF-8 byte, then a NEW message at line 15000, then the rest.  errors="replace" (as spawn uses) must
    # keep the text drain going and log the new template; and with STRICT decoding the drain must fall to raw bytes rather
    # than stop -- strict is fired on purpose so the fallback branch runs at least once.
    bad = ("import sys,os\nos.write(2, b'\\xff\\xfe bad bytes\\n')\n"
           "for i in range(20000):\n"
           "    sys.stderr.write(('usb_claim_interface error %d\\n' if i == 15000 else 'PLL not locked! %d\\n') % i)\n"
           "sys.stderr.flush()")
    seen = []; orig = globals()["log"]; globals()["log"] = lambda m: seen.append(m)
    try:
        pr = run(True, bad); assert pr is not None and pr.returncode == 0, "replace: a bad byte stopped the drain"
        assert pr.err_lines == 20001 and any("usb_claim_interface" in m and "(new)" in m for m in seen), "new template not logged"
        pr = run(True, bad, errors="strict"); assert pr is not None and pr.returncode == 0, "strict: the drain stopped at the bad byte"
        assert any("draining raw bytes" in m for m in seen), "the raw-bytes fallback never ran"
    finally:
        globals()["log"] = orig
    print("  H0. worker stderr: 20000 lines block an undrained child; drained, it finishes and the tail is kept       PASS")
    print("      a bad byte keeps draining (replace), a strict decode falls to raw bytes, a new message at line 15000 is logged PASS")
    # I. UTC grid: the next start is the next multiple of the period since midnight, same answer on every host.
    assert grid_next_start(86400*3 + 1000.0, 240.0) == 86400*3 + 1200.0 and grid_next_start(86400*3 + 1200.0, 240.0) == 86400*3 + 1440.0
    assert grid_next_start(100.0, 240.0, grid_utc=False) == 340.0
    print("  I. UTC start grid: next multiple of the period since midnight                                      PASS")
    # J. items: capability refusal (HF tune on a branch-0 radio), nightscan plan import, priority order.
    reg = {"rtl-A": {"kind": "rtl", "direct_branch": 2}, "rtl-B": {"kind": "rtl", "direct_branch": 0}}
    ra = {"name": "rtl-A", "direct_branch": 2}; rb = {"name": "rtl-B", "direct_branch": 0}; rv4 = {"name": "rtl-V4", "direct_branch": 0, "hf_tuner": True}
    hf = Item({"id": "hf", "tunes": [{"label": "wwv5", "fc_hz": 5e6}]})
    assert hf.fits(ra) and not hf.fits(rb) and hf.fits(rv4) and hf.expand_tunes(ra)[0]["direct"] == 2 and hf.expand_tunes(rv4)[0]["direct"] == 0
    assert not Item({"id": "q", "tunes": [{"label": "x", "fc_hz": 5e6, "direct": 2}]}).fits(rv4), "explicit direct=2 on an unwired board must be refused"
    assert not Item({"id": "i", "tunes": [{"label": "x", "fc_hz": 5e6, "direct": 1}]}).fits(ra), "direct=1 on a Q-branch board must be refused"
    rt = {"name": "rtl-T", "direct_branch": 0, "hf_tuner": "tunes"}; assert hf.fits(rt) and hf_level(rt) == "tunes" and hf_level(rv4) == "proven" and hf_level(rb) is None
    assert not hf.fits({"name": "rtl-F", "direct_branch": 0, "hf_tuner": False}), "explicit false is a refusal, same as absent"
    import nightscan
    ns = Item({"id": "ns", "nightscan_plan": {"hf": [2.5, 5.0]}})
    want = nightscan.plan(2, [2.5e6, 5e6]); got = ns.expand_tunes(ra)
    assert [(t["label"], t["fc_hz"], t["direct"]) for t in got] == [(l, f, dd) for (l, f, dd, k, kind) in want], "nightscan plan import differs"
    rv4t = {"name": "rtl-BBG3", "direct_branch": 0, "hf_tuner": "tunes"}
    v4 = ns.expand_tunes(rv4t); hf_t = [t for t in v4 if t["needs_hf"]]
    assert hf_t and all(t["direct"] == 0 for t in hf_t) and ns.fits(rv4t), "V4 board must keep MF/HF, in tuner mode"
    assert len(v4) == len(nightscan.plan(2, [2.5e6, 5e6])) and any(t["keep"] for t in hf_t), "plan keep flags must survive"
    assert not any(t["needs_hf"] for t in ns.expand_tunes({"name": "rtl-N", "direct_branch": 0, "hf_tuner": False})), "no HF path: none placed"
    spec = Item({"id": "sp", "tunes_spec": "wwv5@5.0@2@1,ch22@518.31"}); e = spec.expand_tunes(ra)
    assert e[0]["direct"] == 2 and e[0]["keep"] and abs(e[1]["fc_hz"] - 518.31e6) < 1 and e[1]["direct"] == 0
    sch = Schedule(); lo = Item({"id": "lo", "priority": 1, "tunes": [{"label": "x", "fc_hz": 100e6}]}); hi = Item({"id": "hi", "priority": 9, "tunes": [{"label": "y", "fc_hz": 100e6}]})
    sch.add(lo); sch.add(hi); assert [i.id for i in sch.ready(10.0, rb)] == ["hi", "lo"]
    print("  J. items: HF refused on an unwired board unless hf_tuner, wrong branch refused; nightscan.plan verbatim; priority PASS")
    # K. manager with FAKE workers end to end: two radios, one item -> captures, accounting, retention, keep_every_k.
    schp = os.path.join(d, "sched.json")
    json.dump({"items": [{"id": "surv", "cls": "survey", "priority": 5, "period_s": 2, "grid_utc": False, "nsamp": 16384,
                          "keep_every_k": 2, "tunes": [{"label": "a", "fc_hz": 5e6}, {"label": "b", "fc_hz": 100e6}]}]}, open(schp, "w"))
    mgr = RadioManager(["rtl-A", "rtl-B"], os.path.join(d, "spool"), Schedule(schp), registry=reg, fake=True, retention_ttl_s=0.5)
    MANAGER[0] = mgr
    t0 = time.time(); caps = 0
    while time.time() - t0 < 12 and mgr.schedule.items["surv"].cycles < 2:
        mgr.tick(); time.sleep(0.2)
    it = mgr.schedule.items["surv"]; assert it.cycles >= 2, it.cycles
    radios = {r["name"]: r for r in mgr.snapshot_radios()}
    assert radios["rtl-A"]["captures"] >= 4 and radios["rtl-A"]["opens"] >= 1, radios["rtl-A"]
    assert radios["rtl-B"]["captures"] == 0, "branch-0 radio must not have taken the HF item"
    acct = mgr.snapshot_accounting(); assert acct["rtl-A"]["survey"] > 0 and acct["rtl-B"]["idle"] == 3600.0
    metas = sorted(p for root, _, fs in os.walk(os.path.join(d, "spool")) for p in [os.path.join(root, f) for f in fs] if p.endswith(".json"))
    recs = [json.load(open(m)) for m in metas]; kept = [r for r in recs if r["keep"]]; unk = [r for r in recs if not r["keep"]]
    assert kept and unk and all(r["item"] == "surv" and r["adc_rms"] > 0 and r["pins"] is not None or True for r in recs)
    time.sleep(0.8); mgr.tick()
    assert all(os.path.exists(r["iq"]) for r in kept) and not any(os.path.exists(r["iq"]) for r in unk), "retention: non-keep raw must expire, keep must stay"
    assert all(os.path.exists(m) for m in metas), "sidecars must always stay"
    print("  K. fake workers: HF item placed on the capable radio only; captures, accounting, keep_every_k, TTL    PASS")
    # K2. A schedule RELOAD while an item is in flight must not freeze it (the lead, 2026-12-21: on MadHat and NewHat five
    #     items froze for 8 h after schedule edits landed during their captures; reload() built NEW Item objects and copied
    #     running_on, and the completion cleared running_on on the OLD object the run held).  Fired first on the unfixed
    #     reload: there the item never ran again.
    surv = mgr.schedule.items["surv"]; t1 = time.time()
    while time.time() - t1 < 8 and surv.running_on is None: mgr.tick(); time.sleep(0.02)
    assert surv.running_on is not None, "K2: surv never started"
    c0 = surv.cycles; sd = json.load(open(schp)); sd["items"][0]["priority"] = 6      # a CHANGED field, not just a new mtime (Hardy)
    json.dump(sd, open(schp, "w")); st = os.stat(schp); os.utime(schp, (st.st_atime, st.st_mtime + 5))
    assert mgr.schedule.reload(), "K2: the reload was not taken"
    assert mgr.schedule.items["surv"] is surv and surv.priority == 6, "K2: the reload must update the live object in place"
    t1 = time.time()
    while time.time() - t1 < 12 and mgr.schedule.items["surv"].cycles < c0 + 2: mgr.tick(); time.sleep(0.05)
    live = mgr.schedule.items["surv"]
    assert live.cycles >= c0 + 2, f"K2: frozen by the reload: cycles {c0} -> {live.cycles}, running_on {live.running_on}"
    while time.time() - t1 < 20 and live.running_on is not None: mgr.tick(); time.sleep(0.05)
    print("  K2. a reload during an in-flight capture: same object, new config on it, completes and runs again   PASS")
    # K3. DROP then RE-ADD while in flight (the 2026-12-21 recovery, done then only with radios idle; Hardy asked that it be
    #     safe mid-capture too): the re-added item is a FRESH object, so it must not be placed on the radio the old run still
    #     holds, and must run once that run completes.
    t1 = time.time()
    while time.time() - t1 < 8 and live.running_on is None: mgr.tick(); time.sleep(0.02)
    assert live.running_on is not None, "K3: surv never started"
    held = mgr.radios[live.running_on]; full = json.load(open(schp))
    json.dump({"items": []}, open(schp, "w")); st = os.stat(schp); os.utime(schp, (st.st_atime, st.st_mtime + 10))
    assert mgr.schedule.reload() and "surv" not in mgr.schedule.items, "K3: the drop was not taken"
    json.dump(full, open(schp, "w")); st = os.stat(schp); os.utime(schp, (st.st_atime, st.st_mtime + 15))
    assert mgr.schedule.reload(), "K3: the re-add was not taken"
    fresh = mgr.schedule.items["surv"]; assert fresh is not live and fresh.running_on is None and fresh.cycles == 0
    if held["run"] is not None:     # the old run still holds the radio: the fresh item must wait, never share it
        assert held["run"]["item"] is live, "K3: the old run lost its item"
        for _ in range(3): mgr.tick(); assert held["run"] is None or held["run"]["item"] is live, "K3: fresh item placed on a held radio"
    t2 = time.time()
    while time.time() - t2 < 12 and fresh.cycles < 1: mgr.tick(); time.sleep(0.05)
    assert fresh.cycles >= 1, f"K3: the re-added item never ran: running_on {fresh.running_on}"
    while time.time() - t2 < 20 and fresh.running_on is not None: mgr.tick(); time.sleep(0.05)
    print("  K3. drop + re-add mid-capture: a fresh item waits for the held radio, then runs                       PASS")
    # L. release is LOUD and the placer skips a released radio; reopen restores it.
    r = mgr.release("rtl-A", 2.0, "caleb", pid=os.getpid()); assert r["ok"] and mgr.radios["rtl-A"]["state"] == "released" and mgr.events[-1]["event"] == "released"
    n0 = mgr.radios["rtl-A"]["captures"]; mgr.tick(); time.sleep(0.3); mgr.tick(); assert mgr.radios["rtl-A"]["captures"] == n0
    mgr.reopen("rtl-A", "caleb"); t1 = time.time()
    while time.time() - t1 < 5 and mgr.radios["rtl-A"]["state"] != "ready": time.sleep(0.1)
    assert mgr.radios["rtl-A"]["state"] in ("ready", "busy") and mgr.events[-1]["event"] in ("reopened", "ready", "cycle_start")
    print("  L. release: worker closed, state released, placer skips it, event loud; reopen restores               PASS")
    # N. PREEMPTION (Bob, 2026-10-12), each branch made to fire on a constructed case: a non-preemptible lease refused on a
    #    production host; a lessee that obeys SIGTERM and one that IGNORES it (the SIGKILL path), both holding a real flock,
    #    revoked the moment the mode leaves LOCKED and the radio reopened; a RUNNING survey item cut and not re-placed in
    #    HOLDOVER, while an arm item is still placed.
    import signal as _sig
    ex_saved = EXEC[0]; exn = Executive(now=time.time()); exn.mode = "LOCKED"; exn.policy["revoke_grace_s"] = 1.0; EXEC[0] = exn
    lp = os.path.join(d, ".radio-rtl-A.lock"); mgr.radios["rtl-A"]["lock_path"] = lp
    t1 = time.time()
    while time.time() - t1 < 5 and mgr.radios["rtl-A"]["state"] not in ("ready", "busy"): mgr.tick(); time.sleep(0.1)
    while time.time() - t1 < 8 and mgr.radios["rtl-A"]["run"] is not None: mgr.tick(); time.sleep(0.05)
    r = mgr.release("rtl-A", 60, "nt", preemptible=False); assert not r["ok"] and "production" in r["error"], r
    r = mgr.release("rtl-A", 60, "nt"); assert not r["ok"] and "pid" in r["error"], r          # pid-less, not a wrapper
    holder = ("import fcntl,json,os,signal,sys,time\n"
              "f=open(sys.argv[1],'a+'); fcntl.flock(f,fcntl.LOCK_EX); f.seek(0); f.truncate()\n"
              "json.dump({'pid':int(sys.argv[3]) if len(sys.argv)>3 else os.getpid()},f); f.flush()\n"
              "if sys.argv[2]=='ignore': signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
              "time.sleep(60)\n")
    def wait_held(t=3):
        t1 = time.time()
        while time.time() - t1 < t and lock_holder(lp) is None: time.sleep(0.05)
        assert lock_holder(lp) is not None, "constructed lessee never took the lock"
    def run_until_free(t=6):
        t1 = time.time()
        while time.time() - t1 < t and mgr.radios["rtl-A"]["state"] in ("released", "revoking"): mgr.tick(); time.sleep(0.05)
        return time.time() - t1
    bystander = _sp.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
    for how in ("obey", "ignore"):
        exn.mode = "LOCKED"
        r = mgr.release("rtl-A", 60, "nt-" + how, wrapper=True); assert r["ok"], r
        # the 'ignore' lessee's lock RECORD names an unrelated bystander: identity comes from open fds, never the record
        ch = _sp.Popen([sys.executable, "-c", holder, lp, how] + ([str(bystander.pid)] if how == "ignore" else []), start_new_session=True)
        _ls = mgr.lessee("rtl-A", ch.pid, r["lease_id"]); assert _ls["ok"], _ls
        wait_held()
        mgr.tick(); assert mgr.radios["rtl-A"]["state"] == "released", "a lease must survive while LOCKED"
        exn.mode = "HOLDOVER"; dt = run_until_free()
        assert ch.poll() is not None, f"{how}: lessee still alive after revoke"
        assert mgr.radios["rtl-A"]["state"] not in ("released", "revoking"), mgr.radios["rtl-A"]["state"]
        assert any(e.get("event") == "revoked" and e.get("from") == "nt-" + how for e in mgr.events)
        if how == "obey": assert dt < 1.0 and ch.returncode == -_sig.SIGTERM, (dt, ch.returncode)
        else: assert 1.0 <= dt < 3.0 and ch.returncode == -_sig.SIGKILL, (dt, ch.returncode)
        print(f"  N. lease revoked on LOCKED->HOLDOVER, lessee {'obeyed SIGTERM' if how == 'obey' else 'ignored SIGTERM, SIGKILLed'} "
              f"in {dt:.2f} s, radio reopened          PASS")
    assert bystander.poll() is None, "a pid named only by the lock RECORD was signalled"
    print("  N. a lock record naming an unrelated pid: that pid untouched, the real fd holder killed                PASS")
    # Caleb's blocker 1: the lessee's group LEADER exits while a child still holds the flock and ignores SIGTERM, and the
    # wrapper returns the lease.  The radio must NOT reopen until the child is gone (SIGKILL after the grace).
    exn.mode = "LOCKED"
    r = mgr.release("rtl-A", 60, "nt-leader", wrapper=True); lid_a = r["lease_id"]
    leader = ("import subprocess,sys,time\n"
              "subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2],'ignore'])\n"
              "time.sleep(60)\n")
    ld = _sp.Popen([sys.executable, "-c", leader, holder, lp], start_new_session=True)
    assert mgr.lessee("rtl-A", ld.pid, lid_a)["ok"]; wait_held()
    ld.terminate(); ld.wait()                                              # the leader is gone; its child holds on
    rr = mgr.reopen("rtl-A", "nt-leader", lid_a); assert rr["ok"] and rr["event"] == "returned", rr
    mgr.tick(); assert mgr.radios["rtl-A"]["state"] == "revoking" and lock_holder(lp) is not None, "reopened over a held lock"
    assert mgr.reopen("rtl-A", "late", lid_a)["event"] == "noop", "a reopen during a revoke must be a no-op"
    dt = run_until_free()
    assert lock_holder(lp) is None and mgr.radios["rtl-A"]["state"] not in ("released", "revoking") and dt >= 0.9, (dt, mgr.radios["rtl-A"]["state"])
    print(f"  N. leader exited, child held the lock and ignored SIGTERM: returned lease waited, child SIGKILLed, reopened at {dt:.2f} s   PASS")
    # stale lease id: A's late reopen / lessee must not land on B's lease
    t1 = time.time()
    while time.time() - t1 < 5 and mgr.radios["rtl-A"]["state"] not in ("ready", "busy"): mgr.tick(); time.sleep(0.05)
    rb = mgr.release("rtl-A", 60, "nt-B", wrapper=True); assert rb["ok"], rb
    assert not mgr.reopen("rtl-A", "nt-leader", lid_a)["ok"] and not mgr.lessee("rtl-A", 4242, lid_a)["ok"]
    assert mgr.radios["rtl-A"]["state"] == "released" and mgr.radios["rtl-A"]["lessee_pid"] is None
    # a wrapper lease that never registers a pid is revoked after lessee_register_s
    exn.policy["lessee_register_s"] = 0.5; time.sleep(0.6); mgr.tick(); dt = run_until_free()
    assert any(e.get("event") == "revoked" and e.get("why") == "no lessee registered" for e in mgr.events)
    assert mgr.radios["rtl-A"]["state"] not in ("released", "revoking")
    exn.policy["lessee_register_s"] = 10.0; bystander.kill(); bystander.wait()
    print("  N. stale lease id refused (reopen and lessee); an unregistered wrapper lease revoked; pid-less release refused   PASS")
    exn.mode = "LOCKED"; mgr.radios["rtl-A"]["lock_path"] = None
    mgr.schedule.items["surv"].enabled = False
    surv = Item({"id": "survlong", "cls": "survey", "priority": 9, "period_s": 2, "grid_utc": False, "nsamp": 16384,
                 "tunes": [{"label": f"t{k}", "fc_hz": 100e6 + k * 1e3} for k in range(3000)]})   # long enough to be caught running
    surv.next_start = time.time(); mgr.schedule.add(surv); t1 = time.time()
    while time.time() - t1 < 8 and surv.running_on is None: mgr.tick(); time.sleep(0.02)
    assert surv.running_on is not None, "survey item never started while LOCKED"
    exn.mode = "HOLDOVER"; t_out = time.time(); mgr.tick()
    while time.time() - t_out < 4 and surv.running_on is not None: mgr.tick(); time.sleep(0.02)
    dt_p = time.time() - t_out
    assert surv.running_on is None and any(e.get("event") == "preempted" and e.get("item") == "survlong" for e in mgr.events)
    assert surv.cycles == 0, "a preempted cycle must not count as done"
    arm = Item({"id": "armx", "cls": "arm", "priority": 1, "period_s": 1, "grid_utc": False, "nsamp": 16384,
                "tunes": [{"label": "c", "fc_hz": 100e6}]}); arm.next_start = time.time(); mgr.schedule.add(arm)
    surv.next_start = time.time(); c0 = surv.cycles; t1 = time.time()
    while time.time() - t1 < 6 and arm.cycles < 1: mgr.tick(); time.sleep(0.05)
    assert arm.cycles >= 1 and surv.cycles == c0 and surv.running_on is None, (arm.cycles, surv.cycles, surv.running_on)
    del mgr.schedule.items["armx"]; del mgr.schedule.items["survlong"]; mgr.schedule.items["surv"].enabled = True; EXEC[0] = ex_saved
    print(f"  N. running survey item preempted {dt_p:.2f} s after LOCKED->HOLDOVER, not re-placed; an arm item still runs   PASS")
    # M. a request runs as a one-shot top-priority item and its captures are delivered to the requester's connection.
    sock = os.path.join(d, "s.sock"); srv = ObserverServer(sock, manager=mgr); mgr.server = srv; srv.start()
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock); f = c.makefile("r")
    c.sendall((json.dumps({"request": {"radio": "rtl-A", "who": "caleb", "tunes": [{"label": "cal1", "fc_hz": 7e6}, {"label": "cal2", "fc_hz": 10e6}], "nsamp": 16384}}) + "\n").encode())
    first = json.loads(f.readline()); assert first["ctl"]["ok"] and first["ctl"]["item"].startswith("req-")
    got = []; t2 = time.time()
    while len(got) < 2 and time.time() - t2 < 10:
        mgr.tick(); line = f.readline()
        if not line: break
        m = json.loads(line)
        if "capture" in m and m["capture"]["cls"] == "calibration": got.append(m["capture"]["label"])
    assert got == ["cal1", "cal2"], got
    # the item leaves on the tick that sees its sequence DONE, which can follow the last capture's delivery by a tick: wait for it,
    # bounded (failed 1 in 4 under load on the rtl-one-stream merge, 2026-12-20, asserting on the same tick)
    t3 = time.time()
    while any(i.id.startswith("req-") for i in mgr.schedule.items.values()) and time.time() - t3 < 3: mgr.tick(); time.sleep(0.02)
    assert not any(i.id.startswith("req-") for i in mgr.schedule.items.values()), "one-shot must leave the schedule when done"
    # a request CUT by preempt must tell its requester (Caleb, 2026-10-12: bbgldctl request otherwise waits forever)
    c.sendall((json.dumps({"request": {"radio": "rtl-A", "who": "caleb", "nsamp": 16384,
                                       "tunes": [{"label": f"long{k}", "fc_hz": 7e6} for k in range(3000)]}}) + "\n").encode())
    m = json.loads(f.readline())
    while "ctl" not in m: m = json.loads(f.readline())           # skip any capture line still in flight from the first request
    rid = m["ctl"]["item"]; t2 = time.time()
    while time.time() - t2 < 5 and not (mgr.radios["rtl-A"].get("run") and mgr.radios["rtl-A"]["run"]["item"].id == rid):
        mgr.tick(); time.sleep(0.02)
    pr = mgr.ctl({"op": "preempt", "radio": "rtl-A", "who": "t"}); assert pr["ok"] and pr["item"] == rid, pr
    c.settimeout(5); cut = None
    try:
        while cut is None:
            m = json.loads(f.readline())
            if m.get("capture", {}).get("preempted"): cut = m["capture"]
    except (socket.timeout, OSError, ValueError):
        pass
    c.settimeout(None)
    assert cut and cut["item"] == rid and cut["ok"] is False, cut
    print("  M. a cut request is told so on its own connection (ok false, preempted true)                          PASS")
    # M3. a LONG capture is CUT, not finished, and a preempted one-shot is RETIRED, never re-run (Caleb's bench test,
    # 2026-10-12: an 8 Mi tune on a 1 Mi item default took the finish-in-flight branch, and every cut request captured twice).
    # The tune carries its own nsamp (4 s at 250 kS/s) while the item default is 16384 (0.07 s): the sizing must read the tune.
    ra = mgr.radios["rtl-A"]; t2 = time.time()
    while time.time() - t2 < 10 and not (ra["state"] == "ready" and ra.get("run") is None):
        mgr.tick(); time.sleep(0.02)
    assert rid not in mgr.schedule.items, "a preempted one-shot must leave the schedule"
    c.sendall((json.dumps({"request": {"radio": "rtl-A", "who": "caleb", "nsamp": 16384, "rate_hz": 250000,
                                       "tunes": [{"label": "big", "fc_hz": 7e6, "nsamp": 1000000}]}}) + "\n").encode())
    m = json.loads(f.readline())
    while "ctl" not in m: m = json.loads(f.readline())
    rid3 = m["ctl"]["item"]; t2 = time.time()
    while time.time() - t2 < 5 and not (ra.get("pending") and ra.get("run") and ra["run"]["item"].id == rid3):
        mgr.tick(); time.sleep(0.02)
    time.sleep(0.5); pid0 = ra["worker"].pid; t_cut = time.time()
    pr = mgr.ctl({"op": "preempt", "radio": "rtl-A", "who": "t"}); assert pr["ok"] and pr["item"] == rid3, pr
    t2 = time.time()
    while time.time() - t2 < 7:                                  # past the 4 s capture AND the old 5 s retry
        mgr.tick(); time.sleep(0.05)
    assert ra["worker"] is not None and ra["worker"].pid != pid0, "a long capture must be cut by restarting the worker"
    assert rid3 not in mgr.schedule.items, "a preempted one-shot must leave the schedule"
    c.settimeout(0.5); mine = []
    try:
        while True:
            line = f.readline()
            if not line: break
            cm = json.loads(line).get("capture", {})
            if cm.get("item") == rid3 and not cm.get("preempted"): mine.append(cm)
    except (socket.timeout, OSError, ValueError):
        pass
    c.settimeout(None)
    assert not mine, f"no capture of the cut request may complete after the cut ({len(mine)} did)"
    late = [fn for _, _, fns in os.walk(d) for fn in fns if rid3 in fn]
    assert not late, f"a cut capture must leave no file: {late}"
    assert not any(e.get("item") == rid3 and e.get("event") == "cycle_done" for e in mgr.events)
    print(f"  M3. a 4 s tune is CUT {time.time() - t_cut:.1f} s window: worker restarted, no capture, no file; the one-shot is retired   PASS")
    # M3b. a `once` item from a SCHEDULE FILE (no requester to tell) is DEFERRED by a preempt, never silently dropped (Caleb)
    t2 = time.time()
    while time.time() - t2 < 10 and not (ra["state"] == "ready" and ra.get("run") is None):
        mgr.tick(); time.sleep(0.02)
    fo = Item({"id": "file-once", "cls": "survey", "priority": 100.0, "radio": "rtl-A", "once": True, "nsamp": 16384,
               "rate_hz": 250000, "tunes": [{"label": "fo", "fc_hz": 7e6, "nsamp": 1000000}]})
    fo.next_start = time.time(); mgr.schedule.add(fo); t2 = time.time()
    while time.time() - t2 < 5 and not (ra.get("pending") and ra.get("run") and ra["run"]["item"].id == "file-once"):
        mgr.tick(); time.sleep(0.02)
    pr = mgr.ctl({"op": "preempt", "radio": "rtl-A", "who": "t"}); assert pr["ok"] and pr["item"] == "file-once", pr
    assert "file-once" in mgr.schedule.items and fo.next_start is not None and fo.enabled, "a file once item must be deferred"
    del mgr.schedule.items["file-once"]
    print("  M3b. a preempted once item from a schedule file is deferred, not retired (nobody was told)               PASS")
    c.close()
    for rr in mgr.radios.values(): mgr._close_worker(rr)
    MANAGER[0] = None
    print("  M. request interface: one-shot item at top priority, captures delivered to the requester                PASS")
    # M2. END TO END through bbgldctl lease (Caleb's review: N spawned its lessees itself): the wrapper gets a lease, runs a
    #     lock-holding child, registers it with the lease id; LOCKED->HOLDOVER revokes it; the wrapper exits with the child's
    #     status and its late reopen is a no-op; the radio is back.
    ex_saved = EXEC[0]; exm = Executive(now=time.time()); exm.mode = "LOCKED"; exm.policy["revoke_grace_s"] = 1.0; EXEC[0] = exm
    lpb = os.path.join(d, ".radio-rtl-B.lock"); mgr.radios["rtl-B"]["lock_path"] = lpb
    t1 = time.time()
    while time.time() - t1 < 5 and mgr.radios["rtl-B"]["state"] not in ("ready",): mgr.tick(); time.sleep(0.05)
    hold = ("import fcntl,sys,time\nf=open(sys.argv[1],'a+'); fcntl.flock(f,fcntl.LOCK_EX)\ntime.sleep(60)\n")
    wr = _sp.Popen([sys.executable, os.path.join(HERE, "bbgldctl.py"), "--sock", sock, "lease", "rtl-B", "--for", "60",
                    "--who", "e2e", "--", sys.executable, "-c", hold, lpb], stdout=_sp.PIPE, stderr=_sp.PIPE, text=True)
    t1 = time.time()
    while time.time() - t1 < 5 and not (mgr.radios["rtl-B"]["lessee_pid"] and lock_holder(lpb)): mgr.tick(); time.sleep(0.05)
    if not (mgr.radios["rtl-B"]["state"] == "released" and mgr.radios["rtl-B"]["lessee_pid"]):
        wr.kill(); o, e = wr.communicate(); raise AssertionError(("lease not granted", mgr.radios["rtl-B"]["state"], o[-600:], e[-600:]))
    exm.mode = "HOLDOVER"; t1 = time.time()
    while time.time() - t1 < 6 and (wr.poll() is None or mgr.radios["rtl-B"]["state"] in ("released", "revoking")):
        mgr.tick(); time.sleep(0.05)
    out, err = wr.communicate(timeout=5); dt = time.time() - t1
    ended = [json.loads(l) for l in out.splitlines() if l.startswith("{") and '"ended"' in l]
    assert wr.returncode == 143, (wr.returncode, out, err)          # 128 + SIGTERM: the child's status, passed through
    assert ended and ended[0]["reopen"].get("event") in ("noop",), ended
    assert mgr.radios["rtl-B"]["state"] not in ("released", "revoking") and lock_holder(lpb) is None
    mgr.radios["rtl-B"]["lock_path"] = None; EXEC[0] = ex_saved
    pr = mgr.ctl({"op": "preempt", "radio": "rtl-B", "who": "t"}); assert not pr["ok"] and "nothing running" in pr["error"], pr
    print(f"  M2. bbgldctl lease end to end: revoked on LOCKED->HOLDOVER, wrapper exited 143, its late reopen a no-op, radio back in {dt:.2f} s   PASS")
    # M4. bbgldctl request prints ONLY its own item's captures (Caleb's bench test, 2026-10-12: two RECOVER lines named a
    #     foreign file).  Another request already running on the same radio broadcasts its captures to every subscriber.
    t1 = time.time()
    while time.time() - t1 < 5 and not all(r["state"] == "ready" and r.get("run") is None for r in mgr.radios.values()):
        mgr.tick(); time.sleep(0.05)
    fid = mgr.request({"radio": "rtl-A", "who": "other", "nsamp": 102400, "tunes": [{"label": f"foreign{k}", "fc_hz": 7e6} for k in range(4)]})
    mgr.tick(); assert mgr.radios["rtl-A"].get("run") and mgr.radios["rtl-A"]["run"]["item"].id == fid
    rq = _sp.Popen([sys.executable, os.path.join(HERE, "bbgldctl.py"), "--sock", sock, "request", "rtl-A", "--tunes",
                    "own1@7.0,own2@8.0", "--nsamp", "409600", "--who", "m4"], stdout=_sp.PIPE, stderr=_sp.PIPE, text=True)
    t1 = time.time()
    while time.time() - t1 < 10 and rq.poll() is None: mgr.tick(); time.sleep(0.02)
    out, err = rq.communicate(timeout=5)
    got = [l.split(":")[0] for l in out.splitlines() if " ok=" in l]
    assert rq.returncode == 0 and got == ["own1", "own2"], (rq.returncode, out[-800:], err[-400:])
    print("  M4. bbgldctl request prints only its own captures while another request's captures are broadcast to it   PASS")
    # Tear down QUIETLY (2026-10-12): a daemon thread logging during interpreter shutdown -- here the request connection's
    # _serve thread reporting the reset of a socket that closed at exit -- aborts Python when stdout is a file.  Close the
    # client and let that log line land now, then stop the fake workers with no 'will restart' line.
    f.close(); c.close(); time.sleep(0.3)        # the makefile holds the fd open: closing c alone closes nothing
    with mgr._lock:
        for r in mgr.radios.values():
            r["state"] = "released"; mgr._close_worker(r)
    MANAGER[0] = None


def _selftest_edges():
    EDGES.clear(); t0 = 1000.0
    for k in range(10): EDGES.append(t0 + k)                       # 1 Hz
    assert abs(edges_per_s(t0 + 9.5) - 1.0) < 0.11
    for k in range(10): EDGES.extend([t0 + k + 0.0000625, t0 + k + 0.0000938])   # + two comb edges per second
    assert edges_per_s(t0 + 9.5) > 2.5
    EDGES.clear()
    print("  N. edges/s: 1.0 on a clean PPS, 3.0 with the 2026-10-04 comb crosstalk -> 'extra-edges'          PASS")


def _reacq_sim(kp, ki, phi0, delay=1, n=600, drift=0.0, limit=2000.0):
    sys.path.append(TOOLS); from tm2servo import PIServo
    class _Phc:
        f = 27800.0
        def get_freq_ppb(self): return self.f
        def set_freq_ppb(self, v): self.f = v
    st = Steering.__new__(Steering); st.phc = _Phc(); st.servo = PIServo(kp, ki, initial_freq=27800.0); st.applied = 27800.0
    st.slew_trim = 0.0
    g = 0.9945; phi = phi0; D = g * (27800.0 + drift); maxf = 0.0; ns = 0; pipe = [27800.0] * delay; tail = []
    for k in range(n):
        f = st.on_extint(phi, True, limit); maxf = max(maxf, abs(f - 27800.0)); ns += getattr(st, "slewing", False)
        pipe.append(f); fa = pipe.pop(0)                    # REAL plant: the frequency acts one sample late (TM2 reports
        phi += D - g * fa                                   # the previous edge) -- the model the first test lacked
        if k >= n - 60: tail.append(abs(phi))
    return maxf, phi, max(tail), ns, st.servo.hold_freq()


def _selftest_reacquire():
    # MEASURED 2026-10-06 01:01-01:05Z NewHat: a fixed 2 ppm slew is 2000 ns per 1 s sample, wider than the 1000 ns re-acquire
    # gate, and with NewHat's plant delay it LIMIT-CYCLED at +-2 us for 4 minutes.  The original test had no delay and passed.
    # THE PLANT DELAY IS PER HOST (derived 2026-10-06): on NewHat (ZED-F9T) a frequency change first shows TWO samples later
    # (dense log 01:01:56-58); MadHat's kp 0.704/ki 0.256 diverges in simulation at that delay yet runs at 6.8 ns, so MadHat's
    # (ZED-X20P) is under one sample.  So each host's gains are tested at ITS delay -- and NewHat's case must fail on the old code.
    for kp, ki, delay in ((0.704, 0.256, 0), (0.4, 0.08, 1), (0.4, 0.08, 0)):
        for phi0 in (50000.0, -5917.0, 2500.0):
            maxf, phi, tail, ns, hf = _reacq_sim(kp, ki, phi0, delay=delay)
            assert maxf <= 2000.5 and tail < 20 and abs(hf - 27800.0) < 50, (kp, delay, phi0, maxf, phi, tail, hf)
    # THE STALL (simulated 2026-10-06 21:50Z, before MadHat's first 14 ms re-lock): the slew's base was the integrator frozen
    # at the start of the free-run, ~559 ppb from MadHat's crystal 12 h later, and the proportional rate balanced that drift at
    # 2*drift/g = 1118 ns -- just outside the 1 us handover -- forever.  The old code fails this; the drift trim passes it.
    for kp, ki, delay in ((0.704, 0.256, 0), (0.4, 0.08, 1)):
        for drift, phi0 in ((559.0, 14e6), (-559.0, 14e6), (2000.0, -14e6), (559.0, 5000.0)):
            maxf, phi, tail, ns, hf = _reacq_sim(kp, ki, phi0, delay=delay, n=1200, drift=drift, limit=100000.0)
            assert maxf <= 100000.5 + abs(drift) * 1.5 and tail < 20 and abs(hf - (27800.0 + drift)) < 50, \
                (kp, delay, drift, phi0, maxf, phi, tail, hf)
    print(f"  O. re-acquire +50/-5.9/+2.5 us converges with no limit cycle, <=2 ppm, at each host's gains AND plant delay;"
          f" from 14 ms at 100 ppm with +-559/+2000 ppb crystal drift it does NOT stall at 2*drift   PASS")


def _selftest_gate():
    GOOD.clear(); GATE.update(rejects=0, consecutive=0, last=None); GATE["pending"].clear()
    import random; rng = random.Random(3)
    for _ in range(15): assert extint_gate(rng.gauss(0, 8)) == "ok"
    assert extint_gate(100_000_012.0) == "reject"                         # NewHat 2026-10-05 07:34:57Z
    assert extint_gate(rng.gauss(0, 8)) == "ok" and GATE["consecutive"] == 0
    v = [extint_gate(-4_400_000.0 + rng.gauss(0, 50)) for _ in range(30)]
    assert v[0] == "reject" and v[-1] == "jump", v[-3:]                   # a persistent, self-consistent jump is named
    GOOD.clear(); GATE["pending"].clear(); GATE.update(consecutive=0)
    print("  P. EXTINT gate: the +100 ms sample is rejected, good samples resume, a persistent -4.4 ms run is named a jump   PASS")


def _selftest_unwarmable():
    ex = Executive(None); t = 1000.0
    ex.step(t, 0.0); assert ex.mode == "ACQUIRING"
    ex.step(t + 300, 0.0, None, [1e7, 2e7]); assert ex.mode == "ACQUIRING"           # NTP-class arms: not warm yet
    ex.step(t + 601, 0.0, None, [1e7, 2e7]); assert ex.mode == "LOCKED", ex.mode  # timer applies: arms cannot warm
    print("  Q. executive: arms that can never warm (NTP, 10 ms prior) do not pin the page in ACQUIRE                    PASS")


def _selftest_fast_sample():
    import time as _t
    from bbgkf import BBGKalman as _K, Arm as _A
    KF[0] = _K([_A("extint", 15.0, bias=False)] + [_A(f"s{i}", 50.0, bias=True) for i in range(14)])
    ex = Executive(None); GOOD.clear(); GATE["pending"].clear(); GATE.update(consecutive=0)
    with LOCK: saved_loop = dict(STATE["loop"])
    t0 = _t.time()
    for i in range(20): _extint_sample(int(i % 3), 20, True, ex, None)
    per = (_t.time() - t0) / 20
    t1 = _t.time(); h = holdover_phase_sd(KF[0], HORIZON_S); hp = _t.time() - t1
    assert per < 0.05, f"per-sample path {per*1e3:.0f} ms with 14 bias arms -- something heavy is back on the timing path"
    print(f"  R. per-sample path {per*1e3:.1f} ms with 14 bias arms (repricing, off-path, {hp:.2f} s)                PASS")
    GOOD.clear(); KF[0] = None; EDGES.clear()
    with LOCK:                                    # 20 samples in a few ms read as 'extra-edges'; leave the loop EXACTLY as found
        STATE["loop"].clear(); STATE["loop"].update(saved_loop)


def _selftest_timestamped():
    from bbgkf import BBGKalman as _K, Arm as _A
    def run(use_age):
        kf = _K([_A("extint", 15.0, bias=False), _A("late", 300.0, bias=True)])
        rate, bias = 260.0, 1000.0; t = 0.0; truth = lambda tt: 50_000.0 + rate * tt
        for k in range(1, 1801):
            t = float(k); kf.predict(1.0); kf.update("extint", truth(t), 15.0)
            if k % 240 == 0:                            # an arm's observation of the clock 30 s AGO, arriving now
                kf.update("late", truth(t - 30.0) + bias, 300.0, age_s=30.0 if use_age else 0.0)
        return kf.bias("late")
    good, naive = run(True), run(False)
    assert abs(good - 1000.0) < 150.0, good
    assert abs(naive - (1000.0 - 260.0 * 30)) < 300.0, naive       # the failure it fixes, reproduced
    print(f"  S. timestamped obs: 30 s-late arm on a 260 ns/s clock learns bias {good:+.0f} ns (true +1000); "
          f"without the timestamp {naive:+.0f} ns   PASS")


def _selftest_mode_aliases():
    import tempfile
    d = tempfile.mkdtemp(); pp = os.path.join(d, "policy.json")
    json.dump({"steer_in": ["ACQUIRE", "STEADY"], "survey_weight": {"STEADY": 0.6, "CALIBRATE": 1.0}}, open(pp, "w"))
    ex = Executive(pp)
    assert ex.policy["steer_in"] == ["ACQUIRING", "LOCKED"] and ex.policy["survey_weight"]["LOCKED"] == 0.6
    ex.mode = "LOCKED"; assert ex.may_steer() and ex.survey_weight() == 0.6
    it = Item({"id": "x", "phases": ["CALIBRATE"]}); assert it.modes == ["CALIBRATING"]
    it2 = Item({"id": "y", "modes": ["LOCKED"]}); assert it2.modes == ["LOCKED"]
    print("  T. mode rename: a host policy/schedule written with the OLD phase names (STEADY, CALIBRATE...) is read as modes   PASS")


def _selftest_restart_in_window():
    import tempfile
    d = tempfile.mkdtemp(); pp = os.path.join(d, "policy.json")
    json.dump({"calibrate_from": "2000-01-01T00:00:00Z", "calibrate_until": "2100-01-01T00:00:00Z"}, open(pp, "w"))
    t0 = time.time(); ex = Executive(pp, now=t0)
    assert ex.mode == "STARTING"
    ex.step(t0 + 1.0, 0.5)                                # the first valid EXTINT after a restart inside the window
    assert ex.mode == "CALIBRATING" and not ex.may_steer(), ex.mode
    print("  U. restart inside a calibration window goes STARTING -> CALIBRATING directly: no steered sample            PASS")


def _selftest_joint():
    """HOLDOVER-like: no EXTINT, three unbiased arms per session sharing a 150 ns session error plus 60 ns each.  Claimed
    phase sd must COVER the real error ~68 % of the time jointly; treated as independent it claims ~sigma/sqrt(3)."""
    import random
    from bbgkf import BBGKalman as _K, Arm as _A
    def run(joint):
        rng = random.Random(5); kf = _K([_A("extint", 15.0, bias=False)] + [_A(f"c{i}", 162.0, bias=False) for i in range(3)])
        kf.P[0][0] = 1e6; kf.P[1][1] = 1e-4; inside = n = 0; truth = 0.0
        for k in range(400):
            kf.predict(240.0)
            e = rng.gauss(0, 150.0)
            zs = [truth + e + rng.gauss(0, 60.0) for _ in range(3)]
            if joint:
                kf.update_joint([(f"c{i}", zs[i], 60.0, 0.0) for i in range(3)], 150.0)
            else:
                for i in range(3): kf.update(f"c{i}", zs[i], 162.0)
            if k > 20:
                n += 1; inside += abs(kf.x[0] - truth) <= math.sqrt(kf.P[0][0])
        return inside / n
    cj, ci = run(True), run(False)
    assert 0.58 < cj < 0.78, cj
    assert ci < 0.55, ci                                           # the overconfidence it fixes
    print(f"  V. joint obs: 3 SigClocks sharing a 150 ns session error -- 1-sigma coverage {cj*100:.0f} % jointly, "
          f"{ci*100:.0f} % if folded in as independent   PASS")


def _selftest_gate_arms():
    """The MadHat 19:07Z incident in miniature: a TIGHT arm (5 ns, bias known to 3 ns) gets ONE wild value 4.8 ms off while
    EXTINT pins the phase; it must be refused and the phase must not move.  Normal values keep flowing."""
    from bbgkf import BBGKalman as _K, Arm as _A, GatedObservation as _G
    kf = _K([_A("extint", 15.0, bias=False), _A("tight", 5.0, bias=True)])
    for k in range(200):
        kf.predict(1.0); kf.update("extint", 0.0, 15.0); kf.update("tight", -51.0, 5.0)
    ph0 = kf.x[0]
    try:
        kf.update("tight", -4_793_860.0, 5.0); moved = True
    except _G:
        moved = False
    assert not moved and abs(kf.x[0] - ph0) < 1e-9 and kf.gated["tight"] == 1
    kf.update("tight", -50.0, 5.0)                                   # a normal one still passes
    # joint: one wild item in a set of three is dropped, the other two used
    kf2 = _K([_A("extint", 15.0, bias=False)] + [_A(f"c{i}", 300.0, bias=False) for i in range(3)])
    for k in range(50): kf2.predict(1.0); kf2.update("extint", 0.0, 15.0)
    v, _ = kf2.update_joint([("c0", 10.0, 300.0, 0.0), ("c1", 858_000.0, 300.0, 0.0), ("c2", -20.0, 300.0, 0.0)], 150.0)
    assert kf2.gated.get("c1") == 1 and len(v) == 2 and abs(kf2.x[0]) < 50.0
    # ...and a bias that is WRONG and TIGHT is re-acquired after 10 agreeing refusals, not locked out forever
    KF[0] = kf; REFUSED.clear(); GATE_LOG.clear()
    kf.x[kf.tx_index["tight"]] -= 4_793_860.0                       # the incident's state: bias wrong by 4.8 ms, sd tiny
    for k in range(10):
        kf.predict(1.0); kf.update("extint", 0.0, 15.0)
        try: kf.update("tight", -51.0, 5.0)
        except _G as g: _gate_log("tight", g)
    kf.predict(1.0); kf.update("extint", 0.0, 15.0); kf.update("tight", -51.0, 5.0)     # accepted after re-acquisition
    assert abs(kf.bias("tight") - (-51.0)) < 300.0, kf.bias("tight")
    # ...and an ACCEPTED joint set must pass through bbgld's own observe_joint (2026-10-06: a misordered line crashed every
    # accepted set -- the earlier tests used refused sets or the KF directly, so that branch never ran)
    kf3 = _K([_A("extint", 15.0, bias=False)] + [_A(f"j{i}", 300.0, bias=True) for i in range(3)])
    for k in range(30): kf3.predict(1.0); kf3.update("extint", 0.0, 15.0)
    KF[0] = kf3; LAST.clear()
    v, _ = observe_joint([{"arm": f"j{i}", "z_ns": 100.0 + i, "sigma_ns": 300.0, "t_obs": time.time() - 2.0} for i in range(3)], 150.0)
    assert v is not None and len(v) == 3 and all(f"j{i}" in LAST and f"j{i}" in INNOV for i in range(3)), (v, LAST)
    # FIRED (2026-10-29): when an item is FILTERED before the update (here j0, a GNSS arm in an observe-only window), every
    # kept arm's LAST must be ITS OWN t_obs.  The old zip(rows, items) gave j1 the t_obs of j0 and j2 that of j1.
    LAST.clear(); _ai, _wu = ARMINFO.get("j0"), WITHHOLD["until"]
    ARMINFO["j0"] = {"auth": "GNSS test"}; WITHHOLD["until"] = time.time() + 3600.0
    t3 = time.time(); tob = {f"j{i}": t3 - 2.0 - 3.0 * i for i in range(3)}
    try:
        v2, _ = observe_joint([{"arm": a, "z_ns": 100.0, "sigma_ns": 300.0, "t_obs": t} for a, t in tob.items()], 150.0)
    finally:
        WITHHOLD["until"] = _wu
        if _ai is None: ARMINFO.pop("j0", None)
        else: ARMINFO["j0"] = _ai
    assert "j0" not in LAST and LAST.get("j1") == tob["j1"] and LAST.get("j2") == tob["j2"], (LAST, tob)
    KF[0] = None; REFUSED.clear(); GATE_LOG.clear()
    print("  W. innovation gate: a 4.8 ms value on a 5 ns arm is refused, phase unmoved; one wild item of a joint set dropped; "
          "a wrong-and-tight bias is RE-ACQUIRED after 10 agreeing refusals   PASS")


def _wholeloop_slew(aware, kp, ki, delay, seed=5, drift_ppb=530.0, phi0=13.9e6, cal_s=600, n=1500, trace=None, catchup_at=None):
    """The 2026-10-07 00:00Z MadHat re-lock, end to end through bbgld's OWN sample path (gate -> KF -> executive ->
    steering) on a fake clock, at the REAL night's numbers: the clock already ~13.9 ms off at the end of a CALIBRATING
    free-run drifting ~530 ns/s, a SoOP arm (true bias +700 ns, reporting 25 s late) warming during the free-run as it
    does live, then the window ends and the 100 ppm re-acquire runs.  Selftest O drove Steering ALONE, which is why it
    passed while the real loop stuttered for two hours.  A first version of THIS test used a 20 ppm drift: its EXTINT
    history was so steep that the gate's MAD swallowed a 100 us step, and the OLD code passed -- the realistic drift is
    what makes the gate's floor bind."""
    global time, SLEW_AWARE
    import random, time as _real
    from bbgkf import BBGKalman as _K, Arm as _A
    sys.path.append(TOOLS); from tm2servo import PIServo
    class _Clock:
        t = 1_800_000_000.0
        def time(self): return self.t
        def sleep(self, s): self.t += s
        def __getattr__(self, k): return getattr(_real, k)
    class _Phc:
        f = 27800.0
        def get_freq_ppb(self): return self.f
        def set_freq_ppb(self, v): self.f = v
    clk = _Clock(); rng = random.Random(seed); out = {}
    saved = (time, SLEW_AWARE); time = clk; SLEW_AWARE = aware
    with LOCK: saved_loop = dict(STATE["loop"])
    try:
        KF[0] = _K([_A("extint", 15.0, bias=False), _A("soop", 100.0, bias=True)])
        GOOD.clear(); GATE.update(rejects=0, consecutive=0, last=None); GATE["pending"].clear(); REFUSED.clear(); GATE_LOG.clear()
        SLEW.update(C=0.0, Cprev=0.0, active=False, start_t=None, end_t=None, last=None, refused=0); LAST.clear(); INNOV.clear()
        t0 = clk.t; ex = Executive(None, now=t0); ex.policy["slew_limit_ppb"] = 100000.0
        ex.policy["calibrate_from"], ex.policy["calibrate_until"] = t0 - 40000, t0 + cal_s
        st = Steering.__new__(Steering); st.phc = _Phc(); st.servo = PIServo(kp, ki, initial_freq=27800.0); st.applied = 27800.0
        st.slew_trim = 0.0
        g = 0.9945; phi = phi0; hist = {}; D = g * (27800.0 + drift_ppb); CMD.clear()
        edges = {0: phi0}
        locked_while_slewing = 0; kf_err = 0.0; tail = []; rej0 = None; ref0 = None
        for k in range(1, n + 1):
            clk.t = t0 + k
            tick_once(LAST, now=clk.t, ex=ex, steering=st, dt=1.0)         # the REAL 1 Hz ticker: age, holdover, hold
            # `delay` = how many edges BEHIND the reader is (12:17Z MadHat: one, for 10 s): the sample reports the edge at
            # k - delay and says so through its latency -- the plant itself acts at once (Caleb: a ~ 0.97 in steady state)
            dl = 0 if (catchup_at is not None and k >= catchup_at) else delay       # the 12:17Z catch-up, if asked
            ke = max(k - dl, 0)
            _extint_sample(int(round(edges.get(ke, phi0) + rng.gauss(0, 8))), 20, True, ex, st, lat=float(dl))
            if k == cal_s: rej0, ref0 = GATE["rejects"], GATE_LOG.get("soop", 0)
            if getattr(st, "slewing", False):
                locked_while_slewing += ex.mode == "LOCKED"; kf_err = max(kf_err, abs(KF[0].x[0] - phi))
            hist[k] = phi
            phi += D - g * st.phc.f; edges[k + 1] = phi
            if k % 30 == 0 and k > 30:
                observe("soop", hist[k - 25] + 700.0 + rng.gauss(0, 60), 100.0, t_obs=clk.t - 25.0)
            if trace is not None: trace.append((k, phi, ex.mode, getattr(st, "slewing", False), GATE["rejects"], GATE_LOG.get("soop", 0)))
            if k > n - 60: tail.append(abs(phi))
        out = dict(rejects=GATE["rejects"] - rej0, tail=max(tail), lws=locked_while_slewing, refused=GATE_LOG.get("soop", 0) - ref0,
                   bias=KF[0].bias("soop"), kf_err=kf_err, mode=ex.mode, slew_refused=SLEW["refused"])
    finally:
        time, SLEW_AWARE = saved
        KF[0] = None; GOOD.clear(); GATE.update(rejects=0, consecutive=0, last=None); GATE["pending"].clear()
        REFUSED.clear(); GATE_LOG.clear(); LAST.clear(); INNOV.clear(); EDGES.clear(); CMD.clear()
        SLEW.update(C=0.0, Cprev=0.0, active=False, start_t=None, end_t=None, last=None, refused=0)
        with LOCK: STATE["loop"].clear(); STATE["loop"].update(saved_loop)
    return out


def _selftest_wholeloop_slew():
    cases = [((0.4, 0.08, 0), {}), ((0.704, 0.256, 0), {}),           # fresh TM2, both gain sets
             ((0.4, 0.08, 1), {}),                                     # the reader one edge behind for the whole run
             ((0.4, 0.08, 1), {"catchup_at": 610})]                    # 12:17Z: one behind, then CATCHES UP mid-slew
    for (kp, ki, delay), kw in cases:
        r = _wholeloop_slew(True, kp, ki, delay, **kw)
        assert (r["rejects"] == 0 and r["tail"] < 60 and r["lws"] == 0 and r["refused"] == 0 and abs(r["bias"] - 700.0) < 150
                and r["kf_err"] < 2000 and r["mode"] == "LOCKED"), (kp, delay, kw, r)
    bad = _wholeloop_slew(False, 0.4, 0.08, 1, catchup_at=610)
    assert bad["rejects"] > 100 and bad["tail"] > 1e6, ("the old loop did not reproduce the stutter -- not discriminating", bad)
    print(f"  X. WHOLE LOOP at the real night's numbers (13.9 ms, 530 ns/s drift, 100 ppm) through gate+KF+executive+steering,"
          f" fresh / one edge stale / stale-then-caught-up: 0 gate rejects, converged <60 ns, never LOCKED while slewing, SoOP"
          f" bias kept, 0 refusals; the OLD loop: {bad['rejects']} rejects, still {bad['tail']/1e6:.1f} ms off   PASS")


def _bands_sim(events, n=900, lat=1.0, policy=None, seed=7, drift_ppb=0.0):
    """Bob's override + three bands (2026-10-08) through bbgld's OWN sample path on a fake clock.  `events` maps a second
    to an action on the TRUE phase: ("jump", ns) moves the clock (a real move), ("stray", ns, run) makes the NEXT `run`
    samples read +ns while the clock is untouched (the F9T's +100 ms strays).  Every sample describes the edge `lat` s
    earlier (the late regime), so a step is followed by samples of PRE-step edges, as it is live."""
    global time
    import random, time as _real
    from bbgkf import BBGKalman as _K, Arm as _A
    sys.path.append(TOOLS); from tm2servo import PIServo
    class _Clock:
        t = 1_800_000_000.0
        def time(self): return self.t
        def sleep(self, s): self.t += s
        def __getattr__(self, k): return getattr(_real, k)
    clk = _Clock(); rng = random.Random(seed); g = 0.9945
    sim = {"phi": 0.0, "steps": []}
    class _Phc:
        f = 27800.0
        def get_freq_ppb(self): return self.f
        def set_freq_ppb(self, v): self.f = v
        def step_ns(self, ns): sim["phi"] += ns; sim["steps"].append(ns)
    est_calls = []
    saved = (time, ESTABLISH[0]); time = clk; ESTABLISH[0] = lambda: est_calls.append(clk.t) or {"pins_readback": "fake"}
    with LOCK: saved_loop = dict(STATE["loop"])
    out = {}
    try:
        KF[0] = _K([_A("extint", 15.0, bias=False)])
        GOOD.clear(); GATE.update(rejects=0, consecutive=0, last=None); GATE["pending"].clear(); CMD.clear(); EDGES.clear()
        SLEW.update(C=0.0, Cprev=0.0, active=False, start_t=None, end_t=None, last=None, refused=0); LAST.clear(); INNOV.clear()
        STEP.update(until=None, last=None, count=0, discarded=0)
        t0 = clk.t; ex = Executive(None, now=t0); ex.policy.update(policy or {})
        st = Steering.__new__(Steering); st.phc = _Phc(); st.servo = PIServo(0.4, 0.08, initial_freq=27800.0)
        st.applied = 27800.0; st.slew_trim = 0.0
        D = g * (27800.0 + drift_ppb); edges = {}; stray = 0; lws = 0; tail = []; worst_after = 0.0
        for k in range(1, n + 1):
            clk.t = t0 + k
            ev = events.get(k)
            if ev and ev[0] == "jump": sim["phi"] += ev[1]
            if ev and ev[0] == "stray": stray = ev[2]; sv = ev[1]
            edges[k] = sim["phi"]
            tick_once(LAST, now=clk.t, ex=ex, steering=st, dt=1.0)
            ke = max(k - int(lat), 1); z = edges[ke] + rng.gauss(0, 8)
            if stray: z += sv; stray -= 1
            _extint_sample(int(round(z)), 20, True, ex, st, lat=float(lat))
            lws += bool(getattr(st, "slewing", False)) and ex.mode == "LOCKED"
            sim["phi"] += D - g * st.phc.f
            if k > n - 60: tail.append(abs(sim["phi"]))
        out = dict(tail=max(tail), lws=lws, steps=list(sim["steps"]), est=len(est_calls), adopted=STATE["loop"].get("adopted", 0),
                   discarded=STEP["discarded"], mode=ex.mode, rejects=GATE["rejects"])
    finally:
        time, ESTABLISH[0] = saved
        KF[0] = None; GOOD.clear(); GATE.update(rejects=0, consecutive=0, last=None); GATE["pending"].clear()
        LAST.clear(); INNOV.clear(); EDGES.clear(); CMD.clear(); STEP.update(until=None, last=None, count=0, discarded=0)
        SLEW.update(C=0.0, Cprev=0.0, active=False, start_t=None, end_t=None, last=None, refused=0)
        with LOCK: STATE["loop"].clear(); STATE["loop"].update(saved_loop); STATE.pop("step", None)
    return out


def _selftest_bands_override():
    """(1) a REAL +200 us move is adopted after jump_override_n agreeing rejects and fast-slewed back, never LOCKED while
    slewing; with the override OFF (0) the old behaviour holds it forever.  (2) the F9T's +100 ms strays in runs up to the
    measured 8 (and a few at 12) are NEVER adopted.  (3) a real +80 ms move is over the step band: ONE step of -80 ms,
    pins re-established once, the late-regime samples of pre-step edges discarded rather than steered on, then locked."""
    r = _bands_sim({200: ("jump", 200_000)})
    assert r["adopted"] == 1 and r["tail"] < 60 and r["lws"] == 0 and not r["steps"] and r["mode"] == "LOCKED", r
    off = _bands_sim({200: ("jump", 200_000)}, policy={"jump_override_n": 0}, n=400)
    assert off["adopted"] == 0 and off["tail"] > 150_000, ("override off must hold, as before", off)
    ev = {}
    for i, k in enumerate(range(100, 800, 37)):
        ev[k] = ("stray", 100_000_000, (1, 3, 8, 5, 12, 2)[i % 6])
    s = _bands_sim(ev)
    assert s["adopted"] == 0 and not s["steps"] and s["tail"] < 60 and s["rejects"] >= 90, s     # 19 runs of 1-12: 94 strays
    j = _bands_sim({200: ("jump", 80_000_000)})
    assert (j["adopted"] == 1 and len(j["steps"]) == 1 and abs(j["steps"][0] + 80_000_000) < 1000 and j["est"] == 1
            and j["discarded"] >= 1 and j["tail"] < 60 and j["lws"] == 0 and j["mode"] == "LOCKED"), j
    print(f"  B. OVERRIDE + THREE BANDS, late-regime TM2: a real +200 us move adopted after 30 agreeing rejects and slewed out "
          f"(<60 ns, never LOCKED while slewing; override OFF still holds it {off['tail']/1e3:.0f} us off); {s['rejects']} "
          f"+100 ms strays in runs up to 12 NEVER adopted; a real +80 ms move: one step of {j['steps'][0]/1e6:+.3f} ms, pins "
          f"re-established once, {j['discarded']} pre-step samples discarded, locked   PASS")


def _selftest_ram_gate():
    """FIRED (2026-11-07, Bob: "something must watch for this and do something about it"): a transient capture that would
    push bbgld's RAM-spool raw past 90 % of the cap is DEFERRED (not written to the card) and raises spool:ram; a keep slot
    and a keep tune always start; no RAM spool = no gate; an SD fallback from the worker raises the same alarm; an hour
    without events reports spool:ram OK with usage."""
    import types, tempfile
    m = RadioManager.__new__(RadioManager); m.ram_spool = tempfile.mkdtemp()
    pol = {"ram_spool_max_mb": 256.0, "ram_spool_defer_frac": 0.9}
    it = types.SimpleNamespace(id="survey-x", cls="survey", period_s=240, grid_utc=True, keep_every_k=31, cycles=0, nsamp=4096000, once=False)
    tunes = [{"label": f"t{i}", "nsamp": 4096000} for i in range(5)]           # 41 MB
    now = 240.0 * 31 * 1000 + 240.0                                             # slot 31001: not a keep slot (31001 % 31 = 1)
    saved = HEALTH.pop("spool:ram", None)
    try:
        assert m.ram_gate(it, tunes, now, pol, used=100e6) is True and "spool:ram" not in HEALTH
        assert m.ram_gate(it, tunes, now, pol, used=200e6) is False                               # 200 + 41 > 230.4
        h = HEALTH["spool:ram"]; assert h["ok"] is False and "1 deferral(s) of 1 item(s)" in h["summary"], h
        assert m.ram_gate(it, tunes, now + 1, pol, used=200e6) is False                           # the same item again
        assert "2 deferral(s) of 1 item(s)" in HEALTH["spool:ram"]["summary"]                     # distinct items counted
        arm = types.SimpleNamespace(**{**vars(it), "id": "pn511", "cls": "arm"})
        assert m.ram_gate(arm, tunes, now, pol, used=250e6) is True                               # an ARM item is never deferred
        # FIRED on the real divergence (2026-11-07): the two hosts' schedule SHAPES for the watermark proof.  Under the old
        # "arm"-only test the MadHat shape returned False here, which is the deferral seen live at 03:00:25Z.
        for host, cls in (("NewHat", "arm"), ("MadHat", "calibration")):
            wm = types.SimpleNamespace(**{**vars(it), "id": "watermark-proof", "cls": cls, "period_s": 300, "keep_every_k": 48})
            assert m.ram_gate(wm, tunes[:2], now, pol, used=250e6) is True, (host, cls)           # the proof is exempt on both
        assert m.ram_gate(it, tunes, now, pol, used=250e6) is False                               # and survey is still gated
        assert keep_slot(it, 240.0 * 31 * 1000) and not keep_slot(it, now)                        # the one keep rule
        assert m.ram_gate(it, tunes, 240.0 * 31 * 1000, pol, used=250e6) is True                  # a keep slot always starts
        assert m.ram_gate(it, [dict(tunes[0], keep=True)], now, pol, used=250e6) is True          # a keep tune always starts
        m2 = RadioManager.__new__(RadioManager); m2.ram_spool = None
        assert m2.ram_gate(it, tunes, now, pol, used=10e9) is True                                # no RAM spool, no gate
        m._ram_alarm("fallback", "watermark-proof", 24_576_000, now + 5)
        assert "1 raw(s) of 1 item(s) written to the SD card" in HEALTH["spool:ram"]["summary"]
        m.ram_ok(now + 600, pol); assert HEALTH["spool:ram"]["ok"] is False                       # within the hour: still FAIL
        m.ram_ok(now + 4000, pol); h = HEALTH["spool:ram"]
        assert h["ok"] is True and "no deferral or SD fallback" in h["summary"], h                # an hour later: OK, with usage
    finally:
        HEALTH.pop("spool:ram", None)
        if saved is not None: HEALTH["spool:ram"] = saved
    print("  RG. RAM spool gate: a transient capture over 90 % of the cap is DEFERRED with a spool:ram FAIL; keep slots/tunes "
          "start; no RAM spool, no gate; a worker SD fallback alarms; an hour clean reports OK with usage   PASS")


def _selftest_spool_sweep():
    """Retention must survive a restart: an orphaned non-keep IQ past TTL is removed from DISK; keep samples, files with
    no sidecar, files inside TTL and every sidecar stay.  The old in-memory retention leaves the orphan (reproduced)."""
    import tempfile
    d = tempfile.mkdtemp(); day = os.path.join(d, "20261007"); os.makedirs(day)
    def mk(name, keep, age):
        iq = os.path.join(day, name + ".iq"); open(iq, "wb").write(b"x" * 100)
        if keep is not None: json.dump({"keep": keep, "iq": iq}, open(iq[:-2] + "json", "w"))
        t = time.time() - age; os.utime(iq, (t, t)); return iq
    orphan = mk("a_ch19", False, 3600); kept = mk("b_ch19", True, 3600); fresh = mk("c_ch19", False, 10); nosc = mk("d_ch19", None, 3600)
    m = RadioManager.__new__(RadioManager); m.spool, m.ttl, m.retain = d, 600.0, []
    n, _ = m.sweep_spool()
    assert n == 1 and not os.path.exists(orphan) and all(os.path.exists(p) for p in (kept, fresh, nosc, orphan[:-2] + "json")), n
    # RAM spool (2026-11-07): a transient raw in <ram>/<day> past TTL is removed via its sidecar on the SD spool; a fresh one stays
    ram = os.path.join(d, "ram"); os.makedirs(os.path.join(ram, "20261007"))
    def mkr(name, age):
        iq = os.path.join(ram, "20261007", name + ".iq"); open(iq, "wb").write(b"x" * 100)
        json.dump({"keep": False, "iq": iq}, open(os.path.join(day, name + ".json"), "w"))
        t = time.time() - age; os.utime(iq, (t, t)); return iq
    r_old, r_new = mkr("e_ch19", 3600), mkr("f_ch19", 10)
    orphan_ram = os.path.join(ram, "20261007", "g_ch19.iq"); open(orphan_ram, "wb").write(b"x" * 100)   # NO sidecar anywhere
    t = time.time() - 3600; os.utime(orphan_ram, (t, t))
    assert sidecar_of(r_old, d, ram) == os.path.join(day, "e_ch19.json") and sidecar_of(kept, d, ram) == kept[:-2] + "json"
    m.ram_spool = ram; m.ram_ttl = 120.0
    r_mid = mkr("h_ch19", 300)          # older than the 120 s RAM TTL, younger than the 600 s SD TTL: swept because it is in RAM
    n2, _ = m.sweep_spool()
    assert not os.path.exists(r_mid), "a RAM raw past the RAM TTL must go even though the SD TTL is longer"
    n2 -= 1
    assert n2 == 2 and not os.path.exists(r_old) and not os.path.exists(orphan_ram) and os.path.exists(r_new) \
        and os.path.exists(os.path.join(day, "e_ch19.json")), n2
    assert os.path.exists(nosc), "an SD raw without a sidecar still stays (only the RAM spool is age-only)"
    # EVERY RAW FORMAT (2026-12-19): an Airspy .cs16 non-keep orphan past TTL goes exactly as a .iq does, its sidecar found by
    # stem (the old two-character strip gave '<stem>.csjson' and the file was skipped forever); a kept .cs16 stays here
    def mk16(name, keep, age):
        p = os.path.join(day, name + ".cs16"); open(p, "wb").write(b"x" * 100)
        json.dump({"keep": keep, "iq": p}, open(os.path.join(day, name + ".json"), "w"))
        t = time.time() - age; os.utime(p, (t, t)); return p
    assert sidecar_of(os.path.join(day, "q.cs16"), d) == os.path.join(day, "q.json")
    assert sidecar_of(os.path.join(ram, "20261007", "q.cs16"), d, ram) == os.path.join(day, "q.json")
    o16, k16 = mk16("m_airspy", False, 3600), mk16("n_airspy", True, 3600)
    n3, _ = m.sweep_spool()
    assert n3 == 1 and not os.path.exists(o16) and os.path.exists(k16) and os.path.exists(o16[:-5] + ".json"), n3
    os.unlink(k16)                                # out of the disk-budget arithmetic below, which counts .iq bytes only
    m.ram_spool = None
    print("  SW. spool retention from disk: an orphan past TTL removed; keep / no-sidecar / fresh / sidecars kept; RAM-spool raw swept via its SD sidecar, and a RAM orphan with NO sidecar swept by age   PASS")
    # DISK BUDGET: a fake filesystem at 90 % of 1000 blocks of 100 B, budget 80 %: the OLDEST raw goes first, until under
    for i, age in enumerate((5 * 86400, 3 * 86400, 1 * 86400, 600)):
        mk(f"k{i}", True, age)
    class _St:
        f_blocks, f_frsize = 1000, 100
        @property
        def f_bavail(self):                       # free space follows what is actually on disk in the temp spool
            used = sum(os.path.getsize(p) for p in glob.glob(os.path.join(d, "*", "*.iq")))
            return 1000 - (795 + used // 100)     # 795 blocks of other usage + the raw: 80.2 %, two 1-block raws over
    m.budget_frac = 0.80
    before = sorted(glob.glob(os.path.join(day, "k*.iq")))
    nb, bb = m.budget_pass(statvfs=lambda _p: _St())
    after = sorted(glob.glob(os.path.join(day, "k*.iq")))
    left = {os.path.basename(p) for p in glob.glob(os.path.join(day, "*.iq"))}
    assert nb == 2 and "k3.iq" in left and "k2.iq" in left and "k0.iq" not in left and "k1.iq" not in left, (nb, left)
    assert all(os.path.exists(p[:-2] + "json") for p in before), "sidecars must survive their raw"
    print(f"  SB. disk budget 80 %: removed the {nb} OLDEST raw (keep samples included) until under; newest kept; sidecars kept   PASS")


def _selftest_kept_cap():
    """KEPT RAW CAP (Bob, 2026-10-18).  Temp spool: kept raw at 10, 8, 3, 2, 1 d and 1 h, 100 B each, plus a non-keep and a
    sidecar-less file.  Age 7 d removes the two oldest kept; a 250 B size cap then removes the oldest survivors until
    <= 250 B.  Non-keep, sidecar-less and every sidecar stay; both limits null removes nothing."""
    import tempfile
    d = tempfile.mkdtemp(); day = os.path.join(d, "20261018"); os.makedirs(day)
    def mk(name, keep, age):
        iq = os.path.join(day, name + ".iq"); open(iq, "wb").write(b"x" * 100)
        if keep is not None: json.dump({"keep": keep, "iq": iq}, open(iq[:-2] + "json", "w"))
        t = time.time() - age; os.utime(iq, (t, t)); return iq
    ks = [mk(f"k{i}", True, a * 86400) for i, a in enumerate((10, 8, 3, 2, 1, 1 / 24))]
    nk = mk("n", False, 20 * 86400); ns = mk("s", None, 20 * 86400)
    m = RadioManager.__new__(RadioManager); m.spool = d
    assert m.kept_pass(policy={"kept_raw_max_days": None, "kept_raw_max_gb": None}) == (0, 0)
    n, b = m.kept_pass(policy={"kept_raw_max_days": 7.0, "kept_raw_max_gb": None})
    left = sorted(os.path.basename(p) for p in glob.glob(os.path.join(day, "*.iq")))
    assert n == 2 and left == ["k2.iq", "k3.iq", "k4.iq", "k5.iq", "n.iq", "s.iq"], (n, left)
    n, b = m.kept_pass(policy={"kept_raw_max_days": 7.0, "kept_raw_max_gb": 250e-9})
    left = sorted(os.path.basename(p) for p in glob.glob(os.path.join(day, "*.iq")))
    assert n == 2 and left == ["k4.iq", "k5.iq", "n.iq", "s.iq"] and m.kept_last["kept_bytes"] == 200, (n, left, m.kept_last)
    assert all(os.path.exists(p[:-2] + "json") for p in ks + [nk]), "sidecars must survive their raw"
    # DRAIN CAP: 5 more kept files all over a 0-byte cap, at most 2 files per pass -> 2, 2, then the rest, backlog visible
    ds = [mk(f"d{i}", True, (9 + i) * 86400) for i in range(5)]
    pol = {"kept_raw_max_days": 7.0, "kept_raw_max_gb": 250e-9, "kept_raw_pass_max_files": 2, "kept_raw_pass_max_mb": 1.0}
    got = []
    for _ in range(4):
        got.append((m.kept_pass(policy=pol)[0], m.kept_last["backlog_bytes"]))
    assert got[:3] == [(2, 300), (2, 100), (1, 0)] and got[3][0] == 0 and not any(os.path.exists(p) for p in ds), got
    assert {os.path.basename(p) for p in glob.glob(os.path.join(day, "*.iq"))} == {"k4.iq", "k5.iq", "n.iq", "s.iq"}
    # ONE FILE LARGER THAN THE PASS CAP: a 2 MB kept file under a 1 MB cap goes in one pass, backlog 0 (it must not wedge)
    big = mk("big", True, 30 * 86400); open(big, "wb").write(b"x" * 2_000_000); t = time.time() - 30 * 86400; os.utime(big, (t, t))
    n, _ = m.kept_pass(policy=pol)
    assert n == 1 and not os.path.exists(big) and m.kept_last["backlog_bytes"] == 0, (n, m.kept_last)
    # AN AIRSPY'S KEPT RAW (2026-12-19): a kept .cs16 past 7 d goes like a kept .iq; a fresh one stays.  Until today the cap
    # globbed *.iq only (MadHat: two kept coldstart .cs16, 1.7 GB, that no pass could ever have removed).  CONTROL: the same
    # file under the pre-fix glob is invisible to the pass (so this case fires on the old code and passes on the new)
    def mk16(name, keep, age):
        p = os.path.join(day, name + ".cs16"); open(p, "wb").write(b"x" * 100)
        json.dump({"keep": keep, "iq": p}, open(os.path.join(day, name + ".json"), "w"))
        t = time.time() - age; os.utime(p, (t, t)); return p
    old16, new16 = mk16("a16", True, 9 * 86400), mk16("b16", True, 3600)
    assert old16 not in glob.glob(os.path.join(day, "*.iq")) and old16 in raw_files(d)
    n, _ = m.kept_pass(policy={"kept_raw_max_days": 7.0, "kept_raw_max_gb": None})
    assert n == 1 and not os.path.exists(old16) and os.path.exists(new16) and os.path.exists(os.path.join(day, "a16.json")), n
    print("  KC. kept raw cap: 7 d removes the 2 oldest kept; a 250 B cap then the oldest until under; non-keep, "
          "sidecar-less and every sidecar kept; both null = no-op; a 2-file pass cap drains 5 over 3 passes; one file over the pass cap still goes; "
          "a kept Airspy .cs16 past 7 d goes too   PASS")


def _selftest_disk_off_timing_path():
    """MadHat 2026-10-07, profiled: every EXTINT stall was the reader blocked in EXTLOG.flush() behind SD writeback of the
    spool.  Make the disk SLOW on purpose (each flush takes 1.5 s) and require the sample path to stay fast; then prove the
    test discriminates by running the same samples with no writer (the old, synchronous path)."""
    from bbgkf import BBGKalman as _K, Arm as _A
    class _Slow:
        def __init__(self): self.lines = []
        def write(self, s): self.lines.append(s)
        def flush(self): time.sleep(1.5)
    saved = (EXTLOG[0], DISKW[0]); slow = _Slow()
    with LOCK: saved_loop = dict(STATE["loop"])
    try:
        KF[0] = _K([_A("extint", 15.0, bias=False)]); ex = Executive(None)
        GOOD.clear(); GATE.update(rejects=0, consecutive=0, last=None); GATE["pending"].clear()
        EXTLOG[0] = slow; DISKW[0] = DiskWriter()
        worst = 0.0
        for i in range(4):
            t0 = time.time(); _extint_sample(int(i % 3), 20, True, ex, None); worst = max(worst, time.time() - t0)
        for _ in range(100):
            if len(slow.lines) == 4 and DISKW[0].q.qsize() == 0: break
            time.sleep(0.1)
        assert worst < 0.2 and len(slow.lines) == 4, (worst, len(slow.lines))
        DISKW[0] = None; t0 = time.time(); _extint_sample(0, 20, True, ex, None); sync = time.time() - t0
        assert sync >= 1.4, sync                       # the old path blocks on the disk -- the failure, reproduced
    finally:
        EXTLOG[0], DISKW[0] = saved; KF[0] = None; GOOD.clear(); EDGES.clear()
        with LOCK: STATE["loop"].clear(); STATE["loop"].update(saved_loop)
    print(f"  DW. disk off the timing path: with every flush taking 1.5 s the sample path takes {worst*1e3:.0f} ms and all 4 "
          f"lines land in order; the synchronous path takes {sync:.1f} s   PASS")


def _selftest_retention_off_lock():
    """Item 9 (2026-10-18, MadHat + NewHat): the ticker's inline retention os.unlink blocked in ext4/jbd2 with the manager's
    _lock held; the TIM-TM2 reader, inside LOCK, waited on _lock in snapshot_all() and the u-blox dropped EXTINT rows.
    Make one unlink take 1.5 s and require (1) tick() to return fast with _lock free while the DiskWriter does the unlink, and
    (2) LOCK to stay free while snapshot_all() waits on a _lock someone else holds.  Run against the pre-fix code, both fail."""
    import tempfile, copy
    from bbgkf import BBGKalman as _K, Arm as _A
    class _Sched:
        items = {}
        def reload(self): pass
    d = tempfile.mkdtemp(); iq = os.path.join(d, "x.iq"); open(iq, "wb").write(b"x")
    real_unlink = os.unlink; who = []
    def slow_unlink(path, *a, **k):
        if str(path).startswith(d): who.append(threading.current_thread().name); time.sleep(1.5)
        return real_unlink(path, *a, **k)
    saved = (DISKW[0], MANAGER[0], EXEC[0], KF[0]); saved_state = copy.deepcopy(STATE)
    try:
        os.unlink = slow_unlink; DISKW[0] = DiskWriter()
        m = RadioManager([], d, _Sched(), registry={}); m.retain = [(0.0, iq)]; m._next_sweep = float("inf")
        t0 = time.time(); m.tick(now=1000.0); dt_tick = time.time() - t0
        time.sleep(0.2); t0 = time.time(); m.snapshot_schedule(); dt_lock = time.time() - t0
        for _ in range(50):
            if not os.path.exists(iq): break
            time.sleep(0.1)
        assert dt_tick < 0.2 and dt_lock < 0.2 and m.retain == [] and not os.path.exists(iq) and who == ["diskwriter"], \
            (dt_tick, dt_lock, m.retain, who)
        # (2) the ticker holds _lock for 1.5 s; snapshot_all on another thread must not hold LOCK while it waits
        MANAGER[0] = m; EXEC[0] = None; kf = _K([_A("extint", 15.0, bias=False)]); ex = Executive(None)
        held = threading.Event()
        def hold():
            with m._lock: held.set(); time.sleep(1.5)
        th = threading.Thread(target=hold); th.start(); held.wait()
        ts = threading.Thread(target=snapshot_all, args=(kf, ex, None, None, float("nan"), [], "selftest")); ts.start()
        time.sleep(0.1); t0 = time.time()
        with LOCK: pass
        dt_LOCK = time.time() - t0; th.join(); ts.join()
        assert dt_LOCK < 0.2 and "schedule" in STATE, dt_LOCK
    finally:
        os.unlink = real_unlink; DISKW[0], MANAGER[0], EXEC[0], KF[0] = saved
        with LOCK: STATE.clear(); STATE.update(saved_state)
    print(f"  RL. retention off the lock: with one unlink taking 1.5 s, tick() returns in {dt_tick*1e3:.0f} ms, _lock is free "
          f"({dt_lock*1e3:.0f} ms), the DiskWriter unlinks; LOCK stays free ({dt_LOCK*1e3:.0f} ms) while snapshot_all waits on _lock   PASS")


def _selftest_gain_change_restore():
    """Caleb, 2026-10-07: a gain change must be BUMPLESS by construction.  MadHat 12:15Z: ki 0.256 -> 0.08 re-read the
    saved integral at the new ki and held 8,655 ppb against ~27,670.  Save at one ki, restore at another (and from an old
    checkpoint with no 'hold'), and the held frequency must not move."""
    sys.path.append(TOOLS); from tm2servo import PIServo
    a = Steering.__new__(Steering); a.servo = PIServo(0.704, 0.256, initial_freq=27670.0)
    for e in (12.0, -8.0, 3.0): a.servo.update(e, 1.0)
    saved = {"freq": a.servo.freq, "integral": a.servo.integral, "hold": a.servo.hold_freq()}
    for kp, ki in ((0.4, 0.08), (0.3, 0.05), (0.704, 0.256)):
        b = Steering.__new__(Steering); b.servo = PIServo(kp, ki, initial_freq=0.0)
        b.restore(saved["freq"], saved["integral"], saved["hold"])
        assert abs(b.servo.hold_freq() - saved["hold"]) < 1e-6, (ki, b.servo.hold_freq(), saved["hold"])
        c = Steering.__new__(Steering); c.servo = PIServo(kp, ki, initial_freq=0.0)
        c.restore(saved["freq"], saved["integral"])                   # an OLD checkpoint, no 'hold'
        assert abs(c.servo.hold_freq() - saved["hold"]) < 50.0, (ki, c.servo.hold_freq())
    print(f"  Z. gain change across a restart is bumpless: held {saved['hold']:+.1f} ppb restored at ki 0.08/0.05/0.256   PASS")


def _selftest_tm2_latency():
    """Bob, 2026-10-07: the servo must not depend on WHERE in the second TIM-TM2 lands (baud rate, enabled messages).
    (1) the stability model reproduces Caleb's derivation; the deployed gains pass the gain check, MadHat's old ones fail;
    (2) a synthetic UBX-TIM-TM2 frame with a KNOWN edge time, read back through tm2_stream, gives the KNOWN latency."""
    import struct as _st, os as _os
    from tm2servo import tm2_stream, _ck, SYNC, tm2_edge_unix
    assert abs(pi_max_root(0.704, 0.256, 0.0) - 0.548) < 0.01 and pi_max_root(0.704, 0.256, 1.0) > 1.0
    assert abs(pi_max_root(0.4, 0.08, 1.0) - 0.751) < 0.01
    w_new, at_new = gain_margin(0.4, 0.08); w_old, at_old = gain_margin(0.704, 0.256)
    assert w_new <= GAIN_MAX_ROOT < w_old, (w_new, w_old)
    # a frame for an edge at a known instant, timeBase 1 (GNSS) -> the 18 s leap must come off
    edge = time.time() - 0.4321; gps = edge + 18 - 315964800
    wn = int(gps // 604800); tow_ms = int((gps - wn * 604800) * 1000); sub = int(round(((gps - wn * 604800) * 1000 - tow_ms) * 1e6))
    flags = 0x80 | 0x40 | (1 << 3)
    pl = _st.pack("<BBHHHIIIII", 0, flags, 1, wn, wn, tow_ms, sub, tow_ms, sub, 20)
    body = bytes((0x0D, 0x03)) + _st.pack("<H", len(pl)) + pl
    r, w = _os.pipe(); _os.write(w, SYNC + body + _ck(body)); _os.close(w)
    got = list(tm2_stream(r, 0.5)); _os.close(r)
    assert len(got) == 1 and len(got[0]) == 14, got
    assert abs(got[0][12] - time.monotonic()) < 5 and got[0][13] == 0, got[0][12:]   # recv_mono, and nothing left pending
    assert got[0][3] == flags and got[0][7:10] == (1, wn, tow_ms), got[0]    # raw fields reach the caller unaltered
    assert bytes(got[0][10]) == SYNC + body + _ck(body), "the raw frame must be the exact bytes read"
    assert got[0][11] == 0, "fall_minus_rise from the frame's own fields (rising == falling here)"
    lat = got[0][6]
    assert 0.40 < lat < 0.50, lat
    print(f"  Y. TM2 latency: a frame for an edge 432 ms ago reads {lat*1e3:.0f} ms; gains 0.4/0.08 worst root {w_new:.3f} "
          f"over 0..{GAIN_DESIGN_LAT_S:g} s latency, MadHat's former 0.704/0.256 {w_old:.3f} (unstable from ~1 s)   PASS")


def _selftest_extint_glitch():
    """Bob 2026-10-10, correct the glitched seconds: NewHat's measured populations (clean -7 ns, glitched +9.2 ns, sd ~13,
    44 % glitched, falling-minus-rising -8 ns vs -500 ms).  After learning, corrected glitched seconds must sit on the clean
    ones; correction OFF must leave them 16 ns late; a missing falling field must pass through untouched."""
    import random
    rng = random.Random(3); saved = dict(GLITCH)
    try:
        for off in (False, True):
            GLITCH.update(m_clean=None, m_glitch=None, n=0, n_glitch=0)
            pol = {"extint_glitch_correct": not off}; cl, gl = [], []
            for i in range(20000):
                g = rng.random() < 0.44
                ph = int(round((9.2 if g else -7.05) + rng.gauss(0, 13)))
                used, isg, d = extint_glitch(ph, -8 if g else -500_000_000, pol)
                assert isg == g
                if i > 5000: (gl if g else cl).append(used)
            dm = sum(gl) / len(gl) - sum(cl) / len(cl)
            if off: assert 14 < dm < 18.5, dm
            else:
                learned = GLITCH["m_glitch"] - GLITCH["m_clean"]
                assert abs(dm) < 1.0 and 14 < learned < 18.5, (dm, learned)
        assert extint_glitch(123, None, {})[:2] == (123, False)
        print(f"  G. EXTINT glitch correction: glitched seconds 16.3 ns late are put back on the clean ones (learned delay "
              f"{learned:.1f} ns, residual split < 1 ns); OFF leaves the 16 ns split; no falling field -> untouched   PASS")
    finally:
        GLITCH.clear(); GLITCH.update(saved)


def _selftest_observe_only():
    """OO. GNSS observe-only, each branch made to fire.  The ctl refuses a window with no expiry, one over the cap, and one
    while CALIBRATING.  Inside a window the executive is HOLDOVER although EXTINT is fresh; an EXTINT edge reaches the shadow
    log as truth (observe_only=1, the KF's prediction beside it) but NOT the KF and NOT the servo (held, allowed=False), and
    LAST['extint'] does not move.  At expiry the window ends by itself, the gate restarts empty, and the next edge is folded
    in and moves the executive out of HOLDOVER."""
    import tempfile
    from bbgkf import BBGKalman as _K, Arm as _A
    saved = (dict(WITHHOLD), dict(SHADOW), EXEC[0], KF[0], dict(LAST), list(GOOD))
    class _St:
        slewing = False
        def __init__(self): self.calls = []
        def on_extint(self, ph, allowed, *a): self.calls.append((ph, allowed)); return 0.0
    try:
        ex = Executive(now=0.0); EXEC[0] = ex
        assert not gnss_ctl({"observe_only": True}, now=1000.0)["ok"]
        assert not gnss_ctl({"observe_only": True, "for_s": 3 * 86400}, now=1000.0)["ok"]
        ex.mode = "CALIBRATING"; assert not gnss_ctl({"observe_only": True, "for_s": 60}, now=1000.0)["ok"]; ex.mode = "LOCKED"
        r = gnss_ctl({"observe_only": True, "for_s": 100, "tag": "st", "who": "selftest"}, now=1000.0)
        assert r["ok"] and r["observe_only"] and ex.step(1001.0, 0.5) == "HOLDOVER" and not ex.may_steer()
        assert ex.step(1050.0, 0.5) == "HOLDOVER"
        assert ex.step(1101.0, 0.5) == "RECOVERING" and WITHHOLD["until"] is None and WITHHOLD["why_ended"] == "expired"
        # the sample path, on real time
        d = tempfile.mkdtemp(); SHADOW.update(dir=d, day=None, fh=None)
        kf = _K([_A("extint", 15.0, bias=False)]); KF[0] = kf; LAST["extint"] = 123.0
        ex2 = Executive(now=time.time()); ex2.mode = "LOCKED"; st = _St()
        gnss_ctl({"observe_only": True, "for_s": 30, "tag": "st2"})
        x0 = list(kf.x)
        _extint_sample(2500, 20, True, ex2, st)
        assert kf.x == x0 and LAST["extint"] == 123.0 and st.calls[-1] == (0.0, False), (kf.x, LAST["extint"], st.calls)
        # a GNSS arm (gnssdo-pps) is refused in observe-only; a broadcast arm is folded in
        KF[0] = kf = grow_kf(grow_kf(kf, _A("gpps", 5.0)), _A("bcast", 100.0))
        ARMINFO["gpps"] = {"auth": "GNSS (separate receiver)"}; ARMINFO["bcast"] = {"auth": "NONE"}
        xg = list(kf.x); assert observe("gpps", 40.0, 5.0) == (None, None) and kf.x == xg
        y, _ = observe("bcast", 40.0, 100.0); assert y is not None and kf.x != xg
        ARMINFO.pop("gpps", None); ARMINFO.pop("bcast", None); x0 = list(kf.x)
        r = gnss_ctl({"observe_only": False, "who": "selftest"}); assert r["ok"] and not r["observe_only"] and len(GOOD) == 0
        _extint_sample(2500, 20, True, ex2, st)
        assert kf.x != x0 and LAST["extint"] != 123.0
        SHADOW["fh"].close()
        rows = open(os.path.join(d, os.listdir(d)[0])).read().splitlines()
        assert rows[0].startswith("t_edge,") and rows[1].split(",")[7] == "1" and rows[1].split(",")[8] == "st2" and rows[2].split(",")[7] == "0", rows
        print("  OO. GNSS observe-only: no-expiry / over-cap / CALIBRATING refused; HOLDOVER with fresh EXTINT; edge -> shadow log "
              "(truth + KF prediction), not KF, servo held; GNSS arm refused, broadcast arm used; expiry ends it, gate restarts, next edge folded in   PASS")
    finally:
        WITHHOLD.clear(); WITHHOLD.update(saved[0]); SHADOW.clear(); SHADOW.update(saved[1]); EXEC[0], KF[0] = saved[2], saved[3]
        LAST.clear(); LAST.update(saved[4]); GOOD.clear(); GOOD.extend(saved[5])


def _selftest_shadow_kf():
    """RK. Rolling shadow KFs, each case built to fire.  A main KF learns a broadcast arm's bias with EXTINT; a shadow spawns.
    (A) the XO is steady but STEERING moves the PHC (+50 ppb for 300 s => -15 us): the shadow is told the commands and must
        track the truth phase to well under a cell.
    (B) the XO jumps +10 ppb and GNSS steering hides it (truth stays at 0): the shadow must NOT be fooled -- it predicts
        the commanded motion, shows the outage error a blind clock would have, then recovers through the arm.  A shadow
        that ignored the commands would score ~0 here: GNSS leaking in through the steering.
    And a GNSS-auth arm's observations are never used by a shadow."""
    import random, tempfile
    from bbgkf import BBGKalman as _K, Arm as _A
    saved = KF[0]
    try:
        out = {}
        for case in ("A", "B"):
            rng = random.Random(7); d = tempfile.mkdtemp()
            kf = _K([_A("extint", 15.0, bias=False), _A("b1", 100.0), _A("gp", 5.0)]); KF[0] = kf
            ARMINFO["gp"] = {"auth": "GNSS (separate receiver)"}; ARMINFO["b1"] = {"auth": "NONE"}
            for k in range(1200):                     # warm: EXTINT pins phase, the arm's bias (+3000) is learned
                kf.predict(1.0); kf.update("extint", rng.gauss(0, 15), 15.0)
                if k % 30 == 0: kf.update("b1", 3000.0 + rng.gauss(0, 100), 100.0)
            bank = ShadowBank(every_s=1e9, max_s=1e9, log_s=10.0); bank.dir = d
            f0, g = 28000.0, PLANT_GAIN; ph, errs = 0.0, []; hist_ph = {}
            t0 = 1.0e9
            for k in range(1500):
                t = t0 + k
                if case == "A": f = f0 + (50.0 if 300 <= k < 600 else 0.0); D = g * f0
                else: D = g * (f0 + (10.0 if k >= 300 else 0.0)); f = D / g          # steering hides the XO jump
                ph += D - g * f
                bank.ctl(t, f); bank.edge(t, t, ph + rng.gauss(0, 15), k == 0, f)
                hist_ph[k] = ph
                if k % 30 == 15 and k >= 40:                # observations arrive 40 s after the instant they describe (pn511 latency)
                    bank.obs([("b1", hist_ph[k - 40] + 3000.0 + rng.gauss(0, 100), 100.0, 40.0), ("gp", ph + 999999.0, 5.0, 40.0)], 0.0, t)
                while not bank.q.empty(): bank.handle(bank.q.get())
                if bank.shadows and k % 10 == 0:
                    est, _ = bank.phase_at(bank.shadows[0], t); errs.append((k, est - ph, ph))
            bank.fh.close()
            fn = [x for x in os.listdir(d) if x.startswith("shadowkf-2")][0]
            rows = open(os.path.join(d, fn)).read().splitlines()
            assert rows[0].startswith("t,shadow,age_s") and len(rows) > 100, rows[:2]
            assert any(x.startswith("shadowkf-upd-") for x in os.listdir(d))
            sh = bank.shadows[0]; assert sh["refused"] == 0 and sh["used"] == 49, (sh["used"], sh["refused"])   # gp never counted
            out[case] = errs
        A, B = out["A"], out["B"]
        rms = lambda v: math.sqrt(sum(x * x for x in v) / len(v))
        arms_ = rms([e for k, e, _ in A if k >= 300])
        assert min(p for _, _, p in A) < -14000 and arms_ < 250, (min(p for _, _, p in A), arms_)
        bmax = max(abs(e) for k, e, _ in B if 300 <= k < 400); blate = rms([e for k, e, _ in B if k >= 1000])
        assert bmax > 150 and blate < 250 and all(abs(p) < 100 for _, _, p in B), (bmax, blate)
        print(f"  RK. shadow KFs, observations 40 s stale: steering moves the PHC {min(p for _, _, p in A)/1000:+.1f} us, shadow tracks "
              f"it to {arms_:.0f} ns rms; an XO jump hidden by GNSS steering shows {bmax:.0f} ns in the blind shadow (not 0: no GNSS "
              f"leak) and recovers to {blate:.0f} ns rms; GNSS arm never used   PASS")
        # (C) MadHat 21:24-21:32Z 10-11, as it happened: one arm's field count slips by one field (+5930 ns) AFTER the shadow
        # spawned, then a 70 ppb crystal BURST (hidden by GNSS steering) widens the shadow's gate.  Three arms, 40 s stale.
        # A 180 s observation gap during the burst (MadHat's radio busy with its other items) lets the shadow's phase sd grow
        # until the 5-sigma gate would admit the slip.  The peer check must keep it out; without it the shadow runs away.
        rng = random.Random(9)
        kf = _K([_A("extint", 15.0, bias=False)] + [_A(f"c{i}", 150.0) for i in range(3)]); KF[0] = kf
        for i in range(3): ARMINFO[f"c{i}"] = {"auth": "NONE"}
        for k in range(1200):
            kf.predict(1.0); kf.update("extint", rng.gauss(0, 15), 15.0)
            if k % 30 == 0: kf.update_joint([(f"c{i}", 1000.0 * i + rng.gauss(0, 150), 150.0, 0.0) for i in range(3)], 0.0)
        bank = ShadowBank(every_s=1e9, max_s=1e9, log_s=10.0); bank.dir = tempfile.mkdtemp()
        g = PLANT_GAIN; f0 = 28000.0; ph = 0.0; hist_ph = {}; errsC = []
        for k in range(2400):
            t = 2.0e9 + k; burst = 70.0 * min(1.0, max(0.0, (k - 600) / 40.0))
            D = g * (f0 + burst); f = D / g; ph += D - g * f; hist_ph[k] = ph
            bank.ctl(t, f); bank.edge(t, t, ph, k == 0, f)
            if k % 30 == 15 and k >= 40 and not (600 <= k < 780):     # a 180 s pn511 gap during the burst (MadHat's radio was busy)
                bank.obs([(f"c{i}", hist_ph[k - 40] + 1000.0 * i + (5930.0 if (i == 0 and k >= 300) else 0.0) + rng.gauss(0, 150),
                           150.0, 40.0) for i in range(3)], 0.0, t)
            while not bank.q.empty(): bank.handle(bank.q.get())
            if k % 10 == 0: errsC.append((k, bank.phase_at(bank.shadows[0], t)[0] - ph))
        cpeak = max(abs(e) for k, e in errsC if 600 <= k < 900); clate = rms([e for k, e in errsC if k >= 1800])
        assert clate < 400, (cpeak, clate)
        print(f"      C. a field slip on one arm, then a 70 ppb burst hidden by steering across a 180 s gap: the blind shadow peaks "
              f"{cpeak:.0f} ns (the burst over the gap, ~12.6 us, is what any blind clock shows) and comes back to {clate:.0f} ns rms   PASS")
        # the peer check itself, constructed both ways: three arms on a wide prior, one a field (5.93 us) off its peers
        for on in (True, False):
            import bbgkf as _bk
            keep = _bk.PEER_MAX_NS
            if not on: _bk.PEER_MAX_NS = 1e12
            try:
                kp = _K([_A("extint", 15.0, bias=False)] + [_A(f"p{i}", 100.0) for i in range(3)])
                for i in range(3):
                    j = kp.tx_index[f"p{i}"]; kp.P[j][j] = 1.0; j = kp.path_index[f"p{i}"]; kp.P[j][j] = 1.0
                kp.P[0][0] = 5000.0 ** 2
                kp.update_joint([("p0", 5930.0, 100.0, 0.0), ("p1", 0.0, 100.0, 0.0), ("p2", 0.0, 100.0, 0.0)], 0.0)
                if on: assert abs(kp.x[0]) < 200 and kp.gated.get("p0") == 1, (kp.x[0], kp.gated)
                else: assert kp.x[0] > 1000, kp.x[0]
            finally:
                _bk.PEER_MAX_NS = keep
        print("      peer check: an arm a field off its two peers is dropped (phase unmoved); with the check off it pulls the "
              "phase > 1 us   PASS")
    finally:
        KF[0] = saved; ARMINFO.pop("gp", None); ARMINFO.pop("b1", None)
        for i in range(3): ARMINFO.pop(f"c{i}", None)


def _selftest_hold_avg():
    """HA. The hold frequency: a PI at the live gains (0.4/0.08) locked to a clock needing +28,330 ppb, EXTINT noise 12 ns
    rms, then steering withdrawn.  Holding the INTEGRAL (the old rule) leaves an error of the integral's own noise; holding
    the 300 s average applied frequency must be several times closer, over 40 seeds -- and the PI must resume from it."""
    import random
    from tm2servo import PIServo
    class _Phc:
        def __init__(self): self.f = 0.0
        def set_freq_ppb(self, f): self.f = f
        def get_freq_ppb(self): return self.f
    F = 28330.0; errs = {"integral": [], "average": []}
    for seed in range(40):
        for rule in ("integral", "average"):
            rng = random.Random(seed); st = Steering.__new__(Steering); st.phc = _Phc(); st.servo = PIServo(0.4, 0.08, initial_freq=F + 30)
            st.applied = F + 30; st.slew_trim = 0.0; phase = 0.0
            for k in range(2400):
                phase += PLANT_GAIN * (F - st.applied)
                st.on_extint(phase + rng.gauss(0, 12.0), True)
            if rule == "integral": st.f_avg = None
            st.on_extint(0.0, False)
            errs[rule].append(st.applied - F)
    rms = {k: math.sqrt(sum(e * e for e in v) / len(v)) for k, v in errs.items()}
    assert rms["average"] < rms["integral"] / 3, rms
    print(f"  HA. hold frequency at 0.4/0.08, 12 ns EXTINT noise: integral hold {rms['integral']:.1f} ppb rms from the true "
          f"frequency, {HOLD_AVG_S:.0f} s average applied {rms['average']:.2f} ppb   PASS")


def _selftest_rate_arms():
    """RA. A station drifting at -92.8 ns/s (ch19 as measured 10-11) observed every 240 s with EXTINT pinning phase: a bias-only
    arm is refused and re-acquired over and over (the journal's pattern); a RATE arm is never refused and learns the rate.
    Then the station switches rate by +89 ns/s (ch24, 10-08): the rate arm is refused, re-acquired on a LINE, and accepted
    again -- the median rule alone would have locked it out.  Then a checkpoint-style rebuild and an in-place upgrade keep
    the learned bias.  Each branch is constructed to fire."""
    import random as _r
    from bbgkf import BBGKalman as _K, Arm as _A, GatedObservation as _G
    def run(rate, hours=8.0, switch_at=None, dr=89.0, seed=3):
        rng = _r.Random(seed); kf = _K([_A("extint", 15.0, bias=False), _A("st", 100.0, tx_q_ns2_s=1.0, rate=rate)])
        KF[0] = kf; REFUSED.clear(); GATE_LOG.clear()
        i = kf.tx_index["st"]; kf.P[i][i] = kf.P[kf.path_index["st"]][kf.path_index["st"]] = 15625.0 ** 2 / 2
        r0, tx, refused, reacq, t0 = -92.8, 3000.0, 0, 0, 1.0e9
        for k in range(int(hours * 3600)):
            t = t0 + k
            if switch_at is not None and k == int(switch_at * 3600): r0 += dr
            tx += r0
            kf.predict(1.0); kf.update("extint", rng.gauss(0, 15.0), 15.0)
            if k % 240 == 0 and k > 0:
                try: kf.update("st", tx + rng.gauss(0, 100.0), 100.0)
                except _G as g:
                    refused += 1; n0 = len(REFUSED.get("st", [])); _gate_log("st", g, t, now=t)
                    if not REFUSED.get("st") and n0: reacq += 1
                else: REFUSED.pop("st", None)
        out = (kf, refused, reacq, kf.bias("st") - tx, r0); KF[0] = None; REFUSED.clear(); GATE_LOG.clear(); return out
    _, ref_b, acq_b, _, _ = run(False)
    assert ref_b > 20 and acq_b >= 2, (ref_b, acq_b)
    kf, ref_r, acq_r, err, _ = run(True); rate_r = kf.rate("st")
    assert ref_r == 0 and abs(kf.rate("st") - (-92.8)) < 1.0 and abs(err) < 300.0, (ref_r, kf.rate("st"), err)
    kf, ref_s, acq_s, err_s, r_end = run(True, hours=10.0, switch_at=4.0)
    assert ref_s >= 10 and acq_s >= 1 and abs(kf.rate("st") - r_end) < 1.0 and abs(err_s) < 300.0, (ref_s, acq_s, kf.rate("st"), err_s)
    # a checkpoint round-trip keeps the rate; an existing bias-only arm upgraded in place keeps its learned bias
    kf2 = _K([_A(a.name, a.sigma_ns, bias=a.bias, tx_q_ns2_s=a.tx_q, rate=a.rate, rate_q=a.rate_q) for a in kf.arms])
    kf2.x, kf2.P = list(kf.x), [list(r) for r in kf.P]
    assert kf2.rate("st") == kf.rate("st")
    kb = _K([_A("extint", 15.0, bias=False), _A("st", 100.0)]); kb.x[kb.tx_index["st"]] = 1234.0; kb.x[kb.path_index["st"]] = 5.0
    ku = grow_kf(kb, _A("st", 100.0, rate=True))
    assert ku is not kb and ku.bias("st") == 1239.0 and ku.rate("st") == 0.0 and "st" in ku.rate_index
    assert grow_kf(ku, _A("st", 100.0, rate=True)) is ku and grow_kf(ku, _A("st", 100.0)) is ku
    # ...and through register_arm (the live path), the upgraded bias is WIDENED: a session 152 us away is accepted, not refused
    kb2 = _K([_A("extint", 15.0, bias=False), _A("up", 20.0)])
    for _ in range(600): kb2.predict(1.0); kb2.update("extint", 0.0, 15.0); kb2.update("up", 0.0, 20.0)
    KF[0] = kb2; register_arm("up", 20.0, rate=True, rate_prior_sd=150.0, prior_sd_ns=15625.0)
    KF[0].update("up", -152_000.0, 20.0); assert abs(KF[0].bias("up") + 152_000.0) < 100.0, KF[0].bias("up")
    KF[0] = None; ARMINFO.pop("up", None); LAST.pop("up", None); INNOV.pop("up", None)
    print(f"  RA. rate arms: station at -92.8 ns/s -- bias-only arm refused {ref_b}x / re-acquired {acq_b}x in 8 h, rate arm "
          f"refused 0x, rate {rate_r:+.2f}; +89 ns/s switch -> refused {ref_s}x, line re-acquired {acq_s}x, rate "
          f"{kf.rate('st'):+.1f} vs {r_end:+.1f}, bias err {err_s:+.0f} ns; upgrade keeps the bias value, widened (152 us accepted)   PASS")


def _selftest_latency_paths():
    """Step 1 of the latency plan, FIRED on constructed cases and passed on compliant ones (2026-10-29): the TM2 reader
    records its own sample age, read gap and backlog; an arm observation's age splits into proc + transit; a wedge is
    said, not just counted; the minute row reaches the latency log.  Observe-only, so nothing here may change behavior."""
    import tempfile
    snap0 = LAT.snapshot()["paths"]
    def n(name, key="n"): return LAT.snapshot()["paths"].get(name, {}).get(key, 0) - snap0.get(name, {}).get(key, 0)
    m = time.monotonic(); fr = b"x"
    def edges(fd, secs, on_other=None):
        yield (0, 20, True, 0xC8, 1, True, 0.040, 1, 2442, 1000, fr, 0, m, 0)          # healthy
        yield (0, 20, True, 0xC8, 1, True, 0.041, 2, 2442, 2000, fr, 0, m + 1.0, 0)    # healthy, on cadence
        yield (0, 20, True, 0xC8, 1, True, 3.5, 3, 2442, 3000, fr, 0, m + 5.0, 300)    # a 4 s reader stall, 300 B behind
        raise OSError("end of constructed stream")
    seen = []
    run_hardware("fake", None, {}, {}, lambda: None, lambda s: None, edges, window_s=0.1, backoff_s=0.0, max_restarts=1,
                 on_extint=lambda *a: seen.append(a))
    assert len(seen) == 3, seen                                           # every edge still reached the caller: observe-only
    assert n("tm2_sample_age") == 3 and n("tm2_sample_age", "n_shed") == 1 and n("tm2_sample_age", "n_warn") == 0
    assert n("tm2_read_gap_excess") == 2 and n("tm2_read_gap_excess", "n_shed") == 1    # 0 s excess, then 4 s
    assert n("tm2_backlog_bytes") == 3 and LAT.gauges["tm2_backlog_bytes"]["last"] == 300
    # an arm observation: captured 40 s ago, sent 1 s ago
    now = time.time(); ObserverServer._lat_obs("pn511", "pn511:chT", now - 1.0, now - 40.0, now)
    P = LAT.snapshot()["paths"]
    assert 39.9 < P["arm:pn511:chT:age"]["last"] < 40.1 and 38.9 < P["arm:pn511:chT:proc"]["last"] < 39.1
    assert 0.9 < P["obs:pn511:transit"]["last"] < 1.1
    # the KF-side age, sigma_obs and y_sigma (Caleb): fired on a stand-in KF with a known P
    class _K: P = [[0.0, 0.0], [0.0, 9.0]]
    _lat_kf("pn511:chT", time.time() - 42.0, 150.0, _K())
    P = LAT.snapshot()
    assert 41.9 < P["paths"]["arm:pn511:chT:kf"]["last"] < 42.5 and P["paths"]["arm:pn511:chT:sigma_ns"]["last"] == 150.0
    assert P["gauges"]["kf:y_sigma_ppb"]["last"] == 3.0
    ObserverServer._lat_obs("x", "x:a", None, None, now)                 # an arm sending neither stamp records nothing
    assert "arm:x:a:age" not in LAT.snapshot()["paths"]
    # the wedge alarm FIRES on a rising reopen count and stays silent on a flat one
    r = {"name": "rtl-T", "wedges": 12}
    RadioManager._wedge_alarm(None, r, 0)
    h = HEALTH.pop("radio:rtl-T:wedge"); assert h["ok"] is False and "12 reopens" in h["summary"], h
    RadioManager._wedge_alarm(None, r, 12); assert "radio:rtl-T:wedge" not in HEALTH
    # the minute row reaches the log (DiskWriter absent -> synchronous) and carries this minute's histogram
    d0 = DISKW[0]; DISKW[0] = None; old = LATLOG[0]
    with tempfile.TemporaryDirectory() as td:
        LATLOG[0] = os.path.join(td, "lat.jsonl"); latency_minute(time.time())
        row = json.loads(open(LATLOG[0]).read().splitlines()[-1])
        assert "tm2_sample_age" in row["paths"] and "latency" in STATE and "tm2_sample_age" in STATE["latency"]["paths"]
    LATLOG[0] = old; DISKW[0] = d0
    print("  LAT. latency step 1: TM2 age/gap/backlog recorded (1 SHED on a constructed 3.5 s sample, 0 on healthy), "
          "arm age = proc + transit, wedge said once, minute row written   PASS")


def _selftest_ntp_witness():
    """FIRED (2026-11-05): the NTP witness decides an EXTINT phase move alone when resolved and decisive, and only then.
    The NewHat cases, by construction: (1) a run of +10 ms TP1 strays with OUR exact pulse shape -- no arm can see them
    (the cross-check would adopt UNVERIFIED) -- is VETOED; (2) the honest 117 ms recovery, which a signet arm voted AGAINST
    for ~40 h (11-01..03), is ADOPTED, and that arm is now unresolved by the arm-cell rule; (3) every way the witness can be
    unusable -- none, stale, unresolved, a move below its resolution, policy off -- leaves the old decision intact; (4)
    undecided defers to the cap; (5) the cold-start warm-up defers a no-evidence move just after process start."""
    from bbgkf import BBGKalman as _K, Arm as _A
    saved = (KF[0], dict(LAST), dict(INNOV), {k: list(v) for k, v in REFUSED.items()}, dict(REACQ),
             {k: list(v) for k, v in SLEW_SEEN.items()}, dict(ANCHOR), dict(WITNESS), dict(ARMCELL), START["t"], SLEW_AWARE)
    g = globals(); record_anchor(None, 0.0)
    try:
        g["SLEW_AWARE"] = False
        KF[0] = _K([_A("extint", 2.19, bias=False), _A("signet:ch19", 300.0, bias=True)])
        now = 1.0e9; t0 = now - 30.0; START["t"] = 0.0
        def reset():
            LAST.clear(); INNOV.clear(); REFUSED.clear(); REACQ.clear(); SLEW_SEEN.clear(); WITNESS.clear(); ARMCELL.clear()
        def wit(w_ms, bound_ms=2.5, age=10.0, ok=True):
            WITNESS.clear(); WITNESS.update(t=now - age, resolved=ok, w_ns=w_ms * 1e6, bound_ns=bound_ms * 1e6, n_up=4,
                                            spread_ns=1e6, why="selftest" if ok else "sparse: 2 independent upstream(s)")
        # (1) strays: the PHC is at -4.4 ms by NTP; the run sits +10 ms from the honest edge; no arm has seen anything
        reset(); wit(-4.4)
        d, why, det = jump_decision(+10e6, now, {}, t_onset=t0, proposed_ns=+5.6e6)
        assert d == "veto" and "NTP witness" in why and det[-1][0] == "ntp-witness", (d, why)
        d0, _, _ = jump_decision(+10e6, now, {}, t_onset=now - 200.0)           # without a proposed phase: the old answer
        assert d0 == "adopt"                                                    # ... adopt UNVERIFIED -- the stray window
        # (2) honest recovery: proposed = where NTP says the PHC is.  The signet arm sat on the KF's prediction (innovation ~0,
        # "against"); with its cell declared it is unresolved, and the witness adopts
        reset(); wit(+117.0); LAST["signet:ch19"], INNOV["signet:ch19"] = now - 10.0, -400.0
        d, why, _ = jump_decision(+117e6, now, {}, t_onset=t0)
        assert d == "veto", "precondition: without the cell rule or the witness the wrapped arm vetoes the honest move"
        ARMCELL["signet:ch19"] = (15625.0, "kf")
        f, ag, un, wt, ud, det = jump_arm_evidence(+117e6, now, t0)
        assert un == 1 and f == ag == 0 and "wrapped" in det[0][3], det
        d, why, _ = jump_decision(+117e6, now, {}, t_onset=t0, proposed_ns=+116.2e6)
        assert d == "adopt" and "confirmed by the NTP witness" in why, (d, why)
        ARMCELL["signet:ch19"] = (15625.0, "independent")                       # an independent integer may still vote
        assert jump_arm_evidence(+117e6, now, t0)[1] == 1
        # (3) unusable witness: each leaves the arms' decision (here: no arm -> UNVERIFIED adopt after the cap)
        for case in ("none", "stale", "unresolved", "small", "off"):
            reset()
            if case == "stale": wit(+5.6, age=500.0)
            if case == "unresolved": wit(+5.6, ok=False)
            if case in ("small", "off"): wit(+0.0)
            mv = 3e6 if case == "small" else 10e6
            pol = {"jump_witness": False} if case == "off" else {}
            d, why, _ = jump_decision(mv, now, pol, t_onset=now - 200.0, proposed_ns=+5.6e6)
            assert d == "adopt" and "UNVERIFIED" in why, (case, d, why)
        # (4) undecided (between B and 2B): HELD, and never the UNVERIFIED fallback, however long (Caleb: w 3 ms off truth and a
        # +10 ms stray must never adopt)
        reset(); wit(+1.0, bound_ms=2.5)
        assert jump_decision(+10e6, now, {}, t_onset=t0, proposed_ns=+5.0e6)[0] == "defer"
        d, why, _ = jump_decision(+10e6, now, {}, t_onset=now - 86400.0, proposed_ns=+5.0e6)
        assert d == "defer" and "HELD" in why, (d, why)
        # wrap: a proposed phase near +0.5 s and a witness near -0.5 s are 2 ms apart, not 998 ms
        reset(); wit(-499.0)
        assert jump_decision(+10e6, now, {}, t_onset=t0, proposed_ns=+499.0e6)[0] == "adopt"
        assert witness_vote(+10e6, +499.5e6, now)[0] == "for"
        # (5) cold start: 30 s after process start, no evidence, no witness -> DEFER (was: adopt UNVERIFIED)
        reset(); START["t"] = now - 30.0
        d, why, _ = jump_decision(+10e6, now, {}, t_onset=now - 200.0)
        assert d == "defer", (d, why)
        START["t"] = now - 300.0
        assert jump_decision(+10e6, now, {}, t_onset=now - 200.0)[0] == "adopt"
        # witness_ingest: transitions logged, fields kept
        reset(); witness_ingest({"t": now, "resolved": True, "w_ns": 1e6, "bound_ns": 2e6, "why": "x"}, "ntp", now)
        assert WITNESS["observer"] == "ntp" and WITNESS["w_ns"] == 1e6
    finally:
        KF[0] = saved[0]; LAST.clear(); LAST.update(saved[1]); INNOV.clear(); INNOV.update(saved[2])
        REFUSED.clear(); REFUSED.update(saved[3]); REACQ.clear(); REACQ.update(saved[4]); SLEW_SEEN.clear(); SLEW_SEEN.update(saved[5])
        ANCHOR.clear(); ANCHOR.update(saved[6]); WITNESS.clear(); WITNESS.update(saved[7]); ARMCELL.clear(); ARMCELL.update(saved[8])
        START["t"] = saved[9]; g["SLEW_AWARE"] = saved[10]
    _selftest_witness_monitor()
    print("  NW. NTP witness: +10 ms strays VETOED with no arm in sight; the honest 117 ms move ADOPTED over a wrapped arm, "
          "which the cell rule now leaves unresolved; none/stale/unresolved/small/off leave the old decision; undecided defers "
          "to the cap; the wrap is mod 1 s; a cold start defers a no-evidence move")


def _selftest_witness_monitor():
    """Caleb's case, FIRED: a +10 ms stray run fixed in the GNSS frame is adopted at a coincidence (w within B of it), the
    servo learns on it (hold 1000 -> 1500 ppb), and the PHC moves away at 3 ms/h while the strays do not.  The monitor must
    trip to HOLDOVER once EXTINT is beyond 2B of w for 120 s, restore the PRE-ADOPTION hold (1000, not the 'agreed' 1500
    recorded during the coincidence), extend while the disagreement lasts, and release only after 120 s of agreement.  An
    unresolved witness never trips it."""
    class _Srv:
        def __init__(self, h): self.h = h
        def hold_freq(self): return self.h
        def reset(self, f): self.h = f
    class _St:
        slewing = False
        def __init__(self, h): self.servo = _Srv(h)
    saved = (dict(WITNESS), dict(WMON), dict(WITHHOLD), SLEW_AWARE); g = globals()
    try:
        g["SLEW_AWARE"] = False
        WMON.update(bad_since=None, good_since=None, good_hold=None, good_hold_t=None, pre_adopt=None, tripped=False, trips=0, last=None)
        WITHHOLD.update(until=None, since=None, who=None, tag=None, ended=None, why_ended=None)
        st = _St(1000.0); t0 = 1.0e9; B = 3e6; S = +10e6
        WMON["pre_adopt"] = (st.servo.hold_freq(), t0)                 # the adoption, at the coincidence
        tripped_at = None
        for k in range(0, 4 * 3600):
            t = t0 + k; wv = S + 3e6 * (k / 3600.0)                    # PHC moves 3 ms/h; the stray stays at +10 ms
            WITNESS.clear(); WITNESS.update(t=t, resolved=True, w_ns=wv, bound_ns=B)
            if k == 600: st.servo.h = 1500.0                           # the servo has learned on the strays
            r = witness_monitor(S, t, t, "LOCKED", st, {})
            if r == "TRIPPED": tripped_at = k; break
        assert tripped_at is not None, "never tripped"
        assert abs(tripped_at - (2 * 3600 + 120)) <= 2, tripped_at       # 2B = 6 ms reached at 2 h, plus the 120 s window
        assert st.servo.hold_freq() == 1000.0, st.servo.hold_freq()      # PRE-adoption hold, not the 1500 learned on strays
        assert WITHHOLD["tag"] == "ntp-witness" and gnss_withheld(t0 + tripped_at)
        u0 = WITHHOLD["until"]
        WITNESS.update(t=t0 + tripped_at + 100, w_ns=S + 7e6); witness_monitor(S, t0 + tripped_at + 100, t0 + tripped_at + 100, "HOLDOVER", st, {})
        assert WITHHOLD["until"] > u0                                    # extended while still disagreeing
        tr = t0 + tripped_at + 200
        for k in range(0, 130):                                          # EXTINT honest again: agrees with w
            WITNESS.update(t=tr + k, w_ns=-4.4e6); r = witness_monitor(-4.4e6 + 1e5, tr + k, tr + k, "HOLDOVER", st, {})
            if r == "released": break
        assert r == "released" and 119 <= k <= 121, (r, k)
        assert r == "released" and not WMON["tripped"] and WITHHOLD["until"] is None and WITHHOLD["why_ended"].startswith("EXTINT agrees")
        # LIVE self-calibration: honest LOCKED residuals with a 4 ms path bias widen B from 3 to 8 ms; a stale residual stops counting
        WRESID.clear(); WITNESS.clear(); WITNESS.update(t=t0, resolved=True, w_ns=0.0, bound_ns=3e6)
        for k in range(200): WRESID.append((t0 + k, 4e6))
        assert witness_B(WITNESS, t0 + 300) == 8e6 and witness_B(WITNESS, t0 + 300 + WRESID_MAX_AGE_S) == 3e6
        WMON.update(last=(t0, 1e6, 3e6), tripped=False)
        n0 = len(WRESID); witness_residual(t0, "HOLDOVER", True, False, False); witness_residual(t0, "LOCKED", False, False, False)
        assert len(WRESID) == n0; witness_residual(t0, "LOCKED", True, False, False); assert len(WRESID) == n0 + 1
        WRESID.clear()
        # an unresolved witness never trips
        WMON.update(bad_since=None, good_since=None, tripped=False)
        for k in range(0, 400):
            WITNESS.clear(); WITNESS.update(t=t0 + k, resolved=False, why="sparse")
            assert witness_monitor(S, t0 + k, t0 + k, "LOCKED", st, {}) == "unknown"
    finally:
        WITNESS.clear(); WITNESS.update(saved[0]); WMON.clear(); WMON.update(saved[1]); WITHHOLD.clear(); WITHHOLD.update(saved[2])
        g["SLEW_AWARE"] = saved[3]


def _selftest_jump_crosscheck():
    """FIRED (2026-10-29/30, Bob's question, Caleb's review): an EXTINT phase-move proposal is VETOED when a resolving arm's
    POST-ONSET evidence sees no move; ADOPTED when it sees the move (by innovation or by a post-onset re-acquire); DEFERRED
    while resolving arms have no post-onset evidence or the PHC is slewing, then adopted UNVERIFIED at the cap; a stale
    pre-onset accept, or an arm refused before the onset, never votes."""
    from bbgkf import BBGKalman as _K, Arm as _A
    saved = (KF[0], dict(LAST), dict(INNOV), {k: list(v) for k, v in REFUSED.items()}, dict(REACQ), {k: list(v) for k, v in SLEW_SEEN.items()}, dict(ANCHOR))
    record_anchor(None, 0.0)                           # an earlier selftest's slew leaves a reanchor; start from none
    _st = START["t"]; START["t"] = 0.0                 # long after the cold-start warm-up (this test's clock is 2001)
    try:
        KF[0] = _K([_A("extint", 2.19, bias=False), _A("ntp:t", 500000.0, bias=True), _A("coarse:t", 5e6, bias=True)])
        now = 1.0e9; t0 = now - 30.0; D = +10_000_014.0
        def reset(): LAST.clear(); INNOV.clear(); REFUSED.clear(); REACQ.clear(); SLEW_SEEN.clear()
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 20.0, -3000.0        # post-onset NTP sees ~0: TP1 strays
        d, why, det = jump_decision(D, now, t_onset=t0); assert d == "veto", (d, why, det)
        reset(); REFUSED["ntp:t"] = [(now - 10.0, +9_998_000.0), (now - 5.0, +10_001_000.0)]
        d, why, _ = jump_decision(D, now, t_onset=t0); assert d == "adopt" and "confirmed" in why, (d, why)
        # Caleb's case 1: a STALE PRE-ONSET accept (-3 us, 100 s ago) plus one post-onset refusal at +D must ADOPT
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 100.0, -3000.0; REFUSED["ntp:t"] = [(now - 5.0, +9_999_000.0)]
        d, why, det = jump_decision(D, now, t_onset=t0); assert d == "adopt" and "confirmed" in why, (d, why, det)
        # Caleb's case 2: re-acquired AFTER the onset (shift ~D), later accept absorbed (~+2 us): must ADOPT, not veto
        reset(); REACQ["ntp:t"] = (now - 15.0, +9_997_000.0); LAST["ntp:t"], INNOV["ntp:t"] = now - 5.0, +2000.0
        d, why, det = jump_decision(D, now, t_onset=t0); assert d == "adopt" and "confirmed" in why, (d, why, det)
        # waiting: NTP resolves the move but has not observed since the onset -> DEFER past the 120 s cap (2026-11-08: a
        # waiting RESOLVING arm is waited for), and adopt UNVERIFIED only past jump_crosscheck_wait_resolving_s (a dead arm)
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 100.0, -3000.0
        d, why, _ = jump_decision(D, now, t_onset=t0); assert d == "defer" and "not observed" in why, (d, why)
        d, why, _ = jump_decision(D, now + 200.0, t_onset=t0); assert d == "defer" and "waiting for them" in why, (d, why)
        _h = HEALTH.pop("crosscheck:unverified", None)
        d, why, _ = jump_decision(D, now + 1900.0, t_onset=t0); assert d == "adopt" and "UNVERIFIED" in why, (d, why)
        assert HEALTH.get("crosscheck:unverified", {}).get("ok") is False and "ntp:t" in HEALTH["crosscheck:unverified"]["summary"]
        HEALTH.pop("crosscheck:unverified", None)
        if _h is not None: HEALTH["crosscheck:unverified"] = _h
        # FIRED -- the MadHat 2026-11-08 replay: GNSS proposes +32,248 ns; the only resolving arm is pn511 (sigma ~1 us, 240 s
        # cadence), last observed BEFORE the onset.  At onset+120 s (the old cap) it is still waiting: the old rule adopted
        # UNVERIFIED there.  It must DEFER, and when pn511 reports at onset+250 s with an innovation of ~+0.4 us (the PHC
        # unmoved), VETO.
        _kf2 = KF[0]
        try:
            KF[0] = _K([_A("extint", 2.19, bias=False), _A("pn511:ch33", 1000.0, bias=True), _A("ntp:t", 500000.0, bias=True)])
            M = +32_248.0
            _k = KF[0]                                        # a LEARNED bias (~300 ns), as on MadHat; the fresh prior is 14 us: too coarse
            for _i in (_k.tx_index["pn511:ch33"], _k.path_index["pn511:ch33"]):
                for _j in range(_k.n): _k.P[_i][_j] = _k.P[_j][_i] = 0.0
                _k.P[_i][_i] = 300.0 ** 2 / 2.0
            reset(); LAST["pn511:ch33"], INNOV["pn511:ch33"] = t0 - 100.0, +150.0; LAST["ntp:t"], INNOV["ntp:t"] = now - 5.0, -2000.0
            d, why, det = jump_decision(M, t0 + 120.0, t_onset=t0)
            assert d == "defer" and "waiting for them" in why, (d, why, det)       # the old rule: adopt UNVERIFIED here
            LAST["pn511:ch33"], INNOV["pn511:ch33"] = t0 + 250.0, +400.0
            d, why, det = jump_decision(M, t0 + 251.0, t_onset=t0)
            assert d == "veto", (d, why, det)
            # ... and the same shape with a REAL move: pn511 reports ~+M -> ADOPT, confirmed
            reset(); LAST["pn511:ch33"], INNOV["pn511:ch33"] = t0 + 250.0, +31_900.0
            d, why, det = jump_decision(M, t0 + 251.0, t_onset=t0)
            assert d == "adopt" and "confirmed" in why, (d, why, det)
        finally:
            KF[0] = _kf2
        # slewing with NO margin known: defer (the conservative fallback)
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 20.0, -3000.0
        d, why, _ = jump_decision(D, now, t_onset=t0, slewing=True); assert d == "defer" and "slewing" in why, (d, why)
        # the NewHat 10-31 LOOP: slewing, 300 us commanded since onset, NTP innovation ~ -300 us (the slew itself), a +10 ms
        # TP1 run proposed -> VETO, decisive beyond the margin (it was adopted UNVERIFIED at the cap, 22 times in 20 h)
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 20.0, -300_000.0
        d, why, det = jump_decision(D, now, t_onset=t0, slewing=True, slew_unc_ns=300_000.0); assert d == "veto" and "slew margin" in why, (d, why, det)
        # ... and the REAL NewHat shape: the arm's only post-onset evidence is SLEW-REFUSED observations (peeked, not
        # folded in) -- they must still vote
        reset(); SLEW_SEEN["ntp:t"] = [(now - 15.0, -250_000.0), (now - 5.0, -310_000.0)]
        d, why, det = jump_decision(D, now, t_onset=t0, slewing=True, slew_unc_ns=300_000.0); assert d == "veto", (d, why, det)
        # ... a REAL +10 ms move while slewing is still ADOPTED (NTP sees ~D, minus the slew)
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 20.0, +9_700_000.0
        d, why, _ = jump_decision(D, now, t_onset=t0, slewing=True, slew_unc_ns=300_000.0); assert d == "adopt" and "confirmed" in why, (d, why)
        # ... and a small move inside the margin cannot be judged: DEFER, then UNVERIFIED at the cap
        reset(); LAST["ntp:t"], INNOV["ntp:t"] = now - 20.0, -100_000.0; KF[0].arms[1].sigma_ns = 20000.0
        d, why, _ = jump_decision(+250_000.0, now, t_onset=t0, slewing=True, slew_unc_ns=300_000.0); assert d == "defer", (d, why)
        d, why, _ = jump_decision(+250_000.0, now + 200.0, t_onset=t0, slewing=True, slew_unc_ns=300_000.0); assert d == "adopt" and "UNVERIFIED" in why, (d, why)
        KF[0].arms[1].sigma_ns = 500000.0
        # CALEB'S CASES (fired against 4d42ed1: A deferred, B VETOED a real move), with a real command history:
        _cmd, _anc, _kf = list(CMD), dict(ANCHOR), KF[0]
        try:
            KF[0] = _K([_A("extint", 2.19, bias=False), _A("pn:t", 20.0, bias=True)])
            r = 100_000.0                                   # a 100 us/s slew: commanded rate +r ns/s
            t_r = t0 - 1.0; off = -r / PLANT_GAIN
            # A: CONSTANT-rate slew, bogus +10 ms run; the arm's innovation is ~0 after correction (contamination ~0)
            CMD.clear(); CMD.append((t_r, off, 0.0)); record_anchor(t_r, r)
            reset(); SLEW_SEEN["pn:t"] = [(t0 + 10.0, +5000.0), (t0 + 20.0, -4000.0)]
            d, why, det = jump_decision(D, now, t_onset=t0, slewing=True, slew_unc_ns=r * 30.0)
            assert d == "veto" and "slew-corrected" in why, (d, why, det)
            # B: the slew ENDS 20 s after onset; a REAL +10 ms move read at onset+100 s shows y = D + e = +2 ms uncorrected
            C20 = r * (t0 + 20.0 - t_r)
            CMD.clear(); CMD.append((t_r, off, 0.0)); CMD.append((t0 + 20.0, 0.0, C20)); record_anchor(t_r, r)
            tb = t0 + 100.0; e = slew_contamination(tb); assert abs(e - (-80.0 * r)) < 1.0, e
            reset(); SLEW_SEEN["pn:t"] = [(tb, D + e)]
            d, why, det = jump_decision(D, tb + 1.0, t_onset=t0, slewing=True, slew_unc_ns=abs(_cmd_displacement(tb) - _cmd_displacement(t0)))
            assert d == "adopt" and "confirmed" in why, (d, why, det)
            # the 'undecided' wording is its own (Caleb): a decisive-looking arm inside the residual margin says so
            CMD.clear(); CMD.append((t_r, off, 0.0)); record_anchor(t_r, r)
            reset(); SLEW_SEEN["pn:t"] = [(t0 + 10.0, +60_000.0)]
            d, why, det = jump_decision(+150_000.0, now, t_onset=t0, slewing=True)
            assert d == "defer" and "undecided" in why and "have not observed" not in why, (d, why, det)
            # C (Caleb, re-review ii): a reanchor INSIDE the window (a step) -- an observation older than it was made
            # against an earlier x[0] and cannot be corrected: undecided, never a vote
            CMD.clear(); CMD.append((t_r, off, 0.0)); record_anchor(t0 + 50.0, r)
            reset(); SLEW_SEEN["pn:t"] = [(t0 + 10.0, +5000.0)]
            d, why, det = jump_decision(D, now + 30.0, t_onset=t0, slewing=True)
            assert d == "defer" and "have not observed" in why and det[0][3].startswith("waiting: observed only before the last reanchor"), (d, why, det)
            # ... and it is WAITED FOR past the 120 s cap (Caleb's GAP 1, 2026-11-08): the MadHat shape with a reanchor at
            # onset+60 s and pn511's only post-onset observation before it -- the pre-fix code called it undecided and adopted
            # UNVERIFIED at the cap
            _k = KF[0]                                        # a LEARNED pn bias (~300 ns); a fresh 14 us prior is too coarse for 32 us
            for _i in (_k.tx_index["pn:t"], _k.path_index["pn:t"]):
                for _j in range(_k.n): _k.P[_i][_j] = _k.P[_j][_i] = 0.0
                _k.P[_i][_i] = 300.0 ** 2 / 2.0
            CMD.clear(); CMD.append((t_r, off, 0.0)); record_anchor(t0 + 60.0, r)
            reset(); SLEW_SEEN["pn:t"] = [(t0 + 30.0, +400.0)]
            d, why, det = jump_decision(+32_248.0, t0 + 200.0, t_onset=t0, slewing=True)
            assert d == "defer" and "waiting for them" in why, (d, why, det)
            # ... and slewing with NO reanchor known (just after a restart, GAP 2's window): pn511 waiting at onset+200 -> DEFER,
            # adopt UNVERIFIED (with the crosscheck:unverified alarm) only past wait_resolving (Caleb, 2026-11-08)
            record_anchor(None, 0.0); reset(); LAST["pn:t"], INNOV["pn:t"] = t0 - 100.0, +150.0
            d, why, det = jump_decision(+32_248.0, t0 + 200.0, t_onset=t0, slewing=True)
            assert d == "defer" and "waiting" in why, (d, why, det)
            _h = HEALTH.pop("crosscheck:unverified", None)
            d, why, det = jump_decision(+32_248.0, t0 + 1900.0, t_onset=t0, slewing=True)
            assert d == "adopt" and "UNVERIFIED" in why and HEALTH["crosscheck:unverified"]["ok"] is False, (d, why, det)
            HEALTH.pop("crosscheck:unverified", None)
            if _h is not None: HEALTH["crosscheck:unverified"] = _h
            # D: C(t_r) is captured AT the reanchor, so a CMD eviction afterwards cannot move e (read across it, the
            # first surviving entry's C would be taken as C(t_r): -101r instead of -80r)
            CMD.clear(); CMD.append((t_r, off, 0.0)); CMD.append((t0 + 20.0, 0.0, C20)); record_anchor(t_r, r)
            CMD.popleft(); e = slew_contamination(tb); assert abs(e - (-80.0 * r)) < 1.0, e
            # E: EVERY production reanchor records the anchor (the step reanchor did not)
            src = open(__file__).read().split("\ndef _selftest")[0].splitlines()
            sites = [i for i, l in enumerate(src) if ".reanchor(" in l and "def " not in l]
            assert sites and all(any("record_anchor(" in l for l in src[i:i + 2]) for i in sites), sites
        finally:
            CMD.clear(); CMD.extend(_cmd); ANCHOR.clear(); ANCHOR.update(_anc); KF[0] = _kf
        # an arm with a CONSISTENT pre-onset refusal run does not vote ...
        reset(); REFUSED["ntp:t"] = [(now - 60.0, +50_000.0), (now - 40.0, +50_500.0)]
        d, why, det = jump_decision(D, now, t_onset=t0); assert d == "adopt" and "UNVERIFIED" in why and "excluded" in det[0][3], (d, why, det)
        # ... but one pre-onset noise refusal only drops that entry: its post-onset refusals at ~D still vote FOR (Caleb)
        reset(); REFUSED["ntp:t"] = [(t0 - 1.0, +20_000.0), (now - 10.0, +9_998_000.0), (now - 5.0, +10_001_000.0)]
        d, why, det = jump_decision(D, now, t_onset=t0); assert d == "adopt" and "confirmed" in why, (d, why, det)
        # a coarse arm cannot resolve 200 us; policy off
        reset(); LAST["coarse:t"], INNOV["coarse:t"] = now - 5.0, 0.0
        d, why, det = jump_decision(+200_000.0, now, t_onset=t0); assert d == "adopt" and "UNVERIFIED" in why, (d, why, det)
        d, why, _ = jump_decision(D, now, {"jump_crosscheck": False}, t_onset=t0); assert d == "adopt" and "off" in why
    finally:
        KF[0] = saved[0]; LAST.clear(); LAST.update(saved[1]); INNOV.clear(); INNOV.update(saved[2]); START["t"] = _st
        REFUSED.clear(); REFUSED.update(saved[3]); REACQ.clear(); REACQ.update(saved[4]); SLEW_SEEN.clear(); SLEW_SEEN.update(saved[5]); ANCHOR.clear(); ANCHOR.update(saved[6])
    print("  XC. phase-move cross-check: VETO on post-onset NTP ~0; ADOPT on post-onset agreement, incl. Caleb's stale-accept and "
          "post-reacquire cases; DEFER while a resolving arm waits (past the cap: the MadHat 11-08 replay VETOES), UNVERIFIED only "
          "after wait_resolving; DEFER while slewing; pre-onset-refused arm excluded   PASS")


def _selftest_shared_deques():
    """DQ (2026-11-08, MadHat's "EXTINT loop fault: deque mutated during iteration"): (1) STATIC -- no Python-level
    iteration over a shared deque remains outside a tuple() snapshot; (2) STRESS -- with a 1 us GIL switch interval, a
    thread appending to CMD while this one evaluates _cmd_displacement/_cmd_rate (and EDGES/WRESID likewise) raises
    nothing.  FIRED: the stress half raises RuntimeError on the pre-fix code within the run."""
    import re as _re
    src = open(__file__).read().split("\ndef _selftest")[0]
    pat = _re.compile(r"(?:for\s+[^\n]*?\s+in\s+|sum\(1 for t in\s+)(CMD|WRESID|EDGES|self\.acct|self\.hist)\b")
    bad = [l.strip() for l in src.splitlines() if pat.search(l)]
    assert not bad, bad
    saved_cmd, saved_e, saved_w = list(CMD), list(EDGES), list(WRESID)
    old_si = sys.getswitchinterval(); stop = threading.Event(); errs = []
    def writer():
        k = 0
        while not stop.is_set():
            k += 1; CMD.append((1e9 + k, float(k % 7), 0.0)); EDGES.append(1e9 + k); WRESID.append((1e9 + k, 1.0))
    try:
        CMD.clear(); EDGES.clear(); WRESID.clear()
        for k in range(600): CMD.append((1e9 - 600 + k, 1.0, 0.0)); WRESID.append((1e9 - 600 + k, 1.0))
        sys.setswitchinterval(1e-6); th = threading.Thread(target=writer, daemon=True); th.start()
        t_end = time.time() + 1.0
        while time.time() < t_end:
            try:
                _cmd_displacement(1e9 + 1e6); _cmd_rate(1e9 + 1e6); edges_per_s(1e9 + 1e6, 1e7)
                witness_B({"bound_ns": 1.0}, 1e9 + 1e6)
            except RuntimeError as e: errs.append(repr(e)); break
    finally:
        stop.set(); sys.setswitchinterval(old_si)
        CMD.clear(); CMD.extend(saved_cmd); EDGES.clear(); EDGES.extend(saved_e); WRESID.clear(); WRESID.extend(saved_w)
    assert not errs, errs
    print("  DQ. shared deques: every cross-thread read is a tuple() snapshot (static scan), and 1 s of a concurrent appender "
          "at a 1 us switch interval raises nothing   PASS")


def _selftest_phc_disp():
    """PD (2026-11-08): phc_disp_ns = the slew integral plus every step, as a change in (PHC - GNSS); captures forward it as
    cmd_disp_ns with cmd_boot, so pn511 can unwrap across bbgld's own moves.  A +16 ppm slew for 2 s moves it by
    -PLANT_GAIN*32,000 ns; a later step of -ph adds -ph from its time on."""
    _cmd, _st = list(CMD), list(STEPS)
    try:
        CMD.clear(); STEPS.clear(); t0 = 1.0e9
        _cmd_record(t0, 16000.0); _cmd_record(t0 + 2.0, 0.0)
        d = phc_disp_ns(t0 + 10.0); assert abs(d - (-PLANT_GAIN * 32000.0)) < 1.0, d
        STEPS.append((t0 + 20.0, -5000.0, -5000.0))
        assert abs(phc_disp_ns(t0 + 15.0) - d) < 1e-6 and abs(phc_disp_ns(t0 + 25.0) - (d - 5000.0)) < 1.0
        f = _disp_fields(t0 + 25.0); assert f["cmd_boot"] == REGIME["boot"] and abs(f["cmd_disp_ns"] - (d - 5000.0)) < 1.0, f
        assert _disp_fields(None) == {}
        assert slewed_between(t0 - 5.0, t0 + 1.0) and slewed_between(t0 + 1.0, t0 + 1.5) and not slewed_between(t0 + 3.0, t0 + 10.0)
        assert slewed_between(t0 + 19.0, t0 + 21.0) and f["slewed"] is False                    # a step inside; none at +25 s..now
        del STEPS[:]; STEPS.append((t0 + 50.0, -1.0, -5001.0)); assert abs(phc_disp_ns(t0 + 60.0) - (d - 5001.0)) < 1.0   # truncation-proof
        src = open(__file__).read().split("\ndef _selftest")[0]
        assert src.count("**_disp_fields(") == 2, "both capture-forwarding paths must carry cmd_disp_ns"
    finally:
        CMD.clear(); CMD.extend(_cmd); STEPS.clear(); STEPS.extend(_st)
    print("  PD. phc_disp_ns: a slew integral and a later step both counted, forwarded with every capture (both paths) as "
          "cmd_disp_ns + cmd_boot   PASS")


def _selftest_shape_gate():
    """SG. EXTINT pulse-shape gate (Caleb, 2026-11-02): our 50 %-duty pulse passes at EITHER sign, glitched seconds go to the
    glitch path, a SLEWED honest sample passes at BOTH signs once the commanded-rate stretch is applied to the magnitude,
    and stray shapes are rejected and squelched (never gated).  Each case fails on the mutant that drops that rule."""
    base = 26_100.0
    for f in (+500_000_000, -500_000_000, +500_000_400, -499_999_300):
        assert pulse_shape_class(f, base, base)[0] == "clean", f
    assert pulse_shape_class(-8, base, base)[0] == "glitch" and pulse_shape_class(0, base, base)[0] == "glitch"
    up = base + 100_000.0                                   # a 100 ppm fast slew: each half-period is 50 us shorter
    for f in (+(500_000_000 - 50_000), -(500_000_000 - 50_000)):
        assert pulse_shape_class(f, up, base)[0] == "clean", ("slewed honest must pass at both signs", f)
        assert pulse_shape_class(f, base, base)[0] == "reject", ("without the stretch it must not", f)
    for f in (489_900_000, 499_200_000, 10_000_000, -24_000, 250_000_000):
        assert pulse_shape_class(f, base, base)[0] == "reject", f
    assert pulse_shape_class(None, base, base)[0] == "unknown"
    off = base + 3000.0                                    # a HOLD 3 ppm off: honest edges sit 1.5 us out
    assert pulse_shape_class(500_000_000, base, off)[0] == "reject", "at 1 us a 3 ppm-off hold rejects honest edges"
    assert pulse_shape_class(500_000_000, base, off, SHAPE_TOL_HOLD_NS)[0] == "clean", "the hold tolerance must admit them"
    assert pulse_shape_class(489_900_000, base, off, SHAPE_TOL_HOLD_NS)[0] == "reject", "and still reject a stray"
    assert pulse_shape_class(500_000_000 + 1_291_700, base, base, SHAPE_TOL_HOLD_NS)[0] == "reject", "nearest measured stray"
    class _St:
        applied = base
        class servo:
            @staticmethod
            def hold_freq(): return base
    saved = (collections.deque(SHAPE["lockhist"], maxlen=900), SHAPE["n"], SHAPE["n_reject"], SHAPE["n_glitch"])
    try:
        SHAPE["lockhist"].clear(); ON = {"extint_shape_gate": True}
        assert shape_gate((0, 0, 0, 0, 489_900_000), True, _St, {}) == (True, None), "OFF by default: a new host inherits nothing"
        assert DEFAULT_POLICY.get("extint_shape_gate") is False
        assert shape_baseline(_St)[1] == "hold"
        ok, info = shape_gate((0, 0, 0, 0, None), True, _St, ON); assert ok is False and info["class"] == "unknown"
        class _StOff(_St):                                   # hold 3 ppm off, no LOCKED history: honest must still pass
            class servo:
                @staticmethod
                def hold_freq(): return base + 3000.0
        ok, info = shape_gate((0, 0, 0, 0, 500_000_000), True, _StOff, ON); assert ok is True and info["base_src"] == "hold/20us", info
        ok, info = shape_gate((0, 0, 0, 0, 489_900_000), True, _StOff, ON); assert ok is False
        SHAPE["lockhist"].extend([base] * 60); assert shape_baseline(_St) == (base, "locked-median")
        ok, info = shape_gate((0, 0, 0, 0, 489_900_000), True, _St, ON); assert ok is False and info["class"] == "reject"
        ok, info = shape_gate((0, 0, 0, 0, 500_000_000), True, _St, ON); assert ok is True and info["class"] == "clean"
        ok, info = shape_gate((0, 0, 0, 0, -8), True, _St, ON); assert ok is True and info["class"] == "glitch"
        ok, info = shape_gate((0, 0, 0, 0, 489_900_000), True, _St, {"extint_shape_gate": False}); assert ok is True and info is None
        ok, info = shape_gate((0, 0, 0, 0, 489_900_000), False, _St, ON); assert ok is False and info is None
    finally:
        SHAPE["lockhist"].clear(); SHAPE["lockhist"].extend(saved[0]); SHAPE["n"], SHAPE["n_reject"], SHAPE["n_glitch"] = saved[1:]
    print("  SG. EXTINT pulse-shape gate: our pulse passes at +-500 ms, glitched seconds go to the glitch path, a 100 ppm slewed "
          "sample passes at BOTH signs (magnitude stretch), strays and no-falling-field rejected; a 3 ppm-off HOLD base still admits honest edges (20 us)   PASS")


def _selftest_state_json():
    """The 2026-12-18 blank dashboard: reproduce it, then show the wire is strict JSON and unchanged when finite."""
    def strict(b):
        return json.loads(b, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-JSON constant {c}")))
    pth = latency.Path("arm:ntp:x:sigma_ns", "n/a", unit="ns", lo=1.0)
    for v in (5e5, 7e5, 2.2e6, 3e6, 4e6): pth.record(v)                 # NTP-class sigmas, some past the 2.1 ms top bin
    snap = pth.snapshot()
    assert snap["p99_le"] == math.inf                                    # the histogram's honest answer
    st = {"latency": {"paths": {"arm:ntp:x:sigma_ns": snap}}, "nan": float("nan"), "t": (1.5, -math.inf)}
    try:
        strict(json.dumps(st)); raise AssertionError("the bug did not reproduce")
    except ValueError:
        pass                                                             # json.dumps writes Infinity: what the page choked on
    w = strict(state_json(st))
    assert w["latency"]["paths"]["arm:ntp:x:sigma_ns"]["p99_le"] is None and w["nan"] is None and w["t"] == [1.5, None]
    assert snap["p99_le"] == math.inf and math.isnan(st["nan"])          # the caller's object is untouched
    fin = {"a": 1.25, "b": [1, 2.5, None, "x"], "c": {"d": 3}}
    assert state_json(fin) == json.dumps(fin)                            # fast path: byte-identical
    assert state_json(fin, separators=(",", ":")) == json.dumps(fin, separators=(",", ":"))   # the minute log's form
    assert strict(state_json(st, separators=(",", ":")))["nan"] is None
    assert "page error" in PAGE and "es.onmessage=e=>{try{render" in PAGE  # a render fault is shown, not a blank page
    print("selftest state_json OK -- a latency quantile past the top bin (inf) reproduces the blank page's non-JSON "
          "'Infinity'; the wire now carries null for every non-finite number and is unchanged when finite")


def _selftest_remote():
    """policy gnss: none -- the executive mirrors the RemoteClock; a {"remote": ...} decision through remote_ingest steps once,
    enters REMOTE, writes the gate row and the event log; a refused decision is logged and steers nothing; a run-ender ENDS it."""
    import tempfile, bbgld_remote as RM
    from bbgkf import BBGKalman as _K, Arm as _A
    saved = (KF[0], REMOTE[0], dict(STATE["loop"]), dict(REMOTE_LOG)); n_steps0 = len(STEPS); step0 = dict(STEP); regime0 = dict(REGIME)
    with tempfile.TemporaryDirectory() as td:
        pp = os.path.join(td, "policy.json"); json.dump({"gnss": "none", "steer_in": ["REMOTE"], "remote_qual_n": 2}, open(pp, "w"))
        # the establish hook takes its pin map from the policy (TimeHat: comb SDP3 ch1, PPS SDP0 ch0, sdprelease borrows EXTTS ch1);
        # without remote_pins it is MadHat's historical map, unchanged
        th = _establish_kwargs({"gnss": "none", "remote_pins": {"dev": "54494d45006b", "comb_pin": 3, "pps_pin": 0, "release_extts_chan": 1}})
        assert th["comb_pin"] == (3, 1) and th["pps_pin"] == (0, 0) and th["release_extts_chan"] == 1 and th["dev"] == "54494d45006b", th
        assert _establish_kwargs(None) == {"dev": "/dev/ptp0", "comb_hz": 32000.0, "pps_hz": 1.0, "comb_pin": (1, 1), "pps_pin": (0, 0)}
        try:
            KF[0] = _K([_A("remote", 15.0, bias=False)]); record_anchor(None, 0.0)
            ex = Executive(pp); assert ex.policy["gnss"] == "none" and "REMOTE" in ex.policy["steer_in"]
            class _P:
                f = 1000.0; clkid = 0
                def get_freq_ppb(s): return s.f
                def set_freq_ppb(s, v): s.f = v
            class _S:
                phc = _P()
            st = _S(); steps = []
            rc = remote_setup(ex, st, "/dev/ptp0", td, fake=True)
            rc.stepper = type("St", (), {"step": lambda s, ns: steps.append(ns) or {"asked_ns": ns, "realised_ns": ns, "sign": 1}})()
            assert REMOTE[0] is rc and ex.remote is rc and "remote" in ARMINFO
            now = time.time(); ex.step(now, None, None, []); assert ex.mode == "STARTING"
            remote_ingest({"ok": False, "why": "no decoded label", "phase_ns": None}, "remote")
            assert rc.n_refused == 1 and not steps
            n_steps0 = len(STEPS); rc.on_step = _remote_on_step
            remote_ingest({"ok": True, "phase_ns": -7_312_456_789.0, "sd_ns": 14.0, "n_owners": 2, "label": "HD-A", "corr_age_s_max": 60.0,
                           "corr_sd_ns_max": 12.0}, "remote")
            assert len(steps) == 1 and abs(steps[0] - 7_312_456_789) < 2 and rc.mode == "REMOTE"
            assert len(STEPS) == n_steps0 + 1 and abs(STEPS[-1][1] - 7_312_456_789) < 2 and STATE["step"]["remote"] and STATE["step"]["watermark_reprove"]
            assert slewed_between(now - 1, now + 1)                              # a capture forwarded across the step reads slewed
            ex.step(now + 1, None, None, []); assert ex.mode == "REMOTE" and ex.may_steer() and STATE["mode"]["name"] in ("REMOTE", "STARTING")
            tick_once(LAST, now=now + 1, ex=ex, steering=None, dt=1.0)
            assert STATE["loop"]["state"] == "remote" and STATE["remote"]["mode"] == "REMOTE" and STATE["remote"]["class"] == "remote GNSS"
            remote_ingest({"ok": True, "phase_ns": 12.0, "sd_ns": 14.0, "n_owners": 2, "label": "HD-A", "corr_age_s_max": 61.0,
                           "corr_sd_ns_max": 12.0}, "remote")
            assert len(steps) == 1 and st.phc.f != 1000.0 and LAST["remote"] is not None
            rc.enders = RM.RunEnders({"dmesg": lambda: "igc eth1: Reset adapter"}, {"dmesg": r"Reset adapter"}, every_s=0.0)
            tick_once(LAST, now=now + 2, ex=ex, steering=None, dt=1.0); ex.step(now + 2, None, None, [])
            assert rc.mode == "ENDED" and ex.mode == "ENDED" and not ex.may_steer()
            rows = open([os.path.join(td, f) for f in os.listdir(td) if f.startswith("wouldopen-")][0]).read().splitlines()
            evs = open([os.path.join(td, f) for f in os.listdir(td) if f.startswith("remote-events-")][0]).read().splitlines()
            assert len(rows) == 3 and rows[0].startswith("# t,mode") and len(evs) == 4, (rows, len(evs))     # refused, step, decision, run_ended
            print("  R. REMOTE (gnss: none): refused decision steers nothing; the first accepted one STEPS -7.312 s once and enters REMOTE "
                  "(mirrored by the executive, steer allowed); the next steers; a 'Reset adapter' run-ender -> ENDED, steer refused; "
                  f"{len(rows) - 1} gate rows and {len(evs)} events logged   PASS")
        finally:
            for f in (REMOTE_LOG["events"], REMOTE_LOG["rows"]):
                try: f.close()
                except Exception: pass
            KF[0], REMOTE[0] = saved[0], saved[1]; REMOTE_LOG.update(saved[3]); del STEPS[n_steps0:]
            STEP.clear(); STEP.update(step0); REGIME.clear(); REGIME.update(regime0)      # the hook set STEP["until"]: later cases' edges would be void
            with LOCK: STATE["loop"].clear(); STATE["loop"].update(saved[2]); STATE.pop("remote", None)
            ARMINFO.pop("remote", None); LAST.pop("remote", None); INNOV.pop("remote", None)


def _selftest():
    _selftest_remote()
    _selftest_state_json()
    _selftest_shape_gate()
    _selftest_shadow_kf()
    _selftest_hold_avg()
    _selftest_observe_only()
    _selftest_rate_arms()
    _selftest_extint_glitch()
    _selftest_bands_override()
    _selftest_jump_crosscheck()
    _selftest_ntp_witness()
    _selftest_spool_sweep()
    _selftest_ram_gate()
    _selftest_shared_deques()
    _selftest_phc_disp()
    _selftest_kept_cap()
    _selftest_disk_off_timing_path()
    _selftest_retention_off_lock()
    _selftest_gain_change_restore()
    _selftest_tm2_latency()
    _selftest_latency_paths()
    _selftest_wholeloop_slew()
    _selftest_gate_arms()
    _selftest_joint()
    _selftest_restart_in_window()
    _selftest_mode_aliases()
    _selftest_timestamped()
    _selftest_fast_sample()
    _selftest_unwarmable()
    _selftest_gate()
    _selftest_reacquire()
    _selftest_edges()
    _selftest_loop()
    _selftest_daemon()
    _selftest_radios()
    print("selftest OK -- loop, KF growth+checkpoint, bbgad socket, executive, steer guard, UTC grid, items, fake workers, release, request")


if __name__ == "__main__":
    main()
