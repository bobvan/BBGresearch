#!/usr/bin/env python3
"""Incremental, I/O-only wrapper around the FROZEN airband v5a analysis (tools/airbandcarriers5.py 12b7c2cf; v4 fe4bd0ea).

v5a scores a night only from per-capture measure() rows: run() fetches each raw capture, computes spectrum() and
measure() per channel, then judge() works on the rows alone. This wrapper makes exactly those calls, one capture at a time
as captures appear in the capture host's RAM run directory, saves the rows, keeps 1 raw capture in KEEP_EVERY on gt as the
sample, deletes the measured raw from the host's RAM (with --delete), and at the end calls the same judge(). The result is
identical to v5a over the full raw. That is checked by --selftest-equivalence on a completed local run directory.

usage:
  airband_incremental.py follow HOST RUNDIR STATE_DIR --until ISO [--delete]    (loop every 60 s until the deadline)
  airband_incremental.py finish STATE_DIR RUNDIR_LABEL                            (judge from the saved rows)
  airband_incremental.py selftest-equivalence LOCAL_RUNDIR                       (rows and verdicts must equal v5a run())"""
import json, os, sys, time, subprocess, hashlib
import numpy as np
TOOLS = "/home/bob/git/BBGresearch-survey/tools"
assert hashlib.sha256(open(os.path.join(TOOLS, "airbandcarriers5.py"), "rb").read()).hexdigest().startswith("12b7c2cf")
sys.path.insert(0, TOOLS)
import airbandcarriers5 as v5
import airbandcarriers4 as a4
from airbandcarriers import CTRL_HZ, CTRL_DB, CTRL_FRAC, from_u8
from airbandcarriers2 import spectrum

KEEP_EVERY = 25


RUNDIR_RE = __import__("re").compile(r"^/dev/shm/cv_airband/[A-Za-z0-9_-]+$")
RAW_RE = __import__("re").compile(r"^raw/c[0-9]{4}_t[0-9]{2}\.u8$")


def save(st, p):
    with open(p + ".tmp", "w") as fh:
        json.dump(st, fh, default=float); fh.flush(); os.fsync(fh.fileno())
    os.replace(p + ".tmp", p)


def safe_delete(host, d, rel):
    """Delete exactly one measured capture: the literal path, inside the run's own /dev/shm directory, both checked against
    the expected patterns first. Never a glob, never an empty or variable-only path, never outside the run dir."""
    if not RUNDIR_RE.match(d) or not RAW_RE.match(rel):
        raise SystemExit(f"refusing delete: dir {d!r} or file {rel!r} does not match the expected pattern")
    path = f"{d}/{rel}"
    subprocess.run(["ssh", "-n", host, "rm", "-f", "--", path], check=False)


def scan(host, d):
    txt = (subprocess.run(["ssh", "-n", host, f"cat {d}/scan.jsonl"], capture_output=True, text=True, check=True).stdout
           if host else open(os.path.join(d, "scan.jsonl")).read())
    return [json.loads(l) for l in txt.splitlines() if l.strip()]


def measure_capture(r, t0, x):
    """v5a run()'s loop body for one capture, verbatim in effect; returns ('ctrl', line_db) or ('rows', [(k, m), ...])."""
    arm = "A" if r["cyc"] % 2 == 0 else "B"; blk = int((r["t"] - t0) // a4.BLOCK_S)
    f, X = spectrum(x, r["rate_hz"]); fc = r["fc_hz"]
    if abs(CTRL_HZ - fc) < 1.0e6:
        m = a4.measure(f, X, fc, CTRL_HZ, win=5000.0); return "ctrl", (m["line_db"] if m else -99.0)
    out = []
    for k, nom in v5.CHANNELS.items():
        if abs(nom - fc) > 0.9e6: continue
        m = a4.measure(f, X, fc, nom)
        if m: m.update(cyc=r["cyc"], arm=arm, block=blk, fc_hz=fc); out.append((k, m))
    return "rows", out


def judge(per, ctrl):
    res = {k: a4.judge(rows, {"A": [1.0], "B": [1.0]}, {"A": [1.0], "B": [1.0]}) for k, rows in per.items()}
    cf = float(np.mean(np.array(ctrl) >= CTRL_DB)) if ctrl else 0.0
    return {"control": {"n": len(ctrl), "frac_alive": round(cf, 3), "median_db": round(float(np.median(ctrl)), 1) if ctrl else None,
                        "VOID": cf < CTRL_FRAC}, "channels": res}


def follow(host, d, sd, until, delete):
    os.makedirs(os.path.join(sd, "sample"), exist_ok=True)
    st_p = os.path.join(sd, "state.json")
    st = json.load(open(st_p)) if os.path.exists(st_p) else {"done": [], "ctrl": [], "rows": {k: [] for k in v5.CHANNELS}, "t0": None}
    done = set(st["done"]); end = time.mktime(time.strptime(until, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    while True:
        try: recs = scan(host, d)
        except subprocess.CalledProcessError: time.sleep(60); continue
        meta = next((r for r in recs if r.get("kind") == "meta"), None)
        caps = [r for r in recs if r.get("kind") == "cap" and r.get("raw")]
        if meta: st["t0"] = meta["t"]
        last = max((r["cyc"] for r in caps), default=-1)
        for i, r in enumerate(caps):
            if r["raw"] in done or r["cyc"] >= last: continue          # only completed cycles (no half-written file)
            raw = a4.fetch(host, os.path.join(d, r["raw"]))
            kind, val = measure_capture(r, st["t0"], from_u8(raw))
            if kind == "ctrl": st["ctrl"].append(val)
            else:
                for k, m in val: st["rows"][k].append(m)
            if len(done) % KEEP_EVERY == 0:                            # 1) the sample is on gt BEFORE any delete
                sp = os.path.join(sd, "sample", os.path.basename(r["raw"]))
                raw.tofile(sp); os.fsync(os.open(sp, os.O_RDONLY))
            done.add(r["raw"]); st["done"] = sorted(done)
            save(st, st_p)                                             # 2) the row is written and flushed BEFORE any delete
            if delete and host: safe_delete(host, d, r["raw"])         # 3) only then the host copy
        save(st, st_p)
        if time.time() > end and all(r["raw"] in done for r in caps if r["cyc"] < last): break
        time.sleep(60)


def finish(sd, label):
    st = json.load(open(os.path.join(sd, "state.json")))
    out = {"run": label, "raw_captures": len(st["done"]), **judge(st["rows"], st["ctrl"])}
    print(json.dumps(out, indent=1, default=float)); return out


def selftest_equivalence(d):
    recs = scan(None, d); meta = next(r for r in recs if r.get("kind") == "meta")
    caps = [r for r in recs if r.get("kind") == "cap" and r.get("raw")]
    per = {k: [] for k in v5.CHANNELS}; ctrl = []
    for r in caps:
        kind, val = measure_capture(r, meta["t"], from_u8(a4.fetch(None, os.path.join(d, r["raw"]))))
        if kind == "ctrl": ctrl.append(val)
        else:
            for k, m in val: per[k].append(m)
    mine = judge(per, ctrl)
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): v5.run(d)
    ref = json.loads(buf.getvalue())
    same = json.dumps(mine["channels"], sort_keys=True, default=float) == json.dumps(ref["channels"], sort_keys=True, default=float) \
        and mine["control"] == ref["control"]
    print("EQUIVALENT to frozen v5a run():", same)
    if not same:
        for k in ref["channels"]:
            print(k, ref["channels"][k].get("verdict"), mine["channels"][k].get("verdict"))
    return same


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "selftest-equivalence": sys.exit(0 if selftest_equivalence(a[1]) else 1)
    if a[0] == "follow": follow(a[1], a[2], a[3], a[a.index("--until") + 1], "--delete" in a)
    if a[0] == "finish": finish(a[1], a[2])
