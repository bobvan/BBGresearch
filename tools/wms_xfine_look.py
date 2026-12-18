# Usage: python3 tools/wms_xfine_look.py <ignored> <capture.cs16> <sidecar.json>   (first argument kept for the archive copies' call shape)
"""The new X fine time on a real capture.  BLIND: verdicts, ns differences, sample counts, dB only."""
import os, sys, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'bbg')); import wms
mm, side = wms.load_capture(sys.argv[2], sys.argv[3]); fs = side["rate_hz"]; rec = wms.solve(mm, side)
print("verdict", rec["verdict"], rec["why"]); print("version", rec["wms_version"])
for p in rec["tests"]["4_closure"]["pairs"]:
    print("test4 pair", p["q"], f"gap {p['gap_s']:.1f} s: trapezoid {p['closure_ns']:+.1f} left {p['left_ns']:+.1f} right {p['right_ns']:+.1f} ns, rate change {p['rate_change_ppb']:+.1f} ppb, tol {p['tol_ns']:.0f}, x_on_bridge {p['x_on_bridge']}, pass {p['pass']}")
for x in rec["x"]:
    ft = x.get("fine_time") or {}; pr = x.get("proof") or {}
    print(f"X {x['i']} {x['fc_hz'] / 1e6:.3f} MHz gains {x.get('gains')}: proof present {pr.get('present')} 64k {pr.get('db', {}).get(64000, -99):.1f} dB rivals {sorted((round(v, 1) for g, v in pr.get('db', {}).items() if g not in (64000, 32000)), reverse=True)[:3]}")
    for f in sorted(x.get("families", []), key=lambda f: -f["coh"]): print("   family", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in f.items()})
    print("   family_pick", x.get("family_pick"))
    print(f"   fine_time source {ft.get('source')} why {ft.get('why')} deg {ft.get('deg')} n {ft.get('n')} rms {ft.get('rms_ns', 0):.1f} ns D_median {ft.get('D_median_ns', 0):+.1f} pp {ft.get('pp_ns', 0):.1f} ns; band_delay {x.get('band_delay')}; measured {x.get('band_delay_measured', {}).get('comb_minus_bridge_ns')}")
    seg = next(g for g in side["segments"] if g["i"] == x["i"]); a, b = seg["start"], seg["end"]
    pts = [int(a + f * (b - a)) for f in np.linspace(0.02, 0.98, 13)]
    diff = [((wms.t_of_count(rec, n)[0] - wms.t_of(rec, n)[0]) + (wms.t_of_count(rec, n)[1] - wms.t_of(rec, n)[1])) * 1e9 for n in pts]
    print("   old straight count MINUS new fine time across the excursion (ns, 13 points):", [round(d, 1) for d in diff], "source", wms.fine_time_source(rec, pts[6]))
    # the bridge alone minus the new (the comb's correction to the bridge): the fitted D
    if ft.get("source") == "comb_at_X":
        print("   fitted comb-minus-bridge at those points (ns):", [round(wms.eval_D(ft, n / fs) * 1e9, 1) for n in pts])
json.dump({"x": rec["x"], "tests": rec["tests"], "verdict": rec["verdict"], "why": rec["why"]}, open(sys.argv[2] + ".xfine.json", "w"), default=float)
