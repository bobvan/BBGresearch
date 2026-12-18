#!/usr/bin/env python3
"""bbgld_remote -- the REMOTE executive for a BBG clock with NO GNSS of its own (2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md, "The executive: a no-GNSS start".  Host policy `"gnss": "none"` puts
bbgld in this mode: no EXTINT, no TIM-TM2 reader; the phase-defining arm is `remote`, fed by bbgad@remote's decisions
({"remote": {...}} on the bbgad socket: bbgld_coldstart.decide's result for one capture set, accepted or refused).

MODES (mirrored into bbgld's Executive, so policy steer_in / lease_modes / survey_weight read them as any other):
  STARTING  -- pins established, waiting for the first ACCEPTED decision.  The PHC runs at the frequency it was found at.
  REMOTE    -- steering from remote GNSS through bbgnd's corrections (DECIDED Bob 2026-12-18: not LOCKED, which keeps its
               GLOSSARY meaning).  The class reported beside it is "remote GNSS".
  HOLDOVER  -- no accepted decision for remote_stale_s: frequency held (frequency-only steering holds by doing nothing).
  ENDED     -- a run-ender fired (dmesg link lost / Tx Unit Hang / Reset adapter stamped AFTER this run's start, lspci
               Mem-/BusMaster-, the PCI config vendor ID reading 0xffff, the PHC's clock_name changed or gone, carrier
               change, pin state moved, the Airspy left USB, get_throttled), or was already present when the run started:
               frequency held, nothing steered again, the reason logged.  bbgld detects and stops; it never repairs
               mid-run; recovery is a new cold start.

THE ONE STEP.  The first accepted decision whose |phase| exceeds step_above_ns is stepped out, ONCE per process:
  1. PREFLIGHT from sysfs (no ioctl): an EXTTS channel the release helper may borrow for each PEROUT pin, by the same
     rule sdprelease applies (a channel held by any OTHER pin is busy).  On TimeHat the harness owns EXTTS ch0 on SDP1 and
     bbgld cannot know that; without the preflight the sequence could stop with ONE pin released (Caleb): a correct end
     state with a dangerous interval.  A refusal here changes nothing.
  2. Log the would-open gate's KILL_N as asserted (TimeHat has no gate; the log is HAT item 10's record).  It stays
     asserted until remote_qual_n consecutive accepted post-step decisions pass the gate.
  3. RELEASE both PEROUTs, then STEP (Hardy): whether stepping an i226 with a PEROUT armed corrupts its output is one of
     PePPAR-Fix's open questions, so the pins sit released for the step itself and nothing reads them then.
  4. The step is RELATIVE (ADJ_SETOFFSET) by -phase, its sign MEASURED on this host with a 1 ms probe that is undone, and
     the delta realised is read back -- both against CLOCK_MONOTONIC, never CLOCK_REALTIME: the cold-start run's blind rule
     is that nothing on the clock under test forms PHC minus REALTIME.  Asked-versus-realised is logged.
  5. ESTABLISH (release + arm both pins, RULE 2), then the watermark is flagged for RE-PROOF from the RF (RULE 1).
  6. Every pre-step observation is DISCARDED (Caleb): the KF is re-anchored at zero phase with its rate kept, the
     qualification counter restarts, and nothing from before the step may justify an open gate.

STEERING, frequency-only, at most one adjfine write per accepted decision (decisions come every 30 s to 5 min; never a
1 Hz PI on a KF that is only predicting between them).  The KF's rate state is the phase rate UNDER THE APPLIED
FREQUENCY, so each write tells the KF the rate it just changed by (reanchor with x1 - g*df; the model has no control
input).  The write is f_new = f_applied + (rate + phase/tau)/g, the commanded change capped at remote_max_ppb, which
removes the phase over about remote_tau_s while cancelling the measured drift: a deadbeat on the KF, not a PI, because
the sample interval is irregular and long.  Within remote_slew_fast_above_ns the cap is the gentle one.

THE WOULD-OPEN LOG (Hardy, for HAT item 10): one row per second -- mode and class, the bias term |phase| + k·hypot(KF sd,
the corrections' own published sd) against the gate (the correction's sd is a bias and must not average down, Hardy), the
age of the observation that justifies it and the oldest correction's age (each against its own limit: no 1 Hz witness
here), the qualification counter, the six checks as columns, and a SIMULATED gate: enable takes effect at the next
flip-flop clock (SDP0's FALLING edge, at remote_gate_clk_phase_s in the second: 0.5 for an i210 PPS rising on the second,
0.0 for TimeHat's i226 rising at +500 ms), disable at once, a retriggerable 2 s one-shot, KILL_N asserted through any
step or re-arm.  A closure caused by bbgld's own lateness (no row for > 2 s) is logged apart from a failed check, with
gate_closed_at = last row + timeout, when the hardware would have closed, not when software noticed.

Pure where it can be: the clock, the pins, the probes and the logger are injected, so the selftest drives the whole
path on a simulated PHC.  Nothing here touches hardware except through the injected callables.

    python3 bbgld_remote.py --selftest
"""
import ctypes, glob, json, math, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

POLICY = {
    "remote_stale_s": 900.0,            # no accepted decision for this long -> HOLDOVER (three missed 5 min confirmations)
    "remote_tau_s": 300.0,              # phase removal time constant of the deadbeat (s): the phase decays as exp(-t/tau)
                                        # between decisions, so a 6 us start is under 100 ns after ~20 min (selftest 1)
    "remote_fast_tau_s": 60.0,          # above remote_slew_fast_above_ns: remove the phase over ~2 decision intervals (half per
                                        # interval, the rule the EXTINT slew found stable under a one-sample delay) ...
    "remote_max_ppb": 100000.0,         # ... capped at this slew OFFSET from the natural frequency (100 ppm: 80 ms in ~13 min)
    "remote_gentle_ppb": 2000.0,        # the cap inside remote_slew_fast_above_ns
    "remote_slew_fast_above_ns": 10000.0,
    "remote_qual_n": 3,                 # consecutive accepted decisions inside the gate before the simulated gate may open
    "remote_gate_ns": 100.0,            # HAT item 10's default bound (Bob, 10-20, for LOCKED; the no-GNSS class is not looser, Hardy)
    "remote_gate_k": 3.0,               # the bias term is |phase| + k * hypot(KF sd, the corrections' own published sd): a confident
                                        # filter fed by an uncertain bias must not open the gate (Hardy, 12-18)
    "remote_gate_clk_phase_s": 0.5,     # where in the second the gate's flip-flop clocks: SDP0's FALLING edge.  i210 PPS rising on the
                                        # second -> 0.5; TimeHat's i226 rising at +500 ms -> 0.0.  Set from the per-card edge fact; logged
    "remote_gate_timeout_s": 2.0,       # retriggerable one-shot: the gate closes this long after the LAST toggle
    "remote_obs_max_age_s": 900.0,      # the justifying observation's age limit (the no-GNSS freshness bound)
    "remote_corr_max_age_s": 900.0,     # the oldest correction's age limit
    "remote_sd_floor_ns": 15.0,         # a decision's sd is floored here (RF12's epoch-to-epoch scatter)
    "remote_pins": {"dev": "/dev/ptp0", "comb_pin": 1, "pps_pin": 0, "comb_hz": 32000.0, "pps_hz": 1.0},
    "remote_enders": {"iface": "eth1", "pci": None, "usb_serial": None, "every_s": 10.0},
}
CLASS = {"STARTING": "local holdover", "REMOTE": "remote GNSS", "HOLDOVER": "local holdover", "ENDED": "local holdover"}
G = 0.9945                               # ns/s of phase per ppb of adjfine (bbgld.PLANT_GAIN)
NS = 1e9


# ------------------------------------------------------------------ the pins: preflight from sysfs, release, establish
PF_NONE, PF_EXTTS, PF_PEROUT = 0, 1, 2


def read_pins_sysfs(dev):
    """{pin: (func, chan)} and n_external_timestamps from /sys/class/ptp/<name>/.  Driver state, not hardware (RULE 1)."""
    name = os.path.basename(os.path.realpath(dev)) if dev.startswith("/dev/") else dev
    base = f"/sys/class/ptp/{name}"
    table = {}
    for p in sorted(glob.glob(f"{base}/pins/*")):
        try:
            f, c = open(p).read().split()[:2]; table[int(re.sub(r"\D", "", os.path.basename(p)) or 0)] = (int(f), int(c))
        except Exception:
            pass
    try: n_ext = int(open(f"{base}/n_external_timestamps").read())
    except Exception: n_ext = 2
    return table, n_ext


def preflight_release(table, n_ext, pins):
    """sdprelease's rule, applied BEFORE anything is released, for EVERY pin we will release: an EXTTS channel is busy if
    any OTHER pin holds it.  -> {pin: chan} or raises with the holders named.  Pure."""
    out = {}
    for pin in sorted(set(pins)):
        busy = {chan: p for p, (f, chan) in table.items() if f == PF_EXTTS and p != pin}
        free = [c for c in range(n_ext) if c not in busy]
        if not free:
            raise RuntimeError(f"no free EXTTS channel to release SDP{pin}: " + ", ".join(f"ch{c} is SDP{p}'s" for c, p in sorted(busy.items()))
                               + " -- nothing released")
        out[pin] = free[0]
    return out


def release_pins(dev, chans, tools_dir, sudo=True, run=subprocess.run):
    """Release each pin through tools/sdprelease.py with the preflighted channel.  Stops at the first refusal."""
    rel = os.path.join(tools_dir, "sdprelease.py"); out = []
    for pin, chan in sorted(chans.items()):
        cmd = (["sudo"] if sudo else []) + [sys.executable, rel, dev, "--pin", str(pin), "--extts-chan", str(chan)]
        p = run(cmd, capture_output=True, text=True)
        out.append({"pin": pin, "chan": chan, "rc": p.returncode, "out": (p.stdout + p.stderr)[-400:]})
        if p.returncode != 0:
            raise RuntimeError(f"sdprelease refused SDP{pin} (rc {p.returncode}); released so far {[o['pin'] for o in out[:-1]]}: {out[-1]['out']}")
    return out


# ------------------------------------------------------------------ the blind step: PHC against MONOTONIC only
class BlindStepper:
    """Relative PHC steps verified against CLOCK_MONOTONIC.  phc: an object with .clkid and ._adjoffset_raw(ns) (tm2servo.Phc).
    The sign of ADJ_SETOFFSET is a property of the KERNEL (plain on 6.18, inverted on older ones): measured once with a
    probe that is undone, never assumed.  Nothing here reads CLOCK_REALTIME."""
    sign = None

    def __init__(self, phc, gettime=None):
        self.phc = phc
        self._gettime = gettime or self._libc_gettime

    @staticmethod
    def _libc_gettime(clkid):
        from tm2servo import _libc, Timespec
        ts = Timespec(); _libc.clock_gettime(clkid, ctypes.byref(ts)); return ts.tv_sec * 10 ** 9 + ts.tv_nsec

    def phc_minus_mono(self):
        a = self._gettime(1); p = self._gettime(self.phc.clkid); b = self._gettime(1)      # CLOCK_MONOTONIC = 1
        return p - (a + b) // 2

    def measure_sign(self, probe_ns=1_000_000):
        d0 = self.phc_minus_mono(); self.phc._adjoffset_raw(probe_ns); d1 = self.phc_minus_mono(); self.phc._adjoffset_raw(-probe_ns)
        moved = d1 - d0
        if abs(moved - probe_ns) < probe_ns // 4: return +1
        if abs(moved + probe_ns) < probe_ns // 4: return -1
        raise RuntimeError(f"ADJ_SETOFFSET sign probe inconclusive: asked {probe_ns:+d} ns, moved {moved:+d} ns")

    def step(self, ns):
        """Step by ns (positive = PHC forward).  -> {'asked', 'realised', 'sign'}; raises if the realised step is off by > 1/4."""
        if BlindStepper.sign is None: BlindStepper.sign = self.measure_sign()
        d0 = self.phc_minus_mono(); self.phc._adjoffset_raw(BlindStepper.sign * int(ns)); moved = self.phc_minus_mono() - d0
        if abs(ns) >= 400_000 and abs(moved - ns) > abs(ns) // 4:
            raise RuntimeError(f"step asked {ns:+d} ns, PHC moved {moved:+d} ns against MONOTONIC: refusing to continue")
        return {"asked_ns": int(ns), "realised_ns": int(moved), "sign": BlindStepper.sign}


# ------------------------------------------------------------------ run-enders
CHANGE_ENDS = ("carrier_changes", "pins", "usb", "pci", "pci_vendor", "clock_name")


class RunEnders:
    """Each probe returns a STATE string (or raises); a probe whose state CHANGES from its baseline (CHANGE_ENDS), or matches a
    fatal pattern, ends the run.  probes: {name: callable()}; fatal: {name: regex matched against the state}.  Polled every
    every_s, and ONCE AT START by the owner (a fatal already present refuses the run).  A probe that raises is a WARNING
    (logged through `warn`), never silently a non-fatal state: a permissions problem would otherwise disarm an ender."""
    def __init__(self, probes, fatal=None, every_s=10.0, warn=None):
        self.probes, self.fatal, self.every_s = dict(probes), dict(fatal or {}), every_s
        self.baseline, self.last_poll, self.last = {}, None, {}
        self.warn = warn or (lambda s: None); self.warned = set()

    def poll(self, now, force=False):
        """-> (reason or None, states)."""
        if not force and self.last_poll is not None and now - self.last_poll < self.every_s: return None, self.last
        self.last_poll = now; states = {}
        for name, fn in self.probes.items():
            try: states[name] = str(fn())
            except Exception as e:
                states[name] = f"probe error: {type(e).__name__}: {e}"
                if name not in self.warned:
                    self.warned.add(name); self.warn(f"run-ender probe {name} FAILED ({states[name]}): this ender is DISARMED until it reads")
        self.last = states
        for name, st in states.items():
            pat = self.fatal.get(name)
            if pat and re.search(pat, st): return f"{name}: {st[:160]}", states
            if st.startswith("probe error"): continue
            if name not in self.baseline: self.baseline[name] = st
            elif st != self.baseline[name] and name in CHANGE_ENDS:
                return f"{name} changed: {self.baseline[name][:80]!r} -> {st[:80]!r}", states
        return None, states


_ISO = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:[.,](\d+))?([+-]\d{2}:?\d{2}|Z)?")


def dmesg_line_time(line):
    """The epoch time of a `dmesg --time-format iso` line, or None."""
    import datetime
    m = _ISO.match(line)
    if not m: return None
    s = m.group(1) + ("." + m.group(2)[:6] if m.group(2) else "")
    tz = m.group(3) or "+00:00"
    if tz == "Z": tz = "+00:00"
    if ":" not in tz: tz = tz[:3] + ":" + tz[3:]
    try: return datetime.datetime.fromisoformat(s + tz).timestamp()
    except ValueError: return None


def dmesg_recent(lines, run_start, pattern=r"link lost|Tx Unit Hang|Reset adapter"):
    """The last matching line stamped AT OR AFTER run_start, else 'clean'.  A stale 'link lost' from before this run (the ring
    keeps it) must not end a fresh run (Hardy); an unstamped matching line is reported, since its age is unknown."""
    hits = []
    for l in lines:
        if not re.search(pattern, l, re.I): continue
        t = dmesg_line_time(l)
        if t is None or t >= run_start: hits.append(l)
    return hits[-1] if hits else "clean"


def host_probes(cfg, dev, run_start):
    """The real probes for a Pi host (thin reads; an exception is reported by RunEnders as a probe error and warned once).
    run_start: epoch time this run began; dmesg lines before it do not count."""
    iface = cfg.get("iface", "eth1")
    def dmesg():
        p = subprocess.run(["dmesg", "--time-format", "iso"], capture_output=True, text=True, timeout=5)
        if p.returncode != 0: raise RuntimeError(f"dmesg rc {p.returncode}: {p.stderr.strip()[:80]}")
        return dmesg_recent(p.stdout.splitlines()[-2000:], run_start)
    def carrier(): return open(f"/sys/class/net/{iface}/carrier_changes").read().strip()
    def pins():
        t, _ = read_pins_sysfs(dev); return " ".join(f"{p}:{f}/{c}" for p, (f, c) in sorted(t.items()))
    def pci():
        if not cfg.get("pci"): return "n/a"
        p = subprocess.run(["lspci", "-vv", "-s", cfg["pci"]], capture_output=True, text=True, timeout=5)
        m = re.search(r"Control:.*?(Mem[+-]).*?(BusMaster[+-])", p.stdout, re.S)
        return f"{m.group(1)} {m.group(2)}" if m else "no Control line"
    def pci_vendor():
        # the strongest no-root read for a dead link (Hardy): the config space's vendor ID reads 0xffff
        if not cfg.get("pci"): return "n/a"
        addr = cfg["pci"] if cfg["pci"].count(":") == 2 else "0000:" + cfg["pci"]
        with open(f"/sys/bus/pci/devices/{addr}/config", "rb") as f: b = f.read(2)
        return f"vendor 0x{int.from_bytes(b, 'little'):04x}"
    def clock_name():
        name = os.path.basename(os.path.realpath(dev)) if dev.startswith("/dev/") else dev
        return open(f"/sys/class/ptp/{name}/clock_name").read().strip()      # the PHC can vanish while the netdev stays
    def usb():
        if not cfg.get("usb_serial"): return "n/a"
        for s in glob.glob("/sys/bus/usb/devices/*/serial"):
            try:
                if open(s).read().strip().endswith(str(cfg["usb_serial"])): return "present"
            except OSError: pass
        return "ABSENT"
    def throttled():
        p = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5)
        return p.stdout.strip() or "n/a"
    return ({"dmesg": dmesg, "carrier_changes": carrier, "pins": pins, "pci": pci, "pci_vendor": pci_vendor, "clock_name": clock_name,
             "usb": usb, "throttled": throttled},
            {"dmesg": r"link lost|Tx Unit Hang|Reset adapter", "pci": r"Mem-|BusMaster-", "pci_vendor": r"0xffff", "usb": r"ABSENT",
             "throttled": r"0x[0-9a-f]*[1-9a-f]"})


# ------------------------------------------------------------------ the executive
class RemoteClock:
    """kf: a BBGKalman whose phase-defining arm is `remote` (bias=False).  phc: set_freq_ppb/get_freq_ppb and a stepper
    (BlindStepper or a fake with .step(ns)).  establish: callable -> dict (bbgld's ESTABLISH[0]).  release: callable(chans)
    -> list.  pins_reader: callable(dev) -> (table, n_ext).  log: callable(str).  Every decision and every second's gate
    row goes through `events` (a callable taking a dict) for the would-open log."""
    def __init__(self, kf, phc, stepper, establish, release, pins_reader, policy, log, events=None, now=None, enders=None):
        self.kf, self.phc, self.stepper, self.establish, self.release, self.pins_reader = kf, phc, stepper, establish, release, pins_reader
        self.policy, self.log, self.events = policy, log, (events or (lambda d: None))
        now = time.time() if now is None else now
        self.mode, self.since, self.reason = "STARTING", now, "no GNSS: waiting for the first accepted remote decision"
        self.f_applied = None                       # the adjfine in force (ppb); read once from the PHC on first use
        self.steps, self.step_rec, self.qual, self.kill_n = 0, None, 0, True
        self.last_ok_t, self.last_obs_t, self.last_corr_age, self.last_corr_sd = None, None, None, None
        self.n_ok = self.n_refused = 0
        self.last_decision = None
        self.enders = enders
        self.gate = {"open": False, "pending_since": None, "closures": 0, "late_closures": 0, "last_row_t": None, "closed_at": None}
        self.log(f"would-open gate model: {self._p('remote_gate_ns'):.0f} ns at k = {self._p('remote_gate_k'):.1f} (bias includes the "
                 f"corrections' sd), clocks at +{self._p('remote_gate_clk_phase_s'):.1f} s in the second, timeout {self._p('remote_gate_timeout_s'):.1f} s")
        if self.enders is not None:
            why, states = self.enders.poll(now, force=True)                     # a fatal already present refuses the run (Hardy)
            if why:
                self._go("ENDED", f"run-ender present at START: {why}", now)
                self.events({"event": "run_ended", "t": now, "why": why, "states": states, "at_start": True})

    def _p(self, k): return self.policy.get(k, POLICY[k])

    def _go(self, mode, reason, now):
        if mode != self.mode:
            self.log(f"remote executive: {self.mode} -> {mode}: {reason}")
            self.mode, self.since, self.reason = mode, now, reason

    def _f(self):
        if self.f_applied is None: self.f_applied = float(self.phc.get_freq_ppb())
        return self.f_applied

    # ---- the decision
    def on_decision(self, d, now):
        """d: bbgad@remote's message.  -> event dict (logged by the caller too)."""
        ev = {"event": "decision", "t": now, "ok": bool(d.get("ok")), "why": d.get("why"), "mode_before": self.mode}
        self.last_decision = d
        if not d.get("ok"):
            self.n_refused += 1; ev["event"] = "refused"; self.events(ev); return ev
        if self.mode == "ENDED":
            ev.update(event="ignored", why=f"run ended: {self.reason}"); self.events(ev); return ev
        ph = float(d["phase_ns"]); sd = max(float(d.get("sd_ns") or 0.0), self._p("remote_sd_floor_ns"))
        self.n_ok += 1; self.last_ok_t = now
        self.last_obs_t = now if d.get("t_obs") is None else float(d["t_obs"])
        self.last_corr_age = d.get("corr_age_s_max")
        self.last_corr_sd = d.get("corr_sd_ns_max")          # the corrections' own published sd: a BIAS, it does not average down
        ev.update(phase_ns=ph, sd_ns=sd, owners=d.get("n_owners"), label=d.get("label"), corr_sd_ns=self.last_corr_sd)
        pol_step = self.policy.get("step_allowed", True)
        if self.steps == 0 and pol_step and abs(ph) > float(self.policy.get("step_above_ns", 50e6)):
            try:
                ev["step"] = self.one_step(ph, sd, now)
            except Exception as e:
                ev.update(event="step_failed", error=f"{type(e).__name__}: {e}")
                self.log(f"REMOTE STEP FAILED: {ev['error']} -- the clock is NOT trustworthy; frequency held")
                self._go("HOLDOVER", f"step failed: {ev['error']}", now); self.events(ev); return ev
            self._go("REMOTE", f"stepped {-ph/1e6:+.3f} ms on the first accepted decision ({d.get('label')}, {d.get('n_owners')} owners)", now)
            self.events(ev); return ev
        if self.mode == "STARTING":
            self.kf.reanchor(ph, self.kf.x[1], sd, math.sqrt(max(self.kf.P[1][1], 1.0)))
            self._go("REMOTE", f"first accepted decision inside the step band ({ph:+.0f} ns)", now)
            ev["innov_ns"] = 0.0
        else:
            y, S = self.kf.update("remote", ph, sd)
            ev.update(innov_ns=float(y), innov_sd_ns=float(S))
            if self.mode == "HOLDOVER": self._go("REMOTE", "accepted decision returned", now)
        ev["steer"] = self.steer(now)
        inside = self.bias_term() <= self._p("remote_gate_ns")
        self.qual = self.qual + 1 if inside else 0
        if self.kill_n and self.qual >= int(self._p("remote_qual_n")):
            self.kill_n = False; self.log(f"would-open: KILL_N released after {self.qual} qualifying decisions (simulated; no gate on this host)")
        ev["qual"] = self.qual
        self.events(ev); return ev

    def one_step(self, ph, sd, now):
        pins = self._p("remote_pins"); dev = pins["dev"]
        table, n_ext = self.pins_reader(dev)
        chans = preflight_release(table, n_ext, [pins["comb_pin"], pins["pps_pin"]])         # 1. refuses before anything moves
        self.kill_n = True; self.qual = 0
        self.log(f"would-open: KILL_N asserted for the step (simulated); pins before: {table}; release channels {chans}")
        rel = self.release(chans)                                                             # 3. release both ...
        st = self.stepper.step(-int(round(ph)))                                               # 4. ... then step, MONOTONIC-verified
        self.log(f"REMOTE STEP {st['realised_ns']/1e6:+.3f} ms realised ({st['asked_ns']/1e6:+.3f} ms asked, sign {st['sign']:+d})")
        est, err = None, None
        try: est = self.establish()                                                           # 5. establish, then re-prove (RULE 1)
        except Exception as e: err = f"{type(e).__name__}: {e}"
        self.steps += 1
        self.kf.reanchor(0.0, self.kf.x[1], max(sd, 50.0), math.sqrt(max(self.kf.P[1][1], 100.0)))   # 6. pre-step discarded
        self.step_rec = {"t": now, "asked_ns": st["asked_ns"], "realised_ns": st["realised_ns"], "sign": st["sign"],
                         "released": rel, "established": est is not None, "establish_error": err, "watermark_reprove": True,
                         "pre_step_phase_ns": ph, "pre_step_sd_ns": sd}
        self.log("pins " + (f"RE-ESTABLISHED {est.get('pins_readback') if isinstance(est, dict) else ''}" if err is None else f"NOT re-established: {err}")
                 + " -- the watermark must be RE-PROVED FROM THE RF (RULE 1); every pre-step observation is discarded")
        return self.step_rec

    def steer(self, now):
        """One adjfine write from the KF.  f_nat = the frequency at which the phase would stand still (applied + measured
        rate / g); the slew term removes the phase over tau (the fast tau above remote_slew_fast_above_ns, capped at
        remote_max_ppb) and is recomputed FROM f_nat every decision, so the cap bounds the total offset and the next decision
        can cancel it whole.  The first build capped the CHANGE per decision: offsets stacked 100 ppm per decision and the
        unwind could not keep up (selftest 3 read 1.4 ms after 20 min)."""
        x0, x1 = float(self.kf.x[0]), float(self.kf.x[1])
        f = self._f()
        f_nat = f + x1 / G                                                   # positive rate (phase growing) -> raise f
        fast = abs(x0) > self._p("remote_slew_fast_above_ns")
        tau = self._p("remote_fast_tau_s") if fast else self._p("remote_tau_s")
        cap = self._p("remote_max_ppb") if fast else self._p("remote_gentle_ppb")
        want = (x0 / tau) / G
        slew = max(-cap, min(cap, want))
        f_new = f_nat + slew; df = f_new - f
        self.phc.set_freq_ppb(f_new); self.f_applied = f_new
        self.kf.reanchor(x0, x1 - G * df, math.sqrt(max(self.kf.P[0][0], 1.0)), math.sqrt(max(self.kf.P[1][1], 1.0)))
        return {"f_applied_ppb": f_new, "f_nat_ppb": f_nat, "slew_ppb": slew, "df_ppb": df, "wanted_ppb": want, "capped": slew != want,
                "fast": fast, "kf_phase_ns": x0, "kf_rate_ns_s": x1}

    # ---- every second
    def tick(self, now, dt=None):
        """Predict, age out, poll the run-enders, write the would-open row.  -> the row."""
        if dt: self.kf.predict(dt)
        if self.enders is not None and self.mode != "ENDED":
            why, states = self.enders.poll(now)
            if why:
                self._go("ENDED", f"run-ender {why}", now); self.kill_n = True
                self.events({"event": "run_ended", "t": now, "why": why, "states": states})
        if self.mode == "REMOTE" and self.last_ok_t is not None and now - self.last_ok_t > self._p("remote_stale_s"):
            self._go("HOLDOVER", f"no accepted decision for {now - self.last_ok_t:.0f} s", now); self.qual = 0; self.kill_n = True
        return self.would_open_row(now)

    def bias_term(self):
        """|phase| + k * hypot(KF phase sd, the corrections' own sd).  With no correction sd known the term is infinite: the gate
        cannot open on a bias whose uncertainty was never stated."""
        sd = math.sqrt(max(float(self.kf.P[0][0]), 0.0))
        if self.last_corr_sd is None: return math.inf
        return abs(float(self.kf.x[0])) + self._p("remote_gate_k") * math.hypot(sd, float(self.last_corr_sd))

    def would_open_row(self, now):
        sd = math.sqrt(max(float(self.kf.P[0][0]), 0.0)); ph = float(self.kf.x[0]); bt = self.bias_term()
        obs_age = None if self.last_obs_t is None else now - self.last_obs_t
        checks = {"mode": self.mode == "REMOTE", "bias": bt <= self._p("remote_gate_ns"),
                  "obs_age": obs_age is not None and obs_age <= self._p("remote_obs_max_age_s"),
                  "corr_age": self.last_corr_age is not None and self.last_corr_age <= self._p("remote_corr_max_age_s"),
                  "qual": self.qual >= int(self._p("remote_qual_n")), "kill_n": not self.kill_n}
        want_open = all(checks.values())
        g = self.gate; tmo = self._p("remote_gate_timeout_s"); clk = self._p("remote_gate_clk_phase_s")
        late = g["last_row_t"] is not None and now - g["last_row_t"] > tmo
        if late and g["open"]:
            # our own lateness: a RETRIGGERABLE one-shot closed at last toggle + timeout, not when software noticed (Hardy)
            g["open"] = False; g["pending_since"] = None; g["late_closures"] += 1; g["closed_at"] = g["last_row_t"] + tmo
        elif not want_open and g["open"]:
            g["open"] = False; g["pending_since"] = None; g["closures"] += 1; g["closed_at"] = now      # a failed check: disable at once
        elif want_open and not g["open"]:
            if g["pending_since"] is None: g["pending_since"] = now
            else:
                edge = math.floor(g["pending_since"] - clk) + 1 + clk                             # the first flip-flop clock after the pass
                if now >= edge:                                                                   # (opened_at is the EDGE, not this row)
                    g["open"] = True; g["pending_since"] = None; g["opened_at"] = edge
        elif not want_open: g["pending_since"] = None
        g["last_row_t"] = now
        row = {"t": now, "mode": self.mode, "class": CLASS.get(self.mode, "?"), "phase_ns": ph, "sd_ns": sd, "corr_sd_ns": self.last_corr_sd,
               "bias_plus_ksd_ns": (None if bt == math.inf else bt), "gate_ns": self._p("remote_gate_ns"),
               "obs_age_s": obs_age, "corr_age_s": self.last_corr_age, "qual": self.qual, "kill_n": self.kill_n,
               "checks": checks, "gate_open": g["open"], "gate_closures": g["closures"], "gate_late_closures": g["late_closures"],
               "gate_opened_at": g.get("opened_at"), "gate_closed_at": g["closed_at"], "steps": self.steps, "f_applied_ppb": self.f_applied}
        for k, v in checks.items(): row["chk_" + k] = v
        return row

    def snapshot(self):
        return {"mode": self.mode, "class": CLASS.get(self.mode, "?"), "since": self.since, "reason": self.reason, "steps": self.steps,
                "step": self.step_rec, "qual": self.qual, "kill_n": self.kill_n, "n_ok": self.n_ok, "n_refused": self.n_refused,
                "last_ok_t": self.last_ok_t, "f_applied_ppb": self.f_applied, "gate": dict(self.gate), "enders": (self.enders.last if self.enders else None)}


ROW_COLS = ("t", "mode", "class", "phase_ns", "sd_ns", "corr_sd_ns", "bias_plus_ksd_ns", "gate_ns", "obs_age_s", "corr_age_s", "qual", "kill_n",
            "chk_mode", "chk_bias", "chk_obs_age", "chk_corr_age", "chk_qual", "chk_kill_n",
            "gate_open", "gate_closures", "gate_late_closures", "gate_opened_at", "gate_closed_at", "steps", "f_applied_ppb")


def row_csv(r):
    def f(v):
        if v is None: return ""
        if isinstance(v, bool): return "1" if v else "0"
        if isinstance(v, float): return f"{v:.3f}"
        return str(v)
    return ",".join(f(r.get(c)) for c in ROW_COLS)


# ------------------------------------------------------------------ selftest
def _selftest():
    import random
    from bbgkf import BBGKalman, Arm
    rng = random.Random(1218); logs = []; evs = []
    log = logs.append
    # a simulated PHC: true phase (PHC - GPS, ns) integrates D - g*f; a drift the controller must find
    class Sim:
        def __init__(self, phase, f0, drift):
            self.phase, self.f, self.drift, self.writes, self.steps = phase, f0, drift, [], []
            self.clkid = 99
        def get_freq_ppb(self): return self.f
        def set_freq_ppb(self, v): self.f = v; self.writes.append(v)
        def advance(self, dt): self.phase += (self.drift - G * self.f) * dt
        class _St:
            def __init__(s, sim): s.sim = sim
            def step(s, ns): s.sim.phase += ns; s.sim.steps.append(ns); return {"asked_ns": ns, "realised_ns": ns + 3, "sign": 1}
    T0 = 1_800_000_000.0
    pins_ok = ({0: (2, 0), 1: (2, 1), 2: (0, 0), 3: (0, 0)}, 2)
    calls = {"rel": [], "est": 0}
    def release(ch): calls["rel"].append(ch); return [{"pin": p, "chan": c, "rc": 0} for p, c in ch.items()]
    def establish(): calls["est"] += 1; return {"pins_readback": "fake"}
    def decision(ph_true, sd, ok=True, t_obs=None, corr_age=60.0, **kw):
        d = {"ok": ok, "phase_ns": ph_true + rng.gauss(0, sd), "sd_ns": sd, "n_owners": 2, "label": "HD-A", "corr_age_s_max": corr_age,
             "corr_sd_ns_max": 10.0, "t_obs": t_obs}
        d.update(kw); return d
    # --- 1. cold start: PHC 7.3 s off, drift +40 ppb unknown, decisions every 30 s with 15 ns sd
    sim = Sim(-7_312_456_789.0, 27_800.0, 27_840.0)                       # natural drift 27,840 ns/s; found at 27,800 -> +12 ns/s residual (g)
    kf = BBGKalman([Arm("remote", 15.0, bias=False)])
    rc = RemoteClock(kf, sim, Sim._St(sim), establish, release, lambda dev: pins_ok, dict(POLICY, step_above_ns=50e6, step_allowed=True),
                     log, evs.append, now=T0)
    now = T0; rows = []
    assert rc.mode == "STARTING" and rc.tick(now)["class"] == "local holdover"
    e = rc.on_decision(decision(sim.phase, 15.0, t_obs=now), now)
    assert "step" in e and rc.steps == 1 and len(sim.steps) == 1 and abs(sim.steps[0] - 7_312_456_789) < 100, (e, sim.steps)
    assert calls["rel"] == [{0: 0, 1: 0}] and calls["est"] == 1 and rc.mode == "REMOTE" and rc.kill_n and rc.qual == 0, (calls, rc.mode)
    assert abs(sim.phase) < 100 and e["step"]["watermark_reprove"], sim.phase
    # pre-step history discarded: the KF sits at zero with a wide sd
    assert abs(kf.x[0]) < 1e-6 and math.sqrt(kf.P[0][0]) >= 50.0
    # run on: 40 decisions at 30 s; the phase must come inside 100 ns and stay, the gate must open after qual_n
    opened_at = None
    true_tail = []
    for k in range(1, 91):
        for s in range(30):
            now += 1.0; sim.advance(1.0); r = rc.tick(now, dt=1.0); rows.append(r)
            if k > 70: true_tail.append(abs(sim.phase))
            if r["gate_open"] and opened_at is None: opened_at = (k, s, now)
        rc.on_decision(decision(sim.phase, 15.0, t_obs=now), now)
    tail = [abs(r["phase_ns"]) for r in rows[-600:]]
    assert abs(sim.phase) < 60 and max(tail) < 150 and max(true_tail) < 150, (sim.phase, max(tail), max(true_tail))
    assert opened_at is not None and not rc.kill_n and rc.qual >= 3 and rc.mode == "REMOTE", (opened_at, rc.kill_n, rc.qual)
    assert abs(sim.f - sim.drift / G) < 5.0, (sim.f, sim.drift / G)          # the drift was found: applied f cancels it
    writes = len(sim.writes); assert writes == 90, writes                     # ONE write per accepted post-step decision, never per second
    print(f"  1. cold start: stepped {sim.steps[0]/1e9:+.3f} s once (release -> step -> establish, pins preflighted), then {writes} adjfine "
          f"writes over 90 decisions (45 min); true phase {sim.phase:+.1f} ns, worst TRUE phase over the last 10 min {max(true_tail):.0f} ns, applied "
          f"{sim.f:.1f} ppb against the drift {sim.drift / G:.1f}; simulated gate opened at decision {opened_at[0]} (+{opened_at[1]} s)")
    # --- 2. staleness -> HOLDOVER with the gate closed and KILL_N asserted; a returning decision -> REMOTE
    f_hold = sim.f; t_last = now
    while now - t_last <= 905: now += 1.0; sim.advance(1.0); r = rc.tick(now, dt=1.0)
    assert rc.mode == "HOLDOVER" and not r["gate_open"] and r["kill_n"] and sim.f == f_hold and r["class"] == "local holdover", (rc.mode, r)
    assert r["gate_closures"] >= 1 and r["gate_late_closures"] == 0
    rc.on_decision(decision(sim.phase, 15.0, t_obs=now), now); assert rc.mode == "REMOTE" and rc.qual <= 1
    print(f"  2. 905 s without a decision -> HOLDOVER, frequency held at {f_hold:.1f} ppb, gate closed, KILL_N asserted; one decision -> REMOTE")
    # --- 3. refused decisions change nothing; a decision with a far phase after the one step is SLEWED, not stepped
    n_w = len(sim.writes); rc.on_decision(decision(0, 15.0, ok=False, why="evidence spans fewer than 2 owners"), now)
    assert len(sim.writes) == n_w and rc.n_refused == 1
    sim.phase += 80e6                                                          # a real 80 ms move after the step
    e = rc.on_decision(decision(sim.phase, 15.0, t_obs=now), now)
    assert "step" not in e and len(sim.steps) == 1 and e["steer"]["capped"] and abs(e["steer"]["slew_ppb"]) == POLICY["remote_max_ppb"], e["steer"]
    worst_over = 0.0
    for k in range(100):
        for s in range(30): now += 1.0; sim.advance(1.0); rc.tick(now, dt=1.0)
        rc.on_decision(decision(sim.phase, 15.0, t_obs=now), now)
        if sim.phase < 0: worst_over = min(worst_over, sim.phase)          # overshoot past zero
    assert abs(sim.phase) < 200 and worst_over > -2000, (sim.phase, worst_over)
    print(f"  3. a refused decision writes nothing; an 80 ms move AFTER the one step is slewed at the {POLICY['remote_max_ppb']/1e3:.0f} ppm cap "
          f"(no second step), back to {sim.phase:+.0f} ns in 50 min, overshoot {worst_over:+.0f} ns")
    # --- 3b. the gate's bias term carries the corrections' sd: a confident KF on a 120 ns correction cannot open a 100 ns gate
    assert rc.last_corr_sd == 10.0 and evs[-1].get("corr_sd_ns") == 10.0          # the decision's correction sd reaches the gate
    def gate_rc(clk):
        g = RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim, Sim._St(sim), establish, release, lambda dev: pins_ok,
                        dict(POLICY, remote_gate_clk_phase_s=clk), log, evs.append, now=T0)
        g.kf.reanchor(10.0, 0.0, 5.0, 1.0)                                   # a CONFIDENT filter: |phase| 10, sd 5
        g.mode, g.last_obs_t, g.last_corr_age, g.last_corr_sd, g.qual, g.kill_n = "REMOTE", T0, 10.0, 10.0, 9, False
        return g
    gc = gate_rc(0.0)
    assert not gc.would_open_row(T0 + 0.2)["gate_open"] and not gc.would_open_row(T0 + 0.7)["gate_open"]       # same second: pending
    r = gc.would_open_row(T0 + 1.1); assert r["gate_open"] and r["chk_bias"] and abs(r["bias_plus_ksd_ns"] - (10 + 3 * math.hypot(5, 10))) < 1e-6, r
    gc.last_corr_sd = 120.0                                                  # SigNetCorr publishes 107-127 ns tonight (Hardy)
    r = gc.would_open_row(T0 + 2.1); assert not r["chk_bias"] and not r["gate_open"] and r["gate_closures"] == 1 and r["gate_closed_at"] == T0 + 2.1, r
    gc.last_corr_sd = 10.0; gc.would_open_row(T0 + 3.1); r = gc.would_open_row(T0 + 4.1); assert r["gate_open"]
    # a late row: the retriggerable one-shot closed at last_row + timeout, not when the row arrived
    r = gc.would_open_row(T0 + 6.8)
    assert not r["gate_open"] and r["gate_closed_at"] == T0 + 4.1 + 2.0 and r["gate_late_closures"] == 1, r
    gh = gate_rc(0.5)                                                        # an i210 PPS rising on the second clocks the gate at +0.5
    assert not gh.would_open_row(T0 + 0.2)["gate_open"] and gh.would_open_row(T0 + 0.7)["gate_open"]
    # Hardy's invariant: the gate never opens within the second a check first passes; opened_at - first-pass time in (0, 1] s at
    # both phases, whatever the row cadence's offset -- opened_at is the clock EDGE, not the row that noticed it
    lat = []
    for clk in (0.0, 0.5):
        for k in range(40):
            gq = gate_rc(clk); gq.qual = 0                                    # checks fail until qual is set
            t_first = T0 + 100 + rng.random(); t = t_first - 1.0 - rng.random(); t_pass = None
            while True:
                t += 1.0                                                      # 1 Hz rows at a random offset in the second
                if t >= t_first: gq.qual = 9
                r = gq.would_open_row(t)
                if t_pass is None and r["chk_qual"]: t_pass = t                 # the first row whose checks pass (want_open)
                if r["gate_open"]: break
                assert t < t_first + 4, (clk, t_first)
            lat.append((clk, r["gate_opened_at"] - t_pass))
    assert all(0 < l <= 1.0 for _, l in lat), (min(lat, key=lambda x: x[1]), max(lat, key=lambda x: x[1]))
    print("  3b. the gate's bias term is |phase| + k*hypot(KF sd, correction sd): a 120 ns correction closes it on a confident KF "
          "(closed_at = the row); a row 2.7 s late records closed_at = last row + 2.0; the gate clocks at +clk in the second (0.0 and 0.5 tested); "
          f"opened_at - want_open in ({min(l for _, l in lat):.2f}, {max(l for _, l in lat):.2f}] s over 80 random row offsets at both phases")
    # --- 4. a run-ender fires: ENDED, frequency held, later decisions ignored, the reason logged
    states = {"dmesg": "clean", "carrier_changes": "3"}
    warns = []
    en = RunEnders({"dmesg": lambda: states["dmesg"], "carrier_changes": lambda: states["carrier_changes"]},
                   {"dmesg": r"link lost|Tx Unit Hang|Reset adapter"}, every_s=10.0, warn=warns.append)
    rc.enders = en; now += 1; rc.tick(now, dt=1.0); assert rc.mode == "REMOTE"
    states["dmesg"] = "2026-12-18T15:00:00,123456+00:00 igc 0000:01:00.0 eth1: PCIe link lost"; now += 10; r = rc.tick(now, dt=1.0)
    assert rc.mode == "ENDED" and "link lost" in rc.reason and r["kill_n"] and not r["gate_open"], (rc.mode, rc.reason)
    f_end = sim.f; e = rc.on_decision(decision(sim.phase, 15.0, t_obs=now), now)
    assert e["event"] == "ignored" and sim.f == f_end
    en2 = RunEnders({"carrier_changes": lambda: states["carrier_changes"]}, every_s=10.0)
    assert en2.poll(0.0)[0] is None; states["carrier_changes"] = "4"; assert "carrier_changes changed" in en2.poll(20.0)[0]
    # a probe that raises warns once and disarms only itself; a stale dmesg line from before the run does not count
    def boom(): raise PermissionError("dmesg: read kernel buffer failed")
    en3 = RunEnders({"dmesg": boom, "clock_name": lambda: "98b78523d913"}, {"dmesg": r"link lost"}, every_s=0.0, warn=warns.append)
    assert en3.poll(0.0)[0] is None and en3.poll(1.0)[0] is None and len(warns) == 1 and "DISARMED" in warns[0]
    stale = "2026-12-18T14:00:00+00:00 igc eth1: PCIe link lost"; fresh = "2026-12-18T16:00:00+00:00 igc eth1: PCIe link lost"
    t_run = dmesg_line_time("2026-12-18T15:00:00+00:00 x")
    assert dmesg_recent([stale], t_run) == "clean" and dmesg_recent([stale, fresh], t_run) == fresh and dmesg_recent(["igc: link lost"], t_run) != "clean"
    # a fatal already present at START refuses the run before any decision
    rc4 = RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim, Sim._St(sim), establish, release, lambda dev: pins_ok, dict(POLICY),
                      log, evs.append, now=T0, enders=RunEnders({"pci_vendor": lambda: "vendor 0xffff"}, {"pci_vendor": r"0xffff"}))
    assert rc4.mode == "ENDED" and "at START" in rc4.reason and rc4.on_decision(decision(0.0, 15.0), T0)["event"] == "ignored"
    print("  4. 'PCIe link lost' in dmesg -> ENDED, frequency held, decisions ignored; a carrier_changes increment ends a run too; a raising "
          "probe warns once and disarms only itself; a dmesg line from before the run is ignored, an unstamped one counts; vendor 0xffff at START -> ENDED")
    # --- 5. the preflight refuses BEFORE any release when both EXTTS channels are held by other pins (TimeHat's hazard)
    sim2 = Sim(-2e9, 0.0, 0.0); kf2 = BBGKalman([Arm("remote", 15.0, bias=False)]); calls2 = {"rel": 0}
    busy = ({0: (2, 0), 1: (2, 1), 2: (1, 0), 3: (1, 1)}, 2)
    rc2 = RemoteClock(kf2, sim2, Sim._St(sim2), establish, lambda ch: calls2.__setitem__("rel", calls2["rel"] + 1), lambda dev: busy,
                      dict(POLICY), log, evs.append, now=T0)
    e = rc2.on_decision(decision(sim2.phase, 15.0), T0)
    assert e["event"] == "step_failed" and "no free EXTTS channel" in e["error"] and calls2["rel"] == 0 and not sim2.steps and rc2.mode == "HOLDOVER", e
    # and the harness's case: ch0 held by SDP1 (EXTTS) -> release SDP0 borrows ch1; SDP1 itself may use ch0
    assert preflight_release({0: (2, 0), 1: (1, 0), 2: (0, 0), 3: (0, 0)}, 2, [0, 1]) == {0: 1, 1: 0}
    print("  5. preflight: both EXTTS channels held by other pins -> step refused, NOTHING released, HOLDOVER; the harness's ch0 on SDP1 "
          "makes SDP0's release borrow ch1")
    # --- 6. the row and the blind stepper on a fake clock pair
    r = rc.would_open_row(now); assert row_csv(r).count(",") == len(ROW_COLS) - 1 and set(r["checks"]) == {"mode", "bias", "obs_age", "corr_age", "qual", "kill_n"}
    assert all(("chk_" + k) in ROW_COLS for k in r["checks"])
    class FakePhc:
        clkid = 7
        def __init__(s): s.off = 5_000_000; s.sign = -1
        def _adjoffset_raw(s, ns): s.off += s.sign * ns
    fp = FakePhc(); clock = {"mono": 10 ** 12}
    def gettime(clkid): clock["mono"] += 1000; return clock["mono"] + (fp.off if clkid == 7 else 0)
    BlindStepper.sign = None; bs = BlindStepper(fp, gettime)
    st = bs.step(-3_000_000)
    assert st["sign"] == -1 and abs(st["realised_ns"] + 3_000_000) < 5000 and fp.off == 2_000_000, (st, fp.off)
    print(f"  6. would-open row has {len(ROW_COLS)} columns; blind stepper measured an INVERTED kernel sign and realised {st['realised_ns']/1e6:+.3f} ms "
          "against MONOTONIC (no REALTIME read)")
    print("bbgld_remote selftest OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
