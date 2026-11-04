#!/usr/bin/env python3
"""Airband v5a: v4's rotation-invariant voice-modulation detection on the FAA-CORRECT channel list, at a fixed gain (Survey, 2026-11-04).

Written after the channel-list correction (`docs/design/airband-voice-weather-survey-plan.md` §2, 2026-11-04). Four of the earlier
campaigns' eleven frequencies were wrong, so DPA, GYY, LOT and IGQ were never tested on their own frequencies. Bob named the target
stations for this night. FROZEN and hashed before its night is read.

CHANNELS  AirNav, FAA information effective 2026-10-29: DPA 132.075 (ATIS), ARR 125.850 (ATIS), LOT 126.675 (D-ATIS / AWOS-3PT),
          ORD 135.400 (D-ATIS), plus the other correct channels inside the same tunes: GYY 134.575 (D-ATIS / AWOS-3PT), MDW 132.750,
          UGN 132.400. The 120.625 MHz carrier is not in these tunes.
CAPTURE   nightscan, fixed gain 29.7 dB, tunes 126.3 / 132.6 / 135.0 MHz + the ATSC ch22 control, 2^22 at 2.048 MS/s.
ANALYSIS  v4 unchanged (airbandcarriers4.py, sha fe4bd0ea): per-capture measure(), dominant cluster (+-50 Hz, >= 60 %), (a) >= +15 dB,
          (b) >= 50 %, (c) member sd < 50 Hz, and the rotation-invariant D^2 over 1-hour x arm cells with p <= 1e-4. With one gain,
          the two "arms" are just even and odd cycles. That keeps v4's cell structure, and v4's origin test reports VOID by its own
          gain gate, which is expected and not a result. Night void unless ch22 >= +20 dB in >= 95 % of cycles.
REGISTERED PREDICTIONS
  DPA 132.075: OBSERVED (Bob: much stronger at FoB0 than the 120.625 MHz carrier; post hoc it reads 30.6 dB but its peak
               wandered, offset sd 622 Hz over 32 captures, so the dominant-cluster gate is the risk).
  ARR, LOT, ORD, GYY, MDW, UGN: no prediction. (ARR read NOT-AM at m >= 0.3 on 10-31, and ORD read steady and undetermined.)
usage: airbandcarriers5.py RUNDIR [--host H] [--out FILE.jsonl]"""
import json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import airbandcarriers4 as a4
from airbandcarriers import CTRL_HZ, CTRL_DB, CTRL_FRAC, from_u8
from airbandcarriers2 import spectrum

CHANNELS = {"DPA": 132.075e6, "ARR": 125.850e6, "LOT": 126.675e6, "ORD": 135.400e6, "GYY": 134.575e6, "MDW": 132.750e6, "UGN": 132.400e6}


def run(d, host=None, outp=None):
    txt = (subprocess.run(["ssh", host, f"cat {d}/scan.jsonl"], capture_output=True, text=True, check=True).stdout
           if host else open(os.path.join(d, "scan.jsonl")).read())
    recs = [json.loads(l) for l in txt.splitlines()]
    meta = next(r for r in recs if r.get("kind") == "meta"); t0 = meta["t"]
    caps = [r for r in recs if r.get("kind") == "cap" and r.get("raw")]
    arm = lambda r: "A" if r["cyc"] % 2 == 0 else "B"; blk = lambda r: int((r["t"] - t0) // a4.BLOCK_S)
    per = {k: [] for k in CHANNELS}; ctrl = []; fo = open(outp, "w") if outp else None
    for r in caps:
        x = from_u8(a4.fetch(host, os.path.join(d, r["raw"]))); f, X = spectrum(x, r["rate_hz"]); fc = r["fc_hz"]
        if abs(CTRL_HZ - fc) < 1.0e6:
            m = a4.measure(f, X, fc, CTRL_HZ, win=5000.0); ctrl.append(m["line_db"] if m else -99.0); continue
        for k, nom in CHANNELS.items():
            if abs(nom - fc) > 0.9e6: continue
            m = a4.measure(f, X, fc, nom)
            if m:
                m.update(cyc=r["cyc"], arm=arm(r), block=blk(r), fc_hz=fc); per[k].append(m)
                if fo: fo.write(json.dumps(dict(m, ch=k)) + "\n")
    res = {k: a4.judge(rows, {"A": [1.0], "B": [1.0]}, {"A": [1.0], "B": [1.0]}) for k, rows in per.items()}
    cf = float(np.mean(np.array(ctrl) >= CTRL_DB)) if ctrl else 0.0
    print(json.dumps({"run": d, "raw_captures": len(caps), "gain_req": meta.get("gain_req"),
                      "control": {"n": len(ctrl), "frac_alive": round(cf, 3), "median_db": round(float(np.median(ctrl)), 1) if ctrl else None, "VOID": cf < CTRL_FRAC},
                      "channels": res}, indent=1, default=float))


if __name__ == "__main__":
    a = sys.argv[1:]; host = a[a.index("--host") + 1] if "--host" in a else None
    outp = a[a.index("--out") + 1] if "--out" in a else None; run(a[0], host, outp)
