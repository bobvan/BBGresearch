#!/usr/bin/env python3
"""Peek at a nightscan run directory: errors, per-cycle busy time, and one line per tune for a chosen
cycle (default: the latest complete one). Reads scan.jsonl only. Usage: nightpeek.py DIR [cycle]"""
import json, sys

def main():
    d = sys.argv[1]; want = int(sys.argv[2]) if len(sys.argv) > 2 else None
    rows = [json.loads(l) for l in open(d.rstrip("/") + "/scan.jsonl")]
    meta = [r for r in rows if r["kind"] == "meta"][-1]
    caps = [r for r in rows if r["kind"] == "cap" and r["t"] >= meta["t"]]
    ends = [r for r in rows if r["kind"] == "end" and r["t"] >= meta["t"]]
    ntune = len(meta["plan"])
    cycles = sorted({r["cyc"] for r in caps})
    complete = [c for c in cycles if sum(r["cyc"] == c for r in caps) == ntune]
    cyc = want if want is not None else (complete[-1] if complete else cycles[-1])
    errs = [r for r in caps if "err" in r]
    print(f"== {meta['serial']} on {meta.get('host')} | {meta['antenna_claim']} | {ntune} tunes | cycles seen {len(cycles)}, complete {len(complete)} | "
          f"errs {len(errs)} | raw {sum('raw' in r for r in caps)} | roundtrip asserted {sum(bool(r.get('roundtrip_asserted')) for r in caps)}")
    print(f"   pins_before {meta['pins_before']} clock_name {meta.get('phc_clock_name')}" + (f" | END {ends[-1]['why']} pins_after {ends[-1]['pins_after']}" if ends else ""))
    for e in errs[:8]: print(f"   ERR cyc {e['cyc']} {e['label']}: {e['err'][:90]}")
    for c in cycles:
        t = [r["t"] for r in caps if r["cyc"] == c]
        print(f"   cycle {c}: {len(t)}/{ntune} tunes, busy {max(t)-min(t):.0f} s, start {__import__('time').strftime('%H:%M:%SZ', __import__('time').gmtime(min(t)))}")
    print(f"-- cycle {cyc}:")
    for r in caps:
        if r["cyc"] != cyc or "rms" not in r: continue
        pil = r.get("pilot"); top = r["peaks"][:1]
        line = (f"   {r['label']:20s} g {str(r['gain_db']):5s} rms {r['rms']:.3f} pk {r['adc_peak']:.2f} clip {r['clip_frac']:.0e} "
                f"med {r['median_dbp']:6.1f} occ6 {r['occupied_frac_6db']:.2f}")
        if pil: line += f" PILOT {pil['over_median_db']:5.1f} dB  chan {r.get('channel_mean_over_median_db')}"
        elif top: line += f" top {top[0][0]/1e6:.4f} MHz +{top[0][1]}"
        if len(r.get("gain_attempts", [])) > 1: line += f"  [gain stepped {r['gain_attempts'][0][0]}->{r['gain_db']}]"
        if "raw" in r: line += " RAW"
        print(line)

if __name__ == "__main__":
    main()
