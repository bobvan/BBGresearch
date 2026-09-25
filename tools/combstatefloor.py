#!/usr/bin/env python3
"""Does the 6.18 dB even-harmonic step survive FLOOR SUBTRACTION, or was it the floor?

The step was measured in 25 ms windows, where the even lines at 2-4 MHz stand only ~7-15 dB above
the noise.  A windowed MAXIMUM that close to the floor is biased upward, so anything that modulates
the FLOOR modulates the reported line too.  And a driver's output noise can differ between its two
on-states as surely as its on-resistance can, so a 1 Hz 50% modulation of the NOISE is a live rival
to a 1 Hz 50% modulation of the DUTY -- with the same period, phase and duty cycle, which is why
the period and duty evidence cannot separate them.

First symptom: subtracting the floor power cut the 2-4 MHz modulation from 6.20 dB to 1.51 dB and
pushed 144 of 152 even harmonics in one state below a 15 dB margin.

Two changes make the test decisive:
  1. FLOOR-SUBTRACT every line's POWER, and report each line's margin, so a line that cannot be
     measured is reported as an UPPER BOUND rather than as a value.
  2. 400 ms windows instead of 25 ms, one inside each 500 ms state interval.  That drops the floor
     by 10*log10(16) = 12 dB and buys the margin back, while still resolving the state -- the
     window fits inside a state interval with 50 ms to spare at each end.
The FLOOR ITSELF is reported per state, because if the floor is modulated that is a real finding
about the driver and not merely an artefact to be corrected away.
"""
import os, sys, json
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
from wwvrun import null_stamp, read_sdp_pins
from combdirect import measure_lines

import argparse
_ap = argparse.ArgumentParser(description="floor-subtracted even/odd by SDP0 logic state")
_ap.add_argument("--secs", type=float, default=4.0)
_ap.add_argument("--win", type=float, default=0.40)
_ap.add_argument("--margin", type=float, default=15.0)
_ap.add_argument("--search-hz", type=float, default=25.0)
_ap.add_argument("--pad-comb-db", type=float, default=None, help="DECLARED, SDP1 -> port A")
_ap.add_argument("--gain", type=float, default=0.0)
_ap.add_argument("--json", default=os.path.expanduser("~/state-floor.jsonl"))
_a = _ap.parse_args()
RATE, COMB = 12.5e6, 32000.0
SECS, WIN, MARGIN, GAIN = _a.secs, _a.win, _a.margin, _a.gain
SEARCH = _a.search_hz

with radio("caleb", "does the even-harmonic step survive floor subtraction", device="usrp"), \
     radio("caleb", "comb for: floor-subtracted state test", device="comb"):
    pins = read_sdp_pins()
    print("  pins:", pins, " adj:", null_stamp(COMB, SECS).get("adj_ppm"), "ppm")
    for q in ("SDP0", "SDP1"):
        if pins.get(q, "").split()[:1] != ["2"]:
            raise SystemExit(f"RULE 1: {q} is not PEROUT (pins {pins})")
    r = X310(addr="addr=192.168.10.2", rate=RATE, freq=0.0, subdev_match="LF", antenna="A",
             clock_source="external", time_source="external")
    try:
        r.u.set_rx_gain(GAIN, r.ch)
        c = r.conditions(); c["gain_db"] = float(r.u.get_rx_gain(r.ch))
        x, rep = r.capture(int(SECS * r.rate))
        if x is None:
            raise SystemExit(f"capture failed {rep.get('errors')}")
        reP = np.real(x)
        print(f"  gain {c['gain_db']}  freq 0  {SECS:g} s  peak {np.abs(x).max():.5f}  "
              f"clip {float(np.mean(np.abs(x)>0.95))*100:.4f}%  clean={rep['clean']}")
        nb = int(0.001*r.rate); m = (reP.size//nb)*nb
        blk = reP[:m].reshape(-1, nb).mean(axis=1)
        sg = (np.percentile(blk, 84.1) - np.percentile(blk, 15.9))/2.0
        thr = (3.0 + np.sqrt(2*np.log(blk.size)))*sg
        hot = np.abs(blk) > thr
        E, i = [], 0
        while i < hot.size:
            if hot[i]:
                j = i
                while j+1 < hot.size and hot[j+1]:
                    j += 1
                w = blk[i:j+1]; a = int(np.argmax(np.abs(w)))
                E.append({"t": (i+a)*1e-3, "s": int(np.sign(w[a])), "amp": float(w[a])})
                i = j+1
            else:
                i += 1
        T = reP.size/r.rate
        E = [e for e in E if 0.025 <= e["t"] <= T-0.025]
        gaps = [E[k+1]["t"]-E[k]["t"] for k in range(len(E)-1)]
        if not (len(E) >= 4 and all(abs(g-0.5) < 0.01 for g in gaps)
                and all(E[k]["s"] != E[k+1]["s"] for k in range(len(E)-1))):
            raise SystemExit(f"SDP0 edges not clean: {[round(g,4) for g in gaps]}")
        print(f"  {len(E)} clean alternating edges 500 ms apart, amplitudes "
              f"{[round(e['amp'],3) for e in E[:4]]}")

        # one WIN-long window centred in each state interval
        L = int(WIN*r.rate)
        n_lo, n_hi = int(np.ceil(0.6e6/COMB)), int(5.0e6/COMB)
        acc = {"HIGH": [], "LOW": []}
        for k in range(len(E)-1):
            st = "HIGH" if E[k]["s"] > 0 else "LOW"
            mid = 0.5*(E[k]["t"] + E[k+1]["t"])
            lo = int((mid - WIN/2)*r.rate)
            if lo < 0 or lo + L > x.size:
                continue
            rows, meta = measure_lines(x[lo:lo+L], r.rate, 0.0, COMB, n_lo, n_hi,
                                       search_hz=SEARCH)
            acc[st].append((rows, meta))
        print(f"  windows of {WIN*1e3:.0f} ms: HIGH {len(acc['HIGH'])}, LOW {len(acc['LOW'])}")

        out = {"conditions": c, "win_s": WIN, "margin_db": MARGIN,
               "search_hz": SEARCH, "pad_comb_db_declared": _a.pad_comb_db, "states": {}}
        for st in ("HIGH", "LOW"):
            if not acc[st]:
                continue
            floors = [mt["floor_dbfs"] for _, mt in acc[st]]
            per = {}
            for rows, mt in acc[st]:
                for q in rows:
                    pw = 10**(q["dbfs"]/10.0); fl = 10**((q["dbfs"]-q["db_over_floor"])/10.0)
                    per.setdefault(q["n"], []).append((pw - fl, q["db_over_floor"]))
            net = {n: (float(np.median([a for a, _ in v])),
                       float(np.median([b for _, b in v]))) for n, v in per.items()}
            odd_m = float(np.median([10*np.log10(v) for n, (v, _) in net.items()
                                     if n % 2 and v > 0]))
            ok = [(n, v, mg) for n, (v, mg) in net.items() if n % 2 == 0 and v > 0
                  and mg >= MARGIN]
            thin = sum(1 for n, (v, mg) in net.items() if n % 2 == 0 and (v <= 0 or mg < MARGIN))
            ev_m = float(np.median([10*np.log10(v) for _, v, _ in ok])) if ok else float("nan")
            print(f"\n  SDP0 {st}:  floor {np.mean(floors):+.1f} dBFS/bin "
                  f"(sd {np.std(floors):.2f}, n={len(floors)})")
            print(f"    ODD median (floor-subtracted)  {odd_m:+8.2f} dBFS")
            print(f"    EVEN median, margin >= {MARGIN:g} dB  {ev_m:+8.2f} dBFS   "
                  f"({len(ok)} usable, {thin} too thin)")
            out["states"][st] = {"floor_mean": float(np.mean(floors)),
                                 "floor_sd": float(np.std(floors)), "odd_med": odd_m,
                                 "even_med": ev_m, "n_ok": len(ok), "n_thin": thin,
                                 "net": {str(n): v for n, (v, _) in net.items()},
                                 "margins": {str(n): m for n, (_, m) in net.items()}}
        if len(out["states"]) == 2:
            h, l = out["states"]["HIGH"], out["states"]["LOW"]
            print(f"\n  FLOOR      HIGH - LOW = {h['floor_mean']-l['floor_mean']:+.2f} dB"
                  f"   <-- if this is large, the modulation is partly NOISE, not duty")
            print(f"  ODD        HIGH - LOW = {h['odd_med']-l['odd_med']:+.3f} dB")
            print(f"  EVEN       HIGH - LOW = {h['even_med']-l['even_med']:+.2f} dB"
                  f"   (floor-subtracted, margin-gated)")
            print(f"  split      HIGH {h['odd_med']-h['even_med']:+.2f} dB   "
                  f"LOW {l['odd_med']-l['even_med']:+.2f} dB")
            print(f"\n  --- same data at two margin thresholds, and delta per state ---")
            for mg_ in (15.0, 10.0):
                line = f"    margin >= {mg_:4.1f} dB: "
                sp = {}
                for st in ("HIGH", "LOW"):
                    net = {int(k): v for k, v in out["states"][st]["net"].items()}
                    mgs = out["states"][st].get("margins", {})
                    f_, rr_ = [], []
                    for n in sorted(net):
                        if n % 2 or (n-1) not in net or (n+1) not in net: continue
                        if net[n] <= 0 or net[n-1] <= 0 or net[n+1] <= 0: continue
                        if float(mgs.get(str(n), 99)) < mg_: continue
                        q = np.sqrt(net[n]) / np.sqrt(0.5*(net[n-1]+net[n+1]))
                        if 0 < q < 0.9:
                            f_.append(n*COMB); rr_.append(q)
                    if not f_:
                        line += f"{st} n/a   "; continue
                    f_ = np.array(f_); rr_ = np.array(rr_)
                    dl_ = np.arctan(rr_)/(np.pi*f_)*1e12
                    sl_ = np.polyfit(np.log10(f_), np.log10(rr_), 1)[0]
                    ev_ = float(np.median([10*np.log10(net[n]) for n in sorted(net)
                                           if n % 2 == 0 and net[n] > 0
                                           and float(mgs.get(str(n), 99)) >= mg_]))
                    sp[st] = ev_
                    line += (f"{st} n={len(f_):3d} delta {np.median(dl_):6.1f}"
                             f"+-{np.std(dl_):5.1f} ps slope {sl_:+.3f}   ")
                if len(sp) == 2:
                    line += f"EVEN step {sp['HIGH']-sp['LOW']:+.2f} dB"
                print(line)
        with open(_a.json, "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    finally:
        r.close()
