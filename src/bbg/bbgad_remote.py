#!/usr/bin/env python3
"""bbgad@remote -- the REMOTE-GNSS arm for a BBG clock with no GNSS of its own (2026-12-18).

docs/design/bbgld-cold-start-from-hd-radio.md, "The executive: a no-GNSS start".  Stateless, the churn tier: it holds nothing
a restart cannot rebuild from the caster and the local logs.

  in:  /SIGNET from the caster (outbound GET, like every connection a clock makes): bbgnd's SigNetCorr VERSION 2 for every
       mark-on-grid SigClock (rtcm1313.sigcorr2_decode; version-1 PN511 corrections on the same mount are skipped).
       The local producing arms' MARK logs (bbgad@hdradio, bbgad@atsc3: one rtcm1313.mark_to_json line per observation),
       tailed from their current end, so an old observation is never replayed as a fresh one.
  decide: bbgld_coldstart.decide on each CAPTURE SET -- the marks whose PHC times fall within --group-s of each other (one
       label station plus the marks that check it) -- with the station owners from --owners (JSON {sigclock: owner}).
  out: to bbgld's socket, {"remote": {...}} for EVERY decision, accepted or refused, so bbgld's would-open log sees each one;
       a JSON line per decision to --log; a health report.

Times.  A mark's time is the producer's PHC time, which on a no-GNSS clock is wrong by the very error being estimated.  So
the message carries `t_phc_ns` (decide()'s epoch: the most precise mark's PHC time, every other mark carried there by the
watermark's own rate, `phc_rate_ppb`) and `phase_ns` (the PHC's error, PHC - GPS, at that PHC time) and keeps
them apart from `t`, the host's REALTIME at send (for transit latency only).  Nothing here subtracts a PHC time from a
REALTIME one, and bbgld must not either (the cold-start run's blind rule).  Correction ages come from the message's own two
stamps plus the time since receipt on the MONOTONIC clock: no local wall clock enters a decision.

    bbgad_remote.py --caster gt:2113 --marks-log /var/lib/bbgld/hd-marks.jsonl --marks-log /var/lib/bbgld/a3-marks.jsonl \\
                    --owners /etc/bbg/owners.json [--sock /run/bbgld/bbgad.sock]           bbgad_remote.py --selftest
"""
import argparse, json, math, os, socket, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rtcm1313 as R                                                   # noqa: E402
import bbgld_coldstart as CS                                           # noqa: E402
import bbgld_nts as NT                                                    # noqa: E402

VERSION = "remote-2026-12-18a"
MARKS_LOGS = ["/var/lib/bbgld/hdradio-marks.jsonl", "/var/lib/bbgld/atsc3-marks.jsonl"]   # bbgad@hdradio / bbgad@atsc3 defaults
LOCK = threading.Lock()
LATEST = {}                      # sigclock -> sigcorr2_decode dict + "rx_mono" (receipt on the monotonic clock)


# ------------------------------------------------------------------ /SIGNET
def signet_reader(caster, mount, stop=None, latest=LATEST):
    """Keep the latest SIGCORR v2 per SigClock.  Reconnects forever (or until `stop` is set)."""
    while not (stop and stop.is_set()):
        try:
            h, p = caster.split(":"); s = socket.create_connection((h, int(p)), timeout=30)
            s.sendall(f"GET /{mount} HTTP/1.0\r\nUser-Agent: NTRIP bbgad-remote/{VERSION}\r\n\r\n".encode())
            head = s.recv(64)
            if not head.startswith(b"ICY 200") and not head.startswith(b"HTTP/1.1 200"):
                raise ConnectionError(f"no live /{mount} ({head[:20]!r})")
            buf = head.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in head else b""
            s.settimeout(5 if stop else 120); unknown_seen = set()
            while not (stop and stop.is_set()):
                frames, used = R.parse_frames(buf); buf = buf[used:]
                for pl in frames:
                    d = R.sigcorr2_decode(pl)                    # None for a version-1 (PN511) correction: skipped
                    if d is None:
                        # a SIGCORR version this decoder does not know is NOT skipped quietly (SIGCORR v3, 2026-12-19: a consumer
                        # left on an older decoder would otherwise age its cached corrections to stale with nothing in its log)
                        v = R.sigcorr_version(pl)
                        if v not in (None, 1) and v not in unknown_seen:
                            unknown_seen.add(v); print(f"SIGCORR version {v} on /{mount} is not one this decoder reads {R.SIGCORR_VERSIONS}: update the host", flush=True)
                    if d and d["kind"] == "SigNetCorr":
                        d["rx_mono"] = time.monotonic()
                        with LOCK: latest[d["sigclock"]] = d
                try:
                    c = s.recv(4096)
                except socket.timeout:
                    if stop: continue
                    raise
                if not c: raise ConnectionError("caster closed /" + mount)
                buf += c
        except Exception as e:
            if stop and stop.is_set(): return
            print(f"signet read: {type(e).__name__}: {e}; retry in 15 s", flush=True)
            (stop.wait(15) if stop else time.sleep(15))


def corrs_now(latest=LATEST, now_mono=None):
    """The corrections as bbgld_coldstart.decide takes them, each age advanced by the time since receipt (monotonic)."""
    nm = time.monotonic() if now_mono is None else now_mono
    with LOCK: items = list(latest.items())
    out = {}
    for name, d in items:
        c = dict(d); c["age_rx_s"] = max(0.0, nm - d["rx_mono"]); c["age_s"] = float(d["age_s"]) + c["age_rx_s"]; out[name] = c
    return out                       # age_rx_s: time in THIS host's hands since receipt, over which sd_omega grows the bias error
                                     # (bbgld_coldstart's uncertainty window); the published sd_theta covers the age before publication


# ------------------------------------------------------------------ the marks logs
class MarkTail:
    """Tail one marks log from its current END (a restart never replays old marks as fresh); survives truncation."""
    def __init__(self, path, from_start=False):
        self.path, self.off = path, 0
        if not from_start:
            try: self.off = os.path.getsize(path)
            except OSError: self.off = 0

    def read_new(self):
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return []
        if size < self.off: self.off = 0                             # truncated or rotated: start over
        if size == self.off: return []
        with open(self.path, "rb") as f:
            f.seek(self.off); chunk = f.read(size - self.off)
        last_nl = chunk.rfind(b"\n")
        if last_nl < 0: return []                                     # a partial line: wait for its newline
        self.off += last_nl + 1
        out = []
        for raw in chunk[:last_nl].split(b"\n"):
            if not raw.strip(): continue
            try: out.append(R.mark_from_json(raw.decode()))
            except Exception as e: print(f"marks {self.path}: bad line skipped ({type(e).__name__}: {e})", flush=True)
        return out


def to_obs(m):
    """A MARK line -> the observation bbgld_coldstart.decide takes.  sd includes the producer's systematic sds (the band-delay
    bound, pre-injection, chain), as the consumer's rule requires."""
    if m.get("slewed"):
        # the producing arm says bbgld slewed or STEPPED the PHC while this capture was open (bbgld's capture message carries
        # `slewed`; the arms are asked to copy it into the mark): its PHC times straddle the move, so it is not an observation
        return None
    sysd = m.get("systematic_sd_ns") or {}
    sd = math.sqrt(float(m["sd_ns"]) ** 2 + sum(float(v) ** 2 for v in sysd.values()))
    return {"sigclock": m.get("sigclock"), "freq_hz": m.get("freq_hz"), "mark_ns": int(m["mark_gps_ns"]),
            "label_gps_ns": m.get("label_gps_ns"), "sd_ns": sd, "wms_verdict": m.get("wms_verdict"), "t_phc_ns": int(m["t_gps_ns"]),
            "capture_id": m.get("capture_id"), "producer": m.get("producer"),
            # the watermark's rate in this capture: decide() carries every mark of a set to ONE epoch with it (Survey, 2026-12-20)
            "frame_rate_ppb": m.get("frame_rate_ppb"), "frame_rate_sd_ppb": m.get("frame_rate_sd_ppb"), "wm_rate_sd_ppb": m.get("wm_rate_sd_ppb")}


def group_sets(obs, group_s):
    """Capture sets: observations whose PHC times fall within group_s of the set's first, in time order."""
    sets, cur = [], []
    for o in sorted(obs, key=lambda o: o["t_phc_ns"]):
        if cur and o["t_phc_ns"] - cur[0]["t_phc_ns"] > group_s * 1e9:
            sets.append(cur); cur = []
        cur.append(o)
    if cur: sets.append(cur)
    return sets


# ------------------------------------------------------------------ the decision and its message
def decide_set(obs, corrs, owners, policy=None, nts=None):
    d = CS.decide(corrs, [dict(o) for o in obs], owners, policy, nts=nts)
    used = {o["sigclock"] for o in obs if o.get("sigclock") in corrs}
    ages = [corrs[n]["age_s"] for n in used]
    # the corrections' own published sd (a BIAS common to every decision until the correction changes; bbgld's gate adds it to
    # the KF's sd rather than letting repeated decisions average it away, Hardy 2026-12-18)
    sds = [float(corrs[n].get("sd_theta_ns") or 0.0) for n in used]
    # t_phc_ns is the PHC time the phase is FOR: decide()'s epoch, the most precise mark's own time, every other mark carried
    # there by phc_rate_ppb (Survey, 2026-12-20).  Before the carry it was the latest mark, and the phase a mean over marks seconds
    # apart.  t_phc_first_ns is the earliest mark of the set (a capture that straddled a step is judged by it)
    ep = d.get("epoch_phc_ns")
    t_phc = int(ep) if ep is not None else max(o["t_phc_ns"] for o in obs)
    msg = {"t": time.time(), "t_phc_ns": t_phc, "t_phc_first_ns": min(o["t_phc_ns"] for o in obs), "ok": bool(d["ok"]), "why": d.get("why"),
           "phc_rate_ppb": d.get("phc_rate_ppb"), "phc_rate_sd_ppb": d.get("phc_rate_sd_ppb"),
           "n_obs": len(obs), "stations": sorted({o["sigclock"] for o in obs if o.get("sigclock")}),
           "corr_age_s_max": (max(ages) if ages else None), "corr_sd_ns_max": (max(sds) if sds else None),
           "n_refusals": len(d.get("refusals", [])), "refusals": [r.get("refused") for r in d.get("refusals", [])][:8],
           # the anchor and NTS's VERDICT travel to bbgld; NTS's estimate of the PHC's error does not (the decision record holds it)
           "anchor": d.get("anchor"), "nts_why": (nts or {}).get("why") if nts is not None else None}
    if d["ok"]:
        msg.update(phase_ns=float(d["step_ns"]), phase_frac=str(d["step_ns"]), sd_ns=float(d["sd_ns"]), label=d["label"],
                   owners=d["owners"], n_owners=len(d["owners"]), first_blind_n=d["first_blind_n"], would_open=bool(d["would_open"]),
                   operators=d.get("operators"), fine=d.get("fine"), confirmations=d.get("confirmations"))
    else:
        msg.update(phase_ns=None, sd_ns=None, would_open=False)
    return msg, d


def send(sock, obj):
    sock.sendall((json.dumps(obj, allow_nan=False, default=str) + "\n").encode())


HOLD_S, QUIET_S = 120.0, 45.0      # a capture set is decided once it is this old AND this quiet (wall time since its marks ARRIVED)
PENDING = []                       # observations read but not yet decided: a set stays open across polls until it is quiet


def _state(msg):
    # BLIND (TimeHat): the journal line never carries the phase -- an accepted decision's phase IS the PHC's error, to ns.
    # It goes to bbgld and to the decision record, not to anything an agent's monitor reads
    if not msg["ok"]: return f"refused: {msg['why']}"
    return (f"ACCEPTED, anchor {msg['anchor']} ({msg['label']}), sd {msg['sd_ns']:.0f} ns, "
            + (f"{len(msg.get('operators') or [])} NTS operators" if msg["anchor"] == "nts" else f"owners {msg['n_owners']}"))


def _record(msg, d, dry=False):
    r = {"msg": msg, "candidates": d.get("candidates"), "refusals": d.get("refusals"), "nts": d.get("nts"),
         "chain": d.get("chain"), "labels": d.get("labels"), "evidence": d.get("evidence")}
    if dry: r["dry_run"] = True
    return json.dumps(r, default=str) + "\n"


def run_once(tails, corrs, owners, policy, group_s, sock, logf, now=None, hold_s=HOLD_S, quiet_s=QUIET_S, nts_feed=None, nts_dry=False):
    """Read every new mark, decide per set, send and log.  -> the messages sent (for the selftest).

    A set is HELD across polls (the lead, 2026-12-19, after TimeHat's first label decision was refused with ZERO checker rows):
    the HD arm writes a capture's label a minute or more after the solve and the atsc3 arm writes its RF12 mark at its own
    time, so grouping only the marks read in ONE 2 s poll put every capture's marks in sets of one, and the label never met
    its other-period checker.  Now a set is decided when hold_s has passed since its first mark ARRIVED and quiet_s since its
    last, or 5 x hold_s regardless; hold_s = 0 decides at once (the selftest's single-poll cases)."""
    now = time.time() if now is None else now
    for t in tails:
        for o in (to_obs(m) for m in t.read_new()):
            if o is not None: o["_arrived"] = now; PENDING.append(o)
    out, keep = [], []
    for s in group_sets(PENDING, group_s):
        first = min(o["_arrived"] for o in s); last = max(o["_arrived"] for o in s)
        if not (hold_s <= 0 or (now - first >= hold_s and now - last >= quiet_s) or now - first >= 5 * hold_s):
            keep.extend(s); continue
        s = [{k: v for k, v in o.items() if k != "_arrived"} for o in s]
        # NTS at the set's own PHC time (bbgld_nts: exchanges re-referenced to the PHC, consensus over operators); None = no feed
        nts = NT.consensus(nts_feed.snapshot(), max(o["t_phc_ns"] for o in s), policy) if nts_feed is not None else None
        if nts is not None and nts_dry:
            # DRY RUN: the NTS path is decided and RECORDED beside the live decision, which stays the label path (nothing NTS-anchored
            # reaches bbgld, so nothing NTS-anchored can step the PHC).  Arming is a flag change, after review
            msg_d, d_d = decide_set(s, corrs, owners, policy, nts=nts)
            if logf is not None: logf.write(_record(msg_d, d_d, dry=True)); logf.flush()
            print(f"remote: set of {msg_d['n_obs']} ({', '.join(msg_d['stations'])}): NTS DRY RUN: {_state(msg_d)}", flush=True)
            nts = None
        msg, d = decide_set(s, corrs, owners, policy, nts=nts)
        out.append(msg)
        if sock is not None:
            try: send(sock, {"remote": msg})
            except Exception as e: print(f"bbgld socket: {type(e).__name__}: {e}", flush=True)
        if logf is not None: logf.write(_record(msg, d)); logf.flush()
        print(f"remote: set of {msg['n_obs']} ({', '.join(msg['stations'])}): {_state(msg)}", flush=True)
    PENDING[:] = keep
    return out


def nts_health(feed):
    """The NTS feed's state for the health line: operators agreeing now and the half-width.  Never the PHC's error (BLIND)."""
    if feed is None: return ""
    rows = feed.snapshot()
    if not rows: return "; NTS: no exchanges yet" + (f" ({feed.fault})" if feed.fault else "")
    c = NT.consensus(rows, max(r["t_phc_ns"] for r in rows))
    return (f"; NTS {c['n_operators']}/{c['n_heard']} operators agree, half-width {c['h_ns'] / 1e6:.1f} ms" if c["ok"]
            else f"; {c['why']}")


def connect_bbgld(path):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.connect(path)
    send(s, {"hello": {"observer": "remote", "version": VERSION, "arms": []}})
    return s


def main():
    ap = argparse.ArgumentParser(description="bbgad@remote -- remote-GNSS arm: SigNetCorrs + local marks -> bbgld")
    ap.add_argument("--caster", default="gt:2113"); ap.add_argument("--mount", default="SIGNET")
    ap.add_argument("--marks-log", action="append", default=None,
                    help=f"a producing arm's MARK JSONL (repeatable); default {MARKS_LOGS} (the arms' own defaults, Survey 2026-12-18)")
    ap.add_argument("--owners", default="/etc/bbg/owners.json", help="JSON {sigclock: owner}")
    ap.add_argument("--policy", default=None, help="JSON overrides for bbgld_coldstart.POLICY (min_owners, max_age_s, ...)")
    ap.add_argument("--group-s", type=float, default=60.0, help="marks within this many seconds (PHC) form one capture set "
                    "(a capture's HD and RF12 excursions are up to ~30 s apart; captures are 300 s or more apart)")
    ap.add_argument("--hold-s", type=float, default=HOLD_S, help="decide a set this many seconds after its first mark arrived ...")
    ap.add_argument("--quiet-s", type=float, default=QUIET_S, help="... and this many after its last (the two arms write minutes apart)")
    ap.add_argument("--poll-s", type=float, default=2.0)
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--log", default="/var/lib/bbgld/remote-decisions.jsonl")
    ap.add_argument("--from-start", action="store_true", help="read the marks logs from their beginning (replay; never on a live clock)")
    ap.add_argument("--nts-rawstats", default=None, help="ntpd's rawstats file (e.g. /var/log/ntpsec/rawstats): enables the NTS anchor "
                    "(Bob, 2026-12-20); ntpd must be measure-only (every server noselect, `disable ntp`)")
    ap.add_argument("--nts-dry-run", action="store_true", help="decide and record the NTS path beside every decision, but send bbgld "
                    "only the label path's (so nothing NTS-anchored can step the PHC)")
    ap.add_argument("--ptp", default="/dev/ptp0", help="the PHC the marks are stamped on (for the NTS feed's PHC - REALTIME ring)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    owners = json.load(open(a.owners)) if os.path.exists(a.owners) else {}
    if not owners: print(f"WARNING: no owners file at {a.owners}: every decision will fail min_owners", flush=True)
    policy = json.load(open(a.policy)) if a.policy else None
    threading.Thread(target=signet_reader, args=(a.caster, a.mount), daemon=True).start()
    feed = None
    if a.nts_rawstats:
        feed = NT.NtsFeed(a.nts_rawstats, a.ptp); threading.Thread(target=feed.run, daemon=True).start()
    # the HD arm writes a MARK line only for a LABELLED observation (HD mark-only stays bbgld-local); the atsc3 arm writes
    # every accepted one, label None.  A missing file is tailed from its creation (MarkTail reads size 0 until it appears).
    tails = [MarkTail(p, a.from_start) for p in (a.marks_log if a.marks_log is not None else MARKS_LOGS)]
    logf = open(a.log, "a") if a.log else None
    sock = None; last_health = 0.0; n_ok = n_ref = 0
    print(f"bbgad@remote {VERSION}: /{a.mount} from {a.caster}; marks {a.marks_log}; owners {sorted(owners)}", flush=True)
    while True:
        if sock is None:
            try: sock = connect_bbgld(a.sock)
            except OSError as e:
                print(f"bbgld socket {a.sock}: {e}; retry", flush=True); time.sleep(5); continue
        msgs = run_once(tails, corrs_now(), owners, policy, a.group_s, sock, logf, hold_s=a.hold_s, quiet_s=a.quiet_s, nts_feed=feed,
                        nts_dry=a.nts_dry_run)
        n_ok += sum(1 for m in msgs if m["ok"]); n_ref += sum(1 for m in msgs if not m["ok"])
        if time.time() - last_health > 60:
            c = corrs_now(); fresh = sum(1 for d in c.values() if d["age_s"] < CS.POLICY["max_age_s"])
            try:
                send(sock, {"health": {"key": "remote:feed", "ok": fresh > 0, "max_age_s": 180, "t": time.time(),
                                       "summary": f"{fresh}/{len(c)} SigNetCorrs fresh; decisions ok {n_ok} refused {n_ref}" + nts_health(feed)}})
            except Exception as e:
                print(f"bbgld socket: {e}; reconnecting", flush=True); sock = None
            last_health = time.time()
        time.sleep(a.poll_s)


# ------------------------------------------------------------------ selftest
def _selftest():
    """A real in-process caster carrying bbgnd-shaped SIGCORR v2 frames, three MARK lines at a hidden PHC error through the
    tail -> group -> decide -> message path to a fake bbgld socket: the phase recovers E to the RF12 mark's precision with two
    owners; a stale correction refuses with its age; a label-only set refuses on owners; the tail never replays."""
    import tempfile, types
    from fractions import Fraction
    import bbgnd_caster as C
    spw = "s"; C.READER_PW[0] = "r"
    ls = socket.socket(); ls.bind(("127.0.0.1", 0)); ls.listen(8); port = ls.getsockname()[1]
    def acc():
        while True:
            c, ad = ls.accept(); threading.Thread(target=C.serve, args=(c, ad, spw), daemon=True).start()
    threading.Thread(target=acc, daemon=True).start()
    TF = Fraction(65536 * 10 ** 9, 44100); P12 = Fraction(2218 * 10 ** 6, 9); G12 = Fraction(100_300_0000, 9)
    T = 1_480_000_000 * 10 ** 9 + 123_456_789; E = Fraction(-7_312_456_789_321, 1000); NOW = T + 60 * 10 ** 9
    B = {"HD-A": 3 * 3600e9 + 17.25e9 + 123456.0, "HD-B": 15.9e9 + 7_500.0, "RF12": 15.438e9 + 1_234.0}
    FREQ = {"HD-A": 100_100_000, "HD-B": 100_300_000, "RF12": 207_000_000}
    owners = {"HD-A": "owner1", "HD-B": "owner2", "RF12": "owner3"}
    def corr_frame(sc, period, phase, sd, age_s=60.0, flags=2):
        return R.sigcorr2_encode(sc, FREQ[sc], 3 if period == TF else 4, NOW - int(age_s * 1e9), B[sc], 0.0, sd, 0.0, 0.0, 2,
                                 flags, "FoB0", period, float(phase), 0, 0, NOW)
    # the publisher: SOURCE /SIGNET, as bbgnd does; a version-1 heartbeat first, which the reader must skip
    pub = socket.create_connection(("127.0.0.1", port)); pub.sendall(f"SOURCE {spw} /SIGNET\r\nSource-Agent: NTRIP t\r\n\r\n".encode())
    assert pub.recv(64).startswith(b"ICY 200")
    pub.sendall(R.hb_encode("bbgnd", NOW, "?", "deadbee", None, None, 0))
    for sc, P, g, sd in (("HD-A", TF, 0, 50.0), ("HD-B", TF, 0, 50.0), ("RF12", P12, G12, 10.0)):
        pub.sendall(corr_frame(sc, P, g, sd))
    latest = {}; stop = threading.Event()
    rd = threading.Thread(target=signet_reader, args=(f"127.0.0.1:{port}", "SIGNET", stop, latest), daemon=True); rd.start()
    for _ in range(100):
        with LOCK: n = len(latest)
        if n == 3: break
        time.sleep(0.05)
    assert n == 3, f"reader kept {n} of 3 SigNetCorrs"
    c0 = corrs_now(latest)
    assert all(abs(c0[k]["age_s"] - 60.0) < 2.0 for k in c0) and c0["RF12"]["observable_code"] == 4, c0["RF12"]
    # the marks log: one capture set at the hidden error E, written by two "arms"
    def mark(sc, P, g, sd, label, t_off_ns=0):
        # the frame that ARRIVES just after T + t_off (true arrival = label + B), so a set's marks sit seconds apart in PHC time as
        # a capture's do; t_gps_ns is the mark's own PHC time, as both arms write it.  (Before the epoch carry the label was counted
        # from T, which put HD-A's mark three hours from the others; nothing then depended on a mark's time.)  The PHC is held
        # still and the stations on frequency, so the watermark's frame rate is 0
        n = int((T + t_off_ns - Fraction(B[sc]) - g) / P) + 1; lab = g + n * P
        m = int(lab + Fraction(B[sc]) + E + Fraction(sd * 0.3))
        return R.mark_to_json({"producer": "TimeHat", "sigclock": sc, "observable": 3 if P == TF else 4, "freq_hz": FREQ[sc],
                               "t_gps_ns": m, "mark_gps_ns": m, "frame_rate_ppb": 0.0, "frame_rate_sd_ppb": 2.0, "wm_rate_sd_ppb": 1.0,
                               "label_gps_ns": lab if label else None, "sd_ns": sd, "wms_verdict": "PASS", "wms_id": f"w-{sc}",
                               "capture_id": f"c-{sc}", "chain": "airspy6", "systematic_sd_ns": {"band_delay": 2.0}}) + "\n"
    with tempfile.TemporaryDirectory() as td:
        mp = os.path.join(td, "marks.jsonl"); open(mp, "w").write(mark("HD-A", TF, 0, 200.0, True, -5 * 10 ** 9))   # pre-existing: never replayed
        tail = MarkTail(mp)
        assert tail.read_new() == [], "a tail starts at the END of the log"
        # the fake bbgld
        sp = os.path.join(td, "b.sock"); srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); srv.bind(sp); srv.listen(1)
        got = []
        def fake_bbgld():
            c, _ = srv.accept(); f = c.makefile("r")
            for line in f: got.append(json.loads(line))
        threading.Thread(target=fake_bbgld, daemon=True).start()
        sock = connect_bbgld(sp)
        logp = os.path.join(td, "dec.jsonl"); logf = open(logp, "a")
        with open(mp, "a") as f:
            f.write(mark("HD-A", TF, 0, 200.0, True) + mark("HD-B", TF, 0, 200.0, False, 2 * 10 ** 9) + mark("RF12", P12, G12, 10.0, False, 4 * 10 ** 9))
        msgs = run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, hold_s=0.0)
        assert len(msgs) == 1 and msgs[0]["ok"], msgs
        m = msgs[0]
        assert abs(m["phase_ns"] - float(E)) < 60 and m["sd_ns"] < 25 and m["n_owners"] == 2 and m["label"] == "HD-A", m
        assert m["would_open"] and Fraction(m["phase_frac"]) == Fraction(m["phase_frac"]) and m["corr_age_s_max"] < 70, m
        assert m["corr_sd_ns_max"] == 50.0, m          # HD-A/HD-B published at 50 ns, RF12 at 10: the max is what bbgld's gate adds
        # the stamp is decide()'s epoch: RF12's own mark (the most precise), written 4 s after HD-A's
        rf = [json.loads(l) for l in open(mp)][-1]
        assert "t_phc_ns" in m and m["t_phc_ns"] == rf["mark_gps_ns"] and rf["sigclock"] == "RF12" and m["t_phc_first_ns"] < m["t_phc_ns"], m
        assert m["phc_rate_ppb"] == 0.0 and 0 < m["phc_rate_sd_ppb"] < 25, m
        # no rate on the marks (an older arm): the message carries None, never decide()'s 5 ppm widening prior as a rate
        mn, _ = decide_set([dict(o, frame_rate_ppb=None) for o in (to_obs(json.loads(l)) for l in open(mp).readlines()[-3:])],
                           corrs_now(latest), owners)
        assert mn["phc_rate_ppb"] is None and mn["phc_rate_sd_ppb"] is None, mn
        # 2. a label and a checking mark from ONE owner: refused on owners, with the reason (the same two stations pass under
        #    the real owners, so the refusal is the owners rule and nothing else)
        with open(mp, "a") as f: f.write(mark("HD-A", TF, 0, 200.0, True, 600 * 10 ** 9) + mark("RF12", P12, G12, 10.0, False, 602 * 10 ** 9))
        r2 = run_once([tail], corrs_now(latest), dict(owners, RF12="owner1"), None, 30.0, sock, logf, hold_s=0.0)
        assert len(r2) == 1 and not r2[0]["ok"] and "owners" in r2[0]["why"] and r2[0]["phase_ns"] is None, r2
        # 3. stale corrections (the reader's receipt age pushes them past max_age_s): refused, the age in the refusals
        with open(mp, "a") as f:
            f.write(mark("HD-A", TF, 0, 200.0, True, 1200 * 10 ** 9) + mark("RF12", P12, G12, 10.0, False, 1204 * 10 ** 9))
        old = corrs_now(latest, now_mono=time.monotonic() + 2000.0)
        r3 = run_once([tail], old, owners, None, 30.0, sock, logf, hold_s=0.0)
        assert len(r3) == 1 and not r3[0]["ok"] and any("old" in str(x) for x in r3[0]["refusals"]) and r3[0]["corr_age_s_max"] > 2000, r3
        # 4. two sets in one read are decided apart; a partial trailing line waits
        with open(mp, "a") as f:
            f.write(mark("HD-A", TF, 0, 200.0, True, 2400 * 10 ** 9) + mark("RF12", P12, G12, 10.0, False, 2402 * 10 ** 9)
                    + mark("HD-A", TF, 0, 200.0, True, 3000 * 10 ** 9) + mark("RF12", P12, G12, 10.0, False, 3001 * 10 ** 9) + '{"partial')
        r4 = run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, hold_s=0.0)
        assert len(r4) == 2 and all(x["ok"] for x in r4), r4
        assert run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, hold_s=0.0) == []   # the partial line is not a set
        # 5. the LIVE shape (TimeHat 2026-12-19 00:46Z): the label arrives in one poll, its RF12 checker two polls later.  Held
        #    sets keep the label waiting (no "set of 1" decision with zero checker rows); the set is decided once old AND quiet,
        #    with both marks, and the partial line from case 4 stays a partial line throughout
        with open(mp, "a") as f: f.write('"}\n' + mark("HD-A", TF, 0, 200.0, True, 3600 * 10 ** 9))
        t0 = 1.0e9
        assert run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, now=t0) == [], "the label alone must WAIT"
        with open(mp, "a") as f: f.write(mark("RF12", P12, G12, 10.0, False, 3604 * 10 ** 9))
        assert run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, now=t0 + 70.0) == [], "neither old nor quiet: wait"
        r5 = run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, now=t0 + 130.0)
        assert len(r5) == 1 and r5[0]["ok"] and r5[0]["n_obs"] == 2 and r5[0]["n_owners"] == 2, r5
        assert PENDING == [], PENDING
        # 6. THE NTS ANCHOR (Bob, 2026-12-20): a set with NO decoded label (TimeHat's state) refuses without a feed and is accepted
        #    with one, RF12-precise, anchor "nts", and the journal-bound message carries NTS's verdict but not its estimate
        def lf():
            with open(mp, "a") as f: f.write(mark("HD-B", TF, 0, 200.0, False, 4200 * 10 ** 9) + mark("RF12", P12, G12, 10.0, False, 4204 * 10 ** 9))
        t_set = T + E.numerator // E.denominator + 4204 * 10 ** 9
        rows = [{"server": f"x.op{k}.net", "t_phc_ns": t_set - 20 * 10 ** 9, "E_ns": float(E) + e_ms * 1e6, "bound_ns": b_ms * 1e6}
                for k, (e_ms, b_ms) in enumerate(((3, 10), (-5, 14), (1, 19), (8, 20)))]
        lf(); r6 = run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, hold_s=0.0)
        assert len(r6) == 1 and not r6[0]["ok"] and r6[0]["why"] == "no decoded label" and r6[0]["anchor"] == "label", r6
        lf(); r6 = run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, hold_s=0.0, nts_feed=types.SimpleNamespace(snapshot=lambda: rows))
        assert len(r6) == 1 and r6[0]["ok"] and r6[0]["anchor"] == "nts" and r6[0]["fine"] == "RF12" and abs(r6[0]["phase_ns"] - float(E)) < 60, r6
        assert len(r6[0]["operators"]) == 4 and "E_ns" not in json.dumps(r6[0]) and "operators agree" in r6[0]["nts_why"], r6
        # 6b. DRY RUN: the same set with the feed and --nts-dry-run: bbgld is sent the LABEL path's refusal, and the record holds both
        lf(); r6 = run_once([tail], corrs_now(latest), owners, None, 30.0, sock, logf, hold_s=0.0,
                            nts_feed=types.SimpleNamespace(snapshot=lambda: rows), nts_dry=True)
        assert len(r6) == 1 and not r6[0]["ok"] and r6[0]["anchor"] == "label" and r6[0]["why"] == "no decoded label", r6
        time.sleep(0.3); logf.close()
        assert got[0] == {"hello": {"observer": "remote", "version": VERSION, "arms": []}} and len(got) == 10, (len(got), got[:1])
        assert all("remote" in g for g in got[1:]) and got[1]["remote"]["ok"] and not got[2]["remote"]["ok"], got[1:3]
        recs = [json.loads(x) for x in open(logp).read().splitlines()]
        assert len(recs) == 10 and recs[-3]["nts"]["ok"] and recs[-3]["nts"]["E_ns"] is not None and recs[-3]["chain"], recs[-3].keys()
        assert recs[-2]["dry_run"] and recs[-2]["msg"]["ok"] and recs[-2]["msg"]["anchor"] == "nts" and "dry_run" not in recs[-1], recs[-2:]
        assert not any(g["remote"].get("anchor") == "nts" for g in got[-1:]), got[-1]
    # stop AND JOIN the reader before returning (Survey, 2026-12-20: a daemon thread writing stdout during interpreter shutdown
    # aborted the selftest with rc 134 on one run in two, after it had printed OK)
    stop.set(); pub.close(); rd.join(timeout=30); assert not rd.is_alive(), "the SIGNET reader did not stop"
    print(f"bbgad_remote selftest OK -- /SIGNET v2 read through a real caster (a v1 heartbeat skipped), three MARK lines at a hidden "
          f"error recovered to {m['phase_ns'] - float(E):+.1f} ns (sd {m['sd_ns']:.1f}, {m['n_owners']} owners), one owner refused on "
          f"owners, stale corrections refused by receipt age, two sets decided apart, a partial line and pre-existing lines never read; "
          f"a set with no label refused without NTS and accepted RF12-precise with it, NTS's estimate in the record and not the message; "
          f"a dry run records the NTS decision and sends bbgld the label path's")


if __name__ == "__main__":
    main()
