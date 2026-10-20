#!/usr/bin/env python3
"""contobs_guard -- a once-a-minute watcher beside a standing contobs run on a PRODUCTION clock's host (the lead, 2026-10-18;
Hardy's flag: contobs writes ~1 GB/day to the same SD card whose writeback stalls were MadHat's EXTINT gaps).

Every minute it appends one row to its log (default /dev/shm, so the watcher adds no SD writes):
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

  contobs_guard.py --base ~/contobs/standing [--log /dev/shm/contobs_guard.jsonl]
  contobs_guard.py --selftest
"""
import argparse, glob, json, os, subprocess, sys, time


def meminfo():
    out = {}
    for l in open("/proc/meminfo"):
        k, v = l.split(":", 1)
        if k in ("Dirty", "Writeback"): out[k] = int(v.split()[0])
    return out


def extint_tail(path, since):
    """Row times after `since` from the tail of bbgld's EXTINT csv."""
    t = []
    with open(path, "rb") as f:
        f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 400_000))
        if n > 400_000: f.readline()                                      # a partial line only if we seeked into the file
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


def decide(row, state, a):
    """The stop rule, pure, so the selftest can fire each branch.  Returns a reason or None."""
    if row["max_gap_s"] is not None and row["max_gap_s"] >= a.gap_stop_s: return f"EXTINT gap {row['max_gap_s']:.1f} s >= {a.gap_stop_s}"
    tg = row.get("tail_gap_s")
    state["tail_run"] = state.get("tail_run", 0) + 1 if (tg is not None and tg >= a.gap_stop_s) else 0
    if tg is not None and tg >= 3 * a.gap_stop_s: return f"EXTINT open tail {tg:.1f} s >= {3 * a.gap_stop_s:.0f}"
    if state["tail_run"] >= 2: return f"EXTINT open tail >= {a.gap_stop_s} s on {state['tail_run']} consecutive minutes"
    state["empty_run"] = state.get("empty_run", 0) + 1 if row.get("rows") == 0 else 0
    if state["empty_run"] >= a.empty_minutes: return f"no EXTINT rows for {state['empty_run']} consecutive minutes (dead EXTINT)"
    state["wb_run"] = state.get("wb_run", 0) + 1 if row["Writeback_kB"] > a.wb_stop_kb else 0
    if state["wb_run"] >= a.wb_minutes: return f"Writeback > {a.wb_stop_kb} kB for {state['wb_run']} min"
    if row.get("hung_new"): return f"{row['hung_new']} new hung-task line(s) in dmesg"
    return None


def main(a):
    ext = newest_extint()
    h0 = hung_lines(); n_hung0 = len(h0) if h0 is not None else None
    last = time.time(); state = {}
    log = open(a.log, "a")
    log.write(json.dumps({"ev": "guard_start", "t": round(last, 1), "extint": ext, "rule": {"gap_stop_s": a.gap_stop_s, "wb_stop_kb": a.wb_stop_kb,
              "wb_minutes": a.wb_minutes, "hung": "any new",
              "tail": f">= {a.gap_stop_s} s x2 or >= {3 * a.gap_stop_s} s", "empty_minutes": a.empty_minutes}, "hung_at_start": n_hung0}) + "\n"); log.flush()
    while not os.path.exists(os.path.join(a.base, "STOP")):
        time.sleep(60)
        now = time.time()
        ext, last, mg, tg, gaps, nrows, ev = score_minute(ext, last, now, newest_extint())
        if ev: log.write(json.dumps({**ev, "t": round(now, 1)}) + "\n"); log.flush()
        h = hung_lines(); hn = (len(h) - n_hung0) if (h is not None and n_hung0 is not None) else None
        row = {"t": round(now, 1), **{k + "_kB": v for k, v in meminfo().items()}, "max_gap_s": round(mg, 2) if mg is not None else None,
               "tail_gap_s": round(tg, 2) if tg is not None else None,
               "gaps_gt2p5": sum(1 for g in gaps if g > 2.5), "rows": nrows, "hung_new": hn}
        why = decide(row, state, a)
        if why: row["STOP"] = why
        log.write(json.dumps(row) + "\n"); log.flush()
        if why:
            open(os.path.join(a.base, "STOP"), "w").write(f"contobs_guard {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}: {why}\n")
            break
        last = now


def _selftest():
    a = argparse.Namespace(gap_stop_s=30.0, wb_stop_kb=10240, wb_minutes=5, empty_minutes=2)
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
    print("selftest OK -- bbgld restart: a newer extint file gives a bbgld_restart event and a 1 s max gap; the same minute "
          f"without the switch reads a {tg0:.0f} s open tail, which stops on its SECOND consecutive minute or at >= 90 s once, "
          "while a 9.5 s flush lag never accumulates; an EMPTY extint file stops on its 2nd empty minute (it used to pass forever)")
    print("selftest OK -- gap >= 30 s stops; Writeback > 10 MB stops only after 5 CONSECUTIVE minutes (a break resets it); a new hung-task line stops; a quiet minute does not")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=os.path.expanduser("~/contobs/standing")); ap.add_argument("--log", default="/dev/shm/contobs_guard.jsonl")
    ap.add_argument("--gap-stop-s", type=float, default=30.0); ap.add_argument("--wb-stop-kb", type=int, default=10240)
    ap.add_argument("--wb-minutes", type=int, default=5); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--empty-minutes", type=int, default=2)
    a = ap.parse_args()
    _selftest() if a.selftest else main(a)
