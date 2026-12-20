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
FREQUENCY, so each write tells the KF the rate it just changed by (reanchor with x1 + S*g*df; the model has no control
input).  The plant is d(phase)/dt = natural + S*g*f: a POSITIVE adjfine SPEEDS the PHC, S = +1 (MEASURED: CLAUDE.md's
+1.005 on the i210, and the 2026-12-20 TimeHat run, where -155.7 ppm applied ran the PHC at -155 ppm against truth).  The
write is f_new = f_applied - (rate + phase/tau)/(S*g), the commanded change capped at remote_max_ppb, which removes the
phase over about remote_tau_s while cancelling the measured drift: a deadbeat on the KF, not a PI, because the sample
interval is irregular and long.  Within remote_slew_fast_above_ns the cap is the gentle one.
⚠ Until 2026-12-20 this law had S = -1 built in (f + rate/g, + phase/tau), and the selftest's plant had the same
inversion, so the selftest passed and the 2026-12-20 TimeHat run ran away to -2.45 s
(docs/measurements/2026-12-20-timehat-cold-start-scored.md).  So S is now MEASURED on the host at start, as the step's
sign is: +-remote_probe_ppb for remote_probe_dwell_s each way against CLOCK_MONOTONIC, net phase zero, never REALTIME.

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
    "remote_max_ppb": 10000.0,          # ... capped at this slew OFFSET from the natural frequency (10 ppm: 8 ms in ~13 min).
                                        # Was 100 ppm until 2026-12-20: wms folds at the NOMINAL comb period, so its fine time
                                        # fails beyond about +-20 ppm between the comb and the receiver (Survey, simulated), and
                                        # a slewed PHC is exactly such a rate.  Raise it only with a rate-aware wms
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
    "remote_cadence_s": 300.0,          # the expected decision interval before any is measured (RF12-only epochs); the slew's
                                        # tau is never shorter than TWICE the measured interval, so no decision removes more than
                                        # half the phase (Caleb: tau 60 s held for 300 s is x5 per interval -> unstable)
    "remote_plant_gain": 0.9945,        # ns/s of phase per ppb of adjfine: MadHat's i210 value; PER CARD, unmeasured on the i226
    "remote_plant_gain_sd": 0.01,       # its fractional uncertainty: the KF's rate variance grows by (sd * G * df)^2 per write
    "remote_start_ppb": 0.0,            # adjfine ESTABLISHED at start, before the probe (RULE 2, Caleb): the previous run may have
                                        # left the PHC anywhere (12-20: -55.7 ppm, outside wms's envelope).  None = INHERIT (tests only)
    "remote_step_rate_sd_max_ppb": 1000.0,  # a decision's phc_rate_ppb carries the step only if its sd is under this: decide()'s
                                        # 5 ppm PRIOR (no mark carried a rate) is an allowance, not a measurement (Caleb)
    "remote_plant_sign": None,          # +1: a positive adjfine speeds the PHC.  None = MEASURE it at start (the stepper's probe);
                                        # a policy value overrides the probe, and is for tests only
    "remote_probe_ppb": 10000.0,        # the plant-sign probe: +this for dwell, -this for dwell, then the original back
    "remote_probe_dwell_s": 2.0,        # (net phase 0; 20 us excursion at 10 ppm, inside wms's +-20 ppm envelope)
    "remote_step_quiet_s": 120.0,       # after the step, decisions whose mark lies earlier than this far into the post-step PHC
                                        # timescale (plus the step's own size) are refused: their capture straddled the step
    "remote_tick_check_ppm": 1000.0,    # the PHC-ticks ender: PHC against MONOTONIC must advance within this
    "remote_pins": {"dev": "/dev/ptp0", "comb_pin": 1, "pps_pin": 0, "comb_hz": 32000.0, "pps_hz": 1.0},
    "remote_enders": {"iface": "eth1", "pci": None, "usb_serial": None, "every_s": 10.0},
}
class StepRefused(RuntimeError):
    """The step was refused BEFORE anything moved (preflight)."""


class PinsUndefined(RuntimeError):
    """A failure after the first release, and establish() failed too: the bench is in NONE."""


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
    any OTHER pin holds it.  And a pin we would release must be OURS: PEROUT or NONE.  A pin reading EXTTS (or anything
    else) is somebody's input (Caleb: on TimeHat SDP1 is the harness's EXTTS ch0, and bbgld's default comb_pin 1 would
    have released it; TimeHat's comb is SDP3, so its policy must say so) -> refused, naming it.  -> {pin: chan} or raises.
    Pure."""
    out = {}
    for pin in sorted(set(pins)):
        f, c = table.get(pin, (None, None))
        if f is None:
            raise RuntimeError(f"SDP{pin} is not in the pin table {sorted(table)} -- nothing released")
        if f not in (PF_NONE, PF_PEROUT):
            raise RuntimeError(f"SDP{pin} reads func {f} chan {c} ({'EXTTS' if f == PF_EXTTS else 'not PEROUT/NONE'}): not ours to release "
                               f"(policy remote_pins names the wrong pin, or someone else's input sits there) -- nothing released")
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

    MONO = 4                                    # CLOCK_MONOTONIC_RAW: immune to adjtimex frequency changes between reads (Caleb)

    def phc_minus_mono(self):
        # ⚠ The ABSOLUTE value must never be logged, returned or stored: REALTIME - MONOTONIC is a constant the host knows, so a
        # logged absolute plus that constant is PHC - REALTIME by the back door (Caleb).  Only DIFFERENCES leave this class.
        a = self._gettime(self.MONO); p = self._gettime(self.phc.clkid); b = self._gettime(self.MONO)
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

    def measure_plant(self, phc, delta_ppb, dwell_s, g_nom, wait=None):
        """adjfine's sign on this PHC, against MONOTONIC (see measure_plant).  phc: get_freq_ppb/set_freq_ppb."""
        return measure_plant(phc, self.phc_minus_mono, wait or time.sleep, delta_ppb, dwell_s, g_nom)


def measure_plant(phc, read, wait, delta_ppb, dwell_s, g_nom):
    """MEASURE the sign (and size) of adjfine's effect on the PHC's phase: f0 + delta for dwell, f0 - delta for dwell, f0
    back.  read() -> PHC minus MONOTONIC in ns (only DIFFERENCES are used and nothing absolute is returned); wait(s) sleeps.
    The baseline rate cancels in (up - dn), and the net phase change is that baseline alone.  -> {'sign', 'gain', ...};
    raises if the measured gain is not within a factor 2 of g_nom, since then neither the sign nor the plant is known."""
    f0 = float(phc.get_freq_ppb())
    try:
        r0 = read(); phc.set_freq_ppb(f0 + delta_ppb); wait(dwell_s)
        r1 = read(); phc.set_freq_ppb(f0 - delta_ppb); wait(dwell_s)
        r2 = read()
    finally:
        phc.set_freq_ppb(f0)
    up, dn = (r1 - r0) / dwell_s, (r2 - r1) / dwell_s
    slope = (up - dn) / (2.0 * delta_ppb)                                     # ns/s of phase rate per ppb of adjfine
    if not (0.5 * g_nom <= abs(slope) <= 2.0 * g_nom):
        raise RuntimeError(f"adjfine plant probe inconclusive: {slope:+.4f} ns/s per ppb at +-{delta_ppb:.0f} ppb for {dwell_s:.1f} s "
                           f"(expected magnitude {g_nom:.4f})")
    return {"sign": 1 if slope > 0 else -1, "gain": abs(slope), "delta_ppb": delta_ppb, "dwell_s": dwell_s}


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

    def note_step(self, now):
        """The owner stepped the PHC: probes that compare PHC rates re-baseline instead of calling the step a fault."""
        for fn in self.probes.values():
            if hasattr(fn, "note_step"): fn.note_step(now)

    def poll(self, now, force=False):
        """-> (reason or None, states).  A FileNotFoundError is the state GONE (the device or its sysfs node vanished: the fatal
        case for pci_vendor / clock_name / carrier after a link loss or a remove+rescan), never a warning (Caleb)."""
        if not force and self.last_poll is not None and now - self.last_poll < self.every_s: return None, self.last
        self.last_poll = now; states = {}
        for name, fn in self.probes.items():
            try: states[name] = str(fn())
            except FileNotFoundError as e:
                states[name] = f"GONE (ENOENT: {e})"
            except Exception as e:
                states[name] = f"probe error: {type(e).__name__}: {e}"
                if name not in self.warned:
                    self.warned.add(name); self.warn(f"run-ender probe {name} FAILED ({states[name]}): this ender is DISARMED until it reads")
        self.last = states
        for name, st in states.items():
            pat = self.fatal.get(name)
            if st.startswith("GONE") and name in CHANGE_ENDS: return f"{name}: {st[:160]}", states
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


class PhcTicks:
    """The direct read the sysfs pins cannot give (Caleb, from LonSky: phc_ctl kept answering over a dead card): the PHC
    must ADVANCE against MONOTONIC within tol_ppm between polls.  Frozen (not advancing) or garbage (rate off) is fatal;
    across a step the owner calls note_step and the next comparison re-baselines instead.  gettime(clkid) -> ns; only
    differences are formed (the blind rule)."""
    def __init__(self, gettime, clkid, tol_ppm=1000.0, mono=1):
        self.gettime, self.clkid, self.tol, self.mono = gettime, clkid, tol_ppm, mono
        self.last, self.step_pending = None, False

    def note_step(self, now): self.step_pending = True

    def __call__(self):
        m0 = self.gettime(self.mono); p = self.gettime(self.clkid); m1 = self.gettime(self.mono); m = (m0 + m1) // 2
        if self.last is None:
            self.last = (m, p); return "ticking (baseline)"
        dm, dp = m - self.last[0], p - self.last[1]; self.last = (m, p)
        if dm < 10 ** 9: return "ticking (interval short)"
        if self.step_pending:
            self.step_pending = False; return "ticking (rebased after a step)"
        if abs(dp) < 10 ** 6: return f"FROZEN: PHC advanced {dp} ns in {dm/1e9:.1f} s"
        ppm = (dp / dm - 1.0) * 1e6
        if abs(ppm) > self.tol: return f"RATE OFF: PHC vs MONOTONIC {ppm:+.0f} ppm over {dm/1e9:.1f} s"
        return f"ticking ({ppm:+.1f} ppm)"


def host_probes(cfg, dev, run_start, phc_gettime=None, phc_clkid=None, tick_tol_ppm=1000.0):
    """The real probes for a Pi host (thin reads; an exception is reported by RunEnders as a probe error and warned once,
    a FileNotFoundError as GONE).  run_start: epoch time this run began; dmesg lines before it do not count.  With a PHC
    gettime and clkid the PhcTicks probe is included."""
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
    probes = {"dmesg": dmesg, "carrier_changes": carrier, "pins": pins, "pci": pci, "pci_vendor": pci_vendor, "clock_name": clock_name,
              "usb": usb, "throttled": throttled}
    fatal = {"dmesg": r"link lost|Tx Unit Hang|Reset adapter", "pci": r"Mem-|BusMaster-", "pci_vendor": r"0xffff", "usb": r"ABSENT",
             "throttled": r"0x[0-9a-f]*[1-9a-f]"}
    if phc_gettime is not None and phc_clkid is not None:
        probes["phc_ticks"] = PhcTicks(phc_gettime, phc_clkid, tick_tol_ppm); fatal["phc_ticks"] = r"FROZEN|RATE OFF"
    return probes, fatal


# ------------------------------------------------------------------ the executive
class RemoteClock:
    """kf: a BBGKalman whose phase-defining arm is `remote` (bias=False).  phc: set_freq_ppb/get_freq_ppb and a stepper
    (BlindStepper or a fake with .step(ns)).  establish: callable -> dict (bbgld's ESTABLISH[0]).  release: callable(chans)
    -> list.  pins_reader: callable(dev) -> (table, n_ext).  phc_now_ns: callable -> the PHC's own time in ns (ages are
    formed in PHC time, never against REALTIME).  on_step: callable(t, ns) the owner uses to register the step where its
    captures can see it (bbgld's STEPS -> every capture forwarded across it carries slewed=True).  log: callable(str).
    Every decision and every second's gate row goes through `events` (a callable taking a dict) for the would-open log."""
    def __init__(self, kf, phc, stepper, establish, release, pins_reader, policy, log, events=None, now=None, enders=None,
                 phc_now_ns=None, on_step=None):
        self.kf, self.phc, self.stepper, self.establish, self.release, self.pins_reader = kf, phc, stepper, establish, release, pins_reader
        self.policy, self.log, self.events = policy, log, (events or (lambda d: None))
        self.phc_now_ns, self.on_step = phc_now_ns, (on_step or (lambda t, ns: None))
        now = time.time() if now is None else now
        self.mode, self.since, self.reason = "STARTING", now, "no GNSS: waiting for the first accepted remote decision"
        self.f_applied = None                       # the adjfine in force (ppb); read once from the PHC on first use
        self.G = float(self._p("remote_plant_gain")); self.G_sd = float(self._p("remote_plant_gain_sd"))
        self.S, self.plant = None, None                     # adjfine's sign on THIS PHC: measured below, never assumed when steering
        self.steps, self.step_rec, self.step_blocked, self.qual, self.kill_n = 0, None, None, 0, True
        self.phc_after_step_ns, self.step_quiet_ns = None, 0
        self.last_ok_t, self.last_obs_t, self.last_corr_age, self.last_corr_sd = None, None, None, None
        self.T_exp = float(self._p("remote_cadence_s"))   # the measured decision interval (EMA), seeded from policy
        self.n_ok = self.n_refused = 0
        self.last_decision = None
        self.enders = enders
        self.gate = {"open": False, "pending_since": None, "closures": 0, "late_closures": 0, "last_row_t": None, "closed_at": None}
        self.f_inherited = None
        self.log(f"would-open gate model: {self._p('remote_gate_ns'):.0f} ns at k = {self._p('remote_gate_k'):.1f} (bias includes the "
                 f"corrections' sd), clocks at +{self._p('remote_gate_clk_phase_s'):.1f} s in the second, timeout {self._p('remote_gate_timeout_s'):.1f} s; "
                 f"plant gain {self.G} +- {self.G_sd * 100:.1f} % (per card; MadHat's i210 value unless policy says otherwise)")
        if self.enders is not None:
            why, states = self.enders.poll(now, force=True)                     # a fatal already present refuses the run (Hardy)
            if why:
                self._go("ENDED", f"run-ender present at START: {why}", now)
                self.events({"event": "run_ended", "t": now, "why": why, "states": states, "at_start": True})
        if self.mode != "ENDED":                                                # never write to a host with a fatal ender (Caleb)
            self._establish_freq()
            self._plant_sign()

    def _p(self, k): return self.policy.get(k, POLICY[k])

    def _establish_freq(self):
        """RULE 2: SET the adjfine this run starts from (remote_start_ppb), and log what the previous user left.  None inherits
        (tests only)."""
        v = self.policy.get("remote_start_ppb", POLICY["remote_start_ppb"])
        try: self.f_inherited = float(self.phc.get_freq_ppb())
        except Exception as e: self.f_inherited = None; self.log(f"remote: adjfine NOT readable at start ({type(e).__name__}: {e})")
        inh = "unreadable" if self.f_inherited is None else f"{self.f_inherited:+.1f} ppb"
        if v is None:
            self.f_applied = self.f_inherited; self.log(f"remote: adjfine INHERITED at {inh} (remote_start_ppb None: tests only)")
        else:
            self.phc.set_freq_ppb(float(v)); self.f_applied = float(v)
            self.log(f"remote: adjfine ESTABLISHED at {float(v):+.1f} ppb (RULE 2); the previous user left {inh}")

    def _plant_sign(self):
        """S from policy (tests), else MEASURED by the stepper's probe, else (an observe-only stepper, which writes nothing)
        +1 assumed and said so.  A probe that fails blocks every decision: no write ever rests on a sign nobody measured."""
        pol = self.policy.get("remote_plant_sign")
        if pol is not None:
            self.S, self.plant = int(pol), {"source": "policy", "sign": int(pol)}
        elif callable(getattr(self.stepper, "measure_plant", None)):
            try:
                m = self.stepper.measure_plant(self.phc, float(self._p("remote_probe_ppb")), float(self._p("remote_probe_dwell_s")), self.G)
                self.S, self.plant = int(m["sign"]), dict(m, source="measured")
            except Exception as e:
                self.plant = {"source": "measured", "error": f"{type(e).__name__}: {e}"}
                self.step_blocked = f"adjfine plant probe failed: {e}"
                self.log(f"REMOTE PLANT PROBE FAILED: {e} -- every decision will be ignored; nothing will be written")
                return
        else:
            self.S, self.plant = 1, {"source": "assumed (observe-only: nothing is written)", "sign": 1}
        self.log(f"remote plant: adjfine sign {self.S:+d} ({self.plant['source']}"
                 + (f", gain {self.plant['gain']:.4f} ns/s per ppb measured against the policy's {self.G:.4f}, at +-{self.plant['delta_ppb']:.0f} ppb, "
                    f"{self.plant['dwell_s']:.1f} s each way" if 'gain' in self.plant else "") + ")")
        if self.S != 1:
            self.log("⚠ remote plant: a NEGATIVE adjfine sign is not what any card here has shown; steering will follow the measurement")

    def _go(self, mode, reason, now):
        if mode != self.mode:
            self.log(f"remote executive: {self.mode} -> {mode}: {reason}")
            self.mode, self.since, self.reason = mode, now, reason

    def _f(self):
        if self.f_applied is None: self.f_applied = float(self.phc.get_freq_ppb())
        return self.f_applied

    def _f_nat(self):
        """The frequency at which the KF's measured phase rate is zero: applied - rate / (S*G)."""
        return self._f() - float(self.kf.x[1]) / (self.S * self.G)

    # ---- the decision
    def on_decision(self, d, now):
        """d: bbgad@remote's message.  -> event dict (logged by the caller too).  The message's phase describes the mark's
        PHC time t_phc_ns, not now: its age is formed in PHC time (phc_now - t_phc_ns) and the phase is carried forward by
        the KF's rate (which includes the applied slew) before the update (Caleb: at the 100 ppm slew a minute of
        capture+decode+bbgnd latency is 6 ms applied as if current)."""
        ev = {"event": "decision", "t": now, "ok": bool(d.get("ok")), "why": d.get("why"), "mode_before": self.mode}
        self.last_decision = d
        if not d.get("ok"):
            self.n_refused += 1; ev["event"] = "refused"; self.events(ev); return ev
        if self.mode == "ENDED":
            ev.update(event="ignored", why=f"run ended: {self.reason}"); self.events(ev); return ev
        if self.step_blocked:
            ev.update(event="ignored", why=f"step blocked: {self.step_blocked}"); self.events(ev); return ev
        ph = float(d["phase_ns"]); sd = max(float(d.get("sd_ns") or 0.0), self._p("remote_sd_floor_ns"))
        age = 0.0; t_phc = d.get("t_phc_ns")
        # the set's EARLIEST mark is the one that can straddle a step (Survey's t_phc_first_ns, 2026-12-20; t_phc_ns is now decide()'s
        # epoch, the most precise mark, which need not be the latest or the earliest).  An older arm sends only t_phc_ns
        t_first = d.get("t_phc_first_ns", t_phc)
        if t_phc is not None and self.phc_now_ns is not None:
            phc_now = int(self.phc_now_ns())
            if self.phc_after_step_ns is not None and int(t_first) < self.phc_after_step_ns + self.step_quiet_ns:
                # its capture straddled the step (either timescale): the mark is in the pre-step scale or too close to tell
                ev.update(event="ignored", why=f"mark {(self.phc_after_step_ns - int(t_first)) / 1e9:+.1f} s before the post-step quiet window ends: capture spanned the step")
                self.events(ev); return ev
            age = (phc_now - int(t_phc)) / 1e9
            if age < -1.0 or age > 3600.0:
                ev.update(event="ignored", why=f"mark age {age:+.1f} s in PHC time is not credible"); self.events(ev); return ev
        self.n_ok += 1
        if self.last_ok_t is not None and self.mode == "REMOTE":               # a HOLDOVER gap is an outage, not the cadence
            T = now - self.last_ok_t
            if 5.0 <= T <= 3600.0: self.T_exp = 0.7 * self.T_exp + 0.3 * T
        self.last_ok_t = now
        self.last_obs_t = now - max(age, 0.0)
        self.last_corr_age = d.get("corr_age_s_max")
        self.last_corr_sd = d.get("corr_sd_ns_max")          # the corrections' own published sd: a BIAS, it does not average down
        ev.update(phase_ns=ph, sd_ns=sd, owners=d.get("n_owners"), label=d.get("label"), corr_sd_ns=self.last_corr_sd, age_s=age)
        pol_step = self.policy.get("step_allowed", True)
        # the decision's own PHC rate (dE/dt from the marks' watermark frame rates, Survey 2026-12-20): it exists at the FIRST
        # decision, when the KF has no rate.  TimeHat's step (12-20) removed the phase at a capture 254 s old and left -35.1 us of
        # natural drift behind it; carried by this rate the step removes the phase NOW.  An older arm sends no rate: uncarried
        rate, rate_sd = d.get("phc_rate_ppb"), d.get("phc_rate_sd_ppb")
        has_rate = rate is not None and rate_sd is not None and math.isfinite(float(rate)) and math.isfinite(float(rate_sd))
        if has_rate: ev.update(phc_rate_ppb=float(rate), phc_rate_sd_ppb=float(rate_sd))
        if has_rate and float(rate_sd) > self._p("remote_step_rate_sd_max_ppb"):
            has_rate = False; ev["phc_rate_unmeasured"] = True
        if self.steps == 0 and pol_step and abs(ph) > float(self.policy.get("step_above_ns", 50e6)):
            if has_rate:
                carry = float(rate) * age; ph_step = ph + carry; sd_step = math.hypot(sd, float(rate_sd) * abs(age))
                ev.update(step_carry_ns=carry, step_carry_age_s=age)
                self.log(f"remote: the step's phase CARRIED {carry / 1e3:+.2f} us over {age:.1f} s of PHC time at the decision's "
                         f"{float(rate):+.1f} +- {float(rate_sd):.1f} ppb")
            else:
                ph_step, sd_step = ph, sd
                self.log(f"remote: the step's phase NOT carried ({age:.1f} s old): the decision carries no MEASURED PHC rate "
                         + ("(its sd is a prior's allowance)" if ev.get("phc_rate_unmeasured") else "(an older arm)"))
            try:
                ev["step"] = self.one_step(ph_step, sd_step, now, rate=(float(rate), float(rate_sd)) if has_rate else None)
            except StepRefused as e:                       # before anything moved: nothing changed, wait for a human
                ev.update(event="step_failed", error=str(e)); self.step_blocked = str(e)
                self.log(f"REMOTE STEP REFUSED: {e} -- nothing changed; frequency held, further decisions ignored until restart")
                self._go("HOLDOVER", f"step refused: {e}", now); self.events(ev); return ev
            except PinsUndefined as e:                      # after the first release: establish() was tried and failed
                ev.update(event="step_failed", error=str(e)); self.step_blocked = str(e)
                self.log(f"REMOTE STEP FAILED AND THE PINS ARE UNDEFINED: {e} -- ENDED; frequency held; a human must re-establish")
                self._go("ENDED", f"pins undefined after a failed step: {e}", now); self.kill_n = True; self.events(ev); return ev
            except Exception as e:                          # after the first release, pins re-established: defined bench, no clock
                ev.update(event="step_failed", error=f"{type(e).__name__}: {e}"); self.step_blocked = ev["error"]
                self.log(f"REMOTE STEP FAILED ({ev['error']}); pins RE-ESTABLISHED; the clock is NOT trustworthy; frequency held, "
                         "further decisions ignored until restart")
                self._go("HOLDOVER", f"step failed, pins re-established: {ev['error']}", now); self.events(ev); return ev
            self._go("REMOTE", f"stepped {-ph/1e6:+.3f} ms on the first accepted decision ({d.get('label')}, {d.get('n_owners')} owners)", now)
            self.events(ev); return ev
        ph_now = ph + float(self.kf.x[1]) * age                 # carried to now by the KF's rate (slew included)
        sd_now = math.hypot(sd, math.sqrt(max(float(self.kf.P[1][1]), 0.0)) * age)
        ev.update(phase_now_ns=ph_now, sd_now_ns=sd_now)
        if self.mode == "STARTING":
            self.kf.reanchor(ph_now, self.kf.x[1], sd_now, math.sqrt(max(self.kf.P[1][1], 1.0)))
            self._go("REMOTE", f"first accepted decision inside the step band ({ph:+.0f} ns)", now)
            ev["innov_ns"] = 0.0
        else:
            y, S = self.kf.update("remote", ph_now, sd_now)
            ev.update(innov_ns=float(y), innov_sd_ns=float(S))
            if self.mode == "HOLDOVER": self._go("REMOTE", "accepted decision returned", now)
        ev["steer"] = self.steer(now)
        inside = self.bias_term() <= self._p("remote_gate_ns")
        self.qual = self.qual + 1 if inside else 0
        if self.kill_n and self.qual >= int(self._p("remote_qual_n")):
            self.kill_n = False; self.log(f"would-open: KILL_N released after {self.qual} qualifying decisions (simulated; no gate on this host)")
        ev["qual"] = self.qual
        self.events(ev); return ev

    def one_step(self, ph, sd, now, rate=None):
        """Preflight (refuses before anything moves) -> release both PEROUTs -> step -> establish.  From the first release on,
        ANY failure runs establish() once (RULE 2 item 3: never leave the bench in NONE); if that fails too the pins are
        UNDEFINED and the caller ENDs the run.  An establish failure after a good step is the same: ENDED, never REMOTE on a
        clock no arm can observe (Caleb)."""
        pins = self._p("remote_pins"); dev = pins["dev"]
        try:
            table, n_ext = self.pins_reader(dev)
            chans = preflight_release(table, n_ext, [pins["comb_pin"], pins["pps_pin"]])     # 1. refuses before anything moves
        except Exception as e:
            raise StepRefused(f"preflight: {type(e).__name__}: {e}") from e
        self.kill_n = True; self.qual = 0
        self.log(f"would-open: KILL_N asserted for the step (simulated); pins before: {table}; release channels {chans}")
        rel, st, est, err = None, None, None, None
        try:
            rel = self.release(chans)                                                         # 3. release both ...
            if self.enders is not None: self.enders.note_step(now)
            st = self.stepper.step(-int(round(ph)))                                           # 4. ... then step, MONOTONIC-verified
            self.log(f"REMOTE STEP {st['realised_ns']/1e6:+.3f} ms realised ({st['asked_ns']/1e6:+.3f} ms asked, sign {st['sign']:+d})")
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            self.log(f"step sequence failed after release began ({err}); re-establishing the pins NOW")
            if rel is not None:
                # the STEPPER raised after ADJ_SETOFFSET may have run: the PHC moved by an unknown amount up to |ph| (Caleb).  Say so
                # in the KF, so no later path meets a multi-second innovation against a sd of tens of ns
                self.kf.reanchor(0.0, self.kf.x[1], max(abs(ph), 1.0), math.sqrt(max(self.kf.P[1][1], 100.0)))
        try:
            est = self.establish()                                                            # 5. establish, then re-prove (RULE 1)
        except Exception as e:
            est_err = f"{type(e).__name__}: {e}"
            self.step_rec = {"t": now, "released": rel, "step": st, "error": err, "establish_error": est_err, "established": False}
            raise PinsUndefined(f"establish failed ({est_err})" + (f" after {err}" if err else " after a good step")) from e
        if err:
            self.step_rec = {"t": now, "released": rel, "step": st, "error": err, "established": True, "establish_error": None}
            raise RuntimeError(err)
        self.steps += 1
        self.on_step(now, -float(ph))                                                         # bbgld's STEPS: captures across it read slewed
        if self.phc_now_ns is not None:
            self.phc_after_step_ns = int(self.phc_now_ns())
            self.step_quiet_ns = int(self._p("remote_step_quiet_s") * 1e9) + abs(int(round(ph)))
        if rate is not None:                                                                  # 6. pre-step discarded; the decision's
            self.kf.reanchor(0.0, rate[0], max(sd, 50.0), max(rate[1], 1.0))                   #    rate SEEDS the KF (the step leaves it)
            self.log(f"remote: KF rate seeded at {rate[0]:+.1f} +- {rate[1]:.1f} ppb from the decision (the step does not change it)")
        else:
            self.kf.reanchor(0.0, self.kf.x[1], max(sd, 50.0), math.sqrt(max(self.kf.P[1][1], 100.0)))
        self.step_rec = {"t": now, "asked_ns": st["asked_ns"], "realised_ns": st["realised_ns"], "sign": st["sign"],
                         "released": rel, "established": True, "establish_error": None, "watermark_reprove": True,
                         "pre_step_phase_ns": ph, "pre_step_sd_ns": sd, "phc_after_step_ns": self.phc_after_step_ns,
                         "kf_rate_seed": (None if rate is None else {"ppb": rate[0], "sd_ppb": rate[1]}),
                         "quiet_s": self.step_quiet_ns / 1e9}
        self.log(f"pins RE-ESTABLISHED {est.get('pins_readback') if isinstance(est, dict) else ''} -- the watermark must be RE-PROVED FROM "
                 f"THE RF (RULE 1); every pre-step observation is discarded; marks from captures inside the next {self.step_quiet_ns / 1e9:.0f} s "
                 "of PHC time are refused as straddling the step")
        return self.step_rec

    def steer(self, now):
        """One adjfine write from the KF.  f_nat = the frequency at which the phase would stand still (applied - measured
        rate / (S*G)); the slew term removes the phase over tau_eff, recomputed FROM f_nat every decision so the cap bounds the
        total offset and the next decision can cancel it whole.  tau_eff = max(tau, 2 * T_exp): the slew is HELD until the
        next decision, so a decision T apart removes T/tau of the phase, and more than half is unstable (Caleb: tau 60 s at
        T 300 s is x5 per interval).  Each write tells the KF the rate it changed by, and widens the rate variance by
        (G_sd * G * df)^2 so a big df on an unmeasured plant gain is re-measured, not trusted."""
        x0, x1 = float(self.kf.x[0]), float(self.kf.x[1])
        f = self._f(); G = self.G; SG = self.S * G
        f_nat = f - x1 / SG                                                  # phase growing (PHC fast) -> LOWER f (S = +1)
        fast = abs(x0) > self._p("remote_slew_fast_above_ns")
        tau = max(self._p("remote_fast_tau_s") if fast else self._p("remote_tau_s"), 2.0 * self.T_exp)
        cap = self._p("remote_max_ppb") if fast else self._p("remote_gentle_ppb")
        want = -(x0 / tau) / SG                                              # PHC ahead -> slow it
        slew = max(-cap, min(cap, want))
        f_new = f_nat + slew; df = f_new - f
        self.phc.set_freq_ppb(f_new); self.f_applied = f_new
        sd1 = math.sqrt(max(float(self.kf.P[1][1]), 1.0) + (self.G_sd * G * df) ** 2)
        self.kf.reanchor(x0, x1 + SG * df, math.sqrt(max(self.kf.P[0][0], 1.0)), sd1)
        return {"f_applied_ppb": f_new, "f_nat_ppb": f_nat, "plant_sign": self.S, "slew_ppb": slew, "df_ppb": df, "wanted_ppb": want, "capped": slew != want,
                "fast": fast, "tau_s": tau, "T_exp_s": self.T_exp, "kf_phase_ns": x0, "kf_rate_ns_s": x1, "rate_sd_after": sd1}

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
            # hold the NATURAL frequency, not the slewed one (Caleb): the slew term was there to move the phase, and in holdover
            # nothing measures it
            f, f_nat = self._f(), self._f_nat()
            self.phc.set_freq_ppb(f_nat); self.f_applied = f_nat
            self.kf.reanchor(float(self.kf.x[0]), float(self.kf.x[1]) + self.S * self.G * (f_nat - f), math.sqrt(max(self.kf.P[0][0], 1.0)),
                             math.sqrt(max(self.kf.P[1][1], 1.0)))
            self._go("HOLDOVER", f"no accepted decision for {now - self.last_ok_t:.0f} s; holding f_nat {f_nat:+.1f} ppb (slew {f - f_nat:+.1f} removed)", now)
            self.qual = 0; self.kill_n = True
            self.events({"event": "holdover", "t": now, "f_held_ppb": f_nat, "slew_removed_ppb": f - f_nat})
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
    T0 = 1_800_000_000.0

    # a simulated PHC: true phase (PHC - GPS, ns) integrates ps * (gain*f - drift): with ps = +1 a POSITIVE adjfine SPEEDS the
    # PHC, which is the PHYSICAL plant (MEASURED: CLAUDE.md +1.005 on the i210; the 2026-12-20 TimeHat run, -155.7 ppm applied
    # -> -155 ppm against truth).  The adjfine that holds the phase still is drift/gain whatever ps is.  ps = -1 is the
    # INVERTED plant this selftest used until 2026-12-20, when its controller matched it and the real PHC ran away.
    # PHC time = GPS + phase
    class Sim:
        def __init__(self, phase, f0, drift, t=T0, ps=1, gain=G):
            self.phase, self.f, self.drift, self.writes, self.steps, self.t = phase, f0, drift, [], [], t
            self.ps, self.gain = ps, gain
            self.clkid = 99; self.hist = []                     # (t, phase) per advance, for capture-time marks
        def get_freq_ppb(self): return self.f
        def set_freq_ppb(self, v): self.f = v; self.writes.append(v)
        def advance(self, dt): self.phase += self.ps * (self.gain * self.f - self.drift) * dt; self.t += dt; self.hist.append((self.t, self.phase))
        def phc_now_ns(self): return int(self.t * 1e9 + self.phase)
        def rate(self): return self.ps * (self.gain * self.f - self.drift)          # d(phase)/dt now, ns/s
        def phase_at(self, t):
            for tt, ph in reversed(self.hist):
                if tt <= t: return ph
            return self.phase
        class _St:
            def __init__(s, sim): s.sim = sim
            def step(s, ns): s.sim.phase += ns; s.sim.steps.append(ns); return {"asked_ns": ns, "realised_ns": ns + 3, "sign": 1}
            def measure_plant(s, phc, delta, dwell, g_nom):            # the REAL probe logic, run against the sim's physics
                return measure_plant(phc, lambda: s.sim.phase, s.sim.advance, delta, dwell, g_nom)
    pins_ok = ({0: (2, 0), 1: (2, 1), 2: (0, 0), 3: (0, 0)}, 2)
    calls = {"rel": [], "est": 0}
    def release(ch): calls["rel"].append(ch); return [{"pin": p, "chan": c, "rc": 0} for p, c in ch.items()]
    def establish(): calls["est"] += 1; return {"pins_readback": "fake"}
    def decision(sim, sd, t_cap=None, ok=True, corr_age=60.0, **kw):
        """A decision about a mark captured at t_cap (default: now), with the sim's true phase then."""
        t_cap = sim.t if t_cap is None else t_cap
        ph = sim.phase_at(t_cap)
        d = {"ok": ok, "phase_ns": ph + rng.gauss(0, sd), "sd_ns": sd, "n_owners": 2, "label": "HD-A", "corr_age_s_max": corr_age,
             "corr_sd_ns_max": 10.0, "t_phc_ns": int(t_cap * 1e9 + ph)}
        d.update(kw); return d
    def make(sim, pol=None, **kw):
        # the control-law cases INHERIT their start frequency (the found-at-27,800 scenario); case 3d tests establishing it
        return RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim, Sim._St(sim), establish, release, lambda dev: pins_ok,
                           dict(POLICY, **dict({"step_above_ns": 50e6, "step_allowed": True, "remote_start_ppb": None}, **(pol or {}))), log, evs.append, now=sim.t,
                           phc_now_ns=sim.phc_now_ns, **kw)
    def run(sim, rc, n_dec, T, sd=15.0, latency=0.0, rows=None, true_tail=None, tail_from=None):
        """n_dec decisions T s apart; each describes a mark captured `latency` s before it is delivered."""
        for k in range(1, n_dec + 1):
            for s in range(int(T)):
                sim.advance(1.0); r = rc.tick(sim.t, dt=1.0)
                if rows is not None: rows.append(r)
                if true_tail is not None and tail_from is not None and k > tail_from: true_tail.append(abs(sim.phase))
            rc.on_decision(decision(sim, sd, t_cap=sim.t - latency), sim.t)

    # --- 1. cold start: PHC 7.3 s off, drift unknown, decisions every 30 s with 15 ns sd
    sim = Sim(-7_312_456_789.0, 27_800.0, 27_840.0)                       # natural drift 27,840 ns/s; found at 27,800 -> +12 ns/s residual (G)
    steps_hook = []
    rc = make(sim, on_step=lambda t, ns: steps_hook.append((t, ns))); kf = rc.kf
    assert rc.S == 1 and rc.plant["source"] == "measured" and abs(rc.plant["gain"] - G) < 1e-6 and sim.f == 27_800.0, rc.plant
    n_w0 = len(sim.writes)                                                    # the probe's three writes (+d, -d, back)
    assert rc.mode == "STARTING" and rc.tick(sim.t)["class"] == "local holdover"
    ph_dec = sim.phase; e = rc.on_decision(decision(sim, 15.0), sim.t)
    assert "step" in e and rc.steps == 1 and len(sim.steps) == 1 and abs(sim.steps[0] + ph_dec) < 100, (e, sim.steps, ph_dec)
    assert calls["rel"] == [{0: 0, 1: 0}] and calls["est"] == 1 and rc.mode == "REMOTE" and rc.kill_n and rc.qual == 0, (calls, rc.mode)
    assert abs(sim.phase) < 100 and e["step"]["watermark_reprove"] and steps_hook == [(sim.t, 7_312_456_789.0 - (sim.phase - sim.steps[0] - (-7_312_456_789.0)) * 0)] or steps_hook[0][1] > 7.3e9
    assert abs(kf.x[0]) < 1e-6 and math.sqrt(kf.P[0][0]) >= 50.0                   # pre-step history discarded
    # a mark captured BEFORE the step (pre-step PHC timescale) is refused as straddling the step; a mark inside the quiet window too
    e = rc.on_decision(decision(sim, 15.0, t_phc_ns=int(sim.t * 1e9 - 7_312_456_789 - 5e9)), sim.t)
    assert e["event"] == "ignored" and "spanned the step" in e["why"], e
    e = rc.on_decision(decision(sim, 15.0, t_phc_ns=sim.phc_now_ns() + int(60e9)), sim.t)
    assert e["event"] == "ignored" and "spanned the step" in e["why"], e
    for s in range(int(rc.step_quiet_ns / 1e9) + 1): sim.advance(1.0); rc.tick(sim.t, dt=1.0)
    # the set's EARLIEST mark decides the straddle (t_phc_first_ns): the epoch after the quiet window, the first mark before it
    e = rc.on_decision(decision(sim, 15.0, t_phc_ns=sim.phc_now_ns() + int(rc.step_quiet_ns) + int(10e9),
                                t_phc_first_ns=int(sim.t * 1e9 - 7_312_456_789 - 5e9)), sim.t)
    assert e["event"] == "ignored" and "spanned the step" in e["why"], e
    # run on: 90 decisions at 30 s; the phase must come inside 100 ns and stay, the gate must open after qual_n
    rows, true_tail = [], []
    run(sim, rc, 90, 30, rows=rows, true_tail=true_tail, tail_from=70)
    opened = [r for r in rows if r["gate_open"]]
    tail = [abs(r["phase_ns"]) for r in rows[-600:]]
    assert abs(sim.phase) < 60 and max(tail) < 150 and max(true_tail) < 150, (sim.phase, max(tail), max(true_tail))
    assert opened and not rc.kill_n and rc.qual >= 3 and rc.mode == "REMOTE", (len(opened), rc.kill_n, rc.qual)
    assert abs(sim.f - sim.drift / G) < 5.0, (sim.f, sim.drift / G)          # the drift was found: applied f cancels it
    writes = len(sim.writes) - n_w0; assert writes == 90, writes              # ONE write per accepted post-step decision, never per second
    assert 25 < rc.T_exp < 35, rc.T_exp                                       # the cadence was measured
    print(f"  1. cold start: stepped {sim.steps[0]/1e9:+.3f} s once (release -> step -> establish, pins preflighted, registered with the "
          f"owner), marks from captures spanning the step refused, then {writes} adjfine writes over 90 decisions (45 min); true phase "
          f"{sim.phase:+.1f} ns, worst TRUE phase over the last 10 min {max(true_tail):.0f} ns, applied {sim.f:.1f} ppb against the drift "
          f"{sim.drift / G:.1f}; simulated gate opened at +{opened[0]['t'] - T0:.0f} s; measured cadence {rc.T_exp:.0f} s")
    # --- 2. staleness -> HOLDOVER at f_nat (slew removed), gate closed, KILL_N asserted; a returning decision -> REMOTE
    sim.phase += 3000.0                                                       # a small move so the slew term is non-zero when it goes stale
    rc.on_decision(decision(sim, 15.0), sim.t); f_slewed = sim.f; t_last = sim.t
    while sim.t - t_last <= 905: sim.advance(1.0); r = rc.tick(sim.t, dt=1.0)
    assert rc.mode == "HOLDOVER" and not r["gate_open"] and r["kill_n"] and r["class"] == "local holdover", (rc.mode, r)
    assert sim.f != f_slewed and abs(sim.f - sim.drift / G) < 10.0, (sim.f, f_slewed, sim.drift / G)      # held f_nat, not the slewed f
    assert r["gate_closures"] >= 1 and r["gate_late_closures"] == 0
    rc.on_decision(decision(sim, 15.0), sim.t); assert rc.mode == "REMOTE" and rc.qual <= 1
    print(f"  2. 905 s without a decision -> HOLDOVER holding f_nat {sim.f:.1f} ppb (the slewed {f_slewed:.1f} dropped), gate closed, KILL_N "
          "asserted; one decision -> REMOTE")
    # --- 3. refused decisions change nothing; a far phase AFTER the one step is SLEWED, not stepped
    n_w = len(sim.writes); rc.on_decision(decision(sim, 15.0, ok=False, why="evidence spans fewer than 2 owners"), sim.t)
    assert len(sim.writes) == n_w and rc.n_refused == 1
    sim.phase += 8e6; sim.hist.append((sim.t, sim.phase))                    # a real 8 ms move after the step (10 ppm cap: ~13 min)
    e = rc.on_decision(decision(sim, 15.0), sim.t)
    assert "step" not in e and len(sim.steps) == 1 and e["steer"]["capped"] and abs(e["steer"]["slew_ppb"]) == POLICY["remote_max_ppb"], e["steer"]
    worst_over = [0.0]
    for k in range(100):
        for s in range(30): sim.advance(1.0); rc.tick(sim.t, dt=1.0)
        rc.on_decision(decision(sim, 15.0), sim.t)
        if sim.phase < 0: worst_over[0] = min(worst_over[0], sim.phase)
    assert abs(sim.phase) < 200 and worst_over[0] > -2000, (sim.phase, worst_over)
    print(f"  3. a refused decision writes nothing; an 8 ms move AFTER the one step is slewed at the {POLICY['remote_max_ppb']/1e3:.0f} ppm cap "
          f"(no second step), back to {sim.phase:+.0f} ns in 50 min, overshoot {worst_over[0]:+.0f} ns")
    # --- 3a. Caleb's cadence trap: 300 s decisions from 10 us, 1 ms and 6 ms, with 60 s of capture-to-decision latency, must
    #         converge without a limit cycle (tau_eff >= 2 T; the phase carried to now by the KF's rate)
    outs = []
    for start_ns in (10e3, 1e6, 6e6):
        s3 = Sim(start_ns, 27_800.0, 27_840.0); r3 = make(s3)
        r3.on_decision(decision(s3, 15.0), s3.t)                              # inside the step band: STARTING -> REMOTE, no step
        peak = [abs(start_ns)]
        for k in range(36):                                                   # 3 h at 300 s
            for s in range(300): s3.advance(1.0); r3.tick(s3.t, dt=1.0)
            r3.on_decision(decision(s3, 15.0, t_cap=s3.t - 60.0), s3.t)
            if k >= 24: peak.append(abs(s3.phase))
        outs.append((start_ns, s3.phase, max(peak[1:]) if len(peak) > 1 else None, r3.T_exp))
        assert abs(s3.phase) < 300 and max(peak[1:]) < 1000, (start_ns, s3.phase, max(peak[1:]))
    print("  3a. 300 s decisions with 60 s latency from 10 us / 1 ms / 6 ms: final " + ", ".join(f"{o[1]:+.0f}" for o in outs)
          + f" ns, worst over the last hour {max(o[2] for o in outs):.0f} ns, measured cadence {outs[0][3]:.0f} s (tau_eff = 2 T)")
    # --- 3b. the gate's bias term carries the corrections' sd; the gate's clock phase and timeout semantics
    assert rc.last_corr_sd == 10.0 and evs[-1].get("corr_sd_ns") == 10.0          # the decision's correction sd reaches the gate
    def gate_rc(clk):
        g = make(sim, {"remote_gate_clk_phase_s": clk})
        g.kf.reanchor(10.0, 0.0, 5.0, 1.0)                                   # a CONFIDENT filter: |phase| 10, sd 5
        g.mode, g.last_obs_t, g.last_corr_age, g.last_corr_sd, g.qual, g.kill_n = "REMOTE", T0, 10.0, 10.0, 9, False
        return g
    gc = gate_rc(0.0)
    assert not gc.would_open_row(T0 + 0.2)["gate_open"] and not gc.would_open_row(T0 + 0.7)["gate_open"]       # same second: pending
    r = gc.would_open_row(T0 + 1.1); assert r["gate_open"] and r["chk_bias"] and abs(r["bias_plus_ksd_ns"] - (10 + 3 * math.hypot(5, 10))) < 1e-6, r
    gc.last_corr_sd = 120.0                                                  # SigNetCorr publishes 107-127 ns tonight (Hardy)
    r = gc.would_open_row(T0 + 2.1); assert not r["chk_bias"] and not r["gate_open"] and r["gate_closures"] == 1 and r["gate_closed_at"] == T0 + 2.1, r
    gc.last_corr_sd = 10.0; gc.would_open_row(T0 + 3.1); r = gc.would_open_row(T0 + 4.1); assert r["gate_open"]
    r = gc.would_open_row(T0 + 6.8)                                          # a late row: closed at last_row + timeout
    assert not r["gate_open"] and r["gate_closed_at"] == T0 + 4.1 + 2.0 and r["gate_late_closures"] == 1, r
    gh = gate_rc(0.5)                                                        # an i210 PPS rising on the second clocks the gate at +0.5
    assert not gh.would_open_row(T0 + 0.2)["gate_open"] and gh.would_open_row(T0 + 0.7)["gate_open"]
    lat = []
    for clk in (0.0, 0.5):
        for k in range(40):
            gq = gate_rc(clk); gq.qual = 0
            t_first = T0 + 100 + rng.random(); t = t_first - 1.0 - rng.random(); t_pass = None
            while True:
                t += 1.0
                if t >= t_first: gq.qual = 9
                r = gq.would_open_row(t)
                if t_pass is None and r["chk_qual"]: t_pass = t
                if r["gate_open"]: break
                assert t < t_first + 4, (clk, t_first)
            lat.append((clk, r["gate_opened_at"] - t_pass))
    assert all(0 < l <= 1.0 for _, l in lat), (min(lat, key=lambda x: x[1]), max(lat, key=lambda x: x[1]))
    print("  3b. the gate's bias term is |phase| + k*hypot(KF sd, correction sd): a 120 ns correction closes it on a confident KF "
          "(closed_at = the row); a row 2.7 s late records closed_at = last row + 2.0; the gate clocks at +clk in the second (0.0 and 0.5 tested); "
          f"opened_at - want_open in ({min(l for _, l in lat):.2f}, {max(l for _, l in lat):.2f}] s over 80 random row offsets at both phases")
    # --- 3c. the PLANT SIGN is MEASURED, never assumed (the 2026-12-20 TimeHat runaway).  The probe reads +1 on the physical
    #         plant and -1 on an inverted one; the loop converges on BOTH because it follows the measurement; the OLD law (sign
    #         forced to -1 on the physical plant) must DIVERGE, which is what proves this case can fire; and a PHC that ignores
    #         adjfine fails the probe and then nothing is ever written.
    res = {}
    for name, ps, pol in (("physical", 1, None), ("inverted", -1, None), ("old law", 1, {"remote_plant_sign": -1})):
        s4 = Sim(-2e9, 27_800.0, 27_840.0, ps=ps); r4 = make(s4, pol=pol)
        r4.on_decision(decision(s4, 15.0), s4.t)                                # the one step
        for s in range(int(r4.step_quiet_ns / 1e9) + 1): s4.advance(1.0); r4.tick(s4.t, dt=1.0)
        peak = 0.0
        for k in range(80):                                                     # 40 min at 30 s
            for s in range(30): s4.advance(1.0); r4.tick(s4.t, dt=1.0)
            r4.on_decision(decision(s4, 15.0), s4.t); peak = max(peak, abs(s4.phase))
        res[name] = (r4.S, r4.plant.get("source"), s4.phase, peak, s4.f)
    assert res["physical"][:2] == (1, "measured") and abs(res["physical"][2]) < 200, res["physical"]
    assert res["inverted"][:2] == (-1, "measured") and abs(res["inverted"][2]) < 200, res["inverted"]
    assert res["old law"][:2] == (-1, "policy") and res["old law"][3] > 1e6, res["old law"]          # the mutant: away past 1 ms
    s5 = Sim(-2e9, 0.0, 0.0, gain=0.0); r5 = make(s5); n5 = len(s5.writes)
    e5 = r5.on_decision(decision(s5, 15.0), s5.t)
    assert r5.S is None and "probe" in (r5.step_blocked or "") and e5["event"] == "ignored" and len(s5.writes) == n5 and not s5.steps, (r5.plant, e5)
    print(f"  3c. plant sign MEASURED: +1 on the physical plant (final {res['physical'][2]:+.0f} ns), -1 on an inverted one (final "
          f"{res['inverted'][2]:+.0f} ns); the OLD law on the physical plant ran away to {res['old law'][3]/1e6:,.1f} ms in 40 min (the mutant "
          "fires); a PHC that ignores adjfine fails the probe, so every decision is ignored and nothing is written")
    # --- 1b. THE STEP CARRY (TimeHat 12-20: a 254 s old capture, -35.1 us left behind).  The decision carries the PHC's rate
    #         (Survey's phc_rate_ppb, measured from the marks' watermark frame rates); the step removes the phase NOW, and the
    #         rate seeds the KF.  MUTANT: the same decision without the rate leaves rate x age behind, as on TimeHat
    def carried(with_rate):
        sb = Sim(-8.45e9, 0.0, 139.0); rb = make(sb); lat = 254.0
        for _ in range(int(lat)): sb.advance(1.0)
        kw = ({"phc_rate_ppb": 0.0, "phc_rate_sd_ppb": 5000.0} if with_rate == "prior" else
              {"phc_rate_ppb": sb.rate() + rng.gauss(0, 2.0), "phc_rate_sd_ppb": 20.0} if with_rate else {})
        eb = rb.on_decision(decision(sb, 15.0, t_cap=sb.t - lat, t_phc_ns=int((sb.t - lat) * 1e9 + sb.phase_at(sb.t - lat)), **kw), sb.t)
        assert "step" in eb and rb.steps == 1, eb
        return sb, rb, eb
    sb, rb, eb = carried(True)
    assert abs(sb.phase) < 1_000 and abs(eb["step_carry_ns"] - sb.rate() * 254.0) < 1_000 and abs(rb.kf.x[1] - sb.rate()) < 10, \
        (sb.phase, eb.get("step_carry_ns"), rb.kf.x[1])
    assert eb["step"]["kf_rate_seed"]["sd_ppb"] == 20.0
    s0, r0, e0 = carried(False)
    sp, rp, ep_ = carried("prior")
    assert abs(s0.phase - s0.rate() * 254.0) < 1_000 and abs(s0.phase) > 30_000 and e0["step"]["kf_rate_seed"] is None, s0.phase
    # decide()'s 5 ppm PRIOR (0 +- 5000 ppb: no mark carried a rate) is not a measurement: treated as no rate, not carried, no seed
    assert ep_.get("phc_rate_unmeasured") and "step_carry_ns" not in ep_ and ep_["step"]["kf_rate_seed"] is None, ep_
    print(f"  1b. the step CARRIED by the decision's own rate: {sb.phase / 1e3:+.2f} us left after a 254 s old capture at "
          f"{sb.rate():+.0f} ns/s, the KF's rate seeded at {rb.kf.x[1]:+.1f}; without the rate (mutant) {s0.phase / 1e3:+.1f} us, TimeHat's case")
    # --- 3d. RULE 2 (Caleb): the start frequency is ESTABLISHED, not inherited.  The previous run left -55.7 ppm, outside wms's
    #         envelope; the default sets 0 BEFORE the probe, so the probe runs around 0 and the inherited value is logged.
    #         And a fatal run-ender at START means nothing is written at all.
    s6 = Sim(-2e9, -55_700.0, 0.0); n0 = len(logs)
    r6 = make(s6, pol={"remote_start_ppb": 0.0})
    assert s6.writes == [0.0, 10_000.0, -10_000.0, 0.0] and r6.f_inherited == -55_700.0 and r6.S == 1 and s6.f == 0.0, (s6.writes, r6.f_inherited)
    assert any("ESTABLISHED at +0.0 ppb" in l and "-55700.0" in l for l in logs[n0:]), logs[n0:]
    s7 = Sim(-2e9, -55_700.0, 0.0)
    r7 = make(s7, pol={"remote_start_ppb": 0.0}, enders=RunEnders({"dmesg": lambda: "igc eth1: PCIe link lost"}, {"dmesg": r"PCIe link lost"}, every_s=0.0))
    assert r7.mode == "ENDED" and s7.writes == [] and r7.S is None, (r7.mode, s7.writes)
    print("  3d. adjfine ESTABLISHED at 0 before the probe (the previous run's -55.7 ppm logged, not inherited); the probe runs "
          "around 0; a fatal ender at START -> ENDED with NOTHING written")
    # --- 4. run-enders: ENDED, frequency held, later decisions ignored, the reason logged
    states = {"dmesg": "clean", "carrier_changes": "3"}
    warns = []
    en = RunEnders({"dmesg": lambda: states["dmesg"], "carrier_changes": lambda: states["carrier_changes"]},
                   {"dmesg": r"link lost|Tx Unit Hang|Reset adapter"}, every_s=10.0, warn=warns.append)
    rc.enders = en; sim.advance(1.0); rc.tick(sim.t, dt=1.0); assert rc.mode == "REMOTE"
    states["dmesg"] = "2026-12-18T15:00:00,123456+00:00 igc 0000:01:00.0 eth1: PCIe link lost"
    for s in range(10): sim.advance(1.0); r = rc.tick(sim.t, dt=1.0)
    assert rc.mode == "ENDED" and "link lost" in rc.reason and r["kill_n"] and not r["gate_open"], (rc.mode, rc.reason)
    f_end = sim.f; e = rc.on_decision(decision(sim, 15.0), sim.t)
    assert e["event"] == "ignored" and sim.f == f_end
    en2 = RunEnders({"carrier_changes": lambda: states["carrier_changes"]}, every_s=10.0)
    assert en2.poll(0.0)[0] is None; states["carrier_changes"] = "4"; assert "carrier_changes changed" in en2.poll(20.0)[0]
    def boom(): raise PermissionError("dmesg: read kernel buffer failed")
    def gone(): raise FileNotFoundError("/sys/class/ptp/ptp0/clock_name")
    en3 = RunEnders({"dmesg": boom, "clock_name": lambda: "98b78523d913"}, {"dmesg": r"link lost"}, every_s=0.0, warn=warns.append)
    assert en3.poll(0.0)[0] is None and en3.poll(1.0)[0] is None and len(warns) == 1 and "DISARMED" in warns[0]
    en4 = RunEnders({"clock_name": gone}, every_s=0.0, warn=warns.append)
    why, _ = en4.poll(0.0); assert why and "GONE" in why and len(warns) == 1, (why, warns)                 # ENOENT is fatal, not a warning
    stale = "2026-12-18T14:00:00+00:00 igc eth1: PCIe link lost"; fresh = "2026-12-18T16:00:00+00:00 igc eth1: PCIe link lost"
    t_run = dmesg_line_time("2026-12-18T15:00:00+00:00 x")
    assert dmesg_recent([stale], t_run) == "clean" and dmesg_recent([stale, fresh], t_run) == fresh and dmesg_recent(["igc: link lost"], t_run) != "clean"
    rc4 = make(sim, enders=RunEnders({"pci_vendor": lambda: "vendor 0xffff"}, {"pci_vendor": r"0xffff"}))
    assert rc4.mode == "ENDED" and "at START" in rc4.reason and rc4.on_decision(decision(sim, 15.0), sim.t)["event"] == "ignored"
    # the PHC-ticks probe: frozen -> fatal; rate off -> fatal; a noted step re-baselines once
    clk = {"mono": 10 ** 12, "phc": 5 * 10 ** 12, "rate": 1.0}
    def gt(c): return clk["mono"] if c == 1 else clk["phc"]
    pt = PhcTicks(gt, 7, 1000.0)
    assert pt().startswith("ticking"); clk["mono"] += 10 ** 10; clk["phc"] += 10 ** 10 + 5 * 10 ** 5; assert pt().startswith("ticking (+50")
    clk["mono"] += 10 ** 10; assert pt().startswith("FROZEN")
    clk["mono"] += 10 ** 10; clk["phc"] += 10 ** 10 + 7 * 10 ** 9; pt.note_step(0); assert "rebased" in pt()
    clk["mono"] += 10 ** 10; clk["phc"] += 10 ** 10 + 7 * 10 ** 9; assert pt().startswith("RATE OFF")
    en5 = RunEnders({"phc_ticks": pt}, {"phc_ticks": r"FROZEN|RATE OFF"}, every_s=0.0)
    clk["mono"] += 10 ** 10; clk["phc"] += 10 ** 10; assert en5.poll(0.0)[0] is None
    clk["mono"] += 10 ** 10; assert "FROZEN" in en5.poll(1.0)[0]
    print("  4. 'PCIe link lost' in dmesg -> ENDED, frequency held, decisions ignored; a carrier_changes increment ends a run too; a raising "
          "probe warns once and disarms only itself, ENOENT is GONE and fatal; a dmesg line from before the run is ignored, an unstamped one "
          "counts; vendor 0xffff at START -> ENDED; PhcTicks: frozen and rate-off fatal, a noted step re-baselines")
    # --- 5. the preflight refuses BEFORE any release: (i) both EXTTS channels held by other pins; (ii) TimeHat's table with the
    #        default pins (SDP1 is the harness's EXTTS ch0 -- Caleb's blocking case); (iii) the harness's ch0 makes SDP0 borrow ch1
    for label, table in (("both channels busy", {0: (2, 0), 1: (2, 1), 2: (1, 0), 3: (1, 1)}),
                         ("TimeHat with default pins", {0: (2, 0), 1: (1, 0), 2: (0, 0), 3: (2, 1)})):
        sim2 = Sim(-2e9, 0.0, 0.0); calls2 = {"rel": 0}
        rc2 = RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim2, Sim._St(sim2), establish,
                          lambda ch: calls2.__setitem__("rel", calls2["rel"] + 1), lambda dev: (table, 2), dict(POLICY), log, evs.append, now=T0)
        e = rc2.on_decision(decision(sim2, 15.0), T0)
        assert e["event"] == "step_failed" and "preflight" in e["error"] and calls2["rel"] == 0 and not sim2.steps and rc2.mode == "HOLDOVER", (label, e)
        assert rc2.on_decision(decision(sim2, 15.0), T0 + 1)["event"] == "ignored"                # blocked until a human looks
    assert "not ours to release" in e["error"] and "SDP1" in e["error"], e["error"]
    assert preflight_release({0: (2, 0), 1: (1, 0), 2: (0, 0), 3: (2, 1)}, 2, [3, 0]) == {0: 1, 3: 1}   # TimeHat's RIGHT pins: comb SDP3; ch0 is the harness's
    # (iv) a release that fails after the first pin: establish() runs once, the bench is defined, HOLDOVER with the step blocked;
    #      (v) establish itself failing after a good step -> ENDED "pins undefined"
    sim5 = Sim(-2e9, 0.0, 0.0); c5 = {"est": 0}
    def rel_half(ch): raise RuntimeError("sdprelease refused SDP1 (rc 13); released so far [0]: EACCES")
    def est5(): c5["est"] += 1; return {"pins_readback": "ok"}
    rc5 = RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim5, Sim._St(sim5), est5, rel_half, lambda dev: pins_ok, dict(POLICY), log, evs.append, now=T0)
    e = rc5.on_decision(decision(sim5, 15.0), T0)
    assert e["event"] == "step_failed" and c5["est"] == 1 and rc5.mode == "HOLDOVER" and not sim5.steps and rc5.step_blocked, (e, c5, rc5.mode)
    sim7 = Sim(-2e9, 0.0, 0.0)
    class BadSt:
        def step(s, ns): sim7.phase += ns // 3; raise RuntimeError("step asked -2000.000 ms, PHC moved +667 ms: refusing")
    rc7 = RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim7, BadSt(), establish, release, lambda dev: pins_ok, dict(POLICY), log, evs.append, now=T0)
    e = rc7.on_decision(decision(sim7, 15.0), T0)
    assert e["event"] == "step_failed" and rc7.mode == "HOLDOVER" and rc7.step_blocked and math.sqrt(rc7.kf.P[0][0]) >= abs(e["phase_ns"]) - 1, (e, math.sqrt(rc7.kf.P[0][0]))
    sim6 = Sim(-2e9, 0.0, 0.0)
    def est6(): raise PermissionError("open('/dev/ptp0'): EACCES")
    rc6 = RemoteClock(BBGKalman([Arm("remote", 15.0, bias=False)]), sim6, Sim._St(sim6), est6, release, lambda dev: pins_ok, dict(POLICY), log, evs.append, now=T0)
    e = rc6.on_decision(decision(sim6, 15.0), T0)
    assert e["event"] == "step_failed" and rc6.mode == "ENDED" and "undefined" in rc6.reason and len(sim6.steps) == 1, (e, rc6.mode, rc6.reason)
    print("  5. preflight refuses, NOTHING released: both EXTTS channels busy; TimeHat's table with the default pins (SDP1 reads EXTTS: "
          "'not ours'); with comb_pin 3 the release borrows ch1 for SDP0. A release failing after the first pin -> establish() once, "
          "HOLDOVER, step blocked; a stepper that raises after moving leaves the KF's phase sd = |ph|; establish failing after the step -> ENDED 'pins undefined'")
    # --- 6. the row and the blind stepper on a fake clock pair
    r = rc.would_open_row(sim.t); assert row_csv(r).count(",") == len(ROW_COLS) - 1 and set(r["checks"]) == {"mode", "bias", "obs_age", "corr_age", "qual", "kill_n"}
    assert all(("chk_" + k) in ROW_COLS for k in r["checks"])
    class FakePhc:
        clkid = 7
        def __init__(s): s.off = 5_000_000; s.sign = -1; s.f = 0.0
        def _adjoffset_raw(s, ns): s.off += s.sign * ns
        def get_freq_ppb(s): return s.f
        def set_freq_ppb(s, v): s.f = v
    fp = FakePhc(); clock = {"mono": 10 ** 12}
    def gettime(clkid): clock["mono"] += 1000; return clock["mono"] + (fp.off if clkid == 7 else 0)
    BlindStepper.sign = None; bs = BlindStepper(fp, gettime)
    st = bs.step(-3_000_000)
    assert st["sign"] == -1 and abs(st["realised_ns"] + 3_000_000) < 5000 and fp.off == 2_000_000, (st, fp.off)
    def fwait(dt): fp.off += G * fp.f * dt                                    # a positive adjfine speeds the PHC against MONOTONIC
    m = bs.measure_plant(fp, 10000.0, 2.0, G, wait=fwait)
    assert m["sign"] == 1 and abs(m["gain"] - G) < 1e-3 and fp.f == 0.0 and abs(fp.off - 2_000_000) < 5000, (m, fp.f, fp.off)
    print(f"  6. would-open row has {len(ROW_COLS)} columns; blind stepper measured an INVERTED kernel sign and realised {st['realised_ns']/1e6:+.3f} ms "
          f"against MONOTONIC (no REALTIME read); its plant probe read adjfine sign {m['sign']:+d}, gain {m['gain']:.4f}, frequency restored")
    print("bbgld_remote selftest OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
