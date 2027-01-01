#!/usr/bin/env python3
"""bbgad@signet -- the SigNetCorr arm: this clock's error against UTC via GPS, from its own PN511 observations and bbgnd's
SigNetCorr (GLOSSARY *SigClock*; docs/design/bbgnd-transmitter-filter.md; measured offline in
docs/measurements/2026-10-06-signetcorr-recovers-madhat-free-run.md).  The remote-GNSS clock class, live.

  in:  /SIGNET from the caster (outbound GET, like every connection a clock makes) -- one SigNetCorr per SigClock:
       theta (field-train phase mod 15.625 us, RELATIVE to the reference site), omega, sd, epoch.
       This clock's own pn511-obs log (the rows bbgad@pn511 writes), with the same causal eps smoothing bbgnd applies.
  out: per session and SigClock, an observation to bbgld's KF, in EXTINT's sign convention (PHC ahead => negative):
           c  = wrap(y - theta(t) - b)              this clock's error, mod the cell (measured: c = -EXTINT phase)
           z  = -c, unwrapped to the cell nearest the KF's own phase (the integer comes from the clock's holdover)
       plus health per SigClock and a per-session CSV for checking against EXTINT.
  b:   this clock's constant path term per SigClock RELATIVE to the reference site (geometry + delays).  LEARNED here while
       the clock is GNSS-good (executive STEADY/ACQUIRE, fresh EXTINT): circular median of wrap(y - theta + KF phase).
       It locates this clock relative to the reference, so it is NEVER published.  --b-seed may preload it (a test-only
       shortcut: bbgnd's private per-clock channel for b is not built).

SELF-DERIVED IS REFUSED (Survey, 2026-12-29; the lead's request).  A SigNetCorr from ONE clock that is THIS clock was built
from this clock's own PN511 alone: comparing it with the same PN511 adds nothing, yet it reads as an independent remote-GNSS
arm.  While LOCKED it agrees by construction (and would vote "no move" against a real phase move, the 11-01 failure); in this
clock's own holdover it is its own past mislabelled as remote GNSS.  The rule: n_clocks == 1 AND this clock had a GNSS-good
session observing that channel within bbgnd's recent span (RECENT_S) -> refused, health not-ok, nothing learned from it.
NOT the reference-site test it was first written as: bbgnd keeps the reference while it has ANY data in its 12 h window but
counts only RECENT contributors, so in the reference's own holdover a one-clock correction naming the reference site came
from the OTHER clock (2026-11-02/03, 14.3 h, NewHat's long holdover: genuine remote GNSS that the site test would refuse);
and the same circularity hits a NON-reference clock whose correction is its own alone (MadHat-only runs).  Bound: this
clock's "recent" is its own mode history, which is bbgnd's source too (heartbeat mode); if its observations never reached
bbgnd (exchange down) a genuine one-clock correction is refused while it was recently GNSS-good; and an arm started with no
history takes one-clock corrections until it records its first GNSS-good session (state persists across restarts).

OBSERVE-ONLY BY CONSTRUCTION: bbgld steers from EXTINT in STEADY and holds its integral in HOLDOVER; KF arms do not move the
PHC.  The arm declares a bias, which the KF warms while EXTINT is up (bbgkf: a SoOP arm's bias is observable only then).

    bbgad_signet.py --caster gt:2113 [--b-seed /etc/bbg/signet-b-seed.json]      bbgad_signet.py --selftest
"""
import argparse, collections, csv, json, math, os, socket, statistics, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rtcm1313 as R
from csvtail import tail_rows

VERSION = "2026-12-29-selfref"
# SELF-DERIVED (2026-12-29): bbgnd's n_clocks counts the clocks with observations of that channel in its last 16 slots
# (bbgnd.solve: sl >= keep[-1] - 15, 240 s slots), so a ONE-clock SigNetCorr is self-derived exactly when THIS clock's own
# GNSS-good observations of that channel fall inside that span.  One slot of margin.
RECENT_S = R.RECENT_S               # shared with bbgnd via rtcm1313 (Survey, 2027-01-02): (RECENT_SLOTS+1)*SLOT_S = 17*240
H = 15625.0
GPS_EPOCH_UNIX, GPS_UTC = 315964800, 18
GOOD = ("LOCKED", "ACQUIRING", "STEADY", "ACQUIRE")   # executive modes steering from GNSS (old names: bbgld before 06m)
LATEST = {}                    # sigclock -> decoded SigNetCorr + "rx"
# KF arm names.  "signet2" since 2026-10-06 17:4xZ: the first deployment (06g) fed bbgld's CHECKPOINTED KF observations
# mis-timed by 5-8 us (the KF phase was read 20-30 s late on a clock free-running at 260 ns/s), and the "signet:" arms'
# biases warmed to -6.5..-10 us.  New names start fresh; the old arms go stale and carry no weight.
ARM_PREFIX = "signet3"
UPSTREAM_EPS_SMOOTH_T = 1791721440.0   # 2026-10-11 12:24Z: bbgad@pn511 smooths eps itself from here (deploy/2026-10-11c)
SHARED_SD = 150.0        # ns: the per-session error common to one site's SigClocks (measured ~150 ns, 2026-10-06)   # signet2 was corrupted the same way by the receipt lag below (2026-10-06 17:5xZ)
LOCK = threading.Lock()


def wrap(v):
    return (v + H / 2) % H - H / 2


def circ_median(vals):
    """Robust centre of values known mod H: circular mean, then the median of deviations about it."""
    if not vals: return None
    import cmath
    m = cmath.phase(sum(cmath.exp(2j * math.pi * v / H) for v in vals)) / (2 * math.pi) * H
    return wrap(m + statistics.median(wrap(v - m) for v in vals))


def signet_reader(caster, mount):
    while True:
        try:
            h, p = caster.split(":"); s = socket.create_connection((h, int(p)), timeout=30)
            s.sendall(f"GET /{mount} HTTP/1.0\r\nUser-Agent: NTRIP bbgad-signet/{VERSION}\r\n\r\n".encode())
            head = s.recv(64)
            if not head.startswith(b"ICY 200") and not head.startswith(b"HTTP/1.1 200"):
                raise ConnectionError(f"no live /{mount} ({head[:20]!r})")
            buf = head.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in head else b""
            s.settimeout(120)
            while True:
                frames, used = R.parse_frames(buf); buf = buf[used:]
                for pl in frames:
                    d = R.sigcorr_decode(pl)
                    if d and d["kind"] == "SigNetCorr":
                        d["rx"] = time.time()
                        with LOCK: LATEST[d["sigclock"]] = d
                c = s.recv(4096)
                if not c: raise ConnectionError("caster closed /" + mount)
                buf += c
        except Exception as e:
            print(f"signet read: {type(e).__name__}: {e}; retry in 15 s", flush=True); time.sleep(15)


def theta_at(d, t_unix):
    t_e = d["epoch_gps_ns"] / 1e9 + GPS_EPOCH_UNIX - GPS_UTC
    dt = t_unix - t_e
    return d["theta_ns"] + d["omega_ns_s"] * dt, math.sqrt(d["sd_theta_ns"] ** 2 + (d["sd_omega_ns_s"] * dt) ** 2)


def bbgld_state(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as r: return json.load(r)
    except Exception:
        return None


class Arm:
    def __init__(self, state_path, b_seed=None, n_b=30, sigma_floor=300.0):
        self.path = state_path; self.n_b = n_b; self.floor = sigma_floor
        try: self.st = json.load(open(state_path))
        except (OSError, ValueError): self.st = {}
        self.st.setdefault("bhist", {}); self.st.setdefault("b", {}); self.st.setdefault("b_src", {})
        self.st.setdefault("self_good", {})       # sigclock -> t_session_start of this clock's last GNSS-good session observing it
        for k, v in (b_seed or {}).items():
            if k not in self.st["b"]:
                self.st["b"][k] = float(v); self.st["b_src"][k] = "seed"
        self.eps_hist = collections.deque(maxlen=15)

    def self_derived(self, d, sid, t_session):
        """-> why this SigNetCorr is built from this clock alone, or None.  Only a ONE-clock correction can be, and it is when
        this clock's own GNSS-good observations of the channel are inside bbgnd's recent span (so they are the one)."""
        if int(d.get("n_clocks") or 0) != 1: return None
        last = self.st["self_good"].get(sid)
        if last is None or t_session - last > RECENT_S: return None
        return (f"self-derived: from 1 clock while this clock's own GNSS-good {sid} observations are within bbgnd's recent span "
                f"(last {t_session - last:.0f} s ago, span {RECENT_S:.0f} s), so the one clock is this one")

    def save(self):
        tmp = self.path + ".tmp"; json.dump(self.st, open(tmp, "w")); os.replace(tmp, self.path)

    def smooth_y(self, row):
        """bbgnd's 'smooth' prep, causally: replace this session's own eps by the median of the previous 15 for placement.
        NOT for sessions from UPSTREAM_EPS_SMOOTH_T on: bbgad@pn511 then places with its own smoothed eps (smoothed_eps), and
        re-smoothing an already-smoothed eps adds its lag (~3.5 ppb, ~28 ns on ch33) instead of removing noise."""
        y = float(row["y_ns"]); e = float(row["eps_ppb"]); dt = (float(row["sU"]) - float(row["sA"])) / 2.048e6
        if float(row["t_session_start"]) >= UPSTREAM_EPS_SMOOTH_T: return y
        hist = list(self.eps_hist)
        e_sm = statistics.median(hist) if len(hist) >= 5 else e
        return y - (e - e_sm) * dt

    def session(self, rows, gstate, now=None):
        """rows: one session's detected rows (same slot).  gstate: bbgld /api/state.  -> list of (kind, payload) and log rows."""
        now = time.time() if now is None else now
        out, logs = [], []
        if not rows: return out, logs
        _mode = (gstate or {}).get("mode") or (gstate or {}).get("phase") or {}
        good = bool(gstate) and _mode.get("name") in GOOD and \
            ((gstate.get("loop") or {}).get("extint_age_s") or 99) < 5
        kf_now = (gstate or {}).get("clock", {}).get("phase_ns"); kf_f = (gstate or {}).get("clock", {}).get("freq_ppb") or 0.0
        t_state = (gstate or {}).get("t") or now
        execp = _mode.get("name")
        mode_good = bool(gstate) and execp in GOOD          # bbgnd's test for counting a clock's observations: MODE alone
        cand = []
        for r in rows:
            ch = int(r["channel"]); sid = f"ATSC{ch}-PN511"
            t_s = float(r["t_session_start"])
            if mode_good: self.st["self_good"][sid] = max(t_s, self.st["self_good"].get(sid, t_s))
            with LOCK: d = LATEST.get(sid)
            if d is None or now - d["rx"] > 300:
                out.append(("health", {"key": f"{ARM_PREFIX}:{sid}", "ok": False, "max_age_s": 900,
                                       "summary": f"{sid}: no fresh SigNetCorr from /SIGNET"})); continue
            selfd = self.self_derived(d, sid, t_s)
            if selfd:
                out.append(("health", {"key": f"{ARM_PREFIX}:{sid}", "ok": False, "max_age_s": 900,
                                       "summary": f"{sid}: SigNetCorr refused -- {selfd}"})); continue
            t_obs = float(r["t_session_start"]) + float(r["sU"]) / 2.048e6
            # the KF's phase AT THE OBSERVATION, not at processing time (2026-10-06, measured: MadHat free-running at ~260 ns/s
            # put a 20-30 s processing lag at 5-8 us -- half a cell).  ns/s == ppb.
            kf = None if kf_now is None else kf_now + kf_f * (t_obs - t_state)
            th, sd_th = theta_at(d, t_obs); y = self.smooth_y(r)
            if good and kf is not None:                        # learn b while GNSS-good: c is known (= -KF phase)
                h = self.st["bhist"].setdefault(sid, []); h.append(wrap(y - th + kf)); del h[:-self.n_b]
                if len(h) >= 5:
                    self.st["b"][sid] = circ_median(h); self.st["b_src"][sid] = f"live ({len(h)})"
            b = self.st["b"].get(sid)
            if b is None:
                out.append(("health", {"key": f"{ARM_PREFIX}:{sid}", "ok": False, "max_age_s": 900,
                                       "summary": f"{sid}: b not yet learned (needs GNSS-good sessions)"})); continue
            c = wrap(y - th - b); zf = -c
            z = zf if kf is None else zf + round((kf - zf) / H) * H
            cand.append((r, sid, d, th, y, b, c, z, kf, t_obs, sd_th))
        # SESSION CONSISTENCY (2026-10-06, measured live on MadHat): ch24 PN511 at FoB0 is bimodal -- an off-air echo ~6 us late
        # wins ~1/5 of sessions.  All SigClocks in one session see the SAME clock, so a channel > 2 us from the session's median
        # channel (each referred to the KF phase at its own time) is an echo or a bad fold: reported, not observed.
        dev = [x[7] - (x[8] or 0.0) for x in cand]            # each SigClock against the KF phase at its own time
        if len(cand) >= 3:
            m = statistics.median(dev); bad = [abs(dv - m) > 2000.0 for dv in dev]; why = "the session's other SigClocks"
        elif len(cand) == 2 and abs(dev[0] - dev[1]) > 2000.0 and cand[0][8] is not None:
            far = 0 if abs(dev[0]) > abs(dev[1]) else 1        # two that disagree: the KF phase breaks the tie
            bad = [i == far for i in range(2)]; m = dev[1 - far]; why = "the other SigClock (the KF phase broke the tie)"
        elif len(cand) == 1 and cand[0][8] is not None:
            bad = [abs(dev[0]) > 4000.0]; m = 0.0; why = "the KF phase (lone SigClock)"
        else:
            bad = [False] * len(cand); m = 0.0; why = ""
        for x, dv, bd in zip(cand, dev, bad):
            if bd:
                out.append(("health", {"key": f"{ARM_PREFIX}:{x[1]}", "ok": False, "max_age_s": 900,
                                       "summary": f"{x[1]}: dropped this session -- {dv - m:+.0f} ns from {why} (echo or bad fold)"}))
        cand = [x for x, bd in zip(cand, bad) if not bd]
        items = []
        for (r, sid, d, th, y, b, c, z, kf, t_obs, sd_th) in cand:
            # JOINT (2026-10-06): this session's SigClocks share its epoch-fit error, SHARED_SD (declared from the measured
            # ~150 ns per-session term), so they go to bbgld as ONE observation set; each item keeps only its own part.
            sig = max(150.0, math.hypot(sd_th, 200.0))
            arm = f"{ARM_PREFIX}:{sid}"
            out.append(("arm", {"name": arm, "sigma_ns": sig, "kind": f"SigNetCorr {sid} via {d['ref']} (remote GNSS)", "auth": "NONE",
                                "bias": True, "prior_sd_ns": 2000.0, "tx_q_ns2_s": 0.01,
                                # the arm-cell rule (2026-11-05): z is unwrapped to the cell nearest the KF's phase, so its
                                # integer is the KF's -- bbgld must not let it vote on a move of half a cell or more
                                "cell_ns": H, "integer_source": "kf"}))
            # TIMESTAMPED (bbgld 2026-10-06): z describes the clock at t_obs; bbgld relates it to now through its own frequency
            # and uncertainty (bbgkf.update age_s).  This replaced an arm-side extrapolation, a stopgap after a 25-40 s
            # receipt lag on MadHat's 260 ns/s free-run warmed the signet2 biases to -10 us.
            items.append({"arm": arm, "z_ns": z, "sigma_ns": sig, "t": now, "t_obs": t_obs})
            resid = None if kf is None else z - kf
            out.append(("health", {"key": arm, "ok": True, "max_age_s": 900,
                                   "summary": f"{sid}: z {z:+.0f} ns vs KF phase {kf if kf is None else round(kf)} ns "
                                              f"(resid {'-' if resid is None else f'{resid:+.0f}'} ns), b {b:+.0f} ({self.st['b_src'].get(sid)}), "
                                              f"SigNetCorr from {d['n_clocks']} clock(s), exec {execp}"}))
            logs.append({"t": round(now, 1), "t_obs": round(t_obs, 3), "slot240": r["slot240"], "sigclock": sid, "y_ns": round(y, 1), "theta_ns": round(th, 1),
                         "b_ns": round(b, 1), "b_src": self.st["b_src"].get(sid), "c_ns": round(c, 1), "z_ns": round(z, 1),
                         "kf_phase_ns": None if kf is None else round(kf, 1), "resid_ns": None if resid is None else round(resid, 1),
                         "exec": execp, "learning": int(good)})
        if items:
            out.append(("obsset", {"items": items, "shared_sd_ns": SHARED_SD}))
        for r in rows[:1]:
            self.eps_hist.append(float(r["eps_ppb"]))
        self.save()
        return out, logs


def follow(a, arm):
    """Tail the pn511-obs log; group rows by session (t_session_start); hand each completed session to the arm and its output to bbgld."""
    sock = [None]; announced = set()

    def send(m):
        for _ in range(2):
            try:
                if sock[0] is None:
                    sock[0] = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); sock[0].connect(a.sock)
                    sock[0].sendall((json.dumps({"hello": {"observer": "signet", "version": VERSION, "arms": []}}) + "\n").encode())
                    announced.clear()
                sock[0].sendall((json.dumps(m) + "\n").encode()); return
            except OSError:
                sock[0] = None
    pos = os.path.getsize(a.obs_log) if os.path.exists(a.obs_log) else 0      # live only: a backlog has no matching SigNetCorr
    header = next(csv.reader([open(a.obs_log).readline()])) if os.path.exists(a.obs_log) else None
    pending = collections.defaultdict(list); seen_t = {}
    # seed the eps history from the log's tail so smoothing starts warm
    if os.path.exists(a.obs_log):
        # the log's last 45 rows WITHOUT parsing the whole file (2026-11-06: the old list(csv.DictReader(...)) read ~44 MB
        # on NewHat at every start and left ~177 MB in swap); csvtail returns no rows while the header is still being written
        for r in tail_rows(a.obs_log, 45)[1]:
            if r.get("channel") == "19" and r.get("eps_ppb"): arm.eps_hist.append(float(r["eps_ppb"]))
    while True:
        try:
            size = os.path.getsize(a.obs_log)
            if size < pos: pos = 0; header = None
            if size > pos:
                with open(a.obs_log) as f:
                    f.seek(pos); chunk = f.read(size - pos)
                end = chunk.rfind("\n") + 1; pos += len(chunk[:end].encode())
                lines = chunk[:end].splitlines()
                if header is None and lines: header = next(csv.reader([lines[0]])); lines = lines[1:]
                for r in csv.reader(lines):
                    if not r: continue
                    d = dict(zip(header, r))
                    if d.get("detected") == "1" and d.get("epoch_ok", "1") in ("1", ""):
                        # grouped by SESSION, not by 240 s slot (2026-10-11): pn511 may now run several sessions per slot
                        key = d.get("t_session_start") or d["slot240"]
                        pending[key].append(d); seen_t[key] = time.time()
            for slot in [s for s, t in seen_t.items() if time.time() - t > 20]:
                rows = pending.pop(slot, []); seen_t.pop(slot)
                msgs, logs = arm.session(rows, bbgld_state(a.state_url))
                for kind, p in msgs:
                    if kind == "arm":
                        if p["name"] not in announced:
                            send({"hello": {"observer": "signet", "version": VERSION, "arms": [p]}}); announced.add(p["name"])
                    else:
                        send({kind: p})
                if logs and a.log:
                    fresh = not os.path.exists(a.log)
                    with open(a.log, "a", newline="") as f:
                        w = csv.DictWriter(f, fieldnames=list(logs[0])); fresh and w.writeheader()
                        for row in logs: w.writerow(row)
        except Exception as e:
            print(f"follow: {type(e).__name__}: {e}", flush=True)
        time.sleep(5)


def _selftest():
    import tempfile
    tmp = tempfile.mkdtemp(); arm = Arm(os.path.join(tmp, "st.json"))
    now = 1791300000.0; gps_ns = int((now - GPS_EPOCH_UNIX + GPS_UTC) * 1e9)
    b_true = {19: 5703.0, 24: -3015.0, 33: 5608.0}; th0 = {19: 1845.1, 24: 12973.0, 33: 8324.2}; om = {19: 92.58, 24: 78.96, 33: 22.79}
    for ch in b_true:
        LATEST[f"ATSC{ch}-PN511"] = {"kind": "SigNetCorr", "sigclock": f"ATSC{ch}-PN511", "epoch_gps_ns": gps_ns, "theta_ns": th0[ch],
                                     "omega_ns_s": om[ch], "sd_theta_ns": 150.0, "sd_omega_ns_s": 0.12, "n_clocks": 2, "ref": "FoB1",
                                     "rx": now}

    def rows_for(c_true, t, slot):
        out = []
        for ch in b_true:
            tt = t + 2.0 * ch / 19
            th = th0[ch] + om[ch] * (tt - now)
            out.append({"slot240": str(slot), "channel": str(ch), "t_session_start": repr(t), "sU": str(int(2.0 * ch / 19 * 2.048e6)),
                        "sA": "0", "eps_ppb": "500.0", "y_ns": repr((th + b_true[ch] + c_true) % H)})
        return out
    # GNSS-good: c = -EXTINT phase; KF phase ~ 12 ns -> learns b
    for k in range(8):
        msgs, _ = arm.session(rows_for(-12.0, now + 10 * k, 7000 + k), {"mode": {"name": "LOCKED"}, "loop": {"extint_age_s": 0.5},
                                                                     "clock": {"phase_ns": 12.0}}, now=now + 10 * k)
    assert all(abs(wrap(arm.st["b"][f"ATSC{c}-PN511"] - b_true[c])) < 1.0 for c in b_true), arm.st["b"]
    # OUTAGE: the clock is 1.65 ms ahead (EXTINT phase +1,650,123 ns); KF knows it to ~5 us; the arm must return z = EXTINT phase
    truth = 1_650_123.0
    # ...and the KF state is read 25 s AFTER the session while the clock runs at 260 ns/s: projection back to t_obs must hold
    msgs, logs = arm.session(rows_for(-truth, now + 100, 7100), {"t": now + 125, "mode": {"name": "CALIBRATING"}, "loop": {"extint_age_s": 0.5},
                                                                "clock": {"phase_ns": truth + 4000.0 + 260.0 * 25, "freq_ppb": 260.0}}, now=now + 125)
    obs_ = [it for k, p in msgs if k == "obsset" for it in p["items"]]; zs = [p["z_ns"] for p in obs_]
    assert [p["shared_sd_ns"] for k, p in msgs if k == "obsset"] == [SHARED_SD]          # ONE joint set per session
    # z is the clock AT t_obs (bbgld does the relating), and every observation carries its t_obs
    assert len(zs) == 3 and all(abs(z - truth) < 1.0 for z in zs), zs
    assert all(abs(p["t_obs"] - (now + 100 + 2.0 * ch / 19)) < 1e-6 for p, ch in zip(obs_, (19, 24, 33)))
    assert all(l["learning"] == 0 for l in logs), "must not learn b outside GNSS-good"
    # the ch24 ECHO (measured: ~6 us late in ~1/5 of FoB0 sessions) must be dropped, the other two kept
    rs = rows_for(-truth, now + 200, 7200)
    for r in rs:
        if r["channel"] == "24": r["y_ns"] = repr((float(r["y_ns"]) + 6000.0) % H)
    msgs, _ = arm.session(rs, {"t": now + 200, "mode": {"name": "CALIBRATING"}, "loop": {"extint_age_s": 0.5},
                               "clock": {"phase_ns": truth, "freq_ppb": 0.0}}, now=now + 200)
    obs = [it["arm"] for k, p in msgs if k == "obsset" for it in p["items"]]
    assert sorted(obs) == [f"{ARM_PREFIX}:ATSC19-PN511", f"{ARM_PREFIX}:ATSC33-PN511"], obs
    # ...and with only TWO SigClocks (ch33 undetected, as in live slot 7463783) the KF phase must break the tie
    rs2 = [r for r in rs if r["channel"] != "33"]
    msgs, _ = arm.session(rs2, {"t": now + 200, "mode": {"name": "CALIBRATING"}, "loop": {"extint_age_s": 0.5},
                                "clock": {"phase_ns": truth, "freq_ppb": 0.0}}, now=now + 200)
    obs2 = [it["arm"] for k, p in msgs if k == "obsset" for it in p["items"]]
    assert obs2 == [f"{ARM_PREFIX}:ATSC19-PN511"], obs2
    # SELF-DERIVED (2026-12-29).  The arm above has been GNSS-good with these one-clock corrections (n_clocks 1) and took them
    # while learning b; a FRESH arm seeded with b shows each case on its own:
    #   (1) LOCKED, n_clocks 1 -> refused (it is the one clock), health says why, no observation, nothing learned
    #   (2) the same clock 30 min into HOLDOVER, n_clocks 1 -> still refused (its good observations are still in bbgnd's span)
    #   (3) 2 h into HOLDOVER, n_clocks 1 -> TAKEN: the one clock is the other one (NewHat's 11-02/03 case, genuine remote GNSS)
    #   (4) LOCKED, n_clocks 2 -> taken (CONTROL)
    #   (5) a clock never GNSS-good on that channel (MadHat in a long holdover), n_clocks 1 -> taken
    def at(a_, nc, t_, mode):
        for ch in b_true: LATEST[f"ATSC{ch}-PN511"].update(n_clocks=nc, rx=t_)      # fresh, so only the self rule can refuse
        m_, _ = a_.session(rows_for(-12.0, t_, 7300 + int(t_) % 1000), {"t": t_, "mode": {"name": mode}, "loop": {"extint_age_s": 0.5},
                                                                       "clock": {"phase_ns": 12.0, "freq_ppb": 0.0}}, now=t_)
        return m_, [it for k, p in m_ if k == "obsset" for it in p["items"]]
    seed = {f"ATSC{c}-PN511": b_true[c] for c in b_true}
    me = Arm(os.path.join(tmp, "me.json"), b_seed=seed)
    T1 = now + 400
    m1, o1 = at(me, 1, T1, "LOCKED")
    hl = [p for k, p in m1 if k == "health"]
    assert not o1 and len(hl) == 3 and all(not p["ok"] and "self-derived" in p["summary"] for p in hl), hl
    assert not me.st["bhist"], "nothing may be learned from a self-derived correction"
    m2, o2 = at(me, 1, T1 + 1800, "HOLDOVER"); assert not o2, ("30 min into holdover its own observations are still the one", m2)
    m3, o3 = at(me, 1, T1 + 7200, "HOLDOVER"); assert len(o3) == 3, ("2 h into holdover the one clock is the OTHER", m3)
    m4, o4 = at(me, 2, T1 + 7300, "LOCKED"); assert len(o4) == 3, ("a two-clock correction is taken", m4)
    away = Arm(os.path.join(tmp, "away.json"), b_seed=seed)
    m5, o5 = at(away, 1, T1 + 7400, "HOLDOVER"); assert len(o5) == 3, ("never good here: the one clock is another", m5)
    assert json.load(open(os.path.join(tmp, "me.json")))["self_good"], "the self history must persist across a restart"
    for ch in b_true: LATEST[f"ATSC{ch}-PN511"]["n_clocks"] = 2
    print("self-derived OK -- a one-clock correction refused while this clock's own GNSS-good observations are in bbgnd's recent "
          "span (LOCKED, and 30 min into holdover; health says why, nothing learned), taken 2 h into holdover (the one clock is the "
          "other), taken from two clocks, taken by a clock never good on the channel; the history persists", flush=True)
    print(f"selftest OK -- b learned to <1 ns while GNSS-good; in a 1.65 ms free-run the arm returns the EXTINT-convention phase "
          f"to <1 ns with the cell integer taken from the KF and each observation timestamped at t_obs ({len(zs)} SigClocks); no learning outside GNSS-good; a 6 us echo on one "
          f"SigClock is dropped with three SigClocks and with two (the KF breaks the tie)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@signet -- SigNetCorr arm (observe-only)")
    ap.add_argument("--caster", default="gt:2113"); ap.add_argument("--mount", default="SIGNET")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--state-url", default="http://127.0.0.1:8787/api/state")
    ap.add_argument("--obs-log", default="/var/lib/bbgld/pn511-obs-v3.csv"); ap.add_argument("--state", default="/var/lib/bbgld/signet-state.json")
    ap.add_argument("--log", default="/var/lib/bbgld/signet-obs.csv"); ap.add_argument("--b-seed", default=None,
                    help="JSON {sigclock: b_ns} preloaded only where no b is known (test-only; never published)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); sys.exit(0)
    seed = json.load(open(a.b_seed)) if a.b_seed and os.path.exists(a.b_seed) else None
    arm = Arm(a.state, b_seed=seed)
    print(f"bbgad@signet {VERSION}: /{a.mount} from {a.caster}; obs {a.obs_log}; b {arm.st['b']} ({arm.st['b_src']})", flush=True)
    threading.Thread(target=signet_reader, args=(a.caster, a.mount), daemon=True).start()
    follow(a, arm)
