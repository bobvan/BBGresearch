#!/usr/bin/env python3
"""contobs_guard -- a once-a-minute watcher beside a standing contobs run on a PRODUCTION clock's host (the lead, 2026-10-18;
Hardy's flag: contobs writes ~1 GB/day to the same SD card whose writeback stalls were MadHat's EXTINT gaps).

Every minute it appends one row to its log (default <base>/guard.jsonl ON DISK, ~0.4 MB/day; it was /dev/shm until 2026-10-29,
where systemd-logind's RemoveIPC deleted it whenever the user's last session ended on a Linger=no host -- NewHat lost two
nights' guard rows that way):
  Dirty and Writeback (kB, /proc/meminfo), the kernel's hung-task count (dmesg lines since start), and the EXTINT csv's
  longest row gap and gaps > 2.5 s in that minute -- so a rise in gaps can be split into "SD write load" vs "CPU/radio".
STOP RULE, fixed before the run (it only ever STOPS contobs, by touching <base>/STOP; it never restarts or deletes):
  * any INTERIOR EXTINT row gap >= --gap-stop-s (30 s: below bbgld's ~35 s HOLDOVER trip), or
  * the OPEN TAIL (newest row to the minute's end) >= --gap-stop-s on two consecutive minutes, or >= 3x it once -- the tail
    is also bbgld's CSV flush lag (up to 9.5 s on NewHat), so one late flush must not stop a run, but a stream that stops
    inside one file is seen ONLY here (Hardy's review, 2026-10-20), or
  * no EXTINT rows at all for --empty-minutes consecutive minutes (2): a dead EXTINT, e.g. a new EMPTY extint file after a
    bbgld restart, used to score as "no gap" forever (Hardy's review B2, fired on constructed files), or
  * Writeback > --wb-stop-kb for --wb-minutes consecutive minutes (10 MB, 5 min), or
  * any new mmc hung-task line in dmesg.

LIVE EXTINT AGE (2026-10-28, the lead).  The open-tail and dead-EXTINT rules now use bbgld's IN-MEMORY
loop.extint_age_s from http://127.0.0.1:--bbgld-port/api/state, and fall back to the csv tail only when bbgld cannot be
reached.  WHY: since 2026-10-07 bbgld's TIM-TM2 reader only ENQUEUES its log lines and a DiskWriter thread writes them, so
under SD writeback the csv's newest row can lag the live stream by 90 s while no EXTINT sample is lost.  Both MadHat
STOPs (10-24 10:59Z, which ended 4.5 days of observing unnoticed, and 10-28 21:06Z, 6 min after a restart) were exactly
this: 320/320 and 240/240 rows present afterwards, max inter-row gap 1.03 s, LOCKED throughout.  The csv tail measured
contobs's OWN write load and read it as an EXTINT stall.  Thresholds are unchanged.  Each minute also logs bbgld's
disk_queue / disk_dropped / disk_slowest_s, so the write pressure is a measured quantity rather than an inferred one.

  contobs_guard.py --base ~/contobs/standing [--log <path>; default <base>/guard.jsonl]
  contobs_guard.py --selftest
"""
import argparse, glob, json, os, re, subprocess, sys, time


def meminfo():
    out = {}
    for l in open("/proc/meminfo"):
        k, v = l.split(":", 1)
        if k in ("Dirty", "Writeback"): out[k] = int(v.split()[0])
    return out


TAIL_BYTES = 64_000      # ~8 min of EXTINT rows; the window needs ~2 (was 400 KB, ~1 h: the read itself blocked ~40 s under writeback)


def extint_tail(path, since):
    """Row times after `since` from the tail of bbgld's EXTINT csv."""
    t = []
    with open(path, "rb") as f:
        f.seek(0, 2); n = f.tell(); f.seek(max(0, n - TAIL_BYTES))
        if n > TAIL_BYTES: f.readline()                                      # a partial line only if we seeked into the file
        for l in f:
            try:
                x = float(l.split(b",", 1)[0])
                if x > since: t.append(x)
            except ValueError: pass
    return t


def hung_lines():
    try:
        r = subprocess.run(["sudo", "-n", "dmesg"], capture_output=True, text=True, timeout=10)
        return [l for l in r.stdout.splitlines() if "blocked for more than" in l or ("mmc" in l and "hung" in l.lower())]
    except Exception:
        return None


def bbgld_live(port, timeout=5.0):
    """bbgld's in-memory loop state, or None if unreachable.  Not behind the disk queue, unlike the csv."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=timeout) as r:
            d = json.load(r)
        fetch_t = time.time()                                            # at RECEIPT (Hardy): HTTP latency counts against bbgld
        L = d.get("loop", {})
        return {**{k: L.get(k) for k in ("extint_age_s", "disk_queue", "disk_dropped", "disk_slowest_s")}, "state_t": d.get("t"),
                "fetch_t": fetch_t, "mode": (d.get("mode") or {}).get("name")}
    except Exception:
        return None


def hung_onsets(lines):
    """Wall-clock ONSET of each hung-task report: the kernel reports a task blocked for > hung_task_timeout_secs, so the stall
    began at least that long before the line's own timestamp.  dmesg's [seconds-since-boot] is mapped via /proc/uptime."""
    try:
        up = float(open("/proc/uptime").read().split()[0]); to = float(open("/proc/sys/kernel/hung_task_timeout_secs").read())
    except (OSError, ValueError):
        return [None] * len(lines)
    now, out = time.time(), []
    for l in lines:
        m = re.match(r"\[\s*(\d+\.\d+)\]", l)
        out.append(now - (up - float(m.group(1))) - to if m else None)
    return out


def segment_span(base):
    """(start, end) wall times of the standing loop's most recent NON-refused segment; end None while it runs.  (None, None) if
    there is none.  The END matters (Caleb): between segments (back-off, after a bbgld restart) no contobs process exists."""
    starts, refused, ends = {}, set(), {}                                        # a REFUSED lease logs a 0 s segment every retry_s: skip
    try:                                                               # those, or a stall after a refusal reads as "during"
        for l in open(os.path.join(base, "standing.jsonl")):
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("ev") == "segment_start" and r.get("out"): starts[r["out"]] = r.get("t")
            if r.get("ev") == "segment_end":
                if r.get("refused"): refused.add(r.get("out"))
                else: ends[r.get("out")] = r.get("t")
    except OSError:
        return (None, None)
    real = [(t, o) for o, t in starts.items() if o not in refused and t is not None]
    if not real: return (None, None)
    t, o = max(real)
    return (t, ends.get(o))


def newest_extint():
    f = sorted(glob.glob("/var/lib/bbgld/extint-*.csv"))                  # bbgld opens extint-<start>.csv at every start
    return f[-1] if f else None


def score_minute(ext, last, now, newest):
    """One minute's EXTINT scoring -> (ext, last, interior max gap s, tail gap s, gaps, rows, event or None).  A bbgld RESTART opens a new extint
    file; the old file's silence is the restart, not a gap contobs could cause (2026-10-18 16:46Z: read as a 38.4 s gap, it
    STOPPED the NewHat run).  So on a new file: emit a bbgld_restart event and score this minute on the new file only."""
    ev = None
    if newest != ext:
        ev = {"ev": "bbgld_restart", "old": ext, "new": newest}; ext = newest; last = now - 60
    t = [x for x in extint_tail(ext, last - 60) if x > last - 60]          # keep one row before the minute so a gap spanning the edge counts
    gaps = [t[i] - t[i - 1] for i in range(1, len(t)) if t[i] > last]
    tail_gap = now - t[-1] if t else None                                 # a gap still OPEN at the minute's end
    return ext, last, max(gaps, default=None), tail_gap, gaps, len(t), ev


TAIL_GRACE_S = 60.0                                                  # contobs's dirty pages after exit (Hardy)
DISK_QUEUE_CAP = 20000                                               # bbgld DiskWriter(maxsize=20000)
LEASE_MODES = ("LOCKED", "CALIBRATING")                             # bbgld grants leases only in these (bbgld executive)


def decide(row, state, a):
    """The stop rule, pure, so the selftest can fire each branch.  Returns a reason or None."""
    dd = row.get("disk_dropped"); prev = state.get("dropped")
    if dd is not None: state["dropped"] = dd
    if dd is not None and prev is not None and dd > prev:                # a DECREASE is a bbgld restart (counter reset), not a rise
        return f"contobs write load cost bbgld {dd - prev} log line(s) (DiskWriter dropped {prev} -> {dd})"
    # MODE GATE (2026-10-29, the lead): EXTINT rules apply only when contobs COULD be the cause, i.e. bbgld was in a lease
    # mode (LOCKED/CALIBRATING) this minute or the previous one.  Outside them bbgld has REVOKED contobs's lease: contobs is
    # not writing, so an EXTINT loss there is not its doing (NewHat's TP1 stray cycle ran 10-26..28 with contobs stopped).
    # Unknown mode (bbgld unreachable / older API) keeps every rule.  The disk-drop rule above is not gated.
    mode, prev_mode = row.get("mode"), state.get("prev_mode")
    state["prev_mode"] = mode
    if mode is not None and mode not in LEASE_MODES and (prev_mode is None or prev_mode not in LEASE_MODES):
        state["tail_run"] = 0; state["empty_run"] = 0
        state["skipped"] = state.get("skipped", 0) + 1
        return None
    recovering = prev_mode is not None and prev_mode not in LEASE_MODES     # Caleb: the RECOVERY minute's first new row spans the
    if recovering: state["gap_skipped"] = state.get("gap_skipped", 0) + 1     # whole outage; bbgld can be LOCKED again in the same
    elif row["max_gap_s"] is not None and row["max_gap_s"] >= a.gap_stop_s:   # minute (10-21: TM2 back 00:10:50Z, LOCKED 00:11:00Z)
        return f"EXTINT gap {row['max_gap_s']:.1f} s >= {a.gap_stop_s}"
    live = row.get("live_age_s")                                         # bbgld's in-memory EXTINT age; None = unreachable
    sa = row.get("state_age_s")                                          # age of bbgld's state snapshot: a FROZEN tick thread
    if live is not None and sa is not None: live = live + max(0.0, sa)   # (Hardy) serves a small age forever; add it in
    frozen = sa is not None and sa > 10.0
    tg, src = ((live, "bbgld tick frozen: effective EXTINT age" if frozen else "live EXTINT age") if live is not None
               else (row.get("tail_gap_s"), "EXTINT open tail (csv; bbgld unreachable)"))
    state["tail_run"] = state.get("tail_run", 0) + 1 if (tg is not None and tg >= a.gap_stop_s) else 0
    if tg is not None and tg >= 3 * a.gap_stop_s: return f"{src} {tg:.1f} s >= {3 * a.gap_stop_s:.0f}"
    if state["tail_run"] >= 2: return f"{src} >= {a.gap_stop_s} s on {state['tail_run']} consecutive minutes"
    empty = row.get("rows") == 0 and (live is None or live >= a.gap_stop_s)   # an empty csv minute under a LIVE stream is lag
    state["empty_run"] = state.get("empty_run", 0) + 1 if empty else 0
    if state["empty_run"] >= a.empty_minutes: return f"no EXTINT rows for {state['empty_run']} consecutive minutes (dead EXTINT)"
    # DIRECT DiskWriter bound (Hardy, 2026-10-29): stop BEFORE bbgld drops a log line -- queue past half its capacity, or its
    # slowest write RISING past the bound (bbgld reports a running high-water mark, so only a new maximum counts).
    q = row.get("disk_queue")
    if q is not None and q >= a.queue_stop_frac * DISK_QUEUE_CAP:
        return f"bbgld DiskWriter queue {q} >= {a.queue_stop_frac:.0%} of {DISK_QUEUE_CAP} (log lines about to be dropped)"
    # slowest write: an ALARM, never a STOP (Hardy): it costs bbgld log LATENCY, not data or timing, and a STOP needs a human
    sl, prev_sl = row.get("disk_slowest_s"), state.get("slowest")
    if sl is not None: state["slowest"] = sl
    if sl is not None and sl >= a.slowest_stop_s and (prev_sl is None or sl > prev_sl):
        row["alarm"] = f"bbgld DiskWriter slowest write rose to {sl:.1f} s >= {a.slowest_stop_s:.0f} (latency only; not a stop)"
    # WRITEBACK: log-only by default (Hardy): it was a PROXY for contobs reaching the discipline path, and it fired on 10-28
    # 23:55Z while that path measured healthy (EXTINT continuous, 0 drops).  --writeback-rule stop restores the old rule.
    state["wb_run"] = state.get("wb_run", 0) + 1 if row["Writeback_kB"] > a.wb_stop_kb else 0
    if a.writeback_rule == "stop" and state["wb_run"] >= a.wb_minutes: return f"Writeback > {a.wb_stop_kb} kB for {state['wb_run']} min"
    # HUNG TASK, causally gated (2026-10-29, the lead): only a stall whose ONSET (report time minus the kernel timeout) falls
    # inside the current contobs segment can be contobs's doing.  NewHat 03:37:54Z: blocked > 120 s, so onset <= 03:35:54Z,
    # while contobs started 03:36:12Z -> bbgld's own spool, not contobs.  Unknown onset or segment keeps the stop.
    if row.get("hung_new"):
        on, seg, end = row.get("hung_onset_t"), row.get("segment_t"), row.get("segment_end_t")
        # Window [segment start, segment end + TAIL_GRACE_S] (Hardy): after exit, contobs's own dirty pages are still written back
        # (dirty_expire 30 s + the flusher interval).  The onset used is the LATEST possible one (khungtaskd scans once per
        # timeout, so a line at T means onset in ~[T - 2*timeout, T - timeout]); "latest onset < start" is therefore truly before.
        if on is not None and seg is not None and (on < seg or (end is not None and on > end + TAIL_GRACE_S)):
            where = f"{seg - on:.0f} s BEFORE the contobs segment began" if on < seg else f"{on - end:.0f} s AFTER the segment ended"
            row["alarm"] = (row.get("alarm", "") + "; " if row.get("alarm") else "") + \
                f"hung task with onset {where} (not attributable; no stop)"
            return None
        if getattr(a, "hung_rule", "stop") == "log":
            # Bob, 2026-10-29: on a host whose card stalls CONTINUALLY under bbgld's own spool (MadHat), "onset inside the
            # segment" is coincidence, not causation (Hardy), and the stop ended segments ~hourly.  log = alarm only; the
            # DiskWriter queue rule and the live EXTINT age remain the STOPs.  The A/B (hung lines/h, contobs on vs off)
            # decides whether this becomes the default.
            row["alarm"] = (row.get("alarm", "") + "; " if row.get("alarm") else "") + \
                f"{row['hung_new']} hung task(s) in the segment (--hung-rule log: alarm, no stop)"
            return None
        return f"{row['hung_new']} new hung-task line(s) in dmesg"
    return None


def main(a):
    ext = newest_extint()
    h0 = hung_lines(); n_hung0 = len(h0) if h0 is not None else None
    last = time.time(); state = {}
    log = open(a.log, "a")
    log.write(json.dumps({"ev": "guard_start", "t": round(last, 1), "extint": ext, "rule": {"gap_stop_s": a.gap_stop_s, "wb_stop_kb": a.wb_stop_kb,
              "wb_minutes": a.wb_minutes, "hung": "any new", "hung_rule": a.hung_rule, "writeback_rule": a.writeback_rule, "args": vars(a),
              "tail": f">= {a.gap_stop_s} s x2 or >= {3 * a.gap_stop_s} s", "empty_minutes": a.empty_minutes}, "hung_at_start": n_hung0}) + "\n"); log.flush()
    while not os.path.exists(os.path.join(a.base, "STOP")):
        time.sleep(60)
        now = time.time(); m0 = time.monotonic()
        ext, last, mg, tg, gaps, nrows, ev = score_minute(ext, last, now, newest_extint())
        if ev: log.write(json.dumps({**ev, "t": round(now, 1)}) + "\n"); log.flush()
        h = hung_lines(); hn = (len(h) - n_hung0) if (h is not None and n_hung0 is not None) else None
        ons = [o for o in hung_onsets(h[n_hung0:]) if o is not None] if hn else []
        span = segment_span(a.base)
        lv = bbgld_live(a.bbgld_port) or {}
        row = {"t": round(now, 1), **{k + "_kB": v for k, v in meminfo().items()}, "max_gap_s": round(mg, 2) if mg is not None else None,
               "tail_gap_s": round(tg, 2) if tg is not None else None,
               "live_age_s": round(lv["extint_age_s"], 2) if lv.get("extint_age_s") is not None else None,
               "state_age_s": round(lv["fetch_t"] - lv["state_t"], 2) if lv.get("state_t") is not None else None,
               "score_s": round(time.monotonic() - m0, 2), "mode": lv.get("mode"),                # scoring + dmesg + fetch duration (monotonic)
               "disk_queue": lv.get("disk_queue"), "disk_dropped": lv.get("disk_dropped"), "disk_slowest_s": lv.get("disk_slowest_s"),
               "gaps_gt2p5": sum(1 for g in gaps if g > 2.5), "rows": nrows, "hung_new": hn,
               "hung_onset_t": round(max(ons), 1) if ons else None, "segment_t": span[0], "segment_end_t": span[1]}
        if row["state_age_s"] is not None and row["state_age_s"] < -1.0:   # impossible after the receipt fix, barring a clock step
            row["anomaly"] = f"bbgld state t is {-row['state_age_s']:.1f} s AHEAD of the guard's clock at receipt (clock step?)"
        why = decide(row, state, a)
        if not why and hn and h is not None: n_hung0 = len(h)                # judged and not attributable: mark SEEN (Caleb)
        if why: row["STOP"] = why
        log.write(json.dumps(row) + "\n"); log.flush()
        if why:
            open(os.path.join(a.base, "STOP"), "w").write(f"contobs_guard {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}: {why}\n")
            break
        last = now


def _selftest():
    a = argparse.Namespace(gap_stop_s=30.0, wb_stop_kb=10240, wb_minutes=5, empty_minutes=2, writeback_rule="stop",
                           queue_stop_frac=0.5, slowest_stop_s=120.0)
    base = {"Writeback_kB": 0, "max_gap_s": 3.0, "tail_gap_s": 0.5, "rows": 120, "hung_new": 0}
    assert decide(dict(base), {}, a) is None
    assert "gap" in decide(dict(base, max_gap_s=31.0), {}, a)
    st = {}; r = [decide(dict(base, Writeback_kB=20000), st, a) for _ in range(5)]
    assert r[:4] == [None] * 4 and "Writeback" in r[4], r
    st = {}; [decide(dict(base, Writeback_kB=20000), st, a) for _ in range(3)]; decide(dict(base), st, a)
    assert st["wb_run"] == 0                                              # the run must be CONSECUTIVE
    assert "hung" in decide(dict(base, hung_new=1), {}, a)
    # the restart branch, FIRED on constructed files: the old file goes silent 40 s before `now`, a newer file has rows
    import tempfile
    d = tempfile.mkdtemp(); old, new = os.path.join(d, "extint-A.csv"), os.path.join(d, "extint-B.csv"); now = 10_000.0
    open(old, "w").write("".join(f"{x:.1f},0\n" for x in range(9900, 9961)))
    open(new, "w").write("".join(f"{x:.1f},0\n" for x in range(9975, 10000)))
    _, _, mg0, tg0, *_ = score_minute(old, now - 60, now, old)             # control: no restart seen -> the 40 s open tail
    assert tg0 >= 39 and decide(dict(base, max_gap_s=mg0, tail_gap_s=tg0), {}, a) is None, tg0   # ONE late tail: not yet
    st = {}; decide(dict(base, tail_gap_s=tg0), st, a)
    assert "consecutive" in decide(dict(base, tail_gap_s=45.0), st, a)        # a 30-90 s tail again next minute: STOP
    assert "open tail" in decide(dict(base, tail_gap_s=95.0), {}, a)          # >= 90 s once: STOP
    st = {}; [decide(dict(base, tail_gap_s=9.5), st, a) for _ in range(5)]
    assert st["tail_run"] == 0                                                 # NewHat's 9.5 s flush lag never accumulates
    ext, last, mg1, tg1, gaps1, n1, ev = score_minute(old, now - 60, now, new)
    assert ev and ev["ev"] == "bbgld_restart" and ext == new and n1 == 25 and mg1 <= 1.01 and decide(dict(base, max_gap_s=mg1, tail_gap_s=tg1), {}, a) is None, (ev, mg1, n1)
    # B2 (Hardy, 2026-10-20), FIRED: a bbgld restart onto a new EMPTY extint file used to pass every minute (rows 0, gap None)
    dead = os.path.join(d, "extint-C.csv"); open(dead, "w").close(); st = {}; verdicts = []
    for k in range(3):
        t_ = now + 60 * (k + 1)
        _, _, mgk, tgk, _, nk, _ = score_minute(dead, t_ - 60, t_, dead)
        verdicts.append(decide(dict(base, max_gap_s=mgk, tail_gap_s=tgk, rows=nk), st, a))
    assert verdicts[0] is None and verdicts[1] and "dead EXTINT" in verdicts[1], verdicts
    # LIVE AGE (2026-10-28), every branch FIRED.  (1) The 10-28 21:06Z case: csv tail 90.1 s (log lag) while bbgld's live
    # age is 0.8 s -> NO stop, on any minute, and an empty csv minute under a live stream is not "dead".
    st = {}; v = [decide(dict(base, tail_gap_s=90.1, live_age_s=0.8), st, a) for _ in range(4)]
    assert v == [None] * 4 and st["tail_run"] == 0, v
    st = {}; v = [decide(dict(base, tail_gap_s=None, rows=0, live_age_s=0.9), st, a) for _ in range(3)]
    assert v == [None] * 3 and st["empty_run"] == 0, v
    # (2) a REAL stall: live age 95 s stops at once; live 40 s stops on the 2nd consecutive minute (thresholds unchanged)
    assert "live EXTINT age 95.0" in decide(dict(base, tail_gap_s=95.0, live_age_s=95.0), {}, a)
    st = {}; v = [decide(dict(base, live_age_s=40.0), st, a) for _ in range(2)]
    assert v[0] is None and "live EXTINT age >= 30.0 s on 2" in v[1], v
    # (3) a real stall with a STALE csv too: live 45 s and 0 csv rows -> still stops (tail rule on the 2nd minute)
    st = {}; v = [decide(dict(base, tail_gap_s=None, rows=0, live_age_s=45.0), st, a) for _ in range(2)]
    assert v[0] is None and v[1] and "live EXTINT age" in v[1], v
    # (4) bbgld UNREACHABLE (live None): the old csv rule applies unchanged -- 95 s tail stops, naming its source
    assert "csv; bbgld unreachable" in decide(dict(base, tail_gap_s=95.0, live_age_s=None), {}, a)
    # (5) Hardy, FIRED: a FROZEN bbgld tick -- the HTTP thread serves live 0.8 s, but the state snapshot is 200 s old,
    # csv empty and tail 200 s.  Effective age 200.8 s -> STOP at once, naming the frozen tick.  A fresh snapshot (0.5 s) does not.
    v = decide(dict(base, tail_gap_s=200.0, rows=0, live_age_s=0.8, state_age_s=200.0), {}, a)
    assert v and "tick frozen" in v, v
    assert decide(dict(base, tail_gap_s=90.1, live_age_s=0.8, state_age_s=0.5), {}, a) is None
    # (6) Hardy, FIRED: a RISE in DiskWriter drops stops (records lost to contobs's load) and pre-empts the csv-gap reason;
    # a DECREASE (bbgld restart resets the counter) does not; steady drops do not
    st = {}; assert decide(dict(base, disk_dropped=0), st, a) is None
    v = decide(dict(base, disk_dropped=3, max_gap_s=40.0), st, a); assert v and "cost bbgld 3 log line" in v, v
    st = {"dropped": 7}; assert decide(dict(base, disk_dropped=0), st, a) is None and st["dropped"] == 0
    st = {"dropped": 2}; assert decide(dict(base, disk_dropped=2), st, a) is None
    # (7) MODE GATE, FIRED: NewHat in HOLDOVER for minutes with live age 200 s (TP1 strays, contobs revoked) -> NO stop;
    # the TRANSITION minute (prev LOCKED, now HOLDOVER) still applies the rules; unknown mode keeps them; drops are never gated.
    st = {}; v = [decide(dict(base, live_age_s=200.0, state_age_s=0.3, mode="HOLDOVER", rows=0, tail_gap_s=200.0), st, a) for _ in range(5)]
    assert v == [None] * 5 and st["skipped"] == 5, v
    st = {"prev_mode": "LOCKED"}; v = decide(dict(base, live_age_s=95.0, state_age_s=0.3, mode="HOLDOVER"), st, a)
    assert v and "live EXTINT age 95.3" in v, v                                   # contobs was running: the rule applies
    assert "live EXTINT age 95.3" in decide(dict(base, live_age_s=95.0, state_age_s=0.3, mode=None), {}, a)   # unknown: applies
    st = {"dropped": 0}; v = decide(dict(base, disk_dropped=4, mode="HOLDOVER"), st, a); assert v and "cost bbgld 4" in v, v
    st = {}; v = [decide(dict(base, live_age_s=40.0, state_age_s=0.3, mode="LOCKED"), st, a) for _ in range(2)]
    assert v[0] is None and "on 2" in v[1], v                                      # LOCKED: unchanged behavior
    # (8) Caleb, FIRED: the RECOVERY minute -- prev HOLDOVER, now LOCKED, the first new row leaves a 200 s interior gap, live 0.5 s
    # -> NO stop; the control: prev LOCKED, now LOCKED, a 40 s interior gap -> STOP (the gap rule still fires in steady state)
    st = {"prev_mode": "HOLDOVER"}; v = decide(dict(base, max_gap_s=200.0, live_age_s=0.5, state_age_s=0.2, mode="LOCKED"), st, a)
    assert v is None and st["gap_skipped"] == 1, v
    st = {"prev_mode": "LOCKED"}; v = decide(dict(base, max_gap_s=40.0, live_age_s=0.5, state_age_s=0.2, mode="LOCKED"), st, a)
    assert v and "EXTINT gap 40.0" in v, v
    # (9) DiskWriter bound + writeback log-only, FIRED: queue 10,000 (50 %) stops; 9,999 does not; slowest RISING 105 -> 121 s
    # stops, a steady 121 s (the same high-water) does not; with --writeback-rule log, 6 minutes of 20 MB Writeback do not stop
    assert "DiskWriter queue 10000" in decide(dict(base, disk_queue=10000), {}, a)
    assert decide(dict(base, disk_queue=9999), {}, a) is None
    r = dict(base, disk_slowest_s=121.0); st = {"slowest": 105.0}; assert decide(r, st, a) is None and "rose to 121.0" in r["alarm"], r
    r = dict(base, disk_slowest_s=121.0); st = {"slowest": 121.0}; assert decide(r, st, a) is None and "alarm" not in r
    alog = argparse.Namespace(**{**vars(a), "writeback_rule": "log"}); st = {}
    assert [decide(dict(base, Writeback_kB=20000), st, alog) for _ in range(6)] == [None] * 6 and st["wb_run"] == 6
    # (10) HUNG-TASK ONSET, FIRED: NewHat 10-29 -- onset 18 s before the segment began -> alarm, no stop; onset 60 s AFTER the
    # segment began -> stop; unknown onset -> stop (unchanged); onset parsing from a constructed dmesg line
    r = dict(base, hung_new=1, hung_onset_t=1000.0, segment_t=1018.0); assert decide(r, {}, a) is None and "BEFORE" in r["alarm"], r
    assert "hung-task" in decide(dict(base, hung_new=1, hung_onset_t=1078.0, segment_t=1018.0), {}, a)
    assert "hung-task" in decide(dict(base, hung_new=1, hung_onset_t=None, segment_t=1018.0), {}, a)
    import tempfile as _tf
    d2 = _tf.mkdtemp(); open(os.path.join(d2, "standing.jsonl"), "w").write("\n".join(json.dumps(x) for x in [
        {"ev": "segment_start", "out": "/s/A", "t": 900.0}, {"ev": "segment_end", "out": "/s/A", "refused": True},
        {"ev": "segment_start", "out": "/s/B", "t": 1018.0}, {"ev": "segment_start", "out": "/s/C", "t": 1200.0},
        {"ev": "segment_end", "out": "/s/C", "refused": True}]) + "\n")
    assert segment_span(d2) == (1018.0, None), segment_span(d2)     # the last NON-refused start, not a later refused retry
    # (11) Caleb + Hardy, FIRED: segment ENDED at T=1500; onset T + 300 (no contobs, no writeback tail) -> alarm, no stop;
    # onset T + 20 (contobs's dirty pages still flushing) -> STOP; onset inside the segment -> STOP
    r = dict(base, hung_new=1, hung_onset_t=1800.0, segment_t=1018.0, segment_end_t=1500.0)
    assert decide(r, {}, a) is None and "AFTER the segment ended" in r["alarm"], r
    assert "hung-task" in decide(dict(base, hung_new=1, hung_onset_t=1520.0, segment_t=1018.0, segment_end_t=1500.0), {}, a)
    assert "hung-task" in decide(dict(base, hung_new=1, hung_onset_t=1400.0, segment_t=1018.0, segment_end_t=1500.0), {}, a)
    open(os.path.join(d2, "standing.jsonl"), "a").write(json.dumps({"ev": "segment_end", "out": "/s/B", "t": 1500.0, "refused": False}) + "\n")
    assert segment_span(d2) == (1018.0, 1500.0), segment_span(d2)
    on = hung_onsets(["[  100.000] INFO: task kworker/2:0 blocked for more than 120 seconds."])[0]
    assert on is None or abs(on - (time.time() - (float(open("/proc/uptime").read().split()[0]) - 100.0) - float(open("/proc/sys/kernel/hung_task_timeout_secs").read()))) < 2
    # --hung-rule log: an attributable hung task (onset inside the segment) ALARMS and does not stop; the default still stops
    alh = argparse.Namespace(**{**vars(a), "hung_rule": "log"})
    r = dict(base, hung_new=1, hung_onset_t=1078.0, segment_t=1018.0)
    assert decide(r, {}, alh) is None and "no stop" in r["alarm"], r
    assert "hung-task" in decide(dict(base, hung_new=1, hung_onset_t=1078.0, segment_t=1018.0), {}, a)
    assert "gap" in (decide(dict(base, max_gap_s=40.0), {}, alh) or ""), "the gap stop must survive --hung-rule log"
    print("selftest OK -- hung task: a stall that began BEFORE the contobs segment is an alarm, not a stop; one that began during "
          "it still stops; unknown onset still stops; dmesg [s] -> wall-clock onset mapping checked")
    print("selftest OK -- DiskWriter: queue at 50 % of 20000 stops; slowest write rising past 120 s raises an ALARM, not a stop "
          "(a steady high-water does not); writeback is log-only by default (6 min at 20 MB: no stop)")
    print("selftest OK -- recovery minute: a 200 s interior gap right after HOLDOVER (now LOCKED, live 0.5 s) does not stop; "
          "a 40 s gap in steady LOCKED still does")
    print("selftest OK -- mode gate: 5 HOLDOVER minutes at a 200 s EXTINT age (contobs revoked) never stop; the LOCKED->HOLDOVER "
          "transition minute still stops at 95 s; unknown mode keeps the rules; DiskWriter drops stop in any mode")
    print("selftest OK -- frozen tick: a 0.8 s live age on a 200 s-old snapshot stops ('bbgld tick frozen'); a DiskWriter "
          "drop RISE stops and names the lost lines, a decrease (bbgld restart) or a steady count does not")
    print("selftest OK -- live age: a 90 s csv lag under a 0.8 s live age never stops (the 10-28 false STOP), nor does an "
          "empty csv minute; a live 95 s stops at once and a live 40 s on its 2nd minute; with bbgld unreachable the csv rule applies")
    print("selftest OK -- bbgld restart: a newer extint file gives a bbgld_restart event and a 1 s max gap; the same minute "
          f"without the switch reads a {tg0:.0f} s open tail, which stops on its SECOND consecutive minute or at >= 90 s once, "
          "while a 9.5 s flush lag never accumulates; an EMPTY extint file stops on its 2nd empty minute (it used to pass forever)")
    print("selftest OK -- gap >= 30 s stops; Writeback > 10 MB stops only after 5 CONSECUTIVE minutes (a break resets it); a new hung-task line stops; a quiet minute does not")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=os.path.expanduser("~/contobs/standing")); ap.add_argument("--log", default=None)   # None -> <base>/guard.jsonl (Caleb, 10-29: /dev/shm is deleted by logind when Linger=no)
    ap.add_argument("--gap-stop-s", type=float, default=30.0); ap.add_argument("--wb-stop-kb", type=int, default=10240)
    ap.add_argument("--wb-minutes", type=int, default=5); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--empty-minutes", type=int, default=2)
    ap.add_argument("--bbgld-port", type=int, default=8787)              # bbgld's web UI, for the live EXTINT age
    ap.add_argument("--writeback-rule", choices=("log", "stop"), default="log")
    ap.add_argument("--hung-rule", choices=("log", "stop"), default="stop")    # log: a hung task is an alarm only (MadHat, Bob 10-29)
    ap.add_argument("--queue-stop-frac", type=float, default=0.5); ap.add_argument("--slowest-stop-s", type=float, default=120.0)
    a = ap.parse_args()
    if a.log is None: a.log = os.path.join(a.base, "guard.jsonl")      # ON DISK: ~0.4 MB/day; the evidence for every verdict persists
    _selftest() if a.selftest else main(a)
