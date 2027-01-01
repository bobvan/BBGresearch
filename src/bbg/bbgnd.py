#!/usr/bin/env python3
"""bbgnd -- the BBG network daemon, PROTOTYPE (runs on gt beside bbgnd_caster).
Vocabulary (Bob, 2026-10-06; GLOSSARY *SigClock*): each signal watched is a SigClock; bbgnd's estimate of it is its SigNetCorr.

Two things today, both shown on a web page like bbgld's (http://gt:8788/):
  * CLOCKS it has heard from: every mount in the caster's sourcetable is pulled and its 1313 heartbeat decoded (who,
    when, how late, executive phase, code version, EXTINT age, arm count).  Read-only subscriber, like any peer.
  * SIGNALS it is watching: each clock's per-session PN511 log is fetched, run through the transmitter filter
    (bbgnd_txfilter.TxFilter, every site updating) and summarised per transmitter (rate, phase uncertainty) and per
    site (last seen, detections in the last hour, last fold peak).
DATA PATH (2026-10-06): each clock PUSHES its observations as 1313/OBS frames to its "<clock>-OBS" upload mount; bbgnd reads
them from the caster with its own reader password (no clock can read another's raw arrivals) and keeps them in a local cache.
Every connection is initiated by a clock or is local to gt -- the ssh pull this replaced broke that rule.  Files in the
cache from before (the ssh era) stay as a static archive.

    bbgnd.py --caster 127.0.0.1:2113 --port 8788 --site MadHat=FoB0 --site NewHat=FoB1 --ref NewHat
"""
import argparse, base64, csv, glob, json, os, socket, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rtcm1313 as R
import bbgnd_txfilter as T
import bbgnd_dev as DEV
import bbgnd_sig as SIG
import bbgnd_marks as MK
from bbgnd_sig import HIST_PREFIX as SIGHIST

VERSION = "2026-12-18-marks"
GPS_EPOCH_UNIX, GPS_UTC = 315964800, 18
LOCK = threading.Lock()
STATE = {"t": None, "version": VERSION, "code": None, "clocks": {}, "signals": [], "sites": {}, "notes": [], "last_solve": None}
DEFAULT_RATE = {19: -92.46, 24: -78.93, 33: -22.85}          # station rates, ppb, measured 2026-10-06 (fallback prior)
MARKS = [None]                 # bbgnd_marks.Desk when --marks-config is given: mark-on-grid SigClocks (HD, ATSC 3.0 bootstrap)
GPS_MINUS_UNIX_NS = (GPS_UTC - GPS_EPOCH_UNIX) * 10 ** 9


def gps_now_ns():
    """GPS time now, in INTEGER ns (a float at this magnitude quantizes at 238 ns: memory ns-timing-arithmetic-traps)."""
    return time.time_ns() + GPS_MINUS_UNIX_NS


TAI_MINUS_UTC = GPS_UTC + 19                                     # 37 s; TAI - GPS = 19 s by definition


def marks_now_ns():
    """NOW on the scale every MARK observation is stamped in: the producers' PHC, TAI seconds since 1970 (PHC - REALTIME =
    +37 s on a locked producer, MEASURED on MadHat 2026-12-19: +36.999 s; bbgad_hdradio.label_gps_ns).  The wire keys still
    say "gps".  Until 2026-12-19 the publisher handed the mark intake gps_now_ns() (GPS since 1980), 315,964,819 s BEHIND its
    observations, so every SIGCORR v2/v3 age read about -3.16e8 s (the lead, found asking why TimeHat's labels never pass):
    the consumer's theta + omega x age then moved each station by omega x 10 years (RF12 3 ms, a locked HD exciter 86 ms,
    105.1 178 s), and no label could pass its RF12 check; and the intake's staleness test, its wander-to-publication term and
    the consumer's max-age refusal all saw a negative interval and passed silently."""
    return time.time_ns() + TAI_MINUS_UTC * 10 ** 9


# ------------------------------------------------------------------ clocks: heartbeats through the caster
def sourcetable(caster):
    h, p = caster.split(":")
    with socket.create_connection((h, int(p)), timeout=10) as s:
        s.sendall(b"GET / HTTP/1.0\r\nUser-Agent: NTRIP bbgnd/" + VERSION.encode() + b"\r\n\r\n")
        buf = b""
        while True:
            d = s.recv(4096)
            if not d: break
            buf += d
            if b"ENDSOURCETABLE" in buf: break
    return [ln.split(";")[1] for ln in buf.decode(errors="replace").splitlines() if ln.startswith("STR;")]


def puller(caster, mount):
    while True:
        try:
            h, p = caster.split(":"); s = socket.create_connection((h, int(p)), timeout=30)
            s.sendall(f"GET /{mount} HTTP/1.0\r\nUser-Agent: NTRIP bbgnd/{VERSION}\r\n\r\n".encode())
            head = s.recv(64)
            if not head.startswith(b"ICY 200") and not head.startswith(b"HTTP/1.1 200"):
                raise ConnectionError(f"no live /{mount}")
            buf = head.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in head else b""
            s.settimeout(45)
            while True:
                d = s.recv(4096)
                if not d: raise ConnectionError("caster closed the stream")
                t_rx = time.time(); buf += d
                frames, used = R.parse_frames(buf); buf = buf[used:]
                for pl in frames:
                    if R.msg_number(pl) != R.MSG: continue
                    hb = R.hb_decode(pl)
                    if not hb: continue
                    lat = t_rx - (hb["gps_ns"] / 1e9 + GPS_EPOCH_UNIX - GPS_UTC)
                    record_phase(mount, t_rx, hb.get("mode", hb.get("phase")))
                    record_beat(mount, hb["gps_ns"] / 1e9 + GPS_EPOCH_UNIX - GPS_UTC)
                    with LOCK:
                        STATE["clocks"][mount] = {"name": hb["reporter"] or mount, "mount": mount, "last_rx": t_rx, "latency_ms": lat * 1e3,
                                                  "mode": hb.get("mode", hb.get("phase")), "phase": hb.get("mode", hb.get("phase")), "code": hb["code"], "extint_age_s": hb.get("extint_age_s"),
                                                  "arms": hb.get("arms"), "error": None}
        except Exception as e:
            with LOCK:
                c = STATE["clocks"].setdefault(mount, {"name": mount, "mount": mount, "last_rx": None})
                c["error"] = f"{type(e).__name__}: {e}"
            time.sleep(10)


# ------------------------------------------------------------------ which observations may define a SigNetCorr
GOOD_PHASES = ("LOCKED", "STEADY")      # executive MODES in which the clock's PHC is ON its own GNSS (STEADY: histories
                                        # recorded before the rename).  ACQUIRING REMOVED 2027-01-02 (Survey; MEASURED):
                                        # after MadHat's 12-30 watchdog reboot its bbgld sat in ACQUIRING for 10.3 h with the
                                        # PHC ~10 us off in a +-1.5 ppm limit cycle, its exchange kept shipping (465 OBS rows),
                                        # and bbgnd counted it in 88/143 ch19 window solves.  ACQUIRING means converging, not
                                        # converged; rate-only use can come with the confidence design.
PHASE_HIST = {}                         # clock -> [(t, phase)] on change, from heartbeats; persisted in the cache
EXCLUDE = {}                            # clock -> [(t0, t1)] explicit windows (e.g. a CALIBRATE free-run before history began)
CACHE = [None]


def record_phase(clock, t, phase):
    h = PHASE_HIST.setdefault(clock, [])
    if h and h[-1][1] == phase: return
    h.append((t, phase))
    if CACHE[0]:
        with open(os.path.join(CACHE[0], f"{clock}-phase.log"), "a") as f: f.write(f"{t:.1f} {phase}\n")


def load_phases(cache):
    for f in glob.glob(os.path.join(cache, "*-phase.log")):
        clock = os.path.basename(f)[:-len("-phase.log")]
        PHASE_HIST[clock] = [(float(t), ph) for t, ph in (ln.split() for ln in open(f) if ln.strip())]


HB_ROW_S = 600.0     # persist a coverage row when this much has passed since the last one (144 rows/day/clock alive)
HB_STALE_S = 900.0   # an observation needs a heartbeat within this of ITS OWN time; > HB_ROW_S so an alive era is covered
HB_COV = {}          # clock -> sorted [t] of persisted heartbeat-coverage rows; <clock>-hb.log in the cache
HB_LAST = {}         # clock -> the exact last beat seen (memory only; covers the tail since the last persisted row)


def record_beat(clock, t_hb):
    """Heartbeat COVERAGE (Survey, 2027-01-01; the staleness gate): the phase log records mode CHANGES only, so it cannot
    say whether heartbeats were still ARRIVING -- a clock that fell silent while LOCKED kept gating as LOCKED forever.
    t_hb is the heartbeat's OWN time (its gps_ns, not receive time), so beats replayed from the caster ring land where
    they belong."""
    if HB_LAST.get(clock) is None or t_hb > HB_LAST[clock]: HB_LAST[clock] = t_hb
    rows = HB_COV.setdefault(clock, [])
    if rows and t_hb < rows[-1] + HB_ROW_S: return
    rows.append(t_hb)
    if CACHE[0]:
        with open(os.path.join(CACHE[0], f"{clock}-hb.log"), "a") as f: f.write(f"{t_hb:.1f}\n")


def load_hb(cache):
    for f in glob.glob(os.path.join(cache, "*-hb.log")):
        clock = os.path.basename(f)[:-len("-hb.log")]
        HB_COV[clock] = sorted(float(ln) for ln in open(f) if ln.strip())


def hb_covered(clock, t):
    """Were this clock's heartbeats ARRIVING around unix time t?  -> True / False / None.
    None = legacy: this clock has no coverage record at all, or t predates its record (the feature deployed 2027-01;
    refusing everything before its first row would invalidate every replayed mark from before the deploy).
    The distance is measured from t, NEVER from now: a replayed mark from a covered era must pass though the clock is
    silent today, and a mark from a silent era must fail though beats are flowing today."""
    key = _clock_key(HB_COV, clock)
    beats = HB_COV.get(key, [])
    last = HB_LAST.get(_clock_key(HB_LAST, clock))
    first = beats[0] if beats else last
    if first is None or t < first - HB_STALE_S:
        return None
    import bisect
    i = bisect.bisect_left(beats, t)
    near = min((abs(beats[j] - t) for j in (i - 1, i) if 0 <= j < len(beats)), default=float("inf"))
    if last is not None: near = min(near, abs(last - t))
    return near <= HB_STALE_S


def _clock_key(table, clock):
    """The key table uses for clock: exact, else the one key equal to it case-insensitively (a producer names itself "MadHat"
    in a mark while its mounts may be spelt MADHAT-OBS), else clock."""
    if clock in table: return clock
    hits = [k for k in table if str(k).upper() == str(clock).upper()]
    return hits[0] if len(hits) == 1 else clock


def mode_at(clock, t):
    """-> (mode, since): this clock's last heartbeat mode recorded at or before unix time t, and when it was recorded; or
    (None, None) when its history does not reach back to t."""
    last = (None, None)
    for tt, ph in PHASE_HIST.get(_clock_key(PHASE_HIST, clock), []):
        if tt <= t: last = (ph, tt)
        else: break
    return last


def excluded(clock, t):
    return any(t0 <= t < t1 for t0, t1 in EXCLUDE.get(_clock_key(EXCLUDE, clock), []))


def gnss_good(clock, t):
    """May this clock's observation at time t help DEFINE a SigNetCorr?  Not inside an explicit exclusion; otherwise its last
    heartbeat phase at or before t must be a GNSS-steered one.  Before any recorded history: assumed good (logged).
    (The PN511 path.  The MARK path is stricter about an unknown mode: mark_producer_ok.)"""
    if excluded(clock, t): return False
    if hb_covered(clock, t) is False: return False     # heartbeats silent around t: the recorded mode cannot be current
    last, _ = mode_at(clock, t)
    return True if last is None else last in GOOD_PHASES


def mark_producer_ok(producer, t_gps_ns):
    """The mark desk's producer gate (Survey, 2026-12-29; the lead's request): may a MARK stamped t_gps_ns (the producer's
    PHC, TAI since 1970, marks_now_ns) help define a SigClock?  -> (ok, why).  Only if the producer's heartbeat mode AT THE
    MARK'S OWN TIME (never the time it is ingested or replayed) is one in which it steers its PHC from its own GNSS.
    Refused: inside an explicit exclusion; a mode outside GOOD_PHASES (ACQUIRING, HOLDOVER, CALIBRATING, '?'); and NO recorded mode at
    or before the mark, because "unknown" is what let MadHat's free-running marks through from 2026-12-23 17:03:54Z: the
    desk had no gate at all, while gnss_good on the PN511 path dropped the same clock's observations by this history.
    Bound, partly closed 2027-01-01 (hb_covered): a clock whose heartbeats STOP while its marks keep arriving kept its last
    mode forever; now a mark with no heartbeat within HB_STALE_S of its own time is refused, except before the coverage
    record began (legacy None).  Still open: a mark taken in the seconds before bbgnd sees a change announce takes the old mode."""
    t = t_gps_ns / 1e9 - TAI_MINUS_UTC
    if excluded(producer, t):
        return False, f"producer {producer!r} inside an explicit --exclude window at the mark's time"
    mode, since = mode_at(producer, t)
    when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    if mode is None:
        return False, f"producer {producer!r} has no heartbeat mode recorded at or before the mark's time ({when}): unknown is refused"
    if mode not in GOOD_PHASES:
        return False, (f"producer {producer!r} in mode {mode} at the mark's time ({when}; that mode since "
                       f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(since))}): its PHC was not steered from its own GNSS")
    if hb_covered(producer, t) is False:
        return False, (f"producer {producer!r} heartbeats are SILENT around the mark's time ({when}): no beat within "
                       f"{HB_STALE_S:.0f} s of it, so mode {mode} (a change record) cannot be taken as current")
    return True, None


def watcher(caster, reader_pw, cache):
    started = set()
    while True:
        try:
            for m in sourcetable(caster):
                if m in started: continue
                started.add(m)
                if m.upper().endswith("-OBS"):
                    threading.Thread(target=obs_reader, args=(caster, m, reader_pw, cache), daemon=True).start()
                else:
                    threading.Thread(target=puller, args=(caster, m), daemon=True).start()
        except Exception as e:
            note(f"sourcetable: {type(e).__name__}: {e}")
        time.sleep(60)


def note(msg):
    with LOCK:
        STATE["notes"] = (STATE["notes"] + [f"{time.strftime('%H:%M:%SZ', time.gmtime())} {msg}"])[-8:]


# ------------------------------------------------------------------ signals: per-session observation logs -> the filter
OBS_SEEN = {}                  # clock -> set of (slot, channel) already cached


def obs_reader(caster, mount, reader_pw, cache):
    """Read one clock's "<clock>-OBS" upload mount (bbgnd's reader password) and append each new 1313/OBS row to
    <cache>/<clock>-obs-rtcm.csv.  The caster replays recent history on connect and the clock re-sends its backlog on every
    reconnect, so rows arrive more than once: dedup by (slot, channel)."""
    clock = mount[:-4]; path = os.path.join(cache, f"{clock}-obs-rtcm.csv")
    seen = OBS_SEEN.setdefault(clock, set())
    if os.path.exists(path):
        for r in csv.DictReader(open(path)):
            seen.add((r["slot240"], r["channel"]))
    auth = base64.b64encode(f"bbgnd:{reader_pw}".encode()).decode()
    while True:
        try:
            h, p = caster.split(":"); s = socket.create_connection((h, int(p)), timeout=30)
            s.sendall(f"GET /{mount} HTTP/1.0\r\nUser-Agent: NTRIP bbgnd/{VERSION}\r\nAuthorization: Basic {auth}\r\n\r\n".encode())
            head = s.recv(64)
            if not head.startswith(b"ICY 200") and not head.startswith(b"HTTP/1.1 200"):
                raise ConnectionError(f"/{mount} refused: {head[:24]!r}")
            buf = head.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in head else b""
            s.settimeout(120)
            while True:
                frames, used = R.parse_frames(buf); buf = buf[used:]
                new = []; marks_new = []
                for pl in frames:
                    d = R.obs_decode(pl)
                    if d and (d["slot240"], d["channel"]) not in seen:
                        seen.add((d["slot240"], d["channel"])); new.append(d)
                    m = R.mark_decode(pl) if MARKS[0] is not None else None
                    if m is not None and MARKS[0].ingest(m, mount_clock=clock) is not None:
                        marks_new.append(m)                   # duplicates (caster replay, clock re-send) return None
                if marks_new:                                 # the raw observations, EXACT, in the reader-only cache
                    with open(os.path.join(cache, f"{clock}-marks.jsonl"), "a") as f:
                        for m in marks_new: f.write(MK.obs_to_json(m) + "\n")
                if new:
                    fresh = not os.path.exists(path)
                    with open(path, "a", newline="") as f:
                        w = csv.DictWriter(f, fieldnames=R.OBS_COLS)
                        if fresh: w.writeheader()
                        for d in new: w.writerow({k: d.get(k, "") for k in R.OBS_COLS})
                    with LOCK:
                        STATE.setdefault("obs_rx", {})[clock] = {"t": time.time(), "rows": len(seen)}
                d = s.recv(4096)
                if not d: raise ConnectionError("caster closed the stream")
                buf += d
        except Exception as e:
            note(f"obs {mount}: {type(e).__name__}: {e}"); time.sleep(15)


def site_stats(files, now):
    """Per channel: last seen, detections and sessions in the last hour, last fold peak, median logged station rate."""
    rows = []
    for f in files:
        rows += list(csv.DictReader(open(f)))
    st = {}
    for r in rows:
        try:
            ch = int(r["channel"]); t = float(r["t_session_start"])
        except (KeyError, ValueError):
            continue
        d = st.setdefault(ch, {"last": None, "n_hour": 0, "det_hour": 0, "peak": None, "rates": []})
        if t > now - 3600:
            d["n_hour"] += 1; d["det_hour"] += r.get("detected") == "1"
        if d["last"] is None or t > d["last"]:
            d["last"] = t; d["peak"] = float(r["peak"]) if r.get("peak") else None
        if r.get("station_rate_ppb"):
            d["rates"].append(float(r["station_rate_ppb"]))
    return st


def load_all(a, cache, now):
    """Every clock's GNSS-good observations from the cache, its per-channel stats, and how many were dropped."""
    data = {}; stats = {}; dropped = {}
    clocks = sorted(set(a.site) | {os.path.basename(f).split("-", 1)[0] for f in glob.glob(os.path.join(cache, "*.csv"))
                                   if not os.path.basename(f).startswith(SIGHIST)})
    for name in clocks:
        files = sorted(glob.glob(os.path.join(cache, f"{name}-*.csv")))   # ssh-era archive + the live OBS cache
        if not files: continue
        merged = {}
        for f in files:
            merged.update(T.load(f, "smooth"))
        n_all = len(merged)
        merged = {sl: v for sl, v in merged.items() if gnss_good(name, sl * T.SLOT)}
        dropped[name] = n_all - len(merged)
        data[name] = merged; stats[name] = site_stats(files, now)
    return data, stats, dropped


def run_filter(a, data, stats, end_slot):
    """The transmitter filter over the window_h hours ending at end_slot (inclusive).  None if the reference has nothing."""
    slots = sorted(s for s in set().union(*[set(d) for d in data.values()]) if s <= end_slot) if data else []
    if not slots or a.ref not in data: return None
    keep = [s for s in slots if s >= slots[-1] - int(a.window_h * 3600 / T.SLOT)]
    data = {k: {s: v[s] for s in keep if s in v} for k, v in data.items()}
    chans = sorted({c for d in data.values() for s in d for c in d[s]})
    prior = {}
    for ch in chans:                                            # rate prior: the clocks' own logged station rates, else the default
        rs = [r for st in stats.values() for r in st.get(ch, {}).get("rates", [])][-60:]
        rate = float(np.median(rs)) if len(rs) >= 5 else DEFAULT_RATE.get(ch)
        if rate is not None: prior[ch] = -rate                  # y units: a SLOW station advances y
    p = {"sd_n": {k: 150.0 for k in data}, "sd_e": {k: 250.0 for k in data}, "q_omega": 1e-5, "q_theta": 1.0}
    f = T.TxFilter(chans, list(data), a.ref, omega0=prior if len(prior) == len(chans) else None,
                   b_init=T.b_modes(data, a.ref, len(keep), prior), **p)
    data = {k: v for k, v in data.items() if v}
    if a.ref not in data: return None
    t0 = keep[0]; gated = 0; nobs = 0
    for s in keep:
        f.predict((s - t0) * T.SLOT)
        for site in [a.ref] + [x for x in data if x != a.ref]:
            if s in data[site]:
                _, n, g = f.update(site, data[site][s]); gated += g; nobs += n
    recent = {ch: sorted({n for n, d in data.items() for sl in d if sl >= keep[-1] - (R.RECENT_SLOTS - 1) and ch in d[sl]}) for ch in chans}
    return {"f": f, "chans": chans, "keep": keep, "t0": t0, "prior": prior, "data": data, "nobs": nobs, "gated": gated,
            "recent": recent}


def solve(a, cache):
    now = time.time()
    data, stats, dropped = load_all(a, cache, now)
    if not data or a.ref not in data or not data[a.ref]:
        note("no observations yet"); return
    r = run_filter(a, data, stats, max(max(d) for d in data.values() if d))
    if r is None:
        note(f"reference {a.ref} has no GNSS-good observations in the window; nothing published"); return
    f, chans, keep, t0, prior, data, recent = r["f"], r["chans"], r["keep"], r["t0"], r["prior"], r["data"], r["recent"]
    sig = []
    for j, ch in enumerate(chans):
        watch = []
        for name in data:
            st = stats.get(name, {}).get(ch)
            if not st: continue
            watch.append({"clock": name, "site": a.site.get(name, ""), "age_s": None if st["last"] is None else now - st["last"],
                          "det_hour": st["det_hour"], "n_hour": st["n_hour"], "peak": st["peak"],
                          "b_ns": None if name == a.ref else float(f.x[f.ib(name, j)])})
        sig.append({"name": f"ATSC ch{ch} · PN511", "observable": "field sync (one SigClock per observable signal)", "channel": ch,
                    "rate_ppb": -float(f.x[2 * j + 1]), "rate_sd_ppb": float(np.sqrt(f.P[2 * j + 1, 2 * j + 1])),
                    "phase_sd_ns": float(np.sqrt(f.P[2 * j, 2 * j])), "prior_ppb": None if ch not in prior else -prior[ch], "watching": watch})
    est = {"chans": chans, "x": f.x.copy(), "P": f.P.copy(), "t_unix": (t0 * T.SLOT) + (f.t or 0.0), "recent": recent,
           "ref_site": a.site.get(a.ref, a.ref), "q_omega": f.q_omega, "q_theta": f.q_theta}
    for g, ch in zip(sig, chans):
        g["used_clocks"] = recent[ch]
    try:
        SIG.append_hist(cache, SIG.rows_from(keep[-1], est, "live"))
    except Exception as e:
        note(f"signetcorr history: {type(e).__name__}: {e}")
    with LOCK:
        STATE["dropped"] = dropped; LAST_EST[0] = est
        STATE["signals"] = sig; STATE["last_solve"] = {"t": now, "slots": len(keep), "window_h": a.window_h, "obs": r["nobs"],
                                                        "gated": r["gated"], "ref": a.ref}
        STATE["sites"] = a.site


def backfill(a, cache, hours):
    """Replay the solve at every past 240 s slot in the last `hours` that the history lacks (rows marked 'replay'): what the
    filter WOULD have published from today's cache, which may hold sessions that arrived late.  One-off; exits."""
    data, stats, _ = load_all(a, cache, time.time())
    have = SIG.hist_slots(cache)
    last = max(max(d) for d in data.values() if d); first = last - int(hours * 3600 / T.SLOT)
    ends = [s for s in sorted(set().union(*[set(d) for d in data.values()])) if first <= s <= last and s not in have]
    n = 0
    for s in ends:
        r = run_filter(a, data, stats, s)
        if r is None: continue
        f = r["f"]
        est = {"chans": r["chans"], "x": f.x.copy(), "P": f.P.copy(), "t_unix": (r["t0"] * T.SLOT) + (f.t or 0.0), "recent": r["recent"]}
        SIG.append_hist(cache, SIG.rows_from(s, est, "replay")); n += 1
    print(f"backfill: {n} solves replayed over {hours:g} h ({len(have)} slots already in the history)", flush=True)


LAST_EST = [None]


def predict(est, j, t):
    """theta, omega, sd_theta, sd_omega, cov for SigClock j predicted to unix time t (the filter's own process model)."""
    dt = max(0.0, t - est["t_unix"]); x, P = est["x"], est["P"]
    th = x[2 * j] + x[2 * j + 1] * dt; om = x[2 * j + 1]
    qo = est["q_omega"]; qt = est["q_theta"]
    ptt = P[2 * j, 2 * j] + 2 * P[2 * j, 2 * j + 1] * dt + P[2 * j + 1, 2 * j + 1] * dt * dt + qt * dt + qo * dt ** 3 / 3
    poo = P[2 * j + 1, 2 * j + 1] + qo * dt; pto = P[2 * j, 2 * j + 1] + P[2 * j + 1, 2 * j + 1] * dt + qo * dt * dt / 2
    sdt, sdo = float(np.sqrt(max(ptt, 0))), float(np.sqrt(max(poo, 0)))
    return th, om, sdt, sdo, (pto / (sdt * sdo) if sdt and sdo else 0.0)


def publisher(a, src_pw):
    """PUBLISH every SigClock's SigNetCorr to the metro mount every `a.publish_s` seconds, predicted to the moment of sending.
    bbgnd -> caster is a local connection on gt; clocks READ /SIGNET outbound as they read everything else."""
    while True:
        try:
            h, p = a.caster.split(":"); s = socket.create_connection((h, int(p)), timeout=10)
            s.sendall(f"SOURCE {src_pw} /{a.publish_mount}\r\nSource-Agent: NTRIP bbgnd/{VERSION}\r\n\r\n".encode())
            if not s.recv(64).startswith(b"ICY 200"): raise ConnectionError("caster refused the SigNetCorr source")
            note(f"publishing SigNetCorr to /{a.publish_mount} every {a.publish_s:g} s")
            while True:
                est = LAST_EST[0]; now = time.time(); n = 0
                if est is not None:
                    gps_ns = int((now - GPS_EPOCH_UNIX + GPS_UTC) * 1e9)
                    for j, ch in enumerate(est["chans"]):
                        th, om, sdt, sdo, cv = predict(est, j, now)
                        s.sendall(R.sigcorr_encode(f"ATSC{ch}-PN511", ch, 1, gps_ns, th % T.H, om, sdt, sdo, cv,
                                                   len(est["recent"][ch]), R.FLAG_REF_RELATIVE, est["ref_site"]))
                        n += 1
                else:
                    s.sendall(R.hb_encode("bbgnd", int((now - GPS_EPOCH_UNIX + GPS_UTC) * 1e9), "?", VERSION[-7:], None, None, 0))
                nm = 0
                if MARKS[0] is not None:                      # mark-on-grid SigClocks: 1313 SIGCORR v2, stamped bbgnd_now
                    for name, fr, info in MARKS[0].publish_frames(marks_now_ns()):   # the PRODUCERS' scale
                        if fr is not None: s.sendall(fr); nm += 1
                with LOCK:
                    STATE["published"] = {"t": now, "n": n, "marks": nm, "mount": a.publish_mount}
                    if MARKS[0] is not None: STATE["marks"] = MARKS[0].summary()
                time.sleep(a.publish_s)
        except Exception as e:
            note(f"publish: {type(e).__name__}: {e}"); time.sleep(10)


def solver(a):
    cache = os.path.expanduser(a.cache); os.makedirs(cache, exist_ok=True)
    while True:
        try:
            solve(a, cache)
        except Exception as e:
            note(f"solve: {type(e).__name__}: {e}")
        time.sleep(a.refresh)


# ------------------------------------------------------------------ the page
PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>bbgnd</title>
<style>
:root{--bg:#f7f7f5;--fg:#16181d;--mut:#6b7280;--line:#e2e2df;--card:#fff;--ok:#0a7c4a;--warn:#a85b00;--bad:#c0392b}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#111317;--fg:#e8e8e6;--mut:#8b929e;--line:#262a31;--card:#181b21;--ok:#3ddc97;--warn:#f0a44a;--bad:#ff6b5b}}
:root[data-theme=dark]{--bg:#111317;--fg:#e8e8e6;--mut:#8b929e;--line:#262a31;--card:#181b21;--ok:#3ddc97;--warn:#f0a44a;--bad:#ff6b5b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.5 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
h1{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:0 0 14px;font-weight:600}
h1+p{margin:-8px 0 12px;color:var(--mut);font-size:12px}
.wrap{overflow-x:auto;margin-bottom:22px}table{border-collapse:collapse;width:100%;min-width:620px}
th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);text-align:right;padding:6px 10px;
border-bottom:1px solid var(--line);font-weight:600}
th:first-child,td:first-child{text-align:left}
td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;
font-family:ui-monospace,Menlo,monospace;vertical-align:top}
.nm{font-family:inherit;font-weight:600}.un{color:var(--mut)}
.pill{display:inline-block;font:600 10px/1 ui-sans-serif;letter-spacing:.05em;padding:4px 7px;border-radius:99px;
border:1px solid var(--line);color:var(--mut)}
.pill.ok{color:var(--ok);border-color:var(--ok)}.pill.warn{color:var(--warn);border-color:var(--warn)}
.pill.bad{color:#fff;background:var(--bad);border-color:var(--bad)}
.sub{display:block;font-size:12px;color:var(--mut);font-family:inherit}
ul{margin:0;padding-left:18px;color:var(--mut);font-size:12px}
</style>
<h1>bbgnd &middot; network <span id=st class=pill>connecting</span> <span id=ver class=pill></span> <a href="deviations" class=pill>deviations</a> <a href="signals" class=pill>SigNetCorr over time</a></h1>
<h1>clocks heard from</h1>
<p>Every clock publishing a heartbeat through the caster. A clock is live if its last heartbeat is under 30 s old.</p>
<div class=wrap><table><thead><tr><th>clock</th><th>site</th><th>status</th><th>last heard</th><th>delivery</th>
<th>mode</th><th>feeds SigNetCorr</th><th>GNSS age</th><th>arms</th><th>code</th></tr></thead><tbody id=clocks></tbody></table></div>
<h1>SigClocks watched <span id=solve class=pill></span> <span id=pub class=pill></span></h1>
<p>A SigClock is the clock behind one observable signal. Its SigNetCorr is bbgnd's estimate from every contributing clock's observations. Rate is against UTC via GPS; negative means the clock runs slow.</p>
<div class=wrap><table><thead><tr><th>SigClock</th><th>SigNetCorr rate</th><th>phase &plusmn;</th><th>observed by</th></tr></thead><tbody id=sigs></tbody></table></div>
<h1>station biases &middot; mark intake <span id=mcount class=pill></span></h1>
<p>One row per configured station that publishes a time mark. Bias is the station's offset from UTC via GPS: when its labelled mark leaves the transmitter, minus what the label says, as measured by the GNSS-locked producers. It is shown to 0.1 ms (finer values are a delay to a producer's site and stay on the caster). Rate is the bias's drift; a GPS-locked exciter sits near 0 ppb. Age is since the last confirming observation.</p>
<div class=wrap><table><thead><tr><th>station</th><th>bias</th><th>bias &plusmn;</th><th>rate</th><th>status</th><th>last confirmed</th><th>producers</th><th>last event</th></tr></thead><tbody id=marks></tbody></table></div>
<h1>notes</h1><ul id=notes></ul>
<script>
const f=(v,d)=>v===null||v===undefined?'&mdash;':(+v).toFixed(d);
const age=s=>s===null||s===undefined?'never':s<90?f(s,0)+' s ago':s<5400?f(s/60,0)+' min ago':f(s/3600,1)+' h ago';
function render(s){
 const now=Date.now()/1000; ver.textContent='v'+s.version;
 const cl=Object.values(s.clocks).sort((a,b)=>a.name.localeCompare(b.name)); let live=0;
 clocks.innerHTML=cl.map(c=>{const a=c.last_rx?now-c.last_rx:null; const ok=a!==null&&a<30; live+=ok;
  const pill=ok?'<span class="pill ok">live</span>':(c.error?`<span class="pill bad">down</span>`:'<span class="pill warn">stale</span>');
  return `<tr><td class=nm>${c.name}${c.error&&!ok?`<span class=sub>${c.error}</span>`:''}</td><td class=nm>${(s.sites||{})[c.mount]||(s.sites||{})[c.name]||''}</td>
  <td>${pill}</td><td>${age(a)}</td><td>${f(c.latency_ms,0)} ms</td><td class=nm>${c.mode||c.phase||'&mdash;'}</td>
  <td>${['LOCKED','STEADY'].includes(c.mode||c.phase)?'<span class="pill ok">yes</span>':'<span class="pill warn">no &middot; not on GNSS</span>'}</td>
  <td>${c.extint_age_s===undefined?'&mdash;':f(c.extint_age_s,1)+' s'}</td><td>${c.arms??'&mdash;'}</td><td class=un>${c.code||''}</td></tr>`}).join('')
  ||'<tr><td colspan=10 class=un>no clocks heard yet</td></tr>';
 st.textContent=live+' of '+cl.length+' clocks live'; st.className='pill '+(live&&live==cl.length?'ok':'warn');
 const L=s.last_solve; solve.textContent=L?`${L.slots} sessions over ${L.window_h} h, solved ${age(now-L.t)}`:'not solved yet';
 sigs.innerHTML=s.signals.map(g=>`<tr><td class=nm>${g.name}<span class=sub>${g.observable}</span></td>
  <td>${f(g.rate_ppb,1)} ppb<span class=sub>&plusmn; ${f(g.rate_sd_ppb,2)}</span></td><td>${f(g.phase_sd_ns,0)} ns<span class=sub>from ${(g.used_clocks||[]).join(', ')||'&mdash;'}</span></td>
  <td style="text-align:left">${g.watching.map(w=>`<div><span class=nm>${w.clock}</span> <span class=un>${w.site}</span> &middot;
  ${w.det_hour}/${w.n_hour} sessions in the last hour &middot; last ${age(w.age_s)}, fold peak ${f(w.peak,0)}</div>`).join('')}</td></tr>`).join('')
  ||'<tr><td colspan=4 class=un>no observations yet</td></tr>';
 const P=s.published; pub.textContent=P?`SigNetCorr published to /${P.mount} ${age(now-P.t)}`:'not published yet';
 pub.className='pill '+(P&&now-P.t<90?'ok':'warn');
 notes.innerHTML=(s.notes||[]).map(n=>`<li>${n}</li>`).join('');
 const OBS={3:'HD Radio frame',4:'ATSC 3.0 bootstrap'}, M=(s.marks||{}).sigclocks||{}, nowtai=now+37;
 const us=v=>v===null||v===undefined?'&mdash;':v<1000?f(v,0)+' ns':v<1e6?f(v/1e3,1)+' &micro;s':f(v/1e6,1)+' ms';
 const rows=Object.entries(M).sort((a,b)=>((a[1].published||{}).freq_hz||0)-((b[1].published||{}).freq_hz||0));
 let npub=0;
 marks.innerHTML=rows.map(([n,v])=>{const P=v.published||{}, has=P.B_s_0p1ms!==undefined; npub+=has;
  const st=!has?'<span class=pill>not published</span>':[P.unlocked?'<span class="pill warn">unlocked</span>':'<span class="pill ok">locked</span>',
   P.label_free?`<span class="pill warn">label-free &middot; mod ${f(P.period_ns/1e6,1)} ms</span>`:'',(P.flags&4)?'<span class="pill bad">step pending</span>':''].join(' ');
  const pr=Object.entries(v.producers||{}).map(([p,t])=>`<div><span class=nm>${p}</span> <span class=un>${t.steps} steps${t.unlocked?' &middot; unlocked':''}${t.pending?' &middot; pending':''}</span></div>`).join('')||'<span class=un>none</span>';
  const le=v.last_event||{};
  return `<tr><td class=nm>${n}<span class=sub>${P.freq_hz?f(P.freq_hz/1e6,1)+' MHz &middot; ':''}${OBS[P.observable]||''}</span></td>
  <td>${has?P.B_s_0p1ms+' s':'&mdash;'}</td><td>${us(P.sd_theta_ns)}</td>
  <td>${has?f(P.omega_ns_s,3)+' ppb':'&mdash;'}<span class=sub>${P.sd_omega_ns_s!=null?'&plusmn; '+f(P.sd_omega_ns_s,3):''}</span></td>
  <td style="text-align:left">${st}</td><td>${P.epoch_gps_ns?age(nowtai-P.epoch_gps_ns/1e9):'&mdash;'}<span class=sub>${P.n_clocks!=null?P.n_clocks+' producer'+(P.n_clocks==1?'':'s'):''}</span></td>
  <td style="text-align:left">${pr}</td><td style="text-align:left" class=un>${le.event||''}${le.why?' &middot; '+le.why:''}</td></tr>`}).join('')
  ||'<tr><td colspan=8 class=un>no mark intake configured</td></tr>';
 mcount.textContent=npub+' of '+rows.length+' published';
}
async function tick(){try{const r=await fetch('api/state');render(await r.json())}catch(e){st.textContent='bbgnd unreachable';st.className='pill bad'}}
tick();setInterval(tick,5000);
</script>"""


ARGS = [None]
DEVCACHE = {}                                       # hours -> (built_at, bytes); deviations take ~1 s, so cache 5 min


def deviations_page(path):
    """Common-view ADEV/TDEV for every pair of clocks (bbgnd_dev).  ?h=N hours back, never before --dev-from."""
    from urllib.parse import urlparse, parse_qs
    try:
        h = float(parse_qs(urlparse(path).query).get("h", ["72"])[0]); h = min(max(h, 2.0), 24 * 30)
    except ValueError:
        h = 72.0
    hit = DEVCACHE.get(h)
    if hit and time.time() - hit[0] < 300: return hit[1]
    a = ARGS[0]; cache = os.path.expanduser(a.cache); t1 = time.time()
    t0 = max(t1 - h * 3600, a.dev_from_t)
    clocks = sorted({os.path.basename(f)[:-len("-obs-rtcm.csv")] for f in glob.glob(os.path.join(cache, "*-obs-rtcm.csv"))})
    css = PAGE[PAGE.index("<style>") + 7:PAGE.index("</style>")]
    try:
        b = DEV.page(css, cache, clocks, a.site, t0, t1, good=gnss_good).encode()
    except Exception as e:
        b = f"<!doctype html><p>deviations failed: {type(e).__name__}: {e}</p>".encode()
    DEVCACHE[h] = (time.time(), b)
    return b


def signals_page(path):
    """SigNetCorr rate and phase over time, from the history bbgnd appends at every solve.  ?h=N hours back, never before
    --dev-from (before the 10-08 field-count fix the published rates jumped between aliases)."""
    from urllib.parse import urlparse, parse_qs
    try:
        h = float(parse_qs(urlparse(path).query).get("h", ["72"])[0]); h = min(max(h, 1.0), 24 * 30)
    except ValueError:
        h = 72.0
    a = ARGS[0]; css = PAGE[PAGE.index("<style>") + 7:PAGE.index("</style>")]
    try:
        t1 = time.time(); t0 = max(t1 - h * 3600, a.dev_from_t)          # same floor as /deviations (field-count fix, NANO1)
        return SIG.page(css, os.path.expanduser(a.cache), t0, t1, a.site.get(a.ref, a.ref)).encode()
    except Exception as e:
        return f"<!doctype html><p>signals failed: {type(e).__name__}: {e}</p>".encode()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            b = PAGE.encode(); ct = "text/html; charset=utf-8"
        elif self.path.split("?")[0] == "/deviations":
            b = deviations_page(self.path); ct = "text/html; charset=utf-8"
        elif self.path.split("?")[0] == "/signals":
            b = signals_page(self.path); ct = "text/html; charset=utf-8"
        elif self.path == "/api/state":
            with LOCK:
                STATE["t"] = time.time(); b = json.dumps(STATE).encode()
            ct = "application/json"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)


def main():
    ap = argparse.ArgumentParser(description="bbgnd -- BBG network daemon (prototype): clocks heard, signals watched")
    ap.add_argument("--caster", default="127.0.0.1:2113"); ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--cache", default="~/.cache/bbgnd", help="observation cache (live OBS rows + ssh-era archive)")
    ap.add_argument("--reader-password-file", default="~/.bbg-bbgnd-reader-pw", help="bbgnd's reader password for <clock>-OBS mounts")
    ap.add_argument("--site", action="append", default=[], help="CLOCK=site label, e.g. MadHat=FoB0")
    ap.add_argument("--ref", required=True, help="reference clock for the transmitter phases (b = 0 there)")
    ap.add_argument("--refresh", type=float, default=240.0); ap.add_argument("--window-h", type=float, default=12.0)
    ap.add_argument("--exclude", action="append", default=[], help="CLOCK=ISO8601/ISO8601: not GNSS-good in that window")
    ap.add_argument("--publish-mount", default="SIGNET"); ap.add_argument("--publish-s", type=float, default=30.0)
    ap.add_argument("--source-password-file", default="~/.bbg-caster-pw", help="caster source password, to publish SigNetCorr")
    ap.add_argument("--dev-from", default="2026-10-08T20:48:00Z",
                    help="earliest data the deviation plots use (default: after the field-count fix and NANO1's antenna)")
    ap.add_argument("--marks-config", default=None,
                    help="JSON of mark-on-grid SigClocks (bbgnd_marks.load_config): enables OBS v2 ingest and SIGCORR v2")
    ap.add_argument("--selftest", action="store_true", help="the mark path end to end through an in-process caster")
    ap.add_argument("--backfill-h", type=float, default=None,
                    help="one-off: replay the solve over the last N hours into the SigNetCorr history, then exit")
    if "--selftest" in sys.argv:
        _selftest_hb_staleness(); _selftest_mark_gate(); return _selftest_marks()
    a = ap.parse_args()
    a.site = dict(x.split("=", 1) for x in a.site); ARGS[0] = a
    try:
        STATE["code"] = subprocess.run(["git", "-C", HERE, "describe", "--always", "--dirty", "--tags"], capture_output=True, text=True).stdout.strip()
    except Exception:
        pass
    print(f"bbgnd {VERSION} ({STATE['code']}) on :{a.port}; caster {a.caster}; observations from <clock>-OBS mounts; ref {a.ref}", flush=True)
    cache = os.path.expanduser(a.cache); os.makedirs(cache, exist_ok=True); CACHE[0] = cache; load_phases(cache); load_hb(cache)
    from datetime import datetime
    iso = lambda v: datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
    for x in a.exclude:
        c, w = x.split("=", 1); t0, t1 = w.split("/"); EXCLUDE.setdefault(c, []).append((iso(t0), iso(t1)))
    STATE["exclude"] = {c: [[t0, t1] for t0, t1 in v] for c, v in EXCLUDE.items()}
    a.dev_from_t = iso(a.dev_from)
    if a.backfill_h:
        backfill(a, cache, a.backfill_h); return
    if a.marks_config:
        MARKS[0] = start_marks(a.marks_config, cache)
    src_pw = open(os.path.expanduser(a.source_password_file)).read().strip()
    reader_pw = open(os.path.expanduser(a.reader_password_file)).read().strip()
    threading.Thread(target=watcher, args=(a.caster, reader_pw, cache), daemon=True).start()
    threading.Thread(target=solver, args=(a,), daemon=True).start()
    threading.Thread(target=publisher, args=(a, src_pw), daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()


def start_marks(config, cache):
    """The mark desk, rebuilt from bbgnd's own cache (every <clock>-marks.jsonl) before any live frame is read."""
    desk = MK.Desk(config, log_path=os.path.join(cache, "marks-events.jsonl"), producer_ok=mark_producer_ok)
    rows = []
    for path in sorted(glob.glob(os.path.join(cache, "*-marks.jsonl"))):
        clock = os.path.basename(path)[:-len("-marks.jsonl")]
        for line in open(path):
            if line.strip(): rows.append((clock, MK.obs_from_json(line)))
    n = desk.replay(rows)
    note(f"marks: {len(desk.sc)} SigClocks configured, {n} cached observations replayed")
    return desk


def _selftest_hb_staleness():
    """The heartbeat-staleness gate, both directions and its legacy edge, built so a gate that measured silence from NOW
    instead of from each observation's own time fails two ways: MadHat has CURRENT beats but a 4 h silent era in its past
    (a now-gate takes the silent-era mark), and OldBoy has been silent for 3 h but was covered earlier (a now-gate
    refuses its covered-era mark).  Also: before the coverage record began -> legacy (mode alone); persistence through
    load_hb with the in-memory tail cleared; gnss_good mirrors the refusal."""
    import tempfile, shutil
    H = 3600.0
    saved = dict(PHASE_HIST), dict(HB_COV), dict(HB_LAST), CACHE[0]
    cache = tempfile.mkdtemp(prefix="bbgnd-hb-selftest-")
    try:
        PHASE_HIST.clear(); HB_COV.clear(); HB_LAST.clear(); CACHE[0] = cache
        now = time.time()
        for c in ("MadHat", "OldBoy"):
            with open(os.path.join(cache, f"{c}-phase.log"), "w") as f: f.write(f"{now - 13 * H:.1f} LOCKED\n")
        load_phases(cache)
        for t in [now - h for h in frange(11 * H, 6 * H, 600)] + [now - h for h in frange(2 * H, 1200, 600)]:
            record_beat("MadHat", t)
        for t in [now - h for h in frange(11 * H, 3 * H, 600)]:
            record_beat("OldBoy", t)
        ns = lambda age_h: int((now - age_h * H + TAI_MINUS_UTC) * 1e9)
        def case(prod, age_h, want, tag):
            ok, why = mark_producer_ok(prod, ns(age_h))
            assert ok == want, (tag, prod, age_h, ok, why)
            return why
        case("MadHat", 12.03, True, "before the record began: legacy, mode alone")
        case("MadHat", 8.02, True, "covered era")
        why = case("MadHat", 3.97, False, "silent era: refused though beats flow NOW")
        assert "SILENT" in why, why
        case("MadHat", 0.98, True, "covered again")
        case("madhat", 8.02, True, "key matches case-insensitively")
        why = case("OldBoy", 0.98, False, "OldBoy silent for 2 h by then: refused")
        assert "SILENT" in why, why
        case("OldBoy", 3.97, True, "OldBoy covered era accepted though it is silent NOW")
        assert gnss_good("MadHat", now - 8.02 * H) and not gnss_good("MadHat", now - 3.97 * H), "gnss_good must mirror"
        assert hb_covered("NeverSeen", now) is None, "no record at all is legacy None"
        HB_COV.clear(); HB_LAST.clear(); load_hb(cache)          # a restart: only the durable rows
        case("MadHat", 8.02, True, "covered era after reload")
        case("MadHat", 3.97, False, "silent era after reload")
        case("OldBoy", 5.02, True, "OldBoy covered era after reload")
    finally:
        PHASE_HIST.clear(); PHASE_HIST.update(saved[0]); HB_COV.clear(); HB_COV.update(saved[1])
        HB_LAST.clear(); HB_LAST.update(saved[2]); CACHE[0] = saved[3]
        shutil.rmtree(cache)
    print("hb staleness selftest OK -- a mark from a clock's 4 h silent era is refused though its beats flow now; a mark from "
          "a now-silent clock's covered era is taken; before the coverage record began, mode alone decides (legacy); the "
          "verdicts survive a reload from the durable rows; gnss_good mirrors", flush=True)


def frange(a, b, step):
    """a down to b exclusive, by -step (ages in seconds)."""
    out = []; x = a
    while x > b: out.append(x); x -= step
    return out


def _selftest_mark_gate():
    """The producer gate THROUGH bbgnd's own restart path (start_marks: the phase logs and the marks cache read from disk, the
    desk rebuilt by replay), against mark_producer_ok and the PHASE_HIST it reads.  The replay runs NOW, and the cases are built
    so a gate that looked at the producer's mode NOW instead of at each mark's time fails both ways: MadHat is LOCKED now but
    was in HOLDOVER for four hours of its cached marks (a now-gate takes them), and NewHat is in HOLDOVER now but was LOCKED
    for most of its marks (a now-gate refuses them).  NewHat also spent its first hour in ACQUIRING, whose marks must be
    refused (2027-01-02: ACQUIRING is out of GOOD_PHASES -- converging is not converged, the MadHat 12-30 window).
    TimeHat has no heartbeat history at all: refused, not assumed good.
    CONTROL: the same cache with both producers LOCKED throughout refuses nothing."""
    import tempfile, shutil, random
    from fractions import Fraction
    rnd = random.Random(20261229)
    saved = dict(PHASE_HIST), dict(EXCLUDE), CACHE[0]
    cache = tempfile.mkdtemp(prefix="bbgnd-gate-selftest-")
    try:
        TF = Fraction(65536 * 10 ** 9, 44100); H = 3600
        cfg = {"HD-T": {"observable": 3, "freq_hz": 100_100_000, "period_ns": str(TF), "grid_phase_ns": str(MK.HD_GRID_NS),
                        "ref": "MadHat", "chains_ok": ["airspy6"]}}
        now_u = time.time(); now_m = marks_now_ns()
        def mk(prod, h, n):                                     # a clean HD mark h hours before now, on the TAI-1970 scale
            t = now_m - int(h * H * 10 ** 9); g = MK.HD_GRID_NS; lab = g + ((t - g) // TF) * TF
            return {"producer": prod, "sigclock": "HD-T", "observable": 3, "freq_hz": 100_100_000, "t_gps_ns": t,
                    "mark_gps_ns": int(lab + Fraction(17_250_123_456) + Fraction(rnd.gauss(0, 200))), "label_gps_ns": lab,
                    "sd_ns": 200.0, "wms_verdict": "PASS", "wms_id": f"w{prod}{n}", "capture_id": f"{prod}-{n}", "chain": "airspy6",
                    "receiver_serial": "SN", "band_delay_source": "assumed0", "core_version": "core-1", "site_const_version": 1,
                    "systematic_sd_ns": {"band_delay": 400.0, "pre_injection": 5.0}, "lock_frac": 1.0, "frame_rate_ppb": 0.1,
                    "frame_rate_sd_ppb": 0.5, "wm_rate_sd_ppb": 0.3}
        hours = [10 - i / 3 for i in range(30)]                 # 30 marks, 20 min apart, from 10 h ago to 20 min ago
        for prod in ("MadHat", "NewHat", "TimeHat"):
            with open(os.path.join(cache, f"{prod}-marks.jsonl"), "w") as f:
                for n, h in enumerate(hours): f.write(MK.obs_to_json(mk(prod, h, n)) + "\n")
        def phases(hist):
            for c in ("MadHat", "NewHat"):
                with open(os.path.join(cache, f"{c}-phase.log"), "w") as f:
                    for h, ph in hist[c]: f.write(f"{now_u - h * H:.1f} {ph}\n")
            PHASE_HIST.clear(); EXCLUDE.clear(); load_phases(cache)
        def run():
            ev = os.path.join(cache, "marks-events.jsonl")
            if os.path.exists(ev): os.remove(ev)                 # the one file this test made under its own mkdtemp
            d = start_marks(cfg, cache)
            return d, {p: [t for t, _, _ in d.sc["HD-T"].tracks[p].seg] if p in d.sc["HD-T"].tracks else [] for p in ("MadHat", "NewHat", "TimeHat")}
        HO0, HO1, NH0, AC0 = 7.1, 3.1, 1.1, 9.1                 # mode changes 6 min off the 20-min mark grid: no mark on a boundary
        phases({"MadHat": [(11, "LOCKED"), (HO0, "HOLDOVER"), (HO1, "LOCKED")], "NewHat": [(11, "ACQUIRING"), (AC0, "LOCKED"), (NH0, "HOLDOVER")]})
        d, seg = run()
        u = lambda t: now_u - (t / 1e9 - TAI_MINUS_UTC)          # a mark's age in seconds, on bbgnd's clock
        n_mh_hold = sum(1 for h in hours if HO1 < h <= HO0); n_nh_hold = sum(1 for h in hours if h <= NH0)
        n_nh_acq = sum(1 for h in hours if h > AC0)
        assert seg["MadHat"] and all(not (HO1 * H < u(t) <= HO0 * H) for t in seg["MadHat"]), "MadHat's HOLDOVER-era marks were taken"
        assert d.last_t[("HD-T", "MadHat")] == now_m - int(min(hours) * H * 10 ** 9), "MadHat's last LOCKED mark is its last accepted"
        assert not seg["TimeHat"], "a producer with no heartbeat history was taken"
        assert d.counts["refused"] == n_mh_hold + n_nh_hold + n_nh_acq + len(hours), (dict(d.counts), n_mh_hold, n_nh_hold, n_nh_acq)
        nh_taken = [u(t) for t in seg["NewHat"]]
        assert len(nh_taken) >= 1 and all(NH0 * H < a < AC0 * H for a in nh_taken), "NewHat's LOCKED-era marks must pass though it is in HOLDOVER now; its ACQUIRING-era marks must not"
        acc = d.counts["first"] + d.counts["confirm"] + d.counts["step_candidate"] + d.counts["step_confirmed"] + d.counts["step_candidate_replaced"]
        assert acc == 2 * len(hours) - n_mh_hold - n_nh_hold - n_nh_acq, (dict(d.counts), acc)
        g = mark_producer_ok("NewHat", mk("NewHat", 9.5, 0)["t_gps_ns"]); assert not g[0] and "mode ACQUIRING" in g[1], g
        g = mark_producer_ok("MadHat", mk("MadHat", 5, 0)["t_gps_ns"]); assert not g[0] and "mode HOLDOVER" in g[1], g
        g = mark_producer_ok("TimeHat", mk("TimeHat", 5, 0)["t_gps_ns"]); assert not g[0] and "no heartbeat mode" in g[1], g
        g = mark_producer_ok("madhat", mk("MadHat", 2, 0)["t_gps_ns"]); assert g[0], g          # the key matches case-insensitively
        # CONTROL: LOCKED throughout -> nothing of MadHat's or NewHat's refused; TimeHat still is
        phases({"MadHat": [(11, "LOCKED")], "NewHat": [(11, "LOCKED")]})
        d2, seg2 = run()
        acc2 = sum(d2.counts[k] for k in ("first", "confirm", "step_candidate", "step_confirmed", "step_candidate_replaced"))
        assert d2.counts["refused"] == len(hours) and acc2 == 2 * len(hours), (dict(d2.counts), acc2)
    finally:
        PHASE_HIST.clear(); PHASE_HIST.update(saved[0]); EXCLUDE.clear(); EXCLUDE.update(saved[1]); CACHE[0] = saved[2]
        shutil.rmtree(cache)                                     # only the directory this test made (mkdtemp above)
    print(f"mark gate selftest OK -- through start_marks' replay at NOW: MadHat's {n_mh_hold} HOLDOVER-era marks refused though it "
          f"is LOCKED now, NewHat's LOCKED-era marks taken though it is in HOLDOVER now ({n_nh_hold} of its later ones refused), "
          f"NewHat's {n_nh_acq} ACQUIRING-era marks refused (converging is not converged), "
          f"TimeHat with no heartbeat history refused ({len(hours)}); the same cache LOCKED throughout refuses only TimeHat", flush=True)


def _selftest_marks():
    """END TO END through a real caster (bbgnd_caster.serve, in process): two producers push OBS v2 MARK frames to their
    upload mounts; bbgnd's own obs_reader ingests them; bbgnd's own publisher sends SIGCORR v2 to /SIGNET; a consumer reads
    /SIGNET like any clock and bbgld_coldstart.decide recovers its hidden PHC error.  Then the refusals that matter on the
    wire, a restart that rebuilds the same state from the cache, and the event log."""
    import tempfile, types, random
    from fractions import Fraction
    import bbgnd_caster as C, bbgld_coldstart as CS
    rnd = random.Random(20261218)
    spw, rpw = "src-pw", "reader-pw"; C.READER_PW[0] = rpw
    ls = socket.socket(); ls.bind(("127.0.0.1", 0)); ls.listen(16); port = ls.getsockname()[1]
    def acc():
        while True:
            c, ad = ls.accept(); threading.Thread(target=C.serve, args=(c, ad, spw), daemon=True).start()
    threading.Thread(target=acc, daemon=True).start()
    caster = f"127.0.0.1:{port}"
    cache = tempfile.mkdtemp(prefix="bbgnd-marks-selftest-")
    TF = Fraction(65536 * 10 ** 9, 44100); P12 = Fraction(2218 * 10 ** 6, 9); G12 = Fraction(100_300_0000, 9)
    cfg = {"HD-T": {"observable": 3, "freq_hz": 100_100_000, "period_ns": str(TF), "grid_phase_ns": str(MK.HD_GRID_NS), "ref": "MadHat",
                    "chains_ok": ["airspy6"]},
           "RF12-T": {"observable": 4, "freq_hz": 207_000_000, "period_ns": str(P12), "grid_phase_ns": str(G12),
                      "ref": "MadHat", "chains_ok": ["x310"]}}
    for c in ("MadHat", "NewHat"): PHASE_HIST[c] = [(time.time() - 86400, "LOCKED")]   # both producers steered from GNSS (the gate)
    MARKS[0] = start_marks(cfg, cache)
    B = {"HD-T": 3 * 3600e9 + 17.25e9 + 123456.0, "RF12-T": 15.438e9 + 1234.0}
    PATH = {"MadHat": 0, "NewHat": 31_250}                       # a receive-path term at NewHat (synthetic)
    GRID = {"HD-T": (TF, MK.HD_GRID_NS), "RF12-T": (P12, G12)}       # HD: the ALFN grid on the TAI-1970 scale (Survey, 2026-12-20)
    now = marks_now_ns(); n_cap = [0]                              # observations on the producers' TAI-1970 scale, as in production
    def mk(prod, sig, t, **kw):
        P, g = GRID[sig]; n = (t - g) // P; lab = g + n * P
        sd = 200.0 if sig == "HD-T" else 15.0
        n_cap[0] += 1
        o = {"producer": prod, "sigclock": sig, "observable": 3 if sig == "HD-T" else 4, "freq_hz": 1, "t_gps_ns": t,
             "mark_gps_ns": int(lab + Fraction(B[sig]) + PATH[prod] + Fraction(rnd.gauss(0, sd))), "label_gps_ns": lab,
             "sd_ns": sd, "wms_verdict": "PASS", "wms_id": f"w{n_cap[0]}", "capture_id": f"{prod}-{sig}-{n_cap[0]}",
             "chain": "airspy6" if sig == "HD-T" else "x310", "receiver_serial": "SN", "band_delay_source": "assumed0",
             "core_version": "core-1",
             "site_const_version": 1, "systematic_sd_ns": {"band_delay": 400.0 if sig == "HD-T" else 50.0, "pre_injection": 5.0},
             "lock_frac": 1.0 if sig == "HD-T" else None, "frame_rate_ppb": 0.1, "frame_rate_sd_ppb": 0.5, "wm_rate_sd_ppb": 0.3}
        o.update(kw); return o
    def source(mount):
        c = socket.create_connection(("127.0.0.1", port)); c.sendall(f"SOURCE {spw} /{mount}\r\nSource-Agent: t\r\n\r\n".encode())
        assert c.recv(64).startswith(b"ICY 200"); return c
    up = {"MadHat": source("MADHAT-OBS"), "NewHat": source("NEWHAT-OBS")}
    sent = []
    for k in range(11, -1, -1):                                  # 12 epochs, 5 min apart, ending now
        t = now - k * 300 * 10 ** 9
        for prod in ("MadHat", "NewHat"):
            for sig in ("HD-T", "RF12-T"):
                o = mk(prod, sig, t + (7 if prod == "NewHat" else 0)); sent.append(o)
                up[prod].sendall(R.mark_encode(o))
    dup = sent[0]; up["MadHat"].sendall(R.mark_encode(dup))      # a re-send: deduplicated
    impostor = mk("NewHat", "HD-T", now + 1)                     # NewHat's frame on MadHat's mount: refused
    up["MadHat"].sendall(R.mark_encode(impostor))
    failed = mk("MadHat", "HD-T", now + 2, wms_verdict="FAIL:drop"); up["MadHat"].sendall(R.mark_encode(failed))
    # two unconfigured SigClocks, one per refusal branch (246ed41 split them, and this test then failed on main until 2026-12-19
    # because its one unknown, HD-named, was taken down the name-by-frequency path and refused in that path's words): an HD
    # wire name with no HD SigClock at its frequency, and a non-HD name the intake has never heard of
    unknown = mk("MadHat", "HD-T", now + 3, sigclock="HD-NOPE"); up["MadHat"].sendall(R.mark_encode(unknown))
    unknown2 = mk("MadHat", "RF12-T", now + 4, sigclock="RF-NOPE"); up["MadHat"].sendall(R.mark_encode(unknown2))
    nexp = len(sent) + 4
    for m in ("MADHAT-OBS", "NEWHAT-OBS"):
        threading.Thread(target=obs_reader, args=(caster, m, rpw, cache), daemon=True).start()
    t_end = time.time() + 20
    while sum(v for k, v in MARKS[0].counts.items() if k != "duplicate") < nexp and time.time() < t_end: time.sleep(0.05)
    while MARKS[0].counts["duplicate"] < 1 and time.time() < t_end: time.sleep(0.05)
    c = MARKS[0].counts
    assert sum(v for k, v in c.items() if k != "duplicate") == nexp and c["duplicate"] >= 1, dict(c)
    assert c["refused"] == 4 and c["step_candidate"] == 0 and c["provenance_change"] == 0, dict(c)
    whys = [json.loads(l).get("why") or "" for l in open(os.path.join(cache, "marks-events.jsonl"))]
    for w in ("upload mount", "verdict 'FAIL:drop'", "no HD SigClock configured at", "'RF-NOPE' not configured"):
        assert any(w in x for x in whys), (w, whys)
    # bbgnd's own publisher -> /SIGNET -> a consumer reading it like any clock
    a = types.SimpleNamespace(caster=caster, publish_mount="SIGNET", publish_s=0.2)
    threading.Thread(target=publisher, args=(a, spw), daemon=True).start()
    while True:                                                  # the publisher registers /SIGNET asynchronously
        sub = socket.create_connection(("127.0.0.1", port)); sub.sendall(b"GET /SIGNET HTTP/1.0\r\nUser-Agent: NTRIP t\r\n\r\n")
        sub.settimeout(5); buf = sub.recv(64)
        if buf.startswith(b"ICY 200") or time.time() > t_end: break
        sub.close(); time.sleep(0.1)
    assert buf.startswith(b"ICY 200"), buf
    buf = buf.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in buf else b""
    corrs = {}
    while len(corrs) < 2 and time.time() < t_end + 10:
        fr, used = R.parse_frames(buf); buf = buf[used:]
        for pl in fr:
            d = R.sigcorr2_decode(pl)
            if d: corrs[d["sigclock"]] = d
        if len(corrs) < 2: buf += sub.recv(4096)
    assert set(corrs) == {"HD-T", "RF12-T"}, corrs
    for name, d in corrs.items():
        assert d["n_clocks"] == 2 and not d["step_pending"] and not d["unlocked"] and 0 <= d["age_s"] < 5, d   # two-sided: -3.16e8 s passed "< 5"
        assert abs(d["theta_ns"] - B[name]) < (300 if name == "HD-T" else 30), (name, d["theta_ns"] - B[name])
        assert d["sd_theta_ns"] >= (400.0 if name == "HD-T" else 50.0)           # the systematic floor survives the wire
    # the consumer: a cold PHC, hidden error E, one HD label and RF12 bootstrap marks, at the reference site
    E = -(now - 12_345_678_901) + Fraction(321, 1000)            # a PHC near zero: the no-GNSS cold start's case
    t_c = now + 30 * 10 ** 9
    def cobs(sig, label):
        # the frame ARRIVING just after t_c (true arrival = label + B): the two marks sit within a frame of each other in PHC time,
        # as one capture's do (decide() carries them to one epoch; counting labels from t_c put them B apart).  PHC still: rate 0
        P, g = GRID[sig]; n = (t_c - Fraction(B[sig]) - g) // P + 1; lab = g + n * P
        return {"sigclock": sig, "mark_ns": int(lab + Fraction(B[sig]) + E), "label_gps_ns": lab if label else None,
                "sd_ns": 200.0 if sig == "HD-T" else 15.0, "wms_verdict": "PASS", "frame_rate_ppb": 0.0, "frame_rate_sd_ppb": 2.0}
    dec = CS.decide(corrs, [cobs("HD-T", True), cobs("RF12-T", False)], {"HD-T": "owner1", "RF12-T": "owner2"},
                    policy={"min_owners": 2})
    assert dec["ok"] and abs(float(dec["step_ns"] - E)) < 100, (dec.get("why"), float(dec.get("step_ns", 0) - E))
    # a RESTART: a fresh desk from bbgnd's cache gives the same publication (replay is deterministic, duplicates skipped)
    live = {n: p for n, f, p in MARKS[0].publish_frames(now + 10 ** 9) if f}
    desk2 = start_marks(cfg, cache)
    again = {n: p for n, f, p in desk2.publish_frames(now + 10 ** 9) if f}
    assert set(again) == set(live) and all(abs(again[n]["theta_ns"] - live[n]["theta_ns"]) < 1e-6 for n in live), (again, live)
    assert desk2.counts["refused"] == 4, dict(desk2.counts)
    ncache = sum(1 for p in glob.glob(os.path.join(cache, "*-marks.jsonl")) for _ in open(p))
    assert ncache == nexp, (ncache, nexp)                         # every non-duplicate observation cached once, exactly
    import shutil; shutil.rmtree(cache)                          # only the directory this test made (mkdtemp above)
    print(f"selftest OK -- {len(sent)} MARK frames from two producers through a real caster into bbgnd's obs_reader; a "
          "re-send deduplicated; an impostor producer, a FAIL verdict and two unconfigured SigClocks (one per branch) refused and logged; "
          "bbgnd's publisher sent SIGCORR v2 to /SIGNET, read back like any clock with the systematic sd floor intact; a "
          f"consumer with its PHC near zero recovered its hidden error to {abs(float(dec['step_ns'] - E)):.0f} ns through "
          "bbgld_coldstart; a restart rebuilt the same publication from the cache")


if __name__ == "__main__":
    main()
