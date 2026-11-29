#!/usr/bin/env python3
"""Compare redsea's clock-time groups with ours (registration d9d34f33). usage: compare.py <tag> <our json> <station key>"""
import sys, json
def load(tag, ours, key):
    meta = json.load(open(f"out/mpx_{tag}.s16.json")); line = meta["line"]; Tg = 104 * 16 / meta["pilot_hz"]
    red = []
    for l in open(f"out/mpx_{tag}.jsonl"):
        try: g = json.loads(l)
        except Exception: continue
        if g.get("group") != "4A": continue
        t_end = line["t0"] + (g["time_from_start"] + Tg) * 10 * meta["fs_mpx"] / line["rate"]      # MPX sample k = input sample 10k
        red.append(dict(t_end=t_end, clock=g.get("clock_time"), raw=g.get("raw_data"), tfs=g["time_from_start"]))
    our = json.load(open(ours))["stations"][key]["ct"]
    return red, our, meta
if __name__ == "__main__":
    tag, ours, key = sys.argv[1:4]; red, our, meta = load(tag, ours, key)
    print(f"== {tag}: redsea {len(red)} clock-time groups, ours {len(our)}")
    for r in red:
        m = [o for o in our if abs(o["t_group_end_unix"] - r["t_end"]) < 0.5]
        o = m[0] if m else None
        print(f"   redsea end {r['t_end']:.4f} says {r['clock']}  raw {r['raw']} | ours " + (f"end {o['t_group_end_unix']:.4f} {o['hour']:02d}:{o['minute']:02d} off {o['local_offset_h']:+.1f} mjd {o['mjd']}  delta {1e3*(r['t_end']-o['t_group_end_unix']):+.3f} ms" if o else "— (not found by ours)"))
    for o in our:
        if not any(abs(o["t_group_end_unix"] - r["t_end"]) < 0.5 for r in red): print(f"   ours only: end {o['t_group_end_unix']:.4f} {o['hour']:02d}:{o['minute']:02d}")
