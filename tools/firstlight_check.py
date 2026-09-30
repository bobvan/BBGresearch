#!/usr/bin/env python3
"""PASS/FAIL readout of a first-light nightscan run (one dongle dir). Reads scan.jsonl only.
Criteria (host-commissioning.md section 8): the run ENDED by its cycle count; 0 errors; opens == 2 per cycle
(one per direct branch: 'open-once' is working); pins unchanged start->end and both PEROUT (2 0 / 2 1);
every direct-sampling row ALIVE (a dead ADC branch returns the same median to 1e-6 dB every cycle -- the
NESDR1 direct=1 trap); >= MIN_PILOTS ATSC pilots >= MIN_DB over the band median at the recorded RBW in the last
cycle ('the chain hears TV' -- a site-dependent number, so the threshold is deliberately low); SoC temperature
recorded. Exit 1 on any FAIL. Usage: firstlight_check.py DIR [--min-pilots 8] [--min-db 6] | --selftest"""
import json, sys, os, argparse

def check(rows, min_pilots=8, min_db=6.0):
    meta = [r for r in rows if r["kind"] == "meta"][-1]
    caps = [r for r in rows if r["kind"] == "cap" and r["t"] >= meta["t"]]
    ends = [r for r in rows if r["kind"] == "end" and r["t"] >= meta["t"]]
    cycles = [r for r in rows if r["kind"] == "cycle" and r["t"] >= meta["t"]]
    out = []
    def v(ok, name, detail): out.append((bool(ok), name, detail))
    end = ends[-1] if ends else None
    v(end and end.get("why") == "cycles", "ended by cycle count", f"end={end.get('why') if end else 'NO END RECORD'}")
    ncyc = end["cycles"] if end else 0
    errs = [c for c in caps if "err" in c]
    v(not errs, "0 errors", f"{len(errs)} errors" + (f"; first: {errs[0]['err'][:60]}" if errs else ""))
    opens = max([c.get("opens_this_branch") or 0 for c in caps] + [0]); reopens = max([c.get("reopens_this_branch") or 0 for c in caps] + [0])
    # opens_this_branch is per branch; the two branches each open once per cycle
    v(ncyc and opens <= ncyc + 1 and reopens == 0, "open-once working", f"max opens per branch {opens} for {ncyc} cycles, reopens {reopens}")
    pb, pa = meta.get("pins_before"), (end or {}).get("pins_after")
    # read_pins() returns {"SDP0": "func chan", ...} (a dict keyed by pin name); an earlier version of this line
    # indexed it as a list and raised KeyError on run6's real record -- the synthetic selftest alone had passed it
    ok_pins = isinstance(pb, dict) and pb == pa and str(pb.get("SDP0", "")).startswith("2 ") and str(pb.get("SDP1", "")).startswith("2 ")
    v(ok_pins, "pins armed and unchanged", f"before {pb} after {pa}")
    # direct rows alive: identical medians across cycles = dead constant
    for lab in sorted({c["label"] for c in caps if c.get("direct", 0) != 0}):
        meds = [c["median_dbp"] for c in caps if c["label"] == lab and "median_dbp" in c]
        dead = len(meds) >= 2 and max(meds) - min(meds) < 1e-6
        v(meds and not dead, f"direct row alive: {lab}", f"medians {['%.3f' % m for m in meds[:4]]}")
    last = ncyc - 1 if ncyc else max([c["cyc"] for c in caps] + [0])
    pil = [(c["label"], c["pilot"]["over_median_db"]) for c in caps if c["cyc"] == last and c.get("pilot")]
    good = [p for p in pil if p[1] >= min_db]; rbw = next((c.get("rbw_hz") for c in caps if c.get("rbw_hz")), None)
    v(len(good) >= min_pilots, f"ATSC pilots >= {min_db} dB over median (RBW {rbw} Hz)", f"{len(good)} of {len(pil)} in cycle {last}: " + ", ".join(f"{l.replace('ATSC ','')} {d:.0f}" for l, d in good[:12]))
    socs = [c.get("soc_temp_c") for c in cycles if c.get("soc_temp_c") is not None]
    v(socs, "SoC temperature recorded", f"{len(socs)} cycles, {min(socs) if socs else '-'}..{max(socs) if socs else '-'} C")
    return out

def main():
    if "--selftest" in sys.argv: selftest(); return
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--min-pilots", type=int, default=8); ap.add_argument("--min-db", type=float, default=6.0)
    a = ap.parse_args(); rows = [json.loads(l) for l in open(os.path.join(a.dir, "scan.jsonl"))]
    res = check(rows, a.min_pilots, a.min_db); bad = 0
    for ok, name, det in res:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {det}"); bad += not ok
    print(f"{'FIRST LIGHT PASS' if not bad else f'FIRST LIGHT FAIL ({bad})'}: {a.dir}"); sys.exit(1 if bad else 0)

def synth(ncyc=3, dead_hf=False, err=False, npil=12, pins_after=None, reopen=0):
    t = 1000.0; rows = [{"kind": "meta", "t": t, "pins_before": {"SDP0": "2 0", "SDP1": "2 1", "SDP2": "0 0", "SDP3": "0 0"}, "plan": []}]
    for cyc in range(ncyc):
        for i in range(2):
            rows.append({"kind": "cap", "cyc": cyc, "i": i, "label": f"HF {5*(i+1)} MHz", "t": t + 1, "direct": 2, "median_dbp": -30.0 if dead_hf else -30.0 - 0.1 * cyc - i, "opens_this_branch": cyc + 1, "reopens_this_branch": reopen, "rbw_hz": 1000.0})
        for ch in range(14, 14 + 20):
            r = {"kind": "cap", "cyc": cyc, "i": 10 + ch, "label": f"ATSC ch{ch}", "t": t + 2, "direct": 0, "median_dbp": -40.0, "opens_this_branch": cyc + 1, "reopens_this_branch": reopen, "rbw_hz": 1000.0,
                 "pilot": {"over_median_db": 12.0 if ch - 14 < npil else 2.0}}
            if err and cyc == 1 and ch == 20: r["err"] = "RuntimeError('capture returned nothing')"
            rows.append(r)
        rows.append({"kind": "cycle", "cyc": cyc, "t": t + 3, "soc_temp_c": 44.0 + cyc})
    rows.append({"kind": "end", "t": t + 4, "cycles": ncyc, "why": "cycles", "pins_after": pins_after or {"SDP0": "2 0", "SDP1": "2 1", "SDP2": "0 0", "SDP3": "0 0"}})
    return rows

def selftest():
    assert all(ok for ok, _, _ in check(synth())), check(synth())
    # each guard must FIRE on the case built for it
    for kw, name in [({"dead_hf": True}, "direct row alive"), ({"err": True}, "0 errors"), ({"npil": 5}, "ATSC pilots"),
                     ({"pins_after": {"SDP0": "0 0", "SDP1": "2 1", "SDP2": "0 0", "SDP3": "0 0"}}, "pins armed"), ({"reopen": 1}, "open-once")]:
        bad = [n for ok, n, _ in check(synth(**kw)) if not ok]
        assert bad and any(name in b for b in bad), (kw, bad)
    print("selftest OK: clean run passes; dead HF row, an error, 5 pilots, SDP0 dropped, and a reopen each FAIL by name")

if __name__ == "__main__":
    main()
